# Denial of service and griefing

**What this file is for:** the bug classes of a call that cannot land: work that grows, a payee or a token that
refuses, a limit a stranger fills, a failed call taken as an answer, and what the coming gas rules do to each.
**Open next:** [../../forks/forkproof-rules.md](../../forks/forkproof-rules.md) (the rules for gas and failed calls),
then [16-external-calls-and-payments.md](16-external-calls-and-payments.md).

**Applies when:** always. Every contract has at least one exit that must work, and most make a call that can fail.

## Contents

- [Work and waits that others control](#work-and-waits-that-others-control)
  - [No path walks a list that others can grow](#no-path-walks-a-list-that-others-can-grow)
  - [One recipient that refuses holds nobody else](#one-recipient-that-refuses-holds-nobody-else)
  - [A stranger's dust does not make a user's call revert](#a-strangers-dust-does-not-make-a-users-call-revert)
  - [No rule rests on the contract's own native balance being an exact number](#no-rule-rests-on-the-contracts-own-native-balance-being-an-exact-number)
  - [No queue or quota can be filled by a stranger](#no-queue-or-quota-can-be-filled-by-a-stranger)
  - [Nobody else can restart a user's wait](#nobody-else-can-restart-a-users-wait)
  - [A rule that refuses cannot be set off by a stranger](#a-rule-that-refuses-cannot-be-set-off-by-a-stranger)
- [Exits that always work](#exits-that-always-work)
  - [Every position can be closed from every state it can reach](#every-position-can-be-closed-from-every-state-it-can-reach)
  - [A third-party payee inside an exit cannot stop the exit](#a-third-party-payee-inside-an-exit-cannot-stop-the-exit)
  - [An exit's work is bounded by what is owed now, not by history](#an-exits-work-is-bounded-by-what-is-owed-now-not-by-history)
  - [The largest legal call fits in one transaction](#the-largest-legal-call-fits-in-one-transaction)
  - [A step that promises not to revert makes every read tolerantly](#a-step-that-promises-not-to-revert-makes-every-read-tolerantly)
  - [A read copies a bounded part of the answer](#a-read-copies-a-bounded-part-of-the-answer)
- [Limits of the venue you build on](#limits-of-the-venue-you-build-on)
  - [A limit of the host cannot be filled cheaply by a stranger where you need it](#a-limit-of-the-host-cannot-be-filled-cheaply-by-a-stranger-where-you-need-it)
  - [A share of a scarce place is not granted for money that can leave again](#a-share-of-a-scarce-place-is-not-granted-for-money-that-can-leave-again)
  - [A second holding follows its schedule, not the growth of the first](#a-second-holding-follows-its-schedule-not-the-growth-of-the-first)
  - [A bound of the venue's own arithmetic is out of reach of a real actor](#a-bound-of-the-venues-own-arithmetic-is-out-of-reach-of-a-real-actor)
  - [A plug-in cannot leave the host's books different from its balance](#a-plug-in-cannot-leave-the-hosts-books-different-from-its-balance)
- [Failed calls and gas](#failed-calls-and-gas)
  - [No branch depends on gas](#no-branch-depends-on-gas)
  - [Whoever sends the transaction can make any tolerated call fail](#whoever-sends-the-transaction-can-make-any-tolerated-call-fail)
  - [A failure branch only leaves things as they were](#a-failure-branch-only-leaves-things-as-they-were)
  - [Decide before the call instead of catching after it](#decide-before-the-call-instead-of-catching-after-it)
  - [A decision before a call includes the callee's numeric limits](#a-decision-before-a-call-includes-the-callees-numeric-limits)
  - [A plug-in call that is allowed to fail cannot be starved by the caller](#a-plug-in-call-that-is-allowed-to-fail-cannot-be-starved-by-the-caller)
  - [A side effect that is due is not skipped by a small gas budget](#a-side-effect-that-is-due-is-not-skipped-by-a-small-gas-budget)
  - [New storage written after foreign code has run can still be paid for](#new-storage-written-after-foreign-code-has-run-can-still-be-paid-for)
  - [No promise rests on the gas a callee leaves behind](#no-promise-rests-on-the-gas-a-callee-leaves-behind)
- [Reads, facts and records](#reads-facts-and-records)
  - [A price is never computed from a read that was not answered](#a-price-is-never-computed-from-a-read-that-was-not-answered)
  - [A fact learned from a probe cannot be fixed wrongly by a stranger](#a-fact-learned-from-a-probe-cannot-be-fixed-wrongly-by-a-stranger)
  - [A read about a fresh asset uses the fact the entry point will use](#a-read-about-a-fresh-asset-uses-the-fact-the-entry-point-will-use)
  - [A dead record is removed when others would keep paying for it](#a-dead-record-is-removed-when-others-would-keep-paying-for-it)
  - [A view does not subtract against a record that was deleted or restarted](#a-view-does-not-subtract-against-a-record-that-was-deleted-or-restarted)

**The section's lists.** QuillShield (`plugins/dos-griefing-analysis`, `references/dos-patterns.md` and
`gas-griefing-vectors.md`); Cyfrin (`SOL-AM-DOSA-1` to `6`, `SOL-AM-GA-1` and `2`, `SOL-AM-FrA-3`, `SOL-Basics-AL-9`
to `12`, `SOL-EC-6`, `7` and `9`, `SOL-Heuristics-5`); Pashov (`boundary-agent.md`). Repositories and licences are in
[ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "This skill": the class was added here, and no
firm's checklist is cited for it. "No single firm cited": the class sits in the area of the lists above, and no firm
is named for this exact shape.

**The rule of every fix in this file: a fix is never a gas figure.** No gas cap on a call, no stipend, no `gasleft()`
threshold. A figure is right for one price list, a fork changes the price list, and a contract that cannot be changed
keeps the figure. Liveness comes from structure:

- do not call code a third party chose on somebody else's exit;
- credit a balance that the payee withdraws in a call of its own;
- decide from state, before the call, whether to make it;
- let a call that fails revert the whole transaction, and list by name the few places where the contract goes on.

**The facts about gas used below** are in [../../forks/glamsterdam.md](../../forks/glamsterdam.md) with their sources
and dates. EIP-8037 and EIP-8038 are scheduled for Glamsterdam (status Last Call); EIP-7825, the cap of 2^24 on a
transaction's execution gas, is Final; EIP-8141, frame transactions, is scheduled for Hegotá and its text is a Draft.

## Work and waits that others control

### No path walks a list that others can grow

**The property.** The work of an entry point is bounded by what its caller names or owns, never by how many records
other people have created.

**How it breaks.**
- `distribute()` pays every depositor in one loop. A stranger opens thousands of tiny deposits, and the call no longer
  fits in a transaction.
- A user's list of positions can be extended by others ("deposit for"), and the user's exit walks it.
- Storage that anyone can add to at a small cost makes every later reader pay for it.

**A design that removes it.** Keep running totals and let each user settle its own share; let the caller name the
items and the pages.

**How to test it.** Measure each entry point that loops at two lengths and state the cost per item
([../../testing/gas-and-size.md](../../testing/gas-and-size.md)). Fill every bounded list to its maximum and assert
that the call stays under the cap of one transaction, in an isolated test (`/// forge-config: default.isolate = true`):
in a test that is not isolated the list's slots are already warm, and a list four times too long still seems to fit. Then let a stranger create many records and assert that the
honest user's call costs what the control cost.

**Only with.** `loop`

**Raised by.** The section's lists.

### One recipient that refuses holds nobody else

**The property.** A payment to several parties, or a batch over several users, goes on for the others when one of them
cannot be paid.

**How it breaks.** A contract with no `receive()` is one of ten payees of a distribution, and nobody is ever paid. A
user on a token's blocklist is liquidated in a batch, and the batch reverts.
**A design that removes it.** Credit each payee a balance and let each one withdraw.

**How to test it.** Put a refusing receiver of `test/kit/HostileActors.sol` at the first, a middle and the last place
of every batch and every split. Assert that the others receive exactly what the control pays them, and that the
refused amount is still owed to its payee. Control: ten receivers that accept.

**Raised by.** The section's lists.

### A stranger's dust does not make a user's call revert

**The property.** A small donation, deposit or repayment made just before a user's transaction does not change whether
that transaction lands.

**How it breaks.** A user repays its exact debt; a stranger repays one unit first, and the subtraction underflows. A
function requires that a balance is exactly zero, or exactly the expected amount, and a stranger sends one unit.

**How to test it.** For every entry point, find the strict comparisons (`==`, an exact subtraction) on numbers a
stranger can move. Have the stranger move each by one unit in front of the user's call, and assert that the call lands
with the documented result (for example, "repays what is owed, at most the amount named"). Control: no stranger.

**Raised by.** The section's lists.

### No rule rests on the contract's own native balance being an exact number

**The property.** The books say what the contract owes and owns in the native coin. `address(this).balance` may be
higher at any time, and nothing breaks when it is.

**How it breaks.** The coin can reach an address without any of its code running, so a missing `receive()` does not
keep it out. `require(address(this).balance == totalDeposits)` then fails for ever.

**How to test it.** `vm.deal` one wei on top of the contract's balance, then run every entry point. Assert the same
results as the control, and that the extra wei is credited to nobody.

**Proved by.** `BAL-1`

**Raised by.** The section's lists.

### No queue or quota can be filled by a stranger

**The property.** When a process handles items in order, or has a limited number of places, a stranger cannot fill the
places or put items in front that cost others time or gas.

**How it breaks.** A withdrawal queue handles ten requests per call in order, and a stranger files a thousand requests
of one unit. A pool allows a hundred positions, and one address opens them all with dust.
**A design that removes it.** Let each item be processed on its own by the party it belongs to, and put a limit on a
list only where the person who fills the list is the person who suffers from it.

**How to test it.** Fill the queue or the quota from a stranger at the lowest price the contract accepts, and measure
that price. Assert that an honest user's request is served within the same time as in the control.

**Raised by.** The section's lists.

### Nobody else can restart a user's wait

**The property.** A waiting time that protects a user, or limits a user, starts again only through that user's own
action.

**How it breaks.** The wait between two claims is measured from the last claim of the POSITION, and a bot that claims
for the position writes the same clock. Whoever can make the bot's condition true at will (a new reward token the
position has never settled) keeps the owner's own entry points shut, one wait after another. The same happens when
anyone may "deposit for" a user and each deposit restarts the withdrawal delay.

**How to test it.** Let the helper, or a stranger, act as often as its own condition allows, and send the owner's call
right after each action. Assert which of the owner's entry points land during the wait, and that the owner can
withdraw the helper's permission from inside it. Control: no helper.

**Raised by.** No single firm cited.

### A rule that refuses cannot be set off by a stranger

**The property.** A check that reverts when something is left over, or could not be returned, ignores what strangers
put there.

**How it breaks.** A router ends every call by sending its whole native balance back to the caller, and reverts when
the caller cannot receive it. A caller contract without `receive()` works for months, until a stranger leaves one wei
on the router.
**A design that removes it.** Return only what THIS call brought in, or fail only when the amount to return is more
than what strangers left.

**How to test it.** A caller that refuses the coin, once with a clean router (the control: it lands) and once after a
stranger left one wei. Assert that both land.

**Raised by.** No single firm cited.

## Exits that always work

### Every position can be closed from every state it can reach

**The property.** For every reachable state of a position there is a call its owner can make that closes it.

**How it breaks.** A remainder is worth less than one payable unit, and "nothing to pay" is an error, so the record
can never be closed. Or a position enters a state (frozen, half liquidated, matured) in which every exit checks for
another state.

**How to test it.** End every invariant campaign with an `afterInvariant` that tries to close every open position and
asserts that each one closes, by a pure entry in the books when nothing can be paid. A coverage walk proves that the
campaign reaches the unusual states. Control: a position closed right after it was opened.

**Raised by.** No single firm cited.

### A third-party payee inside an exit cannot stop the exit

**The property.** When somebody other than the position's owner chose a payee (a referrer, a fee receiver, a bot) and
that payee is paid inside the owner's exit, the exit lands whatever the payee's code does.

**How it breaks.** "Best effort" is written as `try`/`catch` around a push. A payee that REFUSES is handled. A payee
that BURNS all the gas it is given is not: the exit is left with too little to finish.
**A design that removes it.** Pay without running the payee's code: a credit in a balance it withdraws, or the wrapped
coin instead of the native one. Never fix it with a gas figure. A payee the caller chose for itself is another matter:
its refusal, or its appetite for gas, is the caller's own choice.

**How to test it.** On every exit that pays a third party, run a refusing payee and a gas-burning payee of
`test/kit/HostileActors.sol`. Assert that the owner receives what the control pays (a payee that is a plain address),
and that the payee's part is owed to it.

**Raised by.** No single firm cited.

### An exit's work is bounded by what is owed now, not by history

**The property.** An exit walks only the records that still owe something, and a cheap way out exists that walks
nothing.

**How it breaks.** The exit walks every reward token ever listed, or every checkpoint ever written. The list is cheap
for a third party to make longer, or simply grows with the years, and one day the exit does not fit in a transaction.

**How to test it.** Drive the list and the history to their maximum, then run the exit and the way out that claims
nothing. Assert that both fit under the cap of one transaction. Control: the same exits on a young position, with the
cost per item of history stated.

**Raised by.** No single firm cited.

### The largest legal call fits in one transaction

**The property.** Every list a caller must name in full fits in one transaction at its largest allowed size, or
splitting the call loses nothing.

**How it breaks.** A redemption pays a share of each collateral the caller NAMES. The user must name all sixty to be
paid all of its share, and sixty do not fit under the cap on one transaction's execution gas (2^24, EIP-7825).
Splitting the redemption into parts forfeits what each part did not name. When splitting loses nothing, the limit is
only something to document; when it loses value, it is a finding.

**How to test it.** Measure each entry point's largest legal call as a transaction of its own, with cold accounts and
slots, on an engine that runs the fork's rules, and compare its REGULAR gas with 2^24
([../../testing/gas-and-size.md](../../testing/gas-and-size.md)). A reading taken inside a test that makes several
calls in one transaction is too low, because the storage is already warm. Control: the same call with one item, which
gives the cost of each further item.

**Raised by.** No single firm cited.

### A step that promises not to revert makes every read tolerantly

**The property.** Code that promises "nothing in here can stop the outer operation" treats EVERY read of a third
party's state as one that may fail.

**How it breaks.** The step wraps its transfer and its swap and then calls a plain `token.balanceOf(address(this))`.
One token whose view reverts for this caller is the whole denial of service.

**How to test it.** List each external read inside the step. For each, a token whose view reverts for your contract
only. Assert that the outer operation lands with the step skipped and its amount still booked. Control: the honest
token, where the step runs.

**Raised by.** No single firm cited.

### A read copies a bounded part of the answer

**The property.** A call to a contract you do not control copies at most the bytes you need, whatever the size of the
answer.

**How it breaks.** `(bool ok, bytes memory data) = token.staticcall(...)` copies the whole answer. A callee returns a
very large one, and copying it costs the caller its gas. Several such reads in one call pay for memory growth on their
sum, and that cost is quadratic (EIP-7923, linear memory, is declined for Glamsterdam: it stays quadratic).

```solidity
bytes memory cd = abi.encodeCall(IERC20.balanceOf, (who));
uint256 value;
bool ok;
assembly ("memory-safe") {
    ok := staticcall(gas(), token, add(cd, 0x20), mload(cd), 0x00, 0x20) // copies one word at most
    ok := and(ok, gt(returndatasize(), 0x1f))
    value := mload(0x00)
}
```

For an answer of several words, copy a fixed size of that many words. The `gas()` here forwards everything and is no
gas figure.

**How to test it.** A callee that answers exactly 32 bytes, more, 31 and none: assert the same value for the first two
and "no answer" for the last two. Then N reads of a very long answer, with the cost held to a line in N, measured
against the control of N short answers.

**Raised by.** No single firm cited (the section's lists name return-data bombs).

## Limits of the venue you build on

### A limit of the host cannot be filled cheaply by a stranger where you need it

**The property.** Where the protocol depends on a first-come limit of another protocol, a stranger cannot use the
limit up for a dust amount.

**How it breaks.** An AMM caps how much liquidity one price tick may hold (Uniswap V3 and V4: `maxLiquidityPerTick`,
`(2^128 - 1) / n`). A vault puts every position of a pool on the same two ticks, the ends of the price scale, and
shares the cap with everybody. At the lowest end a unit of liquidity holds almost no token, so a stranger fills the
cap with one narrow position for dust that it can take back at any time. From then on the pool refuses every addition
the vault makes on that tick (`TickLiquidityOverflow`): new deposits and compounding stop, for free, as often as the
stranger likes. The same shape is any limit of a host that is served first come, first served: supply caps, slots in a
list, a rate limit shared by all callers.
**A design that removes it.** Stand where filling the limit costs real money, or keep the place for positions of the
protocol's own shape when the host lets you.

**How to test it.** Read the room left through the host's own state, fill it from a stranger who holds only dust, and
measure what it cost. Then assert that the protocol's next addition lands. Do it in a pool with liquidity, and in a
pool the stranger opened itself at a price of its choosing. Control in the same body: no stranger.

**Raised by.** This skill (no firm's checklist names it).

### A share of a scarce place is not granted for money that can leave again

**The property.** A rule that gives a position a share of a shared resource in proportion to what it pays in still
holds after the paid-in tokens have left the position.

**How it breaks.** The rule assumes that the positions which pass it hold different tokens. In an AMM the tokens of a
position leave it when the price crosses its range, and its liquidity stays. Where no liquidity stands between the
market price and the end of the scale, the price is walked there for nothing: a position is opened with a sliver of a
token at a price where the token is worth nothing, the sliver is bought back for dust, and the same tokens pay for the
next position. The sum of the shares has no bound.

**How to test it.** Give one holder a tenth of the supply. In a pool with no liquidity over the whole scale, walk the
price to each end; cycle "open, buy back, open again". Assert that the shared resource used by that holder does not
grow past its share, and that the protocol's next addition lands. Control: one opening, no recycling.

**Raised by.** This skill (no firm's checklist names it).

### A second holding follows its schedule, not the growth of the first

**The property.** A position that keeps two holdings under one release schedule releases each by the schedule itself:
`floor(total * vested / whole) - alreadyDrawn`.

**How it breaks.** The second holding is paid out in the same proportion as the draw from the first
(`out = second * drawn / held`). When the first holding grows between two draws, part of the growth is free at once,
the proportion of the next draw is larger, and the second holding leaves faster than the schedule.

**How to test it.** A vesting position with a second holding: draw, let the first holding grow inside the same period,
draw again. Assert that the second holding's total drawn never passes the schedule's released share of it. Control:
the same life with no growth.

**Raised by.** No single firm cited.

### A bound of the venue's own arithmetic is out of reach of a real actor

**The property.** No party can push a position past a numeric limit of the host with real money at a price it would
pay.

**How it breaks.** A venue counts a position's fees in a signed 128-bit number, and past it refuses every change of
that position, for ever; nothing the protocol does frees it. Writing the state directly in a test proves the refusal.
The finding is whether somebody can reach it: a donation larger than the limit divided by the position's share, which
only a holder of that many raw units of one of the tokens can make.

**How to test it.** Reach the limit through the venue's own functions, with no forged storage, and write down how many
tokens it took. Then try every exit of the position, the one that claims nothing included. Control: the same life just
under the limit, where every exit lands. If only a token's own issuer can do it, to holders of its own token, the
document of trust assumptions says so.

**Raised by.** No single firm cited.

### A plug-in cannot leave the host's books different from its balance

**The property.** After a call to a plug-in that has power over the host's tokens, the host's books equal its balance,
or the call reverts.

**How it breaks.** The host calls a hook that is also the token, or that holds an allowance, and the hook takes tokens
back out of the host's balance. The host books what it expected.

**How to test it.** A plug-in that claws tokens back during its call. Assert that the books equal the balance
afterwards and that other users' money is untouched, or that the call reverts whole. Control: a plug-in that does
nothing. The other classes of a host and its plug-ins are in
[09-plugins-and-posted-price-markets.md](09-plugins-and-posted-price-markets.md).

**Raised by.** No single firm cited.

## Failed calls and gas

### No branch depends on gas

**The property.** The contract reads no gas, sets no gas figure and concludes nothing about WHY a call failed.

**How it breaks.** Under EIP-8037 a transaction carries two kinds of gas: execution gas, bounded by 2^24 (EIP-7825),
and above it a reservoir of state gas that pays for new storage (1,530 per byte, so 97,920 for a new slot). A call
forwards at most 63/64 of the execution gas and the reservoir WHOLE, and `GAS` reads execution gas only. Every branch
on gas then breaks:
- a `gasleft()` threshold before or after a call no longer sees what the callee can spend;
- the gas left can RISE inside a call (a slot created and cleared in one transaction is refilled at once, and a callee
  that reverts hands its state charges back), so a difference of two readings can be negative;
- a stipend, a `{gas: N}` or a stored budget becomes too small when prices change;
- a check after the call that says "the callee ran out of gas" draws the wrong conclusion;
- a failure handler that used to run out of gas now completes, and takes a decision that cannot be undone after what
  was only a lack of gas.

**How to test it.** Search the source for `gasleft`, `gas:`, `.transfer(`, `.send(`, and for every `try`, `catch` and
low-level call whose failure is taken as an answer. Pin the search as a structural test. For each tolerated failure,
force it from the same state under two gas limits and assert that the outcome is the same and can be undone or retried
(credited, still booked), never "marked as failed" and never a stored fact. Control: the same call at ample gas.

**Proved by.** `GAS-1`, `GAS-2`, `GAS-3`, `GAS-4`, `CALL-1`, `CALL-2`

**Raised by.** This skill (no firm's checklist names the two kinds of gas yet; the class extends the 63/64 starvation
rows of the section's lists).

### Whoever sends the transaction can make any tolerated call fail

**The property.** For every place that goes on after a failed call, the caller gains nothing when it makes that call
fail at will, and nobody else is paid less.

**How it breaks.** A design that goes on after a failure trusts that only the CALLED code decides the failure. The
sender decides it too, in two ways. It picks a gas limit at which the callee runs out while the rest still fits. In a
frame transaction (EIP-8141) it also writes a budget of new state, and that budget can end inside the callee, however
cheap the callee is. The sender then skips a veto, avoids a fee, has a wrong fact stored for good, or sends a payment
another way.

**How to test it.** List every place that goes on after a failure, and write for each one what the sender gains when
it fails. Sweep the gas limit in small steps with a callee that creates 1, 4, 6 and 20 storage records, and assert
that at every limit that lands, nobody other than the sender is paid less than in the control with ample gas. Where a
failure is accepted, the design document says what the sender gains.

**Raised by.** No single firm cited.

### A failure branch only leaves things as they were

**The property.** The `catch` branch of a protected step leaves exactly what a later call would find if the step had
never been tried; otherwise the step runs in the caller's own frame and its failure reverts the call.

**How it breaks.** The catch branch PAYS somebody, STORES a fact, or DECIDES where value goes. The sender picks the
gas, so the sender picks the branch. A branch that only undoes the step is the mild case. One that pays the amount to
other parties, or records an outcome, is the finding.
**The accepted exceptions are named one by one.** The usual one: a push the payee's own wallet refuses becomes a
credit that the same payee withdraws later. The payee owns the same value in another form, and it could have asked for
the credit from the start.

**How to test it.** For each `catch` and each tolerated low-level call, run the same state at a sweep of gas limits.
Assert that all landed outcomes are ONE outcome, or the outcome the design names. Control: ample gas.

**Raised by.** This skill.

### Decide before the call instead of catching after it

**The property.** Where a step may be refused by the callee and must not stop the outer operation, the contract
computes from state, before the call, whether the callee would refuse. It skips the step when it would, and makes it
without a `try` when it would not.

**How it breaks.** The check before the call does not mirror the callee's own rules in BOTH directions. When it
refuses what the callee would accept, honest steps are skipped. When it allows what the callee refuses, the outer
operation reverts. What the check does not model (a fee the token's own code adds between the check and the call) now
reverts the operation too.

**How to test it.** Fuzz the check against the real callee over its whole domain: every configuration, every amount
near a limit, a price exactly on a limit. Assert that they agree both ways and count the honest calls it refuses. Then
attack what the check does not model, and write those cases down. Control: the skipped step leaves the value exactly
where "no step" leaves it.

**Raised by.** This skill.

### A decision before a call includes the callee's numeric limits

**The property.** A check that computes a call's result in advance also tests each limit the callee puts on that
result.

**How it breaks.** The contract computes in 256 bits what a swap will return and decides to make it. The venue returns
amounts as signed 128-bit numbers and refuses a result of 2^127 or more. The decision says yes, the call reverts, and
the operation that carried it reverts too, for a user who asked for something else.

**How to test it.** Fuzz your computation against the venue's own call from the same state, to the unit. Let the fuzz
reach the ends of the price range and amounts near 2^127. Where the venue refuses, assert that your decision was "do
not make the call", and that your own figure is past the venue's limit. Keep one such case as a test of its own.
Control: a case in the middle of the range, where both agree and the call lands.

**Raised by.** No single firm cited.

### A plug-in call that is allowed to fail cannot be starved by the caller

**The property.** The effect of a veto, a fee or a check made by an outside contract does not depend on the caller's
gas limit, once the transaction lands.

**How it breaks.** The host calls `try hook.beforeWithdraw(...) {} catch {}` and treats any failure as "no objection".
The hook is far more expensive than the rest of the withdrawal. The caller sends a gas limit at which the hook runs
out, the 1/64 that the host kept back finishes the withdrawal, and the veto is skipped.
**A design that removes it.** Keep the plug-in cheap and say so in its documentation, or fail closed: a hook that
fails stops the operation. Never a gas threshold.

**How to test it.** A hook that is expensive and refuses. Sweep the caller's gas limit from the least that lands to
ample gas and assert that no landed withdrawal skipped the refusal. Control: a cheap hook that refuses.

**Raised by.** No single firm cited (the section's lists name the 63/64 starvation of a `try`/`catch`).

### A side effect that is due is not skipped by a small gas budget

**The property.** At every gas limit at which the outer call lands, a step that was due (an accrual, a compound, a
notification) either ran whole, or left the same value with the same owners.

**How it breaks.** The step runs in a `try` inside a harvest or a swap. The caller sends just enough gas for the outer
call to finish after the step fails. The catch branch, which the caller prefers, is taken.

**How to test it.** Sweep the gas limit from just above what the outer call needs without the step up to the wallet's
estimate. At each landed limit assert either the whole side effect or the documented fallback, never a third outcome.
Control: ample gas. A step whose skipping moves value to the caller belongs outside the `try`.

**Raised by.** This skill, beside the starvation rows of Zealynx Krait and Cyfrin.

### New storage written after foreign code has run can still be paid for

**The property.** For every slot the contract creates after a call to code it does not control, the design names who
is exposed when the write cannot be paid, and that party has a way out that calls no foreign code.

**How it breaks.** Under EIP-8037 the reservoir of state gas travels to a callee whole. A callee that SUCCEEDS after
creating much storage empties it, and each slot the caller creates afterwards (its own books, a fallback credit) is
paid from execution gas. The caller may run out and revert whole.
**A design that removes it.** Write the contract's own words before the external call, and credit instead of calling
where the callee was chosen by a third party.

**How to test it.** From the recorded state changes, list every created slot that follows an external call and name
the party exposed to it. Run a callee that creates storage and succeeds, on an engine that runs EIP-8037 (Foundry
1.10.1 or newer with `hardfork = "amsterdam"`), and assert that the call lands, or reverts whole with the books
unchanged. Then assert that the exposed party's way out lands. A default local run forms no reservoir:
[../../testing/fork-layer.md](../../testing/fork-layer.md) says what that hides and how to run the case. Control: a
callee that writes nothing.

**Raised by.** This skill (no firm's checklist names it yet; it is the starvation class for storage).

### No promise rests on the gas a callee leaves behind

**The property.** A statement such as "the call lands even when the payee burns all its gas" is not made, unless the
contract calls no code of the payee at all.

**How it breaks.** The test passes because the caller goes on with the part of the gas the callee could not take. When
the next step creates a storage slot and the fork charges state gas for it (EIP-8037), that part may not be enough,
and the call reverts whole. The test pinned an engine's prices, not a property of the contract.
**What must hold.** Against a callee that burns its gas, a call either reverts whole (nothing moves, and the same call
can be made again) or lands in exactly the state it lands in when the callee refuses at once.

**How to test it.** Send the call at several gas limits on an engine that runs the fork's rules. At each limit assert
either the revert with unchanged state or the refusal's state, never a third. Where the reservoir matters, run it as
real transactions on a local fork of a chain that runs those rules. Control: a callee that refuses at once.

**Raised by.** This skill.

## Reads, facts and records

### A price is never computed from a read that was not answered

**The property.** Where value is priced on a read, or a balance is booked from it, a read that is not answered reverts
the call. Where a default is kept, the default can only lower what is credited.

**How it breaks.**
- A helper answers zero when `totalSupply()` reverts, has no code or answers short. A redemption is priced on a supply
  of zero and pays out the whole backing.
- The "before" balance reads as zero, and the contract's whole holding is booked as the arrival.
- The caller makes an expensive read fail with its own gas limit while the rest of the call lands.

The opposite error exists too: a strict read inside a step that runs in somebody else's call (the burn of a fee inside
a swap) lets one token hold other people's operations.

**How to test it.** A token whose read reverts, one that answers short, and one whose read costs millions of gas.
Sweep the caller's gas limit. Assert that every landed call pays at most its share and books at most what arrived, and
that users of other assets still land. Control: the honest token.

**Raised by.** This skill.

### A fact learned from a probe cannot be fixed wrongly by a stranger

**The property.** A probe that fails stores nothing; or the fact is declared by the party it describes.

**How it breaks.** The contract asks a token once "do you have hooks?", "do you support this interface?", and stores a
failure as "no". Whoever makes the first call sends just enough gas for the rest and not for the probed function, and
the wrong answer is fixed for every later user.

**How to test it.** For each stored fact, a token whose probed function is expensive. As a stranger, make the first
call at a sweep of gas limits, then read the stored fact. Assert that it is right or still unknown, and that a later
call at ample gas gets the right one. Control: ample gas from the start. A probe that fails only for a token written
to make it fail is that token's builder's own fault: say in the design document that this is accepted.

**Raised by.** This skill.

### A read about a fresh asset uses the fact the entry point will use

**The property.** A view that prices or limits a first action answers for an asset nobody has used yet exactly as the
entry point will behave, or answers "not known".

**How it breaks.** The minimum deposit depends on the token's decimals, which the contract stores at the first
deposit. For a new token the view reads an empty word, applies a partial rule, and still says that its answer is
known. The user sizes the first deposit from it and is refused.

**How to test it.** Read the figure for a fresh asset, then send the first call with exactly that amount (it lands:
the control) and with one unit less (it is refused). Read the figure for an asset the contract refuses and assert "not
known".

**Raised by.** This skill.

### A dead record is removed when others would keep paying for it

**The property.** The call that ends a position or a configuration deletes every record that other people's later
calls would still read or write. A record that nothing can reach again may stay.

**How it breaks.** Under state pricing (EIP-8037) a record left behind is permanent state. A market that was switched
off stays in the list that every later settlement walks: everyone pays for it for ever. The other kind (the details of
a closed position whose id is never used again) costs nobody anything when it stays, and deleting it only charges the
closing call. The refund for clearing a slot is no reason a design may count on. EIP-3298 would remove it, and the
material this skill was written from gives its standing in two ways: a candidate for the fork after Glamsterdam; and
declined for Hegotá on ACDE #251, a draft that a later fork can take ([../../forks/hegota.md](../../forks/hegota.md)).

**How to test it.** For each way to close something, list the records it leaves. For each record that a busy path
still touches, assert that the close deletes it; when several users share the record, a count of users deletes it with
the last one, tested over every order of adding and removing. For each record that stays, assert that no entry point
and no view reaches it, and that a new position reads nothing of it. Control: the cost of the busy path before the
record existed and after it is gone is the same.

**Raised by.** No single firm cited.

### A view does not subtract against a record that was deleted or restarted

**The property.** A view that takes the difference between a running total and a stored starting point answers zero
when the starting point no longer belongs to the live total.

**How it breaks.** A market is removed and its running total deleted, then the market is added again and the total
starts from zero. A view subtracts the old starting point from the new total: it reverts, or answers a figure with no
meaning, and a front end shows it as owed.

**How to test it.** Remove a market, add it back, touch nothing, and read every view of it. Assert zero, or equality
with what the next settlement pays. Read a view that accepts a starting point from its caller with one taken from
another market, and assert what the documentation says about it. Control: a market that was never removed.

**Raised by.** This skill.
