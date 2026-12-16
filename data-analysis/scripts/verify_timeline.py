"""Cross-check the timeline CSVs against the local Blockscout API responses."""

import csv
import json
import re
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HEIGHTS = range(6_191_880, 6_191_971)
EVENTS = ("last_buy", "settlement", "withdrawal")
HASH = re.compile(r"0x[0-9a-fA-F]{64}")


def rows(name):
    with (ROOT / "data" / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def raw(kind, identifier):
    path = ROOT / "raw" / kind / f"{identifier}.json"
    return json.loads(path.read_text(encoding="utf-8-sig"))


def timestamp(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None or parsed.utcoffset().total_seconds() != 0:
        raise ValueError(f"Expected a UTC timestamp, got {value!r}")
    return parsed


def check(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    blocks = rows("blocks.csv")
    check([int(row["height"]) for row in blocks] == list(HEIGHTS),
          "blocks.csv must contain the 91 consecutive heights in ascending order")
    block_times = {}
    previous_hash = None
    previous_time = None
    for row in blocks:
        height = int(row["height"])
        block = raw("blocks", height)
        for field in ("height", "gas_used", "gas_limit", "transactions_count"):
            check(int(row[field]) == int(block[field]),
                  f"{height}: CSV and raw block differ on {field}")
        used, limit = int(block["gas_used"]), int(block["gas_limit"])
        check(limit > 0 and 0 <= used <= limit, f"{height}: invalid gas usage or limit")
        check(float(row["gas_used_pct"]) == round(100 * used / limit, 5),
              f"{height}: utilization percentage mismatch")
        check(int(block["transactions_count"]) >= 0, f"{height}: invalid transaction count")
        check(HASH.fullmatch(block["hash"]), f"{height}: invalid block hash")
        check(row["block_hash"].lower() == block["hash"].lower(), f"{height}: block hash mismatch")
        if previous_hash is not None:
            check(block["parent_hash"].lower() == previous_hash, f"{height}: broken parent link")
        block_time = timestamp(block["timestamp"])
        check(timestamp(row["timestamp_utc"]) == block_time, f"{height}: timestamp mismatch")
        if previous_time is not None:
            check(block_time > previous_time, f"{height}: timestamps out of order")
        block_times[height] = block_time
        previous_hash = block["hash"].lower()
        previous_time = block_time

    events = rows("events.csv")
    check(len(events) == len(EVENTS) and {r["event"] for r in events} == set(EVENTS),
          "events.csv must contain one row for each of last_buy, settlement, withdrawal")
    event_heights = {}
    for row in events:
        event, tx_hash, height = row["event"], row["tx_hash"], int(row["height"])
        check(HASH.fullmatch(tx_hash), f"{event}: invalid transaction hash")
        tx = raw("transactions", tx_hash)
        check(tx["hash"].lower() == tx_hash.lower(), f"{event}: transaction hash mismatch")
        check(height in block_times and height == int(tx["block_number"]),
              f"{event}: transaction height mismatch")
        check(timestamp(tx["timestamp"]) == timestamp(row["timestamp_utc"]) == block_times[height],
              f"{event}: transaction, block and CSV timestamps differ")
        check(tx["status"] == "ok", f"{event}: transaction was not successful")
        event_heights[event] = height
    check(event_heights["last_buy"] < event_heights["settlement"] < event_heights["withdrawal"],
          "Expected purchase, settlement and withdrawal in chronological order")
    print(f"Verified {len(blocks)} consecutive blocks, {len(blocks) - 1} parent links, "
          f"and {len(events)} successful event transactions.")


if __name__ == "__main__":
    main()
