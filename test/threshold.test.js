// Part C: junk priced just under THETA makes the jammed blocks look calm.
const { expect } = require("chai");
const { ethers } = require("hardhat");
const P = require("../config/params");
const { mine, receiptOf, clearingPrice, buy, result } = require("./helpers");

describe("C. Threshold: junk just under THETA", function () {
  let deployer, attacker, player, bots, oracle, burner, game;

  beforeEach(async function () {
    let b1, b2, b3;
    [deployer, attacker, player, , b1, b2, b3] = await ethers.getSigners();
    bots = [b1, b2, b3];
    const Oracle = await ethers.getContractFactory("CongestionOracleMock", deployer);
    oracle = await Oracle.deploy({ gasLimit: 1_000_000 });
    const Burner = await ethers.getContractFactory("GasBurner", attacker);
    burner = await Burner.deploy(attacker.address, { gasLimit: 1_000_000 });
    const Game = await ethers.getContractFactory("FomoLiteSW", deployer);
    game = await Game.deploy(P.KEY_PRICE, P.N, P.K, P.THETA, P.CAP, await oracle.getAddress(), {
      value: P.POT_SEED,
      gasLimit: 3_000_000,
    });
    await mine();
  });

  /** Mine `count` jammed blocks with junk at `price` (wei). Returns each block's clearing price. */
  async function jam(count, price) {
    const prices = [];
    for (let i = 0; i < count; i++) {
      for (const bot of bots) {
        await burner.connect(bot).burn(await game.getAddress(), { gasLimit: P.JUNK_GAS_LIMIT, gasPrice: price });
      }
      prices.push(await clearingPrice(await mine()));
    }
    return prices;
  }

  it("T1. junk at 9 gwei vs a 5-gwei player: blocks look calm, the attacker wins", async function () {
    await buy(game, attacker, 11n * P.GWEI);
    const b = await mine();
    const playerTx = await buy(game, player);

    // Every block is full, but the junk pays 9 gwei, under THETA.
    const prices = await jam(P.N, P.UNDER_THETA);
    // Give the oracle the real fee of each jammed block.
    await oracle.setBlocks(b + 1, prices, { gasLimit: 3_000_000, gasPrice: 20n * P.GWEI });
    await mine();

    // The blocks looked calm, so the deadline never moved and the player is too late.
    expect(await game.currentDeadline()).to.equal(BigInt(b + P.N));
    expect((await receiptOf(playerTx)).status).to.equal(0);
    expect(await game.lastBuyer()).to.equal(attacker.address);
        result("ATTACKER WINS   9-gwei junk looked calm, so the deadline never moved");
  });

  it("T2. junk at 9 gwei vs a 10-gwei player: the player gets in first and leads", async function () {
    await buy(game, attacker, 11n * P.GWEI);
    await mine();
    const playerTx = await buy(game, player, P.PLAYER_ABOVE_JUNK);

    // The player pays 10 gwei, more than the 9-gwei junk, so the miner
    // includes the purchase first.
    await jam(1, P.UNDER_THETA);

    expect((await receiptOf(playerTx)).status).to.equal(1);
    expect(await game.lastBuyer()).to.equal(player.address);
    result("PLAYER LEADS   10 gwei outbid the 9-gwei junk, so the purchase got in first");
  });
});