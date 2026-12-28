// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

/// @title Jar
/// @notice Keeps the native coin of everybody who saves some, and gives each person back what is theirs.
contract Jar {
    mapping(address => uint256) public saved;

    error NothingSaved();
    error NotPaid();

    event Saved(address indexed who, uint256 amount);
    event Taken(address indexed who, uint256 amount);

    /// @notice Save the coin sent with the call. It is booked for the caller.
    function save() external payable {
        saved[msg.sender] += msg.value;
        emit Saved(msg.sender, msg.value);
    }

    /// @notice Take back everything the caller saved.
    function takeAll() external {
        uint256 amount = saved[msg.sender];
        if (amount == 0) revert NothingSaved();
        (bool ok,) = msg.sender.call{value: amount}("");
        if (!ok) revert NotPaid();
        saved[msg.sender] = 0;
        emit Taken(msg.sender, amount);
    }
}
