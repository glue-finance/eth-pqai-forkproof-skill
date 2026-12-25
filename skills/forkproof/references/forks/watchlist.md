# EIP watchlist

**What this file is for:** numbered drafts that no fork carries and that change something a deployed contract meets
without breaking it: what each says, the evidence behind it, what to look at in your own contract, and what a test can
show today.
**Open next:** [unsafe-if-adopted.md](unsafe-if-adopted.md) for the drafts that would break something, and
[test-matrix.md](test-matrix.md), section 9, for the W rows.

**Checked 2026-12-22.** These numbered drafts have a specification and a consequence for deployed code, and neither
[Glamsterdam](https://eips.ethereum.org/EIPS/eip-7773) nor [Hegotá](https://eips.ethereum.org/EIPS/eip-8081) carries
them. The level of each is **research direction (draft EIP, no fork)** unless its entry says more. No activation or
client support is assumed.

Use the fork list for a proposal already under consideration. A watchlist entry moves to a named fork when the primary
list and an independent source agree. When it moves, keep the project's tests and their ids, update the levels, and
run the comparisons again on an engine that supports the change.

## W1: EIP-7782, Reduce Block Latency

- **Primary.** [Draft created 2024-10-05](https://eips.ethereum.org/EIPS/eip-7782). A configurable slot schedule
  permits a change from twelve seconds to six. The example epochs do not set activation. The specification scales
  execution gas and blob capacity per block. See [the size ambiguity](disagreements.md).
- **Independent evidence.** A [Geth and Prysm prototype](https://notes.ethereum.org/@miloss/Prototyping_EIP-7782)
  exercises six-second slots. [Attestation timing
  analysis](https://ethresear.ch/t/an-analysis-of-attestation-timings-in-a-6-s-slot/23016) examines the shorter voting
  window. Neither establishes fork inclusion.
- **What to look at in your contract.** Every cooldown, waiting period and per-period limit. A shorter interval
  changes how many blocks fit inside one of them. A rule that counts seconds of `block.timestamp` keeps its length; a
  rule that counts blocks does not.
- **A test today.** Run the same waiting rule on two grids of blocks, twelve seconds and six seconds apart. The
  contract must refuse at every step inside the wait and accept at the same second on both grids, with the same
  amounts. The test sets timestamp and height. It cannot establish throughput, inclusion or consensus timing. On a
  client that supports the draft, compare a slot transition with a skipped slot, and reassess separately whether the
  largest transactions still fit a block.

## W2: EIP-8358, Net Gas Metering for Account Changes

- **Primary.** [Draft created 2026-07-26](https://eips.ethereum.org/EIPS/eip-8358).
  Value calls pay a base of 4,000 gas and 2,500 per clean account changed. A qualifying reset to the original
  balance and nonce earns a 2,500 refund before the cap. The 2,300 stipend becomes a floor on forwarded gas.
- **Independent evidence.** The [technical
  review](https://ethereum-magicians.org/t/eip-8358-net-gas-metering-for-account-changes/29304/4) examines repeated
  transfers and unused stipend. The specification caps returned unused gas at the original forwarded amount. Price
  constants remain draft inputs.
- **What to look at in your contract.** Every place where it sends the native coin. A contract that sends the coin
  with all the gas left names no figure this draft can make wrong; whether the payee accepts the coin is then decided
  by the payee's own code. A `transfer`, a `send` or a `call{value: v, gas: g}` names one. What the contract does with
  a refused payment (revert, or credit the amount to the payee for a later withdrawal) must not depend on why the
  payee refused.
- **A test today.** Compare one deposit with the same amount split over several payments, one of them short. Compare
  two accepted payouts with a run in which the second payee explicitly refuses. In both, check the payer, the
  contract's books, the contract's balance, the payee's wallet and the payee's credit. A deliberate refusal exercises
  the fallback. It cannot establish which receivers run out of gas under the draft. On a client that supports the
  draft, measure the clean, repeated and reset paths separately, each as a transaction of its own.

## W3: EIP-8311, Increase Calldata Floor Cost to 96

- **Primary.** [Draft created 2026-06-20](https://eips.ethereum.org/EIPS/eip-8311): the calldata floor of EIP-7976
  rises from 64 to 96 gas a byte.
- **Independent evidence.** Its discussion thread of 2026-06-25 names no fork.
- **What to look at in your contract.** Nothing in the code: the floor is the sender's price. It binds a call only
  when the call's calldata, priced at the floor, costs more than the regular gas the call uses. The calls to look at
  are the ones with long lists or long byte strings and little work per byte.
- **A test today.** The engine charges today's 64. For each entry point, count the bytes of its calldata in the
  longest shape a caller can send, multiply by 96, and compare with the regular gas the engine measured. Report the
  first price per byte at which the floor would bind, and for which call.

## W4: EIP-7971, Hard Limits for Transient Storage

- **Primary.** [Draft created 2025-06-12](https://eips.ethereum.org/EIPS/eip-7971): at most 131,072 distinct transient
  slots in one transaction, and cheaper TLOAD and TSTORE.
- **Independent evidence.** [EIP-8007](https://eips.ethereum.org/EIPS/eip-8007) lists it as declined for Glamsterdam's
  repricing.
- **What to look at in your contract.** Every transient mark written once per item of a list the caller names (a mark
  against duplicates, a per-pool or per-asset balance), and what the protocols it calls write in the same transaction.
- **A test today.** Walk the engine's debug trace of the longest call that lands (Foundry records it with `-vvv`) and
  count the distinct transient slots. The same walk can count the memory pages of EIP-7923 (declined for Hegotá in
  EIP-8081; its cap is 16,384 pages). The engine enforces no limit.

## W5: EIP-8555, State Gas Refill on SELFDESTRUCT

- **Primary.** [Pull request #12892](https://github.com/ethereum/EIPs/pull/12892), open: it "refills state gas for
  contracts created and destroyed by `SELFDESTRUCT` in the same transaction ... Storage is not refilled", and "No
  opcode changes its behavior, and no contract observes the refill during execution." Declined for Hegotá at ACDE #251
  (2026-12-17).
- **What to look at in your contract.** Nothing, unless it creates and destroys contracts inside one transaction.
- **A test today.** A structural pin: no runtime you ship, and no contract your contract deploys, holds SELFDESTRUCT.

## W6: EIP-1930, CALLs with strict gas semantic

- **Primary.** [EIP-1930](https://github.com/ethereum/EIPs/blob/master/EIPS/eip-1930.md), a Draft: new call
  instructions (0xe0 to 0xe2) that "guarantee the requested gas or fail the calling frame"; "It cannot change the
  behaviour of contracts that are already deployed." Declined for Hegotá at ACDE #251 (2026-12-17).
- **Independent evidence.** Its Magicians thread (30585).
- **What to look at in your contract.** Nothing in code already deployed: only new code can hold the instructions.
- **A test today.** A structural pin on the built code: no runtime you ship executes a byte that the compiler's target
  leaves undefined, so an instruction assigned to such a byte later changes nothing in it.

## Drafts with no entry of their own

Each changes nothing for code already deployed, so none needs a test: `SLOTDURATION` (EIP-8484, pull request #12619: a
new instruction that gives the slot's length), State Conditions for Frame Transactions (pull request #12953: a frame
transaction declares the storage values and the code its own validation reads) and Native Authenticator EOAs and
Delegation (pull request #13002: an account derived from an authenticator contract, with a 20-byte address; the caller
a contract sees is still that address).

## The other list

A proposal on no fork that would HARM a contract which relies on the old behaviour is not here: it is in
[unsafe-if-adopted.md](unsafe-if-adopted.md), with its class (`funds`, `liveness`, `limits`) and what to measure.
