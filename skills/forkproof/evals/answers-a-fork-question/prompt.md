---
tags: [forkproof]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Bash]
---

Quick design question for a staking contract I'm writing (immutable, no proxy). Three things I planned: (1) a reentrancy lock kept in transient storage, (2) I count on the gas refund from deleting a user's slot when they exit to make exits cheap, (3) a keeper is paid only if `tx.origin == msg.sender` so that contracts can't farm the bounty. Will these still work after the next Ethereum upgrades? I can't change the code after deploy.
