"""Trace the first incoming ETH for each of the 30 fresh accounts via Etherscan V2.
Key is read from $ETHERSCAN_API_KEY or D:/keys/etherscan_key.txt and never printed."""
import os, json, sys, time, urllib.request, urllib.parse
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
KEY = (os.environ.get("ETHERSCAN_API_KEY") or open(r"D:\keys\etherscan_key.txt", encoding="ascii").read()).strip()
ACCTS = json.load(open(os.path.join(HERE, "fresh_accounts.json")))
BASE = "https://api.etherscan.io/v2/api"


def call(**params):
    params.update(chainid=1, apikey=KEY)
    url = BASE + "?" + urllib.parse.urlencode(params)
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-script"})
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.loads(r.read())
        except Exception as e:
            msg = str(e).replace(KEY, "***")
            print("  retry:", msg); time.sleep(2); continue
        time.sleep(0.25)
        if d.get("status") == "1" or d.get("message") == "No transactions found":
            return d.get("result") or []
        res = str(d.get("result")).replace(KEY, "***")
        if "rate limit" in res.lower():
            time.sleep(1.5); continue
        print("  API:", d.get("message"), res[:120]); return []
    return []


out = []
for i, a in enumerate(ACCTS, 1):
    normal = call(module="account", action="txlist", address=a, startblock=0,
                  endblock=6191970, page=1, offset=20, sort="asc")
    internal = call(module="account", action="txlistinternal", address=a, startblock=0,
                    endblock=6191970, page=1, offset=20, sort="asc")
    inc = [dict(kind="normal", frm=t["from"], value=int(t["value"]) / 1e18,
                block=int(t["blockNumber"]), nonce=t.get("nonce"), hash=t["hash"],
                ts=int(t["timeStamp"]))
           for t in normal if t["to"].lower() == a.lower() and int(t["value"]) > 0]
    inc += [dict(kind="internal", frm=t["from"], value=int(t["value"]) / 1e18,
                 block=int(t["blockNumber"]), nonce=None, hash=t["hash"], ts=int(t["timeStamp"]))
            for t in internal if t["to"].lower() == a.lower() and int(t["value"]) > 0]
    inc.sort(key=lambda x: x["block"])
    first = inc[0] if inc else None
    out.append(dict(account=a, n_incoming=len(inc), first=first, all_incoming=inc))
    f = first
    print(f"{i:2d} {a[:12]} " + (f"{f['kind']:8s} from {f['frm'][:12]} {f['value']:.4f} ETH "
                                  f"blk {f['block']} nonce {f['nonce']}" if f else "NO INCOMING FOUND"))

json.dump(out, open(os.path.join(HERE, "fresh_accounts_funding.json"), "w"), indent=1)
traced = [o for o in out if o["first"]]
print(f"\nTraced {len(traced)}/30")
print("Funders:", Counter(o["first"]["frm"] for o in traced).most_common())
print("Amounts:", Counter(round(o["first"]["value"], 6) for o in traced).most_common())
blks = sorted(o["first"]["block"] for o in traced)
print("Block range:", blks[0], "-", blks[-1] if blks else None)
nonces = sorted(int(o["first"]["nonce"]) for o in traced if o["first"]["nonce"] is not None)
print("Funder nonces:", nonces)
ts = sorted(o["first"]["ts"] for o in traced)
print("Time range UTC:", time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(ts[0])), "->",
      time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(ts[-1])))
print("Accounts with >1 incoming before 6191970:", [o["account"][:12] for o in out if o["n_incoming"] > 1])
