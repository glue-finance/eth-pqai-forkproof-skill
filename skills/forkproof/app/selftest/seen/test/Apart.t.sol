// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {World} from "./World.sol";

/// Every call of a test is a transaction of its own here.
contract ApartTest is World {
    /// AP1: twice, and in two transactions.
    /// forge-config: default.isolate = true
    function test_AP1_twiceInTwoTransactions() public {
        till.single(1);
        till.single(2);
        require(till.held() == 103);
    }
}
