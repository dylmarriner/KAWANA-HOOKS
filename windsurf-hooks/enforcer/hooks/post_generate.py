#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
import os

# Add enforcer module to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from enforcer.validator import validate_payload
except ImportError:
    from validator import validate_payload


def main() -> int:
    raw = sys.stdin.buffer.read()
    if not raw:
        sys.stdout.write(json.dumps({"allowed": False, "error": "empty_input"}) + "\n")
        return 2

    try:
        payload = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError:
        sys.stdout.write(json.dumps({"allowed": False, "error": "invalid_json"}) + "\n")
        return 2

    payload_event = payload.get("event")
    if payload_event != "post_generate":
        sys.stdout.write(json.dumps({"allowed": False, "error": "wrong_event"}) + "\n")
        return 2

    allowed, report = validate_payload(payload)
    sys.stdout.write(json.dumps({"allowed": allowed, "report": report}, ensure_ascii=False) + "\n")
    return 0 if allowed else 2


if __name__ == "__main__":
    raise SystemExit(main())
