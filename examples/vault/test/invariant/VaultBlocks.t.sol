// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {VaultWorld} from "../VaultWorld.sol";
import {VaultHandler} from "./VaultInvariant.t.sol";
import {HandlerBase} from "../kit/HandlerBase.sol";

/**
 * @title  Clock - A Handler With No Action, Only Its Clock
 * @notice The two waits of the kit's handler behind external calls, with the grid set by the test.
 */
contract Clock is HandlerBase {
    constructor(address[] memory actors_) HandlerBase(actors_) {}

    /// @notice Put the clock on a grid, or take it off with zero.
    function grid(uint256 seconds_) external {
        _setBlockSeconds(seconds_);
    }

    /// @notice Wait up to `most` seconds.
    function wait_(uint256 seed, uint256 most) external {
        _wait(seed, most);
    }

    /// @notice Wait until a time.
    function until(uint256 time) external {
        _waitUntil(time);
    }
}

/**
 * @title  VaultBlocks - VB1-VB4: the clock of a campaign, free and on a grid of blocks
 * @notice A chain has a block only every so many seconds. The handler's clock is held to that when the campaign asks
 *         for it, and one walk of the vault's own handler runs on the grid. To run the whole campaign on it:
 *         `BLOCK_SECONDS=12 forge test --match-path 'test/invariant/*'`.
 */
contract VaultBlocksTest is VaultWorld {
    Clock internal clock;

    function setUp() public override {
        super.setUp();
        clock = new Clock(_actors());
        vm.roll(1_000);
    }

    /// @notice VB1: on a grid every wait ends at a block's time, and the block number moves by the blocks that passed.
    /// @param  seed The fuzzed length of the wait.
    /// @param  pick Picks the time between two blocks: 12 seconds, or one of the shorter ones.
    function testFuzz_VB1_aWaitEndsAtABlock(uint256 seed, uint256 pick) public {
        uint256 step = [uint256(12), 8, 6, 4, 2, 1][pick % 6];
        clock.grid(step);
        uint256 first = T0 / step;
        for (uint256 i; i < 8; ++i) {
            uint256 before = vm.getBlockTimestamp();
            uint256 number = vm.getBlockNumber();
            uint256 length = uint256(keccak256(abi.encode(seed, i))) % 301;
            clock.until(before + length);
            uint256 time = vm.getBlockTimestamp();
            assertEq(time % step, 0, "VB1: a block's time");
            assertGe(time, before + length, "VB1: not before the wait is over");
            assertLt(time, before + length + step, "VB1: and the first block after it");
            assertEq(vm.getBlockNumber() - number, time / step - before / step, "VB1: the blocks that passed");
        }
        assertEq(vm.getBlockNumber() - 1_000, vm.getBlockTimestamp() / step - first, "VB1: and none lost in between");
    }

    /// @notice VB2: two actions that wait for nothing share one block, and time never goes back.
    function test_VB2_noWaitIsTheSameBlock() public {
        clock.grid(12);
        clock.wait_(7, 0);
        assertEq(vm.getBlockTimestamp(), T0, "VB2: the same time");
        assertEq(vm.getBlockNumber(), 1_000, "VB2: the same block");
        clock.until(T0 - 100);
        assertEq(vm.getBlockTimestamp(), T0, "VB2: a time that is past does not move it");
        // CONTROL: one second of waiting is the next block, twelve seconds on
        clock.until(T0 + 1);
        assertEq(vm.getBlockTimestamp(), T0 + 12, "VB2: control, the next block's time");
        assertEq(vm.getBlockNumber(), 1_001, "VB2: control, and its number");
    }

    /// @notice VB3: off the grid any second can hold a call, and the block number stays.
    function test_VB3_offTheGridTimeIsFree() public {
        clock.grid(0);
        clock.until(T0 + 7);
        assertEq(vm.getBlockTimestamp(), T0 + 7, "VB3: the second asked for");
        assertEq(vm.getBlockNumber(), 1_000, "VB3: the number is the campaign's to move");
    }

    /// @notice VB4: the setting reaches a campaign from the environment: `BLOCK_SECONDS` is what the handler opens with.
    function test_VB4_theSettingComesFromTheEnvironment() public {
        address[] memory everyone = _actors();
        VaultHandler handler = new VaultHandler(vault, token, source, owner, everyone);
        assertEq(handler.blockSeconds(), vm.envOr("BLOCK_SECONDS", uint256(0)), "VB4: what the command says");
        // A walk of the vault's own handler, on whatever clock the command chose
        handler.deposit(0, 1_000_000e6, 1, 1_234);
        uint256 step = handler.blockSeconds();
        uint256 waited = vm.getBlockTimestamp() - T0;
        if (step == 0) assertEq(waited, 1_234, "VB4: no grid, the second asked for");
        else assertEq(waited, (1_234 + step - 1) / step * step, "VB4: a grid, the first block after it");
    }
}
