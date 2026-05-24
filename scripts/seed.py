from __future__ import annotations

import json
from pathlib import Path

import httpx


FIXTURE_PATH = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "sample_conversations.json"
API_URL = "http://localhost:8000/conversations"


def main() -> None:
    payloads = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    successes = 0

    # A simple synchronous script keeps the dev loop obvious: read fixtures, POST them, print a count.
    with httpx.Client(timeout=10.0) as client:
        for payload in payloads:
            response = client.post(API_URL, json=payload)
            response.raise_for_status()
            successes += 1

    print(f"Seeded {successes} conversations from {FIXTURE_PATH.name}")


if __name__ == "__main__":
    main()
