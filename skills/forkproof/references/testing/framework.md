# Build the test framework of an Ethereum app, step by step

**What this file is for:** fifteen steps, 0 to 14, that take a smart contract project from no tests to a framework
that holds every promise of the app, on Ethereum today and under its coming forks. Each step says what you add, what
goes undetected without it, which files it creates and the command that shows it is done.
**Open next:** [templates.md](templates.md) for the skeletons to copy, and [rules.md](rules.md) before the first test.

## Contents

- How to use the steps, what is Foundry-specific, and the folders you end with
- Step 0. The build that ships
- Step 1. The world
- Step 2. The first guarantee tests, from the entry-point map
- Step 3. Ids, names, notices and the generated tests list
- Step 4. The hostile counterparts
- Step 5. Fuzz tests, each with its control
- Step 6. Independent oracles and differential tests
- Step 7. Invariant campaigns
- Step 8. The gas ledger and the size gate
- Step 9. The fork layer
- Step 10. Tests against a live chain
- Step 11. Mutation testing
- Step 12. Findings: two tests each
- Step 13. The regression gate and the depth runs
- Step 14. Optional: proofs
- Which steps does my app need

## How to use the steps

While you write the contracts, finish one entry point before you start the next: its promise and its code, the tests of that
promise (step 2), its row in the gas ledger (step 8), and an answer to each scheduled change of Ethereum that touches it
(step 9). The review app then shows each function with its tests, its gas and its forks from the day it is written. What is
left of steps 8 and 9 at the end is the heaviest shapes and the rows that belong to the whole app.

Climb in order. Each step rests on the ones under it: a gas figure means nothing when the build is not the one that
ships (step 0), and an invariant checked with the contract's own arithmetic proves only that the contract agrees with
itself (step 6). Stop at the step your app needs; the table at the end of this file says which one that is. A step you
skip on purpose is written, with its reason, in `audit/SECURITY.md`, so that nobody takes a missing layer for a layer
that passed.

Commands run from the project's root. `<skill>` stands for the folder this skill is installed in.

### How the test plan decides that a test reaches an entry point

`test_plan.py` and the review app read the compiler's program tree; they do not run the tests
([a command of its own does](#what-a-run-of-the-tests-adds)). A test reaches an entry point when a line of the test, or of a helper the test calls, calls it: directly, through
`abi.encodeCall(C.f, ...)`, or by naming `C.f.selector`. An invariant also reaches what its campaign presses: the
functions its suite's `setUp` names to `targetSelector`, or every state-changing function of a contract `setUp`
passes to `targetContract`.

A call built from a signature written as text (`abi.encodeWithSignature("f(uint256)")`) is read by its hash, and so
is a log compared with `keccak256("Left(address,uint256)")`. A call to a function the contract does not declare
reaches its fallback, and the function a fallback passes it to when `.forkproof/runtime-edges.json` says where; a
plain transfer of the coin reaches `receive`. One call the plan does not see: a selector written as a number. Write
such a call with `abi.encodeCall`, which the compiler also type-checks.

### What "held", "to read" and "owed" mean on the Tests page

Each line of the plan is one thing an entry point does: it lands, it refuses with one error, it emits one event.

| The line says | When |
| --- | --- |
| held | a test calls THIS entry point and expects THIS error or event from that call: the expectation stands right before the call (`vm.expectRevert`, `vm.expectEmit`), or the check right after it |
| to read | a test that calls the entry point names the error or the event, but not next to that call; or a test names it and reaches the entry point only through another call. The test may hold the line: the page cannot tell, so read it. A line that only a test in JavaScript, TypeScript or Python speaks for is always here |
| owed | no test that reaches the entry point names it |

A test that reaches an entry point through a helper, a router or a callback does not hold its lines by naming them
somewhere. A fuzz line is owed only for a number the function computes with: a number used only as a key (an id) is
none. An entry point that only reads owes no test of a hostile token. The page proposes ids for new tests only when
the tests that already call the entry point belong to one family.

When the default profile of `foundry.toml` leaves test files out (`skip`, `no_match_path`, `match_path`), the page
says how many tests the default run leaves out, and which profile runs them.

### What a run of the tests adds

`run_tests.py`, or the button on the Tests page, runs the project's own tests with forge and keeps what they did in
`.forkproof/seen.json`. A line of the plan is then held, "Seen in a run", and names the test, when a test that passed
called this entry point itself, the function's own code gave this error or this event in that call, and the test asks
for it. A plain transfer that reaches a `receive` or a `fallback` is seen, whatever the test calls the address.

- Run it when the tests pass, and again after a change of the tests or of the contracts. It runs only the test contracts
  whose result is out of date. `run_tests.py --plan` says which those are and which file changed, and runs nothing.
  `run_tests.py --check` ends with 1 while one has no up-to-date result.
- A result rests on the code of the test, of every file it imports and of every contract it loads by name, on the files it
  reads, on `foundry.toml` and on `remappings.txt`. A comment changes no result, unless a test can see it: a file read as text,
  a setting written in a comment, a hash of the code. A document beside the tests changes none, unless a test reads it.
- Write the name of what a test loads as one text, or as a constant, or put it together from both:
  `vm.readFile("test/data/a.json")`, `deployCodeTo("Vault.sol:Vault", at)`. A name that is known only while the test runs
  makes its results rest on the folder the name begins with, or, when it begins with nothing that is known, on
  everything `fs_permissions` lets a test read. `--plan` names those lines.
- Forkproof never opens a `.env` file. Where the project has one, every variable a test asks for counts as unknown,
  `vm.envOr` included.
- A run never makes a line worse. A line it does not show keeps what the source says.
- The calls no source line shows (a callback, a call through a raw address) go to `.forkproof/seen-edges.json`, each with
  the test that made it. The app reads that file beside your own `runtime-edges.json`, which it never writes.
- Of a fuzz test forge hands over one case, and of an invariant campaign one sequence of calls. A line only another case
  reaches is not seen.
- "Held" says that a test asks for the error or the event and that the function gave it. It does not say that the test
  checks the amounts.

### What is general and what belongs to Foundry

The steps, the ids, the honest controls, the two tests of a finding, the roadmap registry, the documents and the
review app are a method: they hold in any toolchain. The Solidity kit in `test/kit/`, the inline settings
(`/// forge-config: ...`), the cheatcodes (`vm....`) and the gas meter are Foundry's.

**If your project has tests in JavaScript, TypeScript or Python.** They stay where they are, in the shape the project
gave them. Forkproof finds them by what they hold, in any folder, and reads their text. It copies none of them and runs
none of them.

| Read | Not read |
| --- | --- |
| `.js`, `.mjs`, `.cjs`, `.ts`, `.mts` and `.cts` files with tests for mocha, Hardhat, `node:test`, vitest or jest, whatever library calls the contracts (ethers, viem, web3.js) | `.jsx` and `.tsx` files, and tests in any other language |
| the Python files pytest collects: Ape, Brownie, Titanoboa, Wake, eth-tester, web3.py | what git ignores, packages, build output |
| | a file of more than two million bytes whose name says that it is a test, a file the reader does not understand, and a file of which no test loads or calls a contract of the project, like the tests of a page. The Tests page and `audit/TESTS-LIST.md` name each of these files with the reason |

Of each test it keeps the file, the line, the titles, the functions of the contracts it calls, and the errors and events
it expects of those calls. A call is tied to a function through the contract the test deployed or loaded, through
fixtures and helpers of other files too. What this shows is less than what a Solidity test shows, because nothing was
compiled and nothing was run:

- **Such a test never holds a line of the plan.** It lifts an owed line to "to read", with its title and its place. Open
  it: when it asks for the error, the event or the amounts of the line, the line is covered, and the page goes on
  saying "to read".
- A call on a contract the text does not tell (a method taken from a table, a contract made by a helper that chooses it
  while it runs) is named under "Not decided", and counts for no function when two contracts could be meant. When only
  one contract of the project has a function of that name, the call counts, and the page says that only the name says so.
- A test that is written to be skipped shows nothing, and neither does one that nothing was seen to run.
- These tests owe no id and no notice: their titles are their names. A document or an answer names one by its whole
  title between backticks. `tests_list.py` lists them in a part of their own.
- `run_tests.py`, the gas meter and the mutation run use the Solidity tests alone. Run the others with the project's own
  command (`npx hardhat test`, `npm test`, `pytest`, `ape test`), and put that command beside the others in
  `scripts/check.sh`, so that one command still says whether everything holds.

A project whose tests are all in one of these languages needs no copy of them in Solidity. What is worth adding in
Solidity is what the kit is for: the fuzz tests, the invariant campaigns, the hostile tokens and the gas ledger.

**If your project uses Hardhat.** What carries over whole: the order of the steps, the entry-point map, the hostile
tokens and receivers (they are plain Solidity contracts, so a Hardhat project can compile and deploy them), the ids
and notices, the registry `data/roadmap/eips.json` with the ties file, the size and deploy-cost arithmetic, the
documents in `audit/` and the review app. What does not: `Kit.sol`, `HandlerBase.sol` and `GasMeter.sol` are built on
Foundry's cheatcodes and on its fuzz and invariant runners. You can write the same tests in Hardhat, or add a
`foundry.toml` beside the Hardhat configuration and keep the two toolchains on the same `src/`. In the second case
step 0 matters more: both must compile the contracts with the same compiler, target and optimizer settings, or the
tests run one bytecode and the deployment ships another.

### The folders you end with

These are the folders of a project that starts from nothing. A project that already keeps its tests in an order of its own
keeps that order: each layer goes beside what it has, and
`python3 <skill>/scripts/places.py . --new <kind> <Contract>` names the file
([your-repository.md](../working/your-repository.md)). Every path in the steps below is read that way.

```
foundry.toml                 step 0
src/                         the contracts
script/                      the deployment plan, and the script that broadcasts it (step 1)
test/kit/                    Kit.sol, HostileTokens.sol, HostileActors.sol, HostileFeed.sol, GasMeter.sol,
                             StateDiff.sol, TouchList.sol, HandlerBase.sol, Reference.sol; Compiled.sol, Absent.sol and
                             Arguments.sol, on which the two tests a script writes stand (absent.md)
test/base/                   the project's own fixture, helpers and oracles, built on the kit (steps 1 and 6)
test/<area>/<Topic>.t.sol    the suites, one folder per area of the app (steps 2 to 6)
test/invariant/              the campaigns and their handlers (step 7)
test/gas/                    the gas ledger (step 8)
test/roadmap/                the fork layer (step 9)
test/fork/                   the tests against a live chain (step 10)
audit-poc/                   the temporary proofs that a bug exists, outside test/ (step 12)
formal/                      a model of the contracts in a proof assistant, when the project has one (step 14)
audit/TESTS-LIST.md          generated: the families of ids, the helpers, every test (step 3)
audit/GAS-COSTS.md           its table is generated from the ledger's log (step 8)
audit/ATTACK-MAP.md          the attacks that were tried, their tests and outcomes (steps 4 to 7)
audit/mutants.json           the bugs to plant (`mutate.py --propose` writes the first); MUTATION.md, the results, is generated (step 11)
.forkproof/ties.json         which test answers which change of Ethereum (step 9)
.forkproof/check.sh          the gate (step 13)
```

---

## Step 0. The build that ships

**Add.** One pinned build, used by the tests, by the size gate and by the deployment alike.

**Why.** Without it the tests run one bytecode and the chain runs another. Another optimizer setting changes a
runtime's size, sometimes past the limit, and changes every gas figure, and no test of the project shows it.

**Files.** `foundry.toml`.

The settings, by the name Foundry gives them. "General" means the choice behind the setting exists in every toolchain.

| Setting | What to write | What it decides | Scope |
| --- | --- | --- | --- |
| `solc` | one exact version | the compiler; a floating version makes two builds of one commit differ | general |
| `evm_version` | a fork that every chain you deploy on already runs | the compiler's target: which opcodes the shipped bytecode may hold | general |
| `via_ir`, `optimizer`, `optimizer_runs` | the values you deploy with, one global set | the bytecode; with a profile per contract, or a faster profile for tests, the tests measure other bytecode than the one that ships | general |
| `revert_strings` | `"strip"` if you deploy that way | the text of every `require` leaves the bytecode; a custom error keeps its selector and arguments | general |
| `hardfork` | `"amsterdam"`: Glamsterdam's rules, with forge 1.10.1 or newer | the rules of the engine that RUNS the tests: gas prices, limits, opcodes. Every gas figure of the project is measured under them. It does not change the bytecode | Foundry |
| `isolate` | `false`, written out: forge's own default differs between releases (forge 1.10.1 isolates a project that has no such line) | every call of a test runs in one context, as if in one transaction; a test that prices a call asks for isolation itself ([gas-and-size.md](gas-and-size.md)) | Foundry |
| `dynamic_test_linking` | `false` | the test sources are compiled as written, together with the contracts, in one job, so the suite runs the runtimes the size gate reads | Foundry |
| `bytecode_hash`, `cbor_metadata` | `"none"` and `false`, when a contract or another chain computes an address from your creation code | no fingerprint of the sources at the end of the bytecode, so an edited comment does not move a computed address | general |
| `fs_permissions` | read access to `out` and `src` | lets a structural test read the build's artifacts and the sources | Foundry |
| `code_size_limit` | above your largest TEST contract | the engine applies it to test contracts too. It is not your size gate (step 8 is) | Foundry |
| `[profile.default.fuzz]` | `runs = 512` | cases per fuzz test | Foundry |
| `[profile.default.invariant]` | `runs = 384`, `depth = 64`, `fail_on_revert = true` | sequences, calls per sequence; a handler call that reverts fails the campaign | Foundry |

At the time of writing, the engine figures in these references were measured on forge 1.10.1 with
`hardfork = "amsterdam"` (`foundryup --install v1.10.1`), and the project they come from requires 1.10.1 or newer. The
roadmap reference lists Foundry from v1.9.0 as an engine that runs those rules
([../forks/glamsterdam.md](../forks/glamsterdam.md)).

**Which rules to run.** Checked 2026-12-22: Glamsterdam is scheduled, live on Sepolia and Hoodi, and set for Ethereum
mainnet on 2027-01-26 at 14:40:23 UTC (ACDE #251, 2026-12-17). Until that second mainnet runs the rules the engine
calls `osaka`. An app deployed before the fork lives on both sides of it, so its suite passes under both:

```bash
forge test                             # Glamsterdam's rules, the ones foundry.toml names
FOUNDRY_HARDFORK=osaka forge test      # once more under the rules mainnet runs until the fork: does everything still hold?
```

The second pass asks whether the app is right, not what it costs. **Gas is measured under Glamsterdam's rules only,** in
one table: those are the prices the app's users pay from the fork on.

A layer-2 chain adopts each change on its own date. When the chain you deploy on has not adopted Glamsterdam, run the
suite under that chain's rules too, and only then keep a second gas table beside the main one (step 8).

**Done when.**

```bash
forge --version
forge config | grep -E '^(solc|evm_version|hardfork|via_ir|optimizer|optimizer_runs|isolate|dynamic_test_linking) '
forge clean && forge build
```

The first command prints the forge version the project pins, the second prints exactly the values you mean to ship
with, and the build ends with no error. From here on, a figure or a verdict counts only after `forge clean`: an
incremental build can serve an artifact older than the source ([compiler-pitfalls.md](compiler-pitfalls.md)).

## Step 1. The world

**Add.** The place every test starts from, in layers: the real dependencies, then one deployment of your app, then the
actors, the tokens and a clock.

**Why.** When each suite deploys the app its own way, a wrong constructor argument, a role left on the deployer or a
missing binding is tested by nobody. When a dependency is a mock you wrote, a green test shows that your contract
works with your idea of the dependency, not with the dependency.

**Files.** `test/kit/Kit.sol` (installed: the base test with its actors and snapshots), `test/base/<App>Base.sol`
(yours: your deployment, your tokens, one helper per entry point), `script/<App>Plan.sol` (the deployment as one
function) and `script/Deploy<App>.s.sol` (it broadcasts the plan and does nothing else). A project of one or two
contracts may keep the one file `test/<App>World.sol` instead of a `test/base/` folder: the test plan counts a base
contract by its name (it ends in `Base`, `World`, `Setup` or `Fixture`) or by its folder.

1. **Real dependencies.** Run the dependency's own deployed bytecode, etched at its address, on a blank local chain.
   Keep mocks for what you want to make hostile (step 4). [worlds.md](worlds.md) has the layering.
2. **One deployment path.** The fixture calls the same plan the deploy script broadcasts. The plan ends by checking
   its own result (each contract has code, each role is held by the address that must hold it, each contract is bound
   to the right other one) and reverts with a typed error that names the check that did not hold.
3. **Actors with names.** `alice`, `bob`, a keeper, an owner and a stranger with no role: funded, approved and
   labelled, so that a trace reads as a story.
4. **A clock of your own.** Time moves through one helper that keeps the time in storage and warps to an absolute
   value.

**Done when.** A smoke suite is green, `forge test --match-contract SmokeTest -vv`: it reads each contract's code,
each role and each binding of the plan and each actor's balance, and lands one entry point. Then break one binding of
the plan on purpose, see the plan refuse by name, and restore it: a check that cannot fail checks nothing.

## Step 2. The first guarantee tests, from the entry-point map

**Add.** The map of every external or public function that changes state, and for each one the tests of what it
promises.

**Why.** Tests written from memory cover the entry points the author thinks about. The map finds the others: the
setter nobody calls, the callback a stranger can call directly, the permissionless step.

**Files.** The map in `audit/SECURITY.md`; `test/<area>/<Topic>.t.sol`, one suite per subject.

List the functions from the compiler, not by reading the source:

```bash
forge inspect <Contract> methodIdentifiers
```

For each function that changes state, write who may call it, which guard decides that, and what value it moves. Then
write at least these tests, permissionless entry points first:

| Test | What it asserts |
| --- | --- |
| It lands | the exact amounts that moved, on the wallets and in the contract's books, against a figure the test worked out itself |
| It refuses | for each rule: the typed error, and that nothing moved |
| Nobody else is touched | the same call beside a bystander, whose balance and records equal those of a run without the call |
| Its events | every field of every event it emits |

Every claim that value moved, or did not move, is measured against an honest control: the same scenario without the
attacker, in the same test body ([assertions.md](assertions.md)).

**Done when.** One structural test reads the ABI from `out/` and compares its state-changing functions with the list
of functions the suites cover. It is green now, and it turns red on the day somebody adds an entry point with no test.

## Step 3. Ids, names, notices and the generated tests list

**Add.** An id on every test, a name and a first notice line that state the promise, and `audit/TESTS-LIST.md`,
generated from the notices.

**Why.** Without a list that can be searched, one guarantee is written three times and nobody sees that another one is
missing. Without ids, a red log cannot be cited and a document cannot say which test holds a promise.

**Files.** `audit/TESTS-LIST.md` (generated). It is also the map of the test tree: a table of the families of ids with the
subject of each, and a table of the helpers (bases, kits, oracles, handlers, mocks) with the first notice of each contract. So
give every suite an `@title` and every helper a notice. The rules of ids, names and notices are in [rules.md](rules.md).

```solidity
/// @notice VWD3: a deposit made by a stranger never lowers what a withdrawal pays.
function test_VWD3_aStrangersDepositNeverLowersAWithdrawal() public {
```

**Done when.**

```bash
python3 <skill>/scripts/tests_list.py            # writes audit/TESTS-LIST.md
python3 <skill>/scripts/tests_list.py --check    # exits 0; exits 1 when the document is out of date
# the names that carry no id: it must print nothing
grep -rhoE 'function (test|testFuzz|invariant)_[A-Za-z0-9_]+' test \
  | grep -vE '_(coverage_)?[A-Z][A-Z0-9]*[0-9]+[a-z]?_'
```

A project that had tests before keeps their names. `init.py` writes `"ids": { "test": "own" }` into `.forkproof/config.json` when
fewer than half of them have that form: none then owes one, this step is done when the list exists, and a document cites a test
by its name. `places.py . --names ids` goes over to ids, on the day the project wants them.

## Step 4. The hostile counterparts

**Add.** Tokens and receivers that behave badly on a switch, aimed at every entry point that moves value or calls out.

**Why.** An honest mock token returns `true`, moves the exact amount and calls nobody. Real tokens take a fee, return
nothing, refuse an address, pause, call the receiver, or answer `balanceOf` with a revert. Each of these runs a path
of your contract that no honest token reaches.

**Files.** `test/kit/HostileTokens.sol`, `test/kit/HostileActors.sol` and `test/kit/HostileFeed.sol` (installed), and
the suites that aim them, for example `test/hostile/<Topic>.t.sol`. Extend the kit before you write a new mock.

An app that reads a price gets a third axis: the feed. `HostileFeed.sol` answers an old price, zero, a negative
number, an incomplete round, other decimals, or refuses. Aim each at every entry point that prices something, with the
outcome decided first (the entry point refuses; it never goes on at a bad price), and at every way out of the app,
where the outcome is the opposite: the way out lands whatever the feed does.

Make a table of two axes: the behaviours of [worlds.md](worlds.md), and your entry points that move value or call out.
Each cell is a test, or a written reason why it cannot apply. For each test decide the outcome first: the call reverts
whole, or it lands and books what arrived. In both cases the same thing is asserted about everybody else: their
balances and their exits equal those of a run with an honest asset.

**Done when.** `forge test --match-path 'test/hostile/*' -vv` is green, no cell of the table is empty, and for every
hostile asset one test shows that a user of ANOTHER asset still gets out whole.

## Step 5. Fuzz tests, each with its control

**Add.** For each piece of arithmetic and each entry point that takes an amount or a time: a fuzz test, and beside it
the same body at one point worked by hand.

**Why.** Hand-picked amounts are round, and rounding bugs live in amounts that are not. The control is there for the
opposite failure: an oracle that agrees with the contract for a wrong reason passes every fuzzed case, and is caught
when its figure is compared with a literal somebody worked out on paper.

**Files.** In the suite that owns the behaviour: `testFuzz_<ID>_<promise>(...)` and its control
`test_<ID>_<promise>()`, both calling one shared body.

Bound every range (`x = bound(x, lo, hi)`), and keep `vm.assume` for a rare value a bound cannot express: each run
`vm.assume` drops is a run lost. When a body may land or be refused, its control counts both outcomes and asserts that
both happened. The details are in [invariants.md](invariants.md).

**Done when.** `forge test --match-test testFuzz_` is green, and every `testFuzz_` function has its control in the
same file.

**Two more that a script writes.** Once the tests of steps 2 to 5 call your entry points, `absent.py . --write` writes the test that
holds each part the app does not have, and `arguments.py . --write` the one that exchanges two arguments of every such call and writes
every setting at its two ends ([absent.md](absent.md)). Both take their calls from your own tests, so run them again when
those have grown.

## Step 6. Independent oracles and differential tests

**Add.** A reference of each rule the app computes, written from the specification in the test helpers, and tests that
compare the contract with it. If you ported somebody's math, add a test that compares the port with the original.

**Why.** An assertion that calls the contract's own math library is green when that library is wrong. An independent
reference has its own mistakes, not the contract's, so the two disagree where one of them errs.

**Files.** `test/kit/Reference.sol` (installed: independent reference math) and `test/base/<Rule>Oracle.sol` for the
rules that are yours: a reward schedule, a fee split, a vesting curve. Each oracle has its own self-test against
figures worked by hand.

Two more comparisons belong to this step.

- **A read against its entry point.** Every view that promises what a call will do (`previewWithdraw`, a quote) is
  read right before the call, from the same state in the same second, and equals what the call paid. When the call
  would be refused, the view answers what its documentation says it answers.
- **A path against its sibling.** The same action done two ways (in one call or in two, paid from a wallet or from a
  credit) runs from one snapshot each time and ends in the same state, or differs exactly by what the documentation
  says.

**Done when.** No assertion on an amount calls a library of `src/`. This command prints only lines you can explain,
for example a constant or an error imported by name:

```bash
grep -rnE 'from "(\.\./)+src/' test --include='*.sol' | grep -iE 'lib|math'
```

## Step 7. Invariant campaigns

**Add.** Statements that are true after any sequence of calls, a handler that makes those calls with random inputs, a
ghost ledger that counts what landed, and one deterministic coverage walk per campaign.

**Why.** Single tests try the orders somebody thought of. The books of a contract break in the others: a claim between
a removal and an exit, a deposit in the second of a fee change. Without the coverage walk, a campaign can be green
because every call it made was refused.

**Files.** `test/invariant/<Topic>Handler.sol` on `test/kit/HandlerBase.sol`, and
`test/invariant/<Topic>Invariant.t.sol`.

Start with two statements nearly every app has:

- **Solvency.** What the contract holds of each asset is at least the sum of everything it owes in that asset.
- **Conservation.** Every unit that came in is in exactly one place: paid out, credited, booked, or taken as a fee.

[invariants.md](invariants.md) says how to write the handler, the ghost and the walk.

**Done when.** `forge test --match-path 'test/invariant/*'` is green, and each campaign has a
`test_coverage_<ID>_<whatItReaches>` test that fails when one of the handler's actions never lands. Then plant one bug
(book an amount twice) in a private copy of the project and see the campaign turn red.

## Step 8. The gas ledger and the size gate

**Add.** One measured row per flow a user runs, read back from an engine that runs Glamsterdam's rules, and a gate on
every contract's size and deploy cost.

**Why.** An estimate built from a table of opcode prices misses the calls around the work. A change can make the most
used flow of the app dearer by one new storage slot, and no functional test sees it. A contract can pass every test
and be impossible to deploy, because the engine's own size limit is set for the test contracts.

**Files.** `test/gas/GasLedger.t.sol` on `test/kit/GasMeter.sol`, the raw log, and `audit/GAS-COSTS.md`. The method
and the constants, each with its level, are in [gas-and-size.md](gas-and-size.md).

**Done when.**

```bash
forge test --match-path 'test/gas/*' -vv         # prints one GAS| line per measured call
python3 <skill>/scripts/gas_table.py             # runs the same tests, keeps the lines, writes the table
python3 <skill>/scripts/gas_table.py --diff      # after a later change: which rows moved; writes nothing
python3 <skill>/scripts/check_sizes.py           # exits 0: every runtime and initcode is under its limit
```

The ledger holds a row for each flow of the entry-point map, the heaviest shape a user can send included, and every
regular figure is under `GasMeter.SURE_FIT` (three quarters of the 16,777,216 of EIP-7825), or its longest list was found
with `GasMeter.longest`. Every figure is Glamsterdam's. For a chain that has not adopted those
rules, and for no other reason, `gas_table.py --rules osaka` keeps a second table.

## Step 9. The fork layer

**Add.** For every coming change of Ethereum that touches something your code does: a test of what your code relies
on, tied to that change's row in the roadmap registry.

**Why.** An immutable contract is written once and lives under every later fork. A change that breaks one of its
assumptions is cheap to find before the deploy and cannot be repaired in the contract after it.

**Files.** `test/roadmap/<Fork>.t.sol` and `.forkproof/ties.json`, against the skill's registry
`data/roadmap/eips.json`. The kinds of test, the ids and the shape of the ties file are in
[fork-layer.md](fork-layer.md).

Begin with the structural pins: they take minutes to write and hold for the life of the code. No shipped runtime reads
gas outside a call's gas argument; no source reads `tx.origin`; no rule uses a count of blocks as a clock.

**Done when.** `python3 <skill>/scripts/roadmap_ties.py` lists no row that touches something your code does and has no
test, and no tie that names a test which does not exist.

## Step 10. Tests against a live chain

**Add.** The deployment plan and the main flows, run on a copy of each chain you deploy on, at a pinned block.

**Why.** A real token differs from your mock of it, a dependency can sit at another address on another chain, and a
chain's wrapped coin can behave in its own way. Only the live state shows that.

**Files.** `test/fork/ChainRegistry.sol` (per chain: a key, the chain id, how its RPC address is found, the addresses
of the real dependencies), `test/fork/<App>Fork.t.sol`, and a script that prints the block pins.

The layer is off by default: a plain `forge test` needs no network. A pinned block makes a red repeatable. A red of
this layer counts against the contract only after the RPC (a timeout, a rate limit, a missing old state) and the
harness are ruled out. The discipline is in [worlds.md](worlds.md).

**Done when.** The run with the chains switched on is green twice in a row on the same pins, and a chain that lacks
the dependency is reported as skipped, by name.

## Step 11. Mutation testing

**Add.** Small planted bugs in the code that moves value, one at a time, each expected to turn a test red.

**Why.** It is the only step that tests the tests. A suite can run every line and assert nothing about one of them.

**Files.** `audit/mutants.json`: one entry per mutant (the file, the text to find, the text to put in its place, what the bug
does). `mutate.py --propose` reads the contracts and writes the first ones; the bugs that need to know what the app is for
are added by hand. `audit/MUTATION.md`, generated: which test killed each one, why the others change no result, and
which files hold no mutant.

Plant them where value is priced, booked, paid and refused: flip a rounding, book the amount asked for in place of the
amount that arrived, drop an event, remove a check, swap two roles. A mutant that no test kills is either equivalent
(no result anybody can observe changes: write why) or the sign of a missing test. The method is in
[invariants.md](invariants.md), section 12.

```bash
python3 <skill>/scripts/mutate.py --propose  # adds up to 60 bugs read off the contracts to the list
python3 <skill>/scripts/mutate.py            # copies the project, plants each bug in the copy, writes the record
python3 <skill>/scripts/mutate.py --check    # exits 1 when a bug survived, or was not measured on today's code
```

The script never changes your project's sources. A run that was stopped goes on where it was, and a result is measured again
when the code it was measured on changed.

**Done when.** Every mutant of a value-moving file is killed by a named test or written as equivalent with its reason,
and the document says which files hold no mutant.

## Step 12. Findings: two tests each

**Add.** For every bug somebody reports or a test shows: a temporary proof that it exists, and a permanent test of the
promise it breaks.

**Why.** A paragraph about a bug can be wrong and cannot be run again. One test alone is not enough either: the proof
shows that the harm is real, and the guarantee shows, with its body unchanged, that the fix removed it.

**Files.** `audit-poc/<Topic>.t.sol` (the bug proof: green while the bug is open), the guarantee test in the suite
that owns the behaviour (red while the bug is open), and the entry `F-n` in `audit/FINDINGS.md`. The whole life of a
finding is in [../audit/findings.md](../audit/findings.md).

Proofs run alone, in a build folder of their own, so that the main build stays as it is:

```bash
FOUNDRY_TEST=audit-poc FOUNDRY_SCRIPT=audit-poc FOUNDRY_OUT=out-poc FOUNDRY_CACHE_PATH=cache-poc \
  forge test --match-test '^test_POC_'
```

**Done when.** Each open `F-n` names one green proof and one red guarantee, the guarantee is red on its assertion and
not on its setup, and no other test of the suite is red.

## Step 13. The regression gate and the depth runs

**Add.** One fixed list of commands that every change passes before it lands, and a slower list before a release.

**Why.** Each step above holds a promise only while it is run. A layer that runs on its own profile and stands on
nobody's list can be red for months without a reader.

**Files.** `.forkproof/check.sh`, a CI job that runs it, and a `[profile.deep]` in `foundry.toml`. `init.py` writes the first,
and with `--ci` the second (`.github/workflows/forkproof-gate.yml`). It never overwrites one that is there, and a project whose
own script already runs the tests and compares the documents keeps that script as its gate. The third is
yours to write: the deep campaigns run longer than the default ones (`runs = 1_000` and `depth = 500` are a start).

```bash
bash .forkproof/check.sh              # every change
bash .forkproof/check.sh --release    # before a release: also the deep runs, and nothing left to answer
```

The script runs every step, also after one that fails, and ends with the names of the steps that failed. It is your
project's own file: add the steps only your project has. What it runs, and what it leaves to you:

| When | What runs | What must hold |
| --- | --- | --- |
| Every change | `forge clean && forge test` | no red but the guarantees of open findings, each named in the report |
| Every change | `python3 <skill>/scripts/check_sizes.py` | exits 0 |
| Every change | `python3 <skill>/scripts/check_dead_code.py` | exits 0: no declaration that nothing uses, but those `.forkproof/config.json` keeps with a reason |
| Every change | `python3 <skill>/scripts/check_docs.py` | exits 0: no `OUT OF DATE` line |
| A change of a hot path | the gas ledger and `gas_table.py` | the flows users run most did not get dearer, or the reason is written beside the row |
| Before a release | `python3 <skill>/scripts/check_docs.py --strict` | prints `every file in step`: nothing is left to write or answer, the claims map included when there is one |
| Before a release | `FOUNDRY_PROFILE=deep FOUNDRY_FUZZ_SEED=0x1 forge test --match-test invariant_`, repeated on several seeds | green on every seed |
| Before a release | `python3 <skill>/scripts/mutate.py --check` | exits 0: every planted bug was killed on today's code, or carries its reason |
| Before a release, by hand | the suite under the other fork rules (step 0), the live-chain layer (step 10), every layer with a profile of its own | green, each one named in the release note |

**Done when.** The commands ran on the exact commit that ships, after a clean build, and the report names every red.
The deep run printed the profile's own `runs:` figure beside an invariant: a `default.invariant.` setting written in
a comment above a test also holds under the deep profile and keeps the run small
([invariants.md](invariants.md), section 8).

One forge at a time in one build folder. Two people or two AI agents that build at the same moment read each other's
half-written build: each works in a copy of the project.

## Step 14. Optional: proofs

**Add.** For the few statements that must hold for every number and every caller, and not only for the ones a test tried: a symbolic
check of the compiled code, or a model whose proofs a small program checks.

**Why.** A fuzz test of 512 cases can miss the one value that breaks a packed word or a rounding. A proof covers every value its
statement speaks of, and nothing beyond that statement.

**Files.** Where the project keeps its proofs already: Forkproof finds them by what is in the files. For a project with none, a
symbolic check stands with the other tests of its contract, as `check_<ID>_<property>` beside a test of the same id with values worked
by hand, and a model gets one folder of its own with a document of what it supposes and what is not proved.

**How.** [proofs.md](proofs.md) is the whole standard: when a proof is worth its cost, which tool fits which question, the five checks
of a layer, how a model is tied to the contract, and what may be said about it. One command shows what there is, and one runs it:

```bash
python3 <skill>/scripts/proofs.py .            # what is proved, about what, what it rests on. Nothing runs
python3 <skill>/scripts/proofs.py . --run      # run the layers whose tool is on this computer, and record what came out
```

**Done when.** Each statement was proved in a recorded run and nothing it rests on changed since, no part of it is taken as true
without a document that says so, and each model is tied to the functions it was written from. A statement that timed out stays "not
decided", with a fuzz test of the same property. A project with no proof is done without this step.

---

## Which steps does my app need

"yes" means the framework is not finished without the step. "if ..." names the condition under which the step is
needed. The other words say which part of the step is needed, or what to add to it for that kind of app.

| Step | A token | A vault | An immutable app that holds other people's funds | An app with an off-chain keeper | A hook or plug-in inside another protocol |
| --- | --- | --- | --- | --- | --- |
| 0 the build that ships | yes | yes | yes | yes | yes |
| 1 the world | yes | yes | yes | yes, with the keeper as an actor that can be late or absent | yes, on the host's real bytecode |
| 2 guarantee tests | yes | yes | yes | yes | yes, with a stranger calling the callbacks directly |
| 3 ids and tests list | yes | yes | yes | yes | yes |
| 4 hostile counterparts | if it calls out (a transfer hook, a receiver callback, the native coin) | yes | yes | yes, with a keeper that picks its moment and its arguments | yes, with a hostile user of the host and a hostile asset in it |
| 5 fuzz | yes | yes | yes | yes | yes |
| 6 oracles, differential tests | if it computes (a fee, a rebase, vesting) | yes | yes | yes | yes, against the host's own math |
| 7 invariant campaigns | one: the balances sum to the supply | yes | yes | yes, with the keeper silent for a long time | yes, with the host's other users acting between the calls |
| 8 gas ledger and size gate | the size gate, and a row for `transfer` | yes | yes | yes, with the keeper's call at its largest size | yes: the host's users pay for your code |
| 9 the fork layer | the structural pins | the pins, and each change that touches it | yes | yes, with every rule of time run at shorter block times | yes |
| 10 a live chain | the deployment | yes | yes | yes | yes, on every chain you deploy on |
| 11 mutation testing | if it computes | the value-moving files | yes | the value-moving files | the callbacks and the value-moving files |
| 12 findings | yes | yes | yes | yes | yes |
| 13 the gate, the depth runs | the gate | yes | yes | yes | yes |
| 14 proofs | optional | optional | optional: worth it for packed words and the core arithmetic | optional | optional |

An upgradeable app needs the same steps and one more test: upgrade a populated contract, and show every balance, every
role and every exit equal before and after. An upgrade path does not replace step 9: until somebody makes the upgrade,
the deployed code meets the fork as it is.
