// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {VaultWorld} from "../VaultWorld.sol";
import {PausableToken} from "../kit/HostileTokens.sol";
import {Reference} from "../kit/Reference.sol";
import {Vault} from "../../src/Vault.sol";
import {IYieldSource} from "../../src/Interfaces.sol";
import {BadInput, BadAsset, NoFunds} from "../../src/Errors.sol";

/**
 * @title  VaultWithdraw - VW1-VW19: what `withdraw` and `takeCredit` pay, who keeps the rounding, what they refuse
 * @notice Every figure is worked by hand from the rule (assets = shares x the released assets / all shares, rounded
 *         down) or taken from the test's own reference arithmetic. The two attacks on the price of a share are
 *         measured against the same life without the attacker. The refusal `Reentrancy` needs a hostile token (family
 *         VX), and the attack around a harvest stands with the release of its yield (family VH).
 */
contract VaultWithdrawTest is VaultWorld {
    // ═══════════════════════════════════════════════════════════════════════════════
    // WHAT A WITHDRAWAL PAYS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VW1: a withdrawal burns the shares and pays their part of all assets, released yield included.
    function test_VW1_aWithdrawalPaysItsPartOfAllAssets() public {
        _deposit(alice, 1_000 * ONE);
        // 100 of yield, 10 of it the fee: once released, 1,090 assets behind 1,000,000,000 shares
        _harvestReleased(100 * ONE);
        vm.expectEmit(address(vault));
        emit Vault.Withdrawn(alice, alice, 545 * ONE, 500_000_000);
        uint256 assets = _withdraw(alice, 500_000_000);

        assertEq(assets, 545 * ONE, "VW1: half the shares pay half of 1,090");
        assertEq(token.balanceOf(alice), WEALTH - 1_000 * ONE + 545 * ONE, "VW1: the wallet received it");
        assertEq(vault.sharesOf(alice), 499_999_000, "VW1: the shares are gone");
        assertEq(vault.totalShares(), 500_000_000, "VW1: from the total too");
        assertEq(vault.totalAssets(), 545 * ONE, "VW1: and the assets from the books");
    }

    /// @notice VW2: the asset goes to the receiver the caller names, and to the caller when it names nobody.
    function test_VW2_theReceiverNamedIsTheOneWhoIsPaid() public {
        _deposit(alice, 1_000 * ONE);
        vm.startPrank(alice);
        vm.expectEmit(address(vault));
        emit Vault.Withdrawn(alice, bob, 10 * ONE, 10 * ONE);
        vault.withdraw(10 * ONE, bob);
        vault.withdraw(20 * ONE, address(0));
        vm.stopPrank();
        assertEq(token.balanceOf(bob), WEALTH + 10 * ONE, "VW2: the receiver named is paid");
        assertEq(token.balanceOf(alice), WEALTH - 1_000 * ONE + 20 * ONE, "VW2: nobody named means the caller");
    }

    /// @notice VW3: the fraction of a unit a withdrawal does not pay stays with the holders who remain.
    function test_VW3_theDustStaysInTheVault() public {
        _deposit(alice, 1_000 * ONE);
        _deposit(bob, 1_000 * ONE);
        // 1 token of yield, a tenth of it the fee: once released, 2,000,900,000 assets behind 2,000,000,000 shares
        _harvestReleased(ONE);
        // 333 x 2,000,900,000 / 2,000,000,000 = 333.14...
        assertEq(_withdraw(alice, 333), 333, "VW3: the fraction is not paid");
        assertEq(vault.totalAssets(), 2_000_900_000 - 333, "VW3: it is still in the books");
        assertGt(
            vault.totalAssets() * 2_000_000_000,
            2_000_900_000 * vault.totalShares(),
            "VW3: a share is worth more after it"
        );
    }

    /// @dev The body VW4 and VW5 share: `elapsed` seconds after a harvest, a deposit taken out at once pays what
    ///      the rule says, never more than was put in, and at least that less what the three roundings can take: one
    ///      share, one unit of the locked yield and one unit of the payment. The vault opened at one share a unit.
    function _roundTrip(uint256 first, uint256 gain, uint256 elapsed, uint256 amount, string memory id)
        internal
        returns (uint256 back)
    {
        _deposit(alice, first);
        _harvest(gain);
        vm.warp(T0 + elapsed);
        // The locked yield rounds up for a withdrawal, so that nobody is paid a unit that is not released
        uint256 released = first + _kept(gain) - _lockedAt(_kept(gain), elapsed, true);
        uint256 oneShare = Reference.mulDivUp(1, released, first);
        uint256 shares = _deposit(bob, amount);
        uint256 expected = Reference.mulDivDown(shares, released + amount, first + shares);
        assertEq(vault.previewWithdraw(shares), expected, _idMsg(id, "the preview is the rule"));
        back = _withdraw(bob, shares);
        assertEq(back, expected, _idMsg(id, "the withdrawal is the preview"));
        assertLe(back, amount, _idMsg(id, "never more than was put in"));
        assertGe(back + oneShare + 2, amount, _idMsg(id, "short by the three roundings at most"));
    }

    /// @notice VW4: a deposit taken out at once, at any second of a release, never pays a profit.
    function testFuzz_VW4_aRoundTripNeverPaysAProfit(uint256 first, uint256 gain, uint256 elapsed, uint256 amount)
        public
    {
        first = _realistic(first, DEC, WEALTH);
        gain = _bound(gain, 0, 10 * first);
        amount = _realistic(amount, DEC, WEALTH);
        _roundTrip(first, gain, _bound(elapsed, 0, RELEASE + 1), amount, "VW4");
    }

    /// @notice VW5: the round trip at a point worked by hand loses exactly one unit (the control of VW4).
    function test_VW5_theRoundTripAtAPointWorkedByHand() public {
        // 1,090,000,000 behind 1,000,000,000: 100,000,000 buys 91,743,119 shares, and these pay 99,999,999.7...
        uint256 back = _roundTrip(1_000 * ONE, 100 * ONE, RELEASE, 100 * ONE, "VW5");
        assertEq(back, 99_999_999, "VW5: the figure worked by hand");
    }

    /// @notice VW6: with no shares in the vault a withdrawal's preview is zero, not a revert.
    function test_VW6_thePreviewOfAnEmptyVaultIsZero() public view {
        assertEq(vault.previewWithdraw(ONE), 0, "VW6: nothing to pay");
    }

    /// @notice VW7: a holder is paid whatever else is broken: deposits closed, the feed dead, the yield source dead.
    function test_VW7_nothingElseCanStopAWithdrawal() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        // Control: what is paid with everything working
        uint256 id = _snap();
        uint256 calm = _withdraw(alice, shares);
        _back(id);
        _settings(1, true, source);
        feed.setDown(true);
        source.setDown(true);
        assertEq(_withdraw(alice, shares), calm, "VW7: the same payment with everything broken");
        assertEq(calm, shares, "VW7: control, one unit a share");
    }

    /// @notice VW8: after the last holder leaves, only the dead shares stay, and the vault still takes a deposit.
    function test_VW8_theVaultLivesOnAfterTheLastHolderLeaves() public {
        _withdraw(alice, _deposit(alice, 1_000 * ONE));
        assertEq(vault.totalShares(), DEAD_SHARES, "VW8: the dead shares remain");
        assertEq(vault.totalAssets(), DEAD_SHARES, "VW8: and what stands behind them");
        assertEq(_deposit(bob, 1_000 * ONE), 1_000 * ONE, "VW8: the next deposit lands at the same price");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // ATTACKS ON THE PRICE OF A SHARE
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev The attacker opens the vault with one share; the victim deposits; the victim leaves.
    function _victimLeaves(uint256 donation, uint256 amount) internal returns (uint256 paid) {
        _deposit(attacker, 1_001);
        if (donation != 0) {
            vm.prank(attacker);
            token.transfer(address(vault), donation);
        }
        paid = _withdraw(bob, _deposit(bob, amount));
    }

    /// @notice VW9: the first depositor cannot take from the second by sending tokens to the vault.
    function test_VW9_aFirstDepositorsDonationTakesNothingFromTheNext() public {
        // Control: the same life without the donation
        uint256 id = _snap();
        uint256 alone = _victimLeaves(0, 10_000 * ONE);
        _back(id);
        uint256 attacked = _victimLeaves(100_000 * ONE, 10_000 * ONE);
        uint256 recovered = _withdraw(attacker, 1);

        assertEq(alone, 10_000 * ONE, "VW9: control, the second depositor gets its deposit back");
        assertEq(attacked, alone, "VW9: the same with the donation");
        assertEq(recovered, 1, "VW9: the attacker's share pays one unit of the 100,000 tokens it gave away");
    }

    /// @notice VW10: raising the price of a share through the yield costs a thousand times what a depositor can lose.
    function test_VW10_raisingThePriceThroughYieldCostsFarMoreThanItTakes() public {
        // The most a depositor can lose is just under one share: 1,797 tokens at about 899.1 a share buy one share
        uint256 amount = 1_797 * ONE;
        uint256 id = _snap();
        uint256 alone = _victimLeaves(0, amount);
        _back(id);

        uint256 given = 1_000_000 * ONE;
        _deposit(attacker, 1_001);
        // The attacker pays the yield itself and presses, so that it also gets the presser's part
        source.setReady(given);
        vm.startPrank(attacker);
        vault.harvest();
        uint256 recovered = vault.takeCredit();
        vm.stopPrank();
        vm.warp(T0 + RELEASE);
        uint256 attacked = _withdraw(bob, _deposit(bob, amount));
        recovered += _withdraw(attacker, 1);

        assertEq(alone, amount, "VW10: control, nothing is lost without the attack");
        assertLt(attacked, alone, "VW10: the depositor loses part of one share to rounding");
        assertLe(alone - attacked, given / 1_000, "VW10: at most a thousandth of what the attacker gave");
        assertLt(recovered, given / 50, "VW10: the attacker recovers less than a fiftieth");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // WHAT A WITHDRAWAL REFUSES, IN THE ORDER OF THE CODE
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev One refused withdrawal of Alice's: the typed error, raised by the vault's own check, and nothing moved.
    function _refused(uint256 shares, address receiver, bytes4 selector, string memory id) internal {
        bytes32 before = _books();
        _expectTyped(selector, address(vault));
        vm.prank(alice);
        vault.withdraw(shares, receiver);
        assertEq(_books(), before, _idMsg(id, "nothing moved"));
    }

    /// @notice VW11: a withdrawal of no shares is refused `BadInput`.
    function test_VW11_aWithdrawalOfNothingIsRefused() public {
        _deposit(alice, ONE);
        _refused(0, alice, BadInput.selector, "VW11");
    }

    /// @notice VW12: the vault itself is refused as the receiver, `BadInput`.
    function test_VW12_theVaultIsNoReceiverOfItsOwnAssets() public {
        _deposit(alice, ONE);
        _refused(1, address(vault), BadInput.selector, "VW12");
    }

    /// @notice VW13: a holder cannot burn more shares than it holds, `NoFunds`; the others' and the dead ones stay.
    function test_VW13_nobodyBurnsSharesItDoesNotHold() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        _deposit(bob, 1_000 * ONE);
        _refused(shares + 1, alice, NoFunds.selector, "VW13");
        assertEq(_withdraw(alice, shares), shares, "VW13: control, exactly what it holds lands");
        _refused(1, alice, NoFunds.selector, "VW13");
    }

    /// @notice VW14: a payment the token refuses reverts `BadAsset`, burns nothing, and lands when it is allowed.
    function test_VW14_aRefusedPaymentLeavesTheSharesInPlace() public {
        PausableToken stopped = new PausableToken("Stopped", DEC);
        (Vault v,) = _vaultOf(stopped);
        _fund(stopped, v);
        vm.prank(alice);
        uint256 shares = v.deposit(1_000 * ONE, address(0));
        stopped.setPaused(true);
        bytes32 before = _booksOf(v, stopped);
        _expectTyped(BadAsset.selector, address(stopped));
        vm.prank(alice);
        v.withdraw(shares, address(0));
        assertEq(_booksOf(v, stopped), before, "VW14: nothing moved");
        stopped.setPaused(false);
        vm.prank(alice);
        assertEq(v.withdraw(shares, address(0)), shares, "VW14: control, the same call lands later");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // CREDITS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VW15: a credit is paid whole to the account it was booked for, once.
    function test_VW15_aCreditIsPaidOnce() public {
        _deposit(alice, 1_000 * ONE);
        _harvest(100 * ONE);
        assertEq(vault.creditOf(treasury), 9 * ONE, "VW15: nine tenths of the fee are credited");
        vm.prank(treasury);
        assertEq(vault.takeCredit(), 9 * ONE, "VW15: the whole credit is paid");
        assertEq(token.balanceOf(treasury), 9 * ONE, "VW15: into the payee's wallet");
        assertEq(vault.creditOf(treasury), 0, "VW15: and is gone from the books");
        _expectTyped(NoFunds.selector, address(vault));
        vm.prank(treasury);
        vault.takeCredit();
    }

    /// @notice VW16: an account with no credit is refused `NoFunds`, whoever else has one.
    function test_VW16_nobodyTakesAnotherPayeesCredit() public {
        _deposit(alice, 1_000 * ONE);
        _harvest(100 * ONE);
        bytes32 before = _books();
        _expectTyped(NoFunds.selector, address(vault));
        vm.prank(attacker);
        vault.takeCredit();
        assertEq(_books(), before, "VW16: nothing moved");
    }

    /// @notice VW17: taking a credit changes nothing for the holders of shares.
    function test_VW17_aCreditIsNotPaidOutOfTheHoldersAssets() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        _harvestReleased(100 * ONE);
        // Control: what Alice is paid while the credits still wait
        uint256 id = _snap();
        uint256 waiting = _withdraw(alice, shares);
        _back(id);
        vm.prank(treasury);
        vault.takeCredit();
        vm.prank(keeper);
        vault.takeCredit();
        assertEq(_withdraw(alice, shares), waiting, "VW17: the same payment after both credits left");
        assertGt(waiting, 1_000 * ONE, "VW17: control, the payment holds yield");
    }

    /// @notice VW18: a credit stays with the payee it was booked for when the owner names another treasury.
    function test_VW18_aCreditOutlivesAChangeOfTreasury() public {
        _deposit(alice, 1_000 * ONE);
        _harvest(100 * ONE);
        vm.prank(owner);
        vault.setSettings(FEE, carol, 0, false, IYieldSource(address(0)));
        assertEq(vault.creditOf(carol), 0, "VW18: the next treasury starts with nothing");
        vm.prank(treasury);
        assertEq(vault.takeCredit(), 9 * ONE, "VW18: the former one takes what it earned");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // WHILE A YIELD IS BEING RELEASED
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VW19: a payment counts the yield still locked rounded up, worked by hand (a control of VW4).
    function test_VW19_aPaymentNeverHoldsAUnitThatIsNotReleased() public {
        uint256 shares = _deposit(alice, 10_000);
        _harvest(7);
        // 6 of the 7 are the holders'. After 660 seconds 6 x 2,940 / 3,600 = 4.9 are locked: 5 for a payment, so
        // 10,001 of the 10,006 are released, and 9,000 of the 10,000 shares pay 9,000.9
        vm.warp(T0 + 660);
        assertEq(vault.liveAssets(), 10_001, "VW19: the assets released");
        assertEq(vault.previewWithdraw(shares), 9_000, "VW19: the preview");
        assertEq(_withdraw(alice, shares), 9_000, "VW19: rounded down, the lock would have paid 9,001");
    }
}
