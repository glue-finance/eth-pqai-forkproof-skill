# Fuzzing, invariant campaigns, proofs and mutants

**What this file is for:** the tests that try what nobody thought of: fuzz tests with a control, invariant campaigns
with a ghost ledger and a coverage walk, depth runs, differential tests, symbolic and formal proofs, and mutation
testing, which tests the tests themselves.
**Open next:** [templates.md](templates.md) for a handler and a campaign to copy, and [assertions.md](assertions.md)
for what makes an assertion worth something.

## Contents

1. Fuzz tests, each with its control
2. The parts of a campaign
3. The handler
4. The ghost ledger
5. Which invariants to write
6. The coverage walk
7. When a campaign turns red
8. Depth runs
9. Differential tests
10. Symbolic checks
11. A formal layer
12. Mutation testing

## 1. Fuzz tests, each with its control

A fuzz test runs one body on many random inputs. Its weakness is its expected figure: the test must work it out for
any input, and that arithmetic can be wrong in the same way as the contract's. So every fuzz test has a control: the
same body at one point, whose expected figure is a literal somebody worked out by hand. Here `_withdrawalPaysTheShare`
holds that body: two equal deposits into a vault that keeps the first 1,000 shares for itself, a profit, one
withdrawal, and the assertion against the reference.

```solidity
/// @notice VWD5: a withdrawal pays the holder's share of the assets, rounded down, whatever the amounts.
function testFuzz_VWD5_aWithdrawalPaysTheShareRoundedDown(uint256 assets, uint256 profit) public {
    assets = bound(assets, 1e6, 1e15);
    profit = bound(profit, 0, 1e15);
    _withdrawalPaysTheShare(assets, profit);
}

/// @notice VWD5: the same promise at one point worked by hand.
function test_VWD5_aWithdrawalPaysTheShareRoundedDown() public {
    // She holds 1,000,000 of 2,002,000 shares, and the vault holds 2,003,000: her part is 1,000,499.5
    uint256 paid = _withdrawalPaysTheShare(1_001_000, 1_000);
    assertEq(paid, 1_000_499, "VWD5: her part, rounded down");
}
```

- **`bound`, not `vm.assume`, for a range.** `vm.assume` throws the run away. A test whose assumption is rarely true
  runs far fewer cases than its setting says, and the easy ones. Keep it for a rare value a range cannot express (an
  address that is not one of the actors).
- **Choose bounds from the world.** The top of a range is what a token of that kind can reach, not
  `type(uint256).max`; the extremes the types allow get a test of their own, which usually expects a refusal.
- **Spread small numbers too.** A uniform draw between 1 and 10^30 almost never gives 7. Where dust matters, draw the
  number of digits first, or give the small range its own test.
- **When the body may land or be refused**, assert the typed error on the refused side and the figure on the landed
  side, and have the control show one input of each kind.
- 512 runs per fuzz test is a good everyday setting; raise it on the arithmetic that prices value.

`bound` writes a line (`Bound result ...`) to the log each time it runs. It is not a failure.

## 2. The parts of a campaign

An invariant campaign makes random calls in random order and checks, after each call, statements that must always
hold.

| Part | Its work |
| --- | --- |
| Handler | one function per action of a user; it chooses an actor, bounds the inputs, makes the call, and records what happened |
| Actors | a small fixed set (three to five), so that their positions meet; one of them only watches |
| Clock | time moves through the handler, forward only, in steps that reach the app's deadlines |
| Ghost ledger | the test's own books: what each party put in and took out, measured outside the contract |
| Invariants | `invariant_<ID>_<property>()`: they compare the contract with the ghost, or with the outside world |
| Coverage walk | one deterministic test that drives the handler through every state the invariants are about |

The campaign points the fuzzer at the handler (`targetContract(address(handler))`), never at the app itself. Random
calls made straight to the app are nearly all refused, and nobody counts them.

Settings that worked on a large DeFi suite: `runs = 384`, `depth = 64`, `fail_on_revert = true`,
`call_override = false`, `shrink_run_limit = 5000`.

## 3. The handler

`test/kit/HandlerBase.sol` holds the shared parts (counters, actors, clock, ghost); the exact shapes are in
[templates.md](templates.md).

- **A handler's own call never reverts.** With `fail_on_revert = true`, a revert that escapes the handler fails the
  campaign. That is what you want: a revert nobody expected means the handler does not know a rule of the app, or the
  app broke one. The handler catches the refusals it expects, checks that they are the right ones, and lets everything
  else through.
- **Three counters per action**: landed, refused, skipped (nothing to do: no position to close). The coverage walk and
  a reader of the log both need them.
- **Tame the seeds first.** The fuzzer sends the top of the range on purpose. Bring a raw seed down before you add to
  it (`who %= actors.length`), or the handler overflows and the run is lost.
- **Mix the sizes.** Beside the ordinary amounts, give the campaign actions at the edges: one raw unit, the whole
  balance, the last share, the largest number the type holds.
- **Name the error only when you model every earlier one.** A handler that asserts WHICH error a refused call carries
  must know, in the app's own order, every check that comes before it. The first time two rules are broken at once, a
  handler that knows only one of them reports a failure that is not there.
- **"Never refused" is an invariant too.** When the app promises that an exit always lands, the handler counts each
  refusal of that exit as a violation, and an invariant asserts that the count is zero. When the promise is about one
  argument ("never refused because of its payee"), the handler repeats a refused call from a copy of the state with
  that argument neutral, and counts a violation only when the second call lands.
- **Model the end of things.** When the last member leaves or a position closes, the handler drops it from its books
  and from then on expects its id to be refused. A handler with no notion of a close reports a false failure at depth,
  or skips the state and never checks what the app does there.
- **Read, then call.** For a view that promises what a call will do, the handler reads it right before the call, from
  the same state in the same second, and compares. This finds the states in which a quote and its entry point
  disagree.
- **Let blocks vary.** Move time by the step a chain can take, not only by days: blocks of 12 seconds today, shorter
  on other chains and on the candidate list for Ethereum ([../forks/after-hegota.md](../forks/after-hegota.md)).
  Several actions in one second belong to the mix. The kit's handler leaves time free by default, so that any second can
  hold a call, and one variable puts a whole campaign on a grid of blocks:

  ```bash
  BLOCK_SECONDS=12 forge test --match-path 'test/invariant/*'     # then 6, 4, 2 and 1
  ```

  Each wait then ends at a block's time, and the block number moves by the blocks that passed. This holds only for a
  handler that moves time with `_wait` and `_waitUntil`.

## 4. The ghost ledger

The ghost is what makes a campaign more than a self-comparison.

- **Book only what landed, measured where the money arrives.** A deposit is booked as the change of the app's token
  balance, a payout as the change of the payee's. Never book the number that was asked for, and never the number the
  app returned without comparing the two.
- **Keep the path, not the result.** For a figure the app integrates over time (rewards, interest, an average price),
  the ghost records what stood during each second and adds it up its own way, and the invariant compares the two
  totals. A ghost that copies the app's accumulator repeats the accumulator's mistake.
- **An event ghost sees only what landed**: `vm.recordLogs` keeps no log of a call that reverted. Read the logs after
  each action, so that the logs of one action are never booked to the next.
- **The ghost applies the app's rule and no more.** A model that applies a cooldown to every position, where the app
  applies it to some, turns a correct app red.

## 5. Which invariants to write

| Invariant | The statement | Which bug it finds |
| --- | --- | --- |
| Solvency | for each asset, what the app holds is at least the sum of what it owes | a double credit, a payout booked twice, a fee nobody deducted |
| Conservation | what came in equals what went out plus what is inside, per asset, with a stated bound for dust | value that vanishes or appears |
| Books against the world | the app's recorded total equals the token's `balanceOf` (or is below it by exactly what arrived unasked) | a missed write |
| Sum of parts | the shares of all holders sum to the total; the weights of all stakes sum to the divisor | an exit that forgets one of the two writes |
| Monotonic | the value of a share never falls outside a loss the design names; an accumulator never decreases | rounding in the user's favour, repeated |
| Bounded | a reward paid in a period is at most what the period released; a rate limit holds over any window | a sequence that takes a budget twice |
| Always open | an exit the app promises lands from every state reached | a state that traps funds |
| Nobody else | an actor who did nothing has the same claim as before, except by a named rule (yield, a shared loss) | a write into another user's record |
| Closed is closed | an id that was closed answers nothing and pays nothing | a stale record |

A limit "at most `max` per `delay` seconds" allows, over a window of `w` seconds, at most `max * (w / delay + 1)`: a
full use at the end of one period and another at the start of the next. Write the invariant with that `+ 1`, or it is
red on a correct app.

A campaign that ends well also ends: after the random calls, let every actor leave (in `afterInvariant`, or in a test
that replays a random life) and assert that what remains in the app is dust inside its stated bound.

## 6. The coverage walk

An invariant that holds because nothing happened is green too. The walk is the proof that something did.

```solidity
/// @notice VIN1: the campaign's actions reach a deposit, a yield, a partial exit, a last exit and a refused exit.
function test_coverage_VIN1_reachesEveryState() public {
    handler.deposit(0, 100e6);
    handler.deposit(1, 1);
    handler.addYield(7e6);
    handler.withdraw(0, 40e6);
    handler.withdrawAll(0);
    handler.withdrawAll(0); // nothing left: refused with its typed error
    handler.withdrawAll(1);

    assertGt(handler.landed("withdraw"), 0, "VIN1: a partial exit landed");
    assertGt(handler.landed("withdrawAll"), 1, "VIN1: a last exit landed");
    assertGt(handler.refused("withdrawAll"), 0, "VIN1: a refused exit was seen");
    invariant_VIN1_theVaultHoldsWhatItOwes();
}
```

(The counter's name is an illustration; the kit's shape is in [templates.md](templates.md).)

- One walk per campaign, calling the handler's own functions, so that it breaks when an action can no longer land.
- List the states each invariant is ABOUT, the rare ones first: the last exit, a loss, the second before and the
  second of a deadline, a paused asset. Each one is an assertion of the walk.
- Every action of the handler appears with a landed count above zero, and every refusal the handler models with a
  refused count above zero.

## 7. When a campaign turns red

A red campaign is first a question about the model.

1. Read the shrunk sequence Foundry prints, call by call, with the trace.
2. For the call where the statement broke, work out from the documentation what the app should have done. If the app
   did that, the handler or the ghost is wrong. If not, it is a finding: open it
   ([../audit/findings.md](../audit/findings.md)).
3. Turn the sequence into a plain test: the actor, the handler function and the arguments of every call. For a
   finding, the shortest sequence that still fails becomes the bug proof and the guarantee test.
4. If the handler was wrong, run that plain test on both versions of the handler: red before the correction, green
   after. This step is needed because Foundry replays a saved failure only while the test's bytecode is the same. Once
   you edit the handler, the saved sequence is ignored with a warning, and the green run that follows has not replayed
   it.
5. Run the campaign again at depth on the seed that found it.

Never narrow a bound to make the sequence impossible, unless the app itself refuses it.

## 8. Depth runs

The number of calls a campaign makes is seeds x runs x depth. 384 runs of 64 calls find what breaks early. Some states
need a long life: the last of many positions closing, a counter that wraps, a period that ends unattended.

```toml
[profile.default.invariant]
runs = 384
depth = 64
fail_on_revert = true

[profile.deep.invariant]
runs = 2048
depth = 128
fail_on_revert = true
```

Write the size of a campaign in `foundry.toml`, never in a comment above the test. A line
`/// forge-config: default.invariant.runs = 128` above a contract also holds when another profile is chosen: the
deep run then makes 128 runs and prints green (measured on forge 1.10.1: with `runs = 16` in such a comment,
`FOUNDRY_PROFILE=deep` ran 16). After the first deep run, read the `runs:` figure forge prints beside an invariant
and compare it with the profile.

```bash
for seed in 0x1 0x2 0x3 0x4 0x5 0x6 0x7 0x8; do
  FOUNDRY_PROFILE=deep FOUNDRY_FUZZ_SEED=$seed forge test --match-test invariant_ || echo "RED at $seed"
done
```

- Several seeds find more than one longer run: each seed is another series of lives.
- Depth is not free. A sequence of 128 calls costs twice one of 64, and an invariant that walks every position after
  each call grows with the square of it. Sum over the actors, not over all history.
- Write the seeds in the report of a release. A run nobody can repeat proves nothing to the next reader.
- A second kind of depth run is a random life with everything switched on: all entry points, several assets, hostile
  tokens among honest ones, at the end of which everybody leaves. Count the distinct paths it took.

## 9. Differential tests

Two implementations, the same input, the same answer.

| Pair | What to compare |
| --- | --- |
| Your port of a library and the original | every function over the whole input range, the refusals included; the functions you do not use yet too, because somebody will use them |
| Your copy of a host protocol's math and the host's deployed bytecode | the result of a real call on the host against what your code predicted right before it |
| An optimised body and a plain one | the packed or assembly version against a few lines of ordinary Solidity in the tests |
| A view and its entry point | what was quoted against what was paid |
| Two routes to one end | one call against two; paid from a wallet against paid from a credit |

An internal function is reached through a small external wrapper in the tests (a contract whose function calls the
library's). Keep the wrapper free of logic, so that the comparison is about the library.

When the two sides disagree, decide from the specification which one is wrong. "The original" is not a specification.

## 10. Symbolic checks

A symbolic tool (halmos runs on Foundry tests) treats the inputs as unknowns and asks a solver whether any value
breaks the assertion. When it finishes with no counterexample, the property holds for every input inside the bounds
you wrote.

**Good subjects:** packed words (write then read gives the same fields, and the neighbours do not move), id encodings,
a multiply-divide and its rounding side, a split whose parts never sum above the total. **Poor subjects:** loops of
unknown length, `keccak` over unknown data, whole entry points with outside calls.

- Name the functions `check_<ID>_<property>`, and give each one a fuzz test of the same property. A solver that times
  out then leaves a property that is at least fuzzed.
- Run one check per command, under a wall-clock cap. A whole sweep in one command may never end.

  ```bash
  FOUNDRY_PROFILE=symbolic timeout -k 10 300 halmos --match-contract '^MathSymbolic$' --match-test '^check_VSH1_'
  ```

- Give the tool a profile with its own output folder, so that it never writes into the build the tests run.
- Bound the inputs so that the test's own casts cannot wrap; otherwise the counterexample is the test's.
- Take mapping keys from storage or from the constructor, never from a compile-time constant. The compiler turns a
  constant key's slot into a literal, the tool may not see that it is the slot the library hashes at run time, and the
  library then reads an empty record: a false counterexample.
- **Replay every counterexample on the real EVM** through the same body before you believe it.
- Write each verdict as what it is: proved, timed out, hit the cap, or counterexample. "No counterexample before the
  cap" is not a proof.
- Keep one check that is false on purpose. If the tool ever reports it as proved, the setup proves nothing.

## 11. A formal layer

A proof assistant (Lean, for example) checks a theorem for every input, with no bound and no time limit. What it
checks is a model. The work is in tying the model to the bytecode that ships.

| Part | What it is | What fails without it |
| --- | --- | --- |
| Specification | the function written in the proof assistant: line by line where the algorithm is the claim, on plain integers elsewhere | nothing to prove |
| Theorems | checked by the proof assistant's kernel, with no unfinished proof | a claim with a hole in it |
| Vectors | inputs and results printed by the specification (edge cases, a seeded stream, the refusals), replayed through the shipping bytecode by an ordinary `forge test` that asserts how many it ran | a correct theorem about another function |
| Axiom audit | a listing of what each headline theorem rests on | a proof that rests on an assumption nobody saw |
| Source pins | a digest of the text of each transcribed Solidity function | the contract changes and the model does not |
| A document of gaps | what is not proved: the transcription, the compiler, the parts with no model | readers take "formally verified" to cover the whole app |

A vector that disagrees with the contract is a candidate finding. Do not edit the vector or the contract to make the
two agree before you know which is right.

It is worth its cost for core arithmetic that will never change. It says nothing about access control, about the order
of calls or about a hostile token.

## 12. Mutation testing

A mutant is one small planted bug. A test KILLS it when the test is green on the real source and red on the mutant. A
mutant that no test kills shows a rule that nothing checks.

### Set a run up

`scripts/mutate.py` does these six steps from the project's `audit/mutants.json` and writes `audit/MUTATION.md`.

1. **Work in a private copy of the project**, with its own `out` and `cache`. A mutant in the shared folder is one
   mistake away from being committed, and it breaks everyone else's build.
2. **Take the baseline.** Run the test folders on the unchanged copy and write down every red. A test that is red
   already never counts as a kill.
3. **Write each mutant as data**: an id, the file, the exact text to find (it occurs once in the file), the text to
   put in its place, and the test folders that own the line.
4. **One mutant per build.** Plant it, build, run the owning folders, stop at the first red, restore the file.
5. **Delete the stored failures before each run** (`cache/fuzz` and `cache/invariant`). Forge replays a stored
   counterexample first, and one that is red on the real source too would pass for a kill.
6. A kill by a fuzz test counts once its counterexample is green on the real source.

### What to plant

`mutate.py --propose` reads the contracts and writes a first list: a check gone, one half of it gone, a modifier gone, the
amount a step was given where the amount it gave back counts, the caller in place of the address the call names, a write or a
step left out, a rounding the other way, a boundary, a wrong value in each field of an event. Every survivor is a missing test or
an `equivalent` with its reason. What it cannot write is a bug that needs to know what the app is for. Add those by hand:

| Where | Mutants that pay |
| --- | --- |
| Rounding | down to up; the divisor and one factor swapped; the remainder dropped |
| Amounts | the amount asked for in place of the amount that arrived; the fee taken twice, or not at all |
| Order | the write after the external call; the reward settled after the change of weight |
| Checks | a check removed; `<` to `<=`; the check on the wrong party; two checks swapped |
| Roles | the caller in place of the owner; the payee in place of the caller |
| Records | one of two writes dropped; the neighbour's index; a flag that is not cleared at the close |
| Time | the deadline one second early or late; the clock not updated on one path |
| Events | an event dropped; two fields swapped |

A mutant that does not compile, or that breaks nearly every test at once, says little. The ones that pay change one
result by a little.

### Read the result

| Verdict | Meaning | What to do |
| --- | --- | --- |
| KILLED | a green test turned red on its assertion | write the test's name beside the mutant |
| KILLED on one path only | the line runs on two paths, and only one of them is tested | write a test for the other path |
| SURVIVED | every owning test is green | write the missing test, or show that it is equivalent |
| EQUIVALENT | nothing anybody can observe changes: no return value, no balance, no event, no stored word that is read later, no refusal | write the reason beside it |
| NOT REACHED | you know no input that reaches the changed line | say so. The line may be dead code: remove it, or say what it guards |
| HANG, DROPPED | the run never ended, or the text was not found | repair the mutant and run it again |

**To tell an equivalent mutant**, try to write the input that shows the difference. Walk from the changed line to
every place its result is used. If each use gives the same outcome for every value the input can take, that walk is
the reason. "The tests pass" is not a reason, and "it is very unlikely" describes an input, so the mutant is not
equivalent.

**The test for a survivor** goes into the suite that owns the behaviour, under that suite's next id. It is green on
the source and red on the mutant. Its notice says what it promises about the app and does not mention the mutant: the
next reader needs the promise.

### Keep it honest

- `audit/MUTATION.md` says when the kills were measured: a kill is a fact about the code of that day. Run the mutants
  of a file again when the file changes.
- It says which files and functions hold no mutant. That list is the best place for a reviewer to begin.
- A test that checks a test helper (the self-test of an oracle) is no kill.
