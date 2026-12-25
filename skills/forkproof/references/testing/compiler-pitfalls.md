# Pitfalls of the compiler, the engine and the fixture

**What this file is for:** the ways a test goes red on a correct contract, or stays green on a broken one, because of
the build, the engine or the cheatcodes. Each one says what you see, why, and what to do.
**Open next:** [framework.md](framework.md), step 0, for the settings, and [rules.md](rules.md) for how to write the
test.

The cheatcodes and settings are Foundry's. The pitfalls of the build (sections 1 and 2) hold for every toolchain that
compiles with the IR pipeline (`via_ir = true`).

## Contents

1. The build
2. Contracts too large, stacks too deep
3. Isolation and transient storage
4. Time
5. Snapshots, mocks, expectations and logs
6. Memory, pranks and names
7. Reading artifacts and bytecode
8. A list to go through when a red makes no sense

## 1. The build

**A stale artifact.** You see: a test passes or fails against code you have already changed. An incremental build can
keep an artifact older than its source, most of all with the IR pipeline. `forge clean` before any run whose verdict
or figure somebody will rely on. An incremental run is for working.

**The bytecode depends on what is compiled with it.** You see: the same contract has another size in a build of one
folder than in the build of the whole tree, by some bytes, and its gas moves a little. With the IR pipeline, the other
sources of the same compiler job can change the output. So:

- Compile the contracts and the tests in one job, as written (`dynamic_test_linking = false`).
- Read sizes and gas from the whole tree after `forge clean`, and deploy from that same build.
- Never compare a figure of one build with a figure of the other.

**One set of optimizer settings.** A second profile that compiles the tests faster, or a setting per contract, makes
the suite run other bytecode than the one that ships. When the whole build is slow, build one folder at a time while
you work ([worlds.md](worlds.md), "Separate layers"), with the same settings.

**Two builds at once.** Two `forge` commands on one project write the same `out` and `cache`, and each can read the
other's half-written artifacts. Run one at a time, or give each its own `FOUNDRY_OUT` and `FOUNDRY_CACHE_PATH`.

**Stripped revert strings.** With `revert_strings = "strip"`, `require(x, "reason")` reverts with no data, in the
contracts and in your scripts alike. A test that expects the text fails, and a script that stops tells nobody why. Use
custom errors everywhere, the deployment plan included.

**A fingerprint at the end of the bytecode.** By default the compiler adds a hash of the sources to each contract, so
an edited comment changes the bytecode. If an address is computed from creation code (CREATE2, a clone factory, a
contract on another chain that predicts an address), turn it off (`bytecode_hash = "none"`, `cbor_metadata = false`)
and freeze that creation code as a fixture that a test compares with each build. When the test turns red, the address
moved: find out why. Regenerating the fixture to turn the test green removes the only warning there is.

**`forge coverage` may not build.** It compiles with other settings, and a project that needs the IR pipeline can fail
there with "stack too deep". Do not change the contracts for it. Write by hand which test reaches which branch for the
code that moves value, and let mutation testing check the list ([invariants.md](invariants.md), section 12).

## 2. Contracts too large, stacks too deep

**"Stack too deep" in a test.** Too many local variables are alive at once. Split the body into helper functions, or
put the values in a struct in memory. Do not turn the IR pipeline off to escape it: the tests would then run other
bytecode.

**"Tag too large", or a test contract the engine refuses.** The test contract has grown past what the compiler or the
engine takes. Move some of the tests into a second contract in the same file, on the same base. The tests keep their
ids, and the tests list still reads them as one subject.

**`code_size_limit`** applies to test contracts too, and it has to be above the largest of them. For that reason it is
not a gate on your own contracts ([gas-and-size.md](gas-and-size.md), section 10).

**An error that appears only in the clean build of the whole tree.** A suite compiles alone and fails with the rest.
Run the whole build before you call a new test done.

## 3. Isolation and transient storage

**Write `isolate = false` in `foundry.toml`; do not leave it to forge.** Forge's own default differs between
releases: forge 1.10.1 runs a project that has no `isolate` line ISOLATED (measured on 2026-12-24: `forge config`
prints `isolate = true`, and a transient word one call of a test writes reads zero in the next call), where earlier
releases ran it in one context. A suite written for one of the two passes or fails for the wrong reason under the
other, so the project says which it is, and `forge config | grep '^isolate'` prints what forge really uses.

With `isolate = false`, all the calls a test makes run as if in one transaction. What follows from it:

- A transient word that an entry point forgot to clear is met by the next call of the test. That is why this setting
  is the project's: it finds the bug.
- A lock kept in transient storage and never released blocks the second call of a test. On a chain it would block the
  second call of a transaction. The red is right.
- An account or slot touched once stays warm, so a gas reading in such a test is not the price of a transaction.

**An isolated test** (`/// forge-config: default.isolate = true` above the function or the contract) makes each call
that the test itself makes a transaction of its own. A transient word is gone by the next call, so a test that reads
one after a call must not be isolated.

**A call made one level down is a frame in both modes.** A helper contract that calls the app, or a test that calls
its own external function, does not get a transaction per call. A test written to imitate several calls in one
transaction does this on purpose; a gas test must not.

**`delete` of a transient variable, with the IR pipeline, before solc 0.8.34.** You see one of two things, by which
`delete` the compiler meets first. Either a lock that is never released (every second call of a transaction is
refused) AND a stored variable of the same type that the lock's `delete` set to zero (a total, an owner). Or a
stored value that its own `delete` leaves as it was, while the transient word is cleared instead. solc 0.8.28 to
0.8.33 with `via_ir = true` give `delete` of a transient variable and `delete` of a storage variable of the same
type one shared helper, so the second of the two clears the other kind of storage. Both outcomes were reproduced on
0.8.28 and 0.8.33 with a contract of two variables and two deletes (2026-12-24); 0.8.34 and newer are correct, and so
is the legacy pipeline. Use 0.8.34 or newer, or write `= 0` in place of `delete`. The review app marks the
combination (`COMP-1`), and a test of two calls in one transaction, in a suite that is not isolated, is what turns
red.

**`forge test --isolate`** runs the whole suite the other way. It is a useful review, not the gate: tests that need
their calls to share a transaction fail there, and rightly.

## 4. Time

**`block.timestamp` can be cached.** You see: two warps in one body, and the second one lands at the first one's time.
Inside one transaction the timestamp cannot change, so the optimizer may read it once and reuse the value, and
`vm.warp(block.timestamp + 1 days)` written twice then moves the clock one day.

```solidity
uint256 private clock; // set to block.timestamp in setUp

function _forward(uint256 dt) internal {
    clock += dt;
    vm.warp(clock); // an absolute time, from storage
}
```

`vm.getBlockTimestamp()` reads the engine's clock without the cache. The same holds for `block.number` and for
`block.chainid` after `vm.chainId`: keep the value you set and use that.

**Move blocks and seconds together** when the app reads both, and at the pace of the chain you mean.

**The first second.** A blank local chain starts at a very small timestamp. A subtraction from `block.timestamp` can
underflow there, and a stored time of zero can look like "just now". Start the world at a realistic date.

## 5. Snapshots, mocks, expectations and logs

What `vm.revertToState` undoes, and what it does not:

| | After the revert |
| --- | --- |
| Balances, storage, code, the clock | as at the snapshot |
| The TEST contract's own storage | as at the snapshot too: an array the test filled later is empty again |
| Local variables of the test | keep their values |
| A mocked call (`vm.mockCall`) | still mocked: `vm.clearMockedCalls()` before the arm that must not see it |
| An expected call (`vm.expectCall` with a count) | still counting, to the end of the test |
| Recorded logs | not part of the state: read them before you revert, so that the logs of the two arms do not mix |

**An expected call counts both arms.** `vm.expectCall(target, data, 0)` in one arm sees the calls that the other arm
makes later. Run the arm that carries the expectation last, or count the calls from `vm.startStateDiffRecording`.

**A reverted call leaves no recorded log.** A test that asserts "no event" after a refused call is green by itself.
Assert the refusal and the unchanged state as well.

**The native coin leaves a log too.** Under Glamsterdam's rules (EIP-7708, scheduled) every transfer of a non-zero
amount of the native coin emits a `Transfer` log from `0xfffffffffffffffffffffffffffffffffffffffe`, and Foundry 1.10.1
emits it. A test that counts the logs of a call, or reads "the last log", is off by one. Filter the logs by emitter.

**A recording inside a helper empties yours.** `vm.getRecordedLogs` takes the logs away. If a helper records too, the
outer test finds nothing. Record once per body.

**A mock answers for everybody.** `vm.mockCall` on a token's `balanceOf` changes the answer for the app, for the
test's own assertions and for the reference model. Match the calldata as narrowly as you can, or use a hostile token
with a switch ([worlds.md](worlds.md)), which leaves the test a way to read the truth.

**An error of the dependency can arrive wrapped.** Some protocols wrap an error raised by a callee into one of their
own. `vm.expectRevert` with the inner selector then fails, and with no selector it accepts any failure. Catch the
bytes, unwrap them in a helper, and assert the inner error.

## 6. Memory, pranks and names

**A struct in memory is assigned by reference.** After `Settings memory b = a;`, writing `b.fee` also writes `a.fee`.
A test that edits `b`, calls, and then asserts "unchanged against `a`" compares a struct with itself. Read a second
copy from the contract, or copy field by field, and remember that an array inside the struct is a reference too.

**A prank is spent by the next call, whatever that call is.** In

```solidity
vm.prank(alice);
vault.withdraw(vault.sharesOf(alice), alice);
```

the argument `vault.sharesOf(alice)` is a call. It runs first and takes the prank, and `withdraw` is then sent by the
test contract. Read the arguments into variables before the prank.

**`vm.expectRevert` binds to the next call as well**, a view included. Put it on the line above the call it is about,
with nothing between them but the prank.

**`makeAddr` makes the same address for the same label.** Two suites that use one label on a copy of a live chain can
meet an address that already holds something. Give labels a prefix of your project, and check that the address holds
no code.

**Names that clash.** Inside an assembly block a name such as `origin`, `number` or `balance` is the instruction, not
your variable. A name the test framework already uses in its base contract stops the build. Rename yours.

**Read a record before you close it.** Once a position is closed, its views answer zeros. Take its key, its owner and
its range before the call that closes it.

## 7. Reading artifacts and bytecode

**Read the build that runs the test.** A structural test that opens `out/Vault.sol/Vault.json` during a run with
`FOUNDRY_OUT=out/vault` reads yesterday's build of another command. Take the folder from the environment
(`FOUNDRY_OUT`, or `out` when it is not set), and let a missing file fail the test. Keep every extra output folder
under `out/`, where the test is allowed to read (`fs_permissions`).

**An artifact can outlive its source.** After a contract is deleted, its artifact stays until `forge clean`. A test
that walks every artifact should skip one whose source is gone.

**A byte is not an instruction.** A search of the runtime for `32` finds constants, operands and data. Walk the code
one instruction at a time ([fork-layer.md](fork-layer.md), section 8).

**A selector you do not find may still be called.** The optimizer can compute a constant from smaller parts, so a
function the contract calls can have its selector nowhere in the bytecode. Search the source, and record the calls of
a real run.

**A linked library is a hole until it is linked.** Its address is a placeholder in the unlinked artifact. The length
is right, and the bytes are not what a chain holds. Compare deployed code, not unlinked artifacts.

## 8. A list to go through when a red makes no sense

1. `forge clean`, and run the one test again with `-vvvv`.
2. Which call reverted, and whose code reverted it? Read it in the trace, before you read the test.
3. Was the prank spent on an argument? Was `vm.expectRevert` spent on a view?
4. Did the clock move as far as you think? Print it.
5. Is a mock from an earlier arm still in place?
6. Is the test isolated, and does it need two calls in one transaction, or the reverse?
7. Does the test pass alone and fail with its neighbours? Look for a shared file, a stored counterexample in `cache/`,
   an environment variable.
8. Does it pass in the folder's build and fail in the whole tree's? Section 1.
9. If the setup is right and the contract did what the trace says, the red is what it looks like. Open the finding
   ([../audit/findings.md](../audit/findings.md)).

And for a green you do not trust: break the line of the contract that the test is about, in a private copy of the
project, and see it turn red on its assertion.
