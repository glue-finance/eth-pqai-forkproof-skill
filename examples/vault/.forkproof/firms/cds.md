# CD Security: their public list, answered for this project

**This is not an audit by CD Security.** The firm did not see, review or sign this project. The questions come from what it published, in Forkproof's words: [CDSecurity/cdsecurity-skills](https://github.com/CDSecurity/cdsecurity-skills/tree/930cc41bf0baa36d46e7d49f7e9db20226869ddf) (commit `930cc41`, licence: MIT). Left out: rust-audit-prep/, which is for Solana programs; the scores and deductions, the report format, the automatic fixes, the installation of tools and the evaluation set, because they describe the firm's tool and not a contract.

Verdicts: `ALREADY SAFE` (name the test that holds it) · `NEW COVERAGE` (name the test written for this row) · `READ` (no test can say
it: what was read, and what it showed) · `BY DESIGN` (name the `WHY-n`) · `N/A` (why the app has no such thing) · `OPEN FINDING` (name
the `F-n`). A row without a verdict is still open. One row `all` with `N/A` and its reason answers a whole topic.
`npx forkproof auditors --next` shows what to try for the next rows.

## Logic and state

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CDS-1 | The same failure gives the same typed error everywhere, and no failure is a plain text message or an empty revert. | BY DESIGN | `VX7`, `VS15`, `VS8` | WHY-20: a failed transfer is `BadAsset` everywhere; a failed read keeps the outside contract's own words, or none |

## Who may call

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CDS-2 | Every function that changes the owner, a fee, a rate, the code or a pause, or that takes funds out, names who may call it. | ALREADY SAFE | `VO1`, `VO7` |  |
| CDS-3 | The ownership of a contract moves in two steps: the new owner has to accept it. | ALREADY SAFE | `VO6`, `VO7` |  |

## Calls to other contracts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CDS-4 | A user's records are written before the coin or the token leaves the contract. | ALREADY SAFE | `VX19`, `VX20` |  |
| CDS-5 | One shared lock covers every function that reads or writes the same records, not only the one that pays. | ALREADY SAFE | `VX19`, `VX20`, `VX21` |  |
| CDS-6 | The result of every low-level call is read, and a failed one makes the function revert or is booked as unpaid. | ALREADY SAFE | `VX5`, `VX6`, `VW14` |  |

## Tokens

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CDS-43 | Every token payment works with a token that returns nothing, and stops the call with a token that answers false. | ALREADY SAFE | `VX4`, `VX5` |  |

## The native coin

The scan of the source found no place that takes or sends the coin. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault has no payable function, no `receive` and no `fallback` (`VX26`), and no source reads a balance of the coin or sends it |
| CDS-44 | Coin is sent with a plain call whose result is checked, never with a method that hands on a fixed amount of gas. |  |  |  |

## Prices and oracles

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CDS-49 | A price from a feed is used only when its last update is younger than the limit set for that feed. | ALREADY SAFE | `VD15` |  |

## What an owner can set or stop

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CDS-16 | No setter and no constructor stores the zero address for a role, a token or a partner contract. | BY DESIGN | `VO3`, `VO8`, `VO5` | WHY-12 and WHY-18: the zero address is refused as treasury, asset and feed; as yield source it means none, and as next owner it withdraws the offer |
| CDS-17 | Every change of a setting, a role or an owner is announced by an event that carries the new value and says who made the change. | BY DESIGN | `VS13`, `VO3`, `VO15` | WHY-21: each change is announced; only the owner can make one, and the last `OwnerChanged` names that account |
| CDS-18 | The documents say whether the app can be paused and by whom, and no pause stops users from taking their funds out. | ALREADY SAFE | `VD9`, `VW7` | WHY-11 and section 2 of SECURITY.md say that the owner closes deposits and nobody closes withdrawals |

## Proxies, clones and upgrades

The scan of the source found no proxy, clone or delegatecall. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault is one contract with no proxy, no clone and no delegate call (`VR5`), and its code cannot be replaced |
| CDS-45 | The set-up function of an upgradeable contract can run once, and never on the implementation itself. |  |  |  |
| CDS-46 | The set-up of an upgradeable contract also runs the set-up of every parent contract, once each. |  |  |  |
| CDS-47 | A new version can add stored values without moving an old one. |  |  |  |
| CDS-48 | Only the named role can change the code behind a proxy. |  |  |  |

## Deployment and wiring

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CDS-7 | Every outside library is fixed to an exact version or commit, and a fresh copy of the project gets exactly that code. | READ |  | one compiler, fixed; `src/` imports nothing from outside; the tests use `forge-std` 1.9.4, the version the README names |
| CDS-8 | No library whose code ships in the contracts has a known, unfixed vulnerability at the version in use. | READ |  | Read the imports of `src/`: every one names a file of `src/`, so no library's code ships |
| CDS-9 | The code of an outside library is not edited, or every edit is listed with its reason. | N/A |  | No library's code stands in the repository, and `src/` imports none |
| CDS-10 | The commit that was audited, the one that was tested and the one that is deployed are the same. | N/A |  | There was no outside audit (README.md) and there is no deployment |
| CDS-11 | One script in the repository deploys and sets up the whole system, and running it twice gives the same result. | N/A |  | The vault is not deployed (section 1 of SECURITY.md) and has no deploy script |
| CDS-12 | Each address written into a script or a setting is named, belongs to the target chain and is checked before it is used. | N/A |  | The vault is not deployed (section 1 of SECURITY.md) and has no deploy script, so no address is written anywhere |
| CDS-13 | The source code of every deployed contract is published and verified, so that users can read what they sign for. | N/A |  | The vault is not deployed (section 1 of SECURITY.md) and has no deploy script |
| CDS-14 | An example file names every setting that the deployment needs, and no real key stands in the repository or in its history. | READ |  | There is no deployment, so there is no setting to name. The project's files and their history were searched for private keys, seed words and service keys: none stands there |
| CDS-15 | All shipped files are compiled with one exact compiler version, the same in the tests, the audit and the deployment. | READ |  | `foundry.toml` pins solc 0.8.28 for the one build the project has, which is the build the tests run; the version line of the four files allows ^0.8.24, so a build without that file can take another one |

## The tests

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CDS-33 | Every branch of the shipped code is run by a test, or has a written reason why it is not. | READ |  | Held each condition of `Vault.sol` and `Math512.sol` against the suite: every refusal has a test (see CDS-37), and so has every other branch: nobody named (`VD4`, `VW2`), no cap (`VD17`), an empty vault (`VD1`, `VW6`, `VD31`), a credit of nothing (`VH22`), the end of a release (`VH14`), a refused signature (`VD22`), a product of one word and of two (`VM2`) |
| CDS-34 | Every shipped contract and every shared library has tests of its own. | READ |  | `test/vault/VaultMath.t.sol` calls `Math512` directly and the other suites call `Vault`; `Errors.sol` and `Interfaces.sol` hold declarations only |
| CDS-35 | Every test checks what changed and what must not have changed. | READ |  | `VT1` to `VT4` hold each call that moves value to the list of words it may change, a refused deposit is followed by a comparison of all the books, and MUTATION.md shows that each planted bug anybody can notice turned a test red |
| CDS-36 | Each argument is tested with its edge values: zero, one, the zero address, an empty list and the largest number. | NEW COVERAGE | `VS26`, `VS17`, `VS13` |  |
| CDS-37 | Every refusal in the code has a test that triggers it and names the exact error. | READ |  | Found a test with the exact error for each `revert`: the constructor (`VO13`, `VO14`), the lock (`VX17`), deposits (`VD9` to `VD11`, `VD13` to `VD16`, `VD18`, `VD19`, `VS6`), withdrawals and credits (`VW11` to `VW13`, `VW16`), harvests (`VH7`, `VH9`), the owner (`VO1`, `VO4`, `VO5`, `VO7`, `VO9`, `VS12`), the token's answers (`VX5`, `VX6`, `VX9`, `VX10`, `VX29`) and the math (`VM5` to `VM7`) |
| CDS-38 | The whole system is also tested together, with its real contracts and on a copy of the real chain. | N/A |  | the example is deployed on no chain and has no real asset, feed or source to run against. A project that is deployed adds a test against its real contracts at a named block |
| CDS-39 | All math and all movements of funds are tested with random values and with random sequences of calls. | READ |  | Read the fuzz tests of the products (`VM1`, `VM3`), of deposits (`VD7`, `VD29`), of round trips (`VW4`) and of the yield (`VH3`, `VH17`), and the campaign whose seven invariants run over random calls (`VI1` to `VI6`, `VI8`) |
| CDS-40 | All tests pass on a clean copy of the project, and none is switched off without a written reason. | READ |  | the suite was run in a fresh copy on 2026-12-25: 226 tests green, none skipped |
| CDS-41 | The compiler gives no warning that nobody can explain. | READ |  | a clean build with solc 0.8.28 gave no warning on 2026-12-25 |
| CDS-42 | Automatic analysers run on the final code, and each of their reports is fixed or answered in writing. | READ |  | the 56 automatic checks of the review app were run on 2026-12-25: none fails, and each place they mark has its answer in `.forkproof/review.json`. No other analyser was run |

## Documents, comments and events

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| CDS-19 | Every function that others can call, every public variable and every event has a comment on what it does, takes and gives back. | READ |  | each of the eight events of `Vault` has a sentence that says what its values are |
| CDS-20 | The comments describe the code as it is today: names, units, limits and refusals. | READ |  | WHY.md, SECURITY.md, ARCHITECTURE.md, ATTACK-MAP.md, DEPENDENCIES.md, FORK-EXPOSURE.md and the comments of `Vault.sol` were read against the code on 2026-12-25; the sentences that had fallen behind were corrected |
| CDS-21 | No open task is left in the code that ships. | READ |  | Searched `src/` for TODO, FIXME, HACK and XXX: none |
| CDS-22 | No test helper and no debugging output is part of the code that ships. | READ |  | Read the imports of `src/`: its own files only, no console, no mock and no test library |
| CDS-23 | No dead code ships: no lines kept as comments, no unused import and no internal function that nothing calls. | READ |  | Read the four files of `src/`: every import, error, constant and internal function is used, and no code stands in a comment; step 4 of `.forkproof/check.sh` fails when that changes |
| CDS-24 | Every source file states its licence, and that licence fits the code it was taken from. | READ |  | The four files of `src/` begin with `SPDX-License-Identifier: MIT`, `LICENSE` is the MIT text, and `Math512` names the published method it follows and that method's licence, MIT too |
| CDS-25 | A new developer can install, build and test the project from the README alone. | READ |  | the two commands of README.md, `forge install` and `forge test`, were run in a fresh copy on 2026-12-25: it built, and 226 tests were green |
| CDS-26 | One page shows the whole system: each contract, what it is for, who calls whom and where the funds rest. | READ |  | Followed a deposit and a withdrawal in ARCHITECTURE.md and then in `Vault.sol`: the same steps in the same order; the page also lists every contract, who calls whom and where the funds rest |
| CDS-27 | The documents name everybody whom users have to trust, what each can do, and the worst that each could do. | READ |  | Compared the roles in `Vault.sol` with sections 2 and 7 of SECURITY.md: the owner, the treasury, the presser, the asset's issuer, the feed's operator and the yield source each stand there with what they can do and the worst of it |
| CDS-28 | The rules that must always hold are written down, each with the name of the test that checks it. | READ |  | Sections 4 and 5 of SECURITY.md list 23 promises and 7 invariants, each beside the tests that hold it; MUTATION.md names the test that turned red for each planted bug |
| CDS-29 | Known limits and accepted risks are written where users and auditors find them, each with its reason. | READ |  | Section 7 of SECURITY.md lists the limits and the trust, "What it leaves, by design" in WHY.md gives the reasons, and ATTACK-MAP.md ends with what nobody has tried |
| CDS-30 | Every finding of an earlier audit is listed with its answer and with the commit that fixed it. | N/A |  | Nobody outside the repository has audited the project (README.md) |
| CDS-31 | Before an audit begins, a page names the exact commit, the contracts, the chains and the entry points that are part of it. | READ |  | section 1 of SECURITY.md: the document and the code stand in one commit, and `.forkproof/check.sh` compares them |
| CDS-32 | The documents say how the app is deployed, on which chains, with which settings, and who holds each key. | N/A |  | The vault is not deployed (section 1 of SECURITY.md) and has no deploy script. README.md says that it is an example and not meant to be deployed |
