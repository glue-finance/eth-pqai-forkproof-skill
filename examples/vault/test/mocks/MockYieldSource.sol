// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IYieldSource} from "../../src/Interfaces.sol";
import {PlainToken} from "../kit/HostileTokens.sol";

/// @notice The source's own refusal, when the test switches it off.
error SourceDown();

/// @title  MockYieldSource - A Yield Source Whose Yield the Test Writes
/// @notice Each `harvest` mints the yield the test set and sends it to its caller, once, or reverts while it is
///         `down`.
contract MockYieldSource is IYieldSource {
    PlainToken public immutable token;
    uint256 public ready;
    bool public down;

    constructor(PlainToken token_) {
        token = token_;
    }

    /// @notice Set the yield the next `harvest` sends.
    function setReady(uint256 ready_) external {
        ready = ready_;
    }

    function setDown(bool down_) external {
        down = down_;
    }

    function harvest() external {
        if (down) revert SourceDown();
        uint256 amount = ready;
        ready = 0;
        if (amount == 0) return;
        token.mint(address(this), amount);
        // The answer is not read: some of the kit's tokens give none
        (bool ok, bytes memory answer) = address(token).call(abi.encodeCall(PlainToken.transfer, (msg.sender, amount)));
        if (!ok) {
            assembly ("memory-safe") {
                revert(add(answer, 0x20), mload(answer))
            }
        }
    }
}
