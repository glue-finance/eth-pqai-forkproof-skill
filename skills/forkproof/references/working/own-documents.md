# A project that already has its own documents

Read this when a project had an audit folder, a findings ledger, a tests list or a roadmap file before Forkproof came.
Nothing has to be renamed or moved. The project says where its documents are, and Forkproof reads them there.

**The rule:** a project keeps what it has. Forkproof learns the project's names through `.forkproof/config.json`; a file
is changed only where it is simply different from the standard and carries nothing more (the name of a test, for
example). Before the first change, make a copy of the audit folder outside the project.

## The settings

All of them are optional keys of `.forkproof/config.json`.

```json
{
  "src": "src",
  "test": "test",
  "sizeLimits": "eip-7954",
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
| `documents.<name>` | where the project keeps one document of the standard. The names are `security`, `why`, `findings`, `forkExposure`, `dependencies`, `testsList`, `gasCosts`, `architecture`, `attackMap`, `claimsMap`, `mutation`, `startHere`, `sweep`, and `firms` (a folder). A path that leaves the project is not taken | the standard's own path under `audit/` |
| `documents.firms` | the folder of the audit firms' lists and their index. Name another folder when `audit/external/` already holds the project's own documents about those firms | `audit/external` |
| `ids.finding` | the prefix of the project's finding ids: `"BUG"` reads `BUG-1` | `F` |
| `registry` | the project's own registry of Ethereum's coming changes, in the shape of the skill's `data/roadmap/eips.json`. A row that names its tests (`tests`, `existing`) is answered by them, with no line in `test/roadmap/ties.json`; its `limit` is shown as what the test engine cannot show | the skill's registry, answered in `test/roadmap/ties.json` |
| `sizeLimits` | `"eip-7954"` when the project ships only on chains with the larger contract size. A runtime between 24,576 and 65,536 bytes is then a note, not a place to read | today's limit, 24,576 bytes |
| `gasLedger` | the log of the project's own gas tests, when it is not `audit/gas/ledger.txt`. `file` is its path, `line` the word in capital letters that opens each row, `columns` the name of each whole number of a row, in order. A row is `MEASURED\|G1 deposit, new holder\|50000\|97920\|0\|147920\|…`: the word, the row's id and its text (in one cell or in two), then the numbers. The four names `regular`, `state`, `refund`, `paid` must be there; `cold`, `changed`, `created`, `cleared` are read when named; any other name is a number the page skips. A line `+ Contract 0x…` under a row is a storage slot its call created. The Gas page and the plan then read this file, with the reasons a call is dear and the slots it created | `audit/gas/ledger.txt`, written by `gas_table.py`; without it the tables of `audit/GAS-COSTS.md` |
| `otherIds` | files or folders whose ids belong to somebody else (another firm's report) | every id is the project's own |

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
| `.forkproof/gas.json` | ready-made mixes of calls for the gas page (a year of a user's life), and the prices the page starts from | you |
| `.forkproof/marks.json` | the reader's own marks and notes on functions, tests and reasons. Personal: git ignores it, and the published site leaves it out | the app |

`check_docs.py` names a function the tour mentions and the code no longer has, and a row a gas mix names and the ledger
no longer has. Without a gas ledger in the skill's form, the gas page reads the tables of `audit/GAS-COSTS.md` whose
columns begin with Regular, State, Refund and Paid, and says that it did.
