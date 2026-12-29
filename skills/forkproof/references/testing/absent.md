# The two tests a script writes

**What this file is for:** a test that says "this app has no price feed, no loan, no vote", and a test that exchanges
two arguments of a call and writes every setting at its two ends. A script writes each of them from your own build,
runs it, and says what it could not decide.
**Open next:** [rules.md](rules.md) for the tests you write yourself, and [framework.md](framework.md) for the order.

Both need Foundry: they read the build with forge's own cheatcodes. In a project without `foundry.toml` each script says
so and writes nothing.

| Command | It writes | Ids |
| --- | --- | --- |
| `python3 <skill>/scripts/absent.py . --write` | `Absent.t.sol` | `ABS1` to `ABS39` |
| `python3 <skill>/scripts/arguments.py . --write` | `Arguments.t.sol` | `ARG1` to `ARG4` |

Without `--write` each prints what it found and changes nothing. With `--check` it exits 1 when the file that is there
is not the one the script would write today. The file goes beside your unit tests, its kit (`Compiled.sol` and
`Absent.sol` or `Arguments.sol`) into your test kit. A file somebody else wrote is never written over. The letters of the
ids change (`ABSENT1`, `ARGS1`) when another test of yours has them already.

A generated test may read your build and your contracts. When it runs tests of yours, it may also read what your own tests may read, and
never write: the line above its contract says which files. A key, an environment file, a page git ignores and the ledger of the findings
are never on it, also when your own list covers the whole repository. A test of yours that needs one of them, that writes a file, or that
forge cannot create inside another test, is left out, and another one is taken.

## Three answers, and never a fourth

- **Passed**: everything was looked at, and it holds.
- **Failed**: the code changed. The message names the contract, the function and the byte, and the command that writes the
  lists again. When you added the part on purpose, that is no fault of the code: run the command.
- **Skipped, with the reason**: not decided. Something could not be looked at, or waits for you. A test that could not look
  never passes.

## A part the app does not have

A sentence "there is none" is true on the day it is written. This test is red on the day somebody adds the part. A part gets a
test when the reader of the sources finds no trace of it, and the compiled code holds none of what says it (`data/parts.json`: the
functions of its standards and its best-known contracts, a few other numbers, the instructions only it needs). For each:

- **Nobody answers it.** Every contract that ships is asked for each of those functions, and answers as it answers a number that
  is no function. The contracts your own tests create in `setUp`, or place at an address there (`deployCodeTo`, as for a Uniswap v4
  hook), are asked while they run (`ABS5`).
- **Nobody asks it.** No code that ships holds the four bytes of one of those functions. The compiler writes them in three
  forms (four bytes, four bytes inside a longer number, a number without its low zero bits that is shifted back), and the
  search walks the code instruction by instruction and knows all three.
- **The lists are closed** (`ABS1` to `ABS4`): the contracts, their functions that change state, the outside files they are
  compiled with, and what they call while your own tests run. A part under a name nobody knows turns one of these red.
- **The search is tried** (`ABS6`, `ABS7`) on each function planted in each form, and on what your contracts do hold.

What it does not see, and says: a contract that only a deploy script creates; a number the code puts together while it runs, in a
call that no test of yours makes. A contract that hands on the calls it does not know (a proxy) answers more than its own code
says. `ABS5` then has to find one that runs: one your tests create or place in `setUp`, or one you name in `_live()`.

## Two arguments exchanged, and both ends of a setting

A script can read from the build which functions take two arguments of one type, and which numbers a person writes into a
setting. It cannot invent a call that works. So the test takes the calls from your own tests: it creates one of your suites, puts
in front of each contract of the app one that hands every call on, and tries each call it sees in other forms first. Every trial
is undone, and your test goes on with its own call.

- **`ARG1`**: the list of those functions is closed. A function added later turns it red.
- **`ARG2`**: the call with two arguments exchanged is refused, or leaves exactly the same. One that lands and leaves something
  else waits for you: refuse it in the contract, or write one line into `_explained()` that says why nobody is harmed. One
  that was refused when the file was written, and lands today, is red.
- **`ARG3`**: each number is accepted at its lowest and its highest value and refused one past each. The script finds the two
  ends and writes them into the file. It prints beside them the line of the code that says a limit, and says when that line
  is not the end it found. Read them: an end you did not expect is the finding. When one moves, the test is red.
- **`ARG4`**: the same trials on a contract whose answers are known.

`ARG2` is there when a function takes two arguments of one type, `ARG3` when one takes a number a person sets. When no function of
the app does either, the script says so and writes no file.

The answers hold for the calls your tests make. An exchange that is refused there, because an account has no balance for instance, can land
for a caller who has one: three of your tests are looked for in each function, and one landing is enough to be named.

A function that no test of yours calls is named as not tried. Write an ordinary test that calls it, with two different values, and
run the script again. A number inside a list of the call is named too, and is not tried. The ends are the ones in the state your
test made, with the other arguments as they were there.

## Your lines

Between the two marks `yours`, once near the top and once near the end, the file is yours, and it is kept when the file is written
again: `_live()` and `_alsoAsks()` in `Absent.t.sol`, `_explained()` in `Arguments.t.sol`. A change anywhere else stops the script,
which then says so and writes nothing.
