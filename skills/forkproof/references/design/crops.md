# CROPS: how much of the app is nobody's to stop, close, watch or change

CROPS is four properties the Ethereum Foundation asks of what is built on Ethereum: **c**ensorship **r**esistance,
**o**pen source, **p**rivacy, **s**ecurity (https://ethereum.org/foundation/mandate/, published 2026-03-13, read
2026-12-25). ETHBEAT (formerly L2BEAT) reviews live projects against them and publishes what it looks for
(https://ethbeat.org/crops, read 2026-12-25). This page says how the review app rates the contracts of one project by
those criteria, and how to raise the level.

**The level goes from 0 to 4: how many of the four hold.**

**What is read is the source of the project's own contracts, and nothing else.** ETHBEAT's guide also asks about live
deployments and about what surrounds the contracts; this page reads the source of the contracts only, and says nothing
about the rest. Nobody may assume from it that the code is deployed.

## Contents

1. The level and the ratings
2. The questions, and how the scan reads each one
3. What counts as upgradeable
4. Privacy features, and what each one hides
5. Answering what the code does not settle
6. Raising the level, cheapest first
7. Asking ETHBEAT for a review

## 1. The level and the ratings

Each property gets one of ETHBEAT's ratings, and the level counts the ones rated Good.

| Rating | When | Counts |
| --- | --- | --- |
| **Good** | every question of the property is answered yes | 1 |
| **Medium** | none makes it Bad, and at least one says that something is missing | 0 |
| **Bad** | at least one question says that the property does not hold | 0 |
| **Not reviewed** | nothing speaks against it, and at least one question is not decided yet | 0 |
| **Fully transparent** | privacy only: the app claims no privacy, and everything it does is public | 0 |

**Fully transparent is no failure.** A public exchange or a vault hides nothing and says so. ETHBEAT lists such projects
beside private ones. Its level can reach 3, and only an app that gives its users privacy reaches 4.

**Never say the number alone.** "1 of 4" of an app whose audit is not finished and "1 of 4" of an app whose owner can
take the money are different things. Say which of the four hold, and what the others miss: the app writes that sentence
under the number.

**This is a reading by the builder's own tool.** ETHBEAT calls its criteria guidance, not a checklist, and its rating is
its reviewers' judgment. Never write that ETHBEAT rated or reviewed an app because this page did, and never show
ETHBEAT's badge for it.

## 2. The questions, and how the scan reads each one

The page is "CROPS" of the review app; in the terminal, `review.py --report --only crops`. The last two
columns say what an answer makes of the property. A question marked with * is this skill's own: the guide does not name
it.

**What is read as the app.** Every question is asked of the contracts in the source folder. A folder inside it whose
name says tests, mocks or a testing tool's harness (`test`, `mocks`, `harness`, `echidna`, ...) is read as test code
only when no other file of the source folder imports a file of it, no deploy script names a file of it or a contract it
declares, and no line about deploying in a file at the project's root or in a workflow does. The page says which folder
was set aside and what was read to say so. One import of the app, or one deploy script that names it, keeps the folder
in the app, and the page shows that line.

**What is outside.** A token people bring and the contracts of another protocol are named, and lower no rating. That
anybody can use any token is what "open" means: a bad token that breaks only its own market, or a claim paid in it, lowers
no rating and is no remark in an answer. A person
who holds an entry anybody can open (a pool, a position, a lock, a program) is a user, not the project. The whole rule is
in [onchain-offchain.md](onchain-offchain.md), section 1.

**Censorship resistance.** Can anybody use it, and take their money out, with nobody's leave?

| Id | The question | How it is read | "partly" | "no" |
| --- | --- | --- | --- | --- |
| `C-ANYONE` | Can anybody use it: no list of who may, no identity check, nobody of the project whose leave is needed? | the functions a person calls. A function only a key can call is a power, and is asked about under `C-KEY`; one that another contract of the app calls, or another protocol calling back, is called by no person: both are said apart and never counted as closed. "Partly" when a list a key fills stands in front of something people do for themselves (the call writes an entry of the caller's own, or takes the caller's value and books it for an account), when a key can make a call refuse for one account or one entry, when a call asks for the holder of an entry and only a key opens such entries, or when a list or an identity check is read on the way by its name (allowlist, blocklist, sanctions, kyc, passport), which is only a hint to read the place. "No" when no person can call any function that changes state. An entry anybody can open is open to anybody: whoever holds it is a user. **Who may call** is read from what the caller is compared with ([onchain-offchain.md](onchain-offchain.md), section 5). A list filled at deployment, by anybody for any address, or in a way the reader cannot place is "not decided", with that line | Medium | Bad |
| `C-UPGRADE` | Is the code fixed for good, or does every change wait at least 30 days? | section 3 | Medium | Bad |
| `C-STOP` | Is there no switch that stops it? | a stored flag (a bool, an enum, a bit, a deadline) that a key can write and whose value makes a function revert, whatever it is called, or a contract a key can choose whose refusal the app lets through: no when it covers a way out, in part when it covers something else. A lock set and cleared inside one call is no switch | Medium | Bad |
| `C-OUT` | If the team disappeared, could people still take their funds out? | the walkaway test. Every way out that anyone may call: a function that pays the caller, or a recipient the caller names, from what the app holds. Whether it needs a feed, a message, somebody else's signature or a key, and whether it waits for a step only a key can press. A power that can change no payment and close no way out does not fail this question. No when value comes in and no function sends any out | Medium | Bad |
| `C-KEY` | Is every power that is left written down and limited, the same for everybody, and unable to touch a payment or a way out? | the keys somebody holds, what each alone can call, and the strongest thing each value it writes can do. How that is read, and what is no key of the project, stands under this table | Medium | Bad |

**How a power is read (`C-KEY`, `C-STOP`).**

- **What a key is.** A stored address a function can replace, `owner()`, a role of an access-control list. A contract of
  the app, a fixed outside contract that calls back and a setup key that is used up are none. An address the contract gets
  at its creation, whose holder the code does not tell, is shown as unknown.
- **What is between users.** A setting only the holder of one entry among many can write, where anybody can open such an
  entry; a right a person has over their own account, and the people they let in; the contract a pool or a market names.
  People choose which entry they put their money in, so none of these is a power of the project. The page tells them apart,
  and they change no rating. It says who can open such an entry, which calls of other people read what its holder sets, the
  limit that was read, and the refusals that read it; where a line was not followed it says "not decided". Two things are no
  setting: who holds the entry (it is handed over), and what a step everybody's calls run writes. An entry that only a key,
  or the deployment, hands out is a power of the project: its holder was named by the project. And one value that every
  entry shares, written by whoever holds any of them, is named as a possible finding.
- **Every value is followed.** Each stored value a key can write is followed to every line that reads it: across the
  contracts, into the code a contract inherits from a library, and to the step that really runs where a child contract
  writes it anew. A stand-in contract of the tests replaces nothing.
- **The key gets the strongest thing one line does:** it moves or mints value; it changes what a user pays or gets, with a
  limit or without one; it chooses code that runs in a user's call; it stops a call; it splits what the app itself earns;
  it only names a holder, a text or an image. A value that does two of these is told for both, so a stop is never hidden
  behind something stronger.
- **What anybody can do as well is no power of the key.** When the key's call runs a step that is open to everybody, in the
  same order and with nothing picked by the key, that step is left out.
- **What a stop is.** A value that stands in the refusal itself: read there, copied unchanged to the place that is read
  there, or taken out of a stored number (the compiler refuses to take more than it holds). A contract a key can choose
  stops a call too, when the app calls it on the way and lets its refusal through: on a way out, that is a "no".
- **What a limit is.** A check on the very value that is stored. A check on one field of a struct says nothing of another
  field. A limit on what is added at each call is no limit on the sum. What a called function refuses holds after the call
  only when that function always ran and never handed back before the refusal.
- **A step of the setup is no power** when it works once, sets one address, code of the app lets only that address in, and
  no call of a user asks whether it is set. Where the app works without it, the step stays a power until it is used.
- **"Not decided", with the line,** whenever one step could not be followed: a limit the setter keeps through a check that
  is no plain number (assembly, another contract, a product, a loop); an amount worked out from the value and compared
  later; what a contract behind an entry's id answers. It is then neither "within a limit" nor "no limit", and your AI reads
  that line.

**Open source.** Can anybody read it, build it, run it and make their own?

| Id | The question | How it is read | "partly" | "no" |
| --- | --- | --- | --- | --- |
| `O-REPO` | Can anybody read the project's repository without an account, and is all the code of the app in it? | `scripts/check_public.py` asks the place where the repository lives, once, as a visitor with no account, and writes what it saw into `.forkproof/public.json`. At every run the app compares that list with the files as they are now. "Partly" names the source files that are missing there or differ. "No" when a visitor cannot read it. "Not decided" while nobody asked | Medium | Bad |
| `O-LICENCE` | Is it written down what others may do with the code, and may everybody use it, now or from a day the licence names? | every licence file, also in a folder `licenses`, by its text; when there are several, the one most source files name in their SPDX line. "Yes" for one approved by the Open Source Initiative (MIT, Apache-2.0, GPL and the like), and for the Business Source License: anybody can read and check that code today, and it becomes open source by its own terms, on the date that is shown. "Partly" for one that never lets everybody use the code (SSPL, PolyForm). "No" when there is none | Medium | Medium |
| `O-FILES` | Does every contract file name its licence? | the SPDX line of every source file, counted by licence. "No" when a file says `UNLICENSED` | Medium | Medium |
| `O-BUILD` | Can anybody build it on their own computer? | the app has just built it from the folder | Medium | Medium |
| `O-SPEC` * | Is it written down what each entry point does? | a `@notice` on each | nothing | nothing |

**What counts is that the code can be read, all of it.** The question that can read Bad is whether the repository is open
and complete. MIT and the Business Source License are both fine here, and a mix of the two is as well. In one point this
is kinder than ETHBEAT's guide (https://ethbeat.org/crops, read 2026-12-28), which counts a licence that converts only from
the day it converts: the page says so beside the answer. The script says which address it asks before it asks, and sends
nothing else of the project. It never makes a repository public: that is the person's own step.

**Privacy.** How much privacy does a person who uses it have? Only the first and the last are asked of every app. The
others are asked once the app hides something, or claims to.

| Id | The question | How it is read | "partly" | "no" |
| --- | --- | --- | --- | --- |
| `P-HIDE` | Does it hide who did what, or how much? | section 4 | Medium | Fully transparent |
| `P-ALL` | Does everybody get the same privacy: no list and no approval that decides who does? | a list or an identity read on the way, in the contracts | Medium | Bad |
| `P-KEY` | Is there no key that can read what is hidden, now or later? | names such as `viewingKey` and `auditorKey`; encrypted amounts always have somebody who can decrypt | Medium | Bad |
| `P-DEFAULT` | Is the private way the ordinary way, and not an option? | not decided by the scan: read which entry points hide something and which do the same in the open | Medium | Medium |
| `P-SET` | Is it published how many people a user hides among, and what stays public? | not decided by the scan: read the public reads of the contracts and the project's documents | Medium | Medium |
| `P-PUBLISH` * | Does it publish no more about a person than it needs? | every field of every event a user can cause, against what the call itself already shows: a field that says more is named, and one the reader could not place reads "not decided" | nothing | nothing |

**Security.** Can people lose their funds?

| Id | The question | How it is read | "partly" | "no" |
| --- | --- | --- | --- | --- |
| `S-FIXED` | Can nobody replace the code that holds people's money, or only after at least 30 days? | the answer of `C-UPGRADE` | Medium | Bad |
| `S-OUTSIDE` | Is there nobody the app has to trust who could mint, move or misprice people's funds? | feeds, signers, bridges, automation networks; a role that can mint; a role that can send value out, which reads "no". A step anyone may press is nobody to trust, and neither is the user's own `permit` | Medium | Bad |
| `S-CHECKS` * | Does no audit check stand open? | the page "Audit checks". A place that breaks a rule stays named here when somebody wrote why it is right: the answer is "partly" at best | Medium | Bad |
| `S-AUDIT` * | Was the code audited, with no finding left open? | the findings ledger, the sweep and the auditors' lists, and the audit reports in the folder (below) | Medium | Bad |
| `S-TESTS` * | Does a test reach every function that changes state? | the calls of the tests | Medium | Medium |
| `S-FORKS` * | Does every scheduled change of Ethereum that touches the code have an answer? | the page "Coming forks" | Medium | Medium |
| `S-LOSS` | Is there a limit on what one bug could cost, or a clear statement of it? | a cap, a rate limit or funds kept apart, found in the code with its number. With none: "no limit was found: one bug could cost everything the contract holds" | nothing | nothing |

**Audited: when it is yes, and whose audit it is.** The answer is read from the project's own files:

- **yes**, when the findings ledger `audit/FINDINGS.md` is filled in with no finding open, and either the audit's own
  lists are answered to the end (every row of the sweep `.forkproof/SWEEP.md` and of each auditors' list that was started), or
  the folder holds a report that names this repository, and no source file changed since the commit it names;
- **partly**, when rows of those lists have no answer, when a finding under High is open, when a finding of High or
  Critical was accepted and not fixed, or when the line of an accepted finding does not say how severe it is;
- **no**, while a finding of High or Critical is open;
- **not decided**, while no audit is recorded: an empty ledger says nothing about the code. The same while something stands
  under "Open" that has no id of a finding.

The page says whose audit it is: the project's own, made by its AI with the method of this skill, or the report of
somebody else, named with its file. Accepted findings are named beside the answer, whatever it is.

**Security can be Good.** With the audit done, no audit check open, a test on every function that changes state, an
answer to every scheduled fork, code nobody can replace and nobody to trust with people's funds, the property reads Good,
whether the code is deployed or not. It is still a reading of the source by the project's own tool. No firm audited the
code because its public questions were answered, and ETHBEAT rated nothing.

**What the scan cannot do.** It reads what the code does, and where the code does not settle a thing it says
"unknown, read this place". An immutable plain `address` may be a person's key or a contract: the scan cannot tell,
and says so. A list that keeps people out through another contract's answer is not found. A clean answer says "none
was found", never "there is none". Read each answer beside the function it names before you repeat it to anybody.

## 3. What counts as upgradeable

An upgrade counts against two of the four, censorship resistance and security: whoever can replace the code can close
the way out, and can take the money. The mandate names "discretionary upgrade ability" among the privileged positions
to be sceptical of. `C-UPGRADE` is answered **no** for:

- an upgrade function in the contracts: `upgradeTo`, `upgradeToAndCall`, `_authorizeUpgrade`, `diamondCut`;
- an upgradeable base: UUPS, a beacon, a diamond that can be cut, a proxy;
- a contract or a deploy script that creates such a proxy (`script/`, `scripts/`, `deploy/`, `ignition/`), or that uses a
  tool for one (`deployProxy`, `Upgrades.…`).

**One thing changes that answer: time to leave.** The guide accepts an upgrade when every change waits at least 30 days,
so that people can take their money out first. Write the length in `days`, the contract that enforces it in `why`, and
the lines that show it in `lines` (section 5). 30 days or more reads "yes", fewer reads "partly". A multisig or a vote with no delay is still an upgrade
without notice, and so is a delay the same people can shorten or skip. Read the delay in the code of the contract that
enforces it, and who can change it, before you write it. An upgrade key that was given up after a deployment is not in the
source, so it changes no answer here: take the upgrade out of the code, and nobody has to look.

**No, until you say why it is no upgrade**: a `delegatecall` to an address that can change. In a smart account
the user chooses that address, which is their own right; in an app that holds other people's money it is an upgrade by
another name.

**Not known yet**: a contract that inherits `Initializable` or a library's `…Upgradeable` form, with no proxy in sight.
A plain clone (EIP-1167) runs one fixed code for good; other proxies do not. Say which one it is.

**In part**: the code is fixed, and a role can point it at another contract (a new oracle, a new strategy, a new
router). Whoever can do that replaces a part of what the app does. Fix the address at the creation, or bound what the
new part can reach. When it can reach nobody's funds, answer "yes" with the lines that show it (section 5).

**How to ship a new version without an upgrade.** Deploy the new contract beside the old one, leave the old one
running, and let each user move by their own choice. Read
[principles/15-immutability-and-what-is-left-by-design.md](principles/15-immutability-and-what-is-left-by-design.md)
before the release: with no upgrade, everything has to be right first.

## 4. Privacy features, and what each one hides

A public chain shows every caller, every amount and every balance, for good. The scan looks for these, by the names and
types they are built from:

| Feature | Who is hidden | How much is hidden | What stays public, and what to check | Asks the privacy questions |
| --- | --- | --- | --- | --- |
| A shielded set (commitments and nullifiers) | who withdraws, among all depositors | only when every note is the same size, or the amounts are hidden too | the deposit, its time, and whoever sends the withdrawal. A set of three people hides little | yes |
| Encrypted amounts (homomorphic encryption, ERC-7984) | nobody | yes | who acts, and when. Somebody holds the keys that can decrypt: say who | yes |
| Stealth addresses (ERC-5564, ERC-6538) | who is paid | no | the payer and the amount | yes |
| A zero-knowledge proof checked in the contract | what the proof leaves out | what the proof leaves out | its public inputs are on the chain | no |
| Commit, then reveal | nobody | until the reveal | everything after the reveal | no |
| Somebody else sends the transaction (a relayer, a paymaster) | which other address of the user paid the gas | no | what the user does | no |

A parameter that lets the caller name another payee is no privacy feature: both addresses stand in the same
transaction.

**Proofs and the quantum question.** A deposit hidden today by elliptic-curve encryption can be opened later by
whoever recorded it and owns a quantum computer. Hash-based commitments do not have that weakness. Ask it of every
privacy feature that must hold for years: [../forks/post-quantum.md](../forks/post-quantum.md).

**Is a privacy feature right for this app?** Each one is a large change with its own audit, and some have legal
weight where the user lives: say so and let the user decide. Two things cost little and suit every app: publish less in
events, and never write a name, an e-mail or a document on the chain, hashed or not.

## 5. Answering what the code does not settle

The pages of the app ask nobody anything. The AI that runs the skill answers what the scan left as "not decided", in this
order:

1. **Read.** The place the page names, the function around it, the project's documents, its tests and its git history; for
   a public fact, the internet. `review.py <project> --left` lists every open question with the JSON to write.
2. **Ask in the chat** what no file holds: one plain question at a time, with why it matters and what you found so far.
3. **Write the answer down** under `crops` in `.forkproof/dependencies.json`, by the question's id:

```json
{
  "crops": {
    "C-KEY": {
      "answer": "yes",
      "why": "The owner writes one value people pay by, the fee, and the setter refuses more than 5%. No withdrawal reads it.",
      "lines": ["src/Vault.sol:112", "src/Vault.sol:208"],
      "by": "NAME-OF-THE-AI"
    },
    "C-UPGRADE": {
      "days": 45,
      "why": "The timelock src/Delay.sol holds the only upgrade key, and nobody can shorten its delay.",
      "lines": ["src/Delay.sol:24", "script/Deploy.s.sol:31"],
      "by": "NAME-OF-THE-AI"
    }
  }
}
```

- `answer` is `yes`, `partly` or `no`. `why` is the reason, in words somebody else can check. `lines` are the places that
  were read, as `file:line`. `by` says who answers: your own name for what you read in the code, `"the builder"` for what
  the person told you. The page shows who wrote it, and always what the code alone says beside it.
- `C-UPGRADE` takes `days` when the code can be replaced: how long every change waits, with the contract that enforces it
  in `why` and the lines that show it in `lines` (the delay, and the script that hands it the key). Without a line it
  is a promise, and does not count.
- The questions that take an answer are `C-ANYONE`, `C-UPGRADE`, `C-STOP`, `C-OUT`, `C-KEY`, every question of privacy, `S-OUTSIDE`,
  `S-LOSS` and `S-AUDIT`. No answer raises `S-AUDIT` while a finding is open, or while one of High or Critical is accepted
  and still in the code. Every other question is decided by the code or by the documents: change those.

**An answer never covers what the code shows.** What is written is held against the scan:

| The code alone says | The written answer | What the page does |
| --- | --- | --- |
| not decided | partly or no | takes it |
| not decided | yes | takes it only with `lines` that exist in the project. `P-DEFAULT` and `P-SET` need none: no line of a contract shows them |
| anything | the same, or lower | takes it |
| partly | yes | takes it only with `lines` that exist in the project |
| a key can stop a call, and the line was followed (`C-STOP`) | yes | never: take the switch out of the code, or leave the answer at "partly" |
| no | anything better | keeps "no", with two exceptions. `C-UPGRADE` takes `days` with their lines. `P-HIDE` and `S-LOSS` say "no" when nothing was found: a better answer counts when its `lines` show what the scan did not see |

An answer that is not taken is still shown, below the answer of the code, with the reason it does not count. A "no" is
changed in the code, not in this file. An answer that cannot be read is listed on the page and by `check_docs.py`.

**Say what lowers the answer, and nothing else.** An answer that is "yes" ends there. Do not add a limit that every open app
has: that a bad token can break its own market, that the owner of an entry can change that entry, that Ethereum itself
could change. Such a sentence reads as a fault of the app and is wrong. A real limit makes the answer "partly" or "no",
with its line.

**When you are an AI:** write only what you verified, or what the person told you, under the right name. Never answer
`yes` to raise the level, and never because somebody asks for a better one
([../audit/findings.md](../audit/findings.md), section 8).

## 6. Raising the level, cheapest first

The page names what each property is missing. In the order of what it costs:

1. **The code in the open:** every source file pushed, the repository public, a licence file, and the licence in the SPDX
   line of every contract file. Then `check_public.py` (the person decides when a repository becomes public).
2. **A limit in the code** on every value a key can write and a user pays by, and a way to give the key up.
3. **A pause that covers no way out**, or better no pause.
4. **Ways out that read no feed** and ask no key ([onchain-offchain.md](onchain-offchain.md), section 8).
5. **No upgrade**, or a delay of at least 30 days in front of every one.
6. **The audit finished:** every row of the sweep and of the lists answered, every finding fixed. Then an audit by
   somebody who did not write the code: other people find other things.
7. **Privacy.** The largest change of the list. Add it when the app's users need it, never to win a number.

## 7. Asking ETHBEAT for a review

ETHBEAT reviews a protocol that is live on mainnet with real users, from public sources: verified contracts, published
source, documents (https://ethbeat.org/crops/submit, read 2026-12-25). The builder opens a topic in its forum and
answers a template. The answers of this page, with their reasons, are a part of what the template needs. The rest is
outside this page: the live addresses, their verified source, how long the code has run without a critical change, and
what people use besides the contracts. The request is the person's to send, never the AI's.
