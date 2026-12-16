require("@nomicfoundation/hardhat-ethers");
const { BLOCK_GAS_LIMIT } = require("./config/params");

/** @type import('hardhat/config').HardhatUserConfig */
module.exports = {
  solidity: {
    compilers: [
      {
        version: "0.8.24",
        settings: {
          // The local chain runs the Berlin rules (see below), so the compiler
          // must not emit opcodes that were added later.
          evmVersion: "berlin",
          optimizer: { enabled: true, runs: 200 },
        },
      },
    ],
    // BaseFeeAccumulator reads block.basefee, an opcode added by the London
    // upgrade, so this one file is compiled for London. It is deployed only
    // on the EIP-1559 chain (hardhat.eip1559.config.js).
    overrides: {
      "contracts/BaseFeeAccumulator.sol": {
        version: "0.8.24",
        settings: { evmVersion: "london", optimizer: { enabled: true, runs: 200 } },
      },
    },
  },
  networks: {
    hardhat: {
      // Berlin has no EIP-1559 base fee: transactions carry one gas price
      // and miners take the highest bids first, as in August 2018.
      hardfork: "berlin",
      blockGasLimit: BLOCK_GAS_LIMIT,
      gasPrice: 1_000_000_000,
      // Blocks are mined only when a test asks for one, and the pending
      // transactions are ordered by gas price.
      mining: { auto: false, interval: 0, mempool: { order: "priority" } },
      accounts: { count: 10, accountsBalance: "1000000000000000000000000" },
    },
  },
  // slow: only flag a test's time in red if it takes over 10 s.
  mocha: { timeout: 120000, slow: 10000 },
};
