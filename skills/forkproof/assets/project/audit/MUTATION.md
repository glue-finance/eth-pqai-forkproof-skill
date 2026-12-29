# Mutation record

**What this file is for:** showing that the tests can fail. A bug is planted in a private copy of the project, alone, and
this file says which test turned red. A bug that no test notices names a promise that nothing checks.
**Open next:** `TESTS-LIST.md` for every test by id, and `SECURITY.md`, section 4, for the promises those tests hold.

The bugs are listed in `audit/mutants.json`. `scripts/mutate.py` of the `forkproof` skill runs them and writes what
stands between the two markers below. Write around the markers, never between them.

## The bugs, and what noticed each one

<!-- mutate.py:start -->
No bug has run yet.
<!-- mutate.py:end -->

## How to read it

- **Killed:** the test named beside the bug is green on the contracts and red on the bug.
- **Survived:** every test stayed green. A test is missing, or the change can be observed by nobody: then its reason is
  written in `audit/mutants.json`, and it is listed as equivalent.
- **Line gone:** the function is still there and the line the bug was planted in is not. It counts as no result until
  somebody writes the bug on the line of today.
- **Where no bug is planted** is the best place for a reviewer to begin.
