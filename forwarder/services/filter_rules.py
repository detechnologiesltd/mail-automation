import json
import re

from django.conf import settings


def _load_rules() -> dict:
    path = settings.FILTER_RULES_PATH
    if not path.exists():
        return {'enabled': False, 'global': [], 'accounts': {}}
    return json.loads(path.read_text(encoding='utf-8'))


def passes_filter(parsed, account_id: str) -> bool:
    rules = _load_rules()
    if not rules.get('enabled'):
        return True

    account_rules = rules.get('accounts', {}).get(account_id) or rules.get('global') or []
    if not account_rules:
        return True

    from_text = _format_from(parsed).lower()
    subject = (parsed.subject or '').lower()

    for rule in account_rules:
        if 'fromContains' in rule:
            if rule['fromContains'].lower() not in from_text:
                return False
        if 'subjectContains' in rule:
            if rule['subjectContains'].lower() not in subject:
                return False
        if 'subjectRegex' in rule:
            flags = re.I if rule.get('ignoreCase', True) else 0
            if not re.search(rule['subjectRegex'], parsed.subject or '', flags):
                return False
    return True


def _format_from(parsed) -> str:
    if not parsed.from_:
        return ''
    parts = []
    for name, addr in parsed.from_:
        parts.append(addr or name or '')
    return ' '.join(parts)
