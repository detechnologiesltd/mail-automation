import logging

import mailparser

from forwarder.services.attachment_extractor import extract_attachments_from_raw
from forwarder.services.email_builder import build_forward_payload
from forwarder.services.filter_rules import passes_filter
from forwarder.services.message_store import MessageStore, resolve_message_id
from forwarder.services.smtp_service import send_forward

logger = logging.getLogger('forwarder')
forwarded_log = logging.getLogger('forwarder.forwarded')
failed_log = logging.getLogger('forwarder.failed')
skipped_log = logging.getLogger('forwarder.skipped')


class MailForwarder:
    def __init__(self, account: dict, store: MessageStore | None = None):
        self.account = account
        self.store = store or MessageStore()

    def forward_raw(self, raw_bytes: bytes, *, uid=None, mailbox='INBOX') -> dict:
        parsed = mailparser.parse_from_bytes(raw_bytes)
        raw_attachments = extract_attachments_from_raw(raw_bytes)
        return self.forward_parsed(
            parsed,
            uid=uid,
            mailbox=mailbox,
            raw_attachments=raw_attachments,
        )

    def forward_parsed(
        self,
        parsed,
        *,
        uid=None,
        mailbox='INBOX',
        raw_attachments: list[dict] | None = None,
    ) -> dict:
        message_id = resolve_message_id(parsed)
        account_id = self.account['id']

        if not message_id:
            logger.warning('Skipping message without Message-ID (uid=%s)', uid)
            return {'status': 'skipped', 'reason': 'no_message_id'}

        if not passes_filter(parsed, account_id):
            skipped_log.info(
                'Filtered out account=%s message_id=%s subject=%s',
                account_id,
                message_id,
                parsed.subject,
            )
            return {'status': 'skipped', 'reason': 'filter'}

        if not self.store.claim_for_forward(
            account_id,
            message_id,
            uid=uid,
            mailbox=mailbox,
            subject=parsed.subject or '',
        ):
            skipped_log.info(
                'Duplicate skipped account=%s message_id=%s subject=%s uid=%s',
                account_id,
                message_id,
                parsed.subject,
                uid,
            )
            return {'status': 'skipped', 'reason': 'duplicate'}

        payload = build_forward_payload(
            parsed,
            self.account,
            raw_attachments=raw_attachments,
        )

        try:
            send_forward(self.account, payload)
        except Exception as exc:
            self.store.release_claim(account_id, message_id)
            failed_log.error(
                'Forward failed account=%s message_id=%s subject=%s uid=%s error=%s',
                account_id,
                message_id,
                payload['subject'],
                uid,
                exc,
                exc_info=True,
            )
            return {'status': 'failed', 'error': str(exc)}

        try:
            forwarded_log.info(
                'Forwarded account=%s message_id=%s subject=%s uid=%s attachments=%s',
                account_id,
                message_id,
                payload['subject'],
                uid,
                len(payload['attachments']),
            )
        except Exception:
            logger.exception('Failed to write forwarded log (mail was still sent)')

        return {'status': 'forwarded', 'message_id': message_id}
