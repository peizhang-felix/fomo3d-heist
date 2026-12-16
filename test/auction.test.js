// Part D: the same attack and defence on a second contract, a timed auction.
const { expect } = require("chai");
const { ethers } = require("hardhat");
const P = require("../config/params");
const { mine, receiptOf, clearingPrice, feesOf, eth, say, result } = require("./helpers");

describe("D. Auction: the attack is not specific to Fomo3D", function () {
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
  });

  /** The attacker bids 0.1 ETH, an honest 50 ETH bid waits, 11 blocks are jammed. */
  async function auctionHeist(auction) {
    // d is the deployment block. Bidding closes after block d + 12.
    const d = await mine();
    await auction.connect(attacker).bid({ value: P.CHEAP_BID, gasLimit: P.BID_GAS, gasPrice: 11n * P.GWEI });
    await mine();
    const fairBid = await auction.connect(player).bid({ value: P.FAIR_BID, gasLimit: P.BID_GAS, gasPrice: P.PLAYER_GAS_PRICE });

    // Real escalation: 11, 11, 21, 21, 21, 190, 190, 501, 501, 501, 501 gwei.
    const prices = [];
    const junk = [];
    for (const gwei of P.JAM_GAS_PRICES_GWEI) {
      for (const bot of bots) {
        junk.push(await burner.connect(bot).burn(await auction.getAddress(), { gasLimit: P.FULL_JUNK_GAS, gasPrice: BigInt(gwei) * P.GWEI }));
      }
      prices.push(await clearingPrice(await mine()));
    }
    // The honest bid is still waiting.
    expect(await receiptOf(fairBid)).to.equal(null);
    return { d, fairBid, prices, junk };
  }

    it("A1. TimedAuction: the bot wins with 0.1 ETH while a 50 ETH bid waits", async function () {
    const Auction = await ethers.getContractFactory("TimedAuction", deployer);
    const auction = await Auction.deploy(P.AUCTION_BLOCKS, { gasLimit: 1_000_000 });
    const { fairBid, junk } = await auctionHeist(auction);
    // The jam is over, but bidding has closed.
    await mine();

    expect((await receiptOf(fairBid)).status).to.equal(0);
    expect(await auction.highestBidder()).to.equal(attacker.address);
    expect(await auction.highestBid()).to.equal(P.CHEAP_BID);

    // What the jam cost the bot, against the bid it kept out.
    const cost = await feesOf(junk);
    say(`Jam cost: ${eth(cost)} ETH to keep out a bid ${eth(P.FAIR_BID - P.CHEAP_BID)} ETH higher`);
    result(`ATTACKER WINS   a 0.1 ETH bid beat a 50 ETH bid, for ${eth(cost)} ETH of junk`);
  });

  it("A2. TimedAuctionSW: the sliding window protects it, the 50 ETH bid wins", async function () {
    const Auction = await ethers.getContractFactory("TimedAuctionSW", deployer);
    const auction = await Auction.deploy(P.AUCTION_BLOCKS, P.N, P.K, P.THETA, P.CAP, await oracle.getAddress(), {
      gasLimit: 2_000_000,
    });
    const { d, fairBid, prices } = await auctionHeist(auction);
    // Give the oracle the real fee of each block after the attacker's bid.
    await oracle.setBlocks(d + 2, prices, { gasLimit: 3_000_000, gasPrice: 20n * P.GWEI });
    // The jam is over. The deadline was pushed later, so the waiting bid is
    // still accepted.
    await mine();

    expect((await receiptOf(fairBid)).status).to.equal(1);
    expect(await auction.highestBidder()).to.equal(player.address);
    result("PLAYER WINS   the deadline moved and the 50 ETH bid was accepted");
  });
});