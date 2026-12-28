// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/* A base contract kept in a folder of dependencies. Its code runs as the contract's own, and the reader that follows a
   key's values holds no body of it: only what a function is declared to be (`pure`, `view`, or able to write). */
abstract contract Ledgered {
    mapping(address => uint256) public units;
    uint256 public made;

    /// Can write: it makes units for an address.
    function _grant(address to, uint256 amount) internal {
        made += amount;
        units[to] += amount;
    }

    /// Cannot write and reads nothing: what goes in can only come out.
    function _part(uint256 amount, uint256 bps) internal pure returns (uint256) {
        return amount * bps / 10_000;
    }

    /// A modifier with an argument: whether it refuses on it is in a body the reader does not hold.
    modifier under(uint256 most, uint256 amount) {
        require(amount <= most, "over");
        _;
    }
}

/* A base contract of a dependency with a modifier named like a role. The reader holds no body of it, so the name is
   all it has: the modifier stays a role, whatever its body does. */
abstract contract Chaired {
    address public chair = msg.sender;

    modifier onlyChair() {
        require(msg.sender == chair, "chair");
        _;
    }
}
