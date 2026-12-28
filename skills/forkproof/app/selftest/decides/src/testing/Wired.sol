// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// The folder's name says tests, and a contract of the app creates this one and prices with it (`Wires`): it is the
/// app, and what its `feeder` can do is a power over the app.
contract WiredOracle {
    address public feeder;
    uint256 public price;

    constructor(address f) {
        feeder = f;
    }

    function setPrice(uint256 p) external {
        require(msg.sender == feeder, "feeder");
        price = p;
    }
}
