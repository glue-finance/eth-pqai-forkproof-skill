# Pashov Audit Group: their public list, answered for this project

**This is not an audit by Pashov Audit Group.** The firm did not see, review or sign this project. The questions come from what it published, in Forkproof's words: [pashov/skills](https://github.com/pashov/skills/tree/e0a38a6910f754b752559ece28741fcc5c1e8934) (commit `e0a38a6`, licence: MIT). Left out: the evaluation sets, the rules for merging, wording and printing findings, the scripts, the fuzzers' settings and the report and diagram formats, because they describe a tool and not a contract; and validator behaviour behind staking tokens, which no contract can test.

Verdicts: `ALREADY SAFE` (name the test that holds it) · `NEW COVERAGE` (name the test written for this row) · `READ` (no test can say
it: what was read, and what it showed) · `BY DESIGN` (name the `WHY-n`) · `N/A` (why the app has no such thing) · `OPEN FINDING` (name
the `F-n`). A row without a verdict is still open. One row `all` with `N/A` and its reason answers a whole topic.
`npx forkproof auditors --next` shows what to try for the next rows.

## Logic and state

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-1 | Every stored total equals the sum of the records it stands for, after any sequence of calls by any users. | ALREADY SAFE | `VI1`, `VI2` |  |
| PSH-2 | What the contract owes in an asset, over all users together, is never more than what it holds and has lent out of that asset. | ALREADY SAFE | `VI1`, `VI5` | nothing is lent out; an asset that shrinks a balance by itself is the case of WHY-17 |
| PSH-3 | When two stored values describe one fact, each function and its reverse updates both, so that doing and undoing leaves nothing behind. | ALREADY SAFE | `VI2`, `VT1`, `VT2` |  |
| PSH-4 | The batch, routed, forced or administrator version of an operation makes the same checks and has the same result as the ordinary one, unless the documents say otherwise. | NEW COVERAGE | `VS1` | every check, closed deposits and an amount of zero included |
| PSH-5 | A zero amount, the zero address, the largest number and an empty list pass the same checks as ordinary values and skip no update. | NEW COVERAGE | `VS26` |  |
| PSH-6 | A function refuses a record that is not in the stage it was written for: not opened yet, closed, cancelled or executed. | ALREADY SAFE | `VO6`, `VO8`, `VW15` | the records with stages are the offer of the ownership and a credit |
| PSH-7 | When a flow has finished, its end state keeps the promise: what was repaid is unlocked, what was closed holds nothing, and its owner can withdraw. | ALREADY SAFE | `VW8`, `VW15` |  |
| PSH-8 | An operation in several steps settles on the terms fixed at its first step, and checks balances and limits again when it is executed. | N/A |  | every operation is one call |
| PSH-9 | A figure that was read before an outside call or an internal update is read again before it is used after it. | READ |  | `deposit` reads the totals after `_pull`, and `harvest` reads the fee, the treasury and `totalAssets` after the source's call; the figure kept across a call is the balance it is measured against |
| PSH-10 | An identifier that a caller chooses can never replace a record that already exists. | N/A |  | no caller chooses an identifier: records are kept by address |
| PSH-11 | Every limit holds on each path that raises the figure, and over many calls together as well as for one call. | BY DESIGN | `VD27` | WHY-10: a yield can carry the vault above its cap, which refuses deposits only |
| PSH-12 | Whatever one user does, in one transaction or in many, no other user's balance, claim or way out gets worse, apart from losses that the documents name. | ALREADY SAFE | `VD5`, `VI3`, `VI6` |  |
| PSH-13 | No rule in the code is dead: each stored value is written and read somewhere, and each safety check has an input that makes it refuse. | READ |  | section 3 of ARCHITECTURE.md names a writer for every stored variable, step 4 of `.forkproof/check.sh` looks for code that nothing uses, and each `revert` of `src/` is met by a test that expects its selector |
| PSH-14 | A view that promises a result answers what the matching call does in the same state, with every fee, penalty and pending accrual counted. | NEW COVERAGE | `VS2`, `VD7`, `VW4` |  |
| PSH-15 | The app works at its edges: the first and the only user, the smallest and the full amount, and a new start after everybody has left. | BY DESIGN | `VH20`, `VW8` | WHY-13: when the last holder leaves during a release, the rest stays behind the dead shares and the next holder starts at a dearer share |
| PSH-16 | Each comparison is right exactly at its limit: an equal amount, a single participant, the very second in which a period ends. | ALREADY SAFE | `VD15`, `VD16`, `VH7` |  |
| PSH-17 | A fee, a bonus or a tolerance that the caller supplies has an upper bound, and only the caller pays for it. | N/A |  | no caller supplies a fee or a tolerance; the owner's fee stops at 20% (`VO4`) |
| PSH-18 | Each input is checked by a named place: the helper library refuses it, or says that it does not, and then every caller does. | ALREADY SAFE | `VM5`, `VM6`, `VM7` | `Math512` refuses what it cannot serve |

## Who may call

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-19 | Every function that moves funds, changes a setting or gives power names who may call it, on every path that writes the same variable. | ALREADY SAFE | `VO1`, `VO7`, `VW13` | section 3 of SECURITY.md names the callers of each function |
| PSH-20 | No role can give itself more power, and no chain of grants leads from a lesser role to a greater one. | ALREADY SAFE | `VO1`, `VO7` |  |
| PSH-21 | Only a user, or someone the user approved, can move or close that user's position or spend the allowance the user gave the app. | ALREADY SAFE | `VD24`, `VW13`, `VW16` | no holder can approve somebody else: only the holder moves its shares |
| PSH-22 | A function meant for one partner contract refuses every other caller, callbacks from pools, lenders and bridges included. | N/A |  | no function is meant for one partner, and there is no callback |

## Calls to other contracts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-29 | All records are final before any outside code runs, and one shared lock or rule covers every function of the contract. | BY DESIGN | `VX17`, `VX21` | WHY-6: a deposit and a harvest measure what arrived, so they write their books after the outside call; the lock covers the calls that move value, and the owner's calls and the reads have none |
| PSH-30 | Another contract that reads a balance, a share value or a price in the middle of a call gets the settled figure or a refusal. | NEW COVERAGE | `VS21`, `VH23` |  |
| PSH-31 | The result of every outside call is checked: it succeeded, there is code at the target, and the answer makes sense. | BY DESIGN | `VX5`, `VX9`, `VX10` | WHY-8: the refusal of a signed approval is the one result that is ignored; every transfer is checked |
| PSH-32 | A contract that holds funds or allowances never calls a target, or sends call data, that a stranger chose. | READ |  | no function takes a target or call data: the asset and the feed are fixed at the creation, and only the owner names the yield source |
| PSH-33 | When a provider, a price source or a strategy is replaced, whatever is still pending at the old one is settled once or can be recovered. | NEW COVERAGE | `VS33` |  |
| PSH-34 | When an outside call is allowed to fail, the failure leaves things as they were and never stands for a good answer. | ALREADY SAFE | `VD22`, `VD23`, `VR7` |  |
| PSH-35 | Figures that belong to another protocol, such as a limit, a fee or a ratio, are read when they are used, never copied as constants. | BY DESIGN | `VS11` | WHY-10: the asset's decimals are read once, at the creation, for the USD value only |
| PSH-36 | What stands at an address is proven by its code and its answer, never assumed from a balance there or from silence. | ALREADY SAFE | `VX10` |  |

## Tokens

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-65 | A deposit credits what arrived in the contract, not the amount that the caller named. | ALREADY SAFE | `VX1` |  |
| PSH-66 | A transfer counts as done when the token answers true or nothing, and as failed when it answers false or reverts. | ALREADY SAFE | `VX4`, `VX5`, `VX10` |  |
| PSH-67 | The books stay right when a token's balances rise or fall by themselves. | BY DESIGN | `VX11`, `VX12` | WHY-2 and WHY-17: a growth is in no book, and the last holders bear a loss |
| PSH-68 | A token that is paused, or that blocks one address, stops only the payments in that token or to that address. | ALREADY SAFE | `VX13`, `VX15`, `VX16` |  |
| PSH-69 | Each amount is read with the token's own decimals, and a token the app cannot carry is refused at listing, not in a user's flow. | ALREADY SAFE | `VO14` |  |
| PSH-70 | The allowances that the app gives work with tokens that refuse to change a non-zero one, and nothing is left of them after the call. | N/A |  | the vault gives no allowance |
| PSH-71 | The asset that is credited or paid out is the asset that came in, whatever else the caller names. | N/A |  | one asset, fixed at the creation: no call names another |
| PSH-72 | The app's own token has a supply equal to the sum of all balances, and a transfer to oneself changes nothing. | N/A |  | the vault issues no token, and its shares do not transfer |
| PSH-73 | Users give the app no larger allowance than a call needs, or give it only to a contract whose code can never change. | ALREADY SAFE | `VD21`, `VR5` | the vault's code can never change, and a signed deposit leaves no allowance behind |

## The native coin

The scan of the source found no place that takes or sends the coin. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-74 | When a call brings coin, the value sent equals the amount the call names; less, more and coin nobody asked for are refused. | ALREADY SAFE | `VX26` | no function takes the coin |
| PSH-75 | Paying in coin and paying in a token cost the same fee and pass on the same net amount. | N/A |  | no function takes the coin (`VX26`) |
| PSH-76 | The placeholder address that stands for the coin never reaches a token call. | N/A |  | no placeholder address stands for the coin |
| PSH-77 | Coin or tokens that arrive without a function call change nobody's terms, limits or ability to leave. | NEW COVERAGE | `VS32` |  |

## NFTs

The scan of the source found no NFT. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | the asset is an ERC-20 token; no collectible is held, minted or moved |
| PSH-85 | When the app sends an NFT the receiver's code can run, and by then every record is final. |  |  |  |

## Math, units and casts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-23 | Every division rounds against the person who can repeat it, and nobody receives value for a payment that was rounded to nothing. | ALREADY SAFE | `VD19`, `VH2`, `VW4` |  |
| PSH-24 | A formula multiplies before it divides, across functions too, and the product has room for the largest amounts the app can meet. | ALREADY SAFE | `VM1`, `VM5` |  |
| PSH-25 | Splitting an operation, repeating it, or computing a figure in parts never gives a user more than doing it once. | NEW COVERAGE | `VS22`, `VS35` |  |
| PSH-26 | Numbers are added, compared or limited only when they have the same unit and the same scale. | ALREADY SAFE | `VD16`, `VO14` |  |
| PSH-27 | No setting, total or loss that the app can reach makes a function divide by zero or subtract below zero. | ALREADY SAFE | `VI5`, `VI6` |  |
| PSH-28 | A number keeps its value and its sign when it is stored in a smaller type. | READ |  | two casts in the source: the price, after `usdOf` refused every price that is not positive (`VD14`), and the time, which fits 64 bits for billions of years |

## Shares and vaults

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-87 | A normal deposit receives shares worth what it paid, also after the first user has sent a large donation. | BY DESIGN | `VW9`, `VW10` | WHY-3 and WHY-16: tokens sent to the vault take nothing from the next depositor; money handed to the yield source can cost it a part of one share, at most a thousandth of what was given |
| PSH-88 | A vault keeps what its previews and maximums promise: the call lands at the maximum, on terms no worse than the preview. | ALREADY SAFE | `VD7`, `VW4` | the vault has previews and no functions for a maximum |
| PSH-89 | A deposit made for somebody else gives the shares to the named receiver, and a withdrawal for an owner uses that owner's allowance. | ALREADY SAFE | `VD4`, `VW13` | no allowance on shares exists: a holder withdraws its own |
| PSH-90 | Nobody can enter just before a gain is booked and leave just after it with a part of that gain. | ALREADY SAFE | `VH13` |  |
| PSH-91 | A share loses value only through a loss that the documents name, and that loss is booked before anybody can leave at the old price. | BY DESIGN | `VX12` | WHY-17: a loss of the asset's own balance is written, and it is not booked before others leave |
| PSH-92 | A gain or a loss that a strategy reports is checked against what the vault can measure. | ALREADY SAFE | `VX3`, `VX23` | the source's answer is not read: the yield is what arrived |
| PSH-93 | When everybody wants to leave at once, a written rule decides who waits, and nobody is paid more per share for being first. | BY DESIGN | `VX12` | WHY-17: after a loss of the asset's own balance whoever withdraws first is paid whole |
| PSH-94 | Each new unit of a token with a promised value is backed when it is created, and creating and redeeming it in a row brings no profit. | N/A |  | no token with a promised value |

## Staking and rewards

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-95 | Rewards paid out plus rewards still claimable never exceed what was funded, and small amounts are kept for later instead of being lost. | ALREADY SAFE | `VH3`, `VI1`, `VI4` |  |
| PSH-96 | A position earns for the size and the time it really had: nothing before it entered and nothing after it left. | ALREADY SAFE | `VH15`, `VH16`, `VH17` |  |
| PSH-97 | Rewards are settled before a balance, an owner or a reward receiver changes. | BY DESIGN | `VO12` | section 7, the owner: yield still waiting in the source is not settled before the fee or the treasury changes |
| PSH-98 | Locked funds cannot leave through any function before the lock ends, and can leave as soon as it ends. | ALREADY SAFE | `VH14`, `VW19` | the yield still being released is the one thing that is locked |

## Prices and oracles

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-99 | No payment, loan or published price depends on a pool price that a caller can move in the same transaction. | N/A |  | no pool is read |
| PSH-100 | A price, from the first source or from a fallback, is used only when it is above zero, recent enough and read with its own decimals. | NEW COVERAGE | `VS6`, `VD14`, `VD15` |  |
| PSH-101 | Entering and leaving use the same price source, and one operation uses one price from its check to its payment. | ALREADY SAFE | `VW4` | a deposit and a withdrawal are both priced on the released assets; the feed prices neither |
| PSH-102 | Two assets that should be worth the same are not treated as equal without a price that says so. | N/A |  | one asset, compared with no other |
| PSH-103 | On a rollup, prices are not used while its sequencer is down, nor in the first minutes after it comes back. | N/A |  | no rollup is named as a target, and no share or payment is priced on the feed |

## Trades, pools and liquidity

The scan of the source found no trade and no pool. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | the vault trades nothing and reads no pool |
| PSH-104 | Every trade or change of liquidity made for a user carries that user's own least amount and a deadline, enforced on the final result. |  |  |  |
| PSH-105 | A trade that a keeper or the owner starts with users' funds has a price limit, also when a changed setting causes it. |  |  |  |
| PSH-106 | A swap never lowers the pool's own formula value, never pays out a whole reserve and never changes the number of liquidity shares. |  |  |  |
| PSH-107 | Adding liquidity gives shares for every amount that is accepted, and removing it pays the same fraction of each token. |  |  |  |
| PSH-108 | The app never adds funds to a new or empty pool at a price that a stranger chose. |  |  |  |

## Lending and liquidation

The scan of the source found no loan. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | the vault lends nothing, borrows nothing and holds no collateral |
| PSH-109 | Nobody can owe more than their collateral allows at the current price, borrowed assets deposited again included. |  |  |  |
| PSH-110 | Every unhealthy position can be liquidated, and its owner has no way to block that. |  |  |  |
| PSH-111 | A liquidation lowers the debt and pays the liquidator more than it costs, for small positions and in a crash too. |  |  |  |
| PSH-112 | A loss that the collateral cannot cover is booked to a named party at once, and no debt stays open without collateral. |  |  |  |
| PSH-113 | Interest and funding are settled at the old size and the old rate before either changes, for the smallest loans too. |  |  |  |
| PSH-114 | The funds set aside cover the largest payout that all open leveraged positions can reach, and both sides' results add up to zero before fees. |  |  |  |
| PSH-115 | The sale of one loan's collateral does not push the price so far that healthy loans can be liquidated too. |  |  |  |

## Signatures

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-86 | A deposit that uses a signed token approval (permit) works for each supported token, or falls back to an ordinary approval. | NEW COVERAGE | `VS28`, `VD23` |  |

## Several chains

The scan of the source found nothing that crosses chains. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | the vault sends and receives no message, and its shares live on one chain |
| PSH-121 | A message from another chain is accepted only through the real bridge and from the sister contract, and is carried out once. |  |  |  |
| PSH-122 | What is issued on one chain is never more than what is locked or burned on the other. |  |  |  |
| PSH-123 | Value is released only when the other chain can no longer undo the deposit, or the documents name who carries that risk. |  |  |  |
| PSH-124 | A recipient that is longer than 20 bytes is carried whole or refused, never cut down to an Ethereum address. |  |  |  |
| PSH-125 | The sending side accepts no message that is too heavy to be delivered on the receiving chain. |  |  |  |
| PSH-126 | A message that fails can be tried again, or pays its sender back the same asset and amount, and never both. |  |  |  |

## Votes and proposals

The scan of the source found no vote and no proposal. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | no vote and no proposal: one owner writes the settings |
| PSH-116 | Votes, and the number of votes needed, are fixed at a past moment, so that money borrowed for one vote has no say. |  |  |  |
| PSH-117 | Delegating a vote moves it, and never creates or destroys one. |  |  |  |
| PSH-118 | A proposal is voted on only in its voting period, and is executed once, after its delay, and only if it passed. |  |  |  |
| PSH-119 | The emergency role can do only what the documents name, and nothing that needs a vote. |  |  |  |
| PSH-120 | Every voter can read the exact calls inside a proposal, and nobody can change them after the vote has begun. |  |  |  |

## What an owner can set or stop

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-44 | Constructors and setters refuse a zero address for a role, a figure outside its range and a limit that the present state already breaks. | BY DESIGN | `VS34` | WHY-10: any cap may be written, also one under what is inside |
| PSH-45 | A change of a rate, a fee or its receiver never touches what was already earned, and a rate for a period changes only at its border. | BY DESIGN | `VO12` | section 7, the owner: yield still waiting in the source pays the fee in force at its harvest; yield already shared keeps its own |
| PSH-46 | Users see a harmful change or an upgrade coming and can leave on the old terms, whichever path makes the change. | BY DESIGN |  | section 7, the owner: a change of the fee takes effect at once; a holder can leave at any time (`VW7`) |
| PSH-47 | No single key can take or redirect users' funds. | BY DESIGN | `VO11`, `VO12` | section 7, the owner: its key reaches no share and no payment, and it can keep later yield from coming by naming a source that never sends any |
| PSH-48 | A pause or an emergency mode stops what the documents name, never an exit, and leaves no value that nobody can collect. | ALREADY SAFE | `VD9`, `VW7`, `VI6` |  |
| PSH-49 | The app stays safe when nobody looks after it any more: every role given up, no keeper, no new setting for a year. | ALREADY SAFE | `VO10`, `VW7`, `VH14` |  |
| PSH-50 | After a strategy or a version is replaced, the old contract has no allowance and no role left, and its remaining users can still withdraw. | READ |  | a yield source that the owner replaces has nothing left to use: the vault gives it no allowance, and no function of `Vault.sol` compares its caller with it |
| PSH-51 | An announced change of a setting gives no gain to somebody who acts just before or just after it takes effect. | BY DESIGN |  | section 7, the owner: no change is announced, and a fee raised just before a harvest takes its part of yield that still waits in the source |
| PSH-52 | A retired version says so in a way that other contracts can read, and it gives them no outdated figure. | N/A |  | one version, and nothing retires it |

## Proxies, clones and upgrades

The scan of the source found no proxy, clone or delegatecall. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | no proxy, no `delegatecall` (`VR5`), no initialiser and no second version; the one low-level call, to the asset, refuses an address with no code (`VX10`) |
| PSH-81 | An implementation contract cannot be set up or owned by a stranger. |  |  |  |
| PSH-82 | An upgrade keeps each stored value where it was, and the proxy's own words never share a slot with the app's data. |  |  |  |
| PSH-83 | A shared library or module reads the storage of the contract that calls it, and that contract really keeps the data there. |  |  |  |
| PSH-84 | An implementation or a library never runs foreign code on its own storage, so nobody can spoil what all its proxies rely on. |  |  |  |

## Deployment and wiring

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-41 | Nobody but the deployer can do the first set-up of a new contract, and it can be done only once. | ALREADY SAFE | `VO1`, `VO2` | the constructor sets the vault up |
| PSH-42 | After the deployment every setting has its production value, every role its intended holder, and the deployer's key holds nothing. | N/A |  | an example that is deployed nowhere |
| PSH-43 | Contracts that depend on each other point at each other, with every allowance and grant in place, before the first user arrives. | N/A |  | one contract, which needs no allowance and no grant from another |

## Stopping somebody else

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-37 | No call that a user needs walks a list that strangers can make longer. | ALREADY SAFE | `VG12` | the source has no loop |
| PSH-38 | One recipient that refuses its payment, or reverts on purpose, stops nobody else and spoils no record. | ALREADY SAFE | `VX14`, `VX22` |  |
| PSH-39 | A stranger cannot fill a shared limit or a queue, or push a counted figure over a threshold, to keep others or a due update waiting. | BY DESIGN | `VS4` | WHY-10: the cap can be filled by anybody, who pays for every share |
| PSH-40 | When a price feed, a pool or another protocol stops or pauses, users can still leave with everything that does not depend on it. | ALREADY SAFE | `VD17`, `VH11`, `VW7` |  |

## Time, order and randomness

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-53 | A waiting time starts again only through the action it belongs to, made by the person it binds. | BY DESIGN | `VH8` | WHY-18: anyone's press starts the hour again, a press that brings nothing included |
| PSH-54 | Two users who act in the same block get the same terms whoever goes first, apart from the price move that the documents describe. | ALREADY SAFE | `VR14` | to two units, which are the roundings |

## Assembly and low-level code

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-78 | Reading or writing one field of a packed word gives its exact value and leaves every neighbouring bit as it was. | N/A |  | the assembly touches no packed word; the compiler writes the one there is, and a harvest leaves the fee and the pause in it (`VT3`) |
| PSH-79 | Bytes that a caller supplies are decoded only after their length is checked, and empty bytes never count as a valid message. | N/A |  | no function takes bytes from its caller |
| PSH-80 | What one contract encodes, the other decodes: the same fields in the same order, and tightly packed data never goes through a standard decoder. | READ |  | `_call` is handed `abi.encodeCall` of the interface's own functions, and the source uses no packed encoding |

## The tests

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-58 | The invariant tests call every function that users, keepers and owners call, with ordinary values, with unfiltered ones, and with transfers sent straight in. | NEW COVERAGE | `VI7`, `VI6` | the campaign changes every setting, the price, its age and the owner; giving the ownership up is left to `VO10`, because it would end the settings of the run |
| PSH-59 | The tests reach the edges on purpose: amounts under a divisor, whole balances, and sums near the largest value of a small type. | ALREADY SAFE | `VD19`, `VM5`, `VW8` | the vault adds nothing in a small type, so the largest sum is a product of `Math512` |
| PSH-60 | A fuzz campaign counts as evidence only when its report shows that the deep states were reached. | ALREADY SAFE | `VI7` |  |
| PSH-61 | Each rule that the documents state for the whole app has a test, and each tested property names the source that promises it. | READ |  | CLAIMS-MAP.md takes each sentence of the comments that says never, only or exactly and names the tests that hold it, or says that it promises nothing; section 4 of SECURITY.md names the tests of each guarantee |
| PSH-62 | A property compares two figures that were computed independently, so that it can fail. | READ |  | the campaign works out each release and each price with `test/kit/Reference.sol`, and never with the vault's own arithmetic (`VI8`) |
| PSH-63 | After a change of the code no test is silently out of date, and each security fix has a test that fails without the fix. | READ |  | undoing the fix of finding F-1 turned `VH13` red, run on 2026-12-25, and no test is skipped |
| PSH-64 | The tests build the system in the order, with the roles and with the settings of the real deployment. | N/A |  | an example that is deployed nowhere |

## Documents, comments and events

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| PSH-55 | For every role, the documents say what it can do at once, what it can do only after a delay, and which actions reach users' funds. | READ |  | SECURITY.md, sections 2 and 7: every power of the owner takes effect at once, and none reaches the holders' assets |
| PSH-56 | The documents name each outside contract the app relies on, who can change it, and what happens to users when it stops. | READ |  | DEPENDENCIES.md, section 3: the asset, the feed and the yield source, who can change each, and what stops with it |
| PSH-57 | Code copied from another project is listed with its origin, its version and each line that was changed. | READ |  | `Math512` names the method it follows, its author and its licence; `src/` has no other file that follows a published one |
