# 10. Rewards, staking and time

**What this file is for:** the design lessons to apply when value is paid out over time: rewards, staking, anything
with a clock. Each one says what goes wrong without it and how to check it in your own code. **Open next:**
[../principles.md](../principles.md) for the other groups, and [../../audit/bug-classes.md](../../audit/bug-
classes.md) for the same ground seen from the attacker's side.

21 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- Release a reward over time, never at once
- The schedule does not depend on who touches it, or when
- Bring the books up to date before anything in them changes
- A stake weighs what it put in, never a value read from a price
- Reward only positions that cannot be shrunk around today's price
- Share between pools by what each one held, second by second
- If a result depends on how often somebody updates, measure the difference and state it
- Reward time stands still while there is nobody to pay
- Never refuse a reward because nobody is staked
- A stake has a minimum size
- A position waits a short time between two claims
- No repeated action adds a line to a history that the exit has to walk
- Claiming rewards and collecting fees are separate calls, with a third that does both
- Every reward enters through one function
- Say loudly what a full exit gives up
- One position follows one set of rules
- In a shared position, state what a member who settles late loses
- Bound what a stranger's dust deposit can do to the start of the next real one
- A reward that is not released yet is only as safe as whoever decides who earns
- Size the smallest step of a counter at the largest total you accept
- Count time in seconds, never in blocks

## Release a reward over time, never at once

**Without it.** Paying a deposit at once pays whoever staked one second before it: a flash loan takes the week's
rewards. A fixed rate runs dry and stops, or never adapts to a new deposit.

**How to check.** Stake, deposit a reward, claim and leave in one transaction. The staker leaves with nothing. Then
let the pool run with no new deposit: the payments become smaller and no claim fails.

## The schedule does not depend on who touches it, or when

**Without it.** One person's claim changes another person's pay, and a large staker times the touches of a pool to
move rewards from others to itself.

**How to check.** From one snapshot, run the same months twice: touched every day and never touched. Each staker is
paid the same, apart from rounding that you state. The first touch after a long sleep pays for the catch-up, and you
have measured it.

## Bring the books up to date before anything in them changes

**Without it.** Somebody who just arrived is paid for time before they came, and takes part of the fees that others
earned.

**How to check.** Every function that changes a weight, a total or a rate settles first. Test a newcomer who stakes
just before a payment, beside a run without the newcomer.

## A stake weighs what it put in, never a value read from a price

**Without it.** A weight read at a pool's price can be bought cheaply: push the price for one block, stake, and keep a
larger share of every later reward at other people's cost.

**How to check.** Enter with the same capital at the standing price and after a push in the same transaction. The
weight for each unit of capital is equal.

## Reward only positions that cannot be shrunk around today's price

**Without it.** With price ranges, somebody parks a very narrow position where the price stands and earns like a whole
pool with little money. Counting who was in range at each moment means a walk over every range at every swap.

**How to check.** Ask what the smallest capital is that earns a full share for one hour. If positions with a range
earn, test the narrowest one against a full-range one, and measure a swap with 1,000 ranges open.

## Share between pools by what each one held, second by second

**Without it.** Sharing by value lets a pool with an extreme price or a worthless pair take most of the rewards.
Counting only when somebody calls pays a pool for hours in which it held nothing.

**How to check.** Give two pools the same holdings at different hours, and one pool an extreme price. Each is paid by
the amount it held times the time it held it.

## If a result depends on how often somebody updates, measure the difference and state it

**Without it.** Two pools that held tokens at different hours share one stretch as if they had held them together. A
large participant who holds a price for a few blocks in a quiet stretch is paid for much more than those blocks.

**How to check.** Run the same life with an update every minute and with one update at the end. State the largest
difference, and who can shorten the stretch.

## Reward time stands still while there is nobody to pay

**Without it.** Rewards for that time are released to nobody and are lost.

**How to check.** Fund a pool with no stakers, wait a month, then stake. The first staker finds the whole reward still
ahead.

## Never refuse a reward because nobody is staked

**Without it.** An automatic share of fees that goes to stakers fails whenever nobody is staked, and takes the whole
harvest down with it.

**How to check.** Deposit a reward into an empty pool, directly and from inside another action. Both land, and the
reward waits for the first staker.

## A stake has a minimum size

**Without it.** One raw unit alone in a pool makes the reward for each unit so large that the counter overflows, and
everyone who comes later is refused.

**How to check.** Stake the smallest amount allowed, alone, and fund the largest reward for the longest time you
support. The counter still fits. A partial exit that would leave less than the minimum is refused, and the full exit
always works.

## A position waits a short time between two claims

**Without it.** Somebody stakes a second before a period turns, claims a second after it and leaves. A keeper claims
the same position in every block.

**How to check.** Claim twice in one block: the second is refused. Collecting fees, a full exit that names no reward
and the parts of one long claim never wait.

## No repeated action adds a line to a history that the exit has to walk

**Without it.** Adding each claimed reward to the stake writes one more line in the position's history. After a few
thousand claims the exit no longer fits in a transaction.

**How to check.** For each stored list that an exit reads, name the actions that lengthen it. Repeat each action
thousands of times, then exit.

## Claiming rewards and collecting fees are separate calls, with a third that does both

**Without it.** Everyone who wants a reward also pays the gas of collecting trading fees.

**How to check.** Measure the claim alone and the combined call. The documents say that a claim leaves the fees
waiting.

## Every reward enters through one function

**Without it.** Two ways to add a reward can count it twice, or split it by two different rules.

**How to check.** Grep for every write to the reward reservoirs. There is one place, and deposits, fees and automatic
shares all call it.

## Say loudly what a full exit gives up

**Without it.** A staker leaves without naming one of its reward tokens, the position closes, and no later call pays
that reward.

**How to check.** The exit's documentation names what is lost. The interface reads the reward tokens of the position,
lists them all by default, and warns when one is left out.

## One position follows one set of rules

**Without it.** A locked position that is also staked has two rules for its fees, and it can be drained through the
staking exit although the lock still stands.

**How to check.** For each position, list the entry points that can take value out of it. All of them read the same
record and respect the same schedule.

## In a shared position, state what a member who settles late loses

**Without it.** Fees are split by the amounts that are booked. What a member's unsettled part earns goes to everybody,
and that member's app has promised more.

**How to check.** Run one member who settles every week beside one who settles once a year. Compare each with a run in
which both settle every week, and publish the difference.

## Bound what a stranger's dust deposit can do to the start of the next real one

**Without it.** A reward that is already running makes a new deposit wait for the next period. A stranger who deposits
dust one minute before the project moves the start of the project's reward.

**How to check.** Deposit the smallest amount that opens a rate, then the real reward. The delay is at most one
period, nobody loses anything, and the stranger is paid nothing.

## A reward that is not released yet is only as safe as whoever decides who earns

**Without it.** The owner of a reward program is almost the only staker of one pool. It removes the pool of all the
others, and collects nearly everything that people had deposited.

**How to check.** As the owner, become the last one who earns, then collect. State the result in the documents. A
depositor who wants certainty uses a program whose list nobody can change.

## Size the smallest step of a counter at the largest total you accept

**Without it.** With a very large supply staked, the counter of rewards for each staked unit moves in steps of seconds
or minutes, and stakers who claim often are paid less than was released.

**How to check.** Stake the largest supply you accept and touch the pool in every block. Compare what was paid with
what was released, and choose the counter's scale so that a step is far under a second.

## Count time in seconds, never in blocks

**Without it.** A period of a number of blocks changes its length when the time between blocks changes, and an
immutable contract cannot follow.

**How to check.** Grep for `block.number`. No waiting time, rate or schedule uses it. Run the time tests with a block
in every second and with a missed block.
