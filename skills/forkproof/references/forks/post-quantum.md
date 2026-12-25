# Post-quantum consensus and accounts

**What this file is for:** the post-quantum transition as a deployed contract meets it: the consensus designs,
accounts that change their keys and keep their address, the EIPs behind both and where each stands, and what to test.
**Open next:** [hegota.md](hegota.md), section 2, for frame transactions and section 4 for `ecrecover` and account
code; [unsafe-if-adopted.md](unsafe-if-adopted.md), U6, for an owner that must use a new address.

**Checked 2026-12-22.** The core developers call the consensus side of the fork after Hegotá **Izar** (I* on the
strawmap). Its consensus is chosen: ACDC #194 (2026-12-22) scheduled PQ-Orbit as its main item. A plan, a formal EIP
listing and a client team's devnet each answer a different question; every line says which it is. URLs:
[sources.md](sources.md).

**What the name means.** PQAI is "post-quantum and post-AI security" (the Foundation's post "PQAI #2", 2026-12-08;
Ethlabs coined the word): cryptography that holds against a quantum computer and against mathematics found with AI. The
Foundation's plan (pq.ethereum.org/plan, a review draft of 2026-12-23, read 2026-12-24) names two states. **L1 PQAI
ready:** "Consensus and execution secured by hash-based cryptography, at Izar", with the activation date open. **Full
PQAI ready:** "Consensus, data and execution all secured by hash-based cryptography", in a later fork, once leanVM can
aggregate the signatures.

**What it means for a contract, in one line:** a contract sees a randomness value, a beacon root and callers; it never
sees who validates, how a vote is signed or how blocks become final.

## Contents

1. The consensus designs
2. The execution side: keys, accounts, signatures
3. The EIPs, and where each stands
4. What to test in your own contract
5. Private account abstraction

## 1. The consensus designs

| Design | Level | What it is | Consequence for an application |
| --- | --- | --- | --- |
| PQ-Gasper | research direction (EIP-8530, Draft created 2026-12-03, no fork); not the design Izar takes (ACDC #194) | Keeps Gasper, replaces the BLS consensus signatures with XMSS and aggregates them with proofs; it changes the source of the RANDAO reveals. The Foundation's plan would put it in Izar in August 2027. | An application can observe a randomness value and a beacon-root commitment. Neither says who owns a position in a contract. |
| PQ-Orbit | scheduled for Izar (ACDC #194, 2026-12-22; EIP-8558, Draft created 2026-12-11; an interim design, "It doesn't mean that it's necessarily in its final form") | Keeps Gasper and carries unaggregated XMSS signatures in blocks by limiting the attesters to the largest validators and a rotating sample of the rest. It moves voluntary exits to a system contract of the execution layer. The Foundation's plan would put it in Izar in April 2027. | The share of the stake that votes in an epoch depends on consolidation. A committee's size and a number of confirmations give nobody authority over a record in a contract. |
| PQ-DC | candidate for J* (the strawmap's box "decoupled consensus", 2026-12-14); "Not considered an option as first pqai path, but as future upgrade" (Ethlabs, 2026-12-10) | Replaces Gasper with decoupled consensus (EIP-8453, pull request #12566): votes for the available chain apart from votes for finality. | Finality and its timing may change. A wallet or a bridge deciding when to act on a receipt needs evidence from the chain or its client. |

What is decided around them (each by the call named):

- **Attester slashings are switched off for a time** in Glamsterdam, as a soft fork of the consensus layer (EIP-8560,
  Draft; scheduled on ACDC #194, 2026-12-22); proposer slashings stay. Nothing a contract sees.
- **The post-quantum key registration** (EIP-8483, scheduled for Hegotá) costs no fee (ACDC #194; the EIP's text is to
  be brought in line).
- **Izar comes in two steps:** a small upgrade about 1,000 epochs (four days) before it stops the registrations of
  keys, then the fork (ACDC #194).
- **Today's light clients stop working at Izar.** PQ-Orbit "drops the sync committee, which breaks today's light
  clients. They are used by at least one large exchange for verification, and by bridges. What replaces them is to be
  defined" (pq.ethereum.org/plan, read 2026-12-24; listed there as under investigation). A contract on another chain
  that accepts Ethereum's headers through the sync committee stops learning about Ethereum. An app that moves value
  through such a bridge asks its operator what replaces the light client, and says in `audit/DEPENDENCIES.md` what
  happens to value in flight.
- **Whether the parameters are frozen is not settled in the sources.** The leanSPHINCS and leanXMSS repositories read
  "Under audit" (read 2026-12-22); the Foundation's post of 2026-12-08 says their parameters are frozen "in the coming
  days".

## 2. The execution side: keys, accounts, signatures

- **Frame transactions (EIP-8141, scheduled for Hegotá)** are how an account signs with a post-quantum key: a PROOF
  frame proves a claim with a protocol verifier (secp256k1 or leanSPHINCS) or a verifier contract. A called contract
  meets only its caller ([hegota.md](hegota.md), section 2).
- **An account keeps its address when it changes its key.** EIP-7851 (scheduled on ACDE #251, 2026-12-17) switches the
  account's ECDSA key off and runs a delegate's code; EIP-8141's keyed account carries `0xef0101 || 0x8141` as its
  code. EIP-8425's recovery (no fork) writes a delegation at the recovered account. An address that had no code can
  have some the next day.
- **`ecrecover` stops answering for such accounts** (EIP-8151, scheduled on ACDE #251), unless the account vouched for
  the hash earlier in the same transaction (EIP-8565, on hegota-devnet-1).
- **No verification precompile in Hegotá.** SLH-DSA, ML-DSA-44, P-384 and P-521 verifiers for proof frames are
  declined by default unless ACDE of 2026-12-29 says otherwise (ACDE #251); EIP-8355 is declined in EIP-8081; EIP-8538
  (SLH-DSA precompiles) and EIP-8052 (Falcon) are drafts with no fork.
- **Longer addresses** are speculation: an essay by an EF researcher (2026-12-14) argues for a 160-bit security level
  and tentatively keeps 20-byte addresses.

## 3. The EIPs, and where each stands

| Proposal | Status | What it is, and what a contract makes of it |
| --- | --- | --- |
| [8483](https://eips.ethereum.org/EIPS/eip-8483) | scheduled for Hegotá (EIP-8081) | System contracts of the execution layer queue the post-quantum keys of validators and builders; the consensus layer processes them. Its two addresses are TBD in the EIP and provisional on hegota-devnet-0. Registration switches no signature and touches no record of a contract that does not call them. |
| [8015](https://eips.ethereum.org/EIPS/eip-8015), [8365](https://eips.ethereum.org/EIPS/eip-8365) | scheduled for Hegotá (EIP-8081) | The legacy deposit and eth1data fields; no new validators with 0x00 withdrawal credentials. Validator credentials and the staking positions of an application are different systems. |
| [8141](https://eips.ethereum.org/EIPS/eip-8141), [7851](https://eips.ethereum.org/EIPS/eip-7851), [8151](https://eips.ethereum.org/EIPS/eip-8151) | scheduled for Hegotá (EIP-8081; ACDE #251) | Section 2 above. A contract that authorises by the address that holds the position, and verifies no signature, needs no change. |
| [8565](https://eips.ethereum.org/EIPS/eip-8565) | candidate (on hegota-devnet-1, on no fork list) | An account with code vouches for one signature. |
| [8288](https://eips.ethereum.org/EIPS/eip-8288), [8504](https://github.com/ethereum/EIPs/pull/12672) | candidate (an I* box; a draft pull request) | Aggregation of leanSPHINCS proofs; the proof-frame scheme. |
| [8148](https://eips.ethereum.org/EIPS/eip-8148) | declined for Hegotá, expected in Izar (ACDE #251) | A validator's own sweep threshold. |
| [8530](https://eips.ethereum.org/EIPS/eip-8530), [8558](https://eips.ethereum.org/EIPS/eip-8558), [8453](https://github.com/ethereum/EIPs/pull/12566) | research direction; scheduled for Izar (ACDC #194); candidate (J* box) | The designs of section 1. 8530 requires 7732, 8025, 8205 and 8483; 8558 also 7251, 8061 and 8148. A dependency declared in a text schedules nothing. |
| [8450](https://eips.ethereum.org/EIPS/eip-8450), [8292](https://eips.ethereum.org/EIPS/eip-8292), [8394](https://eips.ethereum.org/EIPS/eip-8394), [8561](https://eips.ethereum.org/EIPS/eip-8561) | research direction (drafts, no fork) | A consensus key registry; attestation aggregators; a new deposit contract; a maximum effective balance of 8,192 ETH. |
| [8310](https://eips.ethereum.org/EIPS/eip-8310), [8559](https://eips.ethereum.org/EIPS/eip-8559), [signature representations](https://github.com/ethereum/EIPs/pull/12868) | research direction (drafts, no fork) | Keystore and signing-protection formats, and names for signature encodings, all off the chain. |
| [validator exits](https://github.com/ethereum/EIPs/pull/12807), [finality participation cap](https://github.com/ethereum/EIPs/pull/12809), [fast beacon block broadcast](https://github.com/ethereum/EIPs/pull/12890) | research direction (open pull requests, no fork) | Consensus-layer proposals. A position in a contract exits through that contract's own entry point. |
| [P256VERIFY removal](https://github.com/ethereum/EIPs/pull/12811), [8538](https://eips.ethereum.org/EIPS/eip-8538), [8052](https://eips.ethereum.org/EIPS/eip-8052) | research direction (drafts, no fork) | Verification precompiles leaving or arriving. A contract that names and reaches no precompile meets none of it. |
| [8425](https://eips.ethereum.org/EIPS/eip-8425) | research direction (Draft, no fork) | The retirement of secp256k1 and an account's recovery: [unsafe-if-adopted.md](unsafe-if-adopted.md), U6. |
| [8526](https://eips.ethereum.org/EIPS/eip-8526) | research direction (Draft, no fork) | SHAKE256 with a 320-bit output for SSZ roots. It reaches a contract that checks an SSZ proof against a beacon root. |
| [7805](https://eips.ethereum.org/EIPS/eip-7805), [8383](https://eips.ethereum.org/EIPS/eip-8383), [8411](https://eips.ethereum.org/EIPS/eip-8411) | declined for Hegotá | FOCIL, a shorter block retention window, fast payload broadcast. |

EIP-8483 builds on EIP-7002 (withdrawal requests from the execution layer), EIP-7251 (consolidation), EIP-7685 (the
request envelope) and EIP-7732 (builders); EIP-8365 on EIP-6110 (deposits). These are the validators' interfaces. An
application's functions with similar names (`stake`, `withdraw`) work on its own positions and its own books.

The Foundation's series "PQAI" gives the reasons (#0, 2026-11-23), the choice of hashes (#1, 2026-11-24) and its
priorities (#2, 2026-12-08: "Until Ethereum is post-quantum on Mainnet, the EF is in war mode"). It is the
Foundation's position and no schedule.

## 4. What to test in your own contract

- **The registration contracts.** Record every account that your entry points touch and show that neither address of
  EIP-8483 is among them. Call each address once in the same test, so that the recorder is shown to see such a call.
  The addresses are provisional on the devnet: keep them in one place of the test.
- **The holder of the state a call runs on.** Run two histories from the same funded position. In the first the
  position is transferred to one account, which redeems it. In the second it is transferred to another account: the
  contract refuses the first one, and the second redeems. The holder receives the exact principal once in each. Fork
  choice, reorg depth, finality and inclusion are the network's: a local test cannot show them.
- **Two accounts, one wallet code.** Give two accounts the same code. The first acts on its own position; the contract
  refuses the second until it receives the position, and then its own call lands. Signature checks, the installation
  of a delegation and key recovery are the wallet's or the client's.
- **An address that gets code later.** Open a position for an address without code, place code at it, then run every
  entry point of the position. With code that refuses the native coin, show that the refused payout is still the
  owner's.
- **Two accounts, one hidden policy** (section 5). One account receives a position before it has code, one write in
  the policy store changes the key of both, and each account then exits for exactly its principal.

## 5. Private account abstraction

**Level:** research direction. A draft ERC, "Private Policy Keystore" (ethereum/ERCs pull request 2413, open, read
2026-12-22), described by its author the same day. It needs EIP-8141 (scheduled for Hegotá), EIP-8288 (a candidate for
I*) and state roots in a buffer the transaction pools accept.

An account's rules (its keys, its signers, its recovery) live in a shared store and not in the account. The account
holds a salted commitment to the place of its rules, and proves in zero knowledge that they approved a transaction.
One write in the store changes the keys of every account that uses it, and nothing public links the accounts.

**What a called contract sees:** the account's own address. The proof is checked in frames the shared caller `0xaa`
runs; what the account then does runs in SENDER frames, whose caller is the account (EIP-8141, "Behavior"). A contract
that gives authority to an address needs no change. One that asks an account for a signature or for its signers would
learn nothing from such an account.

**What it means for your own contract.** A position that belongs to an address is not moved by a change of policy. No
step of the design needs `0xaa` as an owner, a payee or a role, so a contract that refuses `0xaa` there still serves
such accounts. The design hides an account's rules, not the contract's own records: the owner of a position stays
public.
