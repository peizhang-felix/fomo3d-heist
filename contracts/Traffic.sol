// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title Traffic: ordinary users on the EIP-1559 chain
/// @notice Each call uses all the gas it is given. With half a block per call
///         (the EIP-1559 target), the base fee stays level before the attack.
contract Traffic {
    /// @notice Use up all the gas given, like normal transactions filling a block.
    function work() external {
        while (gasleft() > 6_000) {}
    }
}