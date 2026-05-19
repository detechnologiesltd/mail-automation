import json
import sys
from pathlib import Path

import environ

if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except OSError:
        pass

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / 'data'
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Local SQLite file (no external database server)
SQLITE_DB_PATH = DATA_DIR / 'db.sqlite3'

env = environ.Env(
    DEBUG=(bool, False),
    ENABLE_IDLE=(bool, True),
    FORWARD_EXISTING_ON_START=(bool, True),
    SYNC_BATCH_SIZE=(int, 25),
    FORWARD_DELAY_SEC=(float, 0.5),
    POLL_INTERVAL_SEC=(int, 60),
)

environ.Env.read_env(BASE_DIR / '.env')

SECRET_KEY = env('SECRET_KEY', default='change-me-in-production-use-a-long-random-string')
DEBUG = env('DEBUG')
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['localhost', '127.0.0.1'])

INSTALLED_APPS = [
    'django.contrib.contenttypes',
    'django.contrib.staticfiles',
    'forwarder',
]

MIDDLEWARE = []
ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'

def _sqlite_path() -> Path:
    raw = env.str('DB_PATH', default='')
    if raw:
        path = Path(raw)
        if not path.is_absolute():
            path = BASE_DIR / path
    else:
        path = SQLITE_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': _sqlite_path(),
        'OPTIONS': {
            'timeout': 30,
        },
    }
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

LOG_DIR = BASE_DIR / 'logs'
LOG_DIR.mkdir(parents=True, exist_ok=True)

LOG_LEVEL = env('LOG_LEVEL', default='INFO')

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{asctime} [{levelname}] {name} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
        'combined': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': LOG_DIR / 'combined.log',
            'maxBytes': 10 * 1024 * 1024,
            'backupCount': 5,
            'formatter': 'verbose',
            'encoding': 'utf-8',
        },
        'forwarded': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': LOG_DIR / 'forwarded.log',
            'maxBytes': 10 * 1024 * 1024,
            'backupCount': 5,
            'formatter': 'verbose',
            'encoding': 'utf-8',
        },
        'failed': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': LOG_DIR / 'failed.log',
            'maxBytes': 10 * 1024 * 1024,
            'backupCount': 5,
            'formatter': 'verbose',
            'encoding': 'utf-8',
        },
        'skipped': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': LOG_DIR / 'skipped.log',
            'maxBytes': 10 * 1024 * 1024,
            'backupCount': 5,
            'formatter': 'verbose',
            'encoding': 'utf-8',
        },
    },
    'loggers': {
        'forwarder': {
            'handlers': ['console', 'combined'],
            'level': LOG_LEVEL,
            'propagate': False,
        },
        'forwarder.forwarded': {
            'handlers': ['forwarded'],
            'level': 'INFO',
            'propagate': False,
        },
        'forwarder.failed': {
            'handlers': ['failed'],
            'level': 'ERROR',
            'propagate': False,
        },
        'forwarder.skipped': {
            'handlers': ['skipped'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}

# --- Forwarder settings ---

IMAP_HOST = env('IMAP_HOST', default='imap.gmail.com')
IMAP_PORT = env.int('IMAP_PORT', default=993)
IMAP_MAILBOX = env('IMAP_MAILBOX', default='INBOX')
IMAP_USE_SSL = env.bool('IMAP_USE_SSL', default=True)

SMTP_HOST = env('SMTP_HOST', default='smtp.gmail.com')
SMTP_PORT = env.int('SMTP_PORT', default=587)
SMTP_USE_TLS = env.bool('SMTP_USE_TLS', default=True)

ENABLE_IDLE = env('ENABLE_IDLE')
FORWARD_EXISTING_ON_START = env('FORWARD_EXISTING_ON_START')
SYNC_BATCH_SIZE = env('SYNC_BATCH_SIZE')
FORWARD_DELAY_SEC = env('FORWARD_DELAY_SEC')
POLL_INTERVAL_SEC = env('POLL_INTERVAL_SEC')

FILTER_RULES_PATH = BASE_DIR / 'config' / 'filter-rules.json'


def _parse_accounts():
    accounts = []
    if all(
        env.str(k, default='')
        for k in (
            'SOURCE_EMAIL',
            'SOURCE_APP_PASSWORD',
            'DEST_EMAIL',
            'DEST_APP_PASSWORD',
        )
    ):
        accounts.append(
            {
                'id': 'primary',
                'source_email': env('SOURCE_EMAIL'),
                'source_app_password': env('SOURCE_APP_PASSWORD'),
                'dest_email': env('DEST_EMAIL'),
                'dest_app_password': env('DEST_APP_PASSWORD'),
            }
        )

    raw = env.str('ACCOUNTS_JSON', default='')
    if raw:
        extra = json.loads(raw)
        if not isinstance(extra, list):
            raise ValueError('ACCOUNTS_JSON must be a JSON array')
        for i, entry in enumerate(extra):
            accounts.append(
                {
                    'id': entry.get('id', f'account-{i + 1}'),
                    'source_email': entry['sourceEmail'],
                    'source_app_password': entry['sourceAppPassword'],
                    'dest_email': entry['destEmail'],
                    'dest_app_password': entry['destAppPassword'],
                }
            )

    if not accounts:
        raise ValueError(
            'Configure SOURCE_EMAIL, SOURCE_APP_PASSWORD, DEST_EMAIL, DEST_APP_PASSWORD in .env'
        )
    return accounts


try:
    FORWARDER_ACCOUNTS = _parse_accounts()
except ValueError:
    FORWARDER_ACCOUNTS = []
