// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {ITokenHooks} from "./HostileTokens.sol";

// Counterparts that are not tokens. Each can act as a caller too (it is a {Forwarder}), so one contract can hold a
// position in the app and be hostile when it is paid. {ReturnBomb} is the one exception: it only answers.

/// @notice The receiver refuses what it is sent.
error ReceiverRefuses();

/**
 * @title  Forwarder - A Contract Wallet
 * @notice Forwards any call as itself, one or several in one transaction, and passes a refusal on whole. Aim it at
 *         every entry point: a caller may be a contract, `msg.sender` is then not the account that signed, and two
 *         calls may share one transaction whether or not the test is isolated (`batch`).
 */
contract Forwarder {
    /// @notice One call of a batch.
    struct Step {
        address target;
        uint256 value;
        bytes data;
    }

    /// @notice Call `target` as this contract.
    /// @return answer What the call returned.
    function forward(address target, uint256 value, bytes memory data) public payable returns (bytes memory answer) {
        bool ok;
        (ok, answer) = target.call{value: value}(data);
        if (!ok) {
            assembly ("memory-safe") {
                revert(add(answer, 0x20), mload(answer))
            }
        }
    }

    /// @notice Make several calls as this contract, in one transaction. One refusal reverts them all.
    /// @return answers What each call returned.
    function batch(Step[] calldata steps) external payable returns (bytes[] memory answers) {
        answers = new bytes[](steps.length);
        for (uint256 i; i < steps.length; ++i) {
            answers[i] = forward(steps[i].target, steps[i].value, steps[i].data);
        }
    }

    receive() external payable virtual {}
}

/**
 * @title  RefusingReceiver - A Payee That Refuses to Be Paid
 * @notice Refuses the native coin, and refuses a token whose transfer calls its receiver ({HookToken} with the
 *         receive hook on). Aim it at every payout: it may stop its own call, and it must never stop somebody else's.
 */
contract RefusingReceiver is Forwarder, ITokenHooks {
    receive() external payable override {
        revert ReceiverRefuses();
    }

    function tokensToSend(address, address, uint256) external pure {}

    function tokensReceived(address, address, uint256) external pure {
        revert ReceiverRefuses();
    }
}

/**
 * @title  ReentrantActor - A Counterpart That Calls Back
 * @notice Whenever its code runs (the coin arrives, a token hook calls it, or the app calls any function on it) it
 *         calls `target` with the calldata the test armed, at most `times` times, and records whether that inner call
 *         succeeded. When the inner call is refused it either goes on as if nothing happened (`passOn` false: the
 *         outer call may land) or reverts with the same data (`passOn` true: the outer call meets the refusal). Aim
 *         both at every payout and at every dependency the app calls. Read `entered` first: a test in which the actor
 *         never called back proves nothing.
 * @dev    The record is storage: when the OUTER call reverts, the record of the inner one reverts with it.
 */
contract ReentrantActor is Forwarder, ITokenHooks {
    address private _target;
    bytes private _data;
    bool private _passOn;

    /// @notice How many more times it will call back.
    uint256 public times;
    /// @notice How many times it called back.
    uint256 public entered;
    /// @notice How many of those calls succeeded.
    uint256 public succeeded;
    /// @notice What the last of those calls returned, or its revert data.
    bytes public lastAnswer;

    /// @notice Set the call it makes, how many times it makes it, and whether a refusal of it is passed on.
    function arm(address target, bytes calldata data, uint256 times_, bool passOn) external {
        (_target, _data, times, _passOn) = (target, data, times_, passOn);
    }

    receive() external payable override {
        _again();
    }

    fallback() external payable {
        _again();
    }

    function tokensToSend(address, address, uint256) external {
        _again();
    }

    function tokensReceived(address, address, uint256) external {
        _again();
    }

    function _again() private {
        if (times == 0) return;
        --times;
        ++entered;
        (bool ok, bytes memory answer) = _target.call(_data);
        if (ok) ++succeeded;
        lastAnswer = answer;
        if (!ok && _passOn) {
            assembly ("memory-safe") {
                revert(add(answer, 0x20), mload(answer))
            }
        }
    }
}

/**
 * @title  ReturnBomb - A Counterpart That Answers With Very Large Data
 * @notice Answers every call with `size` zero bytes, as a success or as a revert. The caller pays for the memory if
 *         it copies them. Aim it at every address the app calls and does not control: with a success, with a revert,
 *         and at every `catch` that names its data.
 */
contract ReturnBomb {
    /// @notice How many bytes it answers.
    uint256 public immutable size;
    /// @notice Whether it answers as a revert.
    bool public immutable reverts;

    constructor(uint256 size_, bool reverts_) {
        (size, reverts) = (size_, reverts_);
    }

    receive() external payable {
        _answer();
    }

    fallback() external payable {
        _answer();
    }

    function _answer() private view {
        (uint256 n, bool bad) = (size, reverts);
        assembly {
            if bad { revert(0, n) }
            return(0, n)
        }
    }
}
