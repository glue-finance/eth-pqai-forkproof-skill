// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IPier, IPierState, IRoles} from "./interfaces/IPier.sol";

abstract contract Roles is IRoles {
    mapping(address => bool) public holds;
}

contract Pier is IPier, Roles {
    mapping(uint256 => uint256) public depth;
    address public keeper = msg.sender;

    function moor(uint256 berth, uint256 amount) external returns (uint256) {
        depth[berth] += amount;
        return depth[berth];
    }

    function leave(uint256 berth) external returns (uint256 was) {
        was = depth[berth];
        depth[berth] = 0;
    }
}
