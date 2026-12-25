# Test templates to copy

**What this file is for:** whole test files to copy into a project that has the kit in `test/kit/`: a world, a
guarantee test with its control, a refusal, a fuzz test, a hostile token, a gas test, an invariant campaign, a
structural pin and a bug proof, each with the reason for its shape.
**Open next:** [framework.md](framework.md) for the step each template belongs to, and [rules.md](rules.md) for the
rules every test keeps and the procedure for adding one.

## Contents

1. How to use a template
2. The world every suite inherits
3. Guarantee test with an honest control, and typed refusal with its control
4. Fuzz test with its control
5. Hostile token and hostile caller aimed at an entry point
6. Gas test through the meter, isolated
7. Invariant campaign: handler, invariants, coverage walk
8. Structural pin
9. Bug proof, and the guarantee test beside it
10. The line of the generated tests list

## 1. How to use a template

Every block below is a file or a function that compiles and runs as written against a small vault. The vault takes one
asset and gives shares (`deposit(assets, receiver)`, `withdraw(shares, receiver)`), asks a yield source for its yield
at most once an hour (`harvest()`, which credits a fee to the treasury and to whoever pressed it, taken later with
`takeCredit()`), and has an owner who writes its settings. The holders' part of a harvest is booked at once
(`totalAssets()`, `lockedYield()`) and released to the shares second by second over the next hour: `liveAssets()` is
what the shares are worth now, and what deposits and withdrawals are priced on. Its errors have no arguments.
Section 9 needs a finding to show, so its two tests are about the same vault with one rule missing: that section says
which vault each of them runs against, and how it ends there.

1. Search `audit/TESTS-LIST.md` first. When a suite owns the behaviour, copy the test function into that suite and
   leave the rest of the file.
2. Replace the vault with your contract, the ids with the next free ids of your family, and the figures with figures
   you worked out for your contract. Keep the order of each body: control, sequence, guarantee.
3. The imports assume a suite in a folder directly under `test/` (`../kit/`, `../../src/`), and the world at
   `test/VaultWorld.sol`. A larger project keeps its world in `test/base/`.
4. Break the rule the test holds in a private copy of the project, and see the test turn red on its assertion.

Three mistakes that cost time with these files:

- **The configuration comment is read wherever it stands.** Forge parses the text `forge-config:` in every doc
  comment. Write the line only above the test or the contract it configures. A doc comment that quotes it in the
  middle of a sentence stops the build with an inline configuration error.
- **`_expectTyped(selector, who)` names the FIRST contract that reverted**, not the last. When the token refuses and
  the vault then raises `BadAsset`, `who` is the token. When the vault's own check spoke, `who` is the vault.
- **A structural pin needs permission to read files.** Add
  `fs_permissions = [{ access = "read", path = "out" }, { access = "read", path = "src" }]` to `foundry.toml`.

## 2. The world every suite inherits

One deployment, funded actors, one helper per entry point, and one digest of the books. The digest exists because
"nothing moved" is asserted after every refusal, and a list of six assertions copied into forty tests loses one of
them somewhere. A yield is released over an hour, so there are two ways to harvest: `_harvest` for a test of the
release itself, and `_harvestReleased`, which lets the hour pass, for every other. `MockFeed` and `MockYieldSource`
are contracts whose answer the test writes, each with a switch that makes it revert.

File: `test/VaultWorld.sol`

```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {KitTest} from "./kit/Kit.sol";
import {PlainToken} from "./kit/HostileTokens.sol";
import {MockFeed} from "./mocks/MockFeed.sol";
import {MockYieldSource} from "./mocks/MockYieldSource.sol";
import {Vault} from "../src/Vault.sol";
import {IERC20} from "../src/Interfaces.sol";

/**
 * @title  VaultWorld - One Deployment, Shared by Every Suite of the Vault
 * @notice A token with 6 decimals, a feed, a yield source and the vault: a fee of 10%, no cap, deposits open. The four
 *         users hold a million tokens each and approved the vault; the keeper and the stranger hold nothing.
 */
abstract contract VaultWorld is KitTest {
    uint8 internal constant DEC = 6;
    uint256 internal constant ONE = 1e6;
    uint256 internal constant WEALTH = 1_000_000 * ONE;
    /// @dev The vault's own constants, restated from its specification and never read from its code.
    uint256 internal constant DEAD_SHARES = 1_000;
    uint64 internal constant FEE = 0.1e18;
    /// @dev The seconds over which a harvest's yield is released to the shares.
    uint256 internal constant RELEASE = 1 hours;
    /// @dev The clock at the start of every test.
    uint256 internal constant T0 = 1_800_000_000;

    address internal treasury;
    PlainToken internal token;
    MockFeed internal feed;
    MockYieldSource internal source;
    Vault internal vault;

    function setUp() public virtual {
        vm.warp(T0);
        treasury = _actor("treasury");
        token = new PlainToken("Dollar", DEC);
        feed = new MockFeed(2e8);
        (vault, source) = _vaultOf(token);
        _fund(token, vault);
    }

    /// @dev A vault of any token of the kit, set up as the main one: a hostile token gets a vault of its own.
    function _vaultOf(PlainToken token_) internal returns (Vault vault_, MockYieldSource source_) {
        source_ = new MockYieldSource(token_);
        vm.startPrank(owner);
        vault_ = new Vault(IERC20(address(token_)), feed, treasury);
        vault_.setSettings(FEE, treasury, 0, false, source_);
        vm.stopPrank();
    }

    function _fund(PlainToken token_, Vault vault_) internal {
        address[4] memory users = [alice, bob, carol, attacker];
        for (uint256 i; i < users.length; ++i) _fundOne(token_, vault_, users[i]);
    }

    function _fundOne(PlainToken token_, Vault vault_, address who) internal {
        token_.mint(who, WEALTH);
        vm.prank(who);
        // A low-level call: some of the kit's tokens answer nothing
        (bool ok,) = address(token_).call(abi.encodeCall(PlainToken.approve, (address(vault_), type(uint256).max)));
        assertTrue(ok, "world: the approval lands");
    }

    function _deposit(address who, uint256 assets) internal returns (uint256 shares) {
        vm.prank(who);
        shares = vault.deposit(assets, address(0));
    }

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

    /// @dev The same, and the hour passes in which the yield is released to the shares.
    function _harvestReleased(uint256 amount) internal returns (uint256 gained) {
        gained = _harvest(amount);
        vm.warp(vm.getBlockTimestamp() + RELEASE);
    }

    /// @dev Everything a refused call must leave as it was, in one word.
    function _books() internal view returns (bytes32 digest) {
        address[6] memory who = [alice, bob, attacker, keeper, treasury, address(vault)];
        digest =
            keccak256(abi.encode(vault.totalShares(), vault.totalAssets(), vault.lockedYield(), vault.lastHarvest()));
        for (uint256 i; i < who.length; ++i) {
            digest =
                keccak256(abi.encode(digest, vault.sharesOf(who[i]), vault.creditOf(who[i]), token.balanceOf(who[i])));
        }
    }
}
```

## 3. Guarantee test with an honest control, and typed refusal with its control

**The guarantee, `VD6`.** The same deposit runs twice from one snapshot, without and with the attacker, and the two
results are equal to the unit. A mistake in the harness changes both runs alike, so a difference between them comes
from the attacker's step. The control has an assertion of its own: two runs that both mint nothing are also equal.

**The refusal, `VD9`.** The control is the same call with ONE thing changed, here the switch, so the refusal can have
only that cause. The error is the typed one and the first contract that reverted is named, because a token that
refuses for a reason of its own would satisfy a looser check. The digest shows that nothing moved. For a call that lands,
the kit's `TouchList` says which storage words it may change and is red on any other ([assertions.md](assertions.md),
section 7).

File: `test/vault/VaultDeposit.t.sol`

```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {VaultWorld} from "../VaultWorld.sol";
import {BadState} from "../../src/Errors.sol";

/**
 * @title  VaultDeposit - VD6 and VD9: what a deposit mints beside a donation, and what a closed vault refuses
 * @notice Every figure is compared with the same call run from the same snapshot, or worked by hand.
 */
contract VaultDepositTest is VaultWorld {
    /// @notice VD6: tokens sent straight to the vault do not change what a deposit mints.
    function test_VD6_aDonationDoesNotMoveTheSharePrice() public {
        _deposit(alice, 1_000 * ONE);
        // CONTROL: the same deposit without the donation
        uint256 id = _snap();
        uint256 alone = _deposit(bob, 100 * ONE);
        _back(id);
        // THE SEQUENCE: the attacker sends tokens to the vault with no call
        vm.prank(attacker);
        token.transfer(address(vault), 500_000 * ONE);
        uint256 donated = _deposit(bob, 100 * ONE);
        // THE GUARANTEE
        assertGt(alone, 0, "VD6: control, the deposit mints");
        assertEq(donated, alone, "VD6: the same shares with 500,000 tokens donated");
        assertEq(vault.totalAssets(), 1_100 * ONE, "VD6: the donation is in no book");
    }

    /// @notice VD9: while the owner has closed deposits a deposit is refused `BadState`.
    function test_VD9_aClosedVaultRefusesDeposits() public {
        vm.prank(owner);
        vault.setSettings(FEE, treasury, 0, true, source);
        // Read everything BEFORE the expectation: an external read placed after it is taken as the call
        bytes32 before = _books();
        _expectTyped(BadState.selector, address(vault));
        vm.prank(alice);
        vault.deposit(ONE, alice);
        assertEq(_books(), before, "VD9: nothing moved");
        // CONTROL: the same call lands once deposits are open
        vm.prank(owner);
        vault.setSettings(FEE, treasury, 0, false, source);
        vm.prank(alice);
        assertGt(vault.deposit(ONE, alice), 0, "VD9: control, the same call lands");
    }
}
```

## 4. Fuzz test with its control

Both tests run one shared body, so the control checks exactly what the fuzz test runs. The fuzz test compares the
vault with the kit's `Reference`, which computes the same rule by another method; the control runs the body at one
point and compares the result with a figure worked on paper. Without the control, a reference and a contract that
make the same mistake agree on every fuzzed case. Inputs are bounded and never assumed: `vm.assume` throws runs away.
`_realistic` draws amounts people move, from a hundredth of a token up to what the actor holds; test the smallest
amounts on their own, with `_dust`.

File: `test/vault/VaultWithdraw.t.sol`

```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {VaultWorld} from "../VaultWorld.sol";
import {Reference} from "../kit/Reference.sol";

/**
 * @title  VaultWithdraw - VW4 and VW5: a round trip through the vault never pays a profit
 * @notice The width of the bound comes from the rule: the deposit loses less than one share to rounding and the
 *         withdrawal less than one unit.
 */
contract VaultWithdrawTest is VaultWorld {
    /// @dev The body VW4 and VW5 share. It takes the id, so that a red names the test that ran it.
    function _roundTrip(uint256 first, uint256 gain, uint256 amount, string memory id) internal returns (uint256 back) {
        _deposit(alice, first);
        // The yield is released in full, so the shares are worth everything that is booked
        _harvestReleased(gain);
        uint256 oneShare = Reference.mulDivUp(1, vault.totalAssets(), vault.totalShares());
        uint256 shares = _deposit(bob, amount);
        uint256 expected = Reference.mulDivDown(shares, vault.totalAssets(), vault.totalShares());
        back = _withdraw(bob, shares);
        assertEq(back, expected, _idMsg(id, "the withdrawal pays its part, rounded down"));
        assertLe(back, amount, _idMsg(id, "never more than was put in"));
        assertGe(back + oneShare + 1, amount, _idMsg(id, "short by one share's worth and one unit at most"));
    }

    /// @notice VW4: a deposit taken out at once never pays a profit, and costs at most one share's worth of rounding.
    function testFuzz_VW4_aRoundTripNeverPaysAProfit(uint256 first, uint256 gain, uint256 amount) public {
        first = _realistic(first, DEC, WEALTH);
        gain = _bound(gain, 0, 10 * first);
        amount = _realistic(amount, DEC, WEALTH);
        _roundTrip(first, gain, amount, "VW4");
    }

    /// @notice VW5: the round trip at a point worked by hand loses exactly one unit (the control of VW4).
    function test_VW5_theRoundTripAtAPointWorkedByHand() public {
        // 1,090,000,000 behind 1,000,000,000: 100,000,000 buys 91,743,119 shares, and these pay 99,999,999.7...
        uint256 back = _roundTrip(1_000 * ONE, 100 * ONE, 100 * ONE, "VW5");
        assertEq(back, 99_999_999, "VW5: the figure worked by hand");
    }
}
```

## 5. Hostile token and hostile caller aimed at an entry point

Decide the outcome before you write the test: the call reverts whole, or it lands and books what arrived. `VX1` is
the second kind, and its control switches the token's bad behaviour off, so the difference has one cause. `VX17` runs
code of the caller inside the token's transfer. It first asserts that the hook ran (`entered`): a hostile contract
that never called back leaves a green test that shows nothing. Its last lines make the inner call on its own and see
it land, which shows that the re-entry was refused and not the call's arguments.

File: `test/vault/VaultHostile.t.sol`

```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {VaultWorld} from "../VaultWorld.sol";
import {FeeOnTransferToken, HookToken} from "../kit/HostileTokens.sol";
import {ReentrantActor} from "../kit/HostileActors.sol";
import {Vault} from "../../src/Vault.sol";
import {Reentrancy} from "../../src/Errors.sol";

/**
 * @title  VaultHostile - VX1 and VX17: a token that keeps a part, and a caller whose code runs inside the transfer
 * @notice Each hostile token has a vault of its own. The control of each test is the same call with the behaviour off.
 */
contract VaultHostileTest is VaultWorld {
    /// @notice VX1: a deposit of a token that keeps a part books what arrived, not what was sent.
    function test_VX1_aTaxedDepositBooksWhatArrived() public {
        FeeOnTransferToken t = new FeeOnTransferToken("Taxed", DEC, 300);
        (Vault v,) = _vaultOf(t);
        _fund(t, v);
        vm.prank(alice);
        uint256 shares = v.deposit(1_000 * ONE, address(0));
        assertEq(shares, 970 * ONE - DEAD_SHARES, "VX1: shares for the 970 that arrived");
        assertEq(v.totalAssets(), 970 * ONE, "VX1: the books hold what arrived");
        assertEq(t.balanceOf(address(v)), 970 * ONE, "VX1: and so does the vault");
        // CONTROL: with no tax the same call books the whole amount
        t.setFee(0);
        vm.prank(alice);
        v.deposit(1_000 * ONE, address(0));
        assertEq(v.totalAssets(), 1_970 * ONE, "VX1: control, untaxed the whole amount arrives");
    }

    /// @notice VX17: a deposit started inside another deposit's payment is refused `Reentrancy`: none counts twice.
    function test_VX17_aDepositInsideADepositIsNotCounted() public {
        HookToken t = new HookToken("Hooked", DEC);
        (Vault v,) = _vaultOf(t);
        ReentrantActor actor = new ReentrantActor();
        _fundOne(t, v, address(actor));
        // The token calls the sender before its units leave: between the vault's two readings of its balance
        t.setHooks(address(actor), true, false);
        // CONTROL: the hook runs and does nothing
        uint256 id = _snap();
        vm.prank(address(actor));
        uint256 quiet = v.deposit(200 * ONE, address(0));
        _back(id);

        bytes memory inner = abi.encodeCall(Vault.deposit, (100 * ONE, address(0)));
        // Once, and the hook goes on when its call is refused; with `true` it would pass the refusal on
        actor.arm(address(v), inner, 1, false);
        vm.prank(address(actor));
        uint256 shares = v.deposit(200 * ONE, address(0));
        assertEq(actor.entered(), 1, "VX17: the hook called back");
        assertEq(bytes4(actor.lastAnswer()), Reentrancy.selector, "VX17: and the vault refused it");
        assertEq(shares, quiet, "VX17: the shares of a quiet deposit");
        assertEq(v.totalAssets(), 200 * ONE, "VX17: exactly what arrived is booked");
        // CONTROL: the inner call lands on its own, so what was refused is the re-entry
        vm.prank(address(actor));
        (bool ok,) = address(v).call(inner);
        assertTrue(ok, "VX17: control, the same call lands on its own");
    }
}
```

## 6. Gas test through the meter, isolated

The meter sends the call as a transaction of its own and returns the engine's figures, so no price table stands
between the measure and the ledger. The world is warmed in `setUp` and the figures are taken in the test function
itself; inside a helper contract the call would be a frame of another transaction, and the meter refuses it.

**Assert relations; pin only what is quoted.** `VG6` is the usual form: the call landed, it fits one transaction, and one
figure stands to another in a way that stays true when prices change. `VG20` pins a figure, because a document or an
interface shows that figure to people and nothing else would say that it stopped being true. A pin has three parts: who
quotes it, a width, and why the width is that one. Any other pinned figure turns red at each new price and says nothing
about the contract.

**A pin holds for one set of rules**, Glamsterdam's. The line `default.hardfork = "amsterdam"` above the test makes it run
under them whatever hardfork the command names, so the test is not red on another engine and does not pass without
comparing anything.

File: `test/gas/VaultGas.t.sol`

```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {VaultWorld} from "../VaultWorld.sol";
import {GasMeter} from "../kit/GasMeter.sol";
import {Vault} from "../../src/Vault.sol";

/**
 * @title  VaultGas - VG6 and VG20: what a deposit costs as a transaction of its own
 * @notice One line per figure, `GAS|<id>|<what>|<regular>|<state>|<refund>|<paid>` and then why it is dear, printed with
 *         `forge test --match-path 'test/gas/*' -vv`: accounts met cold, slots changed, created and cleared.
 */
/// forge-config: default.isolate = true
contract VaultGasTest is VaultWorld {
    function setUp() public override {
        super.setUp();
        // Warm: the first deposit and the first harvest create words that every later call only changes
        _deposit(alice, 1_000 * ONE);
        _harvestReleased(100 * ONE);
    }

    function _price(string memory id, string memory what, address who, address target, bytes memory data)
        internal
        returns (GasMeter.Gauge memory g)
    {
        (g,) = GasMeter.measure(who, target, 0, data);
        emit log_string(GasMeter.line(id, what, g));
        assertTrue(g.ok, _idMsg(id, "the priced call landed"));
        // Three quarters of 2^24: inner calls keep a part of the gas, so a call just under 2^24 may still run out
        assertLe(g.regular, GasMeter.SURE_FIT, _idMsg(id, "it lands in one transaction (EIP-7825)"));
    }

    /// @notice VG6: a holder's further deposit costs less than the first deposit of a new holder.
    function test_VG6_aFurtherDepositIsCheaperThanAFirst() public {
        bytes memory data = abi.encodeCall(Vault.deposit, (ONE, address(0)));
        GasMeter.Gauge memory first = _price("VG6", "deposit, new holder", carol, address(vault), data);
        GasMeter.Gauge memory again = _price("VG6", "deposit, same holder again", carol, address(vault), data);
        assertLt(again.paid, first.paid, "VG6: the holder's record exists by then");
        assertEq(first.created, 1, "VG6: the one slot a new holder needs");
        assertEq(again.state, 0, "VG6: no new slot, no state gas");
    }

    /// @notice VG20: the figure the interface shows for a further deposit is the engine's, under Glamsterdam's rules.
    /// @dev    Quoted by the deposit page. The width is under one cold reading of a slot (2,100, EIP-8038): a change of
    ///         the compiler's output passes, and one reading more is red. When it is, measure again and correct the page.
    /// forge-config: default.hardfork = "amsterdam"
    function test_VG20_theFigureTheInterfaceShows() public {
        _deposit(carol, ONE);
        bytes memory data = abi.encodeCall(Vault.deposit, (ONE, address(0)));
        (GasMeter.Gauge memory g,) = GasMeter.measure(carol, address(vault), 0, data);
        assertTrue(g.ok, "VG20: control, the deposit landed");
        assertApproxEqAbs(g.paid, 96_297, 2_000, "VG20: a further deposit");
    }
}
```

## 7. Invariant campaign: handler, invariants, coverage walk

Each action bounds its inputs, says which refusal the vault must answer, and makes its call through `_try`, which
counts how the call ended. A refused call is a counted outcome and never a revert of the handler, so `fail-on-revert =
true` can stay on and a broken handler fails the campaign. The ghost variables add only what landed, measured on the
wallets, and the handler works out for itself what is released, with the kit's `Reference`: asking the vault for the
price would compare the vault with itself. Time passes before a deposit and a withdrawal, so the campaign meets the
vault in the middle of a release. The coverage walk drives the actions by hand and asserts that each one landed and
that each refusal was met: a campaign in which every call was refused passes all its invariants.

File: `test/invariant/VaultInvariant.t.sol`

```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {VaultWorld} from "../VaultWorld.sol";
import {MockYieldSource} from "../mocks/MockYieldSource.sol";
import {PlainToken} from "../kit/HostileTokens.sol";
import {HandlerBase} from "../kit/HandlerBase.sol";
import {Reference} from "../kit/Reference.sol";
import {Vault} from "../../src/Vault.sol";
import {BadInput, BadState} from "../../src/Errors.sol";

/// @title  VaultHandler - The Actions of the Campaign, and What They Moved
contract VaultHandler is HandlerBase {
    Vault internal immutable vault;
    PlainToken internal immutable token;
    MockYieldSource internal immutable source;

    /// @notice The ghosts: what the holders paid in, what they were paid, and the yield that arrived.
    uint256 public paidIn;
    uint256 public paidOut;
    uint256 public yielded;
    /// @notice The holders' part of the last harvest's yield, and when it landed.
    uint256 public lastKept;
    uint256 public lastAt;
    /// @notice Calls the vault answered otherwise than the handler said it must.
    uint256 public surprises;

    constructor(Vault vault_, PlainToken token_, MockYieldSource source_, address[] memory actors_)
        HandlerBase(actors_)
    {
        (vault, token, source) = (vault_, token_, source_);
    }

    /// @dev Make the call and compare its end with `expected`, zero meaning that it must land.
    function _expecting(bytes4 expected, bytes memory data) private {
        (bool ok, bytes memory answer) = _try(address(vault), data);
        if (ok != (expected == bytes4(0)) || (!ok && bytes4(answer) != expected)) ++surprises;
    }

    /// @notice What the shares are worth now: what is booked, less the part of the last yield that is still locked. The
    ///         locked part is a straight line over an hour, rounded up for a withdrawal and down for a deposit.
    function released(bool up) public view returns (uint256 assets) {
        uint256 elapsed = vm.getBlockTimestamp() - lastAt;
        assets = vault.totalAssets();
        if (elapsed >= 1 hours) return assets;
        uint256 left = 1 hours - elapsed;
        assets -= up ? Reference.mulDivUp(lastKept, left, 1 hours) : Reference.mulDivDown(lastKept, left, 1 hours);
    }

    function deposit(uint256 actorSeed, uint256 amount, uint256 dt) external act("deposit", actorSeed) {
        _wait(dt, 30 minutes);
        uint256 wallet = token.balanceOf(actor);
        if (wallet == 0) return _skip();
        // One time in four an amount where rounding shows
        amount = _bound(amount, 1, amount % 4 == 0 && wallet > 2_000 ? 2_000 : wallet);
        // The refusals, in the vault's own order
        bytes4 expected;
        uint256 shares = vault.totalShares();
        if (shares == 0 && amount <= 1_000) expected = BadInput.selector;
        else if (shares != 0 && Reference.mulDivDown(amount, shares, released(false)) == 0) expected = BadInput.selector;
        _expecting(expected, abi.encodeCall(Vault.deposit, (amount, address(0))));
        paidIn += wallet - token.balanceOf(actor);
    }

    function withdraw(uint256 actorSeed, uint256 shares, uint256 dt) external act("withdraw", actorSeed) {
        _wait(dt, 30 minutes);
        uint256 held = vault.sharesOf(actor);
        if (held == 0) return _skip();
        shares = shares % 4 == 0 ? held : _bound(shares, 1, held);
        uint256 wallet = token.balanceOf(actor);
        _expecting(bytes4(0), abi.encodeCall(Vault.withdraw, (shares, address(0))));
        paidOut += token.balanceOf(actor) - wallet;
    }

    function harvest(uint256 actorSeed, uint256 gain, uint256 dt) external act("harvest", actorSeed) {
        _wait(dt, 2 hours);
        source.setReady(_bound(gain, 0, 100_000e6));
        bool early = vm.getBlockTimestamp() < uint256(vault.lastHarvest()) + 1 hours;
        uint256 held = token.balanceOf(address(vault));
        _expecting(early ? BadState.selector : bytes4(0), abi.encodeCall(Vault.harvest, ()));
        if (early) return;
        gain = token.balanceOf(address(vault)) - held;
        yielded += gain;
        // The fee is a tenth, rounded up
        (lastKept, lastAt) = (gain - Reference.mulDivUp(gain, 0.1e18, 1e18), vm.getBlockTimestamp());
    }
}

/**
 * @title  VaultInvariant - VI1, VI4, VI6 and VI8: the books of the vault under a random life, and the walk VI7
 * @notice The vault's books against the token's own balances and the handler's ghosts, never against the vault's math.
 */
// The size of the campaign (runs, depth, fail_on_revert) is set in foundry.toml, under [profile.default.invariant]:
// a `default.invariant.` line written here would also hold under every other profile, and a deep run would stay small.
contract VaultInvariantTest is VaultWorld {
    VaultHandler internal handler;
    address[] internal everyone;

    function setUp() public override {
        super.setUp();
        everyone = [alice, bob, carol, attacker];
        handler = new VaultHandler(vault, token, source, everyone);
        bytes4[] memory actions = new bytes4[](3);
        actions[0] = VaultHandler.deposit.selector;
        actions[1] = VaultHandler.withdraw.selector;
        actions[2] = VaultHandler.harvest.selector;
        targetContract(address(handler));
        targetSelector(FuzzSelector({addr: address(handler), selectors: actions}));
    }

    /// @notice VI1: the vault holds exactly what it booked for its shareholders and as credits.
    function invariant_VI1_everyTokenIsInOneBook() public view {
        uint256 booked = vault.totalAssets() + vault.creditOf(treasury);
        for (uint256 i; i < everyone.length; ++i) booked += vault.creditOf(everyone[i]);
        assertEq(token.balanceOf(address(vault)), booked, "VI1: held against booked");
    }

    /// @notice VI4: what came in is what went out and what is still there, to the unit.
    function invariant_VI4_nothingAppearsAndNothingIsLost() public view {
        uint256 kept = token.balanceOf(address(vault));
        assertEq(handler.paidIn() + handler.yielded(), handler.paidOut() + kept, "VI4: in equals out plus held");
    }

    /// @notice VI6: every call lands or is refused exactly as the vault's rules say, and no withdrawal is refused.
    function invariant_VI6_noCallEndsOtherwiseThanItsRule() public view {
        assertEq(handler.surprises(), 0, "VI6: calls that ended otherwise");
    }

    /// @notice VI8: the yield is released by its rule at every moment.
    function invariant_VI8_theYieldIsReleasedByItsRule() public view {
        assertEq(vault.liveAssets(), handler.released(true), "VI8: booked less what is still locked");
    }

    /// @notice VI7: the campaign's walk reaches every action and every refusal its invariants speak of.
    function test_coverage_VI7_everyActionLandsAndEveryRefusalIsMet() public {
        handler.deposit(0, 501, 0); // too small for a first deposit
        handler.deposit(0, 1_000_000e6 - 1, 0);
        handler.harvest(1, 100_000e6, 0);
        handler.harvest(1, 1, 60); // too early
        handler.deposit(1, 1, 0); // a share is worth more than one unit now
        handler.withdraw(0, 12_345_677, 20 minutes);
        assertLt(vault.liveAssets(), vault.totalAssets(), "VI7: a payment in the middle of a release");
        handler.withdraw(0, 4, 0); // all that is left

        bytes32[3] memory actions = [bytes32("deposit"), "withdraw", "harvest"];
        for (uint256 i; i < actions.length; ++i) handler.assertLanded(actions[i]);
        assertEq(handler.refusedWith("deposit", BadInput.selector), 2, "VI7: too small, first and later");
        assertEq(handler.refusedWith("harvest", BadState.selector), 1, "VI7: too early");
        assertEq(vault.sharesOf(alice), 0, "VI7: a holder left whole");
        assertGt(handler.paidOut(), handler.paidIn(), "VI7: and was paid yield");
        invariant_VI1_everyTokenIsInOneBook();
        invariant_VI4_nothingAppearsAndNothingIsLost();
        invariant_VI6_noCallEndsOtherwiseThanItsRule();
        invariant_VI8_theYieldIsReleasedByItsRule();
    }

    /// @dev Print what the last run did, `CALLS|<action>|<called>|<landed>|<refused>|<skipped>` (`forge test -vv`).
    function afterInvariant() public {
        handler.summary();
    }
}
```

## 8. Structural pin

A pin holds a property of the text or of the bytecode that no call can show: that a construction is absent. It stays
in force for every later edit, which a review done once does not. Its danger is a scan that reads nothing: a wrong
folder or a misspelt word finds zero matches and is green. So the same scan must also find something that is there,
and must have read at least one file. The scan reads comments too; a comment that has to name a forbidden word spells
it apart. The second test walks the bytecode instruction by instruction, because a byte inside a constant can look
like a forbidden opcode. A constant stands in one of two places: behind a PUSH, whose data the walk skips, or, when it
is long, behind the last instruction, where the compiler copies it from. The walk counts nothing after an instruction
that ends the run or jumps away until the next JUMPDEST, because nothing there is ever executed.

File: `test/roadmap/VaultRoadmap.t.sol`

```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Vm} from "forge-std/Vm.sol";
import {VaultWorld} from "../VaultWorld.sol";

/**
 * @title  VaultRoadmap - VR2 and VR5: what the vault refuses to rely on, read from its sources and its bytecode
 * @notice The read of `src` needs `fs_permissions` in `foundry.toml`.
 */
contract VaultRoadmapTest is VaultWorld {
    /// @dev How often `word` stands in the Solidity files of `src`, and the last file it stands in.
    function _count(string memory word) internal view returns (uint256 times, string memory where) {
        Vm.DirEntry[] memory entries = vm.readDir("src", 8);
        uint256 read;
        for (uint256 i; i < entries.length; ++i) {
            if (entries[i].isDir || vm.split(entries[i].path, ".sol").length < 2) continue;
            ++read;
            uint256 found = vm.split(vm.readFile(entries[i].path), word).length - 1;
            if (found != 0) (times, where) = (times + found, entries[i].path);
        }
        assertGt(read, 0, "the pin read at least one file");
    }

    /// @notice VR2: no source asks who started the transaction, or whether its caller has code.
    function test_VR2_noSourceAsksWhatKindOfAccountCalls() public view {
        string[3] memory words = ["tx.origin", "msg.sender.code", "extcodesize"];
        for (uint256 i; i < words.length; ++i) {
            (uint256 times, string memory where) = _count(words[i]);
            assertEq(times, 0, string.concat("VR2: `", words[i], "` stands in ", where));
        }
        (uint256 seen,) = _count("msg.sender");
        assertGt(seen, 0, "VR2: control, the scan finds the caller itself");
    }

    /// @dev Which opcodes the code can execute. The data of a PUSH is skipped, what stands between an end or a jump and
    ///      the next JUMPDEST too, and so is the compiler's metadata at the end: a map (first byte 0xa1 to 0xa4) whose
    ///      length is in the last two bytes, absent with `cbor_metadata = false`.
    function _opcodes(bytes memory code) internal pure returns (bool[256] memory seen) {
        uint256 end = code.length;
        uint256 tail = 2 + ((uint256(uint8(code[end - 2])) << 8) | uint8(code[end - 1]));
        if (tail < end && code[end - tail] >= 0xa1 && code[end - tail] <= 0xa4) end -= tail;
        bool live = true;
        for (uint256 i; i < end; ++i) {
            uint8 op = uint8(code[i]);
            if (op == 0x5b) live = true;
            if (live) seen[op] = true;
            // STOP, JUMP, RETURN, REVERT, INVALID, SELFDESTRUCT
            if (op == 0x00 || op == 0x56 || op == 0xf3 || op >= 0xfd) live = false;
            if (op >= 0x60 && op <= 0x7f) i += op - 0x5f;
        }
    }

    /// @notice VR5: the bytecode never reads the origin, a block's number or its hash, and never destroys itself.
    function test_VR5_theBytecodeHoldsNoneOfTheseInstructions() public view {
        bool[256] memory seen = _opcodes(address(vault).code);
        assertFalse(seen[0x32], "VR5: ORIGIN");
        assertFalse(seen[0x40], "VR5: BLOCKHASH");
        assertFalse(seen[0x43], "VR5: NUMBER");
        assertFalse(seen[0xff], "VR5: SELFDESTRUCT");
        assertTrue(seen[0x33] && seen[0x42] && seen[0xf1], "VR5: control, the walk sees CALLER, TIMESTAMP and CALL");
    }
}
```

## 9. Bug proof, and the guarantee test beside it

A finding has two tests with opposite lives ([../audit/findings.md](../audit/findings.md)). The finding below, `F-1`,
is about a vault whose `harvest` shares the whole yield, in one instant, between the shares that exist in that
instant. It is the vault of the sections above with one rule missing, the release over an hour: there `lockedYield` is
never written, so `liveAssets()` equals `totalAssets()` at every second. How the two tests end:

| Test | Against the vault that shares the yield in one instant | Against the vault of the sections above |
| --- | --- | --- |
| `test_POC_...`, the bug proof | green: the harm is there | red: the holder loses nothing |
| `test_VH13_...`, the guarantee | red: the holder is paid less than without the attacker | green |

The left column is a project with the finding open, the right column the same project once the fix has landed.

**The bug proof** asserts the HARM: what the holder lost and what the attacker took, in units, against the same life
without the attacker. It is green while the bug is open and red once a fix lands. Both runs let an hour pass before
the holder leaves: without that wait, a fix that releases the yield over time would turn the CONTROL red, and a proof
that fails on its control says nothing about the harm. The proof lives in `audit-poc/`, outside `test/`, so a plain
`forge test` does not run it, and it inherits the suite that owns the behaviour, so its world is that suite's world.
`Forwarder.batch` makes the whole attack one transaction whether or not the test is isolated, which is what shows that
the money can be borrowed.

File: `audit-poc/HarvestSandwich.t.sol`

```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {VaultHarvestTest} from "../test/vault/VaultHarvest.t.sol";
import {Forwarder} from "../test/kit/HostileActors.sol";
import {Vault} from "../src/Vault.sol";

/// @title  PocHarvestSandwich - Green While the Bug Is Open, Red Once a Fix Lands
contract PocHarvestSandwich is VaultHarvestTest {
    /// @notice POC: a deposit around the harvest, in one transaction, takes 89 of the 90 tokens of yield.
    function test_POC_aDepositAroundTheHarvestTakesTheHoldersYield() public {
        uint256 shares = _deposit(alice, 1_000 * ONE);
        source.setReady(100 * ONE);
        // CONTROL: the same harvest with nobody around it
        uint256 id = _snap();
        vm.prank(keeper);
        vault.harvest();
        vm.warp(T0 + 1 hours);
        uint256 alone = _withdraw(alice, shares);
        _back(id);

        // THE ATTACK: one transaction of a contract that holds a million tokens for its length
        Forwarder wallet = new Forwarder();
        _fundOne(token, vault, address(wallet));
        Forwarder.Step[] memory steps = new Forwarder.Step[](3);
        steps[0] = Forwarder.Step(address(vault), 0, abi.encodeCall(Vault.deposit, (WEALTH, address(0))));
        steps[1] = Forwarder.Step(address(vault), 0, abi.encodeCall(Vault.harvest, ()));
        steps[2] = Forwarder.Step(address(vault), 0, abi.encodeCall(Vault.withdraw, (WEALTH, address(0))));
        wallet.batch(steps);
        vm.warp(T0 + 1 hours);
        uint256 beside = _withdraw(alice, shares);

        // THE HARM, in units
        assertGt(alone, 1_089 * ONE, "POC: control, the holder's yield is about 90 tokens");
        assertGt(alone - beside, 89 * ONE, "POC: what the holder lost of it");
        assertGt(token.balanceOf(address(wallet)) - WEALTH, 89 * ONE, "POC: what the attacker took");
    }
}
```

Run the proofs alone, in a build of their own. The filter keeps the inherited suite out of the run:

```bash
FOUNDRY_TEST=audit-poc FOUNDRY_SCRIPT=audit-poc FOUNDRY_OUT=out-poc FOUNDRY_CACHE_PATH=cache-poc \
  forge test --match-test '^test_POC_'
```

**The guarantee test** asserts the PROMISE in the suite that owns the behaviour. It is red while the bug is open, on
its assertion and never on its setup, and green after the fix with its body unchanged. Its body must be able to turn
green under every fix somebody may choose: one fix refuses a step of the attack, so the refused transaction is a
branch in which the keeper harvests as in the control; another releases the yield over time, so both runs wait an hour
before the holder leaves. While the finding is open its notice carries the finding's id beside its own, as below. When
the fix lands, delete the proof, take `(F-1, guarantee)` out of the notice and leave the body as it is. The function
uses `Forwarder` of the kit and `Vault`.

Add to: `test/vault/VaultHarvest.t.sol`

```solidity
    /// @notice VH13 (F-1, guarantee): a deposit around a harvest takes nothing of the yield its holders earned.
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
```

## 10. The line of the generated tests list

`audit/TESTS-LIST.md` is written by `scripts/tests_list.py` of this skill and never by hand. It has one line per test:
the function's name, then the first line of its notice.

```text
- `test_VD6_aDonationDoesNotMoveTheSharePrice`: VD6: tokens sent straight to the vault do not change what a deposit mints.
- `testFuzz_VW4_aRoundTripNeverPaysAProfit`: VW4: a deposit taken out at once never pays a profit, and costs at most one share's worth of rounding.
- `invariant_VI4_nothingAppearsAndNothingIsLost`: VI4: what came in is what went out and what is still there, to the unit.
```

Above the lines of each file stand the file's path, the first line of the suite's own `@notice` (its purpose) and its
id families. The list is what the next writer searches before writing a test, and it holds nothing else. That is why
the whole promise stands on the notice's FIRST line: a second line is not printed, and a promise cut in half reads as
another promise.
