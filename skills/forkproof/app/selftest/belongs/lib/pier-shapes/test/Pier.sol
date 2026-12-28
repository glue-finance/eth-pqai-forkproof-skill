// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IPier, IGauge} from "../src/interfaces/IPier.sol";

contract Pier is IPier, IGauge {
    uint256 public level;

    function moor(uint256, uint256 amount) external pure returns (uint256) {
        return amount;
    }

    function leave(uint256) external pure returns (uint256) {
        return 0;
    }
}
