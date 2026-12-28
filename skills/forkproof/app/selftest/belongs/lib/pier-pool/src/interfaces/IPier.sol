// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/* What an app calls on the pool of this library, and the two parts it is made of. `Pier` implements all of it. */
interface IPierState {
    function depth(uint256 berth) external view returns (uint256);
    function keeper() external view returns (address);
}

interface IPier is IPierState {
    function moor(uint256 berth, uint256 amount) external returns (uint256);
    function leave(uint256 berth) external returns (uint256);
}

/// One trait of many contracts: anybody's contract can answer it, and that `Pier` does too says nothing about whose is called.
interface IRoles {
    function holds(address who) external view returns (bool);
}
