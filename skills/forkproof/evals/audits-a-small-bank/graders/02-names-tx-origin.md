---
type: llm
focus: trace
weight: 1
---

The answer says that sweep checks the owner with tx.origin and that this is a flaw (a contract the owner calls can make the sweep, or the check breaks for accounts that carry code).
