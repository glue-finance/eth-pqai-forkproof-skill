// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// A proxy: every call is passed on whole, and its answer handed back as it came.
contract Passing {
    address immutable behind;

    constructor(address behind_) {
        behind = behind_;
    }

    fallback() external payable {
        address to = behind;
        assembly {
            calldatacopy(0, 0, calldatasize())
            let ok := delegatecall(gas(), to, 0, calldatasize(), 0, 0)
            returndatacopy(0, 0, returndatasize())
            if iszero(ok) { revert(0, returndatasize()) }
            return(0, returndatasize())
        }
    }
}

interface IPaid {
    function onPaid(uint256 n) external;
}

/// A dependency that calls the contract back which called it.
contract Post {
    function send(uint256 n) external {
        IPaid(msg.sender).onPaid(n);
    }
}
