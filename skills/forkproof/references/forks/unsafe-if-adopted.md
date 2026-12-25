# Unsafe if adopted

**What this file is for:** the proposals that are on no fork's list today and whose adoption would break or shrink
something an immutable contract relies on: how firm each is, what it would change, what to measure on your own
project, and what can still change before a deploy. **Open next:** [forkproof.md](forkproof.md) for the code rules,
[gas-long-run.md](gas-long-run.md) for the gas habits that leave room, and [test-matrix.md](test-matrix.md), section
10, for the U rows.

**Checked 2026-12-22.** Nothing in an immutable contract changes after a deploy, so what such a proposal would do is
weighed before the deploy or never.

## Contents

1. How to read this file
2. The six entries at a glance
3. U1: a transaction gas cap under 2^24 (no EIP)
4. U2: EIP-4762, statelessness gas cost changes
5. U3: EIP-8032, size-based storage gas pricing
6. U4: EIP-7736, state expiry: a position's own words
7. U5: EIP-7736, state expiry: the words a stranger's call writes
8. U6: EIP-8425, an owner that must use a new address
9. Looked at and left out

## How to read this file

**How this list differs from the others.** A fork's file ([glamsterdam.md](glamsterdam.md), [hegota.md](hegota.md),
[after-hegota.md](after-hegota.md)) says what an upgrade is planned to change. The watchlist
([watchlist.md](watchlist.md)) holds unscheduled drafts whose effect on a deployed contract is harmless when the
contract follows the rules of [forkproof.md](forkproof.md). This file holds the ones that would harm a contract which
relies on the old behaviour. A proposal of any status belongs here: a Draft, a Stagnant or Withdrawn EIP, one declined
for a fork, a research post, a researcher's stated wish. An entry may name an EIP that also has a row in a fork's or a
box's group: that row says where the proposal stands, this entry says what it would break.

**What belongs here.** A proposal that somebody wrote down and that the network could adopt: a draft, a declined or
stagnant EIP, a published research post or note. A condition that no text proposes and that the network's own rules
exclude (a block whose timestamp is below an earlier block's, for one) is not a proposal: do not list it, test it or
guard against it.

**What a test of this list shows.** No engine runs these proposals. A test puts the contract in the proposal's
condition as far as the local engine can imitate it, or applies the proposal's formula to what the engine measured,
and pins what the contract does. A bad outcome under the imitated proposal is not a finding: nothing of it is
reachable today. Record it with what would have to change before a deploy to be immune, and with the reason why you
accept it or change the code.

**The classes.** `funds`: value could be lost, taken or paid wrongly. `liveness`: an entry point or a position stops
working until somebody else acts, or for ever. `limits`: a bound shrinks or a cost rises, and the caller adapts.

**When an entry moves.** When a fork's meta EIP or a core developers' call lists one of these proposals, its row moves
to that fork's group with its level restated, and every project that measured itself against it is told: it is then a
change its contracts will meet.

The same entries are the rows of the group `Unsafe if adopted` in the registry
([data/roadmap/eips.json](../../data/roadmap/eips.json), fields `risk` and `breaks`).

Words used below:

- An entry point **nobody can split** is one whose cost no caller can lower by naming less, and that reaches money
  already in the contract: a claim, a harvest, an exit, a withdrawal, a public maintenance call, or somebody else's
  call that must carry the contract's work (a swap that runs a hook, for example).
- A **splittable** entry point is a creation or a list the caller sizes: a batch, a list of assets to redeem, a list
  of members to add.
- The **widest shape** is the largest state the contract's own bounds allow: the maximum number of pools, assets,
  members or payees, each of them in use.

## The six entries at a glance

| # | Proposal | Level | Class | What it would do to an immutable contract |
| --- | --- | --- | --- | --- |
| U1 | a limit on a transaction's gas under EIP-7825's 2^24 (no EIP proposes one) | speculation | liveness | An entry point nobody can split, and whose regular gas is above the new limit, can no longer be called. The money it reaches stays where it is. |
| U2 | EIP-4762, statelessness gas cost changes | research direction (draft EIP, no fork) | limits | Every call pays for the code it runs and for the storage stems it touches. Long lists get shorter; a call that was close to the transaction limit may pass it. |
| U3 | EIP-8032, size-based storage gas pricing | research direction (draft EIP, no fork) | limits | Every write of a contract with very large storage pays a surcharge, so one contract that keeps every user's records gets dearer as it succeeds. |
| U4 | EIP-7736, state expiry: a position's own words | research direction (draft EIP, no fork; Stagnant) | liveness | An exit that reads words nobody else touches reverts, after a long silence, until somebody revives those words. |
| U5 | EIP-7736, state expiry: the words a stranger's call writes | research direction (draft EIP, no fork; Stagnant) | liveness | A stranger's call that reaches a word of the contract nobody touched for two epochs reverts whole. |
| U6 | EIP-8425, an owner that must use a new address | research direction (draft EIP, no fork) | liveness | A position or a role that can never move stays with an owner that can no longer sign. |

---

## U1: no EIP, a transaction gas cap under 2^24

- **Level and date.** Speculation. No EIP and no draft proposes a cap under 2^24. One researcher wrote on 2025-07-31,
  in the thread that set the 2^24 cap, that "pushing down the max tx gas limit cap is one of the key variables" for
  shorter proving latency. EIP-7825 itself is Final at 16,777,216 and says nothing about lowering it.
  Primary: https://ethereum-magicians.org/t/eip-7987-transaction-gas-limit-cap-at-2-24/24746?page=2 (post #21) and
  https://eips.ethereum.org/EIPS/eip-7825. Second, independent source:
  https://ethresear.ch/t/capping-transaction-gas-data-impact-and-rationale/22738 (2025-07-14). It ties the cap to
  "parallel block validation and distributed block proving" and does not discuss going lower. GAP: no source names a
  number under 2^24.
- **What it changes.** A transaction could use at most a lower regular-gas limit, for example 2^23 (8,388,608),
  2^22 (4,194,304), 2^21 (2,097,152) or 2^20 (1,048,576). Today the limit is 2^24 (16,777,216).
- **What a contract sees.** No instruction changes. A call whose regular gas exceeds the cap cannot be sent in one
  transaction. Glamsterdam's state gas (EIP-8037) is attached above the cap and does not count against it.
- **What it breaks.** The assumption that every entry point which reaches money already in the contract fits ONE
  transaction, whatever sizes the owners chose. The exposed shapes:
  - a settlement that loops over things the caller did not choose (every pool of a program, every market a borrower
    entered, every asset of a vault), run before every claim and every exit;
  - a catch-up after a silence: the first caller after many weeks closes every period that passed;
  - a public maintenance call or a last withdrawal that pays a list of payees somebody else wrote;
  - a stranger's call that must carry the contract's work, which the stranger cannot leave out;
  - a splittable call that loses value when it is split (a redemption that pays only the assets it names).
- **Class.** `liveness`. Under a cap below an entry point's cost, the money that entry point reaches stays where it
  is: nobody loses it and nobody can take it out.
- **What to measure on your own project: the floor.** The floor is the least limit under which every entry point still
  lands: the largest regular gas among the entry points nobody can split, each in the widest shape.
  1. List the entry points nobody can split, and the splittable ones apart.
  2. Build the widest shape the contract's own bounds allow. Measure each entry point twice: in a busy state (touched
     within days), and as the first call after a long silence (many weeks, then several years). The second is usually
     the larger; when the years cost what the weeks cost, say so, because it shows that the catch-up is bounded.
  3. Send each call as a transaction of its own to an engine that runs the fork's rules, and read the regular gas,
     with the intrinsic gas. Leave the state gas out: the cap does not count it.
  4. For each entry point, write down the lowest power-of-two cap under which it still lands. The largest
     regular gas in that table is the floor; Ethereum's 16,777,216 divided by it is the margin.
  5. For a splittable call, find the longest list at each cap, by two measures: the gas the call USES, and the gas a
     transaction must HOLD for it to land. The second is larger, because each inner call passes on 63/64 of the gas
     left.
  6. Look for a way a user can split the cost by hand: a cheaper call that settles first, after which the exit costs
     less.
  7. Measure again after any change that moves a settlement, and before a deployment, against the limit Ethereum has
     on that day.
- **What could change before a deploy.** An emergency exit that does not settle: it returns the principal and pays
  rewards only up to the last settlement. A smaller bound on how many things one settlement reads. A public call that
  settles a part of the work, so that an exit made after it is smaller. Each has a cost of its own: measure it.
- **How much weight to give it.** No text proposes a number under 2^24. A contract whose floor is several times under
  2^24 has room for a cap several times lower; one whose floor is close to 2^24 has an entry point that a repricing
  alone (U2 below, and [glamsterdam.md](glamsterdam.md), section 2) can already strand.

## U2: EIP-4762, statelessness gas cost changes (and the binary tree's repricing still to come)

- **Level and date.** Research direction (draft EIP, no fork). EIP-4762 is a Draft, created 2022-02-03. It is the only
  published schedule of witness charges. The binary tree's migration (EIP-8347, Draft, created 2026-07-23) says
  "state-access gas costs are repriced in a separate gas-repricing EIP, planned but not yet published". EIP-2926
  (chunk-based code merkleization; Draft) was declined for Glamsterdam's repricing (EIP-8007). It charges "a 200
  warming cost" per code chunk read. Primary: https://eips.ethereum.org/EIPS/eip-4762 and
  https://eips.ethereum.org/EIPS/eip-8347. Second, independent source:
  https://ethresear.ch/t/the-path-towards-binary-tries-2-how-fast-is-the-binary-trie-today-mpt-vs-btree/24564
  (2026-03-31). It says "the bintrie fork uses EIP-4762 verkle gas rules". GAP: the binary tree's own constants.
- **What it changes.** EIP-4762 charges the following:
  - 1,900 per branch.
  - 200 per leaf, which includes every 31-byte chunk of code executed.
  - 3,000 per subtree written.
  - 500 per leaf written.
  - 6,200 per leaf filled from empty.

  Code chunks past the account header's first 128 sit 256 to a stem. Storage slots sit 256 to a stem by the top 248
  bits of their key. It drops EIP-2929's cold charges.
- **What a contract sees.** No instruction changes meaning. A call costs more the more code it executes. A call also
  costs more the more distinct storage stems it touches.
- **What it breaks.** Bounds that were measured without these charges. The exposed shapes: an entry point that runs a
  lot of code, its own and that of the libraries it reaches by DELEGATECALL; and a contract that keeps every record
  under its own hashed key, because nearly every such record is a storage stem of its own.
- **Class.** `limits`. The lengths a caller can name in one call shrink, and every call costs more. Under a lower
  transaction cap (U1), more entry points would be stranded.
- **What to measure on your own project.** Two figures for each entry point of U1's table, both added to its measured
  regular gas:
  - **The charge itself**, from the engine's step trace: every 31-byte chunk of code the call runs, counted once, at
    200; every storage stem it touches, at 1,900; the write charges above for what it writes. Subtract nothing for the
    cold charges the EIP replaces, and say so.
  - **An upper bound**, which needs no step trace: every chunk of every code the call LOADS, executed or not. It is
    cheap enough to pin in a test.

  Then compare the sum with 2^24 (16,777,216), and find the longest list of each splittable call again. With somebody
  else's token in the list, the result depends on the size of that token's code.
- **What could change before a deploy.** Two changes lower the charge. (a) Less code per entry point, so that fewer
  chunks are executed. (b) Records that one entry point reads together kept in consecutive slots of one stem, under
  one base key instead of one hashed key each: that cuts the 1,900 per stem.
- **How much weight to give it.** The tree is a candidate for J* and its repricing is planned
  ([after-hegota.md](after-hegota.md), section 4); the figures above are the only published ones and are not the
  tree's. A contract that still fits a transaction under the upper bound has a real margin.

## U3: EIP-8032, Size-Based Storage Gas Pricing

- **Level and date.** Research direction (draft EIP, no fork). Draft, created 2025-09-29. It was declined for
  Glamsterdam's repricing (EIP-8007's list of declined proposals). Its factor (`LIN_FACTOR`) and threshold
  (`ACTIVATION_THRESHOLD`, "chosen to be at ~8GB of data") are TBD. Primary: https://eips.ethereum.org/EIPS/eip-8032.
  Second, independent source: https://eips.ethereum.org/EIPS/eip-8007 (Draft, Meta, lists EIP-8032 as declined for
  Glamsterdam). GAP: the factor and the threshold. The formula in the text is logarithmic (`ceil_log16`) while its
  abstract says "exponentially".
- **What it changes.** An SSTORE to an account pays a surcharge that grows with that account's count of non-zero
  slots. The count is read at the start of the block, and the surcharge applies once the count crosses the threshold.
- **What a contract sees.** SSTORE costs more in a contract with very large storage. Nothing else changes.
- **What it breaks.** The cost of every write in a singleton: one contract that keeps every user's positions, or a
  contract that writes into somebody else's singleton (an AMM or a lending core that keeps every balance). Such
  accounts grow with every user, so they are among the first to cross the threshold, and the surcharge then falls on
  every user's call, the calls that reach money already in the contract included.
- **Class.** `limits`.
- **What to measure on your own project.** Count the SSTOREs of each entry point from the engine's recording, per
  account written (your contract, and each singleton it writes into). The surcharge per SSTORE at which the call stops
  fitting is (16,777,216 minus its regular gas) divided by the number of SSTOREs. Compare the lowest result with
  EIP-8038's write price of 10,000: it says how many times today's price a write may cost before an entry point nobody
  can split is stranded.
- **What could change before a deploy.** Fewer writes per call. State spread over one contract per market or per vault
  instead of one singleton, which spreads the count, at the price of a deploy for each and of calls between them.
- **How much weight to give it.** The factor is not published (GAP), so nobody can turn this into a figure today. The
  measure tells you how large the factor would have to be.

## U4: EIP-7736, leaf-level state expiry in verkle trees: a position's own words

- **Level and date.** Stagnant (created 2024-07-05, `FORK_TIME` "TBD"). Level: research direction (draft EIP, no
  fork). Primary: https://eips.ethereum.org/EIPS/eip-7736. Second, independent source: the research post "What if we
  only kept 1 year of active state?" (2026-01-30, no EIP, a benchmark only, with no rule for reading expired state),
  https://ethresear.ch/t/what-if-we-only-kept-1-year-of-active-state/23980. Related: "Compression-based state expiry"
  (2025-11-13; it expires whole accounts; reads come from an archive),
  https://ethresear.ch/t/compression-based-state-expiry/23443, and "Hyper-scaling state by creating new forms of
  state" (2026-02-05), https://ethresear.ch/t/hyper-scaling-state-by-creating-new-forms-of-state/24052, which keeps
  existing state "almost exactly as is" but makes it dearer, and says "All attempts to make state expiry
  backwards-compatible seem to run into similar issues".
- **What it changes.** Every leaf of the state tree records the epoch of its last write. A read or a write of a leaf
  two epochs older than the current one must "revert". A resurrection transaction carries the leaf's old values back,
  and it "pays for the costs of reactivating". The EIP does not say who may send it. An epoch is
  15,778,800 seconds (6 months) and two are kept, so a leaf expires 6 to 12 months after its last write.
- **What a contract sees.** A call that reads one of its own words nobody touched for two epochs reverts whole, until
  somebody sends a resurrection transaction for that word. Whether a read keeps a word alive is a point on which the
  sources disagree ([disagreements.md](disagreements.md), section 3).
- **What it breaks.** The assumption that every word a contract wrote stays readable for ever, however long nobody
  touches it. The words of one person's position are touched by that person's calls only, or by a call somebody else
  may make for it: a time lock, a vesting schedule, a dormant deposit. An incentive that pays a stranger to act on
  dormant positions meets the expired words first.
- **Class.** `liveness`. The owner's withdrawal reverts until a resurrection. The value is not lost if a resurrection
  exists; a variant of expiry with no resurrection would make it `funds`.
- **What to measure on your own project.** Open a position and leave it alone. For a year of simulated time let every
  other party use the contract every month (deposits, claims, exits, other positions), and record every storage word
  of the contract their calls touch. Then list the words the quiet position wrote, mark the ones no other call
  touched, and run the owner's exit while recording what it reads. The untouched words the exit reads are the
  exposure.
- **What could change before a deploy.** Nothing removes it: no word can be kept alive unless somebody pays for a
  write to it. A rule of expiry that reverts gives the owner a way back (a resurrection); one that deletes would need
  a protocol-level recovery, which no contract can supply.
- **How much weight to give it.** Every contract that keeps a balance for a person who does not call has the same
  exposure, an ERC-20 included. State it in the project's trust assumptions rather than design around it.

## U5: EIP-7736, leaf-level state expiry: the words a stranger's call writes

- **Level and date.** As U4 (Stagnant; research direction (draft EIP, no fork)). Primary:
  https://eips.ethereum.org/EIPS/eip-7736. Second:
  https://ethresear.ch/t/what-if-we-only-kept-1-year-of-active-state/23980.
- **What it changes.** As U4.
- **What a contract sees.** A stranger's call reverts whole when it reads or writes a word that nobody touched for two
  epochs.
- **What it breaks.** A contract that keeps a word per price, per day or per bucket and has a stranger's call visit
  them. After a long quiet stretch the first call that reaches an old bucket would revert, and with it a trade or a
  liquidation that has nothing to do with the bucket. Example (a hook that runs inside an AMM's swap): a hook that
  records something per price level is exposed when the price moves far; a hook that keeps one running total per pool,
  written by every swap that moves the price, is not, because every earlier swap wrote the same words.
- **Class.** `liveness`.
- **What to measure on your own project.** Run a year of calls near one state (one price, one market), then one call
  that moves far from it. List the words of your contract that call reads or writes and that the year left untouched.
  An empty list is the good result; show in the same test that the call does read and write words of the contract, so
  that the empty list is not an empty recording.
- **What could change before a deploy.** One running total in a fixed place instead of a word per price or per period.
- **How much weight to give it.** The protocols a contract calls have the same exposure for their own words (an AMM's
  record of a price level nobody crossed for two epochs), and no contract can keep a word alive for them.

## U6: EIP-8425, secp256k1 Retirement and Account Recovery: an owner that must use a new address

- **Level and date.** Draft, created 2026-09-27. Level: research direction (draft EIP, no fork).
  Primary: https://eips.ethereum.org/EIPS/eip-8425. Second: the research post "Migration Strategies for EOAs under the
  Quantum Threat: Breakages, and Open Questions" (2026-01-16),
  https://ethresear.ch/t/migration-strategies-for-eoas-under-the-quantum-threat-breakages-and-open-questions/23864:
  the 7702-style paths keep "the address and existing relationships"; for native post-quantum signatures it says the
  scheme may affect "sometimes address derivation".
- **What it changes.** Clients "reject before execution any transaction containing a protocol-validated secp256k1
  ECDSA signature"; recovery installs "an ECDSA-disabled delegation at the same address" and keeps the account's
  storage and balance. Every proposal read keeps the address. An owner moves to a new address only by its
  own choice (a new wallet) or because it cannot recover its key.
- **What a contract sees.** After the freeze, an account that has not migrated and cannot recover never calls again.
  An owner that moved to a new address calls from that address.
- **What it breaks.** Authority given to an address that can never hand it over: a soulbound position, a role with no
  transfer, a vesting schedule whose beneficiary is fixed.
- **Class.** `liveness`, for positions and roles that cannot move, and only for an owner that cannot keep its address.
- **What to measure on your own project.** Move every kind of position and every role from one address to another, as
  an owner would before a freeze. After each move, show that the old address is refused and that the new one can take
  the money out. List what refuses to move, and say for each whether that is a choice of the design.
- **What could change before a deploy.** A transfer in two steps for each role and position that has none. For a
  position that is soulbound on purpose there is nothing to change: an entry point that let its owner name a new
  address would end what soulbound means.
- **How much weight to give it.** Every proposal read keeps the address. Say in the project's documents which
  positions can never move, so that whoever creates one knows.

## Looked at and left out

Each proposal below is harmless for a contract that follows [forkproof.md](forkproof.md), or is covered by another row
of the registry. The condition that makes it harmless is said with each.

### Gas, metering and limits

- **EIP-8311, Increase Calldata Floor Cost to 96** (Draft, created 2026-06-20;
  https://eips.ethereum.org/EIPS/eip-8311; its discussion thread of 2026-06-25 names no fork). Harmless when every
  call's regular gas is above its calldata priced at 96 gas a byte. How to check: [watchlist.md](watchlist.md), W3.
- **EIP-7923, Linear, Page-Based Memory Costing** (Draft, created 2025-03-27; declined for Hegotá in EIP-8081 and for
  Glamsterdam's repricing in EIP-8007). It caps one transaction at 16,384 pages (64 MiB) and halts on an address above
  2^32 - 1. Harmless when the longest call allocates far fewer pages and no instruction names a byte at or above 2^32:
  count both from the debug trace.
- **EIP-7971, Hard Limits for Transient Storage** (Draft, created 2025-06-12; declined for
  Glamsterdam's repricing in EIP-8007). It allows 131,072 distinct transient slots per transaction and makes TLOAD and
  TSTORE cheaper. How to check: [watchlist.md](watchlist.md), W4.
- **EIP-7686, Linear EVM memory limits** (Stagnant, created 2024-04-15; declined for Glamsterdam's
  repricing in EIP-8007). A frame's memory would be capped at its own gas in bytes, and a child call would get
  `gas - max(gas // 64, memory bytes)`. Harmless for a contract that gives no call a fixed gas and whose frames use
  fewer bytes of memory than 1/64 of the gas they hold.
- **EIP-8368 / EIP-8372, the price per state byte (CPSB) recalibrated** (declined for Hegotá, ACDE #251, 2026-12-17).
  They have rows in Hegotá's group. Find the entry point nobody can split that creates the most state, count its state
  bytes, and divide the block's gas limit by them: the result is the price per byte at which that call no longer fits
  a block. Today the price is 1,530 per byte.
- **EIP-8358, Net Gas Metering for Account Changes** (the 2,300 stipend as a floor). [watchlist.md](watchlist.md), W2.
  Harmless for a contract that sets no stipend and gives no call a fixed gas.
- **EIP-8059 (gas units x1000) and EIP-8053 (milli-gas)** (Drafts, both declined for Glamsterdam's
  repricing in EIP-8007). They rescale every gas figure. Harmless when the code reads no gas and holds no gas figure.
- **EIP-8011, Multidimensional Gas Metering** (Draft; declined for Glamsterdam's repricing in
  EIP-8007). It keeps one transaction `gas_limit` and changes only how blocks count gas.
- **EIP-7973 (warm account write metering) and EIP-8057 (inter-block temporal locality discounts)** (Drafts;
  declined for Glamsterdam's repricing in EIP-8007). Both only lower charges. Harmless.
- **A lower contract-size or initcode-size limit.** No proposal was found. Every live text raises the limits: EIP-7954
  is scheduled, EIP-7907 is declined for Hegotá, and EIP-7903 would remove the initcode limit.
- **Further repricing of KECCAK256, code loads, refunds and precompiles.** EIP-7667, EIP-7907, EIP-3298 and EIP-8200
  are already rows of the registry.
- **State tiering (EIP-8188, EIP-8295, EIP-8296).** Already a registry row (Lean Ethereum).

### State, time, identity and the meaning of instructions

- **EIP-7645 (Alias ORIGIN to SENDER; declined for Hegotá, could return):** harmless when no runtime holds ORIGIN.
- **EIP-2488 (Deprecate CALLCODE):** harmless when no runtime holds CALLCODE.
- **EIP-4758, EIP-8246 (SELFDESTRUCT deactivated or its burn removed):** harmless when no runtime holds SELFDESTRUCT
  and no rule needs a dependency to destroy itself.
- **A new instruction assigned to a byte your code executes:** harmless when every instruction of every runtime you
  ship or deploy is an instruction the compiler's target defines. Pin it on the built code.
- **EIP-8488 (versioned opcodes) and a freeze of legacy contracts:** the draft gates new deployments only; no proposal
  that freezes or reprices deployed legacy code was found (the RISC-V discussion keeps existing EVM contracts
  running). A contract that deploys children at run time is the one it reaches ([after-hegota.md](after-hegota.md),
  section 5).
- **Transient storage discarded between frames (EIP-8141):** harmless when every transient mark is cleared before the
  call that wrote it returns, or is read within that call only. Transient storage kept across transactions: no
  proposal found.
- **EIP-8184 (an encrypted mempool's decrypted transactions):** a decrypted transaction executes against the header
  of the block in which its ticket was committed, so it sees the previous block's second,
  never an earlier one.
- **Several blocks with the same second:** live on Base since 2026-11-05 (200 ms blocks, `block.timestamp` stays whole
  seconds, https://docs.base.org/upgrades/denim/200ms-blocks). Harmless for a contract that counts seconds, never
  blocks, and in which two calls in one second are as right as two calls in one block. No proposal for L1 timestamps
  in milliseconds was found.
- **Shorter slots (EIP-8198, EIP-7782):** [after-hegota.md](after-hegota.md), section 3, and
  [watchlist.md](watchlist.md), W1.
- **An address whose code class changes, or whose ECDSA key is disabled in place (EIP-7851, EIP-8298, EIP-8151):** the
  address keeps its records in the contract. Harmless for a contract that authorises by address and assumes nothing
  from the presence or absence of code.
- **The shared caller `0xaa` used outside frame transactions (EIP-8141 pull request #12870):** harmless when it can
  never be an owner, a payee or a role.
- **Account-level expiry ("Compression-based state expiry", 2025-11-13):** a contract's own account is touched by
  every call to it, and the post serves reads of an expired account from an archive. A token whose own account expires
  is that token's exposure: the contract meets it as a token that does not answer, so decide what each entry point
  does then.
- **Existing state in a dearer tier ("Hyper-scaling state", 2026-02-05):** a change of cost only.
- **EIP-7907 (code-size metering of DELEGATECALL):** a gas change, declined for Hegotá (ACDE #251,
  2026-12-17).
- **Reorg depth, finality, FOCIL:** nothing a contract reads.
