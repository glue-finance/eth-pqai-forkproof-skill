# 2. Payouts and liveness

**What this file is for:** the design lessons to apply when a function pays somebody: who is paid, where, and what
happens when a wallet or a token refuses. Each one says what goes wrong without it and how to check it in your own
code. **Open next:** [../principles.md](../principles.md) for the other groups, and [../../audit/bug-
classes.md](../../audit/bug-classes.md) for the same ground seen from the attacker's side.

17 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- Who is paid and where the money goes are two separate arguments
- A wallet that refuses its payment is credited a balance, and the call lands
- A payee nobody chose in the call is credited, never pushed to
- Offer every payee a form of payment that runs no code of a token or of a wallet
- A refused payment is booked straight under the payee's name
- A withdrawal pays, credits what arrived, or reverts with the principal untouched
- Every entry point that takes money also takes the balance the app credits
- What a call does not use goes back to whoever paid, to where it came from
- The full exit depends on fewer things than any other entry point
- Rewards never hold the principal back
- When somebody else triggers a payment, the owner is paid at the owner's own address
- The person who triggers a public action is paid last
- A withdrawal is never refused because extra value arrived during it
- The last withdrawal skips every optional step
- An address that can be credited has a way to spend what it is credited
- Never name as a payee a contract that hands its balance to its next caller
- No role can hold back an exit

## Who is paid and where the money goes are two separate arguments

**Without it.** If every payment goes to a wallet, the receiver's code always runs inside the caller's call. If every
payment goes to an internal balance, an ordinary person needs one more transaction to get the tokens. If the two are
tied together, paying somebody else means losing the choice of place.

**How to check.** For each entry point that pays, look for a recipient argument and a separate choice between the
wallet and a balance. Test the four combinations.

## A wallet that refuses its payment is credited a balance, and the call lands

**Without it.** One token that blocks a holder stops that holder's redemption of all the other tokens. A public claim
for an owner whose wallet refuses coin never works.

**How to check.** Pay a contract whose `receive` reverts, and a wallet that the token blocks. The call lands, the
other payments arrive, and the refused amount can be withdrawn from the balance.

## A payee nobody chose in the call is credited, never pushed to

**Without it.** A fee recipient whose wallet reverts blocks everybody's harvest. A malicious one runs its code in the
middle of your accounts, inside a stranger's call.

**How to check.** List every address an entry point pays that the caller did not name. Set each to a contract that
reverts, uses up its gas or re-enters: the call lands and that contract's code never ran.

## Offer every payee a form of payment that runs no code of a token or of a wallet

**Without it.** A token that blocks one address leaves that person with no way to be paid at all.

**How to check.** Make the token refuse every transfer to the payee, then ask for the payment as a balance. It lands,
because no transfer to the payee is made.

## A refused payment is booked straight under the payee's name

**Without it.** The amount is first added to the contract's own total and then taken out again: two more writes in
books that everybody shares, and for a moment a person's money shows as the contract's.

**How to check.** Read the refusal branch of the payment code. It writes the payee's balance once and leaves the
shared totals alone.

## A withdrawal pays, credits what arrived, or reverts with the principal untouched

**Without it.** A withdrawal can land with the principal gone from the books and nothing paid. Or the owner of an
escrow whose wallet the token blocks gets a failed call each time and cannot leave.

**How to check.** Withdraw with a token that refuses the wallet, then with one that refuses the wallet and your
fallback. In the second case the call reverts, the record of the principal is unchanged, and the same call lands once
the token accepts.

## Every entry point that takes money also takes the balance the app credits

**Without it.** A person who was credited holds money that the app itself does not accept, and needs another contract
to use it.

**How to check.** List the entry points that pull tokens. Each has a way to pay from the caller's credited balance,
and it spends the caller's own balance only.

## What a call does not use goes back to whoever paid, to where it came from

**Without it.** Naming somebody else as the owner hands that person the change. A router that opens positions for its
users loses its own coins at every imprecise amount.

**How to check.** Open a position for another owner with more than the pool takes. The unused part returns to the
caller, to its wallet or to its balance, whichever paid.

## The full exit depends on fewer things than any other entry point

**Without it.** A check that is harmless on a deposit holds the principal on the way out: a minimum read from a supply
that the token stopped answering, or a stored number that no longer fits its field.

**How to check.** Break the dependencies one at a time (the token's supply does not answer, a reward token reverts,
the pool's price was pushed) and send the full exit each time. It lands and returns the whole principal.

## Rewards never hold the principal back

**Without it.** An exit that pays every reward on the way out fails when one reward token fails, or when the list of
rewards has grown too long. The principal is stuck behind something the staker may not even want.

**How to check.** Send a full exit that names no reward: it touches no reward token and lands. Repeat with a reward
token that always reverts.

## When somebody else triggers a payment, the owner is paid at the owner's own address

**Without it.** A person who presses a public claim and may choose where the owner is paid sends the money to a place
the owner does not watch, or to itself.

**How to check.** On each entry point that acts for another person, confirm that the caller's recipient argument
applies only to the caller's own fee.

## The person who triggers a public action is paid last

**Without it.** Paid first, that person's code runs while the action is half done, and it can read or use the
unfinished state.

**How to check.** In each entry point that pays its caller a fee, find the fee's transfer. No state is written and no
other payment is made after it.

## A withdrawal is never refused because extra value arrived during it

**Without it.** A check that a removal returned exactly the expected amount lets anyone block it: a token whose own
code donates one unit to the pool during the exit makes every exit fail.

**How to check.** Grep the exit paths for `==` on amounts and balances. Donate one unit from inside a token's transfer
during an exit: the exit lands, and a stated owner receives the unit.

## The last withdrawal skips every optional step

**Without it.** Fees collected on the way out are put back to work and taken out again in the same call. That costs
more gas, rounds twice against the owner, and adds a step that can fail.

**How to check.** Trace a full withdrawal. It makes no reinvestment, no rebalance and no other step whose result the
same call undoes.

## An address that can be credited has a way to spend what it is credited

**Without it.** A treasury or a deployed child contract that is named as a fee recipient collects a balance that it
can never move.

**How to check.** For each contract your app deploys or names as a payee, credit it in a test, then get the money out
through its own functions. A contract with no such function is never named.

## Never name as a payee a contract that hands its balance to its next caller

**Without it.** A router or a launcher that sweeps its whole balance to whoever calls it gives the fee to the next
stranger.

**How to check.** For each contract named as a payee, read what it does with a balance it finds at the start of a
call.

## No role can hold back an exit

**Without it.** An owner who can pause withdrawals can freeze everyone's money, by choice or because a key was stolen.
A staking pool with such a switch is a trap for its stakers.

**How to check.** Grep for `whenNotPaused`, `onlyOwner` and owner-set flags on every path that returns principal. As a
hostile owner, write every setting to its extreme, then exit as a user.
