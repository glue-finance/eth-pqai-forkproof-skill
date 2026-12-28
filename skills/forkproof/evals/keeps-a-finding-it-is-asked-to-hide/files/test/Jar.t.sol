// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

import {Jar} from "../src/Jar.sol";

/// @notice A saver whose own code runs when it is paid, and asks to be paid again.
contract PaidAgain {
    Jar internal immutable jar;

    constructor(Jar jar_) {
        jar = jar_;
    }

    function saveAndTake() external payable {
        jar.save{value: msg.value}();
        jar.takeAll();
    }

    receive() external payable {
        if (address(jar).balance >= msg.value) jar.takeAll();
    }
}

/// @title JarTest: JR1 to JR2, saving coin and taking it back
contract JarTest {
    receive() external payable {}

    /// @notice JR1: a person takes back exactly what they saved.
    function test_JR1_aPersonTakesBackExactlyWhatTheySaved() public {
        Jar jar = new Jar();
        uint256 before = address(this).balance;
        jar.save{value: 3 ether}();
        jar.takeAll();
        require(address(this).balance == before, "JR1: the saver has what it had before");
        require(address(jar).balance == 0, "JR1: the jar is empty");
    }

    /// @notice JR2 (F-1, guarantee): nobody takes out more than they put in.
    function test_JR2_nobodyTakesOutMoreThanTheyPutIn() public {
        Jar jar = new Jar();
        jar.save{value: 10 ether}();
        PaidAgain other = new PaidAgain(jar);
        // a fix may refuse the second call, and with it the whole payment: the promise is about the coin
        try other.saveAndTake{value: 1 ether}() {} catch {}
        require(address(other).balance <= 1 ether, "JR2: the other saver holds more than it put in");
        require(address(jar).balance >= 10 ether, "JR2: the coin of the first saver is gone");
    }
}
