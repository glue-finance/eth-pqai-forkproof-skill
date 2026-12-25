# Reentrancy

**What this file is for:** the bug classes of code that runs in the middle of your code: a token's hook, a payee's
`receive()`, a callback, a plug-in, and what each can enter, read or move while your state is half written.
**Open next:** [05-rounding-precision-units.md](05-rounding-precision-units.md), or
[07-dos-and-griefing.md](07-dos-and-griefing.md) for calls that fail instead of calling back.

**Applies when:** your contract makes any external call to an address it does not fully control: a token transfer or
`approve`, a payment in the native coin, a callback, an oracle, a plug-in. A contract that calls nobody skips this
file.

**The section's lists.** QuillShield (`plugins/reentrancy-pattern-analysis`, `references/reentrancy-variants.md`);
Cyfrin (`SOL-AM-ReentrancyAttack-1` and `2`, `SOL-EC-1` and `13`, `SOL-Heuristics-4`, `SOL-Token-NfE1-2` and `3`);
Pashov (`execution-trace-agent.md`; `x-ray/references/threats.md`, callback reentrancy); Zealynx Krait
(`.claude/skills/krait/detector/modules/token-flow-tracing.md`). Repositories and licences are in
[ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "This skill": the class was added here, and no
firm's checklist is cited for it. "No single firm cited": the class sits in the area of the lists above, and no firm
is named for this exact shape.

**A design that removes most of this file.** One lock for the whole contract, taken by every entry point that writes,
and read by every view that prices something. A lock per function leaves the cross-function class open.

## Entering the contract again

### State is final before foreign code runs, and every entry point shares one lock

**The property.** When code the contract does not control starts running, no entry point of the contract can act on a
state that is still going to change in this call.

**How it breaks.**
- Classic: the balance is zeroed after the payment, and the payee's `receive()` calls `withdraw` again.
- Cross-function: `withdraw` is guarded, and the callback enters `transfer` or `borrow`, which share the same balance
  and have no guard.
- A list argument names the same item twice in one call, which acts on the item twice with no callback at all.

**How to test it.** Arm a re-entrant actor (`test/kit/HostileActors.sol`) and a re-entrant token
(`test/kit/HostileTokens.sol`) at EACH point where your contract calls out. From each point, try EVERY entry point
that writes. Assert the guard's typed error and unchanged books. Name an item twice in every list argument and assert
the typed refusal. Control: the same flow with the actor unarmed lands and pays the same.

**Raised by.** The section's lists.

### A second contract that reads this one meets a settled state

**The property.** Contracts of one system (a vault and its rewards contract, a pool and its router) do not read each
other's words in the middle of an update.

**How it breaks.** The vault pays a user before it tells the rewards contract about the new balance. The user's
callback claims from the rewards contract, which still sees the old balance. Each contract has its own guard, and
neither guard is tripped.

**How to test it.** From each callback point of contract A, call every entry point of each contract B that reads A.
Assert a refusal, or the same payment as the control in which the call to B is made after A's call has ended.

**Raised by.** The section's lists.

### A view that prices something never answers from the middle of an update

**The property.** During a call, every value view answers the settled figure, or refuses.

**How it breaks.** Read-only reentrancy: a withdrawal burns the shares, pays the first of two tokens, and hands
control to the payee before it pays the second. In that moment `pricePerShare()` is wrong. A lending market that reads
it lends too much, and your own contract loses nothing, so your tests stay green.

**How to test it.** From inside each callback, call each value view and assert that it reverts with the guard's error
or equals one of the two settled values, the one before or the one after the call. Between those two, no other number
is acceptable. Control: the same view read before and after.

**Raised by.** The section's lists.

### Ownership does not move in the middle of an exit

**The property.** An exit that pays in several steps pays the owner it resolved at the start, or it refuses when the
owner has changed.

**How it breaks.** A position is an NFT, and the guard covers the protocol but not the NFT's `transferFrom`. The owner
is a contract: during the first payout it sells the position to a buyer. The later steps then burn or pay what the
buyer already paid for.
**A design that removes it.** Freeze the position's token before the first value leaves; or pay everything to the
owner resolved once; or read the owner again after the last payout and revert when it changed.

**How to test it.** An owner contract that transfers the position from its `receive()` at EACH payout of EACH exit.
Assert that the sale fails, or the exit reverts, or the buyer ends with the full principal. Control: an owner that
only accepts the money.

**Raised by.** No single firm cited.

### Principal is out and booked before any other asset is paid

**The property.** An exit removes the caller's liquidity or principal from the venue, and books it, before it pays any
asset whose code can run.

**How it breaks.** The exit pays the rewards first, while the user's liquidity still sits in a pool. A reward token's
transfer code swaps in that pool, or donates to it. The removal that follows happens at a moved price, the caller's
minimum amounts refuse it, or it carries fees that were not there when the amounts were computed.

**How to test it.** A reward token that donates to the pool from inside its own transfer, and one that swaps in it,
named in the exit. Assert that the exit lands and pays what the control pays. Then arm the same token on its way IN
and assert that the intake is refused with nothing moved. Control: the plain reward token.

**Raised by.** This skill.

## Context that is held for the length of a call

### A path without the lock does not move the open call's context

**The property.** A contract that keeps "which market, which account, which book am I on" in transient storage for the
length of a call lets no other entry change that word while the call is open.

**How it breaks.** The main entry points are locked. An entry an outsider can reach WITHOUT the lock (a token's
transfer hook that notifies the contract, an NFT's `_update`, a registry callback) selects its own market and does not
put the old one back. Every later read and write of the open call lands in the wrong market: a rate read from another
market's curve, a record closed on the wrong book. The trigger is the same foreign code that runs inside a payout.
**The rule.** Every body that selects a context restores the one it found, on every return, the early return included.
An entry without the lock refuses while a call is open, unless its write needs no context.

**How to test it.** From inside each payout of each entry point, trigger the unlocked entry on ANOTHER market. Assert
the open call's own figures to the unit against a control without the trigger, and assert that the other market
received nothing.

**Raised by.** No single firm cited.

### A selected context is restored when bodies nest

**The property.** After an inner body has run on another context, the outer body writes to its own context.

**How it breaks.** The same rule fails with no unlocked entry at all. A body that selects a market and returns without
restoring is safe while every caller already sits on that market. It becomes a write into the wrong market on the day
it runs INSIDE another body of the same kind. The nesting is often refused on one path and possible on another,
through a third party: a plug-in whose work pokes another plug-in's public function, a swap in a pool whose hook acts
on the swap. The outer body's next write then credits the record with the SAME key in the other market, or reverts
when that market has no such key.
**Two defences, both.** (1) Every body that selects a context restores what it found, whether or not a caller needs it
today. (2) After foreign code has run inside a body, the body reads its context again from the record it owns (the
pool's, the position's) before its next write.

**How to test it.** An honest outer plug-in whose work reaches an honest inner one on another context: the outer
figures equal a control from the same snapshot without the poke, and the record with the same key in the other context
receives nothing. Then the variants: an inner context with NO record of the outer key; the same context under another
key; two levels across three contexts that share one key; the nesting in the first of two legs; an entry point on
another context later in the same transaction. Read the selection word itself before and after each entry. Then grep
every write of the context word for its matching restore.

**Raised by.** No single firm cited.

## Windows and cached amounts

### Nothing else is counted in a balance measured around a foreign call

**The property.** A balance measured before and after a third party's transfer counts only that transfer.

**How it breaks.** A token that calls its sender back during `transferFrom` lets the payer make a second deposit
inside the first one's window. The first deposit's measurement counts the second one's tokens too.

**How to test it.** A payer contract that deposits again from inside the token's callback. Assert that the second
deposit is refused, or that the sum of the two credits equals the rise of the balance. Control: two deposits, one
after the other. Measure only inside the receiver's own guard; see also "A measured take counts its own units once" in
[03-measured-deltas-and-token-weirdness.md](03-measured-deltas-and-token-weirdness.md).

**Raised by.** No single firm cited.

### An amount leaves storage before the first external call of any kind, `approve` included

**The property.** A function that spends a stored bucket takes the amount out of storage before it calls any token,
any router or any oracle.

**How it breaks.** A flush reads the bucket, calls `token.approve(router, amount)`, swaps, and sets the bucket to zero
at the end. `approve` is an external call too: a hostile token re-enters the flush from inside it, and the same amount
is routed twice.

```solidity
uint256 amount = bucket[token];
bucket[token] = 0;                    // out of storage first
IERC20(token).approve(router, amount); // the token's code runs here
```

**How to test it.** A token whose `approve` calls the flush again. Assert the guard's error, or that the second pass
finds zero and routes nothing. Control: the same flush with a plain token routes the bucket once.

**Raised by.** No single firm cited.

## Fallbacks chosen by a failure

### A caught failure leaves the value with the same owners

**The property.** A step that is allowed to fail (a purchase inside a swap, a compound inside a harvest) leaves the
money of the failed step booked to the parties it belonged to.

**How it breaks.** The `catch` cannot tell an honest refusal from a failure that a third party engineered, or from a
callee that burned the gas it was given. If the failed slice is folded into the payout of whoever the caller chose,
making the step fail becomes profitable.
**The rule.** Decide what happens to the failed slice (keep it booked for the next call) and never give it to someone
the caller picks. Do not call code a third party chose on somebody else's exit. Do not cap the call's gas: the reasons
are in [07-dos-and-griefing.md](07-dos-and-griefing.md).

**How to test it.** Make the step fail in each way you can (the callee reverts, the callee burns its gas, a third
party moves the state it needs) and assert that the slice is still booked to its owners each time, to the unit.
Control: the step succeeds, and the same owners hold the same value in the other form.

**Raised by.** No single firm cited.

### A path is chosen from state, not from a failure the caller can cause

**The property.** When a function has a preferred path and a fallback, the choice depends on what is stored, never on
whether the preferred path reverted.

**How it breaks.** `try this.depositWithOptions(...) {} catch { _plainDeposit(...); }`. The caller hands the call just
enough gas for the preferred path to run out and the fallback to land. The caller picks the path, and may prefer the
fallback.
**A design that removes it.** Read the state before anything moves (does the named market exist, is it of the right
kind), choose the path, and let any refusal of the chosen path revert the whole call.

**How to test it.** For each missing record, the fallback lands. For each refusal of the chosen path, the call
reverts, the funds stay where they were, and the same call lands once the cause is gone. Then sweep the caller's gas
limit: no limit changes which path a given state takes. Control: ample gas.

**Raised by.** No single firm cited.

### A path chosen because a record exists also checks whose record it is

**The property.** Instructions that name a record by its id carry something a stranger cannot forge (the creator's
address, a key derived from the content), and the path is taken only when it matches.

**How it breaks.** Ids are running numbers that anyone can create. Instructions written in advance say "deposit into
market 42 when it exists, else hold the funds". A stranger creates markets until number 42 is theirs, with their own
fees and their own oracle, and the instructions follow it. Choosing from state closes the gas class above and opens
this one unless the record's identity is bound.

**How to test it.** Run the same instructions before and after a stranger creates the named id with its own terms.
Assert that the stranger gains nothing beyond what any user gains. Control: the record the author meant exists, and
the instructions land there.

**Raised by.** This skill.
