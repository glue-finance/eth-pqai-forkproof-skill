// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/* Fixtures for the audit checks that ask about a number: what a cast cuts, what a product can reach, what wraps.
   Every function that is right has a neighbour that looks the same and is dangerous. */

error TooLarge();

/// MATH-3: a number put into a narrower type.
contract Narrowed {
    uint64 public last;
    uint256 internal pair; // an amount in the low 128 bits, a time above it
    uint256 internal blend; // looks like the pair, and one line writes across the middle
    address public home;
    mapping(uint160 => uint256) public held;

    /// PROVED: refused above what the type holds.
    function bounded(uint256 x) external {
        if (x > type(uint64).max) revert TooLarge();
        last = uint64(x);
    }

    /// DANGEROUS: also compared one line above, with a number that says nothing of the type.
    function positive(uint256 x) external {
        if (x == 0) revert TooLarge();
        if (x > 1) last = uint64(x);
    }

    /// DANGEROUS: refused above what a wider type holds.
    function wider(uint256 x) external {
        if (x > type(uint128).max) revert TooLarge();
        last = uint64(x);
    }

    /// DANGEROUS: the comparison came before the number grew.
    function grown(uint256 x) external {
        if (x > type(uint64).max) revert TooLarge();
        x = x * 3;
        last = uint64(x);
    }

    /// PROVED: the smaller of two, and one of them fits.
    function capped(uint256 x) external {
        last = uint64(x < 1e18 ? x : 1e18);
    }

    /// DANGEROUS: the larger of two.
    function raised(uint256 x) external {
        last = uint64(x > 1e18 ? x : 1e18);
    }

    function pack(uint128 amount, uint64 at) external {
        pair = uint256(amount) | (uint256(at) << 128);
    }

    /// PROVED: the word holds two numbers, and each is taken out whole.
    function unpack() external returns (uint128 amount) {
        amount = uint128(pair);
        last = uint64(pair >> 128);
    }

    function stir(uint256 amount, uint64 at) external {
        blend = amount + (uint256(at) << 128);
    }

    /// DANGEROUS: the same reading of a word whose low number can be as large as the caller likes.
    function unstir() external returns (uint128 amount) {
        amount = uint128(blend);
        last = uint64(blend >> 128);
    }

    /// PROVED: an address made from a hash is its last 160 bits.
    function place(bytes32 salt, bytes32 code) external {
        home = address(uint160(uint256(keccak256(abi.encodePacked(bytes1(0xff), address(this), salt, code)))));
    }

    /// DANGEROUS: the same cut, and the result is used as a number of its own.
    function file(bytes32 salt, uint256 x) external {
        held[uint160(uint256(keccak256(abi.encode(salt))))] = x;
    }
}

/// MATH-4: arithmetic without the compiler's check.
contract Unchecked {
    mapping(address => uint256) public has;
    uint256 public sum;

    /// PROVED: the comparison bounds the subtraction.
    function take(uint256 x) external {
        uint256 had = has[msg.sender];
        if (x > had) revert TooLarge();
        unchecked {
            has[msg.sender] = had - x;
        }
    }

    /// DANGEROUS: compared with something else.
    function draw(uint256 x) external {
        uint256 had = has[msg.sender];
        if (x > sum) revert TooLarge();
        unchecked {
            has[msg.sender] = had - x;
        }
    }

    /// PROVED: a sum that wrapped is smaller than what was added, and is refused.
    function add(uint256 x) external {
        uint256 next;
        unchecked {
            next = sum + x;
        }
        if (next < x) revert TooLarge();
        sum = next;
    }

    /// DANGEROUS: also tested, and the test says nothing of a sum that wrapped.
    function join(uint256 x) external {
        uint256 next;
        unchecked {
            next = sum + x;
        }
        if (next < 10) revert TooLarge();
        sum = next;
    }

    /// PROVED: eight bits moved up by eight.
    function lift(uint256 x) external {
        unchecked {
            sum = ((x & 0xff) << 8) / 2 + 1;
        }
    }

    /// DANGEROUS: the sum cannot wrap here either, and the same shift of a whole word loses its top bits.
    function hoist(uint256 x) external {
        unchecked {
            sum = (x << 8) / 2 + 1;
        }
    }
}

/// MATH-4 and TIME-2: numbers that start again at zero on purpose.
contract Turning {
    uint32 public since;
    uint256 public paid;

    /// PROVED: the seconds are written down and only ever subtracted from the seconds of now, without the check.
    function start() external {
        since = uint32(block.timestamp);
    }

    function spent() external view returns (uint32 went) {
        unchecked {
            went = uint32(block.timestamp) - since;
        }
    }
}

/// DANGEROUS: the same 32 bits, and one line asks which of two is later.
contract Stopping {
    uint32 public since;

    function start() external {
        since = uint32(block.timestamp);
    }

    function open() external view returns (bool) {
        return uint32(block.timestamp) > since;
    }
}

/// PROVED (`settle`): the total and the mark wrap together, and only their difference is read.
contract Running {
    uint256 internal total;
    mapping(address => uint256) internal mark;
    mapping(address => uint256) public owed;

    function grow(uint256 x) external {
        unchecked {
            total += x;
        }
    }

    function settle() external {
        uint256 now_ = total;
        unchecked {
            owed[msg.sender] = now_ - mark[msg.sender];
        }
        mark[msg.sender] = now_;
    }
}

/// DANGEROUS (`settle`): the same difference, and another line writes the mark from outside.
contract Runaway {
    uint256 internal total;
    mapping(address => uint256) internal mark;
    mapping(address => uint256) public owed;

    function grow(uint256 x) external {
        unchecked {
            total += x;
        }
    }

    function move(uint256 to) external {
        mark[msg.sender] = to;
    }

    function settle() external {
        uint256 now_ = total;
        unchecked {
            owed[msg.sender] = now_ - mark[msg.sender];
        }
        mark[msg.sender] = now_;
    }
}

/// DANGEROUS (`settle`): the copy of the total is taken first and the mark is written after it: the difference is below zero.
contract Overtaken {
    uint256 internal total;
    mapping(address => uint256) internal mark;
    mapping(address => uint256) public owed;

    function settle(uint256 x) external {
        uint256 then = total;
        unchecked {
            total += x;
        }
        mark[msg.sender] = total;
        unchecked {
            owed[msg.sender] = then - mark[msg.sender];
        }
    }
}

/// MATH-1 and MATH-2: a product that is divided, and a division that is multiplied.
contract Shares {
    uint256 public out;

    /// PROVED: two numbers of 128 bits.
    function part(uint128 a, uint128 b, uint256 d) external {
        out = uint256(a) * b / d;
    }

    /// DANGEROUS: one of them has 256.
    function portion(uint256 a, uint128 b, uint256 d) external {
        out = a * b / d;
    }

    /// PROVED: the largest multiple of the step.
    function floor(uint256 x, uint256 step) external {
        out = x / step * step;
    }

    /// DANGEROUS: divided by one number and multiplied by another.
    function scale(uint256 x, uint256 step, uint256 rate) external {
        out = x / step * rate;
    }
}

/// HYG-4: several pieces hashed without their lengths.
contract Joined {
    string internal constant HEAD = "name:";
    mapping(bytes32 => bool) public known;

    /// PROVED: the first piece is written in the code, so one piece alone can change its length.
    function name(string calldata a) external {
        known[keccak256(abi.encodePacked(HEAD, a))] = true;
    }

    /// DANGEROUS: two can.
    function names(string calldata a, string calldata b) external {
        known[keccak256(abi.encodePacked(a, b))] = true;
    }
}

/// One question for several places: every one of them is right once `Portions.mulDiv` keeps its word.
library Portions {
    function mulDiv(uint256 a, uint256 b, uint256 d) internal pure returns (uint256 r) {
        unchecked {
            uint256 lo = a * b;
            uint256 hi;
            assembly {
                let m := mulmod(a, b, not(0))
                hi := sub(sub(m, lo), lt(m, lo))
            }
            if (hi == 0) return lo / d;
            if (hi >= d) revert TooLarge();
            uint256 rest;
            assembly {
                rest := mulmod(a, b, d)
                hi := sub(hi, gt(rest, lo))
                lo := sub(lo, rest)
            }
            uint256 two = d & (~d + 1);
            uint256 inv = (3 * (d / two)) ^ 2;
            for (uint256 i; i < 6; ++i) {
                inv *= 2 - (d / two) * inv;
            }
            r = (lo / two | hi * ((0 - two) / two + 1)) * inv;
        }
    }
}

contract Split {
    uint128 public one;
    uint128 public two;

    /// WAITS for the helper: at most the 128 bits it began with.
    function left(uint128 x, uint256 part) external {
        if (part > 1e18) revert TooLarge();
        one = uint128(Portions.mulDiv(x, part, 1e18));
    }

    /// WAITS for the same helper.
    function right(uint128 x, uint256 part) external {
        if (part > 1e18) revert TooLarge();
        two = uint128(Portions.mulDiv(x, part, 1e18));
    }

    /// DANGEROUS: the helper keeping its word does not settle it, because the part has no bound.
    function over(uint128 x, uint256 part) external {
        two = uint128(Portions.mulDiv(x, part, 1e18));
    }
}
