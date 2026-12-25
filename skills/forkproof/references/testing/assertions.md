# How to assert

**What this file is for:** where the expected figure comes from, how to bound a rounding, how to write an honest
control, a typed refusal and an event check, and how to recognise an assertion that proves nothing.
**Open next:** [templates.md](templates.md) for whole test files, [invariants.md](invariants.md) for statements that
hold over sequences.

The examples use a small vault: `deposit(assets, receiver)` mints shares, `withdraw(shares, receiver)` burns them and
pays the asset, both rounding down, and `harvest()` brings yield in.

## Contents

1. Where the expected figure comes from
2. Exact values, and rounding with its direction
3. Honest controls
4. Typed refusals
5. Events
6. Reads against their entry points
7. Conservation and bystanders
8. What a vacuous assertion looks like

## 1. Where the expected figure comes from

An expected figure is worth something when it can disagree with the contract. In order of strength:

| Source | Example | Weakness |
| --- | --- | --- |
| A literal worked by hand | `assertEq(paid, 99_900e6)` | one point only |
| The outside world | the token's own `balanceOf`, the host protocol's own record | says what moved, not what should have |
| The control: the same run without the attacker | `assertEq(paid, alone)` | silent about a mistake that is in both runs |
| A reference written from the specification | the rule restated with a plain full-precision multiply-divide | can repeat a misreading of the specification |
| The contract's own library or view | `vault.previewWithdraw(s)` | cannot disagree about the shared part: not an oracle |

Use two of them together: a reference across a fuzzed range, and a literal at one point that checks the reference.

Write a reference this way:

- From the specification or the documentation, never by copying the contract's function. Restate it with another
  library (`test/kit/Reference.sol`, or a well-known one) and, where you can, with another shape: a loop over seconds
  against a closed formula, a sum over holders against a running total.
- Give it a self-test: two or three cases worked by hand, written as literals, in a suite of its own.
- Feed it what the test did (amounts, times, order), not what the contract stored. A reference that reads the
  contract's accumulator repeats the accumulator's mistake.
- When a figure lives in another protocol (a pool's fee owed to a position), take that protocol's own answer, read
  before the call.

## 2. Exact values, and rounding with its direction

`assertEq` first. When a result is rounded, the assertion says how wide the gap can be, on which side, and why:

```solidity
/// @notice VWD3: a deposit made by a stranger never lowers what a withdrawal pays.
///         It can raise it, by at most the value of one share unit: the stranger's shares are rounded down.
function test_VWD3_aStrangersDepositNeverLowersAWithdrawal() public {
    uint256 shares = vault.sharesOf(alice);
    // The value of one share unit, rounded up, before the stranger comes
    uint256 oneShare = (vault.totalAssets() + vault.totalShares() - 1) / vault.totalShares();

    // CONTROL: the same withdrawal without the stranger, from one snapshot
    uint256 snap = vm.snapshotState();
    vm.prank(alice);
    uint256 alone = vault.withdraw(shares, alice);
    vm.revertToState(snap);
    assertGt(alone, 0, "VWD3 control: the withdrawal pays");

    // THE SEQUENCE: a stranger deposits first
    vm.prank(stranger);
    vault.deposit(5_000e6 + 1, stranger);

    // THE GUARANTEE: what the stranger loses to rounding stays with the holders, so the error is on one side only
    vm.prank(alice);
    uint256 paid = vault.withdraw(shares, alice);
    assertGe(paid, alone, "VWD3: never below the control");
    assertLe(paid, alone + oneShare, "VWD3: above it by at most one share unit's value");
}
```

- Say who gains from the rounding. A fee is usually rounded up and a payout down, so that dust stays with the holders
  who remain. A bound that allows either side also accepts the payout that takes one unit too many on every call.
- Derive the width. "Two divisions, one unit each" is a reason; `1e10` "to be safe" is not.
- Run a rounding bound at several decimals, 0 included if the app admits such a token. A gap of one raw unit is dust
  at 18 decimals, and at 0 decimals it is a whole token.
- Size the difference you want to see. A control that differs from the attack by one unit can round to the same
  result; choose amounts whose effect is well above one unit, and say in the message how far apart the two must be.

## 3. Honest controls

A control answers: "what would have happened without the thing I am testing?" It runs in the same test body, from the
same snapshot, so everything else is equal.

1. `uint256 snap = vm.snapshotState();`
2. Run the honest scenario and measure.
3. `vm.revertToState(snap);`
4. Assert that the control did something: it paid, it landed.
5. Run the scenario under test, measure, compare.

**One difference.** The control and the tested run differ in ONE thing. A withdrawal of more shares than exist AND
more than the caller holds is refused for one of two reasons, and a notice that names one of them may name the wrong
one.

**The control of a refusal** is the same call where it must land: the same arguments sent by the caller the rule
allows, or the same caller one second later.

**A matched stake for an attack on a reward.** Someone who tries to earn more than their time and their stake is
compared with a second user who holds the same stake, opened in the same second, and does not use the trick. A figure
read from the contract is not a control, because the attack may have moved it.

**Value that waits.** When value rests before it is booked (a fee collected now and shared later), test who receives
it. Take one snapshot while it waits, book it without a newcomer, then again with a large newcomer who arrives just
before and leaves just after. The holder's pay is identical and the newcomer receives none of it.

**A control must be able to stay green after a fix.** When a possible fix would REFUSE the step your test makes after
the attack, accept that typed refusal as one branch and assert the guarantee on the branch that lands. Otherwise a
correct fix turns the guarantee red and somebody has to rewrite it.

What a snapshot does not undo: an expected-call count, a mocked call and recorded logs
([compiler-pitfalls.md](compiler-pitfalls.md)). What it does undo, to many people's surprise: the test contract's own
storage. An array the test filled after the snapshot is empty again.

## 4. Typed refusals

```solidity
/// @notice VWD4: a withdrawal of more shares than the caller holds is refused by the vault, and nothing moves.
function test_VWD4_aWithdrawalAboveTheBalanceIsRefusedWhole() public {
    uint256 shares = vault.sharesOf(alice);
    uint256 held = asset.balanceOf(address(vault));

    // CONTROL: exactly what she holds lands
    uint256 snap = vm.snapshotState();
    vm.prank(alice);
    assertGt(vault.withdraw(shares, alice), 0, "VWD4 control: her whole balance is paid");
    vm.revertToState(snap);

    // ONE unit more
    vm.expectRevert(NoFunds.selector);
    vm.prank(alice);
    vault.withdraw(shares + 1, alice);

    assertEq(vault.sharesOf(alice), shares, "VWD4: her shares are untouched");
    assertEq(asset.balanceOf(address(vault)), held, "VWD4: the vault paid nothing");
}
```

- An error with arguments is expected with its arguments: `abi.encodeWithSelector(TooLate.selector, deadline)`.
- An error raised by the dependency can reach you wrapped in the dependency's own error. Decode the wrapper and assert
  the inner selector, or the test accepts every failure of that call.
- Say whose refusal it is, in the notice. "The token refuses the transfer, so the vault reverts with `BadAsset`" is a
  different promise from "the vault refuses the amount".
- **The order of refusals is a behaviour too.** When two rules are broken at once, one error comes first. Pin the
  order with calls that break two rules, each rule alone as the control, wherever a caller or another contract
  branches on the error.
- After a refusal assert that the state is unchanged. A revert undoes the contract's own writes; the assertion is
  there for the callers that catch, for `try` branches, and for a refusal that turns out to be a silent return.

## 5. Events

An indexer, a user interface or an accountant reads only the events, so a missing or wrong event is a bug even when
every balance is right.

- Assert every field, the indexed ones included, and the emitter's address.
- Assert that an event is absent where it must be: a credit of zero announces nothing, a refused call announces
  nothing.
- For the books, rebuild them from the events alone: add up every event of a random run and compare the result with
  the contract's storage. A flow that moves value and announces nothing shows up at once.
- When a payout can take two shapes (sent to the wallet, or credited because the wallet refused it), assert the event
  of the shape that happened and the absence of the other one.

`vm.recordLogs` keeps no log of a call that reverted. A helper that calls `vm.getRecordedLogs` empties the recording
of the test that called it: record once per body.

## 6. Reads against their entry points

A view that says what a call will do is a promise. Test it as one:

```solidity
/// @notice VWD6: `previewWithdraw` is what `withdraw` pays in the same second, to the unit.
function testFuzz_VWD6_thePreviewIsThePayout(uint256 shares) public {
    shares = bound(shares, 1, vault.sharesOf(alice));
    uint256 quoted = vault.previewWithdraw(shares);
    vm.prank(alice);
    assertEq(vault.withdraw(shares, alice), quoted, "VWD6: the preview is the payout");
}
```

- Compare over random states where the call lands AND where it is refused. A quote of a refused call answers what its
  documentation says, usually zero, beside the call's own revert.
- A figure shown to a user is net of every fee the call takes, with the call's own rounding.
- A view that is a lower bound by design is asserted equal where nothing is left out, and as a lower bound with the
  exact gap where something is.
- A view read in the middle of a call (from a receiver's code, during a payout) sees half-written state. Decide what
  it answers there, and pin it: other contracts price on it.
- When two contracts show the same outside fact (a token's symbol in a card and in a wrapper), assert that they agree
  for every shape of answer the token can give.

## 7. Conservation and bystanders

- **Conservation.** After a body that moves value: what the contract holds equals the sum of what it owes, per asset,
  and what left one party arrived at another, the fee and the dust included. If a sum does not close, say where the
  missing unit is.
- **A bystander.** Beside the actors of the test, somebody holds a position and does nothing. After the attack their
  balance, their record and what their exit pays equal the run without the attack, to the unit. For a contract that
  serves many assets, put the bystander in another asset.
- **The words the call may touch.** The strongest form: the test declares which storage words the call may change, and
  every other changed word is red, whoever's it is. A write into somebody else's record is then seen also when no
  balance moved yet. The kit's `TouchList` does it, and names the word that was not declared:

  ```solidity
  using TouchList for TouchList.List;

  /// @notice VT1: a deposit changes the two totals, the receiver's shares and two balances, and no other word.
  function test_VT1_aDepositChangesFiveWords() public {
      TouchList.List memory may;
      // Name a view instead of working out a slot: the words it reads are declared
      may.behind(address(vault), abi.encodeCall(vault.totalShares, ()));
      may.behind(address(vault), abi.encodeCall(vault.totalAssets, ()));
      may.behind(address(vault), abi.encodeCall(vault.sharesOf, (alice)));
      may.behind(address(token), abi.encodeCall(token.balanceOf, (alice)));
      may.behind(address(token), abi.encodeCall(token.balanceOf, (address(vault))));
      TouchList.start();
      _deposit(alice, 10 * ONE);
      (uint256 changed, uint256 idle) = may.stop();
      assertEq(changed, 5, "VT1: the words the call changes");
      assertEq(idle, 0, "VT1: and the list names no other");
  }
  ```

  `word` declares one slot, `whole` a contract the test is not about, `coin` an account whose balance of the native coin
  may move. The last assertion keeps the list tight: a word that is declared and never changes would let a wrong write
  through. Several fields packed in one word are declared together, so assert the neighbours beside the list. It cannot
  see transient storage or nonces.

## 8. What a vacuous assertion looks like

Each of these is green on a broken contract.

| Assertion | Why it proves nothing | Write instead |
| --- | --- | --- |
| `assertTrue(paid > 0)` alone | any payout passes, a tenth or ten times the right one | the exact figure |
| `assertEq(vault.totalAssets(), vault.totalAssets())`, often hidden behind two helpers | one source on both sides | the token's balance against the books |
| `assertEq(paid, MathLib.toAssets(shares, ...))` | the contract calls the same library | an independent reference |
| `vm.expectRevert()` with no selector | a wrong setup reverts too | the typed error, and a control that lands |
| `assertApproxEqRel(paid, expected, 0.01e18)` | hides a loss of one percent on every call | a bound in units with its reason |
| `if (ok) assertEq(...)` with no count | a run where nothing ever landed is green | count the landings and assert that there were some |
| A fuzz test whose `vm.assume` drops nearly every case | only the easy cases are left | `bound`, and the hard case as its own test |
| An invariant whose handler reverts on every call | nothing happened, so nothing broke | the coverage walk |
| A struct compared with itself after an alias (`Setup memory b = a;`) | `b` is the same memory as `a` | read it again from the contract, or copy field by field |
| An attack whose effect rounds to zero | the control and the attack agree by rounding | amounts whose effect is far above one unit |

One question finds most of them: **"what is the smallest bug that would leave this line green?"** If the answer is a
bug you would not ship, the line is not finished.
