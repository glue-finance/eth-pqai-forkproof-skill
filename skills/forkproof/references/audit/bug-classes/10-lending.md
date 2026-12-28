# Lending-shaped flows

**What this file is for:** the bug classes of a contract that lends, takes collateral, liquidates or offers flash
liquidity, and of a contract whose assets rest in a place that lends them out during a transaction.

**Open next:** [08-oracles-flash-loans-amm.md](08-oracles-flash-loans-amm.md) for the price a loan is judged by,
[05-rounding-precision-units.md](05-rounding-precision-units.md) for the direction of interest and share rounding,
[the index](../bug-classes.md).

**Applies when:** your contract lets anyone take an asset now and return it later, in the same transaction (a flash
loan, a settlement layer that balances at the end) or over time (a loan with collateral); or your contract keeps its
assets in such a place.

**The section's lists.** Panther `defi/defi-lending.md` (DEFI-27 to 34, 80, 84),
`defi/defi-lending-design-patterns.md` (DESIGN-L2), `defi/defi-liquidation.md`, `defi/defi-oracle.md` (DEFI-95);
Zealynx Krait `.claude/skills/krait/detector/modules/lending-liquidation-deep.md`,
`.claude/skills/krait/detector/modules/flash-loan-interaction.md`; Cyfrin `SOL-Defi-FlashLoan-1`,
`SOL-Defi-FlashLoan-2`. They raise the classes below together. Repositories and licences are in
[ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "This skill": the class was added here, and no
firm's checklist is cited for it. "No single firm cited": the class sits in the area of the lists above, and no firm
is named for this exact shape.

### A loan closes only when what was lent and its fee came back

**The property.** The record of a loan reaches zero, and its collateral is released, only after the whole debt
arrived: the principal, the accrued interest and the fee.

**How it breaks.**
- The repayment entry point deletes the record when the payment is "at least the principal" and forgets the interest
  accrued since the last update.
- A debt that rounds down to zero shares or zero units is treated as repaid, and the collateral leaves with a few
  units still owed.
- The amount asked is subtracted from the debt while a token that takes a fee on transfers delivered less.
- A flash loan checks the return of the principal and not of the fee when the fee rounds to zero for a small loan:
  many small loans then pay nothing.

**How to test it.** Borrow, let time pass, repay the principal alone: the loan stays open with exactly the interest,
computed by an independent reference (`test/kit/Reference.sol`), and the collateral stays locked. Repay one unit less
than the whole debt: it stays open. Repay the exact debt: it closes. Repeat with the fee-on-transfer token of
`test/kit/HostileTokens.sol`: the debt falls by what arrived. For flash loans, take N loans of the smallest size and
one loan of the sum, and assert that the N small ones pay at least the fee of the one. Invariant, with its coverage
walk: the sum of the open debts equals what was lent plus what accrued less what arrived.

**Only with.** `flashloan`, `lending`

**Raised by.** The section's lists.

### A repayment is an explicit payment, never a rise of the balance

**The property.** What counts as the repayment of a loan is value handed over for that loan and for nothing else.

**How it breaks.** The lender compares its balance before and after the borrower's callback. The borrower puts the
borrowed tokens back through ANOTHER entry point (`deposit`, `stake`, `repay` for a different account), so the same
tokens count twice: as the repayment, and as a deposit the borrower withdraws later.

```solidity
// Broken: any other entry point that raises the balance repays the loan.
function flashLoan(uint256 amount) external {
    uint256 before = asset.balanceOf(address(this));
    asset.safeTransfer(msg.sender, amount);
    IBorrower(msg.sender).onLoan(amount);
    require(asset.balanceOf(address(this)) >= before, "not repaid"); // deposit(amount) passes this check
}
```

**A design that removes it.** Pull the repayment with `transferFrom` from the borrower after the callback, and refuse
every entry point that credits a balance while a loan is open.

**How to test it.** Write a borrower that returns the funds through each other entry point that raises the balance,
one test per entry point. Assert that the loan is refused, or that the borrower ends with no credit it did not pay
for. The honest control is a borrower that repays as intended: the loan lands and the pool gains exactly the fee.

**Raised by.** The section's lists.

### The books stay true while a loan is open

**The property.** Every figure another entry point or an integrator can read during a loan is either exact or refused.

**How it breaks.**
- The assets leave and `totalAssets` falls with the balance, so shares are minted at a depressed price inside the
  borrower's callback.
- The utilisation, the borrow cap or the interest index is updated only when the loan ends, and a second loan inside
  the first reads the old figure.
- Your contract keeps its assets in a layer that lends them inside a transaction. The balance of that layer moves
  during a stranger's loan, and your contract prices on the balance instead of on its own claim.

**How to test it.** From inside the borrower's callback (`test/kit/HostileActors.sol`), read every view that returns a
value and call every entry point. Assert that each view returns the settled figure, or that the call is refused with
the typed error, and that no entry point lands at a price that differs from the control taken before the loan. When
your assets rest in a layer that lends them, take the loan as a stranger, call your own entry points from inside it,
and assert that nothing moved and that your books equal your claim on the layer after the loan closed.

**Raised by.** The section's lists.

### Whatever stops a repayment stops the seizure too

**The property.** A borrower who is not allowed to repay is not liquidated for not repaying.

**How it breaks.**
- `pause` covers `repay` and `addCollateral` and not `liquidate`. Prices move during the pause, and healthy borrowers
  are liquidated in the first block after it, or during it.
- `pause` covers `withdraw` and `borrow` and not `liquidate`. A borrower can still repay, but cannot take collateral
  out or rebalance, and is liquidated while the pause lasts. Write beside every pause which entry points it stops and
  which it leaves running, and test the pair: paused, and a liquidation attempted.
- A denylist refuses the borrower's payment and lets the liquidator act.
- The debt token refuses the borrower's transfers (the issuer blocked the address), and nobody else may repay for the
  account.

**How to test it.** For each switch and each list, build a position that becomes unhealthy while the borrower is
stopped. Assert that `liquidate` is refused for as long as `repay` is, and that after the stop ends the borrower has
the documented time to act before a seizure lands. Assert that a third party can repay for the account. The control is
the same price path without the stop: the liquidation lands at once.

**Only with.** `lending`

**Raised by.** The section's lists.

### Accrual is settled before a setting that prices it changes

**The property.** Interest earned or owed up to now is computed with the settings that were in force while it accrued.

**How it breaks.** `setRate`, `setReserveFactor` or `setCollateralFactor` writes the new word without updating the
index first, so the next update applies the new rate to the whole period since the last touch. The same holds for a
change of weight in a reward scheme: see [11-staking-and-rewards.md](11-staking-and-rewards.md).

**How to test it.** From one snapshot run two lives. In the first, accrue the interest explicitly and then change the
rate. In the second, change the rate directly. Assert that the debts are equal to the unit at every later second. Do
this for every setter that touches a figure the index is computed from, and for the case in which the pool is empty at
the change. If your design applies a new setting to everything not yet collected, state it as a rule in
`audit/WHY.md`. The class to test is then an amount that was already settled and moves.

**Raised by.** The section's lists.

### The check and the settlement read the same state

**The property.** The figure a call is allowed by is the figure it settles with.

**How it breaks.**
- The health of an account is checked at a cached index or price, and the seizure is computed at a fresh one.
- The health is checked before a transfer whose hook changes the position, and not after it.
- A multi-step liquidation reads the debt once and settles several legs, while the first leg changes the debt.
- Two entry points in one transaction (borrow, then withdraw collateral) each pass their check against a state the
  other has already spent.

**How to test it.** Place the token with a transfer hook between the check and the settlement and let the hook borrow,
repay, deposit and withdraw. Assert that the final state satisfies the rule the check was made for: after every landed
call, the account is healthy by the reference model or the call reverted. Run the pairs of entry points in one
transaction, and assert that the pair is allowed only when the end state of both is. Invariant, with its coverage
walk: no landed call other than a price change leaves an account unhealthy.

**Raised by.** The section's lists.

### Every position can be liquidated at a profit, or somebody named does it at a loss

**The property.** At every size the contract allows, and in the hour in which many liquidations are due, closing an
unhealthy position pays the caller more than it costs, or the documents name the party that closes it anyway.

**How it breaks.**
- There is no minimum loan. A debt worth less than the gas of its liquidation is never closed, and a borrower can open
  a thousand of them.
- The minimum is checked when a loan opens, and not when a partial repayment leaves a rest of a few units.
- The reward is a percentage of what is seized. A bonus of 5% on a small position is less than the gas in a busy hour,
  and busy hours are the hours in which prices fall.
- One very large loan can only be closed whole, and nobody holds that much of the debt token.

**How to test it.** Take the measured gas of `liquidate` (`test/kit/GasMeter.sol`, which prices the state gas of
EIP-8037 too), price it at a stated busy-hour fee, and assert that the reward for the smallest allowed position is
above it. Repay a loan down to one unit: the call is refused, or closes the loan. Split one loan into a hundred: each
part still meets the minimum. Close a large loan in parts and assert that every part leaves the account healthier and
that the parts add up to the whole.

**Only with.** `lending`

**Raised by.** The section's lists; Auditmos `skills/audit-liquidation`, Pashov Audit Group.

### A loss the collateral cannot cover is booked at once, to a party the documents name

**The property.** When the collateral is worth less than the debt, the liquidation still lands, the rest of the debt
is written off in the same call, and the books say who carries it.

**How it breaks.**
- The liquidation reverts because the reward asks for more collateral than the account has, so the worst loans are the
  ones nobody can close.
- The collateral is gone and the debt stays open. It keeps accruing interest that nobody will pay, and the lenders'
  share price counts it as an asset. The first lenders to leave are paid in full, and the last ones carry everything.
- The reserve that should cover the loss is empty, and the subtraction underflows.

**How to test it.** Drop the price by 60% in one step, liquidate, and compare the whole ledger with the reference
model: no debt is left without collateral, the written-off amount reached the account the documents name, and what all
lenders can withdraw together is at most what the contract holds. Repeat with an empty reserve. Then let two lenders
leave in both orders: each is paid the same.

**Only with.** `lending`

**Raised by.** The section's lists; Auditmos `skills/audit-liquidation`, Pashov Audit Group.

### The most one may borrow lies below the point of liquidation, and a liquidation improves the account

**The property.** A loan taken at the limit is not liquidatable in the same block, and after a liquidation the account
is healthier than before.

**How it breaks.**
- The two limits are one number, or an administrator can set the loan limit at or above the liquidation level. One
  second of interest, or a move of 0.1%, is then enough.
- The bonus is so large that a partial liquidation takes more value out of the account than debt, and each call makes
  the next one possible until nothing is left.
- The liquidator picks the steady collateral and leaves the account with the risky one.

**How to test it.** Borrow the maximum and let one second pass: `liquidate` is refused. Try to store limits without a
gap: refused, in either order of the two setters. Fuzz partial liquidations of unhealthy accounts and assert, with the
reference model, that the health figure rises on every call that lands above the shortfall line, and that a second
call is refused once the account is healthy.

**Only with.** `lending`

**Raised by.** The section's lists; Auditmos `skills/audit-unfair-liquidation`, SlowMist.

### Nobody gains by making a position unhealthy and closing it from another account

**The property.** Two accounts of one person, together, end with less after one liquidates the other.

**How it breaks.** The borrower controls something the health figure reads: the call that submits the price, a rate
that follows how much is borrowed, a donation, a spot price. In one transaction it borrows at the old value, makes the
new one land, and takes the bonus with a second account, while the shortfall goes to the lenders.

**How to test it.** For every action open to a borrower, build one contract that borrows at the limit, makes that
action, and liquidates itself through a second address, with borrowed funds too. Assert that the two addresses
together hold no more than before, valued at a price they did not move. The control is a stranger's liquidation after
a real move of the price: it pays its documented bonus.

**Only with.** `lending`

**Raised by.** The section's lists; SlowMist, Decurity, Auditmos `skills/audit-liquidation-calculation`.
