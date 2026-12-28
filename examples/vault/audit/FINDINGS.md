# Findings

**What this file is for:** the ledger of every finding, whoever reported it: what happens, the two tests that carry
it, its fix options and its state.
**Open next:** [`SECURITY.md`](SECURITY.md) section 4 for the promise a finding breaks, and [`WHY.md`](WHY.md) for the
behaviours that are the design and not findings.

## How an entry is written

- **The id** is `F-n`: the highest number of this file plus one, never reused.
- **Two tests.** The guarantee test sits in the suite that owns the behaviour and asserts the safe outcome: it is red
  while the finding is open and turns green with the fix, its body unchanged. The bug proof sits in `audit-poc/`,
  which git ignores, and asserts the harm: it is green while the finding is open and turns red with the fix.
- **The state** is one of these four:

| State | Meaning |
| --- | --- |
| `OPEN` | the bug is in the code today; the entry says what it waits for |
| `FIXED` | the proof is red, the guarantee is green, the whole suite has no other red, the documents are in step |
| `ACCEPTED` | it is still in the code, and the builder decided to keep it: `WHY.md` or section 7 of `SECURITY.md` says so, and a green test states what the code does |
| `NOT REPRODUCIBLE` | the proof cannot pass on this code, for a reason that is written |

- An open finding has a full entry under "Open", and a row in section 6 of `SECURITY.md`. When it is closed, the entry
  becomes one line under "Closed", which says what holds today.
- **Nobody edits a contract to turn a test green while testing.** The builder chooses the option, and the fix starts
  then.

## Open

No finding is open.

## Closed

One line per closed finding: the state, and what holds today.

| Id | State | What holds today |
| --- | --- | --- |
| F-1 | FIXED | G-4, held by VH13; the reason is WHY-7 |
