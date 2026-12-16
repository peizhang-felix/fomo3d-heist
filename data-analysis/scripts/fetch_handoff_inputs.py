"""Cache the extra chain records used by the Coder 1-2 handoff.

Everything is written under raw/ and reused on later runs, like fetch_timeline.py:
  raw/headers/<height>.json          PublicNode block headers (miner address, extraData tag)
  raw/rpc_tx/<hash>.json             PublicNode transactions sent to FoMo3Dlong in the window
                                     (gas limit, nonce, value, input)
  raw/bot_creation.json              Blockscout contract-creation records (creator, block,
                                     creation bytecode) for the three bots used by this attacker
  raw/headers/<creation height>.json headers of the blocks that deployed those bots
  raw/price/eth_usd_2018-08-22.json  Coinbase ETH-USD hourly candles around the heist
"""
import gzip
import json
import os
import tarfile
import time
from concurrent.futures import ThreadPoolExecutor

import requests

from check_congestion import CONTRACT
from fetch_timeline import END, ROOT, START
from timeline_events import GAME

RPC = "https://ethereum-rpc.publicnode.com"
BLOCKSCOUT = "https://eth.blockscout.com/api"
COINBASE = "https://api.exchange.coinbase.com/products/ETH-USD/candles"
# Bot contracts that Torres et al. label as suppressing FoMo3Dlong and that share sender
# accounts with the round-one jam (analyse_handoff.py re-derives this link).
BOT_PREFIXES = ("0xaf1fca74", "0x4f427bc2", CONTRACT)


def cached(path, getter):
    path = ROOT / path
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    for attempt in range(5):
        try:
            result = getter()
            break
        except (requests.RequestException, ValueError, KeyError):
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".tmp")
    partial.write_text(json.dumps(result), encoding="utf-8")
    os.replace(partial, path)
    return result


def rpc(method, params):
    response = requests.post(RPC, timeout=60, json={"jsonrpc": "2.0", "id": 1, "method": method,
                                                    "params": params})
    response.raise_for_status()
    result = response.json()["result"]
    if result is None:
        raise ValueError(f"Empty {method} result")
    return result


def header(height):
    record = cached(f"raw/headers/{height}.json", lambda: rpc("eth_getBlockByNumber", [hex(height), False]))
    if int(record["number"], 16) != height:
        raise ValueError(f"Wrong header for {height}")
    return record


def transaction(tx_hash):
    record = cached(f"raw/rpc_tx/{tx_hash}.json", lambda: rpc("eth_getTransactionByHash", [tx_hash]))
    if record["hash"].lower() != tx_hash.lower():
        raise ValueError(f"Wrong transaction for {tx_hash}")
    return record


def game_tx_hashes():
    """Every transaction sent to FoMo3Dlong in the 91-block window."""
    hashes = []
    for height in range(START, END + 1):
        with gzip.open(ROOT / f"raw/receipts/{height}.json.gz", "rt", encoding="utf-8") as stream:
            hashes += [r["transactionHash"] for r in json.load(stream) if (r["to"] or "").lower() == GAME]
    return hashes


def bot_addresses():
    with tarfile.open(ROOT / "raw/published/suppression_results.tar.xz", "r:xz") as tar:
        names = {json.loads(line)["bot_address"].lower() for line in tar.extractfile("suppression_results.json")}
    found = sorted(name for name in names if name.startswith(BOT_PREFIXES))
    if len(found) != len(BOT_PREFIXES):
        raise ValueError(f"Expected {len(BOT_PREFIXES)} bot addresses, found {found}")
    return found


def creation_records(addresses):
    def get():
        response = requests.get(BLOCKSCOUT, timeout=60, params=dict(
            module="contract", action="getcontractcreation", contractaddresses=",".join(addresses)))
        response.raise_for_status()
        result = response.json()
        if result.get("message") != "OK" or len(result["result"]) != len(addresses):
            raise ValueError("Incomplete contract-creation response")
        return result
    return cached("raw/bot_creation.json", get)


def main():
    hashes = game_tx_hashes()
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(header, range(START, END + 1)))
        list(pool.map(transaction, hashes))
    creations = creation_records(bot_addresses())["result"]
    for record in creations:
        header(int(record["blockNumber"]))
    cached("raw/price/eth_usd_2018-08-22.json", lambda: requests.get(
        COINBASE, timeout=60, params=dict(start="2018-08-22T05:00:00Z", end="2018-08-22T08:00:00Z",
                                          granularity=3600)).json())
    print(f"Cached {END - START + 1} headers, {len(hashes)} game transactions, "
          f"{len(creations)} bot creation records and ETH-USD candles.")


if __name__ == "__main__":
    main()
