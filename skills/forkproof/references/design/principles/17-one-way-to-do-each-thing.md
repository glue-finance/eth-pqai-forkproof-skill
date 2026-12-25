# 17. One way to do each thing

**What this file is for:** the design lessons to apply when two places of the code do the same job. Each one says what
goes wrong without it and how to check it in your own code. **Open next:** [../principles.md](../principles.md) for
the other groups, and [../../audit/bug-classes.md](../../audit/bug-classes.md) for the same ground seen from the
attacker's side.

4 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- Every place that does the same thing runs the same function
- A variant is a setting of the same record, not a second copy of the rules
- The same kind of argument has the same name, order and meaning everywhere
- Each file describes itself once, and each external function says what it does, takes and returns

## Every place that does the same thing runs the same function

**Without it.** Two versions of one rule drift apart: one rounds up and the other down, one checks the payee and the
other does not. An attacker looks for exactly that difference.

**How to check.** Before writing a new function, grep for the existing one. For each of pay, pull, burn, mint, harvest
and refuse, name the one function that does it. A body that two modules need is an internal function that both
compile.

## A variant is a setting of the same record, not a second copy of the rules

**Without it.** A position with no lock period, built as a kind of its own, needs its own copy of every rule for fees,
exits and transfers, and the copies drift.

**How to check.** For two similar products, list the rules that differ. If the list is short, make them one record
with a setting: a lock with a schedule of one second is an ordinary position.

## The same kind of argument has the same name, order and meaning everywhere

**Without it.** One function takes the recipient first and another the mode first. An integrator swaps them once, and
the money goes to the wrong place.

**How to check.** Print the signatures of all entry points side by side. The arguments that recur (id, asset, amount,
recipient, mode) come in one order, results of one kind have one shape, and the same choice exists on every function
that needs it.

## Each file describes itself once, and each external function says what it does, takes and returns

**Without it.** A second description of the same file drifts into describing an older design, and the reader cannot
tell which one is current.

**How to check.** One header for each file. Every external function has its own `@notice`, `@param` and `@return`. A
script fails when one is missing.
