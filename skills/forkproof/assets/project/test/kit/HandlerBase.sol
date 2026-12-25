// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Test} from "forge-std/Test.sol";

/// @notice A handler needs at least one actor.
error NoActors();
/// @notice The coverage walk's failure: this action never landed.
/// @param  action The action.
error NeverLanded(bytes32 action);

/**
 * @title  HandlerBase - The Base of an Invariant Campaign's Handler
 * @notice What every handler needs and none should rewrite: an actor picked from a fuzzed seed, a count of how often
 *         each action was called, landed, was refused (and with which error) and had nothing to do, a clock, and the
 *         assertion of the coverage walk. The concrete handler adds its actions, one external function each, and its
 *         ghost variables: what it knows moved, counted from the calls that landed and never read back from the app.
 *
 * @dev    THE SHAPE OF AN ACTION:
 *
 *             function deposit(uint256 actorSeed, uint256 amount) external act("deposit", actorSeed) {
 *                 uint256 held = token.balanceOf(actor);
 *                 if (held == 0) return _skip();
 *                 amount = _bound(amount, 1, held);
 *                 (bool ok,) = _try(address(vault), abi.encodeCall(Vault.deposit, (amount, actor)));
 *                 if (ok) ghostPaidIn += amount;
 *             }
 *
 *         A refused call is a counted outcome, never a revert of the handler: run the campaign with
 *         `fail_on_revert = true`, so that a handler that breaks fails the campaign instead of skipping states.
 *         A campaign in which nothing landed passes every invariant. The coverage walk (`assertLanded` after a
 *         deterministic run of every action) shows that the states were reached; `summary` prints the counts.
 *
 *         TIME. Move it with `_wait` and `_waitUntil` only. They leave it free by default: any second can hold a call.
 *         A chain has a block only every so many seconds. The environment variable `BLOCK_SECONDS` puts a whole
 *         campaign on such a grid, with no change of code:
 *
 *             BLOCK_SECONDS=12 forge test --match-path 'test/invariant/*'
 *
 *         A wait then ends at the next block, the block number moves by the blocks that passed, and actions that wait
 *         for nothing share one block. Run it at 12, and at the shorter times a chain you deploy on has or may get.
 */
abstract contract HandlerBase is Test {
    /// @dev The accounts that act.
    address[] internal actors;
    /// @dev Who acts in the running action. Every call the action makes is made as this account.
    address internal actor;
    /// @dev The running action.
    bytes32 internal action;

    /// @notice The actions called so far, in the order they were first called.
    bytes32[] public actionNames;
    /// @notice How often an action was called.
    mapping(bytes32 => uint256) public calls;
    /// @notice How often the call an action makes landed.
    mapping(bytes32 => uint256) public landed;
    /// @notice How often it was refused.
    mapping(bytes32 => uint256) public refused;
    /// @notice The same by error: the first four bytes of the revert data, zero when there were fewer.
    mapping(bytes32 => mapping(bytes4 => uint256)) public refusedWith;
    /// @notice How often an action had nothing to do and made no call.
    mapping(bytes32 => uint256) public skipped;

    /// @notice The seconds between two blocks of the campaign's chain; zero leaves time free.
    uint256 public blockSeconds = vm.envOr("BLOCK_SECONDS", uint256(0));

    constructor(address[] memory actors_) {
        if (actors_.length == 0) revert NoActors();
        actors = actors_;
    }

    /// @notice Count the action, pick its actor and make every call of the body as that actor.
    /// @param  name The action's name, at most 32 characters.
    /// @param  seed The fuzzed word the actor is picked from.
    modifier act(bytes32 name, uint256 seed) {
        if (calls[name]++ == 0) actionNames.push(name);
        action = name;
        actor = actors[seed % actors.length];
        vm.startPrank(actor);
        _;
        vm.stopPrank();
    }

    /// @notice Make the action's call and count how it ended.
    /// @param  target The contract called.
    /// @param  data The calldata.
    /// @return ok Whether it landed.
    /// @return answer What it returned, or its revert data.
    function _try(address target, bytes memory data) internal returns (bool ok, bytes memory answer) {
        (ok, answer) = target.call(data);
        if (ok) {
            ++landed[action];
        } else {
            ++refused[action];
            ++refusedWith[action][answer.length < 4 ? bytes4(0) : bytes4(answer)];
        }
    }

    /// @notice Count that the action had nothing to do: `return _skip();`.
    function _skip() internal {
        ++skipped[action];
    }

    /// @notice Let time pass inside the campaign.
    /// @param  seed The fuzzed word.
    /// @param  most The most seconds that may pass; on a grid of blocks, the most before the wait for the next block.
    function _wait(uint256 seed, uint256 most) internal {
        // Read through the cheatcode: the optimizer may keep one reading of `block.timestamp` for a whole function
        _waitUntil(vm.getBlockTimestamp() + _bound(seed, 0, most));
    }

    /// @notice Let time pass until `time`: a deadline, the end of a cooldown. Time never goes back.
    /// @dev    On a grid it stops at the first block that is not before `time`, and numbers it: the block number rises by
    ///         the blocks that passed, from whatever number the campaign began with. Off the grid only the clock moves.
    /// @param  time The time to reach.
    function _waitUntil(uint256 time) internal {
        uint256 now_ = vm.getBlockTimestamp();
        if (time < now_) time = now_;
        if (blockSeconds != 0) {
            time = (time + blockSeconds - 1) / blockSeconds * blockSeconds;
            vm.roll(vm.getBlockNumber() + time / blockSeconds - now_ / blockSeconds);
        }
        vm.warp(time);
    }

    /// @notice Put the campaign on a grid of blocks from the handler's own code, in place of the environment variable.
    /// @param  seconds_ The seconds between two blocks; zero leaves time free.
    function _setBlockSeconds(uint256 seconds_) internal {
        blockSeconds = seconds_;
    }

    /// @notice The coverage walk's assertion: the action landed at least once.
    /// @param  name The action.
    function assertLanded(bytes32 name) external view {
        if (landed[name] == 0) revert NeverLanded(name);
    }

    /// @notice Print one line for each action: `CALLS|<action>|<called>|<landed>|<refused>|<skipped>`.
    function summary() external {
        for (uint256 i; i < actionNames.length; ++i) {
            bytes32 name = actionNames[i];
            string memory line = string.concat("CALLS|", _text(name), "|", vm.toString(calls[name]));
            line = string.concat(line, "|", vm.toString(landed[name]), "|", vm.toString(refused[name]));
            emit log_string(string.concat(line, "|", vm.toString(skipped[name])));
        }
    }

    /// @dev The characters of a bytes32 up to its first zero byte.
    function _text(bytes32 word) private pure returns (string memory text) {
        uint256 n;
        while (n < 32 && word[n] != 0) ++n;
        bytes memory out = new bytes(n);
        for (uint256 i; i < n; ++i) out[i] = word[i];
        text = string(out);
    }
}
