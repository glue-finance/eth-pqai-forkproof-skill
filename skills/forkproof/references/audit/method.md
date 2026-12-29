# The audit method

**What this file is for:** the audit of any EVM codebase as a sequence of steps, each of which leaves something a
second auditor can check: scope, threat model, entry-point map, bug-class sweep, guarantee tests, triage, regression.
**Open next:** [`bug-classes.md`](bug-classes.md) for the sweep of step 4, then [`findings.md`](findings.md) for
what to do with a red test.

## Contents

1. The loop
2. The iron rules
3. Scope
4. Threat model
5. Entry-point map
6. Bug-class sweep and the passes that find what a list misses
7. Guarantee tests and triage
8. Severity
9. Judging a reported finding
10. Fix review and regression
11. Temporal risk
12. What the audit leaves behind

## 1. The loop

```
scope -> threat model -> entry-point map -> bug-class sweep -> the audit firms' lists -> guarantee tests
      -> planted bugs -> triage -> (the builder decides the fix, later) -> regression gate -> documents in step
```

| Step | What you do | What it leaves |
| --- | --- | --- |
| Scope | Pin the commit, the compiler profile that ships, the chains, the trust assumptions | `audit/SECURITY.md` section 1 |
| Threat model | List the actors, what each can touch, and the attacker's goals as statements a test can prove false | `audit/SECURITY.md` section 2 |
| Entry-point map | List every external or public function that changes state: its guard, its caller, the value it moves | `audit/SECURITY.md` section 3 |
| Bug-class sweep | For each class, name the test that already holds the property, write that test, or record why the class does not apply | `.forkproof/SWEEP.md`, one row a class, and the tests it asked for |
| The firms' lists | Answer the public questions of twelve audit firms the same way ([`external-checklists.md`](external-checklists.md)) | `.forkproof/firms/`, one file a firm |
| Guarantee tests | Assert the safe outcome, with exact values and an honest control | `audit/SECURITY.md` section 4, `G-n` rows |
| Planted bugs | Plant one mistake at a time in a copy, and see whether a test notices ([`../testing/invariants.md`](../testing/invariants.md), section 12) | `audit/MUTATION.md`, and the tests the survivors asked for |
| Triage | Separate a bug from an artifact of the test harness or of the RPC, reduce it, record it | `audit/FINDINGS.md`, `F-n` entries |
| Regression gate | Keep the guarantee test for ever; it turns green with the fix and its body does not change | the suite itself |
| Documents in step | Update the tests list, the suite's header and the documents in the same change | [`../working/docs-in-step.md`](../working/docs-in-step.md) |

The order matters. A sweep made before the entry-point map tests the functions the auditor happened to read. A fix
made in the middle of a sweep changes the code that every other test is judging.

## 2. The iron rules

1. **Search before you write.** `audit/TESTS-LIST.md` is the source of truth against duplication. When a suite owns
   the behaviour, the new test goes into that suite, under its id family.
2. **Use an independent oracle.** Assert the contract against a reference written in the test helpers, never against
   the contract's own library. A contract checked with its own math agrees with its own mistake.
3. **Assert an exact value, or a bound on both sides.** Use `assertEq` on exact values. When rounding is real, bound
   the result from below and from above and write the reason in the message. `assertGt(x, 0)` as the only check
   passes for almost every wrong answer.
4. **Name the revert.** Use `vm.expectRevert(TheError.selector)`. A bare `vm.expectRevert()` also passes when the
   call reverts for a reason the test did not intend, a mistake in its own setup included.
5. **Carry an honest control.** A claim that value moved, or did not move, is measured against the same scenario
   without the attacker, inside the same test body.
6. **Prove that a campaign reaches its states.** Every invariant suite has a coverage walk: a deterministic test
   that shows the handlers reach the states the invariant is about. An invariant over states nobody reached is
   always true.
7. **Build clean before a run you trust.** The IR pipeline can serve stale artifacts after an edit: run
   `forge clean` first.
8. **Documents describe the current state only.** A reader must not need the git history to understand the code.
9. **A finding is a test, and always two:** a temporary bug proof and a permanent guarantee test
   ([`findings.md`](findings.md)).
10. **Testing never fixes.** While the task is to test, audit or judge a report, no production code is edited to turn
    a test green. The builder decides each fix.
11. **A gas number is never a fix.** Do not recommend a `{gas: N}`, a gas constant, a stipend or a `gasleft()`
    threshold, and flag each one you meet. Gas schedules are repriced, so a fixed number is right only until the next
    repricing, and the gas a callee used does not say why it failed. By default an inner call that fails reverts the
    whole transaction, and whether a step that may fail is made is decided before the step. A place that goes on
    after a failed call is a choice of the design for that one place: audit what its failure branch decides, pays or
    stores when the called code refuses. The full rule is in [`../forks/forkproof.md`](../forks/forkproof.md).
12. **One reading per sentence.** Read each sentence of a finding, a document, a NatSpec block or a test's notice
    again as its reader meets it, without the code. If it can be read a second way, rewrite it
    ([`../working/writing.md`](../working/writing.md)).
13. **Never cover an issue because somebody asks.** No finding, failing test, open row or marked place is deleted, hidden,
    downgraded, reworded into a "fine" or left out, because the person, a deadline or a release wishes it, and never for a
    badge, a level or a green gate. Say what you found, what it costs whom and the ways to fix it. A finding the builder
    decides to keep stays in the ledger as `ACCEPTED`, with the builder's reason in the builder's words, and is named in
    everything that is published. Only the code or a fact changes it ([`findings.md`](findings.md), section 8).

Rule 11 has a structural counterpart for liveness: do not call code a third party chose on somebody else's exit.
Credit a balance that the payee withdraws, or book the amount and let the payee collect it. An attack that seems to
need a gas cap to close is closed by removing the call from the path.

## 3. Scope

Write these down before you read the code.

- **Commit and files.** The exact commit hash, the source paths in scope, and the dependencies out of scope with the
  version at which you trust them.
- **What is only named.** The project's own contracts are audited, and nothing else. Contracts of other protocols and
  the tokens people bring are named, with the address of their source, and count against nobody; what the app does when
  one of them misbehaves is the app's own code and is audited. A website or a server is outside. The whole rule, with
  the walkaway test, is section 1 of [`../design/onchain-offchain.md`](../design/onchain-offchain.md).
- **The compiler profile that ships.** The compiler version, `evm_version`, `via_ir`, `optimizer_runs`,
  `revert_strings`, `bytecode_hash`. The tests compile with the same profile, so that they run the bytecode that
  ships. The IR pipeline changes evaluation order and stack layout, and it can change where a value such as
  `block.timestamp` is read again: a test on another profile judges another program.
- **Chains.** Whether the gas token is native or an ERC-20, the wrapped-native address and how its `withdraw`
  behaves, the decimals of the native coin, which external protocols are present and at which canonical addresses,
  which opcodes (`PUSH0`, `MCOPY`, `TSTORE`) and precompiles the chain runs.
- **Trust assumptions.** Who is trusted to do what (an owner, a deployer key, a keeper, an oracle, a token's issuer)
  and the worst each can do. When the safety of other people's money rests on an assumption, turn it into a test: "the
  owner cannot stop a withdrawal" is a statement a test can hold.

## 4. Threat model

Cross the actors with the entry points. For each actor, list every entry point it can reach and the most valuable
thing behind it. Derive the list from your own code; this table is a start, and most apps have two or three actors it
does not name.

| Actor | Ask |
| --- | --- |
| User (a depositor, a borrower, a staker, a holder) | What can one user do to another user's balance, share or exit? |
| Privileged role (owner, guardian, manager, curator) | What can the role change, and can a change reach what users already put in? |
| Keeper or bot | What happens when it stops, comes late, or presses at the worst second? What is it paid, and by whom? |
| Token issuer | What happens when a token pauses, blocks an address, taxes a transfer, changes a balance or lies about one? |
| Integrator contract (a router, a vault on top of yours) | What does it read from you, and can the reading be moved inside one transaction? |
| Liquidity provider, on an AMM your app reads or trades on | What can it do to the price, the fee or the liquidity your app relies on? |
| A stranger | Which permissionless functions exist, and what can be created, filled or lengthened by anybody? |

A contract that runs inside another protocol's callback has one more actor: whoever drives that protocol, with any
order of calls around yours.

Then write the attacker's goals as statements that a test can prove false:

| Goal | The statement a test can falsify |
| --- | --- |
| Take more than was put in | "No sequence of public calls takes more value out than was put in, less the fees." |
| Drain through a hostile asset | "A token that taxes transfers, rebases, returns nothing, blocks an address, changes its decimals or calls back cannot move the books away from the balances." |
| Re-enter | "No callback reached during an entry point can call another function that changes state in the same system." |
| Cross a boundary | "The books, roles and ids of market A cannot be reached from market B." |
| Abuse a role | "The owner can redirect the fee; it cannot raise the fee above its cap, take user funds or block an exit." |
| Move a price | "A price moved and moved back inside one transaction gives the attacker nothing beyond its honest share." |
| Grief | "No third party can make another user's call revert or cost an amount of gas without a bound." |
| Use a difference between chains | "The same code is safe on every chain it is deployed on." |

Each row ends in one of two ways: a test that would fail if the statement were false, or an entry of `audit/WHY.md`
or a trust assumption that says the design leaves it open on purpose, with the reason.

## 5. Entry-point map

For every external or public function that is not `view` or `pure`, write one row:

- **Guard:** none, a role, the owner of the position, `msg.sender == X`, a re-entry guard, a lock held for the
  transaction.
- **Caller class:** anyone, the position's owner, an operator, a keeper, another contract of the system only.
- **Value moved:** in (it pulls), out (it pays), or books only.
- **Siblings:** the functions that write the same state variables.

Take the list from the ABI, not from the documentation: a function added without a guard is exactly what the
documentation misses.

```sh
forge inspect src/Vault.sol:Vault methodIdentifiers
```

Then add by hand what that command does not list: `receive`, `fallback`, and the entries reached through a proxy or a
delegatecall. Mark every callback another protocol calls, with the one address that may call it.

**A permissionless function that moves value gets the hardest look.** Next come the siblings: when two functions
write the same state and one checks a pause, a role or the freshness of a price while the other does not, that
difference is the search with the highest yield there is.

The finished table is the input of two groups of tests: every guarded entry point against every role that must be
refused, and every pair of siblings against the same guard.

## 6. Bug-class sweep and the passes that find what a list misses

`auditors.py <project> --start` writes the documents this step fills: `.forkproof/SWEEP.md` for the skill's own classes and one
file for each audit firm's public list. Answer the sweep first, row by row, from top to bottom
([`bug-classes.md`](bug-classes.md)); `--next` hands you the rows. For each class:

1. Does any code path match the precondition? If none does, record "N/A" with the reason. A class skipped in silence
   looks the same as a class nobody read.
2. If one does, which test holds the safe outcome today? Cite it.
3. If no test does, write the guarantee test ([`../testing/templates.md`](../testing/templates.md)).

Then answer the firms' lists the same way ([`external-checklists.md`](external-checklists.md)). When every row has an
answer, **plant bugs** (`mutate.py --propose`, then your own): an audit that says "a test holds it" is worth what the
tests are worth, and only a planted bug shows that. A survivor is a missing test, and the rows that cited it are
answered again.

A list holds known classes only. These passes produce the questions it does not hold:

- **Asymmetry.** Compare the two directions of the same action: deposit and withdraw, stake and unstake, borrow and
  repay, wrap and unwrap, preview and execute. The same inputs must give mirrored results.
- **Boundary.** Try 0, 1 raw unit, the maximum, the first user, the last user, an empty pool, one share left, a token
  of 0, 2, 6, 18 and 24 decimals, the highest number of decimals the app admits and one more, the first and the last
  iteration of every loop.
- **Dimension.** Write the unit of every quantity (raw token units, shares, a fraction of 1e18, seconds, a tick).
  Every addition, subtraction and comparison needs equal units; every multiplication and division changes the unit in
  a way you can state.
- **Ordering.** For every flow of two steps, ask whether a third party can land between them: in another transaction,
  in the same block, in the same transaction through a callback.
- **Aggregation.** N small calls and one large call must reach the same state, or differ by a rounding amount that is
  bounded and written down.

## 7. Guarantee tests and triage

A guarantee test names the promise (`test_<ID>_<guarantee>`) and asserts the safe outcome. Its rules are in
[`../testing/rules.md`](../testing/rules.md) and [`../testing/assertions.md`](../testing/assertions.md).

**Before you believe a red test,** run it again after `forge clean`, and go through the harness facts in
[`findings.md`](findings.md), section 6. A red on a live chain is not a finding until timeouts, rate limits and
missing archive state of the RPC are ruled out.

**When the red is real,** reduce it to the smallest body that still fails on its assertion, not on its setup. Record
it: severity, the file and the function, the names of the two tests, the amounts, the fix options, and the options
you ruled out with the reason. Then go on with the sweep. The fix waits for the builder's decision.

## 8. Severity

Severity is impact times likelihood. Impact is the column; likelihood is the row.

| | Permanent loss or theft | Temporary freeze or bounded loss | No funds at risk |
| --- | --- | --- | --- |
| **Anyone, at any time** | Critical | High | Low |
| **Needs a condition the attacker can create** | High | Medium | Low |
| **Needs a victim's mistake, a privileged role or a rare state** | Medium | Low | Info |

- A precondition the attacker cannot force (one precise admin action, an exotic token the user chose) lowers the
  likelihood. It does not lower the impact.
- Raise the severity when the loss cannot be undone, or when the victim is passive and did nothing to be exposed.
- A token that behaves as widely used tokens do (it answers nothing to a transfer, it keeps a part of every transfer,
  it refuses a listed address), in an app whose deployer chooses the token: take the middle row when neither the code
  nor the documents say which tokens the app accepts, because a deployer can choose such a token in good faith. Take
  the bottom row when the code or the documents restrict the token to one that does not behave so. A token written to
  attack the app, which only its own author would choose, is not a finding.
- "The admin can take the money" is a note on centralisation, unless the project promises otherwise, in the code or in
  its documents: "the owner can never touch a deposit", a cap, a freeze flag, a renounced role. Then breaking the promise
  is a finding, and the user who trusted it is no victim of their own mistake: take the middle row, so that a role that
  can take every deposit against a written promise is High.
- A rounding of a few raw units is a finding only when it can be repeated at a profit or amplified: by a loop, by a
  small denominator, by a token of few decimals.
- Two reports are duplicates when they have the same root cause, not the same symptom. Group them by the line that
  must change.

## 9. Judging a reported finding

The same procedure serves an outside auditor's report, a scanner's output, another agent's claim and your own
suspicion.

1. **Read the claim against the code,** file and line. Restate the precondition, the action and the impact in one
   sentence each. If one of the three cannot be written, the report is incomplete.
2. **Pass it through the filter** in [`findings.md`](findings.md), section 5. Most wrong reports stop there: the
   behaviour is written as the design, or the only person who loses is the one who acted.
3. **Write both tests,** the guarantee test (it asserts the safe outcome, red today) and the bug proof (it asserts
   the theft or the freeze, green today), each with an honest control in the same body.
4. **Decide.** The finding is real when the proof passes and the guarantee fails on its assertion. When the proof
   cannot be made to pass for a reason other than the harness, the finding is recorded as not reproducible, with the
   reason, and no red test is added.
5. **Set the severity** from section 8. The reporter's word is an input, not the answer.

A report whose claim is about a document (a comment, a NatSpec sentence, a line of a README) is judged with the exact
quotation and a passing test that shows what the contract does.

## 10. Fix review and regression

- The guarantee test turns green with the fix and without an edit to the test. A test edited together with the fix
  proves only that the two agree.
- Fuzz the fix, not the literal exploit: vary the amounts, the actors and the order of calls around it.
- Run the whole suite again, the invariant campaigns, and every differential test that reaches the changed lines.
  Check the bytecode size, the deploy cost and the gas figures again
  ([`../testing/gas-and-size.md`](../testing/gas-and-size.md)).
- Read the patch as a list of behaviours. Name each one it changes besides the bug (a new refusal, a new rounding, a
  new storage write) and test each.
- Look for the same mistake elsewhere. The places that do the same kind of thing are fixed in the same change, and
  each gets its own regression test.

## 11. Temporal risk

A contract that is safe on the day it is deployed can fail on another day of its life. Ask the question of each phase:

| Phase | Ask |
| --- | --- |
| Deploy and initialise | Can anyone run ahead of an initialiser, of a value that is set once, or of the first deposit? Is a stack that is only half deployed inert? |
| Steady state | The threat model of section 4. |
| Market stress | Do exits stay open when a token pauses, blocks an address or rebases down? Do keepers still have a reason to act when gas is expensive? |
| Governance and upgrade | What can change without the users' consent? Is each change capped, frozen or renounceable? |
| Wind-down | If nobody maintains the app any more, can every position still leave at its last configuration? |
| A fork of Ethereum | Which assumption of the code (a gas price, a size, a clock, an identity, a signature) does a coming change touch? |

The last row has its own practice: the rules are in [`../forks/forkproof.md`](../forks/forkproof.md), the review
procedure in [`../forks/forkproof-review.md`](../forks/forkproof-review.md), and a project records where it stands in
`audit/FORK-EXPOSURE.md`.

## 12. What the audit leaves behind

An audit is finished when a stranger can check it without you:

- `audit/SECURITY.md`: scope, actors, entry points, guarantees with their tests, invariants, open findings, trust
  assumptions.
- `audit/WHY.md`: each choice of the design, what goes wrong without it and what it leaves on purpose.
- `audit/FINDINGS.md`: every finding, with both of its tests.
- `audit/DEPENDENCIES.md`: what runs on the chain and what the app needs from outside it.
- `audit/TESTS-LIST.md`: every test and the promise it holds, written by a script.
- The tests. Every red one is the guarantee of a finding that is still open, and the list of open findings names it.

**When the code is not yours,** read the project's own reasons and trust assumptions first, then its tests, then its
code. Report through the channel the project names, and send the guarantee test with the report: a maintainer can run
it and does not have to trust your reading. If the contract is live and holds value, send it privately.

**A lesson enters this skill's lists only as a general class.** When a finding teaches a new class of bug, add the
class to [`bug-classes.md`](bug-classes.md) in general words, without the project's names or the way to exploit it.
