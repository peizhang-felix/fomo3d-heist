// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title CongestionOracleMock: a per-block fee signal for tests
/// @notice Stores one fee value per block and answers "was this block
///         congested?". On Ethereum today the value would be the block's
///         EIP-1559 base fee. For 2018 data it is the "80% clearing price":
///         the highest gas price p such that transactions paying at least p
///         fill 80% of the block.
/// @dev Rewritten for Solidity 0.8 from BlockchainMock.sol in
///      github.com/stonecoldpat/slidingwindow, the code that accompanies
///      Lotem, Azouvi, McCorry and Zohar, "Sliding Window Challenge Process
///      for Congestion Detection" (arXiv 2201.09009). The original keeps the
///      fees in an array that starts at index 0. This version keys them by
///      block number so they line up with the local chain.
contract CongestionOracleMock {
    /// @notice Fee signal in wei for each block number. Unset blocks read 0.
    mapping(uint256 => uint256) public baseFeeOf;

    /// @notice Record the fee signal for consecutive blocks.
    /// @param firstBlock Block number the first value belongs to.
    /// @param fees Fee signal in wei, one value per block.
    function setBlocks(uint256 firstBlock, uint256[] calldata fees) external {
        for (uint256 i = 0; i < fees.length; i++) {
            baseFeeOf[firstBlock + i] = fees[i];
        }
    }

    /// @notice Should the caller treat this block as congested?
    /// @param blockNumber Block to check.
    /// @param maximumBaseFee Threshold in wei (theta in the paper).
    function isCongested(uint256 blockNumber, uint256 maximumBaseFee) external view returns (bool) {
        return baseFeeOf[blockNumber] > maximumBaseFee;
    }
}
