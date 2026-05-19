import nodemailer from 'nodemailer';
import { config } from '../config/index.js';

export function createSmtpTransport(account) {
  return nodemailer.createTransport({
    host: config.smtp.host,
    port: config.smtp.port,
    secure: config.smtp.secure,
    auth: {
      user: account.destEmail,
      pass: account.destAppPassword,
    },
  });
}

export async function verifySmtp(account) {
  const transport = createSmtpTransport(account);
  await transport.verify();
  return transport;
}
