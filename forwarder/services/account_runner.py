import logging
import threading
import time

from django.conf import settings

from forwarder.services.imap_service import ImapService
from forwarder.services.mail_forwarder import MailForwarder
from forwarder.services.message_store import MessageStore
from forwarder.services.smtp_service import verify_smtp

logger = logging.getLogger('forwarder')


class AccountRunner:
    def __init__(self, account: dict):
        self.account = account
        self.store = MessageStore()
        self.forwarder = MailForwarder(account, self.store)
        self.imap = ImapService(account, self.forwarder)
        self.imap_idle: ImapService | None = None
        self.last_uid: int | None = None
        self._stop = threading.Event()
        self._imap_lock = threading.Lock()
        self._poll_lock = threading.Lock()
        self._idle_thread: threading.Thread | None = None
        self._poll_thread: threading.Thread | None = None

    def start(self) -> None:
        verify_smtp(self.account)
        self.imap.connect()

        with self._imap_lock:
            if settings.FORWARD_EXISTING_ON_START:
                self.imap.sync_all_existing()
            self.last_uid = self.imap.get_max_uid()

        logger.info(
            'Account runner ready account=%s last_uid=%s processed=%s',
            self.account['id'],
            self.last_uid,
            self.store.count(self.account['id']),
        )

        # Poll only: IDLE + poll together caused duplicate forwards for the same new mail.
        self._poll_thread = threading.Thread(
            target=self._poll_loop,
            name=f'poll-{self.account["id"]}',
            daemon=True,
        )
        self._poll_thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self.imap_idle:
            self.imap_idle.stop_idle()
            self.imap_idle.disconnect()
        self.imap.disconnect()

    def poll_new_mail(self) -> dict:
        if not self._poll_lock.acquire(blocking=False):
            return {'forwarded': 0, 'skipped': 0, 'failed': 0}

        try:
            with self._imap_lock:
                stats, max_uid = self.imap.sync_new_messages(self.last_uid)
                if max_uid and (self.last_uid is None or max_uid > self.last_uid):
                    self.last_uid = max_uid
        finally:
            self._poll_lock.release()

        if stats.get('forwarded') or stats.get('failed'):
            logger.info(
                'Poll complete account=%s stats=%s last_uid=%s',
                self.account['id'],
                stats,
                self.last_uid,
            )
        return stats

    def _poll_loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.poll_new_mail()
            except Exception as exc:
                logger.error(
                    'Poll error account=%s: %s',
                    self.account['id'],
                    exc,
                    exc_info=True,
                )
            self._stop.wait(settings.POLL_INTERVAL_SEC)

    def _idle_loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.imap_idle.start_idle(self.poll_new_mail)
            except Exception as exc:
                logger.error('IDLE thread error account=%s: %s', self.account['id'], exc)
                time.sleep(5)
                try:
                    self.imap_idle._reconnect()
                except Exception:
                    pass
