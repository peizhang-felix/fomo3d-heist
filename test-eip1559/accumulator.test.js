// Part G: an on-chain record of base fees in place of the trusted mock oracle.
// BaseFeeAccumulator stores each block's base fee when someone calls record().
// A block that nobody recorded counts as congested (fail-safe).
// Needs a chain with a base fee: "npm test" runs this file with
// hardhat.eip1559.config.js.
const { expect } = require("chai");
const { ethers, network } = require("hardhat");
const P = require("../config/params");
const { say, result } = require("../test/helpers");

// EIP-1559 fees: a tip on top of the base fee.
const tip = (t) => ({ maxFeePerGas: P.MAX_FEE, maxPriorityFeePerGas: t });
const mine = async () => (await network.provider.send("evm_mine"), ethers.provider.getBlockNumber());
const baseFee = async (n) => (await ethers.provider.getBlock(n)).baseFeePerGas;
const g = (x) => Number(ethers.formatUnits(x, "gwei")).toFixed(1);

// Gas limit of one record() call. Small enough to fit in the 200,000 gas that
// the usual junk (3 x 2,600,000) leaves free in a block.
const RECORD_GAS = 100_000;

/**
 * Replay the heist on EIP-1559 rules with a chosen oracle.
 *   oracleName   "BaseFeeAccumulator" or "CongestionOracleMock"
 *   keeperGetsIn true:  the usual junk leaves room and the keeper outbids it,
 *                       so every block is recorded.
 *                false: the junk fills the whole block and outbids the keeper,
 *                       so no jammed block is recorded.
 */
async function heist(oracleName, keeperGetsIn) {
  // Start from a fresh chain, so the base fee of one test does not carry over.
  await network.provider.send("hardhat_reset");
  const s = await ethers.getSigners();
  const attacker = s[1], player = s[2], keeper = s[3], bots = [s[4], s[5], s[6]];

  // 1. Deploy the oracle, the attacker's bot and ordinary traffic.
  const oracle = await (await ethers.getContractFactory(oracleName)).deploy({ gasLimit: 1_000_000, ...tip(P.TIP.traffic) });
  const burner = await (await ethers.getContractFactory("GasBurner", attacker)).deploy(attacker.address, { gasLimit: 1_000_000, ...tip(P.TIP.traffic) });
  const traffic = await (await ethers.getContractFactory("Traffic")).deploy({ gasLimit: 500_000, ...tip(P.TIP.traffic) });
  await mine();

  // The keeper asks for the current block to be recorded. Only the
  // accumulator has record(); the mock is never given any fees.
  const isAccumulator = oracleName === "BaseFeeAccumulator";
  const record = async (keeperTip) => {
    if (isAccumulator) await oracle.connect(keeper).record({ gasLimit: RECORD_GAS, ...tip(keeperTip) });
  };

  // 2. Normal blocks: the traffic uses half of each block, so the base fee
  //    stays level. The keeper records each one.
  const normalBlock = async () => {
    await traffic.work({ gasLimit: P.TRAFFIC_GAS, ...tip(P.TIP.traffic) });
    await record(P.TIP.oracle);
    return mine();
  };
  for (let i = 0; i < 4; i++) await normalBlock();

  // 3. Deploy FomoLiteSW with THETA = 1.2 x the current base fee (as in test B2).
  const theta = ((await baseFee("latest")) * P.THETA_PERCENT) / 100n;
  const F = await ethers.getContractFactory("FomoLiteSW");
  const game = await F.deploy(P.KEY_PRICE, P.N, P.K, theta, P.CAP, await oracle.getAddress(), { value: P.POT_SEED, gasLimit: 3_000_000, ...tip(P.TIP.traffic) });
  await normalBlock();

  // 4. The attacker buys in block b, block b+1 is normal, then the player sends a purchase.
  await game.connect(attacker).buyKey({ value: P.KEY_PRICE, gasLimit: P.BUY_GAS_LIMIT, ...tip(P.TIP.junk) });
  const b = await normalBlock();
  await normalBlock();
  const playerTx = await game.connect(player).buyKey({ value: P.KEY_PRICE, gasLimit: P.BUY_GAS_LIMIT, ...tip(P.TIP.player) });

  // 5. Jam blocks b+2 to b+12.
  const junkGas = keeperGetsIn ? P.JUNK_GAS_LIMIT : P.FULL_JUNK_GAS;
  const keeperTip = keeperGetsIn ? P.TIP.oracle : P.TIP.traffic; // above or below the junk tip
  for (let i = 0; i < 11; i++) {
    for (const bot of bots) await burner.connect(bot).burn(await game.getAddress(), { gasLimit: junkGas, ...tip(P.TIP.junk) });
    await record(keeperTip);
    await mine();
    // The player is kept out of every jammed block.
    expect(await ethers.provider.getTransactionReceipt(playerTx.hash)).to.equal(null);
  }
  expect(await ethers.provider.getBlockNumber()).to.equal(b + P.N);

  // 6. The jam stops. Block b+13 is one block past the original deadline.
  await mine();

  // 7. What the oracle holds for the window b+1 .. b+12, and the outcome.
  const recorded = [];
  for (let n = b + 1; n <= b + P.N; n++) recorded.push(isAccumulator ? await oracle.baseFeeAt(n) : await oracle.baseFeeOf(n));
  let calm = 0;
  for (let n = b + 1; n <= b + P.N; n++) if (!(await oracle.isCongested(n, theta))) calm++;
  const playerGotIn = (await ethers.provider.getTransactionReceipt(playerTx.hash)).status === 1;
  return { b, theta, recorded, calm, playerGotIn, game, oracle };
}

describe("G. BaseFeeAccumulator: base fees recorded on-chain", function () {
  // Skipped in a run of all files, where the chain has no base fee.
  before(function () {
    if (network.config.hardfork !== "london") this.skip();
  });

  it("G1. record() stores the block's base fee once and costs about 44,000 gas", async function () {
    await network.provider.send("hardhat_reset");
    const [, , , keeper, other] = await ethers.getSigners();
    const acc = await (await ethers.getContractFactory("BaseFeeAccumulator")).deploy({ gasLimit: 1_000_000, ...tip(P.TIP.traffic) });
    await mine();

    // Two calls in the same block: the first writes, the second changes nothing.
    const first = await acc.connect(keeper).record({ gasLimit: RECORD_GAS, ...tip(P.TIP.oracle) });
    const second = await acc.connect(other).record({ gasLimit: RECORD_GAS, ...tip(P.TIP.traffic) });
    const n = await mine();
    const r1 = await ethers.provider.getTransactionReceipt(first.hash);
    const r2 = await ethers.provider.getTransactionReceipt(second.hash);
    expect(r1.blockNumber).to.equal(n);
    expect(r2.blockNumber).to.equal(n);
    expect(await acc.baseFeeAt(n)).to.equal(await baseFee(n));
    expect(r1.gasUsed > 40_000n && r1.gasUsed < 50_000n).to.equal(true);
    expect(r2.gasUsed < 30_000n).to.equal(true);

    // A block nobody recorded reads 0 and counts as congested at any threshold.
    await mine();
    expect(await acc.baseFeeAt(n + 1)).to.equal(0n);
    expect(await acc.isCongested(n + 1, P.MAX_FEE)).to.equal(true);
    // The recorded block is calm at its own fee and congested just below it.
    const fee = await acc.baseFeeAt(n);
    expect(await acc.isCongested(n, fee)).to.equal(false);
    expect(await acc.isCongested(n, fee - 1n)).to.equal(true);

    const perDay = (r1.gasUsed * 7200n * 10n * P.GWEI);
    say(
      `First record() in a block  : ${r1.gasUsed.toLocaleString("en-US")} gas`,
      `Second record(), same block: ${r2.gasUsed.toLocaleString("en-US")} gas (writes nothing)`,
      `Recording every block for a day (7,200 blocks, 10 gwei): ${Number(ethers.formatEther(perDay)).toFixed(2)} ETH`,
      ""
    );
    result("RECORDED   one value per block; an unrecorded block counts as congested");
  });

  it("G2. keeper gets in: the recorded fees match the chain, the jam is caught, the player wins", async function () {
    const { b, theta, recorded, calm, playerGotIn, game, oracle } = await heist("BaseFeeAccumulator", true);
    // No trusted input: every recorded value equals that block's real base fee.
    for (let i = 0; i < P.N; i++) expect(recorded[i]).to.equal(await baseFee(b + 1 + i));
    expect(calm < P.K).to.equal(true);
    expect(playerGotIn).to.equal(true);
    expect(await game.lastBuyer()).to.equal((await ethers.getSigners())[2].address);

    // Cost of reading a full window. The player's purchase restarted the
    // timer, so keep recording quiet blocks until the new round is over, then
    // call currentDeadline(): it reads all 12 blocks of the window.
    // The base fee falls back by at most 12.5% a block, so the first blocks
    // after the jam are still above THETA and this round is extended too.
    const keeper = (await ethers.getSigners())[3];
    const restart = Number(await game.initialDeadline());
    let quiet = 0;
    while ((await game.currentDeadline()) >= BigInt(await ethers.provider.getBlockNumber())) {
      await oracle.connect(keeper).record({ gasLimit: RECORD_GAS, ...tip(P.TIP.oracle) });
      await mine();
      expect(++quiet < 60).to.equal(true);
    }
    const extraAfterJam = Number(await game.currentDeadline()) - restart;
    const readGas = await ethers.provider.estimateGas({ to: await game.getAddress(), data: game.interface.encodeFunctionData("currentDeadline") });
    expect(readGas > 21_000n + 12n * 2_100n).to.equal(true);
    say(
      `THETA ${g(theta)} gwei   (✓ calm, ✗ congested)`,
      `Recorded: ${recorded.map((f) => `${g(f)} ${f <= theta ? "✓" : "✗"}`).join("  ")}`,
      `Calm ${calm} of 12 (need ${P.K}) → the deadline moves`,
      `After the jam the base fee needed several blocks to fall back, so the player's own round ran ${extraAfterJam} blocks longer`,
      `Reading a full 12-block window: ${(readGas - 21_000n).toLocaleString("en-US")} gas (currentDeadline(), without the 21,000 transaction base)`,
      ""
    );
    result("PLAYER WINS   the fees were recorded on-chain, with no trusted oracle");
  });

  it("G3. keeper suppressed: unrecorded blocks count as congested, the player still wins", async function () {
    const { recorded, calm, playerGotIn } = await heist("BaseFeeAccumulator", false);
    // Block b+1 was recorded; none of the 11 jammed blocks was.
    expect(recorded[0] > 0n).to.equal(true);
    for (let i = 1; i < P.N; i++) expect(recorded[i]).to.equal(0n);
    expect(calm).to.equal(1);
    expect(playerGotIn).to.equal(true);
    say(
      `Recorded: ${recorded.map((f) => (f > 0n ? g(f) : "none")).join("  ")}`,
      `Calm ${calm} of 12 (need ${P.K}) → the deadline moves`,
      ""
    );
    result("PLAYER WINS   suppressing the keeper extended the deadline");
  });

  it("G4. contrast: an oracle that reads a missing block as calm lets the attacker win", async function () {
    // The mock is never updated, as if its keeper had been suppressed. It
    // reads every missing block as 0, which is below THETA.
    const { calm, playerGotIn } = await heist("CongestionOracleMock", false);
    expect(calm).to.equal(P.N);
    expect(playerGotIn).to.equal(false);
    say(`Calm ${calm} of 12 (need ${P.K}) → the deadline stays`, "");
    result("ATTACKER WINS   a missing block must not count as calm");
  });
});
