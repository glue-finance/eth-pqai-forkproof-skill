# CROPS: how much of the app is nobody's to stop, close, watch or change

CROPS is four properties the Ethereum Foundation asks of what is built on Ethereum: **c**ensorship **r**esistance,
**o**pen source, **p**rivacy, **s**ecurity (https://ethereum.org/foundation/mandate/, published 2026-03-13, read
2026-12-25). ETHBEAT (formerly L2BEAT) reviews live projects against them and publishes what it looks for
(https://ethbeat.org/crops, read 2026-12-25). This page says how the review app rates one app by those criteria, before
and after it is live, and how to raise its level.

**The level goes from 0 to 4: how many of the four hold.**

## Contents

1. The level and the ratings
2. The questions, and how the scan reads each one
3. What counts as upgradeable
4. Privacy features, and what each one hides
5. Answering what a scan cannot decide
6. Raising the level, cheapest first
7. Asking ETHBEAT for a review

## 1. The level and the ratings

Each property gets one of ETHBEAT's ratings, and the level counts the ones rated Good.

| Rating | When | Counts |
| --- | --- | --- |
| **Good** | every question of the property is answered yes | 1 |
| **Medium** | none makes it Bad, and at least one says that something is missing | 0 |
| **Bad** | at least one question says that the property does not hold | 0 |
| **Not reviewed** | nothing speaks against it, and a question only a person can answer is still open | 0 |
| **Fully transparent** | privacy only: the app claims no privacy, and everything it does is public | 0 |

**Fully transparent is no failure.** A public exchange or a vault hides nothing and says so. ETHBEAT lists such projects
beside private ones. Its level can reach 3, and only an app that gives its users privacy reaches 4.

**Never say the number alone.** "1 of 4" of an app whose security waits for its first year on the chain and "1 of 4" of
an app whose owner can take the money are different things. Say which of the four hold, and what the others miss: the
app writes that sentence under the number.

**This is a reading by the builder's own tool.** ETHBEAT calls its criteria guidance, not a checklist, and its rating is
its reviewers' judgment. Never write that ETHBEAT rated or reviewed an app because this page did, and never show
ETHBEAT's badge for it.

## 2. The questions, and how the scan reads each one

The page is "CROPS" of the review app; in the terminal, `review.py --report --only crops`. The last two
columns say what an answer makes of the property. A question marked with * is this skill's own: the guide does not name
it.

**Censorship resistance.** Can anybody use it, and take their money out, with nobody's leave?

| Id | The question | How it is read | "partly" | "no" |
| --- | --- | --- | --- | --- |
| `C-ANYONE` | Can anybody use it: no list, no identity check, no approval? | how many of the functions that change state are open to anyone, also for an entry that is the caller's own; a flag kept per account or per entry that a key can write and that makes a function revert; an identity read on the way. A name (allowlist, blocklist, sanctions, kyc, passport) is only a hint for what that reading did not find | Medium | Bad |
| `C-UPGRADE` | Is the code fixed for good, or does every change wait at least 30 days? | section 3 | Medium | Bad |
| `C-STOP` | Is there no switch that stops it? | a stored flag (a bool, an enum, a bit, a deadline) that a key can write and whose value makes a function revert, whatever it is called: no when it covers a way out, in part when it covers something else. A lock set and cleared inside one call is no switch | Medium | Bad |
| `C-OUT` | If the team, its website and every relay disappeared today, could a user still take their funds out? | every way out that anyone may call: a function that pays the caller, or a recipient the caller names, from what the app holds. Whether it needs a feed, a signature, a message or a key. No when value comes in and no function sends any out | Medium | Bad |
| `C-KEY` | Is every power that is left written down and limited, the same for everybody, and unable to touch a payment or a way out? | the keys somebody holds (a stored address a function can replace, `owner()`, a role of an access-control list), what each alone can call, and whether one of those calls sends value out or mints. A contract of the app, a fixed outside contract that calls back and a setup key that is used up are no key. A fixed address whose holder the code does not tell is shown as unknown. A key that sends none reads "partly" until you write down its limits | Medium | Bad |
| `C-SITE` | Can people use it without the project's website, indexer or server? | what the builder declared ([onchain-offchain.md](onchain-offchain.md), section 6) | Medium | Medium |

**Open source.** Can anybody read it, build it, run it and make their own?

| Id | The question | How it is read | "partly" | "no" |
| --- | --- | --- | --- | --- |
| `O-LICENCE` | Does the project carry a licence that lets anybody run, change and fork it? | every licence file, by its text; when there are several, the one most source files name in their SPDX line. Open means approved by the Open Source Initiative. A licence that converts is shown with its change date and what it becomes then. BUSL, SSPL, PolyForm and other source-available ones read "partly", and count from the day they convert. No licence at all reads "no" | Medium | Bad |
| `O-FILES` | Does every contract file name one? | the SPDX line of every source file, counted by licence | Medium | Bad |
| `O-PARTS` | Is every part a user needs published, the website and the indexer included? | what the builder declared | Medium | Medium |
| `O-PUBLIC` | Is the source public and, from the day it is live, verified at its address? | only you can say | Medium | Bad |
| `O-BUILD` | Can anybody build it on their own computer? | the app has just built it from the folder | Medium | Medium |
| `O-SPEC` * | Is it written down what each entry point does? | a `@notice` on each | nothing | nothing |

**Privacy.** How much privacy does a person who uses it have? Only the first and the last are asked of every app. The
others are asked once the app hides something, or claims to.

| Id | The question | How it is read | "partly" | "no" |
| --- | --- | --- | --- | --- |
| `P-HIDE` | Does it hide who did what, or how much? | section 4 | Medium | Fully transparent |
| `P-ALL` | Does everybody get the same privacy: no list, no provider, no approval? | a list or an identity read on the way; the website and the relays only you can say | Medium | Bad |
| `P-KEY` | Is there no key that can read what is hidden, now or later? | names such as `viewingKey` and `auditorKey`; encrypted amounts always have somebody who can decrypt | Medium | Bad |
| `P-DEFAULT` | Is the private way the ordinary way, and not an option? | only you can say | Medium | Medium |
| `P-SET` | Is it published how many people a user hides among, and what stays public? | only you can say | Medium | Medium |
| `P-THIRD` | Does no third party (the website, a relay, the node provider, trusted hardware) learn who does what? | only you can say | Medium | Medium |
| `P-PUBLISH` * | Does it publish no more about a person than it needs? | events a user causes that name an account beside a number; public mappings kept by account | nothing | nothing |

**Security.** Can people lose their funds?

| Id | The question | How it is read | "partly" | "no" |
| --- | --- | --- | --- | --- |
| `S-FIXED` | Can nobody replace the code that holds people's money, or only after at least 30 days? | the answer of `C-UPGRADE` | Medium | Bad |
| `S-OUTSIDE` | Is there nobody the app has to trust who could mint, move or misprice people's funds? | feeds, signers, bridges, automation networks; a role that can mint; a role that can send value out, which reads "no". A step anyone may press is nobody to trust, and neither is the user's own `permit` | Medium | Bad |
| `S-AGE` | Has the deployed code run for about a year with no critical change? | the day you write in `since`: under 35 days reads "no", under 365 "partly" | Medium | Bad |
| `S-CHECKS` * | Does no audit check stand open? | the page "Audit checks" | Medium | Bad |
| `S-AUDIT` * | Did somebody who did not write the code audit it, with no finding left open? | `audit/FINDINGS.md`; who audited it, only you can say | Medium | Bad |
| `S-TESTS` * | Does a test reach every function that changes state? | the calls of the tests | Medium | Medium |
| `S-FORKS` * | Does every scheduled change of Ethereum that touches the code have an answer? | the page "Coming forks" | Medium | Medium |
| `S-LOSS` | Is there a limit on what one bug could cost, or a clear statement of it? | only you can say | nothing | nothing |

**Time is a rating of its own.** ETHBEAT measures an "ossification score", the share of recorded exploits that hit code
younger than this code is today, and starts its clock again at every critical change. It asks for a score of at least
80, "which takes about a year without a critical change", and rates security Bad under 50, "roughly the last five
weeks". `S-AGE` uses those two lengths of time. So an app that is not live yet reads "Not reviewed" at best for
security, and no new deployment reads Good, whoever wrote it.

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
so that people can take their money out first. Write the length in `days` and the contract that enforces it in `why`
(section 5). 30 days or more reads "yes", fewer reads "partly". A multisig or a vote with no delay is still an upgrade
without notice, and so is a delay the same people can shorten or skip. The scan does not read the delay on the chain:
check it there before you write it. An upgrade key that was given up on the chain is not seen here either: take the
upgrade out of the code, and nobody has to look.

**No, until you say why it is no upgrade**: a `delegatecall` to an address that can change. In a smart account
the user chooses that address, which is their own right; in an app that holds other people's money it is an upgrade by
another name.

**Not known yet**: a contract that inherits `Initializable` or a library's `…Upgradeable` form, with no proxy in sight.
A plain clone (EIP-1167) runs one fixed code for good; other proxies do not. Say which one it is.

**In part**: the code is fixed, and a role can point it at another contract (a new oracle, a new strategy, a new
router). Whoever can do that replaces a part of what the app does. Fix the address at the creation, or bound what the
new part can reach. When it can reach nobody's funds, answer "yes" and say why.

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

## 5. Answering what a scan cannot decide

Under `crops` in `.forkproof/dependencies.json`, by the question's id:

```json
{
  "complete": true,
  "dependencies": [],
  "crops": {
    "O-PUBLIC": { "answer": "yes", "why": "Verified on Sourcify at 0x…, built from tag v1.0.0." },
    "S-AGE": { "since": "2026-03-01", "why": "Ethereum mainnet, 0x…, created that day and unchanged since." },
    "C-UPGRADE": { "days": 45, "why": "The timelock at 0x… holds the only upgrade key, and nobody can shorten its delay." }
  }
}
```

- `answer` is `yes`, `partly` or `no`; `why` is the reason, in words somebody else can check.
- `S-AGE` takes `since` in place of `answer`: the day the code went live, or of its last critical change. The app counts
  the days, so the rating rises by itself.
- `C-UPGRADE` takes `days` when the code can be replaced: how long every change waits.
- The page shows "answered by the builder", and keeps the scan's own reading beside it.
- You can answer `C-ANYONE`, `C-UPGRADE`, `C-OUT`, `C-KEY`, `O-PARTS`, `O-PUBLIC`, every question of privacy,
  `S-OUTSIDE`, `S-AGE`, `S-LOSS` and `S-AUDIT` (while no finding is open). Every other question is decided by the code
  or by the documents: change those.
- An answer that cannot be counted is listed on the page and by `check_docs.py`.

**When you are an AI:** write only what the user told you or what you verified. Never answer `yes` to raise the level.

## 6. Raising the level, cheapest first

The page names what each property is missing. In the order of what it costs:

1. **An open licence file**, and the same licence in the SPDX line of every contract file.
2. **The limits of every role, written down**, and used as the answer to `C-KEY`.
3. **The source public and verified** at its address, the website's included.
4. **A pause that covers no way out**, or better no pause.
5. **Ways out that read no feed** and ask no key ([onchain-offchain.md](onchain-offchain.md), section 8).
6. **No upgrade**, or a delay of at least 30 days in front of every one.
7. **An audit by somebody who did not write the code**, with every finding closed.
8. **A year on the chain with no critical change.** Nothing buys this one: it is the reason to have everything right
   before the release.
9. **Privacy.** The largest change of the list. Add it when the app's users need it, never to win a number.

## 7. Asking ETHBEAT for a review

ETHBEAT reviews a protocol that is live on mainnet with real users, from public sources: verified contracts, published
source, documents (https://ethbeat.org/crops/submit, read 2026-12-25). The builder opens a topic in its forum and
answers a template. A project with no Bad rating and with an ossification score is listed. The answers of this page, with
their reasons, are most of what the template needs. The request is the person's to send, never the AI's.
