# Glamsterdam (Gloas + Amsterdam)

**What this file is for:** every change of the Glamsterdam fork that a deployed contract can observe, with its
constants and formulas, how a child call gets gas and gives it back, the assumptions the fork breaks, what a deploy
needs, and the schedule.
**Open next:** [forkproof.md](forkproof.md) for the code rules these facts lead to, [hegota.md](hegota.md) for the
next fork, and [test-matrix.md](test-matrix.md) to run a change in a test.

**Checked 2026-12-22.** The fork is live on Sepolia and Hoodi and set for Ethereum mainnet on 2027-01-26 (section 7).
**Tag convention:** every line in this file is *[scheduled; the EIP's own page]* unless it carries its own tag in
brackets. "Scheduled" here means listed SFI in the meta EIP-7773. Each listed EIP reads **Last Call** and none is
**Final** (EIP-7773's own last call ends 2026-12-31), so a constant below can still change before mainnet. ACDC #192
(2026-11-26): "EL teams agreed to ship EIP-8037 as-is, with no spec changes" (call notes). URLs:
[sources.md](sources.md).

## Contents

1. The EIPs of the fork
2. The repricing: constants and formulas
3. How a child call gets gas, and what it gives back
4. The eight assumptions Glamsterdam breaks, and the five ways to handle a failed call
5. Contract size and deploy cost
6. The other changes a contract can observe
7. Schedule
8. Gaps

## 1. The EIPs of the fork

EIP-7773 lists 20 EIPs as Scheduled for Inclusion and has no "Considered" or "Declined" section, so as far as the meta
EIP shows, the list is the fork.

| EIP | Title | A deployed contract sees it? |
| --- | --- | --- |
| 2780 | Resource-based intrinsic transaction gas | Transaction cost only |
| 7495 | SSZ ProgressiveContainer | No |
| 7688 | Forward-compatible consensus data structures | No |
| 7708 | ETH transfers emit a log | Indexers |
| 7732 | Enshrined proposer-builder separation (ePBS) | Timing only |
| 7778 | Block gas accounting without refunds | Block capacity only |
| 7843 | SLOTNUM opcode | New opcode, new code only |
| 7916 | SSZ ProgressiveList | No |
| 7928 | Block-level access lists | No: the block carries the accounts and slots it touched, and no instruction reads that list |
| 7954 | Increase maximum contract size | Deployment |
| 7976 | Increase calldata floor cost | Calldata-heavy transactions |
| 7981 | Increase access list cost | Transaction cost only |
| 7997 | Deterministic factory contract | CREATE2 deploys |
| 8024 | Backward-compatible SWAPN, DUPN, EXCHANGE | New code only |
| 8037 | State creation gas cost increase | Yes: every slot creation, deploy, `gasleft()`, child call |
| 8038 | State-access gas cost update | Yes: every write and every cold access |
| 8045 | Exclude slashed validators from proposing | No |
| 8061 | Increase exit and consolidation churn | No |
| 8246 | Remove SELFDESTRUCT burn | Contracts that self-destruct |
| 8282 | Builder execution requests | No: predeploys for builder requests, which a contract need not call |

Not in the fork: EIP-8011 (multidimensional gas), EIP-7907 (metered code loading). EIP-7904 (compute gas analysis)
and EIP-8261 (gas limit schedule) are listed as Informational only. EIP-8560 (scheduled on ACDC #194, 2026-12-22;
Draft of 2026-12-16) switches attester slashings off on the beacon chain from this fork's epoch until the fork after
Hegotá; no contract sees it.

## 2. The repricing: constants and formulas

### EIP-8037: state creation gas (created 2025-10-01)

| Constant | Value |
| --- | --- |
| `CPSB` (cost per state byte) | 1,530 |
| New storage slot (`64 * CPSB`) | 97,920 state gas (was 20,000) |
| New account (`120 * CPSB`) | 183,600 state gas (was 25,000) |
| EIP-7702 authorization base (`23 * CPSB`) | 35,190 (was 12,500) |
| Code deposit | 1,530 per byte (was 200), plus `6 * ceil(len / 32)` execution gas |
| CREATE / CREATE2 to an address with no code | `(120 + L) * CPSB`, charged in the creating frame before the 63/64 split |
| `TX_MAX_GAS_LIMIT` (EIP-7825, execution gas only) | 16,777,216 (2^24) |
| `TX_MAX_TOTAL_GAS_LIMIT` | 2^32 - 1 |

`CPSB` is derived in the EIP from a target of 120 GiB of state growth per year at a reference gas limit of 150M with
half of it state gas. If that limit or target changes, `CPSB` can change (EIP-8368 and EIP-8372 would recalibrate it;
both are declined for Hegotá and can return, [hegota.md](hegota.md), section 6).

**The reservoir.** `evm_gas = tx.gas - intrinsic_gas`; `gas_left = min(TX_MAX_GAS_LIMIT - intrinsic_gas, evm_gas)`;
`state_gas_reservoir = evm_gas - gas_left`. Execution gas is paid from `gas_left` only. State gas is paid from the
reservoir first, then from `gas_left` (tracked per frame as `state_gas_from_gas_left`). A sender who wants more than
2^24 of total gas attaches it as the reservoir.

**SSTORE and state gas.** A write from zero to non-zero on a slot that was zero at the start of the transaction is
charged 97,920 state gas. Clearing that slot back to zero in the same transaction refills the 97,920 at once, inside
the frame. No other transition adjusts state gas: clearing a slot whose original value was non-zero brings no state
gas back. State-gas refills "are not refunds".

**Block accounting.** The header's `gas_used = max(block_execution_gas_used, block_state_gas_used)` must not exceed
the block's gas limit. A transaction is included only if `tx.gas <= state_gas_available` and
`min(TX_MAX_GAS_LIMIT, tx.gas) <= execution_gas_available`.

### EIP-8038: state access (created 2025-10-03, requires 8037)

| Constant | Old | New |
| --- | --- | --- |
| Cold account access | 2,600 | 3,000 |
| Cold SLOAD | 2,100 | 2,100 |
| Warm access | 100 | 100 |
| `STORAGE_WRITE` (first change of a slot) | about 2,800 | 10,000 |
| `ACCOUNT_WRITE` | about 6,700 | 9,000 |
| `CREATE_ACCESS` | about 7,000 | 12,000 |
| Storage clear refund | 4,800 | 11,616 |
| Access list, per storage key / per address | 1,900 / 2,400 | 2,000 / 2,900 |

SSTORE execution gas: cold no change 2,100; warm no change 100; cold first change 12,100; warm first change 10,100;
cold clear 12,100 with the 11,616 refund. Writing a slot back to its original value refunds `STORAGE_WRITE`. Refunds
stay capped at 20% of the gas used. `CALL` with value: 9,000 + the 2,300 stipend = 11,300; the stipend stays 2,300.
DELEGATECALL / STATICCALL / BALANCE / EXTCODEHASH: 3,000 cold, 100 warm. EXTCODESIZE / EXTCODECOPY: 3,100 cold, 200
warm [derived from the rule]. No code-loading cost is defined. TLOAD / TSTORE, KECCAK256, LOG
and memory are not listed, so not repriced.

A fresh-slot write that cost 22,100 under Osaka can need **110,020 execution gas** when no reservoir covers it:
2,100 + 10,000 + 97,920 [ChainSecurity, 2026-10-13; the same figure in the EF repository].

### The other gas EIPs

- **EIP-7778.** "When calculating gas for block gas limit enforcement, refunds are not subtracted." Users still get
  their refunds: a transaction pays `max(tx_gas_used - refund, calldata_floor)`.
- **EIP-2780.** Intrinsic gas = 12,000 base + recipient term (0 self-transfer; 12,000 create; else 3,000) + 6,000 when
  value is sent + 7,816 per 7702 authorization. A zero-value call costs 15,000; value to an existing EOA 21,000.
- **EIP-7976.** Calldata floor 64 gas per byte, zero or not (`TOTAL_COST_FLOOR_PER_TOKEN = 16`, 4 tokens per byte).
- **EIP-7981.** Access lists add 64 gas per byte: 1,280 per address, 2,048 per storage key, outside the floor. The
  EIP's rationale and its formula disagree on whether access-list tokens count in the floor.

## 3. How a child call gets gas, and what it gives back

The EIP's words: "`state_gas_reservoir` is passed to a child frame in full: the 63/64 rule applies to `gas_left`
only." The parent keeps none of the reservoir while the child runs.

| Event | What the parent gets back |
| --- | --- |
| Child succeeds | Its unused `gas_left` and its `state_gas_from_gas_left` merge into the parent; the parent moves `min(reservoir, state_gas_from_gas_left)` back into `gas_left`. A refill inside the child can leave the reservoir larger than when passed in. |
| Child REVERTs | The state gas it used is undone (`state_gas_reservoir = baseline`); its remaining `gas_left` goes back to the parent, INCLUDING the state gas it had drawn from `gas_left`. A parent can get back more than under Osaka. |
| Child halts exceptionally (out of gas, invalid opcode) | Its `gas_left` is consumed; the reservoir is still restored to its baseline. |

What follows for a deployed contract:

- **`GAS` (`gasleft()`) returns `gas_left` only**: it cannot see the reservoir. It is not a measure of what the
  frame can still do.
- **`gasleft()` can rise during a frame.** The difference of two readings can be negative: it reverts under checked
  arithmetic and wraps under unchecked. The EIP: deployed contracts that measure work this way "cannot be fixed".
- **`call{gas: g}` caps the callee's execution gas only.** The callee can still spend the whole reservoir on state
  creation.
- **The 1/64 a caller keeps after an out-of-gas child is no longer "too little to act".** With the reservoir and the
  refills, the caller's code after the call can create slots and finish real work.
- A pre-signed deployment with a fixed gas limit (Nick's method at 100,000 gas) fails on chains that start with this
  EIP.

## 4. The eight assumptions Glamsterdam breaks, and the five ways to handle a failed call

Source: the Ethereum Foundation's repository `glamsterdam-gas-invariants` (the "old assumption" texts are quoted, the
rest is a paraphrase of its README).

| Id | The old assumption (quoted) | Kind | What to do instead |
| --- | --- | --- | --- |
| INV-1 | "If a call runs out of gas, the whole transaction fails" | accounting | Code after a failed call can still write and finish. Never mark an item done for good after a failed call; let it be retried, or revert. |
| INV-2 | "Deleting a value set earlier in the same transaction gives no gas back until the end" | accounting | A slot set from zero and cleared in one transaction refills 97,920 at once. Keep locks and flags in transient storage, or give them a non-zero resting value. |
| INV-3 | "Gas used by a call that reverts is gone" | accounting | Never infer why a call failed from the gas left or from empty revert data; check CREATE's result. |
| INV-4 | "A fixed gas amount is enough for the job" | price | No hardcoded gas in contracts, settings, signed messages, bots or relayers. |
| INV-5 | "Gas left only goes down" | accounting | Never bill or decide by `gasleft()` differences. |
| INV-6 | "After a call runs out of gas, the gas left over (1/64) is too little to do anything" | price | A failure branch can run; it must not decide anything for good. |
| INV-7 | "Gas reserves and stipends sized for today are enough" | price | No fixed reserves compared with `gasleft()`; no `transfer` / `send` to contracts that write storage; consume a nonce only after the call it pays for. |
| INV-8 | "A 7702 delegation in a mined transaction was applied and cannot be reused" | accounting | Bind a wallet's setup to its signature; check the account's code after the transaction. |

The README says most real findings it has seen are INV-4 and INV-7.

**The five ways to handle a failed call** (`HANDLING_CALL_FAILURES.md` of the same repository):

| Rule | What it says | Needs a gas figure? |
| --- | --- | --- |
| A | Propagate the failure (bubble the revert up). A low-level call to an address with no code succeeds: check that code exists. | No |
| B | Check first, then act: only when you control the callee (a view that runs exactly the action's checks). | No |
| C | Make the failure retryable: record each failed item under its own id; on the retry, propagate the failure so that a retry with too little gas changes nothing. | No |
| D | Guarantee the callee enough gas: check `gasleft()` against a required figure plus overhead before the call, and call with that limit; keep both configurable. | Yes |
| E | Cap an untrusted callee: a gas limit, no output buffer, bounded revert data. | Yes |

Rules D and E need a gas figure that someone can update. An immutable contract cannot update one. That leaves an
immutable contract with A and C (and B when it controls the callee).

**ChainSecurity (2026-10-13)** names four handler patterns that Glamsterdam breaks: a pre-call budget check whose
budget no longer covers the work; a post-call check `gasleft() < gasReq / 63`; a post-call check
`gasleft() < gasInitial / 64`; relying on the handler itself running out of gas. "Raising the threshold does not fix
this." Its advice: propagate failures; keep a recovery path instead of a final decision taken on the gas left; size
any fixed budget as if the reservoir did not help; test under Osaka and Glamsterdam from the same pre-state.

**The audit procedure** (`AGENTS.md`, paraphrased): map the exposure (external calls, caught
failures, gas metering, deploys, delegates, fixed-gas senders); search the red flags (low-level calls, try/catch,
delegatecall, CREATE, hardcoded gas, `gasleft()` metering, slots cleared to zero, 7702 setup); triage each hit (who
controls the gas, what happens on failure, whether new state is created); verify only on a test environment that
runs the Glamsterdam rules, sweeping gas on both sides of 2^24, first-time and existing recipients apart; report a
table. If nothing is found, say what was searched rather than calling the code safe.

## 5. Contract size and deploy cost

- **EIP-7954** (created 2025-06-09): `MAX_CODE_SIZE` 0x6000 to 0x10000 (65,536 bytes); `MAX_INITCODE_SIZE` 0xC000 to
  0x20000 (131,072 bytes); no gas change for code loading. A contract above 24,576 bytes deploys only on a chain that
  runs EIP-7954; every L2 adopts it separately.
- **The real cost of size is state gas**: 1,530 per deployed byte (EIP-8037), so a runtime of `len` bytes created at
  a fresh address costs `(len + 120) * 1,530` state gas [derived from the EIP-8037 constants]. A runtime at the full
  65,536 bytes needs about 100.5M state gas [derived].
- **The block must hold it.** A transaction is valid only if its whole gas limit fits the state gas the block has left
  (`tx.gas <= state_gas_available`), so what a deploy needs is a block gas limit above the TRANSACTION'S GAS LIMIT,
  not above the state gas it is billed. The transaction must also carry its regular gas, and the 1/64 of regular gas
  each call level holds back. A measured case: for a runtime of 63,991 random bytes, `eth_simulateV1` refuses a
  transaction gas limit of 99,173,663 and lands 99,173,664. A tool that adds a margin to its estimate asks for more:
  with 30% on top, a deploy near the maximum size asks for more than a block of 120 million holds.
- **Ethereum's limit.** 60,000,000 (mainnet block 26,685,759). Validators move it by at most about 1/1024 a block, so
  a limit high enough for a runtime near the maximum is at least about 500 blocks away once they start to raise it.
  EIP-8037 derives its 1,530 a byte for a reference limit of 150M; Hoodi's reads 200,000,000. No text sets mainnet's
  limit after the fork (GAP). EIP-8198 (quick slots, a K* candidate) expects validators to lower it by 5/6 ahead of
  its fork.
- **Transaction pools.** A creation transaction near the size limit is above the 128 KiB the four major clients' pools
  accept and "cannot propagate through public mempools" (pull request #12900, open since 2026-12-10).
- The total cap of 2^32 - 1 is said by EIP-8037 to allow deployments of about 2.8 MB.

## 6. The other changes a contract can observe

- **EIP-7732 ePBS.** A slot can be full, skipped or empty (a beacon block with no execution payload). Builder payments
  arrive as withdrawals. No opcode. The spec does not discuss `COINBASE` or the timestamp.
- **EIP-7843 SLOTNUM.** Opcode `0x4b` pushes the slot number (uint64), 2 gas. (The EIP-7999 draft uses `0x4b` for
  another opcode: [disagreements.md](disagreements.md).)
- **EIP-8024.** `DUPN 0xe6`, `SWAPN 0xe7`, `EXCHANGE 0xe8`, 3 gas each; JUMPDEST analysis unchanged, so no existing
  jump target changes.
- **EIP-7708.** Every non-zero ETH transfer between different accounts emits LOG3 from
  `0xfffffffffffffffffffffffffffffffffffffffe`, topic0 `Transfer(address,address,uint256)`; not for fees, burns or
  withdrawals. A reverted frame leaves no such log (the EIP's test cases). Foundry 1.10.1 emits them under
  `hardfork = "amsterdam"`, so a test can read them from the engine.
- **EIP-8246.** SELFDESTRUCT no longer burns ETH: a contract created and self-destructed in one transaction keeps its
  balance as a balance-only account, and CREATE2 can deploy to that address again.
- **EIP-7997.** Nick's CREATE2 factory becomes a predeploy at `0x4e59b44847b379578588920cA78FbF26c0B4956C`; calldata
  is a 32-byte salt then the initcode; on failure it reverts with empty data.

## 7. Schedule

| Network | Date | Source |
| --- | --- | --- |
| Sepolia | live since 2026-10-06 13:53:36 UTC, epoch 353024 | EIP-7773's activation table |
| Hoodi | live since 2026-12-15 19:12:24 UTC, epoch 143,616, slot 4,595,712; block gas limit 200,000,000 | EIP-7773's activation table and the Hoodi beacon chain |
| Mainnet | **2027-01-26 14:40:23 UTC, epoch 505,600, slot 16,179,200** | ACDE #251 (2026-12-17) confirms the date; ACDT #107 (2026-12-14) gives the time. EIP-7773's mainnet row is still empty |

Developers kept EIP-8037 unchanged by rough consensus although some deployed contracts "could run out of gas and fail"
(press, 2026-11-28).

## 8. Gaps

- The constants are Last Call, not Final.
- The mainnet row of EIP-7773 is empty: the date rests on the calls.
- Ethereum's block gas limit after the fork (section 5).
- Engines that run the Glamsterdam rules: Foundry from v1.9.0 with `hardfork = "amsterdam"`, revm from v116,
  go-ethereum from v1.17.6, the execution-specs fixtures `tests@v21.0.3`. `eth_call` forms no state-gas reservoir on
  any client; `eth_simulateV1` with validation does. Foundry charges nothing for a new account when a test sends the
  coin to an address that does not exist as a transaction of its own (the EIP: 183,600). How a test uses each engine:
  [test-matrix.md](test-matrix.md).
