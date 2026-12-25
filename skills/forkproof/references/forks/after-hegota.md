# After Hegotá: I*, J*, K*, L*, Lean Ethereum, and what is on no fork

**What this file is for:** the forks drawn after Hegotá, box by box, and Lean Ethereum: what a deployed contract would
see of each, and what is on no fork at all.
**Open next:** [forkproof.md](forkproof.md) for the code rules, [post-quantum.md](post-quantum.md) for the
post-quantum transition, [unsafe-if-adopted.md](unsafe-if-adopted.md) for the drafts that would break something, and
[test-matrix.md](test-matrix.md) to imitate a change in a test.

**Checked 2026-12-22.** One item after Hegotá is scheduled: PQ-Orbit (EIP-8558) for Izar (ACDC #194, 2026-12-22,
[post-quantum.md](post-quantum.md)). No other item of a fork after Hegotá is. **Tag convention:** every box below is a
**candidate**, a box in a fork column of the strawmap drawing stamped "updated Dec 14, 2026", unless its line carries
a tag of its own. A date beside a fact is the date of the outside text the fact comes from. URLs:
[sources.md](sources.md).

## Contents

1. What the strawmap is, and how far to trust a column
2. Box by box, per fork
3. Slot time
4. State: the partitioned binary tree
5. Gas and pricing
6. Blocks, receipts, transaction formats, blobs
7. Lean Ethereum
8. What is on no fork at all
9. Gaps

## 1. What the strawmap is, and how far to trust a column

The strawmap is the draft roadmap of the Foundation's protocol cluster (strawmap.org: a drawing plus the repository
ethereum/strawmap). Its disclaimers, verbatim: "strawman: work-in-progress rough consensus"; "EF takes: not
authoritative or representative"; "arrows: represent throughlines, not hard dependencies". I* and J* are placeholder
names; the consensus calls name the consensus side of I* **Izar**.

**The dates are unsettled.** The labels of the drawing put Hegotá at "mid 2027", I* at "late 2027", J* at "early
2028", K* at "late 2028" and L* at "mid 2029". Its own change log of the same day reads "accelerate H* and I* to "mid
2027" and "late 2028"; 9-month cadence after that". The Foundation's post-quantum plan (pq.ethereum.org/plan) gives
Izar as April 2027 with one consensus design or August 2027 with another ([disagreements.md](disagreements.md)).

**Boxes move.** Depend on the direction of travel (post-quantum signatures, a binary tree, shorter slots,
multidimensional gas, mandatory proofs), never on the column a box sits in.

Headliners (the box colours, consensus and execution): I* leanXMSS attestations and mempool aggregation; J* decoupled
consensus and the partitioned binary tree; K* quick slots and mandatory 1-of-1 proofs; L* 1-round finality and native
rollups.

## 2. Box by box, per fork

### I* ("late 2027" on the drawing; the consensus side is named Izar)

| Box (EIP) | What a deployed contract sees |
| --- | --- |
| mempool aggregation of leanSPHINCS proofs (EIP-8288, Draft 2026-06-03, execution headliner) | A new frame mode, two block header fields and a payload field; no new instruction; "It does not modify the behavior of existing transactions". |
| leanDA sampling (EIP-8479 draft, pull request #12604) | Hash-based blob commitments proven by a STARK; type-3 KZG blob transactions invalid at activation; blobs move into frame transactions; `BLOBHASH` returns `0x02` followed by `commitment[1:]`; what happens to the precompile `0x0a` is not said (GAP). |
| leanPCS frame (draft of 2026-11-01) | A transaction declares polynomial-commitment claims and a contract runs the rest in the EVM with a new `MULFIELD` instruction: new code only. |
| keyed nonces (EIP-8250), recent roots (EIP-8272), both declined for Hegotá | Frame-transaction infrastructure: many users can share one sender address. |
| leanXMSS attestations (consensus headliner); leanVM proofs (Hegotá, offchain) | Consensus internals: nothing. |

Izar's consensus is PQ-Orbit (EIP-8558, scheduled on ACDC #194, 2026-12-22): [post-quantum.md](post-quantum.md).
EIP-8148 (a validator's own sweep threshold) and the declined instructions EIP-8455 and EIP-8456 are to be looked at
again for this fork (ACDE #251, 2026-12-17).

### J* ("early 2028" on the drawing)

| Box (EIP) | What a deployed contract sees |
| --- | --- |
| partitioned binary tree (EIP-8297, Draft 2026-06-11, execution headliner) | Section 4 below. |
| decoupled consensus (EIP-8453 draft, pull request #12566, consensus headliner) | Block production separated from finality; its effect on `PREVRANDAO`, beacon roots and reorg depth is not specified (GAP). |
| FOCIL (EIP-7805) | Inclusion of a listed transaction, never a position ([hegota.md](hegota.md), section 3). |
| data repricing (the box names no EIP number) | The sender's price for data. A calldata floor of 96 gas a byte (EIP-8311, no fork) binds only a call whose floor is above its regular gas: [watchlist.md](watchlist.md), W3. |
| pureth purges (EIP-7919 meta, Stagnant) | Section 6 below. |
| fast payload broadcast (EIP-8411, declined for Hegotá on ACDC #193); distributed blob reconstruction (EIP-8371); validity-only partial state; the bar "data availability increases" | Nothing. |

### K* ("late 2028" on the drawing)

| Box (EIP) | What a deployed contract sees |
| --- | --- |
| quick slots (EIP-8198, Draft 2026-03-17, consensus headliner) | Section 3 below. |
| multidimensional pricing (EIP-7999, Draft 2025-08-04) | Section 5 below. |
| EVMify long-tail precompiles (EIP-8200, Draft 2026-03-21) | RIPEMD-160 (`0x03`), MODEXP (`0x05`) and BLAKE2f (`0x09`) become EVM code at the same addresses: "Contracts that pass a fixed gas amount to these addresses may revert if the EVM implementation costs more than the precompile did". `ecrecover`, SHA-256, the curve precompiles and P256 are not covered. |
| remove blob transactions | Type-3 transactions and blob gas removed; `BLOBHASH`, `BLOBBASEFEE` and `0x0a` not mentioned. |
| tapered issuance burn (EIP-8363) | "No changes are required to the execution layer or to existing on-chain contracts". |
| mandatory 1-of-1 proofs (execution headliner); payload sampling (EIP-8142); leanCL in Lean 4; decentralized state | Nothing directly; the EVM runs inside provers. |

### L* ("mid 2029" on the drawing)

| Box (EIP) | What a deployed contract sees |
| --- | --- |
| slot duration decreases (a bar from L* to "longer term", no values) | Further slot cuts: section 3 below. |
| 1-round finality (consensus headliner) | Faster finality; its effect on `PREVRANDAO`, beacon roots and reorg depth is not specified (GAP). |
| native rollups (EIP-8079, execution headliner) | A precompile that verifies a state transition, at an address the text gives as "TBD", and a header field `burned_fees`. |
| attester-proposer separation; real-time cl-asm proofs; tech debt reset; p2p unification | Nothing. |

### Longer term (no date) [research direction]

Return to 1M attesters; distributed block building; 51% attack auto-recovery; secret proposers; a shielded pool in the
consensus layer; blob streaming; proofs of custody; short-dated blob futures; a sharded mempool; an encrypted mempool
(EIP-8184: a decrypted transaction is "executed against the header of the block in which their ST ticket was committed
to"); wormholes (EIP-7503); endgame state. The drawing marks several of them, and tapered issuance burn, with the sign
it uses for "uncertainty about ever shipping". A hidden side section of the drawing of 2026-11-27 parks, among others,
VDF randomness, an attester cap, "3x/year gas limit" (EIP-7938), announce nonce (EIP-8077) and transaction assertions
(EIP-7906).

## 3. Slot time

- **EIP-8198, quick slots** [candidate, K*; declined for Hegotá]. The slot length becomes a schedule changed only at
  forks; its mainnet entry is 10,000 ms; 32 slots per epoch stay. In the EIP's words, "logic based on block.timestamp
  is unaffected"; durations counted in blocks end sooner; per-block rates rise per unit of time; the 8,191-entry
  buffers of EIP-2935 (block hashes) and EIP-4788 (beacon roots) shrink from about 27.3 hours to about 22.8.
  Validators are expected to lower the gas limit by 5/6 ahead of the fork.
- **"slot duration decreases"** [candidate, a bar from L*, no values].
- **EIP-7782, six-second slots** [research direction (draft EIP, no fork)]: [watchlist.md](watchlist.md), W1.
- **What holds**: `block.timestamp` in whole seconds, strictly increasing. Only slots shorter than one second would
  break that, and no source draws them. **What does not**: seconds per block; `block.number` or `SLOTNUM` as a clock;
  a per-block rate keeping its rate per minute.

**What to check in your own contract.** Keep every clock in seconds of `block.timestamp`. Run each time-based rule
across a change from 12 to 10 seconds a block, with empty slots included, at the boundary of the block where the
change happens, and on six- and twelve-second grids: the results must be the same at the same second.

## 4. State: the partitioned binary tree

- **EIP-8297** [candidate, J* execution headliner; text last changed 2026-09-24]. One tree for accounts, code and
  storage replaces the hexary trie. Code sits in 31-byte chunks addressed by the code's hash; storage slots 0 to 63
  sit in the account's header group, every further group of 256 consecutive slots shares one group, and mapping
  entries land in separate ones. "This EIP does not change the gas schedule." "The change is invisible to the EVM"; it
  "breaks in-EVM verification of MPT state proofs". `EXTCODEHASH` stays a Keccak hash. A write of zero deletes the
  key. The tree's own hash is "not final".
- **The migration, EIP-8347** [candidate, with EIP-8297; Draft, last changed 2026-09-30]. State-access costs "are
  repriced in a **separate gas-repricing EIP**, planned but not yet published", which "must activate at a fork
  **before**" the tree if access under the tree is dearer. A migration was rehearsed on a devnet (ethresear.ch,
  2026-12-16).
- **EIP-4762** (statelessness gas, Draft 2022-02-03) [research direction (draft EIP, no fork)] is the one text with
  numbers for tree-shaped gas: 1,900 per group first touched, 200 per slot or 31-byte code chunk, 3,000 per group
  written plus 500 per slot plus 6,200 to fill an empty one, executed code charged per chunk. How to measure what it
  would do to a contract is in [unsafe-if-adopted.md](unsafe-if-adopted.md), U2.
- **EIP-7864** (unified binary tree, Draft 2025-01-20) [research direction (draft EIP, no fork)] is the earlier tree
  EIP-8297 builds on.
- **What a contract may rely on**: EVM storage semantics, `EXTCODEHASH`, CREATE2 addresses. **Not on**: verifying MPT
  state, receipt or transaction proofs; the header format behind `BLOCKHASH`; the cost of a slot being independent of
  where it sits.

**What to check in your own contract.** Find every place where the code verifies a proof of state, a receipt or a
transaction against a block header: that verifier stops working when the tree or the block format changes, so a
contract that nobody can upgrade should hold none. Pin that, and that the storage sits under namespaced slots. To see
how far a repricing can go, price each entry point by the code chunks it loads and by its slots as the tree would
group them, at several prices per chunk.

### Who holds the state, expiry, and clearing a slot

- **Clearing.** Under EIP-8297 a write of zero is a deletion and "absent keys occupy no nodes". EIP-4762 says the
  opposite about freeing ([disagreements.md](disagreements.md)) and prices a clear like any edit. No gas schedule
  exists for EIP-8297's tree.
- **Expiry is research only**, and every design read makes old, untouched state harder to touch. EIP-7736 (Stagnant):
  a group of 256 slots expires 6 to 12 months after its last write, and a later read or write reverts until a
  resurrection transaction restores it. The post "Hyper-scaling state by creating new forms of state" (2026-02-05)
  calls expiry "very hard to make backwards-compatible" and proposes to keep existing state "almost exactly as is"
  while it becomes relatively dearer [speculation]. No design charges a fee for holding a slot, and the drawing has no
  box for expiry, rent or a reward for deleting.
- **Refunds.** EIP-3298, which would remove the refund for clearing, is declined for Hegotá and is a draft a later
  fork can take. Clearing refunds "reduce gas costs by at most roughly 1.2%" on mainnet (research post, 2026-09-07).
- **What follows for a contract** [derived]: erasing a dead slot helps whoever stores the state and is paid by the
  caller. The exposed shape is one call that clears many slots long after they were written. A clear that rides a call
  which touches the same slots anyway, a few at a time, is exposed to none of the proposals above.

## 5. Gas and pricing

- **EIP-7999, unified multidimensional fee market** [candidate, K*; text last changed 2026-08-14]. Execution, blob and
  calldata gas each get a base fee; the new type's `gas_limit` covers execution only; a legacy transaction has its
  calldata gas subtracted from its `gas_limit`; a new opcode `CALLDATABASEFEE` at `0x4b`, the byte of `SLOTNUM`
  ([disagreements.md](disagreements.md)). New calls forward "some reasonable fraction of all gas across dimensions"
  and take no stipend.
- **EIP-8488, "Versioned Opcodes for Gas Repricing"** [research direction (draft EIP, no fork), created 2026-11-08].
  New contracts use "V2" opcodes that carry the EIP-8037 / 8038 prices, without `GAS`; "Legacy contracts continue to
  execute under the pre-Glamsterdam gas schedule indefinitely". Its deployment gate scans runtime code stored after
  its activation and refuses it when it holds a repriced legacy opcode (`SSTORE`, `SLOAD`, `CALL`, `DELEGATECALL`,
  `CREATE`, `CREATE2`) or `GAS`. A contract deployed before could then no longer deploy a child that holds one, and
  today's compiler output could not be deployed. The text says nothing about how an address is computed.
- **"gas limit increases"** [candidate, an offchain bar from Hegotá onward]; validators vote it. EIP-7938 (Stagnant)
  proposes a schedule.
- **No box and no EIP** for: changing the per-transaction cap (EIP-7825, 2^24), changing the 63/64 rule, removing
  `GAS` for existing contracts, or removing the gas argument of `CALL`.

## 6. Blocks, receipts, transaction formats, blobs

- **Pureth purges** [candidate, J*] links EIP-7919 (Stagnant): SSZ transactions (6404), receipts (6466), withdrawals
  root (6465), blocks (7807), bloom removal (7668), a log index (7745), 7708, 7799. Which of them J* carries is not
  specified (GAP). A contract that verifies RLP receipts or transactions against a header breaks if SSZ ships.
- **Type-3 KZG transactions** invalid at I* (EIP-8479's draft), **blob transactions** removed at K* [both candidate].
- **Retiring legacy transaction types** in general: no EIP or box (GAP); the shortlist says "may well" [speculation,
  2026-11-16].

## 7. Lean Ethereum

Lean Ethereum is the umbrella for the post-quantum and proving work, spread over I* to L* (and M* on ethereum.org)
[research direction].

- **Execution.** Buterin's RISC-V proposal [speculation, a forum post of April 2025]: "Old-style EVM contracts will
  continue to work and will be fully two-way interoperable"; "the gas schedule will reflect proving times". No
  published variant removes deployed bytecode or changes storage, call or address semantics. The open risk is relative
  gas cost, not meaning.
- **Hashing cost.** EIP-7667 [research direction (draft EIP, no fork)]: `KECCAK256` from 30 + 6 per word to 300 + 60.
  EIP-8563 (a `keccak-f` instruction, an open pull request) is proposed for Hegotá ([hegota.md](hegota.md), section
  1): new code only.
- **Hash of the protocol.** EIP-8526, "SSZ SHAKE256/320 Merkleization" [research direction (draft EIP, no fork),
  created 2026-11-30], and EIP-6493 (SSZ transaction signatures) use SHAKE256 with a 320-bit output. A contract that
  checks an SSZ proof against an EIP-4788 beacon root would need the new hash [derived]. The `KECCAK256` instruction
  and its result do not change.
- **Post-quantum verification precompiles.** Declined by default for Hegotá ([hegota.md](hegota.md), section 1).
  EIP-8538 (SLH-DSA, Draft, created 2026-12-05) and the drafts for ML-DSA and Falcon are research directions;
  ethereum.org names J* for such precompiles [research direction].
- **P256VERIFY's removal** (`0x100`, pull request #12811) [research direction, draft with no number]: "From
  activation, `0x100` is no longer a precompile"; callers "keep reading empty return data as an invalid signature".
- **BN254 is insecure against classical attackers** (the Foundation's post, 2026-12-06): "Rollups, bridges and
  applications using BN254 proofs, on any chain, should re-examine their defence in depth." No EIP or fork changes the
  precompiles `0x06` to `0x08` (GAP).
- **EIP-8425, secp256k1 Retirement and Account Recovery** [research direction (draft EIP, no fork)]: a freeze of
  accounts whose key is a secp256k1 key, and a recovery that "writes `0xef0101 || source` to the recovered account".
  What it would do to the owner of a position is [unsafe-if-adopted.md](unsafe-if-adopted.md), U6.
- **The Foundation's position**, not a schedule ("PQAI #2: Cryptographic War Mode", 2026-12-08): "Until Ethereum is
  post-quantum on Mainnet, the EF is in war mode". It proposes no rule for deployed contracts.

`KECCAK256`, CREATE2 addresses, ERC-7201 slots and Merkle proofs rest on a hash that quantum algorithms weaken and do
not break; no source proposes changing them.

## 8. What is on no fork at all

- **Longer addresses.** A forum post of 2026-12-14 (ethereum-magicians.org, topic 30775) wants 160-bit security for
  the protocol and tentatively keeps 20-byte addresses [speculation]. A proposal of 2021 for 32 bytes has no box and
  no EIP. EIP-8297 passes every address to the tree as 32 bytes, so the state tree has the room.
- A change to how `CREATE` or `CREATE2` computes an address, or to the result of `KECCAK256`.
- Removing caller-capped child calls: the shortlist's own speculation ([shortlist.md](shortlist.md)).
- Removing `GAS` for existing contracts; changing 63/64; changing the per-transaction cap.
- State expiry, storage rent, a fee for holding a slot, a reward for deleting state.
- EOF; removing CALLCODE.
- A gas schedule for state under EIP-8297's tree.

## 9. Gaps

- The execution-layer name of I*, and the names of J* and later forks.
- What happens to the precompiles `0x01`, `0x06` to `0x08` and `0x0a` after the hash-based transition.
- Slot lengths after 10 seconds.
- `PREVRANDAO`, EIP-4788 roots and reorg depth under decoupled consensus or 1-round finality.
- The gas of storage and code under the binary tree.
