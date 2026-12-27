# Publishing a version

For the people who keep this repository. It says where Forkproof can be found, what each place needs, and in which order
to publish. Each step is done by a person with their own account: no script here publishes anything.

What the stores ask for was read on their own pages on 2026-12-25. They change: read the page again before you submit.

## Before anything is published

1. Raise the version in the five places that [`CONTRIBUTING.md`](../CONTRIBUTING.md) names, write its lines in
   [`CHANGELOG.md`](../CHANGELOG.md), and give it its entry in `skills/forkproof/data/versions.json`. Stamp the example
   (`python3 skills/forkproof/scripts/version.py examples/vault --stamp`) once it is in step with the new version.
2. Run the checks. Each one must pass:

   ```bash
   python3 skills/forkproof/scripts/selftest.py
   npm pack --dry-run                              # the files npm would publish: read the list
   claude plugin validate .                        # when Claude Code is installed
   ```

## The order

| # | Where | What people type | What it needs |
| --- | --- | --- | --- |
| 1 | npm | `npx forkproof add` | an npm account |
| 2 | GitHub | `git clone` | a push to this repository |
| 3 | [skills.sh](https://skills.sh) | `npx skills add glue-finance/eth-pqai-forkproof-skill` | nothing more: it reads GitHub |
| 4 | Claude Code | `/plugin marketplace add glue-finance/eth-pqai-forkproof-skill` | nothing more: it reads GitHub |
| 5 | Codex | `codex plugin marketplace add glue-finance/eth-pqai-forkproof-skill` | nothing more: it reads GitHub |
| 6 | Gemini CLI | `gemini extensions install https://github.com/glue-finance/eth-pqai-forkproof-skill` | for the gallery: a topic on the repository |
| 7 | The directories of Claude, OpenAI and Cursor | found inside each product | an account, a form and a review |
| 8 | [ClawHub](https://clawhub.ai) | found in its registry | an account |
| 9 | ethereum.org and ETHSkills | found by Ethereum builders | an issue, and a pull request |
| 10 | [ETHBEAT](https://ethbeat.org/crops) | the review of one app | for the apps people build, not for this skill |

**npm first, then GitHub, one right after the other.** The README on GitHub tells people to run `npx forkproof`, so the package
has to exist when they read it: a name that is free on npm could be taken by a stranger, whose code would then run on their
computers. Everything after step 2 reads GitHub.

### 1. npm

```bash
npm login                                       # opens the browser; the account is yours, never kept in this repository
npm publish                                     # from a clean checkout of what will be pushed
npx forkproof@latest --version                  # from another folder: the version you published
```

- The name is `forkproof`. The first version was published on 2026-12-25.
- npm shows the publisher's user name and e-mail address to everybody. Use an account made for the project.
- A version is published once: npm never takes the same number again, and after 72 hours it lets you remove one only in a few cases.
- For later versions npm can trust a GitHub workflow in place of a token kept in the repository ("trusted publishing",
  npm 11.5.1 or newer).

### 2. GitHub

Push, then add the topics in the repository's "About" box: `ethereum`, `solidity`, `defi`, `smart-contracts`, `security`,
`audit`, `foundry`, `post-quantum`, `agent-skills`, `claude-code`, `codex`, `cursor`, `gemini-cli-extension`. The last one
is how the gallery of Gemini CLI finds it.

### 7. The directories with a review

| Directory | Where | What it takes |
| --- | --- | --- |
| Claude | claude.ai/directory/manage, "Submit new", "Plugin bundle" | this repository. At most 512 files, text files up to 256 KiB each, a README and a licence. Run its "Validate" first |
| OpenAI (Codex and ChatGPT) | platform.openai.com/plugins | a ZIP of this repository and a developer identity that OpenAI has verified. It reads [`plugin.json`](../plugin.json) |
| Cursor | cursor.com/marketplace/publish | the address of this repository. It reads [`plugin.json`](../plugin.json), and a person reviews it |

A reviewer will ask why a skill runs `git`. Only `update.py` does: it downloads this public repository to compare two
versions, it sends nothing about the person or the project, and it replaces files only with `--apply`.

### 8. ClawHub

```bash
clawhub login
clawhub skill publish skills/forkproof
```

### 9. Where Ethereum builders look

**ethereum.org**: a new issue "Suggest a developer tool" in `ethereum/ethereum-org-website`. It prefers tools that are
open source and have been used for a while, so real projects made with Forkproof help. The text:

> **Dev tool name:** Forkproof
>
> **Description:** An open-source skill that gives an AI agent what a careful team knows about building DeFi on Ethereum:
> design lessons, a test framework generated from the project's own contracts, an audit method with 56 automatic checks,
> and a dated registry of Ethereum's coming changes against the functions each one touches. A local review app shows the
> code, what the app needs off-chain and its level on the four CROPS values. It works with Codex, Claude Code, Cursor,
> Copilot, Gemini CLI or any AI that can read files, sends no code anywhere, and does not replace an independent audit.
>
> **When did it go live:** the date of the first push
>
> **Where should it be shown:** the pages on developer tools, smart contract security and testing
>
> **Open source:** Yes, MIT
>
> **GitHub and documentation:** https://github.com/glue-finance/eth-pqai-forkproof-skill

**ETHSkills**: a pull request to `austintgriffith/ethskills`. Read its `CONTRIBUTING.md` first. Its bar is a fact that a
stock model gets wrong, so propose one such fact with its source, not an advertisement. One that fits: "after EIP-8037 a
new storage slot is paid in a second kind of gas, which `gasleft()` does not show and a fixed `{gas: N}` does not cap",
with the text of the EIP.

### 10. ETHBEAT

ETHBEAT reviews apps that are live, not tools. The page "CROPS" of the review app links to its form. Never write that
ETHBEAT rated, reviewed or endorsed Forkproof or an app because the review app shows a level.
