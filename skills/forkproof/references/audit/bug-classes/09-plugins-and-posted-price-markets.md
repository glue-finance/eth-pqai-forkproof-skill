# Plug-ins on a shared host, and selling through a posted-price market

**What this file is for:** the bug classes of a contract that runs code other people register (hooks, strategies,
adapters, routers), of a contract that sells what it collects through a market it does not run, and of the settings
that pace such flows.

**Open next:** [04-reentrancy.md](04-reentrancy.md) for what a plug-in can re-enter,
[16-external-calls-and-payments.md](16-external-calls-and-payments.md) for paying it, [the index](../bug-classes.md)
for the rest of the sweep.

**Applies when:** part 1, your contract calls code that somebody other than you registers. Part 2, your contract
converts one asset into another through an external market that posts a fixed price. Part 3, your contract stores a
rate limit, a minimum with a maximum, a mode, or any setting that a later call reads: almost always.

**The section's lists.** For part 1, none: no firm's checklist names the class as such. It is the hook-permission and
delta-accounting discipline of Uniswap v4, applied to a shared host. For part 2: Pashov `trust-gap-agent.md`,
`periphery-agent.md` (external integrations); Cyfrin `SOL-AM-*` (price manipulation, sandwiching a posted price),
`SOL-EC-*` (calls to external code); OpenZeppelin, the external-dependency review of the integration checklist.
Repositories and licences are in [ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "This skill": the class was added here, and no
firm's checklist is cited for it. "No single firm cited": the class sits in the area of the lists above, and no firm
is named for this exact shape.

## Contents

- [1. Permissionless plug-ins on a shared host](#1-permissionless-plug-ins-on-a-shared-host)
  - [What the host hands one plug-in, or believes from it, reaches no other party](#what-the-host-hands-one-plug-in-or-believes-from-it-reaches-no-other-party)
  - [The host books its own movements, never a figure the plug-in reports](#the-host-books-its-own-movements-never-a-figure-the-plug-in-reports)
  - [A plug-in that may only refuse can do nothing else](#a-plug-in-that-may-only-refuse-can-do-nothing-else)
  - [A plug-in can hurt only the parties who chose it](#a-plug-in-can-hurt-only-the-parties-who-chose-it)
- [2. A conversion the host does not price: an external posted-price market](#2-a-conversion-the-host-does-not-price-an-external-posted-price-market)
  - [A change of terms voids every order prepared against the old terms](#a-change-of-terms-voids-every-order-prepared-against-the-old-terms)
  - [Proceeds are attributed by where they land](#proceeds-are-attributed-by-where-they-land)
  - [A badly set price costs the margin or the wait, and nothing else](#a-badly-set-price-costs-the-margin-or-the-wait-and-nothing-else)
  - [The market's own code is a dependency: audit it, call it, do not copy it](#the-markets-own-code-is-a-dependency-audit-it-call-it-do-not-copy-it)
  - [The size of a lot and its price are set together](#the-size-of-a-lot-and-its-price-are-set-together)
- [3. Limits, bounds, modes and settings read later](#3-limits-bounds-modes-and-settings-read-later)
  - [The clock of a rate limit starts only on an execution worth its cost](#the-clock-of-a-rate-limit-starts-only-on-an-execution-worth-its-cost)
  - [Switching a limit off forgets its clock](#switching-a-limit-off-forgets-its-clock)
  - [A minimum is never stored above its maximum](#a-minimum-is-never-stored-above-its-maximum)
  - [A record is read only under the mode it was written for](#a-record-is-read-only-under-the-mode-it-was-written-for)
  - [A stored setting means the same at the write and at the use](#a-stored-setting-means-the-same-at-the-write-and-at-the-use)

## 1. Permissionless plug-ins on a shared host

A host holds the value of many parties and lets anyone plug in code, which it calls on behalf of the parties who chose
it. The plug-in is untrusted and the host is shared. The question of every test here is what reaches a party who did
NOT choose the plug-in.

### What the host hands one plug-in, or believes from it, reaches no other party

**The property.** Every token, allowance, role and stored fact that a plug-in obtains from the host is limited to the
parties who chose that plug-in.

**How it breaks.**
- The host approves a strategy from the one token balance it keeps for every vault, so the strategy of vault A can
  pull the tokens of vault B.
- A callback entry point checks that its caller is "a registered plug-in" and not that it is the plug-in of the vault
  named in the call.
- The host stores for everyone a fact one plug-in answered (a price, a decimals figure, a flag).
- The host runs the plug-in with `delegatecall`, so the plug-in writes the storage of every party.

**A design that removes it.** Hand the plug-in the exact amount it may use by a transfer, before the call, and give it
no allowance over the host's balance.

**How to test it.** Create two vaults on one host: one with an honest plug-in, one with a hostile plug-in that calls
every entry point of the host it can reach (start from the hostile contracts of `test/kit/HostileActors.sol`). Drive
the whole life of both vaults. Assert that the balances, the share price and the exit payouts of the honest vault are
equal, to the unit, to those of the honest control: the same life in which the second vault does not exist.

**Raised by.** This skill (no firm's checklist names it). The nearest classes are access per caller
([01](01-access-and-entry-points.md)), measured deltas ([03](03-measured-deltas-and-token-weirdness.md)), reentrancy
from a callback ([04](04-reentrancy.md)) and gas griefing ([07](07-dos-and-griefing.md)).

### The host books its own movements, never a figure the plug-in reports

**The property.** What the host records as used, delivered or earned is the change the host measured on its own
balances around the call.

**How it breaks.**
- `route` returns "delivered 1,000" and the host credits 1,000, while 990 arrived, or nothing did.
- A strategy reports a gain, the host mints fee shares on it, and no asset ever entered the host.
- The host reads its balance after the call but not before it, and books value that was already there as delivered.

**How to test it.** Give the host a plug-in that returns a figure above, below and equal to what it really moved, and
one that moves nothing and reports success. Assert that each time the books move by exactly the measured change, and
that the reported figure appears in no stored word and in no event that claims to state what was received. The honest
control is a plug-in that reports the truth: its books must equal the measured change too.

**Raised by.** This skill (no firm's checklist names it for plug-ins). It is the measured-delta class of
[03](03-measured-deltas-and-token-weirdness.md), at the return value of a plug-in.

### A plug-in that may only refuse can do nothing else

**The property.** A gating point (a hook that may veto a withdrawal, a policy contract that may reject a transfer)
refuses the one call it gates, and has no other effect on the host.

**How it breaks.**
- The gate reverts, returns one byte, or returns nothing, and the host has no written rule for that case.
- The gate consumes all the gas it is given, and the call it gates cannot complete.
- The gate re-enters the host during the question.
- The gate receives value with the question and keeps more than its share.

Choose and write down what a broken answer means. "A broken answer is no veto" protects the exit of the users: their
exit lands even if the gate is broken. It also lets the caller skip a veto by making the gate fail, for example with a
gas limit at which only the gate runs out. "A broken answer refuses" protects the gate's rule, and gives whoever wrote
the gate the power to hold the exit. For an exit, prefer the first and honour a veto only on a well-formed answer that
says so; tell the author of the gate to decide before writing any storage, so that the gate stays cheap and answers.

**How to test it.** Arm one gate per behaviour: a well-formed refusal, a revert, an empty answer, a one-byte answer,
an answer with dirty high bits, a re-entry into each entry point, and consumption of all the gas it is given. For each
one assert either that the gated call was refused with the typed error or that it landed with the payout of the honest
control (no gate). Assert that no third outcome exists, also over a sweep of the caller's gas limits: at each limit
the call lands with an outcome you documented, or it reverts and nothing moved.

**Raised by.** This skill (no firm's checklist names it for plug-ins). The nearest is the griefing family of
[07](07-dos-and-griefing.md).

### A plug-in can hurt only the parties who chose it

**The property.** The damage of a hostile or broken plug-in stops at the parties who opted in to it.

**How it breaks.**
- One failing strategy makes a loop over every strategy revert, so no vault can be harvested.
- A plug-in can transfer or burn the host's own balance of a token (the token's issuer is the plug-in), and the
  shortfall is spread over every party who holds that token on the host.
- A party is moved to a plug-in it did not choose by a default, a migration or an administrator.

A plug-in can always harm its own users: a hook can refuse their exits, a router can lose what it was handed. That is
their choice and belongs in the trust assumptions, not in the findings. The host's duty is that nobody else is
reached.

**How to test it.** Put a bystander who did not opt in into every test of this part: a second vault, a second pool, a
holder of another token. Assert every figure of the bystander against the control without the hostile plug-in. A test
of a hostile plug-in that has no bystander proves nothing about this property.

**Raised by.** This skill (no firm's checklist names it).

## 2. A conversion the host does not price: an external posted-price market

A protocol that turns collected fees into another asset through somebody else's market inherits the rules of that
market. The common shape: the market posts a FIXED price, and a searcher pays that price in one token to receive
everything a lot holds.

### A change of terms voids every order prepared against the old terms

**The property.** After the seller changes the price or any other term, no order prepared under the old terms can be
filled.

**How it breaks.**
- The market keeps no counter for the terms, so a searcher who saw the old price fills at it after the edit.
- The host assumes that its edit and its users' fills cannot interleave. They can: both are ordinary transactions, and
  a fill may be ordered immediately before the edit.

**How to test it.** Prepare a fill, change the price, submit the prepared fill. Assert that the market refuses it
because of its counter (a nonce that every release and every change of terms increases), and that a fill at the new
price lands. The honest control is the same prepared fill with no edit in between: it lands.

**Raised by.** The section's lists.

### Proceeds are attributed by where they land

**The property.** Two conversions paid in the same token never mix, although the market pays by a plain transfer and
calls nobody.

**How it breaks.**
- Both conversions pay into the host's own address. Nothing on chain says which conversion a payment belongs to, and
  the first caller to settle takes both.
- A settlement is accepted while nothing landed, and books zero or an older balance.
- A stranger can move the balance of a landing address.
- A slot that was switched off receives late proceeds, and they are credited under settings nobody uses any more, or
  to nobody.

**A design that removes it.** Give each conversion its own landing address (a minimal contract that only the host can
empty), and read what landed there.

**How to test it.** Run two conversions paid in the same token. Settle one and assert that it books exactly its own
landing address and that the other's balance is unchanged. Settle with nothing landed: refused. Call the landing
address as a stranger: refused. Run one full cycle (feed, sale, settlement) and assert that the host's books close
with nothing left over. Switch a slot off after its lot was fed, let the sale happen, and assert that the proceeds go
exactly where the rule for a retired slot says. Run every token pathology of `test/kit/HostileTokens.sol` in three
roles: the token that is fed, the token that is paid, and the token whose `balanceOf` the host reads at the landing
address. Each settlement books only what arrived, and a refusal of one token fails only that token's own call.

**Raised by.** The section's lists.

### A badly set price costs the margin or the wait, and nothing else

**The property.** A posted price that is too low loses the buyer's margin on that lot. A posted price that is too high
makes the lot wait. In neither case do the host's books change before the proceeds land.

**How it breaks.**
- The host books the expected proceeds when it feeds the lot.
- A lot that waits blocks other flows: the entry point that feeds it also pays the users.
- Nobody can lower a price that was set too high, because the configuration was frozen with it.

**How to test it.** Post a price far below and far above the value of the lot. Below: a searcher takes the lot for the
posted price, and the host's books are word for word unchanged until the settlement of what landed. Above: nobody
buys, every other entry point of the host lands, and lowering the price later sells the same lot. Then freeze the
configuration, disable the destination it points at, and assert the outcome you documented: the settlement still lands
exactly where the settings point, or it is refused and the proceeds stay at the landing address, and the documents say
who can act then.

**Raised by.** The section's lists.

### The market's own code is a dependency: audit it, call it, do not copy it

**The property.** The host relies only on behaviour of the market that its published code shows, and the project holds
none of that code unless its licence allows it.

**How it breaks.**
- The test mocks the market from the author's assumptions, and the real one sweeps its full balance or raises a nonce
  where the mock does not.
- The market is upgradeable or has an owner, and the host's documents do not say so.
- The market's source is copied into a repository under an incompatible licence (AGPL, for example).

**How to test it.** Write the mock from the market's documented semantics (a nonce raised by every release and every
change of terms, payment by plain transfer, a sweep of the full balance), place it at the market's real address, and
run the same scenario against the real contract on a fork of the live chain. The two runs must agree on every figure.
Record in `audit/DEPENDENCIES.md` who can change the market and what the app does when it stops.

**Raised by.** The section's lists.

### The size of a lot and its price are set together

**The property.** No lot that is sold whole for one posted price can be worth much more than that price.

**How it breaks.** Lots arrive in sizes the seller does not control: a delivery from another chain, a large one-off
fee, a donation. The price was chosen for an ordinary lot. One oversized lot hands the whole difference to the first
searcher.

**How to test it.** Deliver an oversized lot and let a searcher buy it at the posted price. Measure the buyer's gain,
the value of the lot less the price, and compare it with the bound the documents state. Then apply the limit (a
maximum per delivery on the sender's side, or a tranche no larger than what the price is worth) and assert that the
buyer's gain per sale stays inside the bound. Deliver value that is already in the currency of the price: it must skip
the sale and be paid straight to the address the sale would have paid, with nothing sold.

**Raised by.** This skill, beside the section's lists.

## 3. Limits, bounds, modes and settings read later

These five classes were met on a conversion flow. They hold for every contract that paces an action or stores a
setting.

### The clock of a rate limit starts only on an execution worth its cost

**The property.** On an action anyone may call, a delay between two executions cannot be used by a stranger to hold
the real execution back.

**How it breaks.** The contract allows one execution per delay, with no minimum size. A stranger executes on dust as
soon as the delay allows it, and every real execution then waits a full delay. It is worse when a refused early call
also pushes the clock.

**How to test it.** As a stranger, execute at the earliest second allowed. Assert that it moves exactly the tranche
and never less than the minimum. With a balance under the minimum, assert that the call is refused and that the stored
clock is unchanged: the minimum is checked before the clock is read or written. Assert that the next execution lands
exactly at the last stamp plus the delay and not one second earlier, and that a refused early call does not move that
second. Run an invariant campaign with its coverage walk: in any window, at most `maximum * (floor(window / delay) +
1)` moves.

**Raised by.** This skill, beside the rate-limit and griefing families of [07](07-dos-and-griefing.md).

### Switching a limit off forgets its clock

**The property.** The stored clock is non-zero only while the limit is on, so that a limit switched on again starts
fresh. A limit that is changed while it is on keeps its clock.

**How it breaks.** The delay is set to zero and the last stamp stays in storage. When the delay is switched on again,
the first execution waits from a stamp taken under rules that no longer applied, and nobody can see that wait in the
current settings.

**How to test it.** Delay on, execute, delay off, execute, delay on, execute at once: it lands. Delay on, execute,
change the delay to another value, execute before the new length passed: it is refused. In an invariant campaign, the
model of the clock clears its stamp when the delay is switched off, and the contract must agree with the model after
every call.

**Raised by.** This skill.

### A minimum is never stored above its maximum

**The property.** When both bounds are set, every execution moves at least the minimum and at most the maximum.

**How it breaks.** The two words are written independently, and the contract accepts a minimum of 100 with a maximum
of 10. The execution then requires 100 to be present and moves 10, so the minimum no longer bounds what moves.

**How to test it.** At every entry point that writes the pair, write a minimum above a set maximum: refused. Write
equal bounds: accepted. Write a minimum with the maximum at the value that means "no bound": accepted. Fuzz the pair
and the balance, and assert that every execution moves an amount between the two.

**Raised by.** This skill.

### A record is read only under the mode it was written for

**The property.** A record that was checked for one mode is never executed under another.

**How it breaks.** A configuration has a mode (settle on this chain or on another one, custodial or not, fixed rate or
variable). Its records are checked when they are written, for the mode of that moment. The owner then switches the
mode, and the old records are read under the new one unchecked: they refuse every execution, or do something no write
ever accepted.
**A design that removes it.** Fix the mode at creation, with one creation entry point per mode, and refuse each mode's
write entry points on a configuration of another mode. Otherwise every switch has to check every record again.

**How to test it.** Call every mode-bound entry point on a configuration of each other mode: refused with the typed
error, nothing written. Fuzz a sequence of owner writes and assert that no record is ever executed under a mode it was
not written for. In a campaign, assert that the mode of a configuration never changes, or that every switch checked
every record.

**Raised by.** This skill.

### A stored setting means the same at the write and at the use

**The property.** The range the write accepts is the range the reader honours, and "off" is a value of its own.

**How it breaks.** A setter stores any `uint8`, while the code that reads the setting works only up to 100 and treats
everything above it as "off". A user who writes 150 switches the feature off without being told, and the third party
that acts on the setting is refused with an error that blames its own arguments.

**How to test it.** For every value the setter accepts, from the smallest to the largest, assert that the reader does
exactly what the value says. Assert that the "off" value is refused at the use with the error that names the state of
the target, not with the one that names the caller's argument. Assert that every view and every displayed figure
prints the value as stored.

**Raised by.** This skill.
