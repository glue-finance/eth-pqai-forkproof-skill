// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Desk, IDeskReads, IHost, Refused, Shut} from "../src/Desk.sol";
import {Launcher} from "../src/Others.sol";

interface Vm {
    function expectRevert(bytes4 selector) external;
    function expectEmit() external;
    function recordLogs() external;
    function getRecordedLogs() external returns (Log[] memory);
}

struct Log {
    bytes32[] topics;
    bytes data;
    address emitter;
}

/// The self-test reads which functions each test reaches and what it names. It runs none of them.
contract DeskTest {
    Vm internal constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));
    Desk internal desk;
    Launcher internal launcher;

    function test_RD1_the_owner_sets_the_fee() external {
        desk.setFee(7);
    }

    function test_RD2_a_stranger_is_refused_the_fee() external {
        vm.expectRevert(Refused.selector);
        desk.setFee(7);
    }

    function test_RD3_opening_books_the_amount() external {
        desk.open(5);
    }

    function test_RD4_a_read_goes_through_the_fallback() external view {
        IDeskReads(address(desk)).feeOf();
    }

    function test_RD5_the_coin_of_a_stranger_is_refused() external {
        vm.expectRevert(Refused.selector);
        (bool ok,) = address(launcher).call{value: 1}("");
        ok;
    }

    function test_RD6_leaving_is_announced() external {
        vm.recordLogs();
        desk.leave(1);
        Log[] memory logs = vm.getRecordedLogs();
        assert(logs[0].topics[0] == keccak256("Left(address,uint256)"));
    }

    function test_RD7_the_switch_stops_leaving() external {
        (bool ok,) = address(desk).call(abi.encodeWithSignature("setMode(uint256)", 1));
        ok;
        vm.expectRevert(Shut.selector);
        desk.leave(1);
    }
}
