# SlowMist: their public list, answered for this project

**This is not an audit by SlowMist.** The firm did not see, review or sign this project. The questions come from what it published, in Forkproof's words: [slowmist/Account-Abstraction-Security-Audit-Checklist](https://github.com/slowmist/Account-Abstraction-Security-Audit-Checklist/tree/97ca12bb56615fe12a445edb9bbd03d0b2c1243a) (commit `97ca12b`, licence: none stated), [slowmist/AAVE-V2-Security-Audit-Checklist](https://github.com/slowmist/AAVE-V2-Security-Audit-Checklist/tree/3a56e6eba027e5e491ceb4e92358c822b1de299c) (commit `3a56e6e`, licence: none stated). Left out: The histories of single hacks with their transactions, the diagrams, and the comparison of two named lending protocols. The lending rows are written for any lending market.

Verdicts: `ALREADY SAFE` (name the test that holds it) · `NEW COVERAGE` (name the test written for this row) · `READ` (no test can say
it: what was read, and what it showed) · `BY DESIGN` (name the `WHY-n`) · `N/A` (why the app has no such thing) · `OPEN FINDING` (name
the `F-n`). A row without a verdict is still open. One row `all` with `N/A` and its reason answers a whole topic.
`npx forkproof auditors --next` shows what to try for the next rows.

## Logic and state

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| SLM-1 | A full exit from an outside protocol leaves nothing behind that changes how the next deposit is treated. | N/A |  | The vault deposits into no other protocol: the yield source holds nothing of the vault |
| SLM-2 | The app has a function for every step that an outside protocol asks of its users. | N/A |  | The vault is no user of another protocol: it asks its yield source for one thing, to send yield |

## Calls to other contracts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| SLM-3 | A contract that calls an address and data chosen by the user can never spend what other people left in it or approved to it. | N/A |  | No entry point takes a target or call data |
| SLM-4 | A trade through a third party is judged by the balances measured before and after it. | N/A |  | The vault makes no trade |
| SLM-5 | No allowance to a third party is left when the call that needed it ends. | N/A |  | The vault gives nobody an allowance: no source calls `approve` |

## Tokens

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| SLM-17 | A token that calls its receiver gives no chance to borrow or deposit in the middle of a liquidation. | N/A |  | There is no loan and no liquidation; a receiver that calls back during a payment is refused at every entry point that moves value (`VX19`) |

## Shares and vaults

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| SLM-11 | In a nearly empty market, nobody can raise the value of a share by a donation or by a loan fee. | ALREADY SAFE | `VW9`, `VW10` | `VW10` raises the price through yield, which stands here for the loan fee |
| SLM-12 | A new market is never open to users while it is empty. | BY DESIGN |  | WHY-3: the vault opens empty, and whoever deposits first leaves 1,000 shares in it for good; they stay after every holder has left (`VW8`) |
| SLM-13 | Many tiny loans in a row do not push the interest index up through rounding. | N/A |  | There is no loan and no interest index |
| SLM-14 | When tokens leave, the shares burned for them are rounded so that the market never loses. | ALREADY SAFE | `VW3`, `VI3` |  |

## Prices and oracles

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| SLM-15 | A price that is old, zero, negative or stuck at the limit of its source is refused. | BY DESIGN |  | section 7: an old, zero or negative price is refused (`VD14`, `VD15`), and a price that stays at the lowest or highest value of its source is taken; it can only let a deposit pass the cap or have one refused |
| SLM-16 | One wrong price source cannot make collateral count for more than it is worth. | N/A |  | Nothing counts as collateral: the price decides the deposit cap only |

## Lending and liquidation

The scan of the source found no loan. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault lends nothing and takes no collateral, so there is no debt, no interest and no liquidation |
| SLM-18 | Every function that changes a position writes its own records before it sends tokens, and all of them share one lock. |  |  |  |
| SLM-19 | Interest is brought up to date before any action reads a balance, a debt or a rate. |  |  |  |
| SLM-20 | The interest rate follows every action that moves cash or debt. |  |  |  |
| SLM-21 | A deposit belongs to the person it names, and only a market open for deposits accepts it. |  |  |  |
| SLM-22 | Collateral leaves an account only when the account is still healthy afterwards. |  |  |  |
| SLM-23 | A request to withdraw everything empties the position and removes its mark as collateral. |  |  |  |
| SLM-24 | A loan is granted only when the collateral, at present prices, covers the old debt and the new one. |  |  |  |
| SLM-25 | The most that can be borrowed lies below the point where the account may be liquidated. |  |  |  |
| SLM-26 | Somebody who borrows for another person uses up the credit that this person gave, and no more. |  |  |  |
| SLM-27 | A debt cannot be moved to somebody who did not agree to it. |  |  |  |
| SLM-28 | A repayment lowers exactly the debt it names, and takes no more than what is owed. |  |  |  |
| SLM-29 | Only an account below the health limit can be liquidated, for an asset it owes, up to the documented part of that debt. |  |  |  |
| SLM-30 | Nobody gains by liquidating an account of their own. |  |  |  |
| SLM-31 | A liquidator never gets more collateral than the account has, and pays back less when less can be taken. |  |  |  |
| SLM-32 | A liquidation still works when the market has lent out all of the collateral asset. |  |  |  |
| SLM-33 | Suppliers together never earn more than borrowers owe, less the part the market keeps. |  |  |  |
| SLM-34 | The interest rate has no jump where two parts of its curve meet, and is defined for an empty and a fully used market. |  |  |  |
| SLM-35 | A flash loan ends with the amount and its fee returned, or becomes a debt that passes every check of an ordinary loan. |  |  |  |
| SLM-36 | Changing a debt from one kind of interest to another changes neither the amount owed nor who owes it. |  |  |  |

## Smart accounts

The scan of the source found no smart account code. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault is no wallet and holds no account code; a contract wallet calls it like any other account (`VX25`) |
| SLM-37 | Only the entry contract that a wallet trusts can call its functions for validating, executing and paying. |  |  |  |
| SLM-38 | A wallet that also takes orders directly checks permission there as strictly as on its main path. |  |  |  |
| SLM-39 | An address from which everybody can call is never a wallet's owner, signer or trusted caller. |  |  |  |
| SLM-40 | A wrong signature is answered with 'invalid', and every other failure reverts. |  |  |  |
| SLM-41 | A signature check that gets no answer, or the zero address, refuses the order. |  |  |  |
| SLM-42 | An order counts only inside the time window that was signed, for the wallet and for its sponsor. |  |  |  |
| SLM-43 | A signature covers every field of the order, the chain and the entry contract. |  |  |  |
| SLM-44 | An order runs once, whichever path it is sent by. |  |  |  |
| SLM-45 | During validation the wallet pays the entry contract the missing amount it is asked for. |  |  |  |
| SLM-46 | During validation a wallet reads and writes only the storage that is linked to it. |  |  |  |
| SLM-47 | A wallet's address follows from its owner and settings, never from how many wallets were created before. |  |  |  |
| SLM-48 | Asking twice for the same wallet gives the same address and does not revert. |  |  |  |
| SLM-49 | Every first setting that decides who controls a wallet is part of what its address is computed from. |  |  |  |
| SLM-50 | A plain account that takes on wallet code can be set up only by its own key. |  |  |  |
| SLM-51 | Wallet code never trusts what earlier code left in the storage of the same account. |  |  |  |
| SLM-52 | A wallet confirms a message as its own only when its owner signed it for this very wallet. |  |  |  |
| SLM-53 | An empty signature is accepted only for a message that the wallet approved beforehand. |  |  |  |
| SLM-54 | A sponsor's signature pays for one order only, at the cost and until the time it was given for. |  |  |  |
| SLM-55 | A sponsor gets its agreed payment also when the user's own call fails. |  |  |  |
| SLM-56 | A user cannot make the sponsor's last step fail at the sponsor's cost. |  |  |  |
| SLM-57 | Only its owner chooses how long a stake at the entry contract stays locked, and the owner can always take it back. |  |  |  |
| SLM-58 | Modules, recovery helpers and the wallet's code change only by an order of the wallet itself. |  |  |  |
| SLM-59 | A removed module loses every right at once, and cannot stop its own removal. |  |  |  |
| SLM-60 | Code that runs inside the wallet's own storage cannot replace the owner, the settings or the nonce. |  |  |  |
| SLM-61 | Recovery helpers cannot take a wallet over before its owner has had time to object. |  |  |  |

## Several chains

The scan of the source found nothing that crosses chains. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault sends no message to another chain and receives none |
| SLM-9 | The build uses only instructions that every target chain has. |  |  |  |
| SLM-10 | Code copied from another chain works with the new chain's own tokens and contracts. |  |  |  |

## What an owner can set or stop

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| SLM-6 | A replaceable part is stored only after it has answered every call that the contract will make to it. | BY DESIGN |  | section 7: the owner names the yield source and the vault asks it nothing before it stores it; a source that does not answer stops harvests and nothing else (`VH10`, `VH11`) |
| SLM-7 | An emergency stop halts new risk at once, and never stops repayments or safe withdrawals. | ALREADY SAFE | `VD9`, `VW7` |  |
| SLM-8 | Writing one option of a packed settings word leaves every other option as it was. | ALREADY SAFE | `VT3`, `VI8` | `VT3`: a harvest leaves the fee and the pause that share its word. `VI8`: the owner rewrites both during releases, which go on by the harvest's own time |
