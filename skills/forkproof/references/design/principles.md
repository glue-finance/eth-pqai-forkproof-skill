# Design principles for contracts that hold or move other people's value

**What this file is for:** the index of the design lessons of this skill, 276 of them in 17 groups, each with what goes
wrong without it and how to check it. **Open next:** the group whose "read it when" line matches what you are
designing; [conventions.md](conventions.md) for the short form you follow while writing code;
[tokens.md](tokens.md) and [onchain-offchain.md](onchain-offchain.md) for two subjects every app meets.

The lessons come from building and auditing an immutable DeFi protocol over many rounds of adversarial review. They
are written for any contract, and none of them needs that protocol. A lesson is a default: when your design departs
from one, write the reason in `audit/WHY.md` together with what the choice leaves open, so that the next reader does
not take the choice for a mistake.

## The twelve that decide most outcomes

If you read nothing else before writing a contract that holds value, read these. Each links to its group.

1. **Every unit the contract holds is booked in exactly one named bucket, and one piece of code moves value.** An
   invariant per currency says the buckets sum to the booked total and the real balance is never below it.
   ([custody](principles/01-custody-and-accounting.md))
2. **Book what arrived, never the amount that was asked.** Measure the balance around every pull, and treat a transfer
   that delivers nothing as a failure. ([tokens](principles/04-tokens-as-they-really-are.md))
3. **A failed inner call reverts the whole transaction, except at a short written list of places.** Each place on the
   list says where the value rests after the failure and who can try again.
   ([failed calls](principles/03-external-calls-and-failed-calls.md))
4. **Never read the gas that is left, and never write an amount of gas.** Decide whether to make a step before making
   it, from state. Gas prices change with forks; a decision built on them changes with them.
   ([failed calls](principles/03-external-calls-and-failed-calls.md), [../forks/forkproof.md](../forks/forkproof.md))
5. **A payee nobody chose in the call is credited, never pushed to.** A wallet that refuses its payment gets a balance
   it can collect, and the call lands: nobody's wallet can stop somebody else's transaction.
   ([payouts](principles/02-payouts-and-liveness.md))
6. **The full exit depends on fewer things than any other entry point.** No role, feed, pause or reward step can hold
   the principal back. ([payouts](principles/02-payouts-and-liveness.md))
7. **Fees round up and payments round down, through a 512-bit intermediate.** Write, for every division, who gains from
   the remainder. ([rounding](principles/05-rounding-and-math.md))
8. **Every entry point refuses in the same order (the thing, its state, the caller, the arguments) with errors from one
   short shared list.** A stranger learns the truth about the target and nothing about its owner.
   ([roles](principles/06-roles-identity-and-refusals.md))
9. **One lock covers every entry point, and nothing a call leaves in transient storage changes the next call of the same
   transaction.** ([entry points](principles/07-entry-points-re-entry-and-transaction-shape.md))
10. **No call walks a list a stranger can lengthen, and a limit is filled only by the person it limits.**
    ([permissionless](principles/08-permissionless-mechanisms.md))
11. **Never let the contract trade or price on the price of the moment.** Use a memory that moves at once toward the
    safe side and slowly toward the unsafe one, and work out what a trade returns before making it.
    ([prices](principles/09-prices-pools-and-amm-integration.md))
12. **Every place that does the same thing runs the same function.** A second variant of something the code already
    does is where the next bug lives. ([one way](principles/17-one-way-to-do-each-thing.md))

## The groups

| Group | Lessons | Read it when |
| --- | ---: | --- |
| [1. Custody and accounting](principles/01-custody-and-accounting.md) | 15 | the contract holds anybody's value: where each unit is booked, and what may move it |
| [2. Payouts and liveness](principles/02-payouts-and-liveness.md) | 17 | a function pays somebody: who is paid, where, and what happens when a wallet or a token refuses |
| [3. External calls and failed calls](principles/03-external-calls-and-failed-calls.md) | 17 | the contract calls code it did not write, or goes on after a call that failed |
| [4. Tokens as they really are](principles/04-tokens-as-they-really-are.md) | 21 | the contract accepts a token it did not write: what arrived, what the token answers, what it may do |
| [5. Rounding and math](principles/05-rounding-and-math.md) | 17 | an amount is multiplied, divided, shared or narrowed |
| [6. Roles, identity and refusals](principles/06-roles-identity-and-refusals.md) | 27 | a function has an owner, a role, a payee or an argument it can refuse |
| [7. Entry points, re-entry and transaction shape](principles/07-entry-points-re-entry-and-transaction-shape.md) | 21 | you design the entry points, a lock, a callback or a batch |
| [8. Permissionless mechanisms](principles/08-permissionless-mechanisms.md) | 22 | anyone can call, create, fill or trigger something |
| [9. Prices, pools and AMM integration](principles/09-prices-pools-and-amm-integration.md) | 30 | the contract reads a price, trades, or holds liquidity in a pool |
| [10. Rewards, staking and time](principles/10-rewards-staking-and-time.md) | 21 | value is paid out over time: rewards, staking, anything with a clock |
| [11. Reads, quotes and events](principles/11-reads-quotes-and-events.md) | 18 | you write a view, a quote, an event or the picture of a position |
| [12. Storage, gas and size](principles/12-storage-gas-and-size.md) | 11 | you add storage, split a contract for size, or measure gas |
| [13. Wrappers, NFTs and derived supply](principles/13-wrappers-nfts-and-derived-supply.md) | 10 | you wrap an asset, or divide a reserve by a supply |
| [14. Cross-chain and deployed children](principles/14-cross-chain-and-deployed-children.md) | 12 | money or a message crosses to another chain, or the contract deploys children |
| [15. Immutability and what is left by design](principles/15-immutability-and-what-is-left-by-design.md) | 8 | the contract cannot be changed after release |
| [16. Locks, vesting and escrows](principles/16-locks-vesting-and-escrows.md) | 5 | you lock, vest or escrow somebody's value |
| [17. One way to do each thing](principles/17-one-way-to-do-each-thing.md) | 4 | two places of the code do the same job |

## How to use a lesson

- **While designing:** read the groups your feature touches before writing the first function. A lesson costs a
  sentence now and a redesign later.
- **While reviewing:** each lesson ends with "How to check". That paragraph is a test to write or a question to
  answer in the review; the review app's audit checks point at the lessons they come from.
- **When you depart from one:** that is allowed and often right. Write an entry in `audit/WHY.md`: what the code does,
  what goes wrong without it, and what the choice leaves open by design.
- **When two lessons pull apart** (liveness against strictness is the usual pair): the exit wins. A user can always
  leave with the principal; everything else may wait or refuse.
