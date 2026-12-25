# Attack map

**What this file is for:** the attacks that were tried on the contracts: what the attacker does, the tests that do it, and
what the attacker meets. Whoever wants to break the contracts starts here: pick a row, run its tests, then try the variant
that no row names.
**Open next:** [`TESTS-LIST.md`](TESTS-LIST.md) for every test by id, [`SECURITY.md`](SECURITY.md) for the promises an
attack aims at, [`FINDINGS.md`](FINDINGS.md) for the attacks that worked.

## How to read a row

An attack is what somebody does and what they want from it. "Tests" names the tests that do it, by id. The outcome is one of
five:

| Outcome | What it means |
| --- | --- |
| `holds` | the attack gains nothing and stops nobody, and the tests assert it |
| `by design` | the effect is real, bounded and chosen: the row names the entry of [`WHY.md`](WHY.md) or the point of section 7 of [`SECURITY.md`](SECURITY.md) that says so |
| `out of scope` | the effect needs somebody the contracts trust to act against them: the row names who |
| `not testable` | no test on a local chain can make the attack: the row says what was read instead |
| `open` | the attack works today: the row names the finding (`F-n`) |

A row is written when the attack was tried, whatever came out. `check_docs.py` looks up every test and every id a row names.

## Attacks

### The price of a share

| Attack | Tests | Outcome | What the attacker meets |
| --- | --- | --- | --- |
| Open the vault with the smallest deposit, send it tokens, and make the next depositor's shares worth nothing | `VD6`, `VW9` | holds | A share is priced on the vault's books, so tokens sent to it change no price |
| Do the same through the yield source: pay a yield to raise the price of a share before somebody deposits | `VW10`, `VD19` | holds | It costs at least a thousand times what the next depositor can lose, and a deposit that would mint no share is refused |
| Deposit just before a harvest and withdraw just after it, in one transaction, with borrowed money | `VH13`, `VH14`, `VH15` | holds | Nothing of the yield is released in the second of the harvest |
| Deposit and withdraw at once, at the second where the rounding pays | `VW4`, `VW5`, `VW19` | holds | Both roundings go against the caller, so the round trip never pays a profit |
| Send tokens to the vault, or hold a token that grows by itself, and harvest it as yield | `VH5`, `VX11` | holds | A harvest counts only what arrives while the source runs |
| Cut one deposit or one withdrawal into many, so that each rounding pays | `VS22`, `VS35` | holds | The parts give at most what one call gives, and the holders who stay lose nothing |
| Put a deposit, a withdrawal, a harvest or a gift in front of somebody's withdrawal | `VS3` | holds | It pays at least what its preview said |
| Be the first depositor after a harvest that nobody held a share in | `VS24` | by design | That yield belongs to whoever deposits first (WHY-13) |
| Leave first after the asset lowered the vault's balance by itself | `VX12` | by design | Whoever leaves first is paid whole and the last holders bear the loss (WHY-17). The vault is not to be created for such a token |
| Wait for the last holder to leave during a release, then take what it left | `VH20`, `VW8` | by design | The unreleased yield stays behind the dead shares and nobody collects it. The last holder avoids it by waiting an hour (WHY-13) |

### Money in and out

| Attack | Tests | Outcome | What the attacker meets |
| --- | --- | --- | --- |
| Deposit a token that keeps a part of every transfer, and be booked for what was sent | `VX1`, `VX3` | holds | What arrived is measured and booked |
| Be booked for a payment that never happened, with a token that answers `false`, answers something that is not a yes, or has no code | `VD12`, `VX5`, `VX9`, `VX10`, `VX29` | holds | Every answer but nothing and exactly `true` is refused `BadAsset` |
| Start a second deposit inside the token's transfer, so that one payment is measured twice | `VX17`, `VX18` | holds | One lock covers every entry point that moves value: `Reentrancy` |
| Call back while a withdrawal or a credit is being paid, and be paid twice | `VX19`, `VX20` | holds | The books are written before the payment, and the lock refuses the second call |
| Deposit from inside a harvest, as the yield source, and have the deposit counted as yield too | `VX21` | holds | The lock refuses the deposit |
| Read the price of a share from inside a harvest, for another protocol that trusts it at that moment | `VH23` | holds | The read answers what it answered before the harvest |
| Burn another holder's shares, or take another payee's credit | `VW13`, `VW16` | holds | Each entry point pays from the caller's own record only |
| Read the price of a share from inside a deposit's payment, or while a payee is being paid | `VS21` | holds | The read answers the state before the deposit, or the one after the payment, never one in between |
| Deposit the largest number of a token that reads it as "everything I have" | `VS17`, `VS26` | holds | What arrived is booked |
| Name the vault as its own yield source, treasury, owner or receiver | `VS12`, `VO5`, `VD4` | holds | `BadInput` |
| Take one credit twice, or have it paid out of the holders' asset | `VW15`, `VW17`, `VI1` | holds | The credit is cleared before it is paid, and it was taken out of the holders' part when it was booked |

### Stopping somebody else

| Attack | Tests | Outcome | What the attacker meets |
| --- | --- | --- | --- |
| Be a presser or a treasury that the token refuses, so that no harvest can end | `VX14` | holds | The fee is credited, never sent: nobody's wallet is called in a harvest |
| Answer a call with a megabyte of data, or refuse with one, so that the caller pays for reading it | `VX23`, `VX24` | holds | The answer of the source is not read. Its refusal stops the harvest and nothing else |
| Break the feed and the source, and hold the holders' money | `VW7`, `VH11` | holds | A withdrawal reads neither of them |
| Fill the room under the deposit cap, or put one unit in front of a deposit that takes exactly what is left | `VS4` | by design | The room goes to whoever comes first and pays for its shares (WHY-10). Nobody inside is touched |
| Choose the gas limit so that a call stops half way | `VS36`, `VS23` | holds | At every limit a call lands whole or moves nothing |
| Open many accounts until a harvest no longer fits a block | `VG12` | holds | A harvest costs the same for any number of holders |
| Press the harvest each hour while the source is empty, so that yield always waits | `VH8` | by design | Yield can wait an hour longer, none of it is lost, and the presser pays its own gas (WHY-18) |
| As a block builder, leave a holder's withdrawal out of the blocks | none | not testable | A local chain has no builder. Read instead: `withdraw` has no deadline, and no later call lowers what a share is worth (`VI3`) |
| As the token's issuer, stop the token or refuse the vault's address | `VX15`, `VX16` | out of scope | The issuer is trusted by whoever creates the vault. Nothing is lost, and the same calls land once the token allows them |

### Signatures, the owner and the feed

| Attack | Tests | Outcome | What the attacker meets |
| --- | --- | --- | --- |
| Copy a signed approval from the public queue and use it first, so that the holder's deposit fails | `VD22` | holds | The deposit goes on with the allowance the stranger has just set |
| Use one's own signature twice | `VS29` | holds | The second deposit finds no allowance, and nothing moves |
| Pass the cap, the price or the pause through the signed entry point | `VS1` | holds | It runs the plain deposit, with every check |
| Deposit with a signature another holder gave | `VD24` | holds | The vault asks the token for the approval of its own caller |
| As the owner, write the worst settings and take what the holders have | `VO11`, `VO12`, `VW18` | holds | No setting reaches a share, a payment, a credit or a yield already shared |
| As the owner, raise the fee to a fifth just before a harvest | `VO4`, `VO12` | by design | The yield still in the source pays the new fee, at most 20% (section 7 of SECURITY.md, the owner) |
| As the feed's operator, answer a price that is too low, so that deposits pass above the cap | `VD14`, `VD15` | out of scope | The feed is trusted for the cap and for nothing else. A price that is not positive, older than an hour or dated later than now is refused (`VS6`) |
| Take the ownership before the account it was offered to, or use its powers while the offer stands | `VO6`, `VO7`, `VS31` | holds | Only the account named can accept |

### Forks and the order of calls

| Attack | Tests | Outcome | What the attacker meets |
| --- | --- | --- | --- |
| Withdraw the shares somebody deposited as the shared caller `0xaa` | `VR18` | by design | Shares booked for `0xaa` are anybody's. A caller behind that address names a receiver (WHY-14) |
| Leave the lock taken for the next call of the same transaction | `VR8`, `VR19` | holds | The lock is given back at the end of each call |
| Put two calls of one second in the other order | `VR14` | holds | Every account ends with the same |
| Wait for a fork that prices an operation higher, and let a call inside the vault run out of gas on purpose | `VR1`, `VR7` | holds | No source reads or writes an amount of gas, and the one place that goes on after a failed call leaves the caller where a plain deposit would |

## Where to push next

What nobody has tried yet, or has tried in one shape only. The next reviewer begins here.

- **A campaign on a hostile token.** The random campaign runs on a well-behaved token with 6 decimals. Each hostile token is met
  in tests of its own, one call at a time, and never in a long random life of the vault.
- **The end of the ownership in a long life.** The campaign rewrites every setting, moves the price and hands the ownership
  over. It never gives the ownership up, which `VO10` shows alone.
- **One yield source behind two vaults.** Every vault of the tests has a source of its own. What one vault's harvest does to
  the yield of the other depends on the source, and no test shows it.
- **Real contracts.** The vault is deployed nowhere, so no test runs it against a real token or a real feed at a named block.
