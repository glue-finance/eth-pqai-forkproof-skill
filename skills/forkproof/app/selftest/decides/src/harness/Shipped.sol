// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// The folder's name says a testing harness, no file of the app imports this contract, and a deploy script names it
/// (`deploy/01_faucet.js`): it is deployed, so it is the app.
contract ShippedFaucet {
    address public keeper;

    constructor() {
        keeper = msg.sender;
    }

    function pour(address payable to, uint256 amount) external {
        require(msg.sender == keeper, "keeper");
        to.transfer(amount);
    }

    receive() external payable {}
}
