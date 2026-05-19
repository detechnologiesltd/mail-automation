import { simpleParser } from 'mailparser';
import { buildForwardPayload } from '../utils/emailBuilder.js';
import { resolveMessageId } from '../database/messageStore.js';
import { createSmtpTransport } from './smtpService.js';
import { passesFilter } from '../utils/filterRules.js';

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export class MailForwarder {
  constructor({ account, messageStore, logger, forwardDelayMs = 500 }) {
    this.account = account;
    this.messageStore = messageStore;
    this.logger = logger;
    this.forwardDelayMs = forwardDelayMs;
    this.transport = createSmtpTransport(account);
  }

  async forwardRawMessage({ source, uid, mailbox }) {
    const parsed = await simpleParser(source);
    return this.forwardParsedMessage({ parsed, uid, mailbox, rawSource: source });
  }

  async forwardParsedMessage({ parsed, uid, mailbox, rawSource }) {
    const messageId = resolveMessageId(parsed);

    if (!messageId) {
      this.logger.warn('Skipping message without deduplication id', {
        accountId: this.account.id,
        uid,
        subject: parsed.subject,
      });
      return { status: 'skipped', reason: 'no_message_id' };
    }

    if (this.messageStore.has(this.account.id, messageId)) {
      this.logger.info('Duplicate skipped', {
        event: 'skipped',
        accountId: this.account.id,
        messageId,
        subject: parsed.subject,
        uid,
      });
      return { status: 'skipped', reason: 'duplicate' };
    }

    if (!passesFilter(parsed, this.account)) {
      this.logger.info('Filtered out by rules', {
        event: 'skipped',
        accountId: this.account.id,
        messageId,
        subject: parsed.subject,
      });
      return { status: 'skipped', reason: 'filter' };
    }

    const payload = buildForwardPayload(parsed, this.account);
    const displayFrom = `"${payload.originalFrom}" via ${this.account.sourceEmail}`;

    try {
      await this.transport.sendMail({
        from: `${displayFrom} <${this.account.destEmail}>`,
        to: this.account.destEmail,
        replyTo: payload.replyTo,
        subject: payload.subject,
        text: payload.text,
        html: payload.html,
        attachments: payload.attachments,
        headers: payload.headers,
      });

      this.messageStore.markProcessed(this.account.id, messageId, {
        uid,
        mailbox,
        subject: payload.subject,
      });

      this.logger.info('Email forwarded', {
        event: 'forwarded',
        accountId: this.account.id,
        messageId,
        subject: payload.subject,
        uid,
        attachmentCount: payload.attachments.length,
      });

      await delay(this.forwardDelayMs);
      return { status: 'forwarded', messageId };
    } catch (err) {
      this.logger.error('Forward failed', {
        event: 'failed',
        accountId: this.account.id,
        messageId,
        subject: payload.subject,
        uid,
        error: err.message,
        stack: err.stack,
      });
      return { status: 'failed', error: err };
    }
  }
}
