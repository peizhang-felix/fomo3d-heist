// Part B: the sliding-window defence (Lotem et al.) on the same game.
const { expect } = require("chai");
const { ethers } = require("hardhat");
const P = require("../config/params");
const { mine, mineTo, receiptOf, clearingPrice, sendJunk, buy, gwei, eth, result } = require("./helpers");
const REAL_SERIES = P.REAL_FEE_SERIES_GWEI.map(gwei);

describe("B. Defence: FomoLiteSW with a sliding-window deadline", function () {
  let deployer, attacker, player, bots, oracle, burner;

  beforeEach(async function () {
    let b1, b2, b3;
    [deployer, attacker, player, , b1, b2, b3] = await ethers.getSigners();
    bots = [b1, b2, b3];
    const Oracle = await ethers.getContractFactory("CongestionOracleMock", deployer);
    oracle = await Oracle.deploy({ gasLimit: 1_000_000 });
    const Burner = await ethers.getContractFactory("GasBurner", attacker);
    burner = await Burner.deploy(attacker.address, { gasLimit: 1_000_000 });
    await mine();
    await oracle.waitForDeployment();
    await burner.waitForDeployment();
  });

  /** Deploy a protected game. Any parameter can be overridden for one test. */
  async function deployGame(overrides = {}) {
    const p = { N: P.N, K: P.K, THETA: P.THETA, CAP: P.CAP, ...overrides };
    const Game = await ethers.getContractFactory("FomoLiteSW", deployer);
    const game = await Game.deploy(P.KEY_PRICE, p.N, p.K, p.THETA, p.CAP, await oracle.getAddress(), {
      value: P.POT_SEED,
      gasLimit: 3_000_000,
    });
    await mine();
    await game.waitForDeployment();
    return game;
  }

  /**
   * The attacker buys the "last" key in block b. In block b+1 the oracle is
   * loaded with the fee signal for blocks b+1, b+2, ... Returns b.
   */
  async function startRound(game, series) {
    await buy(game, attacker, 11n * P.GWEI);
    const b = await mine();
    expect(await game.lastBuyer()).to.equal(attacker.address);
    expect(await game.initialDeadline()).to.equal(BigInt(b + P.N));
    await oracle.setBlocks(b + 1, series, { gasLimit: 3_000_000, gasPrice: 1n * P.GWEI });
    await mine();
    return b;
  }

  it("1. jam extends the deadline: the real 2018 series moves it back 7 blocks", async function () {
    const game = await deployGame();
    const b = await startRound(game, REAL_SERIES);

    // Once the original deadline block is mined, the round is still open.
    await mineTo(b + 12);
    expect(await game.roundLive()).to.equal(true);

    // With all blocks known, the deadline settles 7 blocks later:
    // index 11 -> index 18 of the series (6,191,908 -> 6,191,915).
    await mineTo(b + 20);
    expect(await game.currentDeadline()).to.equal(BigInt(b + 19));
    expect(await game.roundLive()).to.equal(false);
    result("DEADLINE MOVED   +7 blocks (b+12 → b+19), the same as the replay on the real chain");
  });

  it("1b. a purchase inside the extension is accepted", async function () {
    const game = await deployGame();
    const b = await startRound(game, REAL_SERIES);

    // Block b+14 is past the original deadline (b+12). FomoLite would reject it.
    await mineTo(b + 13);
    const tx = await buy(game, player);
    const n = await mine();
    expect(n).to.equal(b + 14);
    expect((await receiptOf(tx)).status).to.equal(1);
    expect(await game.lastBuyer()).to.equal(player.address);
    result("ACCEPTED   a purchase in block b+14, after the original deadline (b+12)");
  });

  it("2. jam stops: the real last buyer wins (real stuffing on the toy chain)", async function () {
    const game = await deployGame();

    // What the attack will do to blocks b+1 ... : one quiet block, 11 jammed.
    const planned = [0n, ...P.JAM_GAS_PRICES_GWEI.map((g) => BigInt(g) * P.GWEI)];
    const b = await startRound(game, planned);

    const playerTx = await buy(game, player);

    // The same 11-block jam that beat FomoLite in attack.test.js.
    for (const price of P.JAM_GAS_PRICES_GWEI) {
      await sendJunk(burner, game, bots, price);
      await mine();
      expect(await receiptOf(playerTx)).to.equal(null);
    }
    expect(await ethers.provider.getBlockNumber()).to.equal(b + P.N);

    // The oracle values were entered in advance. Check them against what was
    // actually mined, so the mock is not telling a different story.
    for (let i = 0; i < planned.length; i++) {
      expect(await clearingPrice(b + 1 + i)).to.equal(planned[i]);
    }

    // The attacker stops. The waiting purchase lands in the next block and is
    // accepted, because the window before the deadline was congested.
    const n = await mine();
    expect(n).to.equal(b + P.N + 1);
    expect((await receiptOf(playerTx)).status).to.equal(1);
    expect(await game.lastBuyer()).to.equal(player.address);

    // Twelve calm blocks later the round ends and the player is paid.
    await mineTo(n + P.N);
    expect(await game.currentDeadline()).to.equal(BigInt(n + P.N));
    const pot = await game.pot();
    const before = await ethers.provider.getBalance(player.address);
    await game.connect(deployer).endRound({ gasLimit: 500_000 });
    await mine();
    expect(await game.ended()).to.equal(true);
    expect((await ethers.provider.getBalance(player.address)) - before).to.equal(pot);
    result(`PLAYER WINS   got in after the jam and was paid ${eth(pot)} ETH`);
  });

  it("3. fake congestion is stopped by the cap", async function () {
    const game = await deployGame();
    // Every block stays above theta for as long as anyone looks.
    const always = Array(P.N + P.CAP + 10).fill(50n * P.GWEI);
    const b = await startRound(game, always);
    const last = b + P.N + P.CAP;

    // The deadline keeps moving, but never past initial + CAP.
    await mineTo(last - 1);
    expect(await game.roundLive()).to.equal(true);
    await mineTo(last + 5);
    expect(await game.currentDeadline()).to.equal(BigInt(last));

    // A purchase after the cap is rejected and the round can be closed.
    const lateTx = await buy(game, player);
    await game.connect(deployer).endRound({ gasLimit: 800_000, gasPrice: 1n * P.GWEI });
    await mine();
    expect((await receiptOf(lateTx)).status).to.equal(0);
    expect(await game.ended()).to.equal(true);
    result(`CAP HOLDS   the deadline stopped at +${P.CAP} blocks and the round could end`);
  });

  it("4. no attack: calm blocks leave the deadline where it was", async function () {
    const game = await deployGame();
    const calm = Array(P.N + 2).fill(5n * P.GWEI); // 5 gwei, the normal 2018 level
    const b = await startRound(game, calm);

    await mineTo(b + P.N + 1);
    expect(await game.currentDeadline()).to.equal(BigInt(b + P.N));
    expect(await game.roundLive()).to.equal(false);
    result("DEADLINE STAYED   no jam, no extension");
  });

  it("5. bad threshold: at theta = 25 gwei the real jam passes as calm", async function () {
    const game = await deployGame({ THETA: 25n * P.GWEI });
    const b = await startRound(game, REAL_SERIES);

    // The first five jammed blocks paid only 11-21 gwei, so the window
    // holds 6 "calm" blocks and the deadline does not move.
    await mineTo(b + 20);
    expect(await game.currentDeadline()).to.equal(BigInt(b + P.N));
    result("DEFENCE FAILS   at THETA 25 gwei the jam looks calm; the deadline did not move");
  });

  it("6. K counts calm blocks: K = 7 gives +8 blocks, not +7", async function () {
    // Guard against the porting trap: the original repository counts congested
    // blocks, so its k = 6 means "7 calm blocks needed" here.
    const game = await deployGame({ K: 7 });
    const b = await startRound(game, REAL_SERIES);

    await mineTo(b + 21);
    expect(await game.currentDeadline()).to.equal(BigInt(b + 20));
    result("DEADLINE MOVED   +8 blocks with K = 7 (one more calm block needed)");
  });
});
