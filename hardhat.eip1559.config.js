// The same chain as hardhat.config.js, but on the EIP-1559 (London) rules,
// where every block has a base fee. Used only by test-eip1559/eip1559.test.js.
const base = require("./hardhat.config");
const { START_BASE_FEE } = require("./config/params");

module.exports = {
  ...base,
  networks: {
    hardhat: {
      ...base.networks.hardhat,
      // London is the 2021 upgrade that added EIP-1559. Transactions pay the
      // base fee plus a tip instead of one gas price.
      hardfork: "london",
      gasPrice: undefined,
      initialBaseFeePerGas: Number(START_BASE_FEE),
    },
  },
};