# 6. Roles, identity and refusals

**What this file is for:** the design lessons to apply when a function has an owner, a role, a payee or an argument it
can refuse. Each one says what goes wrong without it and how to check it in your own code. **Open next:**
[../principles.md](../principles.md) for the other groups, and [../../audit/bug-classes.md](../../audit/bug-
classes.md) for the same ground seen from the attacker's side.

27 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- Every entry point refuses in the same order: the thing, its state, the caller, the arguments
- Name an error after what went wrong, from one short shared list
- Refuse a value that is out of range: never replace it or trim it
- Never give a position, a payment or a role to an address that cannot act
- Never give anything to an address that everybody can act as
- One function decides which addresses can own something, and every contract calls it
- Refuse a bad payee where it is named, not where it is paid
- An empty owner or payee means the caller, on every entry point
- Giving a role up is not the same as freezing the thing it controls
- Give each thing one boss
- Write down the most each role can take, and keep it away from principal and from what is already earned
- The protocol's own fee is fixed in code, and its owner chooses only who receives it
- A change of a setting is a plain write that applies from the next use
- An approval is spent only in a call that its giver makes
- A permission to act for somebody starts switched off
- A third party's fee is the number the owner wrote, with no hidden default and with stated limits
- A permission belongs to the person who gave it, and is cleared when the position is sold
- An owner can take a third party's permission back at any moment, with no wait
- One rule of a person can stand above the rule of each of its positions
- Whoever holds the position's token is the owner, and an approval on the token gives no right over the position
- Adding to a position never changes its owner, and paying for somebody gives no right over the position
- Resolve what kind of thing an id names before anything else, and never use an id twice
- Check a setting when it is written with the full rule that its use will apply
- Fix a mode at creation when switching it would strand money
- Check paired limits together at every write
- A second authority in a contract cannot touch the first one's state
- The pool that everybody depends on has no owner

## Every entry point refuses in the same order: the thing, its state, the caller, the arguments

**Without it.** Different orders give one mistake two names, so interfaces and other contracts cannot tell what went
wrong. They also tell a stranger something about a position's owner.

**How to check.** Call each entry point with an unknown id, a target in the wrong state, a stranger and a bad
argument, one at a time and in pairs. The first cause in the order names the error, on every entry point.

## Name an error after what went wrong, from one short shared list

**Without it.** An error named after each function makes a caller learn a hundred names for five situations, and the
same failure is reported differently in two places.

**How to check.** Errors are declared once and shared. A new error is added only when a caller would take a different
action on seeing it. Grep for `require(` with a string and for errors declared beside one function.

## Refuse a value that is out of range: never replace it or trim it

**Without it.** The contract stores a number that nobody wrote. The owner believes the fee is 120%, users are charged
100%, and neither can see why.

**How to check.** Write each setting at its limit and one step past it. The first is stored exactly as written, zero
included, and the second reverts with nothing changed.

## Never give a position, a payment or a role to an address that cannot act

**Without it.** A position whose owner is the vault itself, or the vault's own position collection, can never be moved
again. It is lost for ever.

**How to check.** Name each of your own contracts as the owner, the recipient and the next holder of each role. Every
such call is refused.

## Never give anything to an address that everybody can act as

**Without it.** Frame transactions (EIP-8141, a Draft, scheduled for Hegotá) run some steps with one shared address,
`0xaa`, as the caller. If that address owns a position, holds a role or is approved, the first person who acts as it
takes the position.

**How to check.** Name `0xaa` as owner, recipient, role holder and approved address: each is refused. A call made as
that address must name an owner or a payee, because "the caller" would be everybody. Read the address again in the
EIP's final text before a deployment.

**The other option.** The EIP is a Draft, and a refusal writes its address into bytecode that cannot change. A project
may leave `0xaa` alone, as every ERC-20 does: the contract stays neutral, and a user whose wallet routes a call
through the shared address loses what that call creates. Either choice is written down with its reason, and tested
as written ([forkproof-rules.md](../../forks/forkproof-rules.md), rule 8).

## One function decides which addresses can own something, and every contract calls it

**Without it.** A sibling contract with its own copy of the check misses one address, and a role or a position that
lands there is gone.

**How to check.** Grep for the comparison with `address(this)` and with `address(0)`. Each place that accepts an
owner, a payee or a role calls the shared function. Run one table of forbidden addresses against every contract of the
app.

## Refuse a bad payee where it is named, not where it is paid

**Without it.** A refusal at payment time lets the holder of a position make every public harvest of it revert, by
moving the position to an address that the check refuses.

**How to check.** Find where the check on addresses runs: in the call that names the address. A payment to an address
that no caller named accepts any address and credits it.

## An empty owner or payee means the caller, on every entry point

**Without it.** Read as "nobody", an empty field sends a position or a payment to the zero address.

**How to check.** Send the zero address as owner and as recipient on every entry point that takes one. The caller is
used. Where empty has to mean something else (a role that nobody will hold), the documentation of that argument says
so.

## Giving a role up is not the same as freezing the thing it controls

**Without it.** An interface cannot tell a vault whose rules are fixed for ever from one whose manager has left.

**How to check.** After a renounce, every caller is refused as an unauthorised caller. After a freeze, every caller is
refused because of the target's state. The renounce has an entry point of its own, and is never done by handing the
role to an address that cannot act.

## Give each thing one boss

**Without it.** A second key on somebody's escrow can redirect its fees or block its sale. A second manager can undo
what the owner set.

**How to check.** For each record, list every address that can change it. More than one needs a written reason.

## Write down the most each role can take, and keep it away from principal and from what is already earned

**Without it.** Users learn what "owner" means on the day the key is stolen.

**How to check.** As a hostile holder of each role, set every setting to its extreme. Then let every user leave:
principal and rewards already released are paid to the unit. What the role could take is stated in the security
document.

## The protocol's own fee is fixed in code, and its owner chooses only who receives it

**Without it.** An owner who can raise the fee, or point it at people's money, can take everything through it.

**How to check.** List the functions of the protocol's owner. None changes a rate that users pay, unless the largest
value is a constant that users can read.

## A change of a setting is a plain write that applies from the next use

**Without it.** Settling everybody before each change means walking a list that others can lengthen, and one day the
owner can no longer change anything.

**How to check.** The setter writes the new values and touches no user's record. The documents say that income not yet
collected is shared by the rules in force when it is collected.

## An approval is spent only in a call that its giver makes

**Without it.** An entry point that lets the caller name whose balance pays lets anyone spend everyone's approvals.

**How to check.** Grep for `transferFrom`: the address that pays is always the caller of the entry point, never an
argument. In a test, a stranger names an approved user as the payer and is refused.

## A permission to act for somebody starts switched off

**Without it.** Bots claim every position every day and keep a cut, from people who never agreed to it.

**How to check.** Open a position and set nothing. Every action by a third party on it is refused. The stored value
zero means "never".

## A third party's fee is the number the owner wrote, with no hidden default and with stated limits

**Without it.** A hidden default charges people who never agreed to it. Without an upper limit, one wrong digit gives
everything away.

**How to check.** Write a fee of zero: the third party is paid zero. Write a value above the limit: it is refused.

## A permission belongs to the person who gave it, and is cleared when the position is sold

**Without it.** A buyer inherits terms that the seller wrote for itself, and a bot takes a cut of the buyer's first
claim.

**How to check.** Set the permission, transfer the position, then act as the third party: refused. Settings that are
part of the position itself (its fee rules, its schedule) stay, and a buyer can read them in the transaction of the
sale.

## An owner can take a third party's permission back at any moment, with no wait

**Without it.** A keeper whose own claims restart a waiting period can keep the owner waiting for as long as it likes.

**How to check.** Let the third party act in every block. The owner's call that removes the permission lands at once,
and so does a full exit.

## One rule of a person can stand above the rule of each of its positions

**Without it.** Somebody with twenty positions sends twenty transactions to change one number, and forgets the
position opened next month.

**How to check.** Set a rule for the person: it applies to every position that person owns now and later. Remove it:
each position has its own rule back as it was written. The rule that is read is the one of the position's owner at
that moment.

## Whoever holds the position's token is the owner, and an approval on the token gives no right over the position

**Without it.** A marketplace that was approved to transfer a token can also withdraw what is inside it.

**How to check.** Approve a stranger for the token, then try every entry point of the position as the stranger.
Transfer the token, then try as the old holder. Both are refused.

## Adding to a position never changes its owner, and paying for somebody gives no right over the position

**Without it.** A stranger adds one unit to somebody's stake with another owner in the argument, and takes the stake.

**How to check.** Open a position for another person, then act as the payer: refused. Add to a position while naming
an owner: refused, or the argument does not exist.

## Resolve what kind of thing an id names before anything else, and never use an id twice

**Without it.** The id of a lock passed to a staking entry point reads another record's fields, and an old id points
at a new person's position.

**How to check.** Call every entry point with an id of every other kind, an unknown id and a closed id, as the owner
and as a stranger. Each gives the same refusal before anything is read or moved.

## Check a setting when it is written with the full rule that its use will apply

**Without it.** A payout route is stored that no later call can execute. The mistake shows when money is already
inside, and perhaps after the owner has given the role up.

**How to check.** Fuzz the settings: each one that the write accepts also executes in the next call, and each value of
its range works, the smallest and the largest included. The same check runs again at the use, because the target can
change.

## Fix a mode at creation when switching it would strand money

**Without it.** A route that is switched from this chain to another while money waits inside holds amounts whose
destination no longer exists, and settings written for the old mode are read under the new one.

**How to check.** Each mode has its own creation function, and the other mode's functions refuse the record. If a
switch must exist, it is refused while any amount is inside.

## Check paired limits together at every write

**Without it.** A minimum above the maximum can never be met, and the action it guards never runs again.

**How to check.** Write the minimum and the maximum in both orders, equal, and crossed. Only the crossed pair is
refused, also when one of the two calls changes a single limit.

## A second authority in a contract cannot touch the first one's state

**Without it.** The person who may change a collection's pictures can also mint, move or freeze a token, because both
powers sit in one contract.

**How to check.** From the second authority, and from every address it can name, call each function that writes the
first authority's state. Each is refused, and a grant that the second authority makes is no approval over the first
one's assets.

## The pool that everybody depends on has no owner

**Without it.** The basic staking pool of a token can be closed, or have its terms changed, by whoever created it
first.

**How to check.** Call every owner function on the base pool as a stranger, as the protocol's owner and as the
deployer. All are refused, and the pool has no setting to change.
