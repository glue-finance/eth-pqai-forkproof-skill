// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @notice The quotient does not fit 256 bits.
error ReferenceOverflow();
/// @notice The divisor is zero.
error ReferenceDivisionByZero();

/**
 * @title  Reference - The Arithmetic a Test Checks the App's Arithmetic Against
 * @notice `a * b / d` computed the way it is done on paper: the product in two 256-bit halves from four half-word
 *         products, then a long division, one bit at a time. It is slow and obvious on purpose, and it shares no step
 *         with the usual fast libraries (no `mulmod`, no modular inverse), so an error in one is not repeated in the
 *         other. A test never asserts a library against itself.
 * @dev    Use it in tests only: one division walks 512 bits. Its own control is a few points worked by hand, which
 *         the suite that uses it asserts beside the fuzz test.
 */
library Reference {
    /// @notice floor(a * b / d).
    /// @return q The quotient; one above 2^256 - 1 reverts `ReferenceOverflow`.
    function mulDivDown(uint256 a, uint256 b, uint256 d) internal pure returns (uint256 q) {
        uint256 over;
        (over, q,) = divide(a, b, d);
        if (over != 0) revert ReferenceOverflow();
    }

    /// @notice ceil(a * b / d).
    /// @return q The quotient; one above 2^256 - 1 reverts `ReferenceOverflow`.
    function mulDivUp(uint256 a, uint256 b, uint256 d) internal pure returns (uint256 q) {
        uint256 over;
        uint256 rest;
        (over, q, rest) = divide(a, b, d);
        if (over != 0 || (rest != 0 && q == type(uint256).max)) revert ReferenceOverflow();
        if (rest != 0) ++q;
    }

    /// @notice Whether floor(a * b / d) fits 256 bits.
    function fits(uint256 a, uint256 b, uint256 d) internal pure returns (bool yes) {
        (uint256 over,,) = divide(a, b, d);
        yes = over == 0;
    }

    /// @notice a * b divided by d, whole: the quotient in two halves and what is left.
    /// @return qHigh The high 256 bits of the quotient.
    /// @return qLow The low 256 bits of the quotient.
    /// @return rest The remainder, below d.
    function divide(uint256 a, uint256 b, uint256 d) internal pure returns (uint256 qHigh, uint256 qLow, uint256 rest) {
        if (d == 0) revert ReferenceDivisionByZero();
        (uint256 high, uint256 low) = multiply(a, b);
        unchecked {
            for (uint256 i = 512; i > 0; --i) {
                uint256 bit = i > 256 ? (high >> (i - 257)) & 1 : (low >> (i - 1)) & 1;
                // The remainder is below d, so twice it plus a bit is below 2d: at most one subtraction, and the bit
                // that leaves the word on the left is taken by it.
                uint256 out = rest >> 255;
                rest = (rest << 1) | bit;
                (qHigh, qLow) = ((qHigh << 1) | (qLow >> 255), qLow << 1);
                if (out == 1 || rest >= d) {
                    rest -= d;
                    qLow |= 1;
                }
            }
        }
    }

    /// @notice a * b in two 256-bit halves, from the four products of 128-bit halves.
    /// @return high The high 256 bits.
    /// @return low The low 256 bits.
    function multiply(uint256 a, uint256 b) internal pure returns (uint256 high, uint256 low) {
        uint256 half = type(uint128).max;
        (uint256 a1, uint256 a0) = (a >> 128, a & half);
        (uint256 b1, uint256 b0) = (b >> 128, b & half);
        // Checked arithmetic: no sum below can pass 2^256 - 1, and it would revert if one did.
        uint256 middle = a1 * b0 + ((a0 * b0) >> 128);
        uint256 carried = a0 * b1 + (middle & half);
        low = ((carried & half) << 128) | ((a0 * b0) & half);
        high = a1 * b1 + (middle >> 128) + (carried >> 128);
    }
}
