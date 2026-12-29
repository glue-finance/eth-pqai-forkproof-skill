# Decurity: their public list, answered for this project

**This is not an audit by Decurity.** The firm did not see, review or sign this project. The questions come from what it published, in Forkproof's words: [Decurity/audit-checklists](https://github.com/Decurity/audit-checklists/tree/1a6a12085d7d0749c12455b2dbac43a3c852dd13) (commit `1a6a120`, licence: none stated). Left out: Every question of the three lists stands in a row. Left out: only the names of single tokens, collections and tools that serve as examples there.

Verdicts: `ALREADY SAFE` (name the test that holds it) · `NEW COVERAGE` (name the test written for this row) · `READ` (no test can say
it: what was read, and what it showed) · `BY DESIGN` (name the `WHY-n`) · `N/A` (why the app has no such thing) · `OPEN FINDING` (name
the `F-n`). A row without a verdict is still open. One row `all` with `N/A` and its reason answers a whole topic.
`npx forkproof auditors --next` shows what to try for the next rows.

## Logic and state

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| DEC-1 | The record of a closed position is cleared, and every function that reads it refuses a position that no longer exists. | ALREADY SAFE | `VW13`, `VW15` |  |
| DEC-2 | No input from a user becomes a call of the contract to an address and with data the user chose. | N/A |  | No entry point takes a target or call data |

## Who may call

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| DEC-3 | The documents name who can add an operator, create or destroy tokens and give out roles, and no single key holds these powers alone. | BY DESIGN |  | section 7: the documents name the powers, and one key, the owner's, holds them alone; there is no operator, and no key can create or destroy a share |

## Calls to other contracts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| DEC-4 | Balances, reserves and rewards are written before a token or coin is sent, so that no sister function or outside reader meets old numbers. | NEW COVERAGE | `VS21`, `VH23` |  |

## Tokens

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| DEC-11 | A token that answers false instead of reverting never leaves a payment recorded that did not happen. | ALREADY SAFE | `VX5` |  |
| DEC-12 | A token that charges for transfers is counted by what arrived, in trades as in deposits. | ALREADY SAFE | `VX1`, `VX3` |  |
| DEC-13 | A token whose balances change by themselves neither blocks a long-running order or loan nor makes its books wrong. | BY DESIGN |  | WHY-17: a loss is not shared. Whoever withdraws first is paid whole, and the last holders wait (`VX12`) |
| DEC-14 | A token that blocks an address or stops completely does not turn one user's refused payment into a loss for others. | ALREADY SAFE | `VX13`, `VX14`, `VX15` |  |
| DEC-15 | A transfer of zero, or to the zero address, never happens on a path that users need. | READ |  | `deposit` refuses an amount of zero, `takeCredit` refuses an empty credit, and `withdraw` burns at least one share, which is never worth less than one unit: the first shares cost one unit each, and no call lowers what a share is worth (`VI3`). The zero address as a receiver means the caller (`VD4`, `VW2`), and a treasury of zero is refused (`VO5`) |
| DEC-16 | The value of collateral is the same for the same number of whole tokens, whatever decimals the token has. | ALREADY SAFE | `VO14` | The vault values its asset for the cap only |
| DEC-17 | No one can bring in one dollar-like token and take out another at a fixed one-to-one rate when their market prices differ. | N/A |  | The vault holds one asset and exchanges nothing |
| DEC-18 | A token that promises the value of another asset is valued by its own market when the promise breaks. | N/A |  | The vault takes no token as equal to another: it has one asset and the feed named with it |

## NFTs

The scan of the source found no NFT. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault holds no NFT and creates none: its shares are numbers in its own books |
| DEC-19 | An NFT of an early collection without the standard transfer is credited to the person who owned it, whoever sends the deposit first. |  |  |  |
| DEC-20 | An NFT taken out of a position leaves only if the position is still healthy after the receiver's code has run. |  |  |  |

## Math, units and casts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| DEC-5 | An amount that is turned into a signed number keeps its size and its sign, the most extreme values included. | READ |  | No amount is turned into a signed number. The one signed number, the price, becomes unsigned after the check that it is above zero (`VD14`) |
| DEC-6 | What borrowers pay is divided completely between lenders, the pool and the protocol, and the pool's value counts each part once. | ALREADY SAFE | `VH1`, `VH3` | What is divided here is the yield: the holders, the presser and the treasury |

## Shares and vaults

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| DEC-21 | The first deposit into a new pool, and gifts sent to it, cannot change what the next depositor receives. | ALREADY SAFE | `VW9`, `VW10` |  |
| DEC-22 | A loss of the assets behind a share lowers what every share can redeem, at once and for all holders alike. | BY DESIGN |  | WHY-17: a loss is not shared. Whoever withdraws first is paid whole, and the last holders wait (`VX12`) |
| DEC-23 | Seeing the update of a share's rate before it lands lets nobody buy before it and sell after it at a profit. | ALREADY SAFE | `VH13`, `VH14` |  |
| DEC-24 | The address that will receive a validator's stake is fixed by the pool before any of the pool's money is sent. | N/A |  | The vault stakes with no validator |
| DEC-25 | An operator cannot take its guarantee back while its validators still run, and a penalty larger than the guarantee has a stated payer. | N/A |  | There are no operators and no guarantees |
| DEC-26 | When deposits earn in another protocol, each user's part follows that protocol's own share price, and nobody can move it for one call. | N/A |  | Deposits earn in no other protocol: the asset stays in the vault, and the source only sends yield |

## Staking and rewards

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| DEC-27 | A user's reward follows the part of the pool that user held and the time it was held, not the part held at the moment of claiming. | BY DESIGN |  | WHY-7: whoever deposits just before a harvest and stays the whole hour earns its full part of that yield; one transaction around the harvest earns nothing (`VH13`) |

## Prices and oracles

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| DEC-28 | A price of zero stops the actions that need a price, and is never taken as a value. | ALREADY SAFE | `VD14` |  |
| DEC-29 | The number of decimals of each price source is read and used, not assumed. | READ |  | `usdOf` neither reads the feed's decimals nor assumes a number: its answer is in the feed's own decimals, and the owner writes the cap in the same ones (the comments of `usdOf` and `capUsd`) |
| DEC-30 | When a price source refuses to answer, the app uses a stated second source or stops only what needs the price. | NEW COVERAGE | `VS5`, `VS8` |  |
| DEC-31 | Holding an average price at a false value costs more than the most an attacker can take from the app. | N/A |  | The vault reads no average price |
| DEC-32 | No price is worked out from balances that anyone can raise by sending tokens or by trading in the same transaction. | ALREADY SAFE | `VD6`, `VX11` |  |
| DEC-33 | A share of a trading pool that serves as collateral is valued from outside prices, not from the pool's present reserves. | N/A |  | The vault values no share of a pool |

## Trades, pools and liquidity

The scan of the source found no trade and no pool. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault makes no trade, adds no liquidity and reads no pool |
| DEC-34 | No trade lowers the product of the two reserves of a constant-product pool, fees left aside, not even by rounding. |  |  |  |
| DEC-35 | A pool that lends inside a trade sends the tokens first, then calls the borrower, and checks its balances last. |  |  |  |
| DEC-36 | A contract that is called back by a pool pays only when the caller is the real pool and the contract itself began the trade. |  |  |  |
| DEC-37 | The least amount a trade may bring is fixed before the trade, from a source the trade's own pool cannot influence. |  |  |  |
| DEC-38 | An order that is filled bit by bit over time starts only when the pool can serve it, and can be ended if liquidity leaves. |  |  |  |
| DEC-39 | The app names the exact pool it uses when several pools with different fees hold the same two tokens. |  |  |  |

## Lending and liquidation

The scan of the source found no loan. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault lends nothing and takes no collateral, so there is no debt, no interest and no liquidation |
| DEC-40 | A borrower can repay in full at any time, and gets the collateral back. |  |  |  |
| DEC-41 | Interest is added up to the present second before a position is closed, and before it is judged or seized. |  |  |  |
| DEC-42 | Bad debt or a theft in one pool takes nothing from the depositors of another pool. |  |  |  |
| DEC-43 | Nobody earns by making their own loan unhealthy and then liquidating it. |  |  |  |
| DEC-44 | A borrower who stops an auction by showing enough funds has them for longer than one transaction. |  |  |  |
| DEC-45 | When only a part of the collateral is sold, the debt falls by what the sale brought, and the rest of the position stays correct. |  |  |  |
| DEC-46 | Every bidder who does not win gets the bid back, also when the auction is cancelled or its reason disappears. |  |  |  |

## Stopping somebody else

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| DEC-8 | A deposit of collected money to outside places can be done in parts, whatever sum has piled up. | N/A |  | The vault sends no collected money to outside places |
| DEC-9 | No user function reads the whole list of operators or validators. | N/A |  | There are no operators, no validators and no list |

## Time, order and randomness

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| DEC-7 | A contest over seized assets cannot be started twice, or with values that decide the winner in advance. | N/A |  | Nothing is seized and there is no contest |

## The tests

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| DEC-10 | Each difference between copied code and its original is known, wanted and tested. | READ |  | `Math512` names the published method it follows. Its results are held against arithmetic that shares no step with it (`VM1`, `VM3`), not its lines against the original's |
