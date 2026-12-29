# Proofs: when to write one, with which tool, and what it may be said to prove

**What this file is for:** the optional last layer of the tests. A test tries some values. A proof says that a statement holds for
every value it speaks of. This file says when that is worth its cost, which tool answers which question, how to write a proof so
that it is not empty, how to keep it in step with the contract, and what may be said about it in public.
**Open next:** [invariants.md](invariants.md) for the tests that hold everything a proof does not, and
[framework.md](framework.md), step 14, for where this stands among the other steps.

## Contents

1. What a proof says, and what it does not
2. When a proof is worth its cost
3. Which tool for which question
4. Where a proof is kept
5. The statement: its name, its sentence, what it supposes
6. The five checks of a layer
7. A symbolic check, step by step
8. A model, step by step
9. Run it, and record what came out
10. A worked example, with real output
11. What may be said about it in public
12. What the reader of Forkproof cannot see

## 1. What a proof says, and what it does not

A proof covers the statement it proves, for the code or the model it reads, under the conditions it names. It covers nothing else.
A vault with ten proved statements can still lose everything through the eleventh rule, which nobody wrote.

There are two kinds, and a reader has to be told which one is in front of them:

| Kind | What the tool reads | What stands between the proof and the chain |
| --- | --- | --- |
| About the contract that ships | the compiled code or the source of the project | the tool itself, the bounds it was given, and the compiler where the tool reads the source |
| About a model somebody wrote | a text in another language, written by hand from the contract | all of the above, and the question whether the model says what the contract does |

A proof changes no answer of the audit checks and no CROPS level. Each of those reads the code for itself.

## 2. When a proof is worth its cost

Write one when all three hold:

- the rule must hold for **every** number or **every** caller, and one missed case loses money;
- the rule can be said in one sentence and one assertion;
- the code it speaks of is small: a few functions, no loop of unknown length, no call to a contract you do not have.

| Good subject | Why a fuzz test is not enough there |
| --- | --- |
| Rounding: a payout is never more than the share, two halves never sum above the whole | the one bad case can sit at one value in 2^256 |
| A packed word: write, then read, and the neighbours did not move | a field is wrong only at its largest values |
| An id made of several parts: two different inputs never give one id | random inputs almost never meet |
| A permission: whoever calls, only this role's call lands | a test names the callers somebody thought of |
| Any number of holders together are paid no more than there is | a test has three holders, or ten |

A fuzz test and an invariant campaign are enough, and cheaper, for whole flows with several contracts, for anything that depends on
a token or a price feed you do not control, and for a rule nobody can yet say in one sentence. Write that sentence first: it is
often the finding.

Never write a proof to have one. An empty proof, one that supposes what it should show, is worse than none, because people stop
looking.

## 3. Which tool for which question

Use the tool the project has. For a project with none:

| Your question | Tool | It reads | Know before you start |
| --- | --- | --- | --- |
| Does this small function hold for every input? | Halmos, Kontrol or hevm | the compiled code | the check is a Solidity function beside your tests; loops and arrays are followed up to a bound |
| Can any call, by anybody, break this rule? | Halmos or Kontrol with `invariant_`, or Certora | the compiled code | Certora runs on a service: your code is sent there, and you need a key |
| Can this `assert` ever fail? | the SMTChecker of the Solidity compiler | the source | it needs a solver on the computer; it gives up often on assembly, on hashes and on calls to other contracts |
| Does the arithmetic hold for every number, with a multiplication and a division of unknowns in it? | Lean, Rocq, Isabelle | a model you write | solvers rarely decide such a formula; a person or an AI writes the steps, and a small program checks them |
| Does it hold for any number of holders, positions or steps? | Lean, Rocq, Isabelle, Dafny, Why3 | a model you write | induction does it; a bounded tool cannot |
| Can this order of messages, time and parties go wrong? | TLA+ | a design you write | it walks every state of a small case, not of every size |

If a symbolic check does not finish within some minutes, do not raise the limit for a day. Split the statement, make the numbers
smaller and say so, or prove the arithmetic on a model.

## 4. Where a proof is kept

Where the project keeps its proofs. Forkproof finds a proof by what is written in the file, never by the name of a folder, and it
moves and copies nothing. For a project that has none yet:

- **a symbolic check in Solidity** stands with the other tests of the contract it speaks of, in the same naming and the same setup.
  It is one more test, and forge compiles it;
- **a model** gets one folder of its own, at the top of the project, with its own settings file, the document of section 6 and the
  program that prints its answers. Git ignores what the tool builds;
- **rules for a service** stay in the folder that service's own guide proposes.

The build of a symbolic tool goes into a folder of its own, so that it never writes into the build the tests run on.
`proofs.py --run` does this by itself for Halmos.

## 5. The statement: its name, its sentence, what it supposes

- A check has the id of the promise it proves: `check_VP1_onlyTheOwnerWritesTheSettings`, beside `test_VP1_...`. A theorem says the
  fact: `round_trip_never_pays_more`, not `theorem_3`.
- One sentence stands above it, in words a person who does not read the language understands. Forkproof shows that sentence: "The
  ceiling of a division is its floor, or one more", not "correctness of mulDivUp".
- What it supposes stands in the statement itself, as a condition with a name, and never only in a comment. Read each condition
  as an attacker: who makes it true? If nobody does, the statement is about a contract that does not exist.
- One statement, one fact. A check with five assertions that times out says nothing about any of them.

## 6. The five checks of a layer

The page Proofs shows them for each tool, as yes, no or open. A layer is worth quoting when all five are yes.

1. **It passes.** A run proved every statement, and nothing it rests on changed since. A statement that is written and was never
   run is a wish.
2. **No hole.** Nothing is taken as true without a proof. In Lean `sorry`, `admit`, an `axiom` of your own and `native_decide`; in
   Rocq `Admitted`, `admit` and `Axiom`; in Isabelle `sorry` and `axiomatization`; in Dafny `assume`, `{:axiom}` and a lemma with no
   body; in K `trusted`. A hole that has to stay is named in the document of the next point, with its name between backticks.
3. **What it supposes is written down.** One document says, for a reader who does not open the proofs: what each statement means,
   under which conditions, what is trusted (the tool, its solver, the compiler), and **what is not proved**. The last part is the one
   people need most. Name that document in the settings below. Without a name Forkproof takes the document in the layer's folder that
   speaks of it most, and says so; one that only tells how to build does not count.
4. **It is tied to the code that ships.** A tool that reads the contract is tied by itself. A model needs two ties (section 8).
5. **One command.** Somebody else can check all of it again with one line. Write it in `.forkproof/config.json` where it is not the
   tool's usual one:

```json
{ "formal": {
    "check": "bash scripts/check-proofs.sh",
    "assumptions": "formal/README.md",
    "pins": "formal/PINS.md",
    "commands": { "halmos": "halmos --match-contract PoolSymbolic --loop 4" } } }
```

`check` is the project's own command for its models. `assumptions` is the document of point 3. `pins` says that the project holds its
own ties to the code, and in which file: Forkproof then asks for none of its own and says who holds them. It reads from that file which functions
the model follows: `Vault.deposit`, or a line with the path of a source file and the name of a function of it. `commands` gives one tool
its own line. Each part can be left out.

## 7. A symbolic check, step by step

A symbolic tool treats the inputs as unknowns and asks a solver whether any value breaks the assertion.

1. **Write a test with values worked by hand first**, with the same id. It is the control: it shows that the setup reaches the code,
   and it runs in every `forge test`, where a `check_` function does not.
2. **Let the call fail, and say what must hold then.** A path that ends in a revert is dropped without a word. If every path
   reverts, the tool has checked nothing. Call through `(bool ok,) = address(x).call(...)`, and assert on both sides.
3. **Bound the inputs so that the check's own arithmetic cannot wrap.** Otherwise the counterexample is the check's.
4. **Take mapping keys from storage or from the inputs, never from a constant.** The compiler turns the slot of a constant key into a
   fixed number, the tool may not see that it is the slot the contract hashes at run time, and it then reads an empty record: a
   false counterexample.
5. **Run one check at a time, with a time limit.**
6. **Keep one check that is false on purpose** while you set the tool up. If the tool calls it proved, the setup proves nothing.
   Take it out afterwards, or keep it out of the list with a name the tool does not look for.

What each answer means:

| The tool says | What you may say |
| --- | --- |
| pass, and no loop was cut | proved, for every input the check accepts |
| pass, and a loop was cut at its bound | proved for up to that many turns, and not for more |
| a counterexample | not proved. Run the same values in an ordinary test first: if that test fails too, it is a finding; if it passes, the setup of the check is wrong |
| time out, or a path it cannot follow | not decided. It says nothing about the contract, in either direction |
| pass, and no path landed | nothing was checked |

## 8. A model, step by step

A proof assistant checks each step of a proof, for every number, with no bound and no time limit. What it checks is a model. The work
is in the model, and in tying it to the code that ships.

1. **Write the model from the code, function by function, line by line.** Keep the names. Do not make it nicer than the contract: the
   order of a multiplication and a division, which side is rounded and what happens at zero are the whole point.
2. **Say what the model leaves out.** Plain integers have no largest value: where the contract reverts, the model goes on.
3. **State the fact, then prove it.** When a proof will not close, look for a counterexample before you add a condition. The missing
   condition is often a real case of the contract that nobody had seen.
4. **Tie it once by its answers.** A small program prints what the model answers for a list of inputs: small numbers, the edges of
   each rounding, the largest word. An ordinary test runs each of them through the contract, and asserts how many it ran. Tell
   Forkproof, so that it compares the file with the model at each run:

   ```bash
   python3 <skill>/scripts/proofs.py . --vectors lean:formal test/fixtures/model.json test_VP4_theVaultAnswersWhatTheModelAnswers --print "lake exe vectors"
   ```

5. **Tie it a second time by a pin.** A pin is the digest of the Solidity function the model was written from, on the day somebody
   read the two side by side. When the function changes, or a constant it names, the pin says so until somebody read the model again.
   A changed comment does not count:

   ```bash
   python3 <skill>/scripts/proofs.py . --pin formal/Model/Shares.lean Vault.previewDeposit --by "Ada"
   ```

   `--by` is the person or the AI that made the comparison. Do not write a pin to make a gate green: read the function first.

Both ties have a limit, and the document of the layer says it. The answers show that the two agree at those inputs. The pin says that
somebody compared them, not that they are equal.

An answer of the model that the contract does not give is a candidate finding. Do not change the file or the contract to make the two
agree before you know which of them is right.

## 9. Run it, and record what came out

```bash
python3 <skill>/scripts/proofs.py .                      # what is proved, about what, and what is not. Nothing runs
python3 <skill>/scripts/proofs.py . --run halmos         # run one layer and record what came out
python3 <skill>/scripts/proofs.py . --run --yes          # every layer whose tool is here, and the commands of the project's settings
python3 <skill>/scripts/proofs.py . --check              # exit 1 when a pin, a run or a hole is out of step
```

- **A run reads and starts the project's code.** Do not run the proofs of a project you downloaded and did not read. A command from
  the project's settings is printed first and runs only with `--yes`. Nothing is installed or downloaded.
- What a run says is kept in `.forkproof/proofs.json`, for each statement, with the day, the tool's version, the command, and a digest of
  every file the result rests on. Commit it. When one of those files changes, "proved" turns into "proved before a change".
- `--limit 1800` gives a layer half an hour. `--only check_VP1_...` runs one check of Halmos.
- **Certora is never started**, because it sends the code to a service. Run it yourself, then write down what it said, with the
  address of its report. The page says who wrote it and that Forkproof did not see the run:

  ```bash
  python3 <skill>/scripts/proofs.py . --record certora --outcome proved --by "Ada" --link https://...
  ```

The states of a statement:

| State | What it means |
| --- | --- |
| proved, and nothing it rests on changed since | a run said so, on the files as they are. A bound stands beside it when there is one |
| proved before a change | a run said so, and a file it rests on, or the function a model was written from, changed since |
| not proved: a counterexample | the tool found values for which the statement is false |
| not decided | the time ran out, a path was not followed, or the tool did not name the statement |
| has a hole | a part of it is taken as true |
| written, never run here | nobody recorded a run |

`check_docs.py` reads the same records. A project with no proof is never red for it. In a project that has some, a pin that is out of
date fails the gate; a run that is older than its files, and a hole that no document names, fail it before a release (`--strict`).

## 10. A worked example, with real output

The example app of the skill, a vault with shares, has both kinds. Its document is `formal/README.md` in that project.

**A permission, for every caller.** The check calls the function as anybody, with anything, and says what must hold on both sides:

```solidity
/// @notice VP1: whoever calls `setSettings` and whatever it asks for, only the owner's call lands, and never above 20%.
function check_VP1_onlyTheOwnerWritesTheSettings(address caller, uint64 fee, address payee, uint256 cap, bool paused, address from) public {
    vm.prank(caller);
    (bool ok,) = address(vault).call(abi.encodeCall(Vault.setSettings, (fee, payee, cap, paused, IYieldSource(from))));
    if (ok) {
        assert(caller == owner);
        assert(fee <= MAX_FEE && vault.fee() == fee);
        assert(payee != address(0) && vault.treasury() == payee);
    } else {
        assert(vault.fee() == FEE && vault.treasury() == treasury && !vault.depositsPaused());
    }
}
```

```text
$ python3 <skill>/scripts/proofs.py . --run halmos
halmos: halmos --match-contract '^(VaultProofsTest)$'   (in the project folder)
  3 proved; the command ended well.
    proved      check_VP1_onlyTheOwnerWritesTheSettings  11 paths followed, 6 of them to their end.
    proved      check_VP2_theFirstDepositLeavesTheDeadShares  3 paths followed, 2 of them to their end.
    proved      check_VP3_theCeilingIsTheFloorOrOneMore  9 paths followed, 4 of them to their end.
```

**Where that tool stops.** The rule people care about most is another one: whoever deposits and withdraws at once is never paid more
than it put in. The same tool was asked about it, on the vault's own multiply-divide, with amounts of 16 bits and one minute:

```text
[TIMEOUT] check_D_trip(uint16,uint16,uint16) (paths: 20, time: 60.21s, bounds: [])
```

That is no counterexample and no proof. A product and a quotient of unknowns are hard for a solver, and 16 bits would say nothing about
the numbers people deposit. Two more checks, written only to see what the tool answers, look like this. The first passes, with a loop
that was cut: it is proved for up to two turns. The second is false on purpose:

```text
[PASS] check_Y_loop(uint256) (paths: 3, time: 0.01s, bounds: [])
WARNING  check_Y_loop(uint256): paths have not been fully explored due to the loop unrolling bound: 2
Counterexample:
    p_a_uint256_27911b1_00 = 0x00
[FAIL] check_Z_false(uint256) (paths: 4, time: 0.03s, bounds: [])
```

**So that rule is proved on a model**, in Lean, with no library:

```lean
/-- Whoever deposits and withdraws at once is never paid more than it put in, whatever the books and the amount. The one
case left out is a vault that has yield and no shares yet: its first depositor receives that yield. -/
theorem round_trip_never_pays_more (v : Books) (assets : Nat) (kept : locked v true ≤ v.totalAssets)
    (first : v.totalShares = 0 → v.totalAssets = 0) :
    previewWithdraw (afterDeposit v assets) (previewDeposit v assets) ≤ assets
```

Without `first` the statement is false, and the condition is a real case of the contract: a vault that earned before its first deposit
gives that yield to the first depositor, who then takes out more than it put in. Nobody loses by it, because nobody else holds a share.
The document of the proofs names the case, and two ordinary tests hold it.

```text
$ python3 <skill>/scripts/proofs.py . --run lean:formal --yes
lean:formal: lake build   (in formal/)
  6 proved; the command ended well.
    proved      VaultModel.round_trip_never_pays_more  The kernel checked every step. It rests on Lean's own axioms: `propext`, `Quot.sound`.
    ...
  lake exe vectors
  `test/fixtures/vault-model.json` holds exactly what the model prints.
```

Seven pins tie the model to the functions it was written from, and one ordinary test runs seventeen of its answers through the vault.
Then somebody changes how the vault rounds the yield that is still locked:

```text
$ python3 <skill>/scripts/check_docs.py .
OUT OF DATE  formal/VaultModel/Shares.lean: `Vault.liveAssets` changed since Claude compared it with the model on 2026-12-29. Read the
model again, then: proofs.py --pin formal/VaultModel/Shares.lean Vault.liveAssets --by NAME
```

Lean still accepts every proof, because the model did not change. That is what the pin is for.

## 11. What may be said about it in public

Say the statement, the tool, the bound and what is left out. Do not say that the app is "formally verified": no app is, only statements
are.

| Do not write | Write |
| --- | --- |
| "Formally verified" | "Three statements about the vault's code are proved with Halmos, and six about a model of its share arithmetic with Lean. The list says what each one supposes." |
| "Proved safe for every input" | "Proved for lists of up to three entries. Longer ones are tested with random values." |
| "Halmos found no bugs" | "Halmos did not decide this one within ten minutes, so it is tested with random values and not proved." |
| "The math is proved correct" | "Proved: a payout is never more than the share. Not proved: that the token sends what it says." |

## 12. What the reader of Forkproof cannot see

- **Whether a statement says what its author wanted.** `assert(true)` is proved at once. Read the statement, not the word beside it.
- **Whether a condition can ever be true.** A check that supposes too much passes with nothing checked. The page lists the conditions
  so that a person can read them.
- **Whether the model is the contract.** The two ties make a difference visible. They do not prove that there is none.
- **A hole that a macro or a command of the project's own hides in the text.** A run of Lean asks Lean itself what each statement rests
  on, and finds that one. For the other languages the text alone is read.
- **What a tool prints that was not at hand when this reader was written.** The answers of Halmos 0.3.3, Lean 4.35.0 and the checker of
  solc 0.8.28 were read in real runs. Those of hevm, Kontrol, Rocq, Isabelle, Dafny, Why3 and TLC were not. The first time you run
  one of them, compare what the tool printed with what was recorded.
- **A tool it does not know, or a file whose language is not clear.** Nothing is said about it, and no file is guessed.
