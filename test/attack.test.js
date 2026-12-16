// Part A: the block-stuffing attack on the unprotected game.
const { expect } = require("chai");
const { ethers } = require("hardhat");
const P = require("../config/params");
const { mine, mineTo, receiptOf, clearingPrice, sendJunk, buy, feesOf, eth, say, result, table } = require("./helpers");

describe("A. Attack: block stuffing against FomoLite", function () {
  let deployer, attacker, player, rival, bots, game, burner;

  beforeEach(async function () {
    let b1, b2, b3;
    [deployer, attacker, player, rival, b1, b2, b3] = await ethers.getSigners();
    bots = [b1, b2, b3];

    const Game = await ethers.getContractFactory("FomoLite", deployer);
    game = await Game.deploy(P.KEY_PRICE, P.ROUND_BLOCKS, { value: P.POT_SEED, gasLimit: 2_000_000 });
    const Burner = await ethers.getContractFactory("GasBurner", attacker);
    burner = await Burner.deploy(attacker.address, { gasLimit: 1_000_000 });
    await mine();
    await game.waitForDeployment();
    await burner.waitForDeployment();
  });

  /** The attacker buys one key at 11 gwei, as in the real last purchase. */
  async function attackerBuys() {
    await buy(game, attacker, 11n * P.GWEI);
    const b = await mine();
    expect(await game.lastBuyer()).to.equal(attacker.address);
    return b;
  }

  it("control: without stuffing, the next buyer takes the lead and wins", async function () {
    const b = await attackerBuys();

    const tx = await buy(game, player);
    await mine();
    expect((await receiptOf(tx)).status).to.equal(1);
    expect(await game.lastBuyer()).to.equal(player.address);

    await mineTo(b + 1 + P.ROUND_BLOCKS);
    const before = await ethers.provider.getBalance(player.address);
    const pot = await game.pot();
    await game.connect(deployer).endRound({ gasLimit: 200_000 });
    await mine();
    expect((await ethers.provider.getBalance(player.address)) - before).to.equal(pot);
    result("PLAYER WINS   with no jam, the next buyer takes the lead and is paid the pot");
  });

  it("attack: 11 stuffed blocks keep every other buyer out and the attacker wins", async function () {
    const b = await attackerBuys();

    // Block b+1 is left alone, as block 6,191,897 was.
    await mine();

    // A player now tries to buy at the normal price. The transaction waits.
    const playerTx = await buy(game, player);

    const rows = [];
    let jamFees = 0n;
    for (let i = 0; i < P.JAM_GAS_PRICES_GWEI.length; i++) {
      const price = P.JAM_GAS_PRICES_GWEI[i];
      const junk = await sendJunk(burner, game, bots, price);
      const n = await mine();
      const block = await ethers.provider.getBlock(n);

      // Every junk call failed and still paid for all of its gas.
      for (const tx of junk) {
        const r = await receiptOf(tx);
        expect(r.status).to.equal(0);
        expect(r.gasUsed).to.equal(BigInt(P.JUNK_GAS_LIMIT));
      }
      // The block is more than 80% junk, and the player is still waiting.
      expect(block.gasUsed * 10n > block.gasLimit * 8n).to.equal(true);
      expect(await receiptOf(playerTx)).to.equal(null);
      expect(await game.lastBuyer()).to.equal(attacker.address);
      expect(await clearingPrice(n)).to.equal(BigInt(price) * P.GWEI);

      const fee = await feesOf(junk);
      jamFees += fee;
      rows.push({
        block: `b+${n - b}`,
                "to deadline": b + P.ROUND_BLOCKS - n,
        "junk calls": junk.length,
        "block full": `${((Number(block.gasUsed) / Number(block.gasLimit)) * 100).toFixed(1)}%`,
        "gas price (gwei)": price,
        "fee (ETH)": eth(fee),
      });
    }

    // The deadline block has now been mined. The attacker stops paying.
    expect(await ethers.provider.getBlockNumber()).to.equal(b + P.ROUND_BLOCKS);

    // The same bot call is now cheap, because the round is no longer live.
    const lateJunk = await burner.connect(bots[0]).burn(await game.getAddress(), {
      gasLimit: P.JUNK_GAS_LIMIT,
      gasPrice: 11n * P.GWEI,
    });
    await mine();
    const lateReceipt = await receiptOf(lateJunk);
    expect(lateReceipt.status).to.equal(1);
    expect(lateReceipt.gasUsed < 40_000n).to.equal(true);

    // The player's purchase finally gets in, one block too late.
    expect((await receiptOf(playerTx)).status).to.equal(0);

    const pot = await game.pot();
    const before = await ethers.provider.getBalance(attacker.address);
    await game.connect(deployer).endRound({ gasLimit: 200_000 });
    await mine();
    expect((await ethers.provider.getBalance(attacker.address)) - before).to.equal(pot);

    const calls = rows.reduce((sum, r) => sum + r["junk calls"], 0);
    const ratio = (Number(pot) / Number(jamFees)).toFixed(0);
    say("Per-block record of the jam (toy chain)", "");
    table(rows, { block: "total", "junk calls": calls, "fee (ETH)": eth(jamFees) });
    say(
      "",
      `Jam cost     : ${eth(jamFees)} ETH   (real: 19.434 ETH)`,
      `Prize        : ${eth(pot)} ETH   (real: 10,469.640 ETH)`,
      `Prize / cost : ${ratio}x   (real: 539x)`,
      ""
    );
    result(`ATTACKER WINS   ${eth(pot)} ETH prize for ${eth(jamFees)} ETH of junk (${ratio}x)`);
  });

  it("limit of the attack: one buyer who outbids the junk breaks the jam", async function () {
    const b = await attackerBuys();
    await mine();

    // Eight stuffed blocks, as before.
    for (let i = 0; i < 8; i++) {
      await sendJunk(burner, game, bots, P.JAM_GAS_PRICES_GWEI[i]);
      await mine();
    }
    expect(await game.lastBuyer()).to.equal(attacker.address);

    // In the ninth, a rival bids far above the 501 gwei junk. In the real
    // attack a player did this at 5,560 gwei and failed only because the
    // purchase ran out of gas (379,000 limit, about 382,800 needed).
    const junk = await sendJunk(burner, game, bots, 501);
    const rivalTx = await buy(game, rival, 5560n * P.GWEI);
    const n = await mine();

    const r = await receiptOf(rivalTx);
    expect(r.status).to.equal(1);
    expect(r.index).to.equal(0);
    expect(await game.lastBuyer()).to.equal(rival.address);
    expect(await game.deadline()).to.equal(BigInt(n + P.ROUND_BLOCKS));
    expect(n).to.be.lessThan(b + P.ROUND_BLOCKS);

    // The bot sees it has lost the lead and stops burning gas.
    for (const tx of junk) {
      const jr = await receiptOf(tx);
      expect(jr.status).to.equal(1);
      expect(jr.gasUsed < 40_000n).to.equal(true);
    }
    result("JAM BROKEN   a rival paying 5,560 gwei got in and took the lead; the bot stopped");
  });
});
