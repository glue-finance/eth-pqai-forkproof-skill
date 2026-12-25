# Architecture

**What this file is for:** how the contracts fit together, for somebody who has not read them: what each one is for, who
calls whom, what is stored and who writes it, where value rests, and the path of each kind of call.
**Open next:** [`SECURITY.md`](SECURITY.md) for what the contracts promise, [`WHY.md`](WHY.md) for the reason behind each
choice, [`ATTACK-MAP.md`](ATTACK-MAP.md) for the attacks that were tried.

This file states what is true of the code today, with no history. `check_docs.py` names a function that stands here and is
gone.

## 1. The contracts

One row for each contract, library and interface of the source folder.

| Contract | File | Kind | Built on | What it is for |
| --- | --- | --- | --- | --- |
| `IERC20` | `src/Interfaces.sol` | interface | nothing | The part of ERC-20 the vault uses, for its asset |
| `IERC20Permit` | `src/Interfaces.sol` | interface | nothing | A signed approval (EIP-2612) |
| `IPriceFeed` | `src/Interfaces.sol` | interface | nothing | A price feed in the shape of Chainlink's aggregator |
| `IYieldSource` | `src/Interfaces.sol` | interface | nothing | A contract that sends the vault the yield it earned |
| `Math512` | `src/Math512.sol` | library | nothing | `a * b / d` with a 512-bit intermediate, rounded down or up: every product of the vault goes through it |
| `Vault` | `src/Vault.sol` | contract | nothing | One asset in, shares out. It holds the asset, the books and every entry point |

`src/Errors.sol` declares the six errors of the vault, each once. The interfaces describe contracts that somebody else wrote.

## 2. Who calls whom

A row is one contract that calls another, with the functions the calls stand in. A call through an address the contract
was given names the interface it is made through: what stands behind it is in [`DEPENDENCIES.md`](DEPENDENCIES.md).

| From | To | How | Which functions, and where they are called |
| --- | --- | --- | --- |
| `Vault` | `IERC20` | a call to another contract | `balanceOf` in `harvest`, `_pull`; `decimals` in `constructor`; `transfer` in `_push`; `transferFrom` in `_pull` |
| `Vault` | `IERC20Permit` | a call to another contract | `permit` in `depositWithPermit` |
| `Vault` | `IPriceFeed` | a call to another contract | `latestRoundData` in `usdOf` |
| `Vault` | `IYieldSource` | a call to another contract | `harvest` in `harvest` |
| `Vault` | `Math512` | a library, compiled in | `mulDiv` in `harvest`, `previewDeposit`, `previewWithdraw`, `usdOf`, `_locked`; `mulDivUp` in `harvest`, `_locked` |

## 3. Storage

Every stored variable, and every function that writes it. Two functions in one row change the same state: compare their
guards and the order in which they write.

| Variable | Type | Written by |
| --- | --- | --- |
| `Vault.owner` | `address` | `Vault.constructor`, `Vault.acceptOwnership`, `Vault.renounceOwnership` |
| `Vault.pendingOwner` | `address` | `Vault.offerOwnership`, `Vault.acceptOwnership`, `Vault.renounceOwnership` |
| `Vault.treasury` | `address` | `Vault._write`, which the constructor and `Vault.setSettings` run |
| `Vault.yieldSource` | `IYieldSource` | `Vault._write`, the same |
| `Vault.totalShares` | `uint256` | `Vault.deposit`, `Vault.withdraw` |
| `Vault.totalAssets` | `uint256` | `Vault.deposit`, `Vault.withdraw`, `Vault.harvest` |
| `Vault.lockedYield` | `uint256` | `Vault.harvest` |
| `Vault.fee` | `uint64` | `Vault._write`, the same |
| `Vault.lastHarvest` | `uint64` | `Vault.harvest` |
| `Vault.depositsPaused` | `bool` | `Vault._write`, the same |
| `Vault.capUsd` | `uint256` | `Vault._write`, the same |
| `Vault.sharesOf` | `mapping(address => uint256)` | `Vault.deposit`, `Vault.withdraw` |
| `Vault.creditOf` | `mapping(address => uint256)` | `Vault.takeCredit`, `Vault._credit` |

Written once, by the constructor, into the code: `Vault.asset`, `Vault.feed`, `Vault.ONE_ASSET`.

Constants: `Vault.DEAD_SHARES`, `Vault.MAX_FEE`, `Vault.PRESSER_SHARE`, `Vault.MAX_PRICE_AGE`, `Vault.HARVEST_EVERY`, `Vault.LOCK`.

## 4. Where value rests

At any moment each unit of the asset the vault holds is in one of three places (`VI1` compares them with the token's own
balance after every action of the campaign):

| Where it is booked | When value comes in | When value goes out | What it is |
| --- | --- | --- | --- |
| `Vault.totalAssets` | `Vault.deposit`, `Vault.depositWithPermit`, `Vault.harvest` | `Vault.withdraw` | the holders' asset, the yield still being released included. `Vault.lockedYield` says how much of the last harvest is on that way; it is no fourth place |
| `Vault.creditOf` | `Vault.harvest` | `Vault.takeCredit` | the fee of each harvest, a tenth of it for whoever pressed and the rest for the treasury, until each takes it |
| nowhere | a transfer to the vault with no call, a balance that grew by itself | never | units nobody booked: they change no share, no price and no yield, and they stay in the vault (`VD6`, `VH5`, `VX11`) |

`Vault.totalShares` and `Vault.sharesOf` say how the first row is divided. 1,000 shares belong to nobody and are in the total
only (WHY-3). The vault holds no coin: no function takes it.

## 5. The path of each call

The first five entry points share one lock (`Vault.lock`): it is taken before anything else and given back at the end, so a call
made from inside one of them is refused `Reentrancy` (WHY-6).

### `Vault.deposit`

1. Refuse: deposits closed (`BadState`), an amount of zero or the vault as receiver (`BadInput`).
2. Pull and measure (`Vault._pull`): the token's balance before, `transferFrom`, the balance after. What arrived is what is booked.
3. With a cap set, price the new total with the feed (`Vault.usdOf`) and refuse above the cap.
4. Work out the shares with `Vault.previewDeposit`, the read everybody can ask: the first deposit gives 1,000 to nobody, a later one is priced on the released assets, rounded down.
5. Write `totalShares`, `totalAssets` and the receiver's `sharesOf`, then announce `Deposited`.

The token's code runs in step 2, before the books are written. The lock is what keeps a second deposit out of that moment.

### `Vault.depositWithPermit`

1. Ask the token to take the signed approval. When it refuses, go on: the one place that does (WHY-8).
2. Run `Vault.deposit` whole.

### `Vault.withdraw`

1. Refuse: no shares or the vault as receiver (`BadInput`), more shares than the caller holds (`NoFunds`).
2. Work out the payment with `Vault.previewWithdraw`: the shares' part of the released assets, rounded down.
3. Write `sharesOf`, `totalShares` and `totalAssets`, then announce `Withdrawn`.
4. Pay the receiver last (`Vault._push`). A token that refuses reverts the whole call, and the shares stay.

It reads no feed, no source and no setting, so nothing the owner writes can stop it (WHY-11).

### `Vault.harvest`

1. Refuse: no yield source, or less than an hour since the last harvest (`BadState`).
2. Read the token's balance, call the source, read the balance again. The difference is the yield.
3. Write the time and the yield of this harvest together (WHY-7), and add the holders' part to `totalAssets`.
4. Credit the presser and the treasury (`Vault._credit`), then announce `Harvested`. Nobody is paid here (WHY-5).

### `Vault.takeCredit`

1. Refuse an account with no credit (`NoFunds`).
2. Clear the credit, announce `CreditTaken`, then pay the caller (`Vault._push`).

### The owner's entry points

`Vault.setSettings`, `Vault.offerOwnership`, `Vault.acceptOwnership` and `Vault.renounceOwnership` move no value, call nobody and
write settings only. They take no lock. Each announces what it changed (WHY-21).

## 6. Sizes and gas

No figure is typed here. `check_sizes.py` prints the size of every contract against the limits of the chain, and
`GAS-COSTS.md` holds the gas of every user flow, measured under Glamsterdam's rules.

