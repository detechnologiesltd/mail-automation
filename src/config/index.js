import dotenv from 'dotenv';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const projectRoot = path.resolve(__dirname, '../..');

dotenv.config({ path: path.join(projectRoot, '.env') });

function requireField(name, value) {
  if (!value?.trim()) {
    throw new Error(`Missing required field: ${name}`);
  }
  return value.trim();
}

function normalizeAccount(raw, fallbackId) {
  return {
    id: raw.id || fallbackId,
    sourceEmail: requireField('sourceEmail', raw.sourceEmail),
    sourceAppPassword: requireField('sourceAppPassword', raw.sourceAppPassword),
    destEmail: requireField('destEmail', raw.destEmail),
    destAppPassword: requireField('destAppPassword', raw.destAppPassword),
  };
}

function parseAccounts() {
  const accounts = [];

  const hasPrimary =
    process.env.SOURCE_EMAIL &&
    process.env.SOURCE_APP_PASSWORD &&
    process.env.DEST_EMAIL &&
    process.env.DEST_APP_PASSWORD;

  if (hasPrimary) {
    accounts.push(
      normalizeAccount(
        {
          id: 'primary',
          sourceEmail: process.env.SOURCE_EMAIL,
          sourceAppPassword: process.env.SOURCE_APP_PASSWORD,
          destEmail: process.env.DEST_EMAIL,
          destAppPassword: process.env.DEST_APP_PASSWORD,
        },
        'primary',
      ),
    );
  }

  if (process.env.ACCOUNTS_JSON) {
    let extra;
    try {
      extra = JSON.parse(process.env.ACCOUNTS_JSON);
    } catch (err) {
      throw new Error(`Invalid ACCOUNTS_JSON: ${err.message}`);
    }
    if (!Array.isArray(extra)) {
      throw new Error('ACCOUNTS_JSON must be a JSON array');
    }
    extra.forEach((entry, index) => {
      accounts.push(normalizeAccount(entry, `account-${index + 1}`));
    });
  }

  if (accounts.length === 0) {
    throw new Error(
      'No accounts configured. Set SOURCE_EMAIL, SOURCE_APP_PASSWORD, DEST_EMAIL, DEST_APP_PASSWORD in .env',
    );
  }

  return accounts;
}

export const config = {
  projectRoot,
  accounts: parseAccounts(),
  imap: {
    host: 'imap.gmail.com',
    port: 993,
    secure: true,
  },
  smtp: {
    host: 'smtp.gmail.com',
    port: 587,
    secure: false,
  },
  mailbox: process.env.IMAP_MAILBOX || 'INBOX',
  pollCron: process.env.POLL_CRON || '*/1 * * * *',
  enableIdle: process.env.ENABLE_IDLE !== 'false',
  forwardExistingOnStart: process.env.FORWARD_EXISTING_ON_START !== 'false',
  syncBatchSize: Number(process.env.SYNC_BATCH_SIZE) || 25,
  forwardDelayMs: Number(process.env.FORWARD_DELAY_MS) || 500,
  logLevel: process.env.LOG_LEVEL || 'info',
  dbPath:
    process.env.DB_PATH ||
    path.join(projectRoot, 'src', 'database', 'processed.db'),
};
