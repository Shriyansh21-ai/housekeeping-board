"""Post the sample booking events to a running server and print each outcome.

Usage:
    python scripts/send_sample_events.py [BASE_URL]   # default http://localhost:8000

Demonstrates the stretch goal: line 2 is a duplicate of line 1, and line 4
(checkout 102) occurred before line 3's check-in. Expected end state:
room 101 = dirty with exactly one cleaning task, room 102 = occupied.

Uses only the standard library so it runs without the project's venv.
"""

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_BASE = "http://localhost:8000"


def main() -> int:
    base = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else DEFAULT_BASE
    lines = (Path(__file__).parent / "events.jsonl").read_text().splitlines()

    for line in lines:
        line = line.strip()
        if not line:
            continue
        event = json.loads(line)
        payload = json.dumps(event).encode()
        req = urllib.request.Request(
            f"{base}/api/events",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req) as resp:
                body = json.load(resp)
            room = body["room"]
            print(
                f"{event['event_id']} {event['type']:8} room {event['room']}: "
                f"{body['outcome']:9} -> room is {room['status']} "
                f"({len(room['open_tasks'])} open task(s)) | {body['detail']}"
            )
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")
            print(f"{event['event_id']} {event['type']}: HTTP {exc.code} {detail}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
