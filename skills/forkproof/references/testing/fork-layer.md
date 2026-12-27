# The fork layer: a test for every coming change your code can feel

**What this file is for:** how to tie each coming change of Ethereum to a test of what your code relies on, how to
test a rule no engine runs yet, and what to do when the roadmap moves.
**Open next:** [../forks/test-matrix.md](../forks/test-matrix.md) for how each change can be met in a test today, and
[templates.md](templates.md) for a roadmap test to copy.

## Contents

1. Why a deployed contract needs this layer
2. The registry
3. The ties file
4. What the script reports
5. The three kinds of roadmap test
6. The engine runs the change
7. An imitation
8. A structural pin
9. Assert what you rely on today
10. Ids per fork
11. When the roadmap is refreshed
12. Where to begin

## 1. Why a deployed contract needs this layer

A contract without an upgrade path runs under every fork that comes after it. A fork can change the price of what it
does, who can be its caller, what a precompile answers, how long a block lasts. Nothing warns you: the contract's code
is the same and its tests are green under the old rules.

Most of these changes do no harm to code that never relied on the thing that changes. So the layer has two uses. It
shows which changes touch your code, and it holds the properties that make the others harmless, so that the next
person who edits the code cannot lose them without seeing red.

## 2. The registry

`data/roadmap/eips.json` in the skill holds one row per change of Ethereum. Its field `refreshed` is the
day its lists were last checked. You read it and never edit it for your project.

| Field | What it holds |
| --- | --- |
| `fork` | the group of the row: `Glamsterdam`, `Hegota`, `I*`, `J*`, `K*`, `L*`, `Lean Ethereum`, `PQAI`, `EIP watchlist`, `Unsafe if adopted` and others |
| `eip` | the EIP's number, or `null` for a change that has none |
| `title` | its title |
| `level` | how firm it is; it begins with one of the words the file explains under `levels` |
| `read` | the day its source was last read |
| `kind` | how a test can meet it (the next table) |
| `sees` | what a deployed contract sees of it |
| `test` | how a test can run it or imitate it today |

The kinds, in the registry's words:

| Kind | Meaning |
| --- | --- |
| `BEHAVIOUR` | a test on today's engine can put the contract in the EIP's condition, by the engine's own rules or by an imitation, and compare what the contract does |
| `MODEL` | a test applies the EIP's own prices or limits to what the engine measured |
| `STRUCTURE` | a test reads the built code of every shipped runtime, and of every contract it deploys, and shows that it holds, or does not hold, what the EIP concerns |
| `NOT OBSERVABLE` | the EIP changes a layer no contract can read |
| `DECLINED` | declined for that upgrade by its meta EIP or by a recorded call: no test is owed |

Outside the declined rows, a low level is no reason by itself to skip a test. A structural pin costs a few minutes, so
it is worth writing for a candidate. A costly model is worth it for what is scheduled, and for the rows of
`Unsafe if adopted` when the app holds other people's funds for years.

## 3. The ties file

Your project says which of its tests answer which row, in `test/roadmap/ties.json`:

```json
{
  "rows": {
    "Glamsterdam|8037": {
      "tests": ["RMG1", "RMG2"],
      "note": "No gas is read or capped; every created slot is owned by the user who pays for it."
    },
    "Hegota|8141": {
      "tests": ["RMH1", "RMH2", "RMH3"],
      "note": "The shared caller is refused as an owner; two calls in one transaction equal two transactions."
    },
    "K*|remove blob transactions": {
      "tests": ["RMK2"],
      "note": "No runtime reads a blob's hash or its base fee."
    }
  },
  "mechanisms": {
    "precompiles": {
      "tests": [],
      "note": "No contract of the app calls a precompile, reads a block hash or verifies a proof of state."
    }
  }
}
```

- **`mechanisms`** is optional. The review app groups the registry's rows by what they change in a contract (its
  "Coming forks" page lists the sixteen groups, and each group's address in the page ends with its id:
  `state-gas`, `calls-gas`, `transient`, `identity`, `signatures`, `time`, `precompiles`, `deploy` and the others).
  One entry under `mechanisms` answers every row of that group that has no entry of its own under `rows`. A row that
  belongs to several groups is answered when each of its groups that touches this code has its entry; a group the
  scan found nothing for in this code needs none. Use `mechanisms` for a statement that holds for the whole group,
  and give a row its own entry when it deserves its own test. `roadmap_ties.py` prints, under each row, what it
  found in which function, and at the end the groups the open rows fall under.

- **The key** is `<fork>|<eip number>` when the row has a number (`Glamsterdam|8037`, `Hegota|8141`, `K*|8198`), and
  `<fork>|<title>` when it has none. `<fork>` is spelled as the registry spells it.
- **`tests`** holds the ids of tests that exist anywhere in `test/`: a test of the reward clock may already answer a
  row about slot times. Do not write a second test to have one in the folder.
- **`note`** is one sentence: what the code relies on, or why the row touches nothing it does.
- **`breaks`** is `true` when the change breaks this contract and the contract cannot be changed. The note then says what
  stops working and what users do before that day. It is an honest answer, and it ends the contracts' life in the app:
  they expire at that upgrade.
- One proposal can stand under two forks (declined for one, a candidate of a later one). Each key is a row of its own.

## 4. What the script reports

```bash
python3 <skill>/scripts/roadmap_ties.py
```

It lists:

- **the rows that touch something your code does and have no test.** Each is a decision to make: write the test, or
  write in the note why the row changes nothing for this code. A search of the source cannot see everything (a call
  made by a library, a contract you deploy at run time), so read the rows of the next fork once yourself as well. The
  project's own gas log shows two of the things a search can miss: a measured call that got a refund cleared storage, and
  a measured call that paid state gas created state. Both are named with their figure in the review app;
- **the ties that name a test which no longer exists**: it was renamed or removed. Correct the tie in the same change.

What holds for every contract is said once and ties no function: every call has a caller and a place in a block, and a
new instruction changes nothing for code that is already deployed. The functions named beside those rows are the ones
where it decides something. They refuse some callers, store or pay the caller, use a price another transaction can move,
change state after reading a number that everybody shares, or read or deploy bytecode, for example.

It is not a verdict on the contract. A list with nothing in it says that each touching row has a test; whether the
test asserts the right thing is for you and your reviewer. The review app shows the same rows beside the functions
they touch.

**The expiry date.** The last lines of the script, the box at the top of the app and the report all say the same thing: the
first upgrade with a change that touches your code and has no answer that holds. Walk the upgrades in their order, today's
rules first; the contracts hold until the first one that fails one of these:

1. every change of it that touches the code has a test or a note, whatever the change's level is;
2. no change of it has `"breaks": true`;
3. no point of `audit/FORK-EXPOSURE.md` that names one of its EIPs has the state `TO CHECK`;
4. no broken audit rule without an answer is about what it changes.

A point of that document says one of three things, and a point that says none of them is shown as that:

| What is written | What it means | The expiry date |
| --- | --- | --- |
| `STATE: FINE (who, YYYY-MM-DD): why.` | read, and nothing breaks | sets none |
| `STATE: TO CHECK (who, YYYY-MM-DD): what.` | a coming change may break the contracts after they are deployed | the first upgrade that has a change the point names. A point that names no EIP of the registry stands at the end of the road |
| `STATE: TO CHECK BEFORE THE DEPLOY (who, YYYY-MM-DD): what.` | something to look at on the day of the deploy, a block gas limit for example. Contracts that are already deployed do not stop working because of it | sets none. The app lists it under "To check before the deploy" |
| no `STATE:` | nobody can tell from the document whether it is settled | sets none. The app says "no state written" and asks you to read it |

One point is one thing left to do, and it counts once, however many EIPs it names and however many upgrades have them.
When you are not sure which of the two TO CHECK forms is right, write `TO CHECK`: a contract that could stop working after
its deploy must not lose its date.

When every upgrade to the end of the roadmap passes, the app says **ready for ossification**: the day Ethereum's base layer
stops changing. The date moves in both directions. A new row in the registry can bring it closer, and a test or a note
moves it further. It counts answers: it does not say that a contract has no bug, and it is worth what the answers are worth.

## 5. The three kinds of roadmap test

| Kind | When | What it proves | What it cannot prove |
| --- | --- | --- | --- |
| The engine runs the change | a released engine has the rule | the contract behaves as promised under the rule | that a mainnet client is the same to the last unit |
| An imitation | no engine has it, but you can produce what the contract would see | the contract behaves as promised under that condition | that the condition will be exactly that one |
| A structural pin | the change concerns an instruction, a precompile, a size or a layout | the built code never depends on it | anything about the behaviour of the rest |

Prefer them in this order. Say in the notice which one it is: "imitated: ...".

## 6. The engine runs the change

At the time of writing, Foundry 1.10.1 with `hardfork = "amsterdam"` runs Glamsterdam's rules. No released tool runs a
rule of Hegotá or of a later fork (Checked 2026-12-22).

Under Glamsterdam's rules, write at least these for an app that holds funds:

| The row | The test |
| --- | --- |
| Glamsterdam, 8037 | the state gas of each entry point equals 97,920 times the new slots it leaves behind, plus 183,600 for each new account, and you can name the owner of each of those slots (an entry point that deploys code pays for its bytes too) |
| Glamsterdam, 8037 | each entry point sent at every gas limit from the least that lands up to an ample one: the same result as with ample gas, or the refusal you document, or a whole revert. Repeat it with a payee and a token whose own code creates slots |
| Glamsterdam, 8038 | the same call with 1 and with 50 other users in the app touches the same number of slots and accounts |
| Glamsterdam, 7954 | each runtime and each creation code under the limit, read from the artifacts |
| Glamsterdam, 7976 | each entry point's regular gas against its calldata floor |

The suite you already have is a test too: run all of it under both sets of rules
([framework.md](framework.md), step 0).

## 7. An imitation

Produce what the contract would see, with the tools of an ordinary test, and assert that the promise still holds. The
recipes for each row stand in [../forks/test-matrix.md](../forks/test-matrix.md); these are the ones most apps need.

| The change | What the contract would see | How to imitate it |
| --- | --- | --- |
| Frame transactions (EIP-8141, scheduled for Hegotá, its text a Draft) | several top-level calls in one transaction | the sequence twice: as calls of one test that is not isolated (transient storage stays), and isolated (it is discarded). Both give the same result |
| The same | the caller `0xaa`, as which everybody can act | `vm.prank(address(0xaa), address(0xaa))` on every entry point: anything recorded against that address belongs to everybody |
| The same | `tx.origin` is a contract, or changes between two calls | prank with an origin that holds code |
| Account code restricts `ecrecover` (EIP-8151, scheduled for Hegotá) | the precompile answers nothing, with success, for a signer whose account holds code | `vm.mockCall` on `address(1)` that returns empty data: a signature check must refuse, never take the zero address for a signer |
| Code on an old account (EIP-7851, scheduled for Hegotá by ACDE #251, 2026-12-17; the meta EIP still lists it as declined) | an owner that was a plain account now holds code | `vm.etch` code at the owner's address in the middle of the test, then every exit |
| ePBS (EIP-7732, scheduled for Glamsterdam) | a slot with no block | `vm.warp` by 24 seconds with `vm.roll` by 1 |
| Quick slots (EIP-8198, a K* candidate, declined for Hegotá) | shorter blocks | every rule of time with blocks of 10 seconds, and of 8, 6, 4 and 2: a rule in seconds pays the same |
| Coin that arrives without a call (EIP-8246, scheduled for Glamsterdam) | the contract's balance rises and none of its code ran | `vm.deal` coin onto the contract at each point of a sequence: no payout and no share changes |
| Precompiles rewritten as EVM code (EIP-8200, a K* candidate) | the same address, another price | `vm.etch` an implementation at that address, for a contract that calls it |

**The control of an imitation** is the same sequence without it. If you cannot name what the imitation changes for the
contract, the test shows nothing: an imitated empty `ecrecover` in an app that verifies no signature is a green test
about nobody.

**Write the gap beside it.** An imitated frame transaction says what the called contract sees. It says nothing about
the wallet, the sponsor or the client.

**When two sources disagree** ([../forks/disagreements.md](../forks/disagreements.md)), the test passes under both
readings, and its notice names them.

## 8. A structural pin

A pin states a property of the code. It is the cheapest test of the layer, and it holds for forks nobody has named
yet.

| The pin | Which changes it makes harmless |
| --- | --- |
| No shipped runtime holds the `GAS` instruction (`0x5A`) outside a call's gas argument | gas repricing, the reservoir (EIP-8037), any later price |
| No source calls with a fixed gas amount, or with `transfer` or `send` | the same |
| No source reads `tx.origin`; no runtime holds `ORIGIN` (`0x32`) | frame transactions (EIP-8141) |
| No runtime holds `GASPRICE` (`0x3A`) | the same: there it is a lower bound on what was paid |
| No rule measures time in blocks; no runtime holds `NUMBER` (`0x43`) as a clock | shorter slots (EIP-8198 and later) |
| No runtime holds `SELFDESTRUCT`, `BLOCKHASH` (`0x40`), `PREVRANDAO` (`0x44`) | EIP-4758 and EIP-8246; EIP-7709; a source of randomness whose future is a GAP |
| No runtime reads `BLOBHASH` (`0x49`) or `BLOBBASEFEE` (`0x4A`), or calls the precompile `0x0a` | the blob changes drawn for I* and K* |
| No call to `0x06`, `0x07` or `0x08` guards value | the Foundation's post of 2026-12-06 on BN254 |
| No proof of Ethereum's state, or of a receipt, is verified in the contract | the binary tree (EIP-8297, a J* candidate) and new receipt formats |
| The list of contracts your code deploys at run time, each with its size | contract size (EIP-7954) and a gate on old instructions at deployment (EIP-8488, research direction) |

If your code does one of these things on purpose, do not write a false pin. Tie the row to a test of the behaviour,
and write the dependence in `audit/SECURITY.md`.

**How to read a runtime.** Walk it from its first byte, one instruction at a time, and skip the operand of every
`PUSH`: a byte `0x32` inside a pushed constant is data. Two more kinds of bytes are data and are skipped. The
compiler's metadata stands at the very end: its length is in the last two bytes of the code. And the compiler keeps
long constants (a 32-byte value it copies, a string) after an instruction that ends the run or jumps away (`STOP`,
`JUMP`, `RETURN`, `REVERT`, `INVALID`): nothing is executed from there to the next `JUMPDEST`, so the walk counts
nothing between the two. A walk without this second rule goes red on a constant whose bytes look like instructions.
A plain search for a byte finds operands and data, and shows nothing.

**The pin has a control.** Run the same walk over a few bytes that do hold the instruction, and over a `PUSH` whose
operand holds the same byte. It counts the first and not the second. Without the control, a walk that stops at the
first byte is green for ever.

**Cover everything that ships**: each contract, each linked library, and each contract your code deploys at run time.
Take the list from the artifacts, so that a new contract is covered on the day it is added.

**What a pin on bytes cannot say.** With the IR pipeline the compiler can compute a constant in place of writing it,
so the absence of a selector in the bytecode does not show that a function is never called. Pin "never calls X" by a
search of the source and by a recording of the calls a full run makes.

## 9. Assert what you rely on today

A roadmap test states a promise of YOUR contract, under a condition the change would create. It never states what a
future engine will do.

| Do not write | Write |
| --- | --- |
| "Under EIP-8198 blocks take 10 seconds" | "a reward pays the same for one hour, whether the hour holds 300 blocks or 360" |
| "`ecrecover` will return empty for smart accounts" | "a signature check that gets no answer refuses the call, and nothing moves" |
| "The refund for a cleared slot is gone" | "the app's exit fits under 2^24 with the refund taken out" |

Why: an engine that does not run the change cannot confirm a guess about it, and a guess written as an assertion is
read as a fact a year later.

**If the promise does not hold under the condition, that is a finding** (`F-n` in `audit/FINDINGS.md`), with the
change, its level and its date. The people who own the project decide what follows. For a candidate or a research
direction it may be right to accept it; the entry says so, so that the next refresh finds it.

A proposal under `Unsafe if adopted` is not a finding while it stands on no fork: nothing of it can be reached today.
Its test applies the proposal's formula to your measured figures and says how far you are from the edge.

## 10. Ids per fork

One family of ids per fork, in one file per fork, keeps the tests list readable. A set you can take:

| Fork or group | Family | File |
| --- | --- | --- |
| Glamsterdam | `RMG` | `test/roadmap/Glamsterdam.t.sol` |
| Hegotá | `RMH` | `test/roadmap/Hegota.t.sol` |
| I*, J*, K*, L* | `RMI`, `RMJ`, `RMK`, `RML` | `test/roadmap/AfterHegota.t.sol` |
| Lean Ethereum, the post-quantum transition | `RME`, `RMQ` | `test/roadmap/Lean.t.sol` |
| Watchlist, unsafe if adopted | `RMW`, `RMU` | `test/roadmap/Proposals.t.sol` |

A small project keeps one file and one family: the example vault of this skill has `test/roadmap/VaultRoadmap.t.sol`
with the ids `VR1`, `VR2` and so on.

```solidity
/// @notice RMH2: two entry points called in one transaction leave the vault as they do in two transactions.
function test_RMH2_twoCallsInOneTransactionEqualTwoTransactions() public {
```

A project can choose other letters. Two rules matter: search for the letters first, so that no other family uses them,
and an id keeps its letters when its change moves to another fork, because documents and ties cite it. The key in
`ties.json` says where the change stands now.

## 11. When the roadmap is refreshed

The dates and the levels in these files get old. Refresh them before you rely on a line older than about a month,
before a release, and when a fork's date or its list of EIPs changes. How to do it, where to look and the triple check
are in [../forks/roadmap.md](../forks/roadmap.md), "The refresh procedure".

After a refresh, in the project:

1. Run `roadmap_ties.py`. A new row that touches your code has no test yet.
2. For each row whose level became firmer, read its `sees` again and compare it with what the tied test does. An
   imitation built on an old draft may imitate the wrong thing.
3. When a row moved to another fork, change its key in `ties.json`. The test keeps its id.
4. When a fork declines a change, its row owes no test. Keep the test if your code relies on what it pins: a later
   fork can take the change up again.
5. When a released engine starts to run a change you imitated, write the test on the engine beside the imitation.
   Remove the imitation only if the engine's test covers all of it.
6. When a price changed, run the gas ledger again ([gas-and-size.md](gas-and-size.md)).
7. When a change breaks a promise, open the finding. Do not edit the test until it is green.

The row, the tie and the test change together, in one commit.

## 12. Where to begin

For an app with no fork layer yet, in this order:

1. Run the whole suite under both sets of rules (`amsterdam` and `osaka`).
2. The pins of section 8: one file, one walk, one control.
3. The gas limits sweep and the count of slots of section 6, for each entry point that moves value.
4. The two runs of section 7 for frame transactions, and the caller `0xaa`.
5. Time: every rule at 24, 12, 10 and 2 seconds a block.
6. `ties.json`, then `roadmap_ties.py`, and the rows it lists.

Steps 1 and 2 already answer most of the rows that a contract can feel.
