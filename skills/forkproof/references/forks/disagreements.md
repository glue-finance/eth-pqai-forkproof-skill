# Where the sources disagree

**What this file is for:** every point on which today's sources give different answers, with both readings, both
sources, and what is right under both.
**Open next:** the fork file the row belongs to, and [sources.md](sources.md) to read the two sources again.

**Checked 2026-12-22.** Every row is a point on which today's sources give different answers. **The rule: never pick
one reading silently.** A design must be right under every reading of the row, or the person you answer must be told
which reading you assumed and why. A row leaves this file when one source settles it.

## Contents

1. The fork lists
2. Dates
3. State and storage layout
4. Signatures and hashes
5. Opcodes, EIPs and pricing

## 1. The fork lists

| Question | Reading 1 (source, date) | Reading 2 (source, date) | What is right under both |
| --- | --- | --- | --- |
| Hegotá's scope | EIP-8081's text, last changed 2026-12-11: scheduled 8015, 8141, 8365, 8483; 7851 declined; 8151, 8163, 8298 and sixteen others considered | ACDE #251 (2026-12-17): 7851, 8151 and 8163 scheduled; twenty-three others declined (pull request #12989, open, brings the text in line) | Use the call's level and say that the meta EIP is not yet updated. |
| EIP-4758 (SENDALL) | scheduled (ACDC #194, 2026-12-22), to be taken back if it breaks an application that cannot be helped | not in EIP-8081's scheduled list (text of 2026-12-11) | Rely on neither: no dependency of a design should destroy itself. |
| Decoupled consensus | a J* box of the strawmap drawing (2026-12-14) | the third path of the post-quantum transition, "Not considered an option as first pqai path, but as future upgrade" (Ethlabs, 2026-12-10); the first path is PQ-Orbit (ACDC #194, 2026-12-22) | Assume nothing about finality or its timing. |
| Where type-3 blob transactions end | I*: "type-3 KZG transactions ... are invalid for inclusion" (EIP-8479, pull request #12604) | K*: "We can remove type-3 transactions and blob gas" (the note behind the drawing's box) | Read no blob from a contract. |

## 2. Dates

| Question | Reading 1 | Reading 2 (and 3) |
| --- | --- | --- |
| Glamsterdam mainnet | 2027-01-26 14:40:23 UTC (ACDE #251, 2026-12-17; ACDT #107, 2026-12-14) | EIP-7773's mainnet row is empty |
| Hegotá mainnet | "Q1 2027" (the Foundation's post "PQAI #2", 2026-12-08; pq.ethereum.org/plan) | "mid 2027" (the strawmap drawing, 2026-12-14); "Q2 2027 (not confirmed)" (ethereum.org) |
| The fork after Hegotá (Izar, I*) | April 2027 with PQ-Orbit, August 2027 with PQ-Gasper (pq.ethereum.org/plan) | "late 2027" (the drawing's label); "late 2028" (the drawing's change log of the same day) |
| J* | August 2027, "Full PQAI" (pq.ethereum.org/plan) | "early 2028" (the drawing) |
| The strawmap's cadence | labels that put K* at "late 2028" and L* at "mid 2029" | "9-month cadence after that" (its change log) |
| Post-quantum placement | the hash-based "PQAI L1" goal at I* (the drawing) | post-quantum verification precompiles at J*, attestations at L*, aggregation at M* (ethereum.org) |

Use no date after Glamsterdam's for a design. A contract whose every window is in seconds of `block.timestamp` has no
rule that depends on one.

## 3. State and storage layout

| Question | Reading 1 | Reading 2 | What is right under both |
| --- | --- | --- | --- |
| Which storage slots sit beside the account header in the binary tree | slots 0 to 63 (EIP-8297, Draft 2026-06-11; EIP-4762's rationale) | slots 0 to 3 (the EIP-7864 draft) | Do not place storage in literal low slots by hand. |
| Can a cleared key be emptied | "writing 32 zero bytes deletes the key" (EIP-8297) | "Once a tree key is changed from None to not-None, it can never go back to None" (EIP-4762) | Clear a dead record for correctness, never for the space or the refund. |
| The hash of the binary state tree | "not final"; its reference uses BLAKE3 (EIP-8297) | Keccak-256 (the Foundation's post "PQAI #1", 2026-11-24) | Verify no proof of state in the EVM; `EXTCODEHASH` stays Keccak. |
| Does a read keep a slot alive under leaf-level expiry | No: only a write does (EIP-7736's text, Stagnant) | Yes (a description of the same EIP, 2024-10-26; the multi-tree design) | Never rest a design on a slot staying reachable without a write, and never put a large write to long-untouched slots on a path a user must take. |
| When the large state work starts | "expected to begin in I*" (the Foundation's priorities post, 2026-09-07) | the partitioned binary tree is a J* box (the drawing) | - |

## 4. Signatures and hashes

| Question | Reading 1 | Reading 2 (and 3) | What is right under all |
| --- | --- | --- | --- |
| What happens to `ecrecover` | EIP-8151, scheduled on ACDE #251: empty output for an account with code, unless it vouched | EIP-8225 (pull request #11515): empty output only for native-key delegations; EIP-8425: removed at a freeze time (both research directions) | Authorise by `msg.sender`; treat empty output as failure; never forward a fixed gas to `0x01`; never treat a signature as permanent consent. |
| Which curves the classical attack of December 2026 reaches | BN254 only: "Ethereum L1 is not at risk" (the Foundation's post, 2026-12-06) | "BLS curves may be more vulnerable than ECDSA" (a remark on ACDE #251, 2026-12-17, from its record) | Verify no curve proof as a guard of value. |
| The hash of SSZ on the execution layer | SHAKE256 with a 320-bit output (EIP-8526, EIP-6493) | Keccak-256 (the Foundation's post "PQAI #1", 2026-11-24) | Verify no SSZ or RLP proof against a header. |
| The encoding under EIP-8141's signing hash | RLP on hegota-devnet-1 | SSZ, to be decided on 2026-12-29 (ACDE #251) | Nothing a contract sees. |

## 5. Opcodes, EIPs and pricing

| Question | Reading 1 | Reading 2 |
| --- | --- | --- |
| Opcode `0x4b` | SLOTNUM, scheduled in Glamsterdam (EIP-7843) | CALLDATABASEFEE in the EIP-7999 draft; one of the two would have to be renumbered |
| EIP-7981 access-list tokens in the calldata floor | counted (the EIP's rationale) | not counted (the EIP's formula) |
| EIP-7782's block capacity | keep the block size (its abstract) | halve the gas limit and the blob counts (its specification) |
| Scheme byte `0x12` in a dependency frame | `LEANDA_SCHEME` (EIP-8479, pull request #12604) | `PCS_SCHEME` (the leanPCS draft) |
