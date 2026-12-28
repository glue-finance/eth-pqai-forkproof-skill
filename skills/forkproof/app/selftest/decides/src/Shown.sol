// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/* Fixtures for one rule of the audit checks: a place inside code that only reads and answers text is a note. A place inside code
   whose number somebody else can pay on stays a question. */

interface IName {
    function name() external view returns (string memory);
    function worth() external view returns (uint256);
}

contract Card {
    IName internal immutable token;
    mapping(uint256 => uint256) internal size;

    constructor(IName t) {
        token = t;
    }

    function put(uint256 id, uint256 x) external {
        size[id] = x;
    }

    /// NOTE: a name that is not answered shows as an empty text.
    function title() external view returns (string memory s) {
        try token.name() returns (string memory n) {
            s = n;
        } catch {
            s = "";
        }
    }

    /// DANGEROUS: the same shape, and the answer is a number: a zero for "it failed" is a price for whoever reads it.
    function worth() external view returns (uint256 x) {
        try token.worth() returns (uint256 n) {
            x = n;
        } catch {
            x = 0;
        }
    }

    /// NOTE: run by functions that answer text alone.
    function _short(uint256 x) internal pure returns (string memory) {
        return string(abi.encodePacked(uint8(48 + uint8(x))));
    }

    function label(uint256 id) external view returns (string memory) {
        return _short(size[id]);
    }

    /// DANGEROUS: the same step, run by a function that answers a number too.
    function _low(uint256 x) internal pure returns (uint8) {
        return uint8(x);
    }

    function tag(uint256 id) external view returns (string memory) {
        return _low(size[id]) == 0 ? "small" : "large";
    }

    function lowOf(uint256 id) external view returns (uint8) {
        return _low(size[id]);
    }
}
