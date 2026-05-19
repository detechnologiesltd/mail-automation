from django.conf import settings
from django.core.management.base import BaseCommand

from forwarder.models import ProcessedMessage
from forwarder.services.imap_service import ImapService
from forwarder.services.mail_forwarder import MailForwarder
from forwarder.services.message_store import MessageStore
from forwarder.services.smtp_service import verify_smtp


class Command(BaseCommand):
    help = (
        'Forward all existing emails in the source INBOX. '
        'Use --force to clear local duplicate tracking and re-forward every message.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='Clear processed-message records first, then forward all inbox mail again.',
        )
        parser.add_argument(
            '--account-id',
            default='primary',
            help='Account id from .env (default: primary).',
        )

    def handle(self, *args, **options):
        if not settings.FORWARDER_ACCOUNTS:
            self.stderr.write(self.style.ERROR('No accounts configured in .env'))
            return

        account_id = options['account_id']
        account = next(
            (a for a in settings.FORWARDER_ACCOUNTS if a['id'] == account_id),
            None,
        )
        if not account:
            self.stderr.write(self.style.ERROR(f'Unknown account id: {account_id}'))
            return

        if options['force']:
            deleted, _ = ProcessedMessage.objects.filter(account_id=account_id).delete()
            self.stdout.write(
                self.style.WARNING(
                    f'Cleared {deleted} processed-message record(s) for {account_id}.'
                )
            )

        verify_smtp(account)
        forwarder = MailForwarder(account, MessageStore())
        imap = ImapService(account, forwarder)

        self.stdout.write(f'Syncing existing mail for {account["source_email"]}...')
        imap.connect()
        try:
            stats = imap.sync_all_existing()
        finally:
            imap.disconnect()

        self.stdout.write(
            self.style.SUCCESS(
                f'Done. forwarded={stats["forwarded"]} '
                f'skipped={stats["skipped"]} failed={stats["failed"]}'
            )
        )
        if stats['skipped'] and not options['force']:
            self.stdout.write(
                'Some messages were skipped (already forwarded). '
                'Run with --force to send all inbox mail again.'
            )
