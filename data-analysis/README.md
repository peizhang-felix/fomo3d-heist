# Fomo3D round one · congestion evidence

On 22 August 2018 the winning key purchase landed at 06:48:22 UTC in block 6,191,896. A different player's transaction triggered settlement at 06:51:17 in block 6,191,909. The winner withdrew at 07:04:12 in block 6,191,962.

The purchase-to-settlement interval spans **13 block heights and 175 seconds**. The purchase-to-withdrawal interval spans **66 block heights and 950 seconds**. Each height difference subtracts the starting height from the ending height. Settlement time refers to the block containing the distribution event.

## Transaction-level findings

**Eleven consecutive blocks, 6,191,898 through 6,191,908 inclusive, met the gas concentration rule.** We scanned all 91 blocks, summed receipt gas by direct recipient, and divided by the block gas limit. Following Qin et al., the same address must exceed 80% in each of at least five consecutive blocks. The calculation uses integer gas values prior to rounding for display. Only the contract identified by Solmaz qualified. Repeating the calculation by transaction sender yielded zero qualifying runs. During the detected run, 32 calls from 13 distinct sender addresses went to that contract. Receipt gas includes the work of failed transactions and their internal calls.

**Cross-check.** We reapplied the transaction-cluster and neighboring-block filters in Torres et al. §4.4 to the historical recipient. We joined all 51 direct calls in the 91-block window to their original transaction gas limits. The local filters selected the same 11 blocks. For the full detector comparison, we used the authors’ published suppression labels, matching all 32 hashes and gas values for the run to our receipts. This distinguishes the steps run locally from the authors’ execution-trace classification. These data measure included transactions. Estimating individual players’ waiting times would require historical mempool observations.

- `data/congestion_by_block.csv` contains the gas numerators, denominators, leading addresses and run flags across the entire window. `known_contract_pct` is a percentage rounded to three decimals; the largest value displays as 100.000% and its underlying fraction is 8,000,000 / 8,000,029.
- `data/receiver_cluster_check.csv` records the local Torres transaction-cluster and adjacency filters by block. `data/published_label_check.csv` compares the 91 block labels and lists the matched hashes.
- `figures/congestion_evidence.png` is the report figure. `raw/receipts/` contains receipt snapshots and `raw/contract_history.json` contains the transaction history used for the gas-limit checks. In the Teams ZIP, the latter includes the identifiers, recipient, gas limit and gas used needed to rerun the calculation.

The group’s contribution is the receipt-level comparison, boundary checks and reconciliation of the 11, 13 and 66 measurements. The Torres dataset already includes this episode. [Qin, Zhou and Gervais, Appendix A-B](https://arxiv.org/pdf/2101.05511) · [Torres, Camino and State, §4.4](https://www.usenix.org/system/files/sec21-torres.pdf) · [Pinned author dataset](https://github.com/christoftorres/Frontrunner-Jones/blob/84e98dae4ab37fad7629433fe3ad41967152431f/data/suppression_results.tar.xz).

## Data and evidence

- `data/blocks.csv` contains one row per mainnet block from 6,191,880 through 6,191,970 inclusive, from 06:44:39 to 07:06:01 UTC. Blockscout reports 9,617 transactions in these 91 blocks combined. The gas utilization column is 100 × gas used / gas limit.
- `data/events.csv` records the three transaction hashes, heights, UTC times, callers, methods, decoded game events and evidence for each identification.
- `raw/blocks/` holds the original block-summary responses. `raw/transactions/` and `raw/logs/` hold the three transaction records and their event logs. `raw/game_logs_buy_to_settlement.json` holds the inclusive interval query for the FoMo3Dlong contract. It contains three logs across just the purchase and settlement transactions.
- `figures/timeline.png` shows gas utilization across the complete window. For example, the first block after the winning purchase used 45.67% of its gas limit. Each point includes gas consumed by every sender.

The purchase recorded positive keys and round 1 buyer ID 21803. Settlement named that buyer's address as the winner. The withdrawal event recorded the same player ID and address. The settlement prize and the later withdrawal are distinct amounts, preserved in wei in the event table.

## Reproduce

Using Python 3.12 with requests and matplotlib, run these commands from the project folder. The fetchers use cached raw responses. The repository includes the chain snapshots. For the published-label check, the download option retrieves the authors’ archive from the pinned release on first use and verifies its SHA-256. The workspace already includes this cache.

```powershell
python scripts/fetch_timeline.py
python scripts/verify_timeline.py
python scripts/plot_timeline.py
python scripts/check_congestion.py
python scripts/check_receiver_clusters.py
python scripts/check_published_labels.py --download
python scripts/plot_congestion.py
```

The extraction checks the event fields against each other and the intervening contract logs. The separate verifier checks all 91 heights, timestamps, utilization values, 90 parent-hash links, and the transaction records against the CSVs.

## Coder 1–2 handoff

The handoff note gave Coders 1–2 the real values for the toy chain, the attack demo and the sliding-window fix. The round deadline, 06:51:16 UTC, is decoded from the settlement event. Twelve blocks fall between the last purchase and that deadline, and 11 of them were stuffed. Each figure in the note is recorded in `data/handoff_summary.json`.

- `data/handoff_blocks.csv`: per block, seconds to the deadline, stuffing calls, gas, price and fee, the 80% clearing gas price, the congestion label, game calls, and the miner with its extraData tag.
- `data/sliding_window_grid.csv`: Lotem et al.'s Definition 11 and one-block extension, replayed on the real labels for every threshold and K-of-N variant.
- `data/mock_base_fees.json`: the clearing-price series for `BlockchainMock.setBlocks`.
- `data/late_game_txs.csv`: every FoMo3Dlong call after the purchase. `data/attacker_bots.csv`: the three bots the winner deployed, with Torres et al.'s labelled activity.

```powershell
python scripts/check_published_labels.py --download
python scripts/fetch_handoff_inputs.py
python scripts/analyse_handoff.py
python scripts/build_handoff.py
```

`fetch_handoff_inputs.py` caches PublicNode headers and game transactions, Blockscout contract-creation records and Coinbase ETH-USD candles under `raw/`. `keccak.py` derives the function selectors used to label calls and to inspect the bot bytecode.

The event identifiers were taken from the 2018 investigation and checked against Blockscout Ethereum mainnet records. [Solmaz's account](https://solmaz.io/2018/10/18/anatomy-block-stuffing/) · [Last purchase](https://eth.blockscout.com/tx/0x7a06d9f11e650fbb2061b320442e26b4a704e1277547e943d73e5b67eb49c349) · [Settlement](https://eth.blockscout.com/tx/0xa143a1ee36e1065c3388440ef7e7b38ed41925ca4799c8a4d429fa3ee1966012) · [Withdrawal](https://eth.blockscout.com/tx/0xe08a519c03cb0aed0e04b33104112d65fa1d3a48cd3aeab65f047b2abce9d508)
