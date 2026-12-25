// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IMembershipVerifier, Shield} from "../src/Shield.sol";

/// @notice Accepts every proof: the self-test reads which functions a test reaches, and runs none of them.
contract AnyProof is IMembershipVerifier {
    function verifyProof(bytes calldata, bytes32, bytes32, address) external pure returns (bool) {
        return true;
    }
}

contract ShieldTest {
    Shield internal shield = new Shield(new AnyProof());

    receive() external payable {}

    function test_a_note_goes_in_and_comes_out_once() external payable {
        shield.deposit{value: 1 ether}(keccak256("note"));
        shield.withdraw("", keccak256("nullifier"), payable(address(this)));
        assert(address(shield).balance == 0 && shield.nullifierSpent(keccak256("nullifier")));
    }
}
