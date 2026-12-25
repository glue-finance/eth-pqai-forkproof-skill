# 8. Permissionless mechanisms

**What this file is for:** the design lessons to apply when anyone can call, create, fill or trigger something. Each
one says what goes wrong without it and how to check it in your own code. **Open next:**
[../principles.md](../principles.md) for the other groups, and [../../audit/bug-classes.md](../../audit/bug-
classes.md) for the same ground seen from the attacker's side.

22 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- The caller lists what it wants, and no call walks a list that a stranger can lengthen
- A limit is filled only by the person it limits
- Cap the number of items that every update has to walk
- The caller chooses how far a long walk goes, and the next call continues it
- Write no constant that comes from today's limit on a transaction's gas
- What strangers create never changes the cost of an ordinary call
- An ordinary call does not carry a stranger's work
- Adding money to a mechanism never delays it
- Nothing the contract keeps waits longer than a time you have stated
- A step that must happen lands or fails together with the call that caused it
- Something that anyone can open belongs to nobody
- Money given to a public mechanism leaves only through that mechanism
- Pay for a chore out of what the chore frees, with a small cap and a shortest interval
- Money that comes back never pays the trigger's fee twice in one loop
- A paced action that anyone can press has a minimum beside its delay
- Switching a limit off also forgets the clock it kept
- When the moment matters, refuse a stranger's press and never the owner's
- Test a "silent owner" rule with an asset the owner never looks at
- Whoever presses for somebody else runs that person's code on its own gas
- An automatic payment into something another person configures can always land or be pointed elsewhere
- Read another owner's setting in the same transaction that depends on it
- Name a record by what identifies it, not by the fact that something exists under an id

## The caller lists what it wants, and no call walks a list that a stranger can lengthen

**Without it.** An exit that pays "every reward token" walks a list that anyone extends by depositing a worthless
token. After enough of them no exit fits in one transaction, and everybody's principal is stuck.

**How to check.** Find every loop. For each one, name who can make it longer. If the answer is "anyone", the length
has to come from the caller's own argument.

## A limit is filled only by the person it limits

**Without it.** A cap of five reward tokens or one hundred markets that anyone can use up lets a stranger fill it with
worthless entries, and the honest user is refused.

**How to check.** For each maximum in the code, ask who can use up its places and what that costs. Fill it as a
stranger in a test.

## Cap the number of items that every update has to walk

**Without it.** An owner's list with no limit makes each settlement longer, until it stops working for the people who
depend on it.

**How to check.** Measure the update at the largest number allowed, in the heaviest shape. It fits in a transaction
with room to spare. An item that is removed stops being walked.

## The caller chooses how far a long walk goes, and the next call continues it

**Without it.** A person who was away for years needs more gas for one claim than a transaction may use, and is never
paid.

**How to check.** Let a position sleep for years. Claim it in parts: the parts add up to the single claim, each part
can follow at once, and no exit needs a walk that cannot be cut or done first.

## Write no constant that comes from today's limit on a transaction's gas

**Without it.** An immutable contract with "at most 50 periods in one call" is wrong as soon as Ethereum changes its
limit (16,777,216 regular gas for one transaction, EIP-7825) or its prices.

**How to check.** For each constant that bounds a loop, ask where the number came from. If it came from gas, let the
caller choose the length instead. Run the tests with a lower gas limit for the transaction.

## What strangers create never changes the cost of an ordinary call

**Without it.** If a swap updates every reward program that lists the pool, anyone makes other people's swaps dearer
by creating programs, until swaps stop.

**How to check.** Measure the frequent call with 0, 1, 50 and 500 things created by strangers. The gas and the number
of written slots are equal.

## An ordinary call does not carry a stranger's work

**Without it.** Harvesting other people's positions inside each swap makes every trader pay for them, and one broken
reward token stops trading.

**How to check.** For each frequent call, list the work it does for people who are not its caller. Each item has a
reason, a fixed cost and no token of a third party in its path.

## Adding money to a mechanism never delays it

**Without it.** If a deposit restarts the waiting time of a buyback, anyone sends one unit at the right moment and
keeps it from ever running, for nothing.

**How to check.** Donate one unit just before each due time, many times. The action still runs on time. A deposit
changes a balance and no clock or counter.

## Nothing the contract keeps waits longer than a time you have stated

**Without it.** A safety delay that is right on a normal day becomes days of silence after an unusual one, and money
that should work stands still.

**How to check.** For each guard that can postpone an action, find the longest wait in the worst case: no trades, one
large jump, a hostile actor. Write the figure down, and add a rule that ends the wait.

## A step that must happen lands or fails together with the call that caused it

**Without it.** If the step may fail alone, a caller picks a gas limit that makes it fail every time and never meets
it.

**How to check.** Send the call at many gas limits. At each one, the call lands with its step or reverts whole. The
caller's documents say that the caller pays the step's gas.

## Something that anyone can open belongs to nobody

**Without it.** The first person to open the market of somebody else's token keeps its settings, and the real project
arrives second.

**How to check.** Open the thing as a stranger before the project does. The stranger holds no right over it, no
setting of it is the stranger's, and the project can use it or open another.

## Money given to a public mechanism leaves only through that mechanism

**Without it.** Whoever can withdraw the money of a buyback decides whether the buyback exists.

**How to check.** List every path that lowers the mechanism's balance. There is one, and it does what the mechanism
promises. The function that takes a donation says that it cannot be taken back.

## Pay for a chore out of what the chore frees, with a small cap and a shortest interval

**Without it.** A reward that nobody touches sleeps until one user pays for the whole catch-up. A payment with no
interval is taken again and again.

**How to check.** For each step that somebody must do for everybody, name who pays for it and why a stranger would do
it. Press it twice in a row: the second press earns nothing.

## Money that comes back never pays the trigger's fee twice in one loop

**Without it.** A sweep pays its caller a share each time. If the money returns to the source inside the call, the
caller presses in a loop until the fees have taken all of it.

**How to check.** Return the money inside the call: the call is undone. Return it in a later transaction: the fee is
paid again, and that is stated.

## A paced action that anyone can press has a minimum beside its delay

**Without it.** With a delay and no minimum, a stranger presses it for one unit of dust and starts the wait for
everybody. With no maximum, one large conversion moves the market against the project.

**How to check.** Press the action with a dust balance: it is refused and the clock does not start. Press it with a
balance above the maximum: only the maximum moves and the rest waits.

## Switching a limit off also forgets the clock it kept

**Without it.** A delay that is switched off and on again months later reads an old timestamp and gives a wait, or no
wait, that nobody intended.

**How to check.** Set the limit, use it, switch it off, use it, switch it on. The first use after that behaves like
the first use ever.

## When the moment matters, refuse a stranger's press and never the owner's

**Without it.** A public harvest that reinvests at the price of the moment lets a stranger choose a bad moment.
Refusing everybody at that moment locks the owner out too.

**How to check.** Push the price, then press as a stranger: refused, and nothing changed. Press as the owner: the call
lands and only the risky step is left out.

## Test a "silent owner" rule with an asset the owner never looks at

**Without it.** The rule counts silence for each reward token. A keeper deposits a worthless token, the owner never
claims it, and the position is open to the keeper although its owner is active every week.

**How to check.** Keep the owner active on the real reward and let a worthless one go stale. The third party's fee
reaches the worthless asset only.

## Whoever presses for somebody else runs that person's code on its own gas

**Without it.** A bot that sends each claim with the gas of an honest one loses money on every owner whose wallet
burns gas, reverts or sells the position in the middle.

**How to check.** The bot simulates each call before it sends it, and skips an owner whose code makes it fail. In a
test, such an owner makes only its own claim fail, never another person's.

## An automatic payment into something another person configures can always land or be pointed elsewhere

**Without it.** Your fee splitter pays into a pool of somebody else. That person removes the pool, and your proceeds
wait for ever.

**How to check.** As the destination's owner, change every setting it has, then send the payment. If it can be
refused, the proceeds wait in your contract and your owner can choose another destination. Do not freeze a
configuration that points at something another person can change.

## Read another owner's setting in the same transaction that depends on it

**Without it.** You quote a split of 80% to your stakers, the pool's owner changes it, and your deposit is split by
the new figure.

**How to check.** Change the setting between the quote and the call. Your contract reads it again and refuses a result
below its own bound, or it pays only into something whose settings nobody can change.

## Name a record by what identifies it, not by the fact that something exists under an id

**Without it.** An instruction says "use pool 12 if it exists, otherwise create one". A stranger creates pool 12
first, and the money goes to the stranger's pool.

**How to check.** For each branch that asks whether a record exists, create that record as a stranger before the call.
The instruction carries the record's key or creator, and refuses another one.
