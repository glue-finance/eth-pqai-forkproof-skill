# Trail of Bits: their public list, answered for this project

**This is not an audit by Trail of Bits.** The firm did not see, review or sign this project. The questions come from what it published, in Forkproof's words: [trailofbits/skills](https://github.com/trailofbits/skills/tree/c8b882174a4a67ef0ff56ea9eb1f02fd62e764e5) (commit `c8b8821`, licence: CC-BY-SA-4.0). Left out: The scanners for Algorand, Cairo, Cosmos, Solana, Substrate and TON, the evaluation files, and the instructions for tools, report formats and severity tables. The plugins about C, web applications and general tooling hold no check about a contract.

Verdicts: `ALREADY SAFE` (name the test that holds it) · `NEW COVERAGE` (name the test written for this row) · `READ` (no test can say
it: what was read, and what it showed) · `BY DESIGN` (name the `WHY-n`) · `N/A` (why the app has no such thing) · `OPEN FINDING` (name
the `F-n`). A row without a verdict is still open. One row `all` with `N/A` and its reason answers a whole topic.
`npx forkproof auditors --next` shows what to try for the next rows.

## Logic and state

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| TOB-1 | Every rule the documents state holds on every path that reaches the state it protects, not only on the path the tests use. | READ |  | the writers of every stored variable, listed in section 3 of ARCHITECTURE.md: the one bounded value with two writers is the treasury, and both refuse the same two addresses (`VO5`, `VO13`) |
| TOB-2 | A shared check answers yes only after it has tested the same condition, whichever branch it took. | READ |  | the checks that several calls share are `lock`, `usdOf` and `_call`: none of them has a branch that answers before its condition was tested |
| TOB-3 | After every call, a stored total equals the sum of the parts it stands for. | ALREADY SAFE | `VI1`, `VI2` |  |
| TOB-4 | An exit made in two steps lowers the user's balance once in all. | N/A |  | a withdrawal is one call |
| TOB-5 | The state of a position changes only along the transitions the documents list. | ALREADY SAFE | `VT1`, `VT2`, `VI6` | a position is a number of shares: a deposit and a withdrawal are the calls that change it, and every call ends by its rule |
| TOB-6 | A function finishes its own bookkeeping before it hands control to outside code. | BY DESIGN | `VX17`, `VX21` | WHY-6: a deposit and a harvest measure what arrived, so they write their books after the outside call, under the lock |
| TOB-7 | A result computed outside the chain is accepted only after the contract has verified what makes it valid. | N/A |  | no list, route or proof worked out off-chain is handed in |
| TOB-8 | The same calculation or check stands in one place in the source, and every caller uses that one. | NEW COVERAGE | `VD7`, `VW4` | `deposit` runs `previewDeposit` and `withdraw` runs `previewWithdraw`; `_write` alone checks the settings, and `onlyOwner` alone the owner |
| TOB-9 | Every function and branch that ships can be reached by some call. | READ |  | each internal function has a caller, each `revert` is met by a test that expects its selector, and step 4 of `.forkproof/check.sh` looks for code that nothing uses |

## Who may call

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| TOB-10 | The project keeps a full list of the functions that change state, and the list says who may call each one. | READ |  | section 3 of SECURITY.md lists nine functions with who may call each; `Vault.sol` has the same nine that change state, and no `receive` or `fallback` |
| TOB-11 | A callback acts only for the one contract that is meant to call it. | N/A |  | the vault has no callback |
| TOB-12 | No permission rests on the caller being a plain wallet. | ALREADY SAFE | `VR2`, `VX25`, `VR17` |  |
| TOB-13 | A function that carries only a pause check or a re-entry lock is safe for anybody to call. | ALREADY SAFE | `VT1`, `VT2`, `VT3` | each call changes its caller's own records and the totals, and no setting; `VT4` shows the same for a credit |
| TOB-14 | A modifier refuses exactly the callers its name says it refuses. | ALREADY SAFE | `VX17`, `VR8` | `lock` refuses a call made inside another one, and no call made after it; `onlyOwner` refuses everybody but the owner (`VO1`) |
| TOB-15 | A function taken over from a parent contract, or overridden, keeps the permission check that the parent had. | N/A |  | the vault inherits from no contract |
| TOB-16 | A call that bundles several calls gives none of them more rights than it has alone. | N/A |  | no function runs a list of calls; calls that a wallet puts in one transaction end as they do apart (`VR19`) |
| TOB-17 | Each role can do only what its task needs, and no two roles overlap without a written reason. | ALREADY SAFE | `VO1`, `VO7`, `VO11` | the roles are the owner and the account it offered the ownership to |
| TOB-18 | A role can be withdrawn, and its holder loses every power in that same transaction. | ALREADY SAFE | `VO6`, `VO8`, `VO10` |  |
| TOB-19 | A role passes to a new holder only after that holder has accepted it. | ALREADY SAFE | `VO6`, `VO7`, `VO8` |  |
| TOB-20 | The loss of one private key does not let the finder take the users' funds. | ALREADY SAFE | `VO11`, `VO12` | the owner's key is the only one with powers over the vault |

## Calls to other contracts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| TOB-30 | A step that fails is never reported as a success. | ALREADY SAFE | `VX5`, `VX6`, `VX10` |  |
| TOB-31 | Two arguments of the same type cannot be swapped without somebody noticing. | BY DESIGN | `VD23`, `VD25` | WHY-8: `depositWithPermit` takes two numbers and two words of one type; swapped, the token refuses the signature and the call goes on as an ordinary deposit, which lands only on an allowance given earlier |

## Tokens

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| TOB-77 | A deposit is credited with what arrived, also when the token starts to charge for transfers later. | NEW COVERAGE | `VX31` |  |
| TOB-78 | A token that returns nothing is accepted, and a token that returns `false` is treated as a refusal. | ALREADY SAFE | `VX4`, `VX5` |  |
| TOB-79 | The books stay right when a token changes balances without a transfer, or pays income to its holders. | BY DESIGN | `VX11`, `VX12` | WHY-2 and WHY-17: the books hold amounts, a growth is in no book, and the last holders bear a loss |
| TOB-80 | Tokens that their issuer pauses or blocks stop only the users and paths which use them. | ALREADY SAFE | `VX13`, `VX15` |  |
| TOB-81 | An exit still works after the issuer has replaced the token's code. | ALREADY SAFE | `VX2`, `VX7`, `VX19` | a token that starts to keep a part, stops answering its balance or calls its receiver still pays the one who leaves |
| TOB-82 | An allowance is set in a way that the strictest tokens accept, and none is left over after the call. | N/A |  | the vault gives no allowance; a signed deposit uses up the one it asked for (`VD21`) |
| TOB-83 | A step whose amount is zero is skipped, so that a token which refuses zero transfers blocks nothing. | READ |  | `deposit` refuses zero, `takeCredit` refuses an empty credit, `_credit` returns on zero, and a share is never worth under one unit (it opens at one, and `VI3` shows that no action lowers it), so the vault never sends a transfer of zero |
| TOB-84 | A token that can be reached at two addresses is one asset in the books, also for a rescue function. | N/A |  | one asset, fixed at the creation: no function takes a token's address and none rescues tokens |
| TOB-85 | Tokens with 2, 6, 18 and 24 decimals all give correct results, or are refused on entry. | NEW COVERAGE | `VS10`, `VO14` |  |
| TOB-86 | A request to move the largest possible number is credited with the amount that really moved. | NEW COVERAGE | `VS17` |  |
| TOB-87 | A token that calls the sender or the receiver during a transfer gains nothing by calling the contract again. | ALREADY SAFE | `VX17`, `VX19`, `VX20` |  |
| TOB-88 | Moving tokens from the contract's own address does not depend on whether the token asks an allowance for that. | READ |  | `_push` pays with `transfer`; `transferFrom` stands only in `_pull`, where the payer is the caller and never the vault itself |
| TOB-89 | Destroying units works with a token that refuses transfers to the zero address. | N/A |  | the vault never burns the asset, and its shares are a number and not a token |
| TOB-90 | A signed approval counts only when the allowance has really changed. | NEW COVERAGE | `VS28`, `VD23` |  |
| TOB-91 | A token's name and symbol are treated as hostile text wherever they are read or shown. | N/A |  | the name and the symbol are read nowhere |
| TOB-92 | No rule relies on a token's total supply or on one holder's balance while they can be borrowed or minted for one transaction. | ALREADY SAFE | `VD6`, `VH13`, `VX8` |  |
| TOB-93 | The documents say what somebody who holds most of a token's supply can do to the app. | BY DESIGN | `VS4` | WHY-10: whoever holds most of the asset can fill the cap, and takes nothing from anybody inside |
| TOB-94 | The rule for which tokens are admitted is written, and the contract itself enforces it. | BY DESIGN | `VO13`, `VO14` | section 7: the decimals are enforced; that the asset must not shrink a balance by itself is written, and the contract cannot see it |
| TOB-95 | The app's own token answers `true` on success, reports its decimals as `uint8`, and follows the standard in every function. | N/A |  | the vault issues no token: shares are numbers in `sharesOf`, and they do not transfer |
| TOB-96 | New units of the app's own token are created only within a limit that users can read. | N/A |  | the vault issues no token: shares are numbers in `sharesOf`, minted for what arrived |

## The native coin

The scan of the source found no place that takes or sends the coin. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | no function takes, sends or books the coin (`VX26`) |
| TOB-76 | Where the chain's coin can also be moved as a token, one unit of it is counted once. |  |  |  |

## NFTs

The scan of the source found no NFT. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | the asset is an ERC-20 token; no collectible is held, minted or moved |
| TOB-97 | A collectible sent to a contract arrives only when that contract accepts it. |  |  |  |
| TOB-98 | An existing id never changes its number, an id that does not exist has no owner, and no id moves to the zero address. |  |  |  |
| TOB-99 | Moving or burning a collectible clears the approval that its last owner gave. |  |  |  |
| TOB-100 | The receiver of a collectible cannot use the arrival callback to mint or claim twice. |  |  |  |

## Math, units and casts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| TOB-32 | Only amounts of the same unit and the same number of decimals are added or compared. | ALREADY SAFE | `VD16`, `VO14` | the cap is the one place where two units meet |
| TOB-33 | A number from another contract is read with the scale which that contract uses. | ALREADY SAFE | `VD32`, `VO14` | the feed's scale and the asset's decimals |
| TOB-34 | An amount is converted with the decimals of its own token. | ALREADY SAFE | `VO14` |  |
| TOB-35 | A rate is divided by the full scale it was written in. | ALREADY SAFE | `VH1`, `VH4` |  |
| TOB-36 | A yearly rate is turned into a rate per second before it is multiplied by seconds. | N/A |  | no yearly rate: a yield is an amount, released over 3,600 seconds |
| TOB-37 | Every branch of a function returns its answer in the same unit. | ALREADY SAFE | `VD31`, `VH14`, `VW6` |  |
| TOB-38 | Multiplication comes before division, and the product has room for the largest inputs. | ALREADY SAFE | `VM1`, `VM3`, `VM5` |  |
| TOB-39 | A division never turns an amount that somebody is owed into zero without a rule that says who keeps it. | ALREADY SAFE | `VD19`, `VH2` |  |
| TOB-40 | The direction of each rounding is written down, and repeating a small operation gains the caller nothing. | NEW COVERAGE | `VS22`, `VS35` | WHY-4 writes down the direction of each |
| TOB-41 | Every `unchecked` block has a written reason why its result cannot wrap. | ALREADY SAFE | `VM1`, `VM3`, `VM7` | `Math512.sol` holds the two blocks, each with its reason beside it |

## Prices and oracles

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| TOB-101 | No price that the app relies on can be moved by a caller inside the caller's own transaction. | ALREADY SAFE | `VD6`, `VH13` | the price of a share; the feed is read for the cap only |
| TOB-102 | A price is used with the number of decimals that its source reports, and in the direction which the formula needs. | READ |  | `usdOf` answers in the feed's own decimals and `capUsd` is written in the same ones, so no decimals of the feed are assumed; `VD32` holds a price with a fraction |

## Trades, pools and liquidity

The scan of the source found no trade and no pool. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | the vault trades nothing and reads no pool |
| TOB-103 | A price taken from a pool's square root is squared and scaled back by both factors. |  |  |  |

## Signatures

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| TOB-104 | A missing key, an unset signer or an empty signature is always a refusal. | BY DESIGN | `VD23`, `VD25` | WHY-8: a signature that the token refuses, an empty one included, leaves an ordinary deposit on an allowance given earlier |
| TOB-105 | The person who sends a message does not choose how it is verified. | N/A |  | the vault checks no signature itself (`VR3`): the token does, in one way |
| TOB-106 | A signed voucher works once, for the person it names, and stops working at its end date. | NEW COVERAGE | `VS29`, `VD24`, `VD23` |  |
| TOB-107 | The bytes that are hashed can be read back in one way only. | N/A |  | the vault hashes nothing |

## Votes and proposals

The scan of the source found no vote and no proposal. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | no vote and no proposal: one owner writes the settings |
| TOB-108 | A vote counts what the voter held before the proposal began, never what was borrowed for the vote. |  |  |  |

## What an owner can set or stop

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| TOB-25 | Zero, empty and the largest value each have one written meaning, and none switches a protection off by accident. | NEW COVERAGE | `VS34`, `VS13`, `VO2` | zero is no cap and no source; the largest cap is a cap like any other |
| TOB-26 | Every duration, rate and limit has a lowest and a highest allowed value. | BY DESIGN | `VS34`, `VO4` | WHY-10: the fee has a highest value; any cap may be written, because none touches those inside |
| TOB-27 | Two settings that contradict each other are never stored together. | N/A |  | none of the five settings bounds another one |
| TOB-28 | No role can take the users' funds, or keep users from leaving with them. | ALREADY SAFE | `VO11`, `VW7` |  |
| TOB-29 | A change that touches the users' money waits for a published delay in which they can leave, or its setting can never change. | BY DESIGN |  | section 7, the owner: a fee of 20% can be written just before a harvest, with no delay |

## Proxies, clones and upgrades

The scan of the source found no proxy, clone or delegatecall. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | no proxy, no `delegatecall` (`VR5`), no initialiser and no second version; the one low-level call, to the asset, refuses an address with no code (`VX10`) |
| TOB-69 | An upgrade leaves every stored value readable under its old name. |  |  |  |
| TOB-70 | Only the named role can change the code, and users have time to leave before a change takes effect. |  |  |  |
| TOB-71 | The logic contract behind a proxy cannot be taken over or used directly to harm the proxy. |  |  |  |
| TOB-72 | No function of a proxy hides a function of the code behind it. |  |  |  |
| TOB-73 | A constant or immutable value read through a proxy is the one that was meant for that proxy. |  |  |  |
| TOB-74 | A call forwarded to an address without code is refused, never taken for a success. |  |  |  |
| TOB-75 | The steps of an upgrade or a migration are written down and were rehearsed against a copy of the live state. |  |  |  |

## Deployment and wiring

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| TOB-21 | Nobody but the deployer can set a new contract's owner or first settings. | ALREADY SAFE | `VO1`, `VO2` | the constructor writes them |
| TOB-22 | A constructor or initialiser refuses values that the later setters would refuse. | ALREADY SAFE | `VO5`, `VO13` | both run `_write`, which checks, stores and announces the settings |
| TOB-23 | A contract whose settings are not written yet refuses to work, instead of working without protection. | ALREADY SAFE | `VH9`, `VO13` | an asset, a feed and a treasury are needed at the creation, and a harvest needs a source; a new vault has no cap, which is what a cap of zero means (`VO2`) |
| TOB-24 | No test shortcut, free mint or placeholder key is part of what is deployed. | READ |  | `Vault.sol` has no mint, no faucet and no test switch; the mocks stand in `test/` and nothing in `src/` imports them |

## Stopping somebody else

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| TOB-47 | No function has to walk a list that strangers can make longer. | ALREADY SAFE | `VG12` | the source has no loop |
| TOB-48 | One receiver that refuses its payment does not stop the payments of the others. | ALREADY SAFE | `VX14`, `VX22` |  |

## Time, order and randomness

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| TOB-42 | A user's trade carries the user's own worst price and a deadline. | BY DESIGN | `VW4` | WHY-16: a deposit takes no smallest number of shares and no deadline |
| TOB-43 | Nobody gains by acting just before a change of settings that they can see coming. | BY DESIGN | `VO12` | section 7, the owner: a fee raised just before a harvest takes its part of yield that still waits in the source |
| TOB-44 | No value that must stay hidden is stored on the chain or sent in a transaction before it may be known. | N/A |  | the vault has no secret: every stored variable is public |
| TOB-45 | No outcome worth money is drawn from a value that a block producer or the caller can know or choose. | N/A |  | nothing is drawn by chance; what the block says of itself besides its time changes nothing (`VR16`) |
| TOB-46 | A waiting time is measured with the block timestamp in seconds, and a shift of one block's time changes no outcome that matters. | ALREADY SAFE | `VH7`, `VR9`, `VR13` |  |

## Assembly and low-level code

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| TOB-109 | Each assembly block gives the same answer as a plain version of the same code, for every input. | ALREADY SAFE | `VM1`, `VX29`, `VR8` | `Math512` against the paper method, the token's answer against every shape of it, and the lock against calls made apart |
| TOB-110 | Each assembly block is short, says why it is needed, and names the memory and storage it touches. | READ |  | seven blocks: three for the transient word of `lock`, one for the first word of a token's answer in `_call`, three for the 512-bit steps of `Math512`. Each is `memory-safe`, and a comment says why it is there |

## The tests

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| TOB-55 | A test compares the contract with a value obtained in another way, never with the contract's own answer or a copy of its formula. | READ |  | the expected figures come from numbers worked by hand or from `test/kit/Reference.sol`, which multiplies half-words and divides bit by bit, and shares no step with `Math512` |
| TOB-56 | A fuzz test reaches the case it claims to cover. | READ |  | the fuzz tests bring their inputs into range and throw no run away, and each one that holds a formula of the vault has a test at a point worked by hand |
| TOB-57 | Zero, one, the largest value and both sides of every boundary are tested by name, beside the random inputs. | NEW COVERAGE | `VS26`, `VD18`, `VD19` |  |
| TOB-58 | Going in and coming back out leaves nobody with more than they started with. | ALREADY SAFE | `VW4`, `VW5` |  |
| TOB-59 | Removing any single check from the code turns at least one test red. | READ |  | each `revert` of `src/` is met by a test that expects its selector, so that test turns red when the check goes; every change planted in MUTATION.md that anybody can notice turned a test red |
| TOB-60 | Every refusal is tested with the exact error it gives, not only the calls that succeed. | READ |  | each of the eight errors is expected by its selector: `VO1`, `VD10`, `VD9`, `VD12`, `VD13`, `VX17`, `VM5`, `VM6` |
| TOB-61 | A fresh copy of the project builds and passes all its tests with the documented commands, on every change. | READ |  | a fresh copy was built and tested with the commands of README.md on 2026-12-25: 226 tests, all green. `.forkproof/check.sh` does the same from a clean build in one command; no service runs it by itself |
| TOB-62 | A test that proves a bug shows the bug itself, not a mistake in the test's own setup. | READ |  | `VH13`, the test of finding F-1, first measures the same harvest with nobody around it |
| TOB-63 | A fix closes the cause, so that a different route to the same harm is refused too. | ALREADY SAFE | `VH13`, `VH14`, `VH15` | the yield is released second by second, so neither the attack's order nor its size matters |
| TOB-64 | After one bug is found, every place in the code with the same shape has been looked at. | READ |  | the shape of finding F-1 is a price that rises with no share minted: `totalAssets` has three writers, and `harvest` is the only one of that shape |
| TOB-65 | A check that a change removes, or old code that it brings back, has a written reason. | READ |  | the history of `src/` removes no check and brings no old code back |
| TOB-66 | A reported bug names who attacks, what they need first, the calls they make and what they gain or destroy. | READ |  | no report is open; ATTACK-MAP.md says for each attack what the attacker does, which test makes the calls and what the attacker meets |
| TOB-67 | The code builds with one fixed, released compiler version, and every warning is fixed or explained. | READ |  | solc 0.8.28 alone, fixed in `foundry.toml`; a clean build gave no warning on 2026-12-25. The suite was green with 0.8.39 as well, and with the optimizer off only the gas figure `VG20` pins was another one |
| TOB-68 | Every outside library is imported at a fixed version from a maintained source, never pasted in and edited. | READ |  | `src/` imports nothing from outside; the tests use `forge-std` 1.9.4, the version the README names |

## Documents, comments and events

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| TOB-49 | Every change of a balance, a role or a setting emits an event with the old or new value. | NEW COVERAGE | `VS13`, `VS25`, `VS30` | WHY-21 |
| TOB-50 | One event has one meaning, and its fields are enough to rebuild the state outside the chain. | NEW COVERAGE | `VS13`, `VS25`, `VS30` | WHY-21 |
| TOB-51 | Somebody watches the contracts after launch, and a rehearsed plan says who acts on an alarm and how. | N/A |  | an example that is deployed nowhere: there is nothing to watch |
| TOB-52 | Every assumption about outside contracts, keepers and people off the chain is written down with what happens when it fails. | READ |  | DEPENDENCIES.md, sections 3 to 5: the asset, the feed, the yield source, the presser and the owner, each with what stops when it stops |
| TOB-53 | The documents, the comments and the code say the same thing about each function. | READ |  | WHY.md, SECURITY.md, ARCHITECTURE.md, ATTACK-MAP.md, DEPENDENCIES.md, FORK-EXPOSURE.md and the comments of `Vault.sol` were read against the code on 2026-12-25; the sentences that had fallen behind were corrected |
| TOB-54 | Known limits and the powers of each role are published where users read them. | READ |  | SECURITY.md sections 2 and 7, which the README links; DEPENDENCIES.md section 2 shows how to leave without a website |
