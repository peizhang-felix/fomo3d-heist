// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "./TimedAuction.sol";

/// @notice Source of the per-block congestion signal.
interface ICongestion {
    function isCongested(uint256 blockNumber, uint256 theta) external view returns (bool);
}

/// @title TimedAuctionSW: TimedAuction with a sliding-window deadline
/// @notice Same auction, with one change: if too many blocks before the
///         deadline were congested, the deadline is pushed later, one block
///         at a time.
/// @dev Same rule and loop as FomoLiteSW.currentDeadline() (Lotem et al.,
///      Definition 11 and section 4.3).
contract TimedAuctionSW is TimedAuction {
    /// @notice Window length in blocks (N).
    uint256 public immutable N;

    /// @notice Calm blocks required inside the window (K).
    uint256 public immutable K;

    /// @notice Fee threshold in wei. A block above it is congested.
    uint256 public immutable theta;

    /// @notice Most blocks the deadline can move past its initial value.
    uint256 public immutable cap;

    /// @notice Contract that reports each block's fee signal.
    ICongestion public immutable oracle;

    constructor(uint256 durationBlocks, uint256 n, uint256 k, uint256 _theta, uint256 _cap, address _oracle)
        TimedAuction(durationBlocks)
    {
        // The window must fit inside the auction.
        require(durationBlocks >= n, "window longer than auction");
        N = n;
        K = k;
        theta = _theta;
        cap = _cap;
        oracle = ICongestion(_oracle);
    }

    /// @notice The deadline after the sliding-window rule has been applied.
    function currentDeadline() public view override returns (uint256 d) {
        d = deadline;

        // The deadline block has not been mined yet.
        if (d >= block.number) return d;

        // Count the calm blocks in the first window.
        uint256 calm = 0;
        for (uint256 b = d + 1 - N; b <= d; b++) {
            if (!oracle.isCongested(b, theta)) calm++;
        }

        // Slide the window forward one block at a time.
        while (calm < K && d < deadline + cap && d < block.number) {
            // The oldest block leaves the window.
            if (!oracle.isCongested(d + 1 - N, theta)) calm--;
            d++;
            // The new block enters it, if it is already finished.
            if (d >= block.number) break;
            if (!oracle.isCongested(d, theta)) calm++;
        }
    }
}