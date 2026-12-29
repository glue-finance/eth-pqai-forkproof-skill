# What changed

The newest version is at the top. `update.py` prints the lines of every version after the one you have, so each line is
written for the person who uses the skill: what is different for them, and what to do in a project that already uses it.

## 1.5.5 (2026-12-29)

**An answer that a test holds is worth more than a sentence, and Forkproof now writes many of those tests for you.** A test turns
red on the day its answer stops being true. A sentence stays as it is.

**In a project that uses the skill already,** nothing has to move. `version.py` (`npx forkproof version`) lists what is worth doing
once.

**Tests written for you**

- **The parts your app does not have.** `absent.py` (`npx forkproof absent --write`) reads your build and writes one test for each
  part that is not there: no price feed, no loan, no vote, no bridge, no proxy, up to 29 of them. Each is red on the day somebody adds the
  part. The rows of the lists about such a part then count as held by a test, and you write nothing.
- **Two arguments in the wrong order, and both ends of every setting.** `arguments.py` (`npx forkproof arguments --write`) takes the calls
  that work in your own tests, exchanges each two arguments of one type, and writes each setting at its lowest and its highest value
  and one past each. An exchange that lands and leaves something else waits for you: refuse it in the contract, or write one line
  that says why nobody is harmed. What it could not try is skipped with the reason, and never passes.
- **Your documents and your settings.** `repository_tests.py` (`npx forkproof repository`) writes one Solidity file that compares them with the
  build: one compiler, licences, library versions, every contract and entry point on its page, rules that name a real test, no
  test switched off in silence, no key in a deploy script. It finds each document where you keep it, and names what it left out.
  The file brings its own list of what it may read, for its tests alone: never the whole project, a key or a private page. Your
  `foundry.toml` stays as it is.
- **They run your own tests as you do.** What your tests may read, a fixture for instance, can be read there too, and nothing can be written. A
  key, an environment file and a private page are never on that list.
- These files are yours to move. The parts between two lines "yours" are kept when a script writes its file again, and a file you
  changed elsewhere is never written over.

**The auditors' lists**

- **A row keeps every test it names,** whatever its verdict. Before, a test beside `N/A`, `BY DESIGN` or `READ` was dropped, and the
  page said that the row was only read.
- **The counts go by what holds a row:** held by a test, answered by reading, answered by the code alone. The page, `auditors.py`
  and the index of the lists give the same numbers. `auditors.py --no-test` hands out the rows that name no test.
- **A test that is gone is refused beside every verdict.** Before, only two of the six were checked.
- **Rows that no test can hold stand apart:** the ones to answer on the day you deploy, and the ones only a person can answer
  (`auditors.py --later`). They are not counted as work.

**Reading your project**

- **A mistake in a file is shown at once,** with its file and its line. Before, it started a whole build with Foundry that could not
  succeed, and on a large project that took minutes. Such a build now starts only for what one run of the compiler cannot do.
- **The page keeps the last review that was read whole** until your files compile again, and says so.
- **A file that changes while it is read is read again.** Before, a reading of half-changed files could be kept as if it were right.
- **When you save again, or close the app, the running reading stops** with every program it started.
- **A large project is read in about a quarter less time,** and the same files give the same answer to the last byte.
- A library that comes from `node_modules` was read without its text, so the reading of such a project was never kept. It is now.

**What a test may do in a run**

- **A test that gives itself leave to write files is not run.** Foundry lets a test bring its own file permissions in a comment, above every
  setting of a run, so `run_tests.py` could not take that leave away. It now names such a test and leaves it out.
- **A kept result also rests on the files such a comment lets the test read.** Before, only the list in `foundry.toml` counted.

**The record of planted bugs**

- `mutate.py --check` and `check_docs.py` name each bug whose file, function or line is gone, also in a table you keep by hand. Before, such a
  bug still counted as "on today's code".
- `mutate.py --fix` runs no test: it corrects the list and the totals the skill wrote. A total you wrote is named with the right number and
  left to you.

## 1.5.0 (2026-12-29)

**Your repository stays as you organised it.** Up to 1.4.0 Forkproof expected the project to look like its own example: tests
in `test/kit/` and `test/gas/`, a gate in `scripts/`, a published folder with copies of your files. Now it finds where you keep
things and keeps track of it. Your contracts, your tests and your documents stay in their folders, under the names you gave
them. Nothing is moved, nothing is renamed, and nothing exists twice. What is only Forkproof's sits in one folder, `.forkproof/`.

**In a project that uses the skill already,** nothing has to move. `version.py` (`npx forkproof version`) lists what to do
once. What an older version wrote into `scripts/`, `test/roadmap/` and `test/kit/` stays there and is used there.

**Where things are**

- **New page "Repository", and `places.py`** (`npx forkproof places`). They show where the contracts, each kind of test, the
  documents, the scripts and the gate are, how that is known, and which file a new test of each entry point goes into.
  `--write` keeps the map in `.forkproof/places.json`, for the next AI or person.
- **The files say it, not the folder names.** The contracts and the tests are found through your Foundry or Hardhat settings and
  through what the files hold. A test against a live chain is found also when the call that asks for the chain stands in a contract it inherits. Several folders of contracts or of tests are read together. A mock is no test, and a project
  inside your repository is a project of its own.
- **A new test goes beside the tests of its kind.** `test_plan.py --next` names the file: the one that is already most about that
  function.
- **You move a folder, and the map follows.** `places.py --follow` writes the new path of a document into the settings.
  `check_docs.py` says when the map is older than the repository.
- **`init.py` writes less.** In a project with tests of its own it copies no test kit. It writes no second gate beside yours, and
  no audit document where you may have one already: it names yours and asks which it is. `--documents docs/audit` chooses the folder of new
  documents, and `--kit HostileTokens --kit-to test/mocks` puts one part of the kit where you want it.
- **Your tests keep their names.** In a project that had tests before, no test is asked for an id or a sentence, and the documents
  cite a test by its name. A project whose tests have ids already keeps the rule as it was. `places.py --names` changes it.
- **Forkproof's own lists are in its own folder.** The bug classes and the audit firms' questions, with your answers, go into
  `.forkproof/SWEEP.md` and `.forkproof/firms/`. `audit/` holds only documents about your contracts. A project that
  has the lists in `audit/` already keeps them there, and they are read there.
- **The published folder holds no copy of your files.** `website.py` writes the pages and the review, and the pages read each file
  where it is in your repository. With `--workflow`, GitHub puts them side by side when it publishes. To look at it on your
  computer: `website.py --look`.
- **A counterexample is not published by mistake.** `website.py` refuses while a run of a proof found one, as it does for an open finding.

**Tests in JavaScript, TypeScript and Python**

- They are read now, wherever they are: which function of your contracts each one calls, and which error or event it expects. In
  the test plan such a test turns a missing line into one to read, with its file and line. It never counts a line as covered:
  these tests are read as text, and somebody has to look.
- In a project that uses both, the gate runs them too.

**Formal verification is a part of the standard**

- **New page "Proofs", and `proofs.py`** (`npx forkproof proofs`). They find the proofs you have, wherever you keep them: Halmos, Kontrol, hevm, Certora,
  the SMTChecker, Act, Lean, Rocq, Isabelle, Dafny, Why3, K and TLA+. For each statement you see what it says, whether it is about the
  contract that ships or about a model somebody wrote, what it takes for granted, and whether something changed since it was
  proved.
- **It starts nothing by itself.** `proofs.py --run` runs a tool that is on your computer, and records what came out. A tool that sends your code to
  a service is never started: you write down what it said, with your name.
- **A model is tied to the code.** `--pin` records that somebody compared a function with the model. When that function changes, the gate says so.
- **Five checks for each layer:** it passes, it has no hole, what it supposes is written down, it is tied to the code that ships, and one command checks it
  all again. A project without a proof is not asked for one.
- **New reference:** `references/testing/proofs.md`. It says when a proof is worth its cost, which tool answers which question, and what may be
  said about it in public.

**Saved test results last longer**

- A result goes out of date only when something it rests on changes: the code its test reaches, the files it reads, the
  build settings. A comment, or a page of text beside the tests, no longer makes every result out of date.
- `run_tests.py --plan` and `--check` say which file put a result out of date.
- **Run `run_tests.py` once after the update.** The results an older version kept are not used, because it could miss a call that a
  test made (see "Corrected").

**Corrected**

- A test contract that is linked to libraries was not recognised in a run, so none of its calls counted. A call that a contract
  makes back into itself lost its events.
- With `--only`, `run_tests.py` gave the number of up-to-date results of a part as if it were the whole. A file
  changed while its tests ran could be taken as unchanged.
- A test that only expects a refusal counted as a test in which the call lands. Such a line of the test plan is now one to
  read, and says why. A run of the tests settles it.
- An empty function named `test()` in a mock was read as a test. A folder setting that leaves the project was followed. A `libs` list in
  single quotes, or over several lines, was not read.
- A large project no longer keeps the app's memory full after it was read: the reading runs in a process of its own.
- No script opens a `.env` file.

## 1.4.0 (2026-12-28)

Forkproof is about the smart contracts, and only about them. 1.3.0 asked you for things beside them: a website, a
server, since when the code is live. **Those questions were outside what this skill is
for, and they are gone.** The pages ask you nothing any more: your AI finds out what it can, and asks you the rest in
the chat. The contracts of other protocols are named and never counted against you. And there is a new rule for every AI
that uses the skill: it never covers an issue because somebody asks.

**In a project that uses the skill already,** `version.py` (`npx forkproof version`) lists five things to do once, and
your AI can do all of them: read again the CROPS answers that say better than the code shows, name the projects your
contracts depend on, look at the broken rules that have a written reason, ask whether your repository is open and
complete, and write the published folder again if you publish one. Nothing has to be renamed. The answers to the questions that are gone may stay in your file: they are read
over.

**What is gone**

- **Five questions of CROPS:** whether people need your website, whether the parts beside the contracts are published,
  whether somebody beside them learns who does what, a link you gave for the published source (a script looks now,
  below), and since when the code runs without a change. A folder of source code says nothing about a deployment, so the app takes none for granted, and no rating
  waits for time to pass.
- **The box "Only you can say this"** on the Overview, and the buttons that answered an audit check in the page.
- **Six kinds of dependency** that are no part of a contract: a website, an indexer, a server, a node provider, a
  sequencer, files kept off-chain. 15 kinds are left.

**What counts, and what is only named**

- **The app needs something from outside in two ways, no longer four:** something off-chain that brings data in or
  presses a step, and a key that can change the rules, stop the app or change its code.
- **"Depends on":** the projects whose contracts yours call, by name, with a link to the source of each. "Built into the
  code" names the libraries compiled into yours. Where your folder proves which project it is, the app says so by itself.
  `review.py --left` gives the others to your AI, which searches online for the project's own repository and writes it
  under `projects` in `.forkproof/dependencies.json`; until then the page says "Not named yet". Nothing about them lowers
  a rating.
- **An entry anybody can open is open to anybody.** Whoever opens a pool, a position, a lock or a program is a user, and
  what they can change on it is between users. A list only a key can fill is a power of the project.
- **The walkaway test asks one thing:** if the team were gone, could people still take their funds out? A power that can
  change no payment and close no way out does not fail it.

- **Any token can be used, and that is no weakness.** A bad token breaks its own market, or a claim paid in it, and the
  others go on. The app no longer reads that as a call a key or a token can stop, and your AI no longer writes it as a "limit
  that remains". A token that stops or takes from a call about another token, or from somebody who never touched it, is a
  finding as before. So is one token that every call has to use, when it can stop the exit of somebody who holds
  something else.

**Open source is about the code people can read**

- **New: `check_public.py`** (`npx forkproof public`). It asks the place where your repository lives, as a visitor with no
  account, whether it can be read and which files are in it. The page "CROPS" compares that with the source files on your
  computer: open and complete, or the names of the files that are missing there or differ. A repository nobody else can
  read is not open yet, whatever its licence. The script says which address it asks, and sends nothing else.
- **The Business Source License counts like an open one,** because the code can be read today and becomes open source on
  the date the licence names. The page shows the whole date, also when it is written over several lines. A project with
  several licences, MIT and BUSL for example, is fine. ETHBEAT's own guide counts such a licence only from the day it
  converts, and the page says so.
- A missing licence file makes "Open source" Medium, no longer Bad.

**Security can be good**

- **"Audited" can be yes.** It is, when the findings ledger is filled in with no finding open, and the sweep and every
  auditors' list you started are answered to the end, or a report about this code is in the folder. The page says whose
  audit it is. Answering a firm's public questions is not an audit by that firm, and the page never says it is.
- An accepted finding of High or Critical keeps the answer at "partly", and every accepted finding is named.

**An issue is never covered**

- **The rule, for every AI:** no finding, failing test, open row or marked place is deleted, hidden, downgraded, called
  "fine" or left out because the person, a deadline or a release wishes it. The AI says what it found, what it costs
  whom and how to fix it. You may decide not to fix it: the finding then stays in the ledger as accepted, with your
  reason in your words, and is named in what you publish. It is in `SKILL.md`, in `START-HERE.md` and in the rules that
  `init.py` writes into a project.
- **An answer about CROPS never covers the code.** One that is better than a "no" does not count. A written "yes"
  needs the `lines` of the project that were read. The page shows both answers, with the reason. "Unstoppable" takes a
  written answer too, where the reader could not follow a line to its end, and never a "yes" beside a stop it did follow.
- **A place that breaks a rule stays counted when somebody wrote why it is there.** The page names it as a broken rule
  with a reason, and `review.py --check` prints it without failing on it. A reason has to be a whole sentence.

**What 1.3.0 read wrongly**

Read your CROPS page again after the update: some of these answers were too kind, others too hard.

Too kind, now said:

- a contract a key can choose, whose refusal stops people on their way out, was read as no stop;
- a value that both changes an amount and can stop a call was told for the first only;
- functions a contract inherits from a library (`deposit`, `withdraw` and `transfer` of a standard vault, for one) were not
  read as its own, and a step a child contract writes anew was not followed;
- a call only the holder of a role can make was read as open to anybody, when the check gets the role as an argument
  (`onlyRole(ADMIN)`);
- an entry only a key or the deployment hands out (a pool, a desk) was told "between users" when a call open to everybody
  cleared its holder, when a sister contract let anybody open one, or when another contract had a struct of the same name.
  It is a power of the project;
- one address a key can shut out was read as nothing more than the name of who holds a key;
- a feed was missed when only its own name says that it is one, and a key that mints or burns under another name was not named.

Too hard, now right:

- a position's owner, a market's or a pool's opener, and a person acting on their own account counted as keys of the project;
- a call back of another protocol, and a call between two contracts of the app, made "Permissionless" read "partly";
- a step of the setup that works once was read as a power that stays;
- a stand-in contract in the test folder could change how the real contract is read;
- licence files kept in a folder `licenses`, or with the licence's name in front (`MIT_LICENSE`), were not found, and the change
  date of a licence was cut at the end of its first line;
- a call that refuses because the token it is about refuses was read as a call a key can stop, where the same key had
  named that token for something else. The reader now follows which address a branch is about (`if (token == feeToken)`),
  and what happens to the yes or no a call to it gives back. A key that names a token whose own code then runs in every
  call is still told as a power of that key;
- the sentence of a ledger that says which number the next finding gets ("The next id is F-12") was reported as a citation
  of a finding that does not exist.

**Your AI understands by itself**

- It reads the code, the documents, the tests and the git history, and the internet for a public fact, before it asks.
  What no file holds it asks you in the chat, one plain question at a time, and it writes your answer down as your word.
- **`review.py --left`** is now a list for your AI alone.

## 1.3.0 (2026-12-28)

Forkproof decides by itself. Every question the code can answer is now answered by the code, with the lines the answer
rests on, and a person is asked only for what is nowhere in the folder. An automatic answer is never a kind guess: where
one step could not be followed, the page says "not decided" and names that line. The long pages show numbers or a
picture first, and the list when you ask for it.

**In a project that uses the skill already,** `version.py` (`npx forkproof version`) lists five things to do once: read
the audit checks again, let your AI work through `review.py --left`, confirm the lines of the box "Only you can say
this", run your tests once through `run_tests.py` if you want the plan to show what really ran, and write the published
folder again if you publish one. Nothing has to be renamed, and every answer you wrote is kept.

**Who answers a question**

- **Every answer on the pages says where it comes from,** and the app tries the five in this order: proved by the code,
  seen in a run of the tests, found in a file of the folder, read by an AI, said by the builder. Only the last kind asks
  a person.
- **The Overview has one box, "Only you can say this":** where the source is published, since when the code is live, who
  audited it, which parts sit outside the contracts. Each line is filled in from what the folder shows (the git remote,
  the deploy records, a report, a `package.json`), and you confirm or correct it with one click.
- **`review.py --left`** (`npx forkproof review --left`) prints everything that still waits, sorted by who answers it:
  for the AI each place with its code and the command that writes the answer, for you the lines of the box.

**What each key can do (CROPS, "Limited powers")**

- **Every stored value a key can write is followed to every line that reads it,** across contracts, and the page says
  what the key can do, never only which functions it may call: pictures and text only, who holds the key, a right given
  up, the split of the app's own income, what a user pays or gets (with or without a limit), code that runs inside
  users' calls, a call it can make refuse, value it can move. A logo no longer weighs as much as a fee.
- **A limit is read from the refusals and printed as a number** ("at most 5%", "between 50% and 100%"). It counts only
  on the very value it was checked on: the same argument, or the same field of a struct. The reader follows a limit a
  helper checks, "zero or inside a band", and a sum kept under a number. A limit on what is added at each call is no
  limit on the sum, and a check the reader cannot read is "not decided", with its line.
- **"Can make a call refuse" is said only of a value that stands in the refusal itself:** read there, copied there
  unchanged, or itself the amount taken out of a stored number. An amount that is only worked out from the value and
  compared later is "not decided", with that line.

**The project's powers and the users' own powers are two things**

- **"Between users"** is a section of its own. A power of whoever opens one entry among many (a pool, a position, a
  program, a market) and a person's power over their own account are told there, with their limits, as facts about that
  entry. They are no keys of the project and lower no rating.
- A caller compared with a value it chose itself (an account it acts for, and whoever that account let in) acts for its
  own entry. A role handed out through a list is the key that fills the list. A modifier that names nobody is no key.
- **A folder of test helpers inside the source folder is read as test code** when its name says so, no file of the app
  imports it and no deploy script names it. The page says which folders were set aside and what was read to say so. A
  project that kept such helpers in `src/` was told that a mock's owner is a key and that a test proxy makes the app
  upgradeable.

**The other CROPS questions**

- **"No website needed"** is answered from the contracts: for every way out the page writes the direct call, and checks
  that each argument can be read from the chain.
- **The folder is read** for a website, an indexer, a server or a scheduled job, for deploy records (the date the code
  went live) and for audit reports (who, when, which commit). A rehearsal, a test network and a local copy are never
  "live", and a list of a firm's questions is no audit.
- **The largest loss:** a cap, a rate limit or funds kept apart are looked for; with none, the page says that one bug
  could cost everything the contract holds.
- **What the app publishes:** each field of an event is compared with what is public anyway (the caller, the call's
  arguments), and only a field that says more about a person is reported.

**The audit checks**

- **A place the code proves says "Proved by the code" and shows the lines;** where the proof stopped, it names the line
  it stopped at. Fifteen rules have such proofs (a cast that fits by its type, a write after a call to the app's own
  contract, a flag tested on every path, and others).
- **Places that wait for one thing are one question.** `--check` prints it once with the number of places it settles
  (`LOCK`, `HELPER`); one answer settles them all, until that code changes.
- Code that only reads is a note, not a question. A written answer is never removed: it stays beside the proof.

**The auditors' lists**

- **A row about something your code has no trace of is answered by the code** (no signature, no price feed, no bridge,
  no proxy), with what was looked for, and comes back on the day the feature appears. Such rows are no longer written
  into a new document. Rows you already answered stay as they are.
- A row that one of the audit checks answers is tied to it, and `auditors.py --next` hands out each open row with the
  tests that ran the code in question. A proposal is no answer: read the test before you write `ALREADY SAFE`.

**The tests: what really ran**

- **`run_tests.py`** (`npx forkproof run-tests`, or the button on the Tests page) runs your tests with forge and keeps
  what each call did in `.forkproof/seen.json`. A line of the plan is then "Seen in a run" when a test that passed made
  that call and got that error or event. Calls no source line shows (a callback, a call through a raw address) go to
  `.forkproof/seen-edges.json`. It runs only the test contracts that changed, never by itself, and refuses while another
  forge works in the folder. It runs your project's code: do not run it on a project you did not read.

**The Map page, and every long list**

- **An entry point opens with its numbers and a picture:** what it can run, write, send and refuse, and "only reads"
  when nothing it reaches writes. The steps open on request, each function written once ("already above" after that),
  never more than 200 rows a click, with a note when a limit cut something.
- The long tables of Documents, Gas, Auditors, CROPS and the Overview open the same way.

**Corrected**

- A call into a base contract kept in a library folder was passed over in silence by the reading of a key's values. It
  is now a "not decided" line that names the call.
- A project that Foundry compiles in several runs is read from the build records, where every run holds every file.
  Before, two readings of the same code could differ.
- A review made with 1.1.0, opened or compared in a newer app, printed "undefined of 9" on its Gas page, under "What can
  move these prices next". The count is now read from that review as 1.1.0 wrote it.

**What the reader still cannot decide** (it says "not decided" or "read this", never "fine")

- A payment a key makes out of a pile that only holds the app's own fees still reads "a key can send value out: read
  whether it can reach what belongs to other people".
- A step anybody can run that a key's call also runs is counted as the key's write.
- A stop that goes through a worked-out amount (a waiting time added to the clock and stored) reads "not decided" with
  its line, not "can stop".
- A packed storage word is read as one value, and a limit on the items of a list is not read.

## 1.2.1 (2026-12-27)

One count corrected. **In a project that uses the skill already** there is nothing to do but the stamp
(`npx forkproof version --stamp`).

**Corrected**

- **`check_docs.py` counted a place that breaks a rule as still waiting when somebody had already written why it is
  right there,** and took it off the places to read. A project with one such place and 14 places to read was told
  "1 place where an audit check says a rule is broken" and "13 places an audit check asks somebody to read". It now
  says what `review.py --check` says, 0 and 14: the two scripts count with one body.
- For the same reason `check_docs.py --strict`, and so a gate run with `--release`, refused a project whose only open
  line was such an answered place. It no longer does.

## 1.2.0 (2026-12-27)

A second reading of the large project of 1.1.0: every sentence of the pages CROPS, Gas, Tests and Coming forks was
compared with that project's code, tests, gas log and registry, and this version corrects what the pages said that was
not true. The dangers the pages missed come first: they made a project look safer than it is. Where the reader cannot
tell, a page now says "not found in the form I read" or "read this place", never "no" or "bad".

**In a project that uses the skill already,** `version.py` (`npx forkproof version`) lists four things to do once:
read the audit checks again, read the coming forks again, name your own gas evidence if the Gas page asks for it, and
write the published folder again if you publish one. Nothing has to be renamed, and every answer you wrote is kept.

**Who may call a function**

- **The caller is followed as a value:** through a helper that hands it back, a parameter of a library, a local
  variable and transient storage. Before, only a comparison with `msg.sender` written in the function itself was seen,
  and a function guarded any other way was called open to everybody.
- **What the caller is compared with decides what it is,** one of: the contract itself; another contract of the app; a
  fixed contract of another protocol that calls back; a setup key that works once and is used up; a key somebody holds
  (a stored address that can be written again, `owner()`, a role); an address fixed for good whose holder the code does
  not say, shown as "holder not said". Only a key somebody holds counts as a power on the CROPS page and in the checks
  ACC-2 to ACC-5. A contract is listed as a caller, never as a person's role.
- **A key is named by the place it is stored at** (`Settings.owner`), never by the local variable one function read it
  into. Two functions that call two different keys `who` have two keys, and one key reached in two ways is one.
- **An address kept for each id** (`owners[id]`, `ownerOf(id)`) belongs to whoever holds that entry: the page says
  "anybody, for the entry that is theirs", and lists apart the holders who only decide about an entry, for you to read.
- A key that is replaced by an argument in one call (ACC-4) and a key no function can hand over (ACC-5) are now also
  found when the key sits in a struct that every function reaches through a pointer.

**Storage, calls and assembly**

- **A place in storage is named by its state variable or by `Struct.member`,** followed through local pointers, pointer
  parameters and functions that hand a pointer back. A write through a pointer was lost before, or named by one letter:
  the check "writes after a call out" (RE-1) now sees such writes, and no invariant is proposed over a local name.
- **A call the contract passes on is followed to where it lands.** A call to a function the target does not declare
  reaches its fallback, a plain transfer of the coin reaches `receive`, and `.forkproof/runtime-edges.json` takes
  `"returnsTo": "caller"` for a contract that calls itself back with the calldata it was given: the call then returns
  into the function that was called and into no sibling.
- **A contract of the app reached through an interface is the app's own,** matched by inheritance or by its selectors.
  What a call moves is read from the type of the contract that is called, not from the function's name.
- **Inline assembly is read for the address it calls:** a linked library, a constant, an immutable and `address(this)`
  are fixed; an address read from storage, a parameter or the calldata can change; anything else is "unknown".

**CROPS**

- **A pause is found by what it does:** a stored value that a key can write and that makes a user's function refuse.
  A name such as `paused` decides nothing any more, in either direction.
- **A way out pays the caller, a receiver the caller names, or the owner of an entry, from what the app holds for
  them.** A deposit into another protocol, a fee sent to the owner's address and a token taken in are none. A token sent
  from the contract itself with `transferFrom`, and a payment made through another protocol's function, are counted.
- **Every licence file is read, and the app is under the one most of its sources carry** by their SPDX lines. A change
  date and the licence that follows it are shown when the text has them.
- An event that carries a token's or a pool's address names no account. What a token standard requires (`Transfer`,
  `Approval`, `balanceOf`) is said apart: no choice of the builder.
- **A step somebody must press** is an off-chain part only if another person's action waits for it. Each step says who
  may press it and whether it pays whoever does.
- A price read from a pool's raw storage is recognised, and the plan carries the test of a price moved inside one
  transaction for the functions that use it.

**Tests**

- **"Held" means more:** a test calls THIS entry point and expects THIS error or event from that call. A test that only
  reaches the entry point through another call, or names the error somewhere else, makes the line "to read". Expect the
  number of held lines to go down: that is the right direction. `references/testing/framework.md` has the three words.
- An event a test checks by its topic is found when the topic is a hash written out, or a constant that holds it; a call
  built with `abi.encodeWithSignature` or `abi.encodeCall` in a helper is a call of that function.
- A fuzz test is asked only for a number the function computes with: an id used as a key is none.
- An entry point that only reads, also through a `view` function of a dependency, owes no test of a hostile token.
- Ids for new tests are proposed only when the tests that call the entry point belong to one family.
- **The page says which profile runs what:** how many tests the default profile of `foundry.toml` leaves out, and the
  profile that runs them.

**Gas**

- **A row counts for the function it measures.** Two contracts with a function of the same name need the contract's
  name at the beginning of the row (`Coin.transfer, first time`); a row that could be of either counts for neither, and
  the page asks which one it is.
- **A function that only runs inside another call** (a hook, a callback, a function only another contract of the app
  may call) owes no row of its own: the page shows the rows of the calls that carry it. Rows that measure a read are
  placed under the read.
- **The grade rests on how people use the app:** the mixes of `.forkproof/gas.json` when you wrote some, and steps done
  once stay out of it. A function measured in several situations shows its cheapest and its dearest row, or the one you
  name as the usual one.
- **New, all optional, in `.forkproof/gas.json`:** `functions` (`usual`, `rows`, `inside`, `often` for one function)
  and `evidence` (`meter`, `lengths`, `code`: what holds the meter to a known cost, what measures at two lengths, what
  shows which code was measured). `references/working/own-documents.md` has the table.
- One more cell at the end of a row, `landed` or `refused`, says how the measured call ended.
- The Gas page and the Tests page count the same thing, a function with a row of the gas log, and give the same number.

**Coming forks**

- **A point to check on the day of the deploy sets no expiry date.** `audit/FORK-EXPOSURE.md` takes a third state,
  `STATE: TO CHECK BEFORE THE DEPLOY`; a point with no `STATE:` is shown as "no state written", neither open nor
  answered. One point counts once, however many EIPs it names.
- **Your gas log shows what a search of the code can miss:** a measured call that got a refund cleared storage, and a
  measured call that paid state gas created state. Both tie the function to the changes that touch them, with the
  figure.
- A change that is true of every contract (every call has a caller and a place in a block) is said once and ties no
  function. A new instruction ties only code that reads or deploys bytecode.

**Corrected**

- A review made with 1.1.0, looked at or compared in the app of 1.2.0, is shown with the lists it has: the pages that
  learned new lists draw them empty.
- The help of `test_plan.py` said "held" in the words of the older rule.

## 1.1.0 (2026-12-27)

What installing the skill in a large project that already had its own audit system taught it: about 90 contracts and
libraries, 6,500 tests, its own findings ledger, tests list, claims map and roadmap registry. Nothing of that project had
to be renamed.

**A project says which version it was written with**

- **`version.py`** (`npx forkproof version`) says the version on this computer and the version the project was written
  with, lists what to do once to bring the project to the newer one, and says what the project gains. `--stamp` writes
  `.forkproof/version.json` when that is done, and `--check` exits 1 while the two versions differ. A project with no
  stamp was written with 1.0.0, the only version that wrote none. **In a project that uses the skill already: run it
  once.** It lists three things for a project of 1.0.0, each with its command.
- **Every version reads the files of the versions before it,** where they are and as they are. Nothing is lost by
  waiting: an older project opens in the app as before.
- **The app shows both versions** in its header and on a new page, Versions (`#/version`), with the steps to do once and
  the commands to copy. A page that came with a later version says so where an older review holds nothing for it.
- **Looking at another project, or comparing with one:** the app says which version made that review. An older one is
  read as it is. A newer one is read as far as this version knows it, with the command that updates Forkproof. Only a
  review written in a newer shape of the folder `forkproof/` is refused, with the same command.
- `init.py` stamps the project it sets up. `check_docs.py` names a project of an older version as `TO DO ONCE`, which
  fails only with `--strict`, and one of a newer version as `OLDER SKILL`, which fails.
- `data/versions.json` is the record: for each version, what it added to a review, what it still reads of an older
  project, and what such a project does once.

**A large project opens at once**

- **The first reading shows what it is doing:** a page with five steps (the compiler, the walk of every function, the
  tests, the review, the packing), each with its seconds and its count, where one line only said "Reading the project".
  On the project above the first reading takes one minute, of which the compiler takes 35 seconds and the walk of the
  functions 21.
- **The next start shows the review at once.** The app keeps the last review and shows it under a line that says from
  when it is, while it reads the project again in the background. The page turns to the new review by itself. With no
  source file changed, that reading took 4 seconds on the same project.
- **A change of a file no longer empties the page.** The review stays, the header says "Reading the change" with the
  share that is done, and the page turns when the reading ends.
- **The reading of the code is kept between two runs,** for the scripts as for the app. It is used again only when every
  file the compiler read holds the same bytes, the settings are the same, and the same code of the skill reads them.
- **Where it is kept:** in the cache folder of your account (`~/Library/Caches/forkproof` on a Mac, `~/.cache/forkproof`
  on Linux, `%LOCALAPPDATA%\forkproof` on Windows), never in the project, so nothing a repository carries can stand in
  for it. `FORKPROOF_CACHE=<folder>` names another place, and `FORKPROOF_CACHE=off` keeps nothing. What was kept of a
  project nobody opened for 30 days is removed. You can delete the folder at any time.

**A project keeps its own documents**

- **New settings in `.forkproof/config.json`:** `documents` (where the project keeps each document of the standard, the
  folder of the firms' lists included), `ids.finding` (the prefix of its finding ids), `registry` (its own registry of
  Ethereum's coming changes: a row that names its tests is answered by them) and `sizeLimits`. All are optional. The whole
  list is in `references/working/own-documents.md`. **In a project that uses the skill already: nothing to do.**
- **A project's own gas log is read where it is** (`gasLedger`: its file, the word that opens each row, the names of its
  numbers). The Gas page and the plan then show the reasons a call is dear and the storage slots it created, as they do
  for `audit/gas/ledger.txt`. **Nothing to do** unless your gas tests print lines of another shape.
- **The claims map can be generated by the project's own script.** `audit/claims.json` names the command under
  `generator`; the map then says that neither file is edited by hand, and `claims_map.py --add` refuses to write.
- **A part written by hand stays inside the generated tests list**, between two comment lines.
- A contract's row may stand in the `README.md` of its folder or of a folder above it.
- `runtime-edges.json` takes `@external-of:Contract` and `@callers-of:Contract.function` as a target, for a fallback that
  passes every unknown call on and for a contract that calls itself back.
- `review.py --answers FILE` writes many answers to the audit checks after one reading of the code. All stand, or nothing
  is written.

**The app**

- **A guided tour** (`#/tour`), written in `.forkproof/tour.md`: steps in reading order, the functions of each step, the
  questions to ask. Without a file the app offers a start made from your entry points.
- **My review** (`#/review`): your own marks (checked, question, wrong) and notes on functions, tests and reasons, with
  progress per contract and an export. They are personal: `.forkproof/marks.json`, which git ignores.
- **Changes** (`#/changes`): what changed since your mark, since a day you choose, since your last visit. An edit of a
  comment alone does not count.
- **Why** (`#/why`): every reason of `audit/WHY.md` with its code and its tests.
- **Beside the code:** a pane with tabs for what a function does, why, what it changes, what it calls, its tests, a
  diagram and the coming forks that touch it. Keys `j`, `k`, `o`, `i`.
- **Tests:** pages per folder and per suite, tests by kind, reach per contract.
- **Documents:** links for functions, ids and EIPs, a contents list, and any table drawn as a chart.
- **Gas:** a heat map of every measured call (regular gas, new state, what is given back), the cost in ETH or dollars at
  prices you type, ready-made mixes of calls (`.forkproof/gas.json`), and a what-if slider. Without a ledger in the
  skill's form it reads the tables of `audit/GAS-COSTS.md`.
- **Coming forks:** a page per upgrade and per mechanism, and the registry as a list you can filter.
- **Search over everything** (`#/find/<words>`): code, tests and documents, with the lines.
- The published site (`website.py`) carries the tour, the reasons and the gas mixes, and never the marks.

**Corrected**

- A sentence of a comment that ends with a possessive (`the team's.`) or a single small letter (`side a.`) was read
  together with the next one. `claims_map.py --check` may now show a few sentences more: answer them as before.
- An answer to the size check (DEPLOY-2) went stale whenever a contract's size changed by one byte. It is now kept by
  contract, and an answer written with 1.0.0 is read for its contract. **Nothing to do.**
- "What it would break" of a change that is unsafe if adopted was never shown on the roadmap page.
- `plan.py` is about eight times faster on a large project, with the same output.
- The plan called a function's gas row "owed" when the row stood in a table whose first cell holds the id and the text
  together. The plan now reads the rows the Gas page shows.
- The CROPS page, the plan and the report named `audit/FINDINGS.md` and `audit/SECURITY.md` also when the project keeps
  them elsewhere.
- A helper of the test tree whose name starts with `check` or `prove` (`checkAll`, `proveOne`) was counted as a test
  with no id. A function is a prover's test only as `check_…` or `prove_…`.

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
