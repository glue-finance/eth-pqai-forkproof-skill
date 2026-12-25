// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @notice Checks a proof that a deposit exists, without learning which one.
interface IMembershipVerifier {
    function verifyProof(bytes calldata proof, bytes32 root, bytes32 nullifierHash, address payee) external view returns (bool);
}

/// @title A fixture of the self-test: nobody holds a power over it, and it hides who withdraws. Never deploy it.
contract Shield {
    IMembershipVerifier public immutable verifier;
    uint256 public constant NOTE = 1 ether;
    bytes32 public commitmentsRoot;
    mapping(bytes32 => bool) public nullifierSpent;

    event Deposit(bytes32 indexed commitment);

    error Refused();

    constructor(IMembershipVerifier verifier_) {
        verifier = verifier_;
    }

    /// @notice Adds one note of 1 ETH to the set.
    /// @param commitment The hash only the depositor can open.
    function deposit(bytes32 commitment) external payable {
        if (msg.value != NOTE) revert Refused();
        commitmentsRoot = keccak256(abi.encode(commitmentsRoot, commitment));
        emit Deposit(commitment);
    }

    /// @notice Pays one note to `payee`, for a proof that some deposit of the set was not spent yet.
    /// @param proof The proof of membership.
    /// @param nullifierHash What marks the note as spent, and names no deposit.
    /// @param payee Who is paid.
    function withdraw(bytes calldata proof, bytes32 nullifierHash, address payable payee) external {
        if (nullifierSpent[nullifierHash] || !verifier.verifyProof(proof, commitmentsRoot, nullifierHash, payee)) revert Refused();
        nullifierSpent[nullifierHash] = true;
        (bool ok,) = payee.call{value: NOTE}("");
        if (!ok) revert Refused();
    }
}
