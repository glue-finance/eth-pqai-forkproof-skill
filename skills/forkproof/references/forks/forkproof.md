# Fork-proof contracts

**What this file is for:** the rules, the review procedure and the gas habits that keep an immutable contract correct
through the coming Ethereum forks (gas, inner calls that fail, refunds, storage, time, identity, signatures, size).
**Open next:** [forkproof-rules.md](forkproof-rules.md) for any rule at full depth with sketches, or
[forkproof-review.md](forkproof-review.md) to review code against the rules.

This file is the practice. [roadmap.md](roadmap.md) is the reference it rests on: every rule below names the change
behind it and that change's **firmness level** (scheduled, candidate, research direction, speculation: defined in
roadmap.md, which also gives the source and the day it was read). An item declined for one fork can return in a later
one. Levels and dates here are those of the snapshot checked 2026-12-22. Before you rely on a line older than about a
month, run "The refresh procedure" of roadmap.md.

## Contents

1. The principle
2. The default this skill recommends
3. The test of a tolerated failure
4. The fifteen rules
5. The review procedure (short)
6. Gas for the long run (short)
7. Recording where your project stands
8. Reference files

## 1. The principle

**An immutable contract relies only on what every fork on the roadmap keeps. Where the roadmap is not firm, the design
must be right under BOTH readings.**

The reason is that nobody can patch the contract later. A team with an upgradeable proxy can wait for a fork's final
text and adapt. An immutable contract is decided on the day of its deploy, and it then runs under Glamsterdam, Hegotá
and every fork after them. The sources do not agree on the dates of the forks after Glamsterdam
([disagreements.md](disagreements.md)).

The sources agree on one pattern. Core developers decline changes to the MEANING of deployed code (aliasing ORIGIN to
SENDER and deprecating CALLCODE were declined for Hegotá), but they reprice gas knowing that it breaks some deployed
contracts (EIP-8037, scheduled). So assume that your semantics hold and that your costs move, in every fork. It is a
pattern of decisions, not a promise. The scheduled changes that do alter an answer deployed code gets are named in the
rules: what `gasleft()` shows (rule 1), what `tx.origin` returns inside a frame (rule 8), what `ecrecover` returns for
an account with code (rule 9), what SELFDESTRUCT does (rule 10).

Three consequences you apply everywhere:

1. **No number about gas goes into bytecode.** Every gas figure belongs in tests and documents that are measured again
   after each fork.
2. **A "candidate" is designed for, not against.** If a candidate would break your design, change the design now so
   that it is right with and without the candidate.
3. **When the drafts disagree** (the binary tree's header slots, how far `ecrecover` changes), pick the habit that is
   right under every draft, never the one that wins under one.

## 2. The default this skill recommends

**Nothing reads gas, and a call that fails reverts.** It is a recommended default for an immutable contract, not a law
of Ethereum: a design that departs from it can be right, and then says in writing why.

What follows from it:

- **Nothing reads gas.** No `gasleft()`, no `{gas: N}`, no stipend (`transfer`, `send`), no difference of two gas
  readings, no comparison with how much gas is left, no decision taken from it. A call that forwards all the gas uses
  the `GAS` opcode internally (Solidity's default call, or `gas()` as the first argument in assembly). That passes the
  frame's gas on and decides nothing, so the default allows it. What it forbids is a gas NUMBER: a figure, a cap, a
  threshold, a comparison.
- **A failed inner call makes the whole transaction revert.** The caller reads the revert, fixes what it can (more
  gas, another token, another route) and sends again. Nothing was written, so the same call can be made again.
- **To keep a carrier from being blocked, decide BEFORE the call whether to make it.** A carrier is a call that
  carries someone else's step: a harvest that carries a compound, a liquidation that carries a fee transfer. If the
  step must not block the carrier, compute beforehand, from state the contract already holds, whether the step is due
  and able. If not, skip it. If so, make the call strictly. Never make the call and catch its failure afterwards.
- **A place that goes on after a failed call exists only with a written reason for that one place**, and only if it
  passes the test of section 3. "Failures are tolerated here" is not a reason. A reason names the one place, what
  happens on its failure branch, and why each of the three conditions of section 3 holds. Write it in `audit/WHY.md`.

Why the default is right under the roadmap: from Glamsterdam on (EIP-8037, scheduled) a caller cannot tell a child
that ran out of gas from a child that refused, `gasleft()` does not see the state-gas reservoir and can rise, a gas
cap does not bound a callee, and the 1/64 left after a failed child can finish real work. A design that reads gas is
either a guess or wrong after the next repricing ([forkproof-rules.md](forkproof-rules.md), rules 1 and 2;
[glamsterdam.md](glamsterdam.md), sections 3 and 4).

**What an upgradeable contract may do differently, and what that costs.** It can hold a gas figure that somebody
updates. So the two rules of the Ethereum Foundation that need such a figure are open to it: rule D (check before the
call that the callee gets enough gas) and rule E (cap an untrusted callee); both are in glamsterdam.md, section 4. The
costs:

- Somebody must measure the figure again and change it before each fork. When the change comes late, the contract is
  wrong from the fork until the change.
- Whoever may change the figure or the code is a role the users must trust, and that role belongs in the trust
  assumptions of `audit/SECURITY.md`.
- Two things stay out of reach even with an upgrade key. A gas cap does not bound what the callee spends from the
  reservoir (EIP-8037, scheduled), and no threshold tells a starved callee from one that refused: "Raising the
  threshold does not fix this" (ChainSecurity, 2026-10-13).

A contract whose upgrade key will be given up later is immutable from that day. Follow the default from the start.

## 3. The test of a tolerated failure

Use it for every place that goes on after a failed call, and for every proposal to add one.

**The mechanism.** A caller has two ways to make an inner call fail although the callee is correct.

- *The gas of its own transaction.* The inner call gets at most 63/64 of the execution gas the frame holds, and the
  frame keeps the last 64th. So the caller can starve the callee and still land its own transaction whenever the
  callee needs more than about 63 times what the frame still has to do after the call. Under EIP-8037 only the
  EXECUTION part of that remainder counts: state creation after the call can be paid from the reservoir, which comes
  back whole.
- *The state budget of a frame.* In a frame transaction (EIP-8141, scheduled for Hegotá, spec Draft) the signer also
  writes the frame's state-gas budget, and there is no reservoir. An inner call that needs a new slot, an account or
  code halts when the budget is spent, however cheap it is, and the caller of that inner call goes on.

The contract cannot tell that forced failure from the callee's own refusal without reading gas, which the default
forbids. So read every tolerated failure as **"the caller may choose this branch."**

**The three conditions.** A failure branch is acceptable only if all three hold:

1. **It is an outcome the caller could have chosen anyway.** Example: the caller's own payout is credited to a balance
   it withdraws later instead of being pushed to its wallet, when the caller could have asked for the credit.
2. **It stores nothing that later calls trust.** No "this token has no hooks", no "this is how the token burns", no
   "item failed", no zero written where a figure belongs.
3. **It leaves the value where a later call can still do the right thing.** It is parked in a bucket that a
   permissionless retry drains, or kept in a reserve the next harvest spends, or credited to its owner.

**The three classes a review assigns:**

| Class | Meaning | What to do |
| --- | --- | --- |
| **REVERTS** | The failure propagates and the transaction reverts. | Nothing: this is the default. |
| **TOLERATED** | The contract goes on, and all three conditions hold: both outcomes are acceptable. | Keep it only with its written reason, and pin both outcomes with tests. |
| **DECIDES FOR GOOD** | The contract goes on, and a condition fails: the branch stores a learned fact, prices value on a failed read, or turns a delay into a final outcome. | Treat it as a defect: make it REVERT, or move the decision before the call, or let the party the fact belongs to declare it. |

A class is not a permission. A place in class TOLERATED still needs its written reason, and so does a place in class
DECIDES FOR GOOD that the project's owner decides to keep. A new place never inherits the reason of an old one.

## 4. The fifteen rules

Each rule in one paragraph: the rule; why (the change, its level, the date of its source); the smell to grep for; what
to write instead. Full depth and sketches: [forkproof-rules.md](forkproof-rules.md). `INV-n` is the numbering of the
Ethereum Foundation's list of assumptions that Glamsterdam breaks ([glamsterdam.md](glamsterdam.md), section 4).

1. **Gas and child calls.** Forward all gas; read none. *Why:* the state-gas reservoir passes whole to a child, `GAS`
   does not see it, `gasleft()` can rise, and a gas cap no longer bounds a callee (EIP-8037, scheduled); child calls
   given less than all the gas "may well be eventually removed" (speculation); EIP-8200 warns callers that pass a
   fixed gas to a precompile (candidate K*). *Smell:* `gasleft`, `{gas:`, `gas:`, `.transfer(`, `.send(`, a gas
   constant, `gas()` combined with arithmetic. *Instead:* a plain call that forwards everything, and a structure that
   does not need a cap.
2. **Failed calls and try/catch.** A failed inner call reverts the whole transaction. *Why:* INV-1, INV-3 and INV-6 of
   the eight assumptions Glamsterdam breaks (scheduled), and rules A and C of the Foundation's guide to failed calls;
   an immutable contract cannot use rules D and E, which need a gas figure someone can update. *Smell:* `try`,
   `catch`, `(bool ok, ) =` followed by code that runs when `!ok`, a `try*` helper that returns a default. *Instead:*
   propagate; decide before the call; a tolerated place only with its written reason and the test of section 3.
3. **Learned facts versus declared facts.** Never store a fact learned from a call that may fail. *Why:* the caller
   can force the failure (section 3), so a stored "answer" is the caller's choice, kept for every later user. *Smell:*
   a probe (`supportsInterface`, a feature flag, "does it have a `burn`") whose result is written to storage, a
   "learned" or "known" enum. *Instead:* the party the fact belongs to DECLARES it by its own call, or as an argument
   it signs with its own transaction; or the contract asks strictly each time it needs the fact.
4. **Reads of a token that fail.** Never take a failed read as zero where value is priced. *Why:* a failed
   `totalSupply` or `balanceOf` read as zero prices a share on a wrong base, and the caller may force the failure
   (rule 3's mechanism). *Smell:* `tryBalanceOf`, `tryTotalSupply`, `try ... returns ... catch { return 0; }`, a
   `staticcall` whose `ok == false` yields 0, on a path that moves value. *Instead:* a strict read that reverts the
   call; reads with a default in views only.
5. **Refunds.** A refund is never a reason for a design. Clear records for correctness only. *Why:* EIP-3298 would
   remove the 11,616 clear refund (declined for Hegotá on ACDE #251, 2026-12-17; a later fork can take it); EIP-7778
   keeps refunds out of block capacity (scheduled); a slot set from zero and cleared in the same transaction refills
   its state gas at once (EIP-8037, scheduled), which is what breaks INV-2. *Smell:* "for the refund" in a comment or
   a rule, a storage lock set and reset in one call. *Instead:* clear a dead record because a later read must not
   trust it; keep locks in transient storage.
6. **Locks and marks in transient storage.** A mark meant to last one call must be right when the same transaction
   calls the contract again. *Why:* several calls of the contract, one after the other in one transaction, are already
   possible from any batching wallet, and EIP-8141 frames (scheduled for Hegotá, spec Draft) make them routine; the
   spec's Draft discards transient storage between frames and a Draft can change, so a mark must be right under both
   readings. *Smell:* a `tstore` with no matching clear at exit; a mark read as "set means done in this
   call". *Instead:* clear every mark at the exit of the call that set it, or key it to something that is right for
   the whole transaction (the second, the block), and test two calls with a third party's action between them in one
   transaction.
7. **Time.** Measure in seconds from `block.timestamp`, never in a block or slot count. *Why:* quick slots (EIP-8198,
   12 s to 10 s, candidate K*), further cuts (candidate, a bar from L*, no values), `block.timestamp` "unaffected" and
   in whole seconds (EIP-8198); the 8,191-entry history windows shrink in hours. *Smell:* `block.number`, SLOTNUM,
   `12` or `* 12` near time, "per block" limits, a timestamp narrowed to 32 bits. *Instead:* seconds; rate limits per
   second or per observation; clocks wide enough, or wrapped with modular arithmetic that never reverts on an exit
   path.
8. **Identity.** Authorise by `msg.sender` only. *Why:* `msg.sender == tx.origin` already fails as a test for "a
   person" (EIP-7702, live: an account with a key can run code); under EIP-8141 (scheduled for Hegotá, spec Draft) `tx.origin`
   is the frame's caller (it can be `0xaa` or a contract), and a DEFAULT frame calls with `msg.sender = 0xaa`, an
   address anyone can call as; EIP-7702 (live) and EIP-7851 (scheduled for Hegotá on ACDE #251, 2026-12-17) change
   what code an address has. *Smell:* `tx.origin`, `extcodesize` or `code.length == 0` used to mean "a person's
   account" or "a token", `msg.sender == tx.origin`. *Instead:* `msg.sender`; treat a caller address everybody can act
   as (`0xaa`) as an explicit decision (refuse it as an owner, a payee and a role, or document that you do not).
9. **Signatures.** Prefer no signature: authorise by `msg.sender`. *Why:* a stateful `ecrecover` (EIP-8151, scheduled
   for Hegotá on ACDE #251, 2026-12-17; two other EIPs propose another shape) returns empty output for a signer whose
   account holds code other than an EIP-7702 delegation, and costs 5,900 when the account is cold; post-quantum
   accounts arrive through frames. *Smell:* `ecrecover`, `permit`, `staticcall(3000`, an unchecked empty
   return. *Instead:* `msg.sender`; if a signature is unavoidable, empty output is a failure, no fixed gas, ERC-1271
   for contracts, never "a signature is permanent consent".
10. **The contract's own native balance.** Never assert it, and never compute a value from it. *Why:* anyone can add
    native coin without running the contract's code (SELFDESTRUCT and coinbase today; PAY, declined for Hegotá on
    ACDE #251, 2026-12-17, would make it routine). *Smell:* `address(this).balance` in a `require`, an `==`, or a
    payout amount. *Instead:* book what you pulled (`msg.value`, a measured settlement); treat the balance as at least
    the books.
11. **Storage layout.** Pack hot fields into a word the flow already writes; one struct per id; no new slot on a hot
    path without a measured reason. *Why:* a new slot is 97,920 state gas and a first write 10,000 (scheduled); under
    any binary tree draft the consecutive slots of one struct share a group (candidate J*), but the drafts disagree on
    which literal slots sit with the account. *Smell:* parallel mappings keyed by the same id; a hot flag in its own
    slot; storage at literal low slots "for the tree". *Instead:* the habits of [gas-long-run.md](gas-long-run.md)
    that are right under both drafts.
12. **Deploy size and deploy cost.** Check every runtime's state gas, `(len + 120) * 1,530` [derived, EIP-8037],
    against the target chain's block gas limit, and keep a margin: the deploy transaction's WHOLE gas limit, its
    regular gas included, must fit what the block has left (EIP-8037). *Why:* EIP-7954 (scheduled) allows 65,536-byte
    runtimes, but a full-size runtime needs about 100.5M state gas [derived] and the block must hold it; validators
    set the limit offchain and may lower it (EIP-8198 expects 5/6 before quick slots); `CPSB`, the price of a state
    byte, may be recalibrated (EIP-8368, declined for Hegotá; a draft a later fork can take). *Smell:* a size gate
    without a deploy-gas check. *Instead:* the deploy cost printed beside the size, checked against each chain at
    deploy time.
13. **Precompiles and opcodes whose price or existence may move.** Call them with all the gas and never depend on
    their price. *Why:* EIP-8200 turns three precompiles into EVM code (candidate K*); EIP-7667 proposes a KECCAK256
    ten times dearer (research direction); EIP-7709 changes BLOCKHASH's cost (declined for Hegotá; a draft); what
    happens to `0x0a` after hash-based blobs is a GAP. *Smell:* a fixed gas to a precompile; a design that is only
    affordable at today's hash price. *Instead:* all the gas, and a design whose correctness does not depend on cost.
14. **Proofs of state, block hashes and blob formats.** Never verify inside the contract a format the roadmap
    replaces. *Why:* the binary tree breaks MPT proofs in the EVM (candidate J*); SSZ receipts and blocks (candidate
    J*); type-3 blobs invalid at I*, blob transactions removed at K* (candidates). *Smell:* RLP decoding, MPT proof
    verification, `blockhash` lookbacks counted in blocks, `BLOBHASH`, `0x0a`. *Instead:* keep such verification out
    of an immutable core, behind a replaceable component, or out of scope.
15. **Children a contract deploys, and addresses it predicts.** A contract that deploys a child from bytecode it
    carries, or computes an address of ANOTHER chain from that bytecode, depends on that bytecode staying deployable
    and staying the same everywhere. *Why:* the CREATE2 formula and Keccak are kept by every text read (EIP-8297 is
    "invisible to the EVM"; the post-quantum roadmap changes signatures), but EIP-8488 (a gas repricing draft with no
    fork, research direction) would refuse, after its activation, any deployment whose stored code holds a repriced
    legacy opcode (storage, calls, creates) or `GAS`, by any creation path, and a later build of the same project on a
    new chain carries other bytecode. *Smell:* `new X{salt: ...}`, a clone, a data contract written with `create`,
    `type(X).creationCode` inside a hash, an address of another chain computed from this build's code. *Instead:* say
    which features stop if the child can no longer be deployed, and make sure nothing already deployed depends on a
    new deploy; freeze the child's creation code and its salt formulas across builds and pin their hash with a test;
    let the party the address belongs to check it on the chain it is used on.

## 5. The review procedure (short)

Full procedure, tables and test shapes: [forkproof-review.md](forkproof-review.md).

1. **Grep** the smells of every rule above over the shipped source (the commands are in the procedure file).
2. **Fill one row per inner call whose failure does not propagate**: the site; what is called; what the contract does
   on failure; whether the caller can force the failure by its gas; what is left and who can do the right thing later;
   the class (REVERTS, TOLERATED, DECIDES FOR GOOD).
3. **Prove each row with a test**: a caller that caps the gas of its own frame, a sweep of caps, a control at ample
   gas in the same test body. Write the guarantee about the OUTCOME, so that it holds whichever fix is chosen.
4. **Say what the local engine cannot show.** Measure on an engine that runs the fork's own rules. By default such a
   run has no state-gas reservoir above the 2^24 cap, because the engine enforces the cap only under a flag that the
   creation of large test contracts does not survive. Compare local figures with 2^24 on their regular gas, argue the
   reservoir from EIP-8037, and measure the cases that need it as real transactions on a local fork of a chain that
   runs the fork's rules.
5. **Report**: the table, the rules kept, the rows by class, what was searched, what was argued and not measured.

## 6. Gas for the long run (short)

Full text: [gas-long-run.md](gas-long-run.md).

- Optimise only for what is **scheduled**: state creation (97,920 per new slot), first writes (10,000), cold access
  (3,000 for an account), the calldata floor (64 per byte). Everything below "scheduled" is a habit that costs nothing
  today, never a trade that costs something today for a candidate's sake.
- Habits right under every reading: pack into words the flow already writes; one struct per id; transient storage for
  per-transaction state; forward all gas; keep hot code in one contract and cold code behind linked libraries.
- **Measure, never estimate**: a figure to decide on comes from the real entry points of a built contract, sent as a
  transaction of its own to an engine that runs the fork's own rules and read back from it, and is measured again
  after each fork ([../testing/gas-and-size.md](../testing/gas-and-size.md)).

## 7. Recording where your project stands

A review is worth keeping only if the next one can start from it. Keep one file in the project,
`audit/FORK-EXPOSURE.md`, which `init.py` writes; filled rows are in
[../working/filled-documents.md](../working/filled-documents.md#fork-exposuremd). It holds:

- where the project stands on each of the fifteen rules, with the test that pins it;
- every place that goes on after a failed call, with its class and its reason;
- the weak points, each with one state line the review app reads;
- the exposures that are not opcodes: the deploy cost against the block gas limit, a caller address everybody can act
  as, several entry points in one transaction, the children the contract deploys.

Update it in the same change as the code: a new inner call whose failure does not propagate is a new row, and a new
transient mark, a new slot on a hot path or a new child is a line of its rule. Read it again when a fork's scope is
drawn, when a roadmap refresh changes a level it cites, and on the day of a deploy. An exposure that breaks a promise
of the project is a finding: record it as [../audit/findings.md](../audit/findings.md) says.

## 8. Reference files

| Open | When you are about to |
| --- | --- |
| [forkproof-rules.md](forkproof-rules.md) | apply or explain any rule at full depth, with correct and incorrect sketches |
| [forkproof-review.md](forkproof-review.md) | audit a codebase against the rules: greps, the table, the tests, the report |
| [gas-long-run.md](gas-long-run.md) | choose between two designs on gas, or decide what to optimise |
| [roadmap.md](roadmap.md) | check a level, a date, or whether a line is still current |
| [../testing/fork-layer.md](../testing/fork-layer.md) | write the project's tests per change of Ethereum |
| [../testing/templates.md](../testing/templates.md) | copy a test skeleton |
| [../audit/findings.md](../audit/findings.md) | record a defect the review found |
