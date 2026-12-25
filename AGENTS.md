# Forkproof: Building on Ethereum post PQAI

A skill for building DeFi on Ethereum, for any AI agent. **Read [`START-HERE.md`](START-HERE.md) first and follow its
steps.** The skill itself is [`skills/forkproof/SKILL.md`](skills/forkproof/SKILL.md).

- The person's contracts, tests and audit documents go into their own project folder, never into this repository.
- "Update forkproof" or "what changed in it?": follow the section "Updating forkproof" of `START-HERE.md`.
- To change this repository itself, read [`CONTRIBUTING.md`](CONTRIBUTING.md), and run
  `python3 skills/forkproof/scripts/selftest.py` after the change. A change that will be published raises the version and
  gets its lines at the top of [`CHANGELOG.md`](CHANGELOG.md): that is how the people who use the skill, and their AIs,
  learn what is different.
