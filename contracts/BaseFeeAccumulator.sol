// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title BaseFeeAccumulator: an on-chain record of past base fees
/// @notice The EVM lets a contract read only the current block's base fee.
///         This contract keeps a record, one value per block, so that the
///         sliding-window deadline can ask about past blocks. Anyone may call
///         `record` once per block. It replaces the trusted
///         CongestionOracleMock on a chain with EIP-1559.
/// @dev Fail-safe: a block that nobody recorded counts as congested. An
///      attacker who stuffs blocks so fully that `record` cannot get in
///      therefore lengthens the deadline instead of ending the round.
contract BaseFeeAccumulator {
    /// @notice Base fee in wei recorded for each block number.
    /// @dev 0 means "not recorded". A real base fee is never 0.
    mapping(uint256 => uint256) public baseFeeAt;

    /// @notice Record the current block's base fee, if nobody has yet.
    /// @dev The first call in a block writes one fresh storage slot.
    function record() external {
        if (baseFeeAt[block.number] == 0) {
            baseFeeAt[block.number] = block.basefee;
        }
    }

    /// @notice Should the caller treat this block as congested?
    /// @param blockNumber Block to check.
    /// @param maximumBaseFee Threshold in wei (theta).
    /// @return True if the block was not recorded or its base fee is above
    ///         the threshold.
    function isCongested(uint256 blockNumber, uint256 maximumBaseFee) external view returns (bool) {
        uint256 fee = baseFeeAt[blockNumber];
        return fee == 0 || fee > maximumBaseFee;
    }
}
