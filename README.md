<h1 align="center">
  <img src="docs/logo.svg" width="720" alt="Forkproof: Building on Ethereum post PQAI">
</h1>

<p align="center">
  <b>Your AI writes the smart contracts. Forkproof makes it test them, audit them,<br>
  and check them against every change that is coming to Ethereum.</b>
</p>

<p align="center">
  <a href="https://www.npmjs.com/package/forkproof"><img src="https://img.shields.io/npm/v/forkproof?label=npm&color=0444f0" alt="The version on npm"></a>
  <img src="https://img.shields.io/badge/security_checks-56-ff5fdc" alt="56 security checks">
  <img src="https://img.shields.io/badge/auditors'_questions-1%2C062-0444f0" alt="1,062 questions from the public lists of twelve audit firms">
  <img src="https://img.shields.io/badge/Ethereum_changes-187-ff5fdc" alt="187 coming changes of Ethereum">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-2ea44f" alt="MIT licence"></a>
</p>

<p align="center">
  <a href="#what-it-adds-to-your-project">What it adds</a> ·
  <a href="#you-already-have-a-project">Existing project</a> ·
  <a href="#you-start-from-zero">New project</a> ·
  <a href="#how-to-use-the-app">The app, page by page</a> ·
  <a href="#how-to-add-things">Add things</a><br>
  <a href="#the-tests">Tests</a> ·
  <a href="#the-audit">Audit</a> ·
  <a href="#put-your-project-on-github">GitHub</a> ·
  <a href="#ethereums-upgrades-in-plain-words">Upgrades</a> ·
  <a href="#every-command">Commands</a> ·
  <a href="#questions">Questions</a>
</p>

```bash
npx forkproof add        # in the folder of your project: it shows every file first, and asks
```

## What is Forkproof?

Forkproof is a folder that you give to the AI you already use, such as Claude Code, Codex or Cursor. Inside are the
knowledge, the rules and the tools of a careful team that builds DeFi on Ethereum. AI tools call such a folder a *skill*.

You say what you want in plain words, and the AI builds it the careful way. Your project then has more than contracts: it has
tests that show what the contracts do, security checks, answers to Ethereum's coming upgrades, the documents an auditor
asks for, and an app on your computer that shows all of it.

**It works things out by itself.** What your code, your tests or your folder can answer, the app answers, and shows the
lines the answer rests on. Your AI reads the rest. When a fact stands in no file at all, your AI asks you in the chat, one
plain question at a time. [The pages of the app ask you nothing](#who-answers-a-question).

**It never hides a problem, not even when you ask.** You can decide not to fix something: the problem then stays in your
list of findings, with your reason in your own words. [Why](#questions).

> [!NOTE]
> **You take the decisions.** Nothing is deployed or published without your yes, and no contract is changed when you asked
> for tests or for an audit.

**Why "forkproof"?** Ethereum calls its upgrades *forks*. A contract often cannot be changed once it is deployed, but Ethereum
keeps changing under it: the price of gas, the way accounts sign, how data is stored. Forkproof code is written to keep
working through those upgrades.

```mermaid
flowchart LR
  you(["You, in plain words"]) --> ai["Your AI<br>with Forkproof"]
  ai --> made["Contracts<br>Tests<br>Audit documents"]
  made --> gate{"One command<br>checks it all"}
  gate -- "green" --> done(["The change is done"])
  gate -- "red: it names what failed" --> ai
  made -. "read again at every save" .-> app["The app<br>in your browser"]
  app -. "what you see" .-> you
```

With ❤️ by lalilulel0x and [Glue Finance](https://www.glue.finance).

![The first page of the app, on the example project](docs/screenshots/overview.png)

### Where do you start?

| You are here | Do this |
| --- | --- |
| **I have contracts already** | `npx forkproof add`, then follow [You already have a project](#you-already-have-a-project) |
| **I have an idea** | `npx forkproof add` in an empty folder, then [You start from zero](#you-start-from-zero) |
| **I only want to look at my contracts** | `npx forkproof review`. It opens the app and writes nothing into your project |
| **I want to see the app first** | [Try the example](#try-the-example): a small vault that went through everything |
| **I audit somebody else's code** | [The audit](#the-audit), and `npx forkproof review` on their folder |

## What it adds to your project

Ten things, for a new project or for one you already have. The pictures come from the app, showing the example project.

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/screenshots/adds/tests.png" alt="The steps of the test framework, almost all done">
      <h3>1. Tests made from your own code</h3>
      It reads your functions and lists what each one has to be tested for. Then it writes those tests with you, step by
      step, using tokens and callers that misbehave on purpose.
    </td>
    <td width="50%" valign="top">
      <img src="docs/screenshots/adds/checks.png" alt="The security checks, one square each">
      <h3>2. 56 security checks while you write</h3>
      While the app is open, every file you save is checked for known mistakes. A mark stays until the code is fixed, or until
      somebody writes down why it is right.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/screenshots/adds/auditors.png" alt="The public lists of the audit firms, with the project's answers">
      <h3>3. The questions of twelve audit firms</h3>
      Trail of Bits, OpenZeppelin, Cyfrin, Pashov and eight more publish what they look for. Your AI answers their 1,062
      questions for your code, one by one: with a test, with what it read, or with why it does not apply.
    </td>
    <td width="50%" valign="top">
      <img src="docs/screenshots/adds/upgrades.png" alt="The line of Ethereum's upgrades, with the expiry date of the example">
      <h3>4. An expiry date for your contracts</h3>
      It knows 187 changes that are planned or proposed for Ethereum. It finds the ones that touch your code, and tells you
      up to which upgrade your contracts have an answer for all of them.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/screenshots/adds/gas.png" alt="The gas of each function, next to a token transfer, a swap and a sale">
      <h3>5. The price of every function</h3>
      Measured with the gas rules of the next upgrade, and shown next to things everybody knows: a token transfer, a Uniswap
      swap and an OpenSea sale.
    </td>
    <td width="50%" valign="top">
      <img src="docs/screenshots/adds/crops.png" alt="The CROPS level of the example: 2 of 4">
      <h3>6. Who can stop it, and what it depends on</h3>
      Price feeds, admin keys, steps somebody has to press: everything your contracts need besides their own code, and
      the protocols they build on, by name. Your app also gets a level from 0 to 4, called CROPS: can it be censored, is
      it open source, private and secure?
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/screenshots/adds/documents.png" alt="The audit documents of the example, all written">
      <h3>7. The documents an auditor asks for</h3>
      What the project promises, how it works, why it is built this way, what was tried against it. They start from your code,
      and you are told when one no longer matches it.
    </td>
    <td width="50%" valign="top">
      <img src="docs/screenshots/adds/compare.png" alt="Two projects side by side">
      <h3>8. A public review, and a way to compare</h3>
      One command turns the app into a website for your GitHub. Other people open your review in their app, and you open theirs
      beside yours. Your files stay where they are: the website reads them there.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/screenshots/adds/proofs.png" alt="The proofs of the example, each with its state">
      <h3>9. Mathematical proofs, kept true</h3>
      A test tries some values, a proof covers all of them. It finds the proofs you have, in thirteen tools from Halmos to Lean, and
      says in plain words what each one covers, what it leaves out, and when your code changed since.
    </td>
    <td width="50%" valign="top">
      <img src="docs/screenshots/adds/places.png" alt="Where each kind of test is in the example's repository">
      <h3>10. Your repository, in your order</h3>
      Contracts, tests, proofs and documents stay in your folders, under your names. It keeps track of where everything is, and
      puts a new test beside the ones you have.
    </td>
  </tr>
</table>

And **one command says whether all of it still holds**. It ends with `the gate is green`, or with the name of each step that
failed:

```bash
bash .forkproof/check.sh
```

### One function, from start to finish

This is a real one: `withdraw`, from the [example vault](examples/vault/) that comes with Forkproof. People put a token in
the vault, and `withdraw` pays them back.

| | What was done for `withdraw` |
| --- | --- |
| **The promise** | One sentence: *a holder can withdraw whatever the owner wrote, and whatever the price feed and the yield source do.* |
| **The tests** | 95 tests reach it. In one of them, the person who is being paid calls the vault back to be paid twice. The vault refuses, and pays once. |
| **Are the tests any good?** | 20 bugs were planted in it, in a copy and one at a time: it pays the wrong person, a check is gone, the shares are not taken off. The tests caught all 20. |
| **The price** | About 90,000 gas under the rules of the next upgrade: 46% of a Uniswap swap. |
| **The future** | Ethereum is giving ordinary accounts code of their own. A test shows that a holder whose account gets code can still withdraw. |
| **The paper** | The promise stands in the security document, next to the names of the tests that hold it. |

Your AI works through your own functions in the same way.

## You already have a project

You need [Node](https://nodejs.org) 18 or newer, [Python](https://www.python.org/downloads/) 3.9 or newer and
[Foundry](https://getfoundry.sh). Without Node, see [Other ways to install it](#other-ways-to-install-it).

### Step 1. Add it

In the folder of your project, the one with your `foundry.toml` or `hardhat.config`:

```bash
npx forkproof add
```

It lists every file it would write, and asks once. Say yes, and the app opens on your own contracts.

> [!IMPORTANT]
> **Your repository stays the way you organised it.** Forkproof changes, moves and copies no contract, no test and no document
> of yours, and it writes over no file. It finds out where you keep things, and works there. If you already have an
> `AGENTS.md` or a `.gitignore`, it adds its lines at the end. `git status` shows you all of it before you commit anything.

<details>
<summary><b>Every file it puts in your folder</b></summary>
<br>

| File or folder | What it is for |
| --- | --- |
| `.forkproof/` | everything that is only Forkproof's own: the settings, the map of your repository, what the contracts need from outside, your answers to Ethereum's changes and to the lists of questions, each with who wrote it |
| `.forkproof/check.sh` | the one command that runs the tests and every check. If a script of yours already does both, that one is used, and none is written |
| `AGENTS.md`, `GEMINI.md`, `.claude/rules/` | the working rules, so that any AI that opens the project later follows them too |
| `audit/` | the audit documents you do not have yet, started from your code, seven at most. `--documents docs/audit` chooses another folder |
| `test/kit/` | the test kit: tokens, callers and price feeds that misbehave, a gas meter and more. **Only when you have no Solidity test yet.** With tests of your own, you choose what you want: `--kit HostileTokens --kit-to test/mocks` |
| `AGENT-SYNC.md` | where several AIs that share the project tell each other what they changed. Git ignores it |

The skill itself goes where your AI looks for it: `~/.agents/skills/forkproof` and `~/.claude/skills/forkproof`.

</details>

**How does it know where my files are?** It reads your settings (`foundry.toml`, the Hardhat configuration) and then the files:
a test is found by what it does, not by the name of its folder. The page **Repository** of the app shows the result, and the
file a new test of each function goes into. In a terminal:

```bash
npx forkproof places                                   # where everything is, and where a new one goes
npx forkproof places --use security=docs/THREATS.md    # "this file is our threat model"
npx forkproof places --apart docs/FINDINGS.md          # "this one only has a similar name"
```

![The page Repository, for the example project](docs/screenshots/places.png)

### Step 2. Ask your AI where you stand

Open your AI in that folder (close it first if it was open), and write:

> Use the forkproof skill. Tell me where my contracts stand, the worst problem first. Do not change the contracts.

You get a list in plain words: who can call what, what can lose people's money, what the app depends on, which tests are
missing, and which upgrade touches it first.

### Step 3. Read the first red, it is your to-do list

Run the one command:

```bash
bash .forkproof/check.sh
```

**On the first day it is often red, and that is normal.** These are real lines of its output for a small bank contract that had
one ordinary test. The test is not among them: it keeps its name, and it counts as it is.

```text
TO WRITE     audit/SECURITY.md: 8 parts not answered yet
FAIL  TOK-1  Bank.take  src/Bank.sol:24

== the gate is red. These steps failed:
  9. the audit checks
```

Each line is a piece of work with a sentence you can say to your AI:

| It says | What it means | What you say |
| --- | --- | --- |
| **the audit checks** `FAIL TOK-1 Bank.take` | A known mistake: here, a token transfer whose answer nobody reads. | "Show me each FAIL with a test that proves it. I decide what we fix." |
| **the documents** `TO WRITE audit/SECURITY.md` | The documents were started from your code, and parts of them are not written yet. This turns the gate red only before a release. | "Finish the audit documents. Read what you can, and ask me the rest here, one question at a time." |

### Step 4. Work through it in this order

| When | What you do | Where you see it |
| --- | --- | --- |
| **The first hour** | Look at the red marks with your AI. Decide what gets fixed first. | **Audit checks** |
| **The first day** | See what your contracts need from outside, who holds a key, and which protocols they depend on. | **CROPS** |
| **The first week** | Let the AI write the missing tests, function by function, until none is owed. | **Tests** |
| | Answer the changes of Ethereum that are already scheduled. | **Coming forks** |
| | Measure what each function costs. | **Gas** |
| **Before a release** | Answer the auditors' lists. Plant bugs, to see whether your tests notice them. | **Auditors**, **Tests** |
| **Once it is green** | Add the check to GitHub, so that it stays green. | [Put your project on GitHub](#put-your-project-on-github) |

You can stop after any row. Each one is useful alone.

<details>
<summary><b>My contracts are already deployed</b></summary>
<br>

Then the code is what it is, and Forkproof tells you what to expect from it:

- **Coming forks** shows the first upgrade that changes something for your deployed code. If one does, you know it before it
  happens, and can warn people or prepare a migration.
- **CROPS** shows what an owner or an upgrade key can still do.
- `npx forkproof deployed` compares the code on the chain with the code of your build, byte by byte.
- A finding in deployed code is private first. Say to your AI: "Write findings into `audit-poc/` only". Git ignores that folder.

</details>

<details>
<summary><b>My repository has several packages</b></summary>
<br>

Name the folder of the contracts: `npx forkproof add packages/contracts`. If you forget, the command finds the folder and tells
you.

</details>

<details>
<summary><b>I use Hardhat, or my tests are in JavaScript, TypeScript or Python</b></summary>
<br>

The app, the checks, the lists and the documents work as they are, and so do your tests. Forkproof reads them where they are: which
function each one calls, and which error or event it expects. In the test plan such a test turns a missing line into one to read,
with its file and its line. It never counts a line as covered by itself, because it reads these tests as text: somebody opens the
test and looks.

The test kit and the gas meter are written for Foundry, and
are left out. You can add a `foundry.toml` beside your Hardhat configuration and use both on the same `src/`: both must then
compile with the same settings.

</details>

<details>
<summary><b>I already have audit documents, an AGENTS.md or a CI</b></summary>
<br>

They stay where they are, under the names they have. A document that you already have is not written a second time: Forkproof
names the ones that look like the same thing (`docs/threat-model.md`), your AI reads them, and
[one line](#keep-the-documents-you-already-have) says which is which. Every Markdown file of your project shows on the app's
page **Documents**. Your workflows are not touched: `npx forkproof add --ci` adds one of its own beside them,
`forkproof-gate.yml`.

</details>

<details>
<summary><b>We are a team</b></summary>
<br>

Commit what it added, and everybody has the same rules, whichever AI they use. To give everybody the same version of the tools:

```bash
npm install --save-dev forkproof
```

From then on `npx forkproof` and `.forkproof/check.sh` use the version in your `package.json`.

</details>

<details>
<summary><b>I want only a part of it, or I want to take it out again</b></summary>
<br>

- **Leave a part out:** `--no-kit`, `--no-rules`, `--no-audit`, `--no-gate`. `npx forkproof add --help` lists every option.
- **The test kit needs `forge-std`.** If your project does not have it, the command says so, and how to add it.
- **Take it out again:** `git status` lists what it wrote, so look before you commit. Delete those files, and the lines it
  added at the end of `AGENTS.md`, `GEMINI.md` and `.gitignore` if you had them already. The skill itself is in
  `~/.agents/skills/forkproof` and `~/.claude/skills/forkproof`.

</details>

## You start from zero

**1. In an empty folder, run the same command.** There is no contract yet, so it only gives the skill to your AI:

```bash
npx forkproof add
```

**2. Open your AI in that folder, and write:**

> Use the forkproof skill. I want to build a vault where people deposit USDC and earn from a lending market.

**3. Answer its questions, and watch the app fill in.** This is what happens:

| | |
| --- | --- |
| **The idea** | It writes your idea in ten lines, and says what will **not** be on-chain: a price feed, a key, a bot. You choose before any code exists. |
| **The project** | It creates the folders and the settings, and tells you first which files it adds. |
| **One function at a time** | Each function is finished before the next one starts: its promise, its code, its tests, its gas, and its answer to the coming upgrades. |
| **Your choices** | When there are several ways, you get each one with what is good and bad about it, and a recommendation. You choose. |
| **Before a deployment** | It goes through a list with you, and says what is not true yet. |

### Things you can say

| You say | You get |
| --- | --- |
| "Set up the tests and take me through them step by step." | the next step each time, until no test is missing |
| "Audit this. Do not change the contracts." | a list of problems, each with a test that proves it |
| "What would Trail of Bits and Cyfrin ask about this?" | their public questions, answered for your code |
| "Would my tests notice a bug?" | bugs planted in a copy, and the ones that no test noticed |
| "Is this app fully on-chain?" | an answer. Nothing is written into your project |
| "Does this still work after the next upgrade?" | an answer, change by change |
| "What does it cost to use?" | the gas of each function, next to a swap |
| "Open the review app." | the app in your browser |
| "Compare my project with github.com/owner/project." | both projects side by side, when the other one publishes its review |
| "Prepare my repository by the Forkproof standard." | your project ready for GitHub. You look at it before it is public |

## How to use the app

The app is a page in your browser that shows your project, and follows your files while you work. Your AI opens it for you. To
open it yourself, in the folder of your project:

```bash
npx forkproof review
```

- **It reads your files again within two seconds of every save.** You never press "refresh". The page keeps what it shows
  until the new reading is ready.
- **A large project shows what the app is doing.** The first reading of a project with thousands of tests can take a minute:
  the page shows its five steps, with the seconds of each. The next time you open the app, the last review is on the screen
  at once, under a line that says from when it is, and the page turns to the new one by itself.
- **It runs on your computer only,** at `http://127.0.0.1:4680`. Your code goes nowhere.
- **Everything in it comes from your files.** An empty project says that it is empty. If the example is open, your project
  takes its place.
- **Ctrl+C** in the terminal stops it.

![The first reading of a project: five steps, with the seconds of each](docs/screenshots/reading.png)

### What the marks mean

The same few marks stand on every page and beside the names in the menu:

| Mark | It says | What you do |
| :---: | --- | --- |
| 🟥 **!** | a rule is broken here | ask your AI for the ways to fix it |
| 🟧 **?** | nobody has read this place yet | nothing in the app: your AI reads it, and writes what it found |
| 🟩 **✓** | nothing was found, or it was read and is right | nothing |
| ⬜ **i** | a note, or a subject your app does not have | nothing |

**A number in the menu** is what is open on that page, or how far you are: `65/117` beside **Tests** means that 65 of the 117
things your functions have to be tested for are surely covered.

> [!TIP]
> Point at anything: a bar, a square, a ring. A small text says what it is. Click it, and you land on the code or the rule
> behind it.

### Who answers a question

Your folder answers most of them, and your AI reads the rest. **You look at the pages; you answer nothing in them.** Every
answer carries a small label that says where it comes from:

| Label | The answer comes from |
| --- | --- |
| **Proved by the code** | the code the compiler read, with the lines the answer rests on |
| **Seen in a run** | what your tests really did when they ran |
| **Found in the folder** | a file of your project: a licence, a report, a document |
| **Read by an AI** | your AI read the place and wrote what it found, with the lines |
| **Said by the builder** | you told your AI in the chat, and it wrote it down as your word |

Your AI looks in the code, the documents, the tests and the git history first, and on the internet for a public fact. It
asks you only what none of them says, in the chat, with why it matters and what it found so far.

**An automatic answer is never a kind guess.** Where the app could not follow one step, the answer is **not decided**, and
the page names the line where it stopped. "Not decided" never counts as "fine", and it never counts as "bad" either.

**A written answer never covers what the code shows.** When the code shows a "no", an answer that says better does not
count: the page keeps the "no", and shows the answer below it with the reason.

To see everything your AI still has to read:

```bash
npx forkproof review --left
```

It prints each place with its code, and the command that writes the answer.

### The pages

#### Overview: how am I doing, and what is next?

The five rings at the top are your project in one look: CROPS, fork security, gas, checks and tests. Under them stands the
**expiry date**: the upgrade up to which your code has an answer for everything.

**Start every day at "What to do next".** It lists what is open, with a link to each place. At the bottom, a table shows
every function people can call, who may call it, and how many tests reach it.

#### Code: what does this function do?

![The Code page: the contract on the left, and the explanation of the function you are reading on the right](docs/screenshots/code.png)

Three columns: your files, the code, and the explanation. **Scroll the code, and the explanation follows**, function by
function: each step in order, who may call it, what it changes, when it refuses, which tests reach it.

- **Click a function or a name** to hold its explanation. <kbd>Esc</kbd> lets it follow the scroll again.
- <kbd>j</kbd> and <kbd>k</kbd> jump to the next and the previous function.
- **A mark beside a line** is a check that stopped there. Click it to read the rule.
- Contracts and tests are two separate lists on the left.

<details>
<summary><b>Map: who calls what?</b></summary>
<br>

![The map of calls](docs/screenshots/map.png)

On the left, the people who can call your contracts. In the middle, your contracts. On the right, what they call.

- **Pick a function** under "What one call does". The box opens with numbers: how many functions one call of it can run,
  how many contracts it goes through, how many values it writes, how many events it emits, how many reasons it has to refuse.
  A function that writes nothing says **only reads**.
- **Under the numbers, a tree names every function it goes through,** down to the calls that leave your contract. Each
  function is written once: where it comes back, the line says "already above". A long tree opens 200 rows at a click, and
  a note says so when something was cut.
- **The steps in the order they run** open on request: checks, writes, events, and the calls that leave your contract, in pink.
- **"Who touches which state"** shows which function can change which stored value. A value that many functions change is
  where auditors look first.

![One call on the Map page: its numbers, then every function it goes through](docs/screenshots/mapcall.png)

</details>

<details>
<summary><b>Audit checks: what looks wrong, and has somebody read it?</b></summary>
<br>

![The audit checks](docs/screenshots/checks.png)

56 rules, one square each. Under them, each place a rule marked, with the line of code and why it matters.

**Many places are settled by the code itself.** Where it shows that the place is right (a cast that fits by its type, a
flag tested on every path), the place says **Proved by the code** and shows the lines. Where the proof stopped, it names
the line it stopped at.

**Your AI reads the others.** It writes in a sentence why the place is right, or that it is a bug, and the page shows that
answer with who wrote it. To have it done, say: "Read what is left of the audit checks, and tell me what is wrong."

The answers are saved in the project, in `.forkproof/review.json`. **If somebody changes that function later, the
question comes back.** That is the point: an old answer never covers new code.

**A place that breaks a rule is always counted.** When there is a good reason to keep it, the reason stands beside it
and the place stays named. It disappears when the code is fixed.

**Places that wait for the same thing are one question.** Thirty places that all stand behind one lock ask once: does that
lock refuse a second entry? One answer settles them all, and the question comes back when that code changes.

</details>

<details>
<summary><b>Auditors: what would the audit firms ask?</b></summary>
<br>

![The auditors' lists](docs/screenshots/auditors.png)

Twelve firms publish what they look for. This page shows their questions with your project's answers, and before them
**the sweep**: the 326 kinds of bugs that Forkproof itself knows.

- **The wall of squares** is the sweep. An empty square means that nobody looked yet.
- **The bars** show each firm's list: held by a test, read, right on purpose, not in this app, or still open.
- **Held by a test, or only read?** The tiles count both. A test turns red on the day its answer stops being true, and a sentence
  does not, so a row that names a test is worth more, whatever its verdict.
- **Pick a list, then "No answer yet"**, and you see what is left. Each row says what must hold, what to try, and links to the
  firm's own file.
- **A question about something your code does not have is answered by the code.** With no trace of a signature, a price
  feed, a bridge or a proxy, the rows about it say what was looked for and that nothing was found. Such a row comes back on
  the day your code gets what it is about.
- **Some questions have to wait.** What only the day of the deployment can show, or only the people behind the keys, stands apart and is
  not counted as work.

> [!WARNING]
> No firm audited your project. These are their public questions, answered by you and your AI.

</details>

<details>
<summary><b>CROPS: who could stop my app, change it or empty it?</b></summary>
<br>

![The CROPS page](docs/screenshots/crops.png)

Four plants, one for each value: **c**ensorship **r**esistance, **o**pen source, **p**rivacy and **s**ecurity. A plant in
flower holds and counts one, so the level goes from 0 to 4. Each one says what holds, what lowers it, and how to raise it.

- **Code that can be upgraded** costs you censorship resistance, whatever the owner promises.
- **"On-chain and off-chain"** answers two questions: do the contracts run without anything from outside the chain, and
  are they free of keys that can change them or stop them?
- **"Depends on"** names the projects whose contracts yours call, with a link to the source of each, and **"Built into the
  code"** the libraries compiled into yours. That is a fact, and it lowers nothing: only your own contracts are reviewed.
- **"The ways out"** lists every function that pays somebody, and what could stop that payment.
- **"The keys, one by one"** names each address a function compares its caller with, and what that key alone can call. A
  contract that calls your app stands apart, under **"Contracts that call it"**: nobody holds it as a key.
- **"Steps somebody can press"** lists the functions named like a step (a harvest, a settlement): who may press each one,
  whether it pays whoever presses it, and who waits for it.

![The projects the contracts depend on, each with the contracts used, who uses them and the line that calls them](docs/screenshots/depends.png)

**"What each key can do"** goes further than a list of functions. Every stored value a key can write is followed to every
line that reads it, in all your contracts, and the page says in one sentence what the key can do with it at most: change a
picture or a text, hand the key over, split the app's own income, change what a user pays or gets, make a user's call
refuse, move value.

![What each key can do, on the example: two keys, seven values, each one followed through the code](docs/screenshots/keys.png)

- **A limit the code checks is printed as a number:** "at most 5%", "between 50% and 100%". A fee the owner can set to any
  value and a fee the code keeps under 5% are two different facts, and the page tells them apart.
- **A logo does not weigh as much as a fee.** A value that only changes what is displayed lowers nothing.
- **Where one step could not be followed,** the value says "not decided" and names the line. Open a value to see every
  line its answer rests on.

**Open source means that people can read it, all of it.** `npx forkproof public` asks the place where your repository lives,
as a visitor with no account: can it be read, and is every source file in it as it stands on your computer? The page shows
the answer, and names a file that is missing there. MIT and the Business Source License are both fine: a licence that
turns into an open one on a date it names counts today, and the page shows that date.

**Any token can be used, and that is fine.** An open app lets people bring any token, a bad one too. A bad token that breaks
its own market, or a claim paid in it, lowers nothing here and is not mentioned as a weakness. One that could stop or
empty somebody who never touched it is a finding.

**"Between users"** is a part of its own. In many apps anybody can open an entry of their own: a pool, a market, a program,
a position. Whoever opens one may keep rights over it, such as its fee, and every person has rights over their own account.
Those are no keys of the project: a user chooses which entry to use, and the people in every other entry are not
touched by it. The page tells these rights there, with their limits, as facts about that entry. They lower no rating.

**Would it go on without you?** That is the question behind the page: if the people who built the app were gone
tomorrow, would every user's call still work? A power that can change no payment and close no way out does not count
against you.

**Security can be good.** It is, when no check fails, the tests are there, every power has a limit, the coming forks
have an answer and the audit is finished: every question of the lists answered, and no finding open. The page says whose
audit it is: your own, or a report of somebody else that is in your folder.

**A folder of test helpers inside your source folder is read as test code,** when its name says so, no file of the app
imports it and no deploy script names it. The page says which folders it set aside. Without that, the owner of a mock
would count as a key of your app.

The level is a preview by [ETHBEAT's public criteria](https://ethbeat.org/crops), made on your computer. It is not a review by
ETHBEAT.

</details>

<details>
<summary><b>Coming forks: how long is my code good for?</b></summary>
<br>

![The coming forks](docs/screenshots/forks.png)

The line at the top runs from today to the day Ethereum stops changing. Your **expiry date** is the first upgrade with a change
that touches your code and has no answer yet, or that your own fork notes still mark as to check. With an answer for all of them, the page says **ready for ossification**: ready
for an Ethereum that has stopped changing.

- **"By what it touches in your code"** is the best place to begin: signatures, time, gas, storage. Open one, and you see your
  functions that depend on it and the rule that survives the change.
- **An answer** is a test that shows the code still works, or one sentence that says why the change does not matter here.

The date counts answers. It does not say that the code has no bug.

</details>

<details>
<summary><b>Gas: what does each function cost?</b></summary>
<br>

![The Gas page](docs/screenshots/gas.png)

One bar for each function, and three lines across them: a token transfer, a Uniswap swap, an OpenSea sale. "46% of a swap" is
easier to judge than "90,000 gas".

- **Glamsterdam, Hegotá, If refunds go:** press one, and every bar moves to the price under those rules.
- **The striped part of a bar** is storage your function creates. The next upgrade gives it a price of its own.
- **"What can move these prices next"** names the changes that could make a function more expensive later.
- **The heat map** has one cell for each measured call: what it costs to run, what new storage it creates, what it gets back.
  Click a cell for its storage slots.
- **Type a gas price and the price of ETH,** and every figure is shown in ETH or in dollars. The page fetches nothing.
- **Ready-made mixes** add up a user's life: "stake once, claim every week for a year, leave". You write them in
  `.forkproof/gas.json`.

A figure appears once a gas test measured that function. Your AI writes those tests. A read, and a function that only runs
inside another call, have their own parts of the page and owe no figure of their own.

</details>

<details>
<summary><b>Tests: what is tested, and which test comes next?</b></summary>
<br>

![The tests page](docs/screenshots/tests.png)

- **The 15 steps** show how far your test framework is. Each one says what is still missing.
- **"The plan in one look"** has one square for each thing a function has to be tested for. ✓ is covered. ? means that tests reach
  the function, and somebody has to read whether they cover this point. Any other square is a test that is missing.
- **Every test** stands at the bottom, with its id and the promise it holds.
- **"What the tests really did"** needs one run. Reading the source of a test only shows which function it names. Press the
  button there, or run `npx forkproof run-tests`: forge runs your tests, and the app keeps which call each test made and
  which error or event came back. A line of the plan then says **Seen in a run** when a test that passed did exactly that.
  After a change, only the test contracts whose code or data changed run again: a comment, or a page of text beside the
  tests, makes nothing out of date. `npx forkproof run-tests --plan` says which ones have to run and which file is the reason. It never starts by itself.

> [!WARNING]
> `run-tests` runs the code of the project, as `forge test` does. Do not run it on a project you have not read.

</details>

<details>
<summary><b>Proofs: what holds for every value, and what does not?</b></summary>
<br>

![The Proofs page](docs/screenshots/proofs.png)

A test tries some values. A proof says that a statement holds for all of them. This page lists every statement somebody proved about
your contracts, wherever your project keeps it, and says for each one:

- **What it says,** in the sentence that stands above it in the file.
- **What it is about:** the contract that ships, or a model of it that somebody wrote by hand. For a model, the page names the functions
  it was written from, and says when one of them changed since.
- **What it takes for granted:** a bound on a loop, a condition, a part nobody proved.
- **Whether it still holds:** proved, proved before a change, not proved, not decided, or written and never run.

Proofs are optional, and a project without one is never behind. `npx forkproof proofs --run` runs the tools that are on your computer.
A tool that sends your code to a service, such as Certora, is never started: you write down what it said. The guide says
when a proof is worth its cost: [`proofs.md`](skills/forkproof/references/testing/proofs.md).

</details>

<details>
<summary><b>Documents: do my documents still say what the code does?</b></summary>
<br>

Your audit documents, how far each one is written, and the names in them that no longer exist in the code. Below them: your
promises, your findings, the reasons of your design, and every other Markdown file of your project. The knowledge of Forkproof is
here too, to read. A table of a document can be drawn as a chart, and every function, id and EIP in the text is a link.

</details>

<details>
<summary><b>Tour: where do I start reading?</b></summary>
<br>

A guided walk through your contracts, written by you or your AI in `.forkproof/tour.md`: steps in reading order, the
functions of each step, and the questions to ask of the code. <kbd>n</kbd> and <kbd>p</kbd> walk through the functions.
Without a file, the app offers a start made from the functions people can call.

</details>

<details>
<summary><b>My review, Changes and Why: what did I read, what moved since, and why is it built this way?</b></summary>
<br>

- **My review:** mark a function, a test or a reason as checked, as a question or as wrong (<kbd>1</kbd> <kbd>2</kbd>
  <kbd>3</kbd>), and write a note. The page shows how far you are in each contract, and exports your notes. The marks are
  yours alone: git ignores them, and a published review never carries them.
- **Changes:** the functions that changed since you marked them, since a day you choose, or since your last visit. An edit
  of a comment alone does not count.
- **Why:** every reason of `audit/WHY.md`, with what goes wrong without it, what it leaves, its code and its tests.
- **Search** in the header looks through code, tests and documents at once, and shows the lines.

</details>

<details>
<summary><b>Repository: where is everything, and where does a new test go?</b></summary>
<br>

Every repository has its own order, and this page shows yours: the folder of the contracts, each kind of test, what the tests are
built on, the proofs, the documents, and what runs the checks, each with how Forkproof knows it. **"Where a new test of each entry point
goes"** names the file for every function. Two more things stand here when they happen: a contract in a folder nobody looked at,
and two files that seem to be the same thing. Nothing on this page moves a file.

</details>

### Look at somebody else's project, or compare it with yours

Two buttons at the top of every page take a GitHub link:

| Button | What it does |
| --- | --- |
| **Import a project** | opens that project in your app, to look at. **Back to your project** brings yours back |
| **Compare** | puts the two side by side: CROPS, the expiry date, gas, checks, auditors' lists, tests, and what each one depends on |

![Two projects side by side](docs/screenshots/compare.png)

It works with every public project that has the folder `forkproof/`, [as described below](#put-your-project-on-github). What you see
is that project's own review of itself. The app shows it, never runs it, and does not check it.

The app also says **which version of Forkproof made that review**. A review made with an older version is shown as it is, and
a page that came later says that it came later. A review made with a newer version is shown as far as your version knows it,
with the command that updates yours.

## How to add things

Most things need no command: **save the file, and it is in the app.** For the rest, tell your AI, or do it by hand. Everything is a
plain text file in your project.

| I want to add ... | Tell your AI | Or by hand |
| --- | --- | --- |
| **a contract or a function** | "Add a function that ..., with its tests, its gas and its upgrades." | save the file. It appears on every page |
| **a test** | "Write the next missing test." | [a name, a sentence, a check](#add-a-test) |
| **a proof** | "Is there a rule here worth proving for every value? Then prove it." | [a check, or a model](#add-a-proof) |
| **the reason why a marked place is right** | "This place is right because ... Check it, and write it down." | `npx forkproof review --answer`, which `--left` prints ready to use |
| **a price feed, a bot, a key** | "Our contracts also need ..." | [`.forkproof/dependencies.json`](#add-something-your-app-needs-from-outside) |
| **the name of a protocol you build on** | "Find out which protocols we depend on, and name them." | [the same file](#add-something-your-app-needs-from-outside) |
| **the tests Forkproof can write by itself** | "Write the tests that need nobody's answer." | [`absent`, `repository` and `arguments`](#add-the-tests-that-write-themselves) |
| **the auditors' lists** | "Start the auditors' lists and answer them." | [`npx forkproof auditors --start`](#add-the-auditors-lists) |
| **an answer to an upgrade** | "Answer the changes of the next upgrade." | [`.forkproof/ties.json`](#add-an-answer-to-an-upgrade) |
| **the price of a function** | "Measure the gas of ..." | [a gas test](#add-a-gas-figure) |
| **a planted bug** | "Plant bugs and tell me which ones no test noticed." | [`npx forkproof mutate --propose`](#add-planted-bugs) |
| **a problem you found** | "Record this as a finding, with its two tests." | [`audit/FINDINGS.md`](#add-a-finding-or-a-reason) |
| **the reason of a design choice** | "Write down why we did it this way." | [`audit/WHY.md`](#add-a-finding-or-a-reason) |
| **a document of your own** | | any `.md` file that git does not ignore shows on **Documents** |
| **another project, to compare** | "Compare us with github.com/..." | the button **Compare** |

#### Add a test

A test has a name with an id, one sentence that says what it promises, and at least one check:

```solidity
/// @notice BTK4: a withdrawal of more than the balance is refused, and nothing moves.
function test_BTK4_moreThanTheBalanceIsRefused() public {
    vm.expectRevert(NoFunds.selector);
    bank.take(balance + 1);
}
```

`npx forkproof plan --next` proposes the id and the next test that is missing, and names the file it goes into: the one of yours
that already tests that function, or a new one beside your other tests, named the way you name them.
`npx forkproof list-tests` writes the list of all of them into `audit/TESTS-LIST.md`.

<details>
<summary><b>What a good test looks like, in five lines</b></summary>
<br>

1. It promises **one thing**, and its sentence says which.
2. It checks **numbers**, not only that the call went through.
3. It has a **control**: the same call in a case that works, so that the test cannot pass for the wrong reason.
4. It expects a **named error**, never just "some failure".
5. It would **fail** if somebody planted the bug it is about.

The rules, with an example for each: [`rules.md`](skills/forkproof/references/testing/rules.md) and
[`templates.md`](skills/forkproof/references/testing/templates.md).

</details>

#### Add something your app needs from outside

The app sees the contracts you call. It cannot see who presses a step, or who holds a key. Write that into
`.forkproof/dependencies.json`, and it appears on **CROPS**:

```json
{
  "dependencies": [
    {
      "kind": "press",
      "name": "Somebody who closes auctions",
      "what": "Calls `close` when an auction is over.",
      "stops": "Auctions stay open until somebody calls it.",
      "power": "It chooses the second. It cannot change the winner.",
      "harden": "Anyone may call `close`.",
      "operator": "Anyone",
      "used": ["Auction.close"]
    }
  ],
  "projects": [
    {
      "name": "Uniswap v4",
      "source": "https://github.com/Uniswap/v4-core",
      "contracts": ["IPoolManager"],
      "why": "The same interface is in that repository, in src/interfaces/IPoolManager.sol.",
      "by": "Claude"
    }
  ]
}
```

There are 15 kinds of things to need, among them `oracle`, `role`, `press`, `automation`, `bridge` and `signature`.
[The list explains each one](skills/forkproof/references/design/onchain-offchain.md), and how to design it out.

`projects` holds the protocols you build on. When the library in your folder proves which one it is, the app names it by
itself. Your AI finds out the others, and searches online for the project's own repository. An address nobody could
confirm stays empty, with the reason.

#### Add the tests that write themselves

```bash
npx forkproof absent --write      # one test for each part your app does not have: no price feed, no loan, no vote, no proxy ...
npx forkproof arguments --write   # two arguments of the same type exchanged, and both ends of every setting
npx forkproof repository          # your documents and settings, compared with the build
```

Each command reads your build and writes one test file beside your own tests. Such a test is red on the day its sentence stops
being true: somebody adds a loan, a setting takes a number it refused before, a new function is missing on your security page.
The rows of the auditors' lists that these tests hold then count as held by a test, and nobody has to answer them. They need Foundry.

#### Add the auditors' lists

```bash
npx forkproof auditors --start                # all twelve, and Forkproof's own sweep
npx forkproof auditors --start sweep,cyf,tob  # or only some
npx forkproof auditors --next                 # the next questions, with what to try for each
```

That writes `.forkproof/SWEEP.md` and one file for each firm into `.forkproof/firms/`. Questions that your code answers by itself are
left out: with no trace of a signature in the code, a question about signatures does not apply. The app shows them with their
proof, and a question comes back on the day your code gets what it is about. A row is a question, and you or your AI fill its
three empty cells:

| Verdict | When | It must name |
| --- | --- | --- |
| `ALREADY SAFE` | a test holds it already | the test |
| `NEW COVERAGE` | it holds, and you just wrote the test that says so | the test |
| `READ` | no test can say all of it | what was read, and what it showed |
| `BY DESIGN` | it does not hold, on purpose | the reason in `audit/WHY.md` |
| `N/A` | your app has no such thing | why, or the test that proves it |
| `OPEN FINDING` | it is a problem | the finding in `audit/FINDINGS.md` |

Name a test beside any verdict, when there is one: a row that names a test counts as held by it. `npx forkproof auditors --check`
refuses an answer that does not stand, such as a test that does not exist. A row you leave empty
stays "no answer yet", and the app shows it.

#### Add an answer to an upgrade

`npx forkproof forks` lists the changes of Ethereum that touch your code and have no answer. An answer goes into
`.forkproof/ties.json`: the test that shows it, or a note that says why it changes nothing here.

```json
{
  "rows": {
    "Glamsterdam|8038": {
      "tests": ["VR1", "VG12"],
      "note": "Dearer storage makes calls dearer and breaks none: no source reads the gas that is left."
    }
  }
}
```

#### Add a gas figure

A gas test measures one call and prints one line. The meter is in the test kit:

```solidity
/// forge-config: default.isolate = true
/// @notice BG1: what a withdrawal costs.
function test_BG1_withdrawal() public {
    (GasMeter.Gauge memory g,) = GasMeter.measure(alice, address(bank), 0, abi.encodeCall(Bank.take, (100)));
    emit log_string(GasMeter.line("BG1", "take, part of the balance", g));
    assertTrue(g.ok, "BG1: the call landed");
}
```

`npx forkproof gas` runs them and writes the table, and the function appears on **Gas**. Later, `npx forkproof gas --diff` names every
call that became more expensive.

#### Add planted bugs

```bash
npx forkproof mutate --propose   # reads your contracts, and writes a list of up to 60 small bugs
npx forkproof mutate             # plants each one in a copy, and runs your tests on it
```

A bug that no test notices is called a survivor. For each one, write the test that is missing, or write why the change makes no
difference. Your own files are never changed. You can add bugs of your own to `audit/mutants.json`: the best ones need to know
what your app is for.

#### Add a proof

A proof is worth its cost for a small piece of code whose rule must hold for every number or for every caller: rounding, a permission, an
id that must never repeat. There are two kinds, and Forkproof reads both where you keep them:

- **A check of the code.** It looks like a test, its name starts with `check_`, and Halmos tries every input at once. It stands beside your other
  tests.
- **A model.** Somebody writes the arithmetic of the contract again in a language such as Lean and proves the rule there. It has a folder of
  its own, `formal/` when you have none. Two ties hold it to your contract: a test that compares their answers, and a pin that says when the function
  changed.

```bash
npx forkproof proofs                                             # what is proved, and what is not
npx forkproof proofs --run halmos                                # run one tool, and record what it said
npx forkproof proofs --pin formal/Shares.lean Vault.deposit --by Ada   # "I compared these two today"
```

Your own command and documents go into the settings, under `formal`. [`proofs.md`](skills/forkproof/references/testing/proofs.md) goes
through one proof of each kind from start to finish, with its real output.

#### Add a finding, or a reason

- **A finding** goes into `audit/FINDINGS.md` with two tests: one proves the problem, one will prove that it is gone. While a
  finding is open, the review cannot be published.
- **A reason** goes into `audit/WHY.md`: what the code does, and what goes wrong without it. An auditor who reads it does not
  report your choice as a bug.

[`filled-documents.md`](skills/forkproof/references/working/filled-documents.md) shows both, filled in.

#### Keep the documents you already have

Your project had an audit folder, a list of findings or a list of tests before Forkproof came? Keep them. Say where they are,
with `npx forkproof places --use security=docs/SECURITY-AUDIT.md` or in `.forkproof/config.json`, and Forkproof reads them there:

```json
{
  "documents": { "security": "docs/SECURITY-AUDIT.md", "findings": "docs/ISSUES.md" },
  "ids": { "finding": "BUG" }
}
```

| You have | You write |
| --- | --- |
| audit documents under other names or in another folder | `documents`, one line for each. When you move one later, `npx forkproof places --follow` writes its new place |
| contracts or tests in folders your toolchain does not name | `src` and `test`: one folder, or a list |
| finding ids like `BUG-12` | `ids.finding` |
| tests with names of your own | nothing: the set-up sees it and writes `ids.test`, and no test is asked for an id |
| your own file about Ethereum's coming changes, with the tests of each | `registry` |
| proofs with a command and documents of your own | `formal`: `check` for the command, `assumptions` for the document that says what they suppose, `pins` for the file that ties them to the code |
| a script that already decides which test holds which comment | `generator` in `audit/claims.json` |
| a list of tests with a part written by hand | two comment lines around that part |
| a log of your gas tests in another file, with lines of another shape | `gasLedger`: the file, the word that opens a row, the names of its numbers |

`check_docs.py` then tells you what is still different, one line each.
[`own-documents.md`](skills/forkproof/references/working/own-documents.md) has every setting.

## What it checks without being asked

| When | What happens |
| --- | --- |
| **You save a file** | The open app starts reading the project again within two seconds: checks, CROPS, upgrades, tests, documents. While your code does not compile it keeps the last whole review, and shows the error with its file and line. |
| **A change is finished** | Your AI runs `.forkproof/check.sh` before it says "done". The setup writes that rule into your project. |
| **You push to GitHub** | GitHub runs the same command, once you have added the workflow. |
| **You prepare a release** | The same again, with long random runs, and with bugs planted in a copy to see whether the tests notice. |

**What it never does by itself:** change a contract when you asked for tests or an audit, write over a file of yours,
deploy, commit, push or publish.

<details>
<summary><b>What <code>.forkproof/check.sh</code> goes through</b></summary>
<br>

Once the build passes, it goes on to the end and then names every step that failed.

1. **Build:** a clean build.
2. **Tests:** the whole suite. A project without a test fails.
3. **Size:** every contract, against the limit of the chain.
4. **Dead code:** code that nothing uses.
5. **Test list:** the written list, against the tests that exist.
6. **Gas:** the gas table, against the code it was measured on.
7. **Upgrades:** the tests you named as answers must exist. For a release, every scheduled change that touches your code
   needs an answer.
8. **Documents:** every function, test and finding they name must exist, and so must every test an auditors' list names. The same step looks at the
   map of your repository, and at every function a proof was written from: when one changed, somebody has to read the proof again.
9. **Security checks:** a broken rule with no written answer fails.

`bash .forkproof/check.sh --release` adds the long random runs, the tests written for the firms' lists when they stand on a profile of their
own, and the planted bugs.

</details>

<details>
<summary><b>What the 56 security checks look for</b></summary>
<br>

They read your code the way the compiler reads it, not as text. 12 of them mark a broken rule, 38 ask a question that
somebody has to answer, and 6 are notes.

| Subject | For example |
| --- | --- |
| Gas, and calls that fail | code that depends on how much gas is left; a failed call that nobody notices |
| Who is calling, signatures, time | a setup function anyone can call; an owner who can take money out; a written limit that no code applies; `tx.origin` |
| Storage and deployment | `selfdestruct`; running the code of an address that can change; a compiler version with a known bug |
| Tokens and value | a transfer whose answer is ignored; a deposit booked without measuring what arrived |
| Prices from outside | a price used without reading how old it is; a pool's price read in the same call that uses it |
| Math and rounding | a multiplication that can overflow; a division too early; a share that changes before what it earned is paid |
| Steps anyone can block | a loop over a list that strangers can make longer; a payment to an address that can refuse it |
| Calling back in | storage written after a call to the outside; a function without the lock that the others carry |
| Code that can be reviewed | a function with no description; a change that announces nothing |

</details>

## The tests

It makes a **test plan from your own functions**: what each one owes, what is covered and what is missing. Your AI writes
the next test on the list until none is owed.

**Why you can trust the result:**

- **One test, one promise.** Each test says in one sentence what it protects, so you can read the list without reading code.
- **A test must be able to fail.** Bugs are planted in a copy of your code. A bug that no test notices shows a test that is
  missing.
- **Testing never fixes.** A failing test becomes a finding, with its proof. The contract changes when you decide it.

**What the test kit brings:**

- **11 tokens.** One is ordinary. The other ten do what real tokens do and contracts do not expect: keep a fee, return
  nothing, change balances, block an address, pause.
- **Callers and price feeds that misbehave:** callers that call back or refuse a payment, and feeds that are old, zero or
  silent.
- **A gas meter** that uses the rules of the next upgrade and says why a call is expensive.
- **A watch on storage:** a test fails when a call changes anything it should not touch.

### How good are the results?

We measured it, on three projects:

| The trial | What happened |
| --- | --- |
| **A blind audit.** A small contract with 12 weaknesses planted on purpose, given to an AI that used Forkproof. Nobody told it what was wrong, or how many there were. | It proved **11 with a test each**, and wrote the twelfth down as a design choice for the developer to confirm. No false alarm. It left 72 new tests behind. |
| **The example in this repository.** 172 bugs planted, one at a time. | Its tests caught **170**. The other 2 change nothing that anyone can observe. |
| **A staking app built from zero with the skill.** 104 bugs planted. | Its tests caught **92**. 6 change nothing, and 6 showed a test that was missing, which is what the planting is for. |

> [!NOTE]
> These are three small projects, not a promise about yours. In the blind audit the AI saw most of the problems by reading
> the code, so the trial does not show that the automatic checks find them alone. It showed the opposite for some of them:
> five of the 56 checks exist because of what that trial taught us.

<details>
<summary><b>The 15 steps of the framework</b></summary>
<br>

Each step has a command that says when it is done. The full guide is
[`framework.md`](skills/forkproof/references/testing/framework.md).

| Step | What it adds |
| --- | --- |
| 0 | The build that ships: the tests use the same compiler settings as the deployment |
| 1 | The world: the app deployed as it will be, with named people using it |
| 2 | The first tests: one for each promise of every function people can call |
| 3 | An id, a name and a sentence for every test, and the generated list |
| 4 | Tokens and callers that misbehave, aimed at everything that moves value |
| 5 | Random inputs (fuzz tests), each with a control that shows the test can fail |
| 6 | Results checked against arithmetic the contract did not write |
| 7 | Invariants: what must hold after any series of calls |
| 8 | Gas and contract sizes, measured by the engine |
| 9 | A test or a written answer for each coming change that touches the code |
| 10 | Tests against the live chain, when the app uses deployed tokens or protocols |
| 11 | Planted bugs, to see the tests notice them |
| 12 | Findings: one test that proves the bug, one that guarantees it is gone |
| 13 | The one command that runs it all, and the long runs |
| 14 | Optional: proofs that hold for every value, for the few rules worth it |

</details>

## The audit

Say this to your AI:

> Audit this. Do not change the contracts.

It does not "look for bugs" and stop when it finds some. It works through this, in order:

1. **What does the app promise, and to whom?** Without that, nobody can say what a bug is.
2. **Every way in:** each function people can call, who may call it, and what it can move.
3. **The sweep:** 326 kinds of bugs, one by one. Each gets an answer in writing.
4. **The questions of twelve audit firms:** 1,062 of them, answered in the same way.
5. **Planted bugs:** would your tests notice a mistake?
6. **Findings:** each problem with a test that proves it, how bad it is, and ways to fix it. You choose the fix.

### The twelve firms

| Firm | Questions | Firm | Questions |
| --- | ---: | --- | ---: |
| [Trail of Bits](https://github.com/trailofbits/skills) | 110 | [QuillShield](https://github.com/quillai-network/quillshield_skills) | 76 |
| [OpenZeppelin](https://github.com/OpenZeppelin/openzeppelin-skills) | 43 | [Zealynx Krait](https://github.com/ZealynxSecurity/krait) | 176 |
| [Cyfrin](https://github.com/Cyfrin/audit-checklist) | 189 | [CD Security](https://github.com/CDSecurity/cdsecurity-skills) | 49 |
| [Pashov Audit Group](https://github.com/pashov/skills) | 126 | [Panther](https://github.com/pantheraudits/move-auditor) | 80 |
| [SlowMist](https://github.com/slowmist) | 61 | [Auditmos](https://github.com/auditmos/skills) | 86 |
| [Hexens](https://github.com/Hexens/glider-skills) | 20 | [Decurity](https://github.com/Decurity/audit-checklists) | 46 |

Each question is written in our own words, with a link to the firm's file and the version it came from. `npx forkproof auditors
--newer` says when a firm changed its files since.

> [!IMPORTANT]
> **None of these firms saw, reviewed or endorsed Forkproof or your project.** They publish their questions for everybody.
> The answers are yours. Forkproof does not replace an audit: it gets you ready for one.

### Ready for an auditor

Before auditors can find a mistake, they have to find out what the project is meant to do. That is what these documents
tell them, so their time goes into looking for bugs.

| An auditor asks | Your project answers in the folder `audit/` |
| --- | --- |
| What do you promise, and who may do what? | `SECURITY.md`: each promise, with the tests that hold it |
| How does it work, and where is the money? | `ARCHITECTURE.md` |
| Why is it built this way? | `WHY.md`: each choice, and what goes wrong without it |
| What do you depend on? | `DEPENDENCIES.md` |
| What did you try already? | `ATTACK-MAP.md` and `TESTS-LIST.md`, and in `.forkproof/` the file `SWEEP.md` and the folder `firms/` |
| Would your tests notice a bug? | `MUTATION.md`: the bugs planted, and the test that caught each |
| Do your comments tell the truth? | `CLAIMS-MAP.md`: each promise in a comment, and its test |
| What does it cost? | `GAS-COSTS.md` |
| Will it survive the next upgrades? | `FORK-EXPOSURE.md` |
| What did you find, and is it fixed? | `FINDINGS.md`: two tests for each finding |

Some of them are generated from the code. The others start from it, and a part that is not written yet says "not
answered yet". Your AI fills it in from the code, and asks you in the chat for what no file says.
`npx forkproof add --auditors` also writes the page an auditor reads first.

## Put your project on GitHub

**Your repository keeps its own order.** The standard adds one folder to it, `forkproof/`, at the top of your public
repository. It holds the review of your project as a small website. With it, anybody can open your project in their own app,
compare it with theirs, or read it in a browser.

Say this to your AI:

> Prepare my repository by the Forkproof standard.

It does the work and asks before each commit. You look at the result, and you decide when it is public. Your repository
then looks like this. Only the names are examples: your contracts, tests and documents stay in the folders you chose.

```text
your-app/
├── README.md               what your app is, with a link to its review
├── LICENSE
├── src/                    your contracts, where you keep them
├── test/                   your tests, where you keep them
├── audit/                  your audit documents, in this folder or in one of yours
├── AGENTS.md, GEMINI.md    the rules for any AI
├── .github/workflows/      GitHub runs the checks, and publishes the review
├── .forkproof/             Forkproof's own files: settings, map, answers, and the one command that checks everything
└── forkproof/              THE STANDARD: your review, as a website. It names your files and copies none of them
```

> [!IMPORTANT]
> The folder `forkproof/` holds no copy of your code, tests or documents: its pages read them where your repository keeps
> them. It holds what the review says about them, so push it when the code may be public.

The review carries its date and its commit, and says that it is your own review and not an independent audit. After a change
of the code, make it again: `.forkproof/check.sh` tells you when it is older than the code.

<details>
<summary><b>The same by hand, step by step</b></summary>
<br>

Run these in the folder of your project.

1. **Set the project up**, with the workflow for GitHub and the page for auditors:

   ```bash
   npx forkproof add --ci --auditors --no-app
   ```

2. **Put the link of the review in your README now**, because the review includes your README. The link works after step 6:

   ```markdown
   [Forkproof review](https://<you>.github.io/<your repository>/)
   ```

3. **Finish what is open, then commit the code.** `bash .forkproof/check.sh` ends with `the gate is green`, and
   `npx forkproof check-docs --strict` prints `every file in step`. The review names the commit it was made from, so the code is
   committed first.
4. **Make the review, and look at it.** The second command prints an address of your own computer to open:

   ```bash
   npx forkproof website --workflow
   npx forkproof website --look
   ```

   A double click on `forkproof/index.html` opens the pages too; they then read the code from GitHub.

   It refuses, and says why, while the contracts do not compile, a finding is open, a broken rule has no answer, a run of a
   proof found a counterexample, or a file that git ignores would become public.
5. **Commit the folder, and push.** Leave out only what `.gitignore` names.
6. **Switch the website on, once.** In the repository's Settings, under Pages, choose the source "GitHub Actions". GitHub can
   show the Pages of a private repository to everybody. Two more settings are worth it: a rule that requires the check
   `gate` before a merge, and private vulnerability reporting, so that a bug can be told to you alone.

**Is it right?** `npx forkproof public` asks, as a visitor with no account, whether your repository can be read and whether
every source file is in it. `npx forkproof website --check` says whether the review is in step with the code, and
**Import a project** in the app, with your own link, shows your own review.

[`website.md`](skills/forkproof/references/working/website.md) describes every file of the folder, for people who want to
write a program that reads it.

</details>

## Ethereum's upgrades, in plain words

Forkproof reads Ethereum's plans for you, and checks your code against them. This is what they come down to:

| Upgrade | How sure is it? | What it does to a contract that is already deployed |
| --- | --- | --- |
| **Today** | live | An account of a person can hold code, so old ways of asking "is this a person?" prove nothing. |
| **Glamsterdam** | scheduled for 26 January 2027 | Storing something new gets a price of its own, and storage prices change. Code with fixed amounts of gas can break. Contracts may be larger. |
| **Hegotá** | partly scheduled | Accounts can sign with keys that resist a quantum computer. For accounts with code, a kind of signature that contracts rely on today stops working. |
| **Izar** | its main part is scheduled | Ethereum's own consensus starts to resist quantum computers. Your contract sees nothing of it. Bridges do. |
| **After that** | candidates and research | A new way of storing data, less time between blocks, separate prices for each kind of work. Time counted in blocks and old proofs of data break. |

**PQAI** means "post-quantum and post-AI security", in the words of the
[Ethereum Foundation](https://blog.ethereum.org/2026/12/08/pqai-2): cryptography that holds against a quantum computer, and
against mathematics found with AI. **Lean Ethereum** is the name of the work that leads there.

The registry was checked on 2026-12-22. Where the sources disagree about a date,
[both readings are given](skills/forkproof/references/forks/disagreements.md), and
[every source is listed](skills/forkproof/references/forks/sources.md).

## The knowledge inside

You do not have to read any of it. Your AI opens the part it needs, tells you what it means for your app, and brings you the
choices with what each one costs.

- **DeFi:** 276 design lessons, each with what goes wrong without it: custody, payouts, prices, rewards, wrappers,
  cross-chain money, contracts nobody can change. And 15 kinds of things an app can depend on, with a way to design each
  one out.
- **Ethereum's roadmap:** 187 changes, how sure each one is, what a contract sees of it and how to test it.
- **Solidity:** one set of conventions for errors, rounding, transfers and storage, and the known traps of the compiler.
- **Gas:** all figures use Glamsterdam's rules. The token transfer, the swap and the sale were measured on their
  [real contracts](skills/forkproof/assets/landmarks/README.md).
- **Auditing:** a full method, 326 kinds of bugs in 19 subjects, the lists of twelve firms, how to judge how bad a bug is, and a
  filter for false alarms.

## Keep it up to date

Ethereum's plans move, so Forkproof moves too. Say this to your AI:

> Update forkproof and tell me what changed.

It tells you in plain words what is new and what it means for your app, and asks before it replaces anything. By hand:

```bash
npx forkproof@latest update            # what changed since your version
npx forkproof@latest update --apply    # bring it to the newest version
```

### Which version is your project on?

An update renews Forkproof on your computer. Your project was written with the version you had before, and it keeps working:
every version reads the files of the versions before it, where they are and as they are. To see what a newer version asks of
your project, in its folder:

```bash
npx forkproof version            # the version on this computer, the version of the project, and what to do once
npx forkproof version --stamp    # when that is done: the project now says the new version
```

| It says | What it means | What you do |
| --- | --- | --- |
| the same version twice | the project is in step | nothing |
| the project is on an older one | nothing is lost, and a few things are to do once | the steps it lists, each with its command, then `--stamp` |
| the project is on a newer one | somebody else worked on it with a newer Forkproof | `npx forkproof@latest update --apply` |

![The page Versions, for a project written with an older version](docs/screenshots/versions.png)

The app shows the two versions at the top of every page, and the page **Versions** lists the same steps with a button that
copies each command. The project's version is one small file, `.forkproof/version.json`. A project from before that file
existed was written with 1.0.0.

<details>
<summary><b>What an update touches, and what it leaves alone</b></summary>
<br>

- **Your own changes stay.** It names the files you changed and leaves them to you. A copy it replaces is moved to a
  temporary folder, not deleted.
- **It renews the copies you installed as well.** Add `--project your-app`, and it also renews the rules and the test kit in
  your app.
- **It sends nothing about you or your code.** It only downloads this repository. [`CHANGELOG.md`](CHANGELOG.md) lists every
  version.
- **As a Claude Code plugin:** `claude plugin marketplace update eth-pqai-forkproof-skill`, then
  `claude plugin update forkproof@eth-pqai-forkproof-skill`.

</details>

## Other ways to install it

`npx forkproof add` is the short way. These are the others.

<details>
<summary><b>Only the skill, for every project on your computer</b></summary>
<br>

This copies it to where your AI looks for it, and never writes over a copy that is there:

```bash
npx forkproof install
```

</details>

<details>
<summary><b>Without Node, with git</b></summary>
<br>

Download it once, then send your AI one message in the folder of your app.

```bash
git clone https://github.com/glue-finance/eth-pqai-forkproof-skill ~/eth-pqai-forkproof-skill
```

> Read ~/eth-pqai-forkproof-skill/START-HERE.md and follow it. I want to build ...

To install it by hand from that download:

```bash
# Codex, Cursor, GitHub Copilot, Gemini CLI
mkdir -p ~/.agents/skills
cp -R ~/eth-pqai-forkproof-skill/skills/forkproof ~/.agents/skills/

# Claude Code
mkdir -p ~/.claude/skills
cp -R ~/eth-pqai-forkproof-skill/skills/forkproof ~/.claude/skills/
```

</details>

<details>
<summary><b>With your AI's own installer</b></summary>
<br>

| Your AI | The command |
| --- | --- |
| Claude Code, typed inside it | `/plugin marketplace add glue-finance/eth-pqai-forkproof-skill`, then `/plugin install forkproof@eth-pqai-forkproof-skill`. Its name is then `/forkproof:forkproof` |
| Codex, in a terminal | `codex plugin marketplace add glue-finance/eth-pqai-forkproof-skill`, then install Forkproof from the list of plugins |
| Gemini CLI, in a terminal | `gemini extensions install https://github.com/glue-finance/eth-pqai-forkproof-skill` |
| Many others, with [skills.sh](https://skills.sh) | `npx skills add glue-finance/eth-pqai-forkproof-skill` |

</details>

<details>
<summary><b>How to call it by name</b></summary>
<br>

An AI may skip a skill for a short question. The name leaves no doubt:

| Your AI | How you call it |
| --- | --- |
| **Claude Code**, **GitHub Copilot** | `/forkproof` |
| **Codex** | `$forkproof` |
| **Cursor** | type `/` and pick `forkproof` |
| **Gemini CLI** | write "use the forkproof skill", and say yes when Gemini asks to activate it |

If your AI was already open and does not see it, close it and open it again.

</details>

<details>
<summary><b>Inside your own program</b></summary>
<br>

If you build an agent or a tool for developers, add the package with `npm install forkproof`, and it tells you where the files
are. Importing it runs nothing:

```js
import { skill, startHere, version } from "forkproof";

skill      // the folder of the skill, the one that holds SKILL.md. Give it to your agent
startHere  // the page any AI reads first
version    // for example "1.0.0"
```

</details>

<details>
<summary><b>In a chat on a website (ChatGPT, Claude, Gemini)</b></summary>
<br>

A chat that cannot open your files can still use the knowledge. It cannot compile or test, and it should say so.

1. Attach [`START-HERE.md`](START-HERE.md) and [`SKILL.md`](skills/forkproof/SKILL.md), and write what you want.
2. It names the page it needs next. Attach that one too.
3. For contracts you already have, attach the contracts and the report that this command writes:

   ```bash
   npx forkproof review --report > report.md
   ```

Claude's website also takes the whole skill: make a ZIP of the folder `skills/forkproof` of this repository, then
[upload it as a skill](https://support.claude.com/en/articles/12512180-use-skills-in-claude).

</details>

## Every command

Your AI runs these for you. In the folder of your project, `npx forkproof help` lists them too.

| Command | What it does |
| --- | --- |
| `npx forkproof add` | adds Forkproof to the project: it shows every file, asks, and opens the app |
| `npx forkproof review` | opens the app and writes nothing into the project. `--report` prints it as text, `--json` as data, `--left` what your AI still has to read |
| `npx forkproof places` | where your contracts, each kind of test and your documents are, and where a new one goes. It moves nothing. `--names own` keeps the names of your tests |
| `npx forkproof plan --next` | names the next step of the tests, and the tests still missing, each with the file it goes into |
| `npx forkproof run-tests` | runs your tests with forge and keeps what they really did: the test plan then says which line was seen in a run. `--plan` runs no test and says which would run |
| `npx forkproof proofs` | what is proved about your contracts, and what each proof leaves out. `--run` runs the tools you have, `--check` says which proof is older than your code |
| `npx forkproof auditors` | the sweep and the firms' lists: `--start` writes them, `--next` shows the next questions, `--no-test` the answers no test holds, `--check` finds answers that do not stand |
| `npx forkproof absent` | the parts your app does not have. `--write` writes the test that holds each |
| `npx forkproof arguments` | calls in which two arguments of one type can be exchanged, and the lowest and highest value of each setting. `--write` writes the test that tries them |
| `npx forkproof repository` | writes the tests that compare your documents and settings with the build. `--dry-run` shows the questions first |
| `npx forkproof mutate` | plants bugs in a copy, and says which test noticed. `--propose` writes the first list, `--fix` takes out the bugs whose code is gone |
| `npx forkproof forks` | the coming changes that touch the code and have no answer, and the expiry date |
| `npx forkproof gas` | measures the gas. `--diff` names every call that became more expensive |

<details>
<summary><b>The rest of them</b></summary>
<br>

| Command | What it does |
| --- | --- |
| `npx forkproof install` | copies the skill to where your AI looks for it, for every project |
| `npx forkproof init` | only the files of the project, without the skill and the app. `--dry-run` shows them and writes nothing |
| `npx forkproof list-tests` | writes the list of all tests, each with its promise |
| `npx forkproof sizes` | contract sizes, against the limits |
| `npx forkproof check-docs` | documents that no longer match the code |
| `npx forkproof claims` | the promises in your comments, and the test that holds each |
| `npx forkproof dead-code` | code that nothing uses |
| `npx forkproof website --workflow` | writes the review as a website, in the folder `forkproof/`, with no copy of your files |
| `npx forkproof website --look` | shows the review on this computer as a visitor will see it |
| `npx forkproof public` | can anybody read your repository, and is all the code in it? It says which address it asks, and sends nothing else |
| `npx forkproof deployed ...` | after a deployment: is the code on the chain the code you tested? |
| `npx forkproof update` | is there a newer version, and what changed? |
| `npx forkproof version` | which version your project was written with, and what to do once to bring it to yours. `--stamp` writes it |
| `npx forkproof selftest` | does Forkproof work on this computer? |

Each one is a Python script in [`skills/forkproof/scripts/`](skills/forkproof/scripts/), and runs without Node as well:
`python3 <the skill>/scripts/review.py your-app`. `--help` after any command says more about it.

</details>

### Try the example

[`examples/vault/`](examples/vault/) is a small vault that went through everything on this page. It contains one of each thing a
real app depends on: a token, a price feed, a yield source, an owner, a step anyone may press, a signature.

```bash
git clone https://github.com/glue-finance/eth-pqai-forkproof-skill ~/eth-pqai-forkproof-skill
cd ~/eth-pqai-forkproof-skill/examples/vault
forge install --no-git foundry-rs/forge-std                  # the example's tests need it
forge test
npx forkproof review                                         # the app, on the example
```

Nothing of the example goes into your project. You can delete the folder `examples/` whenever you like.

## Questions

<details>
<summary><b>Does it replace an audit?</b></summary>
<br>

No. It gets your code, tests and documents ready for one. People who did not write the code find other things.

</details>

<details>
<summary><b>If every page is green, is my code safe?</b></summary>
<br>

Then everything this skill can look at was looked at: the checks, the tests, the planted bugs, the lists of the audit
firms and the coming upgrades, with no finding open. The app says so, and calls security good. It is not a proof that no
bug exists: no tool and no audit gives that.

</details>

<details>
<summary><b>Do I need formal verification?</b></summary>
<br>

Most projects do not. Tests with random values and invariants find more for the same work. A proof is worth it for a few small rules where one
missed case loses money. When you have some, the page **Proofs** says exactly what they cover, and Forkproof never calls a whole app
"formally verified": only statements are proved.

</details>

<details>
<summary><b>Is it about my website too?</b></summary>
<br>

No. Forkproof reads your smart contracts. It takes nothing for granted about a website, a server or a deployment, and
asks you nothing about them.

</details>

<details>
<summary><b>Can I tell it to mark a problem as fine?</b></summary>
<br>

You can decide not to fix it. Your AI will not write that the problem is not there: people put money in because of what
that page says. The problem stays in your list of findings as accepted, with how bad it is and with your reason in your
own words, and a published review shows it.

If you think the finding is wrong, say why. Your AI checks what you say in the code. When you are right, the finding is
closed, with the fact that closed it.

</details>

<details>
<summary><b>Will it change my contracts?</b></summary>
<br>

Only when you ask for it. Ask for tests or an audit, and the contracts stay as they are.

</details>

<details>
<summary><b>Do I have to use its folders?</b></summary>
<br>

No. Your contracts, your tests and your documents stay where they are, and new ones go beside them. Only what belongs to
Forkproof alone has a fixed place: the folder `.forkproof/`, and the folder `forkproof/` when you publish your review. The names
on this page (`test/`, `audit/`) are what a project gets that has nothing yet.

</details>

<details>
<summary><b>Does my code leave my computer?</b></summary>
<br>

The app and the tools send it nowhere. The app runs on your computer only, and asks GitHub for a file only when you import a
project. Your AI is a separate matter: it sends what it reads to its own provider, as it does in every project.

</details>

<details>
<summary><b>Does it keep anything outside my project?</b></summary>
<br>

One thing: so that a large project opens at once, the app keeps its last reading of your code in the cache folder of your
account (`~/Library/Caches/forkproof` on a Mac, `~/.cache/forkproof` on Linux, `%LOCALAPPDATA%\forkproof` on Windows). It is
used again only while every file is the same, byte for byte. It is never put in your project, so a repository you download
cannot bring one along. `FORKPROOF_CACHE=off` in front of a command keeps nothing, `FORKPROOF_CACHE=<folder>` names another
place, and you can delete the folder at any time.

</details>

<details>
<summary><b>Which AIs does it work with?</b></summary>
<br>

It is made for any AI that can read files and run commands. By 2026-12-25 it was tried on macOS with Claude Code, and with
the Codex program running an open model. For Cursor, GitHub Copilot and Gemini CLI the instructions come from their
documentation, and it has not been run there yet. The same goes for Linux, for Windows (use WSL) and for the two GitHub
workflows.

</details>

<details>
<summary><b>Which projects can it read?</b></summary>
<br>

Solidity, with Foundry, with Hardhat or as a plain folder, in the folders you chose. The tests can be in Solidity, JavaScript,
TypeScript or Python. The test kit and the gas meter need Foundry. It does not read contracts written in Vyper.

</details>

<details>
<summary><b>Why are the gas figures different from what I pay today?</b></summary>
<br>

They use the rules that start on 26 January 2027. Until that day Ethereum charges the older prices. The figures for later
upgrades come from proposals, and can still move.

</details>

<details>
<summary><b>The app does not open, or shows the wrong project</b></summary>
<br>

- **It says that it may not open a port:** your AI runs its commands in a closed box. Run `npx forkproof review` yourself in a
  terminal.
- **It shows the example:** run the command again in the folder that holds your `foundry.toml`. Your project takes its place.
- **It reads for a long time:** the page shows which of its five steps runs, and for how long. A project with thousands of
  tests takes about a minute the first time. After that the last review opens at once.
- **Another project is open already:** yours opens beside it, at the next free address. The terminal prints which one.
- **"The contracts do not compile":** the page shows what the compiler said, with the file and the line, and keeps the last
  review that was read whole under it. Fix it and save, and the page reads it again.
- **Anything else:** `npx forkproof selftest` says what is missing on your computer.

</details>

<details>
<summary><b>How do I compare two projects fairly?</b></summary>
<br>

With care. Both reviews were written by their own authors. Two of them side by side do not say which project is safer.

</details>

<details>
<summary><b>What is out of scope?</b></summary>
<br>

Things built to rob or to block their own users, such as a token written to steal from the people who choose it, or to make
its own calls fail. An input that makes somebody else lose money, or stops a call about another token, is in scope.

</details>

### Words you will meet

| Word | What it means here |
| --- | --- |
| **Fork** | an upgrade of Ethereum |
| **Expiry date** | the first upgrade with a change that touches your code and has no answer yet |
| **Ossification** | the day Ethereum stops changing its rules |
| **CROPS** | censorship resistance, open source, privacy, security. The level, 0 to 4, is how many of the four are good, by [ETHBEAT's public criteria](https://ethbeat.org/crops). It is your own preview, not a review by ETHBEAT |
| **Gate** | the one command, `.forkproof/check.sh`, that has to pass before a change is done |
| **Sweep** | going through every known kind of bug, one by one, with a written answer for each |
| **Finding** | a problem somebody found, with a test that proves it |
| **Planted bug** | a small mistake put into a copy of your code on purpose, to see whether a test notices |
| **Invariant** | something that must be true after any series of calls, such as "the vault never owes more than it holds" |
| **Proof** | a statement checked for every value at once, not for the ones a test tried. It covers that statement and nothing else |
| **Model** | the arithmetic of a contract, written again in the language of a proof tool. What is proved there holds for the contract only as far as the two are the same |

## Where the knowledge comes from

- **The design lessons and the working rules** come from building and auditing a DeFi protocol that nobody can change, over
  many rounds of findings and fixes. They are written for any project.
- **The kinds of bugs and the firms' lists** are built from the public checklists of audit firms and researchers, in our own
  words. [The sources are listed here](skills/forkproof/references/audit/bug-classes/ATTRIBUTION.md).
- **The roadmap** comes from the texts of the EIPs (Ethereum's own proposals) and the notes of the core developers' calls.

## Contributing and licence

Something is missing or wrong? [Open an issue](https://github.com/glue-finance/eth-pqai-forkproof-skill/issues), or read
[`CONTRIBUTING.md`](CONTRIBUTING.md): it says how to add a check, a lesson, a firm's list or a change of the roadmap.

MIT, by lalilulel0x and Glue Finance: see [`LICENSE`](LICENSE). The bug-class files and the firms' lists summarise public material
under [its own licences](skills/forkproof/references/audit/bug-classes/ATTRIBUTION.md).
