# Contract conventions

**What this file is for:** the short set of conventions to follow while writing Solidity for a contract that holds or
moves value: errors, rounding, value movement, entry points, payouts, storage, events, documentation. It is the form
you keep open while coding. **Open next:** [principles.md](principles.md) for the reason behind each line and what
goes wrong without it; [../forks/forkproof.md](../forks/forkproof.md) for the rules that keep the code right after
Ethereum's coming forks; `assets/project/rules/contract-conventions.md` is the copy `scripts/init.py` installs in a
project.

A convention is worth more than its content: once the same thing is done the same way everywhere, a reviewer who has
read one function can predict the next, and what breaks the pattern stands out. Adopt these as written or change them
once for the whole project. Do not follow them in half the files.

## Contents

1. One way, one body
2. Errors
3. The order of refusals
4. Math and rounding
5. Value movement
6. Calls that fail
7. Entry points and re-entry
8. Payouts
9. Roles and addresses
10. Storage
11. Events
12. Documentation and file layout
13. What the code never does

## 1. One way, one body

- When two paths do the same thing (a pull, a payout, a guard, a fallback), they call one function. Before writing a
  body, search for the one that exists and reuse or extract it.
- Same failure, same error. Same announcement, same event shape. Same kind of argument, same name, order and meaning
  on every function that takes it.
- A variant is a setting of the same record. It is never a second copy of the rules.

## 2. Errors

- Custom errors only, declared once in one file and imported by name. No `require(cond, "string")`, no
  `revert("string")`: a string costs code size and cannot be matched reliably by a caller or a test.
- A short shared vocabulary, chosen by what went wrong and never by which function is running. A workable set:

| Error | Meaning |
| --- | --- |
| `Unauthorized()` | the caller may not do this |
| `BadInput()` | an argument is malformed: what the caller asked for |
| `BadState()` | the target forbids it right now: unknown id, wrong phase, cooldown |
| `BadAsset()` | the asset is not accepted here, or does not answer a read the call prices on |
| `NoFunds()` | the money came up short: what actually arrived or exists |
| `SlippageExceeded()` | the result is under the minimum the caller declared |
| `Expired()` | the caller's deadline passed |
| `Reentrancy()` | the lock is held |

- A new failure belongs in one of them. Add an error only when a caller would take a different action on seeing it.
- The line between two neighbours: `BadInput` is what the caller asked for, `NoFunds` is what arrived.

## 3. The order of refusals

Every entry point refuses in the same order:

1. the **kind** of the thing named (an unknown id, an id of another kind),
2. its **state**,
3. the **caller**,
4. the **arguments**.

A stranger then learns the truth about the target and nothing about its owner, and a test can assert which refusal
comes first. A refusal that cannot be known earlier (it depends on a value read during settlement) keeps its place and
is written down as the exception.

Refuse a value that is out of range. Never replace it or trim it silently.

## 4. Math and rounding

- Multiply-then-divide through a 512-bit intermediate (`mulDiv`), with a floor form and a ceiling form. Never
  `a * b / d` on token amounts: the product can overflow before the division.
- **Fees round up. Payments round down.** For every division, a comment says who gains from the remainder.
- When many people share a total: the total rounds up, each part rounds down.
- A split gives each written share its floor and sends the dust to one named place. A share written as zero receives
  exactly nothing.
- A total of amounts a caller names is added with a checked sum that has its own error.
- Narrow a number only through a checked cast with a named error, and never on a path a user needs in order to leave.
- Time is counted in seconds (`block.timestamp`), never in blocks.
- Amounts are raw token units end to end. Convert for display at the edge only.

## 5. Value movement

- One library is the only code that moves value. Everything else calls it.
- **Book what arrived.** Around every pull, read the balance before and after, and book the difference. A transfer that
  succeeds and delivers nothing is a failure (`NoFunds`).
- Every unit the contract holds is booked in exactly one named bucket. A bucket grows only by a measured pull or by a
  move out of another bucket, never by a bare write.
- Price and pay from what was booked, never from `balanceOf(address(this))` or `address(this).balance`: anybody can
  send the contract tokens or coin.
- Token calls go through one wrapper that accepts a token that returns nothing, refuses one that returns false, and
  refuses an address with no code.
- A read of `balanceOf` or `totalSupply` from which a value is priced or booked is strict: a token that does not
  answer stops the call (`BadAsset`).
- A function that takes native coin takes exactly the amount it needs; every other function takes none.

## 6. Calls that fail

- **A failed inner call reverts the whole transaction.** Whether a step that may fail is made is decided before the
  step, from state. It is never caught afterwards.
- A place where the contract goes on after a failed call exists only as an entry of a short written list. Each entry
  says: which call, why the failure is an outcome the caller could have chosen anyway, where the value rests after it,
  and who can try again.
- No `gasleft()`, no `{gas: N}`, no `.transfer()` or `.send()`, no decision that rests on why a call failed.
- A plug-in or a hook that fails never traps the holder: the holder's exit lands without it.

## 7. Entry points and re-entry

- Every function is one of four kinds: **entry point** (a user calls it), **callback** (a protocol the contract serves
  calls it), **internal body**, **read**. The kind decides what it may do.
- One lock covers every entry point, taken in one place. Keep it in transient storage and clear it before the function
  returns, so that a second call in the same transaction is not refused.
- Take every part off the books before the first payment. When a payout runs the payee's code, read the owner again
  after the last payout or write everything before the first.
- A callback answers only the protocol it serves, does as little as it can, and returns at once for an action the
  contract itself started.
- A batch serves each item exactly as its own call would, and an item named twice is refused.

## 8. Payouts

- Who is paid and where are two separate arguments: `(recipient, mode)`. A recipient of zero means the caller.
- A wallet that refuses its payment is credited a balance it can collect later, and the call lands. The refusal and
  the credit are both announced.
- A payee that nobody chose in the call (a fee receiver, the owner of a position somebody else settles) is credited,
  never pushed to: its wallet's code must not run in somebody else's transaction.
- What a call does not use goes back to whoever paid, to where it came from.
- The full exit depends on fewer things than any other entry point: no role, no feed, no reward step, no pause.

## 9. Roles and addresses

- Authorise by `msg.sender` only. Never `tx.origin`, never "the caller has no code".
- One function decides which addresses can own or receive something (it refuses the contract itself, its sister
  contracts, and any address everybody can act as), and every place an address is named calls it.
- Write down the most each role can take. Bound every setting in code, at the write. Hand a role over in two steps.
  Giving a role up has its own function and is not the same as freezing what the role controls.
- A change of a setting is a plain write that applies from the next use.

## 10. Storage

- One storage layout, declared once. Code that runs by `DELEGATECALL` shares it and declares none of its own.
- Pack into a word the flow already writes. Read a packed word once and write it once.
- No new storage slot on a frequent path without a measured line in the gas ledger: creating a slot is the most
  expensive thing a call does, and Glamsterdam prices it separately (state gas, EIP-8037).
- Erase a record that other people's calls would keep reading. Leave a record nothing can reach, and count on no
  refund for erasing.
- An id is never used twice.

## 11. Events

- Every state change emits an event, from one address, declared in one interface.
- One kind of event for one kind of fact, emitted from one place.
- An event carries what happened (the measured amount), never what was asked.
- Events carry enough to rebuild every list the contract does not keep.

## 12. Documentation and file layout

- Every external or public function carries `@notice`, `@param` and `@return`. The notice is the promise the tests
  hold the function to: one sentence, one reading.
- Internal and private functions carry a block too, with `@dev`: what the body does, what the caller must have checked
  before it, and what it leaves undone. Its next user reads that and not the body.
- An inline comment says why, never what: the reason of the order, of the rounding, of the check that looks missing. A line
  that repeats the code in words is taken out.
- "Never", "always", "only", "exactly", "cannot", "at most", "at least" and "every" make a sentence a promise. Write one only
  when a test holds it; `claims_map.py` lists them all with their tests.
- The same order in every contract: types, constants, immutables, storage, events, the constructor, modifiers, the entry
  points, the callbacks, the views, the internal functions. A heading comment opens each part of a long file. A reader then
  knows where to look, and two contracts can be compared side by side.
- One header block per file, saying what the file is and how its parts fit. Never two: the second drifts into
  describing code that no longer exists.
- Contracts by role in folders (`core/`, `periphery/`, `interfaces/`, `libs/`), each folder with a line per file in
  its README.
- A long run of statements without a comment is what makes a file unreadable. Keep the runs short.
- Nothing stays that nobody runs: a function, a parameter, a constant, an error or an import without a use is taken out
  (`check_dead_code.py` names them). A reader takes it for a rule of the contract.

## 13. What the code never does

| Never | Because |
| --- | --- |
| read or write an amount of gas | a fork changes the price of every operation |
| go on after a failed call, outside the written list | the caller chooses whether the inner call fails |
| price on a raw balance or a spot price | anybody can move both inside one transaction |
| authorise by `tx.origin` or by code size | accounts can carry code, and callers can be shared |
| walk a list a stranger can lengthen | the stranger decides when the call stops fitting in a block |
| count time in blocks | the time between blocks is scheduled to change |
| revert with a string | it cannot be matched, and it costs size |
| keep a lock or a mark in transient storage past the call | the next call of the same transaction meets it |
| round in the payee's favour | the remainder can be collected a million times |
| name a payee that nobody can act as | what it is paid can never move |
