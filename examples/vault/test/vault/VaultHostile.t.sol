// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {VaultWorld} from "../VaultWorld.sol";
import {MockYieldSource} from "../mocks/MockYieldSource.sol";
import {
    PlainToken,
    FeeOnTransferToken,
    NoReturnToken,
    FalseReturnToken,
    OddAnswerToken,
    RevertingToken,
    RebasingToken,
    BlocklistToken,
    PausableToken,
    HookToken,
    TokenPaused,
    TokenRefuses
} from "../kit/HostileTokens.sol";
import {Forwarder, RefusingReceiver, ReentrantActor, ReturnBomb, ReceiverRefuses} from "../kit/HostileActors.sol";
import {Vault} from "../../src/Vault.sol";
import {IYieldSource} from "../../src/Interfaces.sol";
import {BadAsset, BadState, NoFunds, Reentrancy} from "../../src/Errors.sol";

/**
 * @title  VaultHostile - VX1-VX32: the vault with tokens, payees and sources that misbehave as real ones do
 * @notice Each token of the kit has a vault of its own here and is aimed at the entry points that move value. What
 *         must hold is always one of three things: the vault books what arrived; a refusal reverts whole and stops
 *         only the vault of that token; the code of a payee or of a source changes nothing for anybody else. The
 *         control of each test is the same call with a token, a payee or a source that behaves.
 */
contract VaultHostileTest is VaultWorld {
    // ═══════════════════════════════════════════════════════════════════════════════
    // SHARED BODIES
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev A vault of `t` in which Alice and Bob hold 1,000 tokens' worth of shares each, 100 of yield was
    ///      harvested, and the keeper and the treasury have a credit.
    function _lived(PlainToken t) internal returns (Vault v, MockYieldSource s) {
        (v, s) = _vaultOf(t);
        _fund(t, v);
        vm.prank(alice);
        v.deposit(1_000 * ONE, address(0));
        vm.prank(bob);
        v.deposit(1_000 * ONE, address(0));
        s.setReady(100 * ONE);
        vm.prank(keeper);
        v.harvest();
        vm.warp(vm.getBlockTimestamp() + 1 hours);
    }

    /// @dev The five entry points that move value, each as a caller for whom it lands in a `_lived` vault.
    function _valueCalls() internal view returns (address[5] memory who, bytes[5] memory data) {
        (who[0], data[0]) = (alice, abi.encodeCall(Vault.deposit, (ONE, address(0))));
        (who[1], data[1]) = (alice, abi.encodeCall(Vault.depositWithPermit, (ONE, address(0), T0, 27, 0, 0)));
        (who[2], data[2]) = (alice, abi.encodeCall(Vault.withdraw, (ONE, address(0))));
        (who[3], data[3]) = (keeper, abi.encodeCall(Vault.harvest, ()));
        (who[4], data[4]) = (treasury, abi.encodeCall(Vault.takeCredit, ()));
    }

    /// @dev One of those calls, from the state it is asked in; the state is put back.
    function _tryOne(Vault v, uint256 which) internal returns (bool ok, bytes memory answer) {
        (address[5] memory who, bytes[5] memory data) = _valueCalls();
        uint256 id = _snap();
        vm.prank(who[which]);
        (ok, answer) = address(v).call(data[which]);
        _back(id);
    }

    /// @dev Each of the five calls lands exactly where `lands` says so; where it does not, its error is `selector`.
    function _onlyTheseLand(Vault v, bool[5] memory lands, bytes memory error_, string memory id) internal {
        for (uint256 i; i < 5; ++i) {
            (bool ok, bytes memory answer) = _tryOne(v, i);
            assertEq(ok, lands[i], _idMsg(id, string.concat("whether call ", vm.toString(i), " lands")));
            if (!ok) assertEq(answer, error_, _idMsg(id, string.concat("the error of call ", vm.toString(i))));
        }
    }

    /// @dev One life through every entry point, and what it leaves behind, for a comparison between two tokens.
    function _life(PlainToken t) internal returns (bytes32 end) {
        (Vault v,) = _lived(t);
        vm.prank(alice);
        v.depositWithPermit(500 * ONE, address(0), T0, 27, 0, 0);
        vm.prank(alice);
        v.withdraw(250 * ONE, bob);
        vm.prank(keeper);
        v.takeCredit();
        end = _booksOf(v, t);
        vm.warp(T0);
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // TOKENS THAT KEEP A PART
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VX1: a deposit of a token that keeps a part books what arrived, not what was sent.
    function test_VX1_aTaxedDepositBooksWhatArrived() public {
        FeeOnTransferToken t = new FeeOnTransferToken("Taxed", DEC, 300);
        (Vault v,) = _vaultOf(t);
        _fund(t, v);
        vm.expectEmit(address(v));
        emit Vault.Deposited(alice, alice, 970 * ONE, 970 * ONE - 1_000);
        vm.prank(alice);
        uint256 shares = v.deposit(1_000 * ONE, address(0));
        assertEq(shares, 970 * ONE - 1_000, "VX1: shares for the 970 that arrived");
        assertEq(v.totalAssets(), 970 * ONE, "VX1: the books hold what arrived");
        assertEq(t.balanceOf(address(v)), 970 * ONE, "VX1: and so does the vault");
        // Control: with no tax the same call books the whole amount
        t.setFee(0);
        vm.prank(alice);
        v.deposit(1_000 * ONE, address(0));
        assertEq(v.totalAssets(), 1_970 * ONE, "VX1: control, untaxed the whole amount arrives");
    }

    /// @notice VX31: a later deposit of a token that keeps a part mints shares for what arrived, and the holders lose nothing.
    function test_VX31_aLaterTaxedDepositIsPricedOnWhatArrived() public {
        FeeOnTransferToken t = new FeeOnTransferToken("Taxed", DEC, 0);
        (Vault v,) = _lived(t);
        uint256 bobs = v.previewWithdraw(v.sharesOf(bob));
        t.setFee(1_000);
        uint256 owed = v.previewDeposit(900 * ONE);
        vm.prank(alice);
        assertEq(v.deposit(1_000 * ONE, address(0)), owed, "VX31: the shares of the 900 that arrived");
        assertApproxEqAbs(v.previewWithdraw(v.sharesOf(bob)), bobs, 1, "VX31: the other holder is owed the same");
        // Control: with no tax the same call mints the shares of the whole amount
        t.setFee(0);
        owed = v.previewDeposit(1_000 * ONE);
        vm.prank(alice);
        assertEq(v.deposit(1_000 * ONE, address(0)), owed, "VX31: control, untaxed the whole amount is priced");
    }

    /// @notice VX32: the cap counts what arrived of a token that keeps a part, not what was sent.
    function test_VX32_theCapCountsWhatArrived() public {
        FeeOnTransferToken t = new FeeOnTransferToken("Taxed", DEC, 1_000);
        (Vault v, MockYieldSource s) = _vaultOf(t);
        _fund(t, v);
        // $1,800.00 at $2.00 a token: 900 tokens
        vm.prank(owner);
        v.setSettings(FEE, treasury, 1_800e8, false, s);
        vm.prank(alice);
        v.deposit(1_000 * ONE, address(0));
        assertEq(v.usdOf(v.totalAssets()), 1_800e8, "VX32: 1,000 sent, 900 arrived, and the cap is reached exactly");
        // Control: with no tax one more unit arrives whole and is above the cap
        t.setFee(0);
        vm.prank(alice);
        vm.expectRevert(BadState.selector);
        v.deposit(1, address(0));
    }

    /// @notice VX2: the tax on a withdrawal falls on the one who withdraws, never on the holders who stay.
    function test_VX2_aTaxedWithdrawalIsPaidByItsReceiver() public {
        FeeOnTransferToken t = new FeeOnTransferToken("Taxed", DEC, 0);
        (Vault v,) = _lived(t);
        uint256 bobs = v.sharesOf(bob);
        // Control: what Bob is owed after the same withdrawal with no tax
        uint256 id = _snap();
        vm.prank(alice);
        uint256 paid = v.withdraw(100 * ONE, carol);
        uint256 untaxed = v.previewWithdraw(bobs);
        assertEq(t.balanceOf(carol), WEALTH + paid, "VX2: control, untaxed the receiver gets it whole");
        _back(id);
        t.setFee(1_000);
        vm.prank(alice);
        v.withdraw(100 * ONE, carol);
        assertEq(t.balanceOf(carol), WEALTH + paid - paid / 10, "VX2: the receiver gets it less the tax");
        assertEq(v.previewWithdraw(bobs), untaxed, "VX2: the holder who stays is owed the same");
    }

    /// @notice VX3: a harvest of a token that keeps a part shares what arrived.
    function test_VX3_aTaxedHarvestSharesWhatArrived() public {
        FeeOnTransferToken t = new FeeOnTransferToken("Taxed", DEC, 0);
        (Vault v, MockYieldSource s) = _lived(t);
        uint256 before = v.totalAssets();
        t.setFee(1_000);
        s.setReady(100 * ONE);
        vm.prank(keeper);
        assertEq(v.harvest(), 90 * ONE, "VX3: the yield is what arrived");
        assertEq(v.totalAssets() - before, 81 * ONE, "VX3: the holders get nine tenths of it");
        assertEq(
            t.balanceOf(address(v)),
            v.totalAssets() + v.creditOf(keeper) + v.creditOf(treasury),
            "VX3: every unit booked is in the vault"
        );
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // TOKENS THAT ANSWER ODDLY
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VX4: a token that answers nothing works at every entry point exactly as one that answers true.
    function test_VX4_aTokenThatAnswersNothingIsServedTheSame() public {
        bytes32 plain = _life(new PlainToken("Plain", DEC));
        assertEq(_life(new NoReturnToken("Silent", DEC)), plain, "VX4: the same life, to the unit");
    }

    /// @notice VX5: a token that answers false is refused `BadAsset` by every entry point that moves it.
    function test_VX5_anAnswerOfFalseIsARefusal() public {
        FalseReturnToken t = new FalseReturnToken("False", DEC);
        t.setRefusing(false);
        (Vault v,) = _lived(t);
        _onlyTheseLand(v, [true, true, true, true, true], "", "VX5: control, answering true");
        t.setRefusing(true);
        // The harvest moves the token inside the source, which sends nothing here: it lands with no yield
        _onlyTheseLand(v, [false, false, false, true, false], abi.encodePacked(BadAsset.selector), "VX5");
    }

    /// @notice VX6: a refused transfer stops only the calls that need it, `BadAsset`: deposits in, payments out.
    function test_VX6_aRefusalStopsOnlyTheCallsThatNeedIt() public {
        RevertingToken t = new RevertingToken("Broken", DEC);
        (Vault v,) = _lived(t);
        bytes memory refusal = abi.encodePacked(BadAsset.selector);
        // With an error of the token's own, and with no data at all: neither is a token that answers nothing
        RevertingToken.Answer[2] memory ways = [RevertingToken.Answer.REVERT, RevertingToken.Answer.SILENT];
        for (uint256 i; i < ways.length; ++i) {
            t.set(t.transferFrom.selector, ways[i]);
            _onlyTheseLand(v, [false, false, true, true, true], refusal, "VX6: transferFrom");
            t.set(t.transferFrom.selector, RevertingToken.Answer.NORMAL);
            t.set(t.transfer.selector, ways[i]);
            _onlyTheseLand(v, [true, true, false, true, false], refusal, "VX6: transfer");
            t.set(t.transfer.selector, RevertingToken.Answer.NORMAL);
        }
        _onlyTheseLand(v, [true, true, true, true, true], "", "VX6: control, nothing refused");
    }

    /// @notice VX7: a token whose balance cannot be read stops the calls that measure, and never a payment.
    function test_VX7_aFailedBalanceReadNeverStopsAPayment() public {
        RevertingToken t = new RevertingToken("Broken", DEC);
        (Vault v,) = _lived(t);
        t.set(t.balanceOf.selector, RevertingToken.Answer.REVERT);
        bytes memory refusal = abi.encodeWithSelector(TokenRefuses.selector, t.balanceOf.selector);
        _onlyTheseLand(v, [false, false, true, false, true], refusal, "VX7");
    }

    /// @notice VX8: no entry point depends on the token's `totalSupply`.
    function test_VX8_aFailedSupplyReadStopsNothing() public {
        RevertingToken t = new RevertingToken("Broken", DEC);
        (Vault v,) = _lived(t);
        t.set(t.totalSupply.selector, RevertingToken.Answer.REVERT);
        _onlyTheseLand(v, [true, true, true, true, true], "", "VX8");
    }

    /// @notice VX9: a short answer to a transfer is refused `BadAsset`, a short balance reverts with no data.
    function test_VX9_aShortAnswerIsNeverTakenAsDone() public {
        RevertingToken t = new RevertingToken("Broken", DEC);
        (Vault v,) = _lived(t);
        bytes32 before = _booksOf(v, t);
        bytes memory refusal = abi.encodePacked(BadAsset.selector);
        t.set(t.transferFrom.selector, RevertingToken.Answer.SHORT);
        _onlyTheseLand(v, [false, false, true, true, true], refusal, "VX9: transferFrom");
        t.set(t.transferFrom.selector, RevertingToken.Answer.NORMAL);
        t.set(t.transfer.selector, RevertingToken.Answer.SHORT);
        _onlyTheseLand(v, [true, true, false, true, false], refusal, "VX9: transfer");
        // The token does not revert: the refusal is the vault's own
        _expectTyped(BadAsset.selector, address(v));
        vm.prank(alice);
        v.withdraw(ONE, address(0));
        t.set(t.transfer.selector, RevertingToken.Answer.NORMAL);
        // A balance is decoded by the compiler, which reverts with no data
        t.set(t.balanceOf.selector, RevertingToken.Answer.SHORT);
        _onlyTheseLand(v, [false, false, true, false, true], "", "VX9: balanceOf");
        _expectEmptyRevert();
        vm.prank(alice);
        v.deposit(ONE, address(0));
        t.set(t.balanceOf.selector, RevertingToken.Answer.NORMAL);
        assertEq(_booksOf(v, t), before, "VX9: nothing moved");
    }

    /// @notice VX29: an answer that is not 1 in a full word is refused `BadAsset`, although the tokens moved.
    function test_VX29_anyOtherAnswerIsARefusal() public {
        OddAnswerToken t = new OddAnswerToken("Odd", DEC);
        (Vault v,) = _lived(t);
        vm.prank(alice);
        uint256 shares = v.deposit(10_000 * ONE, address(0));
        bytes32 before = _booksOf(v, t);
        _onlyTheseLand(v, [true, true, true, true, true], "", "VX29: control, a full word of 1");

        bytes[7] memory answers = [
            bytes(hex"01"),
            new bytes(31),
            bytes.concat(new bytes(30), hex"01"),
            abi.encode(uint256(2)),
            abi.encode(type(uint256).max),
            abi.encodePacked(uint256(1) << 255),
            abi.encode(uint256(0), uint256(1))
        ];
        for (uint256 i; i < answers.length; ++i) {
            t.setAnswer(answers[i]);
            string memory at = _idMsg("VX29", vm.toString(answers[i]));
            // The harvest moves the token inside the source, which sends nothing here
            _onlyTheseLand(v, [false, false, false, true, false], abi.encodePacked(BadAsset.selector), at);
            _expectTyped(BadAsset.selector, address(v));
            vm.prank(alice);
            // More than 2^32 units: read without its length, a short answer would end in a byte of this amount
            v.withdraw(shares / 2, address(0));
        }
        assertEq(_booksOf(v, t), before, "VX29: every move was undone with its call");
    }

    /// @notice VX30: an answer longer than a word whose first word is 1 is `true`: the token is served the same.
    function test_VX30_aLongerAnswerThatStartsWithTrueIsAccepted() public {
        bytes32 plain = _life(new PlainToken("Plain", DEC));
        OddAnswerToken t = new OddAnswerToken("Odd", DEC);
        t.setAnswer(abi.encodePacked(uint256(1), hex"ff"));
        assertEq(_life(t), plain, "VX30: 33 bytes, the same life to the unit");
        t = new OddAnswerToken("Odd", DEC);
        t.setAnswer(abi.encode(uint256(1), uint256(2)));
        assertEq(_life(t), plain, "VX30: 64 bytes, the same life to the unit");
    }

    /// @notice VX10: a token whose code is gone is refused `BadAsset` at a payment, never taken as paid.
    function test_VX10_aTokenWithNoCodeIsNeverTakenAsPaid() public {
        PlainToken t = new PlainToken("Gone", DEC);
        (Vault v,) = _lived(t);
        uint256 shares = v.sharesOf(alice);
        vm.etch(address(t), "");
        _expectTyped(BadAsset.selector, address(v));
        vm.prank(alice);
        v.withdraw(shares, address(0));
        assertEq(v.sharesOf(alice), shares, "VX10: the shares are in place");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // TOKENS WHOSE BALANCES MOVE BY THEMSELVES
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VX11: a balance that grows by itself changes nobody's shares, price or payment.
    function test_VX11_aRebaseUpIsInNoBook() public {
        RebasingToken t = new RebasingToken("Rebasing", DEC);
        (Vault v,) = _lived(t);
        uint256 shares = v.sharesOf(alice);
        uint256 owed = v.previewWithdraw(shares);
        t.rebase(1.1e18);
        assertEq(v.previewWithdraw(shares), owed, "VX11: a share pays what it paid");
        uint256 wallet = t.balanceOf(alice);
        vm.prank(alice);
        assertEq(v.withdraw(shares, address(0)), owed, "VX11: and that is what is booked out");
        // The token moves whole shares of its own and rounds down: one unit in the transfer, one in the reading
        uint256 received = t.balanceOf(alice) - wallet;
        assertLe(received, owed, "VX11: the wallet never receives more");
        assertGe(received + 2, owed, "VX11: and at most the token's own rounding less");
        // A deposit after it books what the token's rounding let through
        uint256 held = t.balanceOf(address(v));
        uint256 booked = v.totalAssets();
        vm.prank(bob);
        v.deposit(100 * ONE + 7, address(0));
        assertEq(v.totalAssets() - booked, t.balanceOf(address(v)) - held, "VX11: a deposit books what arrived");
    }

    /// @notice VX12: after a balance shrank by itself, a payment the vault cannot cover is refused and burns nothing.
    /// @dev    The vault does not share such a loss: who leaves first is paid whole and the last ones wait. An app
    ///         meant for a token that can shrink books shares of the token's own instead of amounts.
    function test_VX12_aRebaseDownNeverBurnsSharesForNothing() public {
        RebasingToken t = new RebasingToken("Rebasing", DEC);
        (Vault v,) = _lived(t);
        uint256 shares = v.sharesOf(alice);
        t.rebase(0.4e18);
        bytes32 before = _booksOf(v, t);
        _expectTyped(BadAsset.selector, address(t));
        vm.prank(alice);
        v.withdraw(shares, address(0));
        assertEq(_booksOf(v, t), before, "VX12: nothing moved");
        t.rebase(1e18);
        vm.prank(alice);
        assertGt(v.withdraw(shares, address(0)), 1_000 * ONE, "VX12: control, the same call lands once it is covered");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // TOKENS THAT REFUSE AN ACCOUNT, OR EVERYBODY
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VX13: a holder the token refuses keeps its shares and can be paid at another address.
    function test_VX13_aBlockedHolderIsPaidElsewhere() public {
        BlocklistToken t = new BlocklistToken("Listed", DEC);
        (Vault v,) = _lived(t);
        uint256 shares = v.sharesOf(alice);
        t.setBlocked(alice, true);
        _expectTyped(BadAsset.selector, address(t));
        vm.prank(alice);
        v.withdraw(shares, address(0));
        assertEq(v.sharesOf(alice), shares, "VX13: the shares are in place");
        vm.prank(alice);
        uint256 paid = v.withdraw(shares, carol);
        assertEq(t.balanceOf(carol), WEALTH + paid, "VX13: control, the receiver she names is paid");
    }

    /// @notice VX14: a treasury and a presser the token refuses stop no harvest, and their credits wait for them.
    function test_VX14_aBlockedPayeeNeverStopsAHarvest() public {
        BlocklistToken t = new BlocklistToken("Listed", DEC);
        (Vault v, MockYieldSource s) = _lived(t);
        s.setReady(100 * ONE);
        // Control: the holders' yield with nobody blocked
        uint256 id = _snap();
        vm.prank(keeper);
        v.harvest();
        uint256 open = v.totalAssets();
        _back(id);
        t.setBlocked(treasury, true);
        t.setBlocked(keeper, true);
        vm.prank(keeper);
        v.harvest();
        assertEq(v.totalAssets(), open, "VX14: the holders get the same yield");
        assertEq(v.creditOf(treasury), 18 * ONE, "VX14: the treasury's credit is booked");
        _expectTyped(BadAsset.selector, address(t));
        vm.prank(treasury);
        v.takeCredit();
        t.setBlocked(treasury, false);
        vm.prank(treasury);
        assertEq(v.takeCredit(), 18 * ONE, "VX14: and is paid whole once the token allows it");
    }

    /// @notice VX15: a token stopped by its issuer stops its own vault only, which goes on once it is released.
    function test_VX15_aStoppedTokenStopsOnlyItsOwnVault() public {
        PausableToken t = new PausableToken("Stopped", DEC);
        (Vault v, MockYieldSource s) = _lived(t);
        (Vault other,) = _lived(new PlainToken("Plain", DEC));
        bytes32 before = _booksOf(v, t);
        t.setPaused(true);
        // A harvest with no yield ready moves no token, so it lands
        _onlyTheseLand(v, [false, false, false, true, false], abi.encodePacked(BadAsset.selector), "VX15: stopped");
        _onlyTheseLand(other, [true, true, true, true, true], "", "VX15: the other vault");
        // With yield ready the source has to move it, and the harvest reverts with the token's error
        s.setReady(100 * ONE);
        _expectTyped(TokenPaused.selector, address(t));
        vm.prank(keeper);
        v.harvest();
        assertEq(_booksOf(v, t), before, "VX15: nothing moved");
        t.setPaused(false);
        _onlyTheseLand(v, [true, true, true, true, true], "", "VX15: control, released");
    }

    /// @notice VX16: a vault the token's issuer refuses pays nobody and loses nothing, and pays again once released.
    function test_VX16_aBlockedVaultLosesNothing() public {
        BlocklistToken t = new BlocklistToken("Listed", DEC);
        (Vault v,) = _lived(t);
        bytes32 before = _booksOf(v, t);
        t.setBlocked(address(v), true);
        _onlyTheseLand(v, [false, false, false, true, false], abi.encodePacked(BadAsset.selector), "VX16: blocked");
        assertEq(_booksOf(v, t), before, "VX16: nothing moved");
        t.setBlocked(address(v), false);
        _onlyTheseLand(v, [true, true, true, true, true], "", "VX16: control, released");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // CODE THAT RUNS INSIDE A TRANSFER
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev A lived vault of a token with hooks, and a contract that holds 1,000 tokens' worth of its shares, a
    ///      credit of its own and more tokens. It takes the attacker's place in the books the tests compare.
    function _hooked() internal returns (HookToken t, Vault v, ReentrantActor actor) {
        t = new HookToken("Hooked", DEC);
        MockYieldSource s;
        (v, s) = _lived(t);
        actor = new ReentrantActor();
        attacker = address(actor);
        _fundOne(t, v, attacker);
        vm.startPrank(attacker);
        v.deposit(1_000 * ONE, address(0));
        s.setReady(100 * ONE);
        v.harvest();
        vm.stopPrank();
        vm.warp(T0 + 2 hours);
    }

    /// @dev What the lock answers to a call made while another one runs.
    function _lockAnswer() internal pure returns (bytes memory) {
        return abi.encodePacked(Reentrancy.selector);
    }

    /// @notice VX17: a deposit started inside another deposit's payment is refused `Reentrancy`: none counts twice.
    function test_VX17_aDepositInsideADepositIsNotCounted() public {
        (HookToken t, Vault v, ReentrantActor actor) = _hooked();
        t.setHooks(attacker, true, false);
        bytes memory inner = abi.encodeCall(Vault.deposit, (100 * ONE, address(0)));
        uint256 booked = v.totalAssets();
        // Control: the hook runs and does nothing
        uint256 id = _snap();
        vm.prank(attacker);
        uint256 quiet = v.deposit(200 * ONE, address(0));
        assertEq(v.totalAssets() - booked, 200 * ONE, "VX17: control, exactly what arrived is booked");
        _back(id);
        // The refusal is swallowed by the hook: the outer deposit lands as if there had been no inner one
        actor.arm(address(v), inner, 1, false);
        vm.prank(attacker);
        uint256 shares = v.deposit(200 * ONE, address(0));
        assertEq(actor.entered(), 1, "VX17: the hook called back");
        assertEq(actor.lastAnswer(), _lockAnswer(), "VX17: and the lock refused it");
        assertEq(shares, quiet, "VX17: the shares of a quiet deposit");
        assertEq(v.totalAssets() - booked, 200 * ONE, "VX17: exactly what arrived is booked");
        // Control: the inner call by itself lands, so it was the lock that refused it
        vm.prank(attacker);
        (bool ok,) = address(v).call(inner);
        assertTrue(ok, "VX17: control, the same call lands on its own");
    }

    /// @notice VX18: when the hook passes the lock's refusal on, the whole outer deposit reverts and nothing moved.
    function test_VX18_aRefusalInsideTheHookRevertsTheWholeDeposit() public {
        (HookToken t, Vault v, ReentrantActor actor) = _hooked();
        t.setHooks(attacker, true, false);
        actor.arm(address(v), abi.encodeCall(Vault.deposit, (100 * ONE, address(0))), 1, true);
        bytes32 before = _booksOf(v, t);
        // First the lock reverts, then the hook and the token with its data; the vault raises `BadAsset` for the
        // token
        _expectTyped(BadAsset.selector, address(v));
        vm.prank(attacker);
        v.deposit(200 * ONE, address(0));
        assertEq(_booksOf(v, t), before, "VX18: nothing moved");
        // Control: with nothing armed the same deposit lands
        actor.arm(address(v), "", 0, true);
        vm.prank(attacker);
        assertGt(v.deposit(200 * ONE, address(0)), 0, "VX18: control, a quiet hook lands");
    }

    /// @dev One payment to the hostile payee during which it calls `inner` on the vault. The payment is what it is
    ///      with a quiet payee, and the inner call is refused by the lock; passed on, the refusal reverts the payment
    ///      whole.
    function _paidOnce(
        HookToken t,
        Vault v,
        ReentrantActor actor,
        bytes memory outer,
        bytes memory inner,
        string memory id
    ) internal {
        t.setHooks(attacker, false, true);
        // Control: a payee that does nothing when it is paid
        uint256 start = _snap();
        vm.prank(attacker);
        (bool ok,) = address(v).call(outer);
        assertTrue(ok, _idMsg(id, "control, a quiet payee is paid"));
        bytes32 quiet = _booksOf(v, t);
        _back(start);
        // The payee calls back and swallows the refusal
        actor.arm(address(v), inner, 1, false);
        vm.prank(attacker);
        (ok,) = address(v).call(outer);
        assertTrue(ok, _idMsg(id, "the payment lands"));
        assertEq(actor.entered(), 1, _idMsg(id, "the payee called back"));
        assertEq(actor.lastAnswer(), _lockAnswer(), _idMsg(id, "and the lock refused it"));
        assertEq(_booksOf(v, t), quiet, _idMsg(id, "the books of a quiet payment, to the unit"));
        _back(start);
        // The payee calls back and passes the refusal on
        actor.arm(address(v), inner, 1, true);
        bytes32 before = _booksOf(v, t);
        bytes memory answer;
        vm.prank(attacker);
        (ok, answer) = address(v).call(outer);
        assertFalse(ok, _idMsg(id, "passed on, the payment reverts"));
        assertEq(answer, abi.encodePacked(BadAsset.selector), _idMsg(id, "with the vault's error for the token"));
        assertEq(_booksOf(v, t), before, _idMsg(id, "and nothing moved"));
        _back(start);
    }

    /// @dev Every entry point that moves value, as a call the hostile payee could make for itself.
    function _innerCalls() internal pure returns (bytes[5] memory calls) {
        calls[0] = abi.encodeCall(Vault.withdraw, (100 * ONE, address(0)));
        calls[1] = abi.encodeCall(Vault.takeCredit, ());
        calls[2] = abi.encodeCall(Vault.deposit, (100 * ONE, address(0)));
        calls[3] = abi.encodeCall(Vault.harvest, ());
        calls[4] = abi.encodeCall(Vault.depositWithPermit, (100 * ONE, address(0), T0, 27, 0, 0));
    }

    /// @notice VX19: a payee that calls any entry point back while it is withdrawing is refused, and is paid once.
    function test_VX19_aPayeeThatCallsBackDuringAWithdrawalIsPaidOnce() public {
        (HookToken t, Vault v, ReentrantActor actor) = _hooked();
        bytes memory outer = abi.encodeCall(Vault.withdraw, (100 * ONE, address(0)));
        bytes[5] memory inner = _innerCalls();
        for (uint256 i; i < inner.length; ++i) _paidOnce(t, v, actor, outer, inner[i], "VX19");
    }

    /// @notice VX20: a payee that calls any entry point back while it takes its credit is refused, and is paid once.
    function test_VX20_aPayeeThatCallsBackDuringACreditIsPaidOnce() public {
        (HookToken t, Vault v, ReentrantActor actor) = _hooked();
        bytes memory outer = abi.encodeCall(Vault.takeCredit, ());
        bytes[5] memory inner = _innerCalls();
        for (uint256 i; i < inner.length; ++i) _paidOnce(t, v, actor, outer, inner[i], "VX20");
    }

    /// @notice VX21: a deposit a yield source makes inside a harvest is refused `Reentrancy`, and is no yield.
    function test_VX21_aDepositInsideAHarvestIsNotYield() public {
        ReentrantActor hostile = new ReentrantActor();
        attacker = address(hostile);
        _fundOne(token, vault, attacker);
        _deposit(alice, 1_000 * ONE);
        _settings(0, false, IYieldSource(attacker));
        bytes memory inner = abi.encodeCall(Vault.deposit, (100 * ONE, address(0)));
        // Control: the source answers and does nothing
        uint256 id = _snap();
        vm.prank(keeper);
        assertEq(vault.harvest(), 0, "VX21: control, a quiet source brings nothing");
        bytes32 quiet = _books();
        _back(id);
        // The source swallows the refusal
        hostile.arm(address(vault), inner, 1, false);
        vm.prank(keeper);
        assertEq(vault.harvest(), 0, "VX21: the deposit is not counted as yield");
        assertEq(hostile.entered(), 1, "VX21: the source called back");
        assertEq(hostile.lastAnswer(), _lockAnswer(), "VX21: and the lock refused it");
        assertEq(_books(), quiet, "VX21: the books of a quiet harvest");
        _back(id);
        // The source passes the refusal on
        hostile.arm(address(vault), inner, 1, true);
        bytes32 before = _books();
        _expectTyped(Reentrancy.selector, address(vault));
        vm.prank(keeper);
        vault.harvest();
        assertEq(_books(), before, "VX21: passed on, the harvest reverts whole");
        // Control: the inner call by itself lands
        vm.prank(attacker);
        assertGt(vault.deposit(100 * ONE, address(0)), 0, "VX21: control, the same deposit lands on its own");
    }

    /// @notice VX22: a payee that refuses its payment stops its own call only, and can be paid at another address.
    function test_VX22_aPayeeThatRefusesStopsOnlyItself() public {
        HookToken t = new HookToken("Hooked", DEC);
        (Vault v,) = _lived(t);
        attacker = address(new RefusingReceiver());
        _fundOne(t, v, attacker);
        vm.prank(attacker);
        uint256 shares = v.deposit(1_000 * ONE, address(0));
        t.setHooks(attacker, true, true);
        bytes32 before = _booksOf(v, t);
        _expectTyped(BadAsset.selector, attacker);
        vm.prank(attacker);
        v.withdraw(shares, address(0));
        assertEq(_booksOf(v, t), before, "VX22: nothing moved");
        _onlyTheseLand(v, [true, true, true, true, true], "", "VX22: everybody else's calls");
        vm.prank(attacker);
        uint256 paid = v.withdraw(shares, carol);
        assertEq(t.balanceOf(carol), WEALTH + paid, "VX22: control, paid at the address it names");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // SOURCES AND CALLERS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VX23: a source that answers a megabyte of data stops no harvest: the answer is not read.
    function test_VX23_aLargeAnswerOfTheSourceStopsNothing() public {
        _deposit(alice, 1_000 * ONE);
        _settings(0, false, IYieldSource(address(new ReturnBomb(1_000_000, false))));
        vm.prank(keeper);
        assertEq(vault.harvest(), 0, "VX23: the harvest lands with no yield");
        assertEq(vault.lastHarvest(), T0, "VX23: and its time is written");
    }

    /// @notice VX24: a source that refuses with a megabyte of data stops the harvest and nothing else.
    function test_VX24_aLargeRefusalOfTheSourceStopsOnlyTheHarvest() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        _settings(0, false, IYieldSource(address(new ReturnBomb(1_000_000, true))));
        vm.prank(keeper);
        (bool ok, bytes memory answer) = address(vault).call(abi.encodeCall(Vault.harvest, ()));
        assertFalse(ok, "VX24: the harvest reverts");
        assertEq(answer.length, 1_000_000, "VX24: with the source's own data");
        assertEq(vault.lastHarvest(), 0, "VX24: no time is written");
        assertGt(_deposit(bob, ONE), 0, "VX24: a deposit lands");
        assertEq(_withdraw(alice, shares), shares, "VX24: a withdrawal lands");
    }

    /// @notice VX25: a contract wallet is served exactly as an account with a key.
    function test_VX25_aContractWalletIsServedTheSame() public {
        Forwarder wallet = new Forwarder();
        _fundOne(token, vault, address(wallet));
        // Control: the same life by an account with a key
        uint256 id = _snap();
        uint256 plain = _withdraw(bob, _deposit(bob, 1_000 * ONE));
        _back(id);
        bytes memory answer =
            wallet.forward(address(vault), 0, abi.encodeCall(Vault.deposit, (1_000 * ONE, address(0))));
        uint256 shares = abi.decode(answer, (uint256));
        assertEq(vault.sharesOf(address(wallet)), shares, "VX25: the wallet holds its shares");
        answer = wallet.forward(address(vault), 0, abi.encodeCall(Vault.withdraw, (shares, address(0))));
        assertEq(abi.decode(answer, (uint256)), plain, "VX25: and is paid the same");
        assertEq(token.balanceOf(address(wallet)), WEALTH - 1_000, "VX25: all but what the dead shares keep");
    }

    /// @notice VX26: the vault takes no coin, with a call or without one, so none can be stuck in it.
    function test_VX26_theVaultTakesNoCoin() public {
        vm.deal(alice, 2 ether);
        vm.startPrank(alice);
        (bool bare,) = address(vault).call{value: 1 ether}("");
        (bool withCall,) = address(vault).call{value: 1 ether}(abi.encodeCall(Vault.deposit, (ONE, address(0))));
        (bool noValue,) = address(vault).call(abi.encodeCall(Vault.deposit, (ONE, address(0))));
        vm.stopPrank();
        assertFalse(bare, "VX26: a plain transfer is refused");
        assertFalse(withCall, "VX26: and so is a deposit that carries the coin");
        assertTrue(noValue, "VX26: control, the same deposit without it lands");
        assertEq(address(vault).balance, 0, "VX26: the vault holds none");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE CONTROLS OF THE KIT: A MOCK THAT DOES NOTHING WOULD MAKE THE TESTS ABOVE PASS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VX27: each hostile token of the kit does what its notice says, on a plain transfer.
    function test_VX27_theKitsTokensMisbehaveAsTheySay() public {
        vm.startPrank(alice);

        FeeOnTransferToken taxed = new FeeOnTransferToken("Taxed", DEC, 300);
        taxed.mint(alice, 100);
        taxed.transfer(bob, 100);
        assertEq(taxed.balanceOf(bob), 97, "VX27: a part is kept");

        NoReturnToken silent = new NoReturnToken("Silent", DEC);
        silent.mint(alice, 100);
        (bool ok, bytes memory answer) = address(silent).call(abi.encodeCall(PlainToken.transfer, (bob, 100)));
        assertTrue(ok && answer.length == 0 && silent.balanceOf(bob) == 100, "VX27: moved, and nothing answered");

        FalseReturnToken lying = new FalseReturnToken("False", DEC);
        lying.mint(alice, 100);
        assertFalse(lying.transfer(bob, 100), "VX27: false");
        assertEq(lying.balanceOf(bob), 0, "VX27: and nothing moved");

        OddAnswerToken odd = new OddAnswerToken("Odd", DEC);
        odd.mint(alice, 100);
        odd.setAnswer(hex"0102");
        (ok, answer) = address(odd).call(abi.encodeCall(PlainToken.transfer, (bob, 100)));
        assertTrue(ok && odd.balanceOf(bob) == 100, "VX27: moved");
        assertEq(answer, hex"0102", "VX27: and the bytes set are answered");

        RebasingToken rebasing = new RebasingToken("Rebasing", DEC);
        rebasing.mint(alice, 100);
        rebasing.rebase(1.5e18);
        assertEq(rebasing.balanceOf(alice), 150, "VX27: the balance moved with no transfer");

        HookToken hooked = new HookToken("Hooked", DEC);
        ReentrantActor actor = new ReentrantActor();
        hooked.mint(address(actor), 100);
        hooked.setHooks(address(actor), true, true);
        // Each hook reads the actor's balance back from the token: before it leaves, and after it arrived
        actor.arm(address(hooked), abi.encodeCall(PlainToken.balanceOf, (address(actor))), 2, false);
        actor.forward(address(hooked), 0, abi.encodeCall(PlainToken.transfer, (alice, 40)));
        assertEq(abi.decode(actor.lastAnswer(), (uint256)), 100, "VX27: the sender is called before the move");
        hooked.transfer(address(actor), 15);
        assertEq(abi.decode(actor.lastAnswer(), (uint256)), 75, "VX27: the receiver is called after it");
        assertEq(actor.succeeded(), 2, "VX27: once each");
        vm.stopPrank();
    }

    /// @notice VX28: the kit's counterparts refuse, call back and answer as their notices say.
    function test_VX28_theKitsCounterpartsMisbehaveAsTheySay() public {
        vm.deal(address(this), 10 ether);
        RefusingReceiver refusing = new RefusingReceiver();
        (bool ok, bytes memory answer) = address(refusing).call{value: 1 ether}("");
        assertFalse(ok, "VX28: the coin is refused");
        assertEq(answer, abi.encodePacked(ReceiverRefuses.selector), "VX28: with the payee's own error");

        ReentrantActor actor = new ReentrantActor();
        actor.arm(address(vault), abi.encodeCall(Vault.takeCredit, ()), 1, false);
        (ok,) = address(actor).call{value: 1 ether}("");
        assertTrue(ok, "VX28: a payee that swallows the refusal takes the coin");
        assertEq(actor.entered(), 1, "VX28: it called back");
        assertEq(actor.succeeded(), 0, "VX28: and was refused");
        assertEq(actor.lastAnswer(), abi.encodePacked(NoFunds.selector), "VX28: by the contract it called");
        actor.arm(address(vault), abi.encodeCall(Vault.takeCredit, ()), 1, true);
        (ok, answer) = address(actor).call{value: 1 ether}("");
        assertFalse(ok, "VX28: a payee that passes the refusal on refuses the coin");
        assertEq(answer, abi.encodePacked(NoFunds.selector), "VX28: with the error it met");

        (ok, answer) = address(new ReturnBomb(5_000, false)).call("");
        assertTrue(ok && answer.length == 5_000, "VX28: a large answer");
        (ok, answer) = address(new ReturnBomb(5_000, true)).call("");
        assertTrue(!ok && answer.length == 5_000, "VX28: a large refusal");
    }
}
