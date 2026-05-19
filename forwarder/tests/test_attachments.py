import base64
import quopri

from django.test import SimpleTestCase

from forwarder.services.email_builder import _attachment_payload_bytes, build_forward_payload
from forwarder.services.smtp_service import _build_attachment_part


class AttachmentTests(SimpleTestCase):
    def test_decodes_mailparser_base64_binary(self):
        raw = b'\xff\xd8\xff\xe0' + b'fake-jpeg-bytes'
        att = {
            'payload': base64.b64encode(raw).decode('ascii'),
            'binary': True,
            'content_transfer_encoding': 'base64',
        }
        self.assertEqual(_attachment_payload_bytes(att), raw)

    def test_attachment_part_is_valid_jpeg_mime(self):
        raw = b'\xff\xd8\xff\xe0test'
        part = _build_attachment_part(
            {
                'filename': 'photo.jpg',
                'content': raw,
                'content_type': 'image/jpeg',
            }
        )
        self.assertEqual(part.get_content_type(), 'image/jpeg')
        self.assertEqual(part.get_payload(decode=True), raw)

    def test_decodes_pdf_base64_binary(self):
        raw = b'%PDF-1.4 fake pdf content'
        att = {
            'payload': base64.b64encode(raw).decode('ascii'),
            'binary': True,
            'content_transfer_encoding': 'base64',
            'mail_content_type': 'application/pdf',
            'filename': 'document.pdf',
        }
        self.assertEqual(_attachment_payload_bytes(att), raw)

    def test_decodes_pdf_quoted_printable(self):
        raw = b'%PDF-1.4 fake pdf content'
        att = {
            'payload': quopri.encodestring(raw).decode('ascii'),
            'binary': True,
            'content_transfer_encoding': 'quoted-printable',
            'mail_content_type': 'application/pdf',
            'filename': 'document.pdf',
        }
        self.assertEqual(_attachment_payload_bytes(att), raw)

    def test_attachment_part_is_valid_pdf_mime(self):
        raw = b'%PDF-1.4test'
        part = _build_attachment_part(
            {
                'filename': 'report.pdf',
                'content': raw,
                'content_type': 'application/pdf',
            }
        )
        self.assertEqual(part.get_content_type(), 'application/pdf')
        self.assertEqual(part.get_payload(decode=True), raw)

    def test_build_forward_payload_decodes_attachment(self):
        raw = b'\x89PNG\r\n\x1a\n'
        parsed = type(
            'Parsed',
            (),
            {
                'subject': 'test',
                'date': None,
                'from_': [('Sender', 'a@example.com')],
                'to': [('Recv', 'b@example.com')],
                'cc': [],
                'text_plain': 'hello',
                'text_html': '',
                'message_id': '<test@example.com>',
                'attachments': [
                    {
                        'filename': 'img.png',
                        'payload': base64.b64encode(raw).decode('ascii'),
                        'binary': True,
                        'mail_content_type': 'image/png',
                        'content_transfer_encoding': 'base64',
                    }
                ],
            },
        )()
        payload = build_forward_payload(parsed, {'source_email': 'src@test.com'})
        self.assertEqual(len(payload['attachments']), 1)
        self.assertEqual(payload['attachments'][0]['content'], raw)
