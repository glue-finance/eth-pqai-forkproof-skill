# Semantic-guard asymmetry

**What this file is for:** the bug classes of asymmetry: two paths that do the same kind of thing and do not make the
same checks, charge the same fees or answer the same way, a read and the entry point it describes included.
**Open next:** [03-measured-deltas-and-token-weirdness.md](03-measured-deltas-and-token-weirdness.md), then
[../bug-classes.md](../bug-classes.md) (the index of the sweep).

**Applies when:** your contract has two or more entry points that write the same state, a setting that is stored now
and executed later, or a view that previews what an entry point will do. Almost every app has one of the three.

## Contents

- [Siblings that write the same state](#siblings-that-write-the-same-state)
  - [Two functions that write the same state make the same checks](#two-functions-that-write-the-same-state-make-the-same-checks)
  - [A documented bound holds at every entry point that takes the same input](#a-documented-bound-holds-at-every-entry-point-that-takes-the-same-input)
  - [Every setter of an accrued value settles before it sets](#every-setter-of-an-accrued-value-settles-before-it-sets)
  - [An earlier setting on a flow cannot take the share a later role was promised](#an-earlier-setting-on-a-flow-cannot-take-the-share-a-later-role-was-promised)
  - [A rule is checked on every path into the state it guards](#a-rule-is-checked-on-every-path-into-the-state-it-guards)
  - [One list of refused addresses serves every contract of the system](#one-list-of-refused-addresses-serves-every-contract-of-the-system)
  - [An id is resolved through its kind before anything else is read from it](#an-id-is-resolved-through-its-kind-before-anything-else-is-read-from-it)
- [Settings stored now and executed later](#settings-stored-now-and-executed-later)
  - [A lesser role's setter leaves the owner's fields as they were](#a-lesser-roles-setter-leaves-the-owners-fields-as-they-were)
  - [A configuration the write accepts is a configuration the execution can run](#a-configuration-the-write-accepts-is-a-configuration-the-execution-can-run)
- [Fees and rates along two paths](#fees-and-rates-along-two-paths)
  - [A protocol fee is taken on the whole gross amount, before any share is carved off](#a-protocol-fee-is-taken-on-the-whole-gross-amount-before-any-share-is-carved-off)
  - [A rate is applied once along a path](#a-rate-is-applied-once-along-a-path)
- [Errors](#errors)
  - [The same failure answers the same error, and the kind of a target is checked before the caller](#the-same-failure-answers-the-same-error-and-the-kind-of-a-target-is-checked-before-the-caller)
- [Reads and quotes against the entry point they describe](#reads-and-quotes-against-the-entry-point-they-describe)
  - [A quote subtracts every cut the execution takes](#a-quote-subtracts-every-cut-the-execution-takes)
  - [A quote of a call that would be refused answers zero](#a-quote-of-a-call-that-would-be-refused-answers-zero)
  - [A quote runs the steps the entry point runs before it decides](#a-quote-runs-the-steps-the-entry-point-runs-before-it-decides)

**The section's lists.** QuillShield (`plugins/semantic-guard-analysis`, its consistency hypothesis); Pashov
(`asymmetry-agent.md`, `flow-gap-agent.md`); Cyfrin (`SOL-Heuristics-16`, code asymmetries; `SOL-Heuristics-1`,
duplicated logic); Trail of Bits (`plugins/differential-review`). Repositories and licences are in
[ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "This skill": the class was added here, and no
firm's checklist is cited for it. "No single firm cited": the class sits in the area of the lists above, and no firm
is named for this exact shape.

**A design that removes most of this file.** When two paths do the same thing, let them share one internal function
that both call. A sibling cannot forget a check that is written once.

## Siblings that write the same state

### Two functions that write the same state make the same checks

**The property.** Pause, freeze, freshness, role and cooldown checks that protect a piece of state are made by every
function that writes it.

**How it breaks.**
- `withdraw` checks the pause and `withdrawBatch`, `redeem` or `emergencyWithdraw` does not, and no document says so.
- The owner's `claim` settles the rewards first; the bot's `claimFor` does not.
- `deposit` checks a cap and `mint` (the same thing asked in shares) does not.

The sibling that forgot the check is the way around it.

**How to test it.** Run the same scenario through both siblings from the same snapshot and assert the same outcome, or
the same typed revert; the sibling that makes the check is the control. For a frozen or paused state, assert that
every sibling refuses, or that every sibling allows and the design says why.

**Raised by.** The section's lists.

### A documented bound holds at every entry point that takes the same input

**The property.** A limit on an input (a batch size, the length of a list, a maximum share) is a property of the whole
family of entry points that take that input.

**How it breaks.** The limit is enforced where the list is created and not where it is extended, or in the single call
and not in the batch.

**How to test it.** List every entry point that takes the input. At each one, send the limit exactly (it lands: the
control) and one past it (the typed refusal). Where an entry point is exempt on purpose, write the exemption down and
pin it with a test too.

**Raised by.** No single firm cited.

### Every setter of an accrued value settles before it sets

**The property.** When a value accrues over time under settings (a fee split, a rate, a share), every setter that
changes how the accrued part is priced settles the accrued part first, at the old settings, or the design states that
the new settings apply to what is pending.

**How it breaks.** Two setters reprice the same pending fees: `setSplit` settles first and `setFeeRate` does not. The
second one is the bypass: whoever may call it reprices what others already earned.

**How to test it.** Accrue a known amount, call one setter, then collect: assert the amounts each party receives
against the documented rule by independent arithmetic. Repeat for every setter of the pair. The control is the same
life with no setter called.

**Raised by.** No single firm cited.

### An earlier setting on a flow cannot take the share a later role was promised

**The property.** When one role sets how a flow of value is routed and another role sets something that runs before
that routing, the later role still receives what it was promised with the earlier setting at its extreme.

**How it breaks.** An operator sets a split of the fees between stakers; the vault's owner sets a tax and a recipient
of the excess that are applied BEFORE the split. The owner sets the tax to its maximum and the split divides nothing.

**How to test it.** List every setting on the flow, the role that holds it and the order in which they apply. Set the
earliest one to its extreme, run the flow and assert what the later role receives against its promise (or against the
sentence of the documents that says it may be nothing). Control: the same flow with the earlier setting at zero.

**Raised by.** No single firm cited.

### A rule is checked on every path into the state it guards

**The property.** A validation protects a STATE, so every path that reaches the state makes it, the path with no
configuration at all included.

**How it breaks.** A rule is checked when something is CONFIGURED (the list of reward tokens of a pool, the list of
markets of a vault). Another function reaches the same state with no configuration, through a "none" or "default"
value that skips the check.

**How to test it.** List every path into the guarded state, the "no configuration" value included. Send the invalid
input down each and assert the same typed refusal. Control: the valid input lands on each.

**Raised by.** No single firm cited.

### One list of refused addresses serves every contract of the system

**The property.** The addresses nobody may be named as (the core contract, the contracts bound to it, a shared caller
that a transaction format lets everybody act as) are refused at every place an address is named, in every contract of
the system, or a written reason exists for each place that differs.

**How it breaks.** Two contracts of one system each keep their own copy of the list. An address is added to one copy
(a new contract that holds the positions) and missed in the other. An owner, a payee or a role named in the sibling
then lands on an address nobody acts for, and stays there for ever.

**How to test it.** List every place, in every contract, that names an owner, a payee or a role. At each, name each
address the rule refuses and assert the typed refusal. Control: an ordinary address lands. The shared caller of frame
transactions (EIP-8141) and its level are in [../../forks/hegota.md](../../forks/hegota.md).

**Raised by.** This skill.

### An id is resolved through its kind before anything else is read from it

**The property.** When several kinds of record share one id space (a stake, a lock and a loan as tokens of one NFT
collection), an entry point accepts only the ids of its own kind.

**How it breaks.** An entry point reads only the owner of the id and accepts another kind's record: the owner of a
lock calls the stakers' exit with the lock's id, and the exit reads the lock's words as if they were a stake's.

**How to test it.** Call every entry point that takes an id with an id of EACH foreign kind, from that id's real
owner. Assert the typed refusal on each and unchanged storage. Control: the owner of an id of the right kind lands.

**Raised by.** No single firm cited.

## Settings stored now and executed later

### A lesser role's setter leaves the owner's fields as they were

**The property.** A setter that a lesser role may call changes only that role's fields, for every input and every
sequence of calls.

**How it breaks.** The setter rewrites a whole record. It carries the owner's fields over, but runs them through the
same clean-up again ("clear the recipient when the share is zero"). The lesser role sets the input the clean-up
depends on to the clearing value, and then back: the owner's recipient is gone.

**How to test it.** For each setter of a lesser role, drive the inputs the clean-up depends on to the clearing value
and back, in a fuzzed sequence. Assert that every owner-only field reads the same before and after. Control: the
owner's own setter does change them.

**Raised by.** No single firm cited.

### A configuration the write accepts is a configuration the execution can run

**The property.** The check made when a configuration is stored requires everything the execution will require, for
every shape the write accepts and at every entry point that writes it. When the target can change between the write
and the execution, the execution makes the check again.

**How it breaks.**
- The write copies the rule of a looser sibling ("a plain deposit needs no market when its market share is zero")
  while the execution always runs a stricter body that always names a market. The configuration is accepted, the money
  it attracts arrives, and every execution reverts.
- While a role can edit the configuration the cost is a delay. Once that role is gone (the configuration was created
  frozen, or its owner renounced), the configuration and what it collects are stuck for good.
- The mirror: the write checks that a market is listed, another role removes the market later, and the execution
  trusts the write.

It hides best behind a sentence such as "a variant of X, with Y replaced": the write keeps X's rule and the execution
is Y's.

**How to test it.** Drive EVERY configuration the write accepts through its real execution. A test that asserts the
acceptance and never executes is the trap. Then fuzz the configuration's words: either the write refuses with the
typed error, or the execution lands; there is no third outcome. One case per entry point that writes (creation, edit,
batch), the frozen case included. Control: the plainest valid configuration, stored and then executed. A configuration
that cannot be checked at the write (one meant for another chain) is named as such in the documents and has a way out,
and that way out has its own test.

**Raised by.** No single firm cited.

## Fees and rates along two paths

### A protocol fee is taken on the whole gross amount, before any share is carved off

**The property.** The base of a fee is the quantity the documents name (usually the gross), whatever the other shares
are set to.

**How it breaks.** A harvest carves legs off the gross amount (a buyback, a burn, a compound) and only then runs the
remainder through the step that charges the protocol fee. The carved legs never pay it. Whoever sets the carved shares
then sets the protocol's revenue, down to nothing when the shares sum to 100%. A sibling path that charges the fee
first, on the gross, is the sign to look for.
**A design that removes it.** Take the fee once, first, on the whole collected amount, before any leg is known, and
let no later step charge it again.

**How to test it.** From one snapshot, run both paths with every carved share set. Read the fee on the fee receiver's
balance and assert that it equals `ceil(rate * gross)` computed by independent arithmetic. Then set one carved leg to
100% and assert that the fee does not move. The run with every carved share at zero is the control.

**Raised by.** Pashov (`asymmetry-agent.md`); Trail of Bits (`plugins/differential-review`: the same value priced by
two paths).

### A rate is applied once along a path

**The property.** Shares that are written as fractions OF a rate are carved out of one application of that rate, so
the whole take never exceeds the rate.

**How it breaks.** A table says "a 20% performance fee, of which a quarter goes to buyback". One path turns the
quarter into 5% of the GROSS, cuts it first, and then charges the whole 20% on the remainder. The path takes
`legs + rate * rest` where the table promises `rate * gross`: 5% plus 20% of the remaining 95% is 24%, not 20%. The
excess lands wherever the second application sends its rest (a reward reserve, a treasury), so the books balance and
nothing looks lost.
**A design that removes it.** One function harvests every kind of position, applies the rate once and splits the
result. Refuse at the write a share above 100%, and shares that together pass the whole.

**How to test it.** Run every path on the same numbers with every sub-share set. Read from balances what the holders
received and assert the whole take, `gross - received by the holders`, against `fee + rate * (gross - fee)` (or your
documented formula) by independent arithmetic. Falsify the sentence "the shares never take more than the rate"
wherever a document says it. The run with every sub-share at zero is the control: it takes the fee and the rate, and
nothing else.

**Raised by.** Trail of Bits (`plugins/dimensional-analysis`: a scaling factor applied twice); Pashov
(`asymmetry-agent.md`: one value priced by two paths).

## Errors

### The same failure answers the same error, and the kind of a target is checked before the caller

**The property.** One kind of failure (an id no record has) answers one typed error at every entry point and view, and
an entry point says whether the target exists before it says whether the caller may touch it.

**How it breaks.**
- An integrator branches on the error of one entry point ("not found: create it") and the sibling answers another
  error for the same thing.
- The authority check runs first and answers "unauthorised" for a record that does not exist, so a caller reads a
  permission problem where there is a wrong id.

**How to test it.** For each entry point and view that names the target, pass an unknown id as the owner, as a
stranger and as the zero address, and assert the one typed error each time. Control: a known id, where the stranger
gets the permission error and the owner lands.

**Raised by.** No single firm cited.

## Reads and quotes against the entry point they describe

### A quote subtracts every cut the execution takes

**The property.** The figure a preview answers equals what the entry point pays, with every optional cut armed.

**How it breaks.** The preview subtracts the protocol fee and forgets a plug-in's share, a referral cut or a transfer
tax, because each was added to the execution at a different time. A quote that subtracts one cut and not its sibling
is the asymmetry.

**How to test it.** For each quote, arm every optional cut, read the quote, execute in the same second and assert
`quote == paid`, to the unit. Repeat with each cut armed alone, so that a failure names the cut. Control: no cut
armed.

**Raised by.** No single firm cited.

### A quote of a call that would be refused answers zero

**The property.** A call the entry point refuses pays nothing, so its quote is zero (or a "not available" flag), for
every refusal the entry point can meet and for every kind of id it does not serve.

**How it breaks.**
- The quote prices an argument the entry point rejects: an asset named twice, an amount above the whole supply, the
  redeemed token named as its own collateral. It shows a payout that never lands.
- The quote repeats only the FIRST checks (a cooldown, a minimum balance) and not a refusal the entry point meets
  LATER from its own state: a market the leg needs that is no longer listed, a destination that no longer accepts the
  leg. That refusal can sit several steps away, so follow the leg through every record the call hands it to, and add
  up the legs of one call that land in the same bounded bucket, because the execution fills it leg after leg.
- The quote is the SUM of two other reads ("pending rewards plus pending fees") and answers for every id, while the
  entry point serves one kind of id only.

**How to test it.** For each refusal anywhere in the entry point, and for each kind of id it refuses, assert two
things from one snapshot: the call reverts, and the quote answers zero. Control: the nearest valid call lands and
equals its quote. A refusal only an outside contract can decide (a router the call uses) cannot be known by a read:
the quote's documentation says so, and a test pins what the quote answers there.

**Raised by.** No single firm cited.

### A quote runs the steps the entry point runs before it decides

**The property.** A read that promises "what the entry point does" starts from the state the entry point will decide
on, not from the stored state before the entry point's own first steps.

**How it breaks.** `claim` first runs a harvest that credits a reward pool, then checks that something is claimable.
The view checks the stored state and answers "nothing to claim" where the call would land. Or the view lists the items
of the call in the order they had before the step.
**A design that removes it.** The view runs the step's arithmetic through the same pure or view functions the entry
point calls, never through a restated copy, and carries the step's side effects that the decision reads later (a
budget the credit raises, a reserve that overflows). Otherwise the entry point decides before its first step, or the
view's text names the gap.

**How to test it.** Read the view and make the call in the same second from the same state, in a world where the first
step is the FIRST credit to the thing the check counts. Control: fund that thing before the read and show that the two
agree. Then fuzz the configuration, the funding, the trades and the times, and assert that the view's yes or no and
every figure equal the call's outcome, with a counter that proves the walk met both answers.

**Raised by.** This skill.
