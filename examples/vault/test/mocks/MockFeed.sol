// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IPriceFeed} from "../../src/Interfaces.sol";

/// @notice The feed's own refusal, when the test switches it off.
error FeedDown();

/// @title  MockFeed - A Price Feed Whose Answer the Test Writes
/// @notice Answers the price and the time the test set, or reverts while it is `down`.
contract MockFeed is IPriceFeed {
    int256 public price;
    uint256 public updatedAt;
    bool public down;

    constructor(int256 price_) {
        (price, updatedAt) = (price_, block.timestamp);
    }

    function set(int256 price_, uint256 updatedAt_) external {
        (price, updatedAt) = (price_, updatedAt_);
    }

    function setDown(bool down_) external {
        down = down_;
    }

    function latestRoundData() external view returns (uint80, int256, uint256, uint256, uint80) {
        if (down) revert FeedDown();
        return (1, price, updatedAt, updatedAt, 1);
    }
}
