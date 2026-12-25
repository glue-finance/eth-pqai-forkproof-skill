# Why the contracts work this way

**What this file is for:** the reason for every choice of the design. Each entry says what the contracts do, what goes
wrong without it, and what the choice leaves open on purpose. Read it before you look for bugs: a behaviour written
here under "What it leaves, by design" is not a finding.
**Open next:** [`SECURITY.md`](SECURITY.md) section 4 for the promises the contracts keep, and
[`FINDINGS.md`](FINDINGS.md) for the promises that are broken today.

## How to use it

- **You think you found something.** Search this file for the function, the role or the behaviour. If "Without it"
  names your attack, the choice exists to stop it, and the tests listed there are the ones to beat. If "What it
  leaves" names it, the behaviour is known and accepted.
- **You disagree with a reason.** Show a sequence of calls, on the code as it is, in which the error that the choice
  is meant to prevent happens anyway. That is a finding.
- **You want to change something.** Read what goes wrong without it first.

A unit is the smallest amount of the asset. The figures below come from the tests, whose asset has 6 decimals: one
token is 1,000,000 units. The promise of each test named under an entry stands beside its id in `TESTS-LIST.md`.

## How to write an entry

The shape is fixed, because the review app reads it:

- the heading: `###`, then `WHY-n.`, then the choice in one sentence;
- the text: what the code does today, in the present tense, with no history;
- `**Without it.**`: what goes wrong, concretely;
- `**What it leaves, by design.**`: what the choice does not cover, and who bears it. Leave the paragraph out only
  when the choice leaves nothing;
- `**In the code:**` the functions, then `**Tests:**` the ids of the tests that hold it, on one line.

A number is never reused, and a new entry is appended after the last one, whatever its subject: other documents and
tests cite an entry by its number.

## The entries

### WHY-1. A deposit is booked at what arrived, not at what was asked for

The vault reads its balance of the asset before and after it pulls a deposit, and books and shares out the difference.
The amount the caller names is only the most the vault may pull. A deposit of which nothing arrives is refused
`NoFunds`.

**Without it.** Some tokens keep a part of every transfer. If the vault booked the amount asked for, a deposit of
1,000 tokens of which the token keeps 3% would bring 970 and be booked as 1,000. The missing 30 would come out of the
other holders' assets, and the last one to leave would find too little.

**What it leaves, by design.** The depositor of such a token pays the token's own fee: 970 arrive, and it gets shares
for 970 (`VX1` holds both figures). The receiver of a withdrawal pays it too, because the vault does not measure what
its payment delivers (`VX2`: the holders who stay are owed the same).

**In the code:** `Vault.deposit`, `Vault._pull`. **Tests:** `VX1`, `VX2`, `VX3`, `VX11`, `VD13`.

### WHY-2. A share is priced on the vault's own books, never on its token balance

`totalAssets` is a number the vault writes: it grows by what a deposit or a harvest brought and shrinks by what a
withdrawal paid. No price reads the vault's balance of the asset. A harvest counts as yield only what arrived between
its two readings of that balance.

**Without it.** Anybody can raise a balance by a plain transfer. A first depositor who holds one share could send
100,000 tokens to the vault, and the next deposit of 10,000 would round down to no share or to a small part of its
worth, to the gain of the one who sent the tokens.

**What it leaves, by design.** Tokens sent straight to the vault are in no book, and no entry point pays them out:
they stay in the vault for good, and whoever sent them bears it (`VW9`: of 100,000 tokens sent this way the sender's
share pays back one unit). The same holds for an asset whose balances grow by themselves, and for yield that a source
sends outside `harvest`: it is nobody's. Coin forced into the vault stays there too (`VS32`).

**In the code:** `Vault.deposit`, `Vault.withdraw`, `Vault.harvest`, `Vault.liveAssets`. **Tests:** `VD6`, `VH5`, `VW9`, `VX11`, `VS32`, `VI1`.

### WHY-3. The first deposit mints 1,000 shares to nobody

The first deposit mints one share for each unit that arrived. 1,000 of these shares belong to no account, and the
depositor gets the others. A first deposit of 1,000 units or less is refused `BadInput`, because it would leave its
depositor no share.

**Without it.** Yield also raises the price of a share, and anybody can hand tokens to a yield source. A first
depositor who holds the only share could make that share worth a fortune, and the next depositor would lose up to
almost one share's worth to the rounding, which the only holder keeps. With 1,000 dead shares beside its own, almost
all of what the attacker gives goes to the dead shares: `VW10` has an attacker give 1,000,000 tokens, get back less
than a fiftieth, and cost the next depositor at most a thousandth of what it gave.

**What it leaves, by design.** The first depositor pays for the 1,000 dead shares: 1,000 units, a thousandth of a
token with 6 decimals (`VD1` holds the figure). They stay in the vault for good, and they earn their part of every
yield like any other share. The asset has at least 6 decimals (`VO14`: fewer are refused), which keeps that amount
small.

**In the code:** `Vault.deposit`, `Vault.constructor`. **Tests:** `VD1`, `VD18`, `VW8`, `VW9`, `VW10`, `VO14`.

### WHY-4. Every division of shares and assets rounds against whoever makes the call

A deposit rounds the shares it mints down, and a withdrawal rounds the assets it pays down. The yield still locked is
rounded down for a deposit, so that a share is never sold under its worth, and up for a withdrawal, so that no unit is
paid before it is released. The fee on a yield is rounded up, and the presser's part of it is rounded down. Each
division is exact over 512 bits before it is rounded. One division moves no value and rounds the other way: the USD
value that is compared with the cap rounds down (`VD32`), so a deposit can pass the cap by less than one unit of the
feed's price.

**Without it.** A rounding in the caller's favour pays a fraction of a unit out of the other holders' assets. One call
takes a crumb; a loop of calls, or a share that is worth many tokens, makes it an amount.

**What it leaves, by design.** Whoever deposits or withdraws loses the fraction, and the holders who remain keep it: a
deposit of 100 tokens taken out at once pays back 99,999,999 of its 100,000,000 units (`VW5` holds the figure). A
deposit worth less than one share would lose everything, so the vault refuses it `BadInput` (`VD19`).

**In the code:** `Vault.deposit`, `Vault.withdraw`, `Vault.harvest`, `Vault._locked`, `Math512.mulDiv`, `Math512.mulDivUp`. **Tests:** `VD3`, `VD19`, `VD26`, `VD32`, `VW3`, `VW4`, `VW5`, `VW19`, `VH2`, `VH3`, `VM1`, `VM3`, `VS22`, `VS35`.

### WHY-5. A payee that the caller did not choose is credited, and takes its money itself

`harvest` pays two accounts: the treasury, which its caller did not choose, and the caller. Both are credited in the
vault's books, and each takes its credit with `takeCredit` when it wants. No transfer to either of them happens inside
`harvest`.

**Without it.** If `harvest` sent the fee to the treasury, a treasury that the token refuses, or whose own code
refuses the payment, would make every harvest revert, and the holders' yield would stay in the source.

**What it leaves, by design.** Each payee sends a transaction of its own to be paid, and a credit earns no yield while
it waits. `takeCredit` pays the account the credit was booked for and no other, so a payee that the token refuses
waits until the token allows it (`VX14`), and a treasury that is a contract unable to call `takeCredit` never gets
what was credited to it. The owner can name another treasury for later yield; what is credited stays where it is
(`VW18`). A credit is paid whole: an asset that refuses transfers above some size refuses `takeCredit` for a larger
credit until it allows them, while a holder withdraws in parts (`VS27`).

**In the code:** `Vault.harvest`, `Vault._credit`, `Vault.takeCredit`. **Tests:** `VH1`, `VX14`, `VW15`, `VW16`, `VW17`, `VW18`, `VS19`, `VS27`, `VS30`.

### WHY-6. One lock, kept in transient storage, covers every entry point that moves value

`deposit`, `depositWithPermit`, `withdraw`, `harvest` and `takeCredit` share one lock. A call to any of them that is
made while another one runs is refused `Reentrancy`. The mark is written when a call begins and cleared when it ends,
so a second call in the same transaction, made after the first one returned, is not refused.

**Without it.** Some tokens call the payer or the payee during a transfer. A payer could then start a second deposit
inside the first one's payment. The first deposit reads the balance before and after, so it would count the second
deposit's tokens as its own, and they would be booked twice.

**What it leaves, by design.** The owner's entry points and the reads have no lock. The owner's entry points move no
value. A read made while an entry point runs answers from the books as they stand at that moment. `harvest` writes
its time and its yield together, after the yield source has returned, so `liveAssets` and `previewWithdraw` read from
inside the source's call answer what they answered before the harvest.

**In the code:** `Vault.lock`, `Vault.deposit`, `Vault.withdraw`, `Vault.harvest`, `Vault.takeCredit`. **Tests:** `VX17`, `VX18`, `VX19`, `VX20`, `VX21`, `VR8`, `VR19`, `VH23`, `VS20`, `VS21`.

### WHY-7. The yield of a harvest is released to the shares over the hour after it, second by second

A harvest books the holders' part of the yield at once and releases it to the shares in a straight line over the next
3,600 seconds. A share is priced on what is released: `liveAssets`. The next harvest can run only after that hour, so
at most one yield is being released at any time.

**Without it.** A yield that reaches the shares in one instant can be taken by somebody who was not there when it was
earned: one transaction deposits a large borrowed amount, presses `harvest`, withdraws and gives the loan back. With
1,000 tokens in the vault and 1,000,000 borrowed, the borrower would leave with 1,000 parts of 1,001 of the holders'
yield (derived). As the vault works, the holders are paid what they are paid with nobody around the harvest (`VH13`).

**What it leaves, by design.** A share earns what is released while it is held, whenever it was bought. Somebody who
deposits in the middle of a release earns its part of what is still to come (`VH15`: half of the 45 tokens left, for
half of the shares), and somebody who deposits just before a harvest and stays the whole hour earns its full part of
that yield. Its money is then in the vault for an hour, where money borrowed for one transaction cannot be. A holder
who leaves during a release leaves its part of the rest to the holders who stay (`VH16`), and WHY-13 says what happens
when nobody stays.

**In the code:** `Vault.harvest`, `Vault._locked`, `Vault.liveAssets`, `Vault.deposit`, `Vault.withdraw`. **Tests:** `VH13`, `VH14`, `VH15`, `VH16`, `VH17`, `VH18`, `VH19`, `VI8`.

### WHY-8. One place goes on after a failed call: the signed approval of `depositWithPermit`

`depositWithPermit` asks the token to accept the caller's signed approval, ignores a refusal, and then runs `deposit`.
Every other failed call makes the whole transaction revert.

**Without it.** The signature is public as soon as the transaction waits to be included. A stranger can copy it and
use it first. The allowance is then set as the signer wanted, the token refuses the same signature a second time, and
a vault that reverted on that refusal would let a stranger stop every signed deposit for the price of one transaction.

**What it leaves, by design.** A signed deposit whose signature the token refused, for whatever reason, is an ordinary
deposit: it spends an allowance the caller gave earlier when there is one (`VD25`), and is refused `BadAsset` with
nothing moved when there is none (`VD23`). The same holds for a token that takes the call and approves nothing
(`VS28`). The caller can reach the same outcome with a plain `deposit`. Nothing about
the refusal is stored or announced.

**In the code:** `Vault.depositWithPermit`. **Tests:** `VD22`, `VD23`, `VD24`, `VD25`, `VR7`, `VS1`, `VS28`, `VS29`.

### WHY-9. A transfer counts as done only when the token answers nothing or exactly `true`

The vault sends every transfer through one function. The token's own revert, an answer of `false`, an answer shorter
than a word, any other value, and an address with no code are all refused `BadAsset`, and the whole call reverts. A
token that answers nothing is taken as done, because some widely used tokens answer nothing.

**Without it.** A token that answers `false` where others revert would have the vault burn a holder's shares for a
payment that never happened. A call to an address with no code succeeds and answers nothing, so a token whose code is
gone would look like one that paid.

**What it leaves, by design.** A token that moves the tokens and then answers something else than `true` cannot be
used: the vault refuses the call, and the tokens go back with it (`VX29`). A token that is changed to answer that way
later keeps the holders in until its issuer changes it back. The vault does not measure what a payment delivers, so a
token that answers `true` and moves nothing is believed, and the holder bears it. The answer is copied whole, whatever
its size: one of a megabyte costs its caller the gas of copying it and stops no payment (`VS18`).

**In the code:** `Vault._call`, `Vault._pull`, `Vault._push`. **Tests:** `VX4`, `VX5`, `VX6`, `VX9`, `VX10`, `VX29`, `VX30`, `VS15`, `VS18`.

### WHY-10. The price feed is read strictly, and only for the deposit cap

With a cap set, a deposit reads the feed, and the vault refuses the deposit `BadState` when the price is not positive,
was written more than an hour ago, or carries a time that has not come yet. With no cap the feed is not called. No share, no payment and no fee depends on
the price.

**Without it.** A price of zero would make the cap empty: every deposit would pass it. A price from yesterday would do
the same after a rise, and a feed that counts its time in another unit would never look old. A withdrawal that read the feed would stop with it, and whoever runs the feed could hold every
holder's money.

**What it leaves, by design.** While a cap is set, deposits stop when the feed is silent for more than an hour. A feed
that writes its price less often than that keeps deposits closed part of the time, and the owner of such a vault sets
no cap. The cap counts a yield from its harvest on (`VD27`), and a yield can carry the vault above its cap: the cap
refuses deposits only. The owner may write any cap: one under what is inside closes deposits and changes nothing for
those inside (`VS34`). The room under a cap goes to whoever comes first: one account can hold all of it, and a single
unit deposited first makes a deposit of exactly the room that was left fail (`VS4`). A feed that reverts stops deposits
with its own error (`VS5`). The feed and the asset's decimals are read or written once, at the creation, and can never be
replaced (`VS11`): when the feed ends, the owner's way out is a cap of zero.

**In the code:** `Vault.usdOf`, `Vault.deposit`. **Tests:** `VD14`, `VD15`, `VD16`, `VD17`, `VD27`, `VW7`, `VS4`, `VS5`, `VS6`, `VS7`, `VS8`, `VS11`, `VS34`.

### WHY-11. Nobody can close withdrawals, the owner included

`depositsPaused` is read by deposits only. `withdraw` reads no setting, no feed and no yield source: it needs the
caller's shares and the asset's own transfer.

**Without it.** Whoever has the owner's key could keep every holder's money in the vault, by choice, under pressure or
because the key was stolen.

**What it leaves, by design.** The owner cannot stop withdrawals in an emergency either. If a defect let somebody take
more than its part, the owner could close deposits and could not stop the withdrawals, the attacker's included.

**In the code:** `Vault.withdraw`, `Vault.setSettings`. **Tests:** `VW7`, `VO11`, `VH11`, `VI6`.

### WHY-12. The ownership moves in two steps, and can be given up for good

The owner offers the ownership to an account, and that account becomes the owner when it accepts. The owner can also
give the ownership up: the settings then stay as they are, and an offer that was open is gone.

**Without it.** One wrong address in a one-step hand-over would give the vault to an account that nobody holds, and no
setting could change again.

**What it leaves, by design.** An offer stands until it is accepted, replaced or withdrawn, which an offer to the zero
address does (`VO8`: a withdrawn offer cannot be accepted). Until it is accepted the owner keeps every power and the
account named has none (`VS31`). An owner who gives the ownership up while deposits are closed leaves them closed for good, and a
vault without an owner can never be given another yield source. Withdrawals go on (`VO10`).

**In the code:** `Vault.offerOwnership`, `Vault.acceptOwnership`, `Vault.renounceOwnership`. **Tests:** `VO6`, `VO7`, `VO8`, `VO9`, `VO10`, `VO15`, `VS31`.

### WHY-13. When the last holder leaves during a release, the unreleased yield stays behind the dead shares

A withdrawal pays the released assets only, also when it burns the last shares that belong to anybody. What is not
released yet stays booked, and only the 1,000 dead shares stand for it.

**Without it.** If the last holder were paid the rest as well, the one-transaction attack of WHY-7 would work on a
vault with no other holder: deposit, harvest, withdraw, and the whole yield is gone.

**What it leaves, by design.** The last holder bears it, and avoids it by waiting for the end of the release. `VH20`
holds the figures. A holder with 1,000 tokens who leaves in the second of a harvest of 100 is paid 999,999,000 units,
and 1,089,998,910 when it waits the hour. In the first case 90,001,000 units stay behind the dead shares, and the
vault is dearer for the next holder: a deposit under 90,001 units is refused, 100 tokens buy 1,111 shares that are
worth 99,995,789 units, and the dead shares take their 1,000 parts of 2,111 of the next yield. The yield of a harvest made
while nobody holds a share belongs to whoever deposits first, who can leave with it (`VS24`).

**In the code:** `Vault.withdraw`, `Vault._locked`. **Tests:** `VH20`, `VW8`, `VS24`.

### WHY-14. The shared caller of frame transactions is served like any other caller

EIP-8141 (scheduled for Hegotá by EIP-8081; its text is a Draft) lets a transaction hold several calls, called frames.
A frame in the default mode calls a contract as `0xaa`, one address that everybody can call as. The vault does not
name that address and does not refuse it.

**Without it.** Refusing it would write into immutable code an address taken from a Draft, which can still change.
Leaving it alone costs little here. `deposit` and `withdraw` let the caller name the receiver, so a caller behind the
shared address routes the shares or the asset to a real account in the same call. Shares do not transfer, so nobody
can move a position onto the shared address afterwards.

**What it leaves, by design.** Whatever is booked for `0xaa` itself is anybody's, and whoever made that call bears it:
the shares of a deposit made as `0xaa` that names no receiver, and the presser's part of a harvest pressed as `0xaa`.
An owner that names it as the treasury, or offers it the ownership, gives either to everybody. `VR18` shows both
halves for a deposit: shares deposited for a named receiver are out of reach of the next caller behind the address,
and shares deposited for nobody are withdrawn by it.

**In the code:** `Vault.deposit`, `Vault.withdraw`, `Vault.harvest`, `Vault.takeCredit`. **Tests:** `VR18`, `VD4`, `VW2`.

### WHY-15. A harvest that brings nothing clears the record of the last yield

Every harvest writes its own yield into `lockedYield`, also when that yield is zero. The yield before it is then
released in full, so nothing of it is lost.

**Without it.** The time of the last harvest is written at every harvest. If an empty harvest left the old amount in
place, the vault would lock that yield a second time and release it again over the next hour, and a holder who leaves
in that hour would be paid too little.

**What it leaves, by design.** The next harvest that brings yield creates the storage slot again, and whoever presses
that harvest pays for it. `VG18` measures it (the rows are in `GAS-COSTS.md`). Under Glamsterdam's rules a harvest
after one with yield pays 122,467 gas, and a harvest after an empty one pays 230,387, of which 97,920 is state gas
(EIP-8037, scheduled). The presser is credited a tenth of the fee either way. Keeping the amount in the word that
already holds `fee` and `lastHarvest` would remove the cost. It would also need a checked narrowing of the amount to the
120 bits that are free there, so a yield above that size would be refused.

**In the code:** `Vault.harvest`, `Vault._locked`. **Tests:** `VG18`, `VH19`.

### WHY-16. A deposit takes no smallest number of shares from its caller

`deposit` has two arguments, the amount and the receiver. It returns the shares it minted, and `previewDeposit` says
beforehand what the current second would mint.

**Without it.** An argument for the smallest number of shares protects a caller from somebody who raises the price
between the signature and the inclusion, and gains by it. Nobody gains by raising this one: tokens sent to the vault
do not change it (`VD6`), a yield reaches it second by second and never in one jump (`VH14`), and an attacker who pays
for that yield gives at least a thousand times what the next depositor loses (`VW10`). The argument would protect from
nothing, and would be one more number for every wallet to get wrong.

**What it leaves, by design.** A deposit that is included later than its caller expected mints fewer shares, by the
yield released in between; these shares are worth what was paid, less the rounding (`VW4`). A token that keeps a part
of the transfer mints fewer too. A caller that wants a bound calls through a contract that compares the returned
shares with it and reverts. A preview is a price and no permission: it answers the same number while deposits are closed
or the cap is full (`VS2`). A withdrawal needs no bound: whatever others do in front of it in the same second, it pays at
least what `previewWithdraw` said (`VS3`).

**In the code:** `Vault.deposit`, `Vault.previewDeposit`. **Tests:** `VD6`, `VD7`, `VD19`, `VH14`, `VW4`, `VW10`, `VS2`, `VS3`.

### WHY-17. A loss of the asset's own balance is not shared between the holders

The books hold amounts. When an asset lowers the vault's balance by itself, the books do not follow: each share is
still owed what it was owed. A withdrawal that the balance no longer covers is refused by the token, the vault answers
`BadAsset`, and no share is burned.

**Without it.** To share such a loss the vault would have to price shares on its token balance, and every stranger
could then move the price with a transfer (WHY-2).

**What it leaves, by design.** Whoever withdraws first is paid whole, and the last holders bear the loss: their
withdrawals are refused until the balance covers them again. The vault is not to be created for an asset that can
shrink a balance by itself. `VX12` shows it with a balance that falls to four tenths: the holder's withdrawal is
refused, its shares stay, and the same call lands once the balance is back.

**In the code:** `Vault.withdraw`, `Vault._push`. **Tests:** `VX12`.

### WHY-18. Anyone may press a harvest, once an hour, and is credited a tenth of the fee

The vault needs somebody to ask the yield source for what it earned. Anyone may do it, and the pay comes out of the
fee, never out of the holders' part.

**Without it.** Only an account of the project could bring the yield in. If it stopped, the holders' yield would stay
in the source.

**What it leaves, by design.** Whoever presses chooses the second. A press while the source has nothing takes the
hour, and yield that arrives right after it waits for the next press, at least an hour (`VH8`: none of it is lost).
With a fee of zero nobody is paid for pressing, and the holders have to press for themselves. Deposits, withdrawals
and credits never wait for a harvest (`VH11`). A source of the zero address means that there is none, and a harvest is
refused. A harvest asks the source of that moment only: the yield of a replaced one waits in it (`VS33`).

**In the code:** `Vault.harvest`. **Tests:** `VH1`, `VH6`, `VH7`, `VH8`, `VH11`, `VS16`, `VS33`.

### WHY-19. The vault refuses only itself as a receiver, a treasury, a source or an owner

A caller names who receives its shares or its money, and the vault refuses one address: its own. Any other address is the
caller's choice, the asset, the feed and the yield source included.

**Without it.** Shares or a role given to the vault itself could never be used again, because the vault calls none of its
own entry points, and a vault that is its own yield source would refuse every harvest. A longer list of refused addresses
would be a guess: a contract that cannot use a share today looks like every other address.

**What it leaves, by design.** Somebody who names a contract that cannot act has given the money away, and bears it
(`VS14`). An owner that names a treasury unable to call `takeCredit` loses the later fees, and no holder's money.

**In the code:** `Vault.deposit`, `Vault.withdraw`, `Vault._write`, `Vault.offerOwnership`. **Tests:** `VD4`, `VW2`, `VO5`, `VO13`, `VS12`, `VS14`.

### WHY-20. A refusal of outside code keeps the words of whoever refused, except a transfer's

A transfer that fails is `BadAsset`, whatever the token said, because it is the one failure a holder has to tell from the
vault's own refusals. Every other failure reaches the caller as it was made: the error of the feed or of the yield source,
and an empty revert where an answer is missing or does not have the shape its interface promises (a balance, a price, the
decimals at the creation).

**Without it.** Turning each of them into an error of the vault needs a second body around every read. It would hide the
name of what broke from the person who has to repair it, and it would change no outcome: the call reverts either way.

**What it leaves, by design.** A wallet cannot name the cause of an empty revert. It means that one of the three outside
contracts did not answer as its interface says, and nothing moved.

**In the code:** `Vault._call`, `Vault.usdOf`, `Vault.harvest`, `Vault.constructor`. **Tests:** `VX7`, `VX9`, `VS5`, `VS8`, `VS9`, `VS15`, `VS16`.

### WHY-21. The events add up to the books

Every change of a total, of a holder's shares, of a credit, of a setting or of a role is announced, the ones the creation
writes included. The events of the vault, added up from the first one, give the same numbers its storage holds.

**Without it.** Somebody who follows the vault from outside (a wallet, a tax record, an auditor after an incident) would
have to ask an archive node for each past state, or trust the project's own record.

**What it leaves, by design.** The release of a yield is announced once, at the harvest: how much of it is released at a
given second is worked out from that event. `SettingsChanged` does not name who wrote: only the owner can, and the last
`OwnerChanged` before it says who that was.

**In the code:** the events of `Vault`. **Tests:** `VS13`, `VS25`, `VS30`, `VO3`, `VO6`, `VO15`.
