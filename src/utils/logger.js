import winston from 'winston';
import path from 'path';
import fs from 'fs';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const logsDir = path.resolve(__dirname, '../logs');

if (!fs.existsSync(logsDir)) {
  fs.mkdirSync(logsDir, { recursive: true });
}

const logFormat = winston.format.combine(
  winston.format.timestamp(),
  winston.format.errors({ stack: true }),
  winston.format.printf(({ timestamp, level, message, stack, event, ...meta }) => {
    const metaStr = Object.keys(meta).length ? ` ${JSON.stringify(meta)}` : '';
    const eventTag = event ? `[${event}] ` : '';
    const base = `${timestamp} [${level.toUpperCase()}] ${eventTag}${message}${metaStr}`;
    return stack ? `${base}\n${stack}` : base;
  }),
);

function fileTransport(filename, eventFilter) {
  return new winston.transports.File({
    filename: path.join(logsDir, filename),
    format: winston.format.combine(
      winston.format((info) => {
        if (!eventFilter) return info;
        return info.event === eventFilter ? info : false;
      })(),
      logFormat,
    ),
  });
}

export function createLogger(level = 'info') {
  return winston.createLogger({
    level,
    format: logFormat,
    transports: [
      new winston.transports.Console(),
      new winston.transports.File({
        filename: path.join(logsDir, 'combined.log'),
        maxsize: 10 * 1024 * 1024,
        maxFiles: 5,
      }),
      fileTransport('forwarded.log', 'forwarded'),
      fileTransport('failed.log', 'failed'),
      fileTransport('skipped.log', 'skipped'),
    ],
  });
}
