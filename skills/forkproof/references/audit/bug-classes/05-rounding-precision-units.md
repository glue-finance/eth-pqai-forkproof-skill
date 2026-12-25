# Rounding, precision and units

**What this file is for:** the bug classes of arithmetic: which way each division rounds, who keeps the last unit,
what unit each number is in, and what happens when a result rounds to zero.
**Open next:** [06-share-vault-economics.md](06-share-vault-economics.md) (rounding turned into money), then
[../../testing/assertions.md](../../testing/assertions.md) (exact values, and bounds with their direction).

**Applies when:** your contract divides, applies a percentage, converts between shares and assets, or handles tokens
of different decimals.

**The section's lists.** Trail of Bits (`plugins/dimensional-analysis`,
`skills/dimensional-analysis/references/bug-patterns.md` and `common-dimensions.md`); Cyfrin (`SOL-Basics-Math-1` to
`12`, `SOL-Heuristics-10` and `17`); QuillShield (`plugins/input-arithmetic-safety/references/precision-patterns.md`);
Pashov (`math-precision-agent.md`, `numerical-gap-agent.md`,
`fizz/agents/invariant-discovery/roundtrip-rounding-analyst.md`); Panther (`defi/defi-math-precision.md`).
Repositories and licences are in [ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "No single firm cited": the class sits in the area
of the lists above, and no firm is named for this exact shape.

**The oracle of every test here is independent.** Compute the expected value in the test with your own reference math
(`test/kit/Reference.sol`), never with the library the contract uses: a shared bug would agree with itself.

## Order, direction and units

### Multiply before you divide, with room for the product

**The property.** A formula loses at most one rounding, at its last division, and its product does not overflow.

**How it breaks.** `amount / total * reward` loses everything under one whole `total`. `amount * reward / total` with
plain `uint256` reverts when the product passes 256 bits, although the result would fit.

**How to test it.** Fuzz each formula against the independent reference over its whole admitted domain, the largest
supply and the largest price included, and assert equality to the unit. Control: a hand-computed case with small
numbers.

**Raised by.** The section's lists.

### Each division rounds against the party who can repeat it

**The property.** Every rounding has a stated direction: what the user receives rounds down, what the user owes rounds
up, and a round trip never profits.

**How it breaks.**
- `withdraw(assets)` computes the shares to burn rounding down: a user takes one unit of assets for zero shares, as
  often as they like.
- A fee is rounded down, so a small enough amount pays none.
- A conversion used in both directions shares one rounding.

**How to test it.** For every pair of opposite operations (deposit and withdraw, wrap and unwrap, borrow and repay)
fuzz a round trip and assert `out <= in`. Assert the exact floor or ceiling of each formula against the reference. For
a cut of one unit, assert what the fee takes and what is left. Control: amounts that divide exactly, where nothing is
lost.

**Raised by.** The section's lists.

### Many small operations pay no more than one large one

**The property.** Splitting an operation into parts never gives a user more than doing it once, and what the parts
lose together has a stated bound.

**How it breaks.** Each of a thousand claims rounds one unit in the user's favour; or each settlement throws a
remainder away, and a stranger who settles every block destroys a visible part of everybody's rewards.

**How to test it.** From one snapshot, run the aggregate operation and, on a revert to the snapshot, N parts of it.
Assert that the parts together are at most the aggregate, and that the difference is at most N units (or your bound).
Then let a stranger do the splitting and assert what the others lose. The aggregate run is the control.

**Raised by.** The section's lists.

### A fee is computed on the quantity the documents name

**The property.** The base of each percentage is the one written in the documents: gross or net, assets or shares,
profit or principal.

**How it breaks.** The document says "1% of the redeemed amount" and the code takes 1% of the shares burned, at a
price that has moved. Or a fee on profit is taken from the whole balance.

**How to test it.** Compute the fee from the documented sentence, in the test, with numbers for which gross, net,
assets and shares are all different. Assert equality, rounded the documented way. Numbers for which two bases agree
prove nothing. Control: a fee rate of zero, where the user receives the gross.

**Raised by.** The section's lists.

### Every number carries its unit, and only equal units are added

**The property.** A raw amount is never added to or compared with a share amount, a price at one scale with a price at
another, seconds with periods, or a fraction of `1e18` with a percentage.

**How it breaks.** A scaling factor is missing or applied twice; a duration in days is compared with a timestamp
difference; a basis-point value reaches a function that divides by `1e18`.

**How to test it.** Write the unit of every variable next to its declaration and check each line of arithmetic for its
units, by hand or with a tool of dimensional analysis. Then run the main life with a token of 6 decimals and one of
18, and with a period that is not one day: a wrong unit that hides at 18 decimals shows there. The 18-decimal run is
the control.

**Raised by.** The section's lists.

## Admission and dust

### An admission check reads the value, not the presence

**The property.** A check on an asset's parameter reads the parameter, bounds it, and refuses when it cannot be read;
every entry point reads the same answer.

**How it breaks.** "Does `decimals()` answer?" admits a token whose value the rest of the system cannot carry, and an
address with no code answers every low-level probe with success.

**How to test it.** Run the widest admitted value through the whole life of the app: that is the control. One past it,
an address with no code, a token that reverts and a token that answers short are refused with the typed error at every
entry point that admits an asset.

**Raised by.** No single firm cited.

### The remainder of a split goes to a named party

**The property.** An amount split by several shares, each rounded down, is paid out whole: one named party receives
the remainder, and a share written as zero receives exactly zero.

**How it breaks.**
- 1/3 and 2/3 of an amount are each rounded down, and one unit stays in the contract and in no book.
- "The rest" goes to a party whose own share is zero. The shares sum to 100%, the documents say this party receives
  nothing, and it receives the dust of the roundings: one unit that then costs a whole transfer.

**How to test it.** Split 1/3 and 2/3 of an amount that does not divide, and assert that the parts sum to the whole.
Split with shares that sum to exactly 100% and assert that the rest is zero. Put a zero share beside a non-zero one
and assert that it receives zero. Control: an amount that divides exactly.

**Raised by.** No single firm cited.

### A bound of "one unit" is restated in what a unit is worth

**The property.** Every "at most one raw unit" in the documents and tests is acceptable at the smallest number of
decimals the app admits.

**How it breaks.** One raw unit is dust at 18 decimals, a hundredth of a token at 2 and a whole token at 0. A rounding
of one unit per call is then a price, and somebody can collect it.

**How to test it.** Run each rounding bound again at the lowest decimals your app admits. Ask who receives the unit
and how often they can make it happen, and compare the sum with the cost of the calls. If your app refuses tokens of
few decimals, the refusal is the test. The same run at 18 decimals is the control. Lead your report with the token
shapes that exist, not with the extreme.

**Raised by.** No single firm cited.

### A quote rounds where the execution rounds, in the same order

**The property.** A view that promises the figure of an execution applies the same roundings in the same order.

**How it breaks.** The view computes `a * b * c / (d * e)` with one rounding and the execution computes two divisions,
one after the other: they differ by a unit, and an integrator who passes the quote as a minimum amount is refused. The
first call of all, on an empty pool, is where the difference usually shows.

**How to test it.** Fuzz quote and execution from the same state and assert equality to the unit. Include the FIRST
call on a fresh deployment, not only a warmed-up one. Control: the second call.

**Raised by.** No single firm cited.

### An asset and the claim behind it shrink by one computation, not by two

**The property.** After a partial exit, the claim that is left (weight, shares) per unit of asset that is left never
rises.

**How it breaks.** A partial exit of a fraction `f` removes `floor(asset * f)` of the asset and, separately,
`floor(weight * f)` of the claim on rewards. The two stay in step only while both numbers are large. Where one unit of
weight is worth a lot, any `f` under `1 / weight` removes asset and no weight. Repeated, the position takes all its
asset out and keeps its whole claim, and everyone else is diluted. Each rounding alone looks as if it goes against the
user; together they favour the user.
**The rule.** Take the asset out first, then derive the claim that is LEFT from the asset that is left:

```solidity
uint256 assetLeft = asset - removed;
uint256 weightLeft = Math.mulDiv(weight, assetLeft, asset); // floors what the exiter keeps
```

Rounding each removal UP instead keeps two scales and, where the asset is the coarse number, takes away more claim
than asset. Keep a minimum so that a position cannot shrink below the entry minimum.

**How to test it.** On the token of the fewest decimals the app admits, make many partial exits at `f` just under
`1 / weight` until the minimum refuses one. After every exit assert `weight * asset0 <= weight0 * asset`, and assert
that a later reward is paid in proportion to the asset. Control: a second position of the same size that is not
touched.

**Raised by.** No single firm cited.

### A conversion that rounds to zero carries the amount forward

**The property.** A cut, a swap or a bounty whose output rounds to zero leaves its input booked for the next time. It
does not revert the operation that carries it, and the input is not lost.

**How it breaks.** A guard "output must not be zero" stands inside the conversion of a small fee. One day the fee is
one unit of a 6-decimal token, the output is zero, and every withdrawal that carries that conversion reverts.

**How to test it.** At 6 decimals, drive every conversion with an input of one unit, and with the largest input whose
output is still zero. Assert that the carrying call lands, that the input is still booked, and that a later larger
conversion spends it. Control: the smallest input whose output is not zero.

**Raised by.** No single firm cited.

### A rule that closes small remainders is checked against what the venue can pay

**The property.** A rule such as "a remainder under N units is closed whole" lands at every remainder it applies to.

**How it breaks.** The rule removes the last N units of liquidity from a pool. On a pair of unequal decimals those
units are worth less than one unit of the token with fewer decimals, so the pool returns zero of it, and a minimum or
a zero check refuses the close. The position can then never be closed.

**How to test it.** On the pair with the fewest decimals your app admits, bring a position to every remainder at and
just under N and close it, at the smallest removal the pool accepts. Assert that the close lands and that the record
is gone. Control: a remainder of N + 1, which stays open.

**Raised by.** No single firm cited.

### A price that goes through a square root keeps its digits

**The property.** A price computed through an integer square root is exact to the precision the documents state, also
for very small and very large ratios.

**How it breaks.** `sqrt(ratio << 96) << 48` has only as many digits as the root of the Q96 ratio has. When one token
is worth very little in units of the other, few digits are left, and a pool opens at a price that is visibly wrong.
**A design that removes it.** Take the root at full width: shift the ratio as far left as it fits, take the root, then
shift back.

**How to test it.** Compute the opening price at the most skewed ratio your decimals allow, with the token sorted on
each side of the pair, and compare it with an independent high-precision figure within a stated relative error.
Control: a ratio near one.

**Raised by.** No single firm cited.
