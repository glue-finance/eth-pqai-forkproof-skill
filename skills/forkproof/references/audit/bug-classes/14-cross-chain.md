# Cross-chain delivery and differences between chains

**What this file is for:** the bug classes of an app that is deployed on more than one chain, that sends value or
instructions from one chain to another, or that computes an address on a chain it cannot read.

**Open next:** [13-signatures-and-replay.md](13-signatures-and-replay.md) for messages replayed between chains,
[16-external-calls-and-payments.md](16-external-calls-and-payments.md) for a contract that keeps deliveries for
others, [the index](../bug-classes.md).

**Applies when:** parts 1 and 3, you deploy on any chain other than the one you tested on. Part 2, value or a message
crosses. An app on one chain only writes parts 1 and 2 as N/A with that reason, and still checks part 3.

**The section's lists.** Cyfrin `SOL-McCc-1` to `SOL-McCc-13`, `SOL-AM-ReplayAttack-2`, `SOL-Integrations-Uniswap-3`;
Zealynx Krait `.claude/skills/krait/detector/modules/cross-chain-bridge.md`; Trail of Bits
`plugins/building-secure-contracts` (chain notes). They raise the six classes of part 1 together. Repositories and
licences are in [ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "This skill": the class was added here, and no
firm's checklist is cited for it. "No single firm cited": the class sits in the area of the lists above, and no firm
is named for this exact shape.

## Contents

- [1. The same code on different chains](#1-the-same-code-on-different-chains)
  - [An id names one record in the world, or the app says it does not](#an-id-names-one-record-in-the-world-or-the-app-says-it-does-not)
  - [An amount is read with the decimals of the chain it is on](#an-amount-is-read-with-the-decimals-of-the-chain-it-is-on)
  - [Time is measured in seconds, not in blocks](#time-is-measured-in-seconds-not-in-blocks)
  - [Every instruction the build uses exists on every target chain](#every-instruction-the-build-uses-exists-on-every-target-chain)
  - [The native coin and its wrapped form are what the code expects](#the-native-coin-and-its-wrapped-form-are-what-the-code-expects)
  - [The powers of a bridged asset's issuer are known](#the-powers-of-a-bridged-assets-issuer-are-known)
- [2. Value and instructions that cross](#2-value-and-instructions-that-cross)
  - [Instructions written here are checked where they land](#instructions-written-here-are-checked-where-they-land)
  - [Funds sent to an address computed from their instructions obey only those instructions](#funds-sent-to-an-address-computed-from-their-instructions-obey-only-those-instructions)
  - [An address computed for another chain rests on three facts that cannot be checked here](#an-address-computed-for-another-chain-rests-on-three-facts-that-cannot-be-checked-here)
  - [An address that anyone can fund treats every order as a stranger's](#an-address-that-anyone-can-fund-treats-every-order-as-a-strangers)
  - [Instructions never name a record of another chain by a number anyone can take](#instructions-never-name-a-record-of-another-chain-by-a-number-anyone-can-take)
  - [A fee per action is not paid again on funds that came back](#a-fee-per-action-is-not-paid-again-on-funds-that-came-back)
- [3. Deploying large contracts](#3-deploying-large-contracts)
  - [Each contract fits in one transaction and one block of its chain](#each-contract-fits-in-one-transaction-and-one-block-of-its-chain)
  - [A deploy margin is measured on the right part of the bill](#a-deploy-margin-is-measured-on-the-right-part-of-the-bill)

## 1. The same code on different chains

### An id names one record in the world, or the app says it does not

**The property.** A record id of one chain is never accepted as a record of another.

**How it breaks.** Ids are running numbers on every chain. An indexer, a bridge or a signed message carries "position
12" to another chain, where position 12 belongs to somebody else.

**How to test it.** Put the chain id into the id (`block.chainid << 192 | ++sequence`) or beside it in every message.
Create the same sequence under two chain ids (`vm.chainId`) and assert that no id repeats, and that an id of the other
chain is refused as unknown.

**Raised by.** The section's lists.

### An amount is read with the decimals of the chain it is on

**The property.** The same asset with other decimals on another chain keeps its value when it crosses and when it is
priced.

**How it breaks.** The code or its configuration holds the decimals of the first chain. On another chain the same
stablecoin has another number of decimals, and every price, limit and delivery is wrong by a power of ten.

**How to test it.** Run the core scenario with the same asset at 6 and at 18 decimals and assert the same value
outcome. Read `decimals()` on a fork of each target chain and compare it with the configuration file.

**Raised by.** The section's lists.

### Time is measured in seconds, not in blocks

**The property.** No period, delay or rate depends on how often a chain makes a block.

**How it breaks.** A week is written as a number of blocks of 12 seconds. On a chain with other block times it lasts a
day or a month.

**How to test it.** Search the source for `block.number` and for constants that are a number of blocks. For each one
that stays, run the scenario with 1-second and 12-second blocks and assert the same outcome.

**Proved by.** `TIME-1`

**Raised by.** The section's lists.

### Every instruction the build uses exists on every target chain

**The property.** The compiled code runs on the oldest rules among the target chains.

**How it breaks.** The compiler emits `PUSH0`, or the source uses transient storage, and a target chain does not
support it. The deployment fails, or one rare path does.

**How to test it.** Set `evm_version` to what the oldest target chain runs. On a fork, and once by a real transaction
on each chain's test network, run every path that uses a recent instruction. A fork runs the chain's STATE under the
test framework's own engine, so a fork alone does not prove that the chain supports the instruction.

**Raised by.** The section's lists.

### The native coin and its wrapped form are what the code expects

**The property.** On each target chain the native coin has one interface that the code handles, and the wrapped coin
behaves like the contract the code was written for.

**How it breaks.**
- The native coin also exists as an ERC-20 at a fixed address, so one balance is counted twice, or it moves by a call
  that the code does not see.
- The wrapped coin does not behave like WETH9: its deposit or its fallback differs, or it is a bridged token without
  `withdraw`.

**How to test it.** On a fork of each target chain: wrap, unwrap, pay and receive through your own entry points, and
compare the balances. Pass the native coin under both of its names in one call, where two names exist, and assert that
it is counted once or refused.

**Raised by.** The section's lists.

### The powers of a bridged asset's issuer are known

**The property.** The app knows which version of an asset it accepts, and what its issuer or its bridge can do with
it.

**How it breaks.** The bridged version can be frozen, paused, upgraded or migrated by an account the first chain's
version does not have, or two bridged versions circulate and only one can be redeemed. The app treats them all as the
original.

**How to test it.** For each asset and chain, list in `audit/DEPENDENCIES.md` the address, the issuer and its powers
(freeze, pause, mint, upgrade). Run the pausing and blocklisting tokens of `test/kit/HostileTokens.sol` through your
exits. Assert that a second version of the asset is refused, or is kept as a separate currency.

**Raised by.** The section's lists.

## 2. Value and instructions that cross

### Instructions written here are checked where they land

**The property.** A delivery executes only instructions that are true on the target chain and that come from who they
claim to come from, and a delivery that is not executed returns to a place where the next attempt can use it.

**How it breaks.**
- The instructions are written on chain A and can be checked only on chain B: a pool or record id that exists on A
  means nothing on B, and "itself" by id may be another record there.
- The receiver trusts the message. Anyone can call it and pretend to be the bridge, or hand it instructions meant for
  another app.
- The transport refunds an unfilled delivery to an address the sender chose, and that address is a user or a contract
  that cannot use it.
- The transport takes its fee out of the amount, so the delivery is always short, and a rule that expects the exact
  amount refuses it for ever.
- Records on several chains feed each other in a loop: one call on one chain, many hops across chains.

**A design that removes it.** Let no instruction cross. The sender pushes funds to an address on B, and what happens
to them is decided by settings that were written and checked on B.

**How to test it.** Recompute every word of the order independently and compare it with what the router received.
Assert that the tokens are on the router when it is called, and that it has no allowance over anything else. Let the
router revert: the whole flow reverts and the funds stay. Let it re-enter: refused. Send two records through one
router: they never mix. Run a round trip under two chain ids in one test, and assert every fee and every arrival to
the unit. A target that is recognisably wrong from this chain (a zero address, this chain's own id, the app's own
address) is refused when it is written.

**Raised by.** Zealynx Krait `.claude/skills/krait/detector/modules/cross-chain-bridge.md`; Cyfrin `SOL-McCc-*`
(message validation, replay, chain ids); Pashov `trust-gap-agent.md` (the bridge as a trust boundary).

### Funds sent to an address computed from their instructions obey only those instructions

**The property.** When an address is derived from the instructions (`CREATE2` with their hash as the salt), only the
true instructions reach the funds, whoever presents them.

**How it breaks.** This is an alternative to trusting a messenger, and it holds only if every word that decides where
value goes is in the hash. It breaks when the fee, the destination, the version, the payload bytes or the word that
separates two equal orders is left out. It breaks when the creation code is not constant (a constructor argument),
when the formula hashes other code than the one that is deployed, when somebody other than the app can deploy or empty
the address, or when the amount is taken from an announcement and not measured.

**How to test it.** Fuzz one word of a true order at a time, the payload bytes and each identity word included:
refused, the funds intact, nothing deployed. Then the true order lands. Pin the hash of the creation code as a literal
in a test, so that a build that changes it is caught before the deployment. Assert that the app's view of the address
equals the `CREATE2` rule, and that a real deployment lands there. A stranger who deploys the same code with the same
salt gets another address. Check the whole interface of the deployed code: only the app can move funds. A fee on the
funds is always less than the whole.

**Raised by.** No single firm cited.

### An address computed for another chain rests on three facts that cannot be checked here

**The property.** Before the first delivery, somebody compares the computed address with the target chain's own
answer.

**How it breaks.** The source chain computes a deposit address on the target. It relies on the address of the target
contract it was given, on the target having the same creation code, and on the target's `CREATE2` following the EVM
rule. If the first is wrong, nobody can ever open the address. If either of the others is false, the address is
another one there. A fork test cannot prove the third fact, because it runs the chain's state under the test
framework's own engine.

**How to test it.** Compare the address that the source derives with the address that the target contract itself
answers, on the target chain's finalised state, for the same inputs. Deploy a real instance there and assert that it
lands at that address. Assert that the router is handed exactly the derived address, and that changing the target
moves the next delivery. Refuse at the write what is recognisably wrong. Show a mismatch to the owner in the interface
before the first delivery.

**Answered when.** `deploy`: the target chain gives its own answer only then.

**Raised by.** No single firm cited.

### An address that anyone can fund treats every order as a stranger's

**The property.** An address that accepts funds before any code exists there, and that a permissionless entry point
opens, gives nobody power over other people's funds.

**How it breaks.**
- A self-made order reaches the funds, the records or the balance of another order.
- A fee equal to the whole amount is accepted, and whoever opens the address keeps everything.
- A hostile token sent to the address stops the honest token's landing, because the opening call moves every token it
  finds.
- The token's hook re-enters the opening call.

**How to test it.** Put a bystander order beside the hostile one and assert that no word and no balance of it moves.
Set a fee at the whole: refused. Send a hostile token to the address and land the honest one: it lands, and the
hostile token stays. Deliver in several parts, deliver late, open an address that was emptied: the parts add up, the
late one lands, the empty one is refused. Re-enter from a token hook: refused by the guard.

**Raised by.** No single firm cited.

### Instructions never name a record of another chain by a number anyone can take

**The property.** A record named across chains is bound to its creator or to its content, not to its place in a
sequence.

**How it breaks.** Instructions on A name "vault 57" of B before it exists there: the source was set up first, or the
id was mistyped, or it was read from a block that was later reorganised. Ids are given in order to whoever asks. The
first person to create number 57 receives every delivery, and a frozen configuration repeats the loss for good.
**A design that removes it.** Name an address derived from the creator's own key. Or carry the creator (or a stored
key) beside the id and check both. Or refuse in the interface a target that is not on B's finalised state.

**How to test it.** Execute the honest instructions with nobody racing. Then let a stranger create the named id first,
with terms that pay the stranger, and execute the same instructions. Assert that the stranger gains at most the public
fee for the call.

**Raised by.** This skill.

### A fee per action is not paid again on funds that came back

**The property.** A caller who is paid a share of what an action moves is paid once for the same funds.

**How it breaks.** The action sends the whole balance of a payment address through a transport and pays its caller a
share. The transport returns the funds to that address, as a refund or inside the same call instead of reverting. The
caller executes again, in a loop within one transaction, until the fee has consumed the funds.

**How to test it.** Measure the balance of the payment address after the push and again after the external call, and
refuse the action when it grew. Compare with what legitimately stayed there, so that the remainder of a partial
release does not trip the rule. Use a router that returns the whole, one unit, and a fuzzed part: each time the action
is refused and the caller is paid nothing. A router that pays another address is not refused, and neither is a
legitimate remainder. A caller that loops in one transaction collects at most one fee per release. A refund that
arrives in a LATER transaction cannot be told from new proceeds without a second address: write down whether the fee
is paid on it again.

**Raised by.** This skill.

## 3. Deploying large contracts

The gas rules named in this part, with their level and their dates, are in
[../../forks/glamsterdam.md](../../forks/glamsterdam.md).

### Each contract fits in one transaction and one block of its chain

**The property.** Every contract of the system can be created on every target chain.

**How it breaks.** Under state pricing a single `CREATE` costs about 1,530 gas per runtime byte (EIP-8037): a 49 KB
library needs about 76M gas in one transaction, above the block gas limit of some chains.

**How to test it.** For each contract compute the deploy gas and compare it with the block gas limit of each target
chain, read on a fork, before the launch.

**Raised by.** No single firm cited.

### A deploy margin is measured on the right part of the bill

**The property.** The two bills of a creation are compared with two different limits.

**How it breaks.** Under Glamsterdam's rules a creation pays two bills. Its code deposit is EIP-8037 state gas,
`(len + 120) * 1,530`, billed apart against the block gas limit. Its regular gas is what EIP-7825's 2^24
per-transaction cap bounds. A gate that compares the whole creation with the transaction cap confuses the two: every
added byte appears to consume the margin of the transaction cap, although it is deposit.

**How to test it.** Read the regular part from an engine that bills the deposit as state gas, and pin its margin
against 2^24. Record the state part against the block gas limit of each target chain. Run both again with every new
function.

**Raised by.** No single firm cited.
