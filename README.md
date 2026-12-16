# Fomo3D heist: attack demo and sliding-window defence

COMP0163 group coursework, Track 2. A toy reproduction of the block-stuffing
attack that won Fomo3D round 1 on 22 August 2018, and a test of the
sliding-window defence of Lotem, Azouvi, McCorry and Zohar (arXiv 2201.09009).
Everything runs on a local Hardhat chain.

- **Attack:** the attacker buys the last key, then fills every block with junk
  until the deadline passes, so no one else can buy.
- **Defence:** if too many blocks before the deadline were congested, the
  deadline is pushed later, one block at a time.
- **What we tested:** 22 scenarios in seven parts, A to G (see the results
  overview below).

## Results at a glance

| Question | Answer | Evidence |
|---|---|---|
| How cheap is the attack? | **19.258 ETH** of junk wins a **10,469.646 ETH** prize: **544x** the cost (real 2018: 539x) | Part A, test "attack" |
| Does the sliding window stop it? | **Yes.** On the real 2018 fees the deadline moves **+7 blocks** and the waiting player wins | Part B, tests 1 and 2 |
| Can the attacker hide the jam? | **Yes**, by pricing junk just under THETA (9 gwei), but only while players pay less than the junk | Part C, tests T1 and T2 |
| Which THETA works on today's chain? | A THETA set **relative to the base fee before the attack**: works up to **1.5x**, fails from **2x** (1.6x is borderline) | Part E, tests B1-B3 |
| Is it only a Fomo3D problem? | **No.** The same bot lets a **0.1 ETH** bid beat a **50 ETH** bid in an auction | Part D, tests A1 and A2 |
| How long must the cap be? | Jamming stops paying after **10.6 h to 40.5 h**, so we chose a cap of **48 h** | Part F, test F1 |
| Does the defence need a trusted oracle? | **No**, if each block's base fee is recorded on-chain and a missing block counts as congested | Part G, tests G2-G4 |

## Run it

Needs Node.js 18 or later.

```
npm install
npm test
```

`npm test` runs in two parts:

| Part | Chain | Tests | Expected |
|---|---|---|---|
| 1 of 2 | Berlin rules: one gas price, as in 2018 | `test/` (parts A, B, C, D, F) | **15 passing** |
| 2 of 2 | EIP-1559 rules: base fee + tip, as today | `test-eip1559/` (parts E and G) | **7 passing** |

Each test prints a one-line result (for example `→ Result: ATTACKER WINS`)
and, where useful, a table of the numbers behind it.

## Key terms

| Term | Meaning |
|---|---|
| **b** | The block of the attacker's last purchase. Blocks after it are b+1, b+2, ... |
| **THETA** | The fee level above which a block counts as congested (10 gwei unless stated) |
| **Calm block** | A block whose fee is at or below THETA |
| **N** | The window: the 12 blocks ending at the deadline |
| **K** | Calm blocks needed in the window for the round to end (6) |
| **CAP** | The most blocks the deadline can move (20 in the tests) |
| **Calm X of 12 (need 6)** | X of the 12 window blocks were calm. With 6 or more the deadline stays; with fewer it moves one block later |
| **Keeper** | Anyone who calls `record()` to store the current block's base fee (part G) |

## Results overview: all 22 tests

| Part | Test | Setup | Result |
|---|---|---|---|
| A. Attack | control | No junk; a player buys after the attacker | **Player wins** |
| | attack | 11 jammed blocks at 11-501 gwei; player pays 5 gwei | **Attacker wins** 10,469.646 ETH for 19.258 ETH (544x) |
| | limit | Same jam; a rival pays 5,560 gwei in the 9th junk block | **Jam broken**: the rival leads, the bot stops |
| B. Defence | 1 | Real 2018 fees of the 20 blocks after the purchase | **Deadline +7 blocks** (b+12 → b+19) |
| | 1b | A purchase in b+14, after the original deadline | **Accepted** |
| | 2 | Full 11-block jam against the protected game | **Player wins**, paid 10,469.651 ETH |
| | 3 | Every block congested, forever | **Cap holds** at +20 blocks; the round can end |
| | 4 | No attack, calm blocks | **Deadline stays** |
| | 5 | Real 2018 fees, THETA 25 gwei | **Defence fails**: the jam looks calm |
| | 6 | K = 7 instead of 6 | **Deadline +8 blocks** |
| C. Threshold | T1 | Junk at 9 gwei (under THETA); player pays 5 gwei | **Attacker wins**: the jam looks calm |
| | T2 | Same junk; player pays 10 gwei | **Player leads**: outbids the junk |
| D. Auction | A1 | `TimedAuction`: bot bids 0.1 ETH, honest 50 ETH bid waits | **Attacker wins** for 19.752 ETH of junk |
| | A2 | Same attack on `TimedAuctionSW` | **Player wins**: the 50 ETH bid is accepted |
| E. EIP-1559 | B1 | THETA fixed at 10 gwei | **Attacker wins**: 10 of 12 calm |
| | B2 | THETA = 1.2x the base fee before the attack (4.7 gwei) | **Player wins**: 3 of 12 calm |
| | B3 | THETA from 1.1x to 2.5x the base fee before the attack | Works up to **1.5x**, fails from **2x**; 1.6x borderline |
| F. Cap | F1 | Jam until the cap: 11 real blocks + 20 at 501 gwei | **Attacker wins** 10,469.646 ETH for 97.414 ETH (107x) |
| G. On-chain fee record | G1 | `BaseFeeAccumulator.record()` called twice in one block | Stores the base fee once; **43,459 gas**; an unrecorded block counts as congested |
| | G2 | The B2 heist with the accumulator instead of the mock; the keeper's `record()` gets into every block | Recorded fees equal the chain's; 3 of 12 calm; **player wins** |
| | G3 | The junk fills the whole block and outbids the keeper, so no jammed block is recorded | 1 of 12 calm; **deadline moves, player wins** |
| | G4 | Same suppression, but with the mock, which reads a missing block as calm | 12 of 12 calm; **attacker wins** |

## Findings

All figures are drawn from the numbers printed by `npm test`. Orange marks
the attacker or a congested block; blue marks the player or a calm block.

### Finding 1. The attack is very cheap compared with the prize

The attacker only has to keep every other buyer out until the deadline. In
the toy run, 11 jammed blocks cost 19.258 ETH and won a 10,469.646 ETH pot.

**Table 1. The jam, block by block (part A, test "attack")**

| Block | Blocks to deadline | Junk calls | Block full | Gas price (gwei) | Fee (ETH) |
|---|---:|---:|---:|---:|---:|
| b+2 | 10 | 3 | 97.5% | 11 | 0.086 |
| b+3 | 9 | 3 | 97.5% | 11 | 0.086 |
| b+4 | 8 | 3 | 97.5% | 21 | 0.164 |
| b+5 | 7 | 3 | 97.5% | 21 | 0.164 |
| b+6 | 6 | 3 | 97.5% | 21 | 0.164 |
| b+7 | 5 | 3 | 97.5% | 190 | 1.482 |
| b+8 | 4 | 3 | 97.5% | 190 | 1.482 |
| b+9 | 3 | 3 | 97.5% | 501 | 3.908 |
| b+10 | 2 | 3 | 97.5% | 501 | 3.908 |
| b+11 | 1 | 3 | 97.5% | 501 | 3.908 |
| b+12 | 0 | 3 | 97.5% | 501 | 3.908 |
| **Total** | | **33** | | | **19.258** |

![Bar chart of the junk gas price per jammed block, rising from 11 to 501 gwei, and a line chart of the total jam cost rising to 19.258 ETH.](figures/fig1_attack_jam.png)

*Figure 1. (a) Junk gas price per jammed block. (b) Total jam cost after each block.*

**Table 2. Cost against prize**

| | Toy chain | Real 2018 |
|---|---:|---:|
| Jam cost | 19.258 ETH | 19.434 ETH |
| Prize | 10,469.646 ETH | 10,469.640 ETH |
| **Prize / cost** | **544x** | **539x** |

![Grouped bar chart on a log scale: jam cost about 19 ETH and prize about 10,470 ETH, for the toy chain and real 2018.](figures/fig2_cost_vs_prize.png)

*Figure 2. Jam cost and prize, toy chain and real 2018 (log scale: each grid line is 10x).*

**What it shows:** the toy chain reproduces the real attack closely. The
prize is more than 500 times the cost, so the attack is very profitable.
The jam is not unbreakable: one buyer paying more than the junk (5,560 gwei)
gets in and the bot stops (test "limit").

### Finding 2. The sliding window stops the real attack

The defence looks at the 12 blocks ending at the deadline. On the real 2018
fees almost all of them are congested, so the deadline keeps moving until
the window holds 6 calm blocks.

**Table 3. The window at the original and the new deadline (THETA = 10 gwei)**

| Deadline | Window | Calm blocks | Decision |
|---|---|---:|---|
| Original: end of b+12 | b+1 to b+12 | 1 of 12 | Fewer than 6: the deadline moves |
| New: end of b+19 (+7) | b+8 to b+19 | 6 of 12 | 6 reached: the round ends |

![The 20 blocks after the purchase coloured congested or calm, with the 12-block window at the original deadline b+12 and at the new deadline b+19.](figures/fig3_defence_window.png)

*Figure 3. Real 2018 fee per block and the sliding window (part B, test 1). Fees are shown rounded.*

**What it shows:** the defence gives 7 extra blocks, the same as the replay
on the real chain (test 1). That is enough for the waiting player's purchase
to get in after the jam and win the pot (test 2). Without an attack the
deadline does not move (test 4), and if every block stayed congested the cap
would still end the round (test 3).

### Finding 3. The defence is only as good as THETA

**Table 4. When THETA lets the jam through, and when it does not**

| Test | Junk price | THETA | Player pays | What the defence sees | Outcome |
|---|---:|---:|---:|---|---|
| 5 | 11-501 gwei (2018 prices, rounded) | 25 gwei | (no player) | The early junk (11-21 gwei) looks calm | Deadline stays: defence fails |
| T1 | 9 gwei | 10 gwei | 5 gwei | Every jammed block looks calm | Attacker wins |
| T2 | 9 gwei | 10 gwei | 10 gwei | The player outbids the junk and gets in first | Player leads |

**What it shows:** if THETA is too high, part of the jam looks calm (test 5).
THETA is public, so an attacker can price all the junk just under it and the
jam is never seen (T1). This only works while the junk still outbids the
players (T2); real buyers at the end of round 1 paid a median of 35 gwei,
far above 9 gwei.

### Finding 4. THETA should follow the normal fee level, not be a fixed number

On today's EIP-1559 chain every full block raises the base fee by about 12%,
whatever the junk pays. The base fee was about 3.9 gwei before the attack
(the value THETA is set from in B2 and B3), 4.0 gwei in the first blocks of
the window, and 12.2 gwei by the end of the jam.

**Table 5. Base fee per block (gwei) and how two THETAs read it (tests B1, B2)**

| Block | b+1 | b+2 | b+3 | b+4 | b+5 | b+6 | b+7 | b+8 | b+9 | b+10 | b+11 | b+12 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Base fee | 4.0 | 4.0 | 4.4 | 5.0 | 5.6 | 6.2 | 7.0 | 7.8 | 8.7 | 9.7 | 10.9 | 12.2 |
| B1: THETA 10.0 | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| B2: THETA 4.7 | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |

✓ calm, ✗ congested. B1: 10 of 12 calm, so the deadline stays and the
attacker wins. B2: 3 of 12 calm, so the deadline moves and the player wins.

![Line chart of the base fee rising from 4.0 to 12.2 gwei across the jam, crossing THETA 4.7 gwei early and THETA 10 gwei late.](figures/fig4_basefee_theta.png)

*Figure 4. EIP-1559 base fee during the jam, with a fixed THETA (B1) and a relative THETA (B2).*

**Table 6. THETA range (test B3)**

| THETA / base fee before the attack | Calm blocks (need 6) | Winner |
|---:|---:|---|
| 1.1x | 2 | Player |
| 1.2x | 3 | Player |
| 1.5x | 5 | Player |
| 1.6x | 5 | Player (borderline) |
| 2x | 7 | Attacker |
| 2.5x | 9 | Attacker |

![Bar chart of calm blocks for each THETA multiple, with the K = 6 line: blue bars below it (player wins) up to 1.6x, orange bars above it (attacker wins) from 2x.](figures/fig5_theta_range.png)

*Figure 5. Calm blocks seen by the defence for each THETA (test B3).*

**What it shows:** a fixed THETA of 10 gwei is crossed too late (B1). A
THETA set just above the fee before the attack catches the jam (B2). This
worked from 1.1 to 1.5 times that fee and failed from 2 times. 1.6 times is
borderline: one block's base fee was just 0.1% above THETA. The exact
boundary also depends on our setup (an 11-block jam, N = 12, K = 6, 97.5%
full blocks).

### Finding 5. The problem is not specific to Fomo3D

Any contract where the last or highest participant at a deadline wins is
exposed. We ran the same bot, unchanged, against a timed auction.

**Table 7. The auction attack (test A1)**

| | ETH |
|---|---:|
| Winning bid (bot) | 0.100 |
| Honest bid kept out | 50.000 |
| Saved by the bot | 49.900 |
| Jam cost (2018 prices, rounded: 11-501 gwei) | 19.752 |

![Horizontal bars: winning bid 0.1 ETH, jam cost 19.752 ETH, honest bid 50 ETH.](figures/fig6_auction.png)

*Figure 6. Test A1: a 0.1 ETH bid beats a 50 ETH bid.*

**What it shows:** on the plain auction the 0.1 ETH bid wins (A1). With the
same sliding window, `TimedAuctionSW`, the deadline moves and the 50 ETH bid
is accepted (A2).

### Finding 6. The cap is needed, but a short cap only raises the price of the attack

Without a cap, an endless jam would keep the round open forever (test 3).
With CAP = 20 blocks, the attacker simply jams until the cap and still wins.

**Table 8. Jamming until the cap (test F1)**

| | Value |
|---|---:|
| Jammed blocks | 31 (11 real + CAP 20) |
| Jam cost, first 11 blocks | 19.258 ETH |
| Jam cost, all 31 blocks | 97.414 ETH |
| Prize | 10,469.646 ETH |
| **Prize / cost** | **107x** |
| Cost per extra block at 501 gwei | 3.908 ETH |

**Table 9. How long the jam lasts before it costs more than the prize**

| Case | Cost per block | Blocks | Hours |
|---|---:|---:|---:|
| Every block at the peak price (501 gwei) | 3.908 ETH | 2,675 | 10.6 |
| Every block at the mean junk price (224.5 gwei) | 1.751 ETH | 5,970 | 23.6 |
| 7 of 12 blocks at the mean junk price | 1.021 ETH | 10,233 | 40.5 |

Hours use the real mean block time during the jam, 14.24 s. The mean junk
price is the mean of the 11 jam prices used in the tests (11, 11, 21, 21, 21,
190, 190, 501, 501, 501, 501 gwei). Each case starts after the 11-block jam
(19.258 ETH) and counts the extra blocks until the total passes the prize.

![Three lines of total jam cost over hours, crossing the prize line at 10.6, 23.6 and 40.5 hours, with the 48-hour cap marked.](figures/fig7_cap_length.png)

*Figure 7. Jam cost over time against the prize.*

**What it shows:** the cheaper the junk, the longer the attacker can jam
before it stops paying. The attacker only needs 7 of every 12 blocks
congested to keep the deadline moving, so at the mean price the lower bound
is about 40 h. This is why we chose a cap of 48 h. The cap must be measured
in hours, not blocks.

### Finding 7. The fee record can live on-chain, if a missing block counts as congested

Parts B to F trust a mock oracle. Part G replaces it with
`BaseFeeAccumulator`: anyone calls `record()` once per block and the contract
stores that block's base fee.

| Test | Keeper | Oracle | Calm blocks of 12 | Winner |
|---|---|---|---|---|
| G2 | Gets into every block | Accumulator | 3 | Player |
| G3 | Kept out of all 11 jammed blocks | Accumulator (missing = congested) | 1 | Player |
| G4 | Never updates | Mock (missing = calm) | 12 | Attacker |

| Measured cost | Value |
|---|---|
| First `record()` in a block | 43,459 gas |
| Recording every block for a day (7,200 blocks at 10 gwei) | about 3.13 ETH |
| Reading a full 12-block window with two extension steps | about 50,900 gas |

**What it shows:** the recorded fees are the chain's own, so no trusted party
is needed. The rule for a missing block decides the outcome when the keeper
is suppressed: read as congested, the deadline moves and the player wins;
read as calm, the attacker wins. The price is that someone must call `record()` in every
block (about 3.13 ETH a day at 10 gwei); if nobody does, every block counts
as congested and every round runs to the cap. Anyone able to keep the keeper
out can also extend the deadline. In G2 the base fee took several blocks to
fall back after the jam, so the player's own round ran 2 blocks longer: a
small false alarm.

## Limits of this simulation

The results hold for the toy model below; the report should not claim more.

| Limit | What it means |
|---|---|
| **The oracle is trusted in parts B to F** | The mock receives the true fee of every block and its update always gets in. Part G replaces it with `BaseFeeAccumulator`, which records the base fee on-chain and treats an unrecorded block as congested. That removes the trust, at a cost of 43,459 gas per block, and lets anyone who can keep the keeper out extend the deadline |
| **The attacker adapts in three ways only** | Pricing junk under THETA (T1), jamming until the cap (F1) and keeping the fee recorder out of the jammed blocks (G3). Raising the fee before buying, or feeding a trusted oracle false values, is not tested |
| **No normal traffic on the Berlin chain** | False alarms (a busy but honest period that extends the deadline) are not measured |
| **The EIP-1559 chain is simplified** | 8,000,000-gas blocks, perfectly level traffic, one jam length, and THETA set once outside the contract |
| **The cost of the defence is only partly measured** | Part G measures the gas: 43,459 per `record()` (about 3.13 ETH a day to record every block at 10 gwei) and about 50,900 to read a 12-block window. How often honest rounds are delayed is not measured; G2 shows one case, where the player's own round after the jam ran 2 blocks longer |

## The defence in one paragraph

A block is *congested* if its fee signal is above `THETA` (10 gwei). When the
deadline block has been mined, the contract looks at the `N` (12) blocks
ending at the deadline. If fewer than `K` (6) of them are calm, the deadline
moves one block later and the check repeats. It stops when the window holds
`K` calm blocks or the deadline has moved `CAP` (20) blocks. `K` counts calm
blocks, as in Definition 11 of the paper; the authors' repository counts
congested blocks (`k = N - K + 1 = 7`). `endRound()` rejects a round with no
buyer, so the pot is never sent to address(0).

## Where the numbers come from

Coder 3's on-chain data for mainnet blocks 6,191,880 to 6,191,970. The scripts and data behind these numbers are in `data-analysis/` (see its own README).

| Quantity | Real | Toy |
|---|---|---|
| Blocks between last purchase and deadline | 12 | 12 |
| Consecutive stuffed blocks | 11 | 11 |
| Block gas limit | about 8,000,000 | 8,000,000 |
| Junk share of a stuffed block | 85-100% | 97.5% |
| Junk gas price | 11-14, 21, 190, 501 gwei | 11, 21, 190, 501 gwei |
| Jam cost | 19.434 ETH | 19.258 ETH |
| Prize | 10,469.64 ETH | 10,469.65 ETH |
| Deadline extension under the defence | +7 blocks (replay) | +7 blocks (test 1) |
| Gas price of buy calls, blocks 6,191,907-6,191,970 | median 35 gwei | player at 5 or 10 gwei |
| Mean block time during the jam | 14.24 s | used to turn blocks into hours (F1) |

## Files

| File | Purpose |
|---|---|
| `config/params.js` | Every tunable number, with its source. Values for parts C-F are under "Extra tests" |
| `contracts/FomoLite.sol` | The game: last buyer wins when the block timer runs out |
| `contracts/FomoLiteSW.sol` | The same game with the sliding-window deadline |
| `contracts/GasBurner.sol` | The attacker's bot: burns all its gas while the attacker leads |
| `contracts/mocks/CongestionOracleMock.sol` | Per-block fee signal used by the defence |
| `contracts/TimedAuction.sol` | A second deadline contract: highest bid at the deadline wins |
| `contracts/TimedAuctionSW.sol` | The same auction with the sliding-window deadline |
| `contracts/Traffic.sol` | Ordinary users for the EIP-1559 test; keeps the base fee level |
| `contracts/BaseFeeAccumulator.sol` | On-chain record of base fees; replaces the mock oracle in part G |
| `test/*.test.js` | Parts A-D and F; `helpers.js` holds the shared helpers |
| `test-eip1559/eip1559.test.js` | Part E, run on its own on the EIP-1559 chain |
| `test-eip1559/accumulator.test.js` | Part G, on the same chain |
| `hardhat.eip1559.config.js` | The same chain on EIP-1559 (London) rules, for parts E and G |
| `figures/*.png` | Figures 1-7 and the appendix screenshots in this README |
| `data-analysis/` | On-chain data analysis for Section 3 of the report: Python scripts, processed data, raw receipts and figures, with its own README |

## Simplifications

State these in the report.

1. **The timer counts blocks, not seconds.** Real Fomo3D adds 30 s per key,
   up to 24 h. Here each purchase sets the deadline 12 blocks ahead.
2. **One fixed key price and a seeded pot.** No rising price, dividends,
   teams, referral fees or vaults.
3. **A late purchase is rejected.** In the real contract it settles the round
   and parks the buyer's ether in a vault.
4. **The junk is regular.** Three equal calls per block from three accounts.
   The real attacker used 13 accounts, 2-4 calls per block, with limits from
   170,000 to 4,800,000 gas.
5. **Other traffic is absent.** On the real chain, 84 of 91 blocks were over
   94% full. This is why fullness alone cannot detect the jam and the fee
   signal is needed.
6. **The congestion signal comes from a mock oracle (parts B to F).** In 2018 there was no
   on-chain fee signal. Today the EIP-1559 base fee plays this role. A live
   oracle would also need its own transactions to get into the jammed
   blocks, so the attacker could delay its updates too ("weak censorship",
   Wahrstätter et al., arXiv 2305.18545).
7. **The main chain runs Berlin rules** so that fees are a single gas price,
   as in 2018. Opcode gas costs differ from the 2018 chain.
8. **`CAP` is 20 blocks** to keep tests fast. It is not a recommendation:
   test F1 shows it is far too short.
9. **The bot burns gas with the `INVALID` opcode.** The 2018 bot used
   `assert`, which compiled to the same opcode before Solidity 0.8.
10. **Auction:** outbid bidders are not refunded; the 0.1 and 50 ETH bids are
    examples.
11. **EIP-1559 traffic is regular:** one call per block uses exactly half the
    block, so the base fee stays level before the attack.
12. **In B2, THETA is set once at deployment.** A real contract would read
    `block.basefee` on-chain at each purchase.

## Credits

- `CongestionOracleMock.sol` is rewritten from `BlockchainMock.sol` in
  github.com/stonecoldpat/slidingwindow. The deadline rule in `FomoLiteSW.sol`
  and `TimedAuctionSW.sol` follows the paper (Lotem et al., Definition 11 and
  section 4.3); the repository itself has no extension loop and no cap.
- The base-fee rule in part E is EIP-1559 (Buterin et al., 2019).

## AI usage

The code was drafted with an AI assistant (Claude) and then run and checked
by the team. Record this in the report's AI usage disclosure.

## Appendix: full test output

The output of `npm test` as printed in the terminal, from the run that the
tables and figures above are based on.

![Terminal output of npm test, part 1: sections A (attack) and B (defence), with the per-block jam table and every result line.](figures/appendix1_parts_A_B.png)

*Figure A1. `npm test`, part 1 of 2 (Berlin chain): sections A and B.*

![Terminal output of npm test, part 1 continued: sections C (threshold), D (auction) and F (cap), ending with 15 passing.](figures/appendix2_parts_C_D_F.png)

*Figure A2. `npm test`, part 1 of 2 (Berlin chain), continued: sections C, D and F. 15 passing.*

![Terminal output of npm test, part 2: section E on the EIP-1559 chain, with base fees per block and the THETA range table.](figures/appendix3_part_E.png)

*Figure A3. `npm test`, part 2 of 2 (EIP-1559 chain): section E.*

![Terminal output of npm test, part 2 continued: section G, the on-chain base-fee record, ending with 7 passing.](figures/appendix4_part_G.png)

*Figure A4. `npm test`, part 2 of 2 (EIP-1559 chain), continued: section G. 7 passing.*
