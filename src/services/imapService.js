import { ImapFlow } from 'imapflow';
import { config } from '../config/index.js';

function createImapClient(account) {
  return new ImapFlow({
    host: config.imap.host,
    port: config.imap.port,
    secure: config.imap.secure,
    auth: {
      user: account.sourceEmail,
      pass: account.sourceAppPassword,
    },
    logger: false,
  });
}

export class ImapService {
  constructor({ account, mailForwarder, logger, mailbox, syncBatchSize }) {
    this.account = account;
    this.mailForwarder = mailForwarder;
    this.logger = logger;
    this.mailbox = mailbox;
    this.syncBatchSize = syncBatchSize;
    this.client = createImapClient(account);
    this.running = false;
  }

  async connect() {
    await this.client.connect();
    this.logger.info('IMAP connected', {
      accountId: this.account.id,
      email: this.account.sourceEmail,
    });
  }

  async disconnect() {
    this.running = false;
    this.stopIdle();
    if (this.client.usable) {
      await this.client.logout();
    }
    this.logger.info('IMAP disconnected', { accountId: this.account.id });
  }

  async openMailbox() {
    return this.client.getMailboxLock(this.mailbox);
  }

  async syncAllExisting() {
    const lock = await this.openMailbox();
    try {
      const uids = await this.client.search({ all: true }, { uid: true });
      const sorted = [...(uids || [])].sort((a, b) => a - b);

      this.logger.info('Starting historical sync', {
        accountId: this.account.id,
        mailbox: this.mailbox,
        total: sorted.length,
      });

      const stats = { forwarded: 0, skipped: 0, failed: 0 };
      if (sorted.length === 0) return stats;

      for (let i = 0; i < sorted.length; i += this.syncBatchSize) {
        const batch = sorted.slice(i, i + this.syncBatchSize);

        for (const uid of batch) {
          const message = await this.client.fetchOne(
            uid,
            { source: true, uid: true },
            { uid: true },
          );

          if (!message?.source) continue;

          const result = await this.mailForwarder.forwardRawMessage({
            source: message.source,
            uid: message.uid,
            mailbox: this.mailbox,
          });

          if (result.status === 'forwarded') stats.forwarded += 1;
          else if (result.status === 'skipped') stats.skipped += 1;
          else if (result.status === 'failed') stats.failed += 1;
        }

        this.logger.info('Historical batch complete', {
          accountId: this.account.id,
          batch: `${i + 1}-${i + batch.length} of ${sorted.length}`,
          stats,
        });
      }

      this.logger.info('Historical sync finished', { accountId: this.account.id, stats });
      return stats;
    } finally {
      lock.release();
    }
  }

  async syncNewMessages({ sinceUid = null } = {}) {
    const lock = await this.openMailbox();
    try {
      const stats = { forwarded: 0, skipped: 0, failed: 0 };

      let uids;
      if (sinceUid) {
        uids = await this.client.search({ uid: `${sinceUid + 1}:*` }, { uid: true });
      } else {
        uids = await this.client.search({ all: true }, { uid: true });
      }

      if (!uids?.length) {
        return { stats, maxUid: sinceUid };
      }

      const sorted = [...uids].sort((a, b) => a - b);
      let maxUid = sinceUid || 0;

      for (const uid of sorted) {
        const message = await this.client.fetchOne(
          uid,
          { source: true, uid: true },
          { uid: true },
        );

        if (!message?.source) continue;

        const result = await this.mailForwarder.forwardRawMessage({
          source: message.source,
          uid: message.uid,
          mailbox: this.mailbox,
        });

        if (result.status === 'forwarded') stats.forwarded += 1;
        else if (result.status === 'skipped') stats.skipped += 1;
        else if (result.status === 'failed') stats.failed += 1;

        maxUid = Math.max(maxUid, uid);
      }

      return { stats, maxUid: maxUid || sinceUid };
    } finally {
      lock.release();
    }
  }

  async startIdle(onMail) {
    this.running = true;

    while (this.running) {
      if (!this.client.usable) {
        await this.reconnect();
      }

      const lock = await this.openMailbox();
      try {
        const onExists = () => {
          try {
            this.client.idleDone();
          } catch {
            /* ignore */
          }
        };

        this.client.on('exists', onExists);
        this.logger.debug('Entering IMAP IDLE', { accountId: this.account.id });

        await this.client.idle();
        this.client.off('exists', onExists);

        if (!this.running) break;

        await onMail();
      } catch (err) {
        this.logger.error('IDLE loop error', {
          accountId: this.account.id,
          error: err.message,
        });
        await new Promise((r) => setTimeout(r, 5000));
      } finally {
        lock.release();
      }
    }
  }

  stopIdle() {
    this.running = false;
    try {
      if (this.client.usable) {
        this.client.idleDone();
      }
    } catch {
      /* ignore */
    }
  }

  async reconnect() {
    try {
      if (this.client.usable) await this.client.logout();
    } catch {
      /* ignore */
    }
    this.client = createImapClient(this.account);
    await this.client.connect();
    this.logger.info('IMAP reconnected', { accountId: this.account.id });
  }
}
