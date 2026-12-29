# Documents in step with the code

A document that says something the code no longer does is worse than no document: a reader trusts it. So a change is
not done until the documents say what the code now does.

## After every change

Run both, and read what they print:

```bash
python3 <skill>/scripts/check_docs.py        # must exit 0: no OUT OF DATE line. It also lists what is still to write
python3 <skill>/scripts/review.py --check    # no FAIL line without a written answer
```

`<skill>` is the folder of the forkproof skill. The gate, `bash .forkproof/check.sh`, runs both after the build, the tests and the
other checks: a change passes it before it lands. A project that has a gate of its own keeps it: `.forkproof/places.json` names it.

## Where things are

The repository keeps its own order. `.forkproof/places.json` says where the contracts, each kind of test and each document are in
this one, and the paths below are the usual ones: read `audit/SECURITY.md` as the threat model, wherever this project keeps it.

- **A new test goes beside the ones that exist:** `python3 <skill>/scripts/places.py --new unit <Contract>` prints the file.
- **Nothing is written twice.** No contract, test or document is copied into another folder, `.forkproof/` included.
- **A folder or a document moved?** `places.py --follow` writes the new path into the settings, `places.py --write` renews the map.

## One entry point at a time

An entry point is finished before the next one is started. It is finished when it has all four:

1. its promise in one sentence, the `@notice`, and the code that keeps it;
2. the tests of that promise;
3. its gas: a test beside the project's gas tests that prints its row, then `gas_table.py`;
4. an answer in `.forkproof/ties.json` to each scheduled change of Ethereum that touches it: `roadmap_ties.py` lists them.

When what it does changes, the four are looked at again.

## What changes with what

| You changed | Change in the same commit |
| --- | --- |
| a test (added, renamed, removed) | `audit/TESTS-LIST.md`: run `tests_list.py`. It is generated, never edited |
| what an entry point promises or refuses | its `@notice`, the guarantee in `audit/SECURITY.md`, the tests that hold it |
| a contract, a stored variable, a call between contracts, the steps of an entry point | `audit/ARCHITECTURE.md` |
| a comment that says never, always, only, exactly, cannot, at most, at least or every | its entry in `audit/claims.json`, when the project has a claims map: run `claims_map.py` |
| a design choice a careful reader could take for a mistake | an entry of `audit/WHY.md`: what the code does, what goes wrong without it, what it leaves open |
| a new external call, role, signature, feed or step somebody must press | `audit/DEPENDENCIES.md`, with the name of the project behind a new external contract; and `.forkproof/dependencies.json` for what no contract shows |
| a call the compiler cannot see (a callback, a self-call, a fallback route) | a line of `.forkproof/runtime-edges.json` |
| gas on a path users run, or a contract's size | `audit/GAS-COSTS.md`: run `gas_table.py`. Every figure is measured under Glamsterdam's rules |
| anything a coming fork of Ethereum touches (gas, calls that fail, storage, time, the caller, signatures) | `audit/FORK-EXPOSURE.md`, and `.forkproof/ties.json` |
| an attack that was tried, also one that failed | a row of `audit/ATTACK-MAP.md` with its tests and its outcome |
| a finding opened or closed | `audit/FINDINGS.md`, with its two tests |
| a use of a function, an error, an event or a constant removed | the declaration too, when nothing else uses it: `check_dead_code.py` names it |
| a function or a test that a document names | every document that names it (`check_docs.py` lists them) |

## The rules of the documents

- **Each fact has one home.** Another file that needs the fact points to it.
- **Current state only.** A document says what the code does now. How it came to be is in the commit history.
- **A count is never typed.** A number of tests, of findings or of bytes is generated or left out.
- **An id is never used twice** (`F-n`, `WHY-n`, `G-n`, a test id), also after the thing it named is gone.
- **Search before you write.** Look for the test id family in `audit/TESTS-LIST.md` and the subject in
  `audit/WHY.md` before adding a test or an entry: the thing may exist.
- **A generated file is regenerated.** Never correct `TESTS-LIST.md` or the gas table by hand.

## Every test

- Name: `test_<ID>_<whatItPromises>()`; `testFuzz_<ID>_…`, `invariant_<ID>_…`, `test_coverage_<ID>_…`. When
  `.forkproof/config.json` says `"ids": { "test": "own" }`, the tests keep this project's own names: name a new one as its
  neighbours are named, and rename none.
- Notice: `/// @notice <ID>: <the promise, in one sentence>.` The whole promise stands on the first line.
- Assert a typed error with its selector, never a bare `vm.expectRevert()`.
- A fuzz test and an invariant each have a control that shows the test can fail.

The full procedure is `references/working/docs-in-step.md` and `references/testing/rules.md` of the skill.
