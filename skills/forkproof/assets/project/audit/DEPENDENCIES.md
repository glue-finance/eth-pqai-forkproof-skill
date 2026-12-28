# What the app needs in order to run

**What this file is for:** saying, in words a user can check, what the contracts need in order to run (off-chain data,
somebody who presses a step, keys), entry point by entry point, which projects they depend on by name, and what was done
about each part.
**Open next:** [`SECURITY.md`](SECURITY.md) for the guarantees these assumptions sit under, [`WHY.md`](WHY.md) for the
reason each dependency stays, and the "CROPS" page of the review app, which reads the same answer from the code.

`init.py` filled this file from the code, on the day it made it. A scan sees which contract is called and not what it is
for: read each line against the code and correct it. `not answered yet` marks what nobody has written yet: read the code,
the tests and the git history first, and ask the person in the chat for what no file says. A filled example of every part
is in `references/working/filled-documents.md` of the forkproof skill. This file states what is true of the code today,
with no history.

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

The direct call of each way out: *not answered yet: as a command a person can run (`cast call` to read, `cast send` to
leave), with where each argument comes from.*

## 3. Each dependency

The projects whose contracts the app uses, or is built on. They are named so that a reader can look at them; their code is
not reviewed here, and nothing about them counts against the app.

{{projects}}

`review.py . --left` lists the contracts whose project nobody named yet.

One section per thing the app needs. Keep the five lines.

{{sections}}

## 4. Who is behind each part

What no contract shows about the parts of section 3: who writes a feed's price, who presses a step, who holds a key. The
same list, in a form the review app reads, is `.forkproof/dependencies.json`.

| Part | Who runs it | Without it | What it can do |
| --- | --- | --- | --- |

*not answered yet: no scan of the contracts can see these. Look for them in the documents, the deploy scripts and the git
history, then ask in the chat for the ones no file names. Write "none" when the contracts need no such part.*

## 5. Who is trusted, and for what

Every outside contract and every person the guarantees depend on, with the limit of the trust.

{{trusted}}
