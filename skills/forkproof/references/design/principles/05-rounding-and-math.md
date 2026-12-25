# 5. Rounding and math

**What this file is for:** the design lessons to apply when an amount is multiplied, divided, shared or narrowed. Each
one says what goes wrong without it and how to check it in your own code. **Open next:**
[../principles.md](../principles.md) for the other groups, and [../../audit/bug-classes.md](../../audit/bug-
classes.md) for the same ground seen from the attacker's side.

17 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- Fees round up and payments round down
- Charge a budget rounded up for what it paid rounded down
- When many people share a total, round the total up and each person's part down
- Multiply and divide token amounts through a 512-bit intermediate
- Add amounts that a caller names with a checked sum that has its own error
- Give each written share its floor, and send the dust to one named place
- What stays after a partial exit keeps its weight rounded down
- Rounding never releases a scheduled amount early, and the last step releases the rest
- When a stored value could mean two amounts, pay the lower one
- Stop a walk exactly at a point that the stored mark can represent
- Cap a rate that a stranger's deposit can raise, and keep the rest for later
- Narrow a number only through a check with a named error, and never let that check stop an exit
- A fee that rounds to zero never blocks the payment it is taken from
- Take a fee once, first, from the whole amount
- Know the smallest amount your mechanism can process, and say where less than that waits
- Test every amount with a token of 0 decimals and one of 2 decimals
- Say who receives the last dust of a shared holding

## Fees round up and payments round down

**Without it.** Rounding in the payee's favour can be repeated: a million tiny claims take a million units that belong
to others, and the last person is short.

**How to check.** For each division, write who gains from the remainder. Fuzz many small operations against one large
one: the many never pay the user more in total.

## Charge a budget rounded up for what it paid rounded down

**Without it.** A reward reservoir that is charged less than it paid still counts units that have already left, and
after many periods it promises more than it holds.

**How to check.** Sum what a period paid to everybody and compare it with what the reservoir was charged. The charge
is equal or larger, on every run of a fuzz test.

## When many people share a total, round the total up and each person's part down

**Without it.** Many people who are each rounded up by one unit are together paid more than there is.

**How to check.** Normalise the weights of many stakers with awkward numbers. The sum of the parts is never above the
stored total.

## Multiply and divide token amounts through a 512-bit intermediate

**Without it.** `a * b / d` overflows on the multiplication although the result would fit, and a large deposit or a
token with many decimals makes the call revert.

**How to check.** Grep for `* ` followed by ` / ` on amounts. Each uses a full-precision helper, with a named floor
form and a named ceiling form.

## Add amounts that a caller names with a checked sum that has its own error

**Without it.** A total past 2^256 - 1 reverts with the compiler's panic, which tells the caller nothing about the
argument that was wrong.

**How to check.** Send a batch whose amounts add up past the maximum. The call reverts with the project's error for a
bad argument.

## Give each written share its floor, and send the dust to one named place

**Without it.** Dust falls to whichever leg is computed last, and a leg whose share is written as zero can receive a
unit nobody meant for it.

**How to check.** Fuzz the shares and the amount. The legs add up to the amount to the unit, a zero share receives
exactly zero, and shares that add up to 100% leave the remainder's leg at exactly zero.

## What stays after a partial exit keeps its weight rounded down

**Without it.** Rounding up, somebody removes a position in many small steps and keeps a weight with nothing behind
it.

**How to check.** Exit the same position once by half and once in a thousand steps to the same principal. The weight
after the steps is never above the weight after the single exit.

## Rounding never releases a scheduled amount early, and the last step releases the rest

**Without it.** Rounding an earlier step up pays tokens before their date. Dropping what was rounded away keeps some
tokens in the contract for ever.

**How to check.** Build a vesting curve of three equal weights. Before each date the released amount is at most the
exact share, and at the end it is the whole principal.

## When a stored value could mean two amounts, pay the lower one

**Without it.** A clock stored with limited precision can belong to two reward periods. Paying the higher rate, split
over many small claims, pays out more than was released.

**How to check.** Find each value that is stored with less precision than it is computed with. Claim many times inside
one step of it: the total is never above what one exact claim gives.

## Stop a walk exactly at a point that the stored mark can represent

**Without it.** A claim walks to one point and stores a mark that rounds to an earlier one. The next claim is paid
again for the stretch between them.

**How to check.** Drive the counter past the precision of its stored form, claim in two parts, and compare with one
claim. The sums are equal, and each claim moves the mark forward or writes nothing.

## Cap a rate that a stranger's deposit can raise, and keep the rest for later

**Without it.** One gigantic deposit of a token with many decimals overflows the stored rate, or makes every later
claim revert. One stranger freezes everybody's rewards.

**How to check.** Deposit the largest amount a token can have. The deposit lands, the rate stops at its ceiling, the
rest stays in the reservoir, and every claim still works.

## Narrow a number only through a check with a named error, and never let that check stop an exit

**Without it.** A silent cast to a smaller type drops the high bits and turns a large balance into a small one. A cast
that reverts on the way out holds the principal.

**How to check.** Grep for casts to a smaller type (`uint128(`, `uint96(`). Each is preceded by a bound. On exit paths
the value is capped or stored wider instead.

## A fee that rounds to zero never blocks the payment it is taken from

**Without it.** On a token with few decimals the keeper's cut of a small reward is zero, a check for "amount above
zero" reverts, and the owner is not paid at all.

**How to check.** Claim an amount whose fee rounds to zero. The call lands and the owner receives the amount.

## Take a fee once, first, from the whole amount

**Without it.** A fee computed after some of the shares have left has another base than the documents say, and users
who check the sum find a difference on every payment.

**How to check.** Measure what the fee recipient received over one harvest and compare it with the fee rate times the
whole amount collected, rounded up.

## Know the smallest amount your mechanism can process, and say where less than that waits

**Without it.** A reservoir spread over 10,080 minutes pays a rate of zero units a minute while it holds less than one
unit for each of them. The depositor sees a reward that never starts.

**How to check.** Compute the smallest input that gives a non-zero result in each formula. Deposit one unit less:
nothing is lost, the amount waits in a named bucket, and a later deposit wakes it.

## Test every amount with a token of 0 decimals and one of 2 decimals

**Without it.** An error of one raw unit is dust with 18 decimals and a whole token with none.

**How to check.** Run the round trips (deposit and withdraw, stake and exit, borrow and repay) with both tokens. Every
loss of one raw unit is acceptable at that token's value, or the app states a smallest size.

## Say who receives the last dust of a shared holding

**Without it.** Each payment from a shared position leaves a unit behind. After the last member leaves, those units
belong to nobody and the ledger never returns to zero.

**How to check.** Let every member of a shared position leave. The holding ends at zero, the last one receives at most
one unit for each member and each payment, and never what others had earned.
