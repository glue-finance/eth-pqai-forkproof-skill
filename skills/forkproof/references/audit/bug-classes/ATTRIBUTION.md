# Attribution

**What this file is for:** the firms whose public checklists and agent skills the bug classes in this folder were
built from, with their repositories, the commits that were read, and their licences; and, at the end, the lists of
`data/auditors/`, which were written from newer commits.

**Open next:** [../bug-classes.md](../bug-classes.md) for the sweep,
[../external-checklists.md](../external-checklists.md) for importing one of these lists into a project yourself.

The classes are merged by ROOT CAUSE and written in this skill's own words. The files hold no copied text of any firm.
They cite each source by its path inside the firm's repository, so that you can read the original. None of these firms
reviewed, endorsed or signed this skill or any project that uses it, and answering their lists is not an audit by
them.

| Firm | Repository | Licence |
| --- | --- | --- |
| Trail of Bits | [trailofbits/skills](https://github.com/trailofbits/skills) | CC-BY-SA-4.0 |
| OpenZeppelin | [OpenZeppelin/openzeppelin-skills](https://github.com/OpenZeppelin/openzeppelin-skills) | AGPL-3.0 |
| QuillShield | [quillai-network/quillshield_skills](https://github.com/quillai-network/quillshield_skills) | MIT |
| CD Security | [CDSecurity/cdsecurity-skills](https://github.com/CDSecurity/cdsecurity-skills) | MIT |
| Zealynx Krait | [ZealynxSecurity/krait](https://github.com/ZealynxSecurity/krait) | MIT |
| Panther | [pantheraudits/move-auditor](https://github.com/pantheraudits/move-auditor) | none stated |
| Pashov Audit Group | [pashov/skills](https://github.com/pashov/skills) | MIT |
| Cyfrin | [Cyfrin/audit-checklist](https://github.com/Cyfrin/audit-checklist) | none stated |
| Cyfrin | [Cyfrin/solskill](https://github.com/Cyfrin/solskill) | AGPL-3.0 |
| Hexens | [Hexens/glider-skills](https://github.com/Hexens/glider-skills) | none stated |

Each repository was read at one pinned commit. A later version of a list may hold rows that this folder does not
answer.

| Repository | Commit that was read |
| --- | --- |
| `trailofbits/skills` | `82fe8226252622fa807643bdca1710901198553a` |
| `OpenZeppelin/openzeppelin-skills` | `6f215af60eb60017ab1a933ce9d22a479cd42b26` |
| `quillai-network/quillshield_skills` | `8bdd3c058704cd855ce29b8e2385708b59152606` |
| `CDSecurity/cdsecurity-skills` | `930cc41bf0baa36d46e7d49f7e9db20226869ddf` |
| `ZealynxSecurity/krait` | `76e5ac7b74ce5517409870c2974e6baaddc8f99e` |
| `pantheraudits/move-auditor` | `21610f0db7982dc991b356e09d38e06e149f7331` |
| `pashov/skills` | `8ce544c9c9affab448d3dc4c79191d052e3a57ec` |
| `Cyfrin/audit-checklist` | `008855fe1798bbe75d86e6bf5f5e284b91bb2de6` |
| `Cyfrin/solskill` | `d17bda028df073c61711a1fe156b5ca5dea91642` |
| `Hexens/glider-skills` | `4e5910a6e3e6a0207e09f26e71846728751fb92c` |

How a citation in the class files maps to a file:

| Firm | Where a cited path starts |
| --- | --- |
| Trail of Bits | the repository root; most paths start with `plugins/` |
| OpenZeppelin | the repository root; most paths start with `skills/` |
| QuillShield | the repository root; most paths start with `plugins/` |
| CD Security | the repository root; the paths start with `audit-prep/` |
| Zealynx Krait, Panther, Hexens | the repository root |
| Pashov Audit Group | the repository root; a bare `...-agent.md` is in `solidity-auditor/references/hacking-agents/` |
| Cyfrin | an id `SOL-...` is a row of `checklist.json` in `Cyfrin/audit-checklist` |

## The lists of `data/auditors/`

One file for each firm: every check of its list that concerns a contract on Ethereum, in this skill's own words, with the
path it comes from. A row that Forkproof added says so.

| List | Rows | Repository | Commit that was read | Licence |
| --- | ---: | --- | --- | --- |
| Trail of Bits | 110 | [trailofbits/skills](https://github.com/trailofbits/skills) | `c8b882174a4a67ef0ff56ea9eb1f02fd62e764e5` | CC-BY-SA-4.0 |
| OpenZeppelin | 43 | [OpenZeppelin/openzeppelin-skills](https://github.com/OpenZeppelin/openzeppelin-skills) | `f82d2d95880076cac83b8d3ee1bfe48defec0aff` | AGPL-3.0 |
| Cyfrin | 189 | [Cyfrin/audit-checklist](https://github.com/Cyfrin/audit-checklist) | `008855fe1798bbe75d86e6bf5f5e284b91bb2de6` | none stated |
|  |  | [Cyfrin/solskill](https://github.com/Cyfrin/solskill) | `d17bda028df073c61711a1fe156b5ca5dea91642` | AGPL-3.0 |
| Pashov Audit Group | 126 | [pashov/skills](https://github.com/pashov/skills) | `e0a38a6910f754b752559ece28741fcc5c1e8934` | MIT |
| SlowMist | 61 | [slowmist/Account-Abstraction-Security-Audit-Checklist](https://github.com/slowmist/Account-Abstraction-Security-Audit-Checklist) | `97ca12bb56615fe12a445edb9bbd03d0b2c1243a` | none stated |
|  |  | [slowmist/AAVE-V2-Security-Audit-Checklist](https://github.com/slowmist/AAVE-V2-Security-Audit-Checklist) | `3a56e6eba027e5e491ceb4e92358c822b1de299c` | none stated |
| Hexens | 20 | [Hexens/glider-skills](https://github.com/Hexens/glider-skills) | `4e5910a6e3e6a0207e09f26e71846728751fb92c` | none stated |
| QuillShield | 76 | [quillai-network/quillshield_skills](https://github.com/quillai-network/quillshield_skills) | `abda3b7c323704f8f006bca6bc6cc2cf1a9a909f` | MIT |
| Zealynx Krait | 176 | [ZealynxSecurity/krait](https://github.com/ZealynxSecurity/krait) | `1d4b5e89c945b2a806744e41304a490cdf9b7a17` | MIT |
| CD Security | 49 | [CDSecurity/cdsecurity-skills](https://github.com/CDSecurity/cdsecurity-skills) | `930cc41bf0baa36d46e7d49f7e9db20226869ddf` | MIT |
| Panther | 80 | [pantheraudits/move-auditor](https://github.com/pantheraudits/move-auditor) | `21610f0db7982dc991b356e09d38e06e149f7331` | none stated |
| Auditmos | 86 | [auditmos/skills](https://github.com/auditmos/skills) | `c958b3abb0ce189d9f39a05caf94b5a5da655010` | MIT |
| Decurity | 46 | [Decurity/audit-checklists](https://github.com/Decurity/audit-checklists) | `1a6a12085d7d0749c12455b2dbac43a3c852dd13` | none stated |

A list whose repository states no licence gives nobody the right to copy it. Read it at the source and write your own
test.
