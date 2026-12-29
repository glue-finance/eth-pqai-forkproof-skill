# Documents that stay in step with the code

**What this file is for:** the discipline that lets a stranger audit the project from its files alone: which document
holds what, how a test gets its id and its name, what is generated, what is committed, and how a release is made.
**Open next:** [`writing.md`](writing.md) for the sentences themselves, or
[`../testing/rules.md`](../testing/rules.md) for the whole procedure of adding a test.

## 1. The documents of a project

Each fact has one home. Another file that needs the fact points to it.

The paths below are the ones a project gets that has no such document yet. A project that keeps its own under other names
keeps them: Forkproof reads them there, and nothing is written twice ([your-repository.md](your-repository.md)).
`python3 <skill>/scripts/places.py .` prints where each one is in this project.

| Document | What it holds | Who writes it |
| --- | --- | --- |
| `audit/SECURITY.md` | scope, actors, entry points, guarantees (`G-n`) with their tests, invariants, open findings, trust assumptions | started from the code by `init.py`, finished by hand |
| `audit/WHY.md` | each choice of the design (`WHY-n`): what the code does, what goes wrong without it, what it leaves on purpose, the tests that hold it | by hand |
| `audit/FINDINGS.md` | the ledger of findings (`F-n`) | by hand |
| `audit/DEPENDENCIES.md` | what the contracts need in order to run (an oracle, somebody who presses a step, a key), and which projects they depend on, by name | started from the code by `init.py`, finished by hand |
| `audit/FORK-EXPOSURE.md` | where the project stands on each fork-proof rule | started from the code by `init.py`, finished by hand |
| `audit/ARCHITECTURE.md` | what each contract is for, who calls whom, what is stored and who writes it, where value rests, the path of each call | started from the code by `init.py`, finished by hand |
| `audit/ATTACK-MAP.md` | one row per attack tried: what the attacker does, the tests that do it, one outcome of five; and where to push next | by hand, its test ids checked |
| `audit/claims.json`, `audit/CLAIMS-MAP.md` | every sentence of the contracts' comments that says never, always, only, exactly and the like, with the test that holds it | the verdicts by hand, the map generated |
| `.forkproof/SWEEP.md` | every class of bug the skill knows, with one verdict each and the test, the reason or the finding behind it | started by `auditors.py`, answered by hand, its answers checked |
| `.forkproof/firms/` | the same for the public lists of twelve audit firms, one file a firm, and the counts in its `README.md`. A row that the code answers by itself has no line in either | started by `auditors.py`, answered by hand; the counts generated |
| `audit/mutants.json`, `audit/MUTATION.md` | the bugs planted in a copy, and the test that noticed each one | the first bugs proposed from the code, the others by hand; the results generated |
| `audit/TESTS-LIST.md` | the families of test ids, the helpers of the test tree, and every test with the promise it states | generated from the suites |
| `audit/GAS-COSTS.md` | the measured gas of each entry point, under Glamsterdam's rules | generated from the run's raw log |
| `.forkproof/ties.json` | which tests answer which change of Ethereum | by hand, checked by a script |
| `audit/START-HERE.md` | the page for an auditor from outside: scope, setup, reading order, what is not a finding, how to report one in private | started by `init.py --auditors`, finished by hand |

A filled example of each part of the seven that `init.py` starts from the code is in
[filled-documents.md](filled-documents.md). It stays there: nothing invented goes into a project's own documents.

Five of them are asked for only when they are there: `ARCHITECTURE.md`, `ATTACK-MAP.md`, `CLAIMS-MAP.md`, `MUTATION.md` and
`START-HERE.md`. A project without one is not out of step. Once the file exists, `check_docs.py` holds it to the code like
the others. Write the claims map (`claims_map.py`) when the comments are finished, and plant bugs (`mutate.py`) when the
suite is.

**A change updates its documents in the same change, in the same commit.** A document that is corrected later is
wrong in between, and nobody knows for how long.

**An entry point is finished before the next one is started.** It is finished when it has its promise in one sentence (the
`@notice`), the tests of that promise, its row in the gas ledger (`gas_table.py`), and an answer in
`.forkproof/ties.json` to each scheduled change of Ethereum that touches it (`roadmap_ties.py` lists them). What is
left for the end is missing from every page and every document until then.

| When you change | Update in the same change |
| --- | --- |
| what an entry point does | everything that finishes it: the notice, the tests, its gas measured again, its answers in `ties.json` |
| an entry point (added, removed, a new guard, a new refusal) | the entry-point map in `SECURITY.md`, its path in `ARCHITECTURE.md`, the NatSpec, the tests of its guard |
| a contract, a stored variable, a call from one contract to another | the tables of `ARCHITECTURE.md` |
| a sentence of a comment that promises something | its entry in `claims.json`; then run `claims_map.py` |
| the code a planted bug stands in, or the test that killed it | run `mutate.py` again: it measures only what the change touched |
| a function or a file is removed or moved, and bugs were planted in it | `mutate.py --fix`: it takes out the bugs that have no place any more and corrects the totals, and it runs nothing |
| a test that `SWEEP.md` or a firm's list names, or what the app can do (a price, an owner, a new asset) | the rows that name it, and every topic answered `N/A` for a reason that is no longer true |
| an attack somebody tried, whatever came out | a row of `ATTACK-MAP.md`; when the attack works, a finding too |
| a choice of the design | the entry of `WHY.md`: the text of what the code does today, or a new entry after the last |
| a test | its notice, the suite's header; then run the generator |
| a finding's state | `FINDINGS.md`, the row in section 6 of `SECURITY.md`, `WHY.md` when it is fixed or accepted |
| what the contracts need from outside the chain, or which project's contracts they call | `DEPENDENCIES.md`, and `.forkproof/dependencies.json` for what no contract shows |
| a call whose failure the contract tolerates | `FORK-EXPOSURE.md` and the `WHY.md` entry that allows it |
| any other code on a path users run, or the size of a contract | measure again, then regenerate `GAS-COSTS.md` |

## 2. The tests list is the source of truth against duplication

`audit/TESTS-LIST.md` opens with two tables: the families of ids (the prefix, its subject, its files, how many tests) and
the helpers (every base, kit, oracle, handler and mock, with what it is for). Then it has one section per suite file, the
suite's purpose line, and one line per test with the promise it states. `scripts/tests_list.py` of the skill writes it from
the suites, and with `--check` says whether it is out of date. Nobody edits it by hand.

Before you write a test:

1. **Search the list by behaviour,** not by the name of a function: the families, the suite's section, its purpose line,
   then the lines of its tests. Look for a helper in the second table before you write one.
2. **Confirm in the code:** `grep -rl '<keyword>' test/`, and open the nearest tests.
3. **If a suite owns the behaviour, the test goes there.** A new suite is made only when none does, in the folder where the
   project keeps tests of that kind: `test_plan.py --next` names the file.

Without this step a project ends with three tests of one promise in three folders. When the promise changes, two are
updated and the third keeps asserting the old one.

Do not make folders such as `test/poc/`, `test/scratch/` or `test/tmp/`. A temporary proof lives in `audit-poc/`,
outside `test/`, so a plain `forge test` and the generator never meet it.

## 3. Ids and names

**The id of a test** is a family prefix, which starts with a capital letter, and a number: `VD3`. The family names a
subject (`VD`, deposits of the vault), not a file: a family can span suites when its subject does. The first table of
`audit/TESTS-LIST.md` has one row per prefix. Its subject is what the `@title` of the suites says, and a family whose suites
name two subjects is marked there: split it, or give the suites one subject.

These are the project's other ids. Each has its own numbering, and none is a test's id:

| Id | Names | Lives in |
| --- | --- | --- |
| `G-n` | a guarantee: a promise the contracts keep | `audit/SECURITY.md` |
| `WHY-n` | a choice of the design | `audit/WHY.md` |
| `F-n` | a finding | `audit/FINDINGS.md` |

`check_docs.py` looks up each of the three wherever it is cited, in a document or in a comment of `src/` and `test/`, and
names the ones its document does not have. When a project uses one of these shapes for something else (the numbers of
another firm's report, for example), list that file or folder under `"otherIds"` in `.forkproof/config.json`.

**A number is never reused and a gap is never filled.** An old report, a commit message or a comment may still cite
the number; if it names something else today, the citation is wrong and looks right.

**The next id is the highest in the whole tree plus one,** read from the code and not from a document:

```bash
P=VD   # the prefix exactly as it stands before the number
grep -rhoE 'function (test|testFuzz|invariant|check)_[A-Za-z0-9_]+' test \
  | tr '_' '\n' | grep -E "^${P}[0-9]+[a-z]?$" | sed -E "s/^${P}([0-9]+).*/\1/" | sort -n | tail -1
```

Every prefix in use, to pick a new one that nobody has:

```bash
grep -rhoE 'function (test|testFuzz|invariant|check)_[A-Za-z0-9_]+' test \
  | tr '_' '\n' | grep -E '^[A-Z][A-Z0-9]*[0-9]+[a-z]?$' | sed -E 's/[0-9]+[a-z]?$//' | sort -u
```

A variant of one guarantee takes a letter (`VD3b`). A new family is for a new subject only. Its row is in the table as
soon as the generator runs.

**The name says what is held.** Write the contract's promise, not the attack and not the function:

| Write | Not | Because |
| --- | --- | --- |
| `test_VD3_aDonationTakesAtMostAMillionthOfADeposit` | `test_donationExploit` | the test stays after the bug is gone, and a green "exploit" says the opposite of what is true |
| `test_VR2_noRoleCanStopARedemption` | `test_redeem2` | a red in a log must say what broke |
| `invariant_VI1_sharesNeverWorthMoreThanTheVaultHolds` | `invariant_solvency` | a reader can tell whether the assertion matches the name |

- An invariant is `invariant_<ID>_<property>`. A coverage walk is `test_coverage_<ID>_<whatItReaches>`.
- One promise can have several tests, and they share its id: a fuzz test beside its unit control, an invariant beside its
  coverage walk, one invariant in several campaigns. Two different promises never share one
  ([`../testing/rules.md`](../testing/rules.md), step b).
- Every suite opens with a NatSpec block whose `@title` names the suite, its id range and its subject.
- Every test carries one notice line in the `///` form, `/// @notice VD3: a donation ...`, that holds the id and the
  whole promise. The generator quotes this line, so a promise that starts on the second line is lost from the list.
- The guarantee test of an open finding says so in its notice: `/// @notice VD3 (F-1, guarantee): ...`.
- Every assertion message starts with the test's id, so that a red log names its test.

## 4. Documents describe the current state only

No "was", "previously", "changed to", "now", "new", "fixed" in a document, a NatSpec block or a test's comment. A
reader who meets "the fee is now rounded up" must find out what it was, when it changed and whether the sentence is
still current. "The fee is rounded up" needs nothing else.

The history has a home of its own, the git log. What a reader needs from it is the reason, and the reason is written
as a present fact in `audit/WHY.md`: what goes wrong without the choice.

## 5. A count is never typed

A number in a document is either written by a script or checked by one. That holds for the number of tests and suites,
bytecode sizes, gas figures, the number of rows of a table and the number of open findings.

- The number of tests stands in one place, the header of `audit/TESTS-LIST.md`, and the generator writes it. A
  document that quotes it copies that line, once per release, after the last test is in.
- Two counts exist, and they are never mixed: the list counts test functions, while the test runner counts an
  invariant campaign as one and counts skipped tests apart. A document says which one it quotes.
- A size is the output of the size gate on the code the document describes. A gas figure is a row of the gas
  ledger, measured under Glamsterdam's rules. A figure measured under older rules names them beside it.
- A figure that has not been measured again since the code changed is marked as such. It is never estimated.

Give the scripts a `--check` mode that writes nothing and exits with an error when a file is out of step, and run it
beside the tests. A rule that no command checks holds until the first busy day.

When several agents write one change, each writes its own suites, and one of them runs the generators once at the
end. Two agents that edit one generated file overwrite each other. They hand their work over in `AGENT-SYNC.md`: what
changed, what was checked, what the owner decided, what is open. The rule `fp-agent-handoff.md` says when to read it and
when to write in it.

## 6. What is committed and what is not

`.gitignore` is a list of paths, not a place to keep secrets. A key that was committed once is public, also after the
file is removed: replace the key.

| Committed | Never committed |
| --- | --- |
| sources, tests, the test kit, fixtures | keys, `.env` files, RPC addresses that carry a token |
| the documents of `audit/`, the generated ones included | build outputs and their caches (`out/`, `cache/`, `out-*/`, `cache-*/`) |
| the scripts and the compiler settings (`foundry.toml`) | the temporary proofs (`audit-poc/`) |
| lock files that pin a dependency or a checklist at a commit | text of a third party fetched for reading (`.forkproof/firms/.cache/`) |
| the gate, `.forkproof/check.sh` | the agents' log, `AGENT-SYNC.md`, unless a team shares it on purpose |
| the raw log a gas ledger is generated from | notes that belong to one person's machine |

A generated file that a reader needs, such as the tests list, is committed: an auditor reads it without running
anything. A fixture that a tool generated is committed too, and it is changed only by running the tool again.

Put sources into folders by role and give each folder a `README.md` that lists its files. A new contract lands with
its row there.

### Tests that read the repository

Firms ask about the project as well as about its code: is it built by one compiler, which version of each library is inside, does the security page name
every function that can change state. `python3 <skill>/scripts/repository_tests.py .` (for a person, `npx forkproof repository`) writes one Solidity file
whose tests answer up to thirteen of these questions by reading the documents, where this project keeps them, beside the build. It deploys nothing.

- **What is written.** One test for each question the project has the files for, beside its other tests. Each of the others is named with what is
  missing. `--dry-run` shows both and writes nothing, and a file that exists is never written over.
- **What it may read.** Forge lets a test read only what a list allows. The file brings its own, in the line above the contract: one entry for each file or
  folder, to read and not to write, for these tests alone. `foundry.toml` stays as it is. When you add a page, add its line there, and never `./`: one
  changed line in any library a test calls could then read your `.env`, a keystore or an unpublished finding.
- **What it never asks for.** A file git ignores, an environment file, a key, a keystore, the ledger of the findings, or a folder that holds one of them.
  The question is then left out. The folder of the build is the one exception that git ignores: the compiler made it from the sources.
- **What stays with the scripts.** The attack map, the names a document cites, the claims of the comments, dead code and sizes are checked by the gate,
  and no test is written for them. `check_docs.py` also compares the contracts and the entry points with the pages, but it lists a missing one as
  still to write, and only the gate runs it. The tests are red in `forge test`, for everyone who runs the suite.
- **What a green test says.** Its own sentence and no more. A page that names a function may still describe it wrongly.
  `data/repository-questions.json` says for each row of the firms' lists what is left to read, and most rows are held in part only.

A test says which question it answers in its comment, `/// @custom:repository licence`. It may be moved and renamed. A test you wrote yourself carries
that line too, and the script then does not offer another one. The paths, the libraries and the compiler stand at the top of the file as they were on the
day it was written: a test that is red after one of them changed says so, and that line is what is corrected.

It needs a project that forge builds. In a Hardhat project without a `foundry.toml` nothing is written, because the tests read the build in the form
forge writes it.

## 7. The audit firms' lists

The answers to the firms' public lists live in `.forkproof/firms/`, tests in a firm's own shape in `test/external/` on a
profile of their own, and no third-party text is committed. The procedure is in
[`../audit/external-checklists.md`](../audit/external-checklists.md).

## 8. The release flow

1. **Choose the commit.** Everything below runs on the exact commit that ships. A change after the gate, a comment
   included, starts the gate again: a comment can change the bytecode's metadata.
2. **Run the whole gate from a clean build:** `bash .forkproof/check.sh --release`. It builds from nothing, runs the suite,
   the size and deploy-cost gate, the check for code nobody runs, the generators in `--check` mode, the documents (a claim
   nobody answered is red here), the depth runs of the invariant campaigns, and the record of the planted bugs. Then run
   what only your project has: the layers on a profile of their own, and a dry run of the deploy.
3. **Read the reds.** The only red allowed is the guarantee of a finding that section 6 of `audit/SECURITY.md` lists.
   A release with an open finding is a decision of the builder, written down as one. The finding keeps its severity, its
   red test and its place in what is published ([`../audit/findings.md`](../audit/findings.md), section 8).
4. **Copy the counts** into the documents that quote them.
5. **Check the date of the roadmap snapshot.** If it is older than your previous release, refresh it before you ship
   ([`../forks/roadmap.md`](../forks/roadmap.md), "The refresh procedure").
6. **Tag the commit and deploy from it.**
7. **Compare the code on the chain with the build, before anybody sends value.** From a clean build of the tag:

   ```bash
   forge clean && forge build
   python3 <skill>/scripts/check_deployed.py --rpc <any node> --address 0x... --contract Vault
   ```

   Run it once for each contract and each linked library. It exits 0 when the runtime is the same byte by byte. The values
   of the immutables and the addresses of the libraries differ from the build on purpose: it prints them, and you compare
   each with what you meant to deploy. When the build links libraries, build with the same `--libraries` as the deployment.
   The script says nothing about storage: read the owner, the settings and the addresses the constructor wrote, one by one.
   If anything differs, tell nobody the address, and find out why first.

### When the project goes public

1. `python3 <skill>/scripts/init.py --auditors` writes `audit/START-HERE.md`. Answer every line of it: the scope, how a
   finding is reported in private, what is not a finding. `check_docs.py` lists what is still to answer.
2. Read `audit/ATTACK-MAP.md` as a stranger does. "Where to push next" says what nobody has tried: a reviewer whose time is
   short begins there.
3. Read what git would publish (`git ls-files`) once more against the right column of section 6.
4. After the push, and once the person made the repository public: `python3 <skill>/scripts/check_public.py`. It asks as a
   visitor with no account whether the repository can be read and whether every source file is in it, and the page CROPS
   shows the answer. A source file that changes afterwards is named there until it is pushed and the script ran again.
