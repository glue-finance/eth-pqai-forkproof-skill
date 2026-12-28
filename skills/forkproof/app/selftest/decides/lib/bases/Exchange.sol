// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/* Two contracts that are no part of the app: an exchange that calls it back, and a coin people bring. */
interface ICoin {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
}

interface IExchange {
    function trade(uint256 amount) external;
}
