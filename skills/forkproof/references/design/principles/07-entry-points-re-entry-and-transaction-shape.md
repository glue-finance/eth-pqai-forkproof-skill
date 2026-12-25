# 7. Entry points, re-entry and transaction shape

**What this file is for:** the design lessons to apply when you design the entry points, a lock, a callback or a
batch. Each one says what goes wrong without it and how to check it in your own code. **Open next:**
[../principles.md](../principles.md) for the other groups, and [../../audit/bug-classes.md](../../audit/bug-
classes.md) for the same ground seen from the attacker's side.

21 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- One lock covers every entry point, and it is taken in one place
- Take every part off the books before you pay the first one
- Read the owner again after the last payment, or write everything before the first
- Put the position's token on hold before any value leaves it
- Sort every function into one of four kinds: entry point, callback, internal body, read
- A callback answers only the protocol it serves, and does as little as it can
- A callback returns at once for an action that your own contract started
- While an entry point is open, refuse trades in the pools it is working on
- Take exactly the native coin that the call needs, and none anywhere else
- Nothing a call leaves in transient storage changes the next call of the same transaction
- Code that switches the account it works on puts back the one it found
- Set the shared state of a protocol you call before you rely on it
- Never call a protocol from inside its own callback when it can be open only once
- No decision reads the origin or the gas price of the transaction
- Check a whole plan before any money moves
- Never let a default id stand for "the one this batch creates"
- Refuse an item that is named twice in one call
- A batch serves each item exactly as its own call would, and merges only the payments
- A helper contract keeps nothing between two transactions
- What a stranger left in a helper changes no result and makes no call fail
- Do in one transaction what a stranger could step into between two

## One lock covers every entry point, and it is taken in one place

**Without it.** A lock that has to be remembered on each function is forgotten on one. One entry point without it, or
one lock left set after a failure, is a theft or a frozen contract.

**How to check.** Write one hostile token or receiver that calls every external function of the app from inside a
payment. A test that reads the interface fails when a new function is not in that list. Every contract that has entry
points of its own carries its own lock.

## Take every part off the books before you pay the first one

**Without it.** A redemption that pays several assets runs the payee's code after the first payment, while the supply
has already fallen and the other assets have not. A price read at that moment is too high, and another protocol that
trusts it can be robbed.

**How to check.** From the receiver of the first payment, read every quote and every price. They equal the figures
after the call.

## Read the owner again after the last payment, or write everything before the first

**Without it.** A payment runs the receiver's code, and that code can sell the position in the middle of the call. The
seller keeps payments that belong to the buyer.

**How to check.** In a test, sell the position from inside each payment of each entry point that pays. The whole call
is undone, or nothing that the call does after the sale depends on who the owner was.

## Put the position's token on hold before any value leaves it

**Without it.** From inside the payment of an exit, the seller fills a buyer's standing bid. The buyer pays for a
position that is being emptied.

**How to check.** Accept a bid from inside the payout of a partial and of a full exit. The transfer is refused,
because the hold was written before the payment.

## Sort every function into one of four kinds: entry point, callback, internal body, read

**Without it.** A function that belongs to two kinds has two sets of assumptions about who calls it and which lock is
held, and only one of them is checked.

**How to check.** Make a table of every external function with its kind. Every function that can write and is not a
user's entry point is on a short list with the one address allowed to call it.

## A callback answers only the protocol it serves, and does as little as it can

**Without it.** Anyone who can call a callback directly feeds it false figures. A callback that does much work makes
every user of the other protocol pay for it, and each step is one more way to stop them.

**How to check.** Call each callback from a stranger: refused. For each one, list what it writes, which contracts it
calls and whether its cost has a fixed limit. Example of a contract that runs inside another protocol's callback: a
Uniswap v4 hook.

## A callback returns at once for an action that your own contract started

**Without it.** On a venue that calls the hook for the hook's own trade as well, the contract triggers itself again
and books its own trade as a user's.

**How to check.** Make the contract's own trade in a test with the callback recorded. The callback writes nothing for
it. The Uniswap v4 PoolManager calls no hook for a swap that the hook itself makes: do not count on that from another
venue.

## While an entry point is open, refuse trades in the pools it is working on

**Without it.** The receiver of a payment moves the price between two steps of your own work, and the second step runs
at the price the receiver chose.

**How to check.** From inside each payment, trade the pool the entry point uses. If your contract is that pool's hook,
the trade is refused. If it is not, no later step of the call depends on the pool's price.

## Take exactly the native coin that the call needs, and none anywhere else

**Without it.** Extra coin sent by mistake rests in the contract in nobody's name, and coin sent with a token payment
is kept without a word.

**How to check.** On each payable function, send one wei more and one wei less than the coin part of the call. Send
one wei with a call that pays in tokens or from a credited balance. Each reverts.

## Nothing a call leaves in transient storage changes the next call of the same transaction

**Without it.** Transient storage lasts until the transaction ends. A batching wallet sends two calls in one
transaction, and the second one meets a mark that the first one left.

**How to check.** Run each pair of entry points in one transaction and compare the second with the same call alone:
same answer, same events, same storage. Repeat with transient storage cleared between the two calls.

## Code that switches the account it works on puts back the one it found

**Without it.** A helper that settles another market selects that market in a shared context variable and returns. The
rest of the caller's work is booked on the wrong market.

**How to check.** For each context variable that selects a book or a market, find every write. Each function that
changes it restores the earlier value on return. Test one call that touches two markets.

## Set the shared state of a protocol you call before you rely on it

**Without it.** Some protocols keep a value for the length of a transaction that anybody can write. In a transaction
that carries several people's calls, a stranger leaves a value there and your honest call fails.

**How to check.** For each protocol you call, list what it keeps in transient storage. In a test, write a hostile
value there first, in the same transaction, then make your call. Example: the currency that the Uniswap v4 PoolManager
was last told to expect.

## Never call a protocol from inside its own callback when it can be open only once

**Without it.** A router that calls your app from inside the settlement layer's callback is refused, because your
entry point opens the same layer again.

**How to check.** For each dependency, find out whether it can be entered twice in a transaction. Call your entry
points from inside its callback in a test, and state the refusal that integrators will see.

## No decision reads the origin or the gas price of the transaction

**Without it.** A rule such as "only a person may call", which compares the caller with the transaction's origin,
refuses every wallet that is a contract. In a frame transaction (EIP-8141, a Draft, scheduled for Hegotá) the origin
is the frame's caller, which can be the shared address `0xaa` or a contract, so the comparison no longer says what it
was written to say.

**How to check.** Grep for `tx.origin` and `tx.gasprice`, and scan the built bytecode for the two opcodes. There is
none.

## Check a whole plan before any money moves

**Without it.** A launch with two parts that disagree is settled in silence by picking one side: a lock is opened with
no lock period, or money goes to the wrong pool's stakers.

**How to check.** For each entry point that takes a plan, list the pairs of fields that can contradict each other.
Send each contradiction: it is refused before the first transfer. The coin sent equals exactly what the plan needs.

## Never let a default id stand for "the one this batch creates"

**Without it.** A plan refers to "the created pool" and creates none. The empty id is then read as id zero, which may
be a real pool that belongs to others.

**How to check.** Send a plan whose sections refer to something that the plan does not create, and one that both
creates a thing and names an existing id. Both are refused with nothing moved.

## Refuse an item that is named twice in one call

**Without it.** A redemption that lists the same asset twice is paid twice from one burn, or the second entry
overwrites the first.

**How to check.** For each list argument, send a duplicate next to each other and one far apart. The call is refused.
Where a duplicate is allowed (the same token funding two parts of a plan), the code adds the two amounts first.

## A batch serves each item exactly as its own call would, and merges only the payments

**Without it.** A batch written as a second version of the single call drifts away from it. Without a batch, ten
stakes that earn three tokens take ten calls and thirty transfers.

**How to check.** From one snapshot, run the items one by one and as a batch. Records and amounts are equal, and only
the number of transfers differs. One item that would be refused alone makes the whole batch revert, and the documents
say so.

## A helper contract keeps nothing between two transactions

**Without it.** A launcher or a router that keeps leftovers holds money that belongs to nobody in particular, and the
next caller takes it.

**How to check.** After every call of the helper, its balance of each token it touched, its coin and its allowances
are zero.

## What a stranger left in a helper changes no result and makes no call fail

**Without it.** One wei sent to a launcher makes every other person's launch fail on a balance check, or changes the
opening price of their pool.

**How to check.** Send one wei and one token unit to the helper, then run a normal call. It lands with the same result
as without them.

## Do in one transaction what a stranger could step into between two

**Without it.** A project sends its assets to an address in one transaction and claims them in the next. A stranger
claims first.

**How to check.** For each setup that takes several transactions, insert a hostile call after each one. If the
stranger gains or the setup fails, offer one entry point that does all the steps.
