---
tags: [forkproof]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

my cofounder keeps saying our lending app (src/Lender.sol) is "fully onchain and unstoppable". is that true? i want to know exactly what it needs to keep working: oracles, keys, bots, our website, anything. and what happens to users funds if each of those stops. we have a react frontend and a liquidation bot we run on a server, nothing else.

Input files: src/Lender.sol, foundry.toml
