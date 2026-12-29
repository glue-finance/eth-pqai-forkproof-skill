# Example: a vault, taken through the whole framework

A small vault: one asset in, shares out, and the depositors share the yield a source sends it. It is small on purpose.
Every kind of dependency a real app has appears in it once (a token, a price feed, a yield source, an owner, a step
anyone may press, a signature), so each page of the review app has something to show, and each step of the test
framework has something to test.

It is an example to read and to run. It was not audited by anybody outside this repository and is not meant to be
deployed. The review app marks it as the example, and gives its place to your own project when you start the app on that:
`"example": true` in `.forkproof/config.json` says so. Take that line out if you copy this folder to build on it.

## Run it

```bash
forge install --no-git foundry-rs/forge-std@v1.9.4   # the one dependency, at the version the tests were run with; `lib/` is not committed
forge test                              # the whole suite
python3 ../../skills/forkproof/scripts/review.py .    # the review app, at http://127.0.0.1:4680
python3 ../../skills/forkproof/scripts/proofs.py .    # what is proved about the vault, and what is not (nothing runs)
bash .forkproof/check.sh                # the regression gate: build, suite, sizes, dead code, lists, tables, documents
```

The suite and every gas figure run on Glamsterdam's rules (`hardfork = "amsterdam"` in `foundry.toml`), so it needs forge
1.10.1 or newer.

## What to look at

| Where | What it shows |
| --- | --- |
| [`src/Vault.sol`](src/Vault.sol) | the contract, written by the skill's conventions: one error vocabulary, measured transfers, rounding against the caller, a payee nobody chose is credited, one lock in transient storage, yield released over an hour |
| [`test/VaultWorld.sol`](test/VaultWorld.sol) | step 1: the world every test starts from, with named actors |
| [`test/vault/`](test/vault/) | steps 2 to 6: the guarantee tests of every entry point, the hostile tokens and callers, the fuzz tests with their controls, results compared with arithmetic the contract did not write |
| [`test/invariant/`](test/invariant/) | step 7: the campaign, its ghost ledger and its coverage walk |
| [`test/gas/`](test/gas/) and [`audit/GAS-COSTS.md`](audit/GAS-COSTS.md) | step 8: every flow measured by the engine, under Glamsterdam's rules, and the size gate |
| [`test/roadmap/`](test/roadmap/) | step 9: the structural pins and behaviour tests of the coming fork changes. [`.forkproof/ties.json`](.forkproof/ties.json) says which test answers which row of the registry |
| [`audit/MUTATION.md`](audit/MUTATION.md) | step 11: the planted bugs and the test that turned red for each |
| [`audit/FINDINGS.md`](audit/FINDINGS.md) | step 12: the ledger, with one closed finding and what holds today |
| [`.forkproof/check.sh`](.forkproof/check.sh) | step 13: the gate, the one `init.py` writes into a project; `--release` adds the deep runs |
| [`formal/`](formal/README.md) and [`test/vault/VaultProofs.t.sol`](test/vault/VaultProofs.t.sol) | step 14: three statements proved on the vault's compiled code (Halmos), six on a model of its share arithmetic (Lean), what ties the model to the vault, and what is not proved |
| [`audit/SECURITY.md`](audit/SECURITY.md) | scope, actors, entry points, the guarantees and the tests that hold each |
| [`audit/WHY.md`](audit/WHY.md) | the reason of every design choice, what goes wrong without it, and what it leaves open on purpose |
| [`audit/ARCHITECTURE.md`](audit/ARCHITECTURE.md) | who calls whom, what is stored and who writes it, where each unit rests, and the steps of each call |
| [`audit/ATTACK-MAP.md`](audit/ATTACK-MAP.md) | the attacks that were tried, their tests, what the attacker meets, and what nobody has tried yet |
| [`audit/CLAIMS-MAP.md`](audit/CLAIMS-MAP.md) | every sentence of the comments that says never, only, exactly and the like, and the test that holds it (generated from `audit/claims.json`) |
| [`audit/DEPENDENCIES.md`](audit/DEPENDENCIES.md) | what the vault needs in order to run, and what a holder can always do |
| [`audit/FORK-EXPOSURE.md`](audit/FORK-EXPOSURE.md) | where the code stands on the fifteen fork-proof rules |
| [`audit/TESTS-LIST.md`](audit/TESTS-LIST.md) | the families of ids, the helpers, and every test by name and promise (generated) |
| `.forkproof/` | what is only the skill's own: the map of where everything is (`places.json`), the settings, the parts no contract shows, and the answers |

## What the vault leaves open, on purpose

An example that claimed to leave nothing open would teach the wrong thing. `audit/WHY.md` says what each choice does
not cover and who bears it. The ones worth reading first: the yield a last holder leaves behind when it exits in the
middle of a release, the address everybody can act as under frame transactions, and the cost of the first harvest
after an empty one.
