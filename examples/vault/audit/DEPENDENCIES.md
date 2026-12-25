# What the app needs in order to run

**What this file is for:** saying, in words a user can check, whether the app is fully on-chain or needs other
contracts, off-chain data, keys or off-chain programs, entry point by entry point; and what was done about each part.
**Open next:** [`SECURITY.md`](SECURITY.md) for the guarantees these assumptions sit under, [`WHY.md`](WHY.md) for the
reason each dependency stays, and the "CROPS" page of the review app, which reads the same answer from
the code.

This file states what is true of the code today, with no history.

## 1. The answer in one sentence

The logic is on-chain. A withdrawal needs nothing but the asset's own token; deposits need a price feed while the
owner has set a cap; new yield needs a yield source and somebody who presses `harvest`; and one key can change the
settings and close deposits, and cannot touch a withdrawal.

| Question | Answer | Because of |
| --- | --- | --- |
| Does it run without any other contract? | no | the asset's token; the yield source, for `harvest` only |
| Does it run without anything off-chain bringing data in or pressing a step? | no | the price feed, for deposits while a cap is set; `harvest`, which anyone may press; the signature of `depositWithPermit`, which the depositor makes and `deposit` does without |
| Is it free of keys that can change its rules, stop it or change its code? | no | the owner: the fee, the treasury, the cap, closing deposits, the yield source. No key can change the code |
| Can people use it without a website, an indexer or a server of the project? | yes | there is no website, no indexer and no server: every entry point is called directly, and no proof or signature of the project is needed |

## 2. What a user can always do

The entry points that are open to anyone and need no off-chain part and no key of this app. Every way out of the vault
is in this list. The "Needs" column names the token whose own code each one runs: the asset's issuer is the one
outside party that can stop them, when the token has a pause or a blocklist (section 3).

| Entry point | Needs | Proved by |
| --- | --- | --- |
| `Vault.withdraw` | the caller's shares and the asset's token | `VW7`: a holder is paid the same with deposits closed, the feed dead and the yield source dead. `VO10`: and after the owner gave the ownership up. `VI6`: the campaign meets no refused withdrawal |
| `Vault.takeCredit` | a credit of the caller and the asset's token | `VH11`: a credit is paid while the yield source reverts. `VW18`: and after the owner named another treasury |

Ways out that are not in the list: none.

How to leave without any website, with Foundry's `cast` and any node (a block explorer's "write contract" page makes
the same two calls):

```bash
cast call <vault> "sharesOf(address)(uint256)" <holder> --rpc-url <any node>
cast send <vault> "withdraw(uint256,address)" <shares> 0x0000000000000000000000000000000000000000 \
  --rpc-url <any node> --account <the holder's>
```

A receiver of the zero address is the caller. A credit is read with `creditOf(address)(uint256)` and taken with
`takeCredit()`.

## 3. Each dependency

One section per thing the app needs.

### The asset's token

- **What it is here:** the ERC-20 given to the constructor; it cannot be changed.
- **What stops when it stops:** `deposit`, `depositWithPermit`, `withdraw`, `takeCredit`, and a `harvest` that has
  yield to bring. Nothing is lost, and the same calls land once the token works again.
- **What its holder can do:** an issuer that can stop the token or refuse the vault's address stops all of these for
  as long as it wants. An issuer that can take balances away takes the holders' assets.
- **What was done:** what arrives is measured and booked; a token that answers `false`, answers nothing or keeps a
  part of a transfer is handled as `SECURITY.md` says; the treasury and the presser are credited and never paid inside
  somebody else's call. Against an issuer that freezes the vault nothing can be done in the vault.
- **The test:** `VX1` (a taxed deposit books what arrived), `VX15` (a stopped token stops its own vault only, which
  goes on afterwards), `VX16` (a vault the issuer refuses loses nothing and pays again once released).

### The price feed

- **What it is here:** the feed given to the constructor; it cannot be changed. `deposit` and `depositWithPermit` read
  it for the cap in USD, and only while a cap is set.
- **What stops when it stops:** deposits, once the last price is more than one hour old, while a cap is set. Nothing
  else.
- **What its holder can do:** a false price lets deposits pass the cap or has them refused. It moves no funds and
  changes no share.
- **What was done:** the price has to be positive, at most one hour old and not dated later than now. `withdraw` does not read the feed, and an
  owner who sets the cap to zero takes the feed out of deposits.
- **The test:** `VD14` (a price of zero or below is refused), `VD15` (a price is taken up to one hour old), `VS6` (a
  price from the future is refused), `VS5` (a feed that reverts stops deposits only), `VD17`
  (with no cap a deposit lands while the feed is down), `VW7` (so does a withdrawal, always).

### The yield source

- **What it is here:** a contract whose address the owner writes with `setSettings`; `harvest` asks it for yield.
- **What stops when it stops:** new yield. Deposits, withdrawals and credits go on.
- **What its holder can do:** send nothing, or revert every harvest, until the owner names another source. It holds no
  tokens of the vault and has no allowance from it.
- **What was done:** only what arrives between two readings of the balance counts as yield; a call that the source
  makes back into the vault is refused by the lock.
- **The test:** `VH10` (a source that reverts stops the harvest and does not take the hour), `VH11` (it stops nothing
  else), `VX21` (a deposit it makes inside a harvest is refused and is no yield).

### Whoever presses `harvest`

- **What it is here:** any account. The vault needs a press for yield to come in, once an hour at most.
- **What stops when it stops:** new yield stays in the source until somebody presses. Nothing else waits on it.
- **What its holder can do:** choose the second of the harvest, and take the hour with a press while the source is
  empty, so that later yield waits for the next press.
- **What was done:** anyone may press, and is credited a tenth of the fee; the yield is released over the hour after
  the harvest, so the choice of the second gives the presser nothing of the holders' yield.
- **The test:** `VH6` (anyone may press, for the same part), `VH8` (an empty press costs the holders no yield), `VH13`
  (a deposit around a harvest takes nothing of it).

### The owner

- **What it is here:** one address: whoever created the vault, until another account accepts the ownership or the
  owner gives it up.
- **What stops when it is lost:** the five settings can never change again. Nothing a holder needs stops.
- **What its holder can do:** set the fee up to 20% of the yield of later harvests, name the treasury, set the cap,
  close deposits, name the yield source. It cannot touch a share, a payment, a credit or a withdrawal.
- **What was done:** the fee is bounded in the code where it is written; `withdraw` reads no setting; the ownership
  moves only to an account that accepts it.
- **The test:** `VO4` (a fee above 20% is refused), `VO11` (the worst settings take nothing a holder has), `VO12` (a
  higher fee reaches later yield only), `VO7` (nobody but the account it was offered to can accept the ownership).

## 4. Outside the contracts

What no contract shows: a website, an indexer, a server, a bot, files kept off-chain, the people behind a key. The
same list, in a form the review app reads, is `.forkproof/dependencies.json`.

| Part | Who runs it | Without it | What it can do |
| --- | --- | --- | --- |
| The operator of the price feed | whoever writes the feed's prices | while a cap is set, deposits are refused once the last price is more than an hour old | decide which deposits pass the cap |
| Somebody who presses `harvest` | anyone | new yield stays in the source | choose the second of a harvest |
| The holder of the owner's key | whoever created the vault, or the account it handed the ownership to | the settings stay as they are | what "The owner" in section 3 says |
| A website, an indexer, a server, files kept off-chain | there is none | nothing changes | nothing |

## 5. Who is trusted, and for what

Every outside contract and every person the guarantees depend on, with the limit of the trust.

| Trusted | For | Not for |
| --- | --- | --- |
| The asset's issuer | not stopping the token, not refusing the vault's address and not taking its balance | telling the vault the truth in an answer where the vault can measure: a deposit and a yield are measured |
| The feed's operator | a price near the market's while a cap is set | the safety of any deposit already made: no share and no payment is priced on the feed |
| The yield source | sending the yield it earned | the holders' principal, which it never holds |
| The owner | choosing a treasury that can take its credit and a yield source that works, and opening deposits again after it closed them | the holders' assets and their way out |
| Whoever presses `harvest` | pressing from time to time | anything else: a press at the worst moment delays yield and takes none |
