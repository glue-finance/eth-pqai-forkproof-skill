# What changed

The newest version is at the top. `update.py` prints the lines of every version after the one you have, so each line is
written for the person who uses the skill: what is different for them, and what to do in a project that already uses it.

## 1.0.0 (2026-12-25)

The first version.

**What the skill knows**

- 276 design lessons, 15 fork-proof rules, the test framework in 15 steps, and an audit method with 326 kinds of bugs.
- The registry of Ethereum's coming changes: 187 rows, checked on 2026-12-22.
- **The questions of twelve audit firms, answered for your code.** Trail of Bits, OpenZeppelin, Cyfrin, Pashov Audit Group,
  SlowMist, Hexens, QuillShield, Zealynx Krait, CD Security, Panther, Auditmos and Decurity publish what they look for: 1,062
  questions, in our own words, each with a link to the firm's file. `npx forkproof auditors --start` writes them into
  `audit/external/`, `--next` says what to try for the next ones, and `--check` refuses an answer that does not stand. No firm
  audited Forkproof or your project.
- **The sweep:** the kinds of bugs Forkproof knows are a list too, `audit/SWEEP.md`, so an audit shows what it looked at and
  what it did not.

**What it adds to a project**

- **One command, also for a project you already have:** `npx forkproof add`, in the project's folder. It shows every file it
  would write, asks once, writes them, and opens the review app on your contracts. It changes no contract and no test.
- One gate for every change: `scripts/check.sh` builds from nothing and runs every check; `--release` adds the deep runs.
  `init.py --ci` writes the workflow that runs it on GitHub.
- A test kit: tokens, callers and price feeds that misbehave, a gas meter that says why a call is dear, and `TouchList.sol`,
  with which a test declares the words a call may change. `BLOCK_SECONDS=12 forge test` runs the campaigns on a grid of blocks.
- For the people after you: `ARCHITECTURE.md`, `ATTACK-MAP.md` and a page for an outside auditor (`init.py --auditors`), and
  `AGENT-SYNC.md`, where the AIs that share a project leave each other what they changed.

**The review app** (`npx forkproof review` opens it and writes nothing)

- The code with a description that follows the scroll, the map of calls, 56 audit checks, the auditors' lists, the coming
  forks, the tests and the documents.
- The expiry date of your contracts: the first Ethereum upgrade with a change your project has no answer for; "ready for
  ossification" when every change has one.
- "CROPS": the level from 0 to 4, and what the app needs besides its code.
- "Gas": every measured function beside a token transfer, a Uniswap swap and an OpenSea sale, under Glamsterdam's rules and
  after them. `assets/landmarks/` is the project that measured those three on Ethereum mainnet.
- The review as a website: `website.py` writes it into your project's folder `forkproof/`, for GitHub Pages. "Import a
  project" shows any public project that has that folder, for viewing only, and "Compare" puts yours beside it.

**The other tools**

- `mutate.py --propose` reads your contracts and writes up to 60 small bugs: a check gone, an amount asked for where the
  amount that arrived counts, another payee, a wrong rounding. `mutate.py` plants each one in a copy, several copies side by
  side, and says which one no test noticed.
- `claims_map.py` (each promise of the comments and its test), `check_dead_code.py` (code nothing uses) and
  `check_deployed.py` (the code on the chain against your build).
- `gas_table.py --diff` names every call a change made dearer, and fails while no reason is written. `assets/probe` checks the
  test engine's own prices against the EIPs.
- `npx forkproof@latest update` compares the newest version with the copies your AI reads, and says what changed.

**Where it installs**

- npm: `npx forkproof add`, or `npm install --save-dev forkproof` for a team that pins a version. A program finds the skill's
  files with `import { skill, startHere } from "forkproof"`.
- The files that let Codex, Cursor, Gemini CLI and Claude Code install it, and an example vault taken through all of it.
