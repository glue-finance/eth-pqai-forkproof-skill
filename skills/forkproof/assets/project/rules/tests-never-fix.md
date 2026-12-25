# Testing never fixes

When the task is to test, audit, sweep or analyse a report:

- A red result is triaged and recorded. Nothing else happens to it in the same task.
- Do NOT edit the contracts to make a test green, even when the fix looks obvious and even when a plan lists a fix
  step. The owner of the code researches and decides fixes. A fix starts only when the owner asks for that fix.
- Report the open findings at the end of the task, and stop there.

Why: a fix made inside a test task hides the finding, is reviewed by nobody, and is chosen by the person who had the
least context on what the code promises. The two activities need different attention, and mixing them loses both.

## What "recorded" means

Every finding gets an entry `F-n` in `audit/FINDINGS.md` (severity, the shape of the bug, the witness, the options
for a fix) and two tests with opposite lives:

- **The bug proof**, in `audit-poc/` (not committed). It proves the bug exists. It is GREEN while the bug is open and
  must turn RED when the fix lands.
- **The guarantee test**, in the suite that owns the behaviour. It proves the bug does not exist. It is RED while the
  bug is open and turns GREEN when the fix lands, with its body unchanged. Its notice carries the finding:
  `/// @notice VW7 (F-3, guarantee): a withdrawal never pays more than the shares are worth.`

## When a fix is done

The proof is red, the guarantee is green, the whole suite has no other red, and the documents are in step
(`check_docs.py` exits 0: it prints no `OUT OF DATE` line).

- **Fixed:** the reason for the fix becomes an entry of `audit/WHY.md` (what the code does, what goes wrong without
  it). The ledger line closes as FIXED.
- **Accepted by design:** the guarantee test is removed, the proof stays as the witness, and `audit/WHY.md` says what
  the design leaves open. The ledger line closes as ACCEPTED.

## Before calling something a finding

- Is the cause in this code, or in a token or a wallet built to misbehave that harms only whoever chose it?
- Does the witness use a state a real user can reach, through the real entry points?
- Is the test itself wrong (a bad bound, a missing `vm.assume`, a setup no user could produce)? A red test that is
  wrong is corrected as a test, and that correction is not a fix of the contract.

The full procedure is `references/audit/findings.md` of the forkproof skill.
