// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {World} from "./World.sol";
import {East, Relay, Till, IPost, West} from "../src/Till.sol";
import {Passing} from "../lib/tools/Tools.sol";

/// Events: which call logged them.
contract LoggedTest is World {
    /// LG1: `put` logs it inside this call.
    function test_LG1_putSaysSo() public {
        vm.expectEmit();
        emit Put(address(this), 5);
        till.put(5);
    }

    /// LG2: `close` logs the event before, and it is expected of `pause`.
    function test_LG2_theSecondOneIsMeant() public {
        till.close();
        vm.expectEmit();
        emit Shut();
        till.pause();
    }

    /// LG3: `take` logs its event, and the test never speaks of it.
    function test_LG3_nobodyAsks() public {
        till.take(5);
        require(till.held() == 95);
    }
}

/// Calls that land, and calls that only look so.
contract RanTest is World {
    /// RN1: a plain transfer: no name of a function stands anywhere.
    function test_RN1_aPlainTransfer() public {
        vm.deal(address(this), 3);
        require(_send(address(till), 3) && till.held() == 103);
    }

    function _send(address to, uint256 n) private returns (bool ok) {
        (ok,) = to.call{value: n}("");
    }

    /// RN2: skipped before it says anything, after its call.
    function test_RN2_skipped() public {
        till.bar(ann);
        vm.skip(true);
    }

    /// RN3: a mocked call: none of the till's code runs.
    function test_RN3_mocked() public {
        vm.mockCall(address(till), abi.encodeWithSelector(till.collect.selector), "");
        till.collect(1);
        require(till.held() == 100);
    }

    /// RN4: through a proxy, the code is still the till's.
    function test_RN4_throughAProxy() public {
        Till behind = Till(payable(address(new Passing(address(till)))));
        behind.bar(ann);
        require(behind.barred(ann) && !till.barred(ann));
    }

    /// RN5: the running code put at an address of the test's choice.
    function test_RN5_etched() public {
        address at = address(0xbeef);
        vm.etch(at, address(new Relay(address(till))).code);
        Relay(at).pass(abi.encodeCall(till.bar, (ann)));
        require(till.barred(ann));
    }

    /// RN6: nothing tells which of the two contracts this is.
    function test_RN6_twoWithTheSameCode() public {
        East east = new East();
        east.step(1);
        require(east.n() == 1);
    }

    /// RN7: the post calls the till back.
    function test_RN7_calledBack() public {
        till.collect(7);
        require(till.held() == 107);
    }

    /// RN8: the gate, a contract of the tests, calls the till back.
    function test_RN8_calledBackByATest() public {
        gate.set(false, false, address(till));
        till.take(1);
        require(till.held() == 104);
    }

    /// RN9: `once` twice, one call after the other.
    function test_RN9_twiceInOneTransaction() public {
        till.once(1);
        till.once(2);
        require(till.held() == 103);
    }

    /// RN10: `single` lands once; the second call is refused.
    function test_RN10_onceIsOnce() public {
        till.single(1);
        vm.expectRevert();
        till.single(1);
    }

    /// RN11: a tolerated call that fails, and in `tell` one of two.
    function test_RN11_theNoteFails() public {
        gate.set(false, true, address(0));
        till.mark(1);
        till.tell(1);
        require(till.held() == 102);
    }

    /// RN13: the second call is made inside the first one, by the test contract itself.
    function test_RN13_oneInsideTheOther() public {
        till.ask(1);
        require(till.held() == 103);
    }

    function count(uint256 n) external {
        if (n == 1) till.ask(2);
    }

    /// RN12: a fuzz test.
    function testFuzz_RN12_anyNumber(uint128 n) public {
        till.put(n);
        require(till.held() == 100 + uint256(n));
    }
}

/// This one is red, on purpose.
contract RedTest is World {
    /// RD1: the call lands, and the test fails after it.
    function test_RD1_redAfterTheCall() public {
        Till fresh = new Till(gate, IPost(address(post)));
        fresh.bar(ann);
        till.onPaid(3);
        require(till.held() == 0);
    }
}

/// A campaign: a handler calls the till.
contract Handler {
    Till till;
    uint256 public put;

    constructor(Till till_) {
        till = till_;
    }

    function add(uint64 n) external {
        till.put(n);
        put += n;
    }
}

contract CampaignTest is World {
    Handler handler;

    function setUp() public override {
        super.setUp();
        handler = new Handler(till);
    }

    function targetContracts() public view returns (address[] memory all) {
        all = new address[](1);
        all[0] = address(handler);
    }

    /// CP1: the till holds what was put into it.
    function invariant_CP1_nothingIsLost() public view {
        require(till.held() == 100 + handler.put());
    }

    /// CP2: nobody shut it.
    function invariant_CP2_itStaysOpen() public view {
        require(!till.shut());
    }
}
