import base64
import binascii
import html
import mimetypes
import quopri
from email.utils import formataddr, parsedate_to_datetime


def _get_addresses(parsed, field: str):
    return getattr(parsed, field, None) or getattr(parsed, field.rstrip('_'), None)


def _format_addresses(addresses) -> str:
    if not addresses:
        return 'Unknown'
    parts = []
    for name, addr in addresses:
        if addr:
            parts.append(formataddr((name or '', addr)))
    return ', '.join(parts) or 'Unknown'


def _text_body_part(value) -> str:
    if not value:
        return ''
    if isinstance(value, list):
        return '\n\n'.join(part for part in value if part)
    return value


def _normalize_transfer_encoding(encoding: str) -> str:
    return (encoding or '').replace('\n', '').replace(' ', '').lower()


def _is_binary_content_type(content_type: str) -> bool:
    """True for image/audio/video/PDF and other non-text application types."""
    ct = (content_type or '').split(';')[0].strip().lower()
    if not ct or ct == 'application/octet-stream':
        return False
    maintype, _, subtype = ct.partition('/')
    if maintype in ('image', 'audio', 'video'):
        return True
    if maintype != 'application':
        return False
    if subtype == 'pdf':
        return True
    text_subtypes = ('json', 'xml', 'javascript', 'xhtml+xml', 'ld+json')
    return not any(subtype.endswith(s) for s in text_subtypes)


def _guess_attachment_content_type(att: dict) -> str:
    raw = (att.get('mail_content_type') or '').split(';')[0].strip()
    if raw and raw != 'application/octet-stream':
        return raw
    filename = att.get('filename') or ''
    guessed, _ = mimetypes.guess_type(filename)
    return guessed or 'application/octet-stream'


def _attachment_payload_bytes(att: dict) -> bytes | None:
    """Decode mailparser attachment payload to raw bytes for SMTP."""
    content = att.get('payload')
    if content is None:
        return None
    if isinstance(content, bytes):
        return content

    content_type = _guess_attachment_content_type(att)
    encoding = _normalize_transfer_encoding(att.get('content_transfer_encoding'))
    is_binary = (
        bool(att.get('binary'))
        or encoding == 'base64'
        or _is_binary_content_type(content_type)
        or (att.get('filename') or '').lower().endswith('.pdf')
    )

    if not isinstance(content, str):
        return bytes(content)

    if 'quoted-printable' in encoding:
        return quopri.decodestring(content.encode('latin-1'))

    if encoding == 'base64' or (is_binary and encoding in ('', '7bit', '8bit', 'binary')):
        # mailparser stores binary parts as base64 text (see mailparser.utils.write_sample)
        try:
            return base64.b64decode(''.join(content.split()), validate=True)
        except (ValueError, binascii.Error):
            if is_binary:
                return content.encode('latin-1')

    if is_binary:
        return content.encode('latin-1')

    return content.encode('utf-8')


def build_forward_payload(parsed, account: dict, *, raw_attachments: list[dict] | None = None) -> dict:
    original_from = _format_addresses(_get_addresses(parsed, 'from_'))
    original_to = _format_addresses(parsed.to)
    original_cc = _format_addresses(parsed.cc)
    original_date = 'Unknown date'
    if parsed.date:
        try:
            dt = (
                parsedate_to_datetime(parsed.date)
                if isinstance(parsed.date, str)
                else parsed.date
            )
            original_date = dt.strftime('%a, %d %b %Y %H:%M:%S %z')
        except (TypeError, ValueError):
            original_date = str(parsed.date)

    subject = parsed.subject or '(no subject)'

    header_lines = [
        '---------- Forwarded message ----------',
        f'From: {original_from}',
        f'Date: {original_date}',
        f'Subject: {subject}',
        f'To: {original_to}',
    ]
    if original_cc != 'Unknown':
        header_lines.append(f'Cc: {original_cc}')
    header_text = '\n'.join(header_lines)

    cc_html = ''
    if original_cc != 'Unknown':
        cc_html = f'<p><b>Cc:</b> {html.escape(original_cc)}</p>'

    header_html = (
        '<div style="border-left:3px solid #ccc;padding-left:12px;margin:16px 0;'
        'color:#444;font-family:Arial,sans-serif;font-size:13px;">'
        f'<p><b>From:</b> {html.escape(original_from)}</p>'
        f'<p><b>Date:</b> {html.escape(original_date)}</p>'
        f'<p><b>Subject:</b> {html.escape(subject)}</p>'
        f'<p><b>To:</b> {html.escape(original_to)}</p>'
        f'{cc_html}'
        '</div>'
    )

    body_text = _text_body_part(parsed.text_plain)
    body_html = _text_body_part(parsed.text_html)

    if body_html:
        html_body = header_html + '<br/>' + body_html
    else:
        html_body = f'<pre>{html.escape(header_text)}\n\n{html.escape(body_text)}</pre>'

    text_body = header_text + '\n\n' + (body_text or '(no plain text body)')

    if raw_attachments is not None:
        attachments = list(raw_attachments)
    else:
        attachments = []
        for att in parsed.attachments:
            if att.get('is_inline') and not att.get('filename'):
                continue
            content = _attachment_payload_bytes(att)
            if not content:
                continue
            attachments.append(
                {
                    'filename': att.get('filename') or 'attachment',
                    'content': content,
                    'content_type': _guess_attachment_content_type(att),
                }
            )

    reply_to = original_from
    senders = _get_addresses(parsed, 'from_') or []
    if senders:
        name, addr = senders[0]
        if addr:
            reply_to = formataddr((name or '', addr))

    return {
        'subject': subject,
        'html': html_body,
        'text': text_body,
        'attachments': attachments,
        'reply_to': reply_to,
        'original_from': original_from,
        'headers': {
            'X-Forwarded-From': original_from,
            'X-Forwarded-By': account['source_email'],
            'X-Original-Message-ID': parsed.message_id or '',
        },
    }
