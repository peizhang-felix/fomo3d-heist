// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title FomoLite: a minimal model of the Fomo3D round timer
/// @notice Every key purchase makes the buyer the current leader and restarts
///         the countdown. When the countdown runs out, the last buyer takes
///         the whole pot. This is the rule the August 2018 attacker exploited.
/// @dev Simplifications versus the real Fomo3D contract are listed in the
///      README. The most important one: the timer counts blocks, not seconds.
contract FomoLite {
    /// @notice Price of one key in wei. Fixed here; the real price rises.
    uint256 public immutable keyPrice;

    /// @notice Number of blocks a purchase adds before the round can end.
    uint256 public immutable roundBlocks;

    /// @notice Address that bought the most recent key. Wins if time runs out.
    address public lastBuyer;

    /// @notice Last block number in which a purchase is still accepted.
    uint256 public deadline;

    /// @notice Prize in wei, paid to `lastBuyer` when the round ends.
    uint256 public pot;

    /// @notice True once the prize has been paid.
    bool public ended;

    event KeyBought(address indexed buyer, uint256 blockNumber, uint256 newDeadline);
    event RoundEnded(address indexed winner, uint256 prize);

    /// @param _keyPrice Price of one key in wei.
    /// @param _roundBlocks Blocks added to the timer by each purchase.
    /// @dev Ether sent with deployment seeds the pot.
    constructor(uint256 _keyPrice, uint256 _roundBlocks) payable {
        keyPrice = _keyPrice;
        roundBlocks = _roundBlocks;
        pot = msg.value;
        deadline = block.number + _roundBlocks;
    }

    /// @notice True while purchases are still accepted.
    function roundLive() public view returns (bool) {
        return !ended && block.number <= deadline;
    }

    /// @notice Buy one key, become the leader and restart the countdown.
    function buyKey() external payable {
        require(roundLive(), "round over");
        require(msg.value >= keyPrice, "price");
        pot += msg.value;
        lastBuyer = msg.sender;
        deadline = block.number + roundBlocks;
        emit KeyBought(msg.sender, block.number, deadline);
    }

    /// @notice Pay the pot to the last buyer once the deadline has passed.
    function endRound() external {
        require(!ended, "already ended");
        // with no buyer the pot would go to address(0) and be lost.
        require(lastBuyer != address(0), "no buyer");
        require(block.number > deadline, "round live");
        ended = true;
        uint256 prize = pot;
        pot = 0;
        (bool ok, ) = lastBuyer.call{value: prize}("");
        require(ok, "payout failed");
        emit RoundEnded(lastBuyer, prize);
    }
}
