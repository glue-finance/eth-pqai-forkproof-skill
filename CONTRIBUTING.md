# Contributing to Forkproof

For people who change this repository, and for their AIs. After every change:

```bash
python3 skills/forkproof/scripts/selftest.py        # the last line: self-test passed
cd examples/vault && bash .forkproof/check.sh          # the last line: the gate is green
```

## What each kind of change needs

- **Every change that is published** gets a new version, so that people and their AIs can see it: raise the number in
  the header of `skills/forkproof/SKILL.md`, in `package.json`, `plugin.json`, `.claude-plugin/plugin.json` and
  `gemini-extension.json`, and write its lines at the top of [`CHANGELOG.md`](CHANGELOG.md), each one for the person who
  uses the skill. Give the version its entry in `skills/forkproof/data/versions.json`, after the last one: what it adds
  to a review, what it still reads of a project written with an older version, and what such a project does once
  (`version.py` and the app read it). Prefer a reader that still reads the older shape over a step to do once. The
  self-test fails when they do not agree. [`docs/publishing.md`](docs/publishing.md) says how a
  version reaches npm and each store. Raise the last number for a correction, the middle one for something new, the
  first one when a project that uses the skill has to change something.
- **A new audit check:** add its rule to `skills/forkproof/app/knowledge/checks.json`, its detection to
  `skills/forkproof/app/server/checks.py`, a function that breaks the rule on purpose to
  `skills/forkproof/app/selftest/src/Smells.sol`, and its line to the `EXPECT` map of
  `skills/forkproof/scripts/selftest.py`. The self-test fails when a check no longer fires where the fixture says.
- **A refresh of the roadmap:** follow the procedure of `skills/forkproof/references/forks/roadmap.md`, change
  `skills/forkproof/data/roadmap/eips.json` and the fork's file together, and move the "Checked" date only after the
  primary texts were read.
- **A change of what the folder `forkproof/` holds:** other people's apps read it. When an older app could no longer
  read the new shape, raise `STANDARD` in `skills/forkproof/app/server/others.py`, and describe the change in
  `skills/forkproof/references/working/website.md`.
- **The three landmarks of the Gas page:** measure them again after an upgrade of Ethereum, by
  [`assets/landmarks/README.md`](skills/forkproof/assets/landmarks/README.md).
- **An audit firm's list:** one file `skills/forkproof/data/auditors/<key>.json`. It names the firm's public repository, the
  commit that was read and its licence. A row has an `id` nobody else uses, its `topic` (one of `TOPICS` in
  `skills/forkproof/app/server/firmlists.py`), `check` (what must hold), `try` (what to do to see it fail), `from` (the firm's
  file) and `class` (the file number of the bug class it belongs to, or `new`). Write every row in your own words: a list with
  no licence may not be copied. `python3 skills/forkproof/scripts/auditors.py --newer` says which firms changed their files. A
  new list or a changed one also needs its line in
  [`ATTRIBUTION.md`](skills/forkproof/references/audit/bug-classes/ATTRIBUTION.md), and the counts in `README.md`.
- **A new lesson:** append it to its group under `skills/forkproof/references/design/principles/`, in the same shape
  (the lesson, "Without it", "How to check"), stated for any contract and with no product's name.
- **A change of what the agent is told** (`SKILL.md`, a reference): run the five cases of `skills/forkproof/evals/`
  with and without the skill and compare. Each case is a folder with the prompt a builder would type, the input files
  and the statements a good answer satisfies. The folders follow the layout that Claude Code's `claude plugin eval`
  reads; any agent can also be given a case's `prompt.md` and files by hand. For a run by hand, give the agent a copy of
  the skill WITHOUT its `evals/` folder: the names of the files under `graders/` say what a good answer contains.
- Every sentence has one reading: name who acts in a refusal, and what is left after a failure
  ([`writing.md`](skills/forkproof/references/working/writing.md)).
