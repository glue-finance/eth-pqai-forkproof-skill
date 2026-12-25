# The sweep

Every class of bug that Forkproof knows, answered for this project: one row for one class, one table for one file of `references/audit/bug-classes/`.

Verdicts: `ALREADY SAFE` (name the test that holds it) · `NEW COVERAGE` (name the test written for this row) · `READ` (no test can say
it: what was read, and what it showed) · `BY DESIGN` (name the `WHY-n`) · `N/A` (why the app has no such thing) · `OPEN FINDING` (name
the `F-n`). A row without a verdict is still open. One row `all` with `N/A` and its reason answers a whole topic.
`npx forkproof auditors --next` shows what to try for the next rows.

## 01 Access and entry points

`references/audit/bug-classes/01-access-and-entry-points.md`. Applies when: always. Every contract with a state-changing external or public function has these classes.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C01-1 | Every state-changing entry point checks its caller, and checks the right subject | ALREADY SAFE | `VO1`, `VW13`, `VD24` | `takeCredit` reaches the caller's own credit only (`VW16`) |
| C01-2 | A hand-over of a role leaves exactly one holder, who can act | ALREADY SAFE | `VO6`, `VO7`, `VO9` | every owner entry point compares its caller with the one stored `owner` (`VO1`) |
| C01-3 | A callback answers only the contract that is meant to call it | N/A |  | the vault has no callback that another contract calls |
| C01-4 | One-time wiring runs once, and only for the party meant to run it | N/A |  | there is no initialiser and no wiring step: the constructor writes the asset, the feed and the treasury |
| C01-5 | The system's own contracts are never accepted as a user | NEW COVERAGE | `VS12`, `VO5`, `VD4` | the vault itself is refused as receiver, treasury, owner and yield source; WHY-19 says why no other address is |
| C01-6 | Every entry point of a family carries the family's check | NEW COVERAGE | `VS1` | a signed deposit meets every check of a plain one, because it runs it |
| C01-7 | A self-service variant of a routed flow reaches no function that only the router may call | N/A |  | one contract, no router and no function kept for one |

## 02 Semantic-guard asymmetry

`references/audit/bug-classes/02-semantic-guard-asymmetry.md`. Applies when: your contract has two or more entry points that write the same state, a setting that is stored now and executed later, or a view that previews what an entry point will do. Almost every app has one of the three.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C02-1 | Two functions that write the same state make the same checks | NEW COVERAGE | `VS1` | a signed deposit meets every check of a plain one, because it runs it |
| C02-2 | A documented bound holds at every entry point that takes the same input | NEW COVERAGE | `VS1` | a signed deposit meets every check of a plain one, because it runs it |
| C02-3 | Every setter of an accrued value settles before it sets | BY DESIGN |  | section 7, the owner: yield still waiting in the source pays the new fee; yield already shared does not (`VO12`) |
| C02-4 | An earlier setting on a flow cannot take the share a later role was promised | ALREADY SAFE | `VH3`, `VO4` | the presser's part comes out of the fee, never out of the holders' part |
| C02-5 | A rule is checked on every path into the state it guards | BY DESIGN |  | WHY-10: a yield can carry the vault above its cap, because the cap refuses deposits only |
| C02-6 | One list of refused addresses serves every contract of the system | BY DESIGN |  | WHY-14: `0xaa` is not refused as a receiver, a treasury or an owner; the vault itself is |
| C02-7 | An id is resolved through its kind before anything else is read from it | N/A |  | no entry point takes an id: shares and credits are kept by account |
| C02-8 | A lesser role's setter leaves the owner's fields as they were | N/A |  | the owner is the only role that writes a setting |
| C02-9 | A configuration the write accepts is a configuration the execution can run | BY DESIGN |  | WHY-12 and section 7, the yield source: a source that reverts every harvest is accepted, and stays for good once the ownership is given up; deposits and withdrawals go on (`VH11`) |
| C02-10 | A protocol fee is taken on the whole gross amount, before any share is carved off | ALREADY SAFE | `VH3`, `VH4` |  |
| C02-11 | A rate is applied once along a path | ALREADY SAFE | `VH3`, `VH4` |  |
| C02-12 | The same failure answers the same error, and the kind of a target is checked before the caller | BY DESIGN | `VS15`, `VX7`, `VS8` | WHY-20: a failed transfer is `BadAsset` everywhere; a failed read keeps the outside contract's own words |
| C02-13 | A quote subtracts every cut the execution takes | ALREADY SAFE | `VD7`, `VW4` |  |
| C02-14 | A quote of a call that would be refused answers zero | BY DESIGN | `VS2` | WHY-16: a preview is a price and no permission |
| C02-15 | A quote runs the steps the entry point runs before it decides | ALREADY SAFE | `VD7`, `VW4` | the one step before the price is the part of the yield still locked, and both sides run it |

## 03 Measured deltas and token weirdness

`references/audit/bug-classes/03-measured-deltas-and-token-weirdness.md`. Applies when: your contract receives, holds, sends or burns a token it did not write, or the native coin. If the only token it ever touches is one plain token you deployed yourself, only the classes on custody buckets and on what an entry point reports apply.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C03-1 | What a pull books is what arrived | ALREADY SAFE | `VX1`, `VX3`, `VX11` |  |
| C03-2 | A transfer's answer is checked, and a missing answer is accepted | NEW COVERAGE | `VX5`, `VX10`, `VS15` |  |
| C03-3 | Decimals are read, bounded and used, never assumed | ALREADY SAFE | `VO14` | the cap is the only formula that uses the decimals |
| C03-4 | The books hold when a balance moves without a transfer | BY DESIGN |  | WHY-17 for a balance that shrinks, WHY-2 for one that grows: the books do not follow either |
| C03-5 | A token that stops transferring stops only its own paths | ALREADY SAFE | `VX13`, `VX14`, `VX15` |  |
| C03-6 | Allowances, transfer maximums and second addresses are handled | NEW COVERAGE | `VS17`, `VS27` | the vault gives no allowance and has one asset at one address |
| C03-7 | An exit works after a token has changed its behaviour | ALREADY SAFE | `VX2`, `VX7`, `VX15` |  |
| C03-8 | Slippage limits judge the venue's figures, and payouts forward what was measured | N/A |  | the vault trades nowhere, so there is no venue whose figures a limit could judge |
| C03-9 | A second attempt to pull happens only after a refusal | N/A |  | a deposit pulls once, with one `transferFrom`, and has no second way |
| C03-10 | A measured take counts its own units once | ALREADY SAFE | `VX17`, `VX21` |  |
| C03-11 | An amount another contract declares is paid only up to what was measured | ALREADY SAFE | `VX3`, `VX23` | the yield source declares nothing that is read; the yield is the rise of the balance |
| C03-12 | The step after a measured move uses the measured amount | ALREADY SAFE | `VX1`, `VX3` |  |
| C03-13 | A step is capped at the caller's own bucket, not at the contract's whole balance | ALREADY SAFE | `VW13`, `VW17`, `VI1` |  |
| C03-14 | A balance that cannot be read is not a balance that did not change | ALREADY SAFE | `VX7`, `VX9` |  |
| C03-15 | One asset has one name inside a call | N/A |  | one asset, one address; the coin is not accepted (`VX26`) |
| C03-16 | A payment into a settlement contract is settled from the measured amount | N/A |  | the vault pays into no settlement contract |
| C03-17 | A plug-in books what reached its own balance, not what it was offered | N/A |  | the vault is no plug-in of another contract |
| C03-18 | A token is admitted by the check the rest of the pipeline needs | NEW COVERAGE | `VS9`, `VO14` |  |
| C03-19 | A burn that somebody else's call carries has a last resort | N/A |  | the vault burns no token: its shares are numbers in its own books |
| C03-20 | A burn is credited with what was destroyed, not with what left | N/A |  | the vault burns no token: its shares are numbers in its own books |
| C03-21 | A burn is measured at every address the protocol counts as destroyed | N/A |  | the vault burns no token: its shares are numbers in its own books |
| C03-22 | What an entry point reports is what happened | ALREADY SAFE | `VX1`, `VX3`, `VW1` |  |

## 04 Reentrancy

`references/audit/bug-classes/04-reentrancy.md`. Applies when: your contract makes any external call to an address it does not fully control: a token transfer or `approve`, a payment in the native coin, a callback, an oracle, a plug-in. A contract that calls nobody skips this file.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C04-1 | State is final before foreign code runs, and every entry point shares one lock | NEW COVERAGE | `VS20`, `VX17`, `VX21` |  |
| C04-2 | A second contract that reads this one meets a settled state | N/A |  | one contract: no second one of the system reads it |
| C04-3 | A view that prices something never answers from the middle of an update | NEW COVERAGE | `VS21`, `VH23` |  |
| C04-4 | Ownership does not move in the middle of an exit | N/A |  | shares do not transfer, so no position changes hands |
| C04-5 | Principal is out and booked before any other asset is paid | N/A |  | an exit makes one payment in one asset |
| C04-6 | A path without the lock does not move the open call's context | N/A |  | no call selects a context; the only transient word is the lock's mark |
| C04-7 | A selected context is restored when bodies nest | N/A |  | no call selects a context; the only transient word is the lock's mark |
| C04-8 | Nothing else is counted in a balance measured around a foreign call | ALREADY SAFE | `VX17`, `VX21` |  |
| C04-9 | An amount leaves storage before the first external call of any kind, `approve` included | ALREADY SAFE | `VX19`, `VX20` |  |
| C04-10 | A caught failure leaves the value with the same owners | ALREADY SAFE | `VD22`, `VD23` |  |
| C04-11 | A path is chosen from state, not from a failure the caller can cause | BY DESIGN |  | WHY-8: a refused signature leads to the plain deposit the caller could have asked for |
| C04-12 | A path chosen because a record exists also checks whose record it is | N/A |  | no path is chosen because a record exists |

## 05 Rounding, precision and units

`references/audit/bug-classes/05-rounding-precision-units.md`. Applies when: your contract divides, applies a percentage, converts between shares and assets, or handles tokens of different decimals.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C05-1 | Multiply before you divide, with room for the product | ALREADY SAFE | `VM1`, `VM2`, `VM3` | every product of the vault goes through `Math512` |
| C05-2 | Each division rounds against the party who can repeat it | ALREADY SAFE | `VW4`, `VW19`, `VH2` |  |
| C05-3 | Many small operations pay no more than one large one | NEW COVERAGE | `VS22`, `VS35` |  |
| C05-4 | A fee is computed on the quantity the documents name | ALREADY SAFE | `VH4`, `VX3` |  |
| C05-5 | Every number carries its unit, and only equal units are added | READ |  | Every line of arithmetic in `Vault`: amounts are added to amounts, shares to shares and seconds to seconds, a fraction of 1e18 is always divided by 1e18, and the cap and `usdOf` are both in the feed's decimals. The one crossing is the first deposit, which sets one share for each unit. |
| C05-6 | An admission check reads the value, not the presence | NEW COVERAGE | `VS9`, `VS10` |  |
| C05-7 | The remainder of a split goes to a named party | ALREADY SAFE | `VH2`, `VH3`, `VH4` |  |
| C05-8 | A bound of "one unit" is restated in what a unit is worth | ALREADY SAFE | `VO14` | fewer than 6 decimals are refused, so one unit is at most a millionth of a token |
| C05-9 | A quote rounds where the execution rounds, in the same order | ALREADY SAFE | `VD7`, `VD31`, `VW4` |  |
| C05-10 | An asset and the claim behind it shrink by one computation, not by two | ALREADY SAFE | `VW3`, `VI3` | the caller names shares, and the asset is worked out from them once |
| C05-11 | A conversion that rounds to zero carries the amount forward | ALREADY SAFE | `VH2`, `VH22` | a presser's part that rounds to zero stays in the treasury's part |
| C05-12 | A rule that closes small remainders is checked against what the venue can pay | N/A |  | no rule closes a small remainder |
| C05-13 | A price that goes through a square root keeps its digits | N/A |  | no price goes through a square root |

## 06 Share-vault economics

`references/audit/bug-classes/06-share-vault-economics.md`. Applies when: your contract mints shares, units or a wrapped token against assets it holds, or pays a redemption as a fraction of what it holds (an ERC-4626 vault, a pool of liquidity, a wrapper of an NFT collection, a redeemable token).

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C06-1 | The first depositor cannot take the second one's deposit | ALREADY SAFE | `VW9`, `VW10`, `VD19` |  |
| C06-2 | A donation moves no value between holders beyond their shares | ALREADY SAFE | `VD6`, `VW9`, `VH5` |  |
| C06-3 | The last holder can leave, and takes what is left | BY DESIGN |  | WHY-13 and WHY-3: the yield not released yet and the dead shares' part stay behind |
| C06-4 | Entering and leaving in one block earns nothing that was already pending | ALREADY SAFE | `VH13`, `VH14` |  |
| C06-5 | Nothing earned waits for the last one out, or for a newcomer | BY DESIGN |  | WHY-7: whoever deposits during a release earns a part of a yield from before it came (`VH15`) |
| C06-6 | A redemption divides by everything that has a claim | ALREADY SAFE | `VI2`, `VI5`, `VW1` |  |
| C06-7 | A final redemption lets the caller name the least it accepts | BY DESIGN | `VS3` | WHY-16: a withdrawal needs no least amount, because the quote is a floor |
| C06-8 | Units nobody can ever spend are left out of the supply once, and only once | BY DESIGN |  | WHY-3: the 1,000 dead shares are counted in the supply and earn like any other share |
| C06-9 | A forgiven rounding is written down and taken back | N/A |  | no rounding is forgiven: a payment is what the division gives, rounded down |

## 07 Denial of service and griefing

`references/audit/bug-classes/07-dos-and-griefing.md`. Applies when: always. Every contract has at least one exit that must work, and most make a call that can fail.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C07-1 | No path walks a list that others can grow | ALREADY SAFE | `VG12` | no source of the vault holds a loop |
| C07-2 | One recipient that refuses holds nobody else | ALREADY SAFE | `VX14`, `VX22` |  |
| C07-3 | A stranger's dust does not make a user's call revert | BY DESIGN | `VS4` | WHY-10: a stranger's unit can make a deposit of exactly the room under the cap fail |
| C07-4 | No rule rests on the contract's own native balance being an exact number | N/A |  | no rule reads the coin's balance, and the vault takes no coin (`VX26`) |
| C07-5 | No queue or quota can be filled by a stranger | BY DESIGN | `VS4` | WHY-10: the room under the cap goes to whoever comes first; without a cap there is no limit to fill |
| C07-6 | Nobody else can restart a user's wait | BY DESIGN |  | WHY-18: a stranger's press starts the hour again for everybody who would press |
| C07-7 | A rule that refuses cannot be set off by a stranger | N/A |  | no rule refuses a call because something was left over on the vault |
| C07-8 | Every position can be closed from every state it can reach | ALREADY SAFE | `VI5`, `VI6`, `VW7` |  |
| C07-9 | A third-party payee inside an exit cannot stop the exit | N/A |  | a withdrawal pays its caller or the receiver its caller names, and nobody else |
| C07-10 | An exit's work is bounded by what is owed now, not by history | ALREADY SAFE | `VT2`, `VG16` | a withdrawal has no loop, and reads one word more while a yield is released |
| C07-11 | The largest legal call fits in one transaction | ALREADY SAFE | `VG20` | the largest call of any user takes about 154,000 regular gas of the 16,777,216 a transaction may use |
| C07-12 | A step that promises not to revert makes every read tolerantly | N/A |  | no step promises not to revert |
| C07-13 | A read copies a bounded part of the answer | NEW COVERAGE | `VS18` | the answer is copied whole, and a megabyte stops no payment (WHY-9) |
| C07-14 | A limit of the host cannot be filled cheaply by a stranger where you need it | N/A |  | the vault depends on no limit that another contract shares out |
| C07-15 | A share of a scarce place is not granted for money that can leave again | N/A |  | no rule grants a part of a limited place for a payment; the cap counts the assets booked, which fall again with a withdrawal |
| C07-16 | A second holding follows its schedule, not the growth of the first | N/A |  | nothing vests |
| C07-17 | A bound of the venue's own arithmetic is out of reach of a real actor | N/A |  | the vault holds no position at a venue |
| C07-18 | A plug-in cannot leave the host's books different from its balance | N/A |  | the yield source gets no allowance and no tokens, so it has no power over the vault's balance |
| C07-19 | No branch depends on gas | ALREADY SAFE | `VR1`, `VR7` |  |
| C07-20 | Whoever sends the transaction can make any tolerated call fail | ALREADY SAFE | `VD23`, `VD25` | the one tolerated call is the signed approval; without it the call is a plain deposit |
| C07-21 | A failure branch only leaves things as they were | ALREADY SAFE | `VD22`, `VD23`, `VD25` |  |
| C07-22 | Decide before the call instead of catching after it | BY DESIGN |  | WHY-8: the approval is tried and its refusal ignored, because a stranger may have used the signature first |
| C07-23 | A decision before a call includes the callee's numeric limits | N/A |  | no result of another contract is computed before it is called |
| C07-24 | A plug-in call that is allowed to fail cannot be starved by the caller | N/A |  | the yield source is no guard of any call, and its failure reverts the harvest (`VH10`) |
| C07-25 | A side effect that is due is not skipped by a small gas budget | N/A |  | the one `try` holds the signed approval; no step that is due runs inside it |
| C07-26 | New storage written after foreign code has run can still be paid for | NEW COVERAGE | `VS23` |  |
| C07-27 | No promise rests on the gas a callee leaves behind | READ |  | The documents and the comments of the sources: none says that a call lands although a contract it calls uses up its gas. They say that the vault reads no gas, and that a call which cannot finish reverts whole. |
| C07-28 | A price is never computed from a read that was not answered | ALREADY SAFE | `VX7`, `VX9` |  |
| C07-29 | A fact learned from a probe cannot be fixed wrongly by a stranger | N/A |  | the vault learns and stores no fact from a call that may fail |
| C07-30 | A read about a fresh asset uses the fact the entry point will use | ALREADY SAFE | `VD31`, `VD18` | for an amount, while deposits are open |
| C07-31 | A dead record is removed when others would keep paying for it | ALREADY SAFE | `VG10`, `VG12` |  |
| C07-32 | A view does not subtract against a record that was deleted or restarted | N/A |  | no view subtracts against a stored starting point of a record |

## 08 Oracles, flash loans and AMM integration

`references/audit/bug-classes/08-oracles-flash-loans-amm.md`. Applies when: your contract reads a price or a pool's state, swaps, adds or removes liquidity, runs as a hook or in a callback of an AMM, takes or gives flash loans, or counts votes by balance. The last group ("Walks over history") applies to any contract that pays rewards by walking periods, with or without a pool.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C08-1 | No value is read from a price the caller can move in its own transaction | ALREADY SAFE | `VD6`, `VW9` | a share is priced on the vault's books; the feed is read for the cap only |
| C08-2 | Moving an averaged price costs more than it brings in | N/A |  | no averaged price is read |
| C08-3 | An oracle's answer is checked before it is used | NEW COVERAGE | `VS6`, `VS7`, `VS8`, `VD14` |  |
| C08-4 | The user's limits come from the user, and the call has a deadline | BY DESIGN |  | WHY-16: a deposit takes no smallest number of shares, and one included late mints fewer shares worth the same |
| C08-5 | A swap or loan callback trusts only the pool the contract itself called | N/A |  | no swap, no loan and no callback |
| C08-6 | Power that comes from a balance is read from the past | ALREADY SAFE | `VH13`, `VH14` | the reward follows the shares held during the release, not the shares held at the harvest |
| C08-7 | A share of future rewards does not depend on where the entrant left the price | N/A |  | no reward and no entry is measured with a pool's price |
| C08-8 | A careful price reference states how much it under-counts an honest entrant | N/A |  | no reward and no entry is measured with a pool's price |
| C08-9 | A value fixed at entry is safe only while holding a false price is expensive | N/A |  | no reward and no entry is measured with a pool's price |
| C08-10 | A reward split by an average gives each participant only the seconds it held | ALREADY SAFE | `VH14`, `VH15` |  |
| C08-11 | A shared clock does not treat hours at different times as the same hours | N/A |  | there is one release for all holders, and no clock shared between times |
| C08-12 | A trade the contract makes is limited to the price range it was sized for | N/A |  | the vault makes no trade |
| C08-13 | A limit on spending is not made of numbers the caller sets in the same transaction | N/A |  | the vault makes no trade |
| C08-14 | A trade the contract makes has a least amount out, not only a price limit | N/A |  | the vault makes no trade |
| C08-15 | The size of a trade follows the fee the venue charges | N/A |  | the vault makes no trade |
| C08-16 | Liquidity is added for passive holders only near a price that already stood | N/A |  | the vault adds no liquidity |
| C08-17 | A fallback mint does not sell where the owner's range would not | N/A |  | the vault adds no liquidity |
| C08-18 | A step that must run with an operation cannot be starved through an inner call | N/A |  | the vault runs inside no callback of a venue, and no due step runs in a `try` |
| C08-19 | A hook skips only its host's own calls | N/A |  | the vault is no hook |
| C08-20 | A reference starts with the venue, not with the first deposit of money | N/A |  | the vault remembers no price |
| C08-21 | A quiet pool with a gap can carry the reference away, and the loss is bounded | N/A |  | the vault remembers no price |
| C08-22 | A price memory sees the whole block, not only its last trade | N/A |  | the vault remembers no price |
| C08-23 | A memory that waits after being touched can be held for a stated time only | N/A |  | the vault remembers no price |
| C08-24 | Every wait on a slow reference has a stated longest time | N/A |  | the vault remembers no price |
| C08-25 | A price that crossed empty space is not remembered as a market price | N/A |  | the vault remembers no price |
| C08-26 | A test that measures against the honest price keeps that price still | N/A |  | the vault remembers no price |
| C08-27 | Rows that share one pool position are separated by the contract's own books | N/A |  | the vault holds no pool position |
| C08-28 | Two books never claim the fees of the same position | N/A |  | the vault holds no pool position |
| C08-29 | Fees that arrive with a change of liquidity are booked, never refused | N/A |  | the vault holds no pool position |
| C08-30 | A walk ends exactly at the point its mark stores | N/A |  | no reward is paid by a walk over history |
| C08-31 | The caller chooses how far one call walks | N/A |  | no reward is paid by a walk over history |
| C08-32 | A part of a walk restarts no clock | N/A |  | no reward is paid by a walk over history |
| C08-33 | A view that repeats an entry point's arithmetic is compared with it on every call | ALREADY SAFE | `VD7`, `VW4`, `VI8` |  |
| C08-34 | A probe of an unknown contract cannot run its state-writing fallback | N/A |  | the vault probes no contract to learn what it is |
| C08-35 | On a rollup, a price and a deadline wait for the sequencer | N/A |  | no rollup is named as a target; the price is read for the cap only, and an old one stops deposits, never a withdrawal |
| C08-36 | A token that stands for another asset is priced by its own market | N/A |  | no share and no payment uses the feed: it only counts the deposit cap |

## 09 Plug-ins on a shared host, and selling through a posted-price market

`references/audit/bug-classes/09-plugins-and-posted-price-markets.md`. Applies when: part 1, your contract calls code that somebody other than you registers. Part 2, your contract converts one asset into another through an external market that posts a fixed price. Part 3, your contract stores a rate limit, a minimum with a maximum, a mode, or any setting that a later call reads: almost always.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C09-1 | What the host hands one plug-in, or believes from it, reaches no other party | N/A |  | one yield source serves all holders alike, and the vault hands it nothing |
| C09-2 | The host books its own movements, never a figure the plug-in reports | ALREADY SAFE | `VX3`, `VX23` |  |
| C09-3 | A plug-in that may only refuse can do nothing else | N/A |  | no plug-in is asked whether a call may go on |
| C09-4 | A plug-in can hurt only the parties who chose it | N/A |  | the one source is named by the owner for the whole vault; no holder chooses a plug-in |
| C09-5 | A change of terms voids every order prepared against the old terms | N/A |  | the vault sells nothing through a market |
| C09-6 | Proceeds are attributed by where they land | N/A |  | the vault sells nothing through a market |
| C09-7 | A badly set price costs the margin or the wait, and nothing else | N/A |  | the vault sells nothing through a market |
| C09-8 | The market's own code is a dependency: audit it, call it, do not copy it | N/A |  | the vault sells nothing through a market |
| C09-9 | The size of a lot and its price are set together | N/A |  | the vault sells nothing through a market |
| C09-10 | The clock of a rate limit starts only on an execution worth its cost | BY DESIGN |  | WHY-18: a press that brings nothing takes the hour too |
| C09-11 | Switching a limit off forgets its clock | N/A |  | the hour between two harvests is a constant and cannot be switched off |
| C09-12 | A minimum is never stored above its maximum | N/A |  | no setting has a minimum beside a maximum |
| C09-13 | A record is read only under the mode it was written for | N/A |  | no record is read under a mode |
| C09-14 | A stored setting means the same at the write and at the use | ALREADY SAFE | `VH3`, `VD16`, `VH9` | the fee, the cap and the value for no source; a source that cannot answer is row C02-9 |

## 10 Lending-shaped flows

`references/audit/bug-classes/10-lending.md`. Applies when: your contract lets anyone take an asset now and return it later, in the same transaction (a flash loan, a settlement layer that balances at the end) or over time (a loan with collateral); or your contract keeps its assets in such a place.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | the vault lends nothing, takes no collateral, and keeps its asset in its own balance |
| C10-1 | A loan closes only when what was lent and its fee came back |  |  |  |
| C10-2 | A repayment is an explicit payment, never a rise of the balance |  |  |  |
| C10-3 | The books stay true while a loan is open |  |  |  |
| C10-4 | Whatever stops a repayment stops the seizure too |  |  |  |
| C10-5 | Accrual is settled before a setting that prices it changes |  |  |  |
| C10-6 | The check and the settlement read the same state |  |  |  |

## 11 Staking and reward accounting

`references/audit/bug-classes/11-staking-and-rewards.md`. Applies when: your contract pays a person according to how much they held and for how long. Part 5 applies only when the reward follows a schedule kept by periods, with a rate that can rise, or when a counter is stored rounded.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C11-1 | A position earns only from the moment it exists | ALREADY SAFE | `VH15`, `VI8` |  |
| C11-2 | Rewards are settled before a balance changes | ALREADY SAFE | `VH15`, `VH16`, `VI8` |  |
| C11-3 | Nobody moves another person's lock or clock by acting for them | N/A |  | a holder has no lock and no clock of its own |
| C11-4 | Rewards are paid on the schedule: not early, not held back | ALREADY SAFE | `VH14`, `VH17`, `VH19` |  |
| C11-5 | One reward token that stops does not stop the others | N/A |  | the yield is paid in one asset, the vault's own |
| C11-6 | Two classes of claimants never share one budget word | ALREADY SAFE | `VW17`, `VI1` |  |
| C11-7 | Value that waits belongs to those who earned it, not to those present when it is spent | BY DESIGN |  | WHY-7: a yield belongs to whoever holds shares while it is released |
| C11-8 | Two cohorts fed from one stream draw only through their own accumulator | N/A |  | one kind of share, one group of holders |
| C11-9 | The rule for a member who settles late is written, bounded and shown | N/A |  | nobody settles: the price of a share holds what was released |
| C11-10 | A reward is never credited where nobody can ever earn it | BY DESIGN |  | WHY-13: a yield not released when the last holder leaves stays behind the dead shares |
| C11-11 | The settlement before a change of weight covers the empty case | NEW COVERAGE | `VS24` | WHY-13 says what the first depositor finds |
| C11-12 | A stored record carries its whole identity | N/A |  | a record is one number for each account, in one asset; the account is its whole identity |
| C11-13 | Every list and every divisor is bounded at both ends | ALREADY SAFE | `VW8`, `VH20`, `VD18` | no list is kept, and the dead shares keep the divisor at 1,000 or more |
| C11-14 | No call walks a list that other people can lengthen | ALREADY SAFE | `VG12` |  |
| C11-15 | A setting of the seller does not bind the buyer | N/A |  | shares do not transfer, so there is no buyer |
| C11-16 | What a token is cannot change in the block it is sold | N/A |  | shares do not transfer, so none is sold |
| C11-17 | Value already earned stays claimable when its asset leaves the list | N/A |  | one asset, fixed at the creation; there is no list it could leave |
| C11-18 | What was earned is priced by the settings in force when it was earned | BY DESIGN |  | section 7, the owner: yield still waiting in the source is shared by the fee of the harvest that brings it |
| C11-19 | A schedule pays the same whatever the cadence of the calls | BY DESIGN |  | WHY-18: whoever presses chooses the second, and yield that arrives after a press waits for the next one |
| C11-20 | A closed-form step gives the same result as the steps it replaces, a cap included | N/A |  | the release is one straight line, with no steps it replaces |
| C11-21 | A read makes the settlement its entry point would make | ALREADY SAFE | `VD7`, `VW4` |  |
| C11-22 | A history that only its owner lengthens still fits in one transaction, or can be paged | N/A |  | no history is kept for an account |
| C11-23 | A parameter fixed by the first user cannot be chosen with borrowed value | N/A |  | the first deposit fixes nothing it can choose: one share for each unit |
| C11-24 | The charge and the payment are rounded at the same grain | N/A |  | no periods and no stored counter: the release is one line worked out from `lockedYield` and `lastHarvest` |
| C11-25 | A rounding at an edge is safe for a falling rate AND for a rising one | N/A |  | no periods and no stored counter: the release is one line worked out from `lockedYield` and `lastHarvest` |
| C11-26 | A correction belongs to the history, not to the call | N/A |  | no periods and no stored counter: the release is one line worked out from `lockedYield` and `lastHarvest` |
| C11-27 | Corrections that stack over one stretch do not depend on where a claim is cut | N/A |  | no periods and no stored counter: the release is one line worked out from `lockedYield` and `lastHarvest` |
| C11-28 | A reward that starts inside a period pays nothing for the time before its start | N/A |  | no periods and no stored counter: the release is one line worked out from `lockedYield` and `lastHarvest` |
| C11-29 | The stored order of a position's changes is the order in which they happened | N/A |  | no periods and no stored counter: the release is one line worked out from `lockedYield` and `lastHarvest` |

## 12 Clones, initialisers, proxies, storage layout and deployment

`references/audit/bug-classes/12-clones-proxies-storage.md`. Applies when: your system has more than one contract, a proxy, a clone, an `initialize` function, a linked library, a `delegatecall`, or a contract near the size limit. For one plain contract, read only the last two classes.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C12-1 | An implementation contract cannot be initialised by a stranger | N/A |  | no implementation contract: the vault is one plain contract |
| C12-2 | An initialiser runs once, and only for the deployer | N/A |  | no initialiser: the constructor does it once |
| C12-3 | A clone's storage and its library's storage never overlap | N/A |  | no clone, and no library with storage |
| C12-4 | An upgrade keeps every stored word where it was | N/A |  | the vault cannot be upgraded |
| C12-5 | `delegatecall` reaches only code the deployment fixed | N/A |  | the vault makes no `delegatecall` (`VR5`) |
| C12-6 | No selector of the proxy hides one of the implementation | N/A |  | no proxy stands in front of the vault |
| C12-7 | An upgrade does not change what an immutable said | N/A |  | the vault cannot be upgraded |
| C12-8 | Every address one piece holds of another is asserted and can be read | N/A |  | one contract, so no piece holds the address of another; the asset, the feed, the treasury and the source can be read |
| C12-9 | The published addresses and the published interfaces belong to the same version | N/A |  | nothing is deployed, so no address is published |
| C12-10 | Changing a library from linked to compiled-in keeps its behaviour | N/A |  | the one library, `Math512`, is compiled in |
| C12-11 | A field packed into a live word changes only its own bits | ALREADY SAFE | `VT3`, `VI8`, `VO3` | `fee`, `lastHarvest` and `depositsPaused` share the only packed word |
| C12-12 | Every contract of the system can be deployed on every target chain | ALREADY SAFE | `VR6`, `VG19` | no target chain is named yet; section 5 of FORK-EXPOSURE.md compares the state gas with a block of 60,000,000 |
| C12-13 | The library code you ship is a released version, pinned and unchanged | READ |  | `src/` imports no library. `Math512` is the project's own file and names the method it follows; the tests use `forge-std` 1.9.4, the version the README names |

## 13 Signatures and replay

`references/audit/bug-classes/13-signatures-and-replay.md`. Applies when: your contract calls `ecrecover`, a signature library, `permit`, or `isValidSignature`. If it authorises by `msg.sender` alone, the whole file is N/A: write that with its reason. Authorising by `msg.sender` is also the design that removes every class below, so ask first whether the signature is needed.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | the vault acts on its caller alone and recovers no signer (`VR3`); `depositWithPermit` hands the caller's signature to the token, which checks it |
| C13-1 | A signed message is executed once |  |  |  |
| C13-2 | A signed message is valid on one chain and on one contract |  |  |  |
| C13-3 | A signed message expires |  |  |  |
| C13-4 | One message has one accepted form |  |  |  |
| C13-5 | A failed recovery is never an account |  |  |  |
| C13-6 | A signature is judged by the terms that were signed |  |  |  |

## 14 Cross-chain delivery and differences between chains

`references/audit/bug-classes/14-cross-chain.md`. Applies when: parts 1 and 3, you deploy on any chain other than the one you tested on. Part 2, value or a message crosses. An app on one chain only writes parts 1 and 2 as N/A with that reason, and still checks part 3.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C14-1 | An id names one record in the world, or the app says it does not | N/A |  | the vault gives out no ids |
| C14-2 | An amount is read with the decimals of the chain it is on | N/A |  | no amount comes from another chain; the decimals are read from the asset itself at the creation (`VO14`) |
| C14-3 | Time is measured in seconds, not in blocks | ALREADY SAFE | `VR4`, `VR9`, `VR13` |  |
| C14-4 | Every instruction the build uses exists on every target chain | N/A |  | no target chain is named yet; the bytecode holds only instructions that Ethereum defines today (`VR12`) |
| C14-5 | The native coin and its wrapped form are what the code expects | N/A |  | the vault uses neither the coin nor its wrapped form |
| C14-6 | The powers of a bridged asset's issuer are known | N/A |  | the vault is deployed on no chain, and no bridged asset is named; the powers of any issuer are in section 7 of SECURITY.md |
| C14-7 | Instructions written here are checked where they land | N/A |  | no message and no value crosses to another chain |
| C14-8 | Funds sent to an address computed from their instructions obey only those instructions | N/A |  | no message and no value crosses to another chain |
| C14-9 | An address computed for another chain rests on three facts that cannot be checked here | N/A |  | no message and no value crosses to another chain |
| C14-10 | An address that anyone can fund treats every order as a stranger's | N/A |  | no message and no value crosses to another chain |
| C14-11 | Instructions never name a record of another chain by a number anyone can take | N/A |  | no message and no value crosses to another chain |
| C14-12 | A fee per action is not paid again on funds that came back | N/A |  | no message and no value crosses to another chain |
| C14-13 | Each contract fits in one transaction and one block of its chain | ALREADY SAFE | `VG19`, `VR6` | no target chain is named yet; section 5 of FORK-EXPOSURE.md compares the state gas with a block of 60,000,000 |
| C14-14 | A deploy margin is measured on the right part of the bill | ALREADY SAFE | `VG19` | the regular gas is held to the transaction's limit, and the state gas is asserted apart |

## 15 Centralisation, roles and settings

`references/audit/bug-classes/15-centralisation-and-settings.md`. Applies when: any address can do something that others cannot, or any stored value that somebody writes changes how a later call behaves: almost always. A contract with no role and no setting writes N/A for the roles and still reads the last three classes when it has batch calls or copies settings.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C15-1 | No role can move the users' funds | ALREADY SAFE | `VO11`, `VO12`, `VW18` |  |
| C15-2 | A fee or a rate changes within bounds and with notice | BY DESIGN |  | section 7, the owner: the fee is bounded at 20% (`VO4`) and a change has no delay |
| C15-3 | Nobody can pause an exit | ALREADY SAFE | `VO11`, `VW7`, `VI6` |  |
| C15-4 | A role changes hands in two steps, and giving it up is final | ALREADY SAFE | `VO1`, `VO6`, `VO10` | a renounced vault has the zero address as its owner, and every entry point refuses whoever is not the owner |
| C15-5 | Every setter checks its value and announces it | NEW COVERAGE | `VS13`, `VO3`, `VO4` |  |
| C15-6 | Every power a role has is written next to the list of what it cannot do | READ |  | Sections 2 and 7 of SECURITY.md beside `setSettings`: closing deposits, the cap, the fee on yield still in the source and a source that never answers are each written there. `withdraw` and `takeCredit` read no setting. |
| C15-7 | A role cannot be handed to a contract that will never use it | ALREADY SAFE | `VO5`, `VO9`, `VO13` | the vault itself is refused as treasury and as owner |
| C15-8 | An owner's write does not check unchanged records against outside state | N/A |  | the settings are five plain values, and writing them calls no contract |
| C15-9 | A switch stops exactly what its name says | ALREADY SAFE | `VD9`, `VI6`, `VW7` |  |
| C15-10 | The owner of a destination cannot hold up somebody else's automatic payment | N/A |  | no automatic payment goes to a place somebody else controls: a harvest credits |
| C15-11 | "The one created in this call" never falls back to a default id | N/A |  | no call creates something that a later step of the same call names |
| C15-12 | A copy of settings is exact, or it is refused | N/A |  | no settings are copied |

## 16 External calls and payments

`references/audit/bug-classes/16-external-calls-and-payments.md`. Applies when: always. A token transfer is an external call too.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C16-1 | A payee that refuses its payment stops nobody else | ALREADY SAFE | `VX14`, `VX22` |  |
| C16-2 | No payment depends on a fixed amount of gas | ALREADY SAFE | `VR1` |  |
| C16-3 | The result of every low-level call is checked | ALREADY SAFE | `VX5`, `VX29`, `VR7` |  |
| C16-4 | The size of an answer is not the callee's choice | NEW COVERAGE | `VS18` | the answer is copied whole, and a megabyte stops no payment (WHY-9) |
| C16-5 | A call to an address without code is not a success | NEW COVERAGE | `VS15`, `VS16`, `VX10` |  |
| C16-6 | `msg.value` is spent once | N/A |  | no entry point is payable |
| C16-7 | Every coin that can enter can leave | ALREADY SAFE | `VX26` | no coin can enter |
| C16-8 | The beneficiary can use what it was credited | BY DESIGN |  | WHY-5: a treasury that is a contract unable to call `takeCredit` never gets its credit |
| C16-9 | A third party's code never runs inside somebody else's call | ALREADY SAFE | `VX14` | a harvest credits its two payees and calls neither |
| C16-10 | A recipient the caller named cannot stop the call or change its result | ALREADY SAFE | `VX19`, `VX22` |  |
| C16-11 | A payee nobody chose in the call is credited, never pushed to | ALREADY SAFE | `VX14` |  |
| C16-12 | A stranger does not choose where another person is paid | N/A |  | no entry point pays an account other than its caller or the receiver its caller names |
| C16-13 | The contract is never its own payee | ALREADY SAFE | `VD11`, `VW12`, `VO5` |  |
| C16-14 | Change goes back to who paid, last, and only the exact amount | N/A |  | no call gives change back |
| C16-15 | A stray unit on a router stops nobody | N/A |  | there is no router |
| C16-16 | Funds kept for one party are out of reach of another party's call | ALREADY SAFE | `VW16`, `VW17`, `VI1` |  |
| C16-17 | Two balances of one person leave by two independent ways | NEW COVERAGE | `VS19` |  |
| C16-18 | A callback receives every argument its interface documents | N/A |  | the vault calls no callback of its users |
| C16-19 | What is recorded after a payment is what was true before it | READ |  | `Vault.withdraw` and `Vault.takeCredit`: every book entry and event is written before `_push`, and nothing is written after it except the lock's mark. |
| C16-20 | The events of a call add up | NEW COVERAGE | `VS25` |  |
| C16-21 | An open settlement of somebody else does not stop a payment | N/A |  | the vault pays through no settlement contract |

## 17 Low-level code, assembly, casts and packed words

`references/audit/bug-classes/17-low-level-assembly-casts.md`. Applies when: your code has a cast to a narrower type, an `unchecked` block, an `assembly` block, a packed struct, a hand-written port of another protocol's math, a view that computes what a call will do, or a `try`. Almost always at least one.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C17-1 | A narrowing cast never loses a value silently | READ |  | The sources hold one narrowing cast, `uint64(block.timestamp)` in `Vault.harvest`. Seconds pass 64 bits only after hundreds of billions of years. |
| C17-2 | An `unchecked` block cannot wrap | ALREADY SAFE | `VM1`, `VM3`, `VM7` |  |
| C17-3 | Assembly reads and writes the bytes it means to | ALREADY SAFE | `VX29`, `VX30`, `VM1` |  |
| C17-4 | Packed fields never overlap | N/A |  | no word is packed by hand; the one shared word is laid out by the compiler (`VT3`) |
| C17-5 | A saturated clock does not switch a guard off unnoticed | N/A |  | no clock is saturated |
| C17-6 | A total is bounded where it is written, not only through its parts | N/A |  | every total is a full word |
| C17-7 | Every store to a narrow field has the same check | N/A |  | the two narrow fields, `fee` and `lastHarvest`, are each written in one place |
| C17-8 | A checked bound leaves a way forward | N/A |  | no checked bound of a narrow field stands in a step that repeats |
| C17-9 | The total is narrowed, not the amount that is added | N/A |  | no total is narrowed |
| C17-10 | A sum of amounts the caller names is refused with a typed error | N/A |  | no entry point adds two amounts that its caller names |
| C17-11 | A reader that must not revert does not rely on `try` | N/A |  | no reader promises not to revert |
| C17-12 | A foreign answer is checked word by word before it becomes a narrow type | NEW COVERAGE | `VS8`, `VS9` |  |
| C17-13 | Every refusal of the shipped build carries a reason | BY DESIGN | `VS8`, `VS15` | WHY-20: an answer that is missing or misshapen reverts with no data, and nothing moves |
| C17-14 | A displayed amount uses the token's own decimals | N/A |  | the vault displays no amount |
| C17-15 | A port of another protocol's math refuses what the original refuses | ALREADY SAFE | `VM5`, `VM6`, `VM7` | `Math512` follows a published method and refuses what it refuses: a divisor of zero, and a quotient that does not fit |
| C17-16 | A view answers wherever the call it mirrors lands | ALREADY SAFE | `VD7`, `VW4` |  |
| C17-17 | A quote runs every step its call runs, in the same order | ALREADY SAFE | `VD7`, `VW4` |  |
| C17-18 | Incoming money never slows an automatic action down | N/A |  | no automatic action is sized or timed by a payment that comes in |
| C17-19 | An automatic purchase receives something, or is not made | N/A |  | the vault buys nothing |

## 19 Integrating another protocol

`references/audit/bug-classes/19-integrating-another-protocol.md`. Applies when: your contract, your keeper or your interface calls a contract you did not write: an AMM, a lending market, a vault, a staking pool, a bridge, a launchpad, a position NFT.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C19-1 | Your app calls the host from a frame in which the host can answer | N/A |  | the vault calls its asset, its feed and its source from its own entry points, never from inside a callback of theirs |
| C19-2 | No decision of your app rests on gas | ALREADY SAFE | `VR1`, `VR7` |  |
| C19-3 | You forward what arrived, not what was quoted | N/A |  | the vault forwards no amount to another protocol |
| C19-4 | The approval names the contract that pulls, and nothing else | N/A |  | the vault gives no allowance |
| C19-5 | The value sent is exactly what the call asks for | N/A |  | the vault sends no coin |
| C19-6 | A list you pass has no duplicates and is as long as one transaction allows | N/A |  | the vault passes no list |
| C19-7 | The host's numeric limits are tested before value depends on them | N/A |  | no value rests on a numeric limit of another contract |
| C19-8 | Each limit you set binds the direction you think it binds | N/A |  | the vault passes no limit and no deadline of its own |
| C19-9 | A fact the host learns once is learned in your own transaction | N/A |  | the vault relies on no fact that another contract learns once and keeps |
| C19-10 | Your app works when its own payout is refused | ALREADY SAFE | `VX15`, `VH10` | a yield the token or the source refuses to pay leaves the vault as it was, and the press can be made again |
| C19-11 | Your app can use the form in which it is paid | N/A |  | the source pays in the vault's own asset, and what arrives is measured (`VX3`) |
| C19-12 | Change comes back to the payer, in a place your app watches | N/A |  | no call of the vault to another contract gives change back |
| C19-13 | Every owner and every recipient is named on purpose | BY DESIGN |  | WHY-14: a caller behind the shared address `0xaa` that names no receiver leaves its shares to everybody |
| C19-14 | No value and no role is handed to an address that nobody can act for | BY DESIGN | `VS14`, `VS12` | WHY-19: the vault refuses itself, and any other address is the caller's choice |
| C19-15 | A full exit asks for everything it should be paid | N/A |  | the vault holds no position and no id at another protocol |
| C19-16 | The kind of an id is stored with the id | N/A |  | the vault holds no position and no id at another protocol |
| C19-17 | Whoever holds the token is the owner | N/A |  | the vault holds no position and no id at another protocol |
| C19-18 | A bought position is what the buyer read | N/A |  | the vault holds no position and no id at another protocol |
| C19-19 | Waits and cooldowns are part of your flow | N/A |  | the vault holds no position and no id at another protocol |
| C19-20 | Value that waits for a call is collected on a cadence, or shown as waiting | BY DESIGN |  | WHY-18: yield waits in the source until somebody presses, and the pay for pressing is a tenth of the fee |
| C19-21 | The terms are read in the transaction that relies on them | NEW COVERAGE | `VS11`, `VO14` | the decimals are read once, for the USD value only; no share depends on them |
| C19-22 | Each power that can touch your users is tried at its worst value | ALREADY SAFE | `VX16`, `VH11`, `VW7` | the issuer, the source and the feed, each at its worst |
| C19-23 | An id is taken from the host's answer, never computed | N/A |  | the vault takes no id from another contract |
| C19-24 | A destination that can disappear is checked at the write and at the execution | BY DESIGN |  | section 7, the yield source: its address is not checked at the write; a dead one stops new yield only, until the owner names another |
| C19-25 | A quote equals the call that follows it in the same block | ALREADY SAFE | `VD7`, `VW4` |  |
| C19-26 | A quote of zero is not a payout, and "unknown" is not zero | N/A |  | the vault reads no quote of another contract |
| C19-27 | A value read inside somebody's payout is not used as a price | N/A |  | the vault prices its shares on its own books, never on another contract's value |
| C19-28 | An average price is what the host's formula says it is | N/A |  | no average price is read |
| C19-29 | A possible action is not shown as a promise | N/A |  | the project has no interface |
| C19-30 | One failure has one meaning in your app | ALREADY SAFE | `VX6`, `VX7`, `VH10` | the vault reads nobody's error: a refused transfer is `BadAsset`, and a refused reading or harvest passes through as it is |
| C19-31 | Each figure your indexer keeps has one source | N/A |  | the project has no indexer |
| C19-32 | The code of the person you serve runs on your keeper's gas | N/A |  | the project runs no keeper, and a press runs no payee's code |
| C19-33 | A fee is the number that is stored, zero included | ALREADY SAFE | `VH2`, `VH3` |  |
| C19-34 | "Not now" is told apart from "broken" | N/A |  | the project runs no automation that would have to tell the two apart |
| C19-35 | Long work can be cut into parts that add up | N/A |  | no call does work that grows, so none has to be cut |
| C19-36 | Your trigger cannot be used to skip what it should cause | ALREADY SAFE | `VH10`, `VX15` |  |

## 20 Chance, secrets, votes and auctions

`references/audit/bug-classes/20-chance-secrets-votes-auctions.md`. Applies when: your contract draws a winner, an item or an order; stores a value that people must not know yet; executes what holders voted for; or sells to the best bid before an end time.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C20-1 | Nothing that must stay unknown is written on the chain or sent to it | N/A |  | nothing in the vault is secret or drawn by chance |
| C20-2 | A random result can be neither known nor steered while people can still enter | N/A |  | nothing in the vault is secret or drawn by chance |
| C20-3 | A choice hidden first and opened later is tied to its author and to all its terms | N/A |  | nothing in the vault is secret or drawn by chance |
| C20-4 | What was voted for is what runs, once, and nobody can stand in the proposal's way | N/A |  | one owner writes the settings: no vote and no proposal |
| C20-5 | Votes are moved, never made or lost | N/A |  | one owner writes the settings: no vote and no proposal |
| C20-6 | An auction has a shortest and a longest length, and its last second gives no advantage | N/A |  | no auction and no contest |
