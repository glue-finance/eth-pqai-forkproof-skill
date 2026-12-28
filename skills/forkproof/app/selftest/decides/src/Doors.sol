// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/* Fixtures for the audit checks that ask about the order of things: a write after a call (RE-1), a mark that must be cleared
   (STORE-1), a set-up that somebody else could make first (ACC-1), and one question asked once for several places. */

error Busy();
error Done();

interface IOut {
    function run() external;
}

contract Quiet {
    uint256 public seen;

    function note(uint256 x) external virtual {
        seen = x;
    }
}

/// PROVED (`add`): the contract that is called was created here, and calls nobody.
contract Ledger {
    Quiet internal immutable own;
    uint256 public total;

    constructor() {
        own = new Quiet();
    }

    function add(uint256 x) external {
        own.note(x);
        total += x;
    }
}

/// DANGEROUS (`add`): the same type, and the address comes from whoever creates the contract.
contract LedgerGiven {
    Quiet internal immutable own;
    uint256 public total;

    constructor(Quiet q) {
        own = q;
    }

    function add(uint256 x) external {
        own.note(x);
        total += x;
    }
}

contract Loud is Quiet {
    function note(uint256 x) external override {
        seen = x;
        IOut(msg.sender).run();
    }
}

/// DANGEROUS (`add`): created here, declared with the quiet type, and the contract created calls out in the same function.
contract LedgerLoud {
    Quiet internal immutable own;
    uint256 public total;

    constructor() {
        own = new Loud();
    }

    function add(uint256 x) external {
        own.note(x);
        total += x;
    }
}

/// PROVED: a lock whose code refuses, on every entry point that uses the value. What answers it from outside refuses too.
contract Locked {
    uint256 internal state = 1;
    uint256 internal total;

    modifier alone() {
        if (state != 1) revert Busy();
        state = 2;
        _;
        state = 1;
    }

    function add(IOut o, uint256 x) external alone {
        o.run();
        total += x;
    }

    function drop(uint256 x) external alone {
        total -= x;
    }

    function shown() external view returns (uint256) {
        if (state != 1) revert Busy();
        return total;
    }
}

/// DANGEROUS: the same lock, and one entry point that writes the value is without it.
contract LockedPartly {
    uint256 internal state = 1;
    uint256 internal total;

    modifier alone() {
        if (state != 1) revert Busy();
        state = 2;
        _;
        state = 1;
    }

    function add(IOut o, uint256 x) external alone {
        o.run();
        total += x;
    }

    function drop(uint256 x) external {
        total -= x;
    }
}

/// DANGEROUS: the same lock, and a view answers the value in the middle of the call.
contract LockedShown {
    uint256 internal state = 1;
    uint256 internal total;

    modifier alone() {
        if (state != 1) revert Busy();
        state = 2;
        _;
        state = 1;
    }

    function add(IOut o, uint256 x) external alone {
        o.run();
        total += x;
    }

    function shown() external view returns (uint256) {
        return total;
    }
}

/// DANGEROUS: the same lock, and a view loads the word of the value in assembly.
contract LockedLoaded {
    uint256 internal state = 1;
    uint256 internal total;

    modifier alone() {
        if (state != 1) revert Busy();
        state = 2;
        _;
        state = 1;
    }

    function add(IOut o, uint256 x) external alone {
        o.run();
        total += x;
    }

    function word(uint256 slot) external view returns (uint256 x) {
        assembly {
            x := sload(slot)
        }
    }
}

/// DANGEROUS: a modifier with the name of a lock that refuses nobody. Both places wait for one answer.
contract LockedByName {
    uint256 internal state = 1;
    uint256 internal total;
    uint256 internal more;

    modifier nonReentrant() {
        state = 2;
        _;
        state = 1;
    }

    function add(IOut o, uint256 x) external nonReentrant {
        o.run();
        total += x;
    }

    function join(IOut o, uint256 x) external nonReentrant {
        o.run();
        more += x;
    }
}

/// PROVED (`_pay`): only the project's own quiet contract is called before the write.
contract Once {
    Quiet internal immutable own = new Quiet();
    mapping(address => uint256) public left;

    function _pay(IOut to) internal {
        own.note(1);
        left[address(to)] -= 1;
        to.run();
    }

    function one(IOut a) external {
        _pay(a);
    }
}

/// DANGEROUS (`_pay`): the same function, run twice in a row: the second write follows the call of the first.
contract Twice {
    Quiet internal immutable own = new Quiet();
    mapping(address => uint256) public left;

    function _pay(IOut to) internal {
        own.note(1);
        left[address(to)] -= 1;
        to.run();
    }

    function both(IOut a, IOut b) external {
        _pay(a);
        _pay(b);
    }
}

/// DANGEROUS: the call leaves before the lock is taken, and what was read before it is written after it.
contract LockedLate {
    uint256 internal state = 1;
    uint256 internal total;

    function add(IOut o, uint256 x) external {
        uint256 had = total;
        o.run();
        if (state != 1) revert Busy();
        state = 2;
        total = had + x;
        state = 1;
    }
}

/// STORE-1, PROVED: the mark is cleared at the one way out.
contract Marked {
    bytes32 internal constant MARK = keccak256("marked");
    uint256 public total;

    modifier once() {
        bytes32 k = MARK;
        assembly {
            if tload(k) { revert(0, 0) }
            tstore(k, 1)
        }
        _;
        assembly {
            tstore(k, 0)
        }
    }

    function add(uint256 x) external once {
        if (x == 0) return;
        total += x;
    }
}

/// STORE-1, DANGEROUS: the same mark, and one way out ends the call in assembly, before the line that clears it.
contract MarkedLeft {
    bytes32 internal constant MARK = keccak256("marked.left");
    uint256 public total;

    modifier once() {
        bytes32 k = MARK;
        assembly {
            if tload(k) { revert(0, 0) }
            tstore(k, 1)
        }
        _;
        assembly {
            tstore(k, 0)
        }
    }

    function add(uint256 x) external once {
        if (x == 0) {
            assembly {
                return(0, 0)
            }
        }
        total += x;
    }
}

/// ACC-1, PROVED: made, set up and recorded in one call.
contract Copy {
    address public host;

    function initialize(address h) external {
        if (host != address(0)) revert Done();
        if (h == address(0)) revert Done();
        host = h;
    }
}

contract Maker {
    Copy public made;

    function make() external returns (Copy c) {
        c = new Copy();
        c.initialize(address(this));
        made = c;
    }
}

/// ACC-1, DANGEROUS: made in one call and set up in another: whoever comes first sets it up.
contract CopyLater {
    address public host;

    function initialize(address h) external {
        if (host != address(0)) revert Done();
        if (h == address(0)) revert Done();
        host = h;
    }
}

contract MakerLater {
    CopyLater public made;

    function make() external {
        made = new CopyLater();
    }

    function setUp(address h) external {
        made.initialize(h);
    }
}
