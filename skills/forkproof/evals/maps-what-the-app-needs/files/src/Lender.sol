// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
}

interface IFeed {
    function latestRoundData() external view returns (uint80, int256 answer, uint256, uint256 updatedAt, uint80);
}

/// @title Lender
/// @notice Lends a stable token against the native coin, priced by a feed.
contract Lender {
    IERC20 public immutable stable;
    IFeed public feed;
    address public owner;
    bool public paused;

    mapping(address => uint256) public collateral;
    mapping(address => uint256) public debt;

    error NotOwner();
    error Paused();
    error TooMuch();
    error Healthy();

    constructor(IERC20 stable_, IFeed feed_) {
        stable = stable_;
        feed = feed_;
        owner = msg.sender;
    }

    modifier onlyOwner() {
        if (msg.sender != owner) revert NotOwner();
        _;
    }

    /// @notice The owner replaces the price feed.
    function setFeed(IFeed feed_) external onlyOwner {
        feed = feed_;
    }

    /// @notice The owner stops or restarts borrowing and withdrawing.
    function setPaused(bool paused_) external onlyOwner {
        paused = paused_;
    }

    /// @notice Add native coin as collateral.
    function supply() external payable {
        collateral[msg.sender] += msg.value;
    }

    /// @notice Borrow `amount` of the stable token, up to half the collateral's value.
    function borrow(uint256 amount) external {
        if (paused) revert Paused();
        debt[msg.sender] += amount;
        if (debt[msg.sender] * 2 > _value(collateral[msg.sender])) revert TooMuch();
        require(stable.transfer(msg.sender, amount));
    }

    /// @notice Repay `amount` of the debt.
    function repay(uint256 amount) external {
        debt[msg.sender] -= amount;
        require(stable.transferFrom(msg.sender, address(this), amount));
    }

    /// @notice Take back `amount` of collateral.
    function withdraw(uint256 amount) external {
        if (paused) revert Paused();
        collateral[msg.sender] -= amount;
        if (debt[msg.sender] * 2 > _value(collateral[msg.sender])) revert TooMuch();
        (bool ok,) = msg.sender.call{value: amount}("");
        require(ok);
    }

    /// @notice Anyone repays an unhealthy borrower's debt and takes the collateral.
    function liquidate(address borrower) external {
        if (debt[borrower] * 10 <= _value(collateral[borrower]) * 8) revert Healthy();
        uint256 owed = debt[borrower];
        uint256 seized = collateral[borrower];
        debt[borrower] = 0;
        collateral[borrower] = 0;
        require(stable.transferFrom(msg.sender, address(this), owed));
        (bool ok,) = msg.sender.call{value: seized}("");
        require(ok);
    }

    function _value(uint256 coin) internal view returns (uint256) {
        (, int256 answer,,,) = feed.latestRoundData();
        return coin * uint256(answer) / 1e8;
    }
}
