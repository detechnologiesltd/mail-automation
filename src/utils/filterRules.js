import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rulesPath = path.resolve(__dirname, '../../config/filter-rules.json');

let cachedRules = null;

function loadRules() {
  if (cachedRules) return cachedRules;
  if (!fs.existsSync(rulesPath)) {
    cachedRules = { enabled: false, accounts: {} };
    return cachedRules;
  }
  cachedRules = JSON.parse(fs.readFileSync(rulesPath, 'utf8'));
  return cachedRules;
}

/**
 * Optional JSON filter rules per account.
 * Example rule: { "fromContains": "newsletter", "subjectRegex": "^(?!Spam)" }
 */
export function passesFilter(parsed, account) {
  const rules = loadRules();
  if (!rules.enabled) return true;

  const accountRules = rules.accounts?.[account.id] || rules.global || [];
  if (!Array.isArray(accountRules) || accountRules.length === 0) return true;

  const from = parsed.from?.text?.toLowerCase() || '';
  const subject = (parsed.subject || '').toLowerCase();

  return accountRules.every((rule) => {
    if (rule.fromContains && !from.includes(String(rule.fromContains).toLowerCase())) {
      return false;
    }
    if (rule.subjectContains && !subject.includes(String(rule.subjectContains).toLowerCase())) {
      return false;
    }
    if (rule.subjectRegex) {
      const re = new RegExp(rule.subjectRegex, rule.subjectRegexFlags || 'i');
      if (!re.test(parsed.subject || '')) return false;
    }
    return true;
  });
}

export function reloadFilterRules() {
  cachedRules = null;
  return loadRules();
}
