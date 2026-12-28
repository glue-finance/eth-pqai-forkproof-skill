// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {WiredOracle} from "./testing/Wired.sol";

/// The dangerous twin of a helper folder nobody uses: this contract of the app imports a file of `src/testing`.
contract Wires {
    WiredOracle public immutable oracle;
    mapping(address => uint256) public units;

    constructor() {
        oracle = new WiredOracle(msg.sender);
    }

    function put() external payable {
        units[msg.sender] += msg.value;
    }

    function worth(address who) external view returns (uint256) {
        return units[who] * oracle.price();
    }
}
