# On-chain and off-chain: what an app needs in order to run

**What this file is for:** answering, for any app, the question "is it fully on-chain, or does it need oracles, keys or
off-chain parts to run?", in words a user can check, and deciding what to do about each part. **Open next:**
`scripts/review.py` (the second part of its page "CROPS" shows the answer for your code, entry point by entry point);
[principles/02-payouts-and-liveness.md](principles/02-payouts-and-liveness.md) for the rules of the way out;
[../audit/bug-classes/08-oracles-flash-loans-amm.md](../audit/bug-classes/08-oracles-flash-loans-amm.md) when the part
is a price.

## Contents

1. Why "it is on-chain" is not an answer
2. The ladder: four questions
3. The kinds of dependency, and what to do about each
4. The test that matters: what can a user always do?
5. What the scan sees, and what you declare
6. The shape of `.forkproof/dependencies.json`
7. Writing `audit/DEPENDENCIES.md`, and the shape of an answer in a conversation
8. Designing a dependency away

## 1. Why "it is on-chain" is not an answer

Every app with a contract is "on-chain". The useful question is what has to keep existing, answering or acting for a
user to be able to do each thing, and who can stop it or change it. A vault whose code is immutable and whose
withdrawals need a price feed that one company runs is on-chain, and its users can be locked in by that company's
server. A vault with an owner who can pause deposits and nothing else is on-chain, governed by a key, and its users
can always leave.

So the answer is given per entry point, and the first entry points to look at are the ways out.

## 2. The ladder: four questions

Ask them in this order. Each "no" names the parts that cause it.

1. **Does it run without any other contract?** If yes, the app needs only its own state and what the caller sends. If
   no, the code of another contract (a token, a pool, a lending market) is part of the app: its pause, its blocklist
   and its upgrades are now yours.
2. **Does it run without anything off-chain bringing data in or pressing a step?** A price feed, a signature made by a
   server, a tree computed off-chain, a message from another chain, a bot that must call a function: each is something
   outside the chain that can stop.
3. **Is it free of keys that can change its rules, stop it or change its code?** An owner, an admin, a guardian, a
   multisig, a vote: each is a key held outside the chain. What matters is exactly what the key can do, and whether it
   reaches users' funds or their way out.
4. **Can people use it without a website, an indexer or a server of the project?** No scan of the contracts can
   answer this one. You declare it (section 6).

The third question has a harder form: can anybody be kept out, held in, or handed other code? That is the app's CROPS
level, on the same page of the review app: [crops.md](crops.md).

An app that answers yes four times is self-contained: it runs for as long as the chain does. Few useful apps are, and
that is fine. What is not fine is not knowing, or saying "decentralised" over three "no" answers.

One sentence states the result, and the review app writes it for you:

> The logic is on-chain, and the app needs off-chain parts to run and is governed by off-chain keys.

## 3. The kinds of dependency, and what to do about each

The review app detects the kinds marked "scan" from the compiler's program tree. The others you declare. The word in
code type under each name is the kind's id: what you write as `kind` in `.forkproof/dependencies.json`
(section 6). `review.py --check` names a `kind` that is none of them.

| Kind | Rung | Found by | What stops when it stops | What to do |
| --- | --- | --- | --- | --- |
| Tokens it holds or moves `token` | other contracts | scan | every path that moves that token | book what arrived, measured; read balances strictly where value is priced; aim hostile tokens at every entry point ([tokens.md](tokens.md)) |
| Another protocol's contracts `protocol` | other contracts | scan | the paths that call it | check what comes back, measured; decide before the call; keep exits independent of it |
| A price read from a pool `ammprice` | other contracts | scan | nothing stops, which is the problem | never price value on a spot read; keep a time-weighted figure, or take the price from a minimum the caller sets |
| A price or data feed `oracle` | off-chain data | scan | three cases, and the reader decides each: an old answer (the feed goes on answering its last price), a call that reverts, an answer of zero or below | check the answer is positive and fresh; refuse when it is not; keep exits that need no price |
| A step somebody has to press `press` | off-chain work | scan | whatever waits on it | settle lazily inside the user's own call; pay the presser from the step; say how long anything can wait |
| An automation network `automation` | off-chain work | scan | the step it presses | let anyone press the same step; never let an exit depend on it |
| A signature made off-chain `signature` | off-chain data | scan | the paths that need a signature | EIP-712 with chain id, contract, nonce, deadline; accept accounts with code; prefer `msg.sender` |
| A tree computed off-chain `merkle` | off-chain data | scan | building a proof | publish the list and the script that builds it; say who can write a root |
| Messages from another chain `bridge` | off-chain work | scan | delivery; value in flight waits | check sender and source chain; make delivery repeatable without double spending |
| Randomness `random` | off-chain data | scan | the draw | commit and later reveal, or a service with a callback; give the pending state a way out |
| Funds somebody else must supply `liquidity` | off-chain work | declared | the paths that pay out of other people's money: a loan, a withdrawal that waits for a repayment, a reward | say which entry points need them and what a user sees when there are none; never count money before it arrived |
| A privileged role `role` | keys | scan | settings, if the key is lost | least power; every setting bounded in code; two-step hand-over; exits out of reach |
| Code that can be changed `upgrade` | keys | scan | nothing | decide whether the app is immutable; otherwise a delay users can react to, and layout checks |
| A pause or a freeze `pause` | keys | scan | whatever is behind it | never pause the way out; bound the pause in time |
| The block's clock `clock` | self-contained | scan | nothing | seconds, never block counts; no large value decided by a few seconds |
| A website or app `frontend` | outside the contracts | declared | people who cannot call contracts by hand | publish the source; document the direct calls of every exit |
| An indexer or a database `indexer` | outside the contracts | declared | views that need history; lists built from it | emit every state change as an event; give every answer a contract needs as a read |
| A server or a bot of the project `server` | outside the contracts | declared | whatever only it can do | make its on-chain power a stranger's; let anyone run it |
| A node provider (RPC) `rpc` | outside the contracts | declared | the interface and the bots, while the contracts run | let the user choose the node; document each exit call so that any node can send it |
| The operator of the chain itself `sequencer` | outside the contracts | declared | every transaction while it is down; deadlines keep running | name the chain and its operator; give users time after a restart; let no short outage cost a deadline |
| Files kept off-chain `storage` | outside the contracts | declared | what the pointer shows | content-address what must not change, or build it on-chain |

Each kind has four sentences to write in your documents: what it means for this app, what stops when it stops, what
its holder can do to users, and what you did to harden or remove it.

## 4. The test that matters: what can a user always do?

The review app prints two lists, under the same headings on its page and in the terminal
(`review.py --report --only crops`):

- **"The ways out, and what each needs"**: every entry point that pays the caller, or a recipient the caller names,
  from what the app holds. An entry point that only takes value in (a deposit, a stake, a donation) is not one, also
  when it hands change back, and a payment only a key can make is listed apart. Beside each one stand the off-chain
  parts and the keys it needs before it can run (found in the code, or declared for it in `dependencies.json`), and,
  under "it runs", the other contracts whose code runs in the call.
- **"Entry points that need no off-chain part and no key of this app"**: the entry points anyone may call that no
  feed, signature, bot or key of this app can stop.

Find the users' ways out in the first list (withdraw, redeem, claim, unstake, close, repay and take the collateral
back). Then look for each of them in the second list.

- **Every way out is in the second list:** nobody can hold a user's funds by stopping a feed, a bot or a server, or
  with a key of this app. Say so in `audit/SECURITY.md` as a guarantee, and write the test that proves it: with the
  feed stale, the owner gone and the bot off, a user still leaves with the principal.
- **A way out is not in the second list:** that is the first design question of the app, before any other finding.
  Either remove the dependency from that path (section 8), or write in `audit/WHY.md` why it stays, who can stop it,
  for how long, and what a user can do then.

**The token is still there.** An entry point of the second list that moves a token runs the token's own code. A
token whose issuer can pause it or block an address can stop that entry point for everybody or for one user, and no
design of yours removes that: it is the first rung of the ladder (section 2). Name the token, say which of those
powers it has, and say which ways out it can stop.

**A user who owes nothing needs no price.** A deposit may depend on a price feed. A withdrawal should not, with one
case that is real: where a position can carry a debt (lending, margin, a leveraged vault), the withdrawal of a user
WITH a debt must be priced, because the price is what protects the lenders. The withdrawal of a user with no debt
needs no price, so the feed is read only on the branch that has a debt. The same split holds for a pause: stopping
new borrowing protects the pool, and stopping the withdrawal of a user who owes nothing protects nobody. And look at
what a pause leaves running: a pause that stops a borrower from withdrawing or repaying while liquidations go on
lets the borrower be liquidated without being able to act.

**Where a missing way out is written.** When the task is a review or an audit, it is a finding (`audit/FINDINGS.md`,
with its two tests). When the builder already decided to keep it, it is an entry of `audit/WHY.md` and a trust
assumption of `audit/SECURITY.md`. When the user only asked what the app needs, say it first in the answer, in the
user's own terms ("while the price feed is stale, nobody can withdraw collateral"), and write it in
`audit/DEPENDENCIES.md` if they want the answer kept; open no finding nobody asked for.

**The questions the contracts cannot answer.** Ask the builder, and say which answers you did not get:

- Which token, which feed, which chain is this deployed with, and is it live?
- Who holds each key (a person, a multisig of how many, a vote), and what happens if it is lost?
- Who runs each bot, and can a stranger run the same one? What happens in each entry point while it is down?
- Which node provider does the interface read the chain through, and where is the interface hosted?
- Whose money does the app pay out, and what does a user see when there is none?
- For each part, three states, not one: it stops, it answers wrongly, it turns hostile.

## 5. What the scan sees, and what you declare

The scan reads what the code does: a call to a token, a read of `latestRoundData`, a comparison with `msg.sender`, an
`ecrecover`, a modifier that pauses. It follows calls inside the contract, so an entry point that reaches a price read
through an internal function shows the dependency.

**Who may call a function** is read from what the function compares its caller with. The caller is followed as a
value: `msg.sender`, a helper that returns it, the argument an entry point passes down, a word a relay keeps for the
call.

| The caller is compared with | The page says | A power somebody holds? |
| --- | --- | --- |
| the contract itself | a call the contract makes to itself | no |
| another contract of the project, by its type or bound once at setup | a part of the app | no |
| a fixed contract outside the project that calls back (an immutable or a constant of a contract type) | a callback of that contract | no: it is something the app needs |
| an address kept per entry (`ownerOf(id)`, the owner in a row picked by an id) | anyone, for the entry that is theirs | no |
| an address the caller named itself (the contract a pool or a market names, the account it acts for), while every other way through the same condition is followed and the function compares that address with nothing else | anyone, for the entry or the account that is theirs | no |
| a list read at the caller whose rows each person writes under their own name (a grant, a signature of theirs) | anyone, for their own account or one that let them in | no |
| a list read at the caller that anybody can put itself on | anyone | no |
| a list read at the caller that a key fills (a mapping, a rank, a role kept in a struct) | a role, named by the list and by who fills it | yes |
| a list filled at deployment, by anybody for any address, or in a way the reader cannot place | unknown: read this place, with the line | shown as unknown, never as none |
| nothing: a modifier named like a role whose body, with everything it runs, looks at nobody who calls | anyone, with the modifier's line as the proof | no |
| a deployer's address whose one function works once | a setup key, used up | not after it ran |
| a stored address a function can replace, `owner()`, a role of an access-control list | a key | yes |
| an immutable plain `address`, or a comparison the code does not settle | unknown: read this place | shown as unknown, never as none |

**A refusal written through a helper.** `if (bad) Fail.with(X.selector);` is read as the refusal `if (bad) revert X();`
when the helper is proved never to return: it has no modifier, its body holds no `return`, and its last statement is a
`revert`, an assembly block that ends in `revert(...)` with nothing in it that returns, or a call of another such
helper. The helper's name decides nothing. A helper that can return refuses nobody, so a comparison with the caller in
front of it names no key and a limit in front of it limits nothing.

**Users choose where they put their money.** A power of whoever opened one entry among many (a pool, a market, a
program, a lock), and a right a person has over their own account, is no power of the project: nobody is made to use
that entry. The page tells it under "Between users", and it lowers no rating.

**A limit counts on the very value it was checked on.** When a key writes a number people are charged with, the page
says "within a limit" only when a line refuses a higher value of that same number:

| The setter | Read as |
| --- | --- |
| checks the value and stores it (`require(f <= MAX); fee = f;`) | within a limit, with the number |
| checks it in one function and stores it in another (`_check(o); _write(o);`, `fee = _checked(f);`) | within a limit: what a called function refuses is ruled out for every line after the call, when the call is a statement of its own, the function has no modifier, and the refusal stands before any `return` inside a branch |
| checks one field of a struct kept in calldata (`o.fee <= MAX`) | a limit on that field, and on no other field of the struct |
| lets zero or a band through (`if (f != 0 && (f < A \|\| f > B)) revert`) | at most `B`: a limit holds only when each way through says it |
| keeps a sum of unsigned amounts under a number (`a + b + c <= MAX`, outside `unchecked`) | each part at most that number; a part cut to a smaller type first is not read |
| checks what is ADDED at each call (`require(by <= 5); fee += by;`) | no limit: the sum has none |
| checks a field of a struct kept in memory | not decided: a struct in memory can be given another value after the check |
| refuses on something this reader cannot read as a limit on the value (a product, a list checked in a loop, a function in assembly, a flag beside the comparison) | not decided, with the line of that check |
| checks nothing that holds the value, or only a lowest value | no limit |

**A stop is said only of a value that stands in the refusal.** `require(block.timestamp >= since + wait)` reads the
stored `wait` itself (also through a local, a small view, or a function or modifier it is handed to): the key that
writes it can make that line refuse. An
amount worked out from a stored value by other lines and compared later (`require(out >= least)`, a cast that
refuses a number too large) is another matter: whether any value the setter can store makes that line refuse was not
followed, and the page says "not decided" with that line, never "can stop". The same holds one step further: when
another stored place holds an amount worked out from the value (a pile a fee is added to, a mark set from it) and that
place stands in a refusal or is what people's calls take from, the page says "not decided" and names the place. Two
shapes stay a stop, because the value itself is there: a place the value is copied to unchanged (`left = room`), and a
value that is itself the amount taken out of a stored number (`kept[user] -= flatFee`, also through a helper it is
handed to).

**A pause** is read by what it does: a stored flag (a bool, an enum, a bit, a deadline) that a key can write and whose
value makes a function revert. Its name decides nothing. A lock set and cleared inside one call is none, and neither
is a flag of one entry that the entry's own holder writes. A refusal that fires only while a value is zero (`require(openedAt != 0)`) is
held by a key's call only when that call can store zero there: a call whose every write of it stores the block's clock,
`true` or a fixed number that is not zero cannot bring that refusal about.

**A step somebody must press** (a harvest, a rotation, a settlement) counts as something the app needs only when
another entry point waits for it. The page says who may press it.

It cannot see:

- **what an address is at run time.** A call through an interface shows "another protocol's contracts"; whether that
  contract is upgradeable, paused or governed is for you to read and write down;
- **anything that is not a contract:** the website, the indexer, the server, the multisig behind the owner address,
  the people who run the feed;
- **a dependency hidden behind a generic call:** a router that forwards arbitrary calldata.

A clean scan therefore says "no dependency of these kinds was found in the code", never "the app has none".

## 6. The shape of `.forkproof/dependencies.json`

The file holds what no contract shows. `scripts/init.py` creates it with an empty list and `"complete": false`: until
you set `complete` to true (or name a first part), the fourth question stays "not declared yet", so that an empty
template is never read as "people need nothing but the chain".

```json
{
  "complete": true,
  "dependencies": [
    {
      "kind": "frontend",
      "name": "The web app",
      "what": "Builds the deposit and withdraw transactions and shows balances.",
      "stops": "People who cannot call the contracts by hand cannot deposit or withdraw.",
      "power": "It builds the transaction the user signs.",
      "harden": "The source is public; the direct calls of withdraw are documented in the README.",
      "operator": "The project team",
      "required": false,
      "used": ["Vault.deposit", "Vault.withdraw"]
    },
    {
      "kind": "server",
      "name": "The harvest bot",
      "what": "Calls harvest once an hour.",
      "stops": "Yield is not shared until somebody else calls harvest; anyone can.",
      "power": "It chooses the moment inside the hour; the gain of choosing is bounded by the release schedule.",
      "harden": "harvest is open to anyone and pays its caller from the fee.",
      "operator": "The project team",
      "used": ["Vault.harvest"]
    }
  ]
}
```

- **`kind`** is one of `frontend`, `indexer`, `server`, `rpc`, `sequencer`, `storage`, `liquidity`, or any other id of
  section 3 when you want to add what the scan cannot know (for example `role` with `name` "The 3-of-5 multisig behind
  `owner`"). A kind that is none of them is shown under "Outside the contracts", and `review.py --check` names it.
- **`required`** is optional, and it decides the fourth question. Leave it out (or write `true`) when a user cannot
  use the app without the part: the fourth question is then "no", and names the part. Write `"required": false` when
  a user can do without it: a bot anyone can replace, a dashboard, and a website whose every way out is documented
  as a direct call a person can run with any node (section 7), as in the example above. The part is still shown,
  and it does not turn the fourth question to "no". A website with no documented direct calls is required.
- **`used`** names the entry points that need the part, as `Contract.function`. A part declared for an entry point
  that sends value out is listed beside it under "The ways out, and what each needs" (declare `liquidity` for the
  entry points that pay out of money other people bring: no scan sees that the pool can be empty).
  `scripts/check_docs.py` reports a name that no longer exists.
- **`crops`** (optional, beside `dependencies`) holds the CROPS answers a scan cannot give:
  [crops.md](crops.md), section 5.
- An **empty list** is a statement: people can use the app with nothing but the chain. Leave the file out until you can
  make that statement or list the parts; the review app shows the fourth question as "not declared yet" until then.

## 7. Writing `audit/DEPENDENCIES.md`, and the shape of an answer in a conversation

**In a conversation** (the user asked "is it fully on-chain?" and no document was asked for), the answer has this
order, and fits one screen before the details:

1. Yes or no in the first line, then the one or two parts that can hold a user's funds, by name ("the price feed",
   "your owner key").
2. One sentence the user can say truthfully to somebody else ("The rules are on-chain. Users can take their collateral
   back for as long as the price feed answers and the owner has not paused withdrawals.").
3. The four answers of the ladder, as a small table.
4. For each part: what happens to users' money when it stops, when it answers wrongly, when it turns hostile. Test a
   claim before you make it when a test is cheap (the next paragraph).
5. What a user can always do, and the direct calls of each way out.
6. A decision that is the user's, in the short form of [../working/decisions.md](../working/decisions.md), the
   questions the contracts cannot answer, and what the answer rests on (what was read, run and not seen).

**Testing a claim without setting the project up.** Copy the project to a temporary folder outside it and write the
throwaway test there; delete the copy afterwards and say that you did. `test/kit/HostileFeed.sol` and
`test/kit/HostileTokens.sol` of this skill (`assets/project/test/kit/`) import nothing, so a test can use them
without `forge-std` and without `init.py`.

**The document.** `init.py` writes `audit/DEPENDENCIES.md` and fills it with what the scan reads in the contracts; you
correct it and answer the rest. A filled one is in
[../working/filled-documents.md](../working/filled-documents.md#dependenciesmd). It holds, in this order:

1. **The one sentence** of section 2, and the four answers.
2. **What a user can always do**, as the list of entry points, and the ways out that are not in it, each with its
   reason. For every way out, the direct call as a command a person can run with any node and no website (with
   Foundry's `cast`, or the same call in a block explorer): a way out that only the project's interface can build is
   not a way out while the interface is down.
3. **One section per dependency:** what it is here (the address, the feed, the key holder), what stops when it stops,
   what its holder can do, what was done about it, and the test that shows the behaviour when it fails. Answer three
   states for each, not one: it stops, it answers wrongly, it turns hostile. Where a part could be replaced, say by
   what, and what the replacement would cost; a sentence that only says "trusted" tells the reader nothing.
4. **Who is trusted, and for what:** every outside contract and every person, with the limit of the trust.

Keep it in step with the code: a new external call, a new role or a new off-chain part changes this document in the
same change.

## 8. Designing a dependency away

In rough order of how often each one works:

- **Settle inside the user's own call.** A step that "somebody must press" before users can act becomes the first
  lines of every user action. The bot becomes an optimisation, and stops being a requirement.
- **Take the price from the caller.** A swap, a deposit or a liquidation where the caller states the least it accepts
  needs no oracle to protect that caller. An oracle is needed only where the contract must protect people who are not
  in the call.
- **Keep the price you need.** A contract that sees every trade of a pool can keep its own time-weighted memory of the
  price and needs no feed for it.
- **Split the path.** Let the part that needs the dependency fail or wait alone: deposits stop when the feed is stale,
  withdrawals do not read the feed at all.
- **Credit, do not push.** A payee the caller did not choose is credited a balance it collects later, so that nobody's
  wallet or token can stop somebody else's call.
- **Give the role less.** Replace "the owner sets the fee" with "the owner sets the fee, at most 20%, and never touches
  principal", in code. Replace an owner by a fixed value when nobody can say what the setting is for.
- **Emit what an indexer needs, and read what a contract needs.** Every list the contract does not keep can be rebuilt
  from its events by anyone; every answer another contract needs is one call.
- **Make the off-chain program ordinary.** If a server must exist, let anyone run it and give it no power a stranger
  lacks.

When a dependency stays, that is a decision. It goes into `audit/WHY.md` with what it leaves open, and into the
guarantees as the assumption they hold under.
