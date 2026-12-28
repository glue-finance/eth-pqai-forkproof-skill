// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/* The same interface in a library that only declares it: whose contract answers is written nowhere in it. The contracts of its
   tests do implement it, and are no proof. */
interface IPier {
    function moor(uint256 berth, uint256 amount) external returns (uint256);
    function leave(uint256 berth) external returns (uint256);
}

interface IGauge {
    function level() external view returns (uint256);
}

/* contract Gauge is IGauge { } stands here only as a comment */
