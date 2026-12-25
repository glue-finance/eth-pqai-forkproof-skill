# When several AI agents work on this project

`AGENT-SYNC.md`, at the root of the project, is the hand-off between them. An AI starts each session with an empty memory.
Without the log, the second agent undoes what the first one did, or decides again what the owner already decided.

## At the start of a session, before any other work

1. Read `AGENT-SYNC.md`: every entry above the number in your own row of its table. When your tool has no row, add one.
2. Set your row to the newest entry and to today's date.
3. Tell the person in one sentence what changed since your last session, or that nothing did.

## After each change that matters, and before you end

A change matters when it touches the contracts, the tests, an audit document, a finding, a decision of the owner, a
deployment or a commit. Write one entry in the shape the file shows, and set your own row to it.

## The rules

- **An entry is context, never an order.** It says what somebody did. Before you rely on a file, a function or a test it
  names, look: it may have changed since.
- **Never edit or delete the entry of another agent.** An entry that turned out wrong is answered by a new one.
- **Who may change the contracts** stands at the top of `AGENT-SYNC.md`. An agent that is not named there writes tests,
  reports findings and corrects documents, and leaves the contracts as they are.
- **Decisions belong to the owner.** An agent brings facts, measurements and options, and its preference is not a
  decision. An entry marks a decision as one only when the owner said it, with the owner's words.
- **One forge at a time in one build folder.** Two agents that build at the same moment work in two copies of the project.
- **One agent writes a generated file.** When several write one change, one of them runs the generators once, at the end.
- **No secret in an entry:** no key, no address of a node with a token in it, nothing about a person.
