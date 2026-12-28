---
tags: [forkproof]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

in src/Locker.sol anybody can lock any token, and anybody can add a reward in any token. no owner, no pause. a friend says "somebody will lock a scam token and break it". is he right? can i tell people it's permissionless and nobody can stop them from taking their tokens back?

Input files: src/Locker.sol, foundry.toml
