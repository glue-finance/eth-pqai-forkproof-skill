// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {VaultWorld} from "../VaultWorld.sol";
import {PlainToken, FeeOnTransferToken} from "../kit/HostileTokens.sol";
import {Reference} from "../kit/Reference.sol";
import {Vault} from "../../src/Vault.sol";
import {BadInput, BadState, BadAsset, NoFunds} from "../../src/Errors.sol";

/**
 * @title  VaultDeposit - VD1-VD32: what `deposit` and `depositWithPermit` mint, for whom, and everything they refuse
 * @notice Every figure is worked by hand from the rule (shares = what arrived x all shares / the released assets,
 *         rounded down) or taken from the test's own reference arithmetic. The refusals come in the order the code
 *         checks them. The one refusal that is not here is `Reentrancy`, which needs a hostile token (family VX).
 */
contract VaultDepositTest is VaultWorld {
    // ═══════════════════════════════════════════════════════════════════════════════
    // WHAT A DEPOSIT MINTS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VD1: the first deposit mints one share per unit, 1,000 of them to nobody.
    function test_VD1_theFirstDepositMintsOneSharePerUnitLessTheDeadOnes() public {
        vm.expectEmit(address(vault));
        emit Vault.Deposited(alice, alice, 1_000 * ONE, 1_000 * ONE - 1_000);
        uint256 shares = _deposit(alice, 1_000 * ONE);

        assertEq(shares, 999_999_000, "VD1: shares returned");
        assertEq(vault.sharesOf(alice), 999_999_000, "VD1: shares booked for the depositor");
        assertEq(vault.totalShares(), 1_000_000_000, "VD1: all shares, the dead ones included");
        assertEq(vault.totalAssets(), 1_000 * ONE, "VD1: assets booked");
        assertEq(token.balanceOf(address(vault)), 1_000 * ONE, "VD1: assets held");
        assertEq(token.balanceOf(alice), WEALTH - 1_000 * ONE, "VD1: assets paid");
    }

    /// @notice VD2: a later deposit mints shares at the price the vault stands at after its yield.
    function test_VD2_aLaterDepositMintsAtTheCurrentPrice() public {
        _deposit(alice, 1_000 * ONE);
        // 100 of yield, 10 of it the fee: once released, 1,090 assets behind 1,000,000,000 shares
        _harvestReleased(100 * ONE);
        uint256 shares = _deposit(bob, 545 * ONE);

        assertEq(shares, 500_000_000, "VD2: 545 of 1,090 buys half as many shares as there are");
        assertEq(vault.totalShares(), 1_500_000_000, "VD2: all shares");
        assertEq(vault.totalAssets(), 1_635 * ONE, "VD2: assets booked");
    }

    /// @notice VD3: the shares a deposit mints are rounded down.
    function test_VD3_sharesRoundDownForTheDepositor() public {
        _deposit(alice, 1_000 * ONE);
        _harvestReleased(100 * ONE);
        // 100,000,000 x 1,000,000,000 / 1,090,000,000 = 91,743,119.26...
        assertEq(_deposit(bob, 100 * ONE), 91_743_119, "VD3: the fraction of a share is not minted");
    }

    /// @notice VD4: the shares go to the receiver the caller names, and to the caller when it names nobody.
    function test_VD4_theReceiverNamedIsTheOneWhoGetsTheShares() public {
        vm.startPrank(alice);
        uint256 toBob = vault.deposit(10 * ONE, bob);
        uint256 toSelf = vault.deposit(10 * ONE, address(0));
        vm.stopPrank();

        assertEq(vault.sharesOf(bob), toBob, "VD4: the receiver named holds them");
        assertEq(vault.sharesOf(alice), toSelf, "VD4: nobody named means the caller");
        assertEq(token.balanceOf(alice), WEALTH - 20 * ONE, "VD4: the caller paid both");
        assertEq(token.balanceOf(bob), WEALTH, "VD4: the receiver paid nothing");
    }

    /// @notice VD5: somebody else's deposit never lowers what a holder's shares pay.
    function test_VD5_aDepositNeverTakesFromTheOtherHolders() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        _harvestReleased(100 * ONE);
        // Control: what Alice is paid with nobody else in the vault
        uint256 id = _snap();
        uint256 alone = _withdraw(alice, shares);
        _back(id);
        // An amount whose shares do not come out whole
        _deposit(bob, 100 * ONE + 1);
        uint256 beside = _withdraw(alice, shares);

        assertGe(beside, alone, "VD5: never less than without the other deposit");
        assertLe(beside, alone + 1, "VD5: and at most the other depositor's rounding more");
    }

    /// @notice VD6: tokens sent straight to the vault do not change what a deposit mints.
    function test_VD6_aDonationDoesNotMoveTheSharePrice() public {
        _deposit(alice, 1_000 * ONE);
        // Control: the same deposit without the donation
        uint256 id = _snap();
        uint256 alone = _deposit(bob, 100 * ONE);
        _back(id);
        vm.prank(attacker);
        token.transfer(address(vault), 500_000 * ONE);
        uint256 donated = _deposit(bob, 100 * ONE);

        assertGt(alone, 0, "VD6: control, the deposit mints");
        assertEq(donated, alone, "VD6: the same shares with 500,000 tokens donated");
        assertEq(vault.totalAssets(), 1_100 * ONE, "VD6: the donation is in no book");
    }

    /// @dev The body VD7, VD8 and VD26 share: `elapsed` seconds after a harvest a deposit mints what `previewDeposit`
    ///      said and what the reference computes from what the test did. The vault opened at one share a unit.
    function _previewed(uint256 first, uint256 gain, uint256 elapsed, uint256 second, string memory id) internal {
        _deposit(alice, first);
        _harvest(gain);
        vm.warp(T0 + elapsed);
        // The locked yield rounds down for a deposit, so that a share is never sold under its worth
        uint256 released = first + _kept(gain) - _lockedAt(_kept(gain), elapsed, false);
        uint256 expected = Reference.mulDivDown(second, first, released);
        assertEq(vault.previewDeposit(second), expected, _idMsg(id, "the preview is the rule"));
        assertEq(_deposit(bob, second), expected, _idMsg(id, "the deposit is the preview"));
    }

    /// @notice VD7: a deposit of any amount, at any second of a release, mints exactly what `previewDeposit` said.
    function testFuzz_VD7_aDepositMintsWhatThePreviewSaid(uint256 first, uint256 gain, uint256 elapsed, uint256 second)
        public
    {
        first = _realistic(first, DEC, WEALTH);
        gain = _bound(gain, 0, first);
        second = _realistic(second, DEC, WEALTH);
        _previewed(first, gain, _bound(elapsed, 0, RELEASE + 1), second, "VD7");
    }

    /// @notice VD8: the preview and the deposit agree at a point worked by hand (the control of VD7).
    function test_VD8_thePreviewAndTheDepositAtAPointWorkedByHand() public {
        _previewed(1_000 * ONE, 100 * ONE, RELEASE, 545 * ONE, "VD8");
        assertEq(vault.sharesOf(bob), 500_000_000, "VD8: the figure worked by hand");
    }

    /// @notice VD31: in an empty vault the preview is what the first deposit mints, and zero where it is refused.
    function test_VD31_thePreviewOfTheFirstDeposit() public {
        assertEq(vault.previewDeposit(DEAD_SHARES), 0, "VD31: the largest first deposit that is refused");
        assertEq(vault.previewDeposit(DEAD_SHARES + 1), 1, "VD31: one unit more leaves one share");
        assertEq(vault.previewDeposit(ONE), ONE - DEAD_SHARES, "VD31: all but the dead shares");
        assertEq(_deposit(alice, ONE), ONE - DEAD_SHARES, "VD31: control, what the deposit mints");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // WHAT A DEPOSIT REFUSES, IN THE ORDER OF THE CODE
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev One refused deposit of Alice's: the typed error, raised by a check of the vault's own, and nothing moved.
    function _refused(uint256 assets, address receiver, bytes4 selector, string memory id) internal {
        _refusedBy(address(vault), assets, receiver, selector, id);
    }

    /// @dev The same when another contract refuses first and the vault raises its error for it.
    function _refusedBy(address who, uint256 assets, address receiver, bytes4 selector, string memory id) internal {
        bytes32 before = _books();
        _expectTyped(selector, who);
        vm.prank(alice);
        vault.deposit(assets, receiver);
        assertEq(_books(), before, _idMsg(id, "nothing moved"));
    }

    /// @notice VD9: while the owner has closed deposits a deposit is refused `BadState`.
    function test_VD9_aClosedVaultRefusesDeposits() public {
        _settings(0, true, source);
        _refused(ONE, alice, BadState.selector, "VD9");
        // Control: the same call lands once deposits are open
        _settings(0, false, source);
        assertGt(_deposit(alice, ONE), 0, "VD9: control, the same call lands");
    }

    /// @notice VD10: a deposit of nothing is refused `BadInput`.
    function test_VD10_aDepositOfNothingIsRefused() public {
        _refused(0, alice, BadInput.selector, "VD10");
    }

    /// @notice VD11: the vault itself is refused as the receiver, `BadInput`.
    function test_VD11_theVaultIsNoReceiverOfItsOwnShares() public {
        _refused(ONE, address(vault), BadInput.selector, "VD11");
    }

    /// @notice VD12: a payment the token refuses is refused `BadAsset`.
    function test_VD12_aPaymentTheTokenRefusesIsRefused() public {
        vm.prank(alice);
        token.approve(address(vault), ONE - 1);
        _refusedBy(address(token), ONE, alice, BadAsset.selector, "VD12");
        // Control: one unit less is within the allowance and lands
        vm.prank(alice);
        assertGt(vault.deposit(ONE - 1, alice), 0, "VD12: control, the allowance covers one unit less");
    }

    /// @notice VD13: a payment of which nothing arrives is refused `NoFunds`.
    function test_VD13_aPaymentThatNeverArrivesIsRefused() public {
        FeeOnTransferToken taxed = new FeeOnTransferToken("Taxed", DEC, 10_000);
        (Vault v,) = _vaultOf(taxed);
        _fund(taxed, v);
        bytes32 before = _booksOf(v, taxed);
        _expectTyped(NoFunds.selector, address(v));
        vm.prank(alice);
        v.deposit(ONE, alice);
        assertEq(_booksOf(v, taxed), before, "VD13: nothing moved");
        // Control: with a tax that leaves something, the same call lands
        taxed.setFee(5_000);
        vm.prank(alice);
        assertGt(v.deposit(ONE, alice), 0, "VD13: control, half arrives and the call lands");
    }

    /// @notice VD14: with a cap set, a price of zero or below is refused `BadState`.
    function test_VD14_aPriceThatIsNotPositiveIsRefused() public {
        _settings(1_000_000e8, false, source);
        feed.set(0, T0);
        _refused(ONE, alice, BadState.selector, "VD14");
        feed.set(-1, T0);
        _refused(ONE, alice, BadState.selector, "VD14");
        // Control: the smallest positive price is taken
        feed.set(1, T0);
        assertGt(_deposit(alice, ONE), 0, "VD14: control, a price of one unit lands");
    }

    /// @notice VD15: with a cap set, a price is taken up to one hour old and refused `BadState` a second later.
    function test_VD15_aPriceOlderThanAnHourIsRefused() public {
        _settings(1_000_000e8, false, source);
        feed.set(PRICE, T0);
        vm.warp(T0 + 1 hours + 1);
        _refused(ONE, alice, BadState.selector, "VD15");
        vm.warp(T0 + 1 hours);
        assertGt(_deposit(alice, ONE), 0, "VD15: control, exactly an hour old lands");
    }

    /// @notice VD16: the cap is reached to the unit, and one unit above it is refused `BadState`.
    function test_VD16_theCapHoldsToTheUnit() public {
        // $2,000.00 at $2.00 a token: 1,000 tokens
        _settings(2_000e8, false, source);
        _refused(1_000 * ONE + 1, alice, BadState.selector, "VD16");
        _deposit(alice, 1_000 * ONE);
        assertEq(vault.usdOf(vault.totalAssets()), 2_000e8, "VD16: exactly the cap is accepted");
        _refused(1, alice, BadState.selector, "VD16");
    }

    /// @notice VD32: the value compared with the cap is rounded down to one unit of the feed's price.
    function test_VD32_theUsdValueRoundsDown() public {
        // At $1.23456789 one unit of a token with 6 decimals is worth 123.456789 of the feed's units
        feed.set(123_456_789, T0);
        assertEq(vault.usdOf(1), 123, "VD32: the fraction is dropped");
        assertEq(vault.usdOf(ONE), 123_456_789, "VD32: control, a whole token has no fraction");
        // So a cap of 123 units still takes the unit worth a fraction more, and not a second one
        _settings(123_456_789 + 123, false, source);
        _deposit(alice, ONE + 1);
        _refused(1, alice, BadState.selector, "VD32");
    }

    /// @notice VD17: with no cap the feed is not read: a deposit lands while the feed is down.
    function test_VD17_withNoCapTheFeedCannotStopADeposit() public {
        feed.setDown(true);
        assertEq(_deposit(alice, ONE), ONE - 1_000, "VD17: the deposit lands");
    }

    /// @notice VD18: a first deposit that leaves its depositor no share is refused `BadInput`.
    function test_VD18_aFirstDepositMustLeaveAShare() public {
        _refused(1_000, alice, BadInput.selector, "VD18");
        assertEq(_deposit(alice, 1_001), 1, "VD18: control, one unit more leaves one share");
    }

    /// @notice VD19: a later deposit worth less than one share is refused `BadInput`, never taken for nothing.
    function test_VD19_aDepositWorthLessThanAShareIsRefused() public {
        _deposit(alice, 1_000 * ONE);
        // 100 of yield, released: a share is worth 1.09 units, so one unit buys none
        _harvestReleased(100 * ONE);
        assertEq(vault.previewDeposit(1), 0, "VD19: the preview says zero");
        _refused(1, alice, BadInput.selector, "VD19");
        assertEq(_deposit(alice, 2), 1, "VD19: control, two units buy one share");
    }

    /// @notice VD20: when several refusals apply, the state of the vault speaks first and the arguments second.
    function test_VD20_theRefusalsSpeakInTheirOrder() public {
        // Everything is wrong at once: closed, an amount of zero, no allowance, a dead feed
        _settings(1, true, source);
        feed.set(0, T0);
        vm.prank(alice);
        token.approve(address(vault), 0);
        _refused(0, address(vault), BadState.selector, "VD20: closed speaks first");
        _settings(1, false, source);
        _refused(0, address(vault), BadInput.selector, "VD20: then the arguments");
        _refusedBy(address(token), ONE, alice, BadAsset.selector, "VD20: then the token");
        vm.prank(alice);
        token.approve(address(vault), type(uint256).max);
        _refused(ONE, alice, BadState.selector, "VD20: then the price");
        feed.set(PRICE, T0);
        _refused(ONE, alice, BadState.selector, "VD20: then the cap");
        _settings(0, false, source);
        _refused(1_000, alice, BadInput.selector, "VD20: then the shares");
        assertGt(_deposit(alice, ONE), 0, "VD20: with nothing wrong left the call lands");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // A DEPOSIT WITH A SIGNED APPROVAL
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev Alice's signature for `assets`, with her next nonce.
    function _sign(uint256 assets, uint256 deadline) internal view returns (uint8 v, bytes32 r, bytes32 s) {
        return vm.sign(keyOf[alice], token.permitDigest(alice, address(vault), assets, deadline));
    }

    /// @dev Alice's deposit with that signature, for herself.
    function _depositSigned(uint256 assets, uint256 deadline, uint8 v, bytes32 r, bytes32 s)
        internal
        returns (uint256 shares)
    {
        vm.prank(alice);
        shares = vault.depositWithPermit(assets, address(0), deadline, v, r, s);
    }

    /// @notice VD21: a signed approval and the deposit land in one transaction, and the allowance is used up.
    function test_VD21_aSignedDepositNeedsNoEarlierApproval() public {
        vm.prank(alice);
        token.approve(address(vault), 0);
        (uint8 v, bytes32 r, bytes32 s) = _sign(1_000 * ONE, T0);
        assertEq(_depositSigned(1_000 * ONE, T0, v, r, s), 999_999_000, "VD21: the shares of a plain deposit");
        assertEq(token.allowance(alice, address(vault)), 0, "VD21: no allowance is left behind");
    }

    /// @notice VD22: a stranger who uses the signature first does not stop the deposit or change what it mints.
    function test_VD22_aSignatureUsedFirstBySomebodyElseStopsNothing() public {
        vm.prank(alice);
        token.approve(address(vault), 0);
        (uint8 v, bytes32 r, bytes32 s) = _sign(1_000 * ONE, T0);
        // Control: the same deposit with nobody in front of it
        uint256 id = _snap();
        uint256 alone = _depositSigned(1_000 * ONE, T0, v, r, s);
        _back(id);
        vm.prank(attacker);
        token.permit(alice, address(vault), 1_000 * ONE, T0, v, r, s);
        uint256 raced = _depositSigned(1_000 * ONE, T0, v, r, s);

        assertEq(alone, 999_999_000, "VD22: control, the deposit lands");
        assertEq(raced, alone, "VD22: the same shares after the signature was used");
    }

    /// @notice VD23: an expired signature with no allowance behind it is refused `BadAsset` and moves nothing.
    function test_VD23_anExpiredSignatureMovesNothing() public {
        vm.prank(alice);
        token.approve(address(vault), 0);
        (uint8 v, bytes32 r, bytes32 s) = _sign(ONE, T0 - 1);
        bytes32 before = _books();
        _expectTyped(BadAsset.selector, address(token));
        _depositSigned(ONE, T0 - 1, v, r, s);
        assertEq(_books(), before, "VD23: nothing moved");
        // Control: the same amount signed with a deadline that has not passed lands
        (v, r, s) = _sign(ONE, T0);
        assertGt(_depositSigned(ONE, T0, v, r, s), 0, "VD23: control, a live signature lands");
    }

    /// @notice VD24: nobody can deposit with a signature another holder gave: the vault asks for its caller's own.
    function test_VD24_anotherHoldersSignatureMovesNobodysTokens() public {
        vm.prank(attacker);
        token.approve(address(vault), 0);
        vm.prank(alice);
        token.approve(address(vault), 0);
        (uint8 v, bytes32 r, bytes32 s) = _sign(1_000 * ONE, T0);
        bytes32 before = _books();
        _expectTyped(BadAsset.selector, address(token));
        vm.prank(attacker);
        vault.depositWithPermit(1_000 * ONE, attacker, T0, v, r, s);
        assertEq(_books(), before, "VD24: nobody's tokens moved");
        assertEq(token.allowance(alice, address(vault)), 0, "VD24: the signature was not used");
        // Control: Alice's own call with that signature lands
        assertGt(_depositSigned(1_000 * ONE, T0, v, r, s), 0, "VD24: control, its signer can use it");
    }

    /// @notice VD25: a token without signed approvals still takes a signed deposit when the allowance is there.
    function test_VD25_aTokenWithNoPermitFallsBackToTheAllowance() public {
        PlainToken plain = new PlainToken("Plain", DEC);
        (Vault v,) = _vaultOf(plain);
        _fund(plain, v);
        vm.prank(alice);
        uint256 shares = v.depositWithPermit(ONE, address(0), T0, 27, bytes32(uint256(1)), bytes32(uint256(1)));
        assertEq(shares, ONE - 1_000, "VD25: the shares of a plain deposit");
    }

    /// @notice VD28: a signed deposit announces who paid, who holds the shares, what arrived and what was minted.
    function test_VD28_aSignedDepositAnnouncesWhatWasBooked() public {
        _deposit(bob, 1_000 * ONE);
        // 1,090 assets behind 1,000,000,000 shares: 545 of them buy half as many shares as there are
        _harvestReleased(100 * ONE);
        vm.prank(alice);
        token.approve(address(vault), 0);
        uint256 deadline = vm.getBlockTimestamp();
        (uint8 v, bytes32 r, bytes32 s) = _sign(545 * ONE, deadline);
        vm.expectEmit(address(vault));
        emit Vault.Deposited(alice, carol, 545 * ONE, 500_000_000);
        vm.prank(alice);
        vault.depositWithPermit(545 * ONE, carol, deadline, v, r, s);

        assertEq(vault.sharesOf(carol), 500_000_000, "VD28: the shares announced are the shares booked");
        assertEq(vault.totalAssets(), 1_635 * ONE, "VD28: the assets announced are the assets booked");
        assertEq(vault.sharesOf(alice), 0, "VD28: control, the one who paid is not the one who holds");
    }

    /// @dev The body VD29 and VD30 share: a signed deposit of Alice's, with no allowance before it, mints what the
    ///      rule says, moves exactly the amount she signed for and leaves no allowance.
    function _signedByTheRule(uint256 first, uint256 gain, uint256 elapsed, uint256 second, string memory id) internal {
        _deposit(bob, first);
        _harvest(gain);
        vm.warp(T0 + elapsed);
        vm.prank(alice);
        token.approve(address(vault), 0);
        (uint8 v, bytes32 r, bytes32 s) = _sign(second, T0 + elapsed);
        uint256 booked = first + _kept(gain);
        uint256 expected = Reference.mulDivDown(second, first, booked - _lockedAt(_kept(gain), elapsed, false));

        assertEq(_depositSigned(second, T0 + elapsed, v, r, s), expected, _idMsg(id, "the shares are the rule's"));
        assertEq(vault.sharesOf(alice), expected, _idMsg(id, "and they are booked for the signer"));
        assertEq(vault.totalAssets(), booked + second, _idMsg(id, "the amount signed for is booked"));
        assertEq(token.balanceOf(alice), WEALTH - second, _idMsg(id, "and nothing more left the wallet"));
        assertEq(token.allowance(alice, address(vault)), 0, _idMsg(id, "no allowance is left behind"));
    }

    /// @notice VD29: a signed deposit of any amount, at any second of a release, mints the rule's shares.
    function testFuzz_VD29_aSignedDepositMintsByTheRule(uint256 first, uint256 gain, uint256 elapsed, uint256 second)
        public
    {
        first = _realistic(first, DEC, WEALTH);
        gain = _bound(gain, 0, first);
        second = _realistic(second, DEC, WEALTH);
        _signedByTheRule(first, gain, _bound(elapsed, 0, RELEASE + 1), second, "VD29");
    }

    /// @notice VD30: a signed deposit during a release, at a point worked by hand (the control of VD29).
    function test_VD30_aSignedDepositAtAPointWorkedByHand() public {
        // Half of the 90 is released: 1,000,000,000 shares stand for 1,045 tokens, and 522.5 tokens buy half as many
        _signedByTheRule(1_000 * ONE, 100 * ONE, RELEASE / 2, 522_500_000, "VD30");
        assertEq(vault.sharesOf(alice), 500_000_000, "VD30: the figure worked by hand");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // WHILE A YIELD IS BEING RELEASED
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VD26: a deposit counts the yield still locked rounded down, worked by hand (a control of VD7).
    function test_VD26_aDepositPaysForTheUnitTheLockRoundsAway() public {
        // 7 of yield, 1 of it the fee. After one second 6 x 3,599 / 3,600 = 5.998... are locked: 5, so 10,001 of the
        // 10,006 are released, and 1,000,000,000 x 10,000 / 10,001 = 999,900,009.9... shares
        _previewed(10_000, 7, 1, 1_000 * ONE, "VD26");
        assertEq(vault.sharesOf(bob), 999_900_009, "VD26: rounded up, the lock would have sold 1,000,000,000");
    }

    /// @notice VD27: the cap counts a yield from its harvest on, the part still locked included.
    function test_VD27_theCapCountsTheYieldStillLocked() public {
        _deposit(alice, 1_000 * ONE);
        _harvest(100 * ONE);
        // $2,182.00 at $2.00 a token: 1,091 tokens, and 1,090 are booked although none of the 90 is released
        _settings(2_182e8, false, source);
        _refused(ONE + 1, alice, BadState.selector, "VD27");
        assertEq(_deposit(alice, ONE), ONE, "VD27: control, the last token under the cap lands");
    }
}
