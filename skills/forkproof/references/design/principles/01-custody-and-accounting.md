# 1. Custody and accounting

**What this file is for:** the design lessons to apply when the contract holds anybody's value: where each unit is
booked, and what may move it. Each one says what goes wrong without it and how to check it in your own code. **Open
next:** [../principles.md](../principles.md) for the other groups, and [../../audit/bug-classes.md](../../audit/bug-
classes.md) for the same ground seen from the attacker's side.

15 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- Every unit of value the contract holds is booked in exactly one named bucket
- When one contract holds many assets, the ledger equality is tested after every action
- Keep the money at one address, also when the code needs several contracts
- Prefer one contract that does the whole job to several that trust each other's addresses
- One piece of code moves value, and nothing else does
- A bucket grows only by a measured pull or by a move out of another bucket
- Price and pay from what was booked, never from the contract's raw balance
- Do not keep a balance for each user when the payment can leave in the same call
- A move between two buckets changes numbers and transfers no token
- Know which of the tokens you hold somebody can borrow inside one transaction
- A burn or a payment uses only the free part of what the contract holds
- The bucket of a failed action is out of reach of every withdrawal path
- Every share of a split names its destination, and the remainder has one fixed destination
- A token is never counted as its own backing
- Refuse the native coin when it arrives with no call

## Every unit of value the contract holds is booked in exactly one named bucket

**Without it.** The contract cannot tell whose money it holds. A vault that keeps deposits, unpaid rewards and fees in
one undivided balance pays rewards out of deposits, and the last depositor to leave finds nothing.

**How to check.** List the buckets of each currency. Write an invariant for each currency: the booked total equals the
sum of the buckets, and the contract's real balance is never below it.

## When one contract holds many assets, the ledger equality is tested after every action

**Without it.** One wrong booking reaches the money of every market, not of one. A lending protocol can pay the
depositors of market A with the tokens of market B, and nobody notices until the last exit.

**How to check.** Run a stateful campaign with several assets and several users that compares the totals after every
call, not only at the end. Add a coverage walk that proves the campaign reaches the unusual states.

## Keep the money at one address, also when the code needs several contracts

**Without it.** Each further address that holds value needs its own approvals and its own balances, and a mistake
there does not show in the main contract's books.

**How to check.** For each contract of the system ask which tokens can rest there between two transactions. The answer
is "none" for all but one, or the exception is written down with its reason.

## Prefer one contract that does the whole job to several that trust each other's addresses

**Without it.** Each step between a vault, its staking contract and its hook is a call that can fail or be re-entered,
and every user action pays for the hops. A wrong address given to one of them at deployment is permanent when nothing
can be changed.

**How to check.** Draw the calls of one user action. For each call between two of your own contracts, write why they
are not one contract or one library. In the deployment test, check every address a constructor receives.

## One piece of code moves value, and nothing else does

**Without it.** A transfer written beside the shared code skips the measurement, the ledger update or the event that
the shared code makes.

**How to check.** Grep for `transfer(`, `transferFrom(`, `safeTransfer`, `approve(` and `call{value`. Every hit
outside the payment library is explained or removed. A test that reads the source files can fail when a new hit
appears.

## A bucket grows only by a measured pull or by a move out of another bucket

**Without it.** A line that adds to a rewards bucket with no money behind it creates a claim that nobody can pay.

**How to check.** For each `+=` on a bucket, find the pull that brought the money or the `-=` on the bucket it came
from. A `+=` with neither is a bug.

## Price and pay from what was booked, never from the contract's raw balance

**Without it.** Anybody can send tokens to a contract without calling it. A vault that prices its share from its own
token balance lets a stranger move that price with one plain transfer.

**How to check.** Grep for `balanceOf(address(this))` and `address(this).balance`, and justify each use. In a test,
send tokens directly to the contract in the middle of a scenario: no share price, quote or payment changes.

## Do not keep a balance for each user when the payment can leave in the same call

**Without it.** A ledger of users is one more sum that has to match. It needs a withdrawal entry point that can be
blocked, and it mixes the money of people who never come back with everybody's.

**How to check.** For each mapping from an address to an amount, ask whether the amount could have been paid in the
call that created it. A payment that a wallet refused is the exception: keep it as a balance in an outside settlement
layer, or in a bucket of its own.

## A move between two buckets changes numbers and transfers no token

**Without it.** Each transfer runs the token's code in the middle of an accounting change and costs a full transfer. A
token that is paused then refuses the step and stops other people's exits.

**How to check.** Record the logs of an exit in a test. Every `Transfer` event is a token that came from a wallet,
went to a wallet or was burned.

## Know which of the tokens you hold somebody can borrow inside one transaction

**Without it.** Tokens that rest in a shared settlement layer, a pool or a lending market can be lent out until the
transaction ends. A "burned" or "locked" token that rests there can be borrowed, voted with or sold in the meantime.

**How to check.** For each place where value rests, ask whether a flash loan can reach it. Keep locked principal and
burned units at an address that lends to nobody.

## A burn or a payment uses only the free part of what the contract holds

**Without it.** A token that takes a fee on transfer delivers less than was asked. A contract that then burns the
amount asked takes the missing units from somebody's locked principal.

**How to check.** On each path that burns or pays, find the bound: the balance less every reserved bucket. Test it
with a fee-on-transfer token while another user has principal locked.

## The bucket of a failed action is out of reach of every withdrawal path

**Without it.** Units set aside after a refused burn stay in a bucket that a redemption can name, and a holder is paid
units that the supply already counts as gone.

**How to check.** Fill the bucket in a test, then call every redemption, withdrawal, sweep and quote, naming that
bucket's asset. Only the retry of the failed action lowers it.

## Every share of a split names its destination, and the remainder has one fixed destination

**Without it.** A default filled in for the user sends money where nobody asked. Shares that may add up to less than
the whole leave an amount with no destination and rounding dust with no owner.

**How to check.** Run the split with every share at zero, then with shares that add up to exactly 100%. Read where
each unit landed: the parts add up to the amount, and a zero share received zero.

## A token is never counted as its own backing

**Without it.** A vault that accepts its own share token as collateral backs each share partly with more shares. A
holder who redeems is paid partly in the thing the holder gave up.

**How to check.** Deposit, redeem and borrow with the asset set to the app's own token. The call is refused, or the
units are burned and leave the supply.

## Refuse the native coin when it arrives with no call

**Without it.** Coin sent by a plain transfer belongs to no bucket, and nobody can ever be paid it.

**How to check.** Send coin with empty calldata: the call reverts and the sender keeps the coin. A contract that must
receive coin from one known contract (the wrapped coin, while it unwraps) accepts it from that address only.
