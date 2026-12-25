// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {VaultWorld} from "../VaultWorld.sol";
import {PlainToken} from "../kit/HostileTokens.sol";
import {Vault} from "../../src/Vault.sol";
import {IERC20, IPriceFeed, IYieldSource} from "../../src/Interfaces.sol";
import {Unauthorized, BadInput, BadAsset} from "../../src/Errors.sol";

/**
 * @title  VaultOwner - VO1-VO15: what the owner may do, what nobody else may, and what not even the owner can
 * @notice Every owner entry point is called by every actor. The limits of the owner's power are measured on what a
 *         holder is paid, against the same withdrawal with the settings untouched. The creation's own refusals are
 *         here too.
 */
contract VaultOwnerTest is VaultWorld {
    /// @dev Everybody who is not the owner: the other actors, the treasury, and the contracts around the vault.
    function _others() internal view returns (address[] memory all) {
        address[] memory named = _actors();
        all = new address[](named.length + 3);
        uint256 n;
        for (uint256 i; i < named.length; ++i) if (named[i] != owner) all[n++] = named[i];
        (all[n++], all[n++], all[n++], all[n]) = (treasury, address(vault), address(source), address(token));
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // WHO
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VO1: every owner entry point refuses everybody but the owner, `Unauthorized`.
    function test_VO1_onlyTheOwnerActsAsTheOwner() public {
        bytes[3] memory entries = [
            abi.encodeCall(Vault.setSettings, (FEE, treasury, 0, true, source)),
            abi.encodeCall(Vault.offerOwnership, (attacker)),
            abi.encodeCall(Vault.renounceOwnership, ())
        ];
        address[] memory others = _others();
        for (uint256 e; e < entries.length; ++e) {
            for (uint256 i; i < others.length; ++i) {
                vm.prank(others[i]);
                (bool ok, bytes memory answer) = address(vault).call(entries[e]);
                assertFalse(ok, "VO1: refused");
                assertEq(answer, abi.encodePacked(Unauthorized.selector), "VO1: with the vault's own error");
            }
            // Control: the owner's same call lands
            uint256 id = _snap();
            vm.prank(owner);
            (bool landed,) = address(vault).call(entries[e]);
            assertTrue(landed, "VO1: control, the owner's call lands");
            _back(id);
        }
        assertEq(vault.owner(), owner, "VO1: the owner is the same");
        assertFalse(vault.depositsPaused(), "VO1: and so are the settings");
    }

    /// @notice VO2: the owner is whoever created the vault, and the vault starts open, with no fee, cap or source.
    function test_VO2_theCreatorOwnsAnOpenVault() public {
        vm.prank(carol);
        Vault v = new Vault(IERC20(address(token)), feed, treasury);
        assertEq(v.owner(), carol, "VO2: the creator is the owner");
        assertEq(v.treasury(), treasury, "VO2: the treasury named");
        assertEq(v.fee(), 0, "VO2: no fee");
        assertEq(v.capUsd(), 0, "VO2: no cap");
        assertFalse(v.depositsPaused(), "VO2: deposits open");
        assertEq(address(v.yieldSource()), address(0), "VO2: no source");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE SETTINGS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VO3: the owner's settings are stored exactly as written.
    function test_VO3_theSettingsAreWrittenAsGiven() public {
        vm.expectEmit(address(vault));
        emit Vault.SettingsChanged(0.123456789e18, carol, 77e8, true, address(0));
        vm.prank(owner);
        vault.setSettings(0.123456789e18, carol, 77e8, true, IYieldSource(address(0)));
        assertEq(vault.fee(), 0.123456789e18, "VO3: the fee");
        assertEq(vault.treasury(), carol, "VO3: the treasury");
        assertEq(vault.capUsd(), 77e8, "VO3: the cap");
        assertTrue(vault.depositsPaused(), "VO3: deposits closed");
        assertEq(address(vault.yieldSource()), address(0), "VO3: no source");
    }

    /// @dev One refused writing of the settings by the owner.
    function _refusedSettings(uint64 fee, address treasury_, string memory id) internal {
        _expectTyped(BadInput.selector, address(vault));
        vm.prank(owner);
        vault.setSettings(fee, treasury_, 0, false, source);
        assertEq(vault.fee(), FEE, _idMsg(id, "the fee is what it was"));
        assertEq(vault.treasury(), treasury, _idMsg(id, "the treasury is what it was"));
    }

    /// @notice VO4: a fee above 20% is refused `BadInput`; exactly 20% is taken.
    function test_VO4_theFeeStopsAtAFifth() public {
        _refusedSettings(0.2e18 + 1, treasury, "VO4");
        vm.prank(owner);
        vault.setSettings(0.2e18, treasury, 0, false, source);
        assertEq(vault.fee(), 0.2e18, "VO4: control, the limit itself lands");
    }

    /// @notice VO5: a treasury of zero or of the vault itself is refused `BadInput`: neither can take a credit.
    function test_VO5_theTreasuryMustBeAbleToTakeItsCredit() public {
        _refusedSettings(FEE, address(0), "VO5");
        _refusedSettings(FEE, address(vault), "VO5");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE OWNERSHIP
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VO6: the ownership moves only when the account it was offered to accepts it.
    function test_VO6_theOwnershipMovesInTwoSteps() public {
        vm.prank(owner);
        vault.offerOwnership(carol);
        assertEq(vault.owner(), owner, "VO6: an offer moves nothing");
        _expectTyped(Unauthorized.selector, address(vault));
        vm.prank(carol);
        vault.setSettings(0, carol, 0, true, source);

        vm.expectEmit(address(vault));
        emit Vault.OwnerChanged(carol);
        vm.prank(carol);
        vault.acceptOwnership();
        assertEq(vault.owner(), carol, "VO6: accepted");
        assertEq(vault.pendingOwner(), address(0), "VO6: the offer is used up");
        _expectTyped(Unauthorized.selector, address(vault));
        vm.prank(owner);
        vault.setSettings(0, owner, 0, true, source);
        vm.prank(carol);
        vault.setSettings(0, carol, 0, false, source);
        assertEq(vault.treasury(), carol, "VO6: control, the next owner acts");
    }

    /// @notice VO7: nobody but the account it was offered to can accept the ownership, the owner included.
    function test_VO7_onlyTheAccountNamedAccepts() public {
        vm.prank(owner);
        vault.offerOwnership(carol);
        address[] memory all = _actors();
        for (uint256 i; i < all.length; ++i) {
            if (all[i] == carol) continue;
            _expectTyped(Unauthorized.selector, address(vault));
            vm.prank(all[i]);
            vault.acceptOwnership();
        }
        vm.prank(carol);
        vault.acceptOwnership();
        assertEq(vault.owner(), carol, "VO7: control, the account named accepts");
    }

    /// @notice VO8: an offer the owner withdrew cannot be accepted.
    function test_VO8_aWithdrawnOfferIsGone() public {
        vm.startPrank(owner);
        vault.offerOwnership(carol);
        vault.offerOwnership(address(0));
        vm.stopPrank();
        _expectTyped(Unauthorized.selector, address(vault));
        vm.prank(carol);
        vault.acceptOwnership();
        assertEq(vault.owner(), owner, "VO8: the owner stays");
    }

    /// @notice VO9: the vault itself is refused as the next owner, `BadInput`: it could never accept.
    function test_VO9_theVaultCannotOwnItself() public {
        _expectTyped(BadInput.selector, address(vault));
        vm.prank(owner);
        vault.offerOwnership(address(vault));
        assertEq(vault.pendingOwner(), address(0), "VO9: no offer stands");
    }

    /// @notice VO10: a renounced vault has no owner for good, an offer made before included.
    function test_VO10_aRenouncedVaultHasNoOwnerEver() public {
        vm.startPrank(owner);
        vault.offerOwnership(carol);
        vault.renounceOwnership();
        vm.stopPrank();
        assertEq(vault.owner(), address(0), "VO10: nobody owns it");
        _expectTyped(Unauthorized.selector, address(vault));
        vm.prank(carol);
        vault.acceptOwnership();
        _expectTyped(Unauthorized.selector, address(vault));
        vm.prank(owner);
        vault.offerOwnership(owner);
        assertGt(_withdraw(alice, _deposit(alice, ONE)), 0, "VO10: control, the vault works on without one");
    }

    /// @notice VO15: giving the ownership up is announced with the zero address as the owner.
    function test_VO15_aRenouncedOwnershipIsAnnounced() public {
        // Control: a stranger's call is refused and changes no owner, so the event below is the owner's own
        _expectTyped(Unauthorized.selector, address(vault));
        vm.prank(attacker);
        vault.renounceOwnership();
        assertEq(vault.owner(), owner, "VO15: control, the owner is still there");

        vm.expectEmit(address(vault));
        emit Vault.OwnerChanged(address(0));
        vm.prank(owner);
        vault.renounceOwnership();
        assertEq(vault.owner(), address(0), "VO15: the owner announced is the owner booked");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // WHAT THE OWNER CANNOT DO
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VO11: the worst settings the owner can write take nothing a holder already has.
    function test_VO11_noSettingTakesWhatAHolderHas() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        _harvestReleased(100 * ONE);
        // Control: what Alice is paid with the settings untouched
        uint256 id = _snap();
        uint256 untouched = _withdraw(alice, shares);
        _back(id);
        vm.prank(owner);
        vault.setSettings(0.2e18, owner, 1, true, IYieldSource(address(0xdead)));
        assertEq(_withdraw(alice, shares), untouched, "VO11: the same payment under the worst settings");
        assertGt(untouched, 1_000 * ONE, "VO11: control, the payment holds yield");
    }

    /// @notice VO12: a fee the owner raises applies to the yield of later harvests, not to yield already shared.
    function test_VO12_aHigherFeeReachesOnlyLaterYield() public {
        _deposit(alice, 1_000 * ONE);
        _harvest(100 * ONE);
        vm.prank(owner);
        vault.setSettings(0.2e18, treasury, 0, false, source);
        assertEq(vault.totalAssets(), 1_090 * ONE, "VO12: yield already shared stays shared");
        vm.warp(T0 + 1 hours);
        assertEq(vault.liveAssets(), 1_090 * ONE, "VO12: and is released whole");
        _harvest(100 * ONE);
        assertEq(vault.totalAssets(), 1_170 * ONE, "VO12: the next yield pays the higher fee");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE CREATION
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VO13: a vault is not created without an asset, a feed or a treasury that can take a credit.
    function test_VO13_theCreationRefusesMissingAddresses() public {
        IERC20 asset = IERC20(address(token));
        _expectTyped(BadInput.selector);
        new Vault(IERC20(address(0)), feed, treasury);
        _expectTyped(BadInput.selector);
        new Vault(asset, IPriceFeed(address(0)), treasury);
        _expectTyped(BadInput.selector);
        new Vault(asset, feed, address(0));
        // The address the next creation of this test gets: the vault itself as its own treasury
        address next = vm.computeCreateAddress(address(this), vm.getNonce(address(this)));
        _expectTyped(BadInput.selector);
        new Vault(asset, feed, next);
        assertEq(address(new Vault(asset, feed, treasury).asset()), address(token), "VO13: control, all three given");
    }

    /// @notice VO14: an asset is taken with 6 to 18 decimals and refused `BadAsset` outside them.
    function test_VO14_theAssetsDecimalsHaveLimits() public {
        PlainToken t = new PlainToken("Any", 5);
        IERC20 asset = IERC20(address(t));
        _expectTyped(BadAsset.selector);
        new Vault(asset, feed, treasury);
        t.setDecimals(19);
        _expectTyped(BadAsset.selector);
        new Vault(asset, feed, treasury);
        t.setDecimals(18);
        // $2.00 a token, whatever the decimals
        assertEq(new Vault(asset, feed, treasury).usdOf(_units(1, 18)), 2e8, "VO14: 18 decimals land and price right");
        t.setDecimals(6);
        assertEq(new Vault(asset, feed, treasury).usdOf(_units(1, 6)), 2e8, "VO14: 6 decimals land and price right");
    }
}
