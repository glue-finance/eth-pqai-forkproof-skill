# Gas for the long run

**What this file is for:** where gas is going, by firmness level, and the design habits that are cheap under every
reading of the roadmap.
**Open next:** [../testing/gas-and-size.md](../testing/gas-and-size.md) to measure a figure, or
[forkproof-rules.md](forkproof-rules.md) for the correctness rules beside these habits.

Checked 2026-12-22. Figures are from the EIPs' texts (Glamsterdam: scheduled, Last Call, not Final); "derived" marks
arithmetic on them. Detail: [glamsterdam.md](glamsterdam.md), section 2, and [after-hegota.md](after-hegota.md),
sections 4 and 5. "Was" compares with the prices before Glamsterdam.

## Contents

1. Where gas is going, by level
2. State creation and the first write of a slot
3. Cold and warm access, linked libraries
4. Calldata and access lists
5. Code size and code-chunk access
6. Sub-frames and events
7. Measure, never estimate
8. What not to optimise for

## 1. Where gas is going, by level

| Level | Change | Direction for a contract |
| --- | --- | --- |
| scheduled (Glamsterdam) | EIP-8037: new slot 97,920 state gas; new account 183,600; code 1,530 per byte | Creating state is the dominant cost of a call. |
| scheduled (Glamsterdam) | EIP-8038: first write 10,000 (plus the access); cold account 3,000; clear refund 11,616 | A word written once per call costs about 3.5 times what it did when the slot is warm (10,100 against 2,900) and 2.4 times when it is cold (12,100 against 5,000). |
| scheduled (Glamsterdam) | EIP-7976: calldata floor 64 per byte; EIP-7981: access lists +1,280 per address, +2,048 per key | Calldata-heavy and access-list-heavy transactions cost more. |
| scheduled (Hegotá, spec Draft) | EIP-8141: each frame carries its own state-gas budget, with no reservoir | A sender attaches the HIGHEST state gas a call owes at any moment, not the amount billed at its end. |
| declined for Hegotá (ACDE #251, 2026-12-17), a draft | EIP-3298: no clear refund, no 1/5 cap | Clearing becomes a pure cost (still right for correctness). |
| declined for Hegotá, a draft | EIP-8368 and EIP-8372: `CPSB`, the price of a state byte, recalibrated on mainnet data (both texts give it as TBD) | Every state-gas figure may move. |
| declined for Hegotá, a draft | EIP-7907: code-size metering (2,100 for a cold load, plus 2 gas per 32-byte word above 24,576 bytes) | Every call into a contract above 24 KB pays it once per transaction. |
| candidate (J*) | EIP-8297: the binary tree ("This EIP does not change the gas schedule") | No price change by itself; a later access-gas EIP could price by stem. |
| candidate (K*) | EIP-7999: separate base fees; legacy transactions lose their calldata gas from `gas_limit` | Less execution gas for the same limit on large calldata. |
| candidate (K*) | EIP-8200: three precompiles become EVM code | Their cost follows opcode prices. |
| research direction | EIP-4762-style stem and chunk pricing; EIP-7667, KECCAK256 ten times dearer; schedules by proving cost | Hashing and scattered access may get dearer. |
| speculation | Removal of child calls whose caller caps their gas | Isolation by a gas cap disappears. |

## 2. State creation and the first write of a slot

- A new slot: 97,920 state gas + 10,000 first write + 2,100 cold access = about 110,020 when no reservoir covers it
  (the figure of the Ethereum Foundation's repository and of ChainSecurity). A sender attaches state gas above 2^24 as
  the reservoir; once the reservoir is empty, creation is paid from execution gas.
- An existing slot written once in a call: 10,100 warm, 12,100 cold (was 2,900 and 5,000).
- **A payment can create a slot in somebody else's contract, and your caller pays for it.** A token transfer to an
  address that holds none of that token writes a new balance slot in the token: 97,920 state gas under EIP-8037, on
  top of your own call. A withdrawal, a claim or a liquidation that pays a fresh address is the common case, so price
  each paying entry point twice: to a payee that already holds the token, and to one that does not. The larger figure
  is the one a user's gas limit and a keeper's payment must cover.
- **A payment to whoever presses a step is sized by what the step is worth, never by a gas figure in the code.** A
  bounty written as a number of tokens, or computed from a gas cost somebody measured once, is repriced by the next
  fork while the contract stays as it is: after Glamsterdam the same press can cost several times more gas. Pay a
  share of the value the step moves, or let whoever funds the step set the amount, and check in a test that the
  payment still covers the measured cost under the next fork's rules.

**Habits that are cheap under every reading:**

- Pack new per-user state into a word the flow already writes, and prefer one struct per id over parallel mappings.
- Never create a slot to hold a flag that lives one transaction: use transient storage, which EIP-8038 does not
  reprice.
- Write a word only when its value changes. A word that several fields share on a hot path is read with one `sload`,
  its fields cut at the compiler's own bit positions, and written back with one `sstore` only when it differs. If you
  do this in assembly, a test pins the packing against the compiler's.
- **Copy one word of an outside answer.** When a contract reads one word from another (`balanceOf`, `totalSupply`), it
  checks `returndatasize() >= 32` and copies that word into the scratch space, never the whole answer into memory. The
  gas of a long answer is then the callee's, not a quadratic memory charge of the caller's.
- **Narrow a field through a checked cast with a named error, and never on an exit path.** On an exit path saturate or
  widen instead: a revert there traps value.

**Clearing a dead record** is decided by who keeps paying for it, never by its refund:

| The dead record | What to do | Why |
| --- | --- | --- |
| Other people's later calls would keep reading or writing it (a closed entry in a list every settlement walks, a counter a hot path updates for a pool that stopped earning) | The call that ends it deletes it, or takes it out of their path. A reference count on a shared record lets the last user delete it. | Strangers would pay for it on every call. |
| A later read could still reach it and trust it | Delete it. | Correctness, whatever the price. |
| No entry point and no read can reach it again (its head is gone and its id is never reused) | Leave it as written. | The closing call pays nothing for it, and nobody else does. |

A clear gives a refund today (4,800, within the cap of one fifth of the gas used), a larger one under Glamsterdam's
prices (11,616, EIP-8038, scheduled), and none if a fork takes EIP-3298 (declined for Hegotá, still a draft). No gas
budget counts it, and no comment or rule gives it as a reason. A slot that was zero at the start of the transaction
and is cleared in it refills its 97,920 at once (EIP-8037). That breaks an assumption old code makes, "deleting a
value set earlier in the same transaction gives no gas back until the end" (the row INV-2 of
[glamsterdam.md](glamsterdam.md), section 4), and it is why a lock kept in ordinary storage around an external call
is a hazard.

**Measured: what an exit and a return cost.** The larger refund does not make an exit cheaper. The same EIP raises
the price of every slot the exit changes, and a user who comes back pays to create again every word the exit
cleared. The figures below are the engine's, for the smallest contract that has each shape
(`assets/probe/src/Shapes.sol`), each call sent as a transaction of its own, on forge 1.10.1 with solc 0.8.35 and
0.8.39 (the same figures), measured 2026-12-24. "Paid" is regular gas plus state gas less the refund, in gas units.
A real contract does more work in each call, so its figures are higher; the differences between the rows are what
carries over.

| The call | Paid under Glamsterdam's rules | Of which state gas |
| --- | --- | --- |
| Exit: a record of one word, cleared | 57,111 | 0 |
| Exit: a record of three words, all three cleared | 74,331 | 0 |
| Exit: a record of three words, only the amount set to zero | 57,089 | 0 |
| Exit: one word cleared, paid to a wallet that holds none of the token | 155,031 | 97,920 |
| Staking again after the exit that cleared three words | 387,552 | 293,760 |
| Staking again after the exit that set only the amount to zero | 181,712 | 97,920 |
| One step under a lock in transient storage | 27,824 | 0 |
| The same step under a lock in ordinary storage | 31,861 | 0 |

What the table says:

- An exit that clears one word pays 57,111 after its refund and uses 68,727 before it (the same run). The second
  figure is what it costs if a later fork removes the refund. An exit must be affordable at that figure.
- Clearing two more words for their refund costs more than it returns (74,331 against 57,089): the cap of one fifth of
  the gas used takes a part of the refund.
- The user who comes back pays for every cleared word again: 387,552 after a full clear against 181,712 after
  setting the amount to zero. Set to zero on exit the word a later call must not trust (the amount, always: that is
  what stops a second withdrawal). Leave a word in place only when no call reads it after the exit and a new stake
  overwrites it.
- The largest single cost of an exit is not the contract's own: paying a wallet that holds none of the token creates
  a slot in the token (the fourth row).

To measure another shape, or to check these figures on another version of forge, copy `assets/probe/` to a temporary
folder and run it (its `README.md` holds the two commands).

## 3. Cold and warm access, linked libraries

- Cold account 3,000 (was 2,600); warm 100; cold SLOAD 2,100 (unchanged). DELEGATECALL to a library: 3,000 the first
  time the library's address is touched in a transaction, 100 after.
- **Linked libraries** therefore add at most 3,000 per library per transaction in access [derived from EIP-8038]: four
  libraries touched in one transaction add at most 12,000, against about 10,100 for one first write. ABI encoding and
  memory around the call are not repriced. Under EIP-4762-style chunk pricing (research direction) a library's code is
  charged only when it is called, which favours keeping cold code behind libraries. A library is a separate code hash
  and is deduplicated only if others share the same bytecode.
- No public benchmark compared one large contract against linked libraries under Glamsterdam pricing (GAP): measure it
  (section 7).

## 4. Calldata and access lists

- Calldata floor: 64 gas per byte, zero or not (EIP-7976). The standard price of 4 or 16 per byte is unchanged. A
  transaction pays the larger of the two.
- Access lists: +1,280 per address and +2,048 per key on top of EIP-2930's charge (EIP-7981). An access list no longer
  lowers the intrinsic charge for the recipient (EIP-2780).
- Under EIP-7999 (candidate K*) a legacy transaction's calldata gas is subtracted from its `gas_limit`.
- Habit: entry points that take compact arguments (ids, not structs repeated per call) cost less under every reading.

## 5. Code size and code-chunk access

- **Deploy:** 1,530 state gas per byte plus `6 * ceil(len / 32)` execution gas; `(len + 120) * 1,530` at a fresh
  address [derived]. A full 65,536-byte runtime: about 100.5M state gas [derived]. Check the deploy transaction's
  whole gas limit against each chain's block gas limit ([forkproof-rules.md](forkproof-rules.md), rule 12).
- **Run time:** no scheduled EIP charges size. EIP-7907 (declined for Hegotá; a draft) would meter code loading: 2,100
  plus 2 gas per 32-byte word above 24,576 bytes, once per transaction for each contract whose code is loaded cold
  (its own table still writes EIP-2929's 2,600 for the account beside it). A 65,536-byte runtime would add 2,100 +
  2,560 [derived].
- **By chunk:** under EIP-4762-style pricing (research direction), 200 per 31-byte chunk executed and 1,900 per stem
  first touched; a jump charges its destination chunk. Solidity does not let an author order code. Keeping hot code in
  one contract and cold code behind libraries is the habit that helps without hand-tuning. Never hand-tune to 31-byte
  boundaries.
- Identical bytecode is stored once in EIP-8297's tree, but EIP-8037 charges duplicate bytes like new ones.

## 6. Sub-frames and events

- A call of a contract to itself (a sub-frame) costs a warm call (100) plus ABI encoding and memory. It keeps a
  carrier alive only if its failure branch passes the test of a tolerated failure ([forkproof.md](forkproof.md),
  section 3). Under the default of this skill a sub-frame exists to isolate, not to tolerate: prefer deciding before
  the call.
- Events (LOG) are not repriced by EIP-8037 or EIP-8038. EIP-7708 (scheduled) adds a LOG3 on every non-zero ETH move,
  emitted by Ethereum's protocol and not charged to the contract's own logs.

## 7. Measure, never estimate

- **Measure the real call.** A bench of "added work" is a lower bound: it misses the structure around the work. A
  figure to decide on comes from the real entry points of a built contract, in the heaviest allowed shape, sent as a
  transaction of its own to an engine that runs the fork's own rules (Foundry with `hardfork = "amsterdam"`), and read
  back from that engine: its regular gas, its state gas and its refund, nothing priced by hand.
- **Check the meter.** A control compares the meter with the same call sent directly, to the unit, and compares pairs
  of calls that differ by one priced thing with the EIPs' constants.
- **Until such a figure exists, write "not known yet".**
- **With no project, measure in the probe.** A question about a shape ("is a transient lock cheaper", "what does
  this exit cost after the fork") is answered by a measurement too. `assets/probe/` is a Foundry project that needs
  no library: copy it to a temporary folder, put the shape in `src/Shapes.sol`, price it in `test/Probe.t.sol`, and
  run it under Glamsterdam's rules. Say in the answer that the figure is the probe's, not the user's contract's.
- **An estimate built from deltas carries the bias of each delta.** EIP-8038 raises a warm changed slot from 2,900 to
  10,100 (+7,200) and a cold one from 5,000 to 12,100 (+7,100): one delta of +7,200 for every changed slot overstates
  each cold one by 100. If you must estimate, derive each delta from the EIP's own constants in both the warm and the
  cold case, say on which side a single delta errs, and pin the constants against the EIP in a test.
- **Re-measure after each fork.** Every gas figure lives in tests and documents, never in bytecode. When a constant of
  a scheduled EIP changes before Final, run the ledger again.
- **Say which engine produced a figure** ([forkproof-review.md](forkproof-review.md), section 5). Even an engine that
  runs the fork's rules shows no state-gas reservoir in a run that does not enforce the 2^24 cap: a call sent with a
  gas limit then pays its state gas out of that limit. Measure what needs a reservoir as real transactions on a local
  fork of a chain that runs the fork's rules, and compare a local figure with 2^24 on its regular gas only.
- **Measure a loop at two lengths**, like for like, before and after a change. A cost added per iteration hides in the
  short call a ledger usually prices (it can even show a fall) and shows only on the long one. The difference of the
  two lengths gives the cost per iteration, apart from the call's fixed part.

**Three costs the source code does not show:**

- *A read inside a helper.* A storage array's length, or a packed word, read again inside a small helper called once
  per iteration is paid once per iteration: the compiler reuses a storage read only inside the body that made it. Keep
  the reads of a hot loop in the loop's own body.
- *The place of a function in the dispatcher.* A contract compiled through the IR pipeline finds the function called
  by comparing the call's selector with each of its own selectors in ascending order, 22 gas a comparison (read in a
  runtime's first bytes: `DUP1 PUSH4 EQ PUSH2 JUMPI` per function; solc 0.8.39. Read your own runtime's first bytes
  before you rely on it with another version or pipeline). A function's cost then includes 22 gas for every function
  whose selector is smaller than its own, on every entry, and an entry point that is entered twice in one transaction
  pays it twice. A changed signature has a new selector, so every function sorted between the old position and the new
  one moves by one place. After such a change, compare the selector positions before and after it, and expect rows of
  the ledger that the change does not touch to move in steps of 22.
- *One function with too many live variables is paid for by every call of the contract.* When a function's variables
  do not fit the stack, the compiler moves them into memory it reserves at the start of every call (the runtime's
  first instruction sets the free-memory pointer above that reserve), and each reserved word costs about 3 gas on
  every entry that touches memory. After adding a parameter to a function that already takes several calldata arrays,
  read that pointer in the runtime before and after. A function that builds one record per item from several arrays
  keeps fewer values alive when the fields every item shares are written once into one memory record before the loop.

## 8. What not to optimise for

- **Anything below "scheduled".** Do not pay gas today for a candidate's sake: no storage at literal low slots for a
  tree, no code laid out to 31-byte chunks, no hash choice for a tree hash that is "not final", no reliance on SLOTNUM
  or on other new opcodes that a deployed contract cannot use.
- **Refunds.** Never a reason for a design.
- **A gas cap.** Never an optimisation: it is a correctness hazard ([forkproof-rules.md](forkproof-rules.md), rule 1).
- **A per-block anything.** Blocks get shorter; seconds do not.
