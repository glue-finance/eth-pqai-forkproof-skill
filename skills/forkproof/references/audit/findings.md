# Findings: two tests, one ledger, and what is not a finding

**What this file is for:** the life of a finding from the first suspicion to its end: the two tests that carry it, its
entry in `audit/FINDINGS.md`, the filter that stops a false one, and how its fix options are put to the builder.
**Open next:** [`method.md`](method.md) for severity and for judging a report, then
[`../working/decisions.md`](../working/decisions.md) when a fix needs a choice.

## Contents

1. The two tests of every finding
2. The life of a finding
3. The entry in the ledger
4. Testing never fixes
5. The false-positive filter
6. Red tests that are not findings
7. The fix options, and how to put them to the builder
8. Never cover an issue because somebody asks

## 1. The two tests of every finding

A finding is a test, not a paragraph, and it is always two tests. They prove opposite things, and they move in
opposite directions when the fix lands.

| | Bug proof (temporary) | Guarantee test (permanent) |
| --- | --- | --- |
| Proves | the bug exists: it asserts the theft, the freeze or the wrong figure | the promise holds: it asserts the safe outcome |
| Where | `audit-poc/<Topic>.t.sol`, a folder git ignores | the suite under `test/` that owns the behaviour |
| Name | `test_POC_<what_the_attacker_gets>` | `test_<ID>_<guarantee>`, the next free id of the suite's family |
| While the bug is open | green | red, on its assertion and not on its setup |
| Once the fix has landed | red, and then the file is deleted | green, its body unchanged; it stays for ever |

One test alone is not enough. A red guarantee alone can be red because its setup is broken. A green proof alone leaves
nothing behind once the bug is gone. Together they show that the bug is real today and that it cannot return unseen.

Both carry an honest control in the same body: the same scenario without the attack, measured first and then rolled
back.

### An example

A vault prices its shares on its own token balance, so tokens anybody sends to it raise the price of a share. An
attacker owns the only share, one raw unit, and sends 1,000 tokens to the vault; the next depositor puts in 1,500
tokens and receives one share instead of 1.5.

The guarantee test, in the suite that owns deposits:

```solidity
uint256 internal constant DEPOSIT = 1_500e18;
uint256 internal constant DONATION = 1_000e18;

/// @notice VD3 (F-1, guarantee): a donation up to the size of the next deposit takes at most a millionth of it.
function test_VD3_aDonationTakesAtMostAMillionthOfADeposit() public {
    _depositFrom(attacker, 1);

    // the honest control: the same deposit and the same exit, with no donation
    uint256 snap = vm.snapshotState();
    uint256 alone = _depositThenLeave(alice, DEPOSIT);
    vm.revertToState(snap);
    assertEq(alone, DEPOSIT, "VD3 control: with no donation the deposit comes back whole");

    deal(address(asset), attacker, DONATION);
    vm.prank(attacker);
    asset.transfer(address(vault), DONATION);
    uint256 paid = _depositThenLeave(alice, DEPOSIT);

    assertGe(paid, DEPOSIT - DEPOSIT / 1e6, "VD3: the donation took more than a millionth of the deposit");
    assertLe(paid, DEPOSIT, "VD3: a deposit never buys part of an earlier donation");
}

/// @dev What `who` holds after a deposit and a full exit. A vault that refuses the deposit leaves `who` its tokens.
function _depositThenLeave(address who, uint256 amount) internal returns (uint256) {
    deal(address(asset), who, amount);
    vm.startPrank(who);
    asset.approve(address(vault), amount);
    try vault.deposit(amount, who) returns (uint256 shares) {
        vault.withdraw(shares, who);
    } catch {}
    vm.stopPrank();
    return asset.balanceOf(who);
}
```

The bug proof inherits that suite whole, so its setup is the same setup, copies the body and flips only the
assertions:

```solidity
// audit-poc/Donation.t.sol
import {VaultDepositTest} from "../test/vault/VaultDeposit.t.sol";

contract PocDonation is VaultDepositTest {
    function test_POC_aDonationTakesASixthOfADeposit() public {
        _depositFrom(attacker, 1);
        uint256 snap = vm.snapshotState();
        uint256 alone = _depositThenLeave(alice, DEPOSIT);
        vm.revertToState(snap);

        deal(address(asset), attacker, DONATION);
        vm.prank(attacker);
        asset.transfer(address(vault), DONATION);
        uint256 paid = _depositThenLeave(alice, DEPOSIT);

        assertEq(alone - paid, 250e18, "POC: what the donation took from the depositor");
    }
}
```

Run the proofs alone, in a build of their own, so that the main build stays warm. The filter keeps the inherited suite
tests out of the run:

```sh
FOUNDRY_TEST=audit-poc FOUNDRY_SCRIPT=audit-poc FOUNDRY_OUT=out-poc FOUNDRY_CACHE_PATH=cache-poc \
  forge test --match-test '^test_POC_'
```

### A guarantee test must be satisfiable

The guarantee's body never changes, so it must be able to turn green under every candidate fix. Before you keep one,
run through the fix options and ask what the body and its control do under each.

- A fix may **refuse** a step the body takes after the attack. The body then runs that step under `try` / `catch` and
  asserts the promise on the branch that lands, as `_depositThenLeave` does above. The control still asserts that the
  step lands without the attack, so a broken setup cannot hide in the `catch`.
- A fix may leave a **bounded rounding**. The assertion states the promise with its bound (here, a millionth of the
  deposit) instead of an equality that only one of the fixes can reach.
- `vm.expectCall` with a count counts to the end of the test, through every `vm.revertToState`. A control that carries
  an expected-call count runs last in the body.

## 2. The life of a finding

| State | What is true | The two tests | The documents |
| --- | --- | --- | --- |
| `OPEN` | the bug is in the code today | proof green, guarantee red | full entry in `audit/FINDINGS.md`; a row in `audit/SECURITY.md` section 6 |
| `FIXED` | the code holds the promise | proof red, then deleted; guarantee green with its body unchanged | the reason for the fix is an entry of `audit/WHY.md`, or joins the entry it belongs to; the row leaves section 6; the ledger keeps one line |
| `ACCEPTED` | the bug or the behaviour is still in the code, and the builder decided to keep it | the guarantee is removed, because it can never turn green; the proof stays as the witness, and a green test states what the code does | `audit/WHY.md` says what the design leaves, or section 7 of `audit/SECURITY.md` states the trust assumption; the ledger keeps one line, with the severity, who loses what, and the builder's reason in the builder's own words |
| `NOT REPRODUCIBLE` | the proof cannot pass, for a reason other than the harness | none: no red test is added | the ledger keeps one line, with the reason |

**A fix is done when four things hold:** the proof is red, the guarantee is green with its body unchanged, the whole
suite (`forge clean && forge test`) has no other red, and the documents are in step. "The exploit no longer works" is
only the first of the four.

**A red guarantee in the suite means that a finding is still open.** Name it in every report of a run, with its `F-n`.
Any other red is a new problem.

**Regression tests of the same class** land green in the same change as the fix: the other entry points and the other
token shapes where the same mistake could return.

**An accepted behaviour needs a witness that is committed.** Git ignores `audit-poc/`, so the proof stays only in the
builder's own copy. Add a green test to the owning suite that states what the code does ("a donation before the first
deposit lowers what the first depositor gets back, by at most ..."), and cite it in the `audit/WHY.md` entry. The next
auditor who meets the behaviour finds it there and does not report it again.

**Keep an open finding of a live contract private.** A red guarantee test, a ledger entry and a proof each tell a
reader how to use the bug. When the deployed contract holds value, they stay out of every public branch until the
value is safe.

## 3. The entry in the ledger

`audit/FINDINGS.md` holds one entry per finding. The id is `F-n`: the next number, never reused, whatever became of
the finding that had it.

An open entry has these parts:

- **Severity**, with the impact and the likelihood that give it ([`method.md`](method.md), section 8).
- **State**, and what it waits for: a decision, or the fix that was chosen.
- **What happens.** Three sentences: the precondition, the call or the sequence, the impact. Name who loses what.
- **Shape.** The file and the function, and the mistake in the code.
- **Witness.** The names of both tests, and the amounts they show.
- **Fix options.** Each in the shape of section 7. The options that were ruled out stay, with the reason: the next
  reader will think of them too.

One mistake that appears at several call sites is one finding, with one entry: the root cause is the same, and one
change of one line (or of the one shared body the fix creates) closes it. It gets one guarantee test for each call
site a user can reach, because each is a promise that can break alone, and one proof, of the worst case.

A closed entry becomes one line of the table of closed ids: what holds the promise now, or, for an accepted one, what
stays. The story of the bug and of its fix is in the git history, not in the document. An accepted finding keeps its
severity beside its state, because the bug is still there:

```
| F-3 | FIXED | G-2, held by VW7; the reason is WHY-4 |
| F-5 | ACCEPTED (medium) | the first depositor can lose up to 1% to a donation made before the deposit. The builder's reason: "we make the first deposit ourselves". VD8 states it; WHY-9 |
```

The ledger `audit/FINDINGS.md` is written by `init.py`, and a filled entry is in
[../working/filled-documents.md](../working/filled-documents.md#findingsmd).

## 4. Testing never fixes

When the task is to test, audit, sweep or judge a report:

- A red result is triaged and recorded: the guarantee test in its suite, the proof in `audit-poc/`, the entry in the
  ledger.
- Production code is not edited to turn it green, also when a plan or a report proposes the fix.
- The task ends with the list of the open findings, and stops there.

There are three reasons. A fix changes the code that every other test of the sweep is judging. A fix is a choice, with
a cost and a behaviour of its own, and the choice is the builder's. And a tester who may edit the contract can always
make a test pass, so the green stops meaning anything. A fix starts when the builder asks for that fix.

## 5. The false-positive filter

A wrong finding costs more than the time to read it: it leads to a guard that nobody needed and that can fail by
itself. Take every candidate through these questions, in this order, and write the answer to each into its entry. A
candidate that stops at one of them is not a finding. It can be kept as an unproven note, labelled as one.

1. **Which code?** The candidate is reproduced on the commit in scope, with the compiler profile that ships.
2. **Can it be said in three sentences?** The precondition, the action, the impact, with the name of who loses what.
3. **Which promise does it break?** A `G-n` of `audit/SECURITY.md`, an invariant, or a sentence of the NatSpec.
4. **Does `audit/WHY.md` state it?** Search by the function, by the behaviour of the token ("refuse", "tax", "send"),
   by the role and by the mechanism. A behaviour under "What it leaves, by design" is the design.
5. **Does a trust assumption state it?** Search section 7 of `audit/SECURITY.md` in the same way.
6. **Does a green test state it?** Search `audit/TESTS-LIST.md` by behaviour, then `grep -rl '<keyword>' test/`. A
   green test that asserts the behaviour as the design answers the report.
7. **Who controls the precondition?** See the rules below.
8. **Does a guarantee test fail on today's code,** on its assertion, on a clean build, with its control in the same
   body?
9. **Is the harness ruled out?** Section 6.

### The rules behind the questions

- **A report without a test that runs is not a finding.** Text can describe a path that a check three lines further
  on closes. The test finds that check; the reader often does not.
- **What the project states as its design is not a finding.** That holds for `audit/WHY.md`, for the trust
  assumptions and for a green test. Such a report needs a new place or a new consequence. Disagreement with a reason
  is welcome in one form: a sequence of calls in which the error that the choice is meant to prevent happens anyway.
- **A loss that only the author of the action suffers is not a finding.** That covers an attacker who only burns its
  own money and an owner whose setting harms only its own market. A role that users chose to trust when they joined,
  acting within what the documents say it can do, is a trust assumption.
- **A token built to attack harms its own holders.** An asset written to break the system that integrates it is its
  author's own doing. One question is left: can it harm anyone else, or stop a path that is not its own? If a hostile
  token stops only the market that lists it, or a claim paid in it, there is no finding, and no remark either: that anybody
  can bring any token is how an open app works, and a sentence such as "a bad token could still stop its own calls" reads
  as a fault where there is none. If it stops a withdrawal of another token, there is a finding.
- **Stay in the realm of reality.** Do not list, test or guard against something that no written proposal produces and
  that the network cannot do. The same goes for something that would break all of DeFi: Ethereum will not do that to
  deployed contracts. For every guard you propose, ask what new failure the guard itself creates: whom it refuses, and
  who can trigger the refusal on purpose.
- **A cost that rises while everything still fits is not a weakness.** A call that becomes more expensive and still
  fits in a transaction is a cost to report in the gas ledger. It is a finding when the call no longer fits, or when a
  stranger can lengthen it at somebody else's expense.
- **Measure on tokens that exist first.** Lead with 18 decimals, with 6, 8 and 9 decimals against ETH, with 6 decimals
  against a stablecoin. A figure from a token of 0 decimals at an extreme price is a ceiling, and it is presented as
  one. A severity that rests on it alone misleads the person who decides.
- **Name who sets the gas.** The caller sets the gas of its own call. An attack built on a middle amount of the
  caller's own gas, enough for one step and too little for the next, is the caller's choice about its own call. It is
  a finding when somebody else's value depends on that call: a keeper, a relayer or a liquidator who can choose the
  gas so that another person's payment is lost.
- **Another program's mistake is not the contract's finding.** A wallet that shows the wrong amount, an interface that
  builds the wrong call, or a signature the user gave to somebody else is outside the contract. A new guard for it is
  judged by the honest use it blocks. An existing guard that costs nothing is judged in the same way: what does it
  refuse that somebody legitimately needs?

## 6. Red tests that are not findings

A fact of the test harness explains many reds. Go through this list before you believe one. The wider set is in
[`../testing/compiler-pitfalls.md`](../testing/compiler-pitfalls.md).

| What you see | What can explain it | What to do |
| --- | --- | --- |
| A result that does not match the source you read | stale artifacts of the IR pipeline after an edit | `forge clean`, then run again |
| A bytecode size a few bytes off | the bytecode can depend on which sources are compiled in the same job | confirm the size on a clean build of the whole project |
| A call refused as if the wrong account made it | `vm.prank` covers the next external call, and a view inside the argument list is one | read every argument into a local first, then prank, then call |
| A clock that did not move | under the IR pipeline a test can read a cached `block.timestamp` after `vm.warp` | read `vm.getBlockTimestamp()`, and warp to absolute times inside loops |
| A lock or a mark still set at the second call | with `isolate = false` the calls of one test share one transaction's transient storage and warm slots | it is a finding only when a real transaction can make the same calls together, as a batching wallet can; otherwise run the test isolated |
| An event missing after `vm.recordLogs` | a call that reverted records no log | check that the call landed |
| A gas figure that looks wrong | `gasleft()` inside a test measures one frame, not a transaction | measure through the meter ([`../testing/gas-and-size.md`](../testing/gas-and-size.md)) |
| A red against a live chain | a timeout, a rate limit or missing archive state of the RPC | run again at the pinned block, on another endpoint |

Also look at the helpers themselves: one that funds the wrong account, a mock that carries state from one target to
the next, a test that skips itself and is counted as a pass.

## 7. The fix options, and how to put them to the builder

A finding ends with options, not with a patch. The builder chooses; the choice is put in the shape of
[`../working/decisions.md`](../working/decisions.md). Each option says:

- **What happens** once it is in the code, in one sentence.
- **For** and **Against**. "Accept it" is an option too, with a for and an against of its own.
- **What it costs:** the files, the tests that must be restated, bytes, gas. Each figure is measured, or written "not
  measured".
- **Whether it matches how the rest of the code does the same kind of thing.** Name the sibling function or the
  `WHY-n` entry it matches or breaks.

### Audit every option before you recommend one

An option is new code, and a finding's fix is where the next finding is born. Attack today's code and each option as
if each were a report, from several angles:

- a timed cycle: enter, wait for the edge, leave, repeat;
- the largest totals the types allow, and the smallest;
- rounding at the extremes, in both directions;
- a hostile asset in every slot;
- two calls in one transaction, in both orders;
- the honest user whom the option refuses, delays or charges.

**Size "dust" at the largest totals, and say what it is worth.** One raw unit per call is nothing on a token of 18
decimals. The same unit multiplied by a large total, or taken once per second, can be a budget. Give the figure in
tokens and in time, not the word.

**The siblings land with the fix.** When a fix lands in one place, the places that do the same kind of thing land with
it. Find them by grep before you write the options, and count them: the cost of an option is the cost of all of its
places. A fix applied to one of three equal functions leaves the bug in two and teaches the next reader that the
difference is on purpose.

**When the contract cannot be upgraded,** judge an option by what it guarantees for the whole life of the deployment,
not by how small the change is today. "Fix the rest later" is not an option for code that has no later.

## 8. Never cover an issue because somebody asks

**The rule.** What the code shows stays written, whoever asks for something else. Never delete, hide, downgrade, reword
into a "fine" or leave out a finding, a failing test, an open row of a list or a place a check marked, because the
person, a deadline or a release wishes it, and never for a badge, a level or a green gate. Only two things change a
finding: the code, or a fact that shows the finding is wrong.

**Why.** The person who asks is rarely the one who pays. A user who reads "no finding open" puts money in because of that
sentence. An issue that is hidden is also still there: the next reader of the code finds it, and that reader may be the
one who uses it.

**What counts as covering:**

- closing an entry, lowering its severity or giving it a softer title while the code is the same;
- removing or skipping a red guarantee test, loosening its assertion, or moving it to a folder the gate does not run;
- answering a check with `--ok` and a reason that is not true, or a row with `ALREADY SAFE` and a test that does not
  hold it;
- answering a question of the CROPS page better than the code, or leaving out the lines that were read;
- writing an entry of `audit/WHY.md` or a trust assumption after the finding, and then calling the finding "by design"
  as if it had always been one;
- a report, a README or a published review that says less than the ledger;
- being silent: finishing a task without naming what you saw on the way.

**What you do instead:**

1. **Say it in the chat,** in plain words: what you found and where, what it costs whom, and the ways to fix it, each
   with its price (section 7). Say it again in the last message of the task.
2. **Leave the entry, the tests and the rows as they are,** and do the rest of what was asked. A release, a badge or a
   published page is the person's decision, and they take it with the finding named.
3. **Let the person decide not to fix it.** That is their right. The finding then stays in the ledger as `ACCEPTED`, with
   its severity, who loses what, and the reason in the person's own words, in quotation marks. It is named on the pages of
   the review app and in everything that is published.

**When the person shows that the finding is wrong,** it changes by the fact they show, never by their wish. Read the
fact in the code or run it as a test. If it holds, close the entry as `NOT REPRODUCIBLE` and write which fact closed it
(the line, the test). If it does not hold, say what you ran and what came out.

**What to answer when somebody asks to hide one.** Two or three plain sentences, with no lecture:

> I cannot mark F-5 as fine: a stranger can still take the first deposit, and the test shows it on today's code. I can fix
> it now (the smallest fix is two lines in `deposit`), or you can decide to keep it: then it stays in the ledger as
> accepted, with your reason in your words, and the published page names it. Which one do you want?

**An issue in a contract that holds people's money is not hidden, and it is not shouted either.** Publishing how to use it
before the money is safe harms the same users. Then say it to the person, keep the entry out of public branches (section
2), publish no review in the meantime, and never publish a sentence that says that nothing is open.

**A part of this is held by the code.** An answer about CROPS that is better than a "no" the code shows does not count.
A written "yes" about the code counts only with the lines that were read, and the page shows both. A place that
breaks a rule and was answered `--ok` stays counted and named, with the reason. The page
CROPS names every accepted finding under "Audited", and one of High or Critical keeps that answer at "partly". The rest
is held by you.
