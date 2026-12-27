// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

// A fixture of the self-test: code of a dependency. A reader declares it and does not walk it, so all it knows of a
// function here is what the compiler holds it to: a `pure` or a `view` one changes nothing.
library Tools {
    /// Changes nothing: the compiler refuses a write in a `pure` function.
    function mix(uint256 a, uint256 b) internal pure returns (uint256) {
        return uint256(keccak256(abi.encode(a, b)));
    }

    /// Writes a word of the caller's storage. Nothing in its declaration but the missing `view` says so.
    function stamp(uint256 word) internal {
        assembly {
            sstore(0x51a3, word)
        }
    }
}
