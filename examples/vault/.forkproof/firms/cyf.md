# Cyfrin: their public list, answered for this project

**This is not an audit by Cyfrin.** The firm did not see, review or sign this project. The questions come from what it published, in Forkproof's words: [Cyfrin/audit-checklist](https://github.com/Cyfrin/audit-checklist/tree/008855fe1798bbe75d86e6bf5f5e284b91bb2de6) (commit `008855f`, licence: none stated), [Cyfrin/solskill](https://github.com/Cyfrin/solskill/tree/d17bda028df073c61711a1fe156b5ca5dea91642) (commit `d17bda0`, licence: AGPL-3.0). Left out: Every id of the checklist that concerns the EVM stands in a row. Not in a row: the parts of the second source about code style and gas habits (imports, headers, named returns, order of functions, caching), its choice of tools, and its folders for one test network, because they state no property of a contract.

Verdicts: `ALREADY SAFE` (name the test that holds it) · `NEW COVERAGE` (name the test written for this row) · `READ` (no test can say
it: what was read, and what it showed) · `BY DESIGN` (name the `WHY-n`) · `N/A` (why the app has no such thing) · `OPEN FINDING` (name
the `F-n`). A row without a verdict is still open. One row `all` with `N/A` and its reason answers a whole topic.
`npx forkproof auditors --next` shows what to try for the next rows.

## Logic and state

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-1 | Every function refuses an input it cannot serve, and a result from an inner step that cannot be right. | NEW COVERAGE | `VS26`, `VS8`, `VD18` |  |
| CYF-2 | A rule that several functions need is written once, and all of them use that one copy. | NEW COVERAGE | `VS1`, `VD7`, `VW4` | one body for each: `previewDeposit`, `previewWithdraw`, `_write`, `onlyOwner` |
| CYF-3 | A function that undoes another one reverses every change the first one made. | ALREADY SAFE | `VT1`, `VT2`, `VW5` | a deposit and a withdrawal change the same five words |
| CYF-4 | A loop serves the first, the last and the only element as well as the ones between, also when it skips one or stops early. | N/A |  | the source has no loop |
| CYF-5 | Removing an entry from a stored list leaves no hole, and every stored position in that list still names the entry it meant. | N/A |  | no list is stored |
| CYF-6 | An operation whose source and destination are one account leaves that account with exactly what it had. | NEW COVERAGE | `VS30` |  |
| CYF-7 | The same call sent twice, or one item named twice in a list, has its effect once unless the documents say otherwise. | ALREADY SAFE | `VH7`, `VW13`, `VW15` | a second harvest, a second withdrawal of the same shares and a second taking of a credit; no call takes a list |
| CYF-8 | A stored value that was never written cannot be mistaken for a real one. | ALREADY SAFE | `VH9`, `VW6`, `VW16` | no source, no shares and no credit each have their own answer |
| CYF-9 | A record created again under an old key inherits nothing from the record that was deleted there. | N/A |  | no record is deleted: a share balance and a credit are plain numbers with nothing nested in them |
| CYF-10 | A change the code makes to a stored record is a change in storage, not in a copy that ends with the call. | N/A |  | no structure is stored: every write names a variable or a mapping entry |
| CYF-11 | Every condition, minimum and maximum gives the documented answer exactly at its limit and for each combination of its parts. | ALREADY SAFE | `VD15`, `VD16`, `VO14` | the other limits: `VD18` the first deposit, `VH7` the hour, `VO4` the fee, `VW13` the shares held |
| CYF-12 | Nothing that must stay secret is ever written on the chain or sent to it, a `private` variable included. | READ |  | every stored variable is public, and the signature of a deposit is expected to be seen and used by strangers (WHY-8) |
| CYF-13 | No limit, vote, reward or quorum can be beaten by one person who opens many accounts. | N/A |  | no limit, vote or reward is counted by account: shares and yield follow the amount |
| CYF-14 | A user can close or repair a position in every state the system can reach, a pause included. | ALREADY SAFE | `VO10`, `VW7`, `VI6` |  |
| CYF-15 | Every ability a contract inherits or promises through an interface can be used through a public function that works. | N/A |  | the vault inherits nothing and declares no interface |
| CYF-16 | When two parents define one function, the version that runs is the one the author meant, and it calls the others where needed. | N/A |  | no parent contract |
| CYF-17 | Every rule that must always be true is written as a property and tested with random inputs and random call orders. | ALREADY SAFE | `VI1`, `VI3`, `VI7` | section 5 of SECURITY.md lists the properties, and the walk that shows what the campaign reaches |

## Who may call

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-18 | Each function that moves value or changes a setting accepts only the callers the documents name for it, judged against the record being changed. | ALREADY SAFE | `VO1`, `VW13`, `VW16` |  |
| CYF-19 | Each function a stranger can call was meant to be public, those that come from a parent contract included. | READ |  | section 3 of SECURITY.md lists the nine functions that change state, with who may call each; there is no parent contract to bring others in |
| CYF-20 | Where only approved accounts may act, the approval is checked on every path, and a removed account loses the right at once. | N/A |  | no list of approved accounts |
| CYF-21 | A powerful role moves only when the new holder accepts it, and until then the old holder keeps every power and can cancel. | NEW COVERAGE | `VS31`, `VO8` |  |
| CYF-22 | No permission rests on `tx.origin`, or on whether the caller's address holds code. | ALREADY SAFE | `VR2`, `VX25`, `VR17` |  |
| CYF-23 | The system's own contracts are refused wherever a user, a payer or a payee is named. | ALREADY SAFE | `VD11`, `VO5`, `VW12` | the system is one contract; `VO9` refuses it as the next owner |
| CYF-24 | A caller who chooses the address or the data of a call the contract makes cannot reach anybody else's funds or approvals. | READ |  | no function takes a target or call data: the asset and the feed are fixed at the creation, and only the owner names the yield source |

## Calls to other contracts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-25 | All of a function's own bookkeeping is final before it calls code it does not control, a payment included. | BY DESIGN | `VX17`, `VX21` | WHY-6: a deposit and a harvest measure what arrived, so they write their books after the outside call, under the lock |
| CYF-26 | While a function waits for an outside call, no other function of the system can use the unfinished state. | ALREADY SAFE | `VX19`, `VX20`, `VX21` |  |
| CYF-27 | A figure other contracts read is correct, or refused, while a transaction is in the middle of changing it. | NEW COVERAGE | `VS21`, `VH23` |  |
| CYF-28 | A failing outside contract stops only what depends on it, and never a user's way out. | ALREADY SAFE | `VD17`, `VH11`, `VW7` | the feed and the yield source; what a stop of the asset itself does is in section 7 of SECURITY.md |
| CYF-29 | A call to an address that holds no code is treated as a failure, not as a success. | ALREADY SAFE | `VX10` |  |
| CYF-30 | No outcome rests on a gas number, so neither the sender's gas limit nor a wasteful callee can leave an action half done. | NEW COVERAGE | `VS36`, `VS23` |  |
| CYF-31 | The amount of data copied from another contract's answer, or sent to an unknown one, has an upper bound. | BY DESIGN | `VS18` | WHY-9: the answer is copied whole; its size costs the caller gas and stops no payment |
| CYF-32 | Code that runs inside the contract's own storage through `delegatecall` is fixed at deployment or chosen only by a trusted role. | ALREADY SAFE | `VR5` | the bytecode holds no `DELEGATECALL` |
| CYF-33 | When a call arrives through a router or a batch, the user it is made for is identified correctly. | ALREADY SAFE | `VD4`, `VD24`, `VX25` | the caller is the payer, and it names who receives the shares |

## Tokens

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-77 | A token transfer that failed is never treated as done, whether the token reverts, answers false or answers nothing. | ALREADY SAFE | `VX4`, `VX5`, `VX6` | a token that answers nothing is taken as done only when it has code (`VX10`) |
| CYF-78 | A user is credited with the amount that arrived, not with the amount that was asked for. | ALREADY SAFE | `VX1`, `VX3` |  |
| CYF-79 | A token whose balances change by themselves is refused, wrapped into a fixed-balance form, or its changes go to a named party. | BY DESIGN | `VX11`, `VX12` | WHY-2 and WHY-17: a growth is in no book, and the last holders bear a loss |
| CYF-80 | Amounts of tokens with different decimals are brought to one unit before they are compared, added or priced. | ALREADY SAFE | `VO14` | one token only; its amount meets another unit in the cap |
| CYF-81 | A token that refuses one address blocks only that user's payment in that token, and the user can name another address. | ALREADY SAFE | `VX13` |  |
| CYF-82 | A paused token stops only what moves that token, and no user is punished for the time it was paused. | ALREADY SAFE | `VX15` |  |
| CYF-83 | A token that calls its sender or receiver during a transfer gives that person no unfinished state to use. | ALREADY SAFE | `VX17`, `VX19`, `VX20` |  |
| CYF-84 | A transfer of zero never stops a flow, even with a token that refuses zero. | READ |  | `deposit` refuses zero, `takeCredit` refuses an empty credit, `_credit` returns on zero, and a share is never worth under one unit (it opens at one, and `VI3` shows that no action lowers it), so the vault never sends a transfer of zero |
| CYF-85 | A token reachable at two addresses cannot be taken out twice, swept as a stranger's token or listed twice. | N/A |  | one asset, fixed at the creation: no list of tokens and no sweep |
| CYF-86 | Setting a spending permission works when an older one is left, and never lets a spender use the old and the new one together. | N/A |  | the vault gives no allowance |
| CYF-87 | The largest possible number, as an allowance or an amount, has the same meaning in the token and in the contract. | NEW COVERAGE | `VS17`, `VS26` |  |
| CYF-88 | The contract does not depend on whether a token spends an allowance when the owner itself calls `transferFrom`. | READ |  | `_push` pays with `transfer`; `transferFrom` stands only in `_pull`, where the payer is the caller and never the vault itself |
| CYF-89 | A supply that anyone can enlarge for one transaction never decides a price, a share or a vote. | ALREADY SAFE | `VD6`, `VX8` | the token's supply is never read |
| CYF-90 | The documents name which kinds of token are supported, and the code refuses or contains the others. | BY DESIGN | `VO14`, `VX1`, `VX12` | WHY-17: the documents say that the vault is not for a token that can shrink a balance by itself, and the contract does not refuse one |
| CYF-91 | A signed approval belongs to one token contract on one chain, and an approval that was already used does not stop the flow. | ALREADY SAFE | `VD22` | the token binds the signature to itself and to its chain; the vault goes on after one that was already used |
| CYF-92 | Tokens sent to the contract without calling it change no price, no share and no user's right. | ALREADY SAFE | `VD6`, `VH5`, `VW9` |  |
| CYF-93 | A token that promises to follow another asset is priced at its own market value, so that a broken promise is seen. | N/A |  | the vault holds one asset and pays in that asset; no payment uses its market price |
| CYF-94 | Rewards that an outside protocol pays on users' deposits can be collected and go to the users or to a named party. | N/A |  | deposits are placed with no outside protocol |

## The native coin

The scan of the source found no place that takes or sends the coin. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-95 | The coin sent with one call is counted once, whatever number of steps, items or batched calls use it. | N/A |  | no function takes the coin (`VX26`) |
| CYF-96 | A function that takes an amount as an argument and the coin with the call accepts only an exact match, or returns the difference. | N/A |  | no function takes the coin (`VX26`) |
| CYF-97 | The coin is sent with a low-level call whose result is verified, never with `transfer` or `send`. | N/A |  | the vault never sends the coin |
| CYF-98 | Coin that is forced into the contract breaks no rule and no calculation. | NEW COVERAGE | `VS32` |  |
| CYF-99 | Every contract that can receive the coin has a function through which its rightful owner gets it out. | ALREADY SAFE | `VX26` | the vault refuses the coin, so nobody has any in it to get out |
| CYF-100 | The coin and its wrapped token are kept apart in the books, and each payment uses the one the user was told. | N/A |  | no function takes the coin, and a wrapped coin would be an asset like any other |
| CYF-101 | No design relies on `selfdestruct` to delete code, free an address or clear storage. | ALREADY SAFE | `VR5` | the bytecode holds no `SELFDESTRUCT` |

## NFTs

The scan of the source found no NFT. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | the asset is an ERC-20 token; no collectible is held, minted or moved |
| CYF-112 | An NFT is never sent or minted to a contract that cannot handle it, and a payment in NFTs cannot be stopped by the receiver for others. |  |  |  |
| CYF-113 | The receiver's code that runs when an NFT arrives finds every count, owner and limit already up to date. |  |  |  |
| CYF-114 | A person who approved the contract for an NFT has it moved only by a call that person made or signed. |  |  |  |
| CYF-115 | A contract declares exactly the interfaces it implements, and survives a strange answer when it asks another contract the same question. |  |  |  |
| CYF-116 | A collection that follows both NFT standards, or a mixed one, is handled by one path with the right amount. |  |  |  |
| CYF-117 | Gifts and rights that arrive for an NFT while the contract holds it reach the person who deposited it. |  |  |  |
| CYF-118 | An early collection without the standard functions is taken from its true owner only, or refused. |  |  |  |

## Math, units and casts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-34 | Each formula in the code gives the result of the written formula, within an error the documents state. | ALREADY SAFE | `VD7`, `VH3`, `VW4` |  |
| CYF-35 | Multiplication comes before division wherever the order can lose digits. | ALREADY SAFE | `VD8`, `VH4`, `VM1` |  |
| CYF-36 | A calculation with time or with small constants loses no seconds and never passes the limit of a small number type. | ALREADY SAFE | `VH14`, `VH17` |  |
| CYF-37 | Every division rounds in favour of the shared pot and against whoever can repeat the call. | ALREADY SAFE | `VD26`, `VW4`, `VW19` |  |
| CYF-38 | Many small calls never bring a user more than one large call of the same total. | NEW COVERAGE | `VS22`, `VS35` |  |
| CYF-39 | A stored total equals the sum of its parts, computed separately, after every operation. | ALREADY SAFE | `VI1`, `VI2` |  |
| CYF-40 | What a split among several recipients leaves over goes to a place the documents name. | ALREADY SAFE | `VH2`, `VH3` | WHY-4 names the places |
| CYF-41 | No state a user can reach makes a calculation divide by zero or pass its limits and so lock funds. | ALREADY SAFE | `VI6`, `VW8` |  |
| CYF-42 | A number moved to a smaller type, or between signed and unsigned, keeps its value or the call is refused. | READ |  | two casts in the source: the price, after `usdOf` refused every price that is not positive (`VD14`), and the time, which fits 64 bits for billions of years |
| CYF-43 | Every calculation without overflow checks, in `unchecked` or in assembly, has a written reason why it cannot wrap. | ALREADY SAFE | `VM1`, `VM3`, `VM7` | `Math512.sol` holds every such step, with its reason beside it |

## Shares and vaults

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-119 | The first depositor cannot make the next one receive fewer shares than the deposit is worth. | BY DESIGN | `VW9`, `VW10` | WHY-3 and WHY-16: tokens sent to the vault take nothing from the next depositor; money handed to the yield source can cost it a part of one share, at most a thousandth of what was given |
| CYF-120 | A pool that is left with one unit of shares or assets works for the next user as it did for the first. | BY DESIGN | `VH20`, `VW8` | WHY-13: yield not released when the last holder leaves makes the vault dearer for the next one |
| CYF-121 | Money borrowed for one transaction can enter and leave without gaining a reward, a vote or a better share price. | ALREADY SAFE | `VH13`, `VW4` |  |
| CYF-122 | A known future change of the share price cannot be harvested by entering just before it and leaving just after. | ALREADY SAFE | `VH13`, `VH14` |  |
| CYF-123 | A withdrawal that waits in a queue is paid at a rate the contract computes, not at one an operator types. | N/A |  | no queue: a withdrawal is paid in its own call |
| CYF-124 | Whoever runs a validator cannot redirect the pool's deposit by making a small deposit first with a withdrawal address of its own. | N/A |  | the vault runs no validator |
| CYF-125 | A figure that proves reserves held elsewhere is refused when it is old, and nothing new is minted on it. | N/A |  | no reserves held elsewhere are counted |
| CYF-126 | The app survives a fall in the exchange rate of a staked asset, and states whose word sets that rate. | N/A |  | no staked asset's exchange rate is read |
| CYF-127 | Leaving a staked asset works when its issuer has no coin available today or makes withdrawals wait. | N/A |  | no staked asset is left: a withdrawal pays the asset itself |
| CYF-128 | Amounts of a staked asset, its wrapped form and the coin are converted with the issuer's current rate, in the right direction. | N/A |  | the vault converts no staked asset |

## Staking and rewards

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-129 | Nobody can lengthen another person's lock or waiting time by adding stake for that person. | N/A |  | shares have no lock and no waiting time |
| CYF-130 | Rewards become claimable on their schedule: no caller makes them come sooner, or keeps them back. | BY DESIGN | `VH8` | WHY-18: whoever presses chooses the second, and a press while the source is empty makes later yield wait for the next one |
| CYF-131 | Everything earned so far is recorded before a stake, a rate or a total changes. | BY DESIGN | `VO12` | section 7, the owner: yield still waiting in the source pays the fee in force at its harvest |

## Prices and oracles

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-132 | A price of zero, a negative price or a missing answer is refused before it is used. | NEW COVERAGE | `VS5`, `VS8`, `VD14` |  |
| CYF-133 | A price older than its source's own update period is refused, and the function that also reports the time is the one read. | BY DESIGN | `VD15` | WHY-10: the limit is one hour for every feed, not the feed's own period; `usdOf` reads `latestRoundData`, which also reports the time |
| CYF-134 | On a rollup, prices are not used while its sequencer is down, nor for a stated time after it returns. | N/A |  | no rollup is named as a target, and no share or payment is priced on the feed |
| CYF-135 | No value is computed from a pool's current price or balances, which one transaction can move. | N/A |  | no pool is read |
| CYF-136 | An average price covers enough time and liquidity that holding a false price costs more than it can bring. | N/A |  | no average price is used |
| CYF-137 | Each price is read with the decimals its own source reports, and the result is in the unit the app expects. | READ |  | `usdOf` answers in the feed's own decimals and `capUsd` is written in the same ones; the asset's decimals are held by `VO14` |
| CYF-138 | The address of every price source is right for this chain and this pair, and can be replaced when the source ends. | BY DESIGN | `VS34`, `VS5` | WHY-10: the feed can never be replaced, and a cap of zero does without it |
| CYF-139 | Seeing the next price update before others gives nobody a riskless profit. | N/A |  | the price decides only whether a deposit fits the cap: nobody buys or sells at it |
| CYF-140 | When the price source reverts, users can still repay, add collateral and withdraw what needs no price. | ALREADY SAFE | `VD17`, `VW7` |  |
| CYF-141 | A price far from the last good one, or stuck at the source's own limit, is not used as if it were normal. | BY DESIGN |  | section 7, the feed's operator: a price that is too low lets deposits pass above the real cap; no share and no payment is priced on it |

## Trades, pools and liquidity

The scan of the source found no trade and no pool. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | the vault trades nothing and reads no pool |
| CYF-142 | The least amount a trade may return is chosen by the user outside the chain, and the contract neither fixes it nor computes it from the pool. |  |  |  |
| CYF-143 | A trade that waited longer than its sender allowed is refused. |  |  |  |
| CYF-144 | The user's minimum is compared with the amount that finally reaches the user, after every step and fee. |  |  |  |
| CYF-145 | A pool never pays out more of a token than it holds, and works when part of its balance is lent elsewhere. |  |  |  |
| CYF-146 | The product of a constant-product pool's reserves never falls because of a trade, whatever the size and the decimals. |  |  |  |
| CYF-147 | A pool's callback pays only the genuine pool that this contract called in the same transaction, and only what that call owes. |  |  |  |
| CYF-148 | What a trade did not use goes back to the person who paid it, in the same call. |  |  |  |
| CYF-149 | The code reads which token is first in a pool, instead of assuming the order it had on another chain. |  |  |  |
| CYF-150 | The contract uses only pools it has recognised as created by the genuine factory for the expected tokens and fee. |  |  |  |
| CYF-151 | Formulas copied from an older pool design give the same results under the compiler version in use, wrapping included. |  |  |  |
| CYF-152 | A trade still finds enough liquidity when the pool with the fee level written in the code is empty or does not exist. |  |  |  |
| CYF-153 | A pool share is valued by the pool's real supply and by balances read when no operation of that pool is under way. |  |  |  |

## Lending and liquidation

The scan of the source found no loan. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | the vault lends nothing, borrows nothing and holds no collateral |
| CYF-154 | Liquidating a position pays for itself at every allowed size, and during a fast fall of the price. |  |  |  |
| CYF-155 | A loan can be liquidated from the moment its debt, unpaid interest included, passes the limit or its due time ends, and not before. |  |  |  |
| CYF-156 | Nobody gains by liquidating their own position. |  |  |  |
| CYF-157 | Whatever stops a borrower from repaying or adding collateral stops liquidation too, and the borrower gets time to act when it ends. |  |  |  |
| CYF-158 | A borrower cannot stop a justified liquidation by adding a tiny amount or changing the position just before it. |  |  |  |
| CYF-159 | Lending and borrowing one asset within one transaction changes no index, limit or reward for anybody. |  |  |  |
| CYF-160 | A liquidator can state the least collateral it accepts, and the liquidation reverts when it would receive less. |  |  |  |
| CYF-161 | A borrower can always repay the exact debt and get the collateral back, whatever the lender, the token or the market does. |  |  |  |
| CYF-162 | The market for the chain's own coin is handled as its own case, because it has no token address to ask for. |  |  |  |
| CYF-163 | The app's users keep their claim, and the app keeps working, when an outside money market is fully lent out, paused or retired. |  |  |  |
| CYF-164 | The app knows the market's rules that tie one loan to another, and one user's choice cannot lock the shared account. |  |  |  |
| CYF-165 | The app reads the fee of an outside flash loan at each use, and tolerates the jump that such fees cause in a market's index. |  |  |  |

## Signatures

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-166 | One signed permission is executed at most once, and a failed execution cannot be repeated later against the signer's will. | NEW COVERAGE | `VS29` |  |
| CYF-167 | A signed permission works on one chain and one contract only. | N/A |  | the vault checks no signature itself (`VR3`): the token does |
| CYF-168 | A second valid form of one signature does not count as a new permission. | N/A |  | the vault checks no signature itself (`VR3`): the token does |
| CYF-169 | Only the account whose rights are used counts as the signer, and a broken signature is refused instead of naming nobody. | N/A |  | the vault checks no signature itself (`VR3`); it asks the token for its caller's own approval (`VD24`) |
| CYF-170 | A signed permission carries a last moment inside the signed data, and is refused after it. | ALREADY SAFE | `VD23` | the token holds the date, and the deposit is refused with nothing moved |
| CYF-171 | A claim proven against a published list pays the account written in the proven entry, whoever sends the transaction. | N/A |  | no published list and no proof |
| CYF-172 | Each entry of a published list pays once, also when the list is replaced while claims are under way or holds an entry twice. | N/A |  | no published list and no proof |
| CYF-173 | No proof is accepted for an entry that is not in the published list, with an empty list, a zero value or a combined proof. | N/A |  | no published list and no proof |

## Smart accounts

The scan of the source found no smart account code. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | no trusted forwarder and no wallet module: the caller is `msg.sender` alone |
| CYF-174 | The user's address that a trusted forwarder appends to a call is read only when the call comes from that forwarder and is long enough. |  |  |  |
| CYF-175 | An extension that acts for a shared wallet obeys the wallet's own checks, and one approval of the owners cannot be executed twice through it. |  |  |  |

## Several chains

The scan of the source found nothing that crosses chains. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | the vault sends and receives no message, and its shares live on one chain |
| CYF-176 | A message from another chain acts only when the genuine messenger delivers it and the app's own contract on a known chain sent it. |  |  |  |
| CYF-177 | A message leaves only through the one checked function, to a chain and a contract on the app's list. |  |  |  |
| CYF-178 | What the receiving chain decodes is exactly what the sending chain encoded, field by field. |  |  |  |
| CYF-179 | A message counts only when its source block can no longer be undone, and the app stays correct while it travels. |  |  |  |
| CYF-180 | A token that lives on several chains keeps one total: what is released or minted on one chain was locked or burned on another. |  |  |  |
| CYF-181 | A message that fails on arrival can be delivered again or refunded, and holds up no message behind it. |  |  |  |
| CYF-182 | Each delivery setting is chosen by the app and can be changed by its documented role, never left at a default the messenger's owner can change. |  |  |  |
| CYF-183 | Sending a token or an NFT to another chain needs the owner's own call or the owner's approval. |  |  |  |
| CYF-184 | The sender of a call that crossed chains is recognised in the form that the receiving chain gives it. |  |  |  |
| CYF-185 | The facts of a token are read on each chain: its decimals, who can change its code, and which of its rights a bridge carries over. |  |  |  |

## Votes and proposals

The scan of the source found no vote and no proposal. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | no vote and no proposal: one owner writes the settings |
| CYF-186 | An accepted proposal executes exactly the calls and the data that voters saw, or none of them. |  |  |  |
| CYF-187 | Nobody can block a proposal by submitting the same one first and cancelling it. |  |  |  |
| CYF-188 | A proposal is judged by the rules that were in force when it was voted on. |  |  |  |
| CYF-189 | Whoever executes a waiting change cannot shorten the wait or give itself more power. |  |  |  |

## What an owner can set or stop

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-44 | A pause stops every path to the action it names, and never stops users from leaving or repaying. | ALREADY SAFE | `VD9`, `VW7`, `VI6` |  |
| CYF-45 | No role can take users' funds; an owner can withdraw only what is recorded as fees. | ALREADY SAFE | `VO11`, `VW17` |  |
| CYF-46 | A change that can hurt users waits long enough, in public, for them to leave first. | BY DESIGN |  | section 7, the owner: a fee of up to 20% on yield that still waits in the source, with no delay; nothing already shared changes (`VO12`) |
| CYF-47 | Every setter refuses a value the system cannot work with. | BY DESIGN | `VO4`, `VO5` | section 7, the owner: it can name a yield source that never sends anything; the fee and the treasury are bounded |
| CYF-48 | Every change of a setting, a role or a balance emits one event with the old or new value and the right account. | NEW COVERAGE | `VS13`, `VS25` |  |
| CYF-49 | From the first deployment on, the powers of an administrator belong to an account that several people must approve. | N/A |  | an example that is deployed nowhere: it has no administrator yet |

## Proxies, clones and upgrades

The scan of the source found no proxy, clone or delegatecall. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | no proxy, no `delegatecall` (`VR5`), no initialiser and no second version; the one low-level call, to the asset, refuses an address with no code (`VX10`) |
| CYF-105 | The logic contract behind a proxy cannot be set up, taken over or made to run foreign code by a stranger who calls it directly. |  |  |  |
| CYF-106 | Every value a proxy needs is written in the proxy's own storage by a set-up function that also sets up each parent. |  |  |  |
| CYF-107 | Only the role the documents name can replace the code, and the replacement can itself be replaced. |  |  |  |
| CYF-108 | After an upgrade, every value that is fixed in the code of the logic contract is what the documents say it should be. |  |  |  |
| CYF-109 | An upgrade keeps every stored value in its place: nothing is reordered, removed, retyped or inserted in the middle. |  |  |  |
| CYF-110 | A function of the proxy itself never hides a function of the logic contract. |  |  |  |
| CYF-111 | Each upgrade or settings proposal is run on a copy of the live chain before anyone signs it, and the system works afterwards. |  |  |  |

## Deployment and wiring

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-62 | The function that sets a contract up runs once, and no stranger can run it first. | ALREADY SAFE | `VO2` | the constructor sets the vault up |
| CYF-63 | A contract created for a user has an address that depends on that user and its settings, not on how many were created before. | N/A |  | the vault creates no contract |
| CYF-64 | The scripts that deploy to production are the ones the tests use, and they are reviewed like contract code. | N/A |  | no deployment script: the example is deployed nowhere |
| CYF-65 | The key that deploys is never stored as plain text in a file, a script or a shell history. | N/A |  | no deployment, so no key |
| CYF-66 | The compiled code uses only instructions and system contracts that every target chain runs in the same way. | READ |  | the bytecode runs only instructions defined today (`VR12`) and calls no system contract (`VR15`); the lock needs transient storage (EIP-1153), and section 1 of SECURITY.md names no chain |
| CYF-67 | Structures, nested lists and byte strings come back unchanged after they are packed for a call or copied into storage. | N/A |  | no structure, nested list or byte string is stored or handed in |
| CYF-68 | The compiler version and its optimiser settings have no known fault that changes what the code does. | READ |  | Solidity's list of known bugs names twelve for 0.8.28 (read 2026-12-25). Ten need something this build does not have: the IR pipeline, the old ABI coder, arrays or nested structs in storage, `delete` on a byte. Two are faults of the Yul optimizer that reading cannot rule out; the suite gave the same results with the optimizer off and with 0.8.39, but for the gas figure `VG20` pins |
| CYF-69 | One recent compiler version is pinned for the whole build, and its published list of known bugs holds none that the code can meet. | READ |  | solc 0.8.28, released on 2024-10-09 and fixed in `foundry.toml`; the suite was green with 0.8.39 too |
| CYF-70 | Every contract library is pinned to one exact version that has no published security advisory, and comes from the branch the contract needs. | N/A |  | `src/` imports no library |

## Stopping somebody else

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-58 | No call that a user needs walks a list or a queue which strangers can make longer with tiny amounts. | ALREADY SAFE | `VG12` | the source has no loop |
| CYF-59 | A payee that cannot be paid holds up nobody else, and its amount stays claimable. | ALREADY SAFE | `VX14` |  |
| CYF-60 | An amount that rounds down to zero leaves the user's call working, or is refused before anything was taken. | ALREADY SAFE | `VD19`, `VH2` |  |
| CYF-61 | No attack that needs very many transactions becomes profitable on a chain where a transaction costs almost nothing. | ALREADY SAFE | `VI3`, `VI4` | no single action takes anything from the shares of the others, so repeating it takes nothing either |

## Time, order and randomness

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-50 | Somebody else's transaction placed before, between or after a user's own cannot worsen the result beyond a limit the user set. | BY DESIGN | `VW4` | WHY-16: a deposit takes no smallest number of shares, because nobody gains by moving the price before it |
| CYF-51 | When a function creates something or uses the existing one, the caller gets the settings it asked for or a refusal. | N/A |  | no function creates something or picks up an existing one |
| CYF-52 | A stranger cannot make another person's call fail by changing a tiny amount of shared state just before it. | BY DESIGN | `VS4` | WHY-10: with a cap set, a unit put in first makes a deposit of exactly the remaining room fail, and nothing else; without a cap no call can be made to fail that way |
| CYF-53 | A hidden choice that is published first and opened later is tied to its author and its exact terms. | N/A |  | no hidden choice is published |
| CYF-54 | A duration is measured in seconds from the block's time, and an error of a few seconds decides nothing of value. | ALREADY SAFE | `VH7`, `VR9`, `VR13` |  |
| CYF-55 | A random result cannot be predicted or steered by the caller or by whoever builds the block. | N/A |  | nothing is drawn by chance (`VR16`) |
| CYF-56 | Bets and choices are closed before randomness is requested, and nothing can be added until the answer arrives. | N/A |  | nothing is drawn by chance (`VR16`) |
| CYF-57 | A request for outside randomness uses checked parameters, waits for enough blocks, and leaves users a way out when no answer comes. | N/A |  | no randomness is requested |

## Assembly and low-level code

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-102 | Hand-written code verifies the length of its input and cleans the unused bits of each small value. | ALREADY SAFE | `VX9`, `VX29` | the token's answer is the one input read by hand |
| CYF-103 | Hand-written code refuses unknown function numbers, and accepts a system contract's answer only when it has the expected length. | N/A |  | no hand-written dispatcher, and no system contract is called (`VR15`) |
| CYF-104 | Two different lists of values never produce the same hash when that hash identifies something. | N/A |  | the vault hashes nothing |

## The tests

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-74 | Tests try every branch of every function, each refusal included, and not only the path that works. | READ |  | each `revert` of `src/` is met by a test that expects its selector, and each other branch has a test on both sides: the receiver not named (`VD4`, `VW2`), the first deposit (`VD1`, `VD2`), no cap (`VD17`), an empty vault (`VD31`, `VW6`), an empty credit (`VH22`), the end of the hour (`VH14`) |
| CYF-75 | The automatic checks run on every change: the tests, long random campaigns, a static analyser and the size limit of each target chain. | READ |  | `.forkproof/check.sh` runs every check in one command, and a person or an AI starts it; the example has no service that does |
| CYF-76 | Code copied from another project keeps every protection of the original, and each difference has a reason and a test. | BY DESIGN | `VM1`, `VM3` | WHY-4: `Math512` names the published method it follows and that method's licence, and is held against arithmetic that shares no step with it |

## Documents, comments and events

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CYF-71 | The comment above a function describes what the function does today, limits and rounding included. | READ |  | WHY.md, SECURITY.md, ARCHITECTURE.md, ATTACK-MAP.md, DEPENDENCIES.md, FORK-EXPOSURE.md and the comments of `Vault.sol` were read against the code on 2026-12-25; the sentences that had fallen behind were corrected |
| CYF-72 | For every standard the contract follows, the security section of that standard has been read and answered. | READ |  | EIP-2612 is the standard whose warning concerns the vault: a stranger can use the signature first, which WHY-8 answers and `VD22` holds |
| CYF-73 | The published source tells a finder of a bug how to reach the team privately. | N/A |  | an example that is deployed nowhere: nobody's money is in it. A project that is names a private contact |
