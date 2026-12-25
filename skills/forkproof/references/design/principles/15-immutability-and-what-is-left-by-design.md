# 15. Immutability and what is left by design

**What this file is for:** the design lessons to apply when the contract cannot be changed after release. Each one
says what goes wrong without it and how to check it in your own code. **Open next:**
[../principles.md](../principles.md) for the other groups, and [../../audit/bug-classes.md](../../audit/bug-
classes.md) for the same ground seen from the attacker's side.

8 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- Without an upgrade and without a pause, everything has to be right before the release
- Write what each choice leaves open next to the reason for the choice
- Say which outside contracts and which people you trust, and for what
- Trust an owner or an issuer only for the people who chose them
- Whoever wants fixed rules can choose a version that nobody can change
- A new version stands beside the old one and uses only its public entry points
- Check a constant that comes from a draft standard against the final text before you deploy
- Your own tests do not replace an outside review

## Without an upgrade and without a pause, everything has to be right before the release

**Without it.** An owner who can replace the code can take everyone's money, and "locked for ever" means "locked until
the owner decides". Without that power, a defect found after the release cannot be repaired in place.

**How to check.** Grep for proxies, `delegatecall` to a settable address, pause switches and `selfdestruct`. If there
are none, the audit, the campaigns and the documented limits are finished before the deployment. If there is one, the
documents say who holds it.

## Write what each choice leaves open next to the reason for the choice

**Without it.** Every reviewer finds the same known limits again, and nobody can tell a decision from an oversight.

**How to check.** Each entry of `audit/WHY.md` says what the code does, what goes wrong without it, what it leaves on
purpose, and which tests hold it. A behaviour that surprises a reader and is in no entry is a finding.

## Say which outside contracts and which people you trust, and for what

**Without it.** An assumption that nobody wrote down is one that nobody checked: that a token answers, that a
settlement layer keeps its promise, that a role holder is honest.

**How to check.** `audit/SECURITY.md` has one line for each outside contract, each token type and each role: what it
can do at its worst, and to whom.

## Trust an owner or an issuer only for the people who chose them

**Without it.** One project's bad router, plug-in, recipient or token becomes everybody's problem.

**How to check.** For each address that an owner may set, make it hostile and run two projects side by side. The
second project's results are the same as without the first.

## Whoever wants fixed rules can choose a version that nobody can change

**Without it.** Users have to trust that an owner will not use a power, and an honest owner has no way to prove it.

**How to check.** The owner's role can be given up, also at creation. After that every setter is refused, and a view
shows it. The documents say that before that moment the owner's latest settings apply.

## A new version stands beside the old one and uses only its public entry points

**Without it.** A module with special rights in the core cannot be replaced without changing the core, and an old
module that is switched off strands its users.

**How to check.** Deploy a second version of the module in a test. What was created in the first keeps working, and
the core needed no change and gave neither of them a right.

## Check a constant that comes from a draft standard against the final text before you deploy

**Without it.** The number in the bytecode is the draft's. The standard changes it, and the contract protects the
wrong address for ever.

**How to check.** List each constant that was copied from a proposal, with its status and the date it was read. The
deployment checklist reads each one again.

## Your own tests do not replace an outside review

**Without it.** The people who wrote the code also chose what to test, and the case they did not think of is in
neither.

**How to check.** The security document says who else has read the code, and gives an outside reader the guarantees,
the known limits and the commands to run the suites.
