// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {World} from "./World.sol";
import {Closed, NotYours, TooMuch} from "../src/Till.sol";

/// Errors: who raised them, and whether the test asked for them.
contract RefusedTest is World {
    /// RF1: the till itself refuses, and the test expects it from this call.
    function test_RF1_tooMuchIsRefused() public {
        vm.expectRevert(TooMuch.selector);
        till.take(101);
    }

    /// RF2: the same error name comes back from `take`, and the gate raised it.
    function test_RF2_theGateRefuses() public {
        gate.set(true, false, address(0));
        vm.expectRevert(NotYours.selector);
        till.take(1);
    }

    /// RF3: the expected refusal is the annex's. The till's own call lands.
    function test_RF3_theAnnexIsShut() public {
        vm.expectRevert(Closed.selector);
        annex.put(1);
        till.put(1);
    }

    /// RF4: the error is expected from `take`; `close` gets it as well, and the test does not look at it.
    function test_RF4_notTheOneItExpects() public {
        till.bar(ann);
        vm.prank(ann);
        try till.close() {} catch {}
        vm.prank(ann);
        vm.expectRevert(NotYours.selector);
        till.take(1);
    }

    /// RF5: read off the answer, with no `expectRevert` anywhere.
    function test_RF5_readOffTheAnswer() public {
        vm.prank(ann);
        (bool ok, bytes memory why) = address(till).call(abi.encodeCall(till.close, ()));
        require(!ok && bytes4(why) == NotYours.selector);
    }
}

/// The same, where only a contract of the tests is refused.
contract HelperTest is World {
    /// HP1: the helper calls the till and hands the error back.
    function test_HP1_theHelperIsRefused() public {
        till.pause();
        require(hand.put(till, 1) == Closed.selector);
    }

    /// HP2: the helper's call comes back with the till's error.
    function test_HP2_theHelperPassesItOn() public {
        till.pause();
        vm.expectRevert(Closed.selector);
        hand.putHard(till, 1);
    }
}
