// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {KitTest} from "./kit/Kit.sol";
import {PlainToken, PermitToken} from "./kit/HostileTokens.sol";
import {Reference} from "./kit/Reference.sol";
import {MockFeed} from "./mocks/MockFeed.sol";
import {MockYieldSource} from "./mocks/MockYieldSource.sol";
import {Vault} from "../src/Vault.sol";
import {IERC20, IYieldSource} from "../src/Interfaces.sol";

/**
 * @title  VaultRule - The Two Rules of a Harvest, Restated From the Vault's Specification
 * @notice What a test expects of a yield is worked out here, with the kit's own arithmetic. The suites and the
 *         campaign's handler share these two bodies; none of them reads the figure back from the vault.
 */
library VaultRule {
    /// @dev The seconds over which a harvest's yield is released to the shares.
    uint256 internal constant RELEASE = 1 hours;

    /// @dev The holders' part of a yield: the yield less the fee, which is rounded up.
    function kept(uint256 gained, uint256 fee) internal pure returns (uint256) {
        return gained - Reference.mulDivUp(gained, fee, 1e18);
    }

    /// @dev The part of a harvest's `kept_` that is still locked `elapsed` seconds after it: a straight line from all
    ///      of it to nothing. It rounds up for a withdrawal and down for a deposit.
    function locked(uint256 kept_, uint256 elapsed, bool up) internal pure returns (uint256) {
        if (elapsed >= RELEASE) return 0;
        uint256 left = RELEASE - elapsed;
        return up ? Reference.mulDivUp(kept_, left, RELEASE) : Reference.mulDivDown(kept_, left, RELEASE);
    }
}

/**
 * @title  VaultWorld - One Deployment, Shared by Every Suite of the Vault
 * @notice A token with 6 decimals and signed approvals, a feed that prices it at $2.00 (8 decimals), a yield source,
 *         and the vault: a fee of 10%, no cap, deposits open. The four users hold a million tokens each and approved
 *         the vault; the keeper and the stranger hold nothing.
 */
abstract contract VaultWorld is KitTest {
    uint8 internal constant DEC = 6;
    /// @dev One whole token.
    uint256 internal constant ONE = 1e6;
    /// @dev What each user holds at the start.
    uint256 internal constant WEALTH = 1_000_000 * ONE;
    /// @dev The vault's own constants, restated from its specification.
    uint256 internal constant DEAD_SHARES = 1_000;
    uint64 internal constant FEE = 0.1e18;
    /// @dev The seconds over which a harvest's yield is released to the shares, and the least between two harvests.
    uint256 internal constant RELEASE = VaultRule.RELEASE;
    /// @dev $2.00 with the feed's 8 decimals.
    int256 internal constant PRICE = 2e8;
    /// @dev The clock at the start of every test.
    uint256 internal constant T0 = 1_800_000_000;

    address internal treasury;
    PermitToken internal token;
    MockFeed internal feed;
    MockYieldSource internal source;
    Vault internal vault;

    function setUp() public virtual {
        vm.warp(T0);
        treasury = _actor("treasury");
        token = new PermitToken("Dollar", DEC);
        feed = new MockFeed(PRICE);
        (vault, source) = _vaultOf(token);
        vm.label(address(token), "token");
        vm.label(address(feed), "feed");
        vm.label(address(source), "source");
        vm.label(address(vault), "vault");
        _fund(token, vault);
    }

    /// @dev A vault of any token of the kit, set up as the main one, with a yield source of its own.
    function _vaultOf(PlainToken token_) internal returns (Vault vault_, MockYieldSource source_) {
        source_ = new MockYieldSource(token_);
        vm.startPrank(owner);
        vault_ = new Vault(IERC20(address(token_)), feed, treasury);
        vault_.setSettings(FEE, treasury, 0, false, source_);
        vm.stopPrank();
    }

    /// @dev Give the four users their tokens and approve the vault for all of them.
    function _fund(PlainToken token_, Vault vault_) internal {
        address[4] memory users = [alice, bob, carol, attacker];
        for (uint256 i; i < users.length; ++i) _fundOne(token_, vault_, users[i]);
    }

    /// @dev Give one account its tokens and approve the vault for all of them.
    function _fundOne(PlainToken token_, Vault vault_, address who) internal {
        token_.mint(who, WEALTH);
        vm.prank(who);
        // A low-level call: some of the kit's tokens answer nothing
        (bool ok,) = address(token_).call(abi.encodeCall(PlainToken.approve, (address(vault_), type(uint256).max)));
        assertTrue(ok, "world: the approval lands");
    }

    /// @dev Write the vault's settings with the usual fee and treasury.
    function _settings(uint256 capUsd, bool paused, IYieldSource source_) internal {
        vm.prank(owner);
        vault.setSettings(FEE, treasury, capUsd, paused, source_);
    }

    /// @dev Deposit as `who`, for itself.
    function _deposit(address who, uint256 assets) internal returns (uint256 shares) {
        vm.prank(who);
        shares = vault.deposit(assets, address(0));
    }

    /// @dev Withdraw as `who`, to itself.
    function _withdraw(address who, uint256 shares) internal returns (uint256 assets) {
        vm.prank(who);
        assets = vault.withdraw(shares, address(0));
    }

    /// @dev Have the source earn `amount` and the keeper press `harvest`.
    function _harvest(uint256 amount) internal returns (uint256 gained) {
        source.setReady(amount);
        vm.prank(keeper);
        gained = vault.harvest();
    }

    /// @dev The same, and the hour passes in which the holders' part of the yield is released to the shares.
    function _harvestReleased(uint256 amount) internal returns (uint256 gained) {
        gained = _harvest(amount);
        vm.warp(vm.getBlockTimestamp() + RELEASE);
    }

    /// @dev The holders' part of a yield at the world's fee.
    function _kept(uint256 gained) internal pure returns (uint256 kept) {
        kept = VaultRule.kept(gained, FEE);
    }

    /// @dev The part of a harvest's `kept` that is still locked `elapsed` seconds after it.
    function _lockedAt(uint256 kept, uint256 elapsed, bool up) internal pure returns (uint256 locked) {
        locked = VaultRule.locked(kept, elapsed, up);
    }

    /// @dev Everything a refused call must leave as it was, in one word.
    function _books() internal view returns (bytes32 digest) {
        digest = _booksOf(vault, token);
    }

    /// @dev The same for any vault: every total, and the shares, credits and balances of everyone involved.
    function _booksOf(Vault vault_, PlainToken token_) internal view returns (bytes32 digest) {
        address[6] memory who = [alice, bob, attacker, keeper, treasury, address(vault_)];
        digest = keccak256(
            abi.encode(vault_.totalShares(), vault_.totalAssets(), vault_.lockedYield(), vault_.lastHarvest())
        );
        for (uint256 i; i < who.length; ++i) {
            digest = keccak256(
                abi.encode(digest, vault_.sharesOf(who[i]), vault_.creditOf(who[i]), token_.balanceOf(who[i]))
            );
        }
    }
}
