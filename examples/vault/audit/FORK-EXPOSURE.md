# Fork exposure: where this project stands on Ethereum's coming changes

**What this file is for:** where the project's contracts stand on each of the fifteen fork-proof rules, every place
that goes on after a failed call, and the weak points that a coming fork could reach.
**Open next:** `audit/WHY.md` for the reason of a design choice, `audit/FINDINGS.md` for a defect, and the skill's
`references/forks/forkproof.md` for the rules themselves.

| | |
| --- | --- |
| Last checked | 2026-12-25, by the vault's author |
| Code | the commit this file is read at; the default profile of `foundry.toml` (solc 0.8.28, optimizer on, 200 runs), which is the one that ships |
| Roadmap snapshot | the "Checked" date of the skill's `references/forks/roadmap.md`: 2026-12-22 |
| Target chains | none: the vault is not deployed, so no block gas limit was read from a chain |
| Immutable? | yes: no code can be replaced. An owner can change five settings (the fee, the treasury, the cap, whether deposits are open, the yield source) until it gives the ownership up |

How to use this file:

- It describes the code as it is now. A change of the code changes its row here in the same change; no row tells what
  the code did before.
- Every fact about Ethereum carries its level (scheduled, candidate, research direction, speculation, declined) and
  the date of its source, copied from the skill's `references/forks/` files.
- The review app reads the state lines of sections 4 and 5. Each point carries exactly one: `FINE` or `TO CHECK`, with
  who said so and when, and the reason in one sentence.

## 1. The surfaces that meet the roadmap

One line for each part of the code that touches what a fork can change. A part that is absent is said to be absent.

- **Entry points:** nine that change state. Five move value and share one lock: `deposit`, `depositWithPermit`,
  `withdraw`, `harvest` and `takeCredit`. Any two of them can run one after the other in one transaction. The owner's
  four (`setSettings`, `offerOwnership`, `acceptOwnership`, `renounceOwnership`) have no lock and move no value.
- **Calls out:** the asset (`transfer`, `transferFrom`, `permit`, `balanceOf`, and `decimals` once at creation), the
  price feed (`latestRoundData`, with a cap set) and the yield source (`harvest`). All three run code that the project
  does not control. A recorded run of every entry point shows calls to these three and to nothing else (`VR15`).
- **Reads and probes:** the vault's own balance of the asset, read before and after a pull and a harvest. No fact is
  learned from a call that may fail.
- **Storage:** nine words and two mappings, `sharesOf` and `creditOf`, with one word for each account. `fee`,
  `lastHarvest` and `depositsPaused` share a word. The hot paths create the word of a new holder's shares, the word of
  an account's first credit, and the word of a yield after an empty harvest.
- **Clocks:** `lastHarvest`, the seconds of `block.timestamp` in 64 bits. The hour between two harvests, the release
  of a yield and the age of a price are measured in seconds.
- **Identity and signatures:** `msg.sender` only. The vault checks no signature: a signed approval goes to the token,
  which checks it.
- **Deploys:** `Vault`, 6,299 bytes of runtime. `Math512` is an internal library, compiled into it. The vault deploys
  no contract.

## 2. The fifteen rules

One row per rule. "Where this project stands" names functions and says what the code does; "The test that pins it" is
a test id of `audit/TESTS-LIST.md` with what the test holds.

| Rule | Where this project stands | The test that pins it |
| --- | --- | --- |
| 1. Gas and child calls | No source reads the gas left, writes a gas number or sends a stipend. `Vault._call`, `Vault.harvest`, `Vault.usdOf` and `Vault.depositWithPermit` give the called contract all the gas. No entry point has a loop, so no call grows with the number of holders or with time. | `VR1`: the sources hold no reading of gas, no gas number and no stipend. `VG12`: a harvest costs the same with 2 holders and with 52. `VS36`, `VS23`: at every gas limit a call lands whole or moves nothing. |
| 2. Failed calls and try/catch | Every failed call reverts the transaction, except one: `Vault.depositWithPermit` ignores a refused `permit` and goes on with `deposit` (section 3). `Vault._call` turns the token's refusal into `BadAsset`. | `VR7`: one `try` stands in the sources, with its reason beside it. `VX6`: a refused transfer reverts the call that needs it. |
| 3. Learned facts versus declared facts | Nothing is learned from a call that may fail. `Vault.constructor` reads `decimals` once, strictly, and the creation reverts without an answer from 6 to 18. The yield source is an address the owner writes. | `VO14`: an asset is taken with 6 to 18 decimals and refused outside them. |
| 4. Reads of a token that fail | `Vault._pull` and `Vault.harvest` read `balanceOf` strictly: a revert or a short answer reverts the call. No read has a default. `totalSupply` is never read. | `VX7`: a balance that cannot be read stops the calls that measure, and never a payment. `VX9`: a short balance reverts. `VX8`: nothing depends on `totalSupply`. |
| 5. Refunds | `Vault.withdraw` lowers the holder's shares and `Vault.takeCredit` clears the credit so that no later call can spend them again, never for the refund. No design choice and no budget counts on one. EIP-3298, which would remove the refund of a cleared slot, is declined for Hegotá (ACDE #251, 2026-12-17); a later fork can take it, and a call then pays its regular gas and its state gas in full, the two columns of `GAS-COSTS.md`. | `VG10`: the refund of a whole withdrawal is measured and printed apart from the gas. |
| 6. Locks and marks in transient storage | One mark, `Vault.lock`, set when an entry point begins and cleared when it ends. It means "a call is running", never "done in this transaction", so it is right whether transient storage is kept between two calls or discarded. | `VR8`: six calls in one transaction end as the same calls made apart. `VR19`: so does every pair of calls with another account's deposit between them. `VX17`: a call made during another one is refused. |
| 7. Time | `Vault.harvest`, `Vault._locked` and `Vault.usdOf` count seconds of `block.timestamp`. No block is counted and no slot number is read. The stored time has 64 bits. | `VR4`: no source counts blocks. `VR9`: the hour is an hour of seconds, however many blocks pass. `VR13`: the same calls at the same seconds pay the same, however many blocks those seconds hold. |
| 8. Identity | `msg.sender` is the only identity. No source reads who started the transaction or asks whether a caller has code. The shared caller of EIP-8141 is served like any caller (section 5, and WHY-14). | `VR2`: no source asks for the origin or for a caller's code. `VR17`: a holder whose address gets code keeps its shares and its rights. `VR18`: shares deposited as the shared caller belong to the receiver it names, or else to anybody. |
| 9. Signatures | The vault recovers no signer. `Vault.depositWithPermit` hands a signature to the token, and the base path is an approval and `Vault.deposit`. | `VR3`: no source recovers a signer. `VD25`: a signed deposit lands on an earlier allowance when the token takes no signature. |
| 10. The contract's own native balance | No entry point is payable, and no source reads the vault's balance of the coin. Coin that reaches the address without a call changes nothing, and nobody can take it out. | `VX26`: the vault takes no coin, with a call or without one. |
| 11. Storage layout | `fee`, `lastHarvest` and `depositsPaused` share a word, so the time of a harvest and its fee come from one read. No literal slot is used: the layout is the compiler's. The binary tree of EIP-8297 (candidate, J*) keeps the slots' numbers. | `VR10`: a new holder's deposit creates one slot and a later one none. `VR11`: nothing makes a holder's withdrawal create a slot. |
| 12. Deploy size and deploy cost | `Vault` fits the limits of today and those of EIP-7954 (scheduled, Last Call). Its creation is measured (section 5). | `VR6`: the runtime is under 24,576 bytes and the creation code under 49,152. `VG19`: the creation fits one transaction. |
| 13. Precompiles and opcodes whose price or existence may move | The vault calls no precompile. Its bytecode holds only instructions defined today and no SELFDESTRUCT. The only hashes it computes are the places of mapping entries, a few in each call. | `VR15`: a recorded run of every entry point shows no call to a precompile. `VR12`: no byte that a fork gives a meaning. `VR5`: no SELFDESTRUCT. |
| 14. Proofs of state, block hashes and blob formats | None is read or checked. | `VR4`: no source reads a block's hash. `VR5`: neither does the bytecode. |
| 15. Children a contract deploys, and addresses it predicts | The vault deploys no contract and computes no address. | `VR15`: the recorded run of every entry point shows the vault reaching its token, its feed and its source only. |

## 3. The places that go on after a failed call

One row for every inner call whose failure does not make the transaction revert.

Read every row as "the caller may choose this branch": the sender picks the gas of its transaction and, in a frame
transaction (EIP-8141, scheduled for Hegotá, spec Draft), the budget for new state. The classes:

- **TOLERATED**: the branch is an outcome the caller could have chosen anyway, stores nothing that later calls trust,
  and leaves the value where a later call can still do the right thing. All three hold.
- **DECIDES FOR GOOD**: one of the three fails. It is a defect until the code changes, or until `audit/WHY.md` says
  why it stays.

A class is not a permission: each row names the `audit/WHY.md` entry that gives its reason.

| Site | What is called | What the contract does on failure | Can the caller force it? | What is left, and who can act later | Class |
| --- | --- | --- | --- | --- | --- |
| `src/Vault.sol`, `depositWithPermit` | `asset.permit(...)`, the token's own code | Ignores the refusal and runs `deposit`, which pulls the tokens on the allowance that exists. | Yes: with a signature the token refuses, with too little gas for the token's check, or with a frame's state budget that does not cover the allowance's slot. | Nothing is stored about the refusal. With an allowance the deposit lands. Without one the token refuses the transfer, the vault reverts `BadAsset`, nothing moved, and the caller can send the call again with another signature or approve first. | TOLERATED (`WHY-8`; `VR7` holds that it is the only one, `VD22` that a used signature stops nothing, `VD23` that a refused one moves nothing) |

For each row, three answers in one line each:

1. **Who is refused if the call simply reverted?** A depositor whose signature a stranger used first: the allowance is
   there, and the deposit would revert all the same.
2. **Can the failure last?** No for a token that takes signatures: a new signature works. For a token that takes none
   it lasts for good, and `deposit` with an approval is the way in.
3. **Can the decision be taken before the call?** Yes: the vault could read the allowance and call `permit` strictly
   only when it is too small. It does not, because the pull that follows asks the same question and is strict.

## 4. The weak points

Each thing a scheduled or candidate change makes dearer or could make worse, or that rests on a Draft, one bullet
each: a short name in bold, its state line, then the change with its level and date, what would happen to whom, and
the test or the figure that shows it.

- **A new account pays for its slot.** STATE: FINE (the vault's author, 2026-12-24): each account pays once for its
  own slot, and no call makes somebody else pay for it. Under EIP-8037 (scheduled for Glamsterdam, Last Call) a new
  slot costs 97,920 state gas. A new holder's deposit pays 194,380 gas, and the next deposit of the same holder pays
  96,460 and creates no state (`VG6` measures both). A withdrawal never creates a slot (`VR11`).
- **A yield after an empty harvest creates a slot.** STATE: FINE (the vault's author, 2026-12-24): whoever presses
  that harvest pays 97,920 state gas more, and a harvest pressed by nobody stops no deposit and no withdrawal. The
  change is EIP-8037 again (scheduled for Glamsterdam, Last Call). `VG18` measures 230,387 gas paid against 122,467,
  and WHY-15 says why the record is cleared and what would keep it.
- **A signed approval of an account that has code.** STATE: FINE (the vault's author, 2026-12-24): the vault goes on
  when the token refuses a signature, and an approval followed by a plain deposit always remains. EIP-8151 (scheduled
  for Hegotá on ACDE #251, 2026-12-17; spec Draft) makes `ecrecover` answer nothing for a signer whose account holds
  code other than an EIP-7702 delegation. A token that recovers signers then refuses that holder's signed approval,
  and `depositWithPermit` lands only on an allowance given before (`VD25` shows that path, `VD23` that nothing moves
  without one).
- **Shorter slots.** STATE: FINE (the vault's author, 2026-12-24): every wait of the vault is counted in seconds, so
  slots of another length change none of them. EIP-8198 (candidate for K*, declined for Hegotá) takes a slot from 12
  to 10 seconds. `VR9` and `VR13` run the same seconds with different numbers of blocks and find the same results.
- **A slot without a payload.** STATE: FINE (the vault's author, 2026-12-24): a call that lands some seconds later is
  priced at the second it lands, and no entry point has a last moment that a holder could miss. EIP-7732 (scheduled
  for Glamsterdam) lets a slot pass without a payload. `VR14` shows that two calls of one second may land in either
  order and leave every account the same.

## 5. The exposures that are not opcodes

A search for an instruction does not settle these. Each one is answered, also when the answer is that it does not
apply.

- **The deploy cost against the block gas limit.** STATE: FINE (the vault's author, 2026-12-24): the creation needs
  under a fifth of the 60,000,000 gas that a block of mainnet holds, and the vault has no target chain yet. The
  runtime is 6,299 bytes. Its state gas under EIP-8037 (scheduled for Glamsterdam, Last Call) is 10,016,910, derived:
  1,530 for each byte of the code and for 120 bytes of the account, and 97,920 for each of the two slots the
  constructor writes. `VG19` measures the creation under the rules of Glamsterdam: 509,312 regular gas, and 9,833,310
  state gas, which is the derived figure without the account's 183,600 (forge 1.10.1 does not report that part for a
  creation sent as a transaction). The transaction's gas limit has to cover both, 10,526,222 in all (derived), and the
  limit of mainnet's block reads 60,000,000 (2026-12-22).
- **A shared caller anyone can act as.** STATE: FINE (the vault's author, 2026-12-24): the vault leaves `0xaa` alone
  and serves it like any caller, because a caller behind it names a real receiver in the same call and a share does
  not transfer. A frame in the default mode of a frame transaction (EIP-8141, scheduled for Hegotá, spec Draft) calls
  as `0xaa`, and everybody can call as that address. Shares deposited as `0xaa` for a named receiver are out of the
  next caller's reach, and shares deposited as `0xaa` for nobody are anybody's (`VR18` shows both). The reason, and
  what else lands on the address, is WHY-14.
- **Several entry points in one transaction.** STATE: FINE (the vault's author, 2026-12-24): every ordered pair of the
  five entry points that move value, with another account's deposit between them, ends in one transaction as it does
  in three. A batching wallet can do it today, and frame transactions (EIP-8141, scheduled for Hegotá, spec Draft)
  make it routine. `VR19` runs the 25 pairs: 23 land, and the two that are refused in both forms are a second harvest
  in the hour and a second taking of one credit. The only transient mark is the lock, cleared when each call ends, so
  it is right whether transient storage is kept between two calls or discarded.
- **The children the contracts deploy, and the addresses they predict.** STATE: FINE (the vault's author, 2026-12-24):
  the vault deploys no contract and computes no address. EIP-8488 (research direction, a draft with no fork), which
  would refuse the deployment of code that holds today's storage and call instructions, would reach the vault's own
  creation on a chain that adopts it, and nothing of a vault that already exists.
- **The largest call nobody can split.** STATE: FINE (the vault's author, 2026-12-24): the largest call of any user is
  a harvest of 154,083 regular gas, under a hundredth of what a transaction may use. Ethereum allows a transaction
  16,777,216 of it (EIP-7825). A holder's way out is smaller: a withdrawal during a release takes 92,260 (`VG16`), and
  the harvest figure is the one after an empty harvest (`VG18`). Both are measured under the rules of Glamsterdam, and
  `VG20` turns red when one of them is no longer true. No entry point has a loop, so a long silence of the vault makes
  none of them longer.

## 6. When to read this file again

- After any change that adds an inner call, a transient mark, a slot on a hot path, a clock, a role or a child.
- When a refresh of the roadmap changes a level or a date this file cites, and when a fork's scope is drawn. Read then
  also the skill's `references/forks/unsafe-if-adopted.md`: proposals on no fork that would change what an immutable
  contract relies on.
- On the day of a deploy: section 5's first two points, against the chain itself and against the EIPs' texts of that
  day.
