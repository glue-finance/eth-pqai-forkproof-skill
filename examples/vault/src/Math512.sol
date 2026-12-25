// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @notice The quotient does not fit 256 bits.
error Overflow512();
/// @notice The divisor is zero.
error DivisionByZero();

/// @title  Math512 - Multiply Then Divide Without Losing the High Half
/// @notice `a * b / d` with a 512-bit intermediate, rounded down or up. A plain `a * b / d` reverts when `a * b`
///         passes 2^256 although the result would fit.
/// @dev    The method is the one Remco Bloemen published under the MIT licence (https://xn--2-umb.com/21/muldiv). The tests
///         compare every result with a schoolbook long division that shares no step with it.
library Math512 {
    /// @notice floor(a * b / d).
    /// @param  a The first factor.
    /// @param  b The second factor.
    /// @param  d The divisor; zero reverts `DivisionByZero`.
    /// @return r The quotient, rounded down; a quotient above 2^256 - 1 reverts `Overflow512`.
    function mulDiv(uint256 a, uint256 b, uint256 d) internal pure returns (uint256 r) {
        if (d == 0) revert DivisionByZero();
        // every step below is done modulo 2^256 on purpose: the high half is carried by hand
        unchecked {
            uint256 lo = a * b;
            uint256 hi;
            assembly ("memory-safe") {
                let mm := mulmod(a, b, not(0))
                hi := sub(sub(mm, lo), lt(mm, lo))
            }
            if (hi == 0) return lo / d;
            if (d <= hi) revert Overflow512();
            uint256 rem;
            assembly ("memory-safe") {
                rem := mulmod(a, b, d)
                hi := sub(hi, gt(rem, lo))
                lo := sub(lo, rem)
            }
            uint256 twos = d & (0 - d);
            assembly ("memory-safe") {
                d := div(d, twos)
                lo := div(lo, twos)
                twos := add(div(sub(0, twos), twos), 1)
            }
            lo |= hi * twos;
            uint256 inv = (3 * d) ^ 2;
            inv *= 2 - d * inv;
            inv *= 2 - d * inv;
            inv *= 2 - d * inv;
            inv *= 2 - d * inv;
            inv *= 2 - d * inv;
            inv *= 2 - d * inv;
            r = lo * inv;
        }
    }

    /// @notice ceil(a * b / d).
    /// @param  a The first factor.
    /// @param  b The second factor.
    /// @param  d The divisor; zero reverts `DivisionByZero`.
    /// @return r The quotient, rounded up; a quotient above 2^256 - 1 reverts `Overflow512`.
    function mulDivUp(uint256 a, uint256 b, uint256 d) internal pure returns (uint256 r) {
        r = mulDiv(a, b, d);
        if (mulmod(a, b, d) != 0) {
            if (r == type(uint256).max) revert Overflow512();
            unchecked {
                r += 1; // cannot wrap: r is below the largest word
            }
        }
    }
}
