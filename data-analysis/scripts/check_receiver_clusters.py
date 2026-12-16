"""Check Torres et al. §4.4 transaction and adjacency filters on the case-study recipient."""
import gzip
import json
from collections import defaultdict
from urllib.parse import urlencode

from check_congestion import CONTRACT
from fetch_timeline import START, END, ROOT, fetch, write_table


def main():
    query = urlencode(dict(module="account", action="txlist", address=CONTRACT,
                           startblock=START, endblock=END, sort="asc", page=1, offset=1000))
    response = fetch("?" + query, "raw/contract_history.json", api="https://eth.blockscout.com/api")
    if response["status"] != "1" or len(response["result"]) >= 1000:
        raise ValueError("Expected one complete page of address history")
    history = {tx["hash"].lower(): tx for tx in response["result"] if tx["to"].lower() == CONTRACT}
    matched = set()
    groups = defaultdict(list)
    for height in range(START, END + 1):
        with gzip.open(ROOT / "raw" / "receipts" / f"{height}.json.gz", "rt") as stream:
            for receipt in json.load(stream):
                if (receipt["to"] or "").lower() != CONTRACT:
                    continue
                key = receipt["transactionHash"].lower()
                tx = history[key]
                used = int(receipt["gasUsed"], 16)
                if (height != int(tx["blockNumber"]) or used != int(tx["gasUsed"])
                        or receipt["blockHash"].lower() != tx["blockHash"].lower()):
                    raise ValueError(f"Block or gas mismatch for {key}")
                matched.add(key)
                groups[height].append((used, int(tx["gas"])))
    if matched != set(history):
        raise ValueError("Address history differs from receipts")
    candidates = {h for h, group in groups.items() if len(group) > 1
                  and all(used > 21_000 and 100 * used > 99 * limit for used, limit in group)}
    rows = []
    for h in range(START, END + 1):
        adjacent = h - 1 in candidates or h + 1 in candidates
        rows.append(dict(height=h, recipient_calls=len(groups[h]), cluster_pass=int(h in candidates),
                         cluster_and_neighbor_pass=int(h in candidates and adjacent)))
    write_table("receiver_cluster_check.csv", rows)
    print("Transaction and adjacency screen:", [r["height"] for r in rows if r["cluster_and_neighbor_pass"]])


if __name__ == "__main__":
    main()
