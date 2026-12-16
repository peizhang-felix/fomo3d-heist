// Shared helpers for both test files.
const { ethers, network } = require("hardhat");
const P = require("../config/params");

/** Mine exactly one block containing whatever is pending. Returns its number. */
async function mine() {
  await network.provider.send("evm_mine");
  return ethers.provider.getBlockNumber();
}

/** Mine blocks until the latest block number equals `target`. */
async function mineTo(target) {
  let n = await ethers.provider.getBlockNumber();
  while (n < target) n = await mine();
  return n;
}

/** Receipt of a transaction, or null while it is still waiting in the mempool. */
function receiptOf(tx) {
  return ethers.provider.getTransactionReceipt(tx.hash);
}

/**
 * The "80% clearing price" of a mined block: the highest gas price p such
 * that transactions paying at least p used 80% of the block gas limit.
 * Returns 0 if the block is less than 80% full. This is the congestion
 * signal Coder 3 computed for the real 2018 blocks.
 */
async function clearingPrice(blockNumber) {
  const block = await ethers.provider.getBlock(blockNumber);
  const rows = [];
  for (const hash of block.transactions) {
    // On a pre-London chain the receipt carries no price, so read it from
    // the transaction itself.
    const t = await ethers.provider.getTransaction(hash);
    const r = await ethers.provider.getTransactionReceipt(hash);
    rows.push({ price: t.gasPrice, gas: r.gasUsed });
  }
  rows.sort((a, b) => (a.price < b.price ? 1 : a.price > b.price ? -1 : 0));
  const need = (block.gasLimit * 8n) / 10n;
  let filled = 0n;
  for (const row of rows) {
    filled += row.gas;
    if (filled >= need) return row.price;
  }
  return 0n;
}

/**
 * Send the junk for one block: JUNK_CALLS_PER_BLOCK calls to burner.burn(game),
 * one from each bot sender, all at the same gas price. Does not mine.
 */
async function sendJunk(burner, game, senders, gasPriceGwei) {
  const target = await game.getAddress();
  const txs = [];
  for (let i = 0; i < P.JUNK_CALLS_PER_BLOCK; i++) {
    txs.push(
      await burner.connect(senders[i]).burn(target, {
        gasLimit: P.JUNK_GAS_LIMIT,
        gasPrice: BigInt(gasPriceGwei) * P.GWEI,
      })
    );
  }
  return txs;
}

/** A player's ordinary purchase. Does not mine. */
function buy(game, signer, gasPrice = P.PLAYER_GAS_PRICE) {
  return game.connect(signer).buyKey({
    value: P.KEY_PRICE,
    gasLimit: P.BUY_GAS_LIMIT,
    gasPrice,
  });
}

/** Total fee in wei paid by a list of mined transactions. */
async function feesOf(txs) {
  let total = 0n;
  for (const tx of txs) {
    const r = await receiptOf(tx);
    total += r.gasUsed * tx.gasPrice;
  }
  return total;
}

const gwei = (s) => ethers.parseUnits(String(s), "gwei");

/** Wei as ETH with thousands separators and 3 decimals, e.g. "10,469.646". */
const eth = (wei, digits = 3) =>
  Number(ethers.formatEther(wei)).toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });

// ---- Printing -----------------------------------------------------------
// A test's details are collected while it runs and printed after its
// "✔ title" line, so each test reads: title, details, result.

const INDENT = "      ";
const lines = [];

/** Queue lines to print under the current test. */
function say(...text) {
  lines.push(...text);
}

/** Queue the one-line outcome of the current test. */
function result(text) {
  say(`→ Result: ${text}`);
}

/** Queue a table: no index column, no quote marks. */
function table(rows, total) {
  const all = total ? [...rows, total] : rows;
  const cols = Object.keys(rows[0]);
  const width = cols.map((c) => Math.max(c.length, ...all.map((r) => String(r[c] ?? "").length)));
  const line = (cells) => cells.map((v, i) => String(v ?? "").padEnd(width[i])).join("   ").trimEnd();
  const rule = width.map((w) => "-".repeat(w)).join("   ");
  say(line(cols), rule, ...rows.map((r) => line(cols.map((c) => r[c]))));
  if (total) say(rule, line(cols.map((c) => total[c])));
}

// Root hook: runs after every test, once the reporter has printed its title.
afterEach(function () {
  if (lines.length === 0) return;
  for (const text of lines) console.log(text === "" ? "" : INDENT + text);
  console.log("");
  lines.length = 0;
});

module.exports = { mine, mineTo, receiptOf, clearingPrice, sendJunk, buy, feesOf, gwei, eth, say, result, table };