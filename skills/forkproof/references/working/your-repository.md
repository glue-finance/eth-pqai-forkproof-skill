# A repository keeps its own order

**What this file is for:** how Forkproof works in a repository that is organised by the people who build it: how it finds the
contracts, the tests, the proofs and the documents, where a new one goes, and what to do when something was moved or is not found.
**Open next:** [own-documents.md](own-documents.md) for every setting, or [docs-in-step.md](docs-in-step.md) for what each
document holds.

## The rule

**Forkproof keeps track of where things are. It does not take them over.** Contracts, tests, proofs, scripts and documents stay in the
folders the project chose, under the names the project chose. Nothing is moved, renamed or copied to fit a standard, and
nothing exists twice. What belongs to Forkproof alone (its settings, its answers, its map, its gate) stands in one folder,
`.forkproof/`.

So, for an AI that works in the repository:

1. **Read the map before you write a file:** `python3 <skill>/scripts/places.py .` prints it, and `.forkproof/places.json` keeps it.
2. **A new test goes beside the tests of its kind,** into the file that already tests that entry point when there is one.
3. **A new document is written only when the project has none for that purpose.** One that exists under another name is read
   there, and completed there.
4. **A new test is named as the tests beside it are named.** The names of the tests that exist stay as they are.
5. **When you think something is in the wrong place, say so.** Moving it is the builder's decision, never a step of the set-up.

A path in the other pages of this library (`audit/SECURITY.md`, `test/gas/`, `test/kit/`) is what a project gets that has
nothing yet. Read it as "the project's own place for this": the map says which one that is.

## How each place is found

| What | How it is found, the first answer that exists |
| --- | --- |
| the contracts | `src` in `.forkproof/config.json`; the source folder named in `foundry.toml` or in the Hardhat settings; the folder at the top that holds Solidity files with no test in them |
| the tests | `test` in `.forkproof/config.json`; the test folder of the toolchain and of every profile of `foundry.toml`; and any other folder at the top with a Solidity file in it that holds a test |
| what each test is for | the test itself, never its folder: a function a fuzzer runs is an invariant, one that prices a call is a gas test, one that asks for a live chain, itself or through a contract it inherits, is a fork test, one a prover runs is symbolic. One folder name counts: a file whose path says `gas` |
| what the tests are built on | the Solidity files of the test folders with no test in them: fixtures, mocks, handlers |
| the proofs | what is written in the files, never a folder's name: a Lean theorem, a Certora rule, a Halmos check, and the same for the other tools of [proofs.md](../testing/proofs.md). The harnesses that a Certora settings file names belong to it |
| what the proofs rest on | `formal` in `.forkproof/config.json`: the project's own command, the document of what is supposed, the file of the ties; else what `.forkproof/proofs.json` holds |
| the documents | `documents` in `.forkproof/config.json`; else the standard name in `audit/`, or in the folder `documents.folder` names |
| the command before a change is done | the script that runs the tests and compares the documents with the code, itself or through another one; else `.forkproof/check.sh` |
| other projects in the same repository | a folder with a `foundry.toml` or a Hardhat configuration of its own. It is a project of its own, read when you open that folder |

The page **Repository** of the app shows the same, with how each place is known.

## Where a new thing goes

```bash
python3 <skill>/scripts/places.py . --new unit Vault      # the file for a new test of Vault, and why there
python3 <skill>/scripts/places.py . --new gas Vault       # the kinds: unit, invariant, gas, live, symbolic
python3 <skill>/scripts/test_plan.py . --next             # the next test that is owed, with the file it goes into
```

- **A test.** The file that is most about the entry point: a test that calls two functions counts a half for each, and a file
  that holds little else counts for more, so a suite of random walks is not taken for the home of everything. When no test
  calls it, the file that is most about its contract. When there is none, a new file: named as the project names its files, in the folder that holds most tests of that
  kind, and in the folder of the same name when the tests stand in the same order as the contracts. A project with all its
  tests in one folder gets the new one there too. The page **Repository** lists the file of every entry point.
- **A helper** (a mock, a hostile token, a fixture). Beside the project's own. Look at what is there first: a second
  `MockERC20` is the kind of double this page exists to prevent.
- **A proof.** A check that a tool runs on the code is a Solidity test, and goes where `--new symbolic` says. A model for a proof assistant
  goes beside the one the project has, or into a folder of its own at the top (`--new model`).
- **A document.** `init.py` writes one only when the project has none, by its settings or by its name. `--documents
  docs/audit` chooses the folder for the ones it writes.
- **The test kit.** A project with no Solidity test gets it in `test/kit/`. A project with tests gets nothing it did not ask
  for: `init.py . --kit HostileTokens --kit-to test/mocks` puts one part, with the parts it needs, where the project keeps
  such files.

## How the tests are named

A project that starts with Forkproof gives each test an id, `test_VWD3_aStrangersDepositNeverLowersAWithdrawal`, so that a log, a
document and a person can cite it in one word. A project that had tests before keeps its names: at the first set-up, when fewer
than half of its Solidity tests have that form, `init.py` writes `"ids": { "test": "own" }` into the settings. The gate then asks no
test for an id or a notice, a word like `ERC20` in a name is not read as one, and the documents cite a test by its whole name.
Tests in JavaScript, TypeScript and Python are always cited by their titles.

```bash
python3 <skill>/scripts/places.py . --names own      # the tests keep the project's names
python3 <skill>/scripts/places.py . --names ids      # each test carries an id from now on
```

## When something was moved

The repository is right and the map is old, never the other way round.

```bash
python3 <skill>/scripts/places.py . --check       # what the map or the settings say that is not true any more
python3 <skill>/scripts/places.py . --follow      # write the new path of a moved document into the settings
python3 <skill>/scripts/places.py . --write       # write the map again, as the repository is now
```

A document that the settings name and that was moved is found by its name and read at its new place, as long as one file of the
repository has that name. When two have it, nothing is guessed, and `--check` says so. `check_docs.py`, and so the gate, runs
the same check.

## When a place is not found, or found wrongly

```bash
python3 <skill>/scripts/places.py . --use security=docs/THREAT-MODEL.md     # this file is the project's threat model
python3 <skill>/scripts/places.py . --use src=core/src,periphery/src        # the contracts are in two folders
python3 <skill>/scripts/places.py . --use test=test,spec                    # and so are the tests
python3 <skill>/scripts/places.py . --apart docs/FINDINGS.md                # the name is alike, the thing is another
```

Each writes one key into `.forkproof/config.json`. Write there only what the files do not show: a folder that `foundry.toml`
names is read from `foundry.toml`, and a second copy of that fact in the settings can only become wrong.

Three things are reported and never decided for the project:

- **A document whose name says it may be one of the standard's** (`docs/threat-model.md`). A name is no proof. Read it, then
  `--use` or `--apart`.
- **Two files for one thing,** where one of them came with Forkproof: keep the project's own.
- **Solidity files in no folder of contracts or tests.** No page looked at them. When one is deployed, name its folder.

## What stands in `.forkproof/`

| File | What it is | Committed |
| --- | --- | --- |
| `config.json` | the settings: only what the project has to say because its files do not | yes |
| `places.json` | the map | yes |
| `version.json` | the version of Forkproof these files are in step with | yes |
| `check.sh` | the gate, in a project that had no command that does both things. It is the project's own from then on | yes |
| `ties.json` | which test, or which sentence, answers which change of Ethereum | yes |
| `review.json` | the answers to the audit checks | yes |
| `dependencies.json` | what the contracts need besides the chain, and whose contracts they use | yes |
| `seen.json`, `seen-edges.json` | what the project's own tests were seen doing, the last time they ran | yes |
| `proofs.json` | what the proofs rest on, and what each run of a prover said on which day | yes |
| `public.json` | what a visitor saw at the repository's public address | yes |
| `tour.md`, `gas.json`, `runtime-edges.json` | the guided tour, mixes of calls for the gas page, calls the compiler cannot see | yes |
| `marks.json`, `cache/` | one person's own marks, and what is kept to be faster | no |

None of them holds a copy of a contract, a test, a proof or a document. The review that is published in the folder `forkproof/`
([website.md](website.md)) holds none either: it reads the files where they are.

## A repository set up before 1.5.0

It is read as it is. Up to 1.4.0 the gate stood in `scripts/check.sh`, the answers to Ethereum's changes in
`test/roadmap/ties.json`, and the test kit in `test/kit/`. Each of them stays there and is used there: a project's gate, its ties
and its kit are the project's own files. `python3 <skill>/scripts/places.py . --write` adds the map, and nothing else changes.
