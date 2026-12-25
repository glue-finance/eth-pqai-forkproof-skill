# Sources

**What this file is for:** every public source behind these files, grouped by what each is authoritative for.
**Open next:** [roadmap.md](roadmap.md), "The refresh procedure", for the order in which to read them again.

**Checked 2026-12-22.** Grouped by what each is authoritative for. A source in a lower group never sets an item's
level on its own: a date or a status found only in group 8 is written "press only" or "secondary". The date beside a
source is the date of its text or of the call.

## Contents

1. Fork scope: the meta EIPs and the EIPs themselves
2. Drafts and pull requests
3. The strawmap
4. The Ethereum Foundation and ethereum.org
5. Core-developer calls, devnets and trackers
6. The gas invariants and audit firms
7. Research posts
8. Press and secondary sources
9. The shortlist post
10. Engines

## 1. Fork scope: the meta EIPs and the EIPs themselves

Authoritative for an EIP's status (Draft, Last Call, Final), its constants and, in a meta EIP, a fork's scope and
activation times. An EIP's page is `https://eips.ethereum.org/EIPS/eip-N`; its raw text is
`https://raw.githubusercontent.com/ethereum/EIPs/master/EIPS/eip-N.md`; when it last changed is
`https://api.github.com/repos/ethereum/EIPs/commits?path=EIPS/eip-N.md`. The texts behind these files are the
repository's state at commit `1465ee1` (2026-12-21).

- Meta EIPs: https://eips.ethereum.org/EIPS/eip-7773 (Glamsterdam; text of 2026-12-11),
  https://eips.ethereum.org/EIPS/eip-8081 (Hegotá; text of 2026-12-11), https://eips.ethereum.org/EIPS/eip-8007
  (Glamsterdam's repricing: what it declined)
- Glamsterdam: 2780, 7495, 7688, 7708, 7732, 7778, 7843, 7916, 7928, 7954, 7976, 7981, 7997, 8024, 8037, 8038, 8045,
  8061, 8246, 8282; 8560 (the soft fork that switches attester slashings off)
- Hegotá: 8015, 8141, 8151, 8163, 8365, 8483, 7851, 4758 (scheduled); 8116, 8369, 8565 (candidates); 1930, 3298,
  5920, 7668, 7709, 7805, 7906, 7907, 7979, 8077, 8131, 8148, 8173, 8250, 8253, 8272, 8279, 8298, 8334, 8360,
  8368, 8372, 8411, 8455, 8456 (declined)
- The forks after it: 7919, 7999, 8079, 8142, 8198, 8200, 8288, 8297, 8347, 8363, 8371, 8411
- The post-quantum transition: 8292, 8310, 8394, 8425, 8450, 8526, 8530, 8538, 8558, 8559, 8561, 8052; and as
  background 7002, 7251, 7685, 6110, 8025, 8205, 152, 7870, 7702, https://eips.ethereum.org/EIPS/eip-4337
- On no fork: 4762, 6493, 7667, 7686, 7736, 7782, 7864, 7904, 7923, 7938, 7971, 7973, 8011, 8032, 8053, 8057,
  8059, 8149, 8184, 8188, 8295, 8296, 8311, 8347, 8358, 8457, 8488

## 2. Drafts and pull requests

Authoritative for the text of a proposal not yet merged, never for its fork. The address is
`https://github.com/ethereum/EIPs/pull/N`.

- Hegotá's lists: #12989 (EIP-8081 after ACDE #251, open)
- EIP-8141: #12975 (the keyed account's code, merged), #12991 (public propagation only for a sender that pays for
  itself, merged), #13001 (the SELFDESTRUCT ban removed, merged), #12984 (what a later fork may change, merged),
  #12912 (the P-256 verifier removed, merged), #12981 (reservoir gas for frames, open), #12803 (a key for the default
  code, open), #12845 (SSZ tree hashes, open), #12870 (advice against detecting a frame transaction, open)
- Verifiers for proof frames: #12902 (ML-DSA-44), #12945 (SLH-DSA), #12955 (P-384 and P-521), all open; #12672
  (EIP-8504, leanSPHINCS proof frames, open)
- Other open drafts: #12566 (EIP-8453, decoupled consensus), #12604 (EIP-8479, post-quantum PeerDAS), #12720
  (EIP-8521, variable-size blobs), #12619 (EIP-8484, SLOTDURATION), #12811 (the removal of P256VERIFY), #12807
  (validator exits from the execution layer), #12809 (finality participation cap), #12868 (signature representations),
  #12890 (fast beacon block broadcast), #12892 (EIP-8555), #12900 (EIP-7954 and the transaction pools' 128 KiB),
  #12953 (state conditions for frame transactions), #12961 (EIP-8563, a Keccak-f instruction), #13002 (native
  authenticator accounts), #11515 (EIP-8225, a native-key-aware ecrecover)
- https://github.com/leanEthereum/leanPCS (the leanPCS draft), https://github.com/leanEthereum/leanSPHINCS and the
  leanXMSS repository (their parameters and their "Under audit" notes)

## 3. The strawmap

Authoritative for which candidate sits in which future fork column, and when it moved. Not authoritative for scope.

- https://docs.google.com/drawings/d/1GkcGfQv9kxgrYQMyu0BYGcZya0gIDG_wQ7GsFJEsdzY/edit?usp=sharing (the drawing,
  "updated Dec 14, 2026")
- https://github.com/ethereum/strawmap/issues/6 (the drawing's change log; its entry of 2026-12-14)
- https://github.com/ethereum/strawmap/issues, https://github.com/ethereum/strawmap/issues/11 (tentative changes),
  https://github.com/ethereum/strawmap/issues/7 (the idea behind a box that carries no link)
- https://strawmap.org/ (page text; its FAQ is older than the drawing)
- How to read the drawing: its export endpoints answer a plain download (`.../export/png`, `.../export/svg`,
  `.../export/pdf` after the drawing's id). The SVG draws every letter as a path and keeps the link areas; the box
  texts are read from the PNG. Link areas right of the page edge belong to a side section the export does not draw.
- https://notes.ethereum.org/@lDtCOFhYRDmCCkD-5cNZyQ/remove-blob-transactions (linked from a K* box)

## 4. The Ethereum Foundation and ethereum.org

Authoritative for the Foundation's opinions (a tier list is an opinion, not a decision) and its announcements. The
feed https://blog.ethereum.org/en/feed.xml lists every post with its date.

- https://pq.ethereum.org/plan/ (the post-quantum plan: fork targets with each consensus design, and what "L1 PQAI
  ready" and "Full PQAI ready" mean; a review draft that says some of its dates are not checked yet),
  https://pq.ethereum.org/
- https://blog.ethereum.org/en/2026/11/23/pqai-0, https://blog.ethereum.org/en/2026/11/24/pqai-1 (Keccak-256
  recommended), https://blog.ethereum.org/2026/12/08/pqai-2 ("Cryptographic War Mode")
- https://blog.ethereum.org/2026/12/06/bn254-security-warning (the BN254 curve)
- https://blog.ethereum.org/en/2026/12/01/glamsterdam-hoodi-reschedule (Hoodi, 2026-12-15 19:12:24 UTC),
  https://blog.ethereum.org/2026/10/16/glamsterdam-hoodi-announcement
- https://blog.ethereum.org/2026/09/07/protocol-hegota-eips (Hegotá tier list),
  https://blog.ethereum.org/2026/09/07/protocol-priorities (the state work)
- https://blog.ethereum.org/2025/12/16/future-of-state (state expiry and statelessness; a proposal, by its own words
  not a consensus view), https://blog.ethereum.org/2026/01/20/checkpoint-8
- https://ethereum.org/roadmap/glamsterdam/, https://ethereum.org/roadmap/hegota/,
  https://ethereum.org/roadmap/security/, https://ethereum.org/roadmap/security/quantum-resistance/,
  https://ethereum.org/roadmap/statelessness/
- https://leanroadmap.org/, https://github.com/ethereum/EthLib (Ethereum's primitives specified in Lean)

## 5. Core-developer calls, devnets and trackers

Authoritative for decisions taken on a call and for a devnet's contents. A devnet's contents are not a fork's scope.
An auto-generated summary is a lead for what was said; the transcript is the record.

- The records: https://github.com/ethereum/pm/tree/master/.github/ACDbot/artifacts (one folder a call, with the
  summary, the transcript and its corrected form)
  - ACDE #251, 2026-12-17 (`acde/2026-12-17_251`; agenda https://github.com/ethereum/pm/issues/2336): Hegotá's scope
  - ACDT #108, 2026-12-21 (`acdt/2026-12-21_108`): the devnets' contents, EIP-8560, the frames' reservoir
  - ACDT #107, 2026-12-14 (`acdt/2026-12-14_107`): Glamsterdam's mainnet time
  - ACDC #193, 2026-12-10 (`acdc/2026-12-10_193`; agenda https://github.com/ethereum/pm/issues/2322): Hegotá's
    consensus items
  - PQ-CL breakout #11, 2026-12-18: attester slashings
  - ACDC #194, 2026-12-22 (`acdc/2026-12-22_194`): EIP-4758, EIP-8560 and EIP-8558 scheduled, EIP-8483's fee removed
- Devnets: https://notes.ethereum.org/@ethpandaops/hegota-devnet-0,
  https://notes.ethereum.org/@ethpandaops/pq-devnet-2, https://notes.ethereum.org/@ethpandaops/daisugi-devnet-0,
  https://notes.ethereum.org/@ethpandaops/bogota-devnet-3
- Trackers: https://github.com/ethereum/execution-specs/issues/3664 (Hegotá's execution items),
  https://github.com/ethereum/execution-specs/issues/3788 (the devnet releases), https://forkcast.org (secondary)
- Hoodi's fork: https://dora.hoodi.ethpandaops.io and any public beacon endpoint
  (`/eth/v1/beacon/states/finalized/fork`)

## 6. The gas invariants and audit firms

Authoritative for the assumptions Glamsterdam breaks and the recommended handling of call failures (the Foundation's
repository); the firms' posts are expert advice.

- https://github.com/ethereum/glamsterdam-gas-invariants, with
  https://raw.githubusercontent.com/ethereum/glamsterdam-gas-invariants/master/AGENTS.md and
  https://raw.githubusercontent.com/ethereum/glamsterdam-gas-invariants/master/HANDLING_CALL_FAILURES.md
- https://www.chainsecurity.com/blog/glamsterdam-gas/
- https://blog.trailofbits.com/2026/07/30/building-secure-uniswap-v4-hooks/
- https://www.cyfrin.io/blog/uniswap-v4-hooks-security-deep-dive
- https://www.certik.com/blog/uniswap-v4-hooks-security-considerations
- https://raw.githubusercontent.com/Uniswap/v4-core/main/src/libraries/Hooks.sol (Uniswap V4's hook call),
  https://docs.uniswap.org/contracts/v4/security
- https://blog.lambdaclass.com/making-ethereum-ready-for-pqai-day/,
  https://blog.lambdaclass.com/ethlambda-devnet-5-and-beyond/

## 7. Research posts

Authoritative for what a researcher proposes; a post with no EIP is a research direction.

- State: https://ethresear.ch/t/how-hegota-can-influence-the-state-roadmap/25895,
  https://ethresear.ch/t/hyper-scaling-state-by-creating-new-forms-of-state/24052 (2026-02-05),
  https://ethresear.ch/t/state-expiry-in-protocol-vs-out-of-protocol/23258 (2025-10-17),
  https://ethresear.ch/t/compression-based-state-expiry/23443 (2025-11-13),
  https://ethresear.ch/t/what-if-we-only-kept-1-year-of-active-state/23980 (2026-01-30),
  https://ethresear.ch/t/the-path-towards-binary-tries-2-how-fast-is-the-binary-trie-today-mpt-vs-btree/24564
  (2026-03-31), https://ethresear.ch/t/26447 (2026-12-16: the binary tree's migration rehearsed on a devnet),
  https://ethresear.ch/t/a-pragmatic-path-towards-validity-only-partial-statelessness-vops/22236,
  https://ethereum-magicians.org/t/eip-7864-ethereum-state-using-a-unified-binary-tree/22611,
  https://vitalik.eth.limo/general/2024/10/26/futures5.html (2024-10-26)
- Gas: https://ethresear.ch/t/designs-for-evm-gas-accounting-in-eip-7999/25696,
  https://ethresear.ch/t/how-hegota-should-approach-gas-repricing/25935 (2026-09-07: the clearing refund's weight),
  https://ethresear.ch/t/capping-transaction-gas-data-impact-and-rationale/22738 (2025-07-14),
  https://ethereum-magicians.org/t/eip-7987-transaction-gas-limit-cap-at-2-24/24746?page=2,
  https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957 (2026-09-09),
  https://ethereum-magicians.org/t/eip-8358-net-gas-metering-for-account-changes/29304/4,
  https://hackmd.io/@ivokub/H1t9SIg2kl (hash gas against proving cost), https://hackmd.io/@jsign/eth-proof-separation
- Post-quantum: https://ethereum-magicians.org/t/pq-orbit-the-fastest-path-to-pqai-consensus/30718 (Ethlabs,
  2026-12-10), https://ethereum-magicians.org/t/why-160-bits-should-be-ethereums-long-term-security-level/30775
  (2026-12-14), https://ethresear.ch/t/proposed-pq-upgrade-for-ecrecover/25844,
  https://ethresear.ch/t/migration-strategies-for-eoas-under-the-quantum-threat-breakages-and-open-questions/23864
  (2026-01-16), https://ethresear.ch/t/leanda-design-and-benchmark/25642,
  https://github.com/ethereum/pq-chain-analysis
- Slots and consensus: https://notes.ethereum.org/@miloss/Prototyping_EIP-7782,
  https://ethresear.ch/t/an-analysis-of-attestation-timings-in-a-6-s-slot/23016,
  https://ethresear.ch/t/unblocking-faster-finality-with-decoupled-consensus/24527/1, https://arxiv.org/abs/2508.10862
  (Minimmit)
- The virtual machine:
  https://ethereum-magicians.org/t/long-term-l1-execution-layer-proposal-replace-the-evm-with-risc-v/23617
- Addresses: https://ethereum-magicians.org/t/increasing-address-size-from-20-to-32-bytes/5485 (2021-03-06)
- Another chain's blocks inside one second: https://docs.base.org/upgrades/denim/200ms-blocks

## 8. Press and secondary sources

Leads only: a date or status found only here is written "press only" or "secondary".

- https://eipsinsight.com/upgrade/hegota and its notes of the calls; https://eip8141.io/pq-roadmap
- https://decrypt.co/381681/ethereum-delays-glamsterdam-testnet-fork-over-gas-security-flaws
- https://www.techtimes.com/articles/329415/20261023/ethereum-glamsterdam-delay-chainsecurity-flags-13-contracts-where-failures-turn-permanent.htm
  (a count of affected contracts, not verified)
- https://www.theblock.co/post/391406/ethereum-foundation-researchers-publish-strawmap-outlining-seven-forks-through-2029
- https://oakresearch.io/en/analyses/innovations/lean-ethereum-biggest-overhaul-ethereum-since-the-merge
- https://www.kucoin.com/news/flash/vitalik-buterin-explains-why-eip-8037-is-vital-for-ethereum-s-secure-scalability
  and https://longbridge.com/en/news/305664803 (translations of the text around the shortlist)

## 9. The shortlist post

Authoritative for what its author wrote, nothing more.

- https://x.com/VitalikButerin/status/2122192027274321946 (the post, 2026-11-16)
- https://pbs.twimg.com/media/HXOKZmVaUAEnvrZ.png?name=orig (the shortlist image)
- https://pbs.twimg.com/media/HXOKZmDasAAySNz.jpg?name=orig (the table image)
- https://x.com/VitalikButerin/status/2122211943398449206 (the follow-up reply)
- https://docs.fileverse.io/document/dUHG8ythBk3jJuQEjcE7m6 (the document; end-to-end encrypted)

Private account abstraction, read 2026-12-22 (authoritative for the draft they describe, never for a fork):

- https://github.com/ethereum/ERCs/pull/2413 (the draft ERC "Private Policy Keystore", open)
- https://ethresear.ch/t/private-account-abstraction/26517 (the design)
- https://x.com/VitalikButerin/status/2135393806660833338 (the post)

## 10. Engines

Authoritative for what a tool runs, for [test-matrix.md](test-matrix.md).

- https://github.com/foundry-rs/foundry/releases, https://github.com/foundry-rs/foundry/pull/18549
  (`hardfork = "amsterdam"`)
- https://github.com/bluealloy/revm/releases, https://github.com/ethereum/go-ethereum/releases
- https://github.com/ethereum/execution-specs/releases (the test fixtures)
