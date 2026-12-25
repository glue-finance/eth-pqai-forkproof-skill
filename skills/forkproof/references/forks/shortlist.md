# The shortlist: nine features of Ethereum expected to change

**What this file is for:** the nine features a public post of 2026-11-16 expects to change: for each, what the post
says, how firm the proposals behind it are, what breaks in a contract, and what a contract may still rely on.
**Open next:** [forkproof.md](forkproof.md) for the code rules, and the fork file an item names for its detail.

**Checked 2026-12-22.** The source is a section of Vitalik Buterin's document "My views on EIP-8037", linked from his
X post of **2026-11-16** with the shortlist attached as an image (the document itself is end-to-end encrypted; its
surrounding text is known only through two translations that agree). Its premise, verbatim: "the strawmap is at this
point quite mature, so any breaking changes can be forecasted to a high level of reliability." The translations add:
he asks core developers for a fuller "blacklist" of features expected to change and "preferably a whitelist" of
those that will not; the EVM as a whole is not on the blacklist, but the gas cost of each opcode is. **No whitelist
is published.** URLs: [sources.md](sources.md).

The shortlist is one author's list. Its items carry the level of the proposals behind them, never the author's own
confidence: where the author says "likely" and no EIP exists, the level is speculation or research direction.

## Contents

1. Any gas mechanics
2. State tree and block hashing
3. The field used for blob point-evaluation
4. Other changes to blob structure
5. ECRECOVER
6. Anything consensus layer
7. Slot time
8. Feasibility of distributed block building strategies
9. Transaction formats

Each item: what the shortlist says (verbatim), what is proposed and its level, what breaks in a contract that assumed
the old behaviour, what a contract may still rely on.

## 1. Any gas mechanics

> "In general, any gas limits should be set by the party that loses if they get set incorrectly. ... What's left is
> applying this logic more universally, instead of hardcoding gas limits. I would also recommend not assuming that the
> ability to make child calls with less-than-total gas will survive in the long term: post-8141, it may well be
> eventually removed to simplify the protocol, as all known use cases of that mechanism can be done inside of frames."

- **Proposed, and level.** The repricing is **scheduled**: EIP-8037 and EIP-8038 (Glamsterdam, Last Call). The removal
  of child calls given less than all the gas is the author's **speculation** (2026-11-16): no EIP, ethresear.ch thread
  or strawmap box proposes it, and EIP-8141's text does not mention it. What exists points the same way: since
  EIP-8037 the gas argument does not cap state gas; under EIP-8141 each frame's budget is the isolation boundary;
  EIP-8488 and the EIP-7999 notes explore calls with no caller-chosen cap [research direction].
- **What breaks.** Any `{gas: N}` or stipend sized for today; any `gasleft()` threshold or difference; a gas argument
  used to bound what a callee costs (false since Glamsterdam: the callee draws on the reservoir); a failure branch
  that assumes 1/64 is too little to act; and, if the speculation comes true, any isolation that depends on giving a
  callee less than all the gas.
- **What a contract may still rely on.** The 63/64 rule for EXECUTION gas (scheduled, EIP-8037); a call that forwards
  all gas working as today. Under EIP-8037 a call given less than all the gas still exists and still caps the callee's
  execution gas, not the state gas it draws from the reservoir. Not: any opcode keeping its price; `gasleft()`
  measuring what is left; a capped sub-call existing at all in the long run.

## 2. State tree and block hashing

> "The state is likely to become a partitioned binary tree based on Keccak, and block structure and receipts are
> likely to become SSZ based on Keccak."

- **Proposed, and level.** The partitioned binary tree is a **candidate**: EIP-8297 (Draft 2026-06-11), J* headliner
  (the strawmap drawing of 2026-12-14). Its hash is open ("not final": BLAKE3 reference, Keccak and Poseidon2
  candidates; the Foundation's post of 2026-11-24 recommends Keccak-256), so "based on Keccak" is a **research
  direction**. SSZ blocks and receipts are a **candidate** through the "pureth purges" box (J*), which links the
  Stagnant EIP-7919 without saying which items J* carries.
- **What breaks.** Verifying MPT / RLP state, receipt or transaction proofs inside the EVM against a block header;
  any reliance on the header format behind `BLOCKHASH`.
- **What a contract may still rely on.** EVM storage semantics; `EXTCODEHASH` (Keccak, unaffected); CREATE2 addresses.
  Not: a slot's access cost being independent of where the slot sits (EIP-8297 does not reprice, but co-locates slots
  0-63 with the account, and the drafts disagree on that range: [disagreements.md](disagreements.md)).

## 3. The field used for blob point-evaluation

> "Today it's the ~253-bit BLS-12-381 inner field, in the future it will likely be the 128-bit binary field."

- **Proposed, and level.** **Research direction**: the shortlist's line is the only source; no EIP implements it.
  Binary fields appear only in a research paper (FRIVail). The live drafts go elsewhere: EIP-8149 and EIP-8457
  extend KZG point evaluation; EIP-8479 (candidate, I*) replaces KZG with Keccak Merkle commitments and STARKs
  without saying what happens to precompile `0x0a`.
- **What breaks.** A contract that calls the point-evaluation precompile `0x0a` (rollup bridges, blob verifiers),
  bounds field elements by the BLS modulus, or derives versioned hashes the current way.
- **What a contract may still rely on.** Nothing about `0x0a` in its current form. A contract that never touches
  blobs is unaffected.

## 4. Other changes to blob structure

> "Maximum blob size will likely increase to a clean 2^17 bytes due to the field change, but more drastic things may
> well happen."

- **Proposed, and level.** "A clean 2^17 bytes": **research direction** (2026-11-16). Today's blob already occupies
  4,096 x 32 = 2^17 bytes [derived], but not every byte pattern is usable below the modulus; a binary field would make
  all of it usable. EIP-8479 (candidate draft, pull request #12604) is reported to use power-of-two sizes from 2 KiB
  to 512 KiB (secondary); variable sizes are a separate draft. The "more drastic things"
  have boxes: type-3 KZG transactions invalid at I*, blob transactions removed at K* (both **candidate**).
- **What breaks.** Any reliance on `BLOBHASH`, `BLOBBASEFEE` or the type-3 format in their current form.
- **What a contract may still rely on.** Calldata as a way to publish data (the K* note keeps it as the only
  user-facing interface, with its pricing reconsidered).

## 5. ECRECOVER

> "It's expected to become stateful to make sure accounts that upgrade to be quantum-safe do not continue to be
> vulnerable through off-chain pre-authorization mechanisms."

- **Proposed, and level.** **Scheduled** for Hegotá: EIP-8151 (ACDE #251, 2026-12-17; on hegota-devnet-0). For a
  recovered address that carries code, `0x01` returns empty output with success, unless that account vouched for the
  hash earlier in the same transaction (EIP-8565, candidate); it reads account state and costs 5,900 gas on a cold
  account, 3,000 on a warm one. Two more EIPs change the same precompile further
  ([disagreements.md](disagreements.md)).
- **What breaks.** Treating a recovered address as permanent consent (a `permit` from an account that later gets
  code stops verifying); a fixed-gas `staticcall` to `0x01` ("fails whenever recovery succeeds"); a caller that does
  not check for empty output ("may accept an invalid signature"); a cost of 3,000. LambdaClass (2026-11-18): "a
  contract that forwards exactly 3,000 gas could fail even when checking an ordinary, unmigrated account".
- **What a contract may still rely on.** `ecrecover` existing (every candidate keeps the precompile; EIP-8425's
  removal has no fork); `msg.sender` authorisation, untouched by every proposal; ERC-1271 contract signatures, which
  this change does not touch.

## 6. Anything consensus layer

> "The consensus algorithm is likely to overturn massively over the next two years. Validator participation
> considerations, rewards and penalties, DVT, light client protocols and more are likely to change."

- **Proposed, and level.** ePBS **scheduled** (Glamsterdam). FOCIL **declined** for Hegotá (EIP-8081;
  [hegota.md](hegota.md)) and a J* box. Decoupled consensus (J*), 1-round finality (L*), attester-proposer separation
  (L*): **candidate**. Minimmit, 1 ETH stakes, ~256-validator committees, daily anonymous keys: **research
  direction**.
- **What breaks.** Any reliance on consensus internals; on `PREVRANDAO`, the EIP-4788 beacon roots or the reorg depth
  keeping their meaning (no source specifies them after decoupled consensus).
- **What a contract may still rely on.** None of the consensus internals.

## 7. Slot time

> "Using `block.slot` as a proxy for timestamp will stop working as slot time will decrease."

- **Proposed, and level.** Quick slots: **candidate** at K* (EIP-8198, 12 s to 10 s). "Slot duration decreases":
  **candidate**, a bar at L* with no values. 12 s, then 8, 6, 4, 3 and 2 s, and "4-8 s by 2030": **speculation**
  (February and September 2026). Six-second slots (EIP-7782) are no longer a box.
- **What breaks.** Seconds per block as a constant; `block.number` or SLOTNUM as a clock; block-count timelocks,
  vesting, cooldowns; per-block rates keeping their rate per minute; lookback windows of 8,191 blocks keeping their
  hours.
- **What a contract may still rely on.** `block.timestamp` in whole seconds and strictly increasing: EIP-8198 keeps
  whole-second slots and says "logic based on block.timestamp is unaffected"; only slots shorter than one second would
  break it, and no source schedules them.

## 8. Feasibility of distributed block building strategies

> "Likely to change a lot from ePBS and FOCIL, and possibly further future changes."

- **Proposed, and level.** ePBS **scheduled** for Glamsterdam. FOCIL **declined** for Hegotá
  (EIP-8081) and a J* box. Distributed block building itself, encrypted and sharded
  mempools: **research direction** (longer-term boxes). Under every design in the notes the builder still chooses the
  order of transactions.
- **What breaks.** Assuming a transaction can be kept out for many blocks (FOCIL weakens that); assuming a position
  in a block.
- **What a contract may still rely on.** A contract must work under either order. None of these designs promises
  a position in a block, protection from sandwiches or a keeper landing first.

## 9. Transaction formats

> "Old transaction types may well eventually be retired; it's possible that the *only* supported transaction type in
> a few years will be EIP-8141 transactions serialized with SSZ."

- **Proposed, and level.** Frame transactions **scheduled** (Hegotá, EIP-8141). Retiring old types, and 8141
  as the only type: **speculation** (2026-11-16); no EIP or box. The concrete steps: type-3 invalid at I*, blob
  transactions removed at K* (**candidate**).
- **What breaks.** `tx.origin` as an EOA, the signer, or constant within a transaction; `tx.origin == msg.sender` as
  proof of "not a contract"; one signer, one key scheme or one fee payer; `GASPRICE` as exact; one transaction being
  one top-level call.
- **What a contract may still rely on.** `msg.sender` and `msg.value`.

## Also in the same thread

A reply of 2026-11-16 (verbatim): "It's already been recommended for airdrops to use a merkle tree based approach:
the issuer only posts the root, each user provides their branch and pays their own gas to claim. Longer term, use
UTXOs and (for privacy) keyed nonces to store token balances instead of storage slots." [speculation: no EIP.]
