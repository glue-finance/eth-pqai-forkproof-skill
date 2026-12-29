# QuillShield: their public list, answered for this project

**This is not an audit by QuillShield.** The firm did not see, review or sign this project. The questions come from what it published, in Forkproof's words: [quillai-network/quillshield_skills](https://github.com/quillai-network/quillshield_skills/tree/abda3b7c323704f8f006bca6bc6cc2cf1a9a909f) (commit `abda3b7`, licence: MIT). Left out: Every plugin about contracts is covered, and from the release plugin what a script, a repository or a live chain can answer. Left out: scoring and severity models, report examples and templates, the order in which an AI runs the plugins, and incident case studies as such (their checks are rows).

Verdicts: `ALREADY SAFE` (name the test that holds it) · `NEW COVERAGE` (name the test written for this row) · `READ` (no test can say
it: what was read, and what it showed) · `BY DESIGN` (name the `WHY-n`) · `N/A` (why the app has no such thing) · `OPEN FINDING` (name
the `F-n`). A row without a verdict is still open. One row `all` with `N/A` and its reason answers a whole topic.
`npx forkproof auditors --next` shows what to try for the next rows.

## Logic and state

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| QS-1 | Every function that writes a stored value makes the same checks as the other functions that write it, or the documents say why it differs. | READ |  | Compared the writers of each stored value (section 3 of ARCHITECTURE.md): the totals, the shares and the credits are written under one lock, the treasury passes the same two checks in the constructor and in `setSettings`, and each function that changes the owner compares its caller. Closed deposits are checked in `deposit` alone, and WHY-11 says why |
| QS-2 | A stored total stays equal to the sum of the parts it stands for after every call, rare administrator calls included. | ALREADY SAFE | `VI2`, `VI1` |  |
| QS-3 | Values that must move together are changed in the same call: no function updates one and forgets the other. | ALREADY SAFE | `VT1`, `VT2`, `VI2` |  |
| QS-4 | A counter or a clock that is meant to go one way never goes back, and a stored product or ratio is refreshed whenever one of its factors changes. | READ |  | `lastHarvest` is the only clock: `harvest` alone writes it, with the present time, after the check that an hour has passed. No product and no ratio is stored: every price is worked out in the call that uses it |
| QS-5 | Everything paid out plus everything still held never exceeds what came in and what was truly earned. | ALREADY SAFE | `VI4`, `VI1` |  |
| QS-6 | A call made in the wrong order or in the wrong phase is refused and changes nothing. | ALREADY SAFE | `VH7`, `VH9`, `VD9` |  |
| QS-7 | Each function refuses an address, an amount or a number of a kind its later steps cannot serve. | NEW COVERAGE | `VS26`, `VS17`, `VS34` |  |
| QS-8 | Lists that belong together have one length, and an empty, repeated or oversized list gives a refusal or the documented result. | N/A |  | No function takes a list |

## Who may call

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| QS-9 | Every function that changes value or settings accepts only the roles the documents give it, and no chain of allowed calls gives anyone a higher role. | ALREADY SAFE | `VO1`, `VO7` |  |
| QS-10 | An emergency or administrator function obeys the same lock, delay and limits as the normal function, or the documents name the exception. | READ |  | There is no emergency function. The owner's functions run without the lock, and WHY-6 names that exception with its reason: they move no value |
| QS-11 | The code and the storage of the contract are never lent to an address a user can choose. | ALREADY SAFE | `VR5` | The bytecode holds no delegate call |

## Calls to other contracts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| QS-12 | A payment finds the books already updated, so calling the same function again from inside it brings nothing more. | ALREADY SAFE | `VX19`, `VX20` |  |
| QS-13 | No second function, and no other contract that shares the books, can act on them while a payment is under way. | ALREADY SAFE | `VX19`, `VX20`, `VX21` |  |
| QS-14 | A public view never answers with half-updated numbers during a call. | NEW COVERAGE | `VS21`, `VH23` |  |
| QS-15 | A token or an NFT that calls its receiver gives the receiver no moment at which a limit, a balance or an owner is not yet recorded. | ALREADY SAFE | `VX17`, `VX19`, `VX20` |  |
| QS-16 | A failed call or a token answer of false never counts as a success. | ALREADY SAFE | `VX5`, `VX6`, `VW14` |  |
| QS-17 | A called contract that answers with a huge amount of data cannot make the caller fail or pay for copying it. | ALREADY SAFE | `VX23`, `VX24` | The yield source's answer is not copied. The asset's answer is, and the asset's issuer is trusted (section 7 of SECURITY.md) |
| QS-18 | A message that a helper sends for a user is marked as used only when its inner call did what the user asked for. | N/A |  | The vault forwards no message for anybody |

## Tokens

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| QS-43 | The books follow what a token really moved: taxed transfers and changing balances never leave the contract owing more than it holds. | BY DESIGN |  | WHY-17: a taxed transfer is booked at what arrived (`VX1`, `VX3`), but when an asset shrinks a balance by itself the books do not follow, and the last holders wait (`VX12`) |
| QS-44 | A new spending permission works after an old one, with tokens that insist on zero first, and leaves nothing behind. | N/A |  | The vault gives nobody an allowance |
| QS-45 | A token that pauses, blocks an address or caps a transfer stops only the payments it refuses, and the owner of the money keeps a claim. | BY DESIGN | `VS27`, `VS19` | WHY-5: a holder withdraws in parts; a credit above the asset's limit waits, whole, until the asset allows it |
| QS-46 | Tokens with very few or very many decimals neither lose value through scaling nor push a calculation over its limit. | ALREADY SAFE | `VO14`, `VM1` | Fewer than 6 and more than 18 decimals are refused at creation |
| QS-47 | A token that can be reached at two addresses is recognised as one. | N/A |  | The vault holds one asset, named once at creation, and never compares two token addresses |

## The native coin

The scan of the source found no place that takes or sends the coin. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault has no payable function, no `receive` and no `fallback` (`VX26`), and no source reads a balance of the coin or sends it |
| QS-48 | Coin that arrives without a function call changes no rule: the contract counts its deposits itself. |  |  |  |
| QS-49 | Coin is paid with a call whose result is checked, and safety never rests on the receiver having little gas. |  |  |  |

## Math, units and casts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| QS-19 | A calculation multiplies first and divides last, so that no digits are lost on the way. | BY DESIGN |  | WHY-4: each product is taken over 512 bits before its division (`VM1`), but the locked yield is divided and rounded before the price uses it, always against the caller (`VD26`, `VW19`) |
| QS-20 | A user gets at most what the exact formula gives, and pays at least that: the remainder of each division stays with the pool. | ALREADY SAFE | `VW4`, `VD3`, `VW3` |  |
| QS-21 | A fee is at least one unit whenever its rate is above zero, or a smallest amount makes free splitting pointless. | ALREADY SAFE | `VH2` |  |
| QS-22 | No value is cut or changes its sign when it is stored in a smaller type or turned from signed to unsigned. | READ |  | One value is stored in a smaller type: `uint64(block.timestamp)` in `harvest`, and 64 bits hold the seconds of 584 billion years. The price is turned into an unsigned number only after the check that it is above zero (`VD14`) |
| QS-23 | Every calculation without overflow checks has a bound, enforced earlier in the same call, that makes a wrap impossible. | ALREADY SAFE | `VM1`, `VM5`, `VM7` | The only unchecked arithmetic is in `Math512` |
| QS-24 | A product that passes 256 bits before its division still gives the exact result. | ALREADY SAFE | `VM1`, `VM2` |  |
| QS-25 | Rounding losses that repeat over many calls stay under a stated total and never leave the books above the money held. | ALREADY SAFE | `VI1`, `VI4`, `VI5` |  |
| QS-26 | Division of a negative number, and products of small number types, give the result the formula means. | N/A |  | No calculation uses a negative number or a small number type |

## Shares and vaults

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| QS-58 | The first deposit into an empty pool, followed by a gift of tokens, does not take value from the second depositor. | ALREADY SAFE | `VW9` |  |
| QS-59 | A share accepted as collateral cannot be made more valuable, or borrowed against itself again and again, within one transaction. | N/A |  | Shares do not transfer, so nobody can take them as collateral |

## Prices and oracles

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| QS-60 | No price, no share value and no collateral value comes from balances or a pool price that one transaction can move. | ALREADY SAFE | `VD6`, `VX11` |  |
| QS-61 | A price that is zero, negative or older than its source's own period is refused. | ALREADY SAFE | `VD14`, `VD15` | The vault has one feed and one limit, an hour; WHY-10 says what that means for a feed that writes less often |
| QS-62 | On a rollup, a price is used only when the sequencer is up and has been up for a stated time. | N/A |  | The vault is deployed on no rollup and on no other chain (section 1 of SECURITY.md) |
| QS-63 | A sudden jump of a price is held back or compared with a second source before large amounts depend on it. | BY DESIGN |  | section 7: the vault takes the feed's price as it comes, however far it jumped; it can only let a deposit pass the cap or have one refused |
| QS-64 | The span of an average price is long enough for the pool's depth, and nobody can shorten it. | N/A |  | The vault reads no average price |
| QS-65 | The value of the project's own token is not used, in a circle, to decide how much of that token can be created or borrowed. | N/A |  | The project has no token of its own |
| QS-66 | A person who can set a price or replace its source can do so only within limits and after a delay. | BY DESIGN |  | section 7: the feed cannot be replaced, and the price its operator writes is taken without a limit or a delay; it decides the deposit cap only |
| QS-67 | Prices from sources with different numbers of decimals give one and the same unit in the app. | N/A |  | The vault reads one feed, and the cap is written in that feed's decimals |

## Signatures

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault defines no signed message and recovers no signer (`VR3`): it hands its own caller's EIP-2612 approval to the token, which checks its fields, its date and its number |
| QS-68 | A signed message works once: its number is used up before anything else runs. |  |  |  |
| QS-69 | A signed message is valid only for the chain and the contract it names, also after a chain splits in two. |  |  |  |
| QS-70 | Everything a signed action depends on stands inside the signed data: amount, receiver, limits, coin sent and last valid moment. |  |  |  |
| QS-71 | Signed messages that can be used in any order can be cancelled by their signer, and each one ends by itself. |  |  |  |
| QS-72 | A signature that names nobody, or a second form of a used signature, is refused. |  |  |  |
| QS-73 | The text that is hashed for signing describes exactly the fields that are signed, inner structures included, as wallets show them. |  |  |  |
| QS-74 | Contract wallets and ordinary wallets with delegated code can both sign, and neither can sign for the other. |  |  |  |

## Smart accounts

The scan of the source found no smart account code. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault is no wallet and holds no account code; a contract wallet calls it like any other account (`VX25`) |
| QS-75 | A helper that forwards a user's call cannot change it, and only the trusted forwarder may name the user. |  |  |  |

## Votes and proposals

The scan of the source found no vote and no proposal. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | There are no votes and no proposals: one owner writes the settings |
| QS-76 | Votes bought or borrowed for one transaction cannot propose, decide or execute anything. |  |  |  |

## What an owner can set or stop

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| QS-27 | Each rate has an upper limit in the code, and the parts of one split never add up to more than the whole. | ALREADY SAFE | `VO4`, `VH3` |  |
| QS-28 | A pause closes every path to the action it names, sister functions and older variants included, and leaves withdrawals open. | ALREADY SAFE | `VD9`, `VI6`, `VW7` | `VI6` meets the refusal through both deposit functions |
| QS-29 | No single key can upgrade the code, move the treasury and pause: the roles are separate, and the strongest belong to several people. | BY DESIGN |  | section 7: one key, the owner's, names the treasury and closes deposits. No key can upgrade the code |

## Proxies, clones and upgrades

The scan of the source found no proxy, clone or delegatecall. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault is one contract with no proxy, no clone and no delegate call (`VR5`), and its code cannot be replaced |
| QS-50 | The proxy's own values, such as the address of its logic, sit where no value of the logic contract can overwrite them. |  |  |  |
| QS-51 | A new version only adds stored values at the end; nothing is moved, retyped or inserted, inside structures and lists of options included. |  |  |  |
| QS-52 | The logic contract itself is locked, so that nobody can set it up or upgrade it directly. |  |  |  |
| QS-53 | The code is replaced only by the named role after a public delay, and the new version can still be upgraded if that was promised. |  |  |  |
| QS-54 | No function of a proxy, or of one of its parts, hides another function with the same 4-byte number. |  |  |  |
| QS-55 | Every value a proxy relies on was written through the proxy: nothing depends on what the logic contract's constructor stored. |  |  |  |
| QS-56 | An upgrade and its one-time set-up step happen in one transaction that was rehearsed against a copy of the live chain. |  |  |  |
| QS-57 | One change of a shared logic address that serves many proxies is as protected as the upgrade of all of them together. |  |  |  |

## Deployment and wiring

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| QS-37 | A new contract or clone is set up in the transaction that creates it, once, and by the deployer only. | READ |  | The constructor is the whole set-up and runs once, in the transaction that creates the vault; the only outside call in it reads the asset's `decimals`, and no function can set the vault up again |
| QS-38 | The deploy script stops before its first transaction when the chain, the sender or any address is not the expected one. | N/A |  | The vault is not deployed (section 1 of SECURITY.md) and has no deploy script |
| QS-39 | The keys that deploy or administer are never readable as plain text, and no outside contributor's change can reach them. | N/A |  | No key exists: the vault is not deployed, and the one script, `.forkproof/check.sh`, asks for none |
| QS-40 | Anyone can rebuild the exact deployed code from the public source with the settings the repository pins. | N/A |  | The vault is not deployed (section 1 of SECURITY.md) and has no deploy script |
| QS-41 | No address or call data of a deployment comes from an outside program whose output nobody checked. | N/A |  | The vault is not deployed (section 1 of SECURITY.md) and has no deploy script |
| QS-42 | After deployment, a script reads the live contracts and confirms every role, address, limit and link before users arrive. | N/A |  | The vault is not deployed (section 1 of SECURITY.md) and has no deploy script |

## Stopping somebody else

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| QS-33 | The cost of a user's call does not grow with the number of other users or entries. | READ |  | `Vault.sol` and `Math512.sol` hold no loop and no list, so no call walks anything; `VG12` prices a harvest the same with 2 and with 52 holders |
| QS-34 | One person who cannot or will not be paid never blocks the payment, the bid or the exit of another. | ALREADY SAFE | `VX14`, `VX22` |  |
| QS-35 | A stranger cannot restart another person's waiting time, or add entries to that person's list, with a tiny deposit. | N/A |  | No person has a waiting time or a list. The one wait, the hour between two harvests, cannot be restarted while it runs (`VH7`) |
| QS-36 | A queue moves on past an entry that always fails. | N/A |  | There is no queue |

## Time, order and randomness

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| QS-30 | A short time window that decides money stays open long enough for users to act when blocks are full. | N/A |  | No short window decides money: a withdrawal, a deposit and a credit wait for no moment, and a harvest stays open once its hour has passed |
| QS-31 | A start and an end time are in order, not already past, and not absurdly far away; seconds are never mixed with milliseconds. | N/A |  | No call takes a start time or an end time; the deadline of a signed approval is checked by the token (`VD23`) |
| QS-32 | Nobody makes another person's call fail by changing the exact value it expects just before it. | BY DESIGN | `VS4` | WHY-10: only a deposit of exactly the room under a cap can be made to fail, and one account can hold that room |
