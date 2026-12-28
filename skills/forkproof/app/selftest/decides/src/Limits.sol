// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/* Fixtures for one question: does the code put a limit on what one bug could cost?
   Each case that is a limit has a neighbour that looks the same and is none. */

/// A LIMIT: a constant, compared with the total before the value comes in, on the only way in.
contract Capped {
    uint256 public constant MOST = 500 ether;
    uint256 public total;
    mapping(address => uint256) public heldBy;

    function put() external payable {
        require(total + msg.value <= MOST, "full");
        total += msg.value;
        heldBy[msg.sender] += msg.value;
    }

    function leave(uint256 amount) external {
        heldBy[msg.sender] -= amount;
        total -= amount;
        payable(msg.sender).transfer(amount);
    }
}

/// DANGEROUS: a variable is called a cap and a key writes it, and no line ever compares it.
contract Painted {
    address public immutable keeper;
    uint256 public cap = 500 ether;
    uint256 public total;
    mapping(address => uint256) public heldBy;

    constructor() {
        keeper = msg.sender;
    }

    function setCap(uint256 most) external {
        require(msg.sender == keeper, "not the keeper");
        cap = most;
    }

    function put() external payable {
        require(msg.value > 0, "nothing");
        total += msg.value;
        heldBy[msg.sender] += msg.value;
    }

    function leave(uint256 amount) external {
        heldBy[msg.sender] -= amount;
        total -= amount;
        payable(msg.sender).transfer(amount);
    }
}

/// DANGEROUS: the total is compared with the maximum, and nothing is refused: the line only announces it.
contract Announced {
    uint256 public constant MOST = 500 ether;
    uint256 public total;
    mapping(address => uint256) public heldBy;

    event Full(uint256 total);

    function put() external payable {
        total += msg.value;
        heldBy[msg.sender] += msg.value;
        if (total > MOST) emit Full(total);
    }

    function leave(uint256 amount) external {
        heldBy[msg.sender] -= amount;
        total -= amount;
        payable(msg.sender).transfer(amount);
    }
}

/// DANGEROUS: the cap is compared, and the same key can raise it as far as it likes.
contract Loose {
    address public immutable keeper;
    uint256 public cap = 500 ether;
    uint256 public total;

    constructor() {
        keeper = msg.sender;
    }

    function setCap(uint256 most) external {
        require(msg.sender == keeper, "not the keeper");
        cap = most;
    }

    function put() external payable {
        require(total + msg.value <= cap, "full");
        total += msg.value;
    }
}

/// A LIMIT: the same cap, and a constant bounds what the key can set.
contract Bounded {
    uint256 public constant CEILING = 900 ether;
    address public immutable keeper;
    uint256 public cap = 500 ether;
    uint256 public total;

    constructor() {
        keeper = msg.sender;
    }

    function setCap(uint256 most) external {
        require(msg.sender == keeper, "not the keeper");
        require(most <= CEILING, "too much");
        cap = most;
    }

    function put() external payable {
        require(total + msg.value <= cap, "full");
        total += msg.value;
    }
}

/// DANGEROUS: the cap is asked only while a key keeps it on.
contract Switched {
    uint256 public constant MOST = 500 ether;
    address public immutable keeper;
    bool public on = true;
    uint256 public total;

    constructor() {
        keeper = msg.sender;
    }

    function turn(bool to) external {
        require(msg.sender == keeper, "not the keeper");
        on = to;
    }

    function put() external payable {
        if (on) {
            require(total + msg.value <= MOST, "full");
        }
        total += msg.value;
    }
}

/// DANGEROUS: the cap stands on one of the two ways in.
contract SideDoor {
    uint256 public constant MOST = 500 ether;
    uint256 public total;

    function put() external payable {
        require(total + msg.value <= MOST, "full");
        total += msg.value;
    }

    function give() external payable {
        total += msg.value;
    }
}

/// DANGEROUS: the cap is one account's, and a person can use many.
contract EachOne {
    uint256 public constant MOST = 5 ether;
    mapping(address => uint256) public heldBy;

    function put() external payable {
        require(heldBy[msg.sender] + msg.value <= MOST, "enough");
        heldBy[msg.sender] += msg.value;
    }
}

/// A LIMIT FOR A PERIOD: what goes out in one day has a constant maximum.
contract Paced {
    uint256 public constant A_DAY = 50 ether;
    mapping(uint256 => uint256) public wentOut;
    mapping(address => uint256) public heldBy;

    function put() external payable {
        heldBy[msg.sender] += msg.value;
    }

    function leave(uint256 amount) external {
        uint256 day = block.timestamp / 1 days;
        require(wentOut[day] + amount <= A_DAY, "enough today");
        wentOut[day] += amount;
        heldBy[msg.sender] -= amount;
        payable(msg.sender).transfer(amount);
    }
}
