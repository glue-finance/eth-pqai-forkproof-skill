// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

// THIS FILE IS WRONG ON PURPOSE. It is the second fixture of the review app's self-test, for the one check that needs
// the `transient` keyword (solc 0.8.28 or newer): the self-test reads it as if the build were solc 0.8.30 with the IR
// pipeline, where the two deletes below share one helper and one of them clears the wrong kind of storage.

contract Clears {
    uint256 public kept = 7;
    uint256 transient entered;

    // COMP-1, first half: a delete of a storage variable
    function forgets() external {
        delete kept;
    }

    // COMP-1, second half: a delete of a transient variable of the same type
    function unlocks() external {
        entered = 1;
        delete entered;
    }
}
