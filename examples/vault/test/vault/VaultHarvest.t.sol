// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Vm} from "forge-std/Vm.sol";
import {VaultWorld} from "../VaultWorld.sol";
import {SourceDown} from "../mocks/MockYieldSource.sol";
import {Reference} from "../kit/Reference.sol";
import {Forwarder} from "../kit/HostileActors.sol";
import {Vault} from "../../src/Vault.sol";
import {IYieldSource} from "../../src/Interfaces.sol";
import {BadInput, BadState} from "../../src/Errors.sol";

/**
 * @title  VaultHarvest - VH1-VH23: how yield is split and released, who may press `harvest`, and a broken source
 * @notice The split is worked by hand: the fee is a tenth of the yield rounded up, the presser's part is a tenth of
 *         the fee rounded down, the treasury gets the rest of the fee and the holders the rest of the yield. The
 *         holders' part is booked at once and released to the shares in a straight line over the next hour. The
 *         refusal `Reentrancy` needs a hostile source (family VX).
 */
/// @dev A yield source that reads the vault from inside its own call, as a contract that prices the shares could.
contract ReadingSource is IYieldSource {
    Vault internal immutable vault;
    uint256 internal immutable shares;
    uint256 public liveSeen;
    uint256 public previewSeen;
    bool public asked;

    constructor(Vault vault_, uint256 shares_) {
        vault = vault_;
        shares = shares_;
    }

    function harvest() external {
        liveSeen = vault.liveAssets();
        previewSeen = vault.previewWithdraw(shares);
        asked = true;
    }
}

contract VaultHarvestTest is VaultWorld {
    // ═══════════════════════════════════════════════════════════════════════════════
    // THE SPLIT
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VH1: a harvest shares the yield between the holders, the treasury and whoever pressed it.
    function test_VH1_theYieldIsSplitAsWritten() public {
        _deposit(alice, 1_000 * ONE);
        source.setReady(100 * ONE);
        vm.expectEmit(address(vault));
        emit Vault.Credited(keeper, ONE, ONE);
        vm.expectEmit(address(vault));
        emit Vault.Credited(treasury, 9 * ONE, 9 * ONE);
        vm.expectEmit(address(vault));
        emit Vault.Harvested(keeper, 100 * ONE, 10 * ONE);
        vm.prank(keeper);
        uint256 gained = vault.harvest();

        assertEq(gained, 100 * ONE, "VH1: the yield that arrived");
        assertEq(vault.totalAssets(), 1_090 * ONE, "VH1: the holders get nine tenths");
        assertEq(vault.lockedYield(), 90 * ONE, "VH1: all of it still to be released");
        assertEq(vault.creditOf(keeper), ONE, "VH1: the presser gets a tenth of the fee");
        assertEq(vault.creditOf(treasury), 9 * ONE, "VH1: the treasury gets the rest of the fee");
        assertEq(token.balanceOf(address(vault)), 1_100 * ONE, "VH1: every unit is in the vault");
        assertEq(vault.lastHarvest(), T0, "VH1: the time is written");
    }

    /// @notice VH2: the fee rounds up and the presser's part rounds down, so one unit of yield is all treasury.
    function test_VH2_theRoundingGoesToTheTreasury() public {
        _deposit(alice, 1_000 * ONE);
        _harvest(1);
        assertEq(vault.creditOf(treasury), 1, "VH2: the fee on one unit is one unit");
        assertEq(vault.creditOf(keeper), 0, "VH2: a tenth of it is no unit");
        assertEq(vault.totalAssets(), 1_000 * ONE, "VH2: the holders get what is left, nothing");
    }

    /// @dev The body VH3 and VH4 share: every unit of a yield lands in exactly one place, by the rule.
    function _split(uint256 gain, uint64 fee, string memory id) internal {
        _deposit(alice, 1_000 * ONE);
        vm.prank(owner);
        vault.setSettings(fee, treasury, 0, false, source);
        uint256 before = vault.totalAssets();
        _harvest(gain);
        uint256 feeTaken = Reference.mulDivUp(gain, fee, 1e18);
        uint256 toPresser = Reference.mulDivDown(feeTaken, 0.1e18, 1e18);
        assertEq(vault.creditOf(keeper), toPresser, _idMsg(id, "the presser's part"));
        assertEq(vault.creditOf(treasury), feeTaken - toPresser, _idMsg(id, "the treasury's part"));
        assertEq(vault.totalAssets() - before, gain - feeTaken, _idMsg(id, "the holders' part"));
    }

    /// @notice VH3: any yield under any fee the owner may set is split by the rule, to the unit.
    function testFuzz_VH3_everyUnitOfYieldLandsInOnePlace(uint256 gain, uint256 fee) public {
        // One time in four a yield so small that every part of it is rounded
        gain = gain % 4 == 0 ? _dust(gain >> 2) : _bound(gain, 0, 100_000_000 * ONE);
        _split(gain, uint64(_bound(fee, 0, 0.2e18)), "VH3");
    }

    /// @notice VH4: the split at a point worked by hand (the control of VH3).
    function test_VH4_theSplitAtAPointWorkedByHand() public {
        // 1,234,567 at 12.5%: 154,320.875 rounds up to 154,321, a tenth of it down to 15,432
        _split(1_234_567, 0.125e18, "VH4");
        assertEq(vault.creditOf(keeper), 15_432, "VH4: the presser's part, by hand");
        assertEq(vault.creditOf(treasury), 138_889, "VH4: the treasury's part, by hand");
        assertEq(vault.totalAssets(), 1_000 * ONE + 1_080_246, "VH4: the holders' part, by hand");
    }

    /// @notice VH21: a credit added to one that waits is announced with its amount and with the whole credit.
    function test_VH21_aSecondCreditIsAnnouncedWithTheWholeCredit() public {
        _deposit(alice, 1_000 * ONE);
        _harvestReleased(100 * ONE);
        assertEq(vault.creditOf(keeper), ONE, "VH21: control, the first credit waits");
        source.setReady(200 * ONE);
        vm.expectEmit(address(vault));
        emit Vault.Credited(keeper, 2 * ONE, 3 * ONE);
        vm.expectEmit(address(vault));
        emit Vault.Credited(treasury, 18 * ONE, 27 * ONE);
        vm.prank(keeper);
        vault.harvest();
        assertEq(vault.creditOf(keeper), 3 * ONE, "VH21: the credit announced is the credit booked");
        assertEq(vault.creditOf(treasury), 27 * ONE, "VH21: the treasury's too");
    }

    /// @dev How many credits the last recorded calls announced.
    function _creditsAnnounced() internal returns (uint256 times) {
        Vm.Log[] memory logs = vm.getRecordedLogs();
        for (uint256 i; i < logs.length; ++i) {
            if (logs[i].emitter == address(vault) && logs[i].topics[0] == Vault.Credited.selector) ++times;
        }
    }

    /// @notice VH22: a payee whose part of a yield is nothing is announced no credit.
    function test_VH22_aCreditOfNothingIsNotAnnounced() public {
        _deposit(alice, 1_000 * ONE);
        vm.recordLogs();
        _harvest(0);
        assertEq(_creditsAnnounced(), 0, "VH22: no yield, no credit");
        vm.warp(T0 + RELEASE);
        _harvest(1);
        assertEq(_creditsAnnounced(), 1, "VH22: of one unit the treasury has all and the presser nothing");
        vm.warp(T0 + 2 * RELEASE);
        _harvest(100 * ONE);
        assertEq(_creditsAnnounced(), 2, "VH22: control, both are announced when both have a part");
    }

    /// @notice VH5: tokens somebody sent to the vault are not counted as yield.
    function test_VH5_aDonationIsNotYield() public {
        _deposit(alice, 1_000 * ONE);
        // Control: the same harvest without the donation
        uint256 id = _snap();
        uint256 alone = _harvest(100 * ONE);
        _back(id);
        vm.prank(attacker);
        token.transfer(address(vault), 50_000 * ONE);
        assertEq(_harvest(100 * ONE), alone, "VH5: the same yield with 50,000 tokens donated");
        assertEq(alone, 100 * ONE, "VH5: control, the yield the source sent");
        assertEq(vault.totalAssets(), 1_090 * ONE, "VH5: the donation is in no book");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // WHO AND WHEN
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VH6: anyone may press a harvest, and whoever presses is credited the same part.
    function test_VH6_anyoneMayPress() public {
        _deposit(alice, 1_000 * ONE);
        address[] memory all = _actors();
        for (uint256 i; i < all.length; ++i) {
            uint256 id = _snap();
            source.setReady(100 * ONE);
            vm.prank(all[i]);
            vault.harvest();
            assertEq(vault.creditOf(all[i]), ONE, "VH6: a tenth of the fee");
            _back(id);
        }
    }

    /// @notice VH7: a second harvest is refused `BadState` until one hour has passed, and lands at that second.
    function test_VH7_theGateOpensAtItsExactSecond() public {
        _deposit(alice, 1_000 * ONE);
        _harvest(100 * ONE);
        source.setReady(100 * ONE);
        vm.warp(T0 + 1 hours - 1);
        bytes32 before = _books();
        _expectTyped(BadState.selector, address(vault));
        vm.prank(keeper);
        vault.harvest();
        assertEq(_books(), before, "VH7: nothing moved a second early");
        vm.warp(T0 + 1 hours);
        vm.prank(keeper);
        assertEq(vault.harvest(), 100 * ONE, "VH7: control, it lands at the hour");
    }

    /// @notice VH8: a press while there is no yield lands, takes the hour, and costs the holders no yield.
    function test_VH8_anEmptyPressDelaysAndLosesNothing() public {
        _deposit(alice, 1_000 * ONE);
        // Control: the yield of the hour harvested at its end, with no press before it
        uint256 id = _snap();
        vm.warp(T0 + 1 hours);
        _harvest(100 * ONE);
        uint256 alone = vault.totalAssets();
        _back(id);

        vm.prank(attacker);
        assertEq(vault.harvest(), 0, "VH8: the empty press lands");
        assertEq(vault.creditOf(attacker), 0, "VH8: and earns nothing");
        vm.warp(T0 + 1 hours);
        _harvest(100 * ONE);
        assertEq(alone, 1_090 * ONE, "VH8: control, the holders have the yield");
        assertEq(vault.totalAssets(), alone, "VH8: an hour later the holders have the same yield");
    }

    /// @notice VH9: without a yield source a harvest is refused `BadState`.
    function test_VH9_withNoSourceThereIsNothingToPress() public {
        _settings(0, false, IYieldSource(address(0)));
        bytes32 before = _books();
        _expectTyped(BadState.selector, address(vault));
        vm.prank(keeper);
        vault.harvest();
        assertEq(_books(), before, "VH9: nothing moved");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // A SOURCE THAT FAILS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VH10: a source that reverts stops the harvest with its own error, and the hour is not taken.
    function test_VH10_aFailedHarvestCanBePressedAgainAtOnce() public {
        _deposit(alice, 1_000 * ONE);
        source.setReady(100 * ONE);
        source.setDown(true);
        bytes32 before = _books();
        _expectTyped(SourceDown.selector, address(source));
        vm.prank(keeper);
        vault.harvest();
        assertEq(_books(), before, "VH10: nothing moved and no time was written");
        // Control: in the same second, once the source answers, the same press lands
        source.setDown(false);
        vm.prank(keeper);
        assertEq(vault.harvest(), 100 * ONE, "VH10: control, the same press lands");
    }

    /// @notice VH11: a source that reverts stops neither deposits nor withdrawals nor credits.
    function test_VH11_aDeadSourceStopsNothingElse() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        _harvestReleased(100 * ONE);
        source.setDown(true);
        assertGt(_deposit(bob, ONE), 0, "VH11: a deposit lands");
        assertGt(_withdraw(alice, shares), 1_000 * ONE, "VH11: a withdrawal pays the yield of before");
        vm.prank(treasury);
        assertEq(vault.takeCredit(), 9 * ONE, "VH11: a credit is paid");
    }

    /// @notice VH12: yield that arrives before the first deposit goes to the first holder, less the dead part.
    function test_VH12_yieldBeforeTheFirstDepositGoesToTheFirstHolder() public {
        _harvest(100 * ONE);
        assertEq(vault.totalAssets(), 90 * ONE, "VH12: booked with no share in the vault");
        uint256 shares = _deposit(alice, 1_000 * ONE);
        assertEq(shares, 1_000 * ONE - DEAD_SHARES, "VH12: one share a unit all the same");
        vm.warp(T0 + RELEASE);
        // The dead shares keep their millionth part of 1,090, rounded up
        assertEq(_withdraw(alice, shares), 1_090 * ONE - 1_090, "VH12: the first holder is paid all but the dead part");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE RELEASE OF THE YIELD
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VH13: a deposit around a harvest takes nothing of the yield its holders earned.
    function test_VH13_aDepositAroundTheHarvestTakesNoYield() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        source.setReady(100 * ONE);
        // CONTROL: the same harvest with nobody around it
        uint256 id = _snap();
        vm.prank(keeper);
        vault.harvest();
        vm.warp(T0 + 1 hours);
        uint256 alone = _withdraw(alice, shares);
        _back(id);
        assertGt(alone, 1_000 * ONE, "VH13: control, the holder is paid yield");

        Forwarder wallet = new Forwarder();
        _fundOne(token, vault, address(wallet));
        Forwarder.Step[] memory steps = new Forwarder.Step[](3);
        steps[0] = Forwarder.Step(address(vault), 0, abi.encodeCall(Vault.deposit, (WEALTH, address(0))));
        steps[1] = Forwarder.Step(address(vault), 0, abi.encodeCall(Vault.harvest, ()));
        steps[2] = Forwarder.Step(address(vault), 0, abi.encodeCall(Vault.withdraw, (WEALTH, address(0))));
        // A fix may refuse a step: the whole transaction is then undone, and the keeper harvests as in the control
        try wallet.batch(steps) {}
        catch {
            vm.prank(keeper);
            vault.harvest();
        }
        vm.warp(T0 + 1 hours);
        // One unit: the attacker's deposit and withdrawal are each rounded once
        assertGe(_withdraw(alice, shares) + 1, alone, "VH13: the holder is paid what it is paid without them");
    }

    /// @notice VH14: nothing is released at the harvest, one 3,600th of the yield each second, all after an hour.
    function test_VH14_theYieldIsReleasedSecondBySecond() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        assertEq(vault.liveAssets(), 1_000 * ONE, "VH14: before the harvest");
        _harvest(100 * ONE);
        // 90 tokens over 3,600 seconds: 25,000 units a second
        uint256[2][9] memory points = [
            [uint256(0), 1_000_000_000],
            [uint256(1), 1_000_025_000],
            [uint256(1_799), 1_044_975_000],
            [uint256(1_800), 1_045_000_000],
            [uint256(1_801), 1_045_025_000],
            [uint256(3_599), 1_089_975_000],
            [uint256(3_600), 1_090_000_000],
            [uint256(3_601), 1_090_000_000],
            [uint256(365 days), 1_090_000_000]
        ];
        for (uint256 i; i < points.length; ++i) {
            (uint256 elapsed, uint256 released) = (points[i][0], points[i][1]);
            string memory at = string.concat(vm.toString(elapsed), " seconds after the harvest");
            vm.warp(T0 + elapsed);
            assertEq(vault.liveAssets(), released, string.concat("VH14: the assets released ", at));
            // Alice's 999,999,000 of the 1,000,000,000 shares are paid what is released and no more
            uint256 owed = Reference.mulDivDown(999_999_000, released, 1_000_000_000);
            uint256 id = _snap();
            assertEq(_withdraw(alice, shares), owed, string.concat("VH14: a holder's payment ", at));
            _back(id);
        }
        assertEq(vault.totalAssets(), 1_090 * ONE, "VH14: all of it was booked from the start");
    }

    /// @notice VH15: a holder who comes during a release earns its part of what is released after it came, no more.
    function test_VH15_aDepositorEarnsOnlyWhatIsReleasedAfterItCame() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        _harvest(100 * ONE);
        // Control: what Alice is paid with nobody beside her
        uint256 id = _snap();
        vm.warp(T0 + RELEASE);
        assertEq(_withdraw(alice, shares), 1_089_998_910, "VH15: control, she earns all 90 but the dead part");
        _back(id);
        // Half of the 90 is released: 1,045 tokens behind 1,000,000,000 shares, and Bob buys as many with 1,045
        vm.warp(T0 + RELEASE / 2);
        uint256 bobs = _deposit(bob, 1_045 * ONE);
        assertEq(bobs, 1_000_000_000, "VH15: at the price of the moment");
        assertEq(vault.previewWithdraw(bobs), 1_045 * ONE, "VH15: nothing is earned in the second it came");
        vm.warp(T0 + RELEASE);
        assertEq(_withdraw(bob, bobs), 1_067_500_000, "VH15: it earns half of the 45 released after it came");
        // 1,000 and 45 and 22.5, less the dead shares' millionth part
        assertEq(_withdraw(alice, shares), 1_067_498_932, "VH15: the 45 of before it are Alice's");
    }

    /// @notice VH16: a holder who leaves during a release leaves its part of the rest to the holders who stay.
    function test_VH16_aHolderWhoLeavesEarlyLeavesTheRestToTheOthers() public {
        uint256 alices = _deposit(alice, 1_000 * ONE);
        uint256 bobs = _deposit(bob, 1_000 * ONE);
        _harvest(100 * ONE);
        // Control: both stay for the hour and share the 90 in two halves
        uint256 id = _snap();
        vm.warp(T0 + RELEASE);
        assertEq(_withdraw(bob, bobs), 1_045 * ONE, "VH16: control, half of the 90 to who stays");
        _back(id);
        vm.warp(T0 + RELEASE / 2);
        assertEq(_withdraw(bob, bobs), 1_022_500_000, "VH16: half of the 45 released so far");
        vm.warp(T0 + RELEASE);
        // 22.5 of the first half and all 45 of the second, less the dead shares' millionth part
        assertEq(_withdraw(alice, alices), 1_067_498_932, "VH16: the holder who stays gets the rest");
    }

    /// @dev The body VH17 and VH18 share: at any second, the released assets are the ones booked less the locked part
    ///      of the yield, rounded up, all of it worked out from what the test did.
    function _released(uint256 gain, uint256 elapsed, string memory id) internal returns (uint256 live) {
        _deposit(alice, 1_000 * ONE);
        _harvest(gain);
        vm.warp(T0 + elapsed);
        live = vault.liveAssets();
        uint256 booked = 1_000 * ONE + _kept(gain);
        assertEq(vault.totalAssets(), booked, _idMsg(id, "all of the yield is booked"));
        assertEq(live, booked - _lockedAt(_kept(gain), elapsed, true), _idMsg(id, "less the part still locked"));
        vm.warp(T0 + elapsed + 1);
        assertGe(vault.liveAssets(), live, _idMsg(id, "and a second later never less"));
    }

    /// @notice VH17: at every second the released assets are what is booked less the locked part of the last yield.
    function testFuzz_VH17_theReleaseIsAStraightLine(uint256 gain, uint256 elapsed) public {
        gain = gain % 4 == 0 ? _dust(gain >> 2) : _bound(gain, 0, 100_000_000 * ONE);
        _released(gain, _bound(elapsed, 0, RELEASE + 1), "VH17");
    }

    /// @notice VH18: the released assets at a point worked by hand (the control of VH17).
    function test_VH18_theReleaseAtAPointWorkedByHand() public {
        // 1,000,003 of yield, 100,001 of it the fee: 900,002 x 2,366 / 3,600 = 591,501.3... are locked, 591,502
        uint256 live = _released(1_000_003, 1_234, "VH18");
        assertEq(live, 1_000_308_500, "VH18: the figure worked by hand");
    }

    /// @notice VH19: the next harvest finds the last one released in full, and locks its own yield only.
    function test_VH19_eachHarvestLocksItsOwnYieldOnly() public {
        _deposit(alice, 1_000 * ONE);
        _harvestReleased(100 * ONE);
        assertEq(vault.liveAssets(), 1_090 * ONE, "VH19: the first yield is released");
        _harvest(200 * ONE);
        assertEq(vault.liveAssets(), 1_090 * ONE, "VH19: the second harvest takes none of it back");
        vm.warp(T0 + RELEASE + RELEASE / 2);
        assertEq(vault.liveAssets(), 1_180 * ONE, "VH19: half of the second's 180");
        vm.warp(T0 + 2 * RELEASE);
        _harvest(0);
        assertEq(vault.liveAssets(), 1_270 * ONE, "VH19: a harvest with no yield locks nothing");
        assertEq(vault.lockedYield(), 0, "VH19: nothing at all");
    }

    /// @notice VH23: a read made while the yield source runs inside a harvest answers what it answered before it.
    function test_VH23_aReadFromInsideAHarvestAnswersAsBeforeIt() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        _harvestReleased(100 * ONE);
        assertEq(vault.lockedYield(), 90 * ONE, "VH23: control, the first harvest's 90 are still written as its yield");
        ReadingSource reader = new ReadingSource(vault, shares);
        _settings(0, false, reader);
        uint256 live = vault.liveAssets();
        uint256 preview = vault.previewWithdraw(shares);
        assertEq(live, 1_090 * ONE, "VH23: control, the first yield is released before the second harvest");

        vm.prank(keeper);
        vault.harvest();
        assertTrue(reader.asked(), "VH23: control, the source ran inside the harvest");
        assertEq(reader.liveSeen(), live, "VH23: what the shares are worth, read from inside the harvest");
        assertEq(reader.previewSeen(), preview, "VH23: what a withdrawal would pay, read from inside the harvest");
    }

    /// @notice VH20: yield not released when the last holder leaves stays behind the dead shares for good.
    function test_VH20_theLastHolderLeavesTheUnreleasedYieldBehind() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        _harvest(100 * ONE);
        // Control: she stays the hour, and all of the 90 is hers but the dead shares' millionth part
        uint256 id = _snap();
        vm.warp(T0 + RELEASE);
        assertEq(_withdraw(alice, shares), 1_089_998_910, "VH20: control, paid with the yield after the hour");
        _back(id);

        assertEq(_withdraw(alice, shares), 999_999_000, "VH20: paid without the yield in the second of the harvest");
        assertEq(vault.totalShares(), DEAD_SHARES, "VH20: only the dead shares are left");
        assertEq(vault.totalAssets(), 90_001_000, "VH20: the 90 of yield are booked behind them");
        vm.warp(T0 + RELEASE);
        assertEq(vault.liveAssets(), 90_001_000, "VH20: an hour later they are released to nobody alive");

        // One share now stands for 90,001 units: less than that buys none, and the vault refuses it
        uint256 again = _snap();
        _expectTyped(BadInput.selector, address(vault));
        _deposit(bob, 90_000);
        assertEq(_deposit(bob, 90_001), 1, "VH20: the smallest deposit the vault takes");
        _back(again);
        // The next holder cannot take the yield: it is worth a little less than it paid, never more
        assertEq(_deposit(bob, 100 * ONE), 1_111, "VH20: 100 tokens buy 1,111 shares");
        assertEq(vault.previewWithdraw(1_111), 99_995_789, "VH20: worth 4,211 units less, by the rounding");
        // And the dead shares, 1,000 of 2,111 now, take their part of the next 90 too
        _harvestReleased(100 * ONE);
        assertEq(_withdraw(bob, 1_111), 147_361_966, "VH20: the next holder earns 1,111 parts of 2,111");
    }
}
