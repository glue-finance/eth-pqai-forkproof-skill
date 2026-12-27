# Gas and size: measured, never estimated

**What this file is for:** how to measure what a call costs under the rules of Glamsterdam, how to keep the figures in
a ledger that is generated and never typed, the gate on contract size and deploy cost, and what a local engine cannot
show.
**Open next:** [../forks/gas-long-run.md](../forks/gas-long-run.md) for how to write cheap code, and
[../forks/glamsterdam.md](../forks/glamsterdam.md) for the rules behind the prices.

## Contents

1. The rule, and why
2. The three figures of a transaction
3. The prices, with their level
4. How one call is measured
5. Isolation, and why the project writes `isolate = false`
6. Which calls to measure
7. Loops and lists
8. The controls of the meter and of the engine
9. The ledger
10. The size gate and the deploy cost
11. What a local engine cannot show

## 1. The rule, and why

A gas figure anybody relies on comes from the real entry point of the built contract, sent as a transaction of its own
to an engine that runs the fork's rules, and read back from that engine.

An estimate built from a price table leaves out what surrounds the work: the dispatcher, the memory, the reads of the
callee, the second write of a word you thought was written once. It also carries the error of each price it uses.
Under EIP-8038 a changed slot costs 7,200 more when it was warm and 7,100 more when it was cold, so one figure used
for both is wrong for one of them, and the error is multiplied by the number of slots.

Until a figure is measured, write "not measured". A plausible number is worse than none, because people build on it.

## 2. The three figures of a transaction

Glamsterdam splits gas in two and changes the refund, so one number no longer describes a call.

| Figure | What it is | What it is compared with |
| --- | --- | --- |
| Regular gas (the EIPs say execution gas) | everything but new state; it includes the intrinsic gas, and the calldata floor when the floor is higher | 2^24 = 16,777,216, the most one transaction may use (EIP-7825) |
| State gas | the price of new storage slots, new accounts and new code (EIP-8037) | what the sender attaches above the regular gas, and the block's gas limit |
| Refund | given back at the end for cleared slots, at most a fifth of the gas used (EIP-3529) | nothing: never rely on it |

What the sender pays, in gas units:

```
paid = max(regular + state - refund, floor)
```

`floor` is the calldata floor of EIP-7976. EIP-7778 changes what a BLOCK counts (refunds are not subtracted there),
not what the sender pays.

## 3. The prices, with their level

Checked 2026-12-22. Every price of this table is scheduled for Glamsterdam. The EIPs are Last Call, not Final, so a
constant can still change: after a change, run the ledger again.

| Rule | EIP | Price |
| --- | --- | --- |
| One byte of new state | 8037 | 1,530 state gas |
| A new storage slot (64 bytes) | 8037 | 97,920 state gas |
| A new account (120 bytes) | 8037 | 183,600 state gas |
| Deployed code | 8037 | 1,530 state gas per byte, plus `6 * ceil(len / 32)` execution gas |
| A slot created and cleared in one transaction | 8037 | its 97,920 come back at once |
| The first change of a slot | 8038 | 10,100 when warm, 12,100 when cold |
| A cold account, a warm access | 8038 | 3,000 and 100 |
| A cold storage read | 8038 | 2,100 |
| A cleared slot | 8038 | a refund of 11,616 |
| A plain call to an existing contract | 2780 | 15,000, and 6,000 more when it carries value |
| Calldata | 2028 | 4 per zero byte, 16 per other byte |
| The calldata floor | 7976 | 64 per calldata byte, over the same 15,000 (21,000 with value) |
| An access list | 7981 | 1,280 more per address and 2,048 more per storage key |

A new slot therefore costs far more than any other thing an ordinary call does. Read the ledger's `state` column
first: divided by 97,920, it says how many slots the call left behind.

When a transaction attaches nothing above 2^24, state gas is paid out of the ordinary gas, and one fresh slot can need
110,020 gas in the frame that writes it (2,100 + 10,000 + 97,920; ChainSecurity, 2026-10-13).

## 4. How one call is measured

`test/kit/GasMeter.sol` does it; the exact shape of a ledger test is in [templates.md](templates.md).

1. **Set the engine's rules**: `hardfork = "amsterdam"` in `foundry.toml`, on a forge version that runs them. At the
   time of writing the figures of these references were measured on forge 1.10.1.
2. **Build the world, then warm it.** The first deposit, the first harvest and the first reward of an asset create
   words that everybody shares afterwards. A row measured on the first call prices the warm-up. Make the flow once,
   then measure the second time, and give the first time its own row.
3. **Send the call from the test function's own body.** The engine makes a transaction only of a call the test itself
   makes. The same call made inside a helper contract, or inside a function the test calls on itself, is a frame of
   somebody else's transaction and reads lower: on forge 1.10.1 the creation of one slot read 12,760 regular gas as a
   frame and 28,104 as a transaction. An internal function of the test is fine.
4. **Read what the engine reports** (`vm.lastFrameGas()`): the regular gas with the intrinsic gas, the state gas, the
   refund. Nothing is added by hand but the sum of section 2.
5. **Count beside it**, from the state-diff recording: accounts met cold, slots changed, slots created, slots cleared.
   A figure says that a call became dearer. The counts say why. The meter takes them with every figure and names each
   created slot by contract. The recording changes no figure (section 8).
6. **Print one line per call** (section 9).

**No metering cheatcode in a test that prices a call.** After `vm.pauseGasMetering` (also once it is resumed) or
`vm.resetGasMetering`, in the test or in its `setUp`, forge 1.10.1 drops the gas and the refund of every inner call
whose refund is larger than its gas. The figures of that test are then wrong, and nothing says so.

Do not pin a `gasleft()` difference. Inside a test it measures a frame, and under EIP-8037 `gasleft()` does not see
the reservoir and can rise during a call.

**A gas limit in a test is not a transaction's gas limit.** In an isolated test, the gas a call is sent with is the
gas its execution may use: the engine does not take the intrinsic gas out of it. Add the intrinsic gas before you call
such a figure a transaction's gas limit, or compare it with 2^24. The meter does it: `GasMeter.measure` with a
`gasLimit` takes a transaction's limit, measures the intrinsic gas and sends the call with the rest. Read from it
whether the call LANDS, and take the figure from the same call with ample gas: the engine never reports more than the
gas a call was given, so near its limit a call that lands reads too low.

## 5. Isolation, and why the project writes `isolate = false`

Foundry can run the calls of a test in two ways.

| | Not isolated (`isolate = false`, what the project writes) | Isolated |
| --- | --- | --- |
| The calls of one test | run in one context, as if they were one transaction | each call the test makes is a transaction of its own |
| Transient storage | stays from one call to the next | cleared between calls |
| Accounts and slots | warm after the first touch | cold again at each call |
| The "original" value of a slot | the one at the start of the test | the one at the start of the call |
| Gas read after a call | a frame's | a transaction's |

The project writes `isolate = false` in `foundry.toml` because that is the harder setting for correctness. A lock or
a mark that an entry point forgot to clear in transient storage is still there for the next call, exactly as it is for
a contract wallet that makes two calls in one transaction. With isolation everywhere, that bug is invisible.

The line is written, never left out. Forge's own default differs between releases: forge 1.10.1 runs a project with
no `isolate` line isolated (measured on 2026-12-24), earlier releases did not. `forge config | grep '^isolate'` prints
the value in use, and `review.py --check` names a Foundry project whose `foundry.toml` does not say it.

A test that prices a call asks for isolation, on the smallest thing that needs it:

```solidity
/// @notice VGS3: the gas of a second withdrawal from a warm vault, as a transaction of its own.
/// forge-config: default.isolate = true
function test_VGS3_gasOfAWithdrawalFromAWarmVault() public {
```

A test that reads a transient word after a call stays not isolated; it prices that call in another test.

Run the whole suite once with `forge test --isolate` before a release and read each red. It is either a test that
needs two calls to share a transaction, which its notice should say, or an app that relied on it without knowing.

## 6. Which calls to measure

- **The heaviest real shape first.** For each entry point, the largest call an honest user can send: the most assets
  the app accepts, the longest unclaimed time, the position with every option set. That row says whether the call fits
  under 2^24 at all.
- **Then the usual shape**, which is the one users pay for every day, and the first-time shape (a new user, a new
  asset).
- **Every payer.** The keeper's call, the call a stranger can press, the callback that runs inside somebody else's
  transaction and that they pay for.
- **The exit after a long silence.** If the cost of leaving grows with time or with other people's activity, somebody
  will one day be unable to leave. Measure it after one period and after many.
- **Other people's data.** Run the same call with 1 and with 50 other users in the app. The counts of accounts and
  slots must be equal; if they are not, strangers can make a user's call dearer.
- **One set of rules: Glamsterdam's.** Every figure is measured under them, and a figure of the rules before it is not
  kept beside it: two numbers for one call make a reader choose the wrong one. Only an app on a chain that has not
  adopted Glamsterdam (some layer 2) keeps a second table for that chain (section 9).

**Real shapes, not constructed ones.** Lead a report with what an ordinary user pays. A worst case that needs a
hundred assets nobody lists is a limit to state, not the price of the app.

## 7. Loops and lists

**Measure anything that loops at two lengths** and report the difference divided by the number of items:

```
per item = (gas at 40 items - gas at 10 items) / 30
```

The page Gas finds the two by their texts in the ledger: the same words with another number, `harvest, 1 holder` and
`harvest, 50 holders`, whatever the ids. Two rows worded differently are not seen as a pair.

One length hides the fixed part of the call in the per-item cost. Three lengths show whether the cost is a line at
all: if 10 to 20 costs less per item than 20 to 40, something inside the loop grows (memory, a nested loop), and the
largest size must be measured, not extrapolated.

**Find the longest list that LANDS, not the one whose gas is under the cap.** A transaction that carries 2^24 of
regular gas lands with `N` items and does not land with `N + 1`. The gas used does not tell you that. Every inner call
is given at most 63/64 of the gas its caller has left, and the 1/64 kept back pays for nothing inside it. So a list
can use less than 2^24 and still run out of gas in one of its calls, sooner the more calls stand around it. A sum of
gas under the cap promises users a length that fails.

The kit's meter searches it. Write an internal function of the test that returns the transaction for `n` items and pass
its name:

```solidity
/// @dev One transaction that pays `n` holders.
function _payments(uint256 n) internal view returns (GasMeter.Sent memory sent) {
    address[] memory to = new address[](n);
    for (uint256 i; i < n; ++i) to[i] = address(uint160(0xA0000 + i));
    sent = GasMeter.Sent(alice, address(app), 0, abi.encodeCall(app.payMany, (to)));
}

/// @notice VGS8: how many holders one payment call can serve.
/// forge-config: default.isolate = true
function test_VGS8_theLongestPayment() public {
    (uint256 most, GasMeter.Gauge memory g) = GasMeter.longest(_payments, 1, 1_500);
    emit log_string(GasMeter.capLine("VGS8", "payMany, new holders", most, g));
    assertGe(most, 100, "VGS8: the 100 holders the interface lets a user pick");
}
```

- It sends real transactions and looks only at whether each one lands. It starts from the length two short lists
  predict, walks to the edge and halves the space around it.
- `lo` must land and `hi` must not. When the longest list still lands, the meter refuses to answer: that edge would be
  the size of your test, not the app's.
- Everything one test sends comes out of the gas forge gives that test (2^30 unless `gas_limit` is set). A search that
  needs more is refused with that reason: bring `lo` and `hi` closer.
- **State gas.** On a chain the sender attaches it above 2^24, and every inner call receives it whole. A default forge
  run keeps no such reserve (section 11), so the state gas of the list is attached to the same limit and inner calls
  hold back 1/64 of it too. What lands here lands on a chain. A list that creates no state, or that the called
  contract walks itself, gets the same length on both. Behind several contracts that pass the call on, the length
  found is shorter than a chain's.
- `gas_table.py` writes what it finds into a table of its own, "What fits one transaction".

**When you do not search**, compare a call's regular gas with three quarters of 2^24 (`GasMeter.SURE_FIT`, 12,582,912).
Under it a call lands with up to 18 calls one inside the other, because (63/64)^18 is above 3/4. Between that and 2^24,
send it with a limit and see.

Then decide what the user does with more items: page through them, or split the call. An app whose list grows by other
people's actions, on a path that somebody must be able to call, has a finding and not a gas figure
([../audit/bug-classes/07-dos-and-griefing.md](../audit/bug-classes/07-dos-and-griefing.md)).

**Find the least gas limit that lands** the same way. At one unit under it the call reverts whole, and at every limit
between the least and an ample one it lands with the same result. If some limit in between gives a third outcome (the
call lands and a step inside it was skipped), a stranger who presses that entry point can choose it
([../forks/forkproof-rules.md](../forks/forkproof-rules.md)).

## 8. The controls of the meter and of the engine

A meter is code, so it has tests of its own:

- The same call sent directly, from the same snapshot, with no meter and no recording: regular gas, state gas and
  refund equal the meter's to the unit.
- Pairs of calls that differ by one priced thing, held against the EIPs' constants: a new slot against a changed one
  (97,920 of state gas more), a changed slot against an unchanged one (10,000), a cold account against a warm one
  (3,000 - 100), value against no value (6,000), a calldata byte that is not zero against a zero one (16 - 4), the
  calldata floor (64 a byte).
- A call to the meter from a test that is not isolated is refused.
- The counts of a call whose slots you can count by hand.
- A transaction whose gas limit is exactly what a call used lands, and with one unit less it does not.

One of these controls has a row of its own in the ledger, a plain payment of the coin, `coin transfer`, which must read
21,000: the page Gas looks for it. A project whose controls live in a suite that prints no row names that suite in
`.forkproof/gas.json` (`{"evidence": {"meter": ["GasMethodTest"]}}`), and the page then says that the project has its own.

Send the unmetered calls of a control before the first metered one. A meter that disturbs the engine for the rest of the
test would otherwise spoil both sides alike, and the two would still be equal.

**The engine's own prices** have a check too. `assets/probe/test/Prices.t.sol` measures what the engine charges for a
new slot, a changed one, a cold and a warm access, a cleared slot, calldata and its floor, and deployed code, and
holds each against the constant of its EIP, read on 2026-12-22:

```bash
cp -R <skill>/assets/probe /tmp/probe && cd /tmp/probe && forge test --match-contract PricesTest -vv
```

Run it once with the version of forge you measure with, and again after an update of forge or of an EIP. A red says that
the engine and the text differ, and no figure of that engine is quoted before it is known which one is the fork's.

These controls show that the meter reports the engine's transaction and that the engine prices as the EIPs say. They do
not show that it prices exactly like a mainnet client: it is one implementation of the rules.

## 9. The ledger

Each measured call prints one line, and a script turns the lines into the table of `audit/GAS-COSTS.md`:

```
GAS|<id>|<what>|<regular>|<state>|<refund>|<paid>|<cold>|<changed>|<created>|<cleared>
+ <contract> <slot>
GASCAP|<id>|<what>|<longest list>|<regular gas at that length>
```

`GasMeter.line` writes the first form, with the four counts of section 4 at its end, and one `+` line for each slot
the call created, under the contract's label (`vm.label`) or its address. A line with no counts is valid too.
`capLine` writes what `longest` found.

One more cell at the end of a `GAS` line, `landed` or `refused`, says how the measured call ended. Write it for a call
that reverts, because the text cannot say it: "withdraw to a wallet that refuses it" may be a call that landed and
credited the wallet, or a call that reverted. A row marked `refused` never gives a function its figure:

```solidity
emit log_string(string.concat(GasMeter.line("VG4", "withdraw, too early", g), g.ok ? "" : "|refused"));
```

```bash
forge test --match-path 'test/gas/*' -vv              # prints the lines, to look at them
python3 <skill>/scripts/gas_table.py --diff           # after a change: what moved against the kept ledger; writes nothing
python3 <skill>/scripts/gas_table.py                  # runs the same tests, keeps the lines, writes the tables
python3 <skill>/scripts/gas_table.py --check          # runs nothing: are the tables, the rules and the code in step?
```

- **One table, under Glamsterdam's rules.** The script runs the tests with `FOUNDRY_HARDFORK=amsterdam`, whatever
  `foundry.toml` says, and names the rules above the table. It uses a later fork when `foundry.toml` names one. A ledger
  measured under older rules is reported as out of date. Only for a chain that has not adopted Glamsterdam,
  `--rules <hardfork>` keeps a further table for that chain, in `audit/gas/ledger-<hardfork>.txt` and under its own
  heading.
- **The table is generated.** A figure copied by hand is wrong after the next change, and nobody can tell which ones
  are. A test that prints several measured calls gets one row for each.
- `<what>` begins with the entry point's name and then says the shape: which asset, how many, warm or first time
  (`withdraw, warm vault, one holder of three`). "withdraw" alone cannot be compared with anything, and the test plan
  finds an entry point's row by the name the text begins with. When two contracts have the function, one that inherits it
  included, begin with the contract's name (`Coin.transfer, first time`): a row that could be of either counts for none.
- A function measured in several situations has no single price, and the page shows the cheapest and the dearest. Name the
  row people pay on most days in `.forkproof/gas.json` ([../working/own-documents.md](../working/own-documents.md)) and it
  shows that one. The mixes of the same file decide the page's grade: write how people really use the app.
- **Read the created slots.** They stay under each row in `audit/gas/ledger.txt`. Each costs 97,920 of state gas, and a
  slot of the token is not your contract's cost, though your user pays it.
- The script writes beside the table the forge version, the rules, the compiler, the optimizer setting and the commit.
- A row you could not measure again is marked as not measured again. It is never corrected by arithmetic.
- **After a change, `--diff` before you write.** It measures again and prints each row that moved, in gas and in
  percent, with the counts that moved, and a list that became shorter. It exits 1 when a row is dearer and no reason
  is written for it. Make the call cheaper, or write the reason in `audit/GAS-COSTS.md`, outside the tables, on a line
  that names the row and its new figure:

  ```
  Dearer: VG6 now 194,500, because a deposit checks the cap.
  ```

  The figure ties the reason to this change, so an old reason never excuses a new cost. Then run the script without
  `--diff`; from then on the line has done its work and can go.
- Expect small moves elsewhere: with solc 0.8.39 and the IR pipeline a function is found by comparing selectors one
  after another at 22 gas each, so a changed signature moves other functions by steps of 22.
- **Assert relations; pin only what is quoted.** A gas test asserts that the call landed, that it fits one
  transaction, and how one figure stands to another. It pins a figure only when a document or an interface shows that
  figure to people, with a width and the reason for the width, so that a change of cost is seen on the day it lands. A
  pinned figure is Glamsterdam's, and its test runs under those rules whatever the command says (`/// forge-config:
  default.hardfork = "amsterdam"`). Both forms are in [templates.md](templates.md), section 6.

## 10. The size gate and the deploy cost

```bash
forge clean && forge build
python3 <skill>/scripts/check_sizes.py           # exits 0 when every contract is under its limits
```

The limits (EIP-7954, scheduled for Glamsterdam, Last Call; Checked 2026-12-22):

| | On a chain without EIP-7954 | On a chain with it |
| --- | --- | --- |
| Runtime code | 24,576 bytes | 65,536 bytes |
| Creation code with its constructor arguments | `0xC000` bytes | 131,072 bytes |

A contract above 24,576 bytes deploys only on a chain that runs EIP-7954, and every layer-2 chain adopts it on its own
date. If you deploy on several chains, the smallest limit among them is yours.

**Size has a price of its own.** Deploying a runtime of `len` bytes to a new address costs

```
(len + 120) * 1,530 state gas        [derived from EIP-8037's constants]
```

beside the regular gas of the constructor, which stays under 2^24, and 97,920 state gas for each storage slot the
constructor creates. The figure covers the code and the new account (the 120 bytes). A runtime of the full 65,536
bytes needs about 100.5 million state gas [derived]. `check_sizes.py` prints this figure for every contract; a
measured deployment on forge 1.10.1 reports the code and the slots and leaves out the account's 183,600 (section
11).

**The block must hold the whole transaction.** A transaction is included only when its gas LIMIT fits the state gas
the block has left. So the chain's block gas limit must be above what the deployer attaches, not only above what is
billed, and a tool that adds a margin of 30 percent to its estimate asks for that much more room.

- Ethereum's block gas limit is 60,000,000 (mainnet block 26,685,759). At that limit a runtime of up to about 38,600
  bytes deploys [derived]. Validators move the limit by at most about 1/1024 a block. **GAP:** no text sets mainnet's
  limit after the fork.
- Hoodi's block gas limit is 200,000,000, so a deployment that lands there can still be too large for mainnet. Compare
  each contract with the limit of each target chain, on the day of the deployment.
- The four major clients' transaction pools accept a transaction of at most 128 KiB, so a creation near the size limit
  does not travel through the public pools (pull request #12900, open since 2026-12-10).

**What the gate reads, and what it must not trust:**

- It reads the artifacts of the build that ships, after a clean build of the whole tree. A contract compiled alone can
  differ by some bytes ([compiler-pitfalls.md](compiler-pitfalls.md)).
- A linked library is a contract of its own, with its own limits and its own deploy cost.
- Foundry's `code_size_limit` is not the gate. It has to be above your largest test contract, so it lets your own
  contract through too. A `CREATE` made inside a test meets no size limit either.
- Keep headroom and write it down (the smallest distance of any contract to its limit). When the gate turns red, move
  code that reads and computes into a contract or library of its own, and leave the code that moves value where it is:
  a split for size should not add a trust boundary around the funds.

## 11. What a local engine cannot show

Say these beside the ledger, so that nobody takes a local figure for more than it is.

- **The reservoir.** On Glamsterdam a transaction may attach more than 2^24 gas. What is above is a reservoir that
  pays for state gas, and every called contract receives it whole. A default Foundry run does not enforce the 2^24
  cap, so it forms no reservoir: a call that a test sends with a gas limit pays its state gas out of that limit.
- **A run that does form it** needs a profile of its own:

  ```toml
  [profile.reservoir]
  enable_tx_gas_limit = true
  gas_limit = 4294967295
  isolate = true
  ```

  Measured on forge 1.10.1: the calls a test makes before its first cheatcode call receive the test's whole reservoir,
  and any cheatcode call removes it from every later call; the size of the reservoir cannot be chosen; and a contract
  whose code costs more than 2^24 of state gas (about 10.8 KB) cannot be created there. So the work has two steps:
  build the world under the default profile and write its state to a file (`vm.dumpState`), then load it under this
  profile (`vm.loadAllocs`) and call. The other way is to send real transactions to a local node that enforces the cap
  (`anvil --hardfork amsterdam --enable-tx-gas-limit`), or to a public testnet that runs the fork.
- **Estimates over RPC.** `eth_call` forms no reservoir on any client. `eth_simulateV1` with validation does.
- **A new account.** Foundry charges nothing for it when a test sends the native coin to an address that does not
  exist as a transaction of its own. The EIP charges 183,600.
- **The block.** A local run holds a call against no block gas limit unless you set one, and nothing competes for the
  block's state gas.
- **Prices of later forks.** A figure measured today holds for the rules of the engine that ran it. Which later
  changes would move it, and how firm each one is, is in [../forks/gas-long-run.md](../forks/gas-long-run.md). Every
  figure stays in tests and documents and never enters the bytecode, so that a new price needs a new run and not a new
  contract.
