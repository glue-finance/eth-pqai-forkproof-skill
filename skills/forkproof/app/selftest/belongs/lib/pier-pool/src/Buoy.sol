// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/* An interface its own contract does not inherit: that `Buoy` implements it is read from its functions and its public variables. */
interface IBuoy {
    function reading(address feeder, uint256 slot) external view returns (uint256);
    function report(uint256 slot, uint256 value) external;
}

contract Buoy {
    mapping(address feeder => mapping(uint slot => uint256)) public reading;

    function report(uint slot, uint256 value) external {
        reading[msg.sender][slot] = value;
    }
}
