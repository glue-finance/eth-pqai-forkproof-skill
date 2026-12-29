# Zealynx Krait: their public list, answered for this project

**This is not an audit by Zealynx Krait.** The firm did not see, review or sign this project. The questions come from what it published, in Forkproof's words: [ZealynxSecurity/krait](https://github.com/ZealynxSecurity/krait/tree/1d4b5e89c945b2a806744e41304a490cdf9b7a17) (commit `1d4b5e8`, licence: MIT). Left out: the results of public contests used to score the tool, report and severity templates, installation, servers and the bookkeeping of the tool's own passes. Also left out: legal, monitoring and market questions, and questions for the operator of a rollup or the author of a proof circuit, which no test or reader of an app's contracts can answer.

Verdicts: `ALREADY SAFE` (name the test that holds it) · `NEW COVERAGE` (name the test written for this row) · `READ` (no test can say
it: what was read, and what it showed) · `BY DESIGN` (name the `WHY-n`) · `N/A` (why the app has no such thing) · `OPEN FINDING` (name
the `F-n`). A row without a verdict is still open. One row `all` with `N/A` and its reason answers a whole topic.
`npx forkproof auditors --next` shows what to try for the next rows.

## Logic and state

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| KRT-1 | Two stored values that depend on each other are written together on every path: partial, batch, transfer and every way out. | ALREADY SAFE | `VI2`, `VI1`, `VT2` |  |
| KRT-2 | Closing a position clears every record of it, and a position that gets a new id by a merge or a split takes every record along. | ALREADY SAFE | `VW13`, `VW15` | A holder's shares and a payee's credit are the only records of an account |
| KRT-3 | A process made of steps skips none, never goes backwards and never moves again after its last one. | ALREADY SAFE | `VO6`, `VO8`, `VO10` | The hand-over of the ownership is the one process made of steps |
| KRT-4 | Every lock, stake, delegation or listing that a user can make has a way back that works and makes the matching checks. | ALREADY SAFE | `VI6`, `VW4`, `VO8` |  |
| KRT-5 | The first user of an empty contract and the last user to leave are served by the same rules as everybody else. | BY DESIGN |  | WHY-3 and WHY-13: the first depositor pays for 1,000 shares that belong to nobody, and the last holder to leave during a release leaves the unreleased yield behind (`VH20`) |
| KRT-6 | Each item of a batch sees what the items before it changed, and cannot spend money that is only promised. | N/A |  | No function takes a batch |
| KRT-7 | Lists that belong together have equal lengths, no entry counts twice, and removing one breaks no saved index. | N/A |  | No function takes a list and none is stored |
| KRT-8 | An id is checked before it is used: it exists, and it is of the kind, the side and the market that the function is for. | N/A |  | No record has an id: the books are kept by the holder's address |
| KRT-9 | Every branch ends in the documented result or in a revert, and no clamp or caught error hides books that do not add up. | ALREADY SAFE | `VR7`, `VI6`, `VI1` |  |
| KRT-10 | Over a user's whole journey, the contract pays out no more than what came in plus what was earned. | ALREADY SAFE | `VI4`, `VI1` |  |
| KRT-11 | Pooled money that waits for a condition leaves once per approved step, and goes back in full to its payers when the condition fails. | N/A |  | No money waits for a condition or an approved step |
| KRT-12 | Moving users from an old version to a new one keeps every balance, can continue after an interruption, and closes the old version. | N/A |  | There is one version and nothing to move from |

## Who may call

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| KRT-13 | Every function that writes storage or moves value, in helper contracts too, checks who calls it or is open to everybody on purpose. | ALREADY SAFE | `VO1`, `VO7`, `VH6` | The five calls open to everybody are listed in section 3 of SECURITY.md |
| KRT-14 | Two functions that reach the same effect make the same checks, and a function that replaces an inherited one keeps its checks. | ALREADY SAFE | `VD29`, `VI6` | `depositWithPermit` ends in `deposit` itself |
| KRT-15 | No role can raise its own power, and every role can be taken away from a holder who does not cooperate. | BY DESIGN |  | section 7: nobody can take the role from an owner who does not cooperate; the point on the owner says the worst that key can do |
| KRT-16 | The highest role moves in two steps, and nothing that users need stops when nobody holds it. | ALREADY SAFE | `VO6`, `VO10` | WHY-12 says what stays as it was when the ownership is given up |
| KRT-17 | A callback answers only the contract that this contract has just called, and only while that call runs. | N/A |  | The vault has no callback |
| KRT-18 | A stranger's call, made on behalf of a user or with an amount of zero, costs that user no money, no time and no right. | BY DESIGN |  | WHY-18: a stranger who presses `harvest` while the source is empty makes yield that arrives after it wait up to an hour, and none of it is lost (`VH8`); a deposit made for somebody else costs that person nothing (`VD4`) |
| KRT-19 | No check relies on an account having no code, having started the transaction, or staying a plain key account. | ALREADY SAFE | `VR2`, `VR17` |  |

## Calls to other contracts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| KRT-33 | Records are final before the contract calls an address it does not control, and one lock covers all functions that share state. | BY DESIGN |  | WHY-6: `withdraw` and `takeCredit` write their records before they pay (`VX19`, `VX20`); `deposit` and `harvest` measure what arrives, so they write after the outside call, and the one lock covers that moment (`VX17`, `VX21`) |
| KRT-34 | A public view gives a true answer, or refuses, while a call of this contract is still running. | NEW COVERAGE | `VS21`, `VH23` |  |
| KRT-35 | A caller who chooses the target or the data of a call can never spend other users' allowances or act as the contract. | N/A |  | No entry point takes a target or call data, and the vault pulls tokens from its own caller only (`VD24`) |
| KRT-36 | A payee that refuses its payment, or answers with a huge amount of data, stops nobody else. | ALREADY SAFE | `VX14`, `VX22`, `VX23` |  |
| KRT-37 | An outside call is recorded as done only when it succeeded and its value really moved. | BY DESIGN |  | WHY-9: a deposit is booked at what arrived (`VX1`), but the vault does not measure what a payment delivers, so a token that answers `true` and moves nothing is believed |
| KRT-38 | An asset leaves before its payment arrives only if the same call later checks that the payment came in full. | N/A |  | Nothing leaves the vault against a later payment |
| KRT-39 | An exchange happens whole, or the user gets back the asset and the amount that were not used. | N/A |  | The vault makes no exchange |
| KRT-40 | Rewards that an outside protocol pays to this contract are counted once and arrive where they can be used, whoever triggers the payment. | BY DESIGN |  | WHY-2: yield counts only when it arrives while `harvest` runs. What a source sends at any other time is in no book and stays in the vault for good (`VH5`) |
| KRT-41 | A plug-in that strangers can write cannot open the host's lock or change the books of users who did not choose it. | N/A |  | The vault takes no plug-ins; the owner alone names the yield source |
| KRT-42 | A contract reached through a router knows which user acts, and never takes the router for the user. | N/A |  | There is no router: the vault serves its caller, and a contract that calls it for somebody names the receiver (`VD4`) |
| KRT-43 | The interface compiled into this contract matches the deployed one: functions, units, returned values and expected hook answers. | N/A |  | the example is deployed on no chain and has no real asset, feed or source to run against. A project that is deployed adds a test against its real contracts at a named block |
| KRT-44 | A payment due to a token's holder goes to its holder now, and a cost is charged only when the payment was made. | N/A |  | No token stands for a position, so nobody else can become its holder |

## Tokens

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| KRT-45 | A token that keeps a part of each transfer never credits more than what arrived. | ALREADY SAFE | `VX1`, `VX3` |  |
| KRT-46 | The books hold when a token changes balances by itself, up or down. | BY DESIGN |  | WHY-17: a balance that shrinks by itself is not followed by the books, and the last holders wait (`VX12`); one that grows changes nothing (`VX11`) |
| KRT-47 | Unusual tokens are handled: "false" is a failure, no answer is a success, and a refused zero transfer or a missing name breaks nothing. | ALREADY SAFE | `VX4`, `VX5` | No path sends zero units, and no source reads a token's name |
| KRT-48 | An allowance is exactly what the next call needs, works with tokens that refuse to change a used one, and ends at zero. | N/A |  | The vault gives nobody an allowance |
| KRT-49 | Decimals are read from each token, and a wrapped token, its underlying and the app's own unit are never taken for equal. | ALREADY SAFE | `VO14` |  |
| KRT-50 | The app's own tokens and collections follow their published standard, and the sum of all balances equals the supply. | N/A |  | The app has no token and no collection: its shares are a record that does not transfer (`VI2` holds their sum) |

## The native coin

The scan of the source found no place that takes or sends the coin. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault has no payable function, no `receive` and no `fallback` (`VX26`), and no source reads a balance of the coin or sends it |
| KRT-51 | The coin that arrives with a call is counted once, in a batch too, and a part that is not needed returns to the payer. |  |  |  |
| KRT-52 | Coin forced into the contract breaks no rule and changes no price. |  |  |  |
| KRT-53 | The coin and its wrapped form follow the same rules on every path, and an amount of one is never counted as the other. |  |  |  |
| KRT-54 | A payment in coin reaches a smart wallet whose receiving code does real work. |  |  |  |

## NFTs

The scan of the source found no NFT. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault holds no NFT and creates none: its shares are numbers in its own books |
| KRT-157 | The largest number of items holds on every path that creates one: public, reserved, free, batch and by signature. |  |  |  |
| KRT-158 | An item that is locked, staked or made not to move has no side path to a sale, a burn or a second use. |  |  |  |
| KRT-159 | Text that a user can set is escaped before the contract writes it into an item's description or picture. |  |  |  |
| KRT-160 | A place on an entry list is used once, by the wallet it was given to, up to its own limit. |  |  |  |
| KRT-161 | A royalty is worked out from the real sale price and goes to the receiver of that item, and cannot stop the sale. |  |  |  |

## Math, units and casts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| KRT-55 | A formula multiplies before it divides, in a type wide enough for the product. | ALREADY SAFE | `VM1` |  |
| KRT-56 | Each division rounds against the person who could repeat it, and cutting an operation into many small ones never pays. | ALREADY SAFE | `VW4`, `VI3`, `VH2` |  |
| KRT-57 | Each percentage uses the base that the documents name, and the parts of a split add up to the whole, with an owner for the remainder. | ALREADY SAFE | `VH3`, `VH4` |  |
| KRT-58 | Every constant has the value and the scale that its name says, and each math library gets numbers in the scale it expects. | READ |  | Worked out each constant again: `VD1` holds the 1,000 dead shares, `VO4` the 20%, `VH1` the tenth of the presser, `VD15` the hour of a price and `VH7` the hour between two harvests, and `LOCK` is the keccak256 of "vault.lock", as its comment says |
| KRT-59 | A formula is right, or refuses clearly, at zero, at one unit and at its largest input, and no reachable state makes a divisor zero. | ALREADY SAFE | `VM5`, `VM6`, `VW8` | A price is divided by the shares or the released assets, and neither falls under the 1,000 that stay after the last holder |
| KRT-60 | A conversion to a smaller type, or from a signed to an unsigned one, never changes the value silently. | READ |  | One value is stored in a smaller type: `uint64(block.timestamp)` in `harvest`, and 64 bits hold the seconds of 584 billion years. The price is turned into an unsigned number only after the check that it is above zero (`VD14`) |
| KRT-61 | Interest or yield does not depend on how often it is updated, and the longest wait at the highest rate does not overflow. | ALREADY SAFE | `VH14`, `VH17` | The release is worked out from the time of the harvest, never added up call by call |
| KRT-62 | A rule meant for each item is checked on each item, and never on the average of the group. | N/A |  | No rule of the vault is meant for each item of a group |

## Shares and vaults

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| KRT-108 | Tokens sent to a vault without a call take nothing from anybody, the second depositor of an empty vault included. | ALREADY SAFE | `VW9`, `VD6` |  |
| KRT-109 | A preview never promises more than the call gives, and a call for exactly the stated maximum succeeds. | BY DESIGN | `VS2`, `VS3`, `VD7` | WHY-16: at the same second a preview is what the call gives; it says nothing about whether deposits are open |
| KRT-110 | Entering just before a gain is booked, and leaving just after, earns nothing. | ALREADY SAFE | `VH13` |  |
| KRT-111 | A delayed withdrawal is paid once, at a rate fixed by a written rule, and cancelling and asking again gains nothing. | N/A |  | A withdrawal is paid at once: there is no request to wait for |
| KRT-112 | A loss or a penalty reaches everybody who was in when it happened, and nobody escapes it by leaving first. | BY DESIGN |  | WHY-17: a loss is not shared. Whoever withdraws first is paid whole, and the last holders wait (`VX12`) |
| KRT-113 | The total value counts tokens that are lent, staked elsewhere or on their way, each of them once. | N/A |  | The vault holds all of its asset itself: nothing is lent, staked elsewhere or on its way |
| KRT-114 | When one asset of a basket cannot be moved, holders still leave with the others. | N/A |  | The vault holds one asset, not a basket |

## Staking and rewards

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| KRT-115 | A user's rewards are settled before the user's balance or weight changes, on every path. | ALREADY SAFE | `VH15`, `VH16` |  |
| KRT-116 | Somebody who enters now earns nothing from before the entry, and somebody who stays for a moment takes nothing from those who stayed. | BY DESIGN |  | WHY-7: whoever deposits just before a harvest and stays the whole hour earns its full part of that yield; one transaction around the harvest earns nothing (`VH13`) |
| KRT-117 | A transferable receipt takes its reward debt, its waiting time and its limits with it. | N/A |  | Shares do not transfer |
| KRT-118 | One reward token that stops, or has other decimals, touches neither the other rewards nor an exit with the principal. | N/A |  | Yield comes in the one asset the vault holds, and there is no second reward token |
| KRT-119 | The rewards promised to all users never exceed the reward money that the contract holds. | ALREADY SAFE | `VI1`, `VI5` |  |
| KRT-120 | No stranger can restart, stretch or thin out other people's rewards, neither by a small payment nor by a vote. | BY DESIGN |  | WHY-7: whoever deposits during a release earns its part of what is still to come (`VH15`); nobody can restart or stretch a release, because the next harvest is refused until it has ended (`VH7`) |
| KRT-121 | A boost counts only while its condition holds, and its end needs no action by the person who loses it. | N/A |  | There is no boost |
| KRT-122 | One person cannot earn more from a rewarded action, done alone and in circles, than it costs. | ALREADY SAFE | `VH8`, `VW10` | The rewarded action is the press of a harvest |
| KRT-123 | A grant or a payment stream pays by its documented schedule, never more than its total, and cancelling it pays what was earned to that second. | ALREADY SAFE | `VH14`, `VH17` | The release of a yield is the one payment stream, and nobody can cancel it |
| KRT-124 | Each entry of a claim list pays once, to the person it names, and all entries together equal the money set aside. | N/A |  | There is no claim list |

## Prices and oracles

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| KRT-125 | A price that is too old for its own feed, zero, negative or stuck at the feed's built-in limit is refused. | BY DESIGN |  | section 7: an old, zero or negative price is refused (`VD14`, `VD15`), and a price that stays at the lowest or highest value of its source is taken; it can only let a deposit pass the cap or have one refused |
| KRT-126 | Each price is scaled with the decimals of its own feed and of its own token. | ALREADY SAFE | `VO14` | The answer stays in the feed's own decimals, in which the owner writes the cap |
| KRT-127 | No value depends on a price that the caller can move inside the same transaction, a pool token's price included. | ALREADY SAFE | `VD6`, `VH13` |  |
| KRT-128 | Moving an averaged price for its whole window costs more than the app can lose by it. | N/A |  | The vault reads no average price |
| KRT-129 | When a price source fails or two disagree, the app follows a written rule, and exits that need no price still work. | NEW COVERAGE | `VS5` |  |
| KRT-130 | A wrapped, staked or pegged token is valued by a price of its own, not by that of the asset it stands for. | N/A |  | The vault values no token by the price of another: the one feed is named with the asset at creation |
| KRT-131 | Nobody profits from knowing a price before the app does, and a waiting order is filled at the price its rule names. | N/A |  | No order waits for a price, and no share is bought or paid at the feed's price |
| KRT-132 | A rate or a risk limit that is read from an outside contract moves only inside written bounds and at a written speed. | N/A |  | No rate and no risk limit is read from an outside contract |

## Trades, pools and liquidity

The scan of the source found no trade and no pool. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault makes no trade, adds no liquidity and reads no pool |
| KRT-133 | The least result a user accepts is compared with what arrives at the very end, for each token, on every trade, addition and removal. |  |  |  |
| KRT-134 | A trade that the contract makes by itself, such as selling rewards, has a limit that no caller can set to zero. |  |  |  |
| KRT-135 | The app adds or moves liquidity only near a price that already stood, also in a pool that a stranger opened first. |  |  |  |
| KRT-136 | Price ranges use the pool's own spacing, limits and rounding, and a swap across an edge counts each position once. |  |  |  |
| KRT-137 | When a deposit is cut down to fit the pool's ratio, the shares are counted from the cut amounts. |  |  |  |
| KRT-138 | A pool's curve or weights change slowly, so that nobody profits by trading across the change. |  |  |  |
| KRT-139 | A price that follows a curve or the clock matches its formula at every point, the first and last unit included, and stops at its limit. |  |  |  |
| KRT-140 | Going around the router, or trading in the other direction, avoids no fee and no check. |  |  |  |
| KRT-141 | An auction keeps its terms and its highest bid, and ends once: item and money change hands together, or both go back. |  |  |  |
| KRT-142 | A bid in the last seconds extends the auction, up to a stated latest end. |  |  |  |

## Lending and liquidation

The scan of the source found no loan. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault lends nothing and takes no collateral, so there is no debt, no interest and no liquidation |
| KRT-143 | Every borrowing, withdrawal or transfer of collateral ends with a check on final balances and interest up to that second. |  |  |  |
| KRT-144 | A liquidation leaves the position healthier or closes it, and nobody profits from liquidating their own position. |  |  |  |
| KRT-145 | Debt that no collateral covers is written off at once, in a documented order, and not left for the last lenders to leave. |  |  |  |
| KRT-146 | While repayment or added collateral is stopped, seizure is stopped too, and borrowers get time after a restart. |  |  |  |
| KRT-147 | A position too small to pay for its own liquidation cannot be created or left behind. |  |  |  |
| KRT-148 | A borrower cannot stop a liquidation, neither with collateral that nobody can take nor with a tiny payment or a waiting time. |  |  |  |
| KRT-149 | When all the money is lent out, repayment and liquidation still work and the interest rate stays under a cap. |  |  |  |
| KRT-150 | One moment of borrowing or repaying moves neither a cap nor the interest that others pay. |  |  |  |
| KRT-151 | The app's own token is not accepted as security at a price that its holders can push up. |  |  |  |
| KRT-152 | Markets that share contracts keep separate records, and the losses of one stay inside it. |  |  |  |
| KRT-153 | Payments between the long and the short side add up to zero, are capped, and cannot be set by one short trade. |  |  |  |
| KRT-154 | The open positions together never win more than their pool can pay, and winners are closed by force only in a written order. |  |  |  |
| KRT-155 | A position's debt, interest, profit and loss are the same on every path that shows or closes it. |  |  |  |
| KRT-156 | A coin meant to hold a fixed value is created only against enough collateral, and is redeemed for that value less a stated fee. |  |  |  |

## Signatures

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| KRT-89 | A signed message covers every value that changes what the call does, and the one chain and contract it is meant for. | N/A |  | The vault defines no signed message: the approval is the token's own, and the vault asks for its caller's only (`VD24`). The caller, who signed it, names the receiver in the same call |
| KRT-90 | A signature works once, and its number stays used when the action it allowed fails inside the call. | N/A |  | The vault defines no signed message: the approval is the token's own, and the vault asks for its caller's only (`VD24`). The token keeps the number |
| KRT-91 | A rewritten form of a used signature is refused, and so is one from which no signer can be recovered. | N/A |  | The vault recovers no signer (`VR3`): the token refuses or takes the signature |
| KRT-92 | The typed text that the contract hashes names the same fields, order and types as the message that users sign. | N/A |  | The vault hashes no typed text (`VR3`) |
| KRT-93 | A signature has an end date, and its signer can cancel it before that date. | N/A |  | The vault defines no signed message: the approval is the token's own, and the vault asks for its caller's only (`VD24`). The token checks its end date (`VD23`) |
| KRT-94 | A call that brings a signed allowance still works when a stranger used that allowance first. | ALREADY SAFE | `VD22` |  |
| KRT-95 | Two different inputs never give the same hash, and different kinds of signed action never use up each other's numbers. | N/A |  | The vault hashes nothing that anybody signs (`VR3`) |

## Smart accounts

The scan of the source found no smart account code. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault is no wallet and holds no account code; a contract wallet calls it like any other account (`VX25`) |
| KRT-96 | Only the trusted entry contract can start the checking step of a smart account, and only the account itself can run its actions. |  |  |  |
| KRT-97 | The step in which a smart account checks an operation reads and calls only what the shared rules for such accounts allow. |  |  |  |
| KRT-98 | A contract that pays other people's gas pays only for operations it accepted, and is repaid for failed ones too. |  |  |  |
| KRT-99 | A temporary key can do only what it was given: named targets and functions, an amount and an end time. |  |  |  |
| KRT-100 | Recovery of an account by other people waits for a delay, and the owner can stop it during that time. |  |  |  |
| KRT-101 | Only an account itself can add a module, set a fallback handler or join a service, and its safety rules hold on all these paths. |  |  |  |
| KRT-102 | Code that a key account delegates to is set up only with that key's signature, and never reads an earlier code's storage. |  |  |  |

## Several chains

The scan of the source found nothing that crosses chains. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault sends no message to another chain and receives none |
| KRT-162 | When a second-layer chain stops, users have a way out, and after its restart prices are used and positions seized only after a stated pause. |  |  |  |
| KRT-163 | A message from another chain is executed once. |  |  |  |
| KRT-164 | Only the registered partner contract of the registered chain can send instructions, and only through the trusted messenger. |  |  |  |
| KRT-165 | The amount on all other chains never exceeds the amount locked at the source, and what a change of decimals cuts off stays with the sender. |  |  |  |
| KRT-166 | An event on another chain counts only once that chain can no longer undo it. |  |  |  |
| KRT-167 | A message that is too large or fails on arrival keeps its value for its owner, and holds up none of the messages behind it. |  |  |  |
| KRT-168 | A trade that waits for a message is checked on arrival against the user's own limit and deadline. |  |  |  |
| KRT-169 | The receiver named in a message is an account that the user controls on the destination chain. |  |  |  |
| KRT-170 | A bridge counts only different, current signers, and limits the amount that can leave in a period. |  |  |  |
| KRT-171 | A proof that spends hidden money works once, and is tied to its receiver, amount, fee and chain. |  |  |  |

## Votes and proposals

The scan of the source found no vote and no proposal. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | There are no votes and no proposals: one owner writes the settings |
| KRT-172 | Voting power is read at a past moment, so that tokens bought or borrowed after a proposal carry no vote. |  |  |  |
| KRT-173 | The same tokens vote once, whatever is transferred, delegated or unstaked during the vote. |  |  |  |
| KRT-174 | The number of votes needed is above zero, can be reached, and leaves out tokens that nobody can vote with. |  |  |  |
| KRT-175 | An accepted proposal runs once, after a delay that lets others leave first, and can spend only a stated part of the treasury. |  |  |  |
| KRT-176 | Only the named roles can cancel a proposal, and proposing costs enough to stop a flood of them. |  |  |  |

## What an owner can set or stop

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| KRT-20 | Every setting has a lowest and a highest value, and no accepted value makes a later call fail or divide by zero. | BY DESIGN |  | section 7: the fee ends at 20% (`VO4`), but the cap has no limits and the yield source can be any address except the vault, so the owner can make deposits or harvests fail; no value stops a withdrawal (`VO11`) |
| KRT-21 | A change of a rate, a fee or a weight counts from now on: what was earned before is settled at the old value first. | BY DESIGN |  | section 7: the owner can raise the fee, to a fifth at most, just before a harvest, and the yield still waiting in the source pays the new fee; yield already shared keeps the old one (`VO12`) |
| KRT-22 | A change of a setting does not alter an order, a request or a vote that is already open. | ALREADY SAFE | `VO12`, `VW18` | What stays open here is a yield that is being released and a credit that waits |
| KRT-23 | Everything an owner can add to a list the owner can remove, and users of a removed entry can still withdraw and claim. | N/A |  | The owner adds nothing to a list |
| KRT-24 | A pause or a block list covers every path to its effect, and does not stop a seizure, a burn or a repayment that the rules allow. | ALREADY SAFE | `VD9`, `VI6`, `VW7` | `VI6` meets the refusal through both deposit functions |
| KRT-25 | No pause or shutdown, here or in a contract this one depends on, stops users from taking out what is theirs. | BY DESIGN |  | section 7: the owner can stop no withdrawal (`VW7`), but the issuer of the asset can stop the token, and withdrawals wait until it goes on (`VX15`) |
| KRT-26 | A change that can cost users money waits long enough for them to leave, and an emergency power that skips the wait stays narrow and ends. | BY DESIGN |  | section 7: a change of the fee takes effect at once and reaches yield still waiting in the source, at most a fifth of it; it takes nothing a holder already has (`VO11`) |
| KRT-27 | No role, and no function that rescues stray tokens, can take what users deposited or what they are owed. | ALREADY SAFE | `VO11`, `VW18` | No function rescues stray tokens |
| KRT-28 | When an outside contract is replaced, its allowance, its role and the money it held are taken back in the same change. | READ |  | Read `setSettings` and every use of the yield source: the vault gives it no allowance, no role and no tokens, so a replaced source keeps no power over the vault; yield it has not sent stays with it |

## Proxies, clones and upgrades

The scan of the source found no proxy, clone or delegatecall. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault is one contract with no proxy, no clone and no delegate call (`VR5`), and its code cannot be replaced |
| KRT-103 | The implementation behind a proxy cannot be set up by a stranger. |  |  |  |
| KRT-104 | A proxy, its implementation and each of its modules keep their stored words and their function ids apart. |  |  |  |
| KRT-105 | Only the named role can upgrade, and every new version keeps that check and the ability to upgrade. |  |  |  |
| KRT-106 | An upgrade leaves every stored variable where it was, and signatures and requests from before it keep their meaning or are void. |  |  |  |
| KRT-107 | Values fixed in the code of the implementation are the right ones for every proxy that uses it and after every upgrade. |  |  |  |

## Deployment and wiring

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| KRT-29 | Set-up runs once, in the transaction that creates the contract, and no outside code runs in the middle of it. | READ |  | The constructor is the whole set-up and runs once, in the transaction that creates the vault; the only outside call in it reads the asset's `decimals`, and no function can set the vault up again |
| KRT-30 | An address computed before deployment depends on its creator and all parameters, so that no stranger and no reordered block gives it to somebody else. | N/A |  | No address is computed before a deployment |
| KRT-31 | Every outside address and price feed in the deployment is the right one for that chain. | N/A |  | The vault is not deployed (section 1 of SECURITY.md) and has no deploy script |
| KRT-32 | An item created later (a second market, collection or season) gets every setting that the first one got. | N/A |  | The vault creates no further market, collection or season |

## Stopping somebody else

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| KRT-63 | No path that users need walks a list that other people can make longer. | READ |  | `Vault.sol` and `Math512.sol` hold no loop and no list, so no call walks anything; `VG12` prices a harvest the same with 2 and with 52 holders |
| KRT-64 | One bad or skipped item in a loop neither stops the other items nor makes the loop run for ever. | N/A |  | There is no loop |
| KRT-65 | A stranger cannot block others by filling a shared limit, a queue or a list, or by sending an equal request first. | BY DESIGN | `VS4` | WHY-10: the room under a cap is the one shared limit, and anybody can fill it |
| KRT-66 | An open request blocks no other one: not the opposite request of the same user, and not smaller requests behind it. | N/A |  | There are no requests that stay open |

## Time, order and randomness

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| KRT-67 | The user names the worst result and the last moment to accept, and the contract never fills in either of them. | BY DESIGN |  | WHY-16: a deposit takes no smallest number of shares and no last moment; one that lands later is priced at that second, and its shares are worth what was paid less the rounding (`VW4`) |
| KRT-68 | An action exactly on the edge between two periods counts in one of them, never in both and never in neither. | ALREADY SAFE | `VH7`, `VH19`, `VD15` |  |
| KRT-69 | Time is counted in seconds, never in blocks, in a field wide enough for centuries. | ALREADY SAFE | `VR9`, `VR13`, `VR4` |  |
| KRT-70 | Nobody, the block's proposer included, can know or change a random result or a hidden item's content while others can still enter or buy. | N/A |  | Nothing depends on chance and nothing is hidden |
| KRT-71 | A player cannot undo a bad draw, neither by making the call revert nor by asking for a new number. | N/A |  | Nothing depends on chance |
| KRT-72 | An outside service's later answer is matched by id, checked and used once, and a missing answer ends in a new request or a refund. | N/A |  | No outside service answers later: every outside call returns in the same transaction |

## Assembly and low-level code

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| KRT-73 | Assembly cleans the unused bits of short values, and refuses data that is too short instead of reading zeros. | ALREADY SAFE | `VX29`, `VX9` | The compiler decodes every argument; the one answer read in assembly is checked for its length first |
| KRT-74 | Assembly writes only to memory it reserved, and makes the checks that the compiler no longer makes: sign, overflow and a zero divisor. | ALREADY SAFE | `VM1`, `VM3`, `VM6` | No assembly block of the sources writes to memory |
| KRT-75 | Writing one field of a packed word leaves its neighbours as they were, for every index of a packed list. | ALREADY SAFE | `VT3`, `VI8` | `VT3`: a harvest leaves the fee and the pause that share its word. `VI8`: the owner rewrites both during releases, which go on by the harvest's own time |
| KRT-76 | Code that forwards a call hands back the answer and the error of the called code unchanged. | N/A |  | The vault forwards no call |
| KRT-77 | No caller can choose which storage slot is written. | READ |  | Read every write: the compiler places the variables and derives the slots of `sharesOf` and `creditOf` from an address, and the one slot written in assembly is the constant `LOCK` |
| KRT-78 | A temporary value that lives until the end of the transaction is cleared before the call that set it ends. | ALREADY SAFE | `VR8`, `VR19` |  |

## The tests

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| KRT-81 | A test of a bug measures who lost how much, and the same steps without the attack show no loss. | ALREADY SAFE | `VH13`, `VW9`, `VW10` |  |
| KRT-82 | A proof of a bug stops passing as soon as the faulty line is corrected. | READ |  | The one closed finding is F-1. Its proof is not published, because `audit-poc/` stays out of git; what can be shown is the reverse: with the fix taken out (nothing is ever locked) `VH13` turned red, run on 2026-12-25 |
| KRT-83 | No assertion is loosened, and no input narrowed, to make a test pass. | READ |  | Read the tests that allow a difference (`VD5`, `VW4`, `VH13`, `VX11`, `VR14`, `VG12`, `VG20`): each says beside it which rounding, or how much gas, it allows |
| KRT-84 | Tests deploy with the production script and settings, and reach every state through public calls only. | READ |  | No test writes a storage word: `vm.store` stands nowhere. `vm.etch` stands where the code at an address is the subject (`VX10`, `VR17`, `VS15`) and in the controls of the gas meter. There is no production script to share, because the vault is not deployed |
| KRT-85 | Where the risk lies in an outside contract, the test runs the real one on a copy of the chain at a named block. | N/A |  | the example is deployed on no chain and has no real asset, feed or source to run against. A project that is deployed adds a test against its real contracts at a named block |
| KRT-86 | Random sequences of calls check the rules that must always hold, and most of the calls in them succeed. | READ |  | `VI7` fails unless every action lands and every refusal is met. The last run of the campaign prints its counts; one read on 2026-12-25 had 400 calls: 299 landed, 79 were refused as the rules say (`VI6`), and 22 had nothing to do |
| KRT-87 | Every limit and every fix is tested on both sides: a value just inside that lands, and one just outside that meets the exact error. | READ |  | Found both sides of every limit: the fee (`VO4`), the price (`VD14`), its age (`VD15`), the cap (`VD16`), the hour (`VH7`), the decimals (`VO14`), the first deposit (`VD18`), the smallest later one (`VD19`), the shares held (`VW13`) and the size of a result (`VM5`, `VM7`) |
| KRT-88 | A review calls code safe only with the property it keeps and the cases that were tried, and keeps an unproven suspicion written down as open. | READ |  | Read ATTACK-MAP.md: each attack that holds names what the attacker does, its tests and why it fails, and "Where to push next" lists what nobody has tried |

## Documents, comments and events

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| KRT-79 | Every path that changes state emits its event, with the values that were really applied. | NEW COVERAGE | `VS25`, `VS13`, `VO3` | WHY-21 |
| KRT-80 | What the documents and comments say about fees, limits, order, rounding and the powers of each role is what the code does. | READ |  | WHY.md, SECURITY.md, ARCHITECTURE.md, ATTACK-MAP.md, DEPENDENCIES.md, FORK-EXPOSURE.md and the comments of `Vault.sol` were read against the code on 2026-12-25; the sentences that had fallen behind were corrected |
