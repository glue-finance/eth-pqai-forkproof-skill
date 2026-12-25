// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

// One vocabulary for the whole app, picked by WHAT went wrong, never by which function raised it.

/// @notice The caller may not do this.
error Unauthorized();
/// @notice An argument is malformed: what the caller asked for cannot be done as asked.
error BadInput();
/// @notice The target forbids it right now.
error BadState();
/// @notice The asset is not one this entry point can work with, or its own code refused.
error BadAsset();
/// @notice The money came up short: what arrived or exists is less than what is needed.
error NoFunds();
/// @notice An entry point that moves value was called while another one was still running.
error Reentrancy();
