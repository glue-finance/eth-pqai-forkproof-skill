# Measured deltas and token weirdness

**What this file is for:** the bug classes of moving tokens: what a contract books when a token does not do what the
transfer call said, on the way in, on the way out and in a burn.
**Open next:** [04-reentrancy.md](04-reentrancy.md) (a token's code can call you back), then
[../../testing/worlds.md](../../testing/worlds.md) (the hostile tokens and where to aim each one).

**Applies when:** your contract receives, holds, sends or burns a token it did not write, or the native coin. If the
only token it ever touches is one plain token you deployed yourself, only the classes on custody buckets and on what
an entry point reports apply.

## Contents

- [Tokens as they really are](#tokens-as-they-really-are)
  - [What a pull books is what arrived](#what-a-pull-books-is-what-arrived)
  - [A transfer's answer is checked, and a missing answer is accepted](#a-transfers-answer-is-checked-and-a-missing-answer-is-accepted)
  - [Decimals are read, bounded and used, never assumed](#decimals-are-read-bounded-and-used-never-assumed)
  - [The books hold when a balance moves without a transfer](#the-books-hold-when-a-balance-moves-without-a-transfer)
  - [A token that stops transferring stops only its own paths](#a-token-that-stops-transferring-stops-only-its-own-paths)
  - [Allowances, transfer maximums and second addresses are handled](#allowances-transfer-maximums-and-second-addresses-are-handled)
  - [An exit works after a token has changed its behaviour](#an-exit-works-after-a-token-has-changed-its-behaviour)
- [The two sides of a pull or a payout](#the-two-sides-of-a-pull-or-a-payout)
  - [Slippage limits judge the venue's figures, and payouts forward what was measured](#slippage-limits-judge-the-venues-figures-and-payouts-forward-what-was-measured)
  - [A second attempt to pull happens only after a refusal](#a-second-attempt-to-pull-happens-only-after-a-refusal)
  - [A measured take counts its own units once](#a-measured-take-counts-its-own-units-once)
  - [An amount another contract declares is paid only up to what was measured](#an-amount-another-contract-declares-is-paid-only-up-to-what-was-measured)
  - [The step after a measured move uses the measured amount](#the-step-after-a-measured-move-uses-the-measured-amount)
  - [A step is capped at the caller's own bucket, not at the contract's whole balance](#a-step-is-capped-at-the-callers-own-bucket-not-at-the-contracts-whole-balance)
  - [A balance that cannot be read is not a balance that did not change](#a-balance-that-cannot-be-read-is-not-a-balance-that-did-not-change)
- [Tokens inside somebody else's accounting](#tokens-inside-somebody-elses-accounting)
  - [One asset has one name inside a call](#one-asset-has-one-name-inside-a-call)
  - [A payment into a settlement contract is settled from the measured amount](#a-payment-into-a-settlement-contract-is-settled-from-the-measured-amount)
  - [A plug-in books what reached its own balance, not what it was offered](#a-plug-in-books-what-reached-its-own-balance-not-what-it-was-offered)
  - [A token is admitted by the check the rest of the pipeline needs](#a-token-is-admitted-by-the-check-the-rest-of-the-pipeline-needs)
- [Burns](#burns)
  - [A burn that somebody else's call carries has a last resort](#a-burn-that-somebody-elses-call-carries-has-a-last-resort)
  - [A burn is credited with what was destroyed, not with what left](#a-burn-is-credited-with-what-was-destroyed-not-with-what-left)
  - [A burn is measured at every address the protocol counts as destroyed](#a-burn-is-measured-at-every-address-the-protocol-counts-as-destroyed)
  - [What an entry point reports is what happened](#what-an-entry-point-reports-is-what-happened)

**The section's lists.** Trail of Bits (`plugins/building-secure-contracts/skills/token-integration-analyzer`);
QuillShield (`plugins/external-call-safety/references/weird-erc20.md`); Cyfrin (`SOL-Token-FE-1` to `16`,
`SOL-Defi-General-1` and `9`, `SOL-AM-DOSA-3` and `5`); Pashov (`x-ray/references/threats.md`, the token assumption
matrix); Zealynx Krait (`checklist/frameworks/*`, the token verticals); Panther (`defi/defi-math-precision.md`).
Repositories and licences are in [ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "This skill": the class was added here, and no
firm's checklist is cited for it. "No single firm cited": the class sits in the area of the lists above, and no firm
is named for this exact shape.

**When a hostile token is a finding.** A token built to attack its own holders harms its own users. The question for
each class below is whether the token can take value from anyone ELSE, or stop a path that is not its own.

## Tokens as they really are

### What a pull books is what arrived

**The property.** A deposit is credited with the rise of the contract's own balance around the transfer, never with
the amount named in the call.

**How it breaks.** A token takes a fee on transfer. The vault asks for 100, receives 98 and credits 100. The last
users to withdraw are paid out of other people's deposits, and then nobody can be paid.

```solidity
uint256 before = token.balanceOf(address(this));
token.safeTransferFrom(msg.sender, address(this), amount);
uint256 received = token.balanceOf(address(this)) - before;
if (received == 0) revert NothingReceived();
```

**How to test it.** With a fee-on-transfer token of `test/kit/HostileTokens.sol`, deposit through every entry point
that pulls, and assert that the credit equals the measured rise and that the sum of the books equals the contract's
balance after every step. Control: the plain token, credited the whole amount.

**Raised by.** The section's lists.

### A transfer's answer is checked, and a missing answer is accepted

**The property.** A transfer counts as done only when the token did not revert and answered either nothing or `true`;
an address with no code is not a token.

**How it breaks.**
- The code ignores the returned `false`, and a transfer that did nothing is booked as paid.
- The code requires a returned `bool`, and a token that returns nothing can never be used.
- A low-level call to an address with no code succeeds, and a deposit of a token that does not exist is credited.

**How to test it.** Aim three tokens at every entry point that moves value: one that returns `false`, one that returns
nothing, and an address with no code. Assert a typed refusal for the first and the last, with unchanged books, and
that the second lands exactly as the plain token does (the control).

**Raised by.** The section's lists.

### Decimals are read, bounded and used, never assumed

**The property.** No formula assumes 18 decimals, and a token whose decimals the math cannot carry is refused where it
enters the system.

**How it breaks.** A constant `1e18` prices a token of 6 decimals a trillion times wrong. A token of 30 decimals
overflows a narrow accumulator months after it was listed.

**How to test it.** Run the main life of the app (deposit, accrue, quote, withdraw) with tokens of 2, 6, 18 and 24
decimals, and with your widest admitted value, and assert that quote equals execution at each. One past the widest
value is refused with the typed error at every entry point that admits a token. Control: the 18-decimal run.

**Raised by.** The section's lists.

### The books hold when a balance moves without a transfer

**The property.** A token whose balances rise or fall by themselves (a rebase, a slash, an interest-bearing balance)
is refused, or wrapped, or its change belongs to a stated party.

**How it breaks.** The vault stores nominal amounts of a token that rebases downwards. The books promise more than the
contract holds, and the first users to leave are paid in full at the expense of the last.

**How to test it.** Open positions for two users, rebase the token down and then up, and assert who bears each change
against the documented rule; every user can leave, and the sum paid never exceeds the balance. Control: the same life
with no rebase.

**Raised by.** The section's lists.

### A token that stops transferring stops only its own paths

**The property.** A pause, or a blocklist that names a user or the contract, holds only the calls that must move that
token. Every other asset and every other user goes on.

**How it breaks.** An exit pays five reward tokens in one loop. One of them blocks the user, the loop reverts, and the
user's principal, in another token, cannot leave.

**How to test it.** With a freezable token of `test/kit/HostileTokens.sol`, open positions of several users across
several assets, freeze one asset, and run every exit. Assert that each call that does not need the frozen asset lands,
and that the frozen part is still owed and is paid once the token works again. Control: nothing frozen.

**Raised by.** The section's lists.

### Allowances, transfer maximums and second addresses are handled

**The property.** The contract works with a token that refuses to change a non-zero allowance to another non-zero one,
with a token that treats the largest amount in a special way, and with a token reachable at two addresses.

**How it breaks.**
- A second `approve` of a non-zero amount reverts on tokens that require a reset to zero first, so the second use of
  an integration is stuck.
- A changed allowance is spent twice by the spender: once at the old value and once at the new one.
- A token reads the largest `uint256` as "my whole balance", so the contract books an amount that never moved.
- "The user may sweep any token except the vault's asset" is checked by address, and the asset has a second address.

**How to test it.** Use a token with a strict `approve` and run every flow that approves TWICE. Pass the largest
`uint256` as the amount at every entry point and assert the measured credit or the refusal. For a sweep function,
assert the asset's BALANCE before and after, never only the address check. Control: the plain token through the same
flows.

**Raised by.** The section's lists.

### An exit works after a token has changed its behaviour

**The property.** Every exit measures what moves and depends on nothing that a token can stop doing after people have
entered.

**How it breaks.** A check at the entrance refuses weird tokens, and the exits are written as if every admitted token
stayed good. Later the token switches on a transfer tax, refuses transfers for a while, or loses a view it had
(`decimals()`). The exit reads that view, or requires the exact amount to arrive, and every position is held.

**How to test it.** Open on a well-behaved token, switch it to hostile (tax on, pause on, view reverting), then run
every exit. Assert that the principal leaves, or that it leaves once the token behaves again, and that no user of
another asset is held. Control: the same exits with no switch.

**Raised by.** No single firm cited.

## The two sides of a pull or a payout

### Slippage limits judge the venue's figures, and payouts forward what was measured

**The property.** On an exit that removes liquidity from a pool and forwards the two tokens, the caller's minimum
amounts are compared with what the POOL says it returned, and the user is sent what the contract measured on its own
balance.

**How it breaks.** The two numbers have different jobs: the minimum is a signal of a manipulated price, the measured
amount is what exists. A minimum compared with the measured figure is tripped by a transfer tax that has nothing to do
with the price, and the exit is refused. A payout of the pool's figure asks for tokens that never arrived, and the
exit reverts or is paid out of other users' balance.

**How to test it.** Open a position, switch a transfer tax on for one leg, then exit with minimums set just under the
pool's figures. Assert that the exit lands and pays the measured amounts, and that a bystander's balance is unchanged.
Repeat on the other leg. Control: a real price move past the minimum is refused.

**Raised by.** No single firm cited.

### A second attempt to pull happens only after a refusal

**The property.** A fallback that pulls the payer's money another way runs only when the first transfer REFUSED (the
token reverted or answered `false`, so nothing moved). A transfer the token accepted and that delivered nothing is an
error, and the token is not asked again.

**How it breaks.** The first pull "failed" because the balance did not rise. In fact a token that burns on transfer,
or taxes 100%, took the amount and delivered nothing. The fallback pulls a second time and the payer pays twice.

**How to test it.** Use a token that accepts the transfer and delivers nothing. Assert the typed error for "nothing
received", that exactly one `transferFrom` was made, and that nothing changed. Control, last in the same body: the
plain token lands with exactly one `transferFrom` (`vm.expectCall` with a count; those counts survive a state revert,
so the control that uses them runs last).

**Raised by.** This skill.

### A measured take counts its own units once

**The property.** A take measured as "my balance after, less my balance before" books only the units of that take.
Units that another frame moved in during the same window, and booked for itself, are subtracted.

**How it breaks.** The token's own transfer calls back and runs a second operation that sends more of the same token
to the contract: a donation, a second deposit, a purchase. Both operations measure the same rise, and the same units
are booked twice.
**A design that removes it.** Keep one total of everything the contract has booked of the token. The take's own
arrival is the rise of the balance less the rise of that total inside the window. Units nobody else booked are the
take's, so a token that adds units on arrival is booked at what landed. Where nothing needs to run inside the window,
a re-entrancy guard on every entry point that moves the token closes the class too.

**How to test it.** A token whose transfer to the contract runs a second booked operation of the same token. Assert
that each operation books its own units, and that the sum of the books equals the balance. Control: the same take with
the nested call switched off.

**Raised by.** This skill.

### An amount another contract declares is paid only up to what was measured

**The property.** A figure another contract RETURNS is a claim, not a receipt. A payment made on it is at most
`min(declared, measured at the receiver)`.

**How it breaks.** The vault asks a strategy to return funds; the strategy answers "100 returned" and sent 60. The
vault pays the user 100 out of a balance that also holds other users' money. The inverse holds for credits: a credit
computed as the whole change of a balance counts anything a third party sent inside the window.

**How to test it.** A mock peer that declares more than it sends, beside a second funded user. Assert that the caller
is paid what arrived and that the second user's claim and the contract's balance for it are untouched. Then a third
party sends tokens inside the window: assert that they are not credited to the caller. Control: an honest peer.

**Raised by.** No single firm cited.

### The step after a measured move uses the measured amount

**The property.** Every measured transfer hands its arrival to the step that consumes it: the burn, the credit, the
price.

**How it breaks.** The intake is measured and booked right, and the next line burns, swaps or prices the amount the
caller ASKED for. The difference comes out of other users' custody.

**How to test it.** Run a fee-on-transfer token through every path of two steps (into custody, then burn, credit, swap
or price). Assert that the second step used the arrival, and that the custody books equal the balance after it.
Control: the plain token.

**Raised by.** No single firm cited.

### A step is capped at the caller's own bucket, not at the contract's whole balance

**The property.** A burn, a sweep or a payout that is limited to "what the contract has" is limited to what the
contract has FOR THAT PURPOSE: the balance less every other bucket of the token.

**How it breaks.** `amount = min(amount, token.balanceOf(address(this)))` looks careful. When the first leg delivered
short, the cap lets the step consume the principal of users who are not in the transaction.

**How to test it.** Hold a second user's principal of the same token beside the operation, make the first leg deliver
short, and assert that the step stops at its own bucket and that the second user can still withdraw everything.
Control: a full delivery.

**Raised by.** No single firm cited.

### A balance that cannot be read is not a balance that did not change

**The property.** For each place that reads a balance to measure something, the code states which way an unanswered
read fails, and it never fails into "nothing is missing".

**How it breaks.** A tolerant read returns a default when the token hides its balance (reverts for this caller). The
code takes that as "no shortfall", and a measured transfer becomes a declared one again: the token both taxes and
hides, and the contract credits the full amount.

**How to test it.** A token that taxes the transfer AND reverts or answers short on `balanceOf` for your contract.
Assert that the call reverts with the typed error, or credits nothing. Control: the same token answering honestly,
credited what arrived.

**Raised by.** No single firm cited.

## Tokens inside somebody else's accounting

### One asset has one name inside a call

**The property.** When an asset can be named two ways (the native coin and its wrapped form, a token and its wrapper),
the contract keeps the two as separate currencies from end to end, or turns one into the other at the entry point. It
never merges them in the middle of a call.

**How it breaks.** A payout list names both the coin and the wrapped coin, and the code keeps a ledger for each over
one balance: one arrival is paid twice. Or two spending limits are granted over one balance.

**How to test it.** At every entry point and in every payout list, name both spellings in one call, in both orders.
Assert that the total paid equals the total owed. Control: each spelling alone.

**Raised by.** No single firm cited.

### A payment into a settlement contract is settled from the measured amount

**The property.** Code that runs inside another protocol's callback, pays that protocol a token and takes a token from
it, settles from what each side measured, not from what was sent.

**How it breaks.** The host contract checks the accounts at the END of the operation, not at your call. A taxed
transfer makes the host credit less than was sent, and nothing inside your callback reverts, so a `try`/`catch` around
it has nothing to catch; the whole transaction reverts at the host's last check. In the other direction, the figure
the host reports for a take is what it SENT, not what arrived. Uniswap v4 is one example of such a host (`sync`, a
transfer, then `settle`; and `take`).

**How to test it.** Run each payment and each take with a taxed token on both sides of the operation. Assert that the
operation lands with the shortfall paid by the stated party, or is refused with your typed error before the host's
check. Control: the untaxed token.

**Raised by.** No single firm cited.

### A plug-in books what reached its own balance, not what it was offered

**The property.** A hook, a strategy or an adapter that receives assets from its host measures each arrival on its own
balance before it books anything.

**How it breaks.** The host calls `onDeposit(user, 100)`, the token takes a fee, 98 arrive, and the plug-in books 100
for the user. It pays the difference later out of what it holds for others.

**How to test it.** Send a taxed token through the host into the plug-in for two users. Assert that each is booked at
what arrived, and that both can leave with the plug-in's balance ending at zero or above. Control: the plain token.
The host's side is in [09-plugins-and-posted-price-markets.md](09-plugins-and-posted-price-markets.md).

**Raised by.** No single firm cited.

### A token is admitted by the check the rest of the pipeline needs

**The property.** A setting that lists a token (a reward token, a pair, an accepted collateral) runs the same
admission check as the code that will later process that token.

**How it breaks.** The setting accepts any address. The token has no readable `decimals()`, or more decimals than the
math carries. Nothing fails when it is listed. The yield that later arrives in it cannot be processed and stays where
it is.

**How to test it.** At every entry point that stores a token, name an address with no code, a token with no
`decimals()`, one exactly at your widest admitted value and one past it. Assert which are refused, then run the whole
pipeline on the widest admitted one. That run is the control: it lands.

**Raised by.** No single firm cited.

## Burns

### A burn that somebody else's call carries has a last resort

**The property.** When a burn is one step of another operation (a fee burned during a harvest, a buyback during a
swap, a redemption), a token that refuses the transfer the burn needs does not stop the operation. The amount leaves
circulation in every price the protocol computes, and anyone can retry the real burn later.

**How it breaks.** To burn, the contract first moves the token to itself out of the venue or the settlement contract
that holds it. That is a transfer in a direction no user thinks about. A token that refuses only THAT transfer (a
pause, a blocklist that names the protocol) then stops every call that carries the burn, also the calls of people who
are paid in another asset, and of strangers who only wanted to swap. The documents have the same trap: "ask for a
credit if the token refuses" is true for a token that refuses the transfer to the PAYEE and false for one that refuses
the protocol itself.
**A design that holds it.**
- Every burn tries the REAL burn first, on every call.
- When the token refuses, the amount goes to a bucket that no redemption can reach and that the protocol's supply
  figure leaves out, an event says so, and the operation goes on.
- One permissionless entry point retries the whole bucket, tries every way again each time and pays nobody. While the
  token still refuses, the retry reverts, nothing changes, and it can be called again.
- The bucket is a last resort and never the default: units that rest in a contract that lends its balances inside one
  transaction can be borrowed, so they are not a real burn.
- A user's own locked principal is not a burn and does not get this fallback.

What the design cannot close is measured and written down: a token that refuses the protocol for ever leaves the units
in the bucket for ever, and a retry on a token that taxes its transfers returns the tax to the supply.

**How to test it.** With fees pending, arm the refusal and run every entry point that carries a burn. Assert that each
lands and that the bucket grows by exactly the burn an independent oracle computes. Assert that no redemption pays or
lowers the bucket and that only the retry clears it. Assert that the retry changes nothing while the token refuses,
and burns everything once it accepts. Then sweep the caller's gas limit with an ORDINARY token: every landed call
burned for real, none used the last resort. Control: the accepting token burns the same amount in the carrying call.

**Raised by.** This skill.

### A burn is credited with what was destroyed, not with what left

**The property.** The amount a protocol counts as burned is the measured fall of the supply plus the measured rise of
an address the protocol counts as dead.

**How it breaks.** The code accepts the burn when the HOLDER's balance falls. A transfer tax paid to a live collector,
or a `burn` that moves tokens to somebody, makes the balance fall while the tokens still circulate. The protocol then
prices its shares on a supply that is too small.

**How to test it.** A token that taxes the burn to a live address, and a token whose `burn` destroys nothing. Assert
that the amount credited as burned equals the fall of the supply plus the rise of the dead balance, and that only the
remainder goes on to the next way of burning. Control: a token whose `burn` is honest.

**Raised by.** No single firm cited.

### A burn is measured at every address the protocol counts as destroyed

**The property.** If the protocol's supply figure leaves out a dead address, a burn that lands on that address counts
as a burn.

**How it breaks.** The burn is credited only by the fall of `totalSupply()`. A token's `burn` sends the units to a
dead address: the supply does not change, the dead balance rises, nothing is credited. If the next step also takes the
units that left off the remaining work, there is nothing left for the next way of burning, and the redemption reverts
for ever.

**How to test it.** One token per destination: one that lowers its supply, one that sends to each dead address the
protocol recognises. Assert that the redemption lands on each and pays the same. The supply-lowering token is the
control.

**Raised by.** No single firm cited.

### What an entry point reports is what happened

**The property.** A return value and an event carry the figure their documentation names: the measured result where it
says the result, the request where it says the request.

**How it breaks.** The body measures the burn or the deposit correctly and then returns its own argument. Every
integrator that keeps its books from the return value is wrong by exactly what a fee, a tax or a plug-in kept.

**How to test it.** On a taxed token, and with every optional cut armed, assert the return value against the measured
change (of the supply, of the balance), and each event field against the figure its documentation names. Fuzz the size
of the cut. Control in the same body: no cut, where the request and the result are equal.

**Raised by.** No single firm cited.
