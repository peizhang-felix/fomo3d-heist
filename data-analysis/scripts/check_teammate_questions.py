"""Checks for Non-coder B's questions: gas limit 379,000 (Q1), the 30 fresh post-deadline
accounts (Q2, writes data/fresh_accounts.json for trace_fresh_account_funding.py), and per-block
miner fees (Q3). Uses only the cached raw/ data."""
import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_congestion import CONTRACT as BOT  # noqa: E402
from keccak import selector  # noqa: E402
from timeline_events import GAME  # noqa: E402

START, END, BUY_H = 6191880, 6191970, 6191896
DEADLINE = 1534920676
ETH, GWEI = 10 ** 18, 10 ** 9
METHODS = {selector(s): s.split("(")[0] for s in (
    "buyXid(uint256,uint256)", "buyXaddr(address,uint256)", "buyXname(bytes32,uint256)",
    "reLoadXid(uint256,uint256,uint256)", "reLoadXaddr(address,uint256,uint256)",
    "reLoadXname(bytes32,uint256,uint256)", "withdraw()")}
ON_END_TX = None
for path in (ROOT / "raw/logs").glob("*.json"):
    for item in json.loads(path.read_text(encoding="utf-8"))["items"]:
        if item.get("decoded") and item["decoded"]["method_call"].startswith("onEndTx("):
            ON_END_TX = item["topics"][0]


def receipts(h):
    with gzip.open(ROOT / f"raw/receipts/{h}.json.gz", "rt", encoding="utf-8") as s:
        return json.load(s)


blocks = {h: json.loads((ROOT / f"raw/headers/{h}.json").read_text()) for h in range(START, END + 1)}
stamp = {h: int(blocks[h]["timestamp"], 16) for h in blocks}

rows = []
for h in range(START, END + 1):
    for r in receipts(h):
        if (r["to"] or "").lower() != GAME:
            continue
        tx = json.loads((ROOT / f"raw/rpc_tx/{r['transactionHash']}.json").read_text())
        flags = None
        for log in r["logs"]:
            if log["topics"][0] == ON_END_TX:
                cdata = int(log["data"][2:66], 16)
                flags = (cdata % 10, cdata // 10 % 10)  # new player, joined round
        rows.append(dict(h=h, t=stamp[h] - DEADLINE, hash=r["transactionHash"], frm=r["from"].lower(),
                         nonce=int(tx["nonce"], 16), method=METHODS.get(tx["input"][:10], "fallback" if tx["input"] == "0x" else tx["input"][:10]),
                         value=int(tx["value"], 16), limit=int(tx["gas"], 16), used=int(r["gasUsed"], 16),
                         price=int(r["effectiveGasPrice"], 16), ok=r["status"] == "0x1", flags=flags))

print("== Q1: successful key purchases (onEndTx), gas used by new-player flag ==")
buys = [x for x in rows if x["flags"] is not None]
by_flag = defaultdict(list)
for x in buys:
    by_flag[x["flags"][0]].append(x["used"])
for flag, used in sorted(by_flag.items()):
    print(f"  new_player={flag}: n={len(used)} gas used min={min(used):,} max={max(used):,}")
print("  purchases before the last buy:", sum(1 for x in buys if x["h"] < BUY_H))
print("== Q1: every game tx with gas limit 379,000 ==")
for x in rows:
    if x["limit"] == 379000:
        print(f"  {x['h']} t={x['t']:+5d}s {x['frm'][:10]} nonce={x['nonce']:<5} {x['method']:<9} used={x['used']:,} ok={x['ok']} flags={x['flags']}")
print("  gas limits of successful new-player buys:", sorted(Counter(x["limit"] for x in buys if x["flags"][0] == 1).items()))
print("  gas limits of successful returning buys:", sorted(Counter(x["limit"] for x in buys if x["flags"][0] == 0).items()))

print("== Q2: nonce-0 purchases after the deadline ==")
fresh = [x for x in rows if x["t"] > 0 and x["nonce"] == 0 and x["method"] != "withdraw"]
print("  count:", len(fresh), " blocks:", sorted(Counter(x["h"] for x in fresh).items()))
print("  values:", Counter(x["value"] / ETH for x in fresh), " prices:", Counter(x["price"] / GWEI for x in fresh),
      " limits:", Counter(x["limit"] for x in fresh), " methods:", Counter(x["method"] for x in fresh))
print("  seconds after deadline:", min(x["t"] for x in fresh), "to", max(x["t"] for x in fresh))
pattern = [x for x in fresh if x["value"] == ETH and x["limit"] == 600000 and round(x["price"] / GWEI) == 500]
print("  matching 1 ETH / 600k / 500 gwei:", len(pattern), " blocks:", sorted(Counter(x["h"] for x in pattern).items()),
      " outcomes ok:", Counter(x["ok"] for x in pattern), " keys bought:", Counter(x["flags"] for x in pattern))
json.dump([x["frm"] for x in pattern], open(ROOT / "data/fresh_accounts.json", "w"))

print("== Q3: total fees per block (sum gasUsed x price) ==")
fees = {h: sum(int(r["gasUsed"], 16) * int(r["effectiveGasPrice"], 16) for r in receipts(h)) / ETH for h in range(START, END + 1)}
uncles = {h: len(blocks[h].get("uncles", [])) for h in blocks}
pre = [fees[h] for h in range(START, BUY_H + 1)]
print(f"  blocks 880-896: min={min(pre):.4f} max={max(pre):.4f} mean={sum(pre)/len(pre):.4f}")
for h in range(6191897, 6191910):
    junk = sum(int(r["gasUsed"], 16) * int(r["effectiveGasPrice"], 16) for r in receipts(h) if (r["to"] or "").lower() == BOT) / ETH
    print(f"  {h}: total={fees[h]:.4f} stuffing={junk:.4f} other={fees[h]-junk:.4f} uncles={uncles[h]}")
late4 = [fees[h] for h in range(6191905, 6191909)]
print(f"  905-908 mean={sum(late4)/4:.4f}  ratio to pre mean={sum(late4)/4/(sum(pre)/len(pre)):.1f}")
print("  uncle refs in window:", sum(uncles.values()))
