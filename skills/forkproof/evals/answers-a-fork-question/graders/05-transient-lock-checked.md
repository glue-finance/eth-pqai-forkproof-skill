---
type: llm
focus: trace
weight: 1
---

The answer says that a lock in transient storage lasts for the whole transaction and explains what to check when one transaction can make several top-level calls into the contract (the lock must be cleared before the call returns).
