import atexit
import os
import signal
import sys
import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from forwarder.services.account_runner import AccountRunner

LOCK_PATH = Path(settings.BASE_DIR) / 'data' / 'forwarder.lock'


def _acquire_lock() -> None:
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    if LOCK_PATH.exists():
        try:
            old_pid = int(LOCK_PATH.read_text().strip())
            # On Windows, os.kill(pid, 0) checks if process exists
            os.kill(old_pid, 0)
        except (ValueError, OSError, ProcessLookupError):
            LOCK_PATH.unlink(missing_ok=True)
        else:
            raise SystemExit(
                f'Forwarder already running (PID {old_pid}). '
                f'Stop it first: .\\stop-forwarder.bat'
            )
    LOCK_PATH.write_text(str(os.getpid()), encoding='utf-8')
    atexit.register(_release_lock)


def _release_lock() -> None:
    try:
        if LOCK_PATH.exists() and LOCK_PATH.read_text().strip() == str(os.getpid()):
            LOCK_PATH.unlink()
    except OSError:
        pass


class Command(BaseCommand):
    help = 'Run Gmail forwarder continuously (historical sync + IDLE + polling).'

    def handle(self, *args, **options):
        if not settings.FORWARDER_ACCOUNTS:
            self.stderr.write(
                self.style.ERROR(
                    'No accounts configured. Set SOURCE_EMAIL, SOURCE_APP_PASSWORD, '
                    'DEST_EMAIL, DEST_APP_PASSWORD in .env'
                )
            )
            sys.exit(1)

        _acquire_lock()

        runners = []
        for account in settings.FORWARDER_ACCOUNTS:
            runner = AccountRunner(account)
            runner.start()
            runners.append(runner)

        self.stdout.write(
            self.style.SUCCESS(
                f'Gmail forwarder running for {len(runners)} account(s). Press Ctrl+C to stop.'
            )
        )

        def shutdown(signum, frame):
            self.stdout.write(self.style.WARNING('Shutting down...'))
            for runner in runners:
                runner.stop()
            _release_lock()
            sys.exit(0)

        signal.signal(signal.SIGINT, shutdown)
        signal.signal(signal.SIGTERM, shutdown)

        while True:
            time.sleep(3600)
