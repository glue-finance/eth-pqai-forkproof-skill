# The bug-class sweep

**What this file is for:** the index of the known bug classes of EVM contracts, and how to walk them so that each one
ends as a test, a finding or a written "does not apply".

**Open next:** the first class file whose "applies when" fits your contract (the table below). [method.md](method.md)
says where the sweep stands in an audit, and [findings.md](findings.md) what to do with a red test.

## What the sweep is

Audit firms publish checklists and agent skills. The classes of nine of them were merged by root cause, written again in
this skill's own words, and extended with classes met while building and testing one large protocol. The firms, their
repositories and licences are in [bug-classes/ATTRIBUTION.md](bug-classes/ATTRIBUTION.md). Their lists, row by row and
with three more firms, are the step after this one: [external-checklists.md](external-checklists.md).

Each class is named by the PROPERTY THAT MUST HOLD and not by the attack, because a property can be tested when no
attack is known. A block says:

| Part of the block | What it gives |
| --- | --- |
| **The property.** | the sentence your guarantee test proves |
| **How it breaks.** | concrete shapes of the bug, with neutral examples |
| **A design that removes it.** | present where a design makes the class impossible instead of guarding against it; look at it before you add a guard |
| **How to test it.** | what to set up, what to assert exactly, and what the honest control measures |
| **Only with.** | present where the class cannot apply to an app without one of the features it names (`app/server/features.py` holds them). While the code has no trace of any of them, the code answers the class with "does not apply" |
| **Proved by.** | present where an audit check of the app finds exactly the places the class asks for. While the check finds none, or each one has a written answer, the check answers the class |
| **Raised by.** | the firms whose lists raise the class: "The section's lists" are the firms named at the top of the file, "This skill" means that no firm's checklist is cited for it, "No single firm cited" means that the class sits in the area of those lists and no firm is named for this exact shape |

## How to run it

`python3 <skill>/scripts/auditors.py <project> --start sweep` writes the record, `.forkproof/SWEEP.md`, with one row for
every class of files 01 to 17, 19 and 20 that the code does not answer by itself
([external-checklists.md](external-checklists.md), section 3). `--next` prints the next classes without an answer,
with what to try for each, and `--check` refuses an answer that names a test or a finding that does not exist. The
review app shows the record on its page "Auditors".

1. **Start from the entry-point map** ([method.md](method.md), section 5). A class is checked against real functions,
   not against a general impression of the code.
2. **Read the "Applies when" line of every file below.** For a file that does not apply, write one row in its table:
   `all`, `N/A`, and the reason ("no signature is ever checked: every entry point authorises by `msg.sender`"). A class
   that the code answers by itself needs no row.
3. **In a file that applies, walk every class.** For each one do exactly one of these:
   - name the test that already holds the property, after you have read that test and seen that it would turn red if
     the property broke;
   - write the guarantee test, with its honest control, in the suite that owns the area
     ([../testing/templates.md](../testing/templates.md));
   - write "N/A" with the reason, and name the test that proves it when there is one.
4. **Never skip a class silently, and never judge one from its title.** Read the block: the same title covers shapes you
   would not think of. A class that was skipped looks the same as a class that nobody read, and a row without a verdict
   is open work until somebody answers it.
5. **A red guarantee test is a finding.** Write its bug proof and its entry in `audit/FINDINGS.md`. Do not change the
   contract during the sweep ([findings.md](findings.md)).
6. **Check the siblings.** When a class breaks in one place, search the whole tree for the same shape before you go on
   ([bug-classes/18-method-classes.md](bug-classes/18-method-classes.md)).
7. **Do it again for what changed.** A new entry point, a new kind of asset, a new role or a new external call opens
   again every file whose "applies when" it touches. The classes that the code had answered open again by themselves;
   `--next` names the line where the feature was found, and `--start` writes their rows.

The record is one a second reader can check:

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| C04-9 | Ownership does not move in the middle of an exit | ALREADY SAFE | `VLT14` |  |
| all |  | N/A |  | no signature is checked anywhere; the source has no `ecrecover` and no `isValidSignature` |
| C16-5 | Funds kept for one party are out of reach of another party's call | OPEN FINDING | `F-3` |  |

A class that can only be answered on the day the app is deployed carries the line "Answered when" in its block, and waits
apart from the open rows. The six verdicts, and what each must name, are in [external-checklists.md](external-checklists.md), section 3.

The sweep finds known classes. The bugs that no list names are found by the methods of
[18](bug-classes/18-method-classes.md) and by invariant campaigns
([../testing/invariants.md](../testing/invariants.md)).

## The files

| File | What it covers | Applies when |
| --- | --- | --- |
| [01-access-and-entry-points.md](bug-classes/01-access-and-entry-points.md) | a missing guard, a guard on the wrong subject, a role handed over in one step, the system's own contracts accepted as a user | always |
| [02-semantic-guard-asymmetry.md](bug-classes/02-semantic-guard-asymmetry.md) | two functions that write the same state, one with the check and one without; a quote that differs from its execution | two entry points write the same state, a setting is stored now and executed later, or a view previews a call: almost always |
| [03-measured-deltas-and-token-weirdness.md](bug-classes/03-measured-deltas-and-token-weirdness.md) | crediting the declared amount instead of what arrived, odd decimals, blocklists, pauses, callbacks, false returns, burns that do not burn | your contract receives, holds, sends or burns a token it did not write, or the native coin |
| [04-reentrancy.md](bug-classes/04-reentrancy.md) | re-entry into the same function, a sibling, another contract, or a view in the middle of an update; ownership that moves during a payout | your contract makes any external call to an address it does not fully control, a token transfer included |
| [05-rounding-precision-units.md](bug-classes/05-rounding-precision-units.md) | divide before multiply, rounding in the user's favour, a fee on the wrong quantity, mixed units, dust that adds up | your contract divides, applies a percentage, converts between shares and assets, or handles tokens of different decimals |
| [06-share-vault-economics.md](bug-classes/06-share-vault-economics.md) | the first depositor, donations, the last holder, entering and leaving around a pending gain | your contract mints shares or units against assets it holds, or pays a redemption as a fraction of a balance |
| [07-dos-and-griefing.md](bug-classes/07-dos-and-griefing.md) | lists that grow, a payee that refuses, a limit a stranger fills, gas starvation, branches on gas and the two kinds of gas of EIP-8037 | always: at least one exit must work in every state |
| [08-oracles-flash-loans-amm.md](bug-classes/08-oracles-flash-loans-amm.md) | spot prices, short averages, stale answers, slippage computed on-chain, a missing deadline, unverified callbacks, trades and liquidity of the contract itself | your contract reads a price or a pool's state, trades, adds liquidity, runs in an AMM's callback, takes or gives flash loans, or counts votes by balance |
| [09-plugins-and-posted-price-markets.md](bug-classes/09-plugins-and-posted-price-markets.md) | hostile plug-ins on a host that many share; selling through a market with a fixed posted price; rate limits, paired bounds, modes and settings read later | you call code that others register, or convert assets through an external market; its part 3 for any contract with a rate limit, a mode or a stored setting |
| [10-lending.md](bug-classes/10-lending.md) | loans closed short, repayment counted from a balance rise, accrual not settled, seizure while repayment is stopped, loans nobody can liquidate, losses nobody books | your contract lends, takes collateral, liquidates or gives flash loans, or keeps its assets where they can be flash-borrowed |
| [11-staking-and-rewards.md](bug-classes/11-staking-and-rewards.md) | who earns what and from when, value that waits, settings sold with a position, schedules, and roundings at the edges of a schedule | your contract pays people by how much they held and for how long |
| [12-clones-proxies-storage.md](bug-classes/12-clones-proxies-storage.md) | initialisers, storage collisions, upgrades, `delegatecall`, deployment wiring, deploy cost, pinned library code | your system has more than one contract, a proxy, a clone, an `initialize`, a linked library, or a contract near the size limit |
| [13-signatures-and-replay.md](bug-classes/13-signatures-and-replay.md) | nonce, chain id, contract address, deadline, malleability, failed recovery, terms at signing | your contract acts on a signed message |
| [14-cross-chain.md](bug-classes/14-cross-chain.md) | the same code on different chains, value and instructions that cross, computed addresses, deploying large contracts | you deploy on more than one chain, or value or a message crosses; its part 3 for every large contract |
| [15-centralisation-and-settings.md](bug-classes/15-centralisation-and-settings.md) | what a role can do to users, setters, hand-overs, switches that stop too much or too little, batches and copies of settings | an address can do what others cannot, or a stored value changes how a later call behaves: almost always |
| [16-external-calls-and-payments.md](bug-classes/16-external-calls-and-payments.md) | who is paid, whose code runs in whose call, credits, refunds, sweeps, shared balances, events that add up | always: a token transfer is an external call |
| [17-low-level-assembly-casts.md](bug-classes/17-low-level-assembly-casts.md) | casts, `unchecked`, assembly, packed words, narrow fields that fill up, `try` and decoding, two computations of one figure | your code has a narrowing cast, an `unchecked` or `assembly` block, a packed struct, a port of other math, a `try`, or a view that mirrors a call |
| [18-method-classes.md](bug-classes/18-method-classes.md) | eleven ways of finding bugs that no list names, and unused code | always |
| [19-integrating-another-protocol.md](bug-classes/19-integrating-another-protocol.md) | calling another protocol, being paid by it, holding its positions, reading its quotes, automating it | your contract, keeper or interface uses a protocol you did not write |
| [20-chance-secrets-votes-auctions.md](bug-classes/20-chance-secrets-votes-auctions.md) | draws somebody can predict, secrets stored in the open, hidden choices, proposals and votes, the last second of an auction | a result depends on luck, on something hidden until later, on a vote, or on who bids last |

## Where to begin, by kind of app

Every app walks the whole table. This is only the order in which the first bugs are likely to appear.

| Your app | Begin with |
| --- | --- |
| a token | 01, 05, 15, 17 |
| a vault or a wrapper that mints shares | 06, 03, 05, 04 |
| a staking pool, a fee distributor, a vesting contract | 11, 05, 07, 06 |
| a lending market | 10, 08, 05, 03 |
| an AMM hook, or a strategy inside another protocol | 19, 04, 08, 09 |
| a host that runs hooks, strategies or adapters of others | 09, 04, 07, 15 |
| a bridge adapter or an app on several chains | 14, 16, 13, 03 |
| an escrow, an auction or a marketplace | 16, 20, 04, 07, 13 |
| a game, a lottery or a vote | 20, 08, 15, 16 |
| an NFT or position app | 19, 04, 11, 03 |
| anything with an owner or a keeper | 15, 02, 07 |
