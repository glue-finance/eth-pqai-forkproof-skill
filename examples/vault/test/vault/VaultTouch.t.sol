// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {VaultWorld} from "../VaultWorld.sol";
import {TouchList, UndeclaredWord, UndeclaredCoin, UndeclaredAccount, NoWordBehind} from "../kit/TouchList.sol";
import {Vault} from "../../src/Vault.sol";

/// @notice A contract with nothing in it, for {Loose} to create.
contract Empty {}

/**
 * @title  Loose - A Contract That Writes More Than It Says
 * @notice Each function credits `to` and does one thing more that a test of balances would not see.
 */
contract Loose {
    /// @notice What each account is owed.
    mapping(address => uint256) public owed;

    /// @notice Credit `to`, and nothing else.
    function credit(address to, uint256 amount) public payable {
        owed[to] += amount;
    }

    /// @notice Credit `to`, and take the same from somebody who is not in the call.
    function creditFrom(address to, uint256 amount, address bystander) external {
        credit(to, amount);
        owed[bystander] -= amount;
    }

    /// @notice Credit `to`, and pass the coin that came with the call on to somebody else.
    function creditAndSend(address to, address payable other) external payable {
        credit(to, 1);
        (bool ok,) = other.call{value: msg.value}("");
        require(ok);
    }

    /// @notice Credit `to`, and create a contract.
    function creditAndCreate(address to) external returns (address made) {
        credit(to, 1);
        made = address(new Empty());
    }

    /// @notice Write a bystander's record and put it back, then write it again in a call that reverts.
    function nothingStays(address bystander) external {
        uint256 held = owed[bystander];
        owed[bystander] = held + 1;
        owed[bystander] = held;
        try this.creditAndRevert(bystander) {} catch {}
    }

    /// @dev The call that reverts.
    function creditAndRevert(address to) external {
        credit(to, 5);
        revert();
    }

    /// @notice A view that reads no storage.
    function nothing() external pure returns (uint256) {
        return 1;
    }
}

/**
 * @title  VaultTouch - VT1-VT9: what each call may change, and the controls of the touch list
 * @notice A call that moves value is run against the list of the storage words it may change, in the vault and in the
 *         token. Any other changed word is red: another holder's record, a total, a setting. The controls show the
 *         list red on each kind of change it exists for, with the word named.
 */
contract VaultTouchTest is VaultWorld {
    using TouchList for TouchList.List;

    Loose internal loose;

    function setUp() public override {
        super.setUp();
        _deposit(alice, 1_000 * ONE);
        _deposit(bob, 1_000 * ONE);
        _harvest(100 * ONE);
        vm.warp(T0 + 1 hours);
        source.setReady(100 * ONE);
        loose = new Loose();
        loose.credit(bob, 100);
        vm.label(address(loose), "loose");
    }

    /// @dev The two totals, a holder's shares, and the token's balances of the holder and of the vault.
    function _moves(TouchList.List memory may, address who) internal {
        may.behind(address(vault), abi.encodeCall(vault.totalShares, ()));
        may.behind(address(vault), abi.encodeCall(vault.totalAssets, ()));
        may.behind(address(vault), abi.encodeCall(vault.sharesOf, (who)));
        _pays(may, who);
    }

    /// @dev The token's balances of one account and of the vault.
    function _pays(TouchList.List memory may, address who) internal {
        may.behind(address(token), abi.encodeCall(token.balanceOf, (who)));
        may.behind(address(token), abi.encodeCall(token.balanceOf, (address(vault))));
    }

    /// @dev End the recording and hold the call to its list: every changed word declared, every declared word changed.
    function _judge(string memory id, TouchList.List memory may, uint256 expected) internal {
        (uint256 changed, uint256 idle) = may.stop();
        assertEq(changed, expected, _idMsg(id, "the words the call changes"));
        assertEq(idle, 0, _idMsg(id, "and the list names no other"));
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE VAULT
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VT1: a deposit changes the two totals, the receiver's shares and two balances, and no other word.
    function test_VT1_aDepositChangesFiveWords() public {
        TouchList.List memory may;
        _moves(may, alice);
        TouchList.start();
        _deposit(alice, 10 * ONE);
        _judge("VT1", may, 5);
    }

    /// @notice VT2: a withdrawal while a yield is released changes the same five words, and nobody else's record.
    function test_VT2_aWithdrawalChangesFiveWords() public {
        _harvest(100 * ONE);
        vm.warp(T0 + 1 hours + RELEASE / 2);
        TouchList.List memory may;
        _moves(may, alice);
        TouchList.start();
        _withdraw(alice, 10 * ONE);
        _judge("VT2", may, 5);
    }

    /// @notice VT3: a harvest changes the booked total, the yield and its time, two credits, and what the source moved.
    function test_VT3_aHarvestChangesItsOwnBooksOnly() public {
        TouchList.List memory may;
        may.behind(address(vault), abi.encodeCall(vault.totalAssets, ()));
        may.behind(address(vault), abi.encodeCall(vault.lockedYield, ()));
        may.behind(address(vault), abi.encodeCall(vault.lastHarvest, ()));
        may.behind(address(vault), abi.encodeCall(vault.creditOf, (keeper)));
        may.behind(address(vault), abi.encodeCall(vault.creditOf, (treasury)));
        // The source and the token are not what this test is about
        may.whole(address(source));
        may.whole(address(token));
        source.setReady(200 * ONE);
        (uint64 fee, bool paused) = (vault.fee(), vault.depositsPaused());
        TouchList.start();
        vm.prank(keeper);
        vault.harvest();
        (, uint256 idle) = may.stop();
        assertEq(idle, 0, "VT3: every word named did change");
        // The time shares its word with two settings, which the list therefore lets through
        assertEq(vault.fee(), fee, "VT3: the fee, in the same word");
        assertEq(vault.depositsPaused(), paused, "VT3: and the pause, in the same word");
    }

    /// @notice VT4: taking a credit changes that credit and two balances.
    function test_VT4_takingACreditChangesThreeWords() public {
        TouchList.List memory may;
        may.behind(address(vault), abi.encodeCall(vault.creditOf, (treasury)));
        _pays(may, treasury);
        TouchList.start();
        vm.prank(treasury);
        vault.takeCredit();
        _judge("VT4", may, 3);
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE CONTROLS OF THE LIST
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev The end of a recording behind an external call, so that its refusal can be caught.
    function judged(TouchList.List memory may) external returns (uint256 changed, uint256 idle) {
        return may.stop();
    }

    /// @dev The list that lets one account's record in `loose` change.
    function _credits(address to) internal returns (TouchList.List memory may) {
        may.behind(address(loose), abi.encodeCall(loose.owed, (to)));
    }

    /// @notice VT5: a call that also writes a bystander's record is red, and the refusal names the word and its values.
    function test_VT5_aBystandersRecordIsRed() public {
        TouchList.List memory may = _credits(alice);
        TouchList.start();
        loose.creditFrom(alice, 40, bob);
        (bool ok, bytes memory why) = address(this).call(abi.encodeCall(this.judged, (may)));
        assertFalse(ok, "VT5: red");
        bytes32 slot = keccak256(abi.encode(bob, uint256(0)));
        bytes memory expected = abi.encodeWithSelector(
            UndeclaredWord.selector, address(loose), slot, bytes32(uint256(100)), bytes32(uint256(60)), 0
        );
        assertEq(why, expected, "VT5: the contract, the word, what it was and what it became");

        // CONTROL: the same credit without the second write is green on the same list
        TouchList.start();
        loose.credit(alice, 40);
        (uint256 changed, uint256 idle) = may.stop();
        assertEq(changed, 1, "VT5: control, one word changed");
        assertEq(idle, 0, "VT5: control, the one declared");
    }

    /// @notice VT6: coin that reaches somebody the test did not declare is red, and green once both ends are declared.
    function test_VT6_coinThatMovedIsRedUntilDeclared() public {
        vm.deal(alice, 2 ether);
        TouchList.List memory may = _credits(alice);
        may.coin(alice);
        TouchList.start();
        vm.prank(alice);
        loose.creditAndSend{value: 1 ether}(alice, payable(stranger));
        (bool ok, bytes memory why) = address(this).call(abi.encodeCall(this.judged, (may)));
        assertFalse(ok, "VT6: red");
        assertEq(
            why,
            abi.encodeWithSelector(UndeclaredCoin.selector, stranger, int256(1 ether), 0),
            "VT6: the one who was paid, and how much; the contract it passed through kept nothing"
        );
        may.coin(stranger);
        TouchList.start();
        vm.prank(alice);
        loose.creditAndSend{value: 1 ether}(alice, payable(stranger));
        may.stop();
        assertEq(stranger.balance, 2 ether, "VT6: control, declared and green");
    }

    /// @notice VT7: a contract the call creates is red until the test declares it.
    function test_VT7_aCreatedContractIsRedUntilDeclared() public {
        TouchList.List memory may = _credits(alice);
        address next = vm.computeCreateAddress(address(loose), vm.getNonce(address(loose)));
        TouchList.start();
        loose.creditAndCreate(alice);
        (bool ok, bytes memory why) = address(this).call(abi.encodeCall(this.judged, (may)));
        assertFalse(ok, "VT7: red");
        assertEq(why, abi.encodeWithSelector(UndeclaredAccount.selector, next, 0), "VT7: the new contract");
        may.whole(vm.computeCreateAddress(address(loose), vm.getNonce(address(loose))));
        TouchList.start();
        assertTrue(loose.creditAndCreate(alice) != next, "VT7: control, another contract");
        may.stop();
    }

    /// @notice VT8: a word written and put back, and a write inside a call that reverted, are no change.
    function test_VT8_whatDoesNotStayIsNoChange() public {
        TouchList.List memory may = _credits(bob);
        TouchList.start();
        loose.nothingStays(bob);
        (uint256 changed, uint256 idle) = may.stop();
        assertEq(changed, 0, "VT8: nothing changed");
        assertEq(idle, 1, "VT8: and the word the list names is counted as idle, so a loose list shows");
    }

    /// @dev `behind` as an external call, so that its refusal can be caught.
    function declared(address account, bytes memory data) external {
        TouchList.List memory may;
        may.behind(account, data);
    }

    /// @notice VT9: a view that reads no word declares nothing, and naming it is refused instead of passing in silence.
    function test_VT9_aViewThatReadsNothingIsRefused() public {
        bytes memory data = abi.encodeCall(loose.nothing, ());
        (bool ok, bytes memory why) = address(this).call(abi.encodeCall(this.declared, (address(loose), data)));
        assertFalse(ok, "VT9: refused");
        assertEq(why, abi.encodeWithSelector(NoWordBehind.selector, address(loose), data), "VT9: and it says which");
        // CONTROL: a view of a record is taken
        this.declared(address(loose), abi.encodeCall(loose.owed, (bob)));
    }
}
