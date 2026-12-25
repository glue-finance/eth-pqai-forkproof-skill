# Contract conventions

How the contracts of this project are written. The same thing is done the same way everywhere: a reviewer who has
read one function can then predict the next, and what breaks the pattern stands out. The reason behind each line, and
what goes wrong without it, is in `references/design/` of the forkproof skill.

## One way, one body

- When two paths do the same thing (a pull, a payout, a guard, a fallback), they call one function. Before writing a
  body, search for the one that exists.
- Same failure, same error. Same announcement, same event shape. Same kind of argument, same name, order and meaning.

## Errors

- Custom errors only, declared once in one file and imported by name. Never `require(cond, "string")` or
  `revert("string")`.
- Pick the error by what went wrong, from the project's short shared list: the caller may not (`Unauthorized`), an
  argument is malformed (`BadInput`), the target forbids it now (`BadState`), the asset is not accepted or does not
  answer (`BadAsset`), the money came up short (`NoFunds`), the result is under the caller's minimum
  (`SlippageExceeded`), the deadline passed (`Expired`), the lock is held (`Reentrancy`).
- A new failure belongs in one of them. Add an error only when a caller would act differently on seeing it.
- Every entry point refuses in the same order: the kind of the thing named, its state, the caller, the arguments.
- Refuse a value that is out of range. Never replace it or trim it.

## Math

- Multiply-then-divide through a 512-bit intermediate, with a floor form and a ceiling form. Never `a * b / d` on
  token amounts.
- Fees round up. Payments round down. Beside every division, a comment says who gains from the remainder.
- A split gives each written share its floor and sends the dust to one named place.
- Narrow a number only through a checked cast with a named error, and never on a path a user needs in order to leave.
- Time is counted in seconds, never in blocks.

## Value

- One library is the only code that moves value.
- Book what arrived: measure the balance around every pull, and treat a transfer that delivers nothing as `NoFunds`.
- Every unit the contract holds is booked in exactly one named bucket. A bucket grows only by a measured pull or by a
  move out of another bucket.
- Price and pay from what was booked, never from the contract's raw balance of a token or of the native coin.
- A read of a token's balance or supply from which a value is priced or booked is strict: no answer stops the call.
- A function that takes native coin takes exactly what it needs; every other function takes none.

## Calls that fail

- A failed inner call reverts the whole transaction. Whether a step that may fail is made is decided before the step,
  from state; it is never caught afterwards.
- A place where the contract goes on after a failed call exists only as an entry of `audit/FORK-EXPOSURE.md`, section
  3, with the reason the failure is an outcome the caller could have chosen anyway, where the value rests, and who
  can try again. A new such place is a decision of the code's owner.
- No `gasleft()`, no `{gas: N}`, no `.transfer()` or `.send()`, no decision that rests on why a call failed.

## Entry points

- One lock covers every entry point. It is kept in transient storage and cleared before the function returns.
- Take every part off the books before the first payment.
- A callback answers only the protocol it serves and does as little as it can.
- Authorise by `msg.sender` only. Never `tx.origin`, never "the caller has no code".

## Payouts

- Who is paid and where are two separate arguments. A recipient of zero means the caller.
- A payee nobody chose in the call is credited a balance it collects later, never pushed to.
- The full exit depends on fewer things than any other entry point: no role, no feed, no reward step, no pause.

## Roles

- Write down the most each role can take. Bound every setting in code, at the write. Hand a role over in two steps.
- No call walks a list a stranger can lengthen, and a limit is filled only by the person it limits.

## Storage and events

- One storage layout, declared once. No new slot on a frequent path without a measured line in `audit/GAS-COSTS.md`.
- Every state change emits an event that carries what happened (the measured amount), never what was asked.

## Documentation

- Every external or public function carries `@notice`, `@param` and `@return`. The notice is one sentence with one
  reading: it is the promise the tests hold the function to.
- One header block per file. Never two.
- An internal function carries a block too, with `@dev`: what it does, and what its caller must have checked before it.
- An inline comment says why, never what the line does.
- The same order in every contract: types, constants, immutables, storage, events, the constructor, modifiers, the entry
  points, the callbacks, the views, the internal functions.
- Nothing stays that nothing uses: `check_dead_code.py` names it.

## When the design departs from a line above

That is allowed. Write an entry in `audit/WHY.md`: what the code does, what goes wrong without it, and what the choice
leaves open by design.
