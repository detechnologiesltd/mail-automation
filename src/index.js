import { config } from './config/index.js';
import { createLogger } from './utils/logger.js';
import { MessageStore } from './database/messageStore.js';
import { AccountRunner } from './services/accountRunner.js';

const logger = createLogger(config.logLevel);
const messageStore = new MessageStore(config.dbPath, logger);
const runners = [];

async function shutdown(signal) {
  logger.info(`Shutting down (${signal})...`);
  for (const runner of runners) {
    await runner.stop();
  }
  messageStore.close();
  process.exit(0);
}

async function main() {
  logger.info('Gmail forwarder starting', {
    accounts: config.accounts.map((a) => ({
      id: a.id,
      source: a.sourceEmail,
      dest: a.destEmail,
    })),
    mailbox: config.mailbox,
    enableIdle: config.enableIdle,
    pollCron: config.pollCron,
  });

  for (const account of config.accounts) {
    const runner = new AccountRunner({ account, messageStore, logger });
    runners.push(runner);
    await runner.start();
    logger.info('Account runner active', {
      accountId: account.id,
      processedCount: messageStore.count(account.id),
    });
  }

  logger.info('Service running continuously. Press Ctrl+C to stop.');

  process.on('SIGINT', () => shutdown('SIGINT'));
  process.on('SIGTERM', () => shutdown('SIGTERM'));
}

main().catch((err) => {
  logger.error('Fatal startup error', { error: err.message, stack: err.stack });
  process.exit(1);
});
