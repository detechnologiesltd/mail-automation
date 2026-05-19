import logging
import time

from django.conf import settings
from imapclient import IMAPClient

logger = logging.getLogger('forwarder')


class ImapService:
    def __init__(self, account: dict, forwarder):
        self.account = account
        self.forwarder = forwarder
        self.mailbox = settings.IMAP_MAILBOX
        self.batch_size = settings.SYNC_BATCH_SIZE
        self.client: IMAPClient | None = None
        self.running = False

    def connect(self) -> None:
        last_exc: Exception | None = None
        for attempt in range(5):
            try:
                self.client = IMAPClient(
                    settings.IMAP_HOST,
                    port=settings.IMAP_PORT,
                    ssl=settings.IMAP_USE_SSL,
                )
                self.client.login(
                    self.account['source_email'],
                    self.account['source_app_password'],
                )
                logger.info('IMAP connected account=%s', self.account['id'])
                return
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    'IMAP connect failed account=%s attempt=%s: %s',
                    self.account['id'],
                    attempt + 1,
                    exc,
                )
                time.sleep(2 * (attempt + 1))
        raise last_exc  # type: ignore[misc]

    def disconnect(self) -> None:
        self.running = False
        if self.client:
            try:
                self.client.logout()
            except Exception:
                pass
            self.client = None
        logger.info('IMAP disconnected account=%s', self.account['id'])

    def _select_mailbox(self):
        return self.client.select_folder(self.mailbox, readonly=True)

    def _fetch_messages(self, uids: list[int]) -> dict:
        if not uids:
            return {}
        try:
            return self.client.fetch(uids, ['RFC822'])
        except Exception as exc:
            if len(uids) == 1:
                logger.warning(
                    'IMAP fetch retry account=%s uid=%s: %s',
                    self.account['id'],
                    uids[0],
                    exc,
                )
                self._reconnect()
                self._select_mailbox()
                return self.client.fetch(uids, ['RFC822'])
            mid = len(uids) // 2
            left = self._fetch_messages(uids[:mid])
            right = self._fetch_messages(uids[mid:])
            left.update(right)
            return left

    def sync_all_existing(self) -> dict:
        self._select_mailbox()
        uids = sorted(self.client.search(['ALL']))
        stats = {'forwarded': 0, 'skipped': 0, 'failed': 0}

        logger.info(
            'Historical sync account=%s mailbox=%s total=%s',
            self.account['id'],
            self.mailbox,
            len(uids),
        )

        for i in range(0, len(uids), self.batch_size):
            batch = uids[i : i + self.batch_size]
            response = self._fetch_messages(batch)
            for uid, data in sorted(response.items()):
                raw = data.get(b'RFC822')
                if not raw:
                    continue
                result = self.forwarder.forward_raw(
                    raw,
                    uid=uid,
                    mailbox=self.mailbox,
                )
                self._tally(stats, result)

            logger.info(
                'Historical batch account=%s %s-%s of %s stats=%s',
                self.account['id'],
                i + 1,
                i + len(batch),
                len(uids),
                stats,
            )

        logger.info('Historical sync done account=%s stats=%s', self.account['id'], stats)
        return stats

    def sync_new_messages(self, since_uid: int | None = None) -> tuple[dict, int | None]:
        self._select_mailbox()
        stats = {'forwarded': 0, 'skipped': 0, 'failed': 0}

        if since_uid:
            uids = sorted(
                uid
                for uid in self.client.search(['UID', f'{since_uid + 1}:*'])
                if uid > since_uid
            )
        else:
            uids = sorted(self.client.search(['ALL']))

        if not uids:
            return stats, since_uid

        max_uid = since_uid or 0
        response = self._fetch_messages(uids)
        for uid, data in sorted(response.items()):
            raw = data.get(b'RFC822')
            if not raw:
                continue
            result = self.forwarder.forward_raw(raw, uid=uid, mailbox=self.mailbox)
            self._tally(stats, result)
            max_uid = max(max_uid, uid)

        return stats, max_uid

    def get_max_uid(self) -> int | None:
        self._select_mailbox()
        uids = self.client.search(['ALL'])
        return max(uids) if uids else None

    def start_idle(self, on_mail) -> None:
        self.running = True
        while self.running:
            try:
                self._select_mailbox()
                self.client.idle()
                logger.debug('IDLE started account=%s', self.account['id'])

                while self.running:
                    responses = self.client.idle_check(timeout=29 * 60)
                    if responses:
                        self.client.idle_done()
                        on_mail()
                        break
            except Exception as exc:
                logger.error('IDLE error account=%s: %s', self.account['id'], exc)
                time.sleep(5)
                self._reconnect()

    def stop_idle(self) -> None:
        self.running = False
        if self.client:
            try:
                self.client.idle_done()
            except Exception:
                pass

    def _reconnect(self) -> None:
        try:
            if self.client:
                self.client.logout()
        except Exception:
            pass
        self.connect()

    @staticmethod
    def _tally(stats: dict, result: dict) -> None:
        status = result.get('status')
        if status in ('forwarded', 'skipped', 'failed'):
            stats[status] = stats.get(status, 0) + 1
