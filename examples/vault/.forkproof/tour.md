# A walk through the vault

People put one token in and hold shares of what the vault holds. A yield source sends more of the same token now and then,
and the shares are worth more after it. The whole contract is `src/Vault.sol`, about 370 lines, and nothing in it can be
upgraded.

The walk follows the money: how it comes in, what a share is worth, how it goes out, where the yield comes from. Then who
may change what, and which code of other people the vault has to live with. Every step ends with questions the code answers.
Answer them yourself before you read the reasons in `audit/WHY.md`.

## 1. The vault is created
id: creation
contract: Vault
read: Vault.constructor, Vault._write

The creator names three addresses: the token, the price feed and the treasury. The token, the feed and the size of one
whole token are written into the code and can never change. A token with fewer than 6 or more than 18 decimals is refused.

The creator becomes the owner. The settings start with no fee, no cap, deposits open and no yield source, and they are
written by `Vault._write`, the same function that `setSettings` uses later.

Things to check:
- Can the creation leave the vault without a treasury, or with itself as one?
- Is any of the three addresses taken on trust, and what happens to the holders if it is a bad one?

## 2. Money comes in
id: money-in
contract: Vault
read: Vault.deposit, Vault.lock, Vault._pull, Vault._call

`deposit` takes the lock, looks at the pause and at the amount, and only then moves money. `Vault._pull` measures the
vault's balance before and after the transfer and answers what **arrived**, because a token may keep a part of every
transfer for itself. The shares are counted on that amount.

The cap is looked at after the money arrived. That is safe because a refusal undoes the whole transaction, the transfer
included.

Things to check:
- Is the amount that arrived used everywhere after the pull, or does one line still use the amount asked for?
- What does somebody get who deposits so little that no share comes out? (WHY-1, WHY-16)
- Whose code runs between the lock and the first line that writes the books?

## 3. What a share is worth
id: share-price
contract: Vault
read: Vault.previewDeposit, Vault.previewWithdraw, Vault.liveAssets, Vault._locked, Math512.mulDiv, Math512.mulDivUp

The price of a share is `totalAssets`, less the yield that is not released yet, divided by `totalShares`. All three are the
vault's own numbers: it never asks the token what it holds to price a share, so tokens somebody sends to its address change
nothing.

The two directions round apart. Whoever deposits is counted at the larger price and whoever withdraws at the smaller one,
so the dust of every division stays with the people who are still in.

The first deposit leaves 1,000 shares behind that belong to nobody.

Things to check:
- Follow one rounding in each direction: who gains the unit that is lost?
- What could the first depositor do to the second one if the 1,000 shares were not there? (WHY-3)
- Can any of these functions divide by zero, or subtract more than there is?

## 4. Money goes out
id: money-out
contract: Vault
read: Vault.withdraw, Vault._push, Vault._call

`withdraw` burns the caller's shares, writes all of the books, and pays last. Nothing in it reads the pause, the cap, the
feed or the yield source, so nobody can close it: only the token itself can refuse the payment, and the holder can then
name another address to be paid at.

Things to check:
- Is there a line, in this function or in one it runs, where the owner's settings matter?
- What stands written while the token's code runs?
- Two withdrawals of half each, or one of everything: does one of them pay more? (guarantee G-23)

## 5. The yield arrives, and is released over an hour
id: yield
contract: Vault
read: Vault.harvest, Vault._credit, Vault._locked, Vault.liveAssets

Anyone may press `harvest`, once an hour. The vault asks the yield source to send what it earned, counts what arrived, takes
the fee, and books the rest for the shares at once. The shares do not get it at once: it is released in a straight line over
the hour that follows. Somebody who deposits one second before a harvest and leaves one second after it earns one second of
that release, and no more.

The time and the amount of the harvest are written after the source answered. While the source's code runs, everything a
reader could ask the vault still has the answer it had before.

Things to check:
- What does the yield source's code meet if it calls the vault back? (WHY-6)
- When the last holder leaves during a release, where does the rest of the yield go? (WHY-13)
- What does a harvest that brings nothing change? (WHY-15)

## 6. The fee is credited, and taken later
id: credits
contract: Vault
read: Vault._credit, Vault.takeCredit

A tenth of the fee belongs to whoever pressed, the rest to the treasury. Neither is sent anything during a harvest: the
amount is written down, and each of them comes for it with `takeCredit`. An account that cannot receive the token therefore
stops nobody but itself.

Things to check:
- Can a credit be taken twice, or by somebody else?
- Is the credited money still counted among the holders' assets anywhere? (guarantee G-10)

## 7. What the owner can do
id: owner
contract: Vault
read: Vault.setSettings, Vault._write, Vault.offerOwnership, Vault.acceptOwnership, Vault.renounceOwnership

The owner writes five settings in one call: the fee (at most 20%), the treasury, the cap, the pause of deposits and the
yield source. The role moves in two steps, an offer and an acceptance, and it can be given up for good.

Things to check:
- Which of the five settings could hurt somebody who is already in the vault, and by how much?
- What does the owner's worst yield source do to a holder who wants to leave? (guarantee G-7)
- After the role is given up, is there any way back to it?

## 8. A deposit with a signature
id: signed-deposit
contract: Vault
read: Vault.depositWithPermit, Vault.deposit

`depositWithPermit` first asks the token to accept a signed approval, and then runs a plain deposit. It is the one place
where the vault goes on after a call that failed: anybody who sees the signature on its way can use it first, and the
caller's own `permit` then fails although the approval it wanted is there.

Things to check:
- What is the worst that follows when `permit` failed for a real reason? (WHY-8)
- Could the signature of one person ever move the tokens of another? (guarantee G-12)

## 9. The price feed, and what it can stop
id: feed
contract: Vault
read: Vault.usdOf, Vault.deposit

The feed is asked for one thing: whether a deposit stays under the cap. A price that is zero, negative, older than an hour
or dated in the future is refused, and the deposit with it. With no cap the feed is never asked.

Things to check:
- If the feed stops for a week, what still works, and what does not? (WHY-10)
- Is a wrong price from the feed able to change what anybody is paid?
