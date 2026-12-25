# Landmarks: what a token transfer, a Uniswap swap and an OpenSea sale cost

The review app's Gas page says what a function costs in calls everybody knows: "150% of a token transfer". This small
Foundry project measures those calls. It copies Ethereum mainnet at one block, sends each call to the real contract as a
transaction of its own, and prints what the engine says it used, under Glamsterdam's rules.

The results are in `app/knowledge/gas.json`. You need this folder only to measure them again: after an upgrade, or when a
landmark no longer looks like what people send.

## Run it

You need Foundry 1.10.1 or newer (an older one does not know Glamsterdam's rules) and the address of a mainnet node that
still holds the state of the block. Copy the folder to a temporary place first, so that nothing is built inside the skill.

```bash
cp -R <skill>/assets/landmarks <a temporary folder>/landmarks && cd <a temporary folder>/landmarks
export LANDMARKS_RPC=<your mainnet node>
export LANDMARKS_BLOCK=26707658

FOUNDRY_HARDFORK=amsterdam forge test -vv | grep 'GAS|'
```

A line reads `GAS|what|regular|state|refund|paid`:

- **regular:** gas for running the call, the transaction's own 21,000 included;
- **state:** gas for the new storage it creates, a kind of its own since Glamsterdam (EIP-8037);
- **refund:** what comes back for storage it cleared;
- **paid:** regular plus state, less the refund.

## What it sends

| Test | Call | Contract | On the page |
| --- | --- | --- | --- |
| L1 | one ETH to a wallet | none | the control: it must print exactly 21,000 |
| L2 | 100 USDC to a wallet, twice | USDC | **the token transfer** (the second one: the wallet already holds it) |
| L3 | 100 USDT to a wallet, twice | USDT | in the table under the page |
| L4 | one ETH for USDC, twice | Uniswap's Universal Router and V4's PoolManager | **the Uniswap swap** (the second one) |
| L5 | one ETH for USDC, twice | the same router and V3's pool of 0.05% | in the table under the page |
| L6 | one listed Pudgy Penguin bought with ETH, twice | Seaport 1.6 | in the table under the page |
| L7 | one listed Azuki bought with ETH, twice | Seaport 1.6 | **the OpenSea sale** (the second one) |

The second call of each pair is the usual one. The first creates a storage slot that later calls only change, so it costs
more, and Glamsterdam makes that difference much larger.

## When you change a landmark

1. Run the command, and check L1 first: a control that is not 21,000 means the meter is wrong, not the chain.
2. Check that the shape is what people really send. Until 26 January 2027 mainnet charges by the rules before Glamsterdam,
   so run the tests once with `FOUNDRY_HARDFORK=osaka` and compare with real transactions of the days before the block;
   later, compare the figures themselves. The middle one of a few hundred is enough. A landmark cheaper than what people
   really send makes every function look dear. At block 26,707,658 the transfer matched the middle one of 2,018 real USDC
   transfers to 12 gas, and the sale was one of the cheaper ones.
3. Write the figures into `app/knowledge/gas.json` as `[regular, state, refund]`, under `amsterdam`, with the block, the date and the
   version of Foundry, then run `scripts/selftest.py`.
