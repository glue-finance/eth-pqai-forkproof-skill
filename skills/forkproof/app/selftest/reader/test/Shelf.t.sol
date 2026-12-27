// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Shelf, Empty, Missing, Busy} from "../src/Shelf.sol";

interface Vm {
    function expectRevert(bytes4 selector) external;
    function expectEmit() external;
    function prank(address who) external;
    function recordLogs() external;
    function getRecordedLogs() external returns (Log[] memory);
}

struct Log {
    bytes32[] topics;
    bytes data;
    address emitter;
}

/// The self-test reads what each test expects from which call. It runs none of them.
contract ShelfTest {
    Vm internal constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));
    Shelf internal shelf;

    event Dropped(uint256 indexed id);
    bytes32 internal constant LISTED = keccak256("Listed(address)");       // the topic kept under a name of the test's own

    function _listed() internal {
        Log[] memory logs = vm.getRecordedLogs();
        assert(logs[0].topics[0] == LISTED);
    }

    function _expectEmpty() internal {
        vm.expectRevert(Empty.selector);
    }

    function _putAs(address who, uint256 id, uint256 amount) internal {
        vm.prank(who);
        shelf.put(id, amount);
    }

    function test_SH1_a_put_lands() external {
        shelf.put(1, 500);
    }

    /// The expectation is in a helper, the call is in another: the call after the expectation is `put`.
    function test_SH2_an_empty_put_is_refused() external {
        _expectEmpty();
        _putAs(address(7), 1, 0);
    }

    /// It calls `drop` and names `Missing`, and expects `Missing` from `move`.
    function test_SH3_a_move_of_nothing_is_refused() external {
        shelf.put(1, 500);
        shelf.drop(1);
        vm.expectRevert(Missing.selector);
        shelf.move(1, 2);
    }

    /// The event, by the topic of the recorded log: about the call before the comparison.
    function test_SH4_a_drop_is_announced() external {
        shelf.put(1, 500);
        vm.recordLogs();
        shelf.drop(1);
        Log[] memory logs = vm.getRecordedLogs();
        assert(logs[0].topics[0] == keccak256("Dropped(uint256)"));
    }

    /// The same event, expected before the call.
    function test_SH5_a_drop_is_expected() external {
        shelf.put(1, 500);
        vm.expectEmit();
        emit Dropped(1);
        shelf.drop(1);
    }

    function testFuzz_SH6_any_amount_is_booked(uint256 amount) external {
        shelf.put(1, amount);
    }

    /// The topic is a constant of the test, compared in a helper after the call.
    function test_SH8_a_listing_is_announced() external {
        vm.recordLogs();
        shelf.list(address(shelf.TOKEN()));
        _listed();
    }

    /// Caught, then compared: about the call that was tried.
    function test_SH7_a_second_seal_is_refused() external {
        shelf.seal(1);
        try shelf.seal(1) {
            revert("sealed twice");
        } catch (bytes memory why) {
            assert(bytes4(why) == Busy.selector);
        }
    }
}
