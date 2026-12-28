# Oracles, flash loans and AMM integration

**What this file is for:** the bug classes of prices and pools: a value read from a price somebody can move, a trade
or a liquidity position the contract makes itself, a price the contract remembers, and history walked by a claim or a
view.
**Open next:** [09-plugins-and-posted-price-markets.md](09-plugins-and-posted-price-markets.md), or
[10-lending.md](10-lending.md) when the price decides who can borrow or is liquidated.

**Applies when:** your contract reads a price or a pool's state, swaps, adds or removes liquidity, runs as a hook or
in a callback of an AMM, takes or gives flash loans, or counts votes by balance. The last group ("Walks over history")
applies to any contract that pays rewards by walking periods, with or without a pool.

## Contents

- [Prices read from outside](#prices-read-from-outside)
  - [No value is read from a price the caller can move in its own transaction](#no-value-is-read-from-a-price-the-caller-can-move-in-its-own-transaction)
  - [Moving an averaged price costs more than it brings in](#moving-an-averaged-price-costs-more-than-it-brings-in)
  - [An oracle's answer is checked before it is used](#an-oracles-answer-is-checked-before-it-is-used)
  - [The user's limits come from the user, and the call has a deadline](#the-users-limits-come-from-the-user-and-the-call-has-a-deadline)
  - [A swap or loan callback trusts only the pool the contract itself called](#a-swap-or-loan-callback-trusts-only-the-pool-the-contract-itself-called)
  - [Power that comes from a balance is read from the past](#power-that-comes-from-a-balance-is-read-from-the-past)
- [Weights and splits that depend on a price](#weights-and-splits-that-depend-on-a-price)
  - [A share of future rewards does not depend on where the entrant left the price](#a-share-of-future-rewards-does-not-depend-on-where-the-entrant-left-the-price)
  - [A careful price reference states how much it under-counts an honest entrant](#a-careful-price-reference-states-how-much-it-under-counts-an-honest-entrant)
  - [A value fixed at entry is safe only while holding a false price is expensive](#a-value-fixed-at-entry-is-safe-only-while-holding-a-false-price-is-expensive)
  - [A reward split by an average gives each participant only the seconds it held](#a-reward-split-by-an-average-gives-each-participant-only-the-seconds-it-held)
  - [A shared clock does not treat hours at different times as the same hours](#a-shared-clock-does-not-treat-hours-at-different-times-as-the-same-hours)
- [Trades and liquidity the contract makes itself](#trades-and-liquidity-the-contract-makes-itself)
  - [A trade the contract makes is limited to the price range it was sized for](#a-trade-the-contract-makes-is-limited-to-the-price-range-it-was-sized-for)
  - [A limit on spending is not made of numbers the caller sets in the same transaction](#a-limit-on-spending-is-not-made-of-numbers-the-caller-sets-in-the-same-transaction)
  - [A trade the contract makes has a least amount out, not only a price limit](#a-trade-the-contract-makes-has-a-least-amount-out-not-only-a-price-limit)
  - [The size of a trade follows the fee the venue charges](#the-size-of-a-trade-follows-the-fee-the-venue-charges)
  - [Liquidity is added for passive holders only near a price that already stood](#liquidity-is-added-for-passive-holders-only-near-a-price-that-already-stood)
  - [A fallback mint does not sell where the owner's range would not](#a-fallback-mint-does-not-sell-where-the-owners-range-would-not)
  - [A step that must run with an operation cannot be starved through an inner call](#a-step-that-must-run-with-an-operation-cannot-be-starved-through-an-inner-call)
  - [A hook skips only its host's own calls](#a-hook-skips-only-its-hosts-own-calls)
- [A price the contract remembers](#a-price-the-contract-remembers)
  - [A reference starts with the venue, not with the first deposit of money](#a-reference-starts-with-the-venue-not-with-the-first-deposit-of-money)
  - [A quiet pool with a gap can carry the reference away, and the loss is bounded](#a-quiet-pool-with-a-gap-can-carry-the-reference-away-and-the-loss-is-bounded)
  - [A price memory sees the whole block, not only its last trade](#a-price-memory-sees-the-whole-block-not-only-its-last-trade)
  - [A memory that waits after being touched can be held for a stated time only](#a-memory-that-waits-after-being-touched-can-be-held-for-a-stated-time-only)
  - [Every wait on a slow reference has a stated longest time](#every-wait-on-a-slow-reference-has-a-stated-longest-time)
  - [A price that crossed empty space is not remembered as a market price](#a-price-that-crossed-empty-space-is-not-remembered-as-a-market-price)
  - [A test that measures against the honest price keeps that price still](#a-test-that-measures-against-the-honest-price-keeps-that-price-still)
- [Positions in somebody else's pool](#positions-in-somebody-elses-pool)
  - [Rows that share one pool position are separated by the contract's own books](#rows-that-share-one-pool-position-are-separated-by-the-contracts-own-books)
  - [Two books never claim the fees of the same position](#two-books-never-claim-the-fees-of-the-same-position)
  - [Fees that arrive with a change of liquidity are booked, never refused](#fees-that-arrive-with-a-change-of-liquidity-are-booked-never-refused)
- [Walks over history, and reads that repeat them](#walks-over-history-and-reads-that-repeat-them)
  - [A walk ends exactly at the point its mark stores](#a-walk-ends-exactly-at-the-point-its-mark-stores)
  - [The caller chooses how far one call walks](#the-caller-chooses-how-far-one-call-walks)
  - [A part of a walk restarts no clock](#a-part-of-a-walk-restarts-no-clock)
  - [A view that repeats an entry point's arithmetic is compared with it on every call](#a-view-that-repeats-an-entry-points-arithmetic-is-compared-with-it-on-every-call)
  - [A probe of an unknown contract cannot run its state-writing fallback](#a-probe-of-an-unknown-contract-cannot-run-its-state-writing-fallback)
- [When the price itself cannot be trusted](#when-the-price-itself-cannot-be-trusted)
  - [On a rollup, a price and a deadline wait for the sequencer](#on-a-rollup-a-price-and-a-deadline-wait-for-the-sequencer)
  - [A token that stands for another asset is priced by its own market](#a-token-that-stands-for-another-asset-is-priced-by-its-own-market)

**The section's lists.** QuillShield (`plugins/oracle-flashloan-analysis`); Cyfrin (`SOL-AM-PMA-1` and `2`,
`SOL-AM-SandwichAttack-1`, `SOL-Defi-AS-1` to `14`, `SOL-Defi-Oracle-1` to `14`, `SOL-Integrations-Uniswap-1` to
`10`); Zealynx Krait (`.claude/skills/krait-poc/references/flashloan.md`, `detector/modules/amm-mev-deep.md`,
`oracle-analysis.md`); Panther (`defi/defi-oracle.md`, `defi/defi-slippage.md`, `defi/defi-auction-clm.md`); Pashov
(`x-ray/references/threats.md`, the oracle dependency chain). Repositories and licences are in
[ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "This skill": the class was added here, and no
firm's checklist is cited for it. "No single firm cited": the class sits in the area of the lists above, and no firm
is named for this exact shape.

**The question behind the whole file.** For each number the contract reads from a market: who can move it, what does
moving it cost, and does it have to stand after the transaction ends? A flash loan makes the capital free; only what
must stand longer than one transaction costs something.

## Prices read from outside

### No value is read from a price the caller can move in its own transaction

**The property.** A payout, a loan, a mint or a liquidation is not computed from a pool's live reserves, its live tick
or an instantaneous price.

**How it breaks.** The contract reads `getReserves()` or `slot0()`. The attacker borrows, swaps, calls the contract at
the moved price, swaps back and repays, in one transaction.
**A design that removes it.** Use no price at all where a share is enough (a redemption for a fraction of the holdings
needs no oracle); else a price that stood before the transaction.

**How to test it.** From one snapshot, make the call alone (the control), then inside a helper contract that swaps
before it and swaps back after it, over a sweep of sizes and in both directions. Assert that the caller ends with at
most what it began with and that the figure the contract used did not move.

**Only with.** `price`, `feed`, `ammprice`, `shares`, `trade`, `lending`

**Raised by.** The section's lists.

### Moving an averaged price costs more than it brings in

**The property.** The window of a time-weighted average, and the liquidity behind it, make holding a false price cost
more than the largest amount the contract would lose on it.

**How it breaks.** The window is a few minutes, or the pool behind it is thin. Somebody who can place the last trade
of a few blocks in a row holds the price, and the average follows. Or the liquidity moves to another pool, and the
average of an empty one can be moved for nothing.

**How to test it.** Compute the average after a false price held for one block, ten blocks and the whole window, at
the liquidity you assume and at a tenth of it. Compare the cost of holding (the fees, and what others gain by trading
against it) with the most the contract can lose at that average. Control: the average with no attack.

**Only with.** `feed`, `ammprice`

**Raised by.** The section's lists.

### An oracle's answer is checked before it is used

**The property.** A missing, zero, negative or old answer is refused, and the answer is read at its own number of
decimals.

**How it breaks.**
- The feed stops updating during a crash, and the contract lends at yesterday's price.
- The feed answers zero, and a division reverts or a collateral is worth nothing.
- Two feeds with different decimals or in different currencies are combined.
- Every exit reads the feed, so the feed's failure locks the money of users who need no price to leave.

**How to test it.** A mock feed that answers each of: zero, a negative number, an answer older than the limit, a
revert, and another number of decimals. Assert the typed refusal where value is priced, and that the exits which need
no price still land. Control: a fresh answer.

**Only with.** `feed`, `ammprice`

**Raised by.** The section's lists.

### The user's limits come from the user, and the call has a deadline

**The property.** The least amount a trade may return, and the time until which it is valid, are arguments the caller
sets off-chain, and the contract enforces them on what the caller finally receives.

**How it breaks.**
- The contract computes the minimum itself, from the pool's state in the same transaction. The attacker has moved that
  state already, so the "minimum" agrees with it.
- The minimum is checked on the first of two swaps and not on the end result.
- `deadline = block.timestamp` is always satisfied, and a transaction that waited for days still executes.

**How to test it.** Put a swap in front of the user's call and assert that the call is refused when the result is
under the user's minimum, on every path that trades or adds liquidity. Move time past the deadline and assert the
typed error. Control: no swap in front, inside the deadline.

**Only with.** `price`, `feed`, `ammprice`, `auction`, `lending`, `shares`, `trade`

**Raised by.** The section's lists.

### A swap or loan callback trusts only the pool the contract itself called

**The property.** The callback checks that its caller is the genuine pool or lender, and that this contract started
the operation.

**How it breaks.** The callback takes the pool's address from its own calldata, or checks only that the caller "has a
`token0()`". A stranger deploys a contract that looks like a pool and is paid whatever the callback pays.

**How to test it.** Call the callback directly from a stranger, from a false pool, and from the genuine pool in an
operation that a stranger started. Assert the typed refusal on each and unchanged balances. Control: the contract's
own operation. The general class is in [01-access-and-entry-points.md](01-access-and-entry-points.md).

**Only with.** `flashloan`, `trade`

**Raised by.** The section's lists.

### Power that comes from a balance is read from the past

**The property.** A vote, a boost or a share of a payment is computed from a balance that stood before the current
block, or from tokens that are locked for longer than one transaction.

**How it breaks.** A governor counts `balanceOf(voter)` at the moment of the vote. The attacker borrows the tokens,
votes and returns them.

**How to test it.** In one transaction: borrow, take the power, use it, return. Assert that the power used was zero.
Control: a holder of the same amount who held it before the snapshot.

**Raised by.** The section's lists.

## Weights and splits that depend on a price

### A share of future rewards does not depend on where the entrant left the price

**The property.** The weight an entry receives per unit of capital is the same whatever the entrant did to the price
inside its own transaction.

**How it breaks.** A liquidity provider's weight is read from the pool's live price when it enters. The entrant pushes
the price, enters, and pushes it back. The weight stays with the position for its whole life, so every later reward is
shared on the moved figure: the excess is taken from every other staker, period after period, for the cost of moving
the price once. A minimum on the price protects the entrant's own trade; it does not protect the weight.
**A design that removes it.** Weigh by a quantity that does not move with the price (the liquidity itself), or read a
reference that stood before the transaction, or bound the entry against such a reference.

**How to test it.** From one snapshot, the same entry twice with the same liquidity: once at the standing price (the
control) and once with the price pushed and returned inside the entry's transaction. Sweep the push in size and
direction, and the range from full to narrow. Assert that the weight per unit of liquidity is never above the
control's. Run an honest staker beside both and measure its rewards over a period. If the fix may be to REFUSE the
entry, write the test so that a refusal is an accepted branch: a body that requires the entry to land can never become
green under that fix.

**Only with.** `rewards`

**Raised by.** This skill.

### A careful price reference states how much it under-counts an honest entrant

**The property.** When entries are booked at the worse of the live price and a slow reference, the documents say by
how much and for how long an honest entrant is under-counted, and nothing but the reward weight is affected.

**How it breaks.** The rule protects the others and costs the newcomer. At rest it books up to one tick's worth too
little, which is a large part of a position only a few ticks wide. After a real move the reference is behind, and
whoever enters before it has caught up is booked too low for the life of the position; the earlier stakers receive the
difference. Whoever leaves a push standing at the end of a block can cause it for the cost of the swap fees.

**How to test it.** After a push that is returned in the next block, enter in that second, on the full range and on
narrow ones, on both sides of the pair. Assert the booked weight against an independent figure and against the
control's. Assert that principal, liquidity and rewards already earned equal those of an entry with no lag, that the
total rewards paid are the control's, and that no entry is refused for the lag alone. A view lets the entrant read the
reference first.

**Only with.** `price`, `feed`, `ammprice`, `rewards`

**Raised by.** This skill.

### A value fixed at entry is safe only while holding a false price is expensive

**The property.** The value an entry is booked at cannot stay above what its capital is worth at the market for longer
than the design states, whatever the depth of the pool.

**How it breaks.** A slow reference (a remembered price, a time-weighted average) stops a push inside one transaction.
It does not stop somebody who HOLDS the price until the reference has followed. The defence is then the cost of
holding, which comes from other people trading against the false price. In a pool that holds nobody else's liquidity,
a swap moves the price for no tokens and nobody trades against it, so holding is free. The entrant waits, enters at
the parked figure, and swaps back against its own liquidity. The weight keeps the parked figure for life.
**A design that removes it.** Take the value from something other than the pool's price; or measure it again later and
bound it by what the position holds then; or state the longest time the advantage can last.

**How to test it.** In a pool with no other liquidity, park the price with one swap, move time forward in steps until
an entry is booked at the parked figure, enter, and swap back to the market price. An honest entrant enters with the
same liquidity at the market price. Pay a reward and claim both. Assert that the parker's weight and claim are at most
the honest one's. Control in the same body: the same life with no parking. Then sweep the distance, and do the whole
move after the wait in one call with borrowed tokens.

**Only with.** `price`, `feed`, `ammprice`, `rewards`

**Raised by.** This skill.

### A reward split by an average gives each participant only the seconds it held

**The property.** A participant receives at most what second-by-second accounting would give it, or the design states
that the split depends on how often it is settled, by how much, and who can settle.

**How it breaks.** A reward is split between pools or vaults by "amount times time" over a stretch, and the stretch
ends only when somebody touches the contract. In a quiet stretch, one participant holds the counted amount very high
for a few blocks. Its average for the WHOLE stretch rises, and it receives most of the reward.

**How to test it.** A large participant holds the counted amount at its largest for 40 blocks in a day that nobody
settles. Compare with the same life settled every minute, and with an independent second-by-second reference. Control:
nobody holds.

**Only with.** `rewards`

**Raised by.** This skill.

### A shared clock does not treat hours at different times as the same hours

**The property.** When a reward is shared between venues that are active at different times, each venue's participants
are paid for the seconds in which their own venue was active.

**How it breaks.** The rule moves one clock by the longest active time of a stretch and shares that time by weight.
Venue A was active in the morning and venue B in the afternoon. The rule reads them as active together: hours of one
go to the other, and the hours left over are paid later to whoever is staked then.

**How to test it.** Venue A active in the first half of a day, venue B in the second, weights 1 and 100. Settle once
at the end, and in a second run every hour. Assert equal payments, or the difference the documents state. Control:
both venues active all day.

**Only with.** `rewards`

**Raised by.** This skill.

## Trades and liquidity the contract makes itself

### A trade the contract makes is limited to the price range it was sized for

**The property.** Every swap the contract makes for itself carries a price limit at the edge of the range its amount
was computed for.

**How it breaks.** A buyback computes how much to buy inside the current range of liquidity and then swaps with the
widest limit the pool accepts. The rest of the amount is filled by whatever lies beyond the range, at its price. An
attacker puts a thin position far out and sells to the contract there.

**How to test it.** Set the price near the edge of the range, place a stranger's thin position beyond the edge, and
trigger the swap. Assert that nothing is bought past the edge and that the unspent amount is still booked. Control: no
stranger's position.

**Only with.** `trade`

**Raised by.** No single firm cited.

### A limit on spending is not made of numbers the caller sets in the same transaction

**The property.** What the contract may spend is bounded by a price that stood before the transaction, or by state the
caller cannot write in the same transaction (its reserve, a clock).

**How it breaks.** The spend is bounded by "a share of the triggering swap", "the pool's depth" or "the fee the trader
just paid". The caller whose transaction triggers the spend sets all three. On an AMM that settles once at the end of
an operation (Uniswap v4 is one), liquidity added and removed inside ONE operation needs no capital beyond the net.
The attacker adds many times the pool's liquidity, buys up to a raised price against its own liquidity (the fee
returns to it), lets the contract buy at that price, sells back, removes and keeps the profit. Every limit grows with
the attacker's liquidity and its cost does not. "The trader paid the liquidity providers" holds only when the trader
is not one of them.

**How to test it.** A helper contract does the whole sequence inside one operation, from one snapshot with the
contract's reserve funded and once with it empty. Assert that the difference is at most the pool fee on what the
contract spent plus that spend's own price impact. Sweep the attacker's liquidity (1, 10 and 100 times the pool's) and
the size of the price raise. Control: the same attacker with no liquidity of its own, who must lose.

**Raised by.** This skill.

### A trade the contract makes has a least amount out, not only a price limit

**The property.** The output of a swap the contract makes for itself is bounded from below by a figure derived from
what the contract already holds or knows, never from a quote the caller can move.

**How it breaks.** A price limit bounds the price of every step, not what a step rounds away. When an exact input runs
out inside a step, the pool takes all of it and rounds the price's move and the output down. Liquidity large enough
against the input (more than the input times 2^96 at the step's price, in Uniswap's Q64.96 arithmetic) takes the whole
input and returns nothing, and no price limit is crossed. It can be added and removed inside one operation, so nobody
needs the capital. Many one-tick ranges that hold less than one raw unit each do the same, step by step. Uniswap's
`swap` takes a price limit and no minimum received.
**A design that removes it.** Decide the swap before you make it: walk the pool's own arithmetic on its current state
without writing, and make the swap only when the result is within your bound. A check after the swap protects the
money too, but it reverts whatever carried the swap.

**How to test it.** A wall of liquidity larger than the input times 2^96 at the price the trigger leaves, added and
removed inside one operation; and many one-tick dust ranges on a token of few decimals. Assert that the contract does
not make the trade, or that it is refused, and that the reserve keeps its money. Control: the same market with no
wall, where the trade is made.

**Only with.** `trade`

**Raised by.** This skill.

### The size of a trade follows the fee the venue charges

**The property.** The cost of a whole cycle of the contract's own trades is bounded at EVERY fee the venue can charge,
and the amount it trades is never zero because of the fee.

**How it breaks.** The contract accepts a fixed maximum cost, and the fee is a number somebody else picked. When the
limit is tight, a pool with a higher fee is never traded and the money is stuck. When it is loose, whoever owns the
pool's liquidity collects the fee from the contract, again and again.

**How to test it.** For every fee up to the largest the venue takes: a calm day (is the money spent?) and a flat day
in which the owner of the liquidity is the only trader (what does it collect?). Assert your stated bound on the second
and a spend above zero on the first. Control: the common fee tiers.

**Only with.** `trade`

**Raised by.** This skill.

### Liquidity is added for passive holders only near a price that already stood

**The property.** A compound, a rebalance or any other mint made for people who are not in the transaction happens
only near a price that stood before the transaction, or not at all.

**How it breaks.** The contract reinvests fees at the pool's LIVE price. A stranger pushes the price, triggers the
reinvestment, and sells back into the liquidity that was just added at the pushed price. When anyone may trigger it,
the stranger also picks the moment at which the waiting amount is largest. When only a member may, somebody can trade
right before and right after the member's transaction. A member's own slippage limits protect its own deposit, never
the mint made for the others.
**What the design says.** Who may trigger the step outside the band, and what happens then: the call lands without the
mint and the amounts stay booked, or it is refused.

**How to test it.** Let fees accrue. From one snapshot, run a stranger's round trip (push, trigger, sell back exactly
what it bought) and the same round trip WITHOUT the trigger: the control, which costs its fees. Assert that a push
outside the band mints nothing and leaves the amounts booked, and that inside the band the stranger gains at most the
loss you state. Test the band's edge to the tick, and sweep the waiting amount, the pool's other liquidity and the
fee. Catch the trigger after the push and assert the gain on the branch that lands, so that a fix that refuses also
turns the test green.

**Only with.** `trade`

**Raised by.** This skill.

### A fallback mint does not sell where the owner's range would not

**The property.** When liquidity cannot be added to a user's own range and goes to a wider or shared one instead,
nothing is put on sale at a price at which the user's range sells nothing.

**How it breaks.** A one-sided position sells nothing past its edge, so walking the price there costs nothing. The
fallback adds the user's tokens at that live price in a range that does sell there, and the attacker buys them.

**How to test it.** Hold the price past the edge of the user's range, trigger the fallback, and buy. Assert that the
user loses nothing against the control, in which the price is inside its range, or that no mint is made outside it.

**Only with.** `trade`

**Raised by.** No single firm cited.

### A step that must run with an operation cannot be starved through an inner call

**The property.** A step that belongs to an operation (a fee, an accrual, a hook's work) lands with it, or the
operation reverts whole; or the design accepts that the caller chooses when the step runs.

**How it breaks.** The step runs inside a `try`/`catch` of a callback. The caller makes the outer call from an inner
frame of its own with a CAPPED amount of gas. The step runs out, the catch hides it, and the gas that was kept back
finishes the operation. Changing the gas of the whole transaction does not find this, because the caller's own work
after the call needs far more than that margin.

**How to test it.** A router that calls itself with a gas cap it sweeps, makes the operation inside that frame, and
settles with the rest of the gas. Assert at every cap that the step ran or that the operation reverted. Control: ample
gas.

**Raised by.** This skill.

### A hook skips only its host's own calls

**The property.** A hook that does no work for "our own" operations recognises them by the caller's identity, not by
"one of our calls is open".

**How it breaks.** To avoid recursion, the hook returns early while the protocol is in the middle of a call. Any
foreign code that runs inside that call (a payee's `receive()`, a token's hook, a plug-in) can now trade in the pool
with the hook's checks and fees switched off.

**How to test it.** From every point at which foreign code runs inside one of your calls, make the operation directly
on the host. Assert that the hook did its work, or refused. Control: the protocol's own operation, which is skipped.

**Raised by.** No single firm cited.

## A price the contract remembers

### A reference starts with the venue, not with the first deposit of money

**The property.** Every path that funds a reserve leaves a price reference that is right at that moment.

**How it breaks.** The reference is set again when the reserve goes from empty to funded, but only in the explicit
`deposit`. A path that credits the reserve directly (a share of the fees) leaves an old reference armed, and the
contract trades on it.
**A design that removes it.** The reference runs from the venue's creation, every trade keeps it, and no funding
touches it.

**How to test it.** Fund the reserve by every path after a long time with none, with the market somewhere else than
before. Assert that the reference used by the next trade equals the one of the control, funded by the main path.

**Only with.** `price`, `feed`, `ammprice`, `trade`

**Raised by.** No single firm cited.

### A quiet pool with a gap can carry the reference away, and the loss is bounded

**The property.** What the contract can lose on a price that somebody parked is bounded by its own budget per cycle,
one trade in the other direction stops the drift, and the documents state what remains.

**How it breaks.** A reference that follows the price a pool was LEFT at cannot be moved within one transaction. In a
quiet pool it follows wherever the price stands. When the liquidity has a gap around the price, a small round trip
parks the price in empty space for the cost of its fees, the reference follows, and the contract later trades at the
parked price.

**How to test it.** This is a measurement, not a guarantee, and its name says so. A pool with a gap, a funded reserve,
a parked price and a quiet period: measure what the contract pays against the bound of one cycle. Control: an honest
trade in between, the last of its second, ends the drift.

**Only with.** `price`, `feed`, `ammprice`, `trade`

**Raised by.** This skill.

### A price memory sees the whole block, not only its last trade

**The property.** A remembered price notes, over the whole block, the price that is safe for its use (the lowest left
for a buyer, the highest for a seller), or the documents state what a party that orders blocks can gain.

**How it breaks.** The memory notes the price that the LAST trade of a block left and moves slowly toward it. Whoever
orders several blocks in a row makes the last trade of each a push, and the first trade of the next its return. The
memory learns the pushed price step by step while every other trader meets the honest one. A slow step makes this
longer and never impossible, and a busy pool with no gap does not prevent it.

**How to test it.** The push as the last trade of `k` consecutive blocks and its return TO THE STARTING PRICE as the
first trade of the next. Sweep `k` (1, 8, 62, 600), the pool fee and both sides. Assert that the memory rises by at
most one block's step in total and that the attacker, valued at the honest price, ends with no more than it began
with. Then measure what remains and state it as a measurement: a push left standing in one block of every `n`.
Control: the same pool with honest trades.

**Only with.** `price`, `feed`, `ammprice`, `trade`

**Raised by.** This skill.

### A memory that waits after being touched can be held for a stated time only

**The property.** Whoever holds a price memory in place delays only what the documents name, for at most the time they
state, and stops no user's exit.

**How it breaks.** This one is created by the fix of the class above. A memory that moves only after a block in which
every trade stayed on one side stops moving whenever one trade a block touches it. Anybody can trade to the remembered
price and back once a block and hold it where it is, at the cost of the round trip (gas alone in a pool with no fee).
A real move is not followed, a spend waits, and a check that compares the live price with the memory stays shut.

**How to test it.** After a dip and its recovery, make one round trip to the remembered price in the middle of each of
50 blocks. Assert how far the memory moved against the control (the same life without that actor), what the actor paid
per block, and that every user's entry points land. Then leave the pool quiet for 12 seconds, 600 seconds, 1 hour and
24 hours, make one trade, and assert that the memory follows again.

**Only with.** `price`, `feed`, `ammprice`, `trade`

**Raised by.** This skill.

### Every wait on a slow reference has a stated longest time

**The property.** After ANY move of the price, with trades and with none, the reference arrives within a stated time.

**How it breaks.** The speed of the reference was chosen for an ordinary move, and nobody computed the worst one. At
half a tick a second, a price that rises ten times is reached after 13 hours, and one that was walked through empty
space to the end of the scale after days. Everything that reads the reference waits: a spend buys nothing, a check
stays shut, money sits idle.
**What a shorter wait costs.** Whoever can hold a false price for the stated time can take something: compute it and
write it beside the time.

**How to test it.** Moves of every size and in both directions, standing and undone one block later, at different
moments of the window, with a small trade every ten minutes and with none. Assert that the wait never passes the
stated time. Control: no move.

**Only with.** `price`, `feed`, `ammprice`, `trade`

**Raised by.** This skill.

### A price that crossed empty space is not remembered as a market price

**The property.** Whatever remembers prices recovers, in a stated time, from a price at which nobody could have
traded.

**How it breaks.** Where no liquidity stands, a swap of one raw unit walks the price to the next position, or to the
end of the scale, and moves no tokens. A slow reference, a calm check or an hourly average then remembers a price
nobody traded at. A pool that was opened with liquidity on one side only is in that state by design until its first
purchase.

**How to test it.** For each memory in the contract, open a pool with liquidity on one side, walk the price into the
empty side and come back, and measure how long whatever reads the memory waits. Control: the same walk in a pool with
liquidity on both sides, where it costs real tokens.

**Only with.** `price`, `feed`, `ammprice`, `trade`

**Raised by.** No single firm cited.

### A test that measures against the honest price keeps that price still

**The property.** In a test that compares a limit or a reference with "the honest price", the test's own life does not
move that price.

**How it breaks.** The attacker in the test returns the price by selling back the AMOUNT its push bought. In a pool
with a fee, part of each push stays in the pool, so the price each block begins with creeps up. A memory that follows
the standing price is doing its job, and the guarantee fails because of the test and not because of the contract.

**How to test it.** Return to a PRICE: swap with the starting price as the limit. Assert before each step that the
starting price is unchanged. Control: the same life with the push left out.

**Raised by.** This skill.

## Positions in somebody else's pool

### Rows that share one pool position are separated by the contract's own books

**The property.** When several users share one position in a pool, each user's fees and principal come from the
contract's books, and a removal takes only what the books hold for that user.

**How it breaks.** A vault opens one position for all of its users in the same range. A function reads "the position's
liquidity" or "the position's fees" and treats the figure as one user's.

**How to test it.** Two users on one position. Remove or harvest through one and assert that the other user's figures
and every shared total are unchanged, to the unit. Control: two users on two positions.

**Only with.** `trade`

**Raised by.** No single firm cited.

### Two books never claim the fees of the same position

**The property.** Each book of the contract owns pool positions that no other book reads or collects.

**How it breaks.** A pool pairs two assets, and the contract keeps a separate book for each asset. Both books open a
position in the same pool and range under the same key, the pool sees ONE position, and whichever book collects first
takes the fees of both.
**A design that removes it.** Give each position a salt of its own, for example the id of the record that owns it.

**How to test it.** The same pool and range used from every book and every kind of record. Assert that each position's
fees equal those of a control position with the same liquidity and life.

**Only with.** `trade`

**Raised by.** No single firm cited.

### Fees that arrive with a change of liquidity are booked, never refused

**The property.** When a pool pays a position's uncollected fees together with a change of its liquidity, the contract
takes them, books them to the position's owner, and applies the user's minimum amounts to the principal only.

**How it breaks.** The contract collects the fees, then removes liquidity in the same call, and assumes that no fee
can come with the removal. Anything that reaches the position in between makes fees ride along: a donation to the pool
from a token's own transfer code, for example. If the contract refuses the surprise, every exit of the position is
held for as long as somebody keeps donating. Uniswap v4's `modifyLiquidity` is an example: it returns the principal
AND the fees accrued since the last touch in one figure.

**How to test it.** A token whose transfer code donates to its own pool during the harvest. Assert that every exit
lands, the emergency one included, that the fees go where the design says, and that the minimum amounts were compared
with the principal alone. Control: no donation.

**Only with.** `trade`

**Raised by.** This skill.

## Walks over history, and reads that repeat them

### A walk ends exactly at the point its mark stores

**The property.** A claim that stops before now stores a mark equal to the point it paid up to. Every claim that walks
moves the mark forward or writes nothing.

**How it breaks.** The claim pays up to the exact stopping point and stores it in a shorter form (a narrower word, a
rounded number), rounded DOWN. The next claim starts below the point already paid and pays a sliver twice. When a
limit stops the walk and the rounding falls below that limit, the next claim finds the same period again, stops at the
same place and writes the same mark, for ever: nothing more is paid, and an exit that needs the walk to be finished is
refused.
**A design that removes it.** Round the stopping point first, then walk to it.

**How to test it.** Bring the running total above the range in which the stored form is exact, take a position far
behind, and claim it in parts that stop at every period. Assert that the parts together pay what one claim pays, that
no part pays past its mark, and that the full exit lands after them. Control: one claim to now.

**Only with.** `rewards`

**Raised by.** This skill.

### The caller chooses how far one call walks

**The property.** Any walk over history can be cut by the caller, down to one period; the parts together pay what one
walk pays; and no exit needs a walk longer than the caller can send.

**How it breaks.** The contract has a constant: "at most 200 periods per call". It was sized from today's limit of a
transaction. A contract that cannot be changed keeps the number if that limit moves (no EIP proposes a lower one; its
level is speculation, see [../../forks/unsafe-if-adopted.md](../../forks/unsafe-if-adopted.md)). And a constant turns
a long history into a series of calls, each of which somebody must be allowed to make: the next class.

**How to test it.** A position asleep for many periods, claimed once to now, and a second one like it claimed in parts
of one and of several periods. Assert equal totals within the stated rounding, that two parts land in the same second,
and that a part which names a period at or before the mark pays nothing and writes nothing. Assert that an exit which
walks nothing exists. Control: the single claim.

**Only with.** `rewards`

**Raised by.** No single firm cited.

### A part of a walk restarts no clock

**The property.** A claim that stops before now changes neither the waiting time of the position nor the right of a
helper to act on it. The claim that reaches now does.

**How it breaks.** A bot may act on a position after it was idle for 30 days. The bot claims the first part, which
restarts the 30 days, so it cannot make the second part, and the rest waits for another month or for the owner.

**How to test it.** A position idle for longer than the wait. In one second: the helper's first part, its second part,
another helper's part, the owner's part, then the claim that reaches now. Then assert that the helper is refused until
the whole wait has passed again. Assert each amount paid. Control: one claim to now by the helper.

**Only with.** `rewards`

**Raised by.** No single firm cited.

### A view that repeats an entry point's arithmetic is compared with it on every call

**The property.** A view that previews a payment uses the same functions as the entry point wherever they do not
write. What it has to repeat is listed in one place, and the test suite compares the two all the time.

**How it breaks.** The entry point writes while it computes, so the view cannot call its code and repeats a part: a
settlement, a limit, a fee. One side changes, and the other does not. A front end, a router or another contract then
acts on a wrong figure.

**How to test it.** Put the comparison in the shared test helper that makes claims: before EVERY claim any suite
makes, read the view in the same second and assert that the claim pays exactly that, per asset. Do the same in the
handlers of the invariant campaigns (`test/kit/HandlerBase.sol`). One dedicated test sees one state; this sees all of
them. Control: the helper's counter shows that non-zero amounts were compared.

**Raised by.** No single firm cited.

### A probe of an unknown contract cannot run its state-writing fallback

**The property.** A question to an arbitrary address ("do you support this interface?") is not asked on every call,
and is not asked at all of an asset that is known to write in its fallback.

**How it breaks.** The contract static-calls `supportsInterface` on an asset, which forwards almost all of its gas.
The asset has no such function, and its fallback writes state (WETH9's `deposit()`). A write inside a static call
halts and burns every unit of gas that was forwarded: most of the caller's gas, on every call that asks.
**A design that removes it.** Do not probe the assets you know. For the others, probe once, when the asset is
registered, and record the answer. That stored answer then needs "A fact learned from a probe cannot be fixed wrongly
by a stranger" of [07-dos-and-griefing.md](07-dos-and-griefing.md).

**How to test it.** Probe an asset shaped like WETH9 and measure the gas of the whole call, with
`test/kit/GasMeter.sol`, against the control of an asset that answers. Assert that only the registration pays it.

**Raised by.** No single firm cited.

## When the price itself cannot be trusted

### On a rollup, a price and a deadline wait for the sequencer

**The property.** Nothing that depends on a price or on a deadline happens to a user while the user could not send a
transaction, or in the first minutes after.

**How it breaks.** The sequencer of a rollup stops for two hours. Prices move, and nobody can add collateral, repay or
bid. When it returns, the queued price updates land first and the liquidations with them, before the users' own
transactions. An auction that ended during the stop was won by whoever bid last before it.

**How to test it.** Where the chain has a feed that says whether its sequencer runs, mock it as down, as up for one
minute, and as up for longer than your stated grace time. Assert that new loans, liquidations and the ends of auctions
wait in the first two states, that repaying and adding collateral work in every state in which the chain accepts a
call, and that everything works in the third. An app that runs on Ethereum itself writes N/A with that reason.

**Raised by.** Cyfrin `SOL-Defi-Oracle-4`; Auditmos `skills/audit-oracle`; QuillShield, Pashov Audit Group, Zealynx
Krait.

### A token that stands for another asset is priced by its own market

**The property.** A wrapped, staked, bridged or "stable" token is valued at what it trades for, not at what it
promises to be worth.

**How it breaks.**
- The contract reads the price of ETH for a staked ETH token, or writes `1e18` for a dollar token. The promise breaks,
  the token trades at 0.80, and the contract still lends or swaps at 1.00. People bring the bad token and leave with
  the good one, until the good one is gone.
- An exchange of two dollar tokens at a fixed rate of one to one has the same hole with no loan in it.

**How to test it.** Set the token's own market to 0.80 and leave the asset behind it at 1.00. Assert that loans,
exits and swaps use 0.80 or stop, and that several accounts together cannot take out more value than they brought. If
your design treats the two as equal on purpose, write in `audit/WHY.md` who loses when they are not, and the limit on
how much.

**Raised by.** Cyfrin `SOL-Defi-General-5`, `SOL-Defi-Oracle-12`; Decurity `cdp.md`; Auditmos `skills/audit-oracle`;
Pashov Audit Group.
