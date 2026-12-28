# Filled audit documents: what a good row looks like

**What this file is for:** one filled example of each part of the audit documents that `init.py` writes into a project.
Read the part you are about to write, then write your own from your own code.
**Open next:** [writing.md](writing.md) for the sentences, [docs-in-step.md](docs-in-step.md) for when a document
changes, [../audit/findings.md](../audit/findings.md) for the life of a finding.

Everything here is about an invented vault that takes one token and gives shares. It stays in the skill on purpose:
nothing invented goes into a project. The documents `init.py` writes hold what the scan read in the project's own code
and `not answered yet` for the rest, and the review app shows only what is about the project. Never copy a row from this
page into a project and leave it there.

## Contents

- [SECURITY.md](#securitymd)
- [WHY.md](#whymd)
- [FINDINGS.md](#findingsmd)
- [DEPENDENCIES.md](#dependenciesmd)
- [FORK-EXPOSURE.md](#fork-exposuremd)
- [ARCHITECTURE.md](#architecturemd)
- [ATTACK-MAP.md](#attack-mapmd)

## SECURITY.md

Scope (section 1):

| Item | Value |
| --- | --- |
| Commit | the full hash that `git rev-parse HEAD` prints |
| Code in scope | `src/Vault.sol`, `src/Errors.sol` |
| Compiler | solc 0.8.28, optimizer on with 200 runs, `via_ir` off: the default profile of `foundry.toml`, which is the build that ships and the build the tests run |
| Chains | Ethereum mainnet |
| Dependencies, trusted at a version | the asset's own token contract, at the address given to the constructor |
| Out of scope | the code of the token and of the price feed, which are named in `DEPENDENCIES.md` |

Actors (section 2):

| Actor | Can | Cannot |
| --- | --- | --- |
| Owner | set the deposit cap, open and close deposits, hand its role over, renounce it | touch a holder's shares, close or delay a withdrawal, move the vault's tokens |

Entry points (section 3):

| Entry point | Who may call | Guard | Value moved | Siblings |
| --- | --- | --- | --- | --- |
| `Vault.deposit(assets, receiver)` | anyone | refused while deposits are closed, for an amount of zero, and above the cap | in: up to `assets` of the token, from the caller | `withdraw` |

Guarantees (section 4). This one is red, because the finding F-1 below is open:

| Id | The promise | Held by |
| --- | --- | --- |
| G-1 | Tokens that somebody sends straight to the vault before a deposit, up to the size of that deposit, take at most a millionth of it from the depositor. | `VD3`, red: F-1 is open |

Invariants (section 5):

| Id | The invariant | Campaign | Coverage walk |
| --- | --- | --- | --- |
| `VI1` | All shares together are never worth more than the tokens the vault holds. | `test/invariant/VaultInvariant.t.sol` | `test_coverage_VI9_depositsLossesAndFullExits` |

Open findings (section 6):

| Id | Severity | State | What happens |
| --- | --- | --- | --- |
| F-1 | High | OPEN, waits for a choice between its fix options | Tokens sent to the vault before a deposit take part of that deposit, and the holder of the earlier shares keeps it. |

Known limitations and trust assumptions (section 7):

- **The asset**. The vault holds one token, chosen at deployment and never changed. If the token's issuer
  blocks the vault's address, the token refuses every withdrawal until the issuer lifts the block. The shares are not
  lost, and the same withdrawal can be made again.
- **The owner**. It can close deposits for ever. It cannot stop a withdrawal (`VR2`).

## WHY.md

### WHY-1. A deposit is booked at what arrived, not at what was asked for

The vault reads its token balance before and after it pulls a deposit, and mints shares for the difference. The amount
the caller names is only the most the vault may pull.

**Without it.** Some tokens keep a part of every transfer. If the vault booked the amount asked for, a deposit of 100
of such a token would bring in 98 and be credited as 100. The missing 2 would come out of the other holders' tokens,
and the last one to leave would find too little.

**What it leaves, by design.** The depositor of such a token pays the token's own fee: 98 arrive, and the shares are
worth 98. A token whose balances change by themselves, with no transfer, is not covered: the vault is not to be
deployed on one.

**In the code:** `Vault.deposit`, `Vault._pull`. **Tests:** `VD1`, `VD2`.

## FINDINGS.md

### F-1. Tokens sent to the vault before a deposit take part of that deposit

- **Severity:** High. The loss is permanent, and the attacker can create the condition by itself.
- **State:** OPEN, waits for a choice between the fix options.
- **What happens.** An attacker holds the vault's only share, one raw unit. It sends 1,000 tokens straight to the
  vault, and a depositor then puts in 1,500 tokens. The depositor receives one share instead of 1.5, gets 1,250 tokens
  back when it leaves, and the 250 tokens it lost belong to the attacker's share.
- **Shape:** `src/Vault.sol`, `deposit` and `withdraw`. Both price a share on the token's `balanceOf(vault)`, which
  anybody can raise by a plain transfer, and `deposit` rounds the shares down.
- **Witness:** guarantee `test_VD3_aDonationTakesAtMostAMillionthOfADeposit` in `test/vault/VaultDeposit.t.sol`, red
  with 1,250 tokens where 1,500 are due; proof `test_POC_aDonationTakesASixthOfADeposit` in
  `audit-poc/Donation.t.sol`, green with 250 tokens taken.
- **Fix options:**
  - **A. The vault counts only what its own entry points booked.** A deposit and a withdrawal change a total that the
    vault stores; tokens sent straight to the vault are in no book.
    - For: a transfer no longer changes any price, so the whole class is gone.
    - Against: whoever sends yield to the vault by a plain transfer must call an entry point instead, and tokens sent
      by mistake stay in the vault for ever.
    - Same as elsewhere: matches WHY-1, by which a deposit is booked at what arrived.
    - Cost: one stored number, one new entry point for yield, its tests. Gas: not measured.
  - **B. The vault prices as if 1,000,000 more shares and one more raw unit existed.**
    - For: yield can still arrive by a plain transfer, and the attacker loses about half of what it sends.
    - Against: the loss is bounded, not gone. In the case above it is 0.0002 tokens of 1,500. It grows when the
      attacker sends much more than the deposit, and the attacker then loses far more than the depositor.
    - Same as elsewhere: no other price in the contract uses such an offset.
    - Cost: two lines in the pricing, the tests of every rounding. Gas: not measured.
  - **C. The vault refuses a deposit that loses more than a millionth to rounding.**
    - For: the smallest change, and nobody can lose more than that.
    - Against: anybody who sends tokens to the vault can then make it refuse other people's deposits.
    - Same as elsewhere: no other entry point refuses a caller for the price.
    - Cost: one check and its tests. Gas: not measured.
  - **Accept it.**
    - For: nothing to build.
    - Against: every deposit can be robbed while the supply of shares is small.
    - Same as elsewhere: no. It breaks guarantee G-1, which has to be withdrawn.
- **Ruled out:** a smallest number of shares named by the depositor, as the only change. It protects the callers that
  set it, and a caller that passes zero is still robbed.

A closed finding is one line: `| F-3 | FIXED | G-2, held by VR4; the reason is WHY-5 |`. One the builder decided to keep
says how bad it is, who loses what, and the builder's reason in the builder's own words, because the bug is still in the
code:

`| F-4 | ACCEPTED (low) | a holder who leaves in the same second as a harvest gets no part of it, at most one hour of yield. The builder's reason: "an hour of yield is not worth a queue". VH14 states it; WHY-6 |`.

## DEPENDENCIES.md

The answer in one sentence (section 1):

The logic is on-chain. Deposits need a price feed; withdrawals need nothing but the token. One key can change the fee
and close deposits, and cannot touch a withdrawal.

| Question | Answer | Because of |
| --- | --- | --- |
| Does it run without anything off-chain bringing data in or pressing a step? | no | the price feed (deposits only); `harvest`, which anyone may press |
| Is it free of keys that can change its rules, stop it or change its code? | no | the owner: fee, treasury, cap, closing deposits |

What a user can always do (section 2):

| Entry point | Needs | Proved by |
| --- | --- | --- |
| `Vault.withdraw` | the asset's token only | `VW12`: with the feed stale, deposits closed and the owner renounced, a holder withdraws in full |

The direct call to leave: read the shares with
`cast call <vault> "sharesOf(address)(uint256)" <holder> --rpc-url <any node>`, then send
`cast send <vault> "withdraw(uint256,address)" <shares> <receiver> --rpc-url <any node> --account <the holder's>`.

Each dependency (section 3). First the projects, by name:

| Depends on | Its source | What the app uses of it | How it was found |
| --- | --- | --- | --- |
| Chainlink Data Feeds | `https://github.com/smartcontractkit/chainlink-evm` | `AggregatorV3Interface.latestRoundData`, in `deposit` | the interface is imported from the installed package `@chainlink/contracts`, whose `package.json` names that repository |

Then one section per thing the app needs:

### The asset's token

- **What it is here:** the ERC-20 given to the constructor; it cannot be changed.
- **What stops when it stops:** every entry point that moves the asset, the withdrawal included.
- **What its holder can do:** an issuer that can pause or block addresses can stop the vault's transfers.
- **What was done:** amounts are booked as measured; a token that answers `false`, answers nothing or keeps a part of
  the transfer is handled as `SECURITY.md` says; a payee nobody chose is credited and never pushed to.
- **The test:** `VX1` to `VX9`.

### The price feed

- **What it is here:** the feed given to the constructor; read by `deposit` for the cap in USD.
- **What stops when it stops:** deposits, once the last answer is older than one hour. Nothing else.
- **What its holder can do:** a false price lets deposits pass or stop against the cap. It moves no funds.
- **What was done:** the answer must be positive and at most one hour old; `withdraw` does not read the feed.
- **The test:** `VD14`, `VD15`, `VW12`.

### The owner

- **What it is here:** one address, handed over in two steps, renounceable.
- **What stops when it is lost:** the settings can never change again. Nothing a user needs stops.
- **What its holder can do:** set the fee up to 20% of harvested yield, name the treasury, set the cap, close
  deposits, name the yield source. It cannot touch shares, principal or a withdrawal.
- **What was done:** every setting is bounded in code, at the write.
- **The test:** `VO1` to `VO9`.

Who is behind each part (section 4):

| Part | Who runs it | Without it | What it can do |
| --- | --- | --- | --- |
| The owner's key | the builder's word, asked in the chat: a multisig of three out of five people | the settings stay as they are | what "The owner" above says |
| Somebody who presses `harvest` | anyone | new yield waits; nothing else does | choose the second of a harvest |

Who is trusted, and for what (section 5):

| Trusted | For | Not for |
| --- | --- | --- |
| The asset's issuer | not freezing the vault's address | nothing else: no promise depends on the token's other behaviour |
| The feed's operators | a price within the market's range | the safety of deposits already made |
| The owner | choosing a treasury and a yield source that work | users' principal and their way out |

## FORK-EXPOSURE.md

One of the fifteen rules (section 2):

| Rule | Where this project stands | The test that pins it |
| --- | --- | --- |
| 1. Gas and child calls | No `gasleft()`, no `{gas: N}`, no stipend in `src/`. `Vault.harvest` calls the strategy with all the gas. `Vault.claim(untilEpoch)` takes the length of its walk from the caller, and `emergencyExit` walks nothing. | `VLT3`: every GAS instruction of the built runtime is the gas argument of a call. `VLT4`: one long claim pays the same as its parts. |

A place that goes on after a failed call (section 3):

| Site | What is called | What the contract does on failure | Can the caller force it? | What is left, and who can act later | Class |
| --- | --- | --- | --- | --- | --- |
| `src/Vault.sol:210`, `_payOrCredit` | `asset.transfer(owner, amount)`, the token's own code | Adds `amount` to `owed[asset][owner]`, emits `PayoutCredited`, and the exit goes on to the next asset. | Yes, when the transfer costs more than about 63 times what the exit still has to do; and by a frame's state budget when the transfer opens the owner's first balance. | The whole amount, in `owed[asset][owner]`; the owner withdraws it at any time with `withdrawOwed`, which reverts and changes nothing if the token still refuses. Nothing is stored about the refusal. | TOLERATED (`WHY-4`; pinned by `VLT12`) |

For each row, three answers in one line each:

1. **Who is refused if the call simply reverted?** `_payOrCredit`: the holder of a basket, who could not
   leave with the other assets while one of them refuses that wallet.
2. **Can the failure last?** `_payOrCredit`: yes, a token can block a wallet for good; the owner can name
   another address in `withdrawOwed`.
3. **Can the decision be taken before the call?** `_payOrCredit`: no, only the token's own code knows whether
   it refuses.

A weak point (section 4):

- **The reward clock is 32 bits wide.** STATE: FINE (the builder, 2026-12-24): the subtraction is modulo
  2^32, so the wrap in 2106 never reverts and an interval under 2^32 seconds is still measured right. Every window of
  the vault is in seconds, so shorter slots (EIP-8198, 12 s to 10 s, candidate K*) change none of them. Pinned by
  `VLT21`, which runs one deposit across the wrap.

A point about the day of the deploy (section 5). Contracts that are already deployed do not stop working because of it, so
it sets no expiry date:

- **The deploy cost against the block gas limit.** STATE: TO CHECK BEFORE THE DEPLOY (the builder, 2026-12-24): read the
  block gas limit of the target chain on that day. The creation needs 10,526,222 gas in all under Glamsterdam's rules
  (EIP-8037, scheduled), and the limit of mainnet's block reads 60,000,000 (2026-12-22).

## ARCHITECTURE.md

`init.py` fills the first three tables from the compiler. What is left to write, after reading the code, is the purpose
of each contract, what a unit nobody booked becomes, and the path of each call. The whole document of a small vault
stands in the example project of this skill's repository, `examples/vault/audit/ARCHITECTURE.md`.

One of the contracts (section 1):

| Contract | File | Kind | Built on | What it is for |
| --- | --- | --- | --- | --- |
| `Vault` | `src/Vault.sol` | contract | nothing | One token in, shares out. It holds the token, the books and every entry point |

A call from one contract to another (section 2):

| From | To | How | Which functions, and where they are called |
| --- | --- | --- | --- |
| `Vault` | `IPriceFeed` | a call to another contract | `latestRoundData` in `deposit` |

A stored variable (section 3):

| Variable | Type | Written by |
| --- | --- | --- |
| `Vault.owed` | `mapping(address => mapping(address => uint256))` | `Vault._payOrCredit`, `Vault.withdrawOwed` |

Where value rests (section 4). The rows together are every unit the vault holds, so the last row is never left out:

| Where it is booked | When value comes in | When value goes out | What it is |
| --- | --- | --- | --- |
| `Vault.totalAssets` | `Vault.deposit` | `Vault.withdraw` | the holders' tokens |
| `Vault.owed` | `Vault._payOrCredit`, when a token refuses the holder's wallet | `Vault.withdrawOwed` | what a holder is owed and was not sent; it left `totalAssets` in the same call |
| nowhere | a transfer to the vault with no call | never | units nobody booked: they change no price and stay in the vault |

The path of a call (section 5), in the order the code runs it:

### `Vault.withdraw`

1. Refuse: an amount of zero, or the vault as receiver (`BadInput`); more shares than the caller holds (`NoFunds`).
2. Work out the payment on the booked tokens, rounded down.
3. Write the caller's shares and both totals, then announce `Withdrawn`.
4. Pay the receiver last. A token that refuses reverts the whole call: the shares stay, and the same call can be made again.

It reads no feed and no setting, so the owner cannot stop it.

## ATTACK-MAP.md

A row is written when the attack was tried, whatever came out. It says what the attacker does and wants, never the name of a
bug class, and its outcome is one of five. One row of each:

| Attack | Tests | Outcome | What the attacker meets |
| --- | --- | --- | --- |
| Call back from the token's transfer while a withdrawal is being paid, and be paid twice | `VW9` | holds | The shares are written before the payment, so the second call finds none and is refused `NoFunds` |
| Deposit a token that keeps a part of every transfer, and be booked for what was sent | `VD2` | by design | What arrived is booked. The depositor pays the token's own fee (WHY-1) |
| As the token's issuer, block the vault's address and hold every withdrawal | `VX6` | out of scope | The issuer is trusted for this (`SECURITY.md`, section 7). The withdrawal reverts, the shares stay, and it can be made again once the block is lifted |
| As a block builder, leave a withdrawal out of the blocks | none | not testable | A local chain has no builder. Read instead: `withdraw` has no deadline, so waiting costs the holder nothing but time |
| Send tokens to the vault before somebody deposits, and keep a part of the deposit | `VD3` | open | F-1: the holder of the earlier shares keeps a sixth of the deposit |

Where to push next. Each bullet names an attack nobody ran, or ran in one shape only, and says why it could matter:

- **A call back into another holder's withdrawal.** `VW9` calls back into the withdrawal of the same holder only. It would
  matter if one of the two totals were written after the payment.
- **A feed that changes its number of decimals.** The vault reads them once, at deployment. No test changes them afterwards.
