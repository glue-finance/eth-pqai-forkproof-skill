# The fifteen rules at full depth

**What this file is for:** each rule of [forkproof.md](forkproof.md) in full: the rule, why it holds (the change
behind it, its level and the date of its source), the smell to grep for, what to write instead, and a sketch where a
sketch teaches more than a sentence.
**Open next:** [forkproof-review.md](forkproof-review.md) to apply the rules to a codebase, or
[roadmap.md](roadmap.md) to check a level or a date.

"Level" is the firmness scale of roadmap.md: scheduled, candidate, research direction, speculation; a declined item is
declined for one fork and can return in a later one. The snapshot these lines rest on was checked 2026-12-22. The
sketches are generic Solidity: a vault, a staking pool, an escrow. Helpers such as `_tload` stand for the obvious one
line. `INV-n` and the rules A to E of the Ethereum Foundation are in [glamsterdam.md](glamsterdam.md), section 4.

## Contents

1. Gas and child calls
2. Failed calls and try/catch
3. Learned facts versus declared facts
4. Reads of a token that fail
5. Refunds
6. Locks and marks in transient storage
7. Time
8. Identity
9. Signatures
10. The contract's own native balance
11. Storage layout
12. Deploy size and deploy cost
13. Precompiles and opcodes whose price or existence may move
14. Proofs of state, block hashes and blob formats
15. Children a contract deploys, and addresses it predicts

## 1. Gas and child calls

**Rule.** Forward all the gas on every call. Read no gas: no `gasleft()`, no `{gas: N}`, no stipend, no difference of
two readings, no comparison with a reserve.

**Why.** Under EIP-8037 (scheduled, Glamsterdam, Last Call):

- the state-gas reservoir passes whole to every child and the 63/64 rule applies to execution gas only, so
  `call{gas: g}` caps the callee's execution gas and not the state it creates;
- `GAS` returns execution gas only and cannot see the reservoir;
- `gasleft()` can rise inside a frame, so the difference of two readings can be negative.

EIP-8038 (scheduled) more than triples a first write, so a stipend or a budget sized under Osaka no longer covers the
work (INV-4, INV-7). EIP-8200 (candidate K*) warns: "Contracts that pass a fixed gas amount to these addresses may
revert if the EVM implementation costs more than the precompile did". Child calls given less than all the gas "may
well be eventually removed" (speculation, the shortlist of 2026-11-16, [shortlist.md](shortlist.md)). EIP-8488
(research direction, a draft with no fork) drops `GAS` from new contracts. The same shortlist gives the principle:
"any gas limits should be set by the party that loses if they get set incorrectly". That party is the sender of the
transaction, so the gas choice sits with the sender and never in the contract.

**Smell.** `gasleft`, `{gas:`, `.call{gas`, `staticcall(` with a literal first argument, `.transfer(`, `.send(`, any
constant named `*_GAS*`, `gas()` inside arithmetic or a comparison in assembly.

**Instead.** Forward everything, let the failure propagate (rule 2), and choose a structure that needs no cap.

```solidity
// Incorrect: a figure that is wrong after the next repricing, and a cap that does not cap state gas
if (gasleft() < 30_000) revert TooLittleGas();
(bool ok, ) = target.call{gas: 50_000}(data);

// Correct: forward everything, decide nothing from gas
if (target.code.length == 0) revert NoCode();        // a low-level call to an address with no code succeeds
(bool ok, bytes memory ret) = target.call(data);
if (!ok) {
    assembly { revert(add(ret, 32), mload(ret)) }    // rule 2: the callee's own error propagates
}
```

**A walk over history takes its length from the caller.** The same reasoning holds for a loop. A claim, an exit or a
settlement that walks history (epochs, reward windows, checkpoints) must not carry a constant that limits one call and
is sized from today's transaction gas limit. EIP-7825 caps a transaction at 2^24 gas (under EIP-8037 the cap is on its
execution gas only); a later fork can lower that cap or reprice the work inside it, and an immutable contract cannot
follow. So:

- the caller names how far one call walks (a stop, down to one unit of history);
- every stop it can name is safe, and the parts sum to the single walk;
- no exit requires a walk longer than the caller can send: keep an escape that walks nothing.

The smell is a constant named `*_MAX_*` that bounds a loop on a claim or an exit path, with a comment that sizes it
from "what fits". Write a stop argument the loop ends at, and a test that one long walk and the same history in parts
pay the same.

```solidity
// Incorrect: the constant is a guess about what a transaction can hold in every later fork
uint256 constant MAX_EPOCHS_PER_CLAIM = 500;

// Correct: the caller names the stop, and a later call goes on from where this one ended
function claim(uint256 untilEpoch) external {
    Position storage p = positions[msg.sender];
    uint256 end = untilEpoch < currentEpoch() ? untilEpoch : currentEpoch();
    uint256 e = p.nextEpoch;
    uint256 owed;
    for (; e < end; ++e) owed += _rewardOf(p, e);
    p.nextEpoch = e;
    _pay(msg.sender, owed);
}

// Correct: an exit that walks nothing always stays possible
function emergencyExit() external { _returnPrincipal(msg.sender); }
```

## 2. Failed calls and try/catch

**Rule.** A failed inner call reverts the whole transaction. Where a carrier (a call that carries someone else's step)
must not be blocked by an optional step, decide BEFORE the call whether to make it, from state the contract holds;
then make it strictly. A place that goes on after a failed call exists only with a written reason for that one place,
and passes the test of a tolerated failure ([forkproof.md](forkproof.md), section 3).

**Why.** INV-1 ("If a call runs out of gas, the whole transaction fails"), INV-3 and INV-6 are assumptions Glamsterdam
breaks (the Ethereum Foundation's repository; scheduled fork): code after a failed call can run, write and finish, and
nothing tells a starved callee from a refusing one. The Foundation's guide to failed calls offers five rules. Rules D
and E need a gas figure that someone can update, which an immutable contract cannot. That leaves A (propagate), B
(check first, only when you control the callee) and C (make the failure retryable, with the retry itself strict).
ChainSecurity (2026-10-13): never take a final decision on the gas left; "Raising the threshold does not fix this".

*Example: a contract that runs inside another protocol's callback (a Uniswap v4 hook).* The pool contract reverts the
whole action when a hook reverts (v4-core, `Hooks.sol`). So a hook that must not block somebody's swap has to decide
before its optional step whether to take it; it cannot rely on catching the failure afterwards. The same holds for any
callback whose caller reverts when the callback reverts.

**Smell.** `try`, `catch {}`, `catch (bytes memory)`, `(bool ok, ) =` with a branch on `!ok` that continues, a helper
named `try*` or `safe*` that returns a default, a comment "never reverts the caller".

**Instead.** Propagate, or decide before the call.

```solidity
// Incorrect: the caller picks the gas, so the caller picks the branch; the branch marks the item done for good
try strategy.settle(id) { } catch { settled[id] = true; }

// Correct (rule A): propagate
strategy.settle(id);

// Correct (decide before the call): the step runs only when the contract's own state says it is due and able,
// and then it runs strictly; nothing is caught
if (_dueAndAble(id)) strategy.settle(id);
```

One tolerated place that passes the test is a payout that the payee's wallet refuses: the amount is credited to a
balance the payee withdraws later. The payee could have asked for the credit, nothing is stored about the refusal, and
the value stays the payee's.

```solidity
// Tolerated, with its written reason in audit/WHY.md: one asset that refuses a holder must not stop the holder's exit
function _payOrCredit(IERC20 asset, address to, uint256 amount) internal {
    if (!_tryTransfer(asset, to, amount)) {
        owed[asset][to] += amount;
        emit PayoutCredited(address(asset), to, amount);
    }
}

// The withdrawal is strict: if the transfer fails, the call reverts, `owed` is unchanged and the same call can be
// made again
function withdrawOwed(IERC20 asset, address to) external {
    uint256 amount = owed[asset][msg.sender];
    owed[asset][msg.sender] = 0;
    asset.safeTransfer(to, amount);
}
```

Keep the books per asset. A token whose own `transfer` moves the units and then answers `false` has its payee paid
twice (in the wallet and as a credit), and with one ledger per asset only the holders of that asset can lose by it.

A retry entry point (rule C) is strict on every press: if the retry's call fails, the press reverts and changes
nothing, so a press sent with too little gas cannot record a failure.

## 3. Learned facts versus declared facts

**Rule.** Never store a fact LEARNED from a call that may fail. A fact about a party (its kind, its features, how it
burns, whether it has hooks) is DECLARED by that party, by its own call to the contract or as an argument of its own
transaction; or the contract asks strictly each time it needs the fact.

**Why.** By the test of a tolerated failure, the caller who triggers the first probe can choose its gas and so choose
the probe's answer. Once stored, that choice binds every later user. INV-3 (scheduled fork): never infer the cause of
a failure from gas or from empty revert data, which is what "no answer means no" does.

**Smell.** A probe (`supportsInterface`, `try token.burn`, a `has*()` view) whose answer is written to storage; an
enum with UNKNOWN and LEARNED states; "asked once and remembered".

**Instead.** Let the caller or the party name the fact, and check the named fact strictly.

```solidity
// Incorrect: a starved probe stores "no" for everyone
if (kind[asset] == Kind.UNKNOWN) kind[asset] = _probeIsNft(asset) ? Kind.NFT : Kind.ERC20;

// Correct: the caller names the kind; the contract checks the named kind strictly
function register(address asset, Kind k) external {
    if (k == Kind.NFT) _requireNft(asset);     // reverts on a failed or wrong answer
    else _requireErc20(asset);
    kind[asset] = k;
}

// Correct: the party the fact belongs to declares it by its own call
function declareFeatures(uint8 flags) external { features[msg.sender] = flags; }
```

## 4. Reads of a token that fail

**Rule.** On a path that moves or prices value, read a token strictly: a failed or short answer reverts the call.
Never take a failed `totalSupply`, `balanceOf` or `decimals` as zero, or as any default.

**Why.** A share priced on a supply read as zero pays the whole base to one claimant, and a balance read as zero
around a transfer books the wrong amount. The caller may force the failure (rule 3's mechanism), and a token may fail
the read by itself. Nothing in the roadmap makes these reads safer. EIP-8037 (scheduled) makes their failure easier to
force: the state creation the frame still has to do after the read is paid from the reservoir, so only its execution
part must fit in the 64th the frame keeps.

**Smell.** `tryBalanceOf`, `tryTotalSupply`, `catch { return 0; }`, a `staticcall` whose `ok == false` yields 0, a
default decimals of 18, used anywhere but in a view.

**Instead.** Read strictly and refuse the call when the token does not answer.

```solidity
// Incorrect: 0 when the read fails, and then the whole backing goes to one claimant
uint256 supply = _tryTotalSupply(token);
uint256 cut = supply == 0 ? backing : Math.mulDiv(amount, backing, supply);

// Correct: a failed read reverts the whole call; nothing changed, and the same call can be made again once the token
// answers
uint256 supply = IERC20(token).totalSupply();
if (supply == 0) revert NoSupply();
uint256 cut = Math.mulDiv(amount, backing, supply);
```

Reads with a default stay legitimate in views, metadata and renderers, where nothing is written and no value moves.

## 5. Refunds

**Rule.** A refund is never a reason for a design and never income in a gas budget. Clear a record for correctness:
because a later read must not trust it.

**Why.**

- EIP-3298 (declined for Hegotá on ACDE #251, 2026-12-17; a draft a later fork can take) would remove the clear refund
  (4,800 today; 11,616 under EIP-8038, scheduled) and the 1/5 cap. Today the cap alone already takes most of the
  refund of a call that clears many slots: at most one fifth of the call's gas comes back.
- EIP-7778 (scheduled) counts block gas before refunds.
- Under EIP-8037 (scheduled) a slot set from zero and cleared in the same transaction refills 97,920 state gas
  immediately. Old code assumes that "deleting a value set earlier in the same transaction gives no gas back until
  the end" (the row INV-2 of [glamsterdam.md](glamsterdam.md), section 4), and a lock kept in ordinary storage is
  where that assumption usually sits.
- Under EIP-4762-style trees (research direction) a cleared key may never be freed.
- The refund of a slot restored to its original value survives EIP-3298's text, but nothing should depend on it
  either.

A clear of many slots in one call, long after they were written, is the shape the roadmap is hardest on. The cap takes
its refund first. EIP-3298 says of it: "applications that batch storage cleanup for the refund pay proportionally
more". Glamsterdam raises the price of changing a slot that already holds a value, which is what a clear is: from
2,900 to 10,100 when the slot is warm and from 5,000 to 12,100 when it is cold, the access included (EIP-8038,
scheduled, not live yet). And in every state-expiry
design on file (research direction, on no fork) a write to state untouched for long needs a revival first. Nothing on
the roadmap charges for a slot that is simply left: no rent, no holding fee, no expiry on a fork
([after-hegota.md](after-hegota.md), section 4). Erasing a dead slot helps whoever stores the state. It is never
income, and it must never be what an exit waits on.

**The ordinary exit.** One user leaving, with a record of one to three words, is the case a builder asks about, and
the answer is measured ([gas-long-run.md](gas-long-run.md), section 2, "Measured: what an exit and a return cost"):

- The larger refund does not make the exit cheap: under Glamsterdam's rules one word cleared pays 57,111, because every
  slot the exit changes costs 10,100 or more and the refund is capped at one fifth of the gas used.
- Clearing more words for their refund costs more than it returns.
- The user who returns pays for every cleared word again, 97,920 of state gas a word under EIP-8037: staking again
  costs 387,552 after a full clear of three words and 181,712 after setting only the amount to zero.
- A payment to a wallet that holds none of the token creates a slot in the token, and the caller pays for it.

So: set the amount to zero on exit, always, because a later call must not trust it. Clear another word when a later
call could read it and trust it. Leave it when nothing reads it after the exit and a new stake overwrites it. And
keep the exit affordable with no refund at all.

**Smell.** "for the refund" in a comment, a document or a convention; a storage flag set and reset around a call; a
gas ledger line that counts a refund; a loop of clears whose length a user or the passing of time sets, on a call a
user must make to get value out.

**Instead.** Clear on exit what a later call must not read; keep per-transaction flags in transient storage (rule 6).
A long record nothing reads again is cleared, if at all, a few slots at a time by the calls that read those slots
anyway, and a call that pays value out stays possible without the clear.

## 6. Locks and marks in transient storage

**Rule.** Every lock, frame word or mark meant to last one call lives in transient storage and is either cleared at
the exit of the call that set it, or keyed to something that is right for the whole transaction. Test it with two
calls of the contract, and a third party's action between them, in one transaction.

**Why.** Transient storage lasts the TRANSACTION, not the call. Several calls of one contract, one after the other in
one transaction, are possible today from any batching wallet: a lock that refuses re-entry refuses a call made DURING
another one, and says nothing about a second call made after the first has returned. EIP-8141 (scheduled for Hegotá,
spec Draft) makes up to 64 frames per transaction routine. The spec's Draft text discards transient storage between
frames, while several calls inside one frame share it. A Draft can change, so a design must be right if transient
storage is discarded between two top-level calls and right if it is not. EIP-8038 (scheduled) does not reprice TLOAD
and TSTORE, so transient storage gets relatively cheaper than any storage flag.

Transient storage is EIP-1153, live on mainnet since the Cancun fork (March 2024): the compiler's target must be
`cancun` or later (`evm_version`), and every chain the contract is deployed on must run it. The `transient` keyword
needs solc 0.8.28 or newer; before it, `tstore` and `tload` in assembly (solc 0.8.24 or newer).

**A compiler bug to rule out first.** solc 0.8.28 to 0.8.33 with the IR pipeline (`via_ir = true`) compile a contract
that uses `delete` on a transient variable and on a storage variable of the same type wrongly: the two deletes share
one helper, so the delete the compiler meets second clears the other kind of storage. Two outcomes were reproduced on
0.8.28 and 0.8.33 (2026-12-24). In one, `delete` of the transient lock leaves the lock set and writes zero over the
stored variable instead: the second call in the transaction meets a taken lock, and a total or an owner is erased.
In the other, `delete` of the stored variable clears the transient word and leaves the stored value as it was.
Correct on 0.8.34 and newer, and without the IR pipeline. Use 0.8.34 or newer, or assign zero in place of `delete`,
and keep the test of two calls in one transaction: it is the test that turns red
([compiler-pitfalls.md](../testing/compiler-pitfalls.md), section 3).

**Smell.** A `tstore` with no clear on the exit path; a mark that means "done in this call" read by a later call of
the same transaction; a comment "one call per transaction".

**Instead.** Clear the mark at exit, or key it to what is true for the whole transaction.

```solidity
// Incorrect: set and never cleared, so a second call in the same transaction is skipped
function step() external { if (_tload(DONE) != 0) return; _tstore(DONE, 1); _work(); }

// Correct: a lock, cleared at exit
function step() external {
    if (_tload(LOCK) != 0) revert Reentrancy();
    _tstore(LOCK, 1);
    _work();
    _tstore(LOCK, 0);
}

// Correct: keyed to what is true for the whole transaction (all frames share one block and one timestamp)
function settleOnce(bytes32 k) internal {
    if (_tload(k) == block.timestamp) return;   // already settled at this second
    _settle(k);
    _tstore(k, block.timestamp);
}
```

The last shape is right only if settling twice in one second must not happen; say why in its NatSpec. Under the
reading that discards transient storage between frames, the second frame settles again, so the settlement itself must
also be harmless when it runs twice in one second (no time has passed, so nothing accrues).

## 7. Time

**Rule.** Measure every duration in seconds from `block.timestamp`. Never a block count, never a slot number, never a
seconds-per-block constant. Rate limits run per second or per observation. Every stored clock is wide enough for the
contract's life, or wraps with modular arithmetic that never reverts on an exit path.

**Why.** Quick slots (EIP-8198, candidate K*) cut 12 s to 10 s and say "logic based on block.timestamp is unaffected".
"Slot duration decreases" is a bar from L* (candidate, no values). 12, then 8, 6, 4, 3 and 2 s is speculation
(February 2026). `block.timestamp` stays in whole seconds and strictly increasing on Ethereum unless slots go under
one second, which no source schedules. The windows of EIP-2935 (block hashes) and EIP-4788 (beacon roots) stay 8,191
entries and shrink in hours. More, shorter blocks mean more separate builder orderings per minute: a per-block limit
gives an attacker more turns per minute, and a per-second limit keeps its rate.

Another chain can already differ. Base has run 200 ms blocks since 2026-11-05 with `block.timestamp` in whole seconds,
so several of its blocks carry the same second. Code that holds "a new block means a later timestamp" is wrong there.

**Smell.** `block.number`, SLOTNUM (`0x4b`), `* 12`, "blocks per day", "once per block", `uint32(block.timestamp)`
compared with `>` or subtracted under checked arithmetic.

**Instead.** Seconds, and a wrap that never traps an exit.

```solidity
// Incorrect: "one day" until slots change
if (block.number < lastBlock + 7200) revert TooSoon();

// Correct
if (block.timestamp < last + 1 days) revert TooSoon();

// A 32-bit clock wraps in 2106: subtract modulo 2^32 and never revert on the wrap
uint32 elapsed;
unchecked { elapsed = uint32(block.timestamp) - stamp; }
```

## 8. Identity

**Rule.** Authorise by `msg.sender` only. Never by `tx.origin`, never by "the caller has no code", never by "one
top-level call per transaction". Treat a shared caller (an address everybody can act as) as an explicit decision.

**Why.** `msg.sender == tx.origin` already fails as a test for "a person" today: since EIP-7702 (live) an account
that has a key can carry code, so it passes the test while a contract's logic acts through it, and a person who uses
a smart account fails it. Under EIP-8141 (scheduled for Hegotá; spec Draft) `ORIGIN` returns the frame's caller at every depth, so
`tx.origin` can be `0xaa` (`ENTRY_POINT`) or a contract. A DEFAULT frame calls with `msg.sender = 0xaa`, an address
that belongs to nobody and that any transaction's DEFAULT frame can call as. A SENDER frame may come from a contract
(EIP-3607 is waived). EIP-7702 (live) gives an account that has a key 23 bytes of code. EIP-7851 (scheduled for Hegotá
on ACDE #251, 2026-12-17) lets that code control the account in place of its key. EIP-8298 (declined for Hegotá on the
same call) would turn it into a real contract. EIP-7645 (aliasing ORIGIN to SENDER) was declined for Hegotá because it
"breaks deployed contract assumptions".

**The shared caller.** A contract that keys positions, balances or approvals by `msg.sender` will, when it is called
from a DEFAULT frame, key them to `0xaa`, and anyone calling from their own DEFAULT frame can then act as that owner.
Value cannot ride a DEFAULT frame, but a token pull from `0xaa` draws on whatever anyone left there. There are two
options, and both have a cost:

- *Refuse `0xaa` as an owner, a payee and a role.* This protects a user who routes a call wrongly, but it writes into
  bytecode an address taken from a Draft EIP that may still change. Compare it with EIP-8141's final text before a
  deploy.
- *Leave it alone.* The contract stays neutral, but a user whose wallet sends a call from a DEFAULT frame loses what
  that call creates. Every ERC-20 has the same exposure.

Write down the choice and its reason. If you refuse, these points make the refusal safe:

- Refusing `0xaa` as an owner, a payee or a role refuses no CALLER. A call from a DEFAULT frame that names a real
  owner and a real payee still lands, so permissionless entry points (swaps, keepers, public harvests) keep working,
  and a person's own call (a SENDER frame) carries the person's address. An open pull request on EIP-8141 (#12870)
  warns that a later fork may use `ENTRY_POINT` as CALLER or ORIGIN outside frame transactions, which is one more
  reason to refuse no caller.
- Refuse it where an address is NAMED: an argument, or the caller when an empty argument means the caller. Do not
  refuse it at the moment of paying a payee nobody named. A refusal there lets the holder of a transferable position
  block everyone else's call that pays the position.
- An entry point that lets its caller name the payee of its own payout (and where it is paid) gives a caller behind a
  shared address a way to route the value to its real owner in the same call. An entry point that pays only
  `msg.sender` leaves that value on the shared address.

**Smell.** `tx.origin`, `msg.sender == tx.origin`, `extcodesize(msg.sender) == 0`, `code.length == 0` as "a person's
account", or `code.length != 0` as "a token".

**Instead, when the check authorises.** `msg.sender`. Use a code-length check only as "there is code to call", never
as a statement about what the address is.

**Instead, when the check was there to keep bots or contracts out** (a keeper step with a bounty, a mint limited to
"people", a claim that must not be looped). No test of the caller does that: at the top call of any frame
`tx.origin == msg.sender` is always true, and since EIP-7702 it is true for an account that runs code. Let anyone
call, and make a second call worth nothing:

- pay a share of the value the step moves, never a fixed amount, and never a figure taken from a gas cost
  ([gas-long-run.md](gas-long-run.md), section 2);
- refuse a step that moves less than a least amount, so that a press of dust cannot start the wait;
- make the next step wait a shortest time, counted in seconds (rule 7);
- for a limit "one for each person", count by the address that is credited and accept that a person has many
  addresses: where that is not acceptable, the limit needs a list or a proof made off-chain, and it is a dependency
  to declare.

The lessons behind it are in
[../design/principles/08-permissionless-mechanisms.md](../design/principles/08-permissionless-mechanisms.md). A
keeper step written this way is in `assets/probe/src/Shapes.sol` (`ProbeKeeper`), with its tests: a contract that
presses ten times in one transaction is paid once, a press of dust is refused, and an account with a key and
delegated code passes the old origin test and runs a loop behind it.

```solidity
// Incorrect: refuses people who use a smart account, passes an account whose key delegated to code (EIP-7702), and
// proves nothing for a contract that is the frame's own caller: there ORIGIN is that contract, and equals `msg.sender`
if (msg.sender != tx.origin) revert NoContracts();

// Correct: the owner is the caller or the address the caller names; the shared caller is never made an owner
// EIP-8141's ENTRY_POINT. The EIP is a Draft: compare the address with the final text before a deploy
address constant FRAME_ENTRY_POINT = address(0xaa);

function open(address owner, uint256 amount) external {
    address who = owner == address(0) ? msg.sender : owner;
    if (who == address(this) || who == FRAME_ENTRY_POINT) revert BadOwner();
    _open(who, amount);
}
```

## 9. Signatures

**Rule.** Prefer no signature: authorise by `msg.sender`. If a signature is unavoidable: treat empty output from
`ecrecover` as failure; never forward a fixed gas to `0x01`; accept ERC-1271 for contract accounts; never treat a
signature as permanent consent.

**Why.** EIP-8151 (scheduled for Hegotá on ACDE #251, 2026-12-17; spec Draft) returns empty output with success for a
signer whose account holds code other than an EIP-7702 delegation. It reads state and costs 5,900 for a cold signer
and 3,000 for a warm one per its page, and `staticcall(3000, 0x01, ...)` "fails whenever recovery succeeds". EIP-8225
and EIP-8425 propose other shapes ([disagreements.md](disagreements.md)). Post-quantum accounts arrive through frame
transactions with signature schemes of their own. A token's own `permit` is the token's exposure, not the exposure of
the app that integrates it; an integration keeps approve and `transferFrom` (or an operator approval) as its base
path.

**Smell.** `ecrecover`, `ECDSA.recover`, `permit`, `staticcall(3000`, `returndatasize()` unchecked after `0x01`.

**Instead.** `msg.sender`. When a signature is needed at all, all the gas and a strict reading of the answer:

```solidity
// Incorrect: a fixed gas, and an empty answer that is never looked at
(bool ok, bytes memory r) = address(1).staticcall{gas: 3000}(abi.encode(digest, v, rs, ss));

// Correct (if a signature is needed at all): all the gas, and empty output is a failure
(bool ok, bytes memory r) = address(1).staticcall(abi.encode(digest, v, rs, ss));
if (!ok || r.length != 32) revert BadSignature();
if (abi.decode(r, (address)) != signer) revert BadSignature();   // `signer` is the account whose right is used
```

Give every signed right an end the contract checks (a deadline in seconds, a nonce the signer can burn): an account
that moves to another key or gets code must not leave a usable right behind it.

## 10. The contract's own native balance

**Rule.** Never assert the contract's own native balance (`== 0`, `== booked`) and never compute a payout or a share
from it. Book what you pulled: `msg.value`, or a measured settlement.

**Why.** Native coin reaches any address without running its code: SELFDESTRUCT and coinbase payments do it today.
EIP-8246 (scheduled) keeps a self-destructed contract's balance in its account. EIP-4758 (scheduled on ACDC #194,
2026-12-22, to be taken back if it breaks an application that cannot be helped) turns SELFDESTRUCT into an instruction
that moves all the coin to the target and "no longer destroys code or storage", so it keeps this way of sending. PAY
(EIP-5920, declined for Hegotá on ACDE #251, 2026-12-17) would make it cheap and routine; its own text says: "Existing
contracts should not rely on their balance being under their control." An assert on the balance is an entry point that
anyone can close with one wei. A payout computed from the balance pays a stranger's coin to whoever calls next.

**Smell.** `address(this).balance` in a `require`, an `==`, an `assert`, a payout amount or a share.

**Instead.** Price from the books.

```solidity
// Incorrect: a stranger's coin changes the price of a share, and one wei makes the assert fail for good
uint256 assets = address(this).balance;
assert(address(this).balance == booked);

// Correct: the books are what the contract pulled; the balance is only ever at least the books
function deposit() external payable {
    uint256 shares = _sharesFor(msg.value, booked);     // priced on the books, before this deposit is added
    booked += msg.value;
    _mint(msg.sender, shares);
}
```

An invariant "no native coin rests here" is an accounting statement (no BOOKED native coin), and its test oracle
allows for forced dust. If a sweep of stray coin is a feature, say who receives it and why that is acceptable.

## 11. Storage layout

**Rule.** Pack hot fields into a word the flow already writes; keep one struct per id instead of parallel mappings;
open no new slot on a hot path without a measured reason; never move storage to literal low slots for a tree.

**Why.** Scheduled (EIP-8037 and EIP-8038): a new slot costs 97,920 state gas plus its 10,000-gas first write (about
110,020 when no reservoir covers it, the cold access included). A first write to an existing slot costs 10,000 (it was
about 2,800), so each word not written saves about 3.5 times what it did. Candidate (EIP-8297, J*): one tree for
accounts, code and storage, 256 consecutive slots per stem, mapping entries on their own stems, and "This EIP does not
change the gas schedule". The drafts disagree on which literal slots sit beside the account header (0 to 63 in
EIP-8297, 0 to 3 in EIP-7864's current draft), and no box of the strawmap prices storage by its position in the tree.
A namespaced layout (ERC-7201) never reaches the header slots anyway.

- **Right under both drafts:** one struct per id (its consecutive slots share a stem unless they straddle a group of
  256); hot fields packed into one word; per-transaction state in transient storage.
- **Wrong under at least one:** literal slots 0 to 63 chosen by hand; code or data tuned by hand to 31-byte chunks;
  reliance on a particular tree hash.

**Smell.** Several `mapping(uint256 => ...)` keyed by the same id; a hot boolean in its own slot; "slot 0 for the
tree".

**Instead.** One struct per id, its hot fields in one word:

```solidity
// Incorrect: three words, each written once per call, for facts that always move together
mapping(uint256 => uint256) public shares;
mapping(uint256 => uint256) public lastClaim;
mapping(uint256 => bool) public closed;

// Correct: one word per id, written once
struct Position { uint128 shares; uint64 lastClaim; bool closed; }
mapping(uint256 => Position) internal positions;
```

Narrow a field only through a checked cast with a named error, and never let that check revert an exit path
([gas-long-run.md](gas-long-run.md), section 2).

## 12. Deploy size and deploy cost

**Rule.** Gate every runtime against EIP-7954's limits (65,536 runtime bytes, 131,072 initcode bytes) AND print its
state-gas deploy cost, `(len + 120) * 1,530` [derived from EIP-8037], checked against the target chain's block gas
limit at deploy time, with a margin.

**Why.** EIP-7954 (scheduled) allows the size. EIP-8037 (scheduled) charges 1,530 state gas per byte, above the 2^24
execution cap, so the reservoir pays it. The transaction's whole gas limit, its regular gas included, must fit the
block's unused state gas (EIP-8037's rule for a block), so what a deploy needs is a block gas limit above the
TRANSACTION'S GAS LIMIT, not above the state gas it is billed. A full-size runtime needs about 100.5M state gas
[derived] and its regular gas beside it.

- The block gas limit is set by validators offchain. It reads 60,000,000 on mainnet (2026-12-22), no text sets it
  after the fork (GAP), and it is expected to be lowered by 5/6 ahead of quick slots (EIP-8198, candidate).
- `CPSB`, the price of a state byte, may be recalibrated once Glamsterdam mainnet data exist (EIP-8368 and EIP-8372,
  declined for Hegotá; drafts a later fork can take).
- An L2 must adopt EIP-7954 separately: a contract above 24,576 bytes deploys only on a chain that runs it.
- A creation transaction near the initcode limit is above the 128 KiB that the four major clients' transaction pools
  accept (pull request #12900, open since 2026-12-10).
- Factories deployed by a pre-signed transaction with a fixed gas limit (Nick's method) fail on chains that start with
  EIP-8037. EIP-7997 (scheduled) makes that CREATE2 factory a predeploy at the same address.

**Smell.** A size gate with no deploy-gas line; a deploy script with a fixed gas limit, or one that adds a percentage
to an estimate and so asks for more than a block holds; "it fits 24 KiB" as the only check.

**Instead.** Print both figures for every runtime the project deploys, set each deploy's gas limit by hand from a
measured rehearsal, and compare it with the chain's block gas limit on the day of the deploy
([../testing/gas-and-size.md](../testing/gas-and-size.md)). A contract that does not fit is split: code that only
reads and computes moves to a linked library first, and code that moves value stays together.

## 13. Precompiles and opcodes whose price or existence may move

**Rule.** Call precompiles with all the gas; make correctness independent of any opcode's price; never use an opcode
that only some forks define in code that must run on all of them.

**Why.** EIP-8200 (candidate K*): RIPEMD-160, MODEXP and BLAKE2f become EVM code at the same addresses, and the cost
of MODEXP is "expected to be higher for large inputs". EIP-7667 (research direction, a draft with no fork): KECCAK256
from 30 + 6 per word to 300 + 60 per word; one measurement finds hashing about 2.78 times underpriced for proving.
EIP-7709 (declined for Hegotá; a draft) changes BLOCKHASH's cost. Opcode `0x4b` is SLOTNUM in Glamsterdam and
CALLDATABASEFEE in the EIP-7999 draft. A contract deployed before a new opcode exists cannot use it (PAY, SLOTNUM,
`DUPN`).

**Smell.** A fixed gas to a precompile; a loop whose affordability depends on today's hash price; a hash per storage
access multiplied across a hot path without a measurement.

**Instead.** All the gas on every precompile call, and a design whose correctness does not depend on cost. When a hot
path hashes in a loop, measure it, then price it again with the dearer figure above and say whether it still fits.

## 14. Proofs of state, block hashes and blob formats

**Rule.** Never verify inside an immutable contract a format the roadmap replaces: MPT or RLP state, receipt or
transaction proofs; header fields behind `BLOCKHASH`; KZG blob openings; the derivation of versioned hashes.

**Why.** The partitioned binary tree "breaks in-EVM verification of MPT state proofs" (EIP-8297, candidate J*). SSZ
transactions, receipts and blocks are the "pureth purges" box (candidate J*). Type-3 KZG transactions become invalid
at I* and blob transactions are removed at K* (candidates). What happens to the precompile `0x0a` after hash-based
blobs is a GAP. History windows are 8,191 blocks, which shrink in hours as slots shorten (EIP-8198).

**Smell.** RLP decoding, a Merkle-Patricia verifier, `blockhash(` with a lookback counted in blocks, `BLOBHASH`,
`BLOBBASEFEE`, a call to `0x0a`.

**Instead.** Keep such verification out of the immutable core: behind a component that can be replaced (and then say
in `audit/SECURITY.md` who can replace it), or out of scope.

## 15. Children a contract deploys, and addresses it predicts

**Rule.** A contract that deploys a child from bytecode it carries, or computes an address of another chain from that
bytecode, states what depends on it: which features stop when the child can no longer be deployed, and which other
deployment must carry the same bytes for a computed address to be right.

**Why.** Two different things can change under such a contract.

- *The formula does not change, in any text read.* A CREATE2 address is the last 20 bytes of a Keccak-256 hash of the
  deployer, a salt and the hash of the creation code. The binary state tree (EIP-8297, candidate J*) changes the
  tree's own hash and is "invisible to the EVM"; an account's code hash stays Keccak. The post-quantum roadmap
  replaces signatures, and a contract's address comes from no key. Longer addresses are on no fork: a proposal of
  2021, in which old addresses stay valid, has no EIP and no strawmap box (research direction;
  [after-hegota.md](after-hegota.md), section 8).
- *The bytecode's right to be deployed may.* EIP-8488, "Versioned Opcodes for Gas Repricing" (research direction, a
  draft with no fork): new code must use V2 opcodes that carry the new prices, and old code keeps the old prices. The
  draft enforces that with a gate on "CREATE, CREATE2, or any other code-creation path": runtime code that holds a
  repriced legacy opcode (it names `SSTORE`, `SLOAD`, `CALL`, `DELEGATECALL`, `CREATE`, `CREATE2`) or `GAS` is
  refused. As drafted, a factory deployed before the activation could not afterwards deploy a child that stores, calls
  or delegates. A minimal proxy holds `DELEGATECALL`, so it is one of them. A child whose stored code holds none of
  those opcodes is not refused by the rule as written, and how the gate's scan treats bytes that are data is not
  stated (GAP). Today's compiler output, which uses `GAS` for every external call, could not be deployed on that chain
  at all.

And a project's own later build (a correction, another compiler) carries other child bytecode, so an address one build
computes for a chain that runs another build is wrong.

**Smell.** `new X{salt: ...}` or a clone inside an entry point; a data contract written with `create`;
`type(X).creationCode` inside a `keccak256`; a stored or computed address of another chain derived from this build's
code; a chain whose own CREATE2 formula is not Ethereum's (zkSync-type chains) named as a target.

**Instead.**

- Nothing already deployed needs a new deploy to keep working. A child is deployed when its feature is set up, never
  on a path an existing user depends on (an exit, a claim, a payout of an existing escrow).
- The child's creation code and its salt formulas are frozen across builds, and a test pins their hash, so a later
  build either carries the same bytes or knowingly breaks the computed addresses.
- An address of another chain is checked by its owner on the chain it is used on, through a read that answers the
  computed address, before any value is sent.
- A design that must survive a chain on which today's bytecode cannot be deployed takes the fact from the party it
  belongs to (rule 3: a declared code hash or a declared address), at the price of a value that can be typed wrong.

```solidity
// In the project's tests: a build that changes the child's bytes turns this red before it changes any computed
// address
function test_escrowCreationCodeIsFrozen() public pure {
    assertEq(keccak256(type(Escrow).creationCode), PINNED_ESCROW_CREATION_HASH);
}
```
