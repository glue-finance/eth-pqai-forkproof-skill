# The rules of a test, and how to add one

**What this file is for:** the rules every test of the project keeps, the procedure for adding one test from the
search to the checks after it, and where a test goes and how it is named.
**Open next:** [assertions.md](assertions.md) for how to assert, [worlds.md](worlds.md) for what to inherit,
[templates.md](templates.md) for whole files to copy.

## Contents

1. The iron rules
2. Add a test, step by step
3. Placement and naming
4. Mistakes the procedure prevents

## 1. The iron rules

1. **Search before you write.** `audit/TESTS-LIST.md` lists every suite and every test with its guarantee. Search it
   by behaviour, then confirm in the code. A second test of a pinned behaviour adds run time and no protection, and it
   hides from the next reader that another behaviour has none.

2. **Independent oracles, never self-math.** Compare the contract with a figure that does not come from it: a literal
   worked by hand, a reference written from the specification in the test helpers, the token's own balance. An
   assertion that calls a library of `src/` stays green when that library is wrong.

3. **Exact, or bounded with the reason.** Use `assertEq` on an exact figure. Where rounding is real, bound both sides,
   write how wide the bound is, which side the rounding favours and why. `assertTrue(paid > 0)` as the only check
   accepts nearly every bug.

4. **Typed reverts.** `vm.expectRevert(BadInput.selector)`, with the error imported by name. A bare
   `vm.expectRevert()` is satisfied by any failure, an arithmetic overflow in the test's own setup included.

5. **Honest controls.** Any claim that value moved, or did not move, is measured against the same scenario without the
   attacker, inside the same test body. A mistake of the harness then shows up in both runs and cannot pass for a
   finding.

6. **Anti-vacuity.** A test can be green because nothing happened. Every control asserts that it did something (it
   paid, it landed), every fuzz body that can go two ways has a control that counts both, and every invariant campaign
   has a coverage walk that proves its handler reaches the states the invariant is about.

7. **Clean builds before trusted runs.** `forge clean` first. An incremental build can serve an artifact older than
   the source, above all with the IR pipeline, and then the test judges code that is no longer there.

8. **A test never weakens to pass.** When a test turns red, first find out which of the two is wrong, the contract or
   the test. A test is changed when its model of the contract's rule was wrong, and the change says which rule it had
   wrong. Widening a bound, adding a `vm.assume` or deleting an assertion until the run is green removes the warning
   and keeps the fault.

9. **Testing never fixes.** While the task is to test, to audit or to analyse a report, no file of `src/` is edited. A
   red result is recorded with its two tests ([../audit/findings.md](../audit/findings.md)), and the person who owns
   the design decides the fix. A fix made in the middle of a sweep is judged by nobody, and the tests written after it
   no longer see the code that was reported.

10. **Check the books after a body that moves value.** Beside the amount under test, assert the totals: what the
    contract holds of each asset against the sum of what it owes. A wrong transfer often pays the right person and
    leaves the wrong total.

11. **Absolute time.** Keep the test's time in a storage variable, add to it and warp to the result. The compiler may
    read `block.timestamp` once and use that value again after a `vm.warp`, so `vm.warp(block.timestamp + dt)` in a
    sequence can move the clock from the first time instead of the last. After a warp, read the time with
    `vm.getBlockTimestamp()`.

12. **No test asks the contract for a gas number.** A guarantee test never requires a `{gas: N}`, a stipend or a
    `gasleft()` threshold of the contract: a price that changes with a fork makes the number wrong. A test may choose
    the gas of a call it SENDS, because a real caller does. It then asserts that the call lands whole or reverts whole
    at every limit it tried ([gas-and-size.md](gas-and-size.md)).

13. **A failure branch is tested by making the callee refuse.** Where the contract goes on after a failed call, the
    test makes the called code revert, answer too few bytes or return `false`, and asserts where the value rests, what
    is stored, and that a later call can still do the right thing. Everywhere else it asserts that the inner failure
    reverts the whole call with nothing written.

14. **One reading per sentence.** A notice, an assert message and a finding are read again as their reader meets them,
    without the code: who acts, what is left after a failure, whether the same call can be made again
    ([../working/writing.md](../working/writing.md)).

15. **The current state only.** No "was", "previously" or "changed to" in a test's comments. A reader must not need
    the history to understand the suite.

## 2. Add a test, step by step

Every command runs from the project's root.

### a. Find the owning suite

1. Search the list with the words a test of this behaviour would use: the entry point, the event, the view, the error.

   ```bash
   grep -n -i -e 'withdraw' -e 'redeem' audit/TESTS-LIST.md
   ```

2. Confirm in the code, and read the tests the two searches found: `grep -rln -e 'withdraw(' test`.
3. Decide:
   - A test already asserts your behaviour in your shape: write nothing.
   - A suite covers the subject: add the test there, next to its nearest test, in that suite's family of ids.
   - No suite covers the subject: a new file `test/<area>/<Topic>.t.sol` holding the contract `<Topic>Test`, with a
     new family.
4. Never create a folder or a file for a single test (`poc/`, `scratch/`, `tmp/`). The temporary proof of a finding
   has its own place, `audit-poc/`.

### b. Pick the id

**When the project's tests keep their own names,** skip this step. `.forkproof/config.json` then says `"ids": { "test": "own" }`,
and the map says "by the project's own names". Name the new test as its neighbours are named, write the promise as the
first line of its `@notice`, and cite it in the documents by its whole name (`testPutAndTake`). Never rename a test that was
there before you: a log, a script or a person may know it by that name.

An id is a family's prefix, which starts with a capital letter, and a number: `VDP1`, `VWD3`. A prefix may hold a digit
(`V4D18` is number 18 of the family `V4D`). A letter marks a second shape of the same guarantee (`VWD3b`). Your number is the
family's highest number in the whole tree, plus one:

```bash
P=VWD   # the prefix exactly as it stands before the number
grep -rhoE 'function (test|testFuzz|invariant|check)_[A-Za-z0-9_]+' test \
  | tr '_' '\n' | grep -E "^${P}[0-9]+[a-z]?$" | sed -E "s/^${P}([0-9]+).*/\1/" | sort -n | tail -1
```

- Never reuse a number and never fill a gap: a document or a log may still cite the old test.
- A new family takes a prefix no test uses. The prefixes in use:

  ```bash
  grep -rhoE 'function (test|testFuzz|invariant|check)_[A-Za-z0-9_]+' test | tr '_' '\n' \
    | grep -E '^[A-Z][A-Z0-9]*[0-9]+[a-z]?$' | sed -E 's/[0-9]+[a-z]?$//' | sort -u
  ```

- Prefer a family for a promise (`VWD`, what a withdrawal pays) to a family for a file: a promise can span suites, and
  its ids then stay together in the list.
- An id names one promise. Several tests carry the same id only when they hold that one promise in different ways, and
  `tests_list.py` accepts exactly these:

  | Tests with one id | Where they stand |
  | --- | --- |
  | a fuzz test or a symbolic check and its unit control: `testFuzz_VWD5_...` and `test_VWD5_...` | one file |
  | an invariant and its coverage walk: `invariant_VIN1_...` and `test_coverage_VIN1_...` | one file |
  | the same invariant in several campaigns, each with its walk | several files |

  Any other pair is printed as `SAME ID`: two unit tests, or a unit test that takes the id of an invariant. Give the later
  one the next free number.

### c. Write the name and the notice

```solidity
/// @notice <ID>: <the guarantee: what the contract promises, in the present tense>.
///         <more lines: the situation, the control, the figures>
function test_<ID>_<thePromiseInCamelCase>() public {
```

| Kind | Name |
| --- | --- |
| a test | `test_<ID>_<thePromiseInCamelCase>()` |
| a fuzz test | `testFuzz_<ID>_<promise>(...)` |
| an invariant | `invariant_<ID>_<property>()` |
| its coverage walk | `test_coverage_<ID>_<whatItReaches>()` |
| a symbolic check | `check_<ID>_<property>(...)` |
| a bug proof, in `audit-poc/` only | `test_POC_<whatTheAttackerGets>()` |

- The notice is made of `///` lines. The list's script reads the FIRST line only, so that line carries the id, a
  colon, a space and the whole guarantee.
- The name and the notice state the promise, never the setup.

  | Says the setup | Says the promise |
  | --- | --- |
  | `VWD5: three holders split 600 units into 199, 200 and 201` | `VWD5: each withdrawal pays its floor, and the dust stays with the holders who remain` |
  | `test_VHV2_harvestAfterOneHour` | `test_VHV2_aHarvestInsideTheHourIsRefusedAndMovesNothing` |

- Never `poc`, `exploit`, `bug`, `finding` or `attackWorks` in the name of a test under `test/`.
- The guarantee test of an open finding puts the finding's id beside its own:
  `/// @notice VWD7 (F-3, guarantee): a withdrawal pays the same whoever donated before it.`
- Every assert message starts with the id: `"VWD5: the vault keeps the dust"`. A red log then names its test.
- Name who refuses. "The withdrawal is refused" does not say whether the vault, the token or the receiver's own code
  stopped it.

### d. Choose the world

Inherit the smallest base that holds what the test needs ([worlds.md](worlds.md)):

| You test | Start from |
| --- | --- |
| an entry point of the app | the project's base on `test/kit/Kit.sol` |
| an entry point against a bad token or receiver | the same base, with `HostileTokens.sol` or `HostileActors.sol` |
| a figure the app computes | the same base, with `Reference.sol` or the rule's own oracle |
| that one user's call leaves the others alone | the same base, populated: several users, several assets, positions of every kind |
| gas | the flow's own world, with `GasMeter.sol`, in an isolated test, under Glamsterdam's rules (`hardfork = "amsterdam"`) |
| a statement under random sequences | a handler on `HandlerBase.sol` |
| a coming change of Ethereum | the fork layer ([fork-layer.md](fork-layer.md)) |
| that the app has no part of some kind, two arguments exchanged, the ends of a setting | nothing: a script writes these ([absent.md](absent.md)) |

### e. Write the body

1. **The control first**, in the same body: take a snapshot, run the call without the attacker (for a refusal, run it
   as the caller the rule allows), measure, revert to the snapshot, and assert that the control did something.
2. **Then the sequence.**
3. **Then the guarantee**, with exact figures against the control or an oracle, and the books after it.
4. **A refusal** names its error and then shows that nothing moved: balances, totals, the caller's record.

The mistakes that cost the most time while writing a body:

- `vm.prank` covers the NEXT external call, a view included. In
  `vm.prank(alice); vault.withdraw(vault.sharesOf(alice), alice);` the view takes the prank and the withdrawal runs as
  the test contract. Read every argument into a local first, then prank, then call.
- `vm.expectCall` with a count counts to the end of the test, through `vm.revertToState`. `vm.mockCall` also survives
  a revert to a snapshot. See [compiler-pitfalls.md](compiler-pitfalls.md).
- Two flows that are compared both start from the same snapshot. When the second starts from what the first left, a
  difference has two possible causes.

### f. After the test

1. Run its suite: `forge test --match-contract '<Topic>Test$' -vv`. A guarantee test of an open finding is red on its
   assertion. Every other new test is green.
2. See it fail once. In a private copy of the project break the rule the test holds, and see the test turn red on its
   assertion. A test that has never been red has not shown that it can be.
3. `python3 <skill>/scripts/tests_list.py`, then the same command with `--check`. It writes the list, the table of the
   families and the table of the helpers. Read what it prints: `NO ID`, `SAME ID` and a family with two subjects each name a
   test to correct.
4. If the test pins a guarantee of `audit/SECURITY.md` or a choice of `audit/WHY.md`, add its id there.
5. If it belongs to the fork layer, add its id to `.forkproof/ties.json`.
6. If it does what an attacker would do, write or complete the row of `audit/ATTACK-MAP.md`. If it holds a sentence of a
   comment, name it in that sentence's entry of `audit/claims.json`.
7. `python3 <skill>/scripts/check_docs.py` exits 0: it prints no `OUT OF DATE` line.
8. Never type a count of tests into a document: the generated list holds the count, and a copy of it is wrong as soon
   as the next test lands.
9. Before the change lands, the gate: `bash .forkproof/check.sh`. It runs the whole suite after a clean build, then every
   check of the skill. One forge at a time in one build folder: two people or two AI agents build in two copies.

## 3. Placement and naming

- One folder per area of the app (`test/vault/`, `test/rewards/`, `test/access/`), one file per subject,
  `<Topic>.t.sol`, one contract per file, `<Topic>Test`.
- Each suite opens with a comment block whose `@title` names the suite and the range of its ids:
  `@title  Withdrawals - VWD1 to VWD9: what a withdrawal pays, and who it refuses`.
- A world or kit that several folders use lives in `test/base/` (or in `test/kit/` when it is general). One that
  serves a single folder lives in that folder.
- A guarantee that must hold across every entry point is a campaign in `test/invariant/` with its coverage walk, not a
  list of unit tests.
- When a suite no longer compiles because the test contract grew too large or a stack too deep, put the new tests into
  a second contract in the same file, on the same base.
- Suites that need another profile (an auditor's checklist, a live chain) live in a folder of their
  own that the default run skips, and stand in the gate's list so that somebody runs them
  ([worlds.md](worlds.md), "Separate layers").
- A symbolic check stands with the other tests of its contract, beside the control of the same id: forge compiles it and does not run it
  ([proofs.md](proofs.md)).

## 4. Mistakes the procedure prevents

| Mistake | What it costs | Step |
| --- | --- | --- |
| A test written without the search | a duplicate, and the feeling that the area is covered | a |
| The setup in place of the promise | the reader of the list does not learn what must hold | c |
| Assert messages without the id | a red log that does not name its test | c |
| A notice that does not say who refuses | the reader believes in a check of the contract when the token refused | c |
| Two things changed between a control and the refused call | nobody can tell which of the two caused the refusal | e |
| Two flows compared on accumulated state | a difference with two possible causes | e |
| A rule of the dependency presented as a promise of the app | the list promises something the app does not control; write whose rule it is, and test it only where the app relies on it | c |
| An oracle's answer that the test receives and does not assert | the oracle runs and checks nothing | e |
| A count of tests typed by hand | several documents that disagree | f |
