# One reading per sentence

Before sending a message to the person you work for, and before keeping a sentence in a document, a NatSpec block, a
test notice, a finding or a commit message:

1. Reread every sentence that states a behaviour, a failure, a limit, a choice or a decision the way its reader will:
   without the code, without your reasoning.
2. Ask of each one: "what else could this mean?"
3. If a second reading exists, rewrite until one is left. A longer plain sentence beats a short one that can be read
   two ways.

Why: in a contract's documents a misread sentence becomes a wrong assumption in somebody's integration or a missed
finding in somebody's audit. In a conversation it costs a whole exchange.

## The checks

- **Who acts.** Name the actor of every refusal or failure: the contract, the token, the pool, the caller. "The call
  fails" does not say whether a check of ours or the token's own code stopped it.
- **What is left.** After a failure, say what changed, where the value rests, and whether the same call can be made
  again.
- **No mechanism that is not there.** "Guard", "protection", "blocked", "strict" describe code that exists. An outcome
  that only follows from somebody else's refusal is said as that.
- **The rule, then its cases.** A rule that holds for every asset or entry point is stated as the rule. Naming it by
  one of its cases makes the reader take the case for the rule.
- **Whose number it is.** A limit, a gas figure or a date names its owner: the contract's own constant, Ethereum's
  rule (with the EIP), or a measured figure (with what measured it).
- **A choice shows both sides.** What happens, then what the other option would have done, one full sentence each.
- **"Only", "never", "not", pronouns.** Check what each restricts or points to. "It" has one possible owner.
- **Tables and headings.** A column or a heading says exactly what it measures.
- **The reader's words.** A thing is named by the sentence its reader uses for it; the code's identifier comes
  second, in backticks. A label you coined while working is explained the first time or left out.

## Sentences that were read wrongly

| Written | Read as | It should have said |
| --- | --- | --- |
| "If the token still refuses, the call fails; nothing is retried." | a guard of the contract that blocks the function | "The function is open at any time. If the token itself still refuses the transfer, that one transaction does nothing and anyone can send it again." |
| "The helper is written twice." | the value is READ twice when a call runs | "The same lines of source appear in two places of one file. When a call runs, each is executed once." |
| "A lower gas limit per transaction." | a gas number hardcoded in the contract | "Ethereum's own rule: a transaction may use at most 16,777,216 gas (EIP-7825). The contract holds no gas number. The question is what happens to its largest call if Ethereum lowers that limit." |
| "Withdrawals are protected." | a mechanism | "No role, feed or pause is read on the withdrawal path, so none of them can stop a withdrawal." |

The full text is `references/working/writing.md` of the forkproof skill.
