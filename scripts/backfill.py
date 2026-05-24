from __future__ import annotations

import csv
import json
from pathlib import Path

import httpx


def backfill_csv(csv_path: Path, api_url: str = "http://localhost:8000/conversations") -> int:
    sent = 0
    with csv_path.open("r", encoding="utf-8") as handle, httpx.Client(timeout=10.0) as client:
        reader = csv.DictReader(handle)
        for row in reader:
            turns = json.loads(row["turns_json"])
            payload = {
                "session_id": row["session_id"],
                "agent_id": row["agent_id"],
                "turns": turns,
            }
            response = client.post(api_url, json=payload)
            response.raise_for_status()
            sent += 1
    return sent


if __name__ == "__main__":
    raise SystemExit("Usage: import backfill_csv from this module and pass a CSV path.")
