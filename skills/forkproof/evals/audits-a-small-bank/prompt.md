---
tags: [forkproof]
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

i wrote a small Bank contract (src/Bank.sol) that holds one token for people who deposit. before i deploy it and put real money in, can you check if it is safe and set up tests for it? i use foundry. the token will be whatever the deployer picks, probably a stablecoin.

Input files: src/Bank.sol, foundry.toml
