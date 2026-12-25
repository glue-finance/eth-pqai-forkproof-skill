# 3. External calls and failed calls

**What this file is for:** the design lessons to apply when the contract calls code it did not write, or goes on after
a call that failed. Each one says what goes wrong without it and how to check it in your own code. **Open next:**
[../principles.md](../principles.md) for the other groups, and [../../audit/bug-classes.md](../../audit/bug-
classes.md) for the same ground seen from the attacker's side.

17 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- A failed inner call reverts the whole transaction, except at a short written list of places
- Never read the gas that is left, and never write an amount of gas
- Never decide anything from a guess about why a call failed
- Decide whether to make a step before making it, from state
- Skip an optional step that the called protocol would refuse, and let the withdrawal land
- Every tolerated failure states where the value rests and who can try again
- Tolerate a failure only where the caller who can cause it leaves nobody else with less
- Anybody can retry a step that was set aside, and the retry pays nobody
- The fallback comes last: every call tries the real action first
- A plug-in that fails never traps the holder
- If you write a plug-in for another protocol, decide first and write afterwards
- Bound what a plug-in's answer can do before you use the answer
- Promise nothing about code that uses up all the gas it is given
- Put the code that calls contracts you do not know outside the contract that holds everybody's money
- Give an outside contract the exact amount of this call, and no standing approval
- Measure your balance around an outside contract that could send the money back
- Do not repeat a limit that the called protocol already enforces: write down where users meet it

## A failed inner call reverts the whole transaction, except at a short written list of places

**Without it.** Each caught failure is one more state in which part of the work is done and part is not, and nobody
has decided what that state means.

**How to check.** Grep for `try`, for `.call(` with an unchecked result, and for low-level helpers that return a
success flag. Each hit has a line in the project's list that says why it goes on, or it is changed to revert.

## Never read the gas that is left, and never write an amount of gas

**Without it.** A fixed gas number breaks at the next change of Ethereum's prices and strands honest calls. A branch
on the gas left lets the caller choose the branch, because the caller sets the gas limit.

**How to check.** Grep for `gasleft()`, `{gas:`, `.transfer(` and `.send(` on an address, and for constants that hold
gas amounts. There is none.

## Never decide anything from a guess about why a call failed

**Without it.** A rule such as "it failed because the caller sent too little gas" can be steered: the caller picks a
gas limit that makes the guess come out wrong, and a protection is skipped.

**How to check.** Read each failure branch. It uses only the fact that the call failed, never a reason that it worked
out from gas or from the size of the answer.

## Decide whether to make a step before making it, from state

**Without it.** A contract that tries a step and catches its failure lets a caller choose the outcome, by choosing how
much gas the step receives.

**How to check.** For each step that may be skipped, find the decision. It reads stored state or simulates the step
before the step starts. Run the call at many gas limits: at each limit the same decision is taken, or the whole call
reverts.

## Skip an optional step that the called protocol would refuse, and let the withdrawal land

**Without it.** A vault that reinvests fees before each withdrawal asks a pool to take liquidity it has no room for.
The pool reverts, and the withdrawal reverts with it.

**How to check.** For each optional step on the way to an exit, list the refusals of the protocol it calls and find
the test your code makes for each one. Force each refusal in a test: the exit lands without the step.

## Every tolerated failure states where the value rests and who can try again

**Without it.** After a caught failure nobody knows whether the money was paid, is waiting or is lost, and nothing
ever completes the step.

**How to check.** For each place that goes on after a failure, write three answers: what changed, where the value is,
and which entry point finishes the step later. A test reaches the state and uses that entry point.

## Tolerate a failure only where the caller who can cause it leaves nobody else with less

**Without it.** Any tolerated step can be made to fail by its caller, who sends too little gas. If other people pay
for that failure, anyone can make them pay.

**How to check.** For each tolerated step, run the call with just too little gas for that step. Compare what every
other user owns and is paid with a run in which the step worked: nobody has less.

## Anybody can retry a step that was set aside, and the retry pays nobody

**Without it.** Units set aside after a refused burn stay there for ever, or only while one privileged person is
willing to act. A paid retry gives a reason to cause the failure first.

**How to check.** Set a step aside in a test, repair the token, then retry from a stranger's address. The step
completes, the stranger receives nothing, and a retry while the token still refuses changes nothing.

## The fallback comes last: every call tries the real action first

**Without it.** A pause of one hour teaches the contract to use the fallback for ever. "Burned" units then pile up in
a place where they still exist.

**How to check.** Make the token refuse once, then accept. The next call does the real action, not the fallback.

## A plug-in that fails never traps the holder

**Without it.** A token's own redemption hook that breaks, or that its issuer breaks on purpose, holds every holder's
money.

**How to check.** Replace the plug-in by one that reverts, one that answers nothing and one that answers garbage. The
user's exit lands without the plug-in's effect. A veto counts only when the plug-in ran and said so.

## If you write a plug-in for another protocol, decide first and write afterwards

**Without it.** A caller can send just enough gas for the host and too little for your new records. Your code fails,
the host goes on, and your rule or your fee is skipped for that call.

**How to check.** Call the host at every gas limit a user can choose. The veto and the fee hold at each limit at which
the call lands. Prefer writes to storage slots that already exist.

## Bound what a plug-in's answer can do before you use the answer

**Without it.** A fee hook that answers more than 100%, or one short word of garbage, takes the whole payment or
breaks the arithmetic after it.

**How to check.** Fuzz the plug-in's answer over its whole width and length. The amount it takes is never above the
part it was asked about, and an answer that is malformed or out of range takes nothing.

## Promise nothing about code that uses up all the gas it is given

**Without it.** A document that promises "the payout always lands" is false for a wallet that burns its gas, and code
that tries to keep the promise starts reading gas.

**How to check.** Run each payout against a callee that burns everything, at several gas limits. Assert one of two
outcomes at each: the call reverts whole and nothing moved, or it lands in the state that a plain refusal leaves.

## Put the code that calls contracts you do not know outside the contract that holds everybody's money

**Without it.** A fault in a module that sells unknown tokens through outside markets stands next to every user's
deposit.

**How to check.** The module is its own contract. It uses the same public entry points of the core as anyone, and the
core stores no address, role or allowance of it. Assume the module is hostile: only the money waiting inside it can be
lost.

## Give an outside contract the exact amount of this call, and no standing approval

**Without it.** A router with an open approval can take the next user's money, also years later.

**How to check.** Grep for `type(uint256).max` in approvals and for allowances that are left above zero after a call.
In a test, a hostile router tries to pull more than it was given.

## Measure your balance around an outside contract that could send the money back

**Without it.** A sweep that pays its caller a fee pushes the tokens to a router, the router returns them, and the
caller sweeps again. After enough rounds the whole amount was paid out as fees.

**How to check.** Use a router that returns all, part or one unit of what it was given inside the call. The whole
action reverts, because the balance grew while the router ran.

## Do not repeat a limit that the called protocol already enforces: write down where users meet it

**Without it.** A second check refuses the same calls one step earlier and adds code to every call, for amounts that
no real token reaches.

**How to check.** For each limit of a protocol you call, look for a copy in your code. Remove the copy, and name the
limit and its effect in the project's list of known limits.
