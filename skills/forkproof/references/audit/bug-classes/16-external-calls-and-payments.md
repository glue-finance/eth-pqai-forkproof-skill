# External calls and payments

**What this file is for:** the bug classes of a contract that calls other code or pays somebody: who runs code in
whose call, what a refusal does, and where the value rests afterwards.

**Open next:** [04-reentrancy.md](04-reentrancy.md) for what a called contract can enter,
[07-dos-and-griefing.md](07-dos-and-griefing.md) for calls that fail on purpose,
[03-measured-deltas-and-token-weirdness.md](03-measured-deltas-and-token-weirdness.md) for what arrives, [the
index](../bug-classes.md).

**Applies when:** always. A token transfer is an external call too.

**The section's lists.** QuillShield `plugins/external-call-safety` (`references/call-safety-patterns.md`); Cyfrin
`SOL-Basics-Payment-1` to `SOL-Basics-Payment-7`, `SOL-EC-4` to `SOL-EC-14`, `SOL-LL-1` to `SOL-LL-5`,
`SOL-Basics-AL-11`; Hexens, the ETH-send and low-level-call recipes
(`skills/glider-query-writing/references/recipes.md`); Pashov `periphery-agent.md`, `trust-gap-agent.md`. They raise
the seven classes of part 1 together. Repositories and licences are in [ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "This skill": the class was added here, and no
firm's checklist is cited for it. "No single firm cited": the class sits in the area of the lists above, and no firm
is named for this exact shape.

**The rule behind this file.** Three questions decide each payment: who chose the payee, whose call runs the payee's
code, and where the value rests if the payee refuses. The answers that stay safe:

| Payee | Whose choice | How to pay | If it refuses |
| --- | --- | --- | --- |
| the caller itself | the caller's | push to its wallet, as the last step, or credit a balance it withdraws | credit the balance and let the call land, or revert the whole call; write down which |
| a recipient the caller names | the caller's | the same: the recipient's code is the caller's risk | the same |
| a payee nobody chose in this call (a fee recipient, a beneficiary) | nobody's | credit a balance it withdraws; never run its code | cannot refuse |

A fix is never a gas cap, a stipend or a `gasleft()` threshold. See [07-dos-and-griefing.md](07-dos-and-griefing.md).

## Contents

- [1. Seven basic properties of a call](#1-seven-basic-properties-of-a-call)
  - [A payee that refuses its payment stops nobody else](#a-payee-that-refuses-its-payment-stops-nobody-else)
  - [No payment depends on a fixed amount of gas](#no-payment-depends-on-a-fixed-amount-of-gas)
  - [The result of every low-level call is checked](#the-result-of-every-low-level-call-is-checked)
  - [The size of an answer is not the callee's choice](#the-size-of-an-answer-is-not-the-callees-choice)
  - [A call to an address without code is not a success](#a-call-to-an-address-without-code-is-not-a-success)
  - [`msg.value` is spent once](#msgvalue-is-spent-once)
  - [Every coin that can enter can leave](#every-coin-that-can-enter-can-leave)
- [2. Who is paid, where, and whose code runs](#2-who-is-paid-where-and-whose-code-runs)
  - [The beneficiary can use what it was credited](#the-beneficiary-can-use-what-it-was-credited)
  - [A third party's code never runs inside somebody else's call](#a-third-partys-code-never-runs-inside-somebody-elses-call)
  - [A recipient the caller named cannot stop the call or change its result](#a-recipient-the-caller-named-cannot-stop-the-call-or-change-its-result)
  - [A payee nobody chose in the call is credited, never pushed to](#a-payee-nobody-chose-in-the-call-is-credited-never-pushed-to)
  - [A stranger does not choose where another person is paid](#a-stranger-does-not-choose-where-another-person-is-paid)
  - [The contract is never its own payee](#the-contract-is-never-its-own-payee)
  - [Change goes back to who paid, last, and only the exact amount](#change-goes-back-to-who-paid-last-and-only-the-exact-amount)
- [3. Shared balances and sweeps](#3-shared-balances-and-sweeps)
  - [A stray unit on a router stops nobody](#a-stray-unit-on-a-router-stops-nobody)
  - [Funds kept for one party are out of reach of another party's call](#funds-kept-for-one-party-are-out-of-reach-of-another-partys-call)
  - [Two balances of one person leave by two independent ways](#two-balances-of-one-person-leave-by-two-independent-ways)
- [4. What the call reports, and other protocols' settlement](#4-what-the-call-reports-and-other-protocols-settlement)
  - [A callback receives every argument its interface documents](#a-callback-receives-every-argument-its-interface-documents)
  - [What is recorded after a payment is what was true before it](#what-is-recorded-after-a-payment-is-what-was-true-before-it)
  - [The events of a call add up](#the-events-of-a-call-add-up)
  - [An open settlement of somebody else does not stop a payment](#an-open-settlement-of-somebody-else-does-not-stop-a-payment)

## 1. Seven basic properties of a call

### A payee that refuses its payment stops nobody else

**The property.** One recipient that reverts cannot hold a call that pays or serves other people.

**How it breaks.** `distribute` loops over recipients and pushes to each. An auction refunds the previous bidder
inside `bid`, and a bidder that is a contract without `receive` cannot be outbid any more.

**How to test it.** Put a receiver that reverts (`test/kit/HostileActors.sol`) in each payee role, and a blocklisted
address for a token. Assert that every other payee receives the control's amount, and that the refused part rests
where the documents say.

**Raised by.** The section's lists.

### No payment depends on a fixed amount of gas

**The property.** A payment lands for every honest recipient, whatever its `receive` costs.

**How it breaks.** `transfer` and `send` give the recipient 2,300 gas. A smart-contract wallet needs more, and the
payment reverts. A `{gas: N}` written by hand has the same fault, and a change of gas prices can break it later in a
contract that cannot be changed.

**How to test it.** Search the source for `.transfer(`, `.send(` and `gas:`. Pay a recipient whose `receive` writes a
storage word: the payment lands.

**Only with.** `native`

**Proved by.** `GAS-2`, `GAS-3`

**Raised by.** The section's lists.

### The result of every low-level call is checked

**The property.** No code continues as if a call had succeeded when it failed.

**How it breaks.** `target.call(data);` ignores the returned `bool`, and the books record a payment that never
happened. A token that returns `false` and does not revert has the same effect.

**How to test it.** Make each called contract revert, and use the token of `test/kit/HostileTokens.sol` that returns
`false`. Assert that the call reverts, or that the books and the events say "not paid".

**Only with.** `lowcall`

**Proved by.** `CALL-2`

**Raised by.** The section's lists.

### The size of an answer is not the callee's choice

**The property.** A callee cannot make its caller pay for copying a huge answer.

**How it breaks.** `(bool ok, bytes memory data) = target.call(...)` copies everything the callee returns, also when
`data` is never used. A hostile callee returns or reverts with megabytes and consumes the caller's gas.
**A design that removes it.** Read a fixed number of words in assembly from a callee you do not trust.

**How to test it.** Use the receiver of `test/kit/HostileActors.sol` that returns huge data, once as a success and
once as a revert. Assert that the outcome equals the one with a small answer.

**Raised by.** The section's lists.

### A call to an address without code is not a success

**The property.** The contract knows that there is code at an address before it takes an empty success as an answer.

**How it breaks.** A low-level call to an account without code succeeds and returns nothing. A token that is not
deployed yet, or was mistyped, "accepts" a transfer, and the depositor is credited for nothing.

**How to test it.** Name an address without code in every argument and setting that takes a contract. Assert the typed
refusal, with nothing booked.

**Only with.** `lowcall`

**Raised by.** The section's lists.

### `msg.value` is spent once

**The property.** The coin sent with a call is counted for one purpose.

**How it breaks.** A loop or a multicall reads `msg.value` in every iteration, so one coin pays for every item. In a
multicall that uses `delegatecall`, each inner call sees the same `msg.value`.

**How to test it.** Call each payable entry point through the batch function twice with the value of one, and assert
the refusal. Send one unit more and one unit less than the exact amount to every payable entry point: refused. Send
any value to an entry point that is paid in a token: refused.

**Only with.** `native`

**Raised by.** The section's lists.

### Every coin that can enter can leave

**The property.** No path leaves native coin in the contract with nobody able to take it out.

**How it breaks.** The contract has an open `receive()` for one internal flow, and anyone who sends coin to it by
mistake loses it. Or it accepts coin through a payable function that does not book it.
**A design that removes it.** No `receive()` at all, when the coin only comes in with a payable entry point. Or a
`receive()` that accepts one named sender and refuses the others.

**How to test it.** Send coin with no call data from every kind of sender: refused, or it can be withdrawn by the
party the documents name. Invariant, with its coverage walk: the booked coin is never above the balance. Do not assert
that they are equal, because coin can reach an address without running its code.

**Only with.** `native`

**Raised by.** The section's lists.

## 2. Who is paid, where, and whose code runs

### The beneficiary can use what it was credited

**The property.** For every form of payment the app offers, the final beneficiary can spend what it received.

**How it breaks.** A wallet balance and a credit inside a settlement contract are two different assets for the
application that receives them. The app credits a contract that has no way to withdraw a credit. The transaction is a
success and the value cannot be used.

**How to test it.** For each form of payment, check which account owns the receipt, and which account can use it
through the interface it really has. Spend the credit in the next payment and compare the result with a wallet-funded
payment from the same snapshot. A successful withdrawal to a wallet shows nothing about the credit.

**Raised by.** No single firm cited.

### A third party's code never runs inside somebody else's call

**The property.** Paying a third party does not run its code in the call of a user who did not choose it.

**How it breaks.** A withdrawal pays a referral fee in native coin. The referrer is a contract. Its `receive` reverts,
consumes the gas or re-enters, inside the withdrawal of another person.
**A design that removes it.** Credit the third party a balance it withdraws. Native coin leaves only to the person who
asked for it in their own call, or to a payee whose payer chose to bear its code.

**How to test it.** For each payout in each entry point, make the payee a contract that reverts on any call, and
assert that it was credited exactly what the control (an ordinary account) receives, that the user's call landed, and
that the payee's code did not run.

**Raised by.** No single firm cited.

### A recipient the caller named cannot stop the call or change its result

**The property.** When a caller names a recipient, the recipient's code runs at the caller's own risk, and the
contract stays correct whatever that code does.

**How it breaks.** The recipient's `receive` reverts, re-enters an entry point, trades on a market the contract is in
the middle of using, or transfers away the position that is being paid from.

**How to test it.** On every entry point that takes a recipient, use one that reverts, one that re-enters each entry
point, one that trades, and one that sells the position (a contract that owns it). Each has an ordinary account as its
control. Assert: a refusal is credited to the recipient, or the call reverts whole, as documented. A re-entered entry
point is refused. An entry point that pays from a transferable position reads the owner again after its last payment,
and refuses the whole call when the owner changed.

**Raised by.** No single firm cited.

### A payee nobody chose in the call is credited, never pushed to

**The property.** No permissionless entry point transfers to a payee that nobody chose in that call.

**How it breaks.** Anyone may call `harvest`, and it transfers the fee to a stored recipient. The recipient's code
runs in a stranger's call: it can refuse and stop the harvest for everyone.

**How to test it.** Press each permissionless entry point as a stranger who asks for a wallet payment, against a payee
whose code reverts. Assert that the payee was credited and that the call landed. An exception, such as an owner who
allowed others to act for them and is paid in their wallet, is written down with what it costs the caller, and a
refusal by that owner is credited to that owner.

**Raised by.** No single firm cited.

### A stranger does not choose where another person is paid

**The property.** The caller's choice of recipient and form reaches only what the caller itself is paid.

**How it breaks.** `claimFor(user, asCredit)` lets a stranger decide that `user` is paid in a form that `user` cannot
spend: a freeze of the reward.

**How to test it.** Call every permissionless payout as a stranger with every value of the destination arguments.
Assert that the third party is paid at the place and in the form it chose, or in the one the documents fix, and that
the caller's choice moved only the caller's own fee.

**Raised by.** No single firm cited.

### The contract is never its own payee

**The property.** No entry point that pays accepts the app's own addresses, or any address whose receipt nobody can
use.

**How it breaks.** A caller names the vault itself as the recipient. The books fall by the amount, the value stays in
the contract, and it belongs to nobody. The same holds for the settlement contract that holds the app's credits, and
for the app's sibling contracts.

**How to test it.** Name each contract of the system, and the contract that holds its funds, as the recipient of every
entry point that pays, and as the owner of every position: refused with the typed error.

**Raised by.** No single firm cited.

### Change goes back to who paid, last, and only the exact amount

**The property.** Excess or unused value returns to the payer, after every word of the call was written, and no dust
stays for a later caller.

**How it breaks.** An entry point refunds in the middle of its work and runs the caller's code there. Or it leaves
unused tokens in the contract, and the next caller of a "sweep what is here" function takes them. Or it sends the
change to the owner that the call names, and not to the caller that paid.
**A design that removes it.** Take the exact value and refuse any difference. Where a rest cannot be avoided (a
liquidity add takes less than offered), return it as the last step, or credit it.

**How to test it.** Leave a rest on purpose, with the payer and the named owner being different accounts. Assert who
received it and that the contract holds nothing. Re-enter from the refund: refused. A payer that refuses the refund
gets the documented outcome.

**Raised by.** No single firm cited.

## 3. Shared balances and sweeps

### A stray unit on a router stops nobody

**The property.** A sweep moves what this call produced, and a leftover of somebody else cannot make it revert.

**How it breaks.** A stateless router sends its whole balance to the caller after every call. A stranger leaves one
wei on it. A caller that cannot receive the coin now fails on every call, although its own call produced no coin.

**How to test it.** Leave one unit of each currency on the router as a stranger. Call the router from a contract that
refuses that currency, with a plan that does not use it: the call lands, and the stray stays or is ignored.

**Raised by.** No single firm cited.

### Funds kept for one party are out of reach of another party's call

**The property.** A permissionless entry point that moves "whatever is here" moves only what arrived for the current
call.

**How it breaks.** A router keeps failed deliveries for a later retry, on the same token balance that a public `route`
measures and sends. The first stranger who calls `route` with a refund address of its own takes every kept amount. The
per-user records survive, with nothing behind them.
**A design that removes it.** Keep one total per asset of everything that is held for others, raise and lower it
together with each per-party record, and let the public entry point move only the balance above it. The same total
fixes the receiving side: what arrived is the balance above what is kept, so a token with a transfer fee is booked as
it arrived, an arrival of nothing books nothing, and an announced amount is never trusted.

**How to test it.** Keep one delivery. As a stranger, call the public entry point after pushing nothing: refused. Push
one unit: exactly that unit moves. The control is the same with nothing kept. Retry two kept amounts of one token
separately, and assert that the total falls by exactly each. Use a token that taxes its transfer, one that takes
everything, and one that burns on arrival. Re-enter the retry from inside its own transfer: it reads a total that was
already lowered.

**Raised by.** No single firm cited.

### Two balances of one person leave by two independent ways

**The property.** A refusal of one asset or of one form of balance does not hold the other.

**How it breaks.** A sweep first moves the wallet balance of a token and then the credit of the same token. The token
refuses one unit, the call reverts, and the credit waits behind it.

**How to test it.** Block the address at the token, then take out each balance with its own call. The one that does
not need the refused transfer lands.

**Raised by.** No single firm cited.

## 4. What the call reports, and other protocols' settlement

### A callback receives every argument its interface documents

**The property.** Each call site passes what the interface says the argument carries.

**How it breaks.** The interface promises the list of token ids that are being redeemed. One call site passes an empty
array. Every rule per id that a builder wrote in the callback becomes a no-op that lets everything through.

**How to test it.** Record the arguments in a mock callback at every call site and compare each one with the
documented meaning: the ids, the amount, the recipient, the payer.

**Raised by.** No single firm cited.

### What is recorded after a payment is what was true before it

**The property.** An event or a book entry written after a push names the party and the amount that the push used.

**How it breaks.** The contract pays the recipient, whose code changes the stored recipient. The contract then reads
the stored field again for the event, and names an address that was never paid.

**How to test it.** Let the recipient change every stored field it can reach from inside the payment. Assert that the
event and the books name the paid address and the paid amount.

**Raised by.** No single firm cited.

### The events of a call add up

**The property.** An indexer that reads only the logs can rebuild every movement of the call.

**How it breaks.** The call emits one gross figure and several delivery events. Their sum is short by a tax or a fee
that exists only in a local variable, and nobody can tell where the difference went.

**How to test it.** For each entry point, sum the delivery events, the fee events and the refund events, and compare
the sum with the gross figure and with the measured balance changes, to the unit. Repeat with a token that taxes its
transfers.

**Raised by.** No single firm cited.

### An open settlement of somebody else does not stop a payment

**The property.** A payment into a settlement contract works whatever another caller left open in the same
transaction.

**How it breaks.** Example, for a contract that settles with Uniswap v4: the `sync(token)` of the `PoolManager` is
open to anyone and stays set until a settlement. A payer that settles the native coin without calling `sync` first is
refused when a currency was left open earlier in the same transaction.

**How to test it.** In one transaction leave a settlement of another token open as a stranger, then pay through your
own entry point in a token and in the native coin: both land. Both ways of paying start in the same way, and `sync`,
the transfer and `settle` stand next to each other in the code.

**Raised by.** No single firm cited.
