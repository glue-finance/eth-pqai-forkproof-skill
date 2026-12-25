# Integrating another protocol

**What this file is for:** what an app must test when it calls, holds a position in, takes payments from, or automates
another protocol. The other protocol may be correct in every line, and these are still bugs of YOUR app.

**Open next:** [08-oracles-flash-loans-amm.md](08-oracles-flash-loans-amm.md) when the other protocol is a market or a
price, [09-plugins-and-posted-price-markets.md](09-plugins-and-posted-price-markets.md) when you write a plug-in for
it, [16-external-calls-and-payments.md](16-external-calls-and-payments.md) for payments in general, [the
index](../bug-classes.md).

**Applies when:** your contract, your keeper or your interface calls a contract you did not write: an AMM, a lending
market, a vault, a staking pool, a bridge, a launchpad, a position NFT.

**Where the classes come from.** They were collected by building and testing one protocol and the apps on top of it.
No firm's checklist is cited for them, so every block reads "This skill".

Words used here. The **host** is the protocol you integrate. A **credit** is a balance that the host, or the
settlement contract behind it, keeps for you instead of sending tokens to your wallet. A **position** is a record of
the host that you own, often with a token (an NFT) that represents it.

**Run these tests on the host's real code.** Use the host's own test harness if it has one, or a fork of a chain where
it is deployed, at a pinned block. A mock written from your own assumptions repeats your assumptions.

## Contents

- [1. Calling the host](#1-calling-the-host)
  - [Your app calls the host from a frame in which the host can answer](#your-app-calls-the-host-from-a-frame-in-which-the-host-can-answer)
  - [No decision of your app rests on gas](#no-decision-of-your-app-rests-on-gas)
  - [You forward what arrived, not what was quoted](#you-forward-what-arrived-not-what-was-quoted)
  - [The approval names the contract that pulls, and nothing else](#the-approval-names-the-contract-that-pulls-and-nothing-else)
  - [The value sent is exactly what the call asks for](#the-value-sent-is-exactly-what-the-call-asks-for)
  - [A list you pass has no duplicates and is as long as one transaction allows](#a-list-you-pass-has-no-duplicates-and-is-as-long-as-one-transaction-allows)
  - [The host's numeric limits are tested before value depends on them](#the-hosts-numeric-limits-are-tested-before-value-depends-on-them)
  - [Each limit you set binds the direction you think it binds](#each-limit-you-set-binds-the-direction-you-think-it-binds)
  - [A fact the host learns once is learned in your own transaction](#a-fact-the-host-learns-once-is-learned-in-your-own-transaction)
- [2. What you receive, and where](#2-what-you-receive-and-where)
  - [Your app works when its own payout is refused](#your-app-works-when-its-own-payout-is-refused)
  - [Your app can use the form in which it is paid](#your-app-can-use-the-form-in-which-it-is-paid)
  - [Change comes back to the payer, in a place your app watches](#change-comes-back-to-the-payer-in-a-place-your-app-watches)
  - [Every owner and every recipient is named on purpose](#every-owner-and-every-recipient-is-named-on-purpose)
  - [No value and no role is handed to an address that nobody can act for](#no-value-and-no-role-is-handed-to-an-address-that-nobody-can-act-for)
  - [A full exit asks for everything it should be paid](#a-full-exit-asks-for-everything-it-should-be-paid)
- [3. Positions and their tokens](#3-positions-and-their-tokens)
  - [The kind of an id is stored with the id](#the-kind-of-an-id-is-stored-with-the-id)
  - [Whoever holds the token is the owner](#whoever-holds-the-token-is-the-owner)
  - [A bought position is what the buyer read](#a-bought-position-is-what-the-buyer-read)
  - [Waits and cooldowns are part of your flow](#waits-and-cooldowns-are-part-of-your-flow)
  - [Value that waits for a call is collected on a cadence, or shown as waiting](#value-that-waits-for-a-call-is-collected-on-a-cadence-or-shown-as-waiting)
- [4. Terms that others can change](#4-terms-that-others-can-change)
  - [The terms are read in the transaction that relies on them](#the-terms-are-read-in-the-transaction-that-relies-on-them)
  - [Each power that can touch your users is tried at its worst value](#each-power-that-can-touch-your-users-is-tried-at-its-worst-value)
  - [An id is taken from the host's answer, never computed](#an-id-is-taken-from-the-hosts-answer-never-computed)
  - [A destination that can disappear is checked at the write and at the execution](#a-destination-that-can-disappear-is-checked-at-the-write-and-at-the-execution)
- [5. Reads and quotes](#5-reads-and-quotes)
  - [A quote equals the call that follows it in the same block](#a-quote-equals-the-call-that-follows-it-in-the-same-block)
  - [A quote of zero is not a payout, and "unknown" is not zero](#a-quote-of-zero-is-not-a-payout-and-unknown-is-not-zero)
  - [A value read inside somebody's payout is not used as a price](#a-value-read-inside-somebodys-payout-is-not-used-as-a-price)
  - [An average price is what the host's formula says it is](#an-average-price-is-what-the-hosts-formula-says-it-is)
  - [A possible action is not shown as a promise](#a-possible-action-is-not-shown-as-a-promise)
  - [One failure has one meaning in your app](#one-failure-has-one-meaning-in-your-app)
  - [Each figure your indexer keeps has one source](#each-figure-your-indexer-keeps-has-one-source)
- [6. Keepers and other automation](#6-keepers-and-other-automation)
  - [The code of the person you serve runs on your keeper's gas](#the-code-of-the-person-you-serve-runs-on-your-keepers-gas)
  - [A fee is the number that is stored, zero included](#a-fee-is-the-number-that-is-stored-zero-included)
  - ["Not now" is told apart from "broken"](#not-now-is-told-apart-from-broken)
  - [Long work can be cut into parts that add up](#long-work-can-be-cut-into-parts-that-add-up)
  - [Your trigger cannot be used to skip what it should cause](#your-trigger-cannot-be-used-to-skip-what-it-should-cause)
- [7. Example: a contract that runs inside another protocol's callback (Uniswap v4)](#7-example-a-contract-that-runs-inside-another-protocols-callback-uniswap-v4)

## 1. Calling the host

### Your app calls the host from a frame in which the host can answer

**The property.** Every call to the host is made where the host accepts calls, and your app does not depend on one
made from inside a callback.

**How it breaks.** Your app calls the host from a token hook, from its own `receive` during a payout, or from inside
the host's own callback. The host refuses because it is in the middle of a call. The path worked in a unit test that
called your function directly.

**How to test it.** Call each of your entry points that reaches the host from a top-level call, and from inside each
callback your app can be in. Assert that the call from inside a
callback lands, or is refused whole, with nothing recorded as done.

**Raised by.** This skill.

### No decision of your app rests on gas

**The property.** What your app decides after a call to the host is the same at every gas limit at which the
transaction lands.

**How it breaks.** Your app reads `gasleft()` after a failed call to learn why it failed, or it attaches a fixed gas
to the call. Under EIP-8037 `GAS` reads execution gas only, and a call hands its callee the whole state-gas reservoir,
so a gas reading says nothing about why a callee failed. Or your app wraps the call in a `try` and records "failed"
for good, and a caller who picks the gas limit picks that branch.
**A design that removes it.** Forward all the gas and let a failed inner call revert your transaction. If a step may
be refused, decide from state BEFORE the call whether to make it.

**How to test it.** Search your source for `gasleft()`, `gas:` and `catch`. Run each call to the host against a callee
that consumes its gas and one that creates storage and succeeds, at a sweep of gas limits. Each run reverts whole, or
lands in the state it lands in when the callee refuses at once. Foundry 1.10.1 or newer runs EIP-8037 (`hardfork =
"amsterdam"`), but a default local run forms no state-gas reservoir: pin the all-or-nothing outcome there, and test the
case with a reservoir under the profile of [gas-and-size.md](../../testing/gas-and-size.md) that forms one, or by real
transactions on a chain that runs EIP-8037.

**Raised by.** This skill.

### You forward what arrived, not what was quoted

**The property.** The amount your app passes on to the host is the amount it measured on its own balance.

**How it breaks.** A router pulls 1,000 of a token that takes 1% and forwards 1,000. The call fails, or it is paid
from tokens that belong to somebody else. A finer shape: while the token arrives, its own code runs a second deposit
into your app, and your measurement counts the nested units twice.

**How to test it.** Route the fee-on-transfer token of `test/kit/HostileTokens.sol` through every path. Assert that
the forwarded amount equals the measured change. Arm the token to nest a second entry inside its transfer, and assert
that each unit is booked once.

**Raised by.** This skill.

### The approval names the contract that pulls, and nothing else

**The property.** Your app approves exactly the contract that will take the tokens, for what it will take.

**How it breaks.** The app approves the host's settlement contract while a different contract pulls. Or the system has
two contracts (a core and a router), and an approval of the first does not let the second spend, nor the reverse. Or
an unlimited approval stays on a contract that can be upgraded.

**How to test it.** For each path read from the host's code which contract calls `transferFrom` or spends your credit.
Run the path with only that approval: it lands. Run it with only the other one: refused, nothing moved. Assert that
after each of your calls the approval that is left is the documented one.

**Raised by.** This skill.

### The value sent is exactly what the call asks for

**The property.** Your app sends the native coin only where the host takes it, and the exact amount.

**How it breaks.** Your app sends value with a call that is paid in a token, or with a call paid from a credit, or it
adds a margin "to be safe". It sends the coin by a plain transfer to a host that has no `receive`. The host refuses,
or it keeps the difference.

**How to test it.** For each payable call send the exact value, one unit more, one unit less, and any value on the
paths paid in a token: only the first lands. Assert that your app's own balance is unchanged by the refusals.

**Raised by.** This skill.

### A list you pass has no duplicates and is as long as one transaction allows

**The property.** Your app never names an item twice, and it knows the longest list that fits.

**How it breaks.** An asset list built from two sources holds the same token twice, and the host refuses the whole
call, or pays only once. Or the list grew until the call costs more gas than a transaction may use. When each part of
a split call pays only what it names of a proportional share, splitting the call loses value.

**How to test it.** Pass a duplicate: assert what the host does and that your app removes it before the call. Measure
the call at two lengths with `test/kit/GasMeter.sol`, and find the longest one that lands in a full transaction with
its `longest`: a list whose gas is under the limit can still run out inside. Compare one call with the same call in two
parts: equal, or your interface shows what is lost.

**Raised by.** This skill.

### The host's numeric limits are tested before value depends on them

**The property.** Your app knows the largest amounts, the token shapes and the shared limits the host accepts, and
what happens to value that is already inside when one is passed.

**How it breaks.**
- The host accepts only tokens within a range of decimals, or refuses a token whose answer is malformed.
- The host returns amounts as signed 128-bit numbers and refuses a larger result, whoever calls. A token with a very
  large raw supply can reach that.
- The host shares a limit between all its users (a cap, a queue, a quota), and a stranger can fill it for a trivial
  cost.

**How to test it.** Read the limits from the host's code. For each token you will list, compare its raw total supply
with the limit. Reach each limit through the host's own entry points, not by writing its storage, and assert that
every exit of your app still lands, or state the case in `audit/SECURITY.md`. If your app computes a result before a
call to decide whether to make it, the same decision tests the host's limit.

**Raised by.** This skill.

### Each limit you set binds the direction you think it binds

**The property.** Every slippage bound and deadline your app passes protects the operation it is passed to.

**How it breaks.** The host's parameter struct has three minimums. On an addition only one of them is read, on a
removal the other two, and the app sets the wrong one. The bound covers the principal only, while your app shows it as
a bound on the whole payout. Or the bound is computed on-chain from the same state an attacker has just moved.

**How to test it.** For each operation set one bound at a time to one unit above what the operation gives: refused.
Any bound for which the operation lands anyway is not read there. Pass a deadline in the past: refused. Take the
bounds from a quote made off-chain, never from a read in the same transaction.

**Raised by.** This skill.

### A fact the host learns once is learned in your own transaction

**The property.** If the host stores a fact about your token or your app at first contact, your app makes that first
contact itself, under good conditions, and checks what was stored.

**How it breaks.** The host asks your token once whether it has a feature (a hook, a way to burn) and stores the
answer. A stranger triggers the first contact with a gas limit at which your token cannot answer. The host stores
"no", and your feature never runs. Or your token changes later, and the host keeps the old fact.

**How to test it.** Let a stranger make the first contact, at a sweep of gas limits, and read the stored fact. Then
make the first contact inside your own launch transaction and assert the right fact. Change your token and assert that
your release process makes the host look again, if it can.

**Raised by.** This skill.

## 2. What you receive, and where

### Your app works when its own payout is refused

**The property.** Your contract knows what the host does when your contract cannot take a payment, and it can reach
the value afterwards.

**How it breaks.** The host credits a refused payment instead of reverting. Your contract has no `receive`, or it is
on the token's blocklist. The call lands, your contract believes it was paid, and the value sits in a credit that your
contract does not know about. The reverse breaks too: your contract counts on a revert that never comes.

**How to test it.** Make your contract refuse each asset it can be paid in, call every path that pays it, and assert
that it sees the refusal, that it can spend or withdraw the credit, and that the other legs of the same call arrived.
Read the credited amount from the event of the credit, not from the event of the refusal: for a token that taxes its
transfers the two differ.

**Raised by.** This skill.

### Your app can use the form in which it is paid

**The property.** For every way the host pays (the coin, a wrapped coin, a token, a credit), your contract has a
function that spends it.

**How it breaks.** Your treasury is named as a fee recipient, and the host credits fee recipients: the treasury has no
function that withdraws a credit. Your contract expects the wrapped coin and receives the native coin. Your interface
looks for the balance in the wrong contract.

**How to test it.** For each role your contract can have at the host (caller, recipient, fee payee, owner of a
position somebody else acts on), make the host pay it, then spend the value through your contract's own interface in
the next transaction. Assert that the right balance falls by exactly the amount.

**Raised by.** This skill.

### Change comes back to the payer, in a place your app watches

**The property.** Your app accounts for what the host gives back when it takes less than was offered.

**How it breaks.** An addition of liquidity takes less than your app sent. The host returns the rest to the CALLER,
not to the user your app acted for, and your app keeps it. Or the rest is the native coin, your contract has no
`receive`, and it becomes a credit.

**How to test it.** Offer more than the host can take, once paid from your wallet and once from your credit. Follow
every unit and assert that the user ends with it. Assert that code which runs in your contract during the refund
cannot re-enter or sell the position.

**Raised by.** This skill.

### Every owner and every recipient is named on purpose

**The property.** Your app passes the address it means and never leaves a default that stands for the caller.

**How it breaks.** The host reads an empty owner as "the caller". Your router calls, and your router owns the
position. Or the call comes from an address as which anybody can act (a relayer, the shared entry point of a
transaction format: with EIP-8141, scheduled for Hegotá with a Draft text, a DEFAULT frame calls as `0xaa`), and the
position would belong to everybody.

**How to test it.** Call each of your paths and read back the owner and the payee from the host. Leave the field empty
and assert what happens. Call from `address(0xaa)` with `vm.prank`, and assert that nothing ends up owned by or paid
to it. See [hegota.md](../../forks/hegota.md).

**Raised by.** This skill.

### No value and no role is handed to an address that nobody can act for

**The property.** Your app refuses the host's own addresses, and its own, wherever it names a recipient, an owner or a
role.

**How it breaks.** Your interface lets a user paste the host's address as the recipient, or your script hands a role
to a contract that never uses it. One contract of the host refuses the address and its sibling, with its own copy of
the list, does not.

**How to test it.** For each contract your app names an address to, pass the host, its sibling contracts, its
settlement contract, your own contracts and `address(0xaa)`: your app refuses each one before the call.

**Raised by.** This skill.

### A full exit asks for everything it should be paid

**The property.** Your app names every asset and every reward it is owed before it closes a position.

**How it breaks.** The host pays on an exit only the rewards the caller names, and gives up the others. Your app names
the one asset it knows and closes the position. No later call can claim the rest.

**How to test it.** Earn in two assets, exit naming one, then try to claim the other. If it is lost, your app must
read the full list first (from the host's reads or its events) and preview each claim. Assert that the sum of what
your app received equals an independent computation of what was owed.

**Raised by.** This skill.

## 3. Positions and their tokens

### The kind of an id is stored with the id

**The property.** Your app never passes an id of one kind to a function for another.

**How it breaks.** The host has one sequence of ids for deposits, locks and shared positions. Your app stores a
number, and a year later it calls the wrong function with it, or accepts from a user the id of a kind it does not
support.

**How to test it.** Call each of your functions with an id of every other kind of the host, an unknown id and a closed
id: refused before anything moves.

**Raised by.** This skill.

### Whoever holds the token is the owner

**The property.** Your app acts on a position only while it has the authority over it, and it knows what moves that
authority.

**How it breaks.** The position's token is minted and transferred, and your app still acts as the first owner. Or your
app takes an ERC-721 approval for the right to manage the position, while the host accepts only the holder.

**How to test it.** Mint, transfer, then act as the old holder, the new holder and an approved address. Assert that
only the one the host accepts can act. A contract that keeps positions for its users holds the tokens itself, or never
mints them.

**Raised by.** This skill.

### A bought position is what the buyer read

**The property.** Your marketplace, lending market or vault reads the position in the same transaction in which it
accepts it, and refuses what it does not expect.

**How it breaks.**
- Settings travel with the token: a fee payee, a public claim with a fee for the caller, a freeze. The seller set them
  minutes before.
- The seller is in the middle of an exit. The token is sold from inside the exit's own payout, and the buyer receives
  a position that is about to be burned.
- The position has shared settings that a third party controls.

**How to test it.** Sell a position that was armed with each setting, immediately before the sale and earlier. Fill a
bid from inside each payout of each function that pays the seller. After every transfer assert that the position
exists, holds what was priced, and has the settings the buyer accepts, or that your contract refused the transfer.

**Raised by.** This skill.

### Waits and cooldowns are part of your flow

**The property.** Your app survives a refusal that means "not yet", and it knows who can restart a wait.

**How it breaks.** Your contract mints a position token and forwards it in the same transaction, while the host blocks
transfers for some minutes after a mint or a partial exit. Your bot claims twice within the host's minimum interval.
Or a permission your app gave to a helper lets the helper restart your user's wait every minute.

**How to test it.** Make each pair of calls in one transaction, one second before the end of the wait and at its end.
Let the helper act as often as the host allows, and send the owner's own call right after each. Assert that the owner
still has a way out, and that your app can withdraw the helper's permission from inside the wait.

**Raised by.** This skill.

### Value that waits for a call is collected on a cadence, or shown as waiting

**The property.** Your app knows which value moves only when somebody calls, and what its users lose while nobody
does.

**How it breaks.** Fees of a position are collected only by its owner's harvest. Your app holds positions for its
users and never harvests: the rewards that those fees would have funded go to others, or a share that is computed on
settled amounts stays low.

**How to test it.** Run two positions for the same time, one that is harvested every week and one only at the end,
beside a control in which both are harvested. Measure the difference. Your app either calls on a cadence, or shows the
difference to its users.

**Raised by.** This skill.

## 4. Terms that others can change

### The terms are read in the transaction that relies on them

**The property.** Your app does not act on a rate, a split or a list that it read earlier, unless nobody can change
it.

**How it breaks.** The owner of a pool changes a fee or a split between your quote and your deposit. Your app deposits
at terms its user never saw. Or your app cached the table a week ago.

**How to test it.** Quote, let the owner change every setting it can, then send your call. Assert that your app
reverts, or that the result is inside the bound the user accepted. Assert both parts of a split from the host's event,
and that they add up to what was sent. Then test the other direction: a change after your deposit does not alter what
was already credited.

**Raised by.** This skill.

### Each power that can touch your users is tried at its worst value

**The property.** For each role of the host, your app knows the worst that role can do to your users while they are
inside, and says so.

**How it breaks.** Your app promises a yield on a pool whose manager may send 100% of the fees elsewhere. The
principal is safe, and the promise is not.

**How to test it.** As the role, set every setting to its most hostile legal value. Then measure what your users can
still take out and what income they keep. Build promises only on what the role cannot change: a pool without an owner,
a renounced one, a frozen one. For those, try every setter and assert that each is refused for everybody.

**Raised by.** This skill.

### An id is taken from the host's answer, never computed

**The property.** Your app uses the id that the host returned or announced.

**How it breaks.** Your app derives the id of a listing from the pool's address or from its parameters. The host
numbers listings in order. After a removal and a new listing the same pool has another id, and your stored id names
the old, closed one.

**How to test it.** List, remove and list again. Use the id your app kept, and assert the refusal. Assert that your
app reads the id from the return value or the event.

**Raised by.** This skill.

### A destination that can disappear is checked at the write and at the execution

**The property.** A configuration your app stores and executes later is checked by the same full rule both times.

**How it breaks.** The write accepts a target that the execution refuses, or the target is removed after the write.
The configuration is frozen by then, and it collects funds that it can never move.

**How to test it.** For every shape your app can write (each kind, each edge of the shares: all to one leg, nothing to
one leg), write it, let it collect, execute it. Every configuration the write accepts executes while its target
stands. Then remove the target: the execution is refused, the funds wait, and somebody named in the documents can
point it elsewhere. Freeze only what points at a target nobody can remove.

**Raised by.** This skill.

## 5. Reads and quotes

### A quote equals the call that follows it in the same block

**The property.** What your interface shows is what the call pays, within a bound the host's documents state.

**How it breaks.** The interface shows a gross figure and the host takes a fee, a cut or a tax. The quote skips a step
that the call runs first. A step that runs somebody else's code (a hook, a router) is not in any quote.

**How to test it.** For every read your app uses, quote and then call in the same block, across every state your suite
reaches, and compare. Where they may differ, name the reason and the bound. The exact preview of one call is that call
itself under `eth_call`, with your exact arguments.

**Raised by.** This skill.

### A quote of zero is not a payout, and "unknown" is not zero

**The property.** Your app tells three answers apart: a real zero, a call the host would refuse, and a thing that does
not exist.

**How it breaks.** The host answers zeros for a call it would refuse. Your interface shows "you receive 0", and the
user signs. Or a batch of reads holds one unknown id, and your app takes its zeros for a limit of zero. Or your app
reads a figure for an asset nobody has used yet, and the first call writes another one.

**How to test it.** Quote a call the host refuses, for each reason it can refuse, and assert that your interface
blocks it and shows no payout. Read a list with one unknown entry and assert that the others are right and the unknown
one is marked, by the host's flag when it has one. For a fresh asset, compare the read before the first call with what
the first call applies.

**Raised by.** This skill.

### A value read inside somebody's payout is not used as a price

**The property.** Your app prices on a read made before or after a call of the host, never in the middle of one.

**How it breaks.** Your contract receives a payout, and in its `receive` it reads the host's position or share price.
The host has written some of its figures and not the others.

**How to test it.** From the callback of each payout, read every view your app prices on, and compare with the value
after the call. If they differ, your app refuses to price during a callback. Read-only reentrancy is in
[04-reentrancy.md](04-reentrancy.md).

**Raised by.** This skill.

### An average price is what the host's formula says it is

**The property.** Your app knows what is averaged, over which seconds, from whose reading, and how far a short push
moves it.

**How it breaks.**
- The host averages the square root of the price. Your app squares it and calls it the average price. The square is at
  most the real mean, and lower whenever the price moved.
- Your app passes the reading of another pool or of the other direction, or a total and a time from two different
  readings. The host cannot check that and answers a number that means nothing.
- The window is a few seconds long, and one block's price sets it.

**How to test it.** Walk a known price path, compute the mean yourself, and compare it with what your app uses. Mix
each part of a stored reading and assert that your app refuses it: store the pool, the direction, the total and the
time as one record. Push the price for one block and measure the change at the window your app accepts.

**Raised by.** This skill.

### A possible action is not shown as a promise

**The property.** Your app never presents a balance of the host as something that will certainly be spent, bought or
paid.

**How it breaks.** The host has a reserve for a buyback, and your interface shows the whole reserve as demand. The
rule spends a small part of it at a time, only after a certain price move, and only when the purchase receives at
least one unit.

**How to test it.** Read what the rule could spend at this second and when it next can. Run a life in which the
condition never occurs and assert that nothing your app promised depends on it. In the same way, a redemption value
(assets divided by supply) is not a market price: move the market and assert that your app keeps the two apart.

**Raised by.** This skill.

### One failure has one meaning in your app

**The property.** Your app maps the host's errors by what they mean, and tests the order in which the host checks.

**How it breaks.** Your app reads "unauthorized" as "wrong wallet", while the host answers it for a role that was
given up for good. Or your app decides by which function reverted, and the host raises the same error for the same
reason in all of them.

**How to test it.** Call each function you use as the owner and as a stranger, with a target that does not exist, with
one that is in a forbidding state, and with a wrong argument. Write the table of answers and map your messages from
it.

**Raised by.** This skill.

### Each figure your indexer keeps has one source

**The property.** Your books are rebuilt from the event that states the fact, not from the request that caused it.

**How it breaks.**
- Your app books the amount it asked to burn. The host's event states what was really burned, which is less.
- Your app counts a user's credit from the events of each function, and misses the ones that another person's call
  created.
- Your app reads the balance in a credit event as what this host owes. It is the user's whole balance in the
  settlement contract, other sources included, and it can move later without any event of the host.
- Your app identifies a token by its name, or a collection's holders' authority by its `owner()`.

**How to test it.** Replay the logs of a long campaign into your indexer and compare every figure with the state of
the contracts, to the unit. Include actions that other people make on your users' positions, tokens that tax their
transfers, and refused payments. Two tokens with the same name stay two tokens.

**Raised by.** This skill.

## 6. Keepers and other automation

### The code of the person you serve runs on your keeper's gas

**The property.** Your keeper is not trapped by the wallet of the position's owner.

**How it breaks.** The host pays the owner during your keeper's call. The owner is a contract whose `receive` consumes
all the gas, or creates storage until the state-gas reservoir is empty. Your transaction reverts, and you pay for it,
at every attempt.

**How to test it.** Act for an owner that refuses, one that re-enters, one that consumes all the gas and one that
creates storage. Assert that the honest refusal does not cost you your fee, and that your bot simulates each call and
skips an owner whose code burns gas. Do not size the gas limit from the honest case alone.

**Raised by.** This skill.

### A fee is the number that is stored, zero included

**The property.** Your keeper computes its income from the stored terms.

**How it breaks.** Your bot reads a fee of zero as "the default fee" and works for nothing. A cut of a token with few
decimals rounds to zero. A fee is taken from one side of a two-asset payout only.

**How to test it.** Run your bot against terms of zero, the smallest and the largest legal fee, on a token with few
decimals and on each side of a pair. Compare the income with the stored number applied to the measured amounts,
rounded as the host documents.

**Raised by.** This skill.

### "Not now" is told apart from "broken"

**The property.** Your automation retries what can succeed later and reports what cannot.

**How it breaks.** The host refuses because a price is moving, a wait is running, or the owner acted first. Your bot
takes that for a fault and stops. Or it takes a permanent refusal (a closed position, terms that were withdrawn) for a
delay and retries for ever.

**How to test it.** Produce each refusal of the function your bot calls, and assert the bot's reaction: retry at a
known time, drop, or alert. Read the condition from the host's state before you send, instead of learning it from a
revert.

**Raised by.** This skill.

### Long work can be cut into parts that add up

**The property.** Every long walk your automation needs can be split by the caller, and the parts pay what one call
would.

**How it breaks.** A position slept for two years. One claim walks the whole history and does not fit in a
transaction. The host lets the caller choose where to stop, and your bot does not use it. Or your own contract has a
fixed number of steps per call, chosen from today's gas limits, which a contract that cannot be changed keeps for
ever.

**How to test it.** Let a position sleep, claim once with no gas limit, and claim a copy of it in parts from the same
snapshot. The sums are equal. Assert that a part does not start a wait that stops the next part, and that the owner
can finish at any time.

**Raised by.** This skill.

### Your trigger cannot be used to skip what it should cause

**The property.** When your call makes a side effect of the host due, the call lands with the side effect or reverts.

**How it breaks.** Your bot's contract wraps the step in a `try`. Whoever calls the bot chooses the gas, and with it
the branch: the call lands and the side effect is skipped.

**How to test it.** Send the call at a sweep of gas limits. At each limit it lands whole or reverts whole.

**Raised by.** This skill.

## 7. Example: a contract that runs inside another protocol's callback (Uniswap v4)

This part is an example of one kind of host, not the ordinary shape of an app. It holds for a hook, a router or a
position manager on Uniswap v4. The general classes are in the parts above and in
[08-oracles-flash-loans-amm.md](08-oracles-flash-loans-amm.md).

| What the host does | What to test in your app |
| --- | --- |
| The `PoolManager` has one unlock at a time. A second `unlock` from inside the first reverts with `AlreadyUnlocked`. | Call your entry points from inside a hook, a router callback and a token hook. If they open an unlock of their own, they are refused there: assert that nothing is left half done. |
| `sync(token)` can be called by anyone and stays set until a settlement. | Leave a sync of another token open, then pay in a token and in the native coin: both land. Write `sync`, the transfer and `settle` next to each other. |
| Balances are kept as ERC-6909 claims, with the native coin as id 0. | A contract that can be credited needs a path that redeems a claim (`unlock`, `burn`, `take`) or spends it. Test it with your real recipient contract. |
| Amounts are returned as signed 128-bit numbers. A larger result reverts with `SafeCastOverflow`, whoever calls. | A swap or a liquidity change that your app computes in advance tests the same bound. Compare it with the raw supply of both tokens of the pool. |
| A position's uncollected fees are paid with EVERY change of its liquidity. | An addition or a removal can return more than its principal. A donation to the pool can put fees there at any moment. Assert that your minimums judge the principal, and that the extra goes to the owner you intend. |
| Each tick has a cap on its gross liquidity, and the room goes to whoever comes first. Far from the price a stranger can fill it for a few raw units. | Fill the tick on which your position ends, as a stranger, and add to your position. If the host refuses (`TickLiquidityOverflow`), your app must have an answer that does not hold the user's funds. |
| A pool is opened by anyone, once, at a price that the opener chooses. | Let a stranger open your pool first, at an absurd price. Your launch must still work, or fail with nothing moved. |
| A hook runs inside the swapper's transaction, and every swap pays its gas. | Measure a swap with nothing registered at your hook and with as much as strangers can register. The two costs must be equal, or the bound must be stated. |
| The host calls no hook for actions that the hook itself makes. | A swap that your hook makes does not pass your hook's own accounting. Test that the books still close after it. |
