# One reading per sentence

**What this file is for:** how to write a sentence about a contract so that its reader understands the one thing you
mean: in a message to the builder, a finding, a document, a NatSpec block, a test's notice or a commit message.
**Open next:** [`decisions.md`](decisions.md) when the text puts a choice to somebody.

## Why it matters here

The person who reads your sentence does not have the code open and did not follow your reasoning. If the sentence can
be read in two ways, some readers take the wrong one. They approve a fix they did not understand, report a bug that is
the design, or ask a question that costs a whole exchange. A longer plain sentence is cheaper than any of these.

## The recheck

Do this before you send a message, and before you keep a sentence in a file:

1. Read again every sentence that states a behaviour, a failure, a limit, a choice or a decision. Read it as its
   reader does: without the code, without your reasoning, with only what was said before.
2. Ask of each one: "what else could this mean?"
3. If a second reading exists, rewrite the sentence until one is left.

The recheck is not skipped to keep a text short. When a sentence was misread once, correct it where it stands (the
document, the NatSpec, the notice), not only in the reply that explains it: the next reader meets the same sentence.

## The checks

- **Who acts.** Name the actor of every refusal and every failure: the token, the vault, the protocol the vault calls,
  the caller. "The call fails" does not say whether a guard of the contract or the token's own code stopped it.
- **What is left.** After a failure, say what changed, where the value rests, and whether the same call can be made
  again.
- **No mechanism that is not there.** "Guard", "protection", "blocked", "strict" describe code that exists. When an
  outcome only follows from somebody else's refusal, say that.
- **The rule, then its cases.** A rule that holds for every token, every role or every entry point is stated as the
  rule first. Naming it by one of its cases makes the reader take the case for the rule.
- **The reader's own words.** Name a thing with the words its reader already uses. The identifier in the code comes
  second, in backticks. A label you made up while working (for an option, a state, a step) is explained in a full
  sentence the first time, or left out.
- **A choice shows both sides.** Write what happens, then what the other option would have done, one full sentence
  each.
- **"Only", "never", "not", and pronouns.** Check what each one restricts or points to. A restriction must not be
  readable as covering something else, and "it" has one possible owner.
- **Tables and headings.** A column or a heading says exactly what it measures, with the unit.
- **Limits and numbers.** Say whose limit it is. A limit of the network, a limit the contract sets and a figure you
  measured are three different things.

## Sentences that are read wrongly

| Written | Read as | What it should have said |
| --- | --- | --- |
| "If the token still refuses, the withdrawal fails." | the vault has a check that blocks withdrawals of this token | "The withdrawal is always open. If the token's own code refuses the transfer, that one transaction reverts, the user keeps the shares, and the same call can be made again." |
| "Fees are protected against reentrancy." | the contract has a lock on the fee functions | "The fee is paid after every balance is written, so a token that calls back finds nothing left to take. There is no lock on `collectFees`." |
| "Staking USDC has a minimum of 10." | only USDC has a minimum | "Every staking pool has a minimum stake. In the USDC pool it is 10 USDC." |
| "Withdrawals paid from the reserve" (the name of a rule) | a rule about where the money comes from | "Every withdrawal a user asks for, wherever the money comes from, is paid in the same transaction." |
| "The admin can only pause deposits." | nobody but the admin can pause deposits; or, pausing deposits is all the admin can do | "The admin can pause deposits. The admin has no other power, and nobody else can pause them." |
| "Rewards are not paid when the pool is empty." | the rewards of an empty pool are lost | "While nobody stakes, the rewards wait in the contract. They are paid out from the second somebody stakes." |
| "The oracle is checked twice." | the price is read twice in one call | "The same check stands in two functions of the source, `borrow` and `liquidate`. One call reads the price once." |
| "A lower gas limit per transaction would break the batch." | the contract sets a gas limit | "Ethereum limits the gas of one transaction. The contract holds no gas number. If Ethereum lowers its own limit, a batch of 200 payouts no longer fits, and a batch of 100 does." |
| "It reverts when the vault calls the token and it is paused." | the vault is paused; or, the token is paused | "When the token is paused, the token refuses the transfer and the whole deposit reverts." |
| "Option B: strict mode." | the reader has never seen this label | "Option B: the vault refuses a deposit when the token delivers less than the amount asked for. Option A accepts the deposit and books what arrived." |
| "Unlock time: 7" (a column) | seven days, seven hours, or a date | the column is "Days from the request to the withdrawal", the cell is "7" |

## Where this applies

- Every message to the builder, and every option and question put to them.
- Every sentence written into `audit/`, a README, a plan, the NatSpec, a test's notice, an assertion message, a commit
  message and the text of the user interface.
- A brief for another agent that writes documents carries these checks, and what that agent returns is read again
  before it is kept.
