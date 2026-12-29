# Panther: their public list, answered for this project

**This is not an audit by Panther.** The firm did not see, review or sign this project. The questions come from what it published, in Forkproof's words: [pantheraudits/move-auditor](https://github.com/pantheraudits/move-auditor/tree/21610f0db7982dc991b356e09d38e06e149f7331) (commit `21610f0`, licence: none stated). Left out: everything that exists only in Move (object ownership, abilities, capabilities, signers, transaction blocks, package upgrades), sui-patterns.md, aptos-patterns.md, benchmarks, prompts, report templates and severity rules. The ideas that also hold for the EVM were written again for Solidity.

Verdicts: `ALREADY SAFE` (name the test that holds it) · `NEW COVERAGE` (name the test written for this row) · `READ` (no test can say
it: what was read, and what it showed) · `BY DESIGN` (name the `WHY-n`) · `N/A` (why the app has no such thing) · `OPEN FINDING` (name
the `F-n`). A row without a verdict is still open. One row `all` with `N/A` and its reason answers a whole topic.
`npx forkproof auditors --next` shows what to try for the next rows.

## Logic and state

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PAN-1 | Two variables that hold the same figure at different levels change together on every path and in every branch. | ALREADY SAFE | `VI2`, `VI1` |  |
| PAN-2 | When a position ends, every other contract that keeps a record of it ends that record in the same call. | N/A |  | No other contract keeps a record of a holder |
| PAN-3 | The check that allows an action and the payment that carries it out use the same price, unit, rounding and fees. | READ |  | `withdraw` checks the shares it burns and pays them at one price worked out once; `deposit` holds the cap against the same measured amount that it books and turns into shares |
| PAN-4 | A safety mode starts and stops by the same figure, measured in the same place and rounded the same way. | N/A |  | No safety mode starts by a figure: the owner closes and opens deposits |
| PAN-5 | A queued item that keeps failing is set aside, stops nothing behind it, and can be tried again. | N/A |  | There is no queue |
| PAN-6 | An update that has to run in every call cannot get stuck for ever, and users have a way out that avoids it. | ALREADY SAFE | `VH11`, `VH14` | No call has to update anything first: what is released is worked out from the time |
| PAN-7 | Every check compares two independent values, in the direction that its error name says. | READ |  | Read each comparison of `Vault.sol` and `Math512.sol`: each holds an argument, a balance or the time against a stored value or a fixed limit. Every check that MUTATION.md removed or moved turned a test red |
| PAN-8 | A balance that was read before a change is read again before it is used after the change. | READ |  | `_pull` and `harvest` read the balance again after the outside call and use the difference; `withdraw` works out its price under the lock, before it calls anybody |

## Who may call

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PAN-9 | Nobody can create a debt in somebody else's name, or hand a debt over, without that person's consent. | N/A |  | There is no debt |

## Calls to other contracts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PAN-16 | Code that runs while borrowed money is out cannot use the app's other functions to gain from the open state. | N/A |  | The vault lends no money; `VH13` covers money borrowed elsewhere |

## Math, units and casts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PAN-17 | A formula multiplies before it divides, and the product has room for it. | ALREADY SAFE | `VM1` |  |
| PAN-18 | An amount so small that its fee, debt or shares round to zero is refused or carried over, and never free. | ALREADY SAFE | `VD19`, `VH2` |  |
| PAN-19 | Two amounts are added or compared only when they have the same decimals and both, or neither, include interest. | READ |  | Every sum in `Vault.sol` adds amounts of the one asset; the one comparison with another unit, the cap, is made after `usdOf` turned the amount into the feed's unit. There is no interest index |
| PAN-20 | A conversion to a smaller number type reverts when the value does not fit. | READ |  | One value is stored in a smaller type: `uint64(block.timestamp)` in `harvest`, and 64 bits hold the seconds of 584 billion years. The price is turned into an unsigned number only after the check that it is above zero (`VD14`) |
| PAN-21 | Rounding goes against the caller in both directions, so that entering and leaving at once never pays. | ALREADY SAFE | `VW4`, `VI3` |  |
| PAN-22 | The arithmetic of interest and rewards stays close to the exact figure and has room for the largest amount after the longest time without a call. | ALREADY SAFE | `VH17`, `VH14`, `VM1` |  |

## Shares and vaults

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PAN-38 | The first depositor cannot take a part of the second deposit. | ALREADY SAFE | `VW9`, `VW10` |  |

## Staking and rewards

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PAN-39 | Rewards are counted from money that was booked as rewards, and never from the contract's whole balance. | ALREADY SAFE | `VH5`, `VX21` |  |
| PAN-40 | Small stakes and small rewards are not lost in the division, and rewards that arrive while nobody stakes are not lost. | BY DESIGN |  | WHY-13: yield that arrives before the first deposit goes to the first holder (`VH12`), but what is not yet released when the last holder leaves stays behind the shares that belong to nobody (`VH20`) |
| PAN-41 | A stake that enters and leaves at once earns nothing and delays nobody. | ALREADY SAFE | `VH13`, `VH14` |  |
| PAN-42 | Every new position starts at the current reward figure, on each path and in each version that can create one. | ALREADY SAFE | `VH15`, `VD29` |  |

## Prices and oracles

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PAN-43 | A price older than the limit set for its own feed is refused. | ALREADY SAFE | `VD15` |  |
| PAN-44 | A price is used with the scale and in the direction that its source gives. | ALREADY SAFE | `VO14`, `VD32` |  |
| PAN-45 | A wrapped or pegged token is valued by its own market, and not as equal to what it stands for. | N/A |  | The vault values one asset by the one feed named with it at creation; it takes no token as equal to another |
| PAN-46 | A price of zero, a negative one or one outside written limits is refused before any calculation. | BY DESIGN |  | section 7: a price of zero or below is refused (`VD14`), and there is no highest price; one that is too high makes the vault refuse deposits and does nothing else |
| PAN-47 | A price that jumps far from a fresh reference stops new risk, and one person cannot set that reference. | BY DESIGN |  | section 7: the vault takes the feed's price as it comes, however far it jumped; it can only let a deposit pass the cap or have one refused |
| PAN-48 | Operations that belong together use one price, also when the price is updated between them in the same transaction. | N/A |  | No two operations belong together, and no share is bought or paid at the feed's price |
| PAN-49 | No price depends on a pool that the caller can move, or on an app that reads its own price from this one. | N/A |  | The vault reads no pool; its one price comes from the feed named at creation |

## Trades, pools and liquidity

The scan of the source found no trade and no pool. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault makes no trade, adds no liquidity and reads no pool |
| PAN-50 | Every trade, and every addition or removal of liquidity, lets the user name the least result for each token. |  |  |  |
| PAN-51 | The limit on a trade comes from the user, and neither from a fixed percentage nor from the pool at that moment. |  |  |  |
| PAN-52 | A limit is stated in the token that the user receives at the end, and steps that can be called alone take one too. |  |  |  |
| PAN-53 | The app moves liquidity only near an average price whose window and allowed distance have safe lowest and highest values. |  |  |  |
| PAN-54 | Tokens left over when liquidity is placed are booked to their owner and can be taken out. |  |  |  |
| PAN-55 | An auction has a written shortest and longest length, and the leader cannot extend it by bidding against themselves. |  |  |  |

## Lending and liquidation

The scan of the source found no loan. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault lends nothing and takes no collateral, so there is no debt, no interest and no liquidation |
| PAN-56 | A withdrawal or a new loan must leave the position inside the borrowing limit, which is stricter than the seizure line. |  |  |  |
| PAN-57 | One line decides whether a position can be seized, and a position exactly on the line is treated as documented. |  |  |  |
| PAN-58 | A flash loan ends only when the loan and its fee are back, and the books count the money while it is out. |  |  |  |
| PAN-59 | When repayment is stopped, seizure stops too, and after the restart borrowers have a stated time to repay. |  |  |  |
| PAN-60 | An address that a token blocks can still have its debt repaid by others and its collateral seized. |  |  |  |
| PAN-61 | The part of a debt that can be seized at once is limited over the whole transaction, and not only in each call. |  |  |  |
| PAN-62 | No loan is opened, or left after a repayment, that is too small to be worth liquidating. |  |  |  |
| PAN-63 | Renewing, moving or enlarging a loan first charges all the interest that is owed. |  |  |  |
| PAN-64 | After every trade made with borrowed money, the position is checked again at its new value. |  |  |  |
| PAN-65 | Two accounts of one owner cannot move value out of the one that is in debt. |  |  |  |
| PAN-66 | A liquidation pays the person who makes it more than it costs, after the protocol's cut, trade fees and gas. |  |  |  |
| PAN-67 | Debt that collateral no longer covers is recorded as a loss at once, and somebody named in the documents bears it. |  |  |  |
| PAN-68 | A partial liquidation leaves the position healthier, and a very large one can be liquidated in parts. |  |  |  |
| PAN-69 | The health of a position counts earnings and losses that are not collected yet. |  |  |  |
| PAN-70 | Nobody gains by borrowing to the limit, landing a price update and liquidating their own position. |  |  |  |
| PAN-71 | A borrower cannot hold up a liquidation with many small collaterals, a tiny repayment or an announced withdrawal. |  |  |  |
| PAN-72 | The person who liquidates can name the least collateral to accept. |  |  |  |
| PAN-73 | A liquidation works when the collateral's own market has lent out all its money. |  |  |  |
| PAN-74 | When an average price decides who can be seized and the current one decides how much, the allowed gap between them is bounded. |  |  |  |
| PAN-75 | A stop on new loans, or a limit on outflows, never stops repayment, new collateral or liquidation. |  |  |  |
| PAN-76 | The interest rate has a highest value, and its formula works when nothing and when everything is lent out. |  |  |  |

## Signatures

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault defines no signed message and recovers no signer (`VR3`): it hands its own caller's EIP-2612 approval to the token, which checks its fields, its date and its number |
| PAN-32 | A signed message works once. |  |  |  |
| PAN-33 | A signed message covers everything that changes its effect: receiver, amount, token, contract, chain and end date. |  |  |  |
| PAN-34 | A signed message has an end date that is checked before anything else happens, or its signer can cancel it. |  |  |  |
| PAN-35 | The answer of every signature check is used, a recovered address of zero included. |  |  |  |
| PAN-36 | A used message is remembered by its content or its number, and not by the bytes of the signature. |  |  |  |
| PAN-37 | Collected signatures count only under the group and the number of signers that were in force when they were given. |  |  |  |

## Several chains

The scan of the source found nothing that crosses chains. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault sends no message to another chain and receives none |
| PAN-77 | A message from another chain is executed once, and only after its source can no longer be undone. |  |  |  |
| PAN-78 | Both chains, the documents and the app's page mean the same thing by the receiver of a message. |  |  |  |
| PAN-79 | When the destination refuses a message whose money is already locked, the user can correct it or get the money back. |  |  |  |

## Votes and proposals

The scan of the source found no vote and no proposal. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | There are no votes and no proposals: one owner writes the settings |
| PAN-80 | Votes are counted from balances at a past moment, and an accepted decision waits before it takes effect. |  |  |  |

## What an owner can set or stop

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PAN-10 | A change of a rate, a fee, a curve or a reward amount settles the time that has passed at the old value first. | BY DESIGN |  | section 7: the owner can raise the fee, to a fifth at most, just before a harvest, and the yield still waiting in the source pays the new fee; yield already shared keeps the old one (`VO12`) |
| PAN-11 | Changing one setting leaves the other fields and every running counter, limit and date as they were. | ALREADY SAFE | `VI8`, `VT3` |  |
| PAN-12 | A normal setting that is valid today cannot make users' calls fail later, as time and amounts grow. | BY DESIGN |  | WHY-10: while a cap is set, a feed that stays silent for more than an hour makes the vault refuse deposits; withdrawals never read it (`VW7`) |
| PAN-13 | Money that comes back frees the room it used in a limit per time window, also after the window has moved on. | N/A |  | The vault has no limit for a window of time |

## Deployment and wiring

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PAN-14 | No function that was made for tests, checks or debugging is part of the deployed contract. | READ |  | Read the function list of the build: nine functions change state and are the ones of section 3 of SECURITY.md, fifteen read a public variable, and four are reads (`previewDeposit`, `previewWithdraw`, `liveAssets`, `usdOf`) |
| PAN-15 | Each asset reads its own price feed, on the chain where the contract runs. | N/A |  | The vault is not deployed (section 1 of SECURITY.md) and has no deploy script; one vault has one asset and one feed |

## Time, order and randomness

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PAN-23 | All times are in the same unit, and a time that comes from outside is converted once. | NEW COVERAGE | `VS6` | a clock that counts milliseconds is refused as a time that has not come |
| PAN-24 | A user can name the last moment for a trade, and it is checked before any money moves. | BY DESIGN |  | WHY-16: a deposit takes no smallest number of shares and no last moment; one that lands later is priced at that second, and its shares are worth what was paid less the rounding (`VW4`) |
| PAN-25 | In the last second of a period, exactly one of the two actions is possible: the old one or the next one. | ALREADY SAFE | `VH7`, `VH19` |  |

## Assembly and low-level code

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PAN-26 | A packed field that counts entries has room for the full count, and not only for the highest index. | N/A |  | No packed field counts entries |

## The tests

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PAN-27 | A suspicion is dropped only because of the code itself, and never because of a comment, a document or a stand-in. | READ |  | Read `.forkproof/review.json`: each question that was answered with "right here" names the line of code or the test that settles it |
| PAN-28 | A reported bug names the caller, the public function, each condition on the way and how that caller meets it. | READ |  | The one reported bug, F-1, is told in WHY-7 under "Without it": who does it (anybody, with borrowed money), the calls in their order and what they take. `VH13` makes the same calls |
| PAN-29 | A claim about overflow, rounding or price attacks shows real numbers: amounts, time, cost and gain. | READ |  | Read the two claims about a gain: WHY-7 names 1,000 tokens in the vault, 1,000,000 borrowed and 1,000 parts of 1,001 of the yield, and `VW10` 1,000,000 given, less than a fiftieth got back and at most a thousandth lost by the next depositor |
| PAN-30 | A claim about an outdated figure names who writes it, who reads it, and for how long it stays wrong. | N/A |  | The documents make no claim about an outdated figure: no finding is open, and the closed one is about the moment at which yield counts |
| PAN-31 | For every public function, a few rules that must hold and the things it takes for granted are written down and tested. | READ |  | section 3 of SECURITY.md names each function's guards, section 7 whom it trusts, and DEPENDENCIES.md what each one needs in order to run |
