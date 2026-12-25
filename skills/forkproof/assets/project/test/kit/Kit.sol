// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Test} from "forge-std/Test.sol";

/// @notice `_back` was given a snapshot id that names no snapshot.
/// @param  id The id.
error NoSuchSnapshot(uint256 id);

/**
 * @title  KitTest - The Base Every Suite of a Project Inherits
 * @notice Named actors and the few helpers that make the testing rules easy to follow: an honest control from one
 *         snapshot, a typed refusal that also names WHO refused, an assert message that starts with the test's id,
 *         and amounts bounded to what people really move. It knows nothing about the app under test.
 */
abstract contract KitTest is Test {
    // ═══════════════════════════════════════════════════════════════════════════════
    // ACTORS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev Users with something to lose.
    address internal alice;
    address internal bob;
    address internal carol;
    /// @dev The account that profits in an attack.
    address internal attacker;
    /// @dev The account that holds the app's owner role.
    address internal owner;
    /// @dev The account that presses what anyone may press.
    address internal keeper;
    /// @dev An account with no role, no balance and no history.
    address internal stranger;

    /// @dev The private key of every account made with `_actor`, for signatures.
    mapping(address => uint256) internal keyOf;

    constructor() {
        alice = _actor("alice");
        bob = _actor("bob");
        carol = _actor("carol");
        attacker = _actor("attacker");
        owner = _actor("owner");
        keeper = _actor("keeper");
        stranger = _actor("stranger");
    }

    /// @notice Make and label an account whose private key the test holds.
    /// @param  name The label shown in traces.
    /// @return who The account.
    function _actor(string memory name) internal returns (address who) {
        uint256 key;
        (who, key) = makeAddrAndKey(name);
        keyOf[who] = key;
    }

    /// @notice The seven named actors, to run one entry point against every one of them.
    /// @return all The actors: alice, bob, carol, attacker, owner, keeper, stranger.
    function _actors() internal view returns (address[] memory all) {
        all = new address[](7);
        (all[0], all[1], all[2], all[3]) = (alice, bob, carol, attacker);
        (all[4], all[5], all[6]) = (owner, keeper, stranger);
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE HONEST CONTROL
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice Mark the state both arms of a comparison start from.
    /// @dev    The shape: `id = _snap()`, run the scenario WITHOUT the attacker and keep the result in a local
    ///         variable, `_back(id)`, run it WITH the attacker, compare. An error of the harness then falls on both
    ///         arms alike and does not read as a finding.
    /// @return id The mark.
    function _snap() internal returns (uint256 id) {
        id = vm.snapshotState();
    }

    /// @notice Return to a mark. It can be used again.
    /// @dev    Everything on chain returns, the TEST CONTRACT'S OWN STORAGE and the clock included. Local variables
    ///         stay: keep what the control measured in one.
    /// @param  id The mark `_snap` returned.
    function _back(uint256 id) internal {
        if (!vm.revertToState(id)) revert NoSuchSnapshot(id);
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // TYPED REFUSALS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice Expect the next call to revert with an error that has no arguments, whichever contract raises it.
    /// @dev    Read every argument of the call BEFORE this line: an external read between this line and the call is
    ///         taken as the call.
    /// @param  selector The error's selector, `BadInput.selector`.
    function _expectTyped(bytes4 selector) internal {
        vm.expectRevert(selector);
    }

    /// @notice Expect the next call to revert with an error that has no arguments, and `who` to be the FIRST contract
    ///         that reverted in it.
    /// @dev    Two contracts may share an error's name, and a dependency's refusal can look like the app's own check.
    ///         Naming the first contract that reverted tells them apart: the app when its own check spoke; the token
    ///         when the token refused and the app then raised the error for it.
    /// @param  selector The error's selector, as the call itself reverts with it.
    /// @param  who The first contract that reverts.
    function _expectTyped(bytes4 selector, address who) internal {
        vm.expectRevert(selector, who);
    }

    /// @notice Expect the next call to revert with NO data. The compiler does that when an answer is too short to
    ///         decode; use this only where that is the behaviour, and say so in the test's notice.
    function _expectEmptyRevert() internal {
        vm.expectRevert(bytes(""));
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // MESSAGES
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice An assert message that starts with the test's id: `VD3: shares minted for what arrived`.
    /// @dev    For a body two tests share (a fuzz test and its control), which receives the id as an argument. A body
    ///         of one test writes the literal.
    /// @param  id The test's id.
    /// @param  what What must hold.
    /// @return message The message.
    function _idMsg(string memory id, string memory what) internal pure returns (string memory message) {
        message = string.concat(id, ": ", what);
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // AMOUNTS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice Whole tokens in raw units.
    /// @param  whole How many tokens.
    /// @param  decimals The token's decimals.
    /// @return amount The raw units.
    function _units(uint256 whole, uint8 decimals) internal pure returns (uint256 amount) {
        amount = whole * 10 ** decimals;
    }

    /// @notice A fuzzed amount of the size people move: from a hundredth of a token up to `most`.
    /// @dev    A finding that needs a smaller amount than this is a different finding from one that does not: test
    ///         the small ones on their own, with `_dust`.
    /// @param  seed The fuzzed word.
    /// @param  decimals The token's decimals, 2 or more.
    /// @param  most The most raw units, a balance the actor really has.
    /// @return amount The raw units.
    function _realistic(uint256 seed, uint8 decimals, uint256 most) internal pure returns (uint256 amount) {
        amount = _bound(seed, 10 ** (decimals - 2), most);
    }

    /// @notice A fuzzed amount where rounding shows: from 1 to 10,000 raw units.
    /// @param  seed The fuzzed word.
    /// @return amount The raw units.
    function _dust(uint256 seed) internal pure returns (uint256 amount) {
        amount = _bound(seed, 1, 10_000);
    }
}
