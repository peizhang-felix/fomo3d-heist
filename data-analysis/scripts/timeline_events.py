"""Locate the published event anchors in Blockscout's transaction records and logs."""
EVENTS = {
    "last_buy": "0x7a06d9f11e650fbb2061b320442e26b4a704e1277547e943d73e5b67eb49c349",
    "settlement": "0xa143a1ee36e1065c3388440ef7e7b38ed41925ca4799c8a4d429fa3ee1966012",
    "withdrawal": "0xe08a519c03cb0aed0e04b33104112d65fa1d3a48cd3aeab65f047b2abce9d508",
}
GAME = "0xa62142888aba8370742be823c1782d17a0389da1"


def collect_events(fetch, blocks):
    index = {b["height"]: b for b in blocks}
    rows = []
    fields = {}
    for event, tx_hash in EVENTS.items():
        tx = fetch(f"/transactions/{tx_hash}", f"raw/transactions/{tx_hash}.json")
        height = tx["block_number"]
        if (tx["hash"].lower() != tx_hash or tx["status"] != "ok"
                or tx["timestamp"] != index[height]["timestamp_utc"]
                or tx["to"]["hash"].lower() != GAME):
            raise ValueError(f"Transaction mismatch for {event}")
        logs = fetch(f"/transactions/{tx_hash}/logs", f"raw/logs/{tx_hash}.json")
        if logs["next_page_params"]:
            raise ValueError(f"Additional log pages for {event}")
        decoded = [log["decoded"] for log in logs["items"]
                   if log["address"]["hash"].lower() == GAME and log.get("decoded")]
        signatures = [item["method_call"] for item in decoded]
        for item in decoded:
            name = item["method_call"].split("(")[0]
            fields[name] = {p["name"]: p["value"] for p in item["parameters"]}
        rows.append(dict(event=event, height=height, timestamp_utc=tx["timestamp"],
                         tx_hash=tx_hash, sender=tx["from"]["hash"],
                         method=tx["method"], game_log_signatures=" | ".join(signatures)))
    buy, settle, withdraw = rows
    interval = fetch(
        f"?module=logs&action=getLogs&fromBlock={buy['height']}&toBlock={settle['height']}&address={GAME}",
        "raw/game_logs_buy_to_settlement.json", api="https://eth.blockscout.com/api")
    if (interval["status"] != "1" or len(interval["result"]) >= 1000
            or {log["transactionHash"].lower() for log in interval["result"]}
            != {buy["tx_hash"], settle["tx_hash"]}):
        raise ValueError("Unexpected game contract log history between purchase and settlement")
    winner = fields["onBuyAndDistribute"]["winnerAddr"].lower()
    purchase = fields["onEndTx"]
    affiliate = fields["onAffiliatePayout"]
    payout = fields["onWithdraw"]
    if (purchase["playerAddress"].lower() != winner or int(purchase["keysBought"]) <= 0
            or affiliate["roundID"] != "1" or affiliate["buyerID"] != payout["playerID"]
            or payout["playerAddress"].lower() != winner or withdraw["sender"].lower() != winner
            or buy["sender"].lower() != winner or int(payout["ethOut"]) <= 0
            or int(fields["onBuyAndDistribute"]["amountWon"]) <= 0):
        raise ValueError("Buyer, round, winner or withdrawal mismatch in decoded game logs")
    buy["evidence"] = ("Round 1 buyer " + affiliate["buyerID"] + " received keys; "
                       "no intervening game contract event before settlement.")
    settle["evidence"] = ("onBuyAndDistribute names the buyer as winner; amountWon="
                          + fields["onBuyAndDistribute"]["amountWon"] + " wei.")
    withdraw["evidence"] = ("onWithdraw names the same player and address; ethOut="
                            + payout["ethOut"] + " wei.")
    return rows
