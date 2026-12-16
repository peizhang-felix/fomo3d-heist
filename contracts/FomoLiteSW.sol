// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @notice Source of the per-block congestion signal.
interface ICongestionOracle {
    function isCongested(uint256 blockNumber, uint256 maximumBaseFee) external view returns (bool);
}

/// @title FomoLiteSW: FomoLite with a sliding-window deadline
/// @notice Same game as FomoLite, with one change: the round cannot end while
///         the blocks just before the deadline were congested. The deadline
///         moves back one block at a time until the last N blocks contain at
///         least K calm ones, or until it has moved CAP blocks.
/// @dev Follows Lotem, Azouvi, McCorry and Zohar, "Sliding Window Challenge
///      Process for Congestion Detection" (arXiv 2201.09009): Definition 11
///      for the K-of-N test and section 4.3 for the one-block extension.
///      K counts CALM blocks. The authors' repository
///      (github.com/stonecoldpat/slidingwindow) counts congested blocks
///      instead; the equivalent setting there is k = N - K + 1.
contract FomoLiteSW {
    /// @notice Price of one key in wei.
    uint256 public immutable keyPrice;

    /// @notice Window length in blocks (N). Also the length of the timer.
    uint256 public immutable windowBlocks;

    /// @notice Calm blocks required inside the window before the round ends (K).
    uint256 public immutable calmNeeded;

    /// @notice Fee threshold in wei (theta). A block above it is congested.
    uint256 public immutable theta;

    /// @notice Most blocks the deadline can move past its initial value.
    uint256 public immutable cap;

    /// @notice Contract that reports each block's fee signal.
    ICongestionOracle public immutable oracle;

    /// @notice Address that bought the most recent key.
    address public lastBuyer;

    /// @notice Deadline set by the last purchase, before any extension.
    uint256 public initialDeadline;

    /// @notice Prize in wei.
    uint256 public pot;

    /// @notice True once the prize has been paid.
    bool public ended;

    event KeyBought(address indexed buyer, uint256 blockNumber, uint256 initialDeadline);
    event RoundEnded(address indexed winner, uint256 prize, uint256 finalDeadline);

    /// @dev Ether sent with deployment seeds the pot.
    constructor(
        uint256 _keyPrice,
        uint256 _windowBlocks,
        uint256 _calmNeeded,
        uint256 _theta,
        uint256 _cap,
        address _oracle
    ) payable {
        require(_calmNeeded >= 1 && _calmNeeded <= _windowBlocks, "K must be in 1..N");
        keyPrice = _keyPrice;
        windowBlocks = _windowBlocks;
        calmNeeded = _calmNeeded;
        theta = _theta;
        cap = _cap;
        oracle = ICongestionOracle(_oracle);
        pot = msg.value;
        initialDeadline = block.number + _windowBlocks;
    }

    /// @notice The deadline after the sliding-window rule has been applied.
    /// @return d Last block in which a purchase is accepted, as far as the
    ///         blocks mined so far can tell.
    /// @dev Only finished blocks are inspected (d < block.number). If the
    ///      result equals the current block, the round is still open and the
    ///      deadline may move again once this block is finished.
    function currentDeadline() public view returns (uint256 d) {
        d = initialDeadline;
        uint256 latest = initialDeadline + cap;

        // The window always ends at d and holds the N blocks before it.
        // It never reaches back past the block after the last purchase.
        if (d >= block.number) return d;

        // Count the calm blocks in the first window.
        uint256 calm = 0;
        for (uint256 b = d + 1 - windowBlocks; b <= d; b++) {
            if (!oracle.isCongested(b, theta)) calm++;
        }

        // Slide the window forward one block at a time.
        while (calm < calmNeeded && d < latest && d < block.number) {
            // The oldest block leaves the window.
            if (!oracle.isCongested(d + 1 - windowBlocks, theta)) calm--;
            d++;
            // The new block enters it, if it is already finished.
            if (d >= block.number) break;
            if (!oracle.isCongested(d, theta)) calm++;
        }
    }

    /// @notice True while purchases are still accepted.
    function roundLive() public view returns (bool) {
        return !ended && block.number <= currentDeadline();
    }

    /// @notice Buy one key, become the leader and restart the countdown.
    function buyKey() external payable {
        require(roundLive(), "round over");
        require(msg.value >= keyPrice, "price");
        pot += msg.value;
        lastBuyer = msg.sender;
        initialDeadline = block.number + windowBlocks;
        emit KeyBought(msg.sender, block.number, initialDeadline);
    }

    /// @notice Pay the pot to the last buyer once the extended deadline has passed.
    function endRound() external {
        require(!ended, "already ended");
        //  with no buyer the pot would go to address(0) and be lost.
        require(lastBuyer != address(0), "no buyer");
        uint256 d = currentDeadline();
        require(block.number > d, "round live");
        ended = true;
        uint256 prize = pot;
        pot = 0;
        (bool ok, ) = lastBuyer.call{value: prize}("");
        require(ok, "payout failed");
        emit RoundEnded(lastBuyer, prize, d);
    }
}
