#!/usr/bin/env python3
"""
Optional helper to preview / test filter rules against exported .eml files.
The live forwarder uses config/filter-rules.json in Node.js.

Usage:
  python scripts/filter_emails.py path/to/message.eml
"""

import json
import re
import sys
from email import policy
from email.parser import BytesParser
from pathlib import Path

RULES_PATH = Path(__file__).resolve().parent.parent / "config" / "filter-rules.json"


def load_rules():
    if not RULES_PATH.exists():
        return {"enabled": False, "global": []}
    return json.loads(RULES_PATH.read_text(encoding="utf-8"))


def passes(msg, rules):
    if not rules.get("enabled"):
        return True

    rule_list = rules.get("global") or []
    from_hdr = (msg.get("From") or "").lower()
    subject = (msg.get("Subject") or "").lower()

    for rule in rule_list:
        if "fromContains" in rule and rule["fromContains"].lower() not in from_hdr:
            return False
        if "subjectContains" in rule and rule["subjectContains"].lower() not in subject:
            return False
        if "subjectRegex" in rule:
            flags = re.I if rule.get("ignoreCase", True) else 0
            if not re.search(rule["subjectRegex"], msg.get("Subject") or "", flags):
                return False
    return True


def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/filter_emails.py <file.eml>")
        sys.exit(1)

    eml_path = Path(sys.argv[1])
    raw = eml_path.read_bytes()
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    rules = load_rules()
    ok = passes(msg, rules)
    print("PASS" if ok else "BLOCK", "-", msg.get("Subject"))


if __name__ == "__main__":
    main()
