# Hegotá (Heze + Bogotá), the fork after Glamsterdam

**What this file is for:** what the Hegotá fork carries, proposes and declines, and what each item changes for a
deployed contract: frame transactions, `ecrecover`, code on an account, SELFDESTRUCT.
**Open next:** [forkproof.md](forkproof.md) for the code rules these facts lead to,
[after-hegota.md](after-hegota.md) for the forks behind it, [post-quantum.md](post-quantum.md) for the keys, and
[test-matrix.md](test-matrix.md) to imitate a change in a test.

**Checked 2026-12-22.** Heze covers consensus and Bogotá covers execution. The
[meta EIP](https://eips.ethereum.org/EIPS/eip-8081) sets the scope; the calls that decide it run ahead of its text.
A scheduled item (SFI) can still change. A considered (CFI) or proposed (PFI) item is a candidate. A declined item
(DFI) is declined for this fork only. A devnet or an opinion list cannot set inclusion. How firm a level is:
[roadmap.md](roadmap.md), "The firmness scale".

## Contents

1. The lists: scheduled, proposed, declined
2. Frame transactions (EIP-8141) as a called contract sees them
3. FOCIL (EIP-7805)
4. Signatures and account code: EIP-8151, EIP-8565, EIP-7851
5. SELFDESTRUCT (EIP-4758) and refunds (EIP-3298, declined)
6. The declined items a contract would have met
7. Schedule
8. Gaps

## 1. The lists

EIP-8081's text last changed on 2026-12-11. ACDE #251 (2026-12-17) decided the scope after that; the edit of the meta
EIP is an open pull request (#12989); ACDC #194 (2026-12-22) added EIP-4758. Where a call and the meta EIP differ this
file gives the call's level and says so.

| Level | EIPs | Source |
| --- | --- | --- |
| scheduled in the meta EIP | 8015, 8141, 8365, 8483 | EIP-8081, text of 2026-12-11 |
| scheduled on ACDE #251, meta EIP not yet updated | 7851 (the meta EIP still lists it declined), 8151, 8163 (informational) | the call's record, 2026-12-17 |
| scheduled on ACDC #194, meta EIP not yet updated | 4758 | the call's record, 2026-12-22 |
| on hegota-devnet-1, on no fork list | 8565 | ACDT #108, 2026-12-21 |
| proposed | 8116, 8369, 8563 (a `keccak-f` instruction, open pull request) | ACDE #251; EIP-8081 for 8369 |
| proposed, declined by default unless the call of 2026-12-29 says otherwise | verifiers for SLH-DSA, ML-DSA-44, P-384 and P-521 | ACDE #251 |
| declined on ACDE #251, meta EIP not yet updated | 1930, 3298, 5920, 7668, 7709, 7906, 7907, 7979, 8077, 8131, 8148, 8173, 8250, 8253, 8272, 8279, 8298, 8360, 8368, 8372, 8455, 8456, 8555 | the call's record |
| declined on ACDC #193, on no list of the meta EIP | 8334, 8411 (the champion of each withdrew it) | the call's record, 2026-12-10 |
| declined in the meta EIP | 2488, 7645, 7666, 7716, 7805, 7807, 7819, 7862, 7923, 8025, 8094, 8115, 8142, 8146, 8182, 8188, 8198, 8200, 8205, 8219, 8237, 8243, 8304, 8321, 8333, 8355, 8363, 8371, 8379, 8383 | EIP-8081, text of 2026-12-11 |

The call expects 8148 in the next fork (Izar) and looks at 8455 and 8456 again for it. The next execution call is on
2026-12-29, the target date of Hegotá's specification freeze.

**Devnets** (a devnet's EIPs do not become scheduled by running there). hegota-devnet-0 is live (ACDT #108): execution
EIP-8141 with leanSPHINCS PROOF frames, EIP-7851, EIP-8151; consensus EIP-8483, 8015, 8365. hegota-devnet-1 adds
EIP-8565 and EIP-4758 and the 40-byte signing hash; its specification was due on 2026-12-21 or 2026-12-22, and whether it was published was not confirmed at this
file's date.

**The consensus items** (8015, 8365, 8483) change nothing a deployed contract or its caller sees. Check that no entry
point of yours calls the registration addresses of EIP-8483, which are provisional on the devnet and TBD in the EIP.

## 2. Frame transactions (EIP-8141) as a called contract sees them

**Level:** scheduled (EIP-8081); the specification is a **Draft** (created 2026-01-29), read at the repository's state
of 2026-12-22, and its details can change until the freeze.

Transaction type `0x06`, up to **64 frames**. A frame is `[mode, flags, target, limits, value, data]` with
`limits = [execution, state]`: the signer writes both gas budgets of every frame, and what a frame leaves unused does
not pass to the next. A failing frame's changes are discarded without affecting the others, except inside an atomic
batch (a flag on consecutive frames), where one failure undoes the whole batch. The transaction's intrinsic cost is
9,000.

| Mode | Caller (`msg.sender` of the frame's top call) | Notes |
| --- | --- | --- |
| DEFAULT (0) | `ENTRY_POINT` = `address(0xaa)` | "Execute frame as `ENTRY_POINT`". The callee sees `0xaa` as its caller whoever signed: everybody can act as that address. |
| VERIFY (1) | `ENTRY_POINT` | A static call that may only `APPROVE`. |
| SENDER (2) | `tx.sender`, which may be a contract (EIP-3607 is waived) | Only SENDER frames may carry value. |
| PROOF (3) | `ENTRY_POINT` | Proves a claim `(verifier, key, message)`; proof frames come first; a verifier contract runs in a pure context (no caller, storage, block or balance reads). Later code asks for a proven claim with `HASCLAIM` (`0xb4`). |

What a contract must not assume once frames ship:

- **`tx.origin`.** "The `ORIGIN` opcode returns frame's `caller` throughout all call depths": `0xaa` or the sender,
  which may be a contract. It is not the signer, not an account without code, and not constant within a transaction.
- **One transaction, one top-level call.** Up to 64 calls run in sequence, and a sponsor can build the sequence.
- **Transient storage lasts one frame.** "Discard the `TSTORE` and `TLOAD` transient storage between frames." Several
  calls inside one frame still share it. Design every transient mark to be right whether it is cleared between two
  top-level calls or not. Which addresses and slots are warm is shared across frames.
- **State gas has its own budget, written by the signer.** "`gas_left = frame.limits.execution` and `state_gas_left =
  frame.limits.state`." There is no reservoir, and nothing passes from one budget to the other. "EVM call frames at
  any depth within the frame draw from it directly", `GAS` never shows it, and a charge the state budget cannot cover
  is an exceptional halt of the callframe that made it, and of that callframe only: its caller goes on. So the signer
  can make one inner call that creates state fail, by leaving too little state budget at that moment, while the rest
  of the call lands. When a contract goes on after a failed inner call, the signer can then choose that outcome. List
  every such place in your own contract and what it does there ([forkproof-review.md](forkproof-review.md)). Two
  proposals would change this accounting: "reservoir gas for frames" (pull request #12981, deferred to hegota-devnet-2
  by ACDT #108) and, as a long-term goal named on that call, the removal of the reservoir from the EVM.
- **A frame's state budget must cover the highest amount owed at any moment**, not the amount billed at the end: a
  slot a call creates and clears again is billed nothing and must be paid for while it stands.
- **Price and payer.** `GASPRICE` returns `base_fee_per_gas + max_priority_fee // max_gas`, the same value in every
  frame: a lower bound on what the payer pays. The payer can be a third party.
- **Signatures.** Two protocol verifiers, secp256k1 at `0x81a1` (3,000 gas) and leanSPHINCS at `0x81a3` (23,500 gas);
  any other scheme is a verifier contract. The signing hash is SHAKE256 extended to 40 bytes. All proofs are checked
  before any other frame runs. The two addresses are provisional.
- **A call to a protocol verifier.** A contract's own call to one of those two addresses halts in the callee, eats the
  gas it was given and pushes 0; the caller goes on.
- **An account that keeps its address and changes its code.** An account can move its key into its storage; its code
  is then the 23 bytes `0xef0101 || 0x8141`. A call to it runs no code, so a safe ERC-721 transfer to it reverts and a
  native payment to it arrives.
- **Storage refunds** collect in one counter across the frames, capped at one fifth at the end of the transaction.

The public transaction pools carry only frame transactions whose sender pays for itself (pull request #12991, merged).

**What the text itself says may change later** ("Forward Compatibility", merged 2026-12-22): new frame modes, flags
and verifiers, more than 64 frames, a nonce that is not the account's, proofs stripped from transactions, and every
gas figure and limit of the EIP. A contract that counts frames, reads a frame's gas or knows the list of modes breaks
then. Check that yours does none of these. When it has to name an address of this EIP (the shared caller `0xaa` is the
usual one), keep that address in one place of the code.

**What to check in your own contract.**

- Decide what happens when `0xaa` is named as an owner, a payee or a role, and write the decision down. Everybody can
  act as that address, so a position, a payout or a role recorded against it belongs to whoever acts first. There are
  two options, each with a cost ([forkproof-rules.md](forkproof-rules.md), rule 8): refuse it wherever an address is
  named, which writes an address from a Draft EIP into the bytecode; or leave it alone, as every ERC-20 does, and say
  so.
- Run every entry point under a frame's caller and a frame's origin, and run sequences of entry points inside one
  transaction twice: with transient storage kept between them, and with it dropped. Both runs must give the same
  result.
- Measure the state budget each entry point needs: the highest amount owed at any moment, not the amount billed.

## 3. FOCIL (EIP-7805)

**Declined for Hegotá** (EIP-8081 and ACDC #193, 2026-12-10); a J* candidate on the strawmap drawing of 2026-12-14.

A committee publishes lists of transactions, and a block that leaves out a listed transaction that was valid and had
room is invalid. The EIP's own test asks whether the missing transaction "could have been appended to the end of the
payload's transactions": it gives inclusion and never a position. The builder still orders the block. For a contract,
a permissionless call would be harder to keep out of the chain for long. A contract should rely on neither order nor
inclusion: run two callers in both orders inside one second and compare the results.

## 4. Signatures and account code

**EIP-8151, Account Code Restricted ecRecover.** Level: scheduled on ACDE #251, meta EIP not yet updated; on
hegota-devnet-0. After a successful recovery the precompile `0x01` returns the address only if that account's code is
empty or an EIP-7702 delegation (`0xef0100 || delegate`). For any other account it returns **empty output with
success = 1**. Its cost is 5,900 gas for a cold signer and 3,000 for a warm one, so a call that forwards a fixed 3,000
fails for a cold signer. It reaches a `permit` (ERC-2612) and any other `ecrecover`-based right of an account that
later gets code, and a caller that does not check for empty output "may accept an invalid signature".

**EIP-8565, the VOUCH instruction** (`0xa5`, Draft, created 2026-12-17). Level: on hegota-devnet-1, on no fork list.
An account with code can make `ecrecover` return its address for one signature. The vouch lives in a store of its own
that only the precompile reads, and "lasts to the end of the transaction, also across the frames".

**EIP-7851, Code-Controlled EOA Delegation** (`SETSELFDELEGATE`, `0xA7`). Level: scheduled on ACDE #251; the meta EIP
still lists it as declined. Called from an account's delegated code it writes `0xef0101 || delegate` as that account's
code and switches the account's ECDSA key off for the protocol. The address stays the same. In a regular deployed
contract the instruction halts. It also works in initcode, so an account made by `CREATE2` can start with a delegation
that can change later.

What a contract must not assume: that an address without code stays without code, that an address with code is a token
or a contract that never changes, or that a signature of an address proves its present owner.

**What to check in your own contract.**

- Find every `ecrecover`, every `permit` and every signed message the contract accepts, and say for each what happens
  when the precompile answers with empty output. A contract that authorises by `msg.sender` only is not reached.
- Open a position for an address that has no code, place a wallet's code at that address, then run every entry point
  of the position again, its transfer included.
- Give an owner's address code that refuses the native coin, and check that the refused payout is still the owner's
  and that it stops nobody else.

## 5. SELFDESTRUCT and refunds

**EIP-4758, Deactivate SELFDESTRUCT.** Level: scheduled on ACDC #194 (2026-12-22), on hegota-devnet-1; the text is a
Draft again since 2026-12-21. The call scheduled it with one condition: it is taken back if an application is found
that it breaks and that cannot be helped, and one such case is being looked at. The instruction becomes `SENDALL`: it
moves the account's whole coin balance to the target and "no longer destroys code or storage". The ban of
`SELFDESTRUCT` inside frame transactions was taken out of EIP-8141 (pull request #13001). Check that no runtime you
ship, and no runtime your contract deploys, holds the instruction, and that no rule of yours needs a dependency to
destroy itself.

**EIP-3298, Removal of Refunds.** Declined for Hegotá on ACDE #251. It would remove the refund for clearing a slot
written in an earlier transaction (11,616 under EIP-8038) and the cap of one fifth, and keep the refund of a slot
restored to its original value within one transaction. It stays a draft a later fork can take, so no design should
count on the clear refund as income; clearing a dead record stays correct without it.

## 6. The declined items a contract would have met

Each is declined for Hegotá and can return for a later fork.

| EIP | What a contract would see |
| --- | --- |
| 5920 PAY | A new instruction sends the coin "without calling any of its functions". Coin can already reach an address without its code running; a contract must not take its balance for its books. |
| 7907 meter contract code size | A cold load of a contract adds 2,100 gas, plus 2 gas per 32-byte word above 24,576 bytes. |
| 8368 / 8372 state byte price | EIP-8037's 1,530 gas per byte recalibrated; both texts give the new value as TBD. |
| 7709 BLOCKHASH from storage | The instruction's cost changes. |
| 7906 state-difference assertions | A transaction can check its own outcome before it commits (the user's side). |
| 8298 SETCODEFROM | An EIP-7702 account becomes a contract; 7851 was chosen instead. |
| 8360 TCREATE | A contract that lives one transaction, in which `SLOAD` and `SSTORE` halt. |
| 8455 RESERVOIR, 8456 CALLSTATUS, 1930 strict calls, 7979 | New instructions: only new code can use them. |
| 8250, 8272 | Nonces and recent roots of frame transactions; I* candidates on the drawing. |
| 7668, 8131, 8279, 8253, 8555, 8077, 8148 | Nothing: indexers, the sender's price, the trie or the consensus layer. |

The meta EIP's older declined list is worth reading as a statement of what the core developers refuse to break: 7645
(alias ORIGIN to SENDER, "breaks deployed contract assumptions with no security gain") and 2488 (deprecate CALLCODE,
"risks breaking apps"), in the words of the Foundation's tier list of 2026-09-07. No proposal in Hegotá's scope
retires a legacy transaction type; type `0x06` is added beside them.

## 7. Schedule

| Item | Date | Source |
| --- | --- | --- |
| Specification freeze | target 2026-12-29 | ACDE #251, 2026-12-17 |
| hegota-devnet-2 | 2027-01-14 | ACDT #108, 2026-12-21 |
| Mainnet | "Q1 2027" | the Foundation's post "PQAI #2" (2026-12-08) and pq.ethereum.org/plan |
| Mainnet | "mid 2027" | the strawmap drawing of 2026-12-14 |
| Mainnet | "Q2 2027 (not confirmed)" | ethereum.org |
| Activation epochs | "filled as activation times are decided by client teams" | EIP-8081 |

None of the mainnet dates is in the meta EIP ([disagreements.md](disagreements.md)).

## 8. Gaps

- Whether the frames of one atomic batch lose transient storage between them: the text discards it "between frames"
  and does not name the batch; the plain reading is yes.
- The final addresses of the protocol verifiers, of EIP-8483's two contracts, and the frozen parameters of leanSPHINCS
  (its repository reads "under audit").
