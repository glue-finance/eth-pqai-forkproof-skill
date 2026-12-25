# Centralisation, roles and settings

**What this file is for:** the bug classes of privileged roles, of setters, and of configuration that later calls
execute.

**Open next:** [02-semantic-guard-asymmetry.md](02-semantic-guard-asymmetry.md) for a check that one of two sibling
entry points forgets, part 3 of [09-plugins-and-posted-price-markets.md](09-plugins-and-posted-price-markets.md) for
limits and modes, [the index](../bug-classes.md).

**Applies when:** any address can do something that others cannot, or any stored value that somebody writes changes
how a later call behaves: almost always. A contract with no role and no setting writes N/A for the roles and still
reads the last three classes when it has batch calls or copies settings.

**The section's lists.** Cyfrin `SOL-CR-1` to `SOL-CR-7`, `SOL-AM-RP-1`, `SOL-Timelock-1`; Trail of Bits
`plugins/insecure-defaults`, `plugins/sharp-edges`, `plugins/building-secure-contracts/skills/guidelines-advisor`;
QuillShield `plugins/defender` (operational readiness). They raise the first five classes below together. Repositories
and licences are in [ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "This skill": the class was added here, and no
firm's checklist is cited for it. "No single firm cited": the class sits in the area of the lists above, and no firm
is named for this exact shape.

## Contents

- [The classes](#the-classes)
  - [No role can move the users' funds](#no-role-can-move-the-users-funds)
  - [A fee or a rate changes within bounds and with notice](#a-fee-or-a-rate-changes-within-bounds-and-with-notice)
  - [Nobody can pause an exit](#nobody-can-pause-an-exit)
  - [A role changes hands in two steps, and giving it up is final](#a-role-changes-hands-in-two-steps-and-giving-it-up-is-final)
  - [Every setter checks its value and announces it](#every-setter-checks-its-value-and-announces-it)
  - [Every power a role has is written next to the list of what it cannot do](#every-power-a-role-has-is-written-next-to-the-list-of-what-it-cannot-do)
  - [A role cannot be handed to a contract that will never use it](#a-role-cannot-be-handed-to-a-contract-that-will-never-use-it)
  - [An owner's write does not check unchanged records against outside state](#an-owners-write-does-not-check-unchanged-records-against-outside-state)
  - [A switch stops exactly what its name says](#a-switch-stops-exactly-what-its-name-says)
  - [The owner of a destination cannot hold up somebody else's automatic payment](#the-owner-of-a-destination-cannot-hold-up-somebody-elses-automatic-payment)
  - ["The one created in this call" never falls back to a default id](#the-one-created-in-this-call-never-falls-back-to-a-default-id)
  - [A copy of settings is exact, or it is refused](#a-copy-of-settings-is-exact-or-it-is-refused)

## The classes

### No role can move the users' funds

**The property.** For every role, the list of what it can do with the users' value is written down, and it is empty or
bounded.

**How it breaks.** A rescue function sweeps "stuck tokens" and accepts the token the users deposited. A migration
function moves all positions to an address the owner chooses. A setter changes the token, the oracle or the strategy
to one the owner controls, which has the same effect by a longer way.

**How to test it.** As each role, call every entry point that the role can reach, with hostile arguments, on a pool
with users in it. Assert that every user's exit pays the same as the control in which the role did nothing. Invariant,
with its coverage walk: with the role as one of the actors, the users' total claim stays covered.

**Raised by.** The section's lists.

### A fee or a rate changes within bounds and with notice

**The property.** Every economic setting has a hard bound in the code, and users can leave before a change reaches
them.

**How it breaks.** `setFee(100%)` is accepted, or it takes effect in the same block in front of a user's transaction.

**How to test it.** Write the bound, one unit above it and one below: the one above is refused. Announce a change and
assert that it does not apply before the delay, that the users' exits land at the old terms during the delay, and that
it applies after it. If there is no delay, the immediate change is a trust assumption, and it stands in
`audit/SECURITY.md`.

**Raised by.** The section's lists.

### Nobody can pause an exit

**The property.** Users can take out what is theirs in every state that a role can create.

**How it breaks.** One `whenNotPaused` covers deposits and withdrawals. Or no pause exists, but a setting has the same
effect: a fee recipient that refuses, a limit of zero, a list of assets without the user's asset.

**How to test it.** Let the role set every switch and every setting to its most hostile legal value, one at a time and
all together. Run every exit. Each one lands with the control's payout, or the case stands in the trust assumptions.

**Raised by.** The section's lists.

### A role changes hands in two steps, and giving it up is final

**The property.** A role never lands on an address that cannot act by one wrong paste, and a role that was given up
refuses everybody.

**How it breaks.** `transferOwnership(wrong)` takes effect at once. After a renounce, a setter compares the caller
with the zero address through a path that lets it pass, or a second role (an operator, a pending owner) survives the
renounce and can still write.

**How to test it.** Propose a new holder: the old one still acts and the new one cannot, until it accepts. After the
acceptance the old holder is refused everywhere. After a renounce, call every setter as the old holder, as the pending
holder, as each secondary role and as a stranger: all refused, and every setting reads as before. An object that was
created without an owner refuses everybody, the owner of the protocol included.

**Raised by.** The section's lists.

### Every setter checks its value and announces it

**The property.** No setter stores a value that the code cannot honour, and every change can be seen from the logs.

**How it breaks.** A zero address is accepted where it disables a payment. A share above 100% is accepted. A value
outside the range is silently replaced by another one, so the owner reads back something it did not write. A setter
emits no event, so nobody notices a change.

**How to test it.** For each setter write the smallest and the largest legal value, one past each end, and zero.
Assert the typed refusal or the stored value read back exactly. Assert the event with its values.

**Raised by.** The section's lists.

### Every power a role has is written next to the list of what it cannot do

**The property.** If a role can make the users' calls fail, even without touching funds, the documents say so where
they list the limits of the role.

**How it breaks.** The documents say "the owner cannot touch deposits". The owner can set a fee recipient that refuses
transfers, or a metadata renderer that reverts, and the users' calls fail. An undeclared power is a finding against
the "cannot" list.

**How to test it.** For each role, use every setting to try to make every user entry point fail. Either remove the
power, or declare it and pin the behaviour with a test, so that a later change of it is noticed.

**Raised by.** No single firm cited.

### A role cannot be handed to a contract that will never use it

**The property.** Every entry point that hands over a role treats the app's own addresses in the same way, and the app
states which way that is.

**How it breaks.** The hand-over accepts the address of the contract that keeps the role, or of a sibling contract
that never calls the entry point. One wrong paste gives the role up for ever, without the function made for giving it
up. In a system of several contracts one of them refuses the address and another accepts it.

**How to test it.** List every hand-over entry point. For each one name the contract's own address and each sibling's
address as the next holder, and pin the outcome. The control hands the role to an ordinary account and uses it.

**Raised by.** No single firm cited.

### An owner's write does not check unchanged records against outside state

**The property.** One record gone bad cannot stop the owner from removing it or from editing the others.

**How it breaks.** A setter rewrites a list (markets, reward tokens, routes) and validates EVERY record of it against
something a third party controls: a token's `decimals()`, its code, an oracle's answer. One token starts to revert,
and every write fails, the one that would remove that token included.
**A design that removes it.** Check a record's fixed facts once, when it is created. Let the path that moves value
refuse what is bad at the moment of use.

**How to test it.** Create the list, make one record's outside state invalid, then remove that record and edit another
one. Both writes land, and any use of the bad record is still refused.

**Raised by.** No single firm cited.

### A switch stops exactly what its name says

**The property.** A switch is read in the flows its name covers, in all of them, and in no other.

**How it breaks.** A switch named "no new stakes" is checked in a shared internal function, so it also stops locks, or
the exits. Or it is checked in one entry point, and another entry point reaches the same state without it.

**How to test it.** For each switch, turn it on and call every entry point of the contract. Assert the refusals that
the name promises, and for all the others the control's payouts, to the unit.

**Raised by.** This skill.

### The owner of a destination cannot hold up somebody else's automatic payment

**The property.** A payment that runs by itself into a place another party controls either cannot be refused by that
party's settings, or leaves the money where it was, and the sender can point it elsewhere.

**How it breaks.** A keeper-run payment delivers into a pool that somebody else owns. That owner removes the asset,
closes the pool or changes its split. Every delivery fails, or lands divided in another way than the sender expected.
A sender whose configuration was frozen cannot point it anywhere else.

**How to test it.** Let the owner of the destination change every setting it has, then run the payment. It lands with
the split in force at that moment, or it is refused with the money still at its source. Point the payment elsewhere
and run it again: it lands. For a frozen configuration, state in the documents that the sender chose to trust the
destination's owner. A chain of several automatic payments lands as a whole or not at all.

**Raised by.** This skill.

### "The one created in this call" never falls back to a default id

**The property.** In a batch call, a reference to an object that the batch creates is refused when the batch creates
none.

**How it breaks.** The batch creates a pool and then stakes in "the created pool", held in a variable that starts at
zero. When the batch creates no pool, the variable names pool number 0, which exists and belongs to somebody else.

**How to test it.** For each section of the batch that can refer to a created object, build a plan that refers to it
and does not create it: refused with the typed error before any token is pulled, balances unchanged. A plan that names
both "the created one" and an explicit id is refused. A stranger who creates the default object ahead of a pending
batch receives nothing. A well-formed plan lands as the control. A section that the plan does not contain is not
judged.

**Raised by.** This skill.

### A copy of settings is exact, or it is refused

**The property.** A helper that copies one object's settings into another stores what the source had.

**How it breaks.** The destination's own write rule changes some inputs: zero means "use the default", a value out of
range is trimmed, a combination is replaced by a canonical one. A source that was legal where it came from arrives as
something else, and the interface says "same as the source".

**How to test it.** For every input that the destination changes (zero, a combination that triggers a default, a value
out of range), copy a source that holds it, and read the destination back against the source. The safe outcomes are a
refusal, word-for-word equality, or a documented change that a test pins. The control copies ordinary values exactly.

**Raised by.** This skill.
