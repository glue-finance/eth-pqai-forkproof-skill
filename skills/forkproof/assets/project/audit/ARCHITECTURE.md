# Architecture

**What this file is for:** how the contracts fit together, for somebody who has not read them: what each one is for, who
calls whom, what is stored and who writes it, where value rests, and the path of each kind of call.
**Open next:** [`SECURITY.md`](SECURITY.md) for what the contracts promise, [`WHY.md`](WHY.md) for the reason behind each
choice, [`ATTACK-MAP.md`](ATTACK-MAP.md) for the attacks that were tried.

`init.py` filled the tables from the code, on the day it made this file. Read each row against the code and correct it.
`not answered yet` marks what a scan cannot know; replace it. This file states what is true of the code today, with no
history. `check_docs.py` names a function that stands here and is gone.

## 1. The contracts

One row for each contract, library and interface of the source folder.

{{contracts}}

## 2. Who calls whom

A row is one contract that calls another, with the functions the calls stand in. A call through an address the contract
was given names the interface it is made through: what stands behind it is in [`DEPENDENCIES.md`](DEPENDENCIES.md).

{{calls}}

## 3. Storage

Every stored variable, and every function that writes it. Two functions in one row change the same state: compare their
guards and the order in which they write.

{{storage}}

## 4. Where value rests

At any moment each unit the contracts hold belongs to somebody. Say in which variable it is booked, and what a unit that
nobody booked becomes (tokens somebody sent with no call). The scan sees a pull and a payment; value that another contract
sends in the middle of a call is a row for you to add.

{{value}}

## 5. The path of each call

For each kind of call that moves value, the steps in the order the code runs them: what is refused, what is read, what is
written, what is called outside, what is announced.

{{flows}}

## 6. Sizes and gas

No figure is typed here. `check_sizes.py` prints the size of every contract against the limits of the chain, and
`GAS-COSTS.md` holds the gas of every user flow, measured under Glamsterdam's rules.
