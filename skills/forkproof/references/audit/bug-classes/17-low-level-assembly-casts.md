# Low-level code, assembly, casts and packed words

**What this file is for:** the bug classes of narrowed types, unchecked arithmetic, assembly, packed storage, decoding
of foreign answers, and of code that computes the same figure in two places.

**Open next:** [05-rounding-precision-units.md](05-rounding-precision-units.md) for the direction of a rounding,
[12-clones-proxies-storage.md](12-clones-proxies-storage.md) for storage layout, [the index](../bug-classes.md).

**Applies when:** your code has a cast to a narrower type, an `unchecked` block, an `assembly` block, a packed struct,
a hand-written port of another protocol's math, a view that computes what a call will do, or a `try`. Almost always at
least one.

**The section's lists.** Cyfrin `SOL-Basics-Type-1`, `SOL-Basics-Type-2`, `SOL-Basics-Math-3`, `SOL-Basics-Math-9`,
`SOL-Basics-Math-11`, `SOL-LL-*`; Trail of Bits `plugins/dimensional-analysis` (precision truncation); Hexens, the
assembly-in-transfer recipe. They raise the four classes of part 1 together. Repositories and licences are in
[ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "This skill": the class was added here, and no
firm's checklist is cited for it. "No single firm cited": the class sits in the area of the lists above, and no firm
is named for this exact shape.

## Contents

- [1. Casts, unchecked blocks, assembly, packed words](#1-casts-unchecked-blocks-assembly-packed-words)
  - [A narrowing cast never loses a value silently](#a-narrowing-cast-never-loses-a-value-silently)
  - [An `unchecked` block cannot wrap](#an-unchecked-block-cannot-wrap)
  - [Assembly reads and writes the bytes it means to](#assembly-reads-and-writes-the-bytes-it-means-to)
  - [Packed fields never overlap](#packed-fields-never-overlap)
- [2. Narrow fields that fill up](#2-narrow-fields-that-fill-up)
  - [A saturated clock does not switch a guard off unnoticed](#a-saturated-clock-does-not-switch-a-guard-off-unnoticed)
  - [A total is bounded where it is written, not only through its parts](#a-total-is-bounded-where-it-is-written-not-only-through-its-parts)
  - [Every store to a narrow field has the same check](#every-store-to-a-narrow-field-has-the-same-check)
  - [A checked bound leaves a way forward](#a-checked-bound-leaves-a-way-forward)
  - [The total is narrowed, not the amount that is added](#the-total-is-narrowed-not-the-amount-that-is-added)
  - [A sum of amounts the caller names is refused with a typed error](#a-sum-of-amounts-the-caller-names-is-refused-with-a-typed-error)
- [3. Decoding answers and reporting errors](#3-decoding-answers-and-reporting-errors)
  - [A reader that must not revert does not rely on `try`](#a-reader-that-must-not-revert-does-not-rely-on-try)
  - [A foreign answer is checked word by word before it becomes a narrow type](#a-foreign-answer-is-checked-word-by-word-before-it-becomes-a-narrow-type)
  - [Every refusal of the shipped build carries a reason](#every-refusal-of-the-shipped-build-carries-a-reason)
  - [A displayed amount uses the token's own decimals](#a-displayed-amount-uses-the-tokens-own-decimals)
- [4. Two computations of one figure](#4-two-computations-of-one-figure)
  - [A port of another protocol's math refuses what the original refuses](#a-port-of-another-protocols-math-refuses-what-the-original-refuses)
  - [A view answers wherever the call it mirrors lands](#a-view-answers-wherever-the-call-it-mirrors-lands)
  - [A quote runs every step its call runs, in the same order](#a-quote-runs-every-step-its-call-runs-in-the-same-order)
- [5. Automatic actions sized by a formula](#5-automatic-actions-sized-by-a-formula)
  - [Incoming money never slows an automatic action down](#incoming-money-never-slows-an-automatic-action-down)
  - [An automatic purchase receives something, or is not made](#an-automatic-purchase-receives-something-or-is-not-made)

## 1. Casts, unchecked blocks, assembly, packed words

### A narrowing cast never loses a value silently

**The property.** Every cast to a narrower type checks the value, or the code shows why it cannot exceed the type.

**How it breaks.** `uint128(amount)` keeps the low 128 bits. A deposit of `2^128 + 1` is booked as 1. The usual places
are timestamps in `uint40`, amounts in `uint128` and shares in `uint64`.

**How to test it.** For each cast, send the largest value of the type and one more. Assert the documented behaviour:
the typed refusal, or the largest value (saturation).

**Only with.** `cast`

**Raised by.** The section's lists.

### An `unchecked` block cannot wrap

**The property.** For every `unchecked` block a stated bound proves that no input reaches an overflow or an underflow.

**How it breaks.** The bound was true for the first caller. A second entry point calls the same internal function with
a value that nobody bounded.

**How to test it.** For each block write the bound as a comment, and fuzz the function against a checked copy of
itself over the whole input range each caller can produce. The two agree, or the unchecked one is never called there.

**Only with.** `unchecked`

**Proved by.** `MATH-4`

**Raised by.** The section's lists.

### Assembly reads and writes the bytes it means to

**The property.** Every offset, length and mask in an assembly block matches the layout it reads.

**How it breaks.** The block reads the length word as data, forgets the 4 selector bytes, reads a stale value from the
scratch space when a call returned fewer bytes than expected, or leaves dirty upper bits in a value that Solidity then
trusts.

**How to test it.** Write the same function in plain Solidity in the test, and compare the two over fuzzed inputs.
Include short, long and empty data, and values with every upper bit set.

**Only with.** `assembly`

**Raised by.** The section's lists.

### Packed fields never overlap

**The property.** Each bit of a packed word belongs to one field, and the documented positions are the real ones.

**How it breaks.** Two shifts overlap by a few bits. The error appears only when the lower field uses its highest
bits.

**How to test it.** Write every field at its largest value, one at a time, and read all the others: unchanged. Pack
and unpack fuzzed values and compare. Check the positions against the documented layout by reading the raw word with
`vm.load`.

**Raised by.** The section's lists.

## 2. Narrow fields that fill up

### A saturated clock does not switch a guard off unnoticed

**The property.** The date after which a saturated field stops protecting anything is known, documented and
acceptable.

**How it breaks.** A timestamp that is stored narrow saturates instead of reverting, so that exits stay possible.
Everything that is compared with it (a cooldown, a deadline, an expiry) stops working once the clock passes the
ceiling.

**How to test it.** Move the clock to one second before the ceiling and to one second after it, and run every
comparison that uses the field. Assert the behaviour you documented on both sides.

**Raised by.** No single firm cited.

### A total is bounded where it is written, not only through its parts

**The property.** The sum of many saturated parts fits in the word that stores the sum.

**How it breaks.** Each position's part is capped at half a word. The pool's total of all the parts has no cap of its
own: many parts together pass the word, the cast wraps, and every later subtraction of a part from the total
underflows.
**A design that removes it.** Bound the part, at the write, by the room that is left in the total (`max - (total -
own)`), and send the excess to a named place. The part keeps exactly what the total booked: one bound, not two. Or
widen the total.

**How to test it.** Raise the total to one unit under its top, then add an ordinary second part. Assert that the total
equals the sum and stands at the top, that the second part kept exactly the room that was left, that the excess is
where the documents say, and that every part can still leave. The control is the same life without the raise.

**Raised by.** No single firm cited.

### Every store to a narrow field has the same check

**The property.** If one write to a field is checked, all of them are.

**How it breaks.** The regular path uses a checked cast. The first-use path, or a correction path, casts bare. Past
the word the bare path stores a wrapped value, while the amount it debits is the full one.

**How to test it.** List every write to each narrow field. Test each one with a value one past the bound.

**Raised by.** No single firm cited.

### A checked bound leaves a way forward

**The property.** When a recurring step would pass a bound, the contract can still go on.

**How it breaks.** A step that everybody depends on (a new period, a rebase, a catch-up) reverts when its value does
not fit a narrow field. The input only grows, so once it is past the bound the step reverts for ever, and every call
that runs the step reverts with it.
**A design that removes it.** Cap the step and carry the rest to the next one, or refuse the input that would cross
the bound.

**How to test it.** Bring the input past the bound and run two consecutive steps: both land, and the rest is carried.
The control is one unit below the bound.

**Raised by.** No single firm cited.

### The total is narrowed, not the amount that is added

**The property.** A sum that does not fit raises the contract's own typed error.

**How it breaks.** The amount passes the check, and the addition of two narrow values reverts with the compiler's
panic.

```solidity
total += _toUint128(amount);                    // the sum can panic: Panic(0x11), not your error
total = _toUint128(uint256(total) + amount);    // the check covers the sum
```

**How to test it.** Bring the total to one unit under its top and add two units. Assert the typed error by its
selector.

**Raised by.** No single firm cited.

### A sum of amounts the caller names is refused with a typed error

**The property.** Two amounts whose sum passes 2^256 are refused like any other wrong argument.

**How it breaks.** A batch adds the caller's amounts with checked arithmetic before it compares the total with what
was sent. The addition reverts with `Panic(0x11)`. Nothing moves, but the refusal is outside the vocabulary that an
integrator's error handling knows.
**A design that removes it.** Compare each amount with what is still unpaid, so that nothing is added. Or check the
addition and raise the typed error.

**How to test it.** On every entry point and every view that sums amounts of the caller, send two amounts whose sum
passes 2^256: the typed error. The control is a sum that does not match the value sent, refused with the same typed
error.

**Raised by.** No single firm cited.

## 3. Decoding answers and reporting errors

### A reader that must not revert does not rely on `try`

**The property.** A best-effort read survives every answer that a foreign address can give.

**How it breaks.** `try token.decimals() returns (uint8 d)` catches a revert of the token. It does not catch the
failure of the decoding, which happens in the caller: an address without code, an empty answer, or a word that does
not fit `uint8` reverts the caller.

```solidity
function _tryDecimals(address token) internal view returns (bool ok, uint8 d) {
    (bool success, bytes memory data) = token.staticcall(abi.encodeWithSignature("decimals()"));
    if (!success || data.length < 32) return (false, 0);
    uint256 word = abi.decode(data, (uint256));      // always decodes
    if (word > type(uint8).max) return (false, 0);   // range checked by us, not by the decoder
    return (true, uint8(word));
}
```

The sketch copies the whole answer. For a callee that may answer with huge data, read one word in assembly instead
(see "The size of an answer is not the callee's choice" in
[16-external-calls-and-payments.md](16-external-calls-and-payments.md)).

**How to test it.** Point the dependency at an account without code, at a contract that returns nothing, one that
returns 31 bytes, one that returns a word with a high bit set, and one that reverts. The reader answers its default
each time.

**Raised by.** No single firm cited.

### A foreign answer is checked word by word before it becomes a narrow type

**The property.** A malformed answer of an untrusted contract raises the contract's own typed error.

**How it breaks.** The code guards against a revert and a short answer, and then decodes the words as a struct of
narrow types (`address`, `uint24`, `int24`). The decoder checks each word's range and reverts with EMPTY data when a
high bit is dirty.
**A design that removes it.** Decode the words as plain `uint256`, which always decodes. Check each one against its
type, and a signed one against the range you accept and not only against its width. Raise the typed error. Then build
the struct with plain casts.

**How to test it.** For each word of the struct, set a high bit, and set a value one past the width. Assert the typed
revert by its selector and that nothing was written. Fuzz raw words against the compiler's own decoder, called under
`try`: what it refuses is the typed error, and what it accepts builds the same struct. The control is the clean
answer, which lands.

**Raised by.** No single firm cited.

### Every refusal of the shipped build carries a reason

**The property.** The errors that callers and indexers see are typed errors, in the build that ships.

**How it breaks.** The build profile strips revert strings. An inherited helper uses `revert("...")` or `require(x,
"...")`, and in the shipped code it reverts with empty data.

**How to test it.** Search all compiled sources, dependencies included, for string reverts. Run the refusal tests on
the profile that ships, and assert the revert data.

**Raised by.** No single firm cited.

### A displayed amount uses the token's own decimals

**The property.** Every renderer, metadata function and event consumer formats an amount with the decimals of its
token.

**How it breaks.** An on-chain image or description divides every amount by 10^18. A position of 5 units of a
6-decimal token is shown as almost nothing.

**How to test it.** Render a position of a 6-decimal and of a 26-decimal token and compare the text with the expected
figure.

**Raised by.** No single firm cited.

## 4. Two computations of one figure

### A port of another protocol's math refuses what the original refuses

**The property.** For every input, the copy and the original give the same result or both refuse.

**How it breaks.** The original adds with checked arithmetic and the port adds inside `unchecked`. The port accepts an
input that the original refuses, and quotes a price for it.

**How to test it.** Compare the port line by line with the original's checked operations. Fuzz the port against the
original's compiled code, with inputs drawn close to the overflow edges.

**Raised by.** No single firm cited.

### A view answers wherever the call it mirrors lands

**The property.** A view uses the same arithmetic as the call, so it does not revert or differ where the call pays.

**How it breaks.** The call computes `a * b / d` with a 512-bit intermediate result, and the view computes it in plain
256 bits. At the largest values the call accepts, the view reverts.
**A design that removes it.** One internal function that both of them use.

**How to test it.** Bring every figure to the largest value that the entry points accept. Read the view, then make the
call: they are equal.

**Raised by.** No single firm cited.

### A quote runs every step its call runs, in the same order

**The property.** A quote that promises "what the call pays" answers from the state that each step of the call leaves.

**How it breaks.** The exit first collects fees, reinvests a part of them into the position, and then removes a
fraction of it. The quote takes the fraction of the position as it is stored now and answers less than the call pays.
The same holds for a vested withdrawal: a harvest that reinvests first raises what the vested share takes.

**How to test it.** Read the quote, then make the call from the same state, for partial and full exits, with a harvest
that can reinvest and with one that cannot. Compare every output to the unit.

**Raised by.** No single firm cited.

## 5. Automatic actions sized by a formula

### Incoming money never slows an automatic action down

**The property.** A stream of small payments cannot delay or stop what the contract would do without it.

**How it breaks.** A pacing rule rescales its clock at every incoming payment, with the good intention that a deposit
must not raise what may be spent now. A donor, or an ordinary stream of income, then resets it again and again, and
the action never becomes due.

**How to test it.** Run the same life with and without a stream of payments, from one raw unit to very large ones, at
random seconds and in the very second of the action. Every action that the quiet life makes is made in the other one
too.

**Raised by.** No single firm cited.

### An automatic purchase receives something, or is not made

**The property.** No purchase spends its budget and receives zero units.

**How it breaks.** The decision before the purchase allows "the price of what it receives, plus one unit of rounding".
When one raw unit of what is bought is worth more than the whole budget (a token with few decimals, the tail of a
shrinking budget), a purchase that receives nothing passes the check. The budget is spent, and whoever carries the
action pays its gas.

**How to test it.** Give the action a budget worth less than one raw unit of the bought token: no purchase is made and
nothing is spent. The control has a budget worth more than one unit, and buys.

**Only with.** `trade`

**Raised by.** No single firm cited.
