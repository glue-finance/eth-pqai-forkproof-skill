// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {VaultWorld, VaultRule} from "../VaultWorld.sol";
import {MockFeed} from "../mocks/MockFeed.sol";
import {MockYieldSource} from "../mocks/MockYieldSource.sol";
import {PermitToken} from "../kit/HostileTokens.sol";
import {HandlerBase} from "../kit/HandlerBase.sol";
import {Reference} from "../kit/Reference.sol";
import {Vault} from "../../src/Vault.sol";
import {BadInput, BadState, NoFunds, Unauthorized} from "../../src/Errors.sol";

/**
 * @title  VaultHandler - The Actions of the Campaign
 * @notice Five accounts deposit, withdraw, press harvests, take credits and send tokens and coin straight to the vault,
 *         while its owner rewrites every setting (the fee, the treasury, the cap, the yield source, whether deposits are
 *         open), the feed's price moves, stops and goes old, and the ownership is offered, accepted and withdrawn. Giving
 *         the ownership up is left out: it would end the settings for the rest of the run (`VO10` holds it). Up to half
 *         an hour passes before a deposit and a withdrawal, so most of them meet a yield that is being released. The ghosts count only what landed, from
 *         the amounts the handler asked for or measured on the wallets. Before each call the handler says which error
 *         the vault must answer, or none, and what a deposit or a withdrawal must give; another answer is counted,
 *         and an invariant reads the count.
 */
contract VaultHandler is HandlerBase {
    Vault internal immutable vault;
    PermitToken internal immutable token;
    MockFeed internal immutable feed;
    /// @dev The two sources the owner picks from, and the one it named last.
    MockYieldSource[2] internal sources;
    MockYieldSource internal source;
    /// @dev Who owns the vault now, and whom the ownership is offered to.
    address internal vaultOwner;
    address internal offered;

    /// @notice What the holders paid in, and what withdrawals paid out to them.
    uint256 public paidIn;
    uint256 public paidOut;
    /// @notice The yield the source sent, the credits taken, and the tokens sent to the vault with no call.
    uint256 public yielded;
    uint256 public creditsTaken;
    uint256 public donated;
    /// @notice The holders' part of the last harvest's yield, and when it landed.
    uint256 public lastKept;
    uint256 public lastAt;
    /// @dev The fee the owner wrote last; the world opens with a tenth.
    uint256 internal feeWritten = 0.1e18;
    /// @dev The cap the owner wrote last, and the feed's price and its time as the handler wrote them.
    uint256 internal capWritten;
    uint256 internal priceWritten;
    uint256 internal pricedAt;
    /// @notice Actions after which a share was worth less than before them.
    uint256 public worseShares;
    /// @notice Deposits and withdrawals that gave another amount than the rule.
    uint256 public mispriced;
    /// @notice Calls the vault answered otherwise than the handler said it must.
    uint256 public surprises;

    constructor(Vault vault_, PermitToken token_, MockYieldSource source_, address owner_, address[] memory actors_)
        HandlerBase(actors_)
    {
        (vault, token, source, vaultOwner) = (vault_, token_, source_, owner_);
        sources = [source_, new MockYieldSource(token_)];
        feed = MockFeed(address(vault_.feed()));
        (priceWritten, pricedAt) = (uint256(feed.price()), feed.updatedAt());
    }

    /// @notice What the shares are worth now, worked out by the handler: what is booked, less the part of the last
    ///         yield that is still locked, rounded up for a withdrawal and down for a deposit.
    function released(bool up) public view returns (uint256 assets) {
        assets = vault.totalAssets() - VaultRule.locked(lastKept, vm.getBlockTimestamp() - lastAt, up);
    }

    /// @dev Compare what a share is worth before and after the action: assets1 / shares1 against assets0 / shares0.
    modifier priced() {
        (uint256 assets0, uint256 shares0) = (released(true), vault.totalShares());
        _;
        if (shares0 != 0 && released(true) * shares0 < assets0 * vault.totalShares()) ++worseShares;
    }

    /// @dev Make the call and compare its end with `expected`, zero meaning that it must land.
    function _expecting(bytes4 expected, bytes memory data) private returns (bool ok, bytes memory answer) {
        (ok, answer) = _try(address(vault), data);
        if (ok != (expected == bytes4(0)) || (!ok && bytes4(answer) != expected)) ++surprises;
    }

    /// @dev Whether the cap refuses `inside` tokens: the price is more than an hour old, or their value is above it.
    function _capRefuses(uint256 inside) private view returns (bool) {
        if (capWritten == 0) return false;
        if (vm.getBlockTimestamp() - pricedAt > 1 hours) return true;
        return Reference.mulDivDown(inside, priceWritten, 1e6) > capWritten;
    }

    /// @notice An actor deposits for itself or for another actor, one time in two through the signed entry point.
    function deposit(uint256 actorSeed, uint256 amount, uint256 receiverSeed, uint256 dt)
        external
        act("deposit", actorSeed)
        priced
    {
        _wait(dt, 30 minutes);
        uint256 held = token.balanceOf(actor);
        if (held == 0) return _skip();
        // One time in four an amount where rounding shows, otherwise anything up to the whole wallet
        amount = _bound(amount, 1, receiverSeed % 4 == 0 && held > 2_000 ? 2_000 : held);
        address receiver = actors[(receiverSeed >> 2) % actors.length];

        // The refusals, in the vault's own order
        bytes4 expected;
        uint256 shares = vault.totalShares();
        // The dead shares are taken from the first deposit; every other one is priced on what is released
        if (shares == 0) shares = amount > 1_000 ? amount - 1_000 : 0;
        else shares = Reference.mulDivDown(amount, shares, released(false));
        if (vault.depositsPaused() || _capRefuses(vault.totalAssets() + amount)) expected = BadState.selector;
        else if (shares == 0) expected = BadInput.selector;

        // A signature nobody made: the allowance pays, as in a plain deposit
        bytes memory data = amount % 2 == 0
            ? abi.encodeCall(Vault.deposit, (amount, receiver))
            : abi.encodeCall(Vault.depositWithPermit, (amount, receiver, block.timestamp, 27, 0, 0));
        (bool ok, bytes memory answer) = _expecting(expected, data);
        if (!ok) return;
        paidIn += amount;
        if (abi.decode(answer, (uint256)) != shares) ++mispriced;
    }

    /// @notice A holder withdraws any part of its shares, one time in four all of them. It is never refused.
    function withdraw(uint256 actorSeed, uint256 shares, uint256 dt) external act("withdraw", actorSeed) priced {
        _wait(dt, 30 minutes);
        uint256 held = vault.sharesOf(actor);
        if (held == 0) return _skip();
        shares = shares % 4 == 0 ? held : _bound(shares, 1, held);
        uint256 wallet = token.balanceOf(actor);
        uint256 owed = Reference.mulDivDown(shares, released(true), vault.totalShares());
        _expecting(bytes4(0), abi.encodeCall(Vault.withdraw, (shares, address(0))));
        uint256 paid = token.balanceOf(actor) - wallet;
        paidOut += paid;
        if (paid != owed) ++mispriced;
    }

    /// @notice An actor presses a harvest up to two hours later, with any yield up to 100,000 tokens ready.
    function harvest(uint256 actorSeed, uint256 gain, uint256 dt) external act("harvest", actorSeed) priced {
        _wait(dt, 2 hours);
        source.setReady(_bound(gain, 0, 100_000e6));
        bool early = vm.getBlockTimestamp() < uint256(vault.lastHarvest()) + 1 hours;
        uint256 held = token.balanceOf(address(vault));
        (bool ok,) = _expecting(early ? BadState.selector : bytes4(0), abi.encodeCall(Vault.harvest, ()));
        if (!ok) return;
        gain = token.balanceOf(address(vault)) - held;
        yielded += gain;
        (lastKept, lastAt) = (VaultRule.kept(gain, feeWritten), vm.getBlockTimestamp());
    }

    /// @notice An actor takes its credit, if it has one.
    function takeCredit(uint256 actorSeed) external act("takeCredit", actorSeed) priced {
        bytes4 expected = vault.creditOf(actor) == 0 ? NoFunds.selector : bytes4(0);
        uint256 wallet = token.balanceOf(actor);
        _expecting(expected, abi.encodeCall(Vault.takeCredit, ()));
        creditsTaken += token.balanceOf(actor) - wallet;
    }

    /// @notice An actor sends tokens to the vault with no call, and coin is forced into it.
    function donate(uint256 actorSeed, uint256 amount) external act("donate", actorSeed) priced {
        amount = _bound(amount, 0, token.balanceOf(actor) / 10);
        (bool ok,) = _try(address(token), abi.encodeCall(token.transfer, (address(vault), amount)));
        if (ok) donated += amount;
        vm.deal(address(vault), amount);
    }

    /// @notice The owner writes every setting: any fee it may, any actor as the treasury, one of the two sources, a
    ///         cap up to $20,000,000 one time in four and none otherwise, and deposits closed one time in eight.
    function settings(uint256 fee, uint256 pick, uint256 cap) external act("settings", 0) priced {
        vm.stopPrank();
        vm.startPrank(vaultOwner);
        uint64 written = uint64(_bound(fee, 0, 0.2e18));
        cap = pick % 4 == 1 ? _bound(cap, 1, 20_000_000e8) : 0;
        address treasury = actors[(pick >> 8) % actors.length];
        source = sources[(pick >> 1) % 2];
        _expecting(bytes4(0), abi.encodeCall(Vault.setSettings, (written, treasury, cap, pick % 8 == 2, source)));
        (feeWritten, capWritten) = (written, cap);
    }

    /// @notice The feed writes a price between $0.50 and $4.00: one time in four up to two hours old, otherwise of now.
    function price(uint256 value, uint256 age) external act("price", 0) priced {
        age = _bound(age, 0, 8 hours);
        (priceWritten, pricedAt) = (_bound(value, 0.5e8, 4e8), vm.getBlockTimestamp() - (age > 2 hours ? 0 : age));
        (bool ok,) = _try(address(feed), abi.encodeCall(MockFeed.set, (int256(priceWritten), pricedAt)));
        if (!ok) ++surprises;
    }

    /// @notice The ownership is offered to an actor or the offer is withdrawn, and an actor tries to accept it.
    function ownership(uint256 actorSeed, uint256 pick) external act("ownership", actorSeed) priced {
        if (pick % 3 == 0) {
            bool hisOffer = actor == offered;
            _expecting(hisOffer ? bytes4(0) : Unauthorized.selector, abi.encodeCall(Vault.acceptOwnership, ()));
            if (hisOffer) (vaultOwner, offered) = (actor, address(0));
            return;
        }
        address next = pick % 3 == 1 ? actor : address(0);
        vm.stopPrank();
        vm.startPrank(vaultOwner);
        _expecting(bytes4(0), abi.encodeCall(Vault.offerOwnership, (next)));
        offered = next;
    }
}

/**
 * @title  VaultInvariant - VI1-VI8: the books of the vault under a random life
 * @notice The invariants compare the vault's books with the token's own balances and with the handler's ghosts. The
 *         vault has two figures for its holders: what is booked (`totalAssets`), which its balance must cover, and
 *         what is released (`liveAssets`), which the shares are worth and withdrawals are paid from. The
 *         coverage walk drives every action by hand and shows that each lands, that each refusal is met, and that the
 *         states the invariants speak of are reached: without it a campaign that did nothing would be green.
 */
contract VaultInvariantTest is VaultWorld {
    VaultHandler internal handler;
    /// @dev Everybody who can hold a share, a credit or the ownership: the four users and the treasury.
    address[] internal everyone;

    function setUp() public override {
        super.setUp();
        _fundOne(token, vault, treasury);
        everyone = [alice, bob, carol, attacker, treasury];
        handler = new VaultHandler(vault, token, source, owner, everyone);

        bytes4[] memory actions = new bytes4[](8);
        actions[0] = VaultHandler.deposit.selector;
        actions[1] = VaultHandler.withdraw.selector;
        actions[2] = VaultHandler.harvest.selector;
        actions[3] = VaultHandler.takeCredit.selector;
        actions[4] = VaultHandler.donate.selector;
        actions[5] = VaultHandler.settings.selector;
        actions[6] = VaultHandler.price.selector;
        actions[7] = VaultHandler.ownership.selector;
        targetContract(address(handler));
        targetSelector(FuzzSelector({addr: address(handler), selectors: actions}));
    }

    /// @notice VI1: every token the vault holds is booked to the shareholders, booked as a credit, or was donated.
    function invariant_VI1_everyTokenIsInOneBook() public view {
        uint256 credits;
        for (uint256 i; i < everyone.length; ++i) credits += vault.creditOf(everyone[i]);
        uint256 held = token.balanceOf(address(vault));
        assertGe(held, vault.totalAssets() + credits, "VI1: the vault can pay everything it booked");
        assertEq(held, vault.totalAssets() + credits + handler.donated(), "VI1: and holds nothing unexplained");
    }

    /// @notice VI2: the shares of the holders and the dead shares are all the shares there are.
    function invariant_VI2_theSharesAddUp() public view {
        uint256 sum = vault.totalShares() == 0 ? 0 : DEAD_SHARES;
        for (uint256 i; i < everyone.length; ++i) sum += vault.sharesOf(everyone[i]);
        assertEq(sum, vault.totalShares(), "VI2: holders and dead shares");
    }

    /// @notice VI3: no action ever leaves a share worth less of the released assets than before it.
    function invariant_VI3_aShareIsNeverWorthLess() public view {
        assertEq(handler.worseShares(), 0, "VI3: actions that lowered it");
    }

    /// @notice VI4: what came in is what went out and what is still there, to the unit.
    function invariant_VI4_nothingAppearsAndNothingIsLost() public view {
        assertEq(
            handler.paidIn() + handler.yielded() + handler.donated(),
            handler.paidOut() + handler.creditsTaken() + token.balanceOf(address(vault)),
            "VI4: in equals out plus held"
        );
    }

    /// @notice VI5: the holders' withdrawals together ask for no more than is released, and that is all booked.
    function invariant_VI5_everyHolderCanLeave() public view {
        uint256 owed;
        for (uint256 i; i < everyone.length; ++i) owed += vault.previewWithdraw(vault.sharesOf(everyone[i]));
        assertLe(owed, vault.liveAssets(), "VI5: everybody can be paid from what is released");
        assertLe(vault.liveAssets(), vault.totalAssets(), "VI5: nothing is released that is not booked");
    }

    /// @notice VI6: every call lands or is refused exactly as the vault's rules say, and no withdrawal is refused.
    function invariant_VI6_noCallEndsOtherwiseThanItsRule() public view {
        assertEq(handler.surprises(), 0, "VI6: calls that ended otherwise");
    }

    /// @notice VI8: the yield is released by its rule at every moment, and every deposit and payment is priced on it.
    function invariant_VI8_everyPriceFollowsTheRelease() public view {
        assertEq(vault.liveAssets(), handler.released(true), "VI8: booked less what is still locked");
        assertEq(vault.lockedYield(), handler.lastKept(), "VI8: the last harvest's part for the holders");
        assertEq(handler.mispriced(), 0, "VI8: deposits and payments of another amount");
    }

    /// @notice VI7: the campaign's walk reaches every action, every refusal and every state its invariants speak of.
    function test_coverage_VI7_everyActionLandsAndEveryRefusalIsMet() public {
        // Refused before the first deposit, then the first deposit, plain and signed, for itself and for another
        handler.deposit(0, 500, 0, 0);
        handler.deposit(0, 1_000_000e6, 1, 0);
        handler.deposit(1, 777_777_777, (2 << 2) | 1, 0);
        assertGt(vault.sharesOf(carol), 0, "VI7: a deposit for another account");
        // A harvest, a deposit and a withdrawal while its yield is released, one too early, and a later one
        handler.harvest(1, 100_000e6, 0);
        handler.deposit(1, 10_000e6, 1, 20 minutes);
        handler.withdraw(1, 777_777_777, 10 minutes);
        assertGt(vault.liveAssets(), vault.totalAssets() - vault.lockedYield(), "VI7: some of a yield released");
        assertLt(vault.liveAssets(), vault.totalAssets(), "VI7: and some of it still locked");
        invariant_VI8_everyPriceFollowsTheRelease();
        handler.harvest(1, 1, 60);
        handler.harvest(2, 33_333, 1 hours);
        // A share is worth more than a unit now: a deposit of one unit buys none
        handler.deposit(1, 1, 1, 0);
        // A credit taken, and one nobody has
        handler.takeCredit(1);
        handler.takeCredit(0);
        handler.donate(3, 50_000e6);
        // Closed to deposits, open to withdrawals
        handler.settings(0.2e18, 2, 0);
        handler.deposit(1, 1_000e6, 1, 0);
        handler.withdraw(0, 12_345_677, 0);
        // A cap that is full, one with room, and one with room and a price that is too old
        handler.price(2e8, 0);
        handler.settings(0, 1, 1);
        handler.deposit(1, 1_000e6, 1, 0);
        handler.settings(0, 1, 20_000_000e8);
        handler.deposit(1, 1_000e6, 1, 0);
        handler.price(2e8, 2 hours);
        handler.deposit(1, 1_000e6, 1, 0);
        // The ownership offered, taken by somebody else in vain, accepted, offered again and withdrawn
        handler.ownership(2, 1);
        handler.ownership(3, 0);
        handler.ownership(2, 0);
        handler.ownership(3, 1);
        handler.ownership(3, 2);
        handler.ownership(3, 0);
        assertEq(vault.owner(), carol, "VI7: the ownership moved");
        // Another treasury and the second source, without a cap
        handler.settings(0.1e18, 4 | (1 << 8), 0);
        handler.harvest(1, 77e6, 2 hours);
        handler.withdraw(0, 4, 0);

        bytes32[8] memory actions =
            [bytes32("deposit"), "withdraw", "harvest", "takeCredit", "donate", "settings", "price", "ownership"];
        for (uint256 i; i < actions.length; ++i) handler.assertLanded(actions[i]);
        assertEq(handler.refusedWith("deposit", BadInput.selector), 2, "VI7: too small, first and later");
        assertEq(handler.refusedWith("deposit", BadState.selector), 3, "VI7: closed, above the cap, an old price");
        assertEq(handler.refusedWith("ownership", Unauthorized.selector), 2, "VI7: not offered to that account");
        assertEq(handler.refusedWith("harvest", BadState.selector), 1, "VI7: too early");
        assertEq(handler.refusedWith("takeCredit", NoFunds.selector), 1, "VI7: no credit");
        assertEq(vault.sharesOf(alice), 0, "VI7: a holder left whole");
        assertGt(handler.paidOut(), 1_000_000e6, "VI7: and was paid yield");
        assertGt(handler.donated(), 0, "VI7: with a donation standing");

        invariant_VI1_everyTokenIsInOneBook();
        invariant_VI2_theSharesAddUp();
        invariant_VI3_aShareIsNeverWorthLess();
        invariant_VI4_nothingAppearsAndNothingIsLost();
        invariant_VI5_everyHolderCanLeave();
        invariant_VI6_noCallEndsOtherwiseThanItsRule();
        invariant_VI8_everyPriceFollowsTheRelease();
    }

    /// @dev Print what the last run of the campaign did (`forge test -vv`).
    function afterInvariant() public {
        handler.summary();
    }
}
