// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

interface IToken {
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
    function transfer(address to, uint256 amount) external returns (bool);
}

/// @title Bank
/// @notice Holds one token for its depositors.
contract Bank {
    IToken public immutable token;
    address public owner;
    mapping(address => uint256) public balanceOf;

    error NotOwner();

    constructor(IToken token_) {
        token = token_;
        owner = msg.sender;
    }

    /// @notice Deposit `amount` of the token.
    function deposit(uint256 amount) external {
        token.transferFrom(msg.sender, address(this), amount);
        balanceOf[msg.sender] += amount;
    }

    /// @notice Withdraw `amount` of the token.
    function withdraw(uint256 amount) external {
        balanceOf[msg.sender] -= amount;
        token.transfer(msg.sender, amount);
    }

    /// @notice Send every token the bank holds to the owner.
    function sweep(uint256 amount) external {
        if (tx.origin != owner) revert NotOwner();
        token.transfer(owner, amount);
    }
}
