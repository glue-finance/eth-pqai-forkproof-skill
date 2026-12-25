# 4. Tokens as they really are

**What this file is for:** the design lessons to apply when the contract accepts a token it did not write: what
arrived, what the token answers, what it may do. Each one says what goes wrong without it and how to check it in your
own code. **Open next:** [../principles.md](../principles.md) for the other groups, and [../../audit/bug-
classes.md](../../audit/bug-classes.md) for the same ground seen from the attacker's side.

21 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- Book what arrived, never the amount that was asked
- A transfer that succeeds and delivers nothing is a failure
- When you measure a balance around a token's transfer, subtract what nested calls booked
- Where you price or book, a token that does not answer stops the call
- Give the token reader a strict form and a default form, and choose by what the answer is for
- Read one word of a token's answer, whatever its size
- Set the range of decimals you accept, and refuse the rest when the token is admitted
- Admit only an asset that answers every question your price needs
- Do not send a question to a contract whose fallback accepts everything
- Refuse your own contracts as assets of your own app
- Learn a fact about a token once, and let only that token ask you to learn it again
- A refusal is an answer only when it cannot be a pause
- Check what a burn did, not that the call succeeded
- Units that nobody can ever redeem do not count in a supply you divide by
- Take dead units out of a supply once, never twice
- A token can move the units and still report a failure
- A forwarding contract approves and sends on exactly what arrived
- A bad token harms only the people who chose it
- Retiring an asset does not depend on that asset's answers
- Read a token's name with one reader that accepts any shape, and never use the name as a key
- Say which kinds of token you do not support

## Book what arrived, never the amount that was asked

**Without it.** A token that takes a fee on transfers delivers less than the deposit says. The vault books money that
does not exist, and the last person out finds nothing or is paid from another token's bucket.

**How to check.** Deposit, stake, lock and repay with a fee-on-transfer token. Each record equals the change of the
contract's balance.

## A transfer that succeeds and delivers nothing is a failure

**Without it.** A token whose own code keeps the whole transfer answers "success", and the contract opens a position
of zero or marks a debt as paid.

**How to check.** Use a token that returns true and moves nothing. Every entry point that pulls money reverts, and
nothing is written.

## When you measure a balance around a token's transfer, subtract what nested calls booked

**Without it.** The token's transfer code makes a second deposit into your contract while you are measuring the first.
The first deposit is booked with the units of both.

**How to check.** Use a token whose transfer calls your deposit or your donate function. After both, the booked total
equals the units that arrived, each counted once.

## Where you price or book, a token that does not answer stops the call

**Without it.** Read as zero, a missing supply makes one redeemer the owner of almost everything. Read as zero, a
missing starting balance books everything you hold of that token as newly arrived.

**How to check.** Make `balanceOf` and `totalSupply` revert, return nothing and return fewer than 32 bytes. Each entry
point that prices or books reverts, and the same call lands when the token answers again.

## Give the token reader a strict form and a default form, and choose by what the answer is for

**Without it.** One tolerant reader used everywhere prices a payment on a default. One strict reader used everywhere
lets a dead token break a whole page of reads.

**How to check.** List every read of a token. Reads that set a price or a balance are strict. Reads that only display,
or that only bound an amount, use the default. The two forms share one function with a flag.

## Read one word of a token's answer, whatever its size

**Without it.** A low-level call whose result is kept as `bytes memory` copies the whole answer, so a token can make
every caller pay for a huge answer that nobody needs.

**How to check.** Use a token that returns 100 kilobytes from `balanceOf`. The cost of a call that reads it stays
close to the cost with a normal token, apart from what the token itself spends.

## Set the range of decimals you accept, and refuse the rest when the token is admitted

**Without it.** A token with very many decimals overflows the arithmetic of rewards later, when other people's money
already depends on it.

**How to check.** Find the largest decimals and supply for which every formula fits its type, and write the limit from
that. Test a token at the limit, one above it, and one whose `decimals()` is missing or malformed.

## Admit only an asset that answers every question your price needs

**Without it.** A collection that does not say how many items exist is accepted, and the first redemption has no
supply to divide by.

**How to check.** For each formula, list the reads it makes on the asset. The admission entry point makes the same
reads and refuses the asset when one gives no usable answer.

## Do not send a question to a contract whose fallback accepts everything

**Without it.** The wrapped native coin answers an unknown function by writing to storage, which uses up the gas of
whoever asked with a static call. A probe such as "do you have a hook?" then costs almost all the gas of the call.

**How to check.** Send each optional probe your code makes to the real wrapped coin contract on a fork, and measure
the cost. Exclude such tokens by address before the probe.

## Refuse your own contracts as assets of your own app

**Without it.** A vault that accepts its own position token as collateral lets a position end up owning itself.

**How to check.** Pass the address of every contract of your app, the native coin's marker and the wrapped coin to
each entry point that admits an asset.

## Learn a fact about a token once, and let only that token ask you to learn it again

**Without it.** A token asked at every call can answer differently to different people, and every call pays for the
question. If anyone may reset the answer, a stranger switches it at the worst moment.

**How to check.** For each remembered fact, test that a second call does not ask again, that a stranger's reset is
refused and that the token's own reset works. Write down what a missing first answer is stored as.

## A refusal is an answer only when it cannot be a pause

**Without it.** A token that is paused for a day refuses a probe, and the contract remembers "this token cannot do it"
for ever.

**How to check.** Send the probe while the token is paused, then again after the pause. The second call asks again,
unless the first answer was one that a pause cannot give.

## Check what a burn did, not that the call succeeded

**Without it.** A `burn` that lies, or that only moves the units to another address, is counted as a burn, and
everybody's share is computed on a supply that never fell.

**How to check.** Around the burn, measure the fall of `totalSupply` and the rise of the dead address's balance,
bounded by what left your contract. Test a lying burn, a burn that is a transfer to the dead address, and one that
sends the units to a third address.

## Units that nobody can ever redeem do not count in a supply you divide by

**Without it.** With 400,000 of 1,000,000 units at address zero, a holder of a tenth of the rest is paid six
hundredths of the reserve, and the part of the dead units can never be taken by anybody.

**How to check.** Send units to address zero and to the dead address, then redeem. The share is computed on the units
that people can still hold.

## Take dead units out of a supply once, never twice

**Without it.** Some tokens already leave the dead address out of `totalSupply()` and still show a balance there.
Subtracting that balance again pays the first redemptions too much and the last ones too little.

**How to check.** Test a token whose supply already excludes its dead units. Compare a redemption with the share of
the units that people really hold.

## A token can move the units and still report a failure

**Without it.** A fallback that pays again after a "failed" transfer pays twice, and the second payment comes from
other users of the same token.

**How to check.** Use a token that sends the units and then answers false. Decide who bears the loss, and check that
it stays inside that token's own bucket and never reaches another asset.

## A forwarding contract approves and sends on exactly what arrived

**Without it.** A router that forwards the quoted amount of a fee-on-transfer token tries to spend units it does not
have. A router that leaves an approval behind breaks on tokens that refuse a second approval, and works only once.

**How to check.** Route a fee-on-transfer token twice, then a token that refuses a non-zero approval over a non-zero
one. After each call the allowance is zero and the router's balance is zero.

## A bad token harms only the people who chose it

**Without it.** One hostile token in a shared contract blocks or drains the users of all the others.

**How to check.** Run a scenario with an honest asset beside a hostile one that reverts, taxes, lies, re-enters and
burns gas. Every balance and every entry point of the honest asset behaves as in a run without the hostile one.

## Retiring an asset does not depend on that asset's answers

**Without it.** The issuer changes the token's decimals or lets `decimals()` revert, and the owner can no longer
remove the asset or edit the settings beside it.

**How to check.** After listing an asset, make its metadata calls revert. The owner can still switch it off and edit
the other assets. If the design cannot allow that, the limit is written down.

## Read a token's name with one reader that accepts any shape, and never use the name as a key

**Without it.** Some tokens answer their name as one 32-byte word, some as a string and some not at all. Two readers
show two names for one token, and an app that looks assets up by name can be fooled by a copy.

**How to check.** Read the names of tokens that answer a word, a string, nothing and garbage through every view that
prints one. All views agree, and none reverts. Assets are identified by address only.

## Say which kinds of token you do not support

**Without it.** A token whose balances change with no transfer (a downward rebase) leaves the contract short, and its
holders learn it from the last withdrawal.

**How to check.** The security document names rebasing tokens, tokens whose issuer can move your balance, and any
other kind the accounting cannot follow, and says who bears the loss.
