"""Match Torres et al.'s pinned block labels to the Fomo3D receipt analysis.

Run after check_congestion.py. The bundled data archive permits offline reuse.
To obtain the pinned archive again, run with --download when it is absent.
"""
import argparse
import csv
import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path

import requests

from check_congestion import CONTRACT
from fetch_timeline import END, ROOT, START, write_table
from timeline_events import GAME


COMMIT = "84e98dae4ab37fad7629433fe3ad41967152431f"
DIGEST = "91172df2f97ac7952df18400bea69be36a55d3348b7cad93d7023560905f24e6"
URL = f"https://raw.githubusercontent.com/christoftorres/Frontrunner-Jones/{COMMIT}/data/suppression_results.tar.xz"
ARCHIVE = ROOT / "raw/published/suppression_results.tar.xz"


def read_labels(path, download):
    if download and not path.exists():
        response = requests.get(URL, timeout=30)
        response.raise_for_status()
        data = response.content
    else:
        data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("Published archive SHA-256 differs from the pinned release")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    labels = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:xz") as tar:
        with tar.extractfile("suppression_results.json") as records:
            for line in records:
                row = json.loads(line)
                height = row["block_number"]
                if not START <= height <= END:
                    continue
                if row["suppressed_contract_address"].lower() != GAME or row["bot_address"].lower() != CONTRACT:
                    continue
                block_labels = labels.setdefault(height, {})
                for tx in row["transactions"]:
                    tx_hash = tx["hash"].lower()
                    if tx["to"].lower() != CONTRACT or tx_hash in block_labels:
                        raise ValueError(f"Unexpected or duplicate labeled transaction in {height}")
                    block_labels[tx_hash] = int(tx["gasUsed"])
    return labels


def compare(block, labels):
    height = int(block["height"])
    with gzip.open(ROOT / f"raw/receipts/{height}.json.gz", "rt", encoding="utf-8") as stream:
        receipts = json.load(stream)
    local = {r["transactionHash"].lower(): int(r["gasUsed"], 16) for r in receipts
             if (r["to"] or "").lower() == CONTRACT and int(r["blockNumber"], 16) == height}
    if sum(local.values()) != int(block["known_contract_gas"]):
        raise ValueError(f"Receipt gas sum differs from the local detection table in {height}")
    in_run = block["target_in_qualifying_run"] == "1" and block["target_over_80"].lower() == CONTRACT
    if any(local.get(tx_hash) != gas for tx_hash, gas in labels.items()):
        raise ValueError(f"Published hash or gas amount differs from local block receipts at {height}")
    return dict(height=height, timestamp_utc=block["timestamp_utc"],
                local_qualifying_block=int(in_run), torres_published_block=int(bool(labels)),
                block_labels_agree=int(in_run == bool(labels)),
                local_contract_tx_count=len(local), published_tx_count=len(labels),
                matched_receipt_count=len(labels),
                qualifying_tx_sets_agree=int((local if in_run else {}) == labels),
                published_tx_hashes=" ".join(sorted(labels)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    parser.add_argument("--download", action="store_true", help="fetch missing archive from the pinned author URL")
    args = parser.parse_args()
    labels = read_labels(args.archive, args.download)
    with (ROOT / "data/congestion_by_block.csv").open() as stream:
        blocks = list(csv.DictReader(stream))
    if [int(row["height"]) for row in blocks] != list(range(START, END + 1)):
        raise ValueError("Incomplete or unordered local window")
    rows = [compare(row, labels.get(int(row["height"]), {})) for row in blocks]
    write_table("published_label_check.csv", rows)
    print(f"{len(rows)} blocks checked, {len(labels)} published positive blocks, "
          f"{sum(row['matched_receipt_count'] for row in rows)} published receipt matches, "
          f"{sum(1 - row['block_labels_agree'] for row in rows)} block disagreements, "
          f"{sum(1 - row['qualifying_tx_sets_agree'] for row in rows)} transaction-set disagreements.")


if __name__ == "__main__":
    main()
