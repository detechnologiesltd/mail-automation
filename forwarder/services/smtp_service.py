import logging
import smtplib
import time
from email import encoders
from email.mime.application import MIMEApplication
from email.mime.audio import MIMEAudio
from email.mime.base import MIMEBase
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr

from django.conf import settings

logger = logging.getLogger('forwarder')


def _build_attachment_part(att: dict) -> MIMEBase:
    content = att['content']
    if not isinstance(content, bytes):
        raise TypeError('Attachment content must be bytes')

    filename = att.get('filename') or 'attachment'
    raw_type = att.get('content_type') or 'application/octet-stream'
    maintype, _, subtype = raw_type.partition('/')
    subtype = subtype.split(';')[0].strip() or 'octet-stream'
    if not maintype:
        maintype, subtype = 'application', 'octet-stream'

    if maintype == 'image':
        part = MIMEImage(content, _subtype=subtype)
    elif maintype == 'audio':
        part = MIMEAudio(content, _subtype=subtype)
    elif maintype == 'application':
        part = MIMEApplication(content, _subtype=subtype)
    else:
        part = MIMEBase(maintype, subtype)
        part.set_payload(content)
        encoders.encode_base64(part)

    part.add_header('Content-Disposition', 'attachment', filename=filename)
    return part


def verify_smtp(account: dict) -> None:
    with _smtp_connection(account):
        logger.info('SMTP verified for %s', account['dest_email'])


def _smtp_connection(account: dict):
    last_exc: Exception | None = None
    for attempt in range(4):
        try:
            if settings.SMTP_USE_TLS:
                server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=60)
                server.ehlo()
                server.starttls()
                server.ehlo()
            else:
                server = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=60)
            server.login(account['dest_email'], account['dest_app_password'])
            return server
        except Exception as exc:
            last_exc = exc
            logger.warning('SMTP connect failed attempt=%s: %s', attempt + 1, exc)
            time.sleep(2 * (attempt + 1))
    raise last_exc  # type: ignore[misc]


def send_forward(account: dict, payload: dict) -> None:
    msg = MIMEMultipart('mixed')
    display_from = f'"{payload["original_from"]}" via {account["source_email"]}'
    msg['From'] = formataddr((display_from, account['dest_email']))
    msg['To'] = account['dest_email']
    msg['Subject'] = payload['subject']
    msg['Reply-To'] = payload['reply_to']

    for key, value in payload.get('headers', {}).items():
        if value:
            msg[key] = value

    alternative = MIMEMultipart('alternative')
    alternative.attach(MIMEText(payload['text'], 'plain', 'utf-8'))
    alternative.attach(MIMEText(payload['html'], 'html', 'utf-8'))
    msg.attach(alternative)

    for att in payload.get('attachments', []):
        msg.attach(_build_attachment_part(att))

    with _smtp_connection(account) as server:
        server.send_message(msg, from_addr=account['dest_email'], to_addrs=[account['dest_email']])

    time.sleep(settings.FORWARD_DELAY_SEC)
