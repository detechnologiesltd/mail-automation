import cron from 'node-cron';

/**
 * Fallback polling when IDLE is unavailable or as a safety net.
 */
export function startMonitorCron({ cronExpression, task, logger, accountId }) {
  if (!cron.validate(cronExpression)) {
    throw new Error(`Invalid cron expression: ${cronExpression}`);
  }

  const job = cron.schedule(cronExpression, async () => {
    try {
      await task();
    } catch (err) {
      logger.error('Cron poll failed', {
        accountId,
        error: err.message,
        stack: err.stack,
      });
    }
  });

  logger.info('Cron monitor started', { accountId, cronExpression });
  return job;
}
