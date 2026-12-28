# Staking and reward accounting

**What this file is for:** the bug classes of a contract that shares value over time between people who hold a
changing amount of something: staking pools, fee distributors, vesting, liquidity mining, revenue shares, points that
become tokens.

**Open next:** [05-rounding-precision-units.md](05-rounding-precision-units.md) for rounding in general,
[06-share-vault-economics.md](06-share-vault-economics.md) for shares of a balance,
[07-dos-and-griefing.md](07-dos-and-griefing.md) for lists that grow, [the index](../bug-classes.md).

**Applies when:** your contract pays a person according to how much they held and for how long. Part 5 applies only
when the reward follows a schedule kept by periods, with a rate that can rise, or when a counter is stored rounded.

**The section's lists.** Cyfrin `SOL-Defi-Staking-1` to `SOL-Defi-Staking-3`; Panther `defi/defi-staking.md`; Zealynx
Krait `.claude/skills/krait/detector/primers/defi-staking-governance.md`; QuillShield
`plugins/state-invariant-detection` (sum and synchronization relationships); Pashov `invariant-agent.md`,
`fizz/references/property-generation.md`. Repositories and licences are in [ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "This skill": the class was added here, and no
firm's checklist is cited for it. "No single firm cited": the class sits in the area of the lists above, and no firm
is named for this exact shape.

Words used here. The **accumulator** is the running total of reward per unit of weight. The **mark** is the value of
the accumulator a position was last paid up to. The **weight** is what a position counts for. A **settlement** brings
the accumulator up to now. A **period** is one slice of the schedule (a day, a week, an epoch).

## Contents

- [1. The five basic properties](#1-the-five-basic-properties)
  - [A position earns only from the moment it exists](#a-position-earns-only-from-the-moment-it-exists)
  - [Rewards are settled before a balance changes](#rewards-are-settled-before-a-balance-changes)
  - [Nobody moves another person's lock or clock by acting for them](#nobody-moves-another-persons-lock-or-clock-by-acting-for-them)
  - [Rewards are paid on the schedule: not early, not held back](#rewards-are-paid-on-the-schedule-not-early-not-held-back)
  - [One reward token that stops does not stop the others](#one-reward-token-that-stops-does-not-stop-the-others)
- [2. Who receives value that waits](#2-who-receives-value-that-waits)
  - [Two classes of claimants never share one budget word](#two-classes-of-claimants-never-share-one-budget-word)
  - [Value that waits belongs to those who earned it, not to those present when it is spent](#value-that-waits-belongs-to-those-who-earned-it-not-to-those-present-when-it-is-spent)
  - [Two cohorts fed from one stream draw only through their own accumulator](#two-cohorts-fed-from-one-stream-draw-only-through-their-own-accumulator)
  - [The rule for a member who settles late is written, bounded and shown](#the-rule-for-a-member-who-settles-late-is-written-bounded-and-shown)
  - [A reward is never credited where nobody can ever earn it](#a-reward-is-never-credited-where-nobody-can-ever-earn-it)
- [3. Settings, transfers and lists](#3-settings-transfers-and-lists)
  - [The settlement before a change of weight covers the empty case](#the-settlement-before-a-change-of-weight-covers-the-empty-case)
  - [A stored record carries its whole identity](#a-stored-record-carries-its-whole-identity)
  - [Every list and every divisor is bounded at both ends](#every-list-and-every-divisor-is-bounded-at-both-ends)
  - [No call walks a list that other people can lengthen](#no-call-walks-a-list-that-other-people-can-lengthen)
  - [A setting of the seller does not bind the buyer](#a-setting-of-the-seller-does-not-bind-the-buyer)
  - [What a token is cannot change in the block it is sold](#what-a-token-is-cannot-change-in-the-block-it-is-sold)
  - [Value already earned stays claimable when its asset leaves the list](#value-already-earned-stays-claimable-when-its-asset-leaves-the-list)
  - [What was earned is priced by the settings in force when it was earned](#what-was-earned-is-priced-by-the-settings-in-force-when-it-was-earned)
- [4. Schedules and views](#4-schedules-and-views)
  - [A schedule pays the same whatever the cadence of the calls](#a-schedule-pays-the-same-whatever-the-cadence-of-the-calls)
  - [A closed-form step gives the same result as the steps it replaces, a cap included](#a-closed-form-step-gives-the-same-result-as-the-steps-it-replaces-a-cap-included)
  - [A read makes the settlement its entry point would make](#a-read-makes-the-settlement-its-entry-point-would-make)
  - [A history that only its owner lengthens still fits in one transaction, or can be paged](#a-history-that-only-its-owner-lengthens-still-fits-in-one-transaction-or-can-be-paged)
  - [A parameter fixed by the first user cannot be chosen with borrowed value](#a-parameter-fixed-by-the-first-user-cannot-be-chosen-with-borrowed-value)
- [5. Edges, roundings and stored counters](#5-edges-roundings-and-stored-counters)
  - [The charge and the payment are rounded at the same grain](#the-charge-and-the-payment-are-rounded-at-the-same-grain)
  - [A rounding at an edge is safe for a falling rate AND for a rising one](#a-rounding-at-an-edge-is-safe-for-a-falling-rate-and-for-a-rising-one)
  - [A correction belongs to the history, not to the call](#a-correction-belongs-to-the-history-not-to-the-call)
  - [Corrections that stack over one stretch do not depend on where a claim is cut](#corrections-that-stack-over-one-stretch-do-not-depend-on-where-a-claim-is-cut)
  - [A reward that starts inside a period pays nothing for the time before its start](#a-reward-that-starts-inside-a-period-pays-nothing-for-the-time-before-its-start)
  - [The stored order of a position's changes is the order in which they happened](#the-stored-order-of-a-positions-changes-is-the-order-in-which-they-happened)

## 1. The five basic properties

### A position earns only from the moment it exists

**The property.** A new stake receives nothing of what was distributed before it.

**How it breaks.** The new position's mark starts at zero, or at a stored accumulator that was not brought up to now,
so it is paid a part of the past.

**How to test it.** Fund, let time pass, stake as a newcomer and claim in the same second: exactly zero. Compare each
payout with an independent model that integrates `rate * weight / total weight` second by second
(`test/kit/Reference.sol`). Invariant, with its coverage walk: everything paid over many periods stays within what was
deposited.

**Only with.** `rewards`

**Raised by.** The section's lists.

### Rewards are settled before a balance changes

**The property.** Every change of a weight, and of the total, happens after everything earned at the old weight was
accounted for.

**How it breaks.** `withdraw` lowers the balance and then updates the rewards, so the past is paid at the new balance.
Or one of the entry points that change the weight (a transfer of the receipt token, a slash, a boost, an
administrator's correction) forgets the settlement that the others make.

**How to test it.** List every entry point that writes a weight or the total. For each one, compare from one snapshot
"claim, then change" with "change, then claim": the sum of the payouts is equal within the rounding of one more call,
in the direction you document.

**Only with.** `rewards`

**Raised by.** The section's lists.

### Nobody moves another person's lock or clock by acting for them

**The property.** An unlock time, a cooldown or a claim clock is changed only by its owner, or by an action its owner
allowed.

**How it breaks.** `stakeFor(user, 1)` extends the lock of `user` to a full term, or restarts the cooldown, and a
stranger repeats it every day for one unit. The same happens through a transfer of a receipt token that averages the
holding time of the receiver. A choice that is made once is spent the same way: `open(to, 1 unit, referrer)` for an account that
has no position yet names the stranger as its referrer for good.

**How to test it.** As a stranger, call every entry point that takes an account other than the caller, with the
smallest amount. Assert that every clock and every first choice of the account is unchanged, and that its owner's exit lands at the same
second as in the control without the stranger.

**Raised by.** The section's lists.

### Rewards are paid on the schedule: not early, not held back

**The property.** At every second, what can be claimed is what the schedule released, no more and no less.

**How it breaks.**
- A deposit that arrives late in a period is spread over the whole period and is claimable at once.
- A funding call restarts the period and spreads what was already due over a new one, so a stranger who adds one unit
  every day delays everybody.
- The end of the schedule is not a bound, and the rate goes on after the budget is gone.

**How to test it.** Claim one second before, at, and one second after every boundary, and compare with the model. Run
the schedule with and without a stranger who funds the smallest amount at every second allowed: the honest stakers'
payouts are equal within the documented rounding.

**Only with.** `rewards`

**Raised by.** The section's lists.

### One reward token that stops does not stop the others

**The property.** A claim of asset A succeeds while asset B is paused, blocklists the claimer or reverts.

**How it breaks.** The claim loops over every reward asset and pushes each one, so the first asset that refuses
reverts the whole call. When the exit runs the same loop, the principal is held as well.
**A design that removes it.** The caller names the assets to claim, and a full exit that names none returns the
principal and pays no reward.

**How to test it.** Freeze one reward asset (`test/kit/HostileTokens.sol`) and claim the others: the payouts equal the
control. Then exit completely: the principal leaves. Unfreeze the asset, and assert what the documents say about the
part that waited: it is still claimable, or it was given up by the exit.

**Only with.** `rewards`

**Raised by.** The section's lists.

## 2. Who receives value that waits

### Two classes of claimants never share one budget word

**The property.** What one class of claimants paid into a shared figure is spent only under that class's rule.

**How it breaks.** Two kinds of positions (locked and unlocked stakers, two fee tiers) feed one word of the pool (a
carry, a reserve, an amount not yet routed), and only one class's rule spends it. A remainder that one class left
there is paid out under the other class's share.
**A design that removes it.** Use one word per class, or a payment rule that credits by origin. For every shared word,
write down who feeds it and whose rule empties it.

**How to test it.** From one snapshot run two worlds that differ only in where one class's contribution goes. Assert
that the credit of the other class is identical in both.

**Raised by.** No single firm cited.

### Value that waits belongs to those who earned it, not to those present when it is spent

**The property.** A reserve that is booked now and spent later is credited to the holders of the moment it was earned.

**How it breaks.** Fees are booked into a reserve because a condition for using them is not met yet (a compounding
step that cannot run, a threshold). When the reserve is released, it is credited per unit held AT THE RELEASE.
Somebody enters after the booking, collects at the release and leaves. "Settle before the weights change" does not
protect against this, because the reserve was not distributable at the entry. Paying the reserve out at every touch is
no remedy: it hands the reserve to whoever touches first after each event.
**A design that removes it.** Assign each part at the moment it is earned (an accumulator raised when the value enters
the reserve), or split the slice at the booking and let only the owner's own part wait. If you choose to pay a bonus
to whoever is present, declare it. Who triggers a permissionless touch may change the FORM of a person's part (an
asset or a position), never who receives it or how much. When one spend draws on two parties' budgets, bound each
charge on both sides: a proportional charge that is floored for one party, with "the rest" for the other, takes one
unit too much from the other, and a silent fallback then switches the feature off.

**How to test it.** From one snapshot run two lives. In one, a large position enters between the booking and the spend
and leaves after it. Assert that the credit of the people who were there before equals the control within the spend's
own rounding, and that the spend itself is the same in both runs.

**Raised by.** No single firm cited.

### Two cohorts fed from one stream draw only through their own accumulator

**The property.** When one stream of fees is divided between two classes of positions and both parts sit in the same
balance, each class draws exactly its own part.

**How it breaks.** One class is paid gross and the other net of a cut, each with its own accumulator. A position is
priced against the accumulator of the wrong class, or a new position's mark starts at the other class's accumulator,
and it takes value of the other class.

**How to test it.** Create positions of both classes with prime sizes. Draw in both orders. Assert that every draw
equals `weight * (accumulator now - mark)` of its own class, that the sum of each class stays within its part, and
that a position opened after the fees accrued draws nothing of them.

**Only with.** `rewards`

**Raised by.** No single firm cited.

### The rule for a member who settles late is written, bounded and shown

**The property.** In a shared position, what a late member's unsettled credit earns goes where the documents say, and
the views report exactly that.

**How it breaks.** Members share fees by an accumulator over BOOKED units. A member's compounded credit joins its
booked units only when that member settles. Until then the credit earns, and its yield is spread over all members by
booked units. The late member's loss is the others' gain, by nobody's decision.
**A design that removes it.** Give each member a position of its own, so that compounded value counts at once.

**How to test it.** Run two members over many harvests, one that settles at every harvest and one that never does.
Compare both with a model of the shared position (what each is owed, the sum within its bound, conservation) and with
a control in which both settle at every harvest. Assert that the difference is a loss of the late member alone, that
it stays inside the documented bound, and that no member can push its own difference onto the others in its favour.
Assert that the view reports the booked-only figure when that is the rule.

**Raised by.** This skill.

### A reward is never credited where nobody can ever earn it

**The property.** Either a credit to a pool that nobody can join is refused whole, or every credit waits and is paid
to the first people who can earn it, and any case in which it never is, is declared.

**How it breaks.** A pool accepts funding in every state. It has no staker and every way into it is closed. The
depositor's money is neither paid out nor returned. The refusal is a bug too when some paths reach it and others do
not: a direct deposit is refused, while a fee split into the same pool is accepted.

**How to test it.** Send a credit from every source (a deposit, a fee split, an automatic payment) into a pool where
nobody is staked. If your rule is "it waits", assert that the whole credit is in the reserve, then stake and assert
that the first stakers are paid it against the model. If your rule is "refused", assert that every source is refused
and nothing moved. State in `audit/WHY.md` what happens to a pool whose every way in is closed for good.

**Only with.** `rewards`

**Raised by.** This skill.

## 3. Settings, transfers and lists

### The settlement before a change of weight covers the empty case

**The property.** The first person who joins an empty pool receives nothing that was earned before they joined.

**How it breaks.** The settlement returns early when the total weight is zero and leaves value unaccounted. The first
join raises the weight, and the next settlement pays that value under the weights after the join.

**How to test it.** Empty the pool, let value arrive, join, and claim in the same second: zero, or exactly what the
documents promise to a first joiner. Repeat with a pool that has never had a staker, with one whose last staker left
in the same block, and with two pools of which only one is empty.

**Only with.** `rewards`

**Raised by.** No single firm cited.

### A stored record carries its whole identity

**The property.** A record written by one call and completed by a later one names everything it belongs to: the asset,
the pool, the position, and the version of the thing it refers to.

**How it breaks.** The record is keyed on a part of its identity and the rest is taken from what a later caller names.
The later call reads, or debits, the record of another pool or another asset.

**How to test it.** Create two records that differ only in the part that is not in the key (the same user with two
assets, or two pools). Complete each one while naming the other's part. Assert the typed refusal, and that neither
record moved.

**Raised by.** No single firm cited.

### Every list and every divisor is bounded at both ends

**The property.** No list attached to a position can be lengthened by a third party, and no cohort can shrink to a
residue that breaks the arithmetic.

**How it breaks.**
- A stranger appends to the list of a position (rewards sent to it, delegations, small deposits on its behalf) until
  the owner's exit costs more gas than a transaction may use.
- A partial exit leaves a total weight of one unit. The accumulator, which divides by that total, grows until it
  passes the width of its storage word.

**How to test it.** Append 300 entries to one position as a stranger and compare the gas and the payout of its exit
with an untouched control. Exit partially down to the smallest residue the contract admits, hold it alone for hours
while rewards arrive, and assert that nothing overflows and that the next staker is paid according to the model.

**Raised by.** No single firm cited.

### No call walks a list that other people can lengthen

**The property.** The cost of every call depends only on what its caller names, never on how much strangers have
added.

**How it breaks.** A claim walks records written once per press of a permissionless entry point, or configurations
that point at each other. Somebody else chooses the length, and at some length the call does not fit in a transaction
any more. The value behind it is then held.
**A design that removes it.** Remove the list (an accumulator needs none), bound it at the write, or let the caller
page the walk and prove that the parts add up to the whole. Never erase a grown list in one call.

**How to test it.** Grow every list a stranger can grow, and measure each call at two lengths with
`test/kit/GasMeter.sol`. The two costs are equal, or the walk can be paged by the caller and the parts sum to the
single walk.

**Only with.** `loop`

**Raised by.** No single firm cited.

### A setting of the seller does not bind the buyer

**The property.** After a position token is transferred, no permission or payee that the previous holder set is in
force, unless the buyer could see it and accept it.

**How it breaks.** The settings are stored by position id: a helper who may claim for a fee, an operator, a payee. The
seller names itself, sells, and uses the setting against the buyer.

**How to test it.** Set every per-position setting, transfer the token, then act as the old holder and as the address
the setting names. Each action is refused, and the new holder reads the default values.

**Raised by.** No single firm cited.

### What a token is cannot change in the block it is sold

**The property.** A buyer holds the position as it read it: no setting, freeze or mint made immediately before the
sale changes it unseen.

**How it breaks.** Some settings belong to the holder and are NOT cleared by a transfer (a fee rule, a public claim
with a fee for the caller, a freeze that fixes them for ever). In one block the seller opens the claim to everybody,
sets the fee to its maximum, freezes it and sells. For the life of the position the seller collects that fee as a
stranger. A buyer on an ordinary marketplace cannot read the position inside the transaction of its purchase. The mint
is a setting too: the settings are made on a position that has no token yet, then the token is minted and sold.
**A design that removes it.** Every change of what the token is (each setting, the freeze, the mint) starts the same
transfer cooldown that a withdrawal of principal starts. Or a transfer clears every setting that pays a third party.

**How to test it.** From one snapshot make the setting, the freeze and the sale in one block, with the token minted
before the settings and with the token minted after them. Then press the public claim as the seller over several
periods. Assert that the transfer was refused in that block, or that the seller is paid nothing. Control: the same
sale after the cooldown lands with the settings the buyer reads. Assert that each setting starts the cooldown and that
the mint does on every route. Assert that the calls that must not start it do not.

**Raised by.** This skill.

### Value already earned stays claimable when its asset leaves the list

**The property.** Removing an asset from a list of rewards never strands what was earned in it.

**How it breaks.** Balances are banked per position and asset, and `claim` or `exit` walks only the CURRENT list.
After the removal nobody can reach the banked amount.

**How to test it.** Earn in an asset, remove it from the list, close the position while naming another asset, and
claim the removed one: the banked amount is paid.

**Only with.** `rewards`

**Raised by.** No single firm cited.

### What was earned is priced by the settings in force when it was earned

**The property.** A change of a tax, a weight factor or a split does not reprice what has already accrued.

**How it breaks.** The setting is read when a position settles, not when the value accrued. The owner raises the tax
just before a large claim.

**How to test it.** Accrue, change the setting, settle, and compare with the same accrual settled before the change.
If your design prices uncollected value by the live setting, write it down as a trust assumption, bound the setting,
and test that an amount already settled never moves.

**Only with.** `rewards`

**Raised by.** No single firm cited.

## 4. Schedules and views

### A schedule pays the same whatever the cadence of the calls

**The property.** What a staker is paid does not depend on when OTHER people touch the pool.

**How it breaks.** The schedule is caught up lazily at the next touch, and the catch-up settles a part of a period
against a full period's slice. An entry point that rotates the period at every touch makes the difference larger.

**How to test it.** Run the same deposits and stakes under two cadences, one touch a period and one touch a minute.
Every staker's total is equal within the documented rounding.

**Only with.** `rewards`

**Raised by.** No single firm cited.

### A closed-form step gives the same result as the steps it replaces, a cap included

**The property.** Catching up N periods in one step pays exactly what N steps would have paid.

**How it breaks.** A decaying rate is stepped by a formula (`rate * (3/4)^n`). The formula is exact only while the
rate was never capped. Once a cap held the rate down in one period, the formula decays from the cap, while the
step-by-step rule would cut a new slice from what is left. A pool that nobody touched then pays less than one that was
touched at every period.

**How to test it.** Run the same pool twice, touched at every boundary and touched once after N boundaries, above the
cap and below it. Every payout is equal.

**Only with.** `rewards`

**Raised by.** No single firm cited.

### A read makes the settlement its entry point would make

**The property.** A quote answers from the state in which the call would run.

**How it breaks.** The exit settles the pool now. The quote reads the pool as it was settled up to a minute ago,
because it copies a cadence that only the other entry points follow. The quote is then low by what the settlement
would add, and when the counter is stored in rounded steps, by one whole step more than the documents say.

**How to test it.** Read the quote at every offset inside the wait after a settlement, then make the call from the
same state, and compare to the unit. Repeat with a counter grown so large that its stored form moves in steps. The
control is the same pair after the wait has passed.

**Raised by.** No single firm cited.

### A history that only its owner lengthens still fits in one transaction, or can be paged

**The property.** The number of changes that one claim must read cannot grow past what a transaction can pay for, and
the documents say who can make it grow.

**How it breaks.** A claim reads every change of a stake since its last mark. It can be cut in parts by period, and
never inside one. Only the owner adds changes, so the owner harms only itself, until the owner is a pooling contract
that stakes for thousands of people and lets anybody trigger an addition.

**How to test it.** Count how many changes one period can hold before the claim passes the gas limit of a transaction,
with `test/kit/GasMeter.sol`. State that number for integrators. If your own app is the pooling contract, bound how
often a stranger can trigger an addition.

**Only with.** `rewards`

**Raised by.** No single firm cited.

### A parameter fixed by the first user cannot be chosen with borrowed value

**The property.** A precision, a scale or a floor that is fixed once for an era, a pool or an epoch comes from a value
that the first user cannot raise for the length of one call.

**How it breaks.** The parameter is computed from a live read of a token (its total supply, a balance). The first user
makes the first action inside a flash mint of that token (ERC-3156; OpenZeppelin's `ERC20FlashMint` gives one to any
token, with no fee) or inside a flash loan. The read is then whatever the user made it, and it binds everybody until
the era ends: for example, an entry floor so high that small holders are shut out.
**A design that removes it.** Use a declared constant, or a value the user has to hold for the whole era, or make the
floor independent of the parameter. Otherwise state who chooses it.

**How to test it.** Use a token that can be flash-minted. Make the first action of an era inside a flash mint, and
make the same first action without one, from one snapshot. In both worlds a small holder's deposit of the documented
minimum lands.

**Raised by.** This skill.

## 5. Edges, roundings and stored counters

This part is for schedules paid in pieces, each piece at its own rate, over a counter that is read at the edges
between the pieces. Two habits serve the whole part. First, size every effect in TIME and not in units: where the
counter advances by `elapsed * scale / total`, one unit of it is worth `total / scale` seconds of the whole emission,
so it is dust for a small total and may be hours for the largest total the contract accepts. A cap on one position is
not a cap on their sum. Second, compute "paid is at most charged" with the charge taken in two independent ways: from
the rates, and from the movement of the reserve.

### The charge and the payment are rounded at the same grain

**The property.** What is paid over any stretch is at most what the reserve was charged for it.

**How it breaks.**
- The budget is charged per window by `floor(rate * length)`, and the payment floors the sum over the windows once.
  The fractions that the charge dropped add up, in the payment, to whole units that nobody was charged for: up to one
  unit for each window that does not end on a whole unit.
- A weight and the total are floored separately in a coarser unit. Two holders whose raw amounts differ by less than
  one unit weigh the same, and one is paid above its raw share at the cost of the other.

**A design that removes it.** Round both at the same grain, or round the payment against the claimant: the total up,
each weight down. Otherwise state the bound.

**How to test it.** Open windows that end off a whole unit, make one claim at the end, and compare what was paid with
the movement of the reserve. Create two positions whose raw weights differ by less than one unit of the coarser space,
and compare each with its exact raw share.

**Only with.** `rewards`

**Raised by.** No single firm cited.

### A rounding at an edge is safe for a falling rate AND for a rising one

**The property.** A counter unit whose side of an edge cannot be told from the stored values is paid at the LOWEST
rate it can belong to.

**How it breaks.** The counter at an inner edge is read rounded DOWN. That moves units from the earlier piece to the
later one. While rates only fall, the later piece pays less and the rounding favours the reserve. When the later piece
pays MORE (a top-up, a cap that lifts, a new period cut from a larger reserve, a rate that ended and starts again from
zero), the same units are paid at the dearer rate, and the claimants together receive more than was charged. The suite
misses it because every test funds once and watches the rate fall. A cap on each payment keeps the pool solvent, and
the last claimant then carries the excess.

**How to test it.** One claim spans at least two pieces with the rate RISING at the inner edge: fund a live pool
again, then let nobody touch it across two boundaries. Use a total large enough for the edge to round. Assert `paid <=
charged` with the charge computed in two ways. The honest control in the same body is the same life with the rate
falling at that edge. Sweep the seconds of the settlements around the edge, the total up to the largest the contract
accepts, and the value of the counter (a tiny position alone for a long time makes it large, and a counter stored as a
float moves in steps that grow with its value). Look as well for the counter's own floor: each settlement drops a
fraction of a unit, so a caller who settles more often than one unit lasts can stop the counter.
**When you fix it.** Adding a margin at the rising edge can overshoot and pay too much elsewhere, because a counter
that stands still across the edge drags the later edges up with it. A raised edge stops at the first later edge whose
piece pays no more than the piece before the rise. Check the edge BETWEEN two windows for the same shape. Try each
candidate against random lives with a bound per piece, then build it on a copy and attack it there: a model can call a
fix safe and miss the corner. Let people who did not write the fix attack it, one of them reading it line by line.

**Only with.** `rewards`

**Raised by.** This skill.

### A correction belongs to the history, not to the call

**The property.** A claim cut into parts pays what one claim pays, to the rounding of the extra calls.

**How it breaks.** A payment is summed over a stretch of history and corrected at an edge by a term sized from the
whole edge. When a claim covers only a part of the stretch that the correction belongs to, because it stops inside it
or starts inside it, each claim that touches the stretch takes the whole correction again. The parts are then paid
less than one claim. A claim that stops inside the stretch can be paid nothing and still move its mark past what it
earned there.
**A design that removes it.** Each claim takes only the part of the correction that lies inside its own span, from its
mark to its stop.

**How to test it.** Build a rising edge whose stored counter can hide a stretch (a counter grown large). Compare one
claim across it with the same claim cut in two, with the cut inside the hidden stretch, seconds after the boundary.
The parts sum to the single claim, and no part moves a mark past what it paid.

**Only with.** `rewards`

**Raised by.** This skill.

### Corrections that stack over one stretch do not depend on where a claim is cut

**The property.** Every counter unit has one rate that depends on that unit alone, so nothing is negative and nothing
changes with the number of claims.

**How it breaks.** Several edges hold the same stored value, or lie inside one rounding step of each other, and the
rate changes at more than one of them. Each edge takes its correction over the same stretch, and the total of a claim
is clipped at zero once. A claim cut inside the stack loses its negative total at the clip, and the next claim does
not take the earlier corrections any more. The parts are paid MORE than one claim.
**A design that removes it.** Pay each unit the lowest rate of the periods it can lie in. Or take the correction of a
stack once. Or carry a part's negative total to the next claim. Otherwise state the bound.

**How to test it.** Hold a large counter still (all positions of one pool under the minimum while another pool moves
the shared clock), let the rate rise at several boundaries, add stake just before one of them, and compare one claim
with the claim cut at that boundary.

**Only with.** `rewards`

**Raised by.** This skill.

### A reward that starts inside a period pays nothing for the time before its start

**The property.** The point at which a rate starts from nothing is a floor for the whole of the rest of the walk, in
its own period and in every later one.

**How it breaks.** The start point is read with its margin inside its own period, and the boundary that closes that
period is stored rounded down. When the counter moved less than that rounding between the point and the boundary, the
stored boundary lies UNDER the point. The walk of the next period starts at the stored boundary and pays the stretch
between the two at the next period's rate. The counter crossed that stretch before the reward existed, and nobody was
charged for it.

**How to test it.** Grow a counter under a tiny position so that one step of it lasts long, then open a large
position. Deposit a reward one second before a period boundary. Claim after the boundary, in one claim and in two.
Each pays at most what the schedule charged, and a claim that stops under the start point keeps that point as its
mark, so that the second claim starts there.

**Only with.** `rewards`

**Raised by.** This skill.

### The stored order of a position's changes is the order in which they happened

**The property.** Over a rounded step of the counter that holds two changes of a position, the position is paid at
most what its LOWEST weight in that step earns.

**How it breaks.** The history of a weight is kept as lines ("from this counter value on, this weight"). A line that
raises the weight is rounded up and a line that lowers it is rounded down, so that each line alone is safe. When a
raise and then a reduction fall inside one step, the start of the second line lands before the start of the first. A
walk that keeps the starts in order moves the second start up to the first one. The weight held BEFORE both changes
then covers the counter up to that point, although the position held less after the second change: it is paid for
weight it had taken out.

**How to test it.** Grow a counter until one step of it lasts longer than the wait a position must keep between two
changes. Add, then exit partially to less than before the addition, both inside one step. Assert that the position is
paid over that step at most what its lowest weight there earns. The control is the same life with the two changes in
different steps.

**Only with.** `rewards`

**Raised by.** This skill.
