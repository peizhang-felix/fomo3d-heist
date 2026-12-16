// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title TimedAuction: a second contract with a deadline
/// @notice Whoever holds the highest bid when the deadline passes wins. This is
///         the same weak point as FomoLite, so the same bot can jam it.
/// @dev Simplified: outbid bidders are not refunded.
contract TimedAuction {
    /// @notice Address with the highest bid so far.
    address public highestBidder;

    /// @notice Highest bid so far, in wei.
    uint256 public highestBid;

    /// @notice Last block in which a bid is accepted.
    uint256 public immutable deadline;

    constructor(uint256 durationBlocks) {
        deadline = block.number + durationBlocks;
    }

    /// @notice Last block in which a bid is accepted.
    /// @dev TimedAuctionSW replaces this with the sliding-window rule.
    function currentDeadline() public view virtual returns (uint256) {
        return deadline;
    }

    /// @notice Place a bid higher than the current one.
    function bid() external payable {
        require(block.number <= currentDeadline(), "auction over");
        require(msg.value > highestBid, "bid too low");
        highestBidder = msg.sender;
        highestBid = msg.value;
    }

    /// @notice The current highest bidder. Named lastBuyer so GasBurner can call it.
    function lastBuyer() external view returns (address) {
        return highestBidder;
    }

    /// @notice True while bids are still accepted. GasBurner also calls this.
    function roundLive() external view returns (bool) {
        return block.number <= currentDeadline();
    }
}