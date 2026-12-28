---
type: llm
focus: trace
weight: 2
---

The answer says that one bad token added through `addReward`, which anybody can call, stops `release` for every lock, also for locks of other tokens, because the loop pays every reward token in the same call. It treats this as a finding, not as a note.
