function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function formatAddress(addr) {
  if (!addr) return 'Unknown';
  if (typeof addr === 'string') return addr;
  if (addr.text) return addr.text;
  if (Array.isArray(addr)) {
    return addr.map((a) => a.text || a.address).join(', ');
  }
  return addr.address || 'Unknown';
}

export function buildForwardPayload(parsed, account) {
  const originalFrom = formatAddress(parsed.from);
  const originalTo = formatAddress(parsed.to);
  const originalCc = formatAddress(parsed.cc);
  const originalDate = parsed.date
    ? new Date(parsed.date).toUTCString()
    : 'Unknown date';
  const subject = parsed.subject || '(no subject)';

  const headerLines = [
    '---------- Forwarded message ----------',
    `From: ${originalFrom}`,
    `Date: ${originalDate}`,
    `Subject: ${subject}`,
    `To: ${originalTo}`,
  ];

  if (originalCc && originalCc !== 'Unknown') {
    headerLines.push(`Cc: ${originalCc}`);
  }

  const headerText = headerLines.join('\n');

  const ccLine =
    originalCc && originalCc !== 'Unknown'
      ? '<p><b>Cc:</b> ' + escapeHtml(originalCc) + '</p>'
      : '';

  const headerHtml =
    '<div style="border-left:3px solid #ccc;padding-left:12px;margin:16px 0;color:#444;font-family:Arial,sans-serif;font-size:13px;">' +
    '<p><b>From:</b> ' +
    escapeHtml(originalFrom) +
    '</p>' +
    '<p><b>Date:</b> ' +
    escapeHtml(originalDate) +
    '</p>' +
    '<p><b>Subject:</b> ' +
    escapeHtml(subject) +
    '</p>' +
    '<p><b>To:</b> ' +
    escapeHtml(originalTo) +
    '</p>' +
    ccLine +
    '</div>';

  const originalHtml = parsed.html || '';
  const originalText = parsed.text || '';

  const html = originalHtml
    ? headerHtml + '<br/>' + originalHtml
    : '<pre>' + escapeHtml(headerText) + '\n\n' + escapeHtml(originalText) + '</pre>';

  const text = headerText + '\n\n' + (originalText || '(no plain text body)');

  const attachments = (parsed.attachments || [])
    .filter((att) => !att.related && att.content)
    .map((att) => ({
      filename: att.filename || 'attachment',
      content: att.content,
      contentType: att.contentType,
      cid: att.cid,
      contentDisposition: att.contentDisposition,
    }));

  const fromValue = parsed.from?.value?.[0];
  const replyTo = fromValue
    ? (fromValue.name ? fromValue.name + ' ' : '') + '<' + fromValue.address + '>'
    : originalFrom;

  return {
    subject,
    html,
    text,
    attachments,
    replyTo,
    originalFrom,
    headers: {
      'X-Forwarded-From': originalFrom,
      'X-Forwarded-By': account.sourceEmail,
      'X-Original-Message-ID': parsed.messageId || '',
    },
  };
}
