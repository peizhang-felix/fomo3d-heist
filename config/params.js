// Every tunable number in the project lives here.
// "Real" values come from Coder 3's on-chain data for Fomo3D round 1
// (Ethereum mainnet blocks 6,191,880-6,191,970, 22 Aug 2018).

const GWEI = 10n ** 9n;
const ETH = 10n ** 18n;

module.exports = {
  GWEI,
  ETH,

  // ---- Chain -------------------------------------------------------------
  // Real mean block gas limit in the jam blocks: 7,992,953.
  BLOCK_GAS_LIMIT: 8_000_000,

  // ---- Game --------------------------------------------------------------
  // Real: 174 s were left after the last purchase and 12 blocks were mined
  // in that time. The toy timer is counted in blocks instead of seconds.
  ROUND_BLOCKS: 12,
  // Real last purchase: about 1 key for 0.0055 ETH.
  KEY_PRICE: (55n * ETH) / 10_000n,
  // Real prize: 10,469.64 ETH. The toy pot is seeded at deployment.
  POT_SEED: (1_046_964n * ETH) / 100n,
  // Gas limit an honest player attaches to a purchase.
  BUY_GAS_LIMIT: 400_000,
  // Real normal traffic cleared at 5 gwei or less before the attack.
  PLAYER_GAS_PRICE: 5n * GWEI,

  // ---- Attack ------------------------------------------------------------
  // Real jam: 11 consecutive blocks, 2-4 junk calls per block.
  // Gas price of the junk in each jammed block (real escalation, rounded).
  JAM_GAS_PRICES_GWEI: [11, 11, 21, 21, 21, 190, 190, 501, 501, 501, 501],
  JUNK_CALLS_PER_BLOCK: 3,
  // 3 x 2,600,000 = 7,800,000 gas = 97.5% of the block.
  // The 200,000 gas left over is too little for a 400,000-gas purchase.
  JUNK_GAS_LIMIT: 2_600_000,

  // ---- Defence (Lotem et al., sliding window) ----------------------------
  // A block is congested if its fee signal is above THETA.
  // Real: 10 gwei = twice the highest normal clearing price (5 gwei).
  THETA: 10n * GWEI,
  // Window length. Real: the 12 blocks between purchase and deadline.
  N: 12,
  // Calm blocks needed inside the window before the round may end.
  K: 6,
  // Maximum number of blocks the deadline can be pushed back.
  // 20 keeps the tests fast. The report must justify a real value.
  CAP: 20,

  // Real "80% clearing price" (gwei) for the 20 blocks after the last
  // purchase, blocks 6,191,897 to 6,191,916. Source: Coder 3,
  // data/mock_base_fees.json.
  REAL_FEE_SERIES_GWEI: [
    "0", "11.002", "11.002", "21.003", "21.003", "21.002", "190.003",
    "190.004", "501.003", "501.004", "501.003", "501.002", "20.0", "8.0",
    "1.0", "1.71", "1.0", "0", "5.0", "5.0",
  ],

// ---- Extra tests -------------------------------------------------------
  // Used only by threshold, auction, cap and eip1559 tests.

  // Junk price just under THETA, so the jammed blocks look calm.
  UNDER_THETA: 9n * GWEI,
  // A player who outbids that junk by 1 gwei. Real: the 137 buy calls in
  // blocks 6,191,907-6,191,970 paid a median of 35 gwei.
  PLAYER_ABOVE_JUNK: 10n * GWEI,

  // Auction length in blocks, the same as ROUND_BLOCKS.
  AUCTION_BLOCKS: 12,
  // Example bids: the attacker's cheap bid and an honest one.
  CHEAP_BID: ETH / 10n,
  FAIR_BID: 50n * ETH,
  // Gas limit for a bid. A bid uses at most 65,494 gas (measured).
  BID_GAS: 150_000,
  // Gas limit of each junk call in the auction test. Three calls fill the
  // block (7,999,998 of 8,000,000 gas), so not even a small bid fits.
  FULL_JUNK_GAS: 2_666_666,

  // Base fee of the first block on the EIP-1559 chain.
  START_BASE_FEE: 5n * GWEI,
  // Gas used by normal traffic in each block. Half a block is the EIP-1559
  // target, so the base fee stays level.
  TRAFFIC_GAS: 4_000_000,
  // Tips paid on top of the base fee. The junk tip is 1 gwei above the
  // player's; the oracle's is highest, so its update goes in first.
  TIP: { traffic: 1n * GWEI, player: 2n * GWEI, junk: 3n * GWEI, oracle: 5n * GWEI },
  // Most a transaction will pay per gas. Set high so it never limits one.
  MAX_FEE: 1000n * GWEI,
  // Base-fee tests: B1 uses a fixed THETA; B2 sets THETA to 120% of the
  // base fee before the attack.
  THETA_FIXED: 10n * GWEI,
  THETA_PERCENT: 120n,
  // Test B3 repeats B2 with THETA from 110% to 250% of the base fee before
  // the attack, to show where the defence stops working.
  THETA_RANGE_PERCENT: [110n, 120n, 150n, 160n, 200n, 250n],

  // Test F1 keeps jamming at the last real junk price until the cap is reached.
  CAP_JUNK_GAS_PRICE_GWEI: 501,
  // Real mean block time during the jam: 14.24 s. Used to turn blocks into hours.
  REAL_BLOCK_TIME_S: 14.24,
};

