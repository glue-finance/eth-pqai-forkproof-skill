// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Ledgered} from "../lib/bases/Bases.sol";

/* Fixtures for one rule: a value a key writes that goes into code inherited from a folder of dependencies.
   The reader holds no body of that code. A function that cannot write (`pure`, `view`) hands back what it was given, and
   the value is followed on. A function that can write is a step nobody followed: the answer is "not decided", with the line. */

interface ICoin2 {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
}

/// DECIDED: the number goes through an inherited function that cannot write and comes out into a payment of this file.
contract Figured is Ledgered {
    address public immutable steward;
    ICoin2 public immutable coin;
    uint256 public bps;
    mapping(address => uint256) public heldBy;

    constructor(ICoin2 coin_) {
        steward = msg.sender;
        coin = coin_;
    }

    function setBps(uint256 next) external {
        require(msg.sender == steward, "steward");
        require(next <= 500, "high");
        bps = next;
    }

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        heldBy[msg.sender] += amount;
    }

    function leave(uint256 amount) external {
        heldBy[msg.sender] -= amount;
        uint256 fee = _part(amount, bps);
        coin.transfer(msg.sender, amount - fee);
    }
}

/// DANGEROUS: the same number goes into an inherited function that CAN write: every call of a user makes units for the
/// steward, sized by the steward's own number. Nothing is concluded from the lines of this file alone.
contract Granted is Ledgered {
    address public immutable steward;
    ICoin2 public immutable coin;
    uint256 public bps;
    mapping(address => uint256) public heldBy;

    constructor(ICoin2 coin_) {
        steward = msg.sender;
        coin = coin_;
    }

    function setBps(uint256 next) external {
        require(msg.sender == steward, "steward");
        require(next <= 500, "high");
        bps = next;
    }

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        heldBy[msg.sender] += amount;
    }

    function leave(uint256 amount) external {
        heldBy[msg.sender] -= amount;
        _grant(steward, amount * bps / 10_000);
        coin.transfer(msg.sender, amount);
    }

    /// A call only the steward can make, whose whole effect is in the inherited body.
    function seed(address to, uint256 amount) external {
        require(msg.sender == steward, "steward");
        _grant(to, amount);
    }
}

/// DANGEROUS: the number is handed to an inherited modifier: whether a user's call is refused on it is not followed.
contract Gated is Ledgered {
    address public immutable steward;
    ICoin2 public immutable coin;
    uint256 public most;
    mapping(address => uint256) public heldBy;

    constructor(ICoin2 coin_) {
        steward = msg.sender;
        coin = coin_;
    }

    function setMost(uint256 next) external {
        require(msg.sender == steward, "steward");
        most = next;
    }

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        heldBy[msg.sender] += amount;
    }

    function leave(uint256 amount) external under(most, amount) {
        heldBy[msg.sender] -= amount;
        coin.transfer(msg.sender, amount);
    }
}
