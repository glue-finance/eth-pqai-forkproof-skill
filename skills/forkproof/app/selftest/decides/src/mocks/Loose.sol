// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// A stand-in that a test deploys. No file of the app imports it and no deploy script names it: the folder it sits
/// in is test code, and what its `boss` can do is no power over the app.
contract LooseOracle {
    address public boss;
    uint256 public price;

    constructor() {
        boss = msg.sender;
    }

    function setPrice(uint256 p) external {
        require(msg.sender == boss, "boss");
        price = p;
    }
}
