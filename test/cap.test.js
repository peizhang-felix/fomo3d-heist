// Part F: what the cap costs the attacker. The attacker keeps jamming until
// the deadline has moved CAP blocks, and the test compares the cost with the prize.
const { expect } = require("chai");
const { ethers } = require("hardhat");
const P = require("../config/params");
const { mine, receiptOf, clearingPrice, sendJunk, buy, feesOf, eth, say, result } = require("./helpers");

describe("F. Cap: jamming through the whole extension", function () {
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

  it("F1. with CAP = 20 blocks the attacker jams until the cap and still wins at a profit", async function () {
    // The real 11-block jam, then the last real price (501 gwei) for CAP more blocks.
    const prices = [...P.JAM_GAS_PRICES_GWEI, ...Array(P.CAP).fill(P.CAP_JUNK_GAS_PRICE_GWEI)];

    // The attacker buys in block b. In block b+1 the oracle is loaded with the
    // fee of every block the attack will fill: b+1 is quiet, then the jam.
    await buy(game, attacker, 11n * P.GWEI);
    const b = await mine();
    const planned = [0n, ...prices.map((g) => BigInt(g) * P.GWEI)];
    await oracle.setBlocks(b + 1, planned, { gasLimit: 3_000_000, gasPrice: 1n * P.GWEI });
    await mine();
    const playerTx = await buy(game, player);

    // Jam blocks b+2 to b+12+CAP. The player's purchase waits the whole time.
    const first11 = [];
    const rest = [];
    for (let i = 0; i < prices.length; i++) {
      const junk = await sendJunk(burner, game, bots, prices[i]);
      (i < P.JAM_GAS_PRICES_GWEI.length ? first11 : rest).push(...junk);
      await mine();
      expect(await receiptOf(playerTx)).to.equal(null);
    }

    // The oracle values match the blocks actually mined.
    for (let i = 0; i < planned.length; i++) {
      expect(await clearingPrice(b + 1 + i)).to.equal(planned[i]);
    }

    // The deadline stopped at the cap. The jam ends, the waiting purchase lands
    // one block later and is rejected.
    expect(await game.currentDeadline()).to.equal(BigInt(b + P.N + P.CAP));
    await mine();
    expect((await receiptOf(playerTx)).status).to.equal(0);

    // The attacker is paid the pot.
    const prize = await game.pot();
    const before = await ethers.provider.getBalance(attacker.address);
    await game.connect(deployer).endRound({ gasLimit: 800_000 });
    await mine();
    expect((await ethers.provider.getBalance(attacker.address)) - before).to.equal(prize);

    // Cost against prize, and how long the cap would have to be for the jam
    // to cost more than the prize at 501 gwei per block.
    const costFirst11 = await feesOf(first11);
    const costRest = await feesOf(rest);
    const cost = costFirst11 + costRest;
    const perBlock = costRest / BigInt(P.CAP);
    const breakEvenBlocks = (prize - costFirst11) / perBlock + 1n;
    const hours = (Number(breakEvenBlocks) * P.REAL_BLOCK_TIME_S) / 3600;
        const ratio = Number(prize / cost);
    say(
      `Jammed blocks : ${prices.length} (11 real + CAP ${P.CAP})`,
      `Jam cost      : ${eth(cost)} ETH   (first 11 blocks: ${eth(costFirst11)} ETH)`,
      `Prize         : ${eth(prize)} ETH   Prize / cost : ${ratio}x`,
      `Cost per extra block at ${P.CAP_JUNK_GAS_PRICE_GWEI} gwei : ${eth(perBlock)} ETH`,
      `Cap needed for the jam to cost more than the prize: ${Number(breakEvenBlocks).toLocaleString("en-US")} blocks (about ${hours.toFixed(1)} h)`,
      ""
    );
    result(`ATTACKER WINS   even with CAP = ${P.CAP}: ${eth(prize)} ETH prize for ${eth(cost)} ETH of junk (${ratio}x)`);
    

    expect(prize > cost).to.equal(true);
    expect(breakEvenBlocks > BigInt(P.CAP)).to.equal(true);
  });
});