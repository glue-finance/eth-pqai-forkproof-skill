# Attack map

**What this file is for:** the attacks that were tried on the contracts: what the attacker does, the tests that do it, and
what the attacker meets. Whoever wants to break the contracts starts here: pick a row, run its tests, then try the variant
that no row names.
**Open next:** [`TESTS-LIST.md`](TESTS-LIST.md) for every test by id, [`SECURITY.md`](SECURITY.md) for the promises an
attack aims at, [`FINDINGS.md`](FINDINGS.md) for the attacks that worked.

## How to read a row

An attack is what somebody does and what they want from it. "Tests" names the tests that do it, by id, each between backticks
(`` `VW7` ``). The outcome is one of five:

| Outcome | What it means |
| --- | --- |
| `holds` | the attack gains nothing and stops nobody, and the tests assert it |
| `by design` | the effect is real, bounded and chosen: the row names the entry of [`WHY.md`](WHY.md) or the point of section 7 of [`SECURITY.md`](SECURITY.md) that says so |
| `out of scope` | the effect needs somebody the contracts trust to act against them: the row names who |
| `not testable` | no test on a local chain can make the attack: the row says what was read instead |
| `open` | the attack works today: the row names the finding (`F-n`) |

A row is written when the attack was tried, whatever came out. `check_docs.py` looks up every test and every id a row names.

## Attacks

| Attack | Tests | Outcome | What the attacker meets |
| --- | --- | --- | --- |

*not answered yet: the first attack. The bug classes of the forkproof skill (`references/audit/bug-classes/`) and the lines
of `test_plan.py` say which to try first.*

## Where to push next

What nobody has tried yet, or has tried in one shape only. The next reviewer begins here.

*not answered yet: one bullet for each attack you thought of and did not run, and why it could matter.*
