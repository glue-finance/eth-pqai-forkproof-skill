# OpenZeppelin: their public list, answered for this project

**This is not an audit by OpenZeppelin.** The firm did not see, review or sign this project. The questions come from what it published, in Forkproof's words: [OpenZeppelin/openzeppelin-skills](https://github.com/OpenZeppelin/openzeppelin-skills/tree/f82d2d95880076cac83b8d3ee1bfe48defec0aff) (commit `f82d2d9`, licence: AGPL-3.0). Left out: The skills for Cairo, Stylus, Stellar and Sui, the installation steps, the code generators, and the parts of the migration guide about the command line, secrets and accounts of one automation service. Only its rules about who may call a contract and about repeated deliveries are kept, for any service.

Verdicts: `ALREADY SAFE` (name the test that holds it) · `NEW COVERAGE` (name the test written for this row) · `READ` (no test can say
it: what was read, and what it showed) · `BY DESIGN` (name the `WHY-n`) · `N/A` (why the app has no such thing) · `OPEN FINDING` (name
the `F-n`). A row without a verdict is still open. One row `all` with `N/A` and its reason answers a whole topic.
`npx forkproof auditors --next` shows what to try for the next rows.

## Logic and state

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| OZ-1 | Every condition that a library sets for its use is met by the contract that uses it. | READ |  | `src/` imports no outside library; the vault's own `Math512` refuses the inputs it cannot serve (`VM5`, `VM6`) |
| OZ-2 | A library function that the app overrides is one that the installed version really calls, and the original code still runs. | N/A |  | the vault overrides no function: it inherits from no contract |
| OZ-3 | A rule added to a token's transfers has a decided result for minting and burning too. | N/A |  | shares do not transfer, so there is no rule on a transfer |

## Who may call

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| OZ-4 | The app uses one system for permissions, never two that can disagree. | READ |  | one system: `msg.sender` is compared with `owner` or `pendingOwner`, in four functions of `Vault.sol` |
| OZ-5 | Creating units, pausing and upgrading are each refused to everybody without the named role. | ALREADY SAFE | `VO1` | closing deposits is the one of the three that exists here |
| OZ-6 | When the work of one caller moves to another contract, the new caller gets only the rights it needs and the old one loses all of them. | ALREADY SAFE | `VO6` | the owner is the only caller with rights of its own |
| OZ-7 | A message brought by a trusted messenger is accepted only when its original sender is the expected one too. | N/A |  | no message from a messenger is accepted |

## Calls to other contracts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| OZ-13 | An action ordered from outside the chain takes effect once, also when the order is delivered twice. | N/A |  | no order from outside the chain: every call is the caller's own transaction |
| OZ-14 | A delivered message counts as done only when the state it should change has changed. | N/A |  | no message is delivered to the vault |
| OZ-15 | Fields taken from a packed message are read at the positions which its current sender writes. | N/A |  | no packed message is read |

## Tokens

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| OZ-43 | An app says that it supports a standard interface only when it really does, and says it whenever it does. | N/A |  | the vault declares no standard interface and has no `supportsInterface` |

## What an owner can set or stop

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| OZ-16 | Once a pause is built in, it stops every function that the documents name, and leaves the way out open. | ALREADY SAFE | `VD9`, `VW7`, `VI6` |  |

## Proxies, clones and upgrades

The scan of the source found no proxy, clone or delegatecall. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | no proxy, no `delegatecall` (`VR5`), no initialiser and no second version; the one low-level call, to the asset, refuses an address with no code (`VX10`) |
| OZ-25 | A new version keeps every old variable in its place, with its old type and its old meaning. |  |  |  |
| OZ-26 | New variables come after all the old ones, or in a storage area of their own. |  |  |  |
| OZ-27 | The order of the parent contracts stays the same between versions, unless each parent keeps its variables in its own area. |  |  |  |
| OZ-28 | A parent contract that gains a variable moves none of the variables of its children. |  |  |  |
| OZ-29 | The fixed position of a storage area equals the value that the public formula gives for its name. |  |  |  |
| OZ-30 | No two contracts in one inheritance tree use the same name for their storage area. |  |  |  |
| OZ-31 | A new version can still read whatever an old parent stored, also when that parent is no longer used. |  |  |  |
| OZ-32 | A proxy is never upgraded to a library version that stores its data in other places. |  |  |  |
| OZ-33 | Only the named role can put new code behind the proxy. |  |  |  |
| OZ-34 | After an upgrade the proxy can still be upgraded, unless the project says that this version is the last. |  |  |  |
| OZ-35 | No function that manages the proxy has the same selector as a function of the code behind it. |  |  |  |
| OZ-36 | The account that can replace the code is the one the project named, and it is able to send that call. |  |  |  |
| OZ-37 | When many proxies share one source of code, a new version works for every one of them. |  |  |  |
| OZ-38 | A value fixed in the logic contract's code is meant to be the same for all its proxies. |  |  |  |
| OZ-39 | The logic contract runs no foreign code in its own storage, and has no instruction that destroys it. |  |  |  |
| OZ-40 | A contract that another one creates can be upgraded only if it is documented so and was created behind a proxy. |  |  |  |
| OZ-41 | Setup that a new version needs runs once, under its own version number, in the same transaction as the upgrade. |  |  |  |
| OZ-42 | The new code that signers approve is the code that was checked, and its address on each chain is on record. |  |  |  |

## Deployment and wiring

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| OZ-8 | A contract used through a proxy gets its starting values from an initialiser, not from its constructor or its field declarations. | N/A |  | no proxy: the constructor writes the starting values |
| OZ-9 | The initialiser succeeds one time for each proxy. | N/A |  | no initialiser: the constructor runs once |
| OZ-10 | The logic contract itself can never be initialised. | N/A |  | no proxy, so no logic contract behind one |
| OZ-11 | The initialiser calls the setup of every parent contract exactly once. | N/A |  | no initialiser and no parent contract |
| OZ-12 | The proxy is created and initialised in one transaction. | N/A |  | no proxy: creating the vault and writing its first values is one step |

## Time, order and randomness

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| OZ-17 | A job that must run on a schedule is held to that schedule by the contract, not only by the server that sends it. | ALREADY SAFE | `VH7`, `VH8` | anyone may press a harvest, and the hour between two is held by the contract |

## The tests

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| OZ-21 | Library code is imported from a released version and is never copied into the project. | BY DESIGN | `VM1`, `VM3` | WHY-4: `src/` imports no library, so that the example stands alone. `Math512` is written after a published method it names, and is held against arithmetic that shares no step with it. A real project imports a released one |
| OZ-22 | Two packages of the same library have the same version, and each import name leads to one copy. | READ |  | `lib/` holds one package, forge-std, which only the tests import |
| OZ-23 | The tests run the upgrade from the version that is live to the new one, with real data in storage. | N/A |  | the vault cannot be upgraded |
| OZ-24 | Every exception to an automatic safety check is narrow and has a written reason beside it. | READ |  | the accepted alarms are in `.forkproof/review.json`: each names one function and gives its reason |

## Documents, comments and events

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| OZ-18 | A program that follows the contract's events tells every event apart from all others, and acts on each one once. | N/A |  | no program of the project follows the events (DEPENDENCIES.md, section 4) |
| OZ-19 | A program that acts on an event waits until the event can no longer be undone, by a rule that is written down for each chain. | N/A |  | no program of the project acts on an event (DEPENDENCIES.md, section 4) |
| OZ-20 | A program that acts on events takes them only from the address of the contract it follows. | N/A |  | no program of the project acts on an event (DEPENDENCIES.md, section 4) |
