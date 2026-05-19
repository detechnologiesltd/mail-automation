import base64
import hashlib

from django.db import IntegrityError, transaction

from forwarder.models import ProcessedMessage


def resolve_message_id(parsed) -> str | None:
    message_id = getattr(parsed, 'message_id', None)
    if message_id:
        return str(message_id).strip()

    date = ''
    if getattr(parsed, 'date', None):
        date = parsed.date.isoformat() if hasattr(parsed.date, 'isoformat') else str(parsed.date)

    from_text = ''
    senders = getattr(parsed, 'from_', None) or getattr(parsed, 'from', None) or []
    if senders:
        from_text = senders[0][1] if senders[0] else ''

    subject = parsed.subject or ''
    fallback = f'{date}|{from_text}|{subject}'.strip()
    if fallback and fallback != '||':
        digest = base64.urlsafe_b64encode(
            hashlib.sha256(fallback.encode()).digest()
        ).decode().rstrip('=')
        return f'synthetic:{digest}'
    return None


class MessageStore:
    def has(self, account_id: str, message_id: str) -> bool:
        return ProcessedMessage.objects.filter(
            account_id=account_id,
            message_id=message_id,
        ).exists()

    def claim_for_forward(
        self,
        account_id: str,
        message_id: str,
        *,
        uid=None,
        mailbox='',
        subject='',
    ) -> bool:
        """Reserve this message in the DB before sending (prevents duplicate forwards)."""
        try:
            with transaction.atomic():
                ProcessedMessage.objects.create(
                    account_id=account_id,
                    message_id=message_id,
                    uid=uid,
                    mailbox=mailbox or '',
                    subject=(subject or '')[:998],
                )
            return True
        except IntegrityError:
            return False

    def release_claim(self, account_id: str, message_id: str) -> None:
        ProcessedMessage.objects.filter(
            account_id=account_id,
            message_id=message_id,
        ).delete()

    def mark_processed(
        self,
        account_id: str,
        message_id: str,
        *,
        uid=None,
        mailbox='',
        subject='',
    ) -> bool:
        return self.claim_for_forward(
            account_id,
            message_id,
            uid=uid,
            mailbox=mailbox,
            subject=subject,
        )

    def count(self, account_id: str) -> int:
        return ProcessedMessage.objects.filter(account_id=account_id).count()
