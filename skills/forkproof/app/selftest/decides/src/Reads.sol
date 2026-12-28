// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/* Fixtures for one question: does an entry point that is not declared `view` only read?
   Each case that is proved has a neighbour that looks the same and is not. */

/// The read library: every external function is `view`.
library Answers {
    function count(uint256 a) external pure returns (uint256) {
        return a + 1;
    }

    function held(address who) external view returns (uint256) {
        return who.balance;
    }
}

/// A library that looks like the read library and holds one function that writes.
library Mixed {
    function count(uint256 a) external pure returns (uint256) {
        return a + 1;
    }

    function note(uint256 a) external {
        assembly {
            sstore(7, a)
        }
    }
}

/// PROVED: the fallback hands every call it does not know to the read library.
contract Board {
    uint256 public total;

    function add(uint256 a) external {
        total += a;
    }

    fallback() external {
        address lib = address(Answers);
        assembly {
            calldatacopy(0, 0, calldatasize())
            let ok := delegatecall(gas(), lib, 0, calldatasize(), 0, 0)
            returndatacopy(0, 0, returndatasize())
            if iszero(ok) { revert(0, returndatasize()) }
            return(0, returndatasize())
        }
    }
}

/// DANGEROUS: the same fallback, and the library it hands the call to has a function that writes.
contract BoardMixed {
    fallback() external {
        address lib = address(Mixed);
        assembly {
            calldatacopy(0, 0, calldatasize())
            let ok := delegatecall(gas(), lib, 0, calldatasize(), 0, 0)
            returndatacopy(0, 0, returndatasize())
            if iszero(ok) { revert(0, returndatasize()) }
            return(0, returndatasize())
        }
    }
}

/// NOT DECIDED: the same fallback, and the address it hands the call to is read from storage.
contract BoardMoved {
    address public reads;

    function point(address to) external {
        reads = to;
    }

    fallback() external {
        address lib = reads;
        assembly {
            calldatacopy(0, 0, calldatasize())
            let ok := delegatecall(gas(), lib, 0, calldatasize(), 0, 0)
            returndatacopy(0, 0, returndatasize())
            if iszero(ok) { revert(0, returndatasize()) }
            return(0, returndatasize())
        }
    }
}

interface IBook {
    function page(uint256 n) external view returns (uint256);
    function turn(uint256 n) external returns (uint256);
}

/// PROVED: not declared `view`, and it only reads, here and in the contract it asks.
contract Reader {
    IBook public immutable book;
    uint256 public last;

    constructor(IBook b) {
        book = b;
    }

    function look(uint256 n) external returns (uint256) {
        return _twice(book.page(n));
    }

    /// DANGEROUS: the same shape, and the function it calls on the other contract is not `view`.
    function leaf(uint256 n) external returns (uint256) {
        return _twice(book.turn(n));
    }

    /// DANGEROUS: it writes through assembly.
    function mark(uint256 n) external returns (uint256) {
        assembly {
            sstore(3, n)
        }
        return n;
    }

    /// DANGEROUS: nothing in it writes, and it can take the coin in.
    function tip() external payable returns (uint256) {
        return last;
    }

    function _twice(uint256 a) internal pure returns (uint256) {
        return a * 2;
    }
}

/// PROVED: the entry point is the base's, and the step it runs reads, in the base and in the contract that inherits.
abstract contract Counted {
    uint256 public seen;

    function peek(uint256 n) external returns (uint256) {
        return _step(n);
    }

    function _step(uint256 n) internal virtual returns (uint256) {
        return n + seen;
    }
}

contract Plain is Counted {
    function _step(uint256 n) internal view override returns (uint256) {
        return n + seen + 1;
    }
}

/// DANGEROUS: the same base, and the step that runs in the contract that inherits writes.
abstract contract Tallied {
    uint256 public seen;

    function peek(uint256 n) external returns (uint256) {
        return _step(n);
    }

    function _step(uint256 n) internal virtual returns (uint256) {
        return n + seen;
    }
}

contract Keen is Tallied {
    function _step(uint256 n) internal override returns (uint256) {
        seen = n;
        return n;
    }
}

/// NOT DECIDED: the function that runs is whichever the variable holds.
contract Chooser {
    uint256 public kept;

    function run(uint256 n, bool keep) external returns (uint256) {
        function(uint256) internal returns (uint256) step = keep ? _keep : _pass;
        return step(n);
    }

    function _keep(uint256 n) internal returns (uint256) {
        kept = n;
        return n;
    }

    function _pass(uint256 n) internal pure returns (uint256) {
        return n;
    }
}
