# What the app needs in order to run

**What this file is for:** saying, in words a user can check, whether the app is fully on-chain or needs other
contracts, off-chain data, keys or off-chain programs, entry point by entry point; and what was done about each part.
**Open next:** [`SECURITY.md`](SECURITY.md) for the guarantees these assumptions sit under, [`WHY.md`](WHY.md) for the
reason each dependency stays, and the "CROPS" page of the review app, which reads the same answer from
the code.

`init.py` filled this file from the code, on the day it made it. A scan sees which contract is called and not what it is
for: read each line against the code and correct it. `not answered yet` marks what only a person can say; replace it. A
filled example of every part is in `references/working/filled-documents.md` of the forkproof skill. This file states
what is true of the code today, with no history.

## 1. The answer in one sentence

{{headline}}

{{ladder}}

## 2. What a user can always do

The entry points that are open to anyone and need no off-chain part and no key of this app. Every way out of the app
should be in this list; a way out that is not gets its own line under it, with the reason. The "Needs" column names
the tokens whose own code each one runs: a token whose issuer can pause it or block an address can stop that entry
point too, and the token's section below says whether it can.

{{free}}

{{held}}

How to leave without the website: *not answered yet: the direct call of each way out, as a command a person can run with
any node (`cast call` to read, `cast send` to leave).*

## 3. Each dependency

One section per thing the app needs. Keep the five lines.

{{sections}}

## 4. Outside the contracts

What no contract shows: a website, an indexer, a server, a bot, files kept off-chain, the people behind a key. The
same list, in a form the review app reads, is `.forkproof/dependencies.json`.

| Part | Who runs it | Without it | What it can do |
| --- | --- | --- | --- |

*not answered yet: no scan of the contracts can see these. Ask who runs the website, the indexer, the bots and the node
the interface uses, and who holds each key; write "none" for a part that does not exist.*

## 5. Who is trusted, and for what

Every outside contract and every person the guarantees depend on, with the limit of the trust.

{{trusted}}
