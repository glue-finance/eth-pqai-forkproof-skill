# 16. Locks, vesting and escrows

**What this file is for:** the design lessons to apply when you lock, vest or escrow somebody's value. Each one says
what goes wrong without it and how to check it in your own code. **Open next:** [../principles.md](../principles.md)
for the other groups, and [../../audit/bug-classes.md](../../audit/bug-classes.md) for the same ground seen from the
attacker's side.

5 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- The list of beneficiaries is complete, checked and fixed at creation
- Refuse a lock too small for its schedule to mean anything
- A position cannot be sold right after it was emptied or changed
- An early way out of a lock is chosen at creation and shown to everyone who relies on the lock
- Decide when reinvested income unlocks, and let no manager move it behind a date

## The list of beneficiaries is complete, checked and fixed at creation

**Without it.** An empty line that is read as "the caller", or shares that do not add up, locks part of a team's
tokens for nobody. A list that can change later is not a vesting.

**How to check.** Send an empty owner, shares that add up to one unit less and one unit more than 100%, the contract
itself as a member, and one member above the maximum. Each is refused whole. No function changes a member's share or
date.

## Refuse a lock too small for its schedule to mean anything

**Without it.** A lock of a few raw units has steps that all round to zero. It shows a schedule and releases nothing
until the end.

**How to check.** Compute the smallest amount for which every step releases at least one unit. The creation function
refuses less.

## A position cannot be sold right after it was emptied or changed

**Without it.** A seller withdraws, or rewrites the fee settings, in the same block as the sale. The buyer pays for a
full lock and receives an empty one.

**How to check.** Withdraw or change a setting, then transfer the token in the same transaction and one minute later:
both are refused until the waiting time ends. The documents say what a seller can still take just before a sale, such
as uncollected fees.

## An early way out of a lock is chosen at creation and shown to everyone who relies on the lock

**Without it.** Somebody trusts that a team's tokens are locked for a year, and the owner redeems them on the first
day through another entry point.

**How to check.** List every function that can lower the locked amount. Each respects the schedule, or a flag that is
fixed at creation allows it. A view shows the flag, and what was taken early counts against later releases.

## Decide when reinvested income unlocks, and let no manager move it behind a date

**Without it.** The manager of a shared lock raises the reinvested share, and the members' fee income disappears
behind their unlock dates.

**How to check.** As the manager, set the reinvested share to its maximum. Each member can still take its income when
the documents say it can. For a lock with one owner, reinvested income may follow the schedule, because the owner sets
the share.
