// Part E: the sliding-window defence with the EIP-1559 base fee as the signal.
// THETA must be set relative to the fee level before the attack.
// Needs a chain with a base fee: "npm test" runs this file on its own with
// hardhat.eip1559.config.js.
const { expect } = require("chai");
const { ethers, network } = require("hardhat");
const P = require("../config/params");
const { say, result, table } = require("../test/helpers");

// EIP-1559 fees: a tip on top of the base fee.
const tip = (t) => ({ maxFeePerGas: P.MAX_FEE, maxPriorityFeePerGas: t });
const mine = async () => (await network.provider.send("evm_mine"), ethers.provider.getBlockNumber());
const baseFee = async (n) => (await ethers.provider.getBlock(n)).baseFeePerGas;

/** Replay the heist on EIP-1559 rules. Returns the calm blocks and whether the player got in. */
async function heist(chooseTheta, print = true) {
  // Start from a fresh chain, so the base fee of one test does not carry over.
  await network.provider.send("hardhat_reset");
  const s = await ethers.getSigners();
  const attacker = s[1], player = s[2], bots = [s[4], s[5], s[6]];

  // 1. Deploy the oracle, the attacker's bot and ordinary traffic.
  const oracle = await (await ethers.getContractFactory("CongestionOracleMock")).deploy({ gasLimit: 1_000_000, ...tip(P.TIP.traffic) });
  const burner = await (await ethers.getContractFactory("GasBurner", attacker)).deploy(attacker.address, { gasLimit: 1_000_000, ...tip(P.TIP.traffic) });
  const traffic = await (await ethers.getContractFactory("Traffic")).deploy({ gasLimit: 500_000, ...tip(P.TIP.traffic) });
  await mine();

  // 2. Normal blocks: the traffic uses half of each block, so the base fee stays level.
  const normalBlock = async () => (await traffic.work({ gasLimit: P.TRAFFIC_GAS, ...tip(P.TIP.traffic) }), mine());
  for (let i = 0; i < 4; i++) await normalBlock();

  // 3. Deploy FomoLiteSW with THETA chosen from the current base fee.
  const theta = chooseTheta(await baseFee("latest"));
  const F = await ethers.getContractFactory("FomoLiteSW");
  const game = await F.deploy(P.KEY_PRICE, P.N, P.K, theta, P.CAP, await oracle.getAddress(), { value: P.POT_SEED, gasLimit: 3_000_000, ...tip(P.TIP.traffic) });
  await normalBlock();

  // 4. The attacker buys in block b, block b+1 is normal, then the player sends a purchase.
  await game.connect(attacker).buyKey({ value: P.KEY_PRICE, gasLimit: P.BUY_GAS_LIMIT, ...tip(P.TIP.junk) });
  const b = await normalBlock();
  await normalBlock();
  const playerTx = await game.connect(player).buyKey({ value: P.KEY_PRICE, gasLimit: P.BUY_GAS_LIMIT, ...tip(P.TIP.player) });

  // 5. Jam blocks b+2 to b+12. The junk tip is only 3 gwei, but each full block
  //    pushes the base fee up about 12%.
  for (let i = 0; i < 11; i++) {
    for (const bot of bots) await burner.connect(bot).burn(await game.getAddress(), { gasLimit: P.JUNK_GAS_LIMIT, ...tip(P.TIP.junk) });
    await mine();
  }

  // 6. Give the oracle the real base fees of b+1..b+12, then mine b+13.
  //    The oracle update has the higher tip, so it runs before the player's purchase.
  const fees = [];
  for (let n = b + 1; n <= b + P.N; n++) fees.push(await baseFee(n));
  await oracle.setBlocks(b + 1, fees, { gasLimit: 3_000_000, ...tip(P.TIP.oracle) });
  await mine();

  // 7. Print what the defence saw and return the result.
  const calm = fees.filter((f) => f <= theta).length;
  const g = (x) => Number(ethers.formatUnits(x, "gwei")).toFixed(1);
    if (print) {
    say(
      `THETA ${g(theta)} gwei   (✓ calm, ✗ congested)`,
      `Base fees: ${fees.map((f) => `${g(f)} ${f <= theta ? "✓" : "✗"}`).join("  ")}`,
      `Calm ${calm} of 12 (need ${P.K}) → the deadline ${calm >= P.K ? "stays" : "moves"}`,
      ""
    );
  }
  const playerGotIn = (await ethers.provider.getTransactionReceipt(playerTx.hash)).status === 1;
  return { calm, playerGotIn };
}

describe("E. EIP-1559: the base fee as the congestion signal", function () {
  // Skipped in a run of all files, where the chain has no base fee.
  before(function () {
    if (network.config.hardfork !== "london") this.skip();
  });

  it("B1. THETA fixed at 10 gwei: the base fee passes it too late, the attacker wins", async function () {
    const { calm, playerGotIn } = await heist(() => P.THETA_FIXED);
    // Enough calm blocks, so the deadline does not move.
    expect(calm).to.be.at.least(P.K);
    expect(playerGotIn).to.equal(false);
    result("ATTACKER WINS   the base fee crossed 10 gwei too late");
  });

  it("B2. THETA = 1.2 x the base fee before the attack: the jam is caught, the player wins", async function () {
    const { calm, playerGotIn } = await heist((before) => (before * P.THETA_PERCENT) / 100n);
    // Too few calm blocks, so the deadline moves.
    expect(calm).to.be.lessThan(P.K);
    expect(playerGotIn).to.equal(true);
    result("PLAYER WINS   the base fee crossed THETA early, so the deadline moved");
  });

      it("B3. THETA range: the defence works up to 1.5 x, fails from 2 x; 1.6 x is borderline", async function () {
    const rows = [];
    for (const percent of P.THETA_RANGE_PERCENT) {
      const { calm, playerGotIn } = await heist((before) => (before * percent) / 100n, false);
      rows.push({ "THETA / fee before attack": `${Number(percent) / 100} x`, "calm (need 6)": calm, winner: playerGotIn ? "player" : "attacker" });
    }
    table(rows);
    say("");
    result("BORDERLINE   the player wins up to 1.6 x, but at 1.6 x one base fee is only 1.001 x THETA; from 2 x the attacker wins");

    // Up to 1.5 x the jam is caught; from 2 x it passes as calm. 1.6 x is
    // borderline: one block's base fee is only 1.001 x THETA, and the result also
    // depends on the 11-block jam, N = 12, K = 6 and 97.5% full blocks.
    for (const row of rows.slice(0, 4)) expect(row.winner).to.equal("player");
    for (const row of rows.slice(4)) expect(row.winner).to.equal("attacker");
  });
});