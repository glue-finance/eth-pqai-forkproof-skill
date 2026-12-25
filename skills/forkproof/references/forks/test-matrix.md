# Test matrix: each observable change, per upgrade, and how a test runs it today

**What this file is for:** for every change of an upgrade that a deployed contract can observe, what the contract sees
and how a test can meet the change today: a real engine, an imitation, a pin on the built code, or nothing.
**Open next:** [../testing/fork-layer.md](../testing/fork-layer.md) to build the tests and tie them to the registry,
and the fork file of the row for its detail.

**Checked 2026-12-22.** One section per upgrade, one row per change that a DEPLOYED, IMMUTABLE contract can observe.
Some rows concern a contract that runs inside another protocol's callback (a Uniswap v4 hook is the common example):
it runs in other people's calls, under a caller and a gas budget it does not choose. Changes no contract can observe
are named once at the end of each section and get no row.

Each row says how a test can meet the change TODAY, in one or more of four ways:

- **(a) real engine**: a client, a test tool or a fixture set that implements the change, with its switch.
- **(b) imitation**: how to reproduce what the contract sees inside an ordinary test on today's engine.
- **(c) structural pin**: a test over the source or the built bytecode that states a property, for a change no test
  can run yet.
- **(d) not observable** by the contract's code (it may still change what a transaction costs or who includes it).

Levels are those of [roadmap.md](roadmap.md) and the reference files; a level is never raised here. A row built on a
candidate is a test of readiness, not a statement that the change ships. Where two sources disagree
([disagreements.md](disagreements.md)), the test must pass under both readings, and the row says how. A row keeps its
id when its change moves to another fork's section, because tests cite it: the letter is part of the id and does not
name the section.

A structural pin needs its control: run the same scan over a few bytes that DO hold the instruction and show that the
scan sees it. Without the control, a scan that reads nothing passes.

## Contents

1. Glamsterdam
2. Hegotá
3. I*
4. J*
5. K*
6. L*
7. Lean Ethereum
8. The post-quantum transition
9. EIP watchlist
10. Unsafe if adopted

**The engine.** Foundry 1.10.1 with `hardfork = "amsterdam"` runs Glamsterdam's rules and prices every call with them.
The compiler's target is a separate setting (`evm_version`). No released tool runs a rule of Hegotá or of a later
fork.

## 1. Glamsterdam (scheduled; EIP-7773; mainnet 2027-01-26 14:40:23 UTC, ACDE #251 of 2026-12-17)

| # | EIP | Level | What the contract sees | How a test runs or imitates it today |
| --- | --- | --- | --- | --- |
| G1 | 8037 state gas, new slot | scheduled, Last Call | A slot written from zero costs 97,920 state gas on top of execution gas; a zero to x to 0 round trip in one transaction refills it at once. | (a) Measure the state gas on the engine: a slot created 97,920; a slot created and cleared in one transaction 0; a new account through a call 183,600. Then check each entry point's state gas against a count of the slots and accounts it creates, taken from the engine's recording, and name the owner of each created slot. A refused call is billed 0 state gas. Measure an exit after a long silence as well as a busy one. |
| G2 | 8037 reservoir passed whole to a callee | scheduled, Last Call | Gas above 2^24 is a reservoir every callee receives whole; a callee called with `call{gas: g}` can still spend all of it on new state; a caller's 1/64 after a failed child can still create slots. | (a) Under a default profile, which enforces no cap, no reservoir forms: a callee forwarded 60,000 gas cannot create a slot in a transaction of 40,000,000 gas (use that as the control). Under a profile with `enable_tx_gas_limit = true`, `gas_limit = 4294967295` and `isolate = true` the engine forms it: each test is a transaction of 2^32 - 1 gas whose regular gas stays under 2^24, and every call the test makes before its first cheatcode call is given the regular gas it is sent with and the test's whole reservoir beside it. Any cheatcode call removes the reservoir from every later call of the test, and a contract whose code costs more than 2^24 of state gas cannot be created there. So the run has two steps: build the state and write it to a file under the default profile, then load it under the reservoir profile, where every entry point must land as in the default run with its state gas paid from the reservoir. Include a payee and a token whose own code creates state. (c) Pin on the source: no `{gas: N}` and no stipend on any call whose failure the contract acts on. |
| G3 | 8037 `GAS` blind to the reservoir and able to rise | scheduled, Last Call | `gasleft()` does not count the reservoir; two readings can rise; a difference can underflow. | (a) A callee that clears a slot it created (the refill makes `gasleft()` rise). (c) Pin on the built code: no `GAS` (`0x5A`) whose result reaches anything but the gas argument of the call right after it; on the source: no `gasleft()`. |
| G4 | 8037 child REVERT returns its state gas; a halt restores the reservoir | scheduled, Last Call | A reverted callee gives back more gas than it did before the fork. | (a) Send every entry point at each gas limit from the least that lands up to an ample one, once with ordinary counterparts and once with a payee or a token whose own code creates state: each limit must land with the same result as ample gas, or as the refusal the contract documents, or revert whole. (c) Pin: no decision rests on the gas left after a failed call (the same pin as G3). |
| G5 | 8038 state access | scheduled, Last Call | First change of a slot 10,100 warm / 12,100 cold; cold account 3,000; clear refund 11,616, refunds capped at one fifth. | (a) Measure single instructions on the engine, and the refund with its one-fifth cap. Run every entry point with 1 and with 50 other parties' records beside the user's: the same number of accounts and slots touched and met cold, so nobody else's records make a user's call dearer. |
| G6 | 7954 contract size | scheduled, Last Call | Runtime up to 65,536 B, initcode up to 131,072 B; a deploy costs `(len + 120) * 1,530` state gas, and the transaction's whole gas limit must fit the block's unused state gas. | (a) Measure each contract's deploy: its state gas and its regular gas. The deploy needs a block gas limit above both together, because the sender attaches both. (c) Pins on the built artifacts: each runtime under 65,536 B, each initcode under 131,072 B, and each deploy transaction's calldata under the clients' 128 KiB transaction-pool limit with room for the envelope (1,024 bytes, for example). The pins are needed because a project often raises the engine's own code limit (`code_size_limit`) for its large test contracts, and then the engine refuses nothing. |
| G7 | 7778 block gas without refunds | scheduled, Last Call | Nothing in code; a transaction that relies on refunds occupies more of the block. | (a) Report each figure as charged and with the refund taken out. A refund lowers no entry point's least gas limit at which it lands. (d) for the code itself. |
| G8 | 2780, 7976, 7981 intrinsic gas, calldata floor, access lists | scheduled, Last Call | Only the transaction's cost; `gasleft()` at entry is lower by the new intrinsic gas. | (a) Measure a plain call's base 15,000, 21,000 with value, and the calldata floor. The engine charges an access list too: a call sent with one must do exactly the same as without. Compare every entry point's regular gas with its floor, and pad one call's calldata until the floor binds: the outcome must not change. (d) for the code, beyond the shift of G3. |
| G9 | 7708 ETH transfers emit a log | scheduled, Last Call | A LOG3 `Transfer` from `0xff...fe` on every non-zero native move; a test that counts a transaction's logs sees extra ones. | (a) The engine emits them: read them for a deposit of the coin, for a payout, and for a payout the payee refuses (a reverted call leaves no such log). Compare the stream with the balances the engine measured. (d) for the code. |
| G10 | 8246 SELFDESTRUCT keeps the balance | scheduled, Last Call | A contract created and self-destructed in one transaction leaves a balance-only account; native coin can reach an address without its code running. | (b) `vm.deal` a balance onto the contract without calling it, and check the books still hold. |
| G11 | 7997 deterministic factory | scheduled, Last Call | Nick's CREATE2 factory exists at `0x4e59...956C` on every chain from the fork. | (b) `vm.etch` the factory's runtime at that address and deploy through it; check the CREATE2 address is the one the contract or its tooling expects. |
| G12 | 7732 ePBS | scheduled, Last Call | A slot can be empty: two blocks can be 24 s or more apart; no opcode. | (b) Advance time by 24 s (or more) for one block (`vm.warp` + `vm.roll` by 1), and run every time-based rule across that gap. Compare a timely and a delayed payload at the same execution height for an exit, a deadline, a vesting count and any call that becomes due. |
| G13 | 7843 SLOTNUM, 8024 DUPN / SWAPN / EXCHANGE | scheduled, Last Call | New opcodes; existing code and its jump targets unchanged. | (a) The engine runs `SLOTNUM`. (d) for the code. (c) Optional pin: the built code's `JUMPDEST` analysis is the same under the old and the new table (it is, per EIP-8024). |
| G14 | 8037 and a contract inside another protocol's callback | scheduled, Last Call | A stranger sets the transaction's gas and reservoir; the callback's state writes are paid from them. | (a) Show how many slots the stranger's call creates because of your contract (none is the good result), that the call at its least gas limit lands as with ample gas, under 2^24, and that the call sent with a reservoir lands as in the default run. Example: a swap on an AMM pool with a hook. |

Not observable by a contract: 7495, 7688, 7916, 7928 (the block carries an access list no instruction reads), 8045,
8061, 8282, 8560 (attester slashings switched off).

**What the engine cannot show here.** A reservoir of a chosen size. A reservoir after a cheatcode call, so no pranked
sender under the reservoir profile: there a sender is an address that holds a relay's code, placed in the first step.
Slots, block access lists and whole blocks. The cap of 2^24 under a default profile. In an isolated test the gas a call
is sent with is the gas its execution may use: the engine does not take the intrinsic gas out of it, so add the
intrinsic gas before you call a figure a transaction's gas limit. Foundry charges nothing for a new account when a test
sends the coin to an address that does not exist as a transaction of its own (the EIP: 183,600).

## 2. Hegotá (partly scheduled; EIP-8081 and ACDE #251 of 2026-12-17)

| # | EIP | Level | What the contract sees | How a test runs or imitates it today |
| --- | --- | --- | --- | --- |
| H1 | 8141 several top-level calls per transaction | scheduled, text a Draft | Up to 64 frames, each a top-level call, in sequence, in one transaction; a sponsor can build the sequence; an atomic batch can undo several frames together. | (a) hegota-devnet-0's clients, none released; Foundry: no support (GAP). (b) Make several top-level calls from one caller inside one test transaction, in every order the contract allows. Undo a batch with a snapshot and show that it leaves nothing for the calls after it. |
| H2 | 8141 transient storage between frames | scheduled, Draft text: discarded | A transient mark set in one frame is gone in the next; inside one frame it persists across calls. | (b) Run the same sequence twice: once as separate transactions (Foundry's `isolate`), once as calls inside one transaction. Both must give the same result. (c) Pin: every transient word the contract writes is cleared before the call that wrote it returns, or is read only within that call. |
| H3 | 8141 caller `0xaa` | scheduled, Draft text | A DEFAULT, VERIFY or PROOF frame calls the contract as `msg.sender = 0xaa`, an address everybody can act as. | (b) `vm.prank(address(0xaa), address(0xaa))`, then every entry point: anything recorded against `0xaa` is open to every frame transaction. Name `0xaa` as an owner, a payee and a role wherever a caller can name one, and check that the contract does what the project decided and wrote down: refuses it, or serves it like any address (rule 8 gives the two options). |
| H4 | 8141 `tx.origin` | scheduled, Draft text | `tx.origin` is the frame's caller: `0xaa` or the sender, which may be a contract; not constant within a transaction. | (b) Prank with an origin that is a contract, and with `0xaa`. (c) Pin: no `ORIGIN` (`0x32`) in the built code, or none that gates anything. |
| H5 | 8141 the frame's own state budget | scheduled, Draft text (`limits.state`) | No reservoir. The signer writes a state budget for each frame; every call depth draws from it; `GAS` never shows it. A charge the budget cannot cover halts the callframe that made it, and that callframe only: its caller goes on. So the signer can make one inner call that needs new state fail while the rest of the call lands. A contract that goes on after a failed inner call then takes that branch at the signer's choice; one that lets the failure propagate reverts whole. | (a) as H1. (b) The engine's figures of state gas at each depth give what a budget covers. Compute the budget each entry point needs: the highest amount owed at any moment, not the amount billed at the end. For every place where the contract goes on after a failed call, make that call fail alone and check what the signer gains by it. |
| H6 | 8141 `GASPRICE` | scheduled, Draft text | `GASPRICE` = base fee + `max_priority_fee // max_gas`: a lower bound on the price paid. | (b) `vm.txGasPrice` to values below the real price; anything that reimburses `gas * GASPRICE` must stay solvent. (c) Pin: no `GASPRICE` (`0x3A`) in the built code. |
| H7 | 8141 protocol verifiers | scheduled, Draft text; addresses provisional | A contract's own call to `0x81a1` (secp256k1) or `0x81a3` (leanSPHINCS) halts in the callee, eats the forwarded gas and returns 0; the caller goes on. | (b) `vm.etch` a single `INVALID` (`0xfe`) at those addresses and name them wherever the contract calls an address a user supplies (a token, a receiver, a callback target). |
| H8 | 8151 account-code-restricted `ecrecover`, with 8565 VOUCH | scheduled (ACDE #251, 2026-12-17); 8565 candidate (hegota-devnet-1) | `0x01` returns EMPTY output with success for a signer whose account holds code other than an EIP-7702 delegation, unless that account vouched for the hash in the same transaction; 5,900 gas for a cold signer, 3,000 for a warm one. | (b) `vm.mockCall` on `0x01` returning empty data for a chosen signer: the contract must treat it as an invalid signature. (c) Pin: no call to `0x01` at all, or none with a fixed gas. |
| H9 | 7851 SETSELFDELEGATE, and 8141's keyed account | scheduled (ACDE #251, 2026-12-17; the meta EIP still lists 7851 declined) | An address with no code gets code (`0xef0101` followed by the delegate, or `0xef0101` followed by `0x8141`, which runs nothing) and keeps its address; its ECDSA key can be off. | (b) `vm.etch` code onto an address that interacted as an account with no code, mid-test, then run every entry point again. Do it with ordinary wallet code, with code that refuses the native coin, and with an address that has code and runs nothing. (c) No runtime you ship executes `0xA7`. |
| H10 | 3298 removal of refunds | declined for Hegotá (ACDE #251, 2026-12-17); a later fork can take it | The 11,616 clear refund and the one-fifth cap disappear; a slot restored to its original value in one transaction still nets out. | (b) Report the gas figures with the clear refund taken out. |
| H11 | 5920 PAY | declined for Hegotá (ACDE #251, 2026-12-17) | Native coin arrives without the contract's code running; it cannot refuse it. EIP-8246 already allows it (G10). | (b) `vm.deal` at every point of a sequence, then check the books, every entry point, and that no rule reads `address(this).balance` as booked value. |
| H12 | 4758 SELFDESTRUCT becomes SENDALL | scheduled (ACDC #194, 2026-12-22; on hegota-devnet-1) | A dependency that self-destructs keeps its code and storage; native coin moves without code running. | (b) as H11 for the coin; for a dependency, keep its code in place after its `SELFDESTRUCT`. (c) No runtime you ship or deploy holds `SELFDESTRUCT`. |
| H13 | 7709 BLOCKHASH from storage | declined for Hegotá (ACDE #251, 2026-12-17) | BLOCKHASH's cost changes. | (c) Pin: no `BLOCKHASH` (`0x40`) in the built code. |
| H14 | 7907 meter contract code size | declined for Hegotá (ACDE #251, 2026-12-17) | A cold code load adds 2,100 plus 2 per 32-byte word above 24,576 bytes. | (b) From the engine's recording, add that charge for each cold load of an account's code. |
| H15 | 8368 / 8372 the price of a state byte recalibrated | declined for Hegotá (ACDE #251, 2026-12-17); the new value is TBD in both texts | The 1,530 per state byte may change. | (a) at today's 1,530. (b) Rerun the gas figures with the price as a parameter (half, 765, and double, 3,060); no rule of the contract may need a given value. |
| H16 | 7805 FOCIL | declined for Hegotá (EIP-8081); a J* candidate | Nothing in code: inclusion, never position. | (d). Run two callers in both orders inside one second and compare the results. |

Not observable by a deployed contract's code: 8455 RESERVOIR, 8456 CALLSTATUS, 1930 strict calls, 8563 (a `keccak-f`
instruction), 7979 (new instructions, only new code uses them), 7906, 8116, 8131, 8148, 8163, 8173, 8250, 8253, 8272,
8279, 8369, 7668, 8555, 8015, 8365.

**What the engine cannot show here.** A frame transaction, its atomic batch, its two gas budgets and its verifiers; an
account that switches its own key off; the VOUCH store. Every row above is an imitation of what the called contract
would see, and says nothing about the wallet's or the client's side.

## 3. I* (candidate; "late 2027" on the strawmap drawing of 2026-12-14)

| # | EIP | Level | What the contract sees | How a test runs or imitates it today |
| --- | --- | --- | --- | --- |
| I1 | 8479 leanDA sampling (type-3 KZG invalid, `BLOBHASH` = `0x02` followed by `commitment[1:]`) | candidate, draft pull request #12604 | A versioned hash with a new prefix; KZG blob transactions refused; precompile `0x0a`: GAP. | (c) Pin: no `BLOBHASH` (`0x49`), `BLOBBASEFEE` (`0x4a`) and no call to `0x0a` in the built code. (b) Set the transaction's blob hashes to an empty list, to a hash with the prefix 0x01 and to one with the proposed prefix 0x02, read the opcode to show the setting took, and run the same exit under each: the same amounts must move. |
| I2 | 8288 leanSPHINCS aggregation | candidate | A new frame mode; "It does not modify the behavior of existing transactions". | (d) beyond H1 to H7. |

Not observable: leanXMSS attestations, keyed nonces, recent roots, the leanPCS frame (`MULFIELD`, new code only).

## 4. J* (candidate; "early 2028" on the drawing)

| # | EIP | Level | What the contract sees | How a test runs or imitates it today |
| --- | --- | --- | --- | --- |
| J2 | 8297 partitioned binary tree | candidate | "invisible to the EVM"; in-EVM MPT proofs break; no gas change in the EIP; a later repricing EIP is "planned but not yet published". | (c) Pin: no MPT / RLP proof verified in the EVM; storage under namespaced slots (not hand-placed in slots 0-63). (b) Price each entry point by the code it loads, at several prices per 31-byte chunk, and find the price at which it no longer fits 2^24. The highest published price is 200 a chunk (EIP-4762). |
| J4 | pureth purges (7919 meta) | candidate; items GAP | SSZ receipts and transactions: RLP proofs against a header break. | (c) Pin: no RLP receipt or transaction proof in the contract. |

Not observable: decoupled consensus (its effect on `PREVRANDAO`, beacon roots and reorg depth is a GAP: (c) a pin that
the built code holds no `PREVRANDAO` (`0x44`) and no call to the beacon-roots contract covers it), FOCIL (H16), data
repricing (the sender's price), blob reconstruction, fast payload broadcast, validity-only partial state.

## 5. K* (candidate; "late 2028" on the drawing)

| # | EIP | Level | What the contract sees | How a test runs or imitates it today |
| --- | --- | --- | --- | --- |
| J1 | 8198 quick slots | candidate (declined for Hegotá in EIP-8081) | 10 s slots: block counts end sooner; the 8,191-entry history buffers cover about 22.8 h. | (b) Run every time-based rule with a block time of 10 s (and 9 s, the devnet's value): `vm.warp` by 10 per `vm.roll` by 1. Keep a funded position open across the 12 s to 10 s transition with three empty slots in it: at second 96 its claim must pay the same amount as after eight uninterrupted 12 s blocks. Check a deadline, a delay, a vesting count and any call that becomes due after a fixed time the same way, and the block of the change itself. (c) Pin: no `NUMBER` (`0x43`) used as a clock, no `BLOCKHASH`. |
| J3 | 7999 multidimensional pricing | candidate, Draft | A legacy transaction's `gas_limit` loses its calldata gas; `0x4b` collides with SLOTNUM. | (b) Run each entry point with the transaction's gas reduced by its calldata gas. (c) Pin: no `GAS`-based decision (G3). |
| K1 | 8200 EVMify long-tail precompiles | candidate | RIPEMD-160 (`0x03`), MODEXP (`0x05`), BLAKE2f (`0x09`) become EVM code at the same addresses, priced by opcode. | (b) `vm.etch` an EVM implementation at those addresses and rerun. (c) Pin: no call to `0x03`, `0x05`, `0x09`, or none with a fixed gas. |
| K2 | remove blob transactions | candidate | Type-3 transactions and blob gas removed. | (c) as I1. |

Not observable: mandatory 1-of-1 proofs, payload sampling, tapered issuance burn, leanCL in Lean 4, decentralized
state.

## 6. L* (candidate; "mid 2029" on the drawing)

| # | EIP | Level | What the contract sees | How a test runs or imitates it today |
| --- | --- | --- | --- | --- |
| K3 | slot duration decreases | candidate, a bar from L*, no values | Shorter slots again. | (b) as J1 with 8, 6, 4 and 2 s per block. |
| L1 | 8079 native rollups | candidate | A precompile at an address "TBD"; a header field `burned_fees`. | (d) until an address is named; a contract that calls no unknown address is unaffected. |

Not observable: 1-round finality, attester-proposer separation (their effect on `PREVRANDAO` and reorg depth: GAP,
covered by the pin under J*).

## 7. Lean Ethereum (research direction, spread over I* to L*)

| # | Change | Level | What the contract sees | How a test runs or imitates it today |
| --- | --- | --- | --- | --- |
| E1 | a new VM, "the gas schedule will reflect proving times" | research direction / speculation | Deployed EVM code keeps running; relative gas costs move. | (b) Reprice an opcode trace by a proving-cost table (hashes, storage) and check no rule needs today's ratios. |
| E2 | 7667 KECCAK256 repriced | research direction (draft EIP, no fork) | 30 + 6 per word becomes 300 + 60 per word. | (b) Count `KECCAK256` (`0x20`) and its words from an opcode trace and price them ten times dearer; report the total of each entry point. |
| E3 | 8488 versioned opcodes, deployment gate | research direction (draft EIP, no fork) | After activation, runtime code holding a legacy `SSTORE`, `SLOAD`, `CALL`, `DELEGATECALL`, `CREATE`, `CREATE2` or `GAS` cannot be deployed: a contract deployed before could no longer deploy such children. | (c) Pin: list every child the contract deploys at run time (CREATE / CREATE2) and whether its runtime holds any of those opcodes. |
| E4 | BN254 insecure (the Foundation's post, 2026-12-06) | announcement, no EIP | No instruction changes; a BN254 proof is no longer a guard. | (c) Pin: no call to `0x06`, `0x07`, `0x08` in the built code, or none that guards value. |
| E5 | 8526 SSZ merkleization with SHAKE256 | research direction (draft EIP, no fork) | SSZ roots hashed with a new function: an SSZ proof checked against a beacon root breaks. | (c) Pin: no SSZ proof checked against an EIP-4788 root. |

Not observable: post-quantum signatures for accounts (opt-in through frames), post-quantum verification precompiles
(EIP-8355, EIP-8538, EIP-8052) and the removal of P256VERIFY (pull request #12811): a contract that names and reaches
no precompile meets none of them. Consensus changes.

## 8. The post-quantum transition ("PQAI", [post-quantum.md](post-quantum.md))

| # | Change | Level | What the contract sees | How a test runs or imitates it today |
| --- | --- | --- | --- | --- |
| P1 | 8483 post-quantum material registration | scheduled for Hegotá (EIP-8081) | Two system contracts queue validator and builder registrations; their addresses are TBD in the EIP and provisional on hegota-devnet-0. | (c) Record every account a run of every entry point touches and find neither provisional address; a control call to each is recorded. The system contracts' code, a registration and the consensus layer's processing are the client's. |
| P2 | the first post-quantum consensus: PQ-Orbit (8558); PQ-Gasper (8530), not taken; later PQ-DC (8453) | 8558 scheduled for Izar, the fork after Hegotá (ACDC #194, 2026-12-22); 8530 research direction (draft EIP, no fork); PQ-DC a J* candidate | Consensus signatures, the attesting set and (for 8530) the source of RANDAO reveals change on the beacon chain; a contract sees a randomness value and a beacon root, never who validates. | (b) Vary the randomness input (`vm.prevrandao`) and compare the books. From one snapshot, run two histories in which a position goes to two different holders: each pays the holder of the state it runs on. Fork choice, a reorg, finality and validator signatures are not simulated. |
| P3 | 7851 code-controlled accounts, and smart accounts | scheduled for Hegotá (ACDE #251, 2026-12-17); ERC-4337 live | An address can run code while keeping its records in a contract; two addresses can run the same code. | (b) Place a wallet's code at an owner's address and move its position; give two addresses the same code and check that only the holder is paid; give an owner's address code that refuses the coin and check that the refused payout is still the owner's. Delegation installation, SETSELFDELEGATE (`0xA7`) and key recovery are the client's. |
| P4 | private account abstraction (draft ERC, ethereum/ERCs pull request 2413; it needs 8141 and 8288) | research direction | Accounts whose rules live elsewhere, hidden and shared: each still calls from its own address, and its keys change with no transaction of its own. | (b) Model the policy store and two accounts of one policy: a position opened before its owner has code, one change of the policy, both exits whole. The zero-knowledge proof, the state root it reads and the frames are the client's and the wallet's. |

## 9. [EIP watchlist](watchlist.md) (drafts on no fork)

| Row | EIP | Level | What a contract sees | Test today |
| --- | --- | --- | --- | --- |
| W1 | 7782 Reduce Block Latency | research direction (draft EIP, no fork) | A minute spans different numbers of blocks. | (b) Compare a waiting rule on six- and twelve-second grids. Consensus and block capacity remain outside the test. |
| W2 | 8358 Net Gas Metering for Account Changes | research direction (draft EIP, no fork) | Calls that carry value are repriced; a callee sent less than 2,300 gas is raised to 2,300. | (b) Compare split deposits and a short payment; compare a payee's acceptance with its explicit refusal. The engine cannot apply the draft stipend or refund schedule. |
| W3 | 8311 Increase Calldata Floor Cost to 96 | research direction (draft EIP, no fork) | The sender's calldata floor rises from 64 to 96 gas a byte. | (b) Apply 96 to every entry point's calldata, and find the first price per byte that would bind. The engine charges today's 64. |
| W4 | 7971 Hard Limits for Transient Storage | research direction (draft EIP, no fork) | At most 131,072 distinct transient slots in one transaction. | (b) Count the slots from the debug trace (`-vvv`) of the longest call; the same walk counts EIP-7923's memory pages. The engine enforces no limit. |
| W5 | 8555 State Gas Refill on SELFDESTRUCT | research direction (open pull request #12892; declined for Hegotá, ACDE #251) | Nothing: "no contract observes the refill during execution". | (c) No runtime you ship or deploy holds SELFDESTRUCT. |
| W6 | 1930 CALLs with strict gas semantic | research direction (Draft; declined for Hegotá, ACDE #251) | New call instructions for new code only. | (c) No runtime you ship executes a byte the compiler's target leaves undefined. |

## 10. [Unsafe if adopted](unsafe-if-adopted.md) (on no fork)

Proposals on no fork's list whose adoption would break or shrink something an immutable contract relies on. A test
here imitates the proposal's condition or applies its formula to measured figures; a bad outcome is not a finding,
because nothing of it is reachable today. The method of each measure is in [the file](unsafe-if-adopted.md).

| Row | Proposal | Level | What a contract sees | Class | Test today |
| --- | --- | --- | --- | --- | --- |
| U1 | a transaction gas cap under EIP-7825's 2^24 (no EIP) | speculation | An entry point that cannot be split must fit a smaller transaction. | liveness | (b) Measure each entry point nobody can split in its widest shape, busy and after a long silence, and find the lowest power-of-two cap under which it lands; for a list the caller sizes, find the longest list at each cap. No engine enforces a cap under 2^24. |
| U2 | 4762 statelessness gas cost changes | research direction (draft EIP, no fork) | A charge per code chunk executed and per storage stem touched. | limits | (b) Add the EIP's charges to the measured gas, as an upper bound over every chunk of code loaded, and compare with 2^24. No engine runs the binary tree; its own repricing is unpublished. |
| U3 | 8032 size-based storage gas pricing | research direction (draft EIP, no fork) | A surcharge on every write of a contract with much storage. | limits | (b) Count each entry point's writes and find the surcharge that would pass 2^24. The EIP's factor and threshold are TBD. |
| U4 | 7736 state expiry, a position's own words | research direction (draft EIP, no fork; Stagnant) | A word nobody touched for two epochs reverts until revived. | liveness | (b) Record a year of other parties' calls and list the words an owner's exit reads that none of them touched. The engine expires nothing. |
| U5 | 7736 state expiry, the words a stranger's call writes | research direction (draft EIP, no fork; Stagnant) | The same, inside a stranger's call. | liveness | (b) After a year of calls near one state, make one call that moves far from it, and list the words of the contract it touches that the year left untouched. |
| U6 | 8425 secp256k1 retirement and account recovery | research direction (draft EIP, no fork) | An owner acts only from a recovered or a new account. | liveness | (b) Move every kind of position and role to a new address, and list the ones that refuse to move. |
