# A project that already has its own documents

Read this when a project had an audit folder, a findings ledger, a tests list or a roadmap file before Forkproof came.
Nothing has to be renamed or moved. The project says where its documents are, and Forkproof reads them there. How the
contracts and the tests are found, and where a new file goes: [your-repository.md](your-repository.md).

**The rule:** a project keeps what it has. Forkproof learns the project's names through `.forkproof/config.json`; a file
is changed only where it is simply different from the standard and carries nothing more (the name of a test, for
example). Before the first change, make a copy of the audit folder outside the project.

## The settings

All of them are optional keys of `.forkproof/config.json`. Write only what the project's files do not show by themselves:
`foundry.toml` and the Hardhat settings already say where the contracts and the tests are.

```json
{
  "sizeLimits": "eip-7954",
  "repository": "https://github.com/owner/name",
  "documents": {
    "security": "docs/SECURITY-REVIEW.md",
    "findings": "docs/ISSUES.md",
    "forkExposure": "docs/roadmap/exposure.md",
    "firms": "docs/firms"
  },
  "ids": { "finding": "BUG" },
  "registry": "docs/roadmap/eips.json",
  "gasLedger": {
    "file": "docs/gas/raw.txt",
    "line": "MEASURED",
    "columns": ["regular", "state", "refund", "paid", "run", "cold", "changed", "created", "cleared"]
  }
}
```

| Key | What it says | Without it |
| --- | --- | --- |
| `src`, `test` | the folder of the contracts, and the folder of the tests: one path, or a list of them (`"src": ["core/src", "periphery/src"]`) | what `foundry.toml` or the Hardhat settings say, then the folders that hold such files |
| `documents.folder` | the folder of every document the settings do not name one by one. The two lists Forkproof asks a project to answer stay in `.forkproof/` | `audit` |
| `documents.apart` | documents whose name is like one of the standard's and that are another thing, as a list | `places.py` keeps saying that each of them may be the one of the standard |
| `kit` | the folder that holds the parts of the test kit, when it is not a folder `kit` among the tests | `test/kit` |
| `ties` | the file with the answers to Ethereum's changes | `test/roadmap/ties.json` when it exists, else `.forkproof/ties.json` |
| `documents.<name>` | where the project keeps one document of the standard. The names are `security`, `why`, `findings`, `forkExposure`, `dependencies`, `testsList`, `gasCosts`, `architecture`, `attackMap`, `claimsMap`, `mutation`, `startHere`, `sweep`, `testPlan`, `claims`, `mutants`, `mutationLog`, and two folders, `firms` and `gasFolder`. A path that leaves the project is not taken. A file that was moved is followed when one file of the repository has its name | the standard's own path: under `audit/`, and in `.forkproof/` for `sweep` and `firms` |
| `documents.sweep`, `documents.firms` | the list of bug classes, and the folder of the audit firms' lists with their index | `.forkproof/SWEEP.md` and `.forkproof/firms`. A project set up with 1.4.0 or older has them in `audit/SWEEP.md` and `audit/external/`: they are read there |
| `ids.finding` | the prefix of the project's finding ids: `"BUG"` reads `BUG-1` | `F` |
| `ids.test` | `"own"`: the tests keep the names the project gave them. None owes an id or a notice, and a document or an answer cites a test by its name. `init.py` writes it at the first set-up of a project with tests of which fewer than half are named `test_<ID>_…` with a notice that opens with the id; `places.py --names own` and `--names ids` change it | every Solidity test is named `test_<ID>_<whatItPromises>`, and the gate says which is not |
| `registry` | the project's own registry of Ethereum's coming changes, in the shape of the skill's `data/roadmap/eips.json`. A row that names its tests (`tests`, `existing`) is answered by them, with no line in `.forkproof/ties.json`; its `limit` is shown as what the test engine cannot show | the skill's registry, answered in `.forkproof/ties.json` |
| `sizeLimits` | `"eip-7954"` when the project ships only on chains with the larger contract size. A runtime between 24,576 and 65,536 bytes is then a note, not a place to read | today's limit, 24,576 bytes |
| `repository` | the web address of the project's own repository, for `check_public.py`. Name it when the folder's git remote is another place (a fork, a private mirror) | the git remote `origin`, then `package.json` |
| `gasLedger` | the log of the project's own gas tests, when it is not `audit/gas/ledger.txt`. `file` is its path, `line` the word in capital letters that opens each row, `columns` the name of each whole number of a row, in order. A row is `MEASURED\|G1 deposit, new holder\|50000\|97920\|0\|147920\|…`: the word, the row's id and its text (in one cell or in two), then the numbers. The four names `regular`, `state`, `refund`, `paid` must be there; `cold`, `changed`, `created`, `cleared` are read when named; any other name is a number the page skips. A column named `outcome` holds a word: `landed`, `refused` (the measured call reverted), or nothing. A line `+ Contract 0x…` under a row is a storage slot its call created. The Gas page and the plan then read this file, with the reasons a call is dear and the slots it created | `audit/gas/ledger.txt`, written by `gas_table.py`; without it the tables of `audit/GAS-COSTS.md` |
| `otherIds` | files or folders whose ids belong to somebody else (another firm's report) | every id is the project's own |
| `setUp` | `false`: `places.py` wrote these settings before the project was set up. `init.py` then begins the project, and takes the line out | the project is set up |

`roadmap_ties.py` prints which registry it read in its first line.

## Files the project generates itself

- **The claims map.** A project that already decides, in a script of its own, which test holds which sentence of the
  comments writes `audit/claims.json` from that script and names the command in it: `"generator": "python3
  scripts/claims.py --out audit/CLAIMS-MAP.md"`. `claims_map.py` then says in the map's first lines that neither file is
  edited by hand, and `--add` and `--prune` refuse to write: the project's script is the one source. The script calls
  the skill's own finder (`claims_map.find`) and its `render` and `save`, so the two never disagree on what a claim is.
- **The tests list.** A part written by hand stays inside the generated file, between the two comment lines
  `<!-- written by hand: tests_list.py keeps what stands between this line and the next one like it -->` and
  `<!-- end of the part written by hand -->`. `tests_list.py` writes everything else again and keeps that part as it is.

## Where a contract's row may stand

`ARCHITECTURE.md` section 1 lists every contract. A project that keeps one `README.md` per source folder has its rows
there: a contract's row counts in the `README.md` of its folder or of a folder above it, written as `` `Name` `` or
`` `folder/Name` ``.

## Calls the compiler cannot see, many at once

`.forkproof/runtime-edges.json` takes two short forms for an edge's target, beside a single function:

- `@external-of:Reads` is every external or public function of the contract or library `Reads` (a fallback that passes
  every unknown call to a library).
- `@callers-of:Frames.relay` is every function whose own body calls `Frames.relay` (a contract that calls itself back
  through one relay).

The reader walks an edge by what it is:

| The edge | How it is written | What a walk does with it |
| --- | --- | --- |
| the contract calls itself again with the calldata it was given | `@callers-of:…`, or `"returnsTo": "caller"` beside targets named one by one | the call returns into the function that was called, and into no other: a function is never said to reach its siblings through the relay |
| a fallback, or a function that runs whatever its data names | `@external-of:…` | one call reaches the one function it names: the fallback's own page lists them all, and a test that calls one of them through the contract reaches that one and the fallback |
| anything else | one function, or a list of them | followed as a call. When an outside function leads to callbacks in several contracts of the project, a call made by one of those contracts comes back to that contract's callback |

A call to a function the target does not declare is read as a call of its fallback, and a plain transfer of the coin
as a call of its `receive`, with no edge written.

## Many answers at once

A large project meets hundreds of places an audit check asks somebody to read. Read them in batches, write the answers
of a batch in one JSON file, and apply it after one reading of the code:

```
python3 <skill>/scripts/review.py . --json > places.json
python3 <skill>/scripts/review.py . --answers batch.json --by "who answered"
```

`batch.json` is a list of `{"rule": "MATH-3", "place": "<the place's key>", "state": "ok", "note": "why"}`. All of them
stand, or nothing is written. A place nobody can answer honestly is left out of the file and stays open: an open place
is the truth, and an answer that only empties the list is not.

The same holds for the sweep and the firms' lists: a row whose property no test asserts and no written reason covers
stays empty, and the report says which rows are empty and why.

## What the app reads beside the documents

| File | What it is | Who writes it |
| --- | --- | --- |
| `.forkproof/tour.md` | the guided tour: steps in reading order, each with the functions to read and the questions to ask. Without one the app offers a start made from the entry points | you |
| `.forkproof/gas.json` | ready-made mixes of calls for the gas page (a year of a user's life), the prices the page starts from, and what the project says about its own gas rows (the next section) | you |
| `.forkproof/marks.json` | the reader's own marks and notes on functions, tests and reasons. Personal: git ignores it, and the published site leaves it out | the app |

## What the project says about its own gas rows

The Gas page reads a row by the text it begins with: `deposit, new holder` is a row of `deposit`. Three things it cannot
read there, and asks for in `.forkproof/gas.json`, beside the mixes. Every part can be left out:

```json
{
  "scenarios": [{ "name": "A first day", "items": [["G2 deposit, new holder", 3], ["G5 withdraw, a part", 1]] }],
  "functions": {
    "Vault.deposit": { "usual": "G2 deposit, same holder again" },
    "Factory.create": { "rows": ["G7 a new vault, no name"], "often": "once" },
    "Hook.afterSwap": { "inside": ["G9*", "swap, no order waiting"] }
  },
  "evidence": {
    "meter": ["GasMethodTest"],
    "lengths": ["test_G4_oneHundredHolders"],
    "code": ["audit/GAS-COSTS.md"]
  }
}
```

| Key | What it says | Without it |
| --- | --- | --- |
| `functions.<name>.usual` | the one row that is what people pay on most days. The page then shows its figure alone | the page shows the cheapest and the dearest row, and says that no row is named as the usual one |
| `functions.<name>.rows` | rows that measure this function and do not begin with its name | such a row stands under "Beside the functions" and the function is not measured |
| `functions.<name>.inside` | rows that measure a call to something else, inside which this function runs (a hook, a callback). The function then owes no row of its own | a function that only another contract, fixed for good, may call is recognised from its check; the page asks about rows that hold its word |
| `functions.<name>.often` | `"once"` for a step done one time, such as creating something: it stays out of the grade. `"again"` for a function that puts a new contract on the chain and that people do call often | a call whose state gas shows new code on the chain is taken as done once |
| `evidence.meter` | what holds the meter to a call whose cost is known | a row that begins with `coin transfer` and reads 21,000 |
| `evidence.lengths` | what measures at two lengths the things that can grow | two rows of one function whose texts differ in one number |
| `evidence.code` | what shows which code the figures were measured on | `audit/gas/measured.json`, written by `gas_table.py` |

A row is named by its id and its text, by its text alone, or by an id that has one row. `rows` and `inside` also take an
id with several rows, and the beginning of a name with a `*` after it. An evidence is a test's id or name, a test
contract, or a file of the project. The page finds it and says that the project names it; it does not judge what it
shows. A name that stands for nothing is listed on the page.

Two contracts with one function of the same name, one that only inherits it included, need the contract's name at the
beginning of the row: `Coin.transfer, first time`. Without it the row counts for neither, and the page asks which one it is.

## What `check_docs.py` says of them

`check_docs.py` names a function the tour mentions and the code no longer has, and a row a gas mix names and the ledger
no longer has. Without a gas ledger in the skill's form, the gas page reads the tables of `audit/GAS-COSTS.md` whose
columns begin with Regular, State, Refund and Paid, and says that it did.
