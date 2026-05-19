import base64
from email.mime.application import MIMEApplication
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email import encoders

from django.test import SimpleTestCase

from forwarder.services.attachment_extractor import extract_attachments_from_raw
from forwarder.services.smtp_service import _build_attachment_part


class RawAttachmentExtractorTests(SimpleTestCase):
    def _message_with_pdf(self, use_octet_stream: bool = False) -> bytes:
        pdf = b'%PDF-1.4\n%test pdf bytes\n%%EOF'
        msg = MIMEMultipart()
        msg.attach(MIMEText('Hi ritik', 'plain'))
        if use_octet_stream:
            part = MIMEBase('application', 'octet-stream')
            part.set_payload(pdf)
            encoders.encode_base64(part)
            part.add_header(
                'Content-Disposition',
                'attachment',
                filename='Ritik_Sahoo_260408_235821.pdf',
            )
        else:
            part = MIMEApplication(pdf, _subtype='pdf')
            part.add_header(
                'Content-Disposition',
                'attachment',
                filename='Ritik_Sahoo_260408_235821.pdf',
            )
        msg.attach(part)
        return msg.as_bytes()

    def test_extracts_pdf_application_type(self):
        raw = self._message_with_pdf(use_octet_stream=False)
        atts = extract_attachments_from_raw(raw)
        self.assertEqual(len(atts), 1)
        self.assertTrue(atts[0]['content'].startswith(b'%PDF'))
        self.assertEqual(atts[0]['content_type'], 'application/pdf')

    def test_extracts_pdf_octet_stream(self):
        raw = self._message_with_pdf(use_octet_stream=True)
        atts = extract_attachments_from_raw(raw)
        self.assertEqual(len(atts), 1)
        self.assertTrue(atts[0]['content'].startswith(b'%PDF'))
        self.assertEqual(atts[0]['filename'], 'Ritik_Sahoo_260408_235821.pdf')

    def test_mime_application_pdf_part(self):
        raw = b'%PDF-1.4\n'
        part = _build_attachment_part(
            {
                'filename': 'doc.pdf',
                'content': raw,
                'content_type': 'application/pdf',
            }
        )
        self.assertEqual(part.get_content_type(), 'application/pdf')
        self.assertEqual(part.get_payload(decode=True), raw)
