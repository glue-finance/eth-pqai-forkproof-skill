# The fork-proof review procedure

**What this file is for:** auditing a codebase against the fifteen rules of [forkproof.md](forkproof.md): the greps,
the table of inner calls whose failure does not propagate, the tests that prove each row, and the report.
**Open next:** [forkproof-rules.md](forkproof-rules.md) when a hit needs its rule in full, then
[../audit/findings.md](../audit/findings.md) to record a defect.

The order follows the Ethereum Foundation's own audit procedure for the Glamsterdam invariants (`AGENTS.md` of the
repository `glamsterdam-gas-invariants`, paraphrased in [glamsterdam.md](glamsterdam.md), section 4) and adds the
default of this skill (nothing reads gas; a call that fails reverts) and the test of a tolerated failure. A review
changes no shipped source: it produces a table, tests and a report. The person who owns the code decides the fixes.

## Contents

1. Scope
2. The greps
3. The table of inner calls that do not propagate
4. Proving a row with a test
5. What a local test engine cannot show
6. The other rules
7. The report

## 1. Scope

- Pin the commit and the compiler profile that ships. Review the shipped source only: tests and scripts may use gas
  caps, because they are the harness and not the contract.
- Note the target chains, and whether each one runs the Glamsterdam rules (EIP-7954, EIP-8037). Every L2 adopts them
  separately.
- Note whether the contract is immutable, upgradeable, or upgradeable until a key is given up
  ([forkproof.md](forkproof.md), section 2).
- A rule's level decides how hard a hit counts. A hit against a scheduled change is a defect. A hit against a
  candidate is a defect for an immutable contract too, because it cannot adapt later. A hit against a research
  direction or a speculation is written down and is not a defect.

## 2. The greps

Run them over the shipped source. Set `SRC` to the project's own folder: `src` in most Foundry projects, `contracts`
in most Hardhat projects. A hit is a lead, not a finding, and an empty result is not a proof: read the code around
every external call even when nothing matched.

```bash
SRC=src                                                    # the shipped source only
g() { grep -rnE --include='*.sol' "$@" "$SRC"; }           # ripgrep takes the same patterns: rg -n -g '*.sol'

# Rule 1: gas. An ERC-20 `transfer(to, amount)` is no stipend: keep the `.transfer(` hits that take one argument.
g 'gasleft|\{[^}]*gas *:|\.transfer\(|\.send\(|_GAS\b|GAS_'
g 'gas\(\)|(call|staticcall|delegatecall)\( *[0-9]'        # assembly: gas() only as the gas argument of a call
g 'constant +[A-Z_]*MAX|for *\(|while *\('                 # loops, and the constants that may bound them
# Rule 2: calls whose failure may not propagate
g '\btry\b|\bcatch\b'
g '\( *bool +[A-Za-z_]+ *,'
g '(call|staticcall|delegatecall)(\{|\()'
# Rules 3 and 4: probes, learned facts, reads with a default
g '\b_?try[A-Z][A-Za-z]*\('
g -i 'probe|learn|unknown|supportsInterface|return 0;'
# Rule 5: refunds, and storage flags set and reset in one call
g -i 'refund'
# Rule 6: transient storage
g 'tstore|tload|\btransient\b'
# Rule 7: time
g -i 'block\.number|slotnum|uint(32|40|48)\(block\.timestamp|\* *12\b|per ?block'
# Rule 8: identity
g 'tx\.origin|extcodesize|\.code\.length|isContract'
# Rule 9: signatures, and calls to the precompile 0x01
g 'ecrecover|ECDSA|SignatureChecker|\bpermit|address\((0x0*)?1\)'
# Rule 10: the contract's own native balance
g 'address\(this\)\.balance|selfbalance'
# Rule 11: storage layout. Look for several mappings keyed by the same id.
g 'mapping *\('
# Rules 13 and 14: precompiles, block hashes, proofs, blobs
g -i 'blockhash|blobhash|blobbasefee|prevrandao|block\.difficulty|selfdestruct'
g -i 'address\((0x0*)?([2-9a]|10)\)|sha256\(|ripemd160\(|rlp|patricia'
# Rule 15: children deployed from carried bytecode, and addresses computed from it
g '\bnew [A-Z]|Clones\.|creationCode|create2? *\(|0xff\)'
```

Rule 12 has no grep: build the project and print each runtime's size and deploy cost
([../testing/gas-and-size.md](../testing/gas-and-size.md)).

Three things a grep over the source does not see:

- **Inherited code.** A dependency compiles into the runtime too. Where a rule forbids an instruction, pin the built
  bytecode as well as the source ([../testing/fork-layer.md](../testing/fork-layer.md)).
- **Documents and NatSpec.** Grep them too. A sentence that promises "never reverts the caller", "1/64 is enough",
  "for the refund" or "out of gas is the caller's own" rests on an assumption Glamsterdam breaks, even when the code
  around it is right.
- **Scripts, bots and relayers.** A fixed gas in a deploy script, a signed message or a keeper's configuration breaks
  by the same repricing (INV-4). It is not the contract's defect; it goes into the report on a line of its own.

## 3. The table of inner calls that do not propagate

One row for every inner call whose failure the contract does not propagate: every `try`, every low-level call whose
`ok == false` leads somewhere other than a revert, every `try*` helper on a path that moves or prices value. Fill
every column. "Not read" is an acceptable answer; a blank is not.

| Column | What it holds |
| --- | --- |
| Site | `file:line` and the function |
| What is called | The callee and the function (a token's transfer, a hook, a call of the contract to itself, a probe) |
| On failure | What the contract does next, exactly: what it writes, what it skips, where the value goes |
| Forceable by the caller's gas? | Yes, no, or argued. Yes when the callee can cost more than about 63 times what the frame still has to do after the call (execution gas only, under EIP-8037). Say what the callee would have to cost, measured or argued. When the callee creates state, add that the state budget of a frame transaction can force it however cheap it is (EIP-8141, scheduled for Hegotá, spec Draft). |
| What is left, and who can act later | Where the value rests after the failure branch; which call (and whose, paid or not) can complete the step later; what was stored |
| Class | REVERTS, TOLERATED, or DECIDES FOR GOOD ([forkproof.md](forkproof.md), section 3) |

Then, for every row not in class REVERTS, answer three questions in one line each:

1. **Who is refused if the call simply reverted?** The carrier's caller, a stranger whose liquidation carried the
   step, a keeper. This is the cost of the default at that place.
2. **Can the failure last?** A token that refuses forever, a cap in another protocol that never lifts. A lasting
   failure under a strict call blocks that path for good; say who could unblock it.
3. **Can the decision be taken before the call?** From state the contract already holds, or from a fact the party
   declares. If yes, that is the shape the default asks for.

The table is the third section of the project's `audit/FORK-EXPOSURE.md`; a filled row is in
[../working/filled-documents.md](../working/filled-documents.md#fork-exposuremd).

## 4. Proving a row with a test

A row's class is a claim, and a test proves it. For every row whose class is TOLERATED or DECIDES FOR GOOD:

- **The attacker is a caller that caps the gas of its own frame.** In the test, a helper contract (or the test itself)
  calls the entry point with a chosen gas limit. A gas cap in a TEST is the harness, not the contract: it is how a
  real caller chooses its transaction's gas.
- **Sweep the caps.** Step or bisect the cap over the whole range between "the transaction does not land" and "the
  callee succeeds". The interesting window is where the transaction lands and the inner call fails. Record the window
  in the test's notice as the engine's figures (section 5).
- **Put the control in the same test body.** Snapshot, run the honest call at ample gas, measure, revert to the
  snapshot, run the capped call, measure, compare. Without the control, a difference is unproven.
- **Use a callee that is expensive for a reason of its own**, not a mock that reverts: a token whose call costs a
  chosen amount, so that the only lever is the caller's gas. Also test a callee that REVERTs and one that HALTS: under
  EIP-8037 they give back different gas.
- **Write the guarantee about the OUTCOME, not the mechanism.** "A later withdrawal at ample gas is paid the same as
  the control" holds whether the fix makes the probe strict, moves it before the call, or lets the token declare the
  fact. "The probe's try/catch is gone" holds for one fix only. A guarantee test must be satisfiable by every
  candidate fix, including a fix that makes the call revert; check that before you keep it.
- **Two tests per finding**: the bug proof (green while the defect exists) and the permanent guarantee test (red while
  it exists, green once fixed, body unchanged). See [../audit/findings.md](../audit/findings.md).

A sketch of the sweep, for a vault whose `exitFor` pays the owner and credits what the owner's wallet refuses (the
exact skeletons are in [../testing/templates.md](../testing/templates.md)):

```solidity
/// @notice Whoever presses `exitFor`, with any gas limit, the owner ends with what an ordinary exit pays it.
function test_VLT12_anyGasLimitLeavesTheOwnerWhole() public {
    uint256 start = vm.snapshotState();

    // the honest control, in the same body: ample gas
    vm.prank(keeper);
    vault.exitFor(owner);
    uint256 honest = _collect(owner);
    vm.revertToState(start);

    uint256 landed;
    uint256 refused;
    for (uint256 cap = 60_000; cap <= 3_000_000; cap += 20_000) {
        vm.prank(keeper);
        (bool ok, ) = address(vault).call{gas: cap}(abi.encodeCall(vault.exitFor, (owner)));
        if (ok) {
            ++landed;
            assertEq(_collect(owner), honest, "a capped caller changed what the owner receives");
        } else {
            ++refused;
        }
        vm.revertToState(start);
    }
    // the sweep crossed the edge; without these two lines a sweep that never lands would pass
    assertGt(landed, 0, "no cap landed");
    assertGt(refused, 0, "no cap was refused");
}

/// The owner's wallet once it has also withdrawn everything the vault credited to it.
function _collect(address who) internal returns (uint256) {
    vm.prank(who);
    vault.withdrawOwed(asset, who);
    return asset.balanceOf(who);
}
```

The guarantee does not assert that the starved window exists: a vault fixed to revert has none, and the test must stay
true for it. The assertion that the window is reached belongs to the bug proof, or to the test that pins the tolerated
outcome of a place that stays.

## 5. What a local test engine cannot show

- **Run the fork's own rules.** Use an engine that runs them (for Glamsterdam, Foundry 1.10.1 or newer with
  `hardfork = "amsterdam"`: EIP-8037's state gas beside the regular gas, EIP-8038's prices, EIP-2780's intrinsic gas,
  EIP-7976's calldata floor). Every gas figure it prints is ITS figure: write "the engine's figure" beside every
  number. A figure built by adding a fork's deltas to an older engine's figures is an estimate, not a measure.
- **No state-gas reservoir by default.** By default the engine enforces no 2^24 cap (EIP-7825) on a test, so no
  reservoir forms, and a call a test sends with a gas limit pays its state gas out of that limit.
  - Compare a local figure with 2^24 on its REGULAR gas only, and argue the reservoir's effect from the EIP's text
    ([glamsterdam.md](glamsterdam.md), section 3): the reservoir passes whole to the callee, and a reverting callee
    gives its state charges back, so only the EXECUTION part of the work after the call must fit in the 64th the frame
    keeps.
  - A separate Foundry profile forms the reservoir (`enable_tx_gas_limit = true`, `gas_limit = 4294967295`,
    `isolate = true`), with two limits: any cheatcode call removes the reservoir from every later call of the test,
    and a contract whose code costs more than 2^24 of state gas cannot be created there. So build the world and write
    its state under the default profile, and load that state under this one.
  - Where the answer matters, measure it as real transactions on a local fork of a chain that runs the fork's rules,
    at gas limits on both sides of 2^24. `eth_call` forms no reservoir on any client; `eth_simulateV1` with validation
    does. Do not convert local figures into chain figures.
- **One test is one transaction unless it is isolated, and the project says which.** With `isolate = false` written
  in `foundry.toml` the calls inside one test share transient storage and warm accounts, as if in one transaction;
  `vm.warp` moves time inside it. Do not rely on forge's own default: forge 1.10.1 isolates a project that has no
  such line (measured on 2026-12-24), earlier releases did not. A test that prices a call runs isolated
  (Foundry's inline `/// forge-config: default.isolate = true`), so each of its top-level calls is a transaction of
  its own. A mark keyed to the second behaves differently in a test that warps than on chain; say which your test
  relies on.
- **No frames.** No released engine read here runs EIP-8141.
  - "Several frames in one transaction" is approximated by several calls from one test that is not isolated, which
    keeps transient storage between them (what several calls inside ONE frame see). The spec's Draft discards
    transient storage between frames: test that reading separately (an isolated test, or the slots cleared by hand
    between calls) if a mark depends on it.
  - A frame also carries a budget for new state that the signer writes, with no reservoir. No engine enforces it. A
    test shows what an entry point does when the budget runs out with a mock callee that asks a budget contract before
    each new slot and halts when the budget is spent.
- **No mainnet block gas limit.** A deploy figure is checked against a chain's limit outside the engine.

## 6. The other rules

For rules 5 to 15, and for rule 1's hits that belong to no inner call, the greps of section 2 are the table. List each
hit with the rule it touches, the level of the change behind it, and one of:

| Verdict | Meaning |
| --- | --- |
| KEPT | the code already follows the rule |
| EXPOSED | the code relies on what the change breaks |
| CHOICE | the design has two right answers; both are written out, as in [forkproof-rules.md](forkproof-rules.md), rule 8, with the reason for the one taken |

A hit of rule 3 or rule 4 on a path that moves or prices value is a row of section 3's table. In a view or a metadata
function it is KEPT.

## 7. The report

1. **What was searched**: the commit, the greps, the files read in full, the files not read.
2. **The table** of section 3, every row, with the three answers per row not in class REVERTS.
3. **The rules kept**, each with the grep that shows it.
4. **The rows by class**, DECIDES FOR GOOD first, each with its test (or "argued, not measured").
5. **The exposures that are not code**: the deploy cost against block gas limits, shared callers, documents and
   NatSpec that promise what the roadmap breaks, fixed gas in scripts and bots.
6. **What the engine could not show**, and which figures are the engine's.
7. If nothing is found, say what was searched; never call the code safe.

Every sentence of the report names who acts (the caller, the token, the contract, the protocol it calls, Ethereum's
own rules), says what is left after a failure and whether the call can be made again, and carries the level and the
date of any roadmap fact it uses. Then bring `audit/FORK-EXPOSURE.md` in step with the report in the same change.
