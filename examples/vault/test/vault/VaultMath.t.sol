// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {KitTest} from "../kit/Kit.sol";
import {Reference} from "../kit/Reference.sol";
import {Math512, Overflow512, DivisionByZero} from "../../src/Math512.sol";

/// @title  MathGate - The Library Behind an External Call, So That a Test Can Expect Its Refusals
contract MathGate {
    function mulDiv(uint256 a, uint256 b, uint256 d) external pure returns (uint256) {
        return Math512.mulDiv(a, b, d);
    }

    function mulDivUp(uint256 a, uint256 b, uint256 d) external pure returns (uint256) {
        return Math512.mulDivUp(a, b, d);
    }
}

/**
 * @title  VaultMath - VM1-VM7: `Math512` against an arithmetic that shares no step with it
 * @notice The library multiplies with `mulmod` and divides with a modular inverse; the kit's `Reference` multiplies
 *         half-words and divides bit by bit. Each fuzz test has a control at points worked by hand, where the
 *         reference itself is checked: two wrong libraries that agree would pass the fuzz test and fail the control.
 */
contract VaultMathTest is KitTest {
    uint256 internal constant MAX = type(uint256).max;
    MathGate internal gate;

    function setUp() public {
        gate = new MathGate();
    }

    /// @dev A fuzzed word of every size: most 256-bit words are huge, and the edges are between the sizes.
    function _sized(uint256 word) internal pure returns (uint256) {
        return word >> (word % 256);
    }

    /// @notice VM1: `mulDiv` is the reference's floor for every input that fits, and `Overflow512` for every other.
    function testFuzz_VM1_mulDivIsTheReferenceRoundedDown(uint256 a, uint256 b, uint256 d) public {
        (a, b, d) = (_sized(a), _sized(b), _bound(_sized(d), 1, MAX));
        if (Reference.fits(a, b, d)) {
            assertEq(gate.mulDiv(a, b, d), Reference.mulDivDown(a, b, d), "VM1: the floor");
        } else {
            _expectTyped(Overflow512.selector);
            gate.mulDiv(a, b, d);
        }
    }

    /// @notice VM2: `mulDiv` and the reference both give the floors worked by hand (the control of VM1).
    function test_VM2_theFloorsWorkedByHand() public view {
        // {a, b, d, floor(a x b / d)}
        uint256[4][8] memory points = [
            [uint256(7), 3, 2, 10],
            [uint256(0), MAX, 5, 0],
            [MAX, MAX, MAX, MAX],
            // 2^255 x 6 / 4 = 2^255 x 1.5
            [uint256(1) << 255, 6, 4, 3 << 254],
            // (2^256 - 1) x 2 / 3, and 2^256 - 1 is a multiple of 3
            [MAX, 2, 3, (MAX / 3) * 2],
            // (2^129 - 1)(2^129 + 1) / 4 = 2^256 - 1/4
            [(uint256(1) << 129) - 1, (uint256(1) << 129) + 1, 4, MAX],
            // 2^200 x (2^100 - 1) / 2^45 = 2^255 - 2^155
            [uint256(1) << 200, (uint256(1) << 100) - 1, uint256(1) << 45, (uint256(1) << 255) - (uint256(1) << 155)],
            // 2^256 / 6, whose rest is 4: above the product's low word, which is 0, so the high word lends one
            [uint256(1) << 128, uint256(1) << 128, 6, (MAX - 3) / 6]
        ];
        for (uint256 i; i < points.length; ++i) {
            (uint256 a, uint256 b, uint256 d) = (points[i][0], points[i][1], points[i][2]);
            assertEq(Reference.mulDivDown(a, b, d), points[i][3], "VM2: the reference, by hand");
            assertEq(gate.mulDiv(a, b, d), points[i][3], "VM2: the library, by hand");
        }
    }

    /// @notice VM3: `mulDivUp` is the reference's ceiling for every input whose ceiling fits.
    function testFuzz_VM3_mulDivUpIsTheReferenceRoundedUp(uint256 a, uint256 b, uint256 d) public view {
        (a, b, d) = (_sized(a), _sized(b), _bound(_sized(d), 1, MAX));
        if (!Reference.fits(a, b, d)) d = a > b ? a : b;
        if (d == 0) d = 1;
        assertEq(gate.mulDivUp(a, b, d), Reference.mulDivUp(a, b, d), "VM3: the ceiling");
    }

    /// @notice VM4: `mulDivUp` and the reference both give the ceilings worked by hand (the control of VM3).
    function test_VM4_theCeilingsWorkedByHand() public view {
        uint256[4][6] memory points = [
            [uint256(7), 3, 2, 11],
            [uint256(6), 3, 2, 9],
            [uint256(0), MAX, 5, 0],
            [MAX, MAX, MAX, MAX],
            // (2^256 - 1) / 2 = 2^255 - 1/2
            [MAX, 1, 2, uint256(1) << 255],
            // 2^256 / 6, whose rest is 4
            [uint256(1) << 128, uint256(1) << 128, 6, (MAX - 3) / 6 + 1]
        ];
        for (uint256 i; i < points.length; ++i) {
            (uint256 a, uint256 b, uint256 d) = (points[i][0], points[i][1], points[i][2]);
            assertEq(Reference.mulDivUp(a, b, d), points[i][3], "VM4: the reference, by hand");
            assertEq(gate.mulDivUp(a, b, d), points[i][3], "VM4: the library, by hand");
        }
    }

    /// @notice VM5: a quotient one unit past 256 bits is refused `Overflow512`; the largest that fits is given.
    function test_VM5_theLimitOfTheQuotientIsExact() public {
        uint256 half = uint256(1) << 128;
        assertEq(gate.mulDiv(half, half - 1, 1), MAX - (half - 1), "VM5: control, the product fits");
        _expectTyped(Overflow512.selector);
        gate.mulDiv(half, half, 1);
        assertEq(gate.mulDiv(MAX, 5, 5), MAX, "VM5: control, the largest quotient");
        _expectTyped(Overflow512.selector);
        gate.mulDiv(MAX, 6, 5);
    }

    /// @notice VM6: a divisor of zero is refused `DivisionByZero` by both functions, whatever the product.
    function test_VM6_aDivisorOfZeroIsRefused() public {
        // Nothing at all, a product of one word, and a product of two
        uint256[2][3] memory factors = [[uint256(0), 0], [uint256(3), 5], [MAX, 5]];
        for (uint256 i; i < factors.length; ++i) {
            (uint256 a, uint256 b) = (factors[i][0], factors[i][1]);
            assertEq(gate.mulDiv(a, b, MAX), Reference.mulDivDown(a, b, MAX), "VM6: control, another divisor");
            _expectTyped(DivisionByZero.selector);
            gate.mulDiv(a, b, 0);
            _expectTyped(DivisionByZero.selector);
            gate.mulDivUp(a, b, 0);
        }
    }

    /// @notice VM7: a ceiling one unit past 256 bits is refused `Overflow512`; the largest that fits is given.
    function test_VM7_aCeilingThatDoesNotFitIsRefused() public {
        // (2^129 - 1)(2^129 + 1) / 4 = 2^256 - 1/4: its floor fits and its ceiling does not
        (uint256 a, uint256 b) = ((uint256(1) << 129) - 1, (uint256(1) << 129) + 1);
        assertEq(gate.mulDiv(a, b, 4), MAX, "VM7: control, the floor of the same product");
        _expectTyped(Overflow512.selector);
        gate.mulDivUp(a, b, 4);
        // 4 x (3 x 2^254 - 1) / 3 = 2^256 - 4/3: its ceiling is the largest word there is
        assertEq(gate.mulDivUp(4, (uint256(3) << 254) - 1, 3), MAX, "VM7: control, the largest ceiling");
        // A floor that does not fit is refused by the ceiling too
        _expectTyped(Overflow512.selector);
        gate.mulDivUp(MAX, 6, 5);
    }
}
