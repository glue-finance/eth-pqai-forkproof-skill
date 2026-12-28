// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

interface IERC20 {
    function totalSupply() external view returns (uint256);
    function balanceOf(address who) external view returns (uint256);
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
    function approve(address spender, uint256 amount) external returns (bool);
    function allowance(address from, address spender) external view returns (uint256);
}

/// The coin wrapped as a token: a standard by what it can do, with no number in its name.
interface IWrapped is IERC20 {
    function deposit() external payable;
    function withdraw(uint256 amount) external;
}
