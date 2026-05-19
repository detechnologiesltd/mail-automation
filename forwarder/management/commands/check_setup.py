from django.conf import settings
from django.core.management.base import BaseCommand

from forwarder.services.imap_service import ImapService
from forwarder.services.mail_forwarder import MailForwarder
from forwarder.services.smtp_service import verify_smtp


def _looks_like_gmail_app_password(password: str) -> bool:
    """Gmail app passwords are 16 letters (Google may show them in 4 groups)."""
    normalized = password.replace(' ', '')
    return len(normalized) == 16 and normalized.isalnum()


class Command(BaseCommand):
    help = 'Test Gmail IMAP/SMTP credentials without starting the forwarder.'

    def handle(self, *args, **options):
        if not settings.FORWARDER_ACCOUNTS:
            self.stderr.write(self.style.ERROR('No accounts in .env'))
            return

        for account in settings.FORWARDER_ACCOUNTS:
            self.stdout.write(f'Account: {account["id"]}')
            self.stdout.write(f'  Source: {account["source_email"]}')
            self.stdout.write(f'  Dest:   {account["dest_email"]}')

            for label, key in (
                ('SOURCE_APP_PASSWORD', 'source_app_password'),
                ('DEST_APP_PASSWORD', 'dest_app_password'),
            ):
                if not _looks_like_gmail_app_password(account[key]):
                    self.stderr.write(
                        self.style.WARNING(
                            f'  {label} does not look like a Gmail App Password '
                            f'(expected 16 letters, got {len(account[key].replace(" ", ""))} chars). '
                            'Use https://myaccount.google.com/apppasswords (not your normal sign-in password).'
                        )
                    )

            try:
                verify_smtp(account)
                self.stdout.write(self.style.SUCCESS('  SMTP: OK'))
            except Exception as exc:
                self.stderr.write(self.style.ERROR(f'  SMTP: FAILED - {exc}'))
                self.stderr.write(
                    '  Use a Gmail App Password (not your normal Gmail password).\n'
                    '  https://myaccount.google.com/apppasswords\n'
                )

            forwarder = MailForwarder(account)
            imap = ImapService(account, forwarder)
            try:
                imap.connect()
                imap._select_mailbox()
                total = len(imap.client.search(['ALL']))
                self.stdout.write(self.style.SUCCESS(f'  IMAP: OK ({total} messages in INBOX)'))
                imap.disconnect()
            except Exception as exc:
                self.stderr.write(self.style.ERROR(f'  IMAP: FAILED - {exc}'))
                self.stderr.write(
                    '  Use a Gmail App Password for SOURCE_APP_PASSWORD.\n'
                    '  Enable IMAP: Gmail > Settings > See all settings > Forwarding and POP/IMAP.\n'
                )

        db = settings.DATABASES['default']['NAME']
        self.stdout.write(self.style.SUCCESS(f'\nSQLite database: {db}'))
