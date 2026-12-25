# 12. Storage, gas and size

**What this file is for:** the design lessons to apply when you add storage, split a contract for size, or measure
gas. Each one says what goes wrong without it and how to check it in your own code. **Open next:**
[../principles.md](../principles.md) for the other groups, and [../../audit/bug-classes.md](../../audit/bug-
classes.md) for the same ground seen from the attacker's side.

11 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- Move out of the main contract only code that moves no funds
- Code that runs by DELEGATECALL shares one storage layout that is declared once
- Erase a record that other people's calls would keep reading
- Leave a record that nothing can reach any more, and count on no refund for erasing
- Create no new storage slot on a frequent path without measuring it
- Read a packed word once and write it once
- Measure gas on the rules your contract will live under, with a real engine
- Price each call as a transaction of its own, and test left-over transient state with several calls in one
- Measure the largest call that each entry point can be asked to make
- Decide the oldest fork you ship on, and hold every size limit to it
- Read the list of known bugs of the exact compiler version you fix

## Move out of the main contract only code that moves no funds

**Without it.** Code that is split away to save bytes takes a part of the custody with it, and the money is handled in
two places.

**How to check.** List what each split-out library or contract can do. The ones that were split for size only read and
compute: no storage write, no call that carries value and no transfer appears in their built bytecode.

## Code that runs by DELEGATECALL shares one storage layout that is declared once

**Without it.** Two libraries with their own idea of the slots write over each other's data, in the main contract's
storage.

**How to check.** One file declares the layout at one namespaced slot (ERC-7201). No library declares a state variable
of its own. A test pins the layout, so that a moved field turns it red.

## Erase a record that other people's calls would keep reading

**Without it.** An item that was removed from a list stays in the slots that every later settlement walks, and
strangers pay for it for ever.

**How to check.** For each record that can end, ask whose later calls read it. If the answer is "other people's", the
call that ends it erases it. Measure the frequent call before the item was added and after it was removed.

## Leave a record that nothing can reach any more, and count on no refund for erasing

**Without it.** The closing call pays to clear slots that no function reads. A cost plan that needs the refund is
wrong when the refund changes.

**How to check.** For each record left behind, show that no id leads to it. Every published cost is the one before
refunds.

## Create no new storage slot on a frequent path without measuring it

**Without it.** Under EIP-8037 (scheduled for Glamsterdam) a new slot costs 97,920 of state gas besides its write. A
design that opens a slot for each user action pays that on every action.

**How to check.** Count the slots that go from zero to a value in each frequent call. Each one has a line in the gas
ledger. Look for a word that the call already writes and that has free bits.

## Read a packed word once and write it once

**Without it.** Fields of one slot that are written one by one cost several reads and writes. A function that runs
between them reads a word that is half updated and writes an old field back.

**How to check.** On the frequent path the word is loaded once, changed in memory and stored once, only if it changed.
All writers use the same pair of functions, and none runs between another's load and store. A test pins the bit
positions.

## Measure gas on the rules your contract will live under, with a real engine

**Without it.** Figures from today's prices, or from a spreadsheet of tomorrow's, are wrong on the day the chain
changes.

**How to check.** The test configuration names the fork. Every published figure comes from a call that was run on that
fork's engine, and the ledger says which engine and version.

## Price each call as a transaction of its own, and test left-over transient state with several calls in one

**Without it.** A gas figure taken in the middle of a long test misses the cost of cold storage and of the transaction
itself. A suite that isolates every call never sees a transient mark that one call leaves for the next.

**How to check.** Gas tests run isolated, one transaction for each call. The tests that look for left-over transient
state run several calls in one transaction. Each test says which of the two it is.

## Measure the largest call that each entry point can be asked to make

**Without it.** An ordinary call fits easily, and nobody knows at which size it stops fitting under the limit for one
transaction (16,777,216 regular gas, EIP-7825).

**How to check.** For each argument that can grow (a list, a time asleep, a number of ticks crossed), raise it until
the call no longer fits, and publish the number. Each entry point has a way to do the work in smaller parts.

## Decide the oldest fork you ship on, and hold every size limit to it

**Without it.** A contract built for the larger limit cannot be deployed on a chain that has not upgraded. One cut
into many pieces for the old limit has more calls between contracts, each with its own risk.

**How to check.** A script fails the build when a runtime or an initcode is above the limit of the oldest fork you
support: 24,576 bytes of runtime before Glamsterdam, 65,536 of runtime and 131,072 of initcode under EIP-7954
(scheduled for Glamsterdam). Check that a block of the target chain can hold the gas of your largest deployment.

## Read the list of known bugs of the exact compiler version you fix

**Without it.** A listed bug that your code triggers ships in a contract that nobody can change.

**How to check.** For the version in the build settings, write down each listed bug and why it does not reach your
code: the feature is not used, or the fixed compiler gives the same bytes.
