// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

error Closed();
error NotYours();
error TooMuch();

interface IGate {
    function check(address who) external;
    function note(uint256 n) external;
    function count(uint256 n) external;
}

interface IPost {
    function send(uint256 n) external;
}

/// The contract the tests are about: a box that takes and gives numbers.
contract Till {
    event Put(address who, uint256 n);
    event Taken(address who, uint256 n);
    event Shut();
    event Coin(uint256 n);
    event Paid(uint256 n);

    address public owner = msg.sender;
    IGate public gate;
    IPost public post;
    bool public shut;
    uint256 public held;
    mapping(address => bool) public barred;

    constructor(IGate gate_, IPost post_) {
        gate = gate_;
        post = post_;
    }

    function put(uint256 n) external {
        if (shut) revert Closed();
        held += n;
        emit Put(msg.sender, n);
    }

    /// Two refusals with one name: its own, and the gate's.
    function take(uint256 n) external {
        if (barred[msg.sender]) revert NotYours();
        if (n > held) revert TooMuch();
        gate.check(msg.sender);
        held -= n;
        emit Taken(msg.sender, n);
    }

    function close() external {
        if (msg.sender != owner) revert NotYours();
        shut = true;
        emit Shut();
    }

    function pause() external {
        shut = true;
        emit Shut();
    }

    function bar(address who) external {
        barred[who] = true;
    }

    /// One call it tolerates.
    function mark(uint256 n) external {
        held += n;
        try gate.note(n) {} catch {}
    }

    /// Two calls it tolerates: one seen failing says nothing of the other.
    function tell(uint256 n) external {
        held += n;
        try gate.note(n) {} catch {}
        try gate.count(n) {} catch {}
    }

    /// A mark in transient storage, cleared at the end.
    function once(uint256 n) external {
        assembly {
            if tload(0) { revert(0, 0) }
            tstore(0, 1)
        }
        held += n;
        gate.check(msg.sender);
        assembly {
            tstore(0, 0)
        }
    }

    /// Another mark, which nothing clears: a second call in the same transaction is refused.
    function single(uint256 n) external {
        assembly {
            if tload(1) { revert(0, 0) }
            tstore(1, 1)
        }
        held += n;
    }

    /// It asks its caller before it leaves a mark.
    function ask(uint256 n) external {
        held += n;
        IGate(msg.sender).count(n);
        assembly {
            tstore(2, 1)
        }
    }

    function collect(uint256 n) external {
        post.send(n);
    }

    /// Called back by the post.
    function onPaid(uint256 n) external {
        held += n;
        emit Paid(n);
    }

    receive() external payable {
        held += msg.value;
        emit Coin(msg.value);
    }
}

/// Another contract, whose `put` refuses with the same error.
contract Annex {
    bool public shut = true;

    function put(uint256) external view {
        if (shut) revert Closed();
    }
}

/// Calls whose function no source line names.
contract Relay {
    address public immutable till;

    constructor(address till_) {
        till = till_;
    }

    function pass(bytes calldata data) external {
        (bool ok,) = till.call(data);
        require(ok);
    }
}

/// Two contracts with the same code: nothing tells the one from the other in a trace.
contract East {
    uint256 public n;

    function step(uint256 by) external {
        n += by;
    }
}

contract West {
    uint256 public n;

    function step(uint256 by) external {
        n += by;
    }
}
