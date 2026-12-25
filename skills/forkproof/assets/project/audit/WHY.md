# Why the contracts work this way

**What this file is for:** the reason for every choice of the design. Each entry says what the contracts do, what goes
wrong without it, and what the choice leaves open on purpose. Read it before you look for bugs: a behaviour written
here under "What it leaves, by design" is not a finding.
**Open next:** [`SECURITY.md`](SECURITY.md) section 4 for the promises the contracts keep, and
[`FINDINGS.md`](FINDINGS.md) for the promises that are broken today.

## How to use it

- **You think you found something.** Search this file for the function, the role or the behaviour. If "Without it"
  names your attack, the choice exists to stop it, and the tests listed there are the ones to beat. If "What it
  leaves" names it, the behaviour is known and accepted.
- **You disagree with a reason.** Show a sequence of calls, on the code as it is, in which the error that the choice
  is meant to prevent happens anyway. That is a finding.
- **You want to change something.** Read what goes wrong without it first.

## How to write an entry

Write one when the contract does something that a careful reader could take for a mistake, or that a later change
could undo without noticing. The shape is fixed, because the review app reads it:

- the heading: `###`, then `WHY-n.`, then the choice in one sentence;
- the text: what the code does today, in the present tense, with no history;
- `**Without it.**`: what goes wrong, concretely;
- `**What it leaves, by design.**`: what the choice does not cover, and who bears it. Leave the paragraph out only
  when the choice leaves nothing;
- `**In the code:**` the functions, then `**Tests:**` the ids of the tests that hold it, on one line.

A number is never reused, and a new entry is appended after the last one, whatever its subject: other documents and
tests cite an entry by its number.

## The entries

A filled entry is in `references/working/filled-documents.md` of the forkproof skill.

*not answered yet: the first entry, WHY-1. Replace this line with it.*
