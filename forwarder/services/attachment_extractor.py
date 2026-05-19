"""Extract attachment bytes directly from raw RFC822 (avoids mailparser re-encoding bugs)."""
from __future__ import annotations

import mimetypes
from email import message_from_bytes
from email.policy import default as default_policy


def _guess_content_type(part, filename: str) -> str:
    ct = (part.get_content_type() or '').split(';')[0].strip().lower()
    if ct and ct != 'application/octet-stream':
        return ct
    if filename:
        guessed, _ = mimetypes.guess_type(filename)
        if guessed:
            return guessed
    return ct or 'application/octet-stream'


def extract_attachments_from_raw(raw_bytes: bytes) -> list[dict]:
    """
    Return attachments as {filename, content, content_type} with decoded bytes.
    Uses the stdlib email parser so PDF/image binary is not corrupted.
    """
    if not raw_bytes:
        return []

    msg = message_from_bytes(raw_bytes, policy=default_policy)
    attachments: list[dict] = []

    for part in msg.walk():
        if part.is_multipart():
            continue

        disposition = (part.get_content_disposition() or '').lower()
        filename = part.get_filename()
        content_type = (part.get_content_type() or '').lower()

        is_attachment = disposition == 'attachment'
        is_inline_named = disposition == 'inline' and bool(filename)
        is_pdf_part = 'pdf' in content_type or (filename or '').lower().endswith('.pdf')

        if not (is_attachment or is_inline_named or (is_pdf_part and filename)):
            continue

        payload = part.get_payload(decode=True)
        if payload is None:
            continue
        if isinstance(payload, str):
            payload = payload.encode('utf-8')
        if not payload:
            continue

        attachments.append(
            {
                'filename': filename or 'attachment',
                'content': payload,
                'content_type': _guess_content_type(part, filename or ''),
            }
        )

    return attachments
