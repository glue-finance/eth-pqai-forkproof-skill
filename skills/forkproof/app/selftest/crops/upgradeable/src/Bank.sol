// SPDX-License-Identifier: BUSL-1.1
pragma solidity ^0.8.24;

/// @dev Stands for a library's upgradeable base: what matters to the scan is its name and `_authorizeUpgrade`.
abstract contract UUPSUpgradeable {
    address internal implementation;

    function upgradeToAndCall(address newImplementation, bytes calldata) external virtual {
        _authorizeUpgrade(newImplementation);
        implementation = newImplementation;
    }

    function _authorizeUpgrade(address newImplementation) internal virtual;
}

/// @title A fixture of the self-test, wrong on purpose: every power a user should not have to trust. Never deploy it.
contract Bank is UUPSUpgradeable {
    address public owner = msg.sender;
    bool public paused;
    mapping(address => bool) public allowlist;
    mapping(address => bool) public kycPassed;
    mapping(address => uint256) public balanceOf;

    event Moved(address indexed who, uint256 amount);

    error Refused();

    modifier onlyOwner() {
        if (msg.sender != owner) revert Refused();
        _;
    }

    function _authorizeUpgrade(address) internal override onlyOwner {}

    function setPaused(bool on) external onlyOwner {
        paused = on;
    }

    function admit(address who, bool on) external onlyOwner {
        allowlist[who] = on;
        kycPassed[who] = on;
    }

    function deposit() external payable {
        if (!allowlist[msg.sender] || !kycPassed[msg.sender]) revert Refused();
        balanceOf[msg.sender] += msg.value;
        emit Moved(msg.sender, msg.value);
    }

    function withdraw(uint256 amount) external {
        if (paused) revert Refused();
        balanceOf[msg.sender] -= amount;
        emit Moved(msg.sender, amount);
        (bool ok,) = payable(msg.sender).call{value: amount}("");
        if (!ok) revert Refused();
    }

    function sweep() external onlyOwner {
        (bool ok,) = payable(owner).call{value: address(this).balance}("");
        if (!ok) revert Refused();
    }
}
