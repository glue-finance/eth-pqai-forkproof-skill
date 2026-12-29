# Security model

**What this file is for:** what the contracts promise, to whom, and under which assumptions: the scope, the actors,
the entry points, the guarantees with the tests that hold them, the open findings and the trust assumptions.
**Open next:** [`WHY.md`](WHY.md) for the reason behind each choice, [`FINDINGS.md`](FINDINGS.md) for the full entry
of each finding, `TESTS-LIST.md` for every test by id.

This file states what is true of the code in section 1, with no history.

## 1. Scope

A result of an audit or a test holds for one commit, built with one compiler profile.

| Item | Value |
| --- | --- |
| Commit | the one this file is read at: the document and the code are committed together, and `.forkproof/check.sh` compares them |
| Code in scope | `src/Vault.sol`, `src/Math512.sol`, `src/Errors.sol`, `src/Interfaces.sol` |
| Compiler | solc 0.8.28, optimizer on with 200 runs, `via_ir` off: the default profile of `foundry.toml`, which is the build that ships and the build the tests run |
| Chains | none: the vault is not deployed. The suite runs under the rules of Glamsterdam (`hardfork = "amsterdam"` in `foundry.toml`) |
| Dependencies, trusted at a version | none at a fixed version. The asset and the price feed are the two addresses given to the constructor and never change; the yield source is an address the owner writes |
| Out of scope | the code behind those three addresses, and the wallets that build the calls |

## 2. Actors

"Cannot" holds only what a test shows.

| Actor | Can | Cannot |
| --- | --- | --- |
| Stranger | deposit, press `harvest`, send the asset straight to the vault, use another person's signed approval before that person's own call | change a setting (`VO1`: every owner entry point refuses everybody but the owner), move another person's tokens, shares or credit (`VD24`: another's signature moves nobody's tokens; `VW13`: nobody burns shares it does not hold; `VW16`: nobody takes another's credit), change a price by sending tokens (`VD6`, `VW9`: a deposit mints and a holder is paid the same after it) |
| Depositor and holder | deposit for itself or for an account it names, withdraw at any time to any account but the vault, hold its shares for as long as it wants | transfer its shares (the vault has no such entry point), take yield released before it came (`VH15`: it earns only what is released after it came), profit from a deposit it takes out at once (`VW4`) |
| Whoever presses `harvest` | choose the second, once an hour has passed since the last harvest; be credited a tenth of the fee | press twice in one hour (`VH7`: the second press is refused), take yield with a deposit around its own press (`VH13`: the holders are paid what they are paid without it) |
| Owner | set the fee up to 20%, name the treasury and the yield source, set the cap, close and open deposits, hand its role over, give it up | touch a holder's shares or payment (`VO11`: the worst settings take nothing a holder has), close withdrawals (`VW7`: a holder is paid with deposits closed and the feed and the source dead), charge a higher fee on yield already shared (`VO12`), take a credit booked for a former treasury (`VW18`) |
| Treasury | take what is credited to it, when it wants | stop a harvest (`VX14`: a treasury the token refuses is credited, and the harvest lands) |
| The asset's issuer | what the token's own code allows: stop transfers, refuse an address, change balances, replace the code | stop another vault (`VX15`: a stopped token stops its own vault only), make the vault burn shares for a payment that did not happen (`VW14`, `VX12`: a refused payment leaves the shares in place) |
| The feed's operator | let deposits pass a cap, or have them refused, while a cap is set | reach a withdrawal or a harvest (`VW7`: a holder is paid while the feed is down), reach a deposit while no cap is set (`VD17`: it lands while the feed is down) |
| The yield source | send any amount or nothing, revert, call the vault back | stop a deposit, a withdrawal or a credit (`VH11`), pass a deposit off as yield (`VX21`: a deposit made inside a harvest is refused) |

## 3. Entry points

Every function of `Vault` that changes state. The vault has no `receive`, no `fallback`, no callback and no payable
entry point (`VX26`: it takes no coin, with a call or without one). "Value moved" is what enters or leaves the vault.
"Siblings" are the functions that write the same state. The first five share one lock: while one of them runs, a call
to any of them is refused `Reentrancy`.

| Entry point | Who may call | Guard | Value moved | Siblings |
| --- | --- | --- | --- | --- |
| `Vault.deposit(assets, receiver)` | anyone | the lock; `BadState` while deposits are closed, above the cap, and, with a cap set, for a price that is not positive, is more than an hour old or is dated later than now; `BadInput` for an amount of zero, for the vault as receiver, and for a deposit that would leave its receiver no share; `NoFunds` when nothing arrives; `BadAsset` when the token refuses | in: what arrives of `assets`, from the caller | `depositWithPermit`, `withdraw`, `harvest` |
| `Vault.depositWithPermit(assets, receiver, deadline, v, r, s)` | anyone | the same as `deposit`, which it runs after it tried the signature | in: the same | `deposit`, `withdraw`, `harvest` |
| `Vault.withdraw(shares, receiver)` | a holder of shares | the lock; `BadInput` for zero shares and for the vault as receiver; `NoFunds` for more shares than the caller holds; `BadAsset` when the token refuses | out: the shares' part of the released assets, to the receiver | `deposit`, `depositWithPermit`, `harvest` |
| `Vault.harvest()` | anyone, once an hour | the lock; `BadState` with no yield source and within an hour of the last harvest; the error of the source or of the token when one of them reverts | in: what the yield source sends; the fee on it is booked as two credits | `deposit`, `withdraw`, `takeCredit` |
| `Vault.takeCredit()` | an account with a credit | the lock; `NoFunds` with no credit; `BadAsset` when the token refuses | out: the caller's whole credit, to the caller | `harvest` |
| `Vault.setSettings(fee_, treasury_, capUsd_, depositsPaused_, yieldSource_)` | the owner | `Unauthorized` for anyone else; `BadInput` for a fee above 20%, for a treasury that is the zero address or the vault, and for the vault as yield source | none | none |
| `Vault.offerOwnership(next)` | the owner | `Unauthorized` for anyone else; `BadInput` for the vault itself | none | `acceptOwnership`, `renounceOwnership` |
| `Vault.acceptOwnership()` | the account the ownership was offered to | `Unauthorized` for anyone else | none | `offerOwnership`, `renounceOwnership` |
| `Vault.renounceOwnership()` | the owner | `Unauthorized` for anyone else | none | `offerOwnership`, `acceptOwnership` |

The constructor refuses an asset or a feed that is the zero address, a treasury that is the zero address or the vault,
and an asset with fewer than 6 or more than 18 decimals (`VO13`, `VO14`: such a vault is not created).

## 4. Guarantees

A guarantee is a promise in one sentence that a test can prove false. "Held by" names the tests, by id; the promise of
each test alone is in `TESTS-LIST.md`. A number is never reused.

| Id | The promise | Held by |
| --- | --- | --- |
| G-1 | A deposit is booked at what arrived in the vault, and mints that amount's part of all shares at the released assets of that second, rounded down. | `VD2`, `VD3`, `VD7`, `VD8`, `VD26`, `VX1`, `VX11` |
| G-2 | A withdrawal pays the burned shares' part of the released assets of that second, rounded down, to the account the holder names. | `VW1`, `VW2`, `VW4`, `VW5`, `VW19`, `VX2` |
| G-3 | No deposit, withdrawal, harvest, credit or donation lowers what a share that stays is worth. | `VD5`, `VW3`, `VW17`, `VO12`, `VI3` |
| G-4 | The yield of a harvest reaches the shares second by second over the hour after it, so an account that deposits before a harvest and withdraws after it in one transaction takes nothing of it. | `VH13`, `VH14`, `VH15`, `VH17`, `VH18`, `VH19`, `VI8` |
| G-5 | A deposit taken out at once never pays more than was put in, but for the first deposit of a vault that earned before it (`WHY-13`). | `VW4`, `VW5`, `VP4` |
| G-6 | Tokens sent straight to the vault change no share, no price, no payment and no yield. | `VD6`, `VH5`, `VW9`, `VX11`, `VI1` |
| G-7 | A holder can withdraw whatever the owner wrote and whatever the feed and the yield source do; only the asset's own code can refuse the payment. | `VW7`, `VO11`, `VH11`, `VI6` |
| G-8 | A call that the token refuses, or answers with anything but nothing or exactly `true`, reverts and moves nothing, and the same call can be made again. | `VD12`, `VW14`, `VX5`, `VX6`, `VX7`, `VX9`, `VX10`, `VX12`, `VX29` |
| G-9 | An account that the token refuses, or whose own code refuses a payment, stops its own call only, and a holder is then paid at another address it names. | `VX13`, `VX14`, `VX22` |
| G-10 | The fee on a yield is credited, a tenth of it to whoever pressed and the rest to the treasury, and each credit is paid whole, once, to the account it was booked for. | `VH1`, `VH2`, `VH3`, `VH4`, `VH6`, `VH21`, `VH22`, `VW15`, `VW16`, `VW18` |
| G-11 | No entry point that moves value runs inside another one, and any two of them can run one after the other in one transaction. | `VX17`, `VX18`, `VX19`, `VX20`, `VX21`, `VR8`, `VR19`, `VS20` |
| G-12 | A signed deposit needs no approval made before it, lands also when a stranger used the signature first, and moves the caller's own tokens only. | `VD21`, `VD22`, `VD23`, `VD24`, `VD29`, `VD30` |
| G-13 | With a cap set, no deposit takes the booked assets above the cap by one unit of the feed's price or more, and a deposit is refused for a price that is not positive, is more than an hour old or is dated later than now. | `VD14`, `VD15`, `VD16`, `VD27`, `VD32`, `VS1`, `VS6`, `VS7`, `VS8` |
| G-14 | The owner can never set a fee above 20%, and nobody but the owner writes a setting. | `VO1`, `VO4`, `VO5`, `VP1` |
| G-15 | The ownership moves only to an account that accepts it, and an ownership given up belongs to nobody for good. | `VO6`, `VO7`, `VO8`, `VO9`, `VO10`, `VO15` |
| G-16 | The first depositor cannot take from the next one: a donation takes nothing, and raising the price of a share through the yield costs at least a thousand times what the next depositor loses. | `VD1`, `VD18`, `VW9`, `VW10` |
| G-17 | A deposit that would mint no share is refused, never taken for nothing. | `VD18`, `VD19` |
| G-18 | A harvest runs at most once in an hour, counted in seconds, and anyone may press it. | `VH6`, `VH7`, `VR9` |
| G-19 | Every multiply-and-divide of the vault is exact over 512 bits, and refuses a result that does not fit 256 bits. | `VM1`, `VM3`, `VM5`, `VM6`, `VM7` |
| G-20 | A contract that reads `liveAssets` or `previewWithdraw` while the yield source runs inside a harvest is answered what it was answered before that harvest. | `VH23`, `VS21` |
| G-21 | At every gas limit a call that moves value lands whole or moves nothing. | `VS23`, `VS36` |
| G-22 | The vault's events, added up, give its assets, its shares, each holder's shares and each credit. | `VS25`, `VS13`, `VS30` |
| G-23 | The same amount moved in several calls never gives more than in one, and costs the holders who stay nothing. | `VS22`, `VS35` |

G-5 and G-14 are also proved, for every number and every caller, and not only tested: G-14 on the vault's compiled code, G-5 on a model
of its arithmetic. [`formal/README.md`](../formal/README.md) says what each proof supposes and what is not proved.

## 5. Invariants

What must be true after every call, whoever made it. The coverage walk is the test that shows the campaign reaches the
states the invariants are about: every action lands, every refusal is met, a yield is seen half released, and a holder
leaves whole.

| Id | The invariant | Campaign | Coverage walk |
| --- | --- | --- | --- |
| `VI1` | Every token the vault holds is booked to the shareholders, booked as a credit, or was sent to it with no call. | `test/invariant/VaultInvariant.t.sol` | `test_coverage_VI7_everyActionLandsAndEveryRefusalIsMet` |
| `VI2` | The shares of the holders and the 1,000 dead shares are all the shares there are. | the same | the same |
| `VI3` | No action ever leaves a share worth less of the released assets than before it. | the same | the same |
| `VI4` | What came in is what went out and what is still there, to the unit. | the same | the same |
| `VI5` | The holders' withdrawals together ask for no more than is released, and what is released is no more than is booked. | the same | the same |
| `VI6` | Every call lands or is refused exactly as the vault's rules say, and no withdrawal is refused. | the same | the same |
| `VI8` | The yield is released by its rule at every moment, and every deposit and payment is priced on what is released. | the same | the same |

`VI7` is the walk itself. `FOUNDRY_PROFILE=deep` runs the same campaign longer.

## 6. Open findings

| Id | Severity | State | What happens |
| --- | --- | --- | --- |

No finding is open. The closed one stands in [`FINDINGS.md`](FINDINGS.md).

## 7. Known limitations and trust assumptions

What the design accepts, and who is trusted with what. A behaviour stated here, or in `WHY.md` under "What it leaves,
by design", is not a finding.

- **The asset's issuer.** The vault holds one token, chosen at its creation. The worst: an issuer that can stop the
  token or refuse the vault's address stops every deposit, withdrawal and credit for as long as it wants (`VX15`,
  `VX16`: nothing is lost, and the same calls land once the token allows them), and an issuer that can take tokens out
  of the vault's balance takes what the holders own. The vault has no defence against its own asset.
- **An asset whose balances shrink by themselves.** The loss is not shared: whoever withdraws first is paid whole, and
  the last holders wait for tokens that are not there. The vault is not to be created for such a token (`VX12`: a
  payment the vault cannot cover is refused and burns no share). The reason is WHY-17.
- **The yield source.** The owner writes its address. The worst: it sends nothing, or reverts every harvest, and no
  new yield reaches the holders until the owner names another source (`VH10`, `VH11`: the harvest reverts, and
  deposits, withdrawals and credits go on). Yield it sends outside `harvest` is booked to nobody (WHY-2). The vault gives it no allowance and no tokens.
- **The feed's operator.** The feed is read for the deposit cap only. The worst, while a cap is set: a price that is
  too low lets deposits pass above the real cap, and a price that is too high, zero, or not written for more than an
  hour makes the vault refuse deposits (`VD14`, `VD15`). No share and no payment is priced on it. The feed can never be
  replaced: when it ends, the owner sets the cap to zero.
- **Whoever fills the cap.** While a cap is set, the room under it goes to whoever comes first, and one account can hold
  all of it until it withdraws (`VS4`). It pays for every share it holds, and nobody inside is touched. The reason is
  WHY-10.
- **The owner.** The worst: it closes deposits for good, writes a fee of 20% just before a harvest, so that yield
  still waiting in the source pays the higher fee, names itself as the treasury, and names a source that never sends
  anything. It cannot touch a share, a payment or yield already shared (`VO11`, `VO12`). The key can be given up, and
  the settings then stay as they are for good (`VO10`).
- **Whoever presses `harvest`.** The worst: it presses when the source has nothing, and yield that arrives a second
  later waits for the next press, at least an hour (`VH8`: nothing of it is lost). A stranger can do that every hour,
  and pays its own gas each time.
- **The caller's own amounts.** `deposit` takes no smallest number of shares, so a depositor who wants a bound reads
  `previewDeposit` first. The reason, and what can move between the two, is WHY-16.
- **Shares do not transfer.** A position can be moved only by a withdrawal and a deposit. A holder that loses its key
  loses its shares.
