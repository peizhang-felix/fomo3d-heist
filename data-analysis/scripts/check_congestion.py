"""Retrospective receipt-level gas accounting for the 91-block Fomo3D timeline."""
import csv
import gzip
import json
import os
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby

import requests

from fetch_timeline import ROOT, START, END, write_table

CONTRACT = "0x18e1b664c6a2e88b93c1b71f61cbf76a726b7801"
RPC = "https://ethereum-rpc.publicnode.com"


def get_receipts(height):
    path = ROOT / "raw" / "receipts" / f"{height}.json.gz"
    if path.exists():
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            return json.load(stream)
    for attempt in range(5):
        try:
            response = requests.post(RPC, timeout=30, json={
                "jsonrpc": "2.0", "id": 1, "method": "eth_getBlockReceipts",
                "params": [hex(height)]})
            response.raise_for_status()
            result = response.json().get("result")
            if not isinstance(result, list):
                raise ValueError(f"Missing receipts for {height}")
            break
        except (requests.RequestException, ValueError):
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)
    path.parent.mkdir(exist_ok=True)
    partial = path.with_suffix(".tmp")
    with gzip.open(partial, "wt", encoding="utf-8") as stream:
        json.dump(result, stream, separators=(",", ":"))
    os.replace(partial, path)
    return result


def measure(block):
    height = int(block["height"])
    receipts = get_receipts(height)
    senders, targets = Counter(), Counter()
    gas_sum = 0
    hashes = set()
    for idx, tx in enumerate(sorted(receipts, key=lambda r: int(r["transactionIndex"], 16))):
        if (int(tx["blockNumber"], 16) != height or tx["blockHash"].lower() != block["block_hash"].lower()
                or int(tx["transactionIndex"], 16) != idx or tx["transactionHash"] in hashes):
            raise ValueError(f"Invalid receipt identity at {height}")
        hashes.add(tx["transactionHash"])
        gas = int(tx["gasUsed"], 16)
        gas_sum += gas
        senders[tx["from"].lower()] += gas
        if tx["to"]:
            targets[tx["to"].lower()] += gas
    if len(receipts) != int(block["transactions_count"]) or gas_sum != int(block["gas_used"]):
        raise ValueError(f"Incomplete receipts at {height}")
    limit = int(block["gas_limit"])
    row = dict(height=height, timestamp_utc=block["timestamp_utc"], receipt_count=len(receipts),
               gas_limit=limit, total_gas=gas_sum, known_contract_gas=targets[CONTRACT],
               known_contract_pct=round(100 * targets[CONTRACT] / limit, 3))
    for name, counts in (("sender", senders), ("target", targets)):
        addr, used = counts.most_common(1)[0] if counts else ("", 0)
        row[f"top_{name}"] = addr
        row[f"top_{name}_gas"] = used
        row[f"{name}_over_80"] = addr if used * 5 > limit * 4 else ""
    return row


def main():
    with (ROOT / "data/blocks.csv").open() as stream:
        blocks = list(csv.DictReader(stream))
    if [int(b["height"]) for b in blocks] != list(range(START, END + 1)):
        raise ValueError("Expected 91 consecutive block headers")
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(measure, blocks))
    for kind in ("sender", "target"):
        for addr, group in groupby(rows, key=lambda r: r[f"{kind}_over_80"]):
            segment = list(group)
            qualifies = bool(addr) and len(segment) >= 5
            for row in segment:
                row[f"{kind}_in_qualifying_run"] = int(qualifies)
            if qualifies:
                print(kind, addr, segment[0]["height"], segment[-1]["height"], len(segment))
    write_table("congestion_by_block.csv", rows)
    print("Receipts checked:", sum(row["receipt_count"] for row in rows))


if __name__ == "__main__":
    main()
