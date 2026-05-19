import { ImapService } from './imapService.js';
import { MailForwarder } from './mailForwarder.js';
import { verifySmtp } from './smtpService.js';
import { startMonitorCron } from '../cron/monitorCron.js';
import { config } from '../config/index.js';

export class AccountRunner {
  constructor({ account, messageStore, logger }) {
    this.account = account;
    this.messageStore = messageStore;
    this.logger = logger;
    this.mailForwarder = new MailForwarder({
      account,
      messageStore,
      logger,
      forwardDelayMs: config.forwardDelayMs,
    });
    this.imapService = new ImapService({
      account,
      mailForwarder: this.mailForwarder,
      logger,
      mailbox: config.mailbox,
      syncBatchSize: config.syncBatchSize,
    });
    this.lastUid = null;
    this.cronJob = null;
    this.idlePromise = null;
  }

  async start() {
    await verifySmtp(this.account);
    this.logger.info('SMTP verified', {
      accountId: this.account.id,
      dest: this.account.destEmail,
    });

    await this.imapService.connect();

    if (config.forwardExistingOnStart) {
      await this.imapService.syncAllExisting();
    }

    this.lastUid = await this.getCurrentMaxUid();

    this.cronJob = startMonitorCron({
      cronExpression: config.pollCron,
      accountId: this.account.id,
      logger: this.logger,
      task: () => this.pollNewMail(),
    });

    if (config.enableIdle) {
      this.idlePromise = this.imapService
        .startIdle(() => this.pollNewMail())
        .catch((err) => {
          this.logger.error('IDLE worker stopped', {
            accountId: this.account.id,
            error: err.message,
          });
        });
    }
  }

  async pollNewMail() {
    const { stats, maxUid } = await this.imapService.syncNewMessages({
      sinceUid: this.lastUid,
    });

    if (maxUid && maxUid > (this.lastUid || 0)) {
      this.lastUid = maxUid;
    }

    if (stats.forwarded > 0 || stats.failed > 0) {
      this.logger.info('Poll cycle complete', {
        accountId: this.account.id,
        stats,
        lastUid: this.lastUid,
      });
    }

    return stats;
  }

  async getCurrentMaxUid() {
    const lock = await this.imapService.openMailbox();
    try {
      const exists = this.imapService.client.mailbox?.exists || 0;
      if (exists === 0) return null;

      const msg = await this.imapService.client.fetchOne(
        exists,
        { uid: true },
        { uid: false },
      );
      return msg?.uid ?? null;
    } finally {
      lock.release();
    }
  }

  async stop() {
    if (this.cronJob) this.cronJob.stop();
    this.imapService.stopIdle();
    if (this.idlePromise) {
      await Promise.race([
        this.idlePromise,
        new Promise((r) => setTimeout(r, 3000)),
      ]);
    }
    await this.imapService.disconnect();
  }
}
