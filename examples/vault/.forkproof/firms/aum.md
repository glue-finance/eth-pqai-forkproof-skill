# Auditmos: their public list, answered for this project

**This is not an audit by Auditmos.** The firm did not see, review or sign this project. The questions come from what it published, in Forkproof's words: [auditmos/skills](https://github.com/auditmos/skills/tree/c958b3abb0ce189d9f39a05caf94b5a5da655010) (commit `c958b3a`, licence: MIT). Left out: The general checklist and all fourteen subject checklists are covered. Left out: the report templates, the worked examples and the output rules for an AI, which state no further check. The severity levels are not repeated.

Verdicts: `ALREADY SAFE` (name the test that holds it) · `NEW COVERAGE` (name the test written for this row) · `READ` (no test can say
it: what was read, and what it showed) · `BY DESIGN` (name the `WHY-n`) · `N/A` (why the app has no such thing) · `OPEN FINDING` (name
the `F-n`). A row without a verdict is still open. One row `all` with `N/A` and its reason answers a whole topic.
`npx forkproof auditors --next` shows what to try for the next rows.

## Logic and state

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| AUM-1 | The second step of a two-step action is refused unless the first step was completed for the same account and the same item. | ALREADY SAFE | `VO7`, `VO8` | The hand-over of the ownership is the one action in two steps |
| AUM-2 | An id that nobody created is refused by every function, instead of being read as an empty but valid record. | N/A |  | No record has an id. An account with no shares or no credit is refused (`VW13`, `VW16`) |
| AUM-3 | Inputs that must differ, or must fit together, are compared before anything is paid. | ALREADY SAFE | `VD11`, `VW12` | The one pair that must differ is the vault and the receiver |
| AUM-4 | An empty list, or two lists of unequal length, never counts as a passed check. | N/A |  | No function takes a list |
| AUM-5 | The number of open items and every running total change once when an item opens and once when it closes. | ALREADY SAFE | `VI2`, `VT1`, `VT2` |  |
| AUM-6 | A function works with the balance as it is now, not with a copy it read before an inner step changed it. | READ |  | `_pull` and `harvest` read the balance again after the outside call; every total is changed with `+=` or `-=` on the stored value, never from a copy taken before that call |

## Who may call

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| AUM-7 | Each function that changes shared state names who may call it, and the check stands in the function that does the work. | ALREADY SAFE | `VO1`, `VO7`, `VW13` |  |
| AUM-8 | The main role changes hands only after the new holder accepted it. | ALREADY SAFE | `VO6`, `VO7` |  |
| AUM-9 | Separate duties belong to separate roles, so that one lost key cannot both change the rules and take the money. | BY DESIGN |  | section 7: one key, the owner's, writes every setting and names the treasury; it cannot touch a share, a payment or a credit (`VO11`, `VW18`) |

## Calls to other contracts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| AUM-10 | A function has written all its changes before it sends a token or coin or calls any other contract. | BY DESIGN |  | WHY-6: `withdraw` and `takeCredit` write their records before they pay (`VX19`, `VX20`); `deposit` and `harvest` measure what arrives, so they write after the outside call, and the one lock covers that moment (`VX17`, `VX21`) |
| AUM-11 | Functions that share a stored value are closed together while one of them is making an outside call. | ALREADY SAFE | `VX17`, `VX19`, `VX21` |  |
| AUM-12 | Another contract that reads this one during a payment gets a finished figure or no figure. | NEW COVERAGE | `VS21`, `VH23` |  |
| AUM-13 | The answer of each outside call is read, and a failed one stops the action or is recorded for the person it concerns. | ALREADY SAFE | `VX5`, `VX6`, `VW14` |  |

## Tokens

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| AUM-27 | The contract records what a token delivered, so that a token that charges for transfers never makes the books promise more than exists. | ALREADY SAFE | `VX1`, `VX3` |  |
| AUM-28 | Balances that grow or shrink without a transfer are refused, or their change goes where the documents say. | ALREADY SAFE | `VX11`, `VX12` | WHY-2 says that growth is nobody's, and WHY-17 that the last holders bear a loss |
| AUM-29 | A token that informs its sender or receiver of a transfer cannot be used to act on half-finished books. | ALREADY SAFE | `VX17`, `VX19`, `VX20` |  |
| AUM-30 | A transfer of zero units is left out, because some tokens refuse it and would stop the whole action. | READ |  | `deposit` refuses an amount of zero, `takeCredit` refuses an empty credit, and `withdraw` burns at least one share, which is never worth less than one unit: the first shares cost one unit each, and no call lowers what a share is worth (`VI3`) |
| AUM-31 | A token that is paused or that refuses an address stops only the payment it refuses. | ALREADY SAFE | `VX13`, `VX14`, `VX15` |  |
| AUM-32 | Tokens with any accepted number of decimals give the same value in each comparison, limit and payment. | ALREADY SAFE | `VO14` |  |

## Math, units and casts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| AUM-14 | Division is the last step of a calculation, helper functions included. | BY DESIGN |  | WHY-4: the locked yield is divided and rounded before the price uses it, always against the caller, and the figures are worked by hand in `VD26` and `VW19` |
| AUM-15 | A result that rounds down to zero never lets somebody take, borrow or finish for nothing. | ALREADY SAFE | `VD19`, `VH2` |  |
| AUM-16 | What the user owes is rounded up and what the user receives is rounded down. | ALREADY SAFE | `VW4`, `VD26`, `VW19` |  |
| AUM-17 | Every amount is scaled to the common number of decimals exactly once on each path. | ALREADY SAFE | `VO14` |  |
| AUM-18 | A number that does not fit a smaller type is refused, never cut. | READ |  | One value is stored in a smaller type: `uint64(block.timestamp)` in `harvest`, and 64 bits hold the seconds of 584 billion years. The price is turned into an unsigned number only after the check that it is above zero (`VD14`) |
| AUM-19 | A rate is applied over the same unit of time in which it was written, such as a share per year or per second. | ALREADY SAFE | `VH14` |  |
| AUM-20 | A price between two tokens is used in the direction in which its source states it. | ALREADY SAFE | `VO14`, `VD32` |  |

## Shares and vaults

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| AUM-33 | The first person to enter an empty pool gains nothing by choosing a tiny amount or by sending tokens straight to the contract. | ALREADY SAFE | `VD18`, `VW9`, `VW10` |  |

## Staking and rewards

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| AUM-34 | Rewards and stakes are counted apart even when both are the same token, and tokens sent directly change neither. | ALREADY SAFE | `VH5`, `VI1`, `VW17` |  |
| AUM-35 | Money that enters just before a payment and leaves just after it earns nothing from the time before. | ALREADY SAFE | `VH13` |  |
| AUM-36 | The record of what each unit of stake has earned is brought up to date before rewards are added and before any stake changes. | ALREADY SAFE | `VR14`, `VI8`, `VH15` |  |
| AUM-37 | A reward too small to give each unit of stake something is kept for the next update and not lost. | ALREADY SAFE | `VH17`, `VI4` | A yield is booked whole and never divided by the number of shares |

## Prices and oracles

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| AUM-38 | Each price is refused once it is older than the update period of its own source, with one limit for each source. | ALREADY SAFE | `VD15` | The vault has one feed and one limit, an hour |
| AUM-39 | On a rollup, nothing that depends on a price or a deadline happens to users while they could not send transactions, or right after. | N/A |  | The vault is deployed on no rollup and on no other chain (section 1 of SECURITY.md) |
| AUM-40 | The decimals of a price are read from its source and not assumed. | READ |  | `usdOf` neither reads the feed's decimals nor assumes a number: its answer is in the feed's own decimals, and the owner writes the cap in the same ones (the comments of `usdOf` and `capUsd`) |
| AUM-41 | The source named for an asset gives the price of that asset in the unit the code expects. | N/A |  | The vault is not deployed (section 1 of SECURITY.md) and has no deploy script; whoever creates a vault names its asset and its feed together, and both are fixed |
| AUM-42 | A price source that reverts leads to a second source or a named refusal, and never closes the ways out. | NEW COVERAGE | `VS5`, `VS8` |  |
| AUM-43 | A token that stands for another asset is not priced as that asset without looking at its own market. | N/A |  | The vault takes no token as equal to another: it has one asset and the feed named with it |
| AUM-44 | A price that sits at the lowest or highest value its source can report is treated as unknown. | BY DESIGN |  | section 7: an old, zero or negative price is refused (`VD14`, `VD15`), and a price that stays at the lowest or highest value of its source is taken; it can only let a deposit pass the cap or have one refused |
| AUM-45 | No amount is decided by the present price of one pool. | N/A |  | The vault reads no pool |

## Trades, pools and liquidity

The scan of the source found no trade and no pool. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault makes no trade, adds no liquidity and reads no pool |
| AUM-46 | Each trade carries a least output that the user chose before sending it, in the units of the token that finally arrives. |  |  |  |
| AUM-47 | Each trade carries a last valid moment that the user chose, not the time of the block that runs it. |  |  |  |
| AUM-48 | The user's least output is compared after the last conversion and after every fee. |  |  |  |
| AUM-49 | A limit on price movement written in the code can be replaced by the user, so that funds are not locked when the market moves more. |  |  |  |
| AUM-50 | The fee level of the pool to trade in is a choice of the caller or a setting, not a constant. |  |  |  |
| AUM-51 | Every function that puts shared liquidity into a pool first compares the pool's price with an average, also those an owner or a helper calls. |  |  |  |
| AUM-52 | The allowed distance from the average price, and the length of that average, stay within limits that keep the comparison useful. |  |  |  |
| AUM-53 | Remainders left after liquidity is added are used, returned or can be collected by their owner. |  |  |  |
| AUM-54 | When the contract changes the router it trades through, the old router's spending permission ends in the same call. |  |  |  |

## Lending and liquidation

The scan of the source found no loan. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault lends nothing and takes no collateral, so there is no debt, no interest and no liquidation |
| AUM-55 | A borrower who pays on time cannot be liquidated, and the first moment at which that is possible is the one the documents state. |  |  |  |
| AUM-56 | The record of a loan's collateral cannot be set to zero or replaced while the loan is open. |  |  |  |
| AUM-57 | Repayment works whenever liquidation does, and after a stop both restart with time for borrowers to act. |  |  |  |
| AUM-58 | Every loan is large enough that liquidating it pays more than it costs, also after a partial repayment or a split. |  |  |  |
| AUM-59 | A loan closes only when all of its debt arrived, and a liquidator's part is measured against the borrower's whole debt. |  |  |  |
| AUM-60 | A repayment reaches the lender who is owed, or waits for that lender, whatever the lender did with the claim. |  |  |  |
| AUM-61 | A loan can move to another lender only on terms that lender accepted, and on terms no worse for the borrower. |  |  |  |
| AUM-62 | Refinancing neither ends a running auction or due time by itself nor changes the amount owed. |  |  |  |
| AUM-63 | The borrower gets the terms seen when signing, or the loan is refused. |  |  |  |
| AUM-64 | The limit on borrowing is tested again after every action that can worsen a position. |  |  |  |
| AUM-65 | Somebody other than the project gains by liquidating an unhealthy loan, and the gain is still there after every fee and trade. |  |  |  |
| AUM-66 | When collateral is worth less than the debt, the loss goes at once to a party the documents name, and the liquidation still lands. |  |  |  |
| AUM-67 | A very large loan can be liquidated in parts, and each part leaves the loan healthier and the books exact. |  |  |  |
| AUM-68 | A borrower whose open trade shows a gain still leaves enough collateral to cover a sudden turn. |  |  |  |
| AUM-69 | A borrower cannot make a liquidation too expensive, by opening many positions or many kinds of collateral. |  |  |  |
| AUM-70 | Nothing a borrower does just before a liquidation makes it fail while the loan stays unhealthy. |  |  |  |
| AUM-71 | The borrower's own code, run when collateral or change is paid, cannot stop the liquidation. |  |  |  |
| AUM-72 | The liquidation path works from start to end, with one borrower as with many, and no lock or list inside it closes it. |  |  |  |
| AUM-73 | The debt, the interest and the gains used to judge a loan are brought up to now in the same call that liquidates it. |  |  |  |
| AUM-74 | A liquidation leaves the borrower healthier than before, and takes the riskiest collateral first or in the order the documents state. |  |  |  |
| AUM-75 | There is a gap between the most one may borrow and the level at which one is liquidated. |  |  |  |
| AUM-76 | No interest or fee grows while the borrower is prevented from paying or while the collateral is already being sold. |  |  |  |
| AUM-77 | A repayment goes to the loan and the borrower it was made for, also when the position changed owner before. |  |  |  |
| AUM-78 | The liquidator's payment is computed with the decimals of the collateral and the protocol's fee is taken from the bonus. |  |  |  |
| AUM-79 | A liquidator can name the least it accepts, and the call reverts below it. |  |  |  |
| AUM-80 | No borrower gains by causing the price update that makes their own loan liquidatable, and then liquidating it. |  |  |  |
| AUM-81 | Nobody can keep an auction of seized collateral open for ever by bidding on it. |  |  |  |

## Signatures

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault defines no signed message and recovers no signer (`VR3`): it hands its own caller's EIP-2612 approval to the token, which checks its fields, its date and its number |
| AUM-82 | A signature counts once, and not again after the right it gave was taken back. |  |  |  |
| AUM-83 | A signature made for one chain or one contract is refused on every other. |  |  |  |
| AUM-84 | No value that decides the outcome can be changed by whoever sends the signed message. |  |  |  |
| AUM-85 | A signature stops working at a moment written inside it. |  |  |  |
| AUM-86 | A failed recovery and a second form of the same signature give no right. |  |  |  |

## What an owner can set or stop

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| AUM-21 | A change of a fee, a limit or an address takes effect after a public delay, or cannot hurt anyone who is already inside. | BY DESIGN |  | section 7: the owner can raise the fee, to a fifth at most, just before a harvest, and the yield still waiting in the source pays the new fee; yield already shared keeps the old one (`VO12`) |
| AUM-22 | Removing a token from the accepted list stops new positions only, and existing ones can still be repaid, closed and withdrawn. | N/A |  | There is no list of tokens: the one asset is fixed at creation |
| AUM-23 | An emergency stop exists where stopping can save funds, works at once, and leaves users their way out. | ALREADY SAFE | `VD9`, `VO1`, `VW7` |  |
| AUM-24 | Fees and rewards earned so far are recorded at the old rate before a new rate is stored. | BY DESIGN |  | section 7: the owner can raise the fee, to a fifth at most, just before a harvest, and the yield still waiting in the source pays the new fee; yield already shared keeps the old one (`VO12`) |

## Time, order and randomness

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| AUM-25 | At each time limit exactly one of two opposite actions is allowed, never both and never neither. | ALREADY SAFE | `VH7`, `VH19` |  |
| AUM-26 | An auction or a similar contest runs for at least a stated minimum time, so that others can react. | N/A |  | There is no auction and no contest |
