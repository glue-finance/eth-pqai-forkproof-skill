# The probe

A Foundry project that needs no library. It exists for one job: to measure or test a shape of code when there is no
project to do it in (a question about a pattern, a design in words, a pasted function), so that the answer carries a
figure the engine produced and not an estimate.

## Run it

Copy the folder to a temporary place first: a run writes `out/` and `cache/` beside the sources.

```bash
cp -R <skill>/assets/probe /tmp/probe && cd /tmp/probe
forge test -vv                  # under Glamsterdam's rules (`hardfork` in foundry.toml; forge 1.10.1 or newer)
```

Only for a chain that has not adopted Glamsterdam, put that chain's rules before the command
(`FOUNDRY_HARDFORK=osaka forge test -vv`) and say so beside the figures. P20 to P24 stay on Glamsterdam's rules.

Each priced call prints one line: `GAS|<what>|<regular>|<state>|<refund>|<paid>`, in gas units, where
`paid = regular + state - refund`. The figures are the engine's own, read with `lastFrameGas` after the call was sent
as a transaction of its own (the tests that price a call carry `/// forge-config: default.isolate = true`).

## What is in it

| File | What it holds |
| --- | --- |
| `src/Shapes.sol` | the smallest contract for each shape: a stake kept in one word and in three, three ways to leave, a lock in transient storage and one in ordinary storage, a keeper step guarded by `tx.origin == msg.sender`, and a keeper step anyone may press that pays a second press nothing |
| `test/Probe.t.sol` | `ProbeGasTest` prices the exits, the returns and the two locks (P1 to P7); `ProbeBehaviourTest` shows what the shapes do (P10 to P15) |
| `test/Prices.t.sol` | `PricesTest` checks the engine itself (P20 to P24): what it charges for a new slot, a changed slot, a cold and a warm access, a cleared slot, calldata and its floor, and deployed code, each beside the EIP's constant |

The figures of P1 to P7 are in `references/forks/gas-long-run.md`, section 2, with the date and the versions that
measured them.

## Check the engine's own prices

```bash
forge test --match-contract PricesTest -vv
```

It prints `PRICE|<what>|<the engine's>|<the EIP's>|<the EIP>` and is red when a price is not the EIP's. Run it once with
the version of forge you measure with, and again after an update of forge or of an EIP. The constants were read in the
EIPs' own pages on 2026-12-22 (`references/forks/glamsterdam.md`, section 2), when each EIP was Last Call and none was
Final. When a price differs, find out which of the two is not the fork's before you quote any figure of that engine. A
green run says that this engine prices as the EIPs say. It does not say that a mainnet client does.

## Measure another shape

1. Put the shape in `src/Shapes.sol`, as small as it can be while it still has the property in question.
2. Price it with `_price(what, sender, target, data)` in a test of `ProbeGasTest`, once for each state that changes
   the cost (a payee that holds the token and one that does not, a first call and a second).
3. Run it, and give the figures with what measured them: the forge version, the compiler, the hardfork.

## Limits

- These contracts are not products: nothing checks an allowance, a zero amount or a rounding. Do not deploy them.
- A real contract does more work in each call. Carry over the differences between two shapes, not the totals.
- A local engine is not a mainnet client. Before a figure decides a design, measure the real contract
  (`references/testing/gas-and-size.md`).
- `ProbeKeeper` refuses EIP-8141's shared caller as a payee. The EIP is a Draft: compare the address with its final
  text before a deployment uses the same check.
