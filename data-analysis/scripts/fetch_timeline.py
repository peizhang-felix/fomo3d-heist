"""Fetch the historical block summaries and event evidence used in the timeline."""
import csv
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
API = "https://eth.blockscout.com/api/v2"
START, END = 6191880, 6191970


def fetch(endpoint, path, api=API):
    path = ROOT / path
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(5):
        try:
            response = requests.get(api + endpoint, timeout=30)
            response.raise_for_status()
            result = response.json()
            if not isinstance(result, dict) or "message" in result and len(result) == 1:
                raise ValueError(f"Unexpected response for {endpoint}")
            break
        except (requests.RequestException, ValueError):
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)
    partial = path.with_suffix(".tmp")
    partial.write_bytes(response.content)
    os.replace(partial, path)
    return result


def write_table(name, rows):
    output = ROOT / "data" / name
    output.parent.mkdir(exist_ok=True)
    partial = output.with_suffix(".tmp")
    with partial.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    os.replace(partial, output)


def get_block(height):
    block = fetch(f"/blocks/{height}", f"raw/blocks/{height}.json")
    if block["height"] != height:
        raise ValueError(f"Wrong block at {height}")
    used, limit = int(block["gas_used"]), int(block["gas_limit"])
    return dict(height=height, timestamp_utc=block["timestamp"], gas_used=used,
                gas_limit=limit, transactions_count=block["transactions_count"],
                gas_used_pct=round(100 * used / limit, 5), block_hash=block["hash"])


def main():
    with ThreadPoolExecutor(max_workers=4) as pool:
        blocks = list(pool.map(get_block, range(START, END + 1)))
    write_table("blocks.csv", blocks)
    print(f"Saved {len(blocks)} block summaries.", flush=True)
    if "--blocks-only" not in sys.argv:
        from timeline_events import collect_events
        write_table("events.csv", collect_events(fetch, blocks))


if __name__ == "__main__":
    main()
