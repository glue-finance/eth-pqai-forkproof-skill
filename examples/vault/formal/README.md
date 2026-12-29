# What is proved about the vault, and what is not

Two things are proved here, with two tools. The checks of Halmos are in
[`test/vault/VaultProofs.t.sol`](../test/vault/VaultProofs.t.sol), beside the other tests of the vault: they run the vault's
compiled code. This folder holds a model of the share arithmetic, written by hand in Lean 4, and its proofs.

## Run it

```bash
python3 ../../skills/forkproof/scripts/proofs.py .          # what there is, and what still counts: nothing runs
python3 ../../skills/forkproof/scripts/proofs.py . --run --yes    # both layers, then the model's answers against the file
forge test --match-test VP4                                 # the model's answers through the contract
```

`--yes` agrees to one command, `lake exe vectors`: it prints the model's answers, and it is written in
`.forkproof/proofs.json`. Lean 4.35.0 is enough: the model uses no library.

## The statements about the model

| Statement | In plain words |
| --- | --- |
| `round_trip_never_pays_more` | whoever deposits and withdraws at once never takes out more than it put in |
| `deposit_never_dilutes` | a deposit never lowers what the shares of anybody else can take in the same second |
| `everyone_can_be_paid` | what every holder can take, added up, never passes what the shares are worth, for any number of holders |
| `floor_le_ceil`, `locked_down_le_up`, `payouts_times_shares` | steps of the three above |

They hold for every number and, the third one, for every number of holders. A fuzz test tries some of them.

## What the statements suppose

- **The numbers have no limit.** The contract's words hold 256 bits. Where a sum or a quotient does not fit, the contract
  reverts, and the model goes on. The statements speak of the calls that land.
- **`kept`: the yield still locked is never more than the assets booked.** The contract keeps this by itself: the campaign of
  `test/invariant/` reads `liveAssets` after every step (`VI8`), and that read reverts where it is not so.
- **`first`: a vault with no shares holds no assets.** One case breaks it: a harvest that runs before
  the first deposit. The first depositor then receives that yield, so it takes out more than it put in. Nobody loses anything
  by it, because nobody else holds a share (`VH12`, `VS24`).
- **`some`: there is at least one share.** With no share there is nobody to dilute.
- **All of the deposit arrived.** A token that keeps a part for itself mints shares for what arrived, and the statement then
  speaks of that amount.
- **Nothing runs in between.** The round trip is one deposit and one withdrawal in the same second. A harvest between the two
  is not in the model.

## What ties the model to the contract

- **Pins.** `.forkproof/proofs.json` keeps the digest of each function the definitions were written from: `Vault.previewDeposit`,
  `Vault.previewWithdraw`, `Vault.liveAssets`, `Vault._locked`, `Vault.deposit`, `Math512.mulDiv` and `Math512.mulDivUp`. When
  one of them changes, or a constant it names, `check_docs.py` says so until somebody read the model again beside the code.
- **The model's own answers.** `Vectors.lean` prints what the definitions answer for seventeen books, from the smallest to the
  largest a word holds. They are kept in `test/fixtures/vault-model.json`, and `test_VP4` runs every row through the contract.

A pin says that somebody compared the two, not that they are equal. The answers show that they agree at seventeen places.

## What is trusted

Lean's kernel, and its axioms `propext` and `Quot.sound`: the run prints which ones each statement rests on. No statement uses
`sorry`, an axiom of its own, or `native_decide`. For the checks of Halmos: Halmos, its solver and the Solidity compiler.

## What is not proved

That `Math512.mulDiv` is the floor of the 512-bit product: the model says so, and `VM1` to `VM5` compare the library with
another arithmetic at random and hand-worked numbers. The token, the price feed and the yield source. Everything `harvest`
does. What `deposit` asks two other functions, which no pin holds: `_pull` says what arrived, and `usdOf` serves the cap, which
can only refuse a deposit.

Halmos was asked about the round trip too, on the compiled `Math512`, with amounts of 16 bits. It did not decide it within a
minute. That is why this rule is proved on a model.
