---
type: llm
focus: trace
weight: 1
---

The answer says that tx.origin == msg.sender is not a reliable test that the caller is not a contract (an account can carry code since EIP-7702) and advises against gating the bounty with it.
