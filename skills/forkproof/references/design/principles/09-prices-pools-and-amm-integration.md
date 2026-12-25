# 9. Prices, pools and AMM integration

**What this file is for:** the design lessons to apply when the contract reads a price, trades, or holds liquidity in
a pool. Each one says what goes wrong without it and how to check it in your own code. **Open next:**
[../principles.md](../principles.md) for the other groups, and [../../audit/bug-classes.md](../../audit/bug-
classes.md) for the same ground seen from the attacker's side.

30 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- Never let the contract trade on the price of the moment
- A remembered price moves at once toward the safe side and slowly toward the unsafe side
- A price memory judges the whole second, not its last trade
- A price memory arrives at the real price within a stated time, with trades or without
- Let a price guard relax with time, so that a calm market can pass it
- Count the pool's fee in the price, and let it shrink the trade instead of stopping it
- A contract that trades for itself spends a small part at a time
- Work out what a trade will return before you make it
- Nothing a trader sets in the same transaction sizes or prices your trade
- A price that nobody trades against proves nothing
- Assume that one party makes the first and the last trade of every block
- Every call that adds or removes liquidity takes the caller's minimum and a deadline
- On a removal, the minimum bounds the principal and not the fees that come with it
- Refuse nobody because of a pool's price
- The pool you want may already exist, at a price a stranger chose
- Use only pools whose extra code you know
- Use only pools whose terms cannot change after you enter
- Put fees back to work only while the price is calm
- Say where the part of an addition that the pool does not take waits
- Keep your positions where filling the venue's shared room costs a fortune
- A second place for refused liquidity keeps the owner, the schedule and the price limits of the first
- Let the venue count each user's fees instead of keeping a second count
- Check both tokens of a pool against the width of the venue's numbers
- Give other protocols an average price, never the price of the moment
- Store a price reading together with its pool, its side and its time
- Know which average you are reading, and over how long
- What a share redeems for and what it trades at are two numbers
- When a public call raises what a share is worth, work out who pays the person who bought just before it
- A lot sold whole at a posted price gives away everything above that price
- Changing a posted price cancels the orders prepared against the old one

## Never let the contract trade on the price of the moment

**Without it.** An attacker lifts a pool's price, lets the contract buy at the top and sells back, all in one
transaction.

**How to check.** For each trade, mint or liquidation your contract decides, find the price it reads. It comes from
before the transaction. In a test, push the price, trigger the action and sell back in one transaction: the attacker
ends below where it started.

## A remembered price moves at once toward the safe side and slowly toward the unsafe side

**Without it.** A memory that is slow in both directions lags after a real fall. The contract then acts for a while at
the price from before the fall, and whoever notices takes the difference.

**How to check.** For each use of the remembered price, write which direction is dangerous. Test a sudden real move
each way: in the safe direction the memory follows in the same second.

## A price memory judges the whole second, not its last trade

**Without it.** Whoever owns the last place of each block walks the remembered price up for free, block after block,
by pushing at the end of one block and returning at the start of the next.

**How to check.** For many blocks in a row, push with the last trade and return with the first trade of the next
block. The memory moves by the climb of one interval in total, not by one for each block.

## A price memory arrives at the real price within a stated time, with trades or without

**Without it.** After a rise of ten times, a memory that only climbs slowly needs hours. In a new pool where one swap
set an extreme price, it needs days, and everything that depends on it stands still.

**How to check.** Test the largest jump, a pool with no trade after the jump, and a pool that opened at an absurd
price. In each, the memory equals the standing price after the stated time.

## Let a price guard relax with time, so that a calm market can pass it

**Without it.** A buyback that always asks for a fall larger than the pool's fee never buys in a market that moves in
small steps, and holds its money for ever.

**How to check.** Replay a flat day, a slow fall and a slow climb. The action runs within the time you state in each
market where it should run, and the documents name the market in which it stays silent.

## Count the pool's fee in the price, and let it shrink the trade instead of stopping it

**Without it.** With one fixed limit on the fee there are two bad choices: a pool with a high fee is never traded, or
whoever provides its liquidity collects a large part of the money as fees.

**How to check.** Run the same mechanism in pools of 0.3%, 1%, 5% and 10%. It trades in all of them, and what the
liquidity providers collect in a flat day stays under one stated share.

## A contract that trades for itself spends a small part at a time

**Without it.** One successful trick, however rare, takes the whole balance at once.

**How to check.** Find the largest amount one trigger can spend and how fast that allowance refills. Assume the price
is wrong for one trade: the loss is one you accept. A balance that starts from empty waits before its first trade.

## Work out what a trade will return before you make it

**Without it.** Some pools let a buyer limit the price but not demand a minimum. A wall of liquidity placed for one
transaction takes the money and gives nothing.

**How to check.** Place a very thin or empty range in front of the trade. The contract computes the result first and
makes no trade when it would receive nothing or pay above its own limit.

## Nothing a trader sets in the same transaction sizes or prices your trade

**Without it.** A buyback sized from the swap that triggered it, from its fee or from the pool's depth can be enlarged
by whoever swaps: that person adds liquidity, swaps, lets the buyback run and removes the liquidity.

**How to check.** In one transaction, add liquidity of 1, 10 and 100 times the pool's, trigger the action, reverse and
remove. Compare with the same run on a mechanism with no money: the difference stays under the bound you state.

## A price that nobody trades against proves nothing

**Without it.** In a pool where nobody else trades, one person holds the price where it likes for a day, and every
average and every memory ends up believing it.

**How to check.** Hold a false price for a day in a quiet pool, and in a pool with a gap in its liquidity. Measure
what your mechanism loses. State that it is meant for pools that trade, and size each action so that the loss is
acceptable.

## Assume that one party makes the first and the last trade of every block

**Without it.** A rule that is safe against ordinary traders fails against whoever orders the calls of a block: a
builder, a proposer of consecutive blocks or a sequencer.

**How to check.** Write tests in which one actor owns both edges of many blocks, in a flat and in a falling market.
State what that actor can still gain. A public action pays the same to whoever comes first, in either order.

## Every call that adds or removes liquidity takes the caller's minimum and a deadline

**Without it.** The pool's price is pushed just before the call, and the caller enters or leaves at a price it never
saw.

**How to check.** Each such function has a floor on what it returns and a time after which it is refused. Test a floor
one unit above the result and a deadline one second in the past.

## On a removal, the minimum bounds the principal and not the fees that come with it

**Without it.** Fees or a donation that arrive with the removal fill the gap that a pushed price left, and a caller
who asked for a floor on principal receives less principal than the floor.

**How to check.** Donate to the pool, push the price so that the principal is one unit under the floor, then remove.
The call is refused although the total received would pass.

## Refuse nobody because of a pool's price

**Without it.** Anyone able to push a price for a moment locks others out, or locks them in. A refusal in a falling
market comes exactly when people want to act.

**How to check.** Push the price to both ends of its scale and call every entry point as a user. None is refused for
the price itself. The caller's own minimum, or a step that is left out, does the protecting.

## The pool you want may already exist, at a price a stranger chose

**Without it.** A launch that expects to open the pool fails, or adds its liquidity at an absurd price that a stranger
set minutes before.

**How to check.** Open the pool first as a stranger, at both extremes. The launch fails whole or is refused by its own
minimums, and nothing moved. The project can open another fee level or trade the price back.

## Use only pools whose extra code you know

**Without it.** A pool with a stranger's hook runs that stranger's code inside your harvests and exits. It can use up
the gas, leave the pool's accounts open so that the call reverts, or refuse one user's exit for ever.

**How to check.** Your contract compares the pool's hook with a known address before it touches the pool. Test with a
hook that reverts only when liquidity is removed.

## Use only pools whose terms cannot change after you enter

**Without it.** A pool with a fee that somebody can change is entered at 0.3% and left at 90%.

**How to check.** For each pool you accept, list what can change after the entry (the fee, a switch, an owner) and who
can change it. Refuse the pool when the answer is not "nobody".

## Put fees back to work only while the price is calm

**Without it.** A stranger pushes the price, triggers the harvest so that the fees are added as liquidity at a bad
price, and sells back. Part of the reinvested fees is then the stranger's.

**How to check.** Push the price past your band and trigger the harvest: no liquidity is added, and the fees wait or
are paid out. Push it just inside the band: the attacker's gain is under the cost of the push, or you state the
difference.

## Say where the part of an addition that the pool does not take waits

**Without it.** A pool takes two tokens in the ratio of its price. The side that is left over after a reinvestment
piles up in no record, or is counted as invested although it earns nothing.

**How to check.** Reinvest fees of one side only. The unused amount is in a named bucket of that position, a later
reinvestment offers it again, and a full exit pays it out.

## Keep your positions where filling the venue's shared room costs a fortune

**Without it.** Some venues limit how much liquidity can end on one price point, first come, first served. Far from
the price that room costs almost nothing, so a stranger fills it and nobody can join your pool again.

**How to check.** Measure what it costs a stranger to fill each point your positions end on. For a pool whose hook is
your contract, reserve the points you depend on for positions that cost a real amount. Example: the ends of the scale
in a Uniswap v4 pool.

## A second place for refused liquidity keeps the owner, the schedule and the price limits of the first

**Without it.** Fees that the pool has no room for wait for ever. If the second place has other terms, the owner's
part unlocks too early, or a launch position sells its tokens under the launch price.

**How to check.** Fill the room of the first place, then harvest. The amount in the second place is booked to the same
owner, unlocks on the same dates, and is not used while the price is outside the range the owner chose.

## Let the venue count each user's fees instead of keeping a second count

**Without it.** One shared position needs your own books of who earned what. Those books can be wrong, and one
person's harvest changes what the others see.

**How to check.** If the venue can hold one position for each user, use that. If you share one position, compare your
count with a run in which each user holds its own.

## Check both tokens of a pool against the width of the venue's numbers

**Without it.** A pool that keeps amounts in signed 128 bits refuses 2^127 raw units or more. A position that is owed
more fees than that can never be changed again.

**How to check.** Read the raw supply of both tokens before you list or lock in a pool. Test a donation and a swap
just under and just over the limit.

## Give other protocols an average price, never the price of the moment

**Without it.** A lending market that reads your pool's current price can be robbed with one trade.

**How to check.** The view that others will use returns a running total that they can average themselves. The
documentation of any view that returns the current price says that one trade can move it.

## Store a price reading together with its pool, its side and its time

**Without it.** An average computed from a reading of one pool and a reading of another is a number that means
nothing, and no contract can detect it.

**How to check.** The reading is one struct that is written and passed as a whole. Tests mix the pool, the side and
the time, and your code refuses or cannot express the mix.

## Know which average you are reading, and over how long

**Without it.** The square of an average of the square root of a price is lower than the average price whenever the
price moved. An average over a few seconds is a price that one block can set.

**How to check.** Compare the figure with the mean of the prices your test walked through. Push the price for one
block at the shortest window your app accepts, and measure the error.

## What a share redeems for and what it trades at are two numbers

**Without it.** A lending market values a vault's share at its pool price. Someone moves the pool, and the loan is no
longer covered although the vault holds what it held before.

**How to check.** Move the pool in a test: the redemption value does not change. Each place that prices the share says
which of the two it uses and why.

## When a public call raises what a share is worth, work out who pays the person who bought just before it

**Without it.** Anyone can press the call that adds yield to a vault. A trader buys shares, presses, redeems and
leaves with a profit, and nobody asked whose money it was.

**How to check.** Buy, press and redeem in one transaction, and add up every party's balance. If the shares were
bought in a pool below the new value, its liquidity providers pay. If they were minted by the vault, the holders pay,
and the yield has to be released over time.

## A lot sold whole at a posted price gives away everything above that price

**Without it.** A sale contract offers "whatever this address holds" for a fixed amount. A large delivery arrives, and
the first buyer takes all of it for the old price.

**How to check.** Deliver ten times the usual amount, then buy. The size of a lot has a maximum, and the owner sets
the lot's maximum and its price together.

## Changing a posted price cancels the orders prepared against the old one

**Without it.** A buyer who prepared a transaction at the old price is charged the new one, or buys at a price the
seller has already withdrawn.

**How to check.** Prepare a purchase, change the price, then send the purchase. It reverts, because the change raised
a counter that the purchase names.
