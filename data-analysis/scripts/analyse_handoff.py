"""Derive the real-heist numbers that Coders 1-2 need for the toy re-enactment and the fix.

Run after check_congestion.py, check_published_labels.py and fetch_handoff_inputs.py.
Everything is computed offline from raw/ and data/. Outputs:
  data/handoff_blocks.csv        one row per block: deadline distance, junk calls and cost, the
                                 80% clearing gas price, congestion label, game calls, miner tag
  data/sliding_window_grid.csv   Lotem et al. K-of-N rule replayed on the real labels
  data/late_game_txs.csv         every FoMo3Dlong transaction after the last purchase
  data/attacker_bots.csv         bot contracts deployed by the winner (Torres et al. labels)
  data/mock_base_fees.json       per-block clearing prices for BlockchainMock.setBlocks
  data/handoff_summary.json      the headline numbers quoted in the handoff note
"""
import csv
import gzip
import json
import tarfile
from collections import defaultdict
from datetime import UTC, datetime

from check_congestion import CONTRACT as BOT
from fetch_timeline import END, ROOT, START, write_table
from keccak import selector
from timeline_events import GAME

GWEI, ETH = 10 ** 9, 10 ** 18
GAMMA = 0.8          # share of block capacity (Qin et al. 80% rule; Lotem et al. Def. 1 gamma)
THETA_GWEI = 10      # fee-density threshold: 2x the highest pre-purchase clearing price (5 gwei)
N, K = 12, 6         # window = initial deadline in blocks (Lotem et al. §5); K = N/2
PAPER_CAP = 90_300   # Lotem et al. maximum extension on Ethereum (two weeks of blocks)
FOMO_METHODS = {selector(s): s.split("(")[0] for s in (
    "buyXid(uint256,uint256)", "buyXaddr(address,uint256)", "buyXname(bytes32,uint256)",
    "reLoadXid(uint256,uint256,uint256)", "reLoadXaddr(address,uint256,uint256)",
    "reLoadXname(bytes32,uint256,uint256)", "withdraw()", "registerNameXID(string,uint256,bool)",
    "registerNameXaddr(string,address,bool)", "registerNameXname(string,bytes32,bool)")}
BUY_METHODS = {"buyXid", "buyXaddr", "buyXname", "fallback"}


def load_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def read_csv(name):
    with (ROOT / "data" / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def epoch(iso):
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp())


def receipts(height):
    with gzip.open(ROOT / f"raw/receipts/{height}.json.gz", "rt", encoding="utf-8") as stream:
        return json.load(stream)


def decoded(tx_hash, event):
    for item in load_json(f"raw/logs/{tx_hash}.json")["items"]:
        if item.get("decoded") and item["decoded"]["method_call"].startswith(event + "("):
            return {p["name"]: p["value"] for p in item["decoded"]["parameters"]}
    raise ValueError(f"{event} not found in {tx_hash}")


def topic_names():
    names = {}
    for path in (ROOT / "raw/logs").glob("*.json"):
        for item in json.loads(path.read_text(encoding="utf-8"))["items"]:
            if item.get("decoded"):
                names[item["topics"][0]] = item["decoded"]["method_call"].split("(")[0]
    return names


def pool_tag(header):
    text = bytes.fromhex(header["extraData"][2:]).decode("latin-1")
    return "".join(ch for ch in text if 32 <= ord(ch) < 127).strip()


def clearing_price(block_receipts, limit, share=GAMMA):
    """Highest gas price p such that transactions paying >= p fill share x the gas limit (0 if none)."""
    filled = 0
    for price, gas in sorted(((int(r["effectiveGasPrice"], 16), int(r["gasUsed"], 16))
                              for r in block_receipts), reverse=True):
        filled += gas
        if filled >= share * limit:
            return price
    return 0


def uncongested(calm, start, end, n, k):
    """Lotem et al. Definition 11: some length-n window inside [start, end] has >= k calm blocks."""
    return any(sum(calm[h] for h in range(w, w + n)) >= k for w in range(start, end - n + 2))


def extend(calm, start, end, n, k, cap=PAPER_CAP):
    """Lotem et al. §4.3: push the deadline back one block at a time while the period is congested."""
    initial = end
    while not uncongested(calm, start, end, n, k) and end - initial < cap:
        if end + 1 not in calm:
            return None
        end += 1
    return end


def main():
    blocks = {int(b["height"]): b for b in read_csv("blocks.csv")}
    events = {e["event"]: e for e in read_csv("events.csv")}
    buy, settle, withdraw = (events[k] for k in ("last_buy", "settlement", "withdrawal"))
    buy_h, settle_h = int(buy["height"]), int(settle["height"])
    times = {h: epoch(b["timestamp_utc"]) for h, b in blocks.items()}
    block_time = (times[END] - times[START]) / (END - START)

    # Round end: FoMo3Dlong endRound() adds round_[rID].end * 10**6 to compressedData and buyCore
    # adds now * 10**18, so the settlement event carries both timestamps.
    distribute = decoded(settle["tx_hash"], "onBuyAndDistribute")
    packed = int(distribute["compressedData"])
    deadline, settle_now = (packed // 10 ** 6) % 10 ** 12, packed // 10 ** 18
    if settle_now != times[settle_h] or not times[buy_h] < deadline < times[settle_h]:
        raise ValueError("Decoded round end is inconsistent with the block timestamps")
    purchase = decoded(buy["tx_hash"], "onEndTx")
    prize_wei = int(distribute["amountWon"])
    open_heights = [h for h in range(buy_h + 1, END + 1) if times[h] <= deadline]
    if open_heights != list(range(buy_h + 1, open_heights[-1] + 1)):
        raise ValueError("Expected consecutive blocks between the purchase and the deadline")

    # Stuffing-contract calls, from the Blockscout history already cross-checked with receipts.
    history = [tx for tx in load_json("raw/contract_history.json")["result"] if tx["to"].lower() == BOT]
    junk = defaultdict(list)
    for tx in history:
        junk[int(tx["blockNumber"])].append(tx)

    names = topic_names()
    headers = {h: load_json(f"raw/headers/{h}.json") for h in range(START, END + 1)}
    rows, calm, theta_wei = [], {}, {}
    game_rows = []
    for h in range(START, END + 1):
        block_receipts = receipts(h)
        limit = int(blocks[h]["gas_limit"])
        theta_wei[h] = clearing_price(block_receipts, limit)
        calm[h] = theta_wei[h] <= THETA_GWEI * GWEI
        calls = junk[h]
        fee = sum(int(tx["gasUsed"]) * int(tx["gasPrice"]) for tx in calls)
        game = [r for r in block_receipts if (r["to"] or "").lower() == GAME]
        rows.append(dict(
            height=h, timestamp_utc=blocks[h]["timestamp_utc"], seconds_to_deadline=deadline - times[h],
            gas_used_pct=blocks[h]["gas_used_pct"], clearing_price_80_gwei=round(theta_wei[h] / GWEI, 3),
            congested=int(not calm[h]), stuffing_calls=len(calls),
            stuffing_calls_failed=sum(tx["isError"] == "1" for tx in calls),
            stuffing_gas=sum(int(tx["gasUsed"]) for tx in calls),
            stuffing_gas_pct=round(100 * sum(int(tx["gasUsed"]) for tx in calls) / limit, 3),
            stuffing_gas_price_gwei=" ".join(sorted({f"{int(tx['gasPrice']) / GWEI:.3f}" for tx in calls})),
            stuffing_fee_eth=round(fee / ETH, 6), game_txs=len(game),
            game_txs_failed=sum(r["status"] == "0x0" for r in game),
            miner=headers[h]["miner"], miner_tag=pool_tag(headers[h])))
        if h <= buy_h:
            continue
        for r in game:
            tx = load_json(f"raw/rpc_tx/{r['transactionHash']}.json")
            method = FOMO_METHODS.get(tx["input"][:10], "fallback" if tx["input"] == "0x" else tx["input"][:10])
            logs = [names.get(log["topics"][0], log["topics"][0][:10]) for log in r["logs"]
                    if log["address"].lower() == GAME]
            used, gas_limit, value = int(r["gasUsed"], 16), int(tx["gas"], 16), int(tx["value"], 16)
            if r["status"] == "0x0":
                outcome = "failed: out of gas" if used == gas_limit else "failed: reverted"
            elif "onBuyAndDistribute" in logs:
                outcome = "settled round 1; ETH credited to vault"
            elif "onEndTx" in logs:
                log = next(log for log in r["logs"] if names.get(log["topics"][0]) == "onEndTx")
                compressed_ids = int(log["data"][2:66], 16)
                outcome = f"bought keys in round {compressed_ids // 10 ** 52}"
            elif "onWithdraw" in logs:
                outcome = "withdrawal"
            elif method in BUY_METHODS and value:
                outcome = "no keys; ETH credited to vault"
            else:
                outcome = "other: " + ",".join(logs or ["no game event"])
            game_rows.append(dict(
                height=h, timestamp_utc=blocks[h]["timestamp_utc"], seconds_after_deadline=times[h] - deadline,
                tx_index=int(r["transactionIndex"], 16), tx_hash=r["transactionHash"], sender=r["from"],
                nonce=int(tx["nonce"], 16), method=method, value_eth=value / ETH,
                gas_price_gwei=round(int(r["effectiveGasPrice"], 16) / GWEI, 3), gas_limit=gas_limit,
                gas_used=used, outcome=outcome))
    purchase_gas = sorted(
        int(r["gasUsed"], 16) for h in range(START, buy_h) for r in receipts(h)
        if (r["to"] or "").lower() == GAME and r["status"] == "0x1"
        and any(names.get(log["topics"][0]) == "onEndTx" for log in r["logs"]))
    write_table("handoff_blocks.csv", rows)
    write_table("late_game_txs.csv", game_rows)

    # Sliding-window replay. Period = blocks after the last purchase up to the real deadline.
    start, end = open_heights[0], open_heights[-1]
    grid = []
    for theta in (5, 10, 15, 20, 25, 50, 100, 200, 500):
        for share in (0.5, GAMMA):
            labels = {h: clearing_price(receipts(h), int(blocks[h]["gas_limit"]), share) <= theta * GWEI
                      for h in range(START, END + 1)}
            for n, k in [(N, k) for k in range(1, N + 1)] + [(6, 3), (24, 12)]:
                if (theta, share) != (THETA_GWEI, GAMMA) and (n, k) != (N, K):
                    continue
                new_end = extend(labels, start, end, n, k)
                grid.append(dict(
                    theta_gwei=theta, gamma=share, n=n, k=k,
                    jam_blocks_congested=sum(not labels[h] for h in range(start, end + 1) if junk[h]),
                    other_blocks_congested=sum(not labels[h] for h in labels if not junk[h]),
                    calm_blocks_before_deadline=sum(labels[h] for h in range(start, end + 1)),
                    extended=int(new_end is not None and new_end > end),
                    new_deadline_block="" if new_end is None else new_end,
                    extra_blocks="" if new_end is None else new_end - end,
                    extra_seconds="" if new_end is None else times[new_end] - times[end]))
    write_table("sliding_window_grid.csv", grid)
    main_end = extend(calm, start, end, N, K)
    extension_txs = [g for g in game_rows if end < g["height"] <= main_end and g["method"] in BUY_METHODS]
    enough_gas = [g for g in extension_txs if g["gas_limit"] > purchase_gas[-1]]

    # Cost. Fees are gas used x gas price; USD uses the Coinbase 06:00-07:00 UTC hourly close.
    jam = [h for h in range(start, end + 1) if junk[h]]
    jam_fee = sum(int(tx["gasUsed"]) * int(tx["gasPrice"]) for h in jam for tx in junk[h])
    after_fee = sum(int(tx["gasUsed"]) * int(tx["gasPrice"]) for h in junk if h > end for tx in junk[h])
    buy_tx = load_json(f"raw/transactions/{buy['tx_hash']}.json")
    candle = next(c for c in load_json("raw/price/eth_usd_2018-08-22.json") if c[0] == 1534917600)
    usd = candle[4]
    per_block = [sum(int(tx["gasUsed"]) * int(tx["gasPrice"]) for tx in junk[h]) for h in jam]
    gas_limit_mean = sum(int(blocks[h]["gas_limit"]) for h in jam) / len(jam)
    costs = {"observed_mean": sum(per_block) / len(per_block), "observed_peak": max(per_block),
             "theta_floor": GAMMA * gas_limit_mean * THETA_GWEI * GWEI}
    hold = (N - K + 1) / N
    break_even = {name: dict(cost_per_block_eth=round(c / ETH, 4),
                             sliding_window_cap_blocks=round(prize_wei / (hold * c)),
                             sliding_window_cap_hours=round(prize_wei / (hold * c) * block_time / 3600, 1),
                             paper_cap_attack_cost_eth=round(PAPER_CAP * hold * c / ETH),
                             longer_timer_blocks=round(prize_wei / c),
                             longer_timer_hours=round(prize_wei / c * block_time / 3600, 1))
                  for name, c in costs.items()}

    # Bots deployed by the winner, with Torres et al. labelled activity.
    creations = {r["contractAddress"].lower(): r for r in load_json("raw/bot_creation.json")["result"]}
    jam_senders = {tx["from"].lower() for h in jam for tx in junk[h]}
    with tarfile.open(ROOT / "raw/published/suppression_results.tar.xz", "r:xz") as tar:
        labelled = [json.loads(line) for line in tar.extractfile("suppression_results.json")]
    bot_rows = []
    for address, record in sorted(creations.items(), key=lambda item: int(item[1]["blockNumber"])):
        if record["contractCreator"].lower() != buy["sender"].lower():
            raise ValueError(f"{address} was not deployed by the winner")
        mine = [r for r in labelled if r["bot_address"].lower() == address]
        txs = [tx for r in mine for tx in r["transactions"]]
        created = int(load_json(f"raw/headers/{record['blockNumber']}.json")["timestamp"], 16)
        stamp = lambda t: datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%d %H:%M")
        bot_rows.append(dict(
            bot=address, creator=record["contractCreator"], creation_block=record["blockNumber"],
            created_utc=stamp(created), creation_tx=record["txHash"],
            games=" ".join(f"{name}:{sum(r['suppressed_contract_name'] == name for r in mine)}"
                           for name in sorted({r["suppressed_contract_name"] for r in mine})),
            fomo3d_round1_blocks=sum(r["suppressed_contract_address"].lower() == GAME for r in mine),
            strategy="/".join(sorted({r["suppression_type"] for r in mine})),
            first_labelled_utc=stamp(min(r["block_timestamp"] for r in mine)),
            last_labelled_utc=stamp(max(r["block_timestamp"] for r in mine)),
            labelled_blocks=len(mine), labelled_txs=len(txs),
            labelled_fee_eth=round(sum(tx["gasUsed"] * tx["gasPrice"] for tx in txs) / ETH, 4),
            senders=len({tx["from"].lower() for tx in txs}),
            senders_shared_with_round1_jam=len({tx["from"].lower() for tx in txs} & jam_senders)))
    write_table("attacker_bots.csv", bot_rows)
    campaign_fee = sum(r["labelled_fee_eth"] for r in bot_rows)

    # Bot bytecode: which external getters it calls and whether it can execute INVALID (assert).
    code = bytes.fromhex(creations[BOT]["creationBytecode"][2:])
    opcodes, push4, i = defaultdict(int), set(), 0
    while i < len(code):
        op = code[i]
        if 0x60 <= op <= 0x7F:
            if op == 0x63:
                push4.add("0x" + code[i + 1:i + 5].hex())
            i += op - 0x5E
        else:
            opcodes[op] += 1
            i += 1
    getters = {selector(s): s for s in ("getCurrentRoundInfo()", "getTimeLeft()",
                                        "getPlayerInfoByAddress(address)")}

    json.dump(dict(BlockchainMock_setBlocks_note=(
        "Clearing price at which transactions paying at least this price fill 80% of the block gas "
        f"limit, in wei, for blocks {START}-{END}. Congested iff value > maximumBaseFee "
        f"({THETA_GWEI} gwei = {THETA_GWEI * GWEI} wei)."),
        first_block=START, maximumBaseFee_wei=THETA_GWEI * GWEI,
        fees_wei=[theta_wei[h] for h in range(START, END + 1)]),
        (ROOT / "data/mock_base_fees.json").open("w", encoding="utf-8"), indent=1)

    late = [g for g in game_rows if g["seconds_after_deadline"] > 0 and g["method"] in BUY_METHODS]
    first_round2 = next((g for g in game_rows if g["outcome"] == "bought keys in round 2"), None)
    parked = [g for g in late if g["outcome"] == "no keys; ETH credited to vault"]
    early_fail = [g for g in game_rows if g["seconds_after_deadline"] <= 0]
    retry = next(g for g in game_rows if g["tx_hash"].lower() == settle["tx_hash"].lower())
    summary = dict(
        deadline_unix=deadline, deadline_utc=datetime.fromtimestamp(deadline, UTC).isoformat(),
        last_purchase=dict(height=buy_h, unix=times[buy_h], seconds_left_after_purchase=deadline - times[buy_h],
                           keys_bought=int(purchase["keysBought"]) / ETH, eth_in=int(purchase["ethIn"]) / ETH,
                           gas_price_gwei=int(buy_tx["gas_price"]) / GWEI, tx_fee_eth=int(buy_tx["fee"]["value"]) / ETH),
        blocks_after_purchase_before_deadline=len(open_heights), first_open_block=start, last_open_block=end,
        jam_blocks=jam, jam_block_count=len(jam), jam_calls=sum(len(junk[h]) for h in jam),
        jam_calls_failed=sum(tx["isError"] == "1" for h in jam for tx in junk[h]),
        jam_calls_gas_used_equals_limit=all(tx["gas"] == tx["gasUsed"] for h in jam for tx in junk[h]),
        jam_senders=len(jam_senders),
        jam_miners=sorted({(headers[h]["miner"].lower(), pool_tag(headers[h])) for h in jam}),
        jam_distinct_miner_addresses=len({headers[h]["miner"].lower() for h in jam}),
        jam_tx_positions=[sorted(int(tx["transactionIndex"]) for tx in junk[h]) for h in jam], jam_gas_limits=sorted({int(tx["gas"]) for h in jam for tx in junk[h]}),
        jam_gas_price_steps_gwei=sorted({round(int(tx["gasPrice"]) / GWEI) for h in jam for tx in junk[h]}),
        calls_after_deadline=sum(len(junk[h]) for h in junk if h > end),
        gas_per_call_after_deadline=sorted({int(tx["gasUsed"]) for h in junk if h > end for tx in junk[h]}),
        mean_block_time_s=round(block_time, 2), mean_gas_limit_jam=round(gas_limit_mean),
        cost=dict(jam_fee_eth=jam_fee / ETH, after_deadline_calls_fee_eth=after_fee / ETH,
                  eth_usd=usd, eth_usd_source="Coinbase ETH-USD 1h candle 06:00-07:00 UTC 22 Aug 2018 (close)",
                  jam_fee_usd=jam_fee / ETH * usd, prize_eth=prize_wei / ETH, prize_usd=prize_wei / ETH * usd,
                  prize_to_jam_cost=prize_wei / jam_fee, per_block_fee_eth=[round(f / ETH, 4) for f in per_block],
                  campaign_labelled_fee_eth=campaign_fee),
        congestion_rule=dict(theta_gwei=THETA_GWEI, gamma=GAMMA,
                             pre_purchase_max_clearing_gwei=max(theta_wei[h] for h in range(START, buy_h + 1)) / GWEI,
                             post_jam_max_clearing_gwei=max(theta_wei[h] for h in range(settle_h + 1, END + 1)) / GWEI,
                             blocks_at_least_94pct_full=sum(float(blocks[h]["gas_used_pct"]) >= 94 for h in blocks),
                             congested_blocks=[h for h in calm if not calm[h]]),
        sliding_window=dict(n=N, k=K, period_start=start, initial_deadline_block=end,
                            extended_deadline_block=main_end, extra_blocks=main_end - end,
                            extra_seconds=times[main_end] - times[end],
                            buy_txs_inside_extension=len(extension_txs),
                            buy_txs_inside_extension_with_enough_gas=len(enough_gas),
                            first_buy_with_enough_gas=enough_gas[0] if enough_gas else None,
                            break_even=break_even),
        earlier_round1_purchases=dict(count=len(purchase_gas), gas_used_min=purchase_gas[0],
                                      gas_used_median=purchase_gas[len(purchase_gas) // 2],
                                      gas_used_max=purchase_gas[-1]),
        game_txs_before_deadline=early_fail,
        settlement_retry=retry,
        late_buys=dict(count=len(late), parked_in_vault=len(parked),
                       parked_eth=sum(g["value_eth"] for g in parked),
                       max_gas_price_gwei=max(g["gas_price_gwei"] for g in late),
                       within_60_s=sum(g["seconds_after_deadline"] <= 60 for g in late),
                       first_round2_purchase=first_round2),
        bot_bytecode=dict(bytes=len(code), invalid_opcodes=opcodes[0xFE], timestamp_opcodes=opcodes[0x42],
                          fomo_getters_called=[getters[s] for s in sorted(push4) if s in getters]),
        attacker_bots=[dict(bot=r["bot"], created_utc=r["created_utc"]) for r in bot_rows],
    )
    (ROOT / "data/handoff_summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    print(json.dumps(summary, indent=1, default=str))


if __name__ == "__main__":
    main()
