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
- **A filled entry** is in `references/working/filled-documents.md` of the forkproof skill.
- **Nobody edits a contract to turn a test green while testing.** The builder chooses the option, and the fix starts
  then.
- **Nobody hides an entry.** No finding is removed, softened or closed because somebody wishes it. An entry changes with
  the code, or with a fact that was checked in the code.

## Open

*not answered yet: nobody has audited this code. Replace this line with the first entry, or, after an audit that found
nothing, with the sentence that says who read which commit.*

## Closed

One line per closed finding: the state, and what holds today. The story is in the git history. The shape of a line is
`| F-n | FIXED | G-n, held by (test id); the reason is WHY-n |`. An accepted one says how bad it is, who loses what, and
the builder's reason in the builder's words:
`| F-n | ACCEPTED (medium) | who can lose what. The builder's reason: "…". WHY-n |`.

| Id | State | What holds today |
| --- | --- | --- |
