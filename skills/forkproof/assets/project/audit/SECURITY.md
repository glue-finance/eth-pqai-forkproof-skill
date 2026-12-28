# Security model

**What this file is for:** what the contracts promise, to whom, and under which assumptions: the scope, the actors,
the entry points, the guarantees with the tests that hold them, the open findings and the trust assumptions.
**Open next:** [`WHY.md`](WHY.md) for the reason behind each choice, [`FINDINGS.md`](FINDINGS.md) for the full
entry of each finding, `TESTS-LIST.md` for every test by id.

`init.py` filled sections 1 to 3 from the code, on the day it made this file. A scan sees shapes and not intentions:
read each row against the code and correct it. `not answered yet` marks what the scan could not read: answer it from the
code, the tests and the git history, and ask the person in the chat for what no file says. A filled example of every
part is in `references/working/filled-documents.md` of the forkproof skill. This file states what is true of the commit
in section 1, with no history.

## 1. Scope

A result of an audit or a test holds for one commit, built with one compiler profile. Write both, exactly.

{{scope}}

## 2. Actors

One row for each kind of caller the entry points of section 3 can meet, the stranger included. "Cannot" holds only
what a test shows.

{{actors}}

## 3. Entry points

Every external or public function that changes state, `receive`, `fallback` and every callback included. "Guard" says
who and what is refused. "Value moved" is what enters or leaves the contract. "Siblings" are the functions that write the
same state: compare their guards. `check_docs.py` names an entry point that has no row here, and a row whose function is
gone.

{{entries}}

## 4. Guarantees

A guarantee is a promise in one sentence that a test can prove false. "Held by" names the tests, by id. A guarantee
whose test is red names the open finding. A number is never reused.

| Id | The promise | Held by |
| --- | --- | --- |

*not answered yet: the first guarantee, G-1. Take it from what a user of these contracts must be able to rely on.*

## 5. Invariants

What must be true after every call, whoever made it. The coverage walk is the test that shows the campaign reaches the
states the invariant is about; without it, an invariant can be true only because nothing happened.

| Id | The invariant | Campaign | Coverage walk |
| --- | --- | --- | --- |

*not answered yet: the first invariant. The page "Tests" of the review app suggests some from the state it found.*

## 6. Open findings

One row for each finding of [`FINDINGS.md`](FINDINGS.md) that is open. Its guarantee test is red, and no other test is.
"State" is `OPEN` and what the finding waits for. The row is removed when the finding is fixed. When the builder accepts
one, it moves to section 7 under its id, with who can lose what: it is still in the code.

| Id | Severity | State | What happens |
| --- | --- | --- | --- |

## 7. Known limitations and trust assumptions

What the design accepts, and who is trusted with what. Say the worst that the trusted party can do. A behaviour stated
here, or in `WHY.md` under "What it leaves, by design", is not a finding.

*not answered yet: one bullet for each contract, person and behaviour the design accepts, its name in bold first.*
