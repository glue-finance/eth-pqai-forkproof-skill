# Ethereum roadmap: what changes, when, and how firm

**What this file is for:** a dated snapshot of what Glamsterdam, Hegotá and the forks after them change for a
deployed contract, how firm each change is, and how to check that the snapshot is still current.
**Open next:** the file of the fork you need ([glamsterdam.md](glamsterdam.md), [hegota.md](hegota.md),
[after-hegota.md](after-hegota.md)), [forkproof.md](forkproof.md) for the code rules that follow from it, and
[sources.md](sources.md) to read the primary texts again.

**Checked 2026-12-22.**

This reference answers one question for anyone about to rely on how Ethereum behaves: **what does the roadmap do to
that behaviour, how sure is it, and is this answer still current?**

The roadmap moves: a call can move twenty proposals between two weeks, and the strawmap's boxes change column. A date
beside a fact below is the date of the outside text or call the fact comes from. Before you rely on any line older
than about a month, and before you recommend a design that depends on a coming change, run the refresh procedure at
the end of this file.

## Contents

1. How to use it
2. The firmness scale
3. The snapshot, one table per fork
4. What does not change
5. Where the sources disagree
6. The refresh procedure, with the triple check and "Turning a change into tests"
7. Reference files

## How to use it

1. Find the behaviour you depend on in the snapshot tables (or in "What does not change").
2. Read its level and source. Open the reference file the row names for the detail.
3. If the line is older than about a month, or you are about to recommend a design that depends on it, refresh it
   first.
4. When you answer someone, **repeat the level and the date of the source** ("EIP-8151 is scheduled for Hegotá, per
   ACDE #251 of 2026-12-17; its text is a Draft"). A reader who sees "Ethereum will make ecrecover stateful" without
   its level will design against a draft as if it were law, or ignore a scheduled change as if it were a rumour.
5. If two sources disagree on the point, say so and give both readings ([disagreements.md](disagreements.md)). Never
   pick one silently.

## The firmness scale (used on every line of every file)

| Level | What it means | Typical source |
| --- | --- | --- |
| **live** | Active on Ethereum mainnet today. | the fork's own meta EIP, marked Final; the chain itself |
| **scheduled** | Scheduled for Inclusion (SFI) in a fork's meta EIP or by a core developers' call, or live on a public testnet. | EIP-7773 (Glamsterdam), EIP-8081 (Hegotá), an ACDE or ACDC record |
| **candidate** | Considered (CFI) or Proposed (PFI) for a named fork, a box drawn in a fork column of the strawmap, or a draft EIP aimed at a fork. A devnet is not a testnet: an EIP running on a devnet is still a candidate. | EIP-8081's lists, the strawmap drawing |
| **research direction** | A strawmap "longer term" box, a box in the strawmap's hidden side section, or a research post with no EIP. | ethresear.ch, the strawmap's side boxes |
| **speculation** | One person's stated expectation, with no EIP or box behind it. | a post, a talk, an interview |
| **declined** | Refused for the fork named (Declined for Inclusion, or dropped on a call). The text is still a draft, and a later fork can take it: owe it no answer, and do not build on what it would remove. | the fork's meta EIP, an ACDE or ACDC record |

A draft EIP that names no fork and has no strawmap box is written **research direction (draft EIP, no fork)**: it
has a text, but nothing aims it at a fork.

Even **scheduled** is soft. Every Glamsterdam EIP and the meta EIP-7773 read "Last Call" (the meta EIP's deadline is
2026-12-31) and none is Final, and the Ethereum Foundation's gas-invariants repository says its authors "may change
EIP-8037/8038 depending on responses". Treat a scheduled number as the number to design against and to re-measure,
never as a constant to write into bytecode.

A fork's date is a separate question from its contents: a call can decide a date the meta EIP does not carry yet.

To run or imitate each observable change in a test today, see [test-matrix.md](test-matrix.md).

## The snapshot

Each table lists the changes a DEPLOYED contract can observe. "What a contract sees" is the change as the contract's
own code meets it. The last line of each table groups the changes no contract can observe.

### The post-quantum transition ("PQAI") - [post-quantum.md](post-quantum.md)

EIP-8483, the registration of validators' and builders' post-quantum keys, is scheduled for Hegotá (EIP-8081). The
first post-quantum consensus is **PQ-Orbit** (EIP-8558), scheduled on ACDC #194 (2026-12-22) as the main item of the
fork after Hegotá (Izar), as an interim design whose details are open; PQ-Gasper (EIP-8530) stays a draft with no
fork. PQ-DC, decoupled consensus (EIP-8453, a draft pull request), is a J* box of the strawmap. A contract sees a
randomness value and a beacon root, never who validates. In your own contract, check that no entry point calls the
registration contracts, that a payout follows the owner recorded in the state the call runs on, and that ownership is
tied to an address, also when two accounts share the same code or one hidden policy (private account abstraction, a
draft ERC: [post-quantum.md](post-quantum.md), section 5).

### Glamsterdam (scheduled; meta EIP-7773, status Last Call to 2026-12-31, 20 EIPs) - [glamsterdam.md](glamsterdam.md)

**Live on both public testnets:** Sepolia forked on 2026-10-06 and Hoodi on 2026-12-15 (epoch 143,616). **Mainnet:
2027-01-26 at 14:40:23 UTC** (epoch 505,600, slot 16,179,200), confirmed at ACDE #251 (2026-12-17); EIP-7773's mainnet
row is empty. Ethereum's block gas limit reads 60,000,000. A consensus-layer soft fork inside this upgrade, EIP-8560,
switches attester slashings off for a time (scheduled on ACDC #194, 2026-12-22): nothing a contract sees.

| EIP | Level | What a contract sees | Open |
| --- | --- | --- | --- |
| 8037 state creation gas | scheduled, Last Call | A second gas dimension: new slot 97,920 state gas, new account 183,600, code 1,530 per byte. Gas above 2^24 becomes a state-gas reservoir passed WHOLE to every child call; `GAS` does not show it; `gasleft()` can rise; a `call{gas: g}` no longer caps what the callee spends. | [glamsterdam.md](glamsterdam.md), sections 2 to 3 |
| 8038 state access | scheduled, Last Call | First write to a slot 10,100 warm / 12,100 cold; cold account 3,000; clear refund 11,616; cold SLOAD stays 2,100. Against the prices before it, a changed slot rises by 7,200 warm and 7,100 cold. | [glamsterdam.md](glamsterdam.md), section 2 |
| 7954 contract size | scheduled, Last Call | Runtime up to 65,536 B, initcode up to 131,072 B. A deploy's whole gas limit must fit the block's state-gas budget. A creation near the new maximum is above the 128 KiB the clients' transaction pools accept and "cannot propagate through public mempools" (open pull request #12900). | [glamsterdam.md](glamsterdam.md), section 5 |
| 7778 block gas without refunds | scheduled, Last Call | Users keep refunds; the block counts gas before them. | [glamsterdam.md](glamsterdam.md), section 2 |
| 2780, 7976, 7981 intrinsic, calldata floor, access lists | scheduled, Last Call | Transaction cost only (calldata floor 64 gas per byte). | [glamsterdam.md](glamsterdam.md), section 2 |
| 7843 SLOTNUM | scheduled | New opcode `0x4b` (slot number); only new code can use it. | [disagreements.md](disagreements.md) (opcode number) |
| 8024 DUPN / SWAPN / EXCHANGE | scheduled | New opcodes for new code; existing jump targets unchanged. | [glamsterdam.md](glamsterdam.md), section 6 |
| 7708 ETH transfers emit a log | scheduled | A LOG3 `Transfer` from `0xff...fe` on every non-zero ETH move (indexers). | [glamsterdam.md](glamsterdam.md), section 6 |
| 8246 remove SELFDESTRUCT burn | scheduled, Last Call | A contract that self-destructs in its creation transaction keeps its balance. | [glamsterdam.md](glamsterdam.md), section 6 |
| 7997 deterministic factory | scheduled | Nick's CREATE2 factory becomes a predeploy at the same address. | [glamsterdam.md](glamsterdam.md), section 6 |
| 7732 ePBS | scheduled | A slot can be empty; timing only, no opcode. | [glamsterdam.md](glamsterdam.md), section 6 |
| 7928 block-level access lists | scheduled | Nothing: the block carries the accounts and slots it touched; no instruction reads that list. | [glamsterdam.md](glamsterdam.md), section 6 |
| Not observable | scheduled | 7495, 7688, 7916 (SSZ merkleization), 8045, 8061 (slashing, churn), 8282 (builder requests through predeploys a contract need not call); 8560 (attester slashings off). | - |

### Hegotá (partly scheduled; EIP-8081, ACDE #251 of 2026-12-17, ACDC #194 of 2026-12-22) - [hegota.md](hegota.md)

EIP-8081 schedules 8015, 8141, 8365 and 8483. ACDE #251 (2026-12-17) added 7851, 8151 and 8163 and declined
twenty-three more; the edit of the meta EIP is open (pull request #12989). ACDC #194 (2026-12-22) added 4758. The specification
freeze is aimed at 2026-12-29, the date of the next execution call. No mainnet date is set: the published targets run
from the first quarter to the middle of 2027 ([disagreements.md](disagreements.md)).

| EIP | Level (source) | What a contract sees | Open |
| --- | --- | --- | --- |
| 8141 frame transactions | scheduled (EIP-8081), text a Draft | Up to 64 frames per transaction, each with its own execution and state gas. A DEFAULT, VERIFY or PROOF frame calls the contract as `msg.sender = 0xaa` (`ENTRY_POINT`), an address everybody can act as. `tx.origin` is the frame's caller (`0xaa` or a contract). `GASPRICE` is a lower bound. Several top-level calls per transaction become routine; transient storage is discarded between frames. A frame's state budget is written by the signer, and a state charge it cannot cover fails only the inner call that made it. A direct call to a protocol verifier (`0x81a1`, `0x81a3`) halts and eats the gas it was given. | [hegota.md](hegota.md), section 2 |
| 8151 account-code-restricted ecrecover | scheduled (ACDE #251, 2026-12-17; on hegota-devnet-0) | `ecrecover` returns EMPTY output with success for a signer whose account holds code other than an EIP-7702 delegation; 5,900 gas for a cold signer, 3,000 for a warm one. | [hegota.md](hegota.md), section 4; [disagreements.md](disagreements.md) |
| 8565 VOUCH | candidate (on hegota-devnet-1, on no fork list; ACDT #108, 2026-12-21) | A new instruction, `0xa5`: an account with code lets `ecrecover` return its address for one signature, to the end of the transaction. | [hegota.md](hegota.md), section 4 |
| 7851 SETSELFDELEGATE | scheduled (ACDE #251, 2026-12-17; the meta EIP still lists it declined) | An account keeps its address, runs a delegate's code and switches its ECDSA key off. In a regular contract the byte `0xA7` halts. | [hegota.md](hegota.md), section 4 |
| 8163 a reserved byte | scheduled, informational (ACDE #251, 2026-12-17) | Matters only to code that inspects bytecode. | [hegota.md](hegota.md), section 1 |
| 4758 deactivate SELFDESTRUCT | scheduled (ACDC #194, 2026-12-22, to be taken back if it breaks an application that cannot be helped; on hegota-devnet-1) | SELFDESTRUCT becomes SENDALL: it moves all ETH to the target and "no longer destroys code or storage". | [hegota.md](hegota.md), section 5 |
| 8563 `keccak-f` instruction, 8116, 8369 | candidate (proposed) | New instructions for new code, or nothing. `KECCAK256` does not change. | [hegota.md](hegota.md), section 1 |
| 3298, 5920, 7709, 7906, 7907, 7979, 8173, 8298, 8360, 8368, 8372, 8455, 8456, 1930 | declined for Hegotá (ACDE #251, 2026-12-17) | What each would have changed is worth knowing: a later fork can take it. | [hegota.md](hegota.md), sections 5 to 6 |
| 7805 FOCIL, 8198 quick slots, 8355 post-quantum precompiles | declined for Hegotá (EIP-8081) | FOCIL gives inclusion, never a position. | [hegota.md](hegota.md), section 3 |
| Not observable | - | 8015, 8365, 8483 (the consensus layer), 7668, 8131, 8148, 8250, 8272, 8279, 8555. | [hegota.md](hegota.md), section 6 |

### I* (Izar on the consensus layer; candidate, its consensus item PQ-Orbit scheduled; "late 2027" on the strawmap drawing of 2026-12-14) - [after-hegota.md](after-hegota.md)

The drawing's labels and its own change log give different dates for every fork from here on
([disagreements.md](disagreements.md)). For a contract the one effect of a date is how long a slot lasts.

| Change (EIP) | Level | What a contract sees | Open |
| --- | --- | --- | --- |
| mempool aggregation of leanSPHINCS proofs (8288, Draft 2026-06-03) | candidate | A new frame mode for aggregated proofs; no new opcode; "It does not modify the behavior of existing transactions". | [after-hegota.md](after-hegota.md), section 2 |
| leanDA sampling / post-quantum PeerDAS (8479 draft, pull request #12604) | candidate | Type-3 KZG blob transactions become invalid; blobs move into frame transactions; `BLOBHASH` returns `0x02` followed by `commitment[1:]`; the fate of precompile `0x0a`: GAP. | [after-hegota.md](after-hegota.md), section 2 |
| leanPCS frame (draft of 2026-11-01) | candidate | STARK verification in the EVM with a new `MULFIELD` instruction: new code only. | [after-hegota.md](after-hegota.md), section 2 |
| Not observable | candidate | leanXMSS attestations; keyed nonces (8250) and recent roots (8272). | [after-hegota.md](after-hegota.md), section 2 |

### J* (candidate; "early 2028" on the drawing)

| Change (EIP) | Level | What a contract sees | Open |
| --- | --- | --- | --- |
| partitioned binary tree (8297, Draft 2026-06-11) | candidate | New state commitment: MPT proofs verified in the EVM break; "does not change the gas schedule"; hash not final. Its migration EIP-8347 says state access is repriced in "a separate gas-repricing EIP, planned but not yet published". | [after-hegota.md](after-hegota.md), section 4 |
| pureth purges (7919 meta, Stagnant) | candidate | SSZ transactions, receipts, blocks: RLP receipt or transaction proofs break. Which items J* carries: GAP. | [after-hegota.md](after-hegota.md), section 6 |
| data repricing (the box names no EIP number) | candidate | The sender's price for data. | [after-hegota.md](after-hegota.md), section 5 |
| FOCIL (7805) | candidate | Inclusion of a listed transaction, never a position. | [hegota.md](hegota.md), section 3 |
| Not observable | candidate | decoupled consensus (8453 draft: its effect on `PREVRANDAO`, beacon roots and reorg depth is a GAP), fast payload broadcast, blob reconstruction (8371), validity-only partial state. | [after-hegota.md](after-hegota.md), section 2 |

### K* (candidate; "late 2028" on the drawing)

| Change (EIP) | Level | What a contract sees | Open |
| --- | --- | --- | --- |
| quick slots (8198, Draft 2026-03-17) | candidate | 12 s to 10 s slots; `block.timestamp` stays whole seconds; block counts end sooner; the 8,191-entry history buffers shrink to about 22.8 h. | [after-hegota.md](after-hegota.md), section 3 |
| multidimensional pricing (7999, Draft) | candidate | Separate base fees for execution, blob and calldata gas; legacy transactions lose their calldata gas from `gas_limit`. | [after-hegota.md](after-hegota.md), section 5 |
| EVMify long-tail precompiles (8200, Draft 2026-03-21) | candidate | RIPEMD-160, MODEXP, BLAKE2f become EVM code at the same addresses: "Contracts that pass a fixed gas amount to these addresses may revert if the EVM implementation costs more than the precompile did". | [after-hegota.md](after-hegota.md), section 2 |
| remove blob transactions | candidate | Type-0x03 transactions and blob gas removed. | [after-hegota.md](after-hegota.md), section 6 |
| Not observable | candidate | mandatory 1-of-1 proofs, payload sampling (8142), tapered issuance burn (8363), leanCL in Lean 4, decentralized state. | [after-hegota.md](after-hegota.md), section 2 |

### L* (candidate; "mid 2029" on the drawing)

| Change (EIP) | Level | What a contract sees | Open |
| --- | --- | --- | --- |
| slot duration decreases | candidate (a bar from L*, no values) | Further slot cuts. | [after-hegota.md](after-hegota.md), section 3 |
| 1-round finality; attester-proposer separation | candidate | Faster finality; no specified effect on `PREVRANDAO`, beacon roots or reorg depth (GAP). | [after-hegota.md](after-hegota.md), section 2 |
| native rollups (8079) | candidate | A precompile at an address the text gives as "TBD" and a new header field `burned_fees`. | [after-hegota.md](after-hegota.md), section 2 |

### Lean Ethereum (research direction spread over I* to L*, and M* on ethereum.org) - [after-hegota.md](after-hegota.md), section 7

| Change | Level (source) | What a contract sees |
| --- | --- | --- |
| a new VM (RISC-V or other) | research direction (the Foundation's post of 2025-07-31); speculation (a forum post of April 2025) | In every published variant deployed EVM code keeps running; "the gas schedule will reflect proving times" (the forum post). |
| KECCAK256 repriced toward proving cost (7667) | research direction (draft EIP, no fork) | 30 + 6 per word to 300 + 60 per word, if adopted. |
| versioned opcodes for gas repricing (8488, Draft created 2026-11-08) | research direction (draft EIP, no fork) | New contracts on "V2" opcodes, without `GAS`; "existing contracts keep the legacy schedule". Its deployment gate refuses new runtime code that holds a repriced legacy opcode (`SSTORE`, `SLOAD`, `CALL`, `DELEGATECALL`, `CREATE`, ...) or `GAS`, so a contract deployed before could no longer deploy such children. |
| post-quantum verification precompiles | declined for Hegotá (EIP-8355; EIP-8081); research direction after it (EIP-8538, SLH-DSA, a Draft with no fork; J* on ethereum.org) | In Hegotá a post-quantum signature reaches a contract only through EIP-8141: a PROOF frame proves a claim and a contract asks `HASCLAIM`. |
| the removal of P256VERIFY (`0x100`) | research direction (pull request #12811, no number, no fork) | "From activation, `0x100` is no longer a precompile"; callers "keep reading empty return data as an invalid signature". |
| BN254 insecure against classical attackers | an announcement, no EIP or fork (the Foundation's post, 2026-12-06) | No instruction changes. A contract that verifies a BN254 proof (precompiles `0x06` to `0x08`) as a guard of value should "re-examine" it; what happens to those precompiles: GAP. |
| the hash of SSZ roots (8526, SHAKE256 with a 320-bit output) and of the state tree | research direction (draft EIP, no fork; the Foundation's post of 2026-11-24 recommends Keccak-256) | The KECCAK256 instruction and its result do not change. A contract that checks an SSZ proof against an EIP-4788 beacon root must change [derived]. |
| the Foundation's "PQAI #2: Cryptographic War Mode" (2026-12-08) | the Foundation's position, not a schedule | Hegotá on mainnet in the first quarter of 2027 favoured; nothing on contracts or precompiles. |

### EIP watchlist (drafts on no fork) - [watchlist.md](watchlist.md)

| EIP | Level | What a deployed contract sees | What to check in your own contract | Entry |
| --- | --- | --- | --- | --- |
| 7782 Reduce Block Latency | research direction (draft EIP, no fork) | Six-second slots can put more blocks inside one minute. Time windows in seconds of `block.timestamp` keep their length. | Every waiting rule counts seconds, never blocks: run it on six- and twelve-second grids. | W1 |
| 8358 Net Gas Metering for Account Changes | research direction (draft EIP, no fork) | Calls that carry value are repriced. A callee sent less than 2,300 gas is raised to 2,300. | No call that carries value has a gas figure in it, and a payee that refuses the coin leaves the books right. | W2 |
| 8311 Increase Calldata Floor Cost to 96 | research direction (draft EIP, no fork) | The sender's floor price rises. | For an entry point with much calldata, whether the floor is above its regular gas. | W3 |
| 7971 Hard Limits for Transient Storage | research direction (draft EIP, no fork) | At most 131,072 transient slots a transaction. | How many distinct transient slots the longest list a caller can name writes. | W4 |
| 8555 State Gas Refill on SELFDESTRUCT | research direction (open pull request #12892; declined for Hegotá, ACDE #251) | Nothing: "no contract observes the refill during execution". | No runtime you ship or deploy holds SELFDESTRUCT. | W5 |
| 1930 CALLs with strict gas semantic | research direction (Draft; declined for Hegotá, ACDE #251) | New call instructions only: "It cannot change the behaviour of contracts that are already deployed." | No runtime you ship executes a byte that today's instruction set leaves undefined, and no call of yours has a gas figure. | W6 |

### Unsafe if adopted (on no fork) - [unsafe-if-adopted.md](unsafe-if-adopted.md)

Proposals on no fork's list whose adoption would break or shrink something an immutable contract relies on. The class
says what is at stake: `funds` (value could be lost, taken or paid wrongly), `liveness` (an entry point or a position
stops working until somebody else acts, or for ever), `limits` (a bound shrinks or a cost rises, and the caller
adapts). Repeat the level when you cite one.

| Proposal | Level | What a deployed contract sees | Class | What to check in your own contract |
| --- | --- | --- | --- | --- |
| a transaction gas cap under 2^24 (no EIP) | speculation | An entry point whose work nobody can split must fit a smaller transaction. | liveness | A loop or a catch-up whose length the caller cannot shorten: measure its regular gas in the widest shape the code allows, after a long silence. |
| 4762 statelessness gas cost changes | research direction (draft EIP, no fork) | A charge per 31-byte code chunk executed and per storage stem touched. | limits | An entry point that runs much code or touches many records, each under its own hashed key: add the charge to its measured gas. |
| 8032 size-based storage gas pricing | research direction (draft EIP, no fork) | A surcharge on every write of a contract with much storage. | limits | One contract that keeps every user's records: count the `SSTORE`s of each entry point and find the surcharge at which it no longer fits a transaction. |
| 7736 leaf-level state expiry | research direction (draft EIP, no fork; Stagnant) | A word nobody touched for two epochs reverts on read or write until it is revived. | liveness | An exit that reads words only its owner's calls touch: record a year of other parties' calls and list the words none of them touched. |
| 8425 secp256k1 retirement and account recovery | research direction (draft EIP, no fork) | An owner whose key type is frozen acts only from a recovered or a new account. | liveness | A position or a role that can never move to another address: move every kind from one address to another and list the ones that refuse. |

## What does not change

Said exactly as firmly as the sources allow:

- **Deployed bytecode keeps its meaning.** Every published direction keeps existing EVM contracts running: the RISC-V
  proposal ("Old-style EVM contracts will continue to work", a forum post of April 2025), the leanPCS draft (avoids
  "enshrining a new ISA"), EIP-8488's draft ("existing contracts keep the legacy schedule"). Core developers DECLINED
  for Hegotá the changes that would alter what deployed code means: aliasing ORIGIN to SENDER ("breaks deployed
  contract assumptions with no security gain") and deprecating CALLCODE ("risks breaking apps") (the Foundation's tier
  list, 2026-09-07). This is a pattern of decisions, not a promise: no whitelist of stable features is published.
- **Costs move.** The same process ships repricings knowing they break some deployed contracts: EIP-8037 kept its
  numbers although some contracts "could run out of gas and fail" (press, 2026-11-28). A public shortlist (2026-11-16)
  puts the gas cost of every opcode on the list of things expected to change.
- What a contract may still rely on, per the sources read: `msg.sender` and `msg.value`; EVM storage semantics;
  `EXTCODEHASH` (Keccak; EIP-8297 leaves it unaffected); CREATE2 addresses; `block.timestamp` in whole seconds and
  strictly increasing (only slots under one second would break that, and no source schedules them; EIP-8184, the
  encrypted mempool, research direction, executes a decrypted transaction "against the header of the block in which
  their ST ticket was committed to"); the 63/64 rule for EXECUTION gas (EIP-8037); a call that forwards all gas
  working as today; `ecrecover` still existing (every proposal aimed at a fork keeps the precompile; EIP-8425, which
  removes it at a freeze time, is on no fork); an account's ADDRESS across its move to post-quantum keys (EIP-7851 and
  EIP-8141 keep it).

## Where the sources disagree

[disagreements.md](disagreements.md) lists every point where the sources disagree, with both readings and both
sources: Hegotá's lists before and after ACDE #251, every fork date after Glamsterdam's, the storage slots beside the
account header in the binary tree, how far `ecrecover` changes, the opcode number `0x4b`, whether clearing a slot is
worth anything, and more. The rule: **never pick one reading silently.** Either the design is right under both, or you
name both to the person you answer and say which one you assumed.

## The refresh procedure

**When.** Before you rely on any line of these files older than about a month; before you recommend a design that
depends on a coming change; and whenever a fork's testnet or mainnet date is announced, a meta EIP changes, or the
strawmap posts a change.

**When you cannot reach the sources** (no web access, or the user has not allowed it): do not refresh from memory.
Give the fact as the file states it, with its level and its date, and say in the same sentence that it was not
checked again ("scheduled for Glamsterdam, per the meta EIP, checked 2026-12-22; not checked again today"). Change
no line of these files and no date.

**Where to look, in this order** (each is authoritative for one thing only):

1. **Each fork's meta EIP** (EIP-7773 Glamsterdam, EIP-8081 Hegotá, and the meta EIP of any fork named later):
   authoritative for what is scheduled, considered, proposed and declined, and for activation times once set. Read
   each listed EIP's own page for its status (Draft, Last Call, Final) and its constants.
2. **The core developers' call records** (ACDE, ACDC and ACDT in github.com/ethereum/pm, the execution-specs Hegotá
   tracker): authoritative for decisions taken on a call and for devnet contents. A call's decision runs ahead of the
   meta EIP's text: give the call's level and say that the text is not yet updated.
3. **The strawmap drawing and its change log** (the Google Drawing behind strawmap.org, and the ethereum/strawmap
   issue "drawing changelog"): authoritative for which candidate sits in which future fork column, and for when it
   moved. Not authoritative for scope: its own disclaimer reads "not authoritative or representative".
4. **The Ethereum Foundation's posts** (blog.ethereum.org; pq.ethereum.org; ethereum.org's roadmap pages):
   authoritative for the Foundation's opinions and announcements (testnet dates once published there). A tier list is
   an opinion; where it and the meta EIP disagree, the meta EIP rules.
5. **The gas-invariants repository** (github.com/ethereum/glamsterdam-gas-invariants: README, AGENTS.md,
   HANDLING_CALL_FAILURES.md): authoritative for the assumptions Glamsterdam breaks and the Foundation's advice on
   call failures.

Press reports are leads, never sources of a level: a date reported only by the press is written "press only".

**How to search.** Generic queries only: a fork name, an EIP number, a feature ("EIP-8141 transient storage
frames", "Hegotá scope December 2026"). Never put a project's name, a repository's name or a person's private name
in a query.

**How to record what changed.** These files say what is true now: no account of a refresh, no list of what was read on
which day, no earlier version of a line.

1. Rewrite the line in the reference file and in this snapshot: the new level, the date of the outside source, the
   source.
2. Set the one line "Checked DATE" at the top of every file you read again, and `refreshed` in the registry
   ([data/roadmap/eips.json](../../data/roadmap/eips.json)).
3. If the new source conflicts with the old one rather than superseding it (two live sources disagree), write both
   readings in [disagreements.md](disagreements.md) with both sources and dates, and remove the row once one source
   settles it.
4. Add any new URL to [sources.md](sources.md) under the group it is authoritative for.
5. A fact you could not find stays written as a GAP; never fill it with a guess.

**The triple check, before any line changes.** A change of the roadmap enters these files and the registry only when
three checks agree:

1. **The primary source, read whole.** The meta EIP's own page, the call's record, or the EIP's own text; never a
   search snippet, a summary or a post about it.
2. **A second, independent source that confirms it.** The strawmap's change log, the core developers' call notes,
   or the Ethereum Foundation's post on the same change. When the second source disagrees, the change goes to
   [disagreements.md](disagreements.md) with both readings and both dates, not into the snapshot.
3. **What a contract sees.** The EIP's specification read against what a deployed contract can execute, read or be
   called with (the registry row's `sees`; in a project, also the functions that do what the row touches and the tests
   tied to it): name what changes for a contract, or write "nothing a contract sees".

**Turning a change into tests.**

1. **The registry of the skill**, [data/roadmap/eips.json](../../data/roadmap/eips.json): add or update the row (its
   level, the day it was read, its kind, what a deployed contract sees, how a test can run or imitate it).
2. **The project's tie.** A project ties a registry row to its own tests; the format and the command that checks it
   are in [../testing/fork-layer.md](../testing/fork-layer.md). A row that touches something the project's code does
   names at least one test. A row that touches nothing the code does needs none.
3. **The test.** A new behaviour that the project's contract can observe gets a test. The test asserts what the
   project's code relies on today, never what a future engine will do: an engine that does not run the change yet
   cannot confirm a guess about it, and a guess written as an assertion reads later as a fact.
4. **The row in [test-matrix.md](test-matrix.md)**: whether a real engine, an imitation or a structural pin meets the
   change, and what the engine cannot show.
5. **A change that would break an assumption of deployed or frozen code is a finding, never a silent edit.** Write the
   guarantee test, which fails, and an entry in the project's `audit/FINDINGS.md` with the change, its level and its
   date. The people who own the project decide what follows.
6. **The review app** shows each registry row against the functions of the project that do the thing the row touches.
   Open it after a refresh: a row that has moved to a firmer level next to a function with no test is the next test to
   write.

**Where a proposal on no fork goes.** A proposal whose effect on a contract that relies on the old behaviour is
harmful goes to the group **Unsafe if adopted** ([unsafe-if-adopted.md](unsafe-if-adopted.md); its registry row
carries `risk` and `breaks`). Any other numbered draft without a fork goes to the group **EIP watchlist**
([watchlist.md](watchlist.md) and the W rows of [test-matrix.md](test-matrix.md)). A proposal that enters a fork's
list moves to that fork's group with its level restated.

## Reference files

| Open | When you need |
| --- | --- |
| [glamsterdam.md](glamsterdam.md) | every Glamsterdam EIP, the constants, the reservoir, how a child call gets gas, what a reverting and a halting child give back, the eight broken invariants, the schedule |
| [hegota.md](hegota.md) | Hegotá: scheduled, proposed, declined; frame transactions as a called contract sees them; ecrecover and account code; SELFDESTRUCT; what the declined items would have changed |
| [after-hegota.md](after-hegota.md) | I*, J*, K*, L* box by box; Lean Ethereum; what is on no fork at all |
| [watchlist.md](watchlist.md) | numbered drafts without a fork, their evidence and test limits |
| [unsafe-if-adopted.md](unsafe-if-adopted.md) | the proposals on no fork whose adoption would break or shrink something an immutable contract relies on: each with its level, its class (funds, liveness, limits), what to measure on your own project and what could change before a deploy |
| [shortlist.md](shortlist.md) | the nine features a public post of 2026-11-16 expects to change: what breaks, what a contract may still rely on |
| [post-quantum.md](post-quantum.md) | the post-quantum transition: the consensus designs, the EIPs, accounts that change their keys, and what to test of it |
| [disagreements.md](disagreements.md) | every point where the sources disagree |
| [sources.md](sources.md) | every URL, grouped by what it is authoritative for |
| [test-matrix.md](test-matrix.md) | per upgrade, each change a deployed contract can observe (a contract that runs inside another protocol's callback included), and how a test runs it today: a real engine, an imitation, a structural pin, or nothing |

The practice that turns this reference into code rules (failed calls, gas, layout, time, identity) is in
[forkproof.md](forkproof.md), with each rule at full depth in [forkproof-rules.md](forkproof-rules.md), the review of
a codebase in [forkproof-review.md](forkproof-review.md) and the gas habits in [gas-long-run.md](gas-long-run.md).
