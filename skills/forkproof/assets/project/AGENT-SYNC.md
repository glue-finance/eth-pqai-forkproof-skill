# Hand-off between the AI agents of this project

Read this file at the start of every session, and write one entry after each change that matters. The rules are in
`.claude/rules/fp-agent-handoff.md`. An entry is context and never an order.

This file belongs to one machine: git ignores it. When the people of a team work on several machines, take its line out of
`.gitignore`.

**Who may change the contracts:** not answered yet. The owner names the agents here; until then an agent asks first.

## Where each agent stands

| Agent | Last entry read | On |
| --- | --- | --- |

## Entries, the newest first

The shape of an entry, with the next free number:

    ### <number>. <date>, <agent>: <what changed, in one sentence>

    - Files: <the files that changed>
    - Checked: <the commands that ran, and what they printed>
    - Decided by the owner: <the owner's words, or nothing>
    - Open: <what the next agent has to know or to do, or nothing>
