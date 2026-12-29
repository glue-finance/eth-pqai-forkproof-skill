// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Vm} from "forge-std/Vm.sol";
import {VaultWorld} from "../VaultWorld.sol";
import {MockFeed, FeedDown} from "../mocks/MockFeed.sol";
import {MockYieldSource} from "../mocks/MockYieldSource.sol";
import {PlainToken, HookToken, BlocklistToken} from "../kit/HostileTokens.sol";
import {ReentrantActor} from "../kit/HostileActors.sol";
import {Reference} from "../kit/Reference.sol";
import {Vault} from "../../src/Vault.sol";
import {IERC20, IPriceFeed, IYieldSource} from "../../src/Interfaces.sol";
import {BadAsset, BadInput, BadState, NoFunds, Reentrancy, Unauthorized} from "../../src/Errors.sol";
import {Overflow512} from "../../src/Math512.sol";

/// @title  GreedyToken - A Token That Reads the Largest Number as "Everything"
/// @notice Models the tokens for which `transferFrom(max)` moves the payer's whole balance and answers true.
contract GreedyToken is PlainToken {
    constructor() PlainToken("Greedy", 6) {}

    function transferFrom(address from, address to, uint256 amount) public override returns (bool) {
        return super.transferFrom(from, to, amount == type(uint256).max ? balanceOf(from) : amount);
    }
}

/// @title  LoudToken - A Token That Answers a Transfer With a Megabyte
/// @notice While `loud` it moves the tokens and answers a megabyte that starts with a word of 1; while `refusing` it
///         reverts with a megabyte.
contract LoudToken is PlainToken {
    bool public loud;
    bool public refusing;

    constructor() PlainToken("Loud", 6) {}

    function set(bool loud_, bool refusing_) external {
        (loud, refusing) = (loud_, refusing_);
    }

    function transfer(address to, uint256 amount) public override returns (bool) {
        if (refusing) {
            assembly ("memory-safe") {
                revert(mload(0x40), 1000000)
            }
        }
        super.transfer(to, amount);
        if (!loud) return true;
        assembly ("memory-safe") {
            let at := mload(0x40)
            mstore(at, 1)
            return(at, 1000000)
        }
    }
}

/// @title  CappedToken - A Token That Refuses a Transfer Above a Size
contract CappedToken is PlainToken {
    uint256 public most = type(uint256).max;

    constructor() PlainToken("Capped", 6) {}

    function setMost(uint256 most_) external {
        most = most_;
    }

    function _move(address from, address to, uint256 amount) internal override {
        require(amount <= most);
        super._move(from, to, amount);
    }
}

/// @title  AnyCallToken - A Token Without `permit` That Accepts Any Call and Answers Nothing
/// @notice Models the wrapped coins whose fallback takes every call: a `permit` lands on them and approves nothing.
contract AnyCallToken is PlainToken {
    constructor() PlainToken("Any call", 6) {}

    fallback() external {}
}

/// @title  RawAnswer - A Contract That Answers Every Call With the Bytes the Test Wrote
contract RawAnswer {
    bytes public raw;
    bool public refuses;

    constructor(bytes memory raw_, bool refuses_) {
        (raw, refuses) = (raw_, refuses_);
    }

    fallback() external {
        bytes memory out = raw;
        bool bad = refuses;
        assembly ("memory-safe") {
            if bad { revert(add(out, 0x20), mload(out)) }
            return(add(out, 0x20), mload(out))
        }
    }
}

/// @title  SlotSource - A Yield Source That Creates Storage While It Is Asked
/// @notice Each `harvest` writes `slots` words that were empty and sends 100 tokens.
contract SlotSource is IYieldSource {
    PlainToken public immutable token;
    uint256 public immutable slots;
    uint256 private _next;
    mapping(uint256 => uint256) private _words;

    constructor(PlainToken token_, uint256 slots_) {
        (token, slots) = (token_, slots_);
    }

    function harvest() external {
        uint256 at = _next;
        for (uint256 i; i < slots; ++i) _words[at + i] = 1;
        _next = at + slots;
        token.mint(msg.sender, 100e6);
    }
}

/**
 * @title  VaultSweep - VS1-VS36: the properties the sweep of the known bug classes asked for and no test held
 * @notice `.forkproof/SWEEP.md` and the audit firms' lists were answered row by row on this vault. Where a row was true and
 *         no test said so, the test was written here. Each names the property it holds; the rows name the test.
 */
contract VaultSweepTest is VaultWorld {
    /// @dev The signed entry point with no signature behind it: the allowance is there, so the deposit goes on.
    function _signed(address who, uint256 assets, address receiver) internal returns (bool ok, bytes memory answer) {
        vm.prank(who);
        (ok, answer) =
            address(vault).call(abi.encodeCall(Vault.depositWithPermit, (assets, receiver, T0 + 1 days, 27, 0, 0)));
    }

    /// @dev One signed deposit that is refused with `error_` and moves nothing.
    function _signedRefused(uint256 assets, address receiver, bytes4 error_) internal {
        bytes32 before = _books();
        (bool ok, bytes memory answer) = _signed(alice, assets, receiver);
        assertFalse(ok, "VS1: refused");
        assertEq(answer, abi.encodePacked(error_), "VS1: with the error a plain deposit has");
        assertEq(_books(), before, "VS1: nothing moved");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE SECOND WAY IN, AND THE PREVIEWS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VS1: the cap, the price's age and the receiver rule bind a signed deposit exactly as a plain one.
    function test_VS1_aSignedDepositMeetsEveryRuleOfAPlainOne() public {
        // $2,000.00 at $2.00 a token: 1,000 tokens
        _settings(2_000e8, false, source);
        _signedRefused(1_000 * ONE + 1, address(0), BadState.selector);
        _signedRefused(1_000 * ONE, address(vault), BadInput.selector);
        feed.set(0, block.timestamp);
        _signedRefused(1_000 * ONE, address(0), BadState.selector);
        feed.set(PRICE, block.timestamp - 1 hours - 1);
        _signedRefused(1_000 * ONE, address(0), BadState.selector);
        feed.set(PRICE, block.timestamp);
        _signedRefused(0, address(0), BadInput.selector);
        _settings(2_000e8, true, source);
        _signedRefused(ONE, address(0), BadState.selector);
        _settings(2_000e8, false, source);
        // Control: at the cap, with a price of now and a receiver that can hold shares, the same call lands
        (bool ok,) = _signed(alice, 1_000 * ONE, address(0));
        assertTrue(ok, "VS1: control, the cap itself is reached");
        assertEq(vault.totalAssets(), 1_000 * ONE, "VS1: control, and booked");
    }

    /// @notice VS2: a deposit's preview reads neither the pause nor the cap: it is what the deposit mints once open.
    function test_VS2_aPreviewIsThePriceAndNotAPermission() public {
        _deposit(alice, 1_000 * ONE);
        uint256 open = vault.previewDeposit(500 * ONE);
        _settings(2_000e8, true, source);
        assertEq(vault.previewDeposit(500 * ONE), open, "VS2: the same with deposits closed and the cap full");
        vm.prank(bob);
        vm.expectRevert(BadState.selector);
        vault.deposit(500 * ONE, address(0));
        _settings(0, false, source);
        assertEq(_deposit(bob, 500 * ONE), open, "VS2: control, and that is what lands once it is open");
    }

    /// @notice VS3: whatever strangers do in the same second in front of a withdrawal, it pays at least what was quoted.
    function test_VS3_aQuoteOfAWithdrawalIsAFloor() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        _deposit(bob, 777 * ONE + 7);
        _harvest(100 * ONE);
        vm.warp(block.timestamp + 1 hours);
        uint256 quoted = vault.previewWithdraw(shares);
        uint256 id = _snap();
        for (uint256 i; i < 4; ++i) {
            if (i == 0) _deposit(attacker, 333 * ONE + 3);
            if (i == 1) _withdraw(bob, 100 * ONE + 1);
            if (i == 2) _harvest(50 * ONE);
            if (i == 3) {
                vm.prank(attacker);
                token.transfer(address(vault), 500 * ONE);
            }
            assertGe(_withdraw(alice, shares), quoted, "VS3: at least the quote");
            _back(id);
        }
        assertEq(_withdraw(alice, shares), quoted, "VS3: control, with nobody in front exactly the quote");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE CAP AND THE FEED
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VS4: a stranger's unit can make a deposit of exactly the room under the cap fail, and takes nothing else.
    function test_VS4_theLastRoomUnderTheCapGoesToWhoeverComesFirst() public {
        _settings(2_000e8, false, source);
        _deposit(alice, 600 * ONE);
        uint256 shares = _deposit(attacker, 1);
        bytes32 before = _books();
        vm.prank(bob);
        vm.expectRevert(BadState.selector);
        vault.deposit(400 * ONE, address(0));
        assertEq(_books(), before, "VS4: the refused deposit moved nothing");
        assertGt(_deposit(bob, 400 * ONE - 1), 0, "VS4: one unit less lands");
        assertEq(shares, 1, "VS4: the stranger paid for what it holds");
        // One account can hold the whole room and leave when it wants: the others wait for its withdrawal
        shares = vault.sharesOf(bob);
        vm.prank(carol);
        vm.expectRevert(BadState.selector);
        vault.deposit(1, address(0));
        _withdraw(bob, shares);
        assertGt(_deposit(carol, 400 * ONE - 1), 0, "VS4: and then the room is free again");
        // Control: with no cap nobody can take anybody's room
        _settings(0, false, source);
        assertGt(_deposit(bob, 500 * ONE), 0, "VS4: control, without a cap it lands");
    }

    /// @notice VS5: with a cap set, a feed that is down stops deposits with its own error, and never a withdrawal.
    function test_VS5_aFeedThatIsDownStopsDepositsOnly() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        _settings(1_000_000e8, false, source);
        feed.setDown(true);
        bytes32 before = _books();
        _expectTyped(FeedDown.selector, address(feed));
        vm.prank(bob);
        vault.deposit(ONE, address(0));
        assertEq(_books(), before, "VS5: nothing moved");
        assertEq(_withdraw(alice, shares), shares, "VS5: the holder is paid");
        feed.setDown(false);
        assertGt(_deposit(bob, ONE * 10), 0, "VS5: control, with the feed back a deposit lands");
    }

    /// @notice VS6: a price dated later than now is refused `BadState`, the largest date included.
    function test_VS6_aPriceFromTheFutureIsRefused() public {
        _settings(1_000_000e8, false, source);
        // the next second, the next year, a clock that counts milliseconds, and the largest number
        uint256[4] memory dates = [T0 + 1, T0 + 365 days, T0 * 1000, type(uint256).max];
        for (uint256 i; i < dates.length; ++i) {
            feed.set(PRICE, dates[i]);
            _expectTyped(BadState.selector, address(vault));
            vm.prank(bob);
            vault.deposit(ONE, address(0));
        }
        feed.set(PRICE, T0);
        assertGt(_deposit(bob, ONE), 0, "VS6: control, a price of this second is taken");
    }

    /// @notice VS7: a feed with 18 decimals and a cap written in them bind to the unit.
    function test_VS7_theCapIsInTheFeedsOwnDecimals() public {
        MockFeed wide = new MockFeed(2e18);
        vm.startPrank(owner);
        Vault v = new Vault(IERC20(address(token)), wide, treasury);
        v.setSettings(0, treasury, 2_000e18, false, source);
        vm.stopPrank();
        _fundOne(token, v, alice);
        vm.startPrank(alice);
        vm.expectRevert(BadState.selector);
        v.deposit(1_000 * ONE + 1, address(0));
        v.deposit(1_000 * ONE, address(0));
        vm.stopPrank();
        assertEq(v.usdOf(v.totalAssets()), 2_000e18, "VS7: the cap itself is reached");
    }

    /// @dev A feed that answers `raw`: with a cap set a deposit reverts with no data and moves nothing.
    function _rawFeedRefused(bytes memory raw) internal {
        vm.startPrank(owner);
        Vault v = new Vault(IERC20(address(token)), IPriceFeed(address(new RawAnswer(raw, false))), treasury);
        v.setSettings(0, treasury, 2_000e8, false, source);
        vm.stopPrank();
        _fundOne(token, v, alice);
        bytes32 before = _booksOf(v, token);
        _expectEmptyRevert();
        vm.prank(alice);
        v.deposit(ONE, address(0));
        assertEq(_booksOf(v, token), before, "VS8: nothing moved");
        // Control: with no cap the feed is not read, and the same deposit lands
        vm.prank(owner);
        v.setSettings(0, treasury, 0, false, source);
        vm.prank(alice);
        assertGt(v.deposit(ONE, address(0)), 0, "VS8: control, without a cap it lands");
    }

    /// @notice VS8: a feed's answer that is too short or wider than its type is refused by the decoder, with no data.
    function test_VS8_aMalformedPriceIsNeverRead() public {
        _rawFeedRefused(abi.encode(uint256(1), PRICE, T0));
        _rawFeedRefused(abi.encode(uint256(1) << 80, PRICE, T0, T0, uint256(1)));
        _rawFeedRefused("");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE CREATION AND THE OWNER
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VS9: a vault is not created on an asset without code or whose `decimals` fails, is short or is no byte.
    function test_VS9_noVaultOnAnAssetThatCannotSayItsDecimals() public {
        address[5] memory bad = [
            makeAddr("no code"),
            address(new RawAnswer("", true)),
            address(new RawAnswer("", false)),
            address(new RawAnswer(hex"06", false)),
            address(new RawAnswer(abi.encode(uint256(256 + 6)), false))
        ];
        for (uint256 i; i < bad.length; ++i) {
            _expectEmptyRevert();
            new Vault(IERC20(bad[i]), feed, treasury);
        }
        RawAnswer good = new RawAnswer(abi.encode(uint256(6)), false);
        assertEq(
            address(new Vault(IERC20(address(good)), feed, treasury).asset()), address(good), "VS9: control, 6 is taken"
        );
    }

    /// @notice VS10: a life at 18 decimals pays what each preview said, and keeps every unit it booked.
    function test_VS10_aLifeAtEighteenDecimals() public {
        PlainToken t = new PlainToken("Wide", 18);
        (Vault v, MockYieldSource s) = _vaultOf(t);
        t.mint(alice, 1_000_000e18);
        t.mint(bob, 1_000_000e18);
        vm.prank(alice);
        t.approve(address(v), type(uint256).max);
        vm.prank(bob);
        t.approve(address(v), type(uint256).max);
        vm.prank(alice);
        uint256 shares = v.deposit(1_000e18, address(0));
        s.setReady(100e18);
        vm.prank(keeper);
        v.harvest();
        vm.warp(T0 + 1 hours);
        uint256 quoted = v.previewDeposit(545e18);
        vm.prank(bob);
        assertEq(v.deposit(545e18, address(0)), quoted, "VS10: the deposit is what its preview said");
        assertEq(quoted, 500e18, "VS10: 545 of 1,090 buys half as many shares as there are");
        quoted = v.previewWithdraw(shares);
        vm.prank(alice);
        assertEq(v.withdraw(shares, address(0)), quoted, "VS10: the withdrawal is what its preview said");
        assertEq(quoted, 1_090e18 - 1_090, "VS10: everything but what the 1,000 dead shares keep");
        assertEq(
            t.balanceOf(address(v)),
            v.totalAssets() + v.creditOf(keeper) + v.creditOf(treasury),
            "VS10: every unit is booked"
        );
    }

    /// @notice VS11: an asset that changes its decimals later changes no share and no payment, only itself.
    function test_VS11_decimalsAreReadOnceAndForAll() public {
        PlainToken t = new PlainToken("Moving", DEC);
        (Vault v,) = _vaultOf(t);
        _fund(t, v);
        vm.prank(alice);
        uint256 shares = v.deposit(1_000 * ONE, address(0));
        uint256 worth = v.usdOf(ONE);
        t.setDecimals(18);
        assertEq(v.usdOf(ONE), worth, "VS11: the value is counted with the decimals of the creation");
        vm.prank(alice);
        assertEq(v.withdraw(shares, address(0)), 1_000 * ONE - 1_000, "VS11: and the holder is paid the same");
    }

    /// @notice VS12: the vault itself is refused as its own yield source, `BadInput`: every harvest would revert.
    function test_VS12_theVaultIsNotItsOwnSource() public {
        _expectTyped(BadInput.selector, address(vault));
        vm.prank(owner);
        vault.setSettings(FEE, treasury, 0, false, IYieldSource(address(vault)));
        assertEq(address(vault.yieldSource()), address(source), "VS12: the source is what it was");
        assertEq(_harvest(10 * ONE), 10 * ONE, "VS12: control, a harvest from the source it has lands");
    }

    /// @notice VS13: the creation and its settings, an offer and its withdrawal are announced, and the ends are stored.
    function test_VS13_everyChangeOfTheOwnerIsAnnounced() public {
        address next = vm.computeCreateAddress(address(this), vm.getNonce(address(this)));
        vm.expectEmit(next);
        emit Vault.OwnerChanged(address(this));
        vm.expectEmit(next);
        emit Vault.SettingsChanged(0, treasury, 0, false, address(0));
        new Vault(IERC20(address(token)), feed, treasury);
        address[2] memory named = [carol, address(0)];
        for (uint256 i; i < named.length; ++i) {
            vm.expectEmit(address(vault));
            emit Vault.OwnershipOffered(named[i]);
            vm.prank(owner);
            vault.offerOwnership(named[i]);
            assertEq(vault.pendingOwner(), named[i], "VS13: the offer that stands is the one announced");
        }
        vm.startPrank(owner);
        vault.setSettings(0.2e18, treasury, type(uint256).max, false, source);
        assertEq(vault.fee(), 0.2e18, "VS13: the largest fee");
        assertEq(vault.capUsd(), type(uint256).max, "VS13: the largest cap");
        vault.setSettings(0, treasury, 1, false, source);
        assertEq(vault.fee(), 0, "VS13: the smallest fee");
        assertEq(vault.capUsd(), 1, "VS13: the smallest cap that is one");
        vm.stopPrank();
    }

    /// @notice VS14: the vault refuses only itself as a receiver: a caller that names another contract pays that one.
    function test_VS14_anyOtherReceiverIsTheCallersChoice() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        address[3] memory named = [address(token), address(feed), address(source)];
        for (uint256 i; i < named.length; ++i) {
            vm.prank(alice);
            uint256 paid = vault.withdraw(shares / 4, named[i]);
            assertEq(token.balanceOf(named[i]), paid, "VS14: paid where she said");
        }
        vm.prank(alice);
        vm.expectRevert(BadInput.selector);
        vault.withdraw(shares / 4, address(vault));
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE ASSET'S AND THE SOURCE'S OWN CODE
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VS15: an asset whose code is gone moves nothing: payments say `BadAsset`, calls that measure revert bare.
    function test_VS15_anAssetWithoutCodeMovesNothing() public {
        _deposit(alice, 1_000 * ONE);
        _harvestReleased(100 * ONE);
        bytes[5] memory calls = [
            abi.encodeCall(Vault.withdraw, (ONE, address(0))),
            abi.encodeCall(Vault.takeCredit, ()),
            abi.encodeCall(Vault.deposit, (ONE, address(0))),
            abi.encodeCall(Vault.depositWithPermit, (ONE, address(0), T0, 27, 0, 0)),
            abi.encodeCall(Vault.harvest, ())
        ];
        address[5] memory who = [alice, treasury, alice, alice, keeper];
        for (uint256 i; i < 5; ++i) {
            uint256 id = _snap();
            vm.prank(who[i]);
            (bool lands,) = address(vault).call(calls[i]);
            assertTrue(lands, "VS15: control, with the asset's code the call lands");
            _back(id);
            bytes memory code = address(token).code;
            vm.etch(address(token), "");
            vm.prank(who[i]);
            (bool ok, bytes memory answer) = address(vault).call(calls[i]);
            vm.etch(address(token), code);
            assertFalse(ok, "VS15: refused");
            assertEq(answer, i < 2 ? abi.encodePacked(BadAsset.selector) : bytes(""), "VS15: how");
            assertEq(vault.totalAssets(), 1_090 * ONE, "VS15: the books are what they were");
        }
    }

    /// @notice VS16: a yield source without code stops the harvest, takes no hour, and stops no withdrawal.
    function test_VS16_aSourceWithoutCodeStopsTheHarvestOnly() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        _settings(0, false, IYieldSource(makeAddr("nobody")));
        _expectEmptyRevert();
        vm.prank(keeper);
        vault.harvest();
        assertEq(vault.lastHarvest(), 0, "VS16: no hour is taken");
        assertEq(_withdraw(alice, shares), shares, "VS16: the holder is paid");
    }

    /// @notice VS17: "everything I have" as the amount of a deposit books what arrived and nothing more.
    function test_VS17_theLargestAmountBooksWhatArrived() public {
        GreedyToken t = new GreedyToken();
        (Vault v,) = _vaultOf(t);
        _fund(t, v);
        vm.prank(alice);
        uint256 shares = v.deposit(type(uint256).max, address(0));
        assertEq(v.totalAssets(), WEALTH, "VS17: the wallet's balance is booked");
        assertEq(shares, WEALTH - 1_000, "VS17: and paid for with its shares");
        assertEq(t.balanceOf(address(v)), WEALTH, "VS17: control, it is all there");
    }

    /// @notice VS18: an asset that answers a megabyte cannot keep a holder in, and one that refuses with it moves nothing.
    function test_VS18_aLargeAnswerOfTheAssetStopsNoPayment() public {
        LoudToken t = new LoudToken();
        (Vault v,) = _vaultOf(t);
        _fund(t, v);
        vm.prank(alice);
        uint256 shares = v.deposit(1_000 * ONE, address(0));
        t.set(false, true);
        bytes32 before = _booksOf(v, t);
        vm.prank(alice);
        vm.expectRevert(BadAsset.selector);
        v.withdraw(shares, address(0));
        assertEq(_booksOf(v, t), before, "VS18: a refusal of a megabyte moves nothing");
        t.set(true, false);
        vm.prank(alice);
        assertEq(v.withdraw(shares, address(0)), shares, "VS18: an answer of a megabyte is a payment");
    }

    /// @notice VS19: a person the asset refuses keeps its credit, and still takes its shares' money to another address.
    function test_VS19_aBlockedPersonsCreditAndSharesAreApart() public {
        BlocklistToken t = new BlocklistToken("Listed", DEC);
        (Vault v, MockYieldSource s) = _vaultOf(t);
        _fund(t, v);
        vm.startPrank(alice);
        uint256 shares = v.deposit(1_000 * ONE, address(0));
        s.setReady(100 * ONE);
        v.harvest();
        vm.stopPrank();
        vm.warp(T0 + 1 hours);
        t.setBlocked(alice, true);
        vm.startPrank(alice);
        vm.expectRevert(BadAsset.selector);
        v.takeCredit();
        uint256 paid = v.withdraw(shares, carol);
        assertEq(t.balanceOf(carol), WEALTH + paid, "VS19: the shares are paid where she says");
        assertEq(v.creditOf(alice), ONE, "VS19: the credit waits, whole");
        vm.stopPrank();
        t.setBlocked(alice, false);
        vm.prank(alice);
        assertEq(v.takeCredit(), ONE, "VS19: control, and is paid once she is allowed");
    }

    /// @dev From inside a call of the hostile actor, every entry point that moves value is refused by the lock, and the
    ///      books end as with an actor that does nothing.
    function _insideOf(Vault v, PlainToken t, ReentrantActor actor, address presser, bytes memory outer) internal {
        bytes[5] memory inner = [
            abi.encodeCall(Vault.deposit, (ONE, address(0))),
            abi.encodeCall(Vault.depositWithPermit, (ONE, address(0), T0, 27, 0, 0)),
            abi.encodeCall(Vault.withdraw, (ONE, address(0))),
            abi.encodeCall(Vault.harvest, ()),
            abi.encodeCall(Vault.takeCredit, ())
        ];
        uint256 id = _snap();
        vm.prank(presser);
        (bool ok,) = address(v).call(outer);
        assertTrue(ok, "VS20: control, a quiet actor");
        bytes32 quiet = _booksOf(v, t);
        _back(id);
        for (uint256 i; i < inner.length; ++i) {
            actor.arm(address(v), inner[i], 1, false);
            vm.prank(presser);
            (ok,) = address(v).call(outer);
            assertTrue(ok, "VS20: the call lands");
            assertEq(actor.entered(), 1, "VS20: the actor called back");
            assertEq(actor.lastAnswer(), abi.encodePacked(Reentrancy.selector), "VS20: and the lock refused it");
            assertEq(_booksOf(v, t), quiet, "VS20: the books of a quiet call");
            _back(id);
        }
    }

    /// @notice VS20: no entry point that moves value runs inside a deposit's payment or inside the yield source's call.
    function test_VS20_everyEntryPointIsClosedInsideAPaymentAndASource() public {
        HookToken t = new HookToken("Hooked", DEC);
        (Vault v,) = _vaultOf(t);
        ReentrantActor actor = new ReentrantActor();
        attacker = address(actor);
        _fund(t, v);
        vm.prank(attacker);
        v.deposit(1_000 * ONE, address(0));
        t.setHooks(attacker, true, false);
        _insideOf(v, t, actor, attacker, abi.encodeCall(Vault.deposit, (100 * ONE, address(0))));
        t.setHooks(attacker, false, false);
        vm.prank(owner);
        v.setSettings(FEE, treasury, 0, false, IYieldSource(attacker));
        _insideOf(v, t, actor, keeper, abi.encodeCall(Vault.harvest, ()));
    }

    /// @notice VS21: what the vault answers to a read made inside a payment is a state a caller could meet outside it.
    function test_VS21_aReadInsideAPaymentIsNeverHalfDone() public {
        HookToken t = new HookToken("Hooked", DEC);
        (Vault v, MockYieldSource s) = _vaultOf(t);
        ReentrantActor actor = new ReentrantActor();
        attacker = address(actor);
        _fund(t, v);
        vm.prank(alice);
        v.deposit(1_000 * ONE, address(0));
        vm.prank(attacker);
        v.deposit(1_000 * ONE, address(0));
        s.setReady(500 * ONE);
        vm.prank(attacker);
        v.harvest();
        bytes[7] memory reads = [
            abi.encodeCall(Vault.liveAssets, ()),
            abi.encodeCall(Vault.previewWithdraw, (777 * ONE)),
            abi.encodeCall(Vault.previewDeposit, (777 * ONE)),
            abi.encodeWithSignature("totalAssets()"),
            abi.encodeWithSignature("totalShares()"),
            abi.encodeWithSignature("sharesOf(address)", attacker),
            abi.encodeWithSignature("creditOf(address)", attacker)
        ];
        uint256 id = _snap();
        for (uint256 i; i < reads.length; ++i) {
            // While the payer pays, nothing is booked yet: the answer is the one from before the deposit
            (, bytes memory before) = address(v).staticcall(reads[i]);
            t.setHooks(attacker, true, false);
            actor.arm(address(v), reads[i], 1, false);
            vm.prank(attacker);
            v.deposit(100 * ONE, address(0));
            assertEq(actor.lastAnswer(), before, "VS21: inside a deposit, the state before it");
            _back(id);
            // While the payee is paid, everything is booked: the answer is the one after the payment
            t.setHooks(attacker, false, true);
            for (uint256 paid; paid < 2; ++paid) {
                actor.arm(address(v), reads[i], 1, false);
                vm.prank(attacker);
                paid == 0 ? v.withdraw(100 * ONE, address(0)) : v.takeCredit();
                (, bytes memory later) = address(v).staticcall(reads[i]);
                assertEq(actor.lastAnswer(), later, "VS21: inside a payment, the state after it");
                assertEq(actor.succeeded(), paid + 1, "VS21: control, the read was made");
            }
            _back(id);
        }
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // MANY SMALL CALLS, GAS, AND THE EVENTS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VS22: a withdrawal cut into parts pays at most the whole one, and at most one unit less for each part.
    function testFuzz_VS22_partsNeverPayMoreThanTheWhole(uint256 seed, uint256 yield_, uint256 parts, uint256 wait)
        public
    {
        parts = bound(parts, 2, 12);
        uint256 shares = _deposit(alice, bound(seed, 10, 500_000) * ONE + seed % ONE);
        uint256 bobs = _deposit(bob, 1_000 * ONE + 1);
        _harvest(bound(yield_, 0, 10_000 * ONE));
        vm.warp(block.timestamp + bound(wait, 0, 2 hours));
        uint256 id = _snap();
        uint256 whole = _withdraw(alice, shares);
        uint256 stays = vault.previewWithdraw(bobs);
        _back(id);
        uint256 sum;
        for (uint256 i; i < parts; ++i) {
            sum += _withdraw(alice, i + 1 == parts ? vault.sharesOf(alice) : shares / parts);
        }
        assertLe(sum, whole, "VS22: the parts never pay more");
        assertLe(whole - sum, parts, "VS22: and lose at most a unit each");
        assertGe(vault.previewWithdraw(bobs) + 1, stays, "VS22: the holder who stays loses nothing by it");
    }

    /// @notice VS23: a source that creates storage while it is asked leaves a harvest whole or undone, at every gas limit.
    function test_VS23_aSourceThatCreatesStorageNeverHalvesAHarvest() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        uint256[3] memory slots = [uint256(1), 6, 20];
        for (uint256 s; s < slots.length; ++s) {
            _settings(0, false, new SlotSource(token, slots[s]));
            uint256 landed;
            uint256 refused;
            for (uint256 gasLimit = 50_000; gasLimit <= 4_050_000; gasLimit += 200_000) {
                uint256 id = _snap();
                bytes32 before = _books();
                vm.prank(keeper);
                (bool ok,) = address(vault).call{gas: gasLimit}(abi.encodeCall(Vault.harvest, ()));
                if (ok) {
                    ++landed;
                    assertEq(vault.totalAssets(), 1_090 * ONE, "VS23: landed, the whole yield is booked");
                    assertEq(vault.creditOf(keeper) + vault.creditOf(treasury), 10 * ONE, "VS23: and the whole fee");
                } else {
                    ++refused;
                    assertEq(_books(), before, "VS23: refused, nothing moved");
                }
                assertEq(_withdraw(alice, shares), shares, "VS23: the holder is paid either way");
                _back(id);
            }
            assertGt(landed, 0, "VS23: control, some limits are enough");
            assertGt(refused, 0, "VS23: control, and some are not");
        }
    }

    /// @notice VS24: yield harvested while nobody holds a share belongs to the first depositor, who can leave with it.
    function test_VS24_yieldWithNoHolderGoesToTheFirstDepositor() public {
        _harvestReleased(100 * ONE);
        uint256 shares = _deposit(attacker, 1_000 * ONE);
        // 999,999,000 of 1,000,000,000 shares, behind 1,090,000,000 units
        assertEq(
            _withdraw(attacker, shares), 1_089_998_910, "VS24: her money and the waiting yield, less the dead part"
        );
    }

    /// @notice VS25: the vault's own events, added up, give its assets, each holder's shares and each credit.
    function test_VS25_theEventsAddUpToTheBooks() public {
        vm.recordLogs();
        uint256 shares = _deposit(alice, 1_000 * ONE);
        _deposit(bob, 333 * ONE + 3);
        _harvestReleased(100 * ONE + 7);
        _withdraw(alice, shares / 3);
        vm.prank(keeper);
        vault.takeCredit();
        _harvestReleased(55 * ONE);
        _withdraw(bob, 100 * ONE);

        uint256 assets;
        uint256 all = DEAD_SHARES;
        uint256 keepers;
        uint256 treasurys;
        uint256 alices;
        uint256 bobs;
        Vm.Log[] memory logs = vm.getRecordedLogs();
        for (uint256 i; i < logs.length; ++i) {
            if (logs[i].emitter != address(vault)) continue;
            bytes32 name = logs[i].topics[0];
            address who = address(uint160(uint256(logs[i].topics[1])));
            if (name == Vault.Deposited.selector) {
                (uint256 a, uint256 s) = abi.decode(logs[i].data, (uint256, uint256));
                (assets, all) = (assets + a, all + s);
                who = address(uint160(uint256(logs[i].topics[2])));
                who == alice ? alices += s : bobs += s;
            } else if (name == Vault.Withdrawn.selector) {
                (uint256 a, uint256 s) = abi.decode(logs[i].data, (uint256, uint256));
                (assets, all) = (assets - a, all - s);
                who == alice ? alices -= s : bobs -= s;
            } else if (name == Vault.Harvested.selector) {
                (uint256 gained, uint256 feeTaken) = abi.decode(logs[i].data, (uint256, uint256));
                assets += gained - feeTaken;
            } else if (name == Vault.Credited.selector) {
                (uint256 amount,) = abi.decode(logs[i].data, (uint256, uint256));
                who == keeper ? keepers += amount : treasurys += amount;
            } else if (name == Vault.CreditTaken.selector) {
                uint256 amount = abi.decode(logs[i].data, (uint256));
                who == keeper ? keepers -= amount : treasurys -= amount;
            }
        }
        assertEq(assets, vault.totalAssets(), "VS25: the assets");
        assertEq(all, vault.totalShares(), "VS25: the shares, the dead ones included");
        assertEq(alices, vault.sharesOf(alice), "VS25: alice's shares");
        assertEq(bobs, vault.sharesOf(bob), "VS25: bob's shares");
        assertEq(keepers, vault.creditOf(keeper), "VS25: the keeper's credit");
        assertEq(treasurys, vault.creditOf(treasury), "VS25: the treasury's credit");
        assertGt(treasurys, 0, "VS25: control, there is one");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE LARGEST NUMBERS, AND TOKENS WITH RULES OF THEIR OWN
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VS26: the largest number as an argument is refused with a typed error, or answered exactly.
    function test_VS26_theLargestNumberIsRefusedOrExact() public {
        _deposit(alice, 1_000 * ONE);
        _harvestReleased(100 * ONE);
        uint256 max = type(uint256).max;
        bytes32 before = _books();
        vm.startPrank(alice);
        vm.expectRevert(BadAsset.selector);
        vault.deposit(max, address(0));
        vm.expectRevert(NoFunds.selector);
        vault.withdraw(max, address(0));
        vm.stopPrank();
        assertEq(_books(), before, "VS26: nothing moved");
        // A share is worth more than a unit: the largest deposit has an answer, the largest withdrawal has none
        assertEq(vault.previewDeposit(max), Reference.mulDivDown(max, 1_000 * ONE, 1_090 * ONE), "VS26: exact");
        vm.expectRevert(Overflow512.selector);
        vault.previewWithdraw(max);
        vm.expectRevert(Overflow512.selector);
        vault.usdOf(max);
    }

    /// @notice VS27: an asset that caps a transfer is left in parts by a holder; a credit above the cap waits, whole.
    function test_VS27_aTokenThatCapsATransfer() public {
        CappedToken t = new CappedToken();
        (Vault v, MockYieldSource s) = _vaultOf(t);
        _fund(t, v);
        vm.prank(alice);
        v.deposit(3_000 * ONE, address(0));
        s.setReady(20_000 * ONE);
        vm.prank(keeper);
        v.harvest();
        assertEq(v.creditOf(treasury), 1_800 * ONE, "VS27: the treasury's credit");
        t.setMost(1_000 * ONE);
        bytes32 before = _booksOf(v, t);
        vm.prank(alice);
        vm.expectRevert(BadAsset.selector);
        v.withdraw(2_500 * ONE, address(0));
        vm.prank(treasury);
        vm.expectRevert(BadAsset.selector);
        v.takeCredit();
        assertEq(_booksOf(v, t), before, "VS27: both refusals move nothing");
        for (uint256 i; i < 3; ++i) {
            vm.prank(alice);
            assertEq(v.withdraw(800 * ONE, address(0)), 800 * ONE, "VS27: in parts the holder is paid");
        }
        t.setMost(1_800 * ONE);
        vm.prank(treasury);
        assertEq(v.takeCredit(), 1_800 * ONE, "VS27: control, the credit is paid once the token allows it");
    }

    /// @notice VS28: a `permit` that lands and approves nothing moves nothing: the deposit needs the allowance itself.
    function test_VS28_aPermitThatDoesNothingIsNoApproval() public {
        AnyCallToken t = new AnyCallToken();
        (Vault v,) = _vaultOf(t);
        _fund(t, v);
        vm.prank(alice);
        t.approve(address(v), 0);
        bytes32 before = _booksOf(v, t);
        vm.prank(alice);
        vm.expectRevert(BadAsset.selector);
        v.depositWithPermit(ONE, address(0), T0, 27, 0, 0);
        assertEq(_booksOf(v, t), before, "VS28: nothing moved");
        vm.startPrank(alice);
        t.approve(address(v), ONE);
        assertEq(v.depositWithPermit(ONE, address(0), T0, 27, 0, 0), ONE - 1_000, "VS28: control, an allowance pays");
        vm.stopPrank();
    }

    /// @notice VS29: one signature pays for one deposit: the same call again finds no allowance and moves nothing.
    function test_VS29_aSignatureIsUsedOnce() public {
        vm.startPrank(alice);
        token.approve(address(vault), 0);
        (uint8 v, bytes32 r, bytes32 s) =
            vm.sign(keyOf[alice], token.permitDigest(alice, address(vault), 100 * ONE, T0 + 1 days));
        vault.depositWithPermit(100 * ONE, address(0), T0 + 1 days, v, r, s);
        bytes32 before = _books();
        vm.expectRevert(BadAsset.selector);
        vault.depositWithPermit(100 * ONE, address(0), T0 + 1 days, v, r, s);
        vm.stopPrank();
        assertEq(_books(), before, "VS29: the second use moved nothing");
        assertEq(vault.totalAssets(), 100 * ONE, "VS29: control, the first one landed");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // ONE ACCOUNT IN TWO ROLES, AND ROLES THAT CHANGE
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VS30: a treasury that presses the harvest itself is credited both parts, each announced with its sum.
    function test_VS30_theTreasuryMayPress() public {
        _deposit(alice, 1_000 * ONE);
        source.setReady(100 * ONE);
        vm.expectEmit(address(vault));
        emit Vault.Credited(treasury, ONE, ONE);
        vm.expectEmit(address(vault));
        emit Vault.Credited(treasury, 9 * ONE, 10 * ONE);
        vm.prank(treasury);
        vault.harvest();
        assertEq(vault.creditOf(treasury), 10 * ONE, "VS30: the whole fee, once");
        assertEq(vault.totalAssets(), 1_090 * ONE, "VS30: and the holders' part is what it always is");
    }

    /// @dev `who` calls every entry point of the owner and is refused.
    function _hasNoPower(address who) internal {
        vm.startPrank(who);
        vm.expectRevert(Unauthorized.selector);
        vault.setSettings(0, who, 0, true, source);
        vm.expectRevert(Unauthorized.selector);
        vault.offerOwnership(who);
        vm.expectRevert(Unauthorized.selector);
        vault.renounceOwnership();
        vm.stopPrank();
    }

    /// @notice VS31: while an offer stands the owner keeps its powers and the other has none; after it, the reverse.
    function test_VS31_onlyOneAccountHasThePowersAtATime() public {
        vm.prank(owner);
        vault.offerOwnership(carol);
        _hasNoPower(carol);
        _settings(5e8, false, source);
        assertEq(vault.capUsd(), 5e8, "VS31: the owner still writes the settings");
        vm.prank(carol);
        vault.acceptOwnership();
        _hasNoPower(owner);
        vm.prank(owner);
        vm.expectRevert(Unauthorized.selector);
        vault.acceptOwnership();
        vm.prank(carol);
        vault.setSettings(0, treasury, 0, false, source);
        assertEq(vault.capUsd(), 0, "VS31: control, the new owner does");
    }

    /// @notice VS32: coin forced into the vault changes no share, no payment and no credit, and stays there.
    function test_VS32_forcedCoinChangesNothing() public {
        uint256 id = _snap();
        bytes32[2] memory ends;
        for (uint256 i; i < 2; ++i) {
            if (i == 1) vm.deal(address(vault), 100 ether);
            uint256 shares = _deposit(alice, 1_000 * ONE);
            _harvestReleased(100 * ONE);
            _deposit(bob, 77 * ONE);
            _withdraw(alice, shares);
            vm.prank(treasury);
            vault.takeCredit();
            ends[i] = _books();
            if (i == 0) _back(id);
        }
        assertEq(ends[1], ends[0], "VS32: the same books and the same balances");
        assertEq(address(vault).balance, 100 ether, "VS32: control, the coin was there");
    }

    /// @notice VS33: a harvest asks the source of that moment only; the yield of a replaced one waits in it, whole.
    function test_VS33_aReplacedSourceKeepsItsYield() public {
        _deposit(alice, 1_000 * ONE);
        MockYieldSource other = new MockYieldSource(token);
        source.setReady(100 * ONE);
        other.setReady(7 * ONE);
        _settings(0, false, other);
        vm.prank(keeper);
        assertEq(vault.harvest(), 7 * ONE, "VS33: the source of now");
        _settings(0, false, source);
        vm.warp(T0 + 1 hours);
        vm.prank(keeper);
        assertEq(vault.harvest(), 100 * ONE, "VS33: named again, the first one gives everything it had");
    }

    /// @notice VS34: a cap of any size may be written: under what is inside it closes deposits and pays every holder.
    function test_VS34_aCapUnderWhatIsInsideStopsDepositsOnly() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        _settings(1, false, source);
        vm.prank(bob);
        vm.expectRevert(BadState.selector);
        vault.deposit(ONE, address(0));
        assertEq(_withdraw(alice, shares / 2), shares / 2, "VS34: a holder is paid");
        // The largest number is a cap like any other: nothing reaches it, and the feed is read
        _settings(type(uint256).max, false, source);
        assertGt(_deposit(bob, ONE), 0, "VS34: no deposit reaches the largest cap");
        feed.setDown(true);
        vm.prank(bob);
        vm.expectRevert(FeedDown.selector);
        vault.deposit(ONE, address(0));
        _settings(0, false, source);
        assertGt(_deposit(bob, ONE), 0, "VS34: control, zero is the cap that reads no feed");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE SAME CALL IN PARTS, AND AT EVERY GAS LIMIT
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VS35: a deposit cut into parts mints at most what the whole one does, and lowers nobody's payment.
    function testFuzz_VS35_partsNeverMintMoreThanTheWhole(uint256 seed, uint256 yield_, uint256 parts, uint256 wait)
        public
    {
        parts = bound(parts, 2, 12);
        uint256 bobs = _deposit(bob, 1_000 * ONE + 1);
        _harvest(bound(yield_, 0, 10_000 * ONE));
        vm.warp(block.timestamp + bound(wait, 0, 2 hours));
        uint256 amount = bound(seed, 10, 500_000) * ONE + seed % ONE;
        uint256 stays = vault.previewWithdraw(bobs);
        uint256 id = _snap();
        uint256 whole = _deposit(alice, amount);
        _back(id);
        uint256 sum;
        for (uint256 i; i < parts; ++i) {
            sum += _deposit(alice, i + 1 == parts ? amount - (parts - 1) * (amount / parts) : amount / parts);
        }
        assertLe(sum, whole, "VS35: the parts never mint more");
        assertGe(vault.previewWithdraw(bobs), stays, "VS35: and the holder who was there is owed no less");
    }

    /// @dev The call at many gas limits from 30,000 up: it lands whole or moves nothing, and both happen.
    function _wholeOrNothing(address who, bytes memory data) internal {
        uint256 id = _snap();
        bytes32 before = _books();
        vm.prank(who);
        (bool ok,) = address(vault).call(data);
        assertTrue(ok, "VS36: control, with all the gas it lands");
        bytes32 whole = _books();
        _back(id);
        uint256 landed;
        uint256 refused;
        for (uint256 gasLimit = 3_000; gasLimit <= 600_000; gasLimit += 3_000) {
            vm.prank(who);
            (ok,) = address(vault).call{gas: gasLimit}(data);
            ok ? ++landed : ++refused;
            assertEq(_books(), ok ? whole : before, "VS36: everything or nothing");
            _back(id);
        }
        assertGt(landed, 0, "VS36: control, some limits are enough");
        assertGt(refused, 0, "VS36: control, and some are not");
    }

    /// @notice VS36: a deposit, a signed deposit, a withdrawal and a credit are whole or undone at every gas limit.
    function test_VS36_everyCallIsWholeOrUndoneAtEveryGasLimit() public {
        _deposit(alice, 1_000 * ONE);
        _harvestReleased(100 * ONE);
        vm.prank(bob);
        token.approve(address(vault), 0);
        (uint8 v, bytes32 r, bytes32 s) =
            vm.sign(keyOf[bob], token.permitDigest(bob, address(vault), 5 * ONE, T0 + 1 days));
        _wholeOrNothing(alice, abi.encodeCall(Vault.deposit, (5 * ONE, address(0))));
        _wholeOrNothing(bob, abi.encodeCall(Vault.depositWithPermit, (5 * ONE, address(0), T0 + 1 days, v, r, s)));
        _wholeOrNothing(alice, abi.encodeCall(Vault.withdraw, (5 * ONE, address(0))));
        _wholeOrNothing(treasury, abi.encodeCall(Vault.takeCredit, ()));
    }
}
