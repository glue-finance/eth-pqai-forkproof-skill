# Worlds, actors and hostile counterparts

**What this file is for:** how to layer the place every test starts from, which actors stand in it, what each hostile
token and receiver models and where to aim it, when a hostile asset is a finding, and how to test against a live
chain.
**Open next:** [templates.md](templates.md) for the skeletons, [assertions.md](assertions.md) for what to assert.

## Contents

1. The layers of a world
2. The actors
3. The rules of a world
4. The hostile tokens
5. The hostile receivers and callers
6. Where to aim each one
7. When a hostile asset is a finding, and when it is not
8. Tests against a live chain
9. Separate layers

## 1. The layers of a world

Each layer uses the ones above it in this table and knows nothing of the ones below.

| Layer | What it holds | Where |
| --- | --- | --- |
| Dependencies | the real bytecode of what your app calls (a wrapped coin, a pool manager, a lending pool), etched at its real address on a blank local chain | `test/fixtures/` and `test/base/` |
| Fixture | one deployment of your app through the deployment plan, and nothing else: no deposit, no role change | `test/base/<App>Base.sol` |
| Kit | actors, funding, snapshots, the clock, the hostile contracts, the reference math, the gas meter, the list of words a call may change | `test/kit/` (installed) |
| Helpers | one helper per entry point: it approves, calls as the actor named first, returns what the call returned, and records what it created | `test/base/` |
| Worlds | a populated state several suites need: many users, several assets, a paused market, a pool with a price | `test/base/<Name>World.sol`, or the folder that alone uses it |

**Run the real dependency, not your idea of it.** Take the runtime a dependency has on a live chain
(`cast code <address>`), keep it as a hex file under `test/fixtures/`, and put it at the same address with `vm.etch`.
Every callback, refusal and rounding is then the real one. Code alone is not enough when the dependency has storage of
its own: call its own setup functions, or write the words it needs, and check one of its views before you trust it. A
dependency you cannot run locally is mocked from its documented behaviour, and the mock is checked against the real
one on a live chain (section 8).

**Helpers track what they create.** When every helper that opens a position also adds it to a list, one function can
sum what the contract owes to everybody and compare it with what it holds. An entry point a test calls directly must
be tracked by hand, or the sum comes out short, which turns the check red and tells you.

## 2. The actors

Name them, fund them, approve the app, label them (`vm.label`).

| Actor | Role in a test |
| --- | --- |
| `alice`, `bob`, `carol` | users; three, because some bugs need a third holder who does nothing |
| the owner, and each privileged role | the caller a gated function allows; also the actor who does the worst their role allows |
| the keeper | presses a step that anyone may press, early, late, twice, or never |
| the funder | brings rewards, yield or a donation nobody asked for |
| the stranger | no role, no position; calls everything |
| the treasury or fee payee | a payee no caller chose: their wallet must not be able to stop anybody's call |
| the bystander | holds a position and does nothing; every hostile test ends with their balance and their exit |

An actor can also be a contract. A user with code at their address meets receiver callbacks, and with EIP-7702 an
ordinary account can hold a delegation to code. Run the main flows once with a contract as the user.

## 3. The rules of a world

- One configuration per test body. A test that loops over configurations hides which one failed. To run a body over
  several token shapes, call it once per shape from tests with their own names.
- The populated world has more than one of everything: two assets, two positions of one user, two users in one asset.
  A bug that reads the wrong record is invisible when there is one record.
- Use token shapes that exist: 18 decimals; 6, 8 and 9 decimals beside an 18-decimal asset; 6 beside 6. Add the
  extremes your app admits (0 decimals, more than 18) after them, not in their place.
- Warm the world before you count. The first deposit, the first harvest and the first reward of an asset write words
  that every later one only changes. A test about the usual case starts after them, and the first case has a test of
  its own.
- Give each address its own label. On a copy of a live chain, check that an address you invented holds no code before
  you use it as a plain account.

## 4. The hostile tokens

`test/kit/HostileTokens.sol` holds eleven contracts: `PlainToken`, which does what the standard says and is the
control of every hostile test (its decimals can be set), and ten that each model one behaviour: `FeeOnTransferToken`,
`NoReturnToken`, `FalseReturnToken`, `OddAnswerToken` (it moves the tokens, then answers the bytes a test sets, of any
length), `RevertingToken` (each function is set, by its selector, to revert with an error, to revert with no data, or
to answer fewer than 32 bytes), `RebasingToken`, `BlocklistToken`, `PausableToken`, `HookToken` and `PermitToken`.
None of them knows the result a test expects.

The table below is the catalogue of behaviours to consider, and it is longer than the kit. A row the kit does not
model is a small contract you write on top of `PlainToken`, in `test/mocks/`. Before you write one, look whether a
kit token already does it.

Arm a token at two moments: before anybody holds a position, to test admission, and AFTER the positions exist, to test
the exits. The second case is the one that traps funds: a token that was honest on the day of the deposit starts to
tax, pause or refuse a year later.

| The behaviour | What it models | What usually breaks |
| --- | --- | --- |
| Fee on transfer | less arrives than was sent | a contract that books the amount asked for owes more than it holds, and the last user out finds nothing |
| Fee on some routes only | a tax when the token leaves one address, or enters one | an exit that was measured on the way in only |
| No return value | the call succeeds and returns zero bytes | a strict decode of a `bool` reverts on an honest token |
| Returns `false` | a refusal without a revert | a contract that ignores the answer credits a transfer that did not happen |
| Returns `true` and moves nothing | a lie | measured balances catch it, a trusted answer does not |
| `balanceOf` or `totalSupply` reverts | a broken or upgraded token | every entry point that prices on the read, and the ones that read it without need |
| `balanceOf` answers fewer than 32 bytes, or nothing | a short answer | a low-level read that decodes garbage or takes the empty answer for zero |
| `balanceOf` answers more than 32 bytes | a long answer | a reader that copies the whole answer to memory pays for its size |
| Rebase up, rebase down | balances move with no transfer | books that hold amounts: down leaves a hole, up leaves value nobody owns |
| Blocklist | the token refuses one address | a payout to that address inside a loop stops everyone else's payout |
| Pause | the token refuses every transfer | exits; and steps that carry a transfer nobody in the call asked for |
| Transfer hook that re-enters | the token calls a party in the middle of the transfer (ERC-777 style, or its own code) | writes placed after the transfer; views read in the middle |
| Odd decimals (0, 2, 6, 8, 18, more than 18), or a `decimals()` that is missing or changes | scale | a hardcoded `1e18`; an exponent that underflows; a minimum amount that is a fortune or nothing |
| Reverts on a zero amount | some tokens refuse a transfer of 0 | a fee or a reward that rounds to zero stops the whole call |
| Reverts on a second approval over a non-zero one | the approve rule of some old tokens | a contract that approves twice |
| Its code changes after it was admitted | an upgradeable token | facts checked once and stored: decimals, hooks, how it burns |
| Its supply grows for the length of one call | a flash mint | a share computed from `totalSupply` or from a balance at that moment |
| Its burn does nothing, or it refuses the dead address | burn paths | supply accounting that trusts the call |
| A name or a symbol made to attack | markup, quotes, very long strings | metadata, JSON and SVG built on-chain, and the pages that show them |
| An NFT whose transfer calls the receiver, or that destroys an id on arrival | ERC-721 collections | custody by id, and mints in the middle of a transfer |

## 5. The hostile receivers and callers

`test/kit/HostileActors.sol` holds four that are not tokens: `Forwarder` (calls the app as a contract, with one call
or several in one transaction), `RefusingReceiver` (refuses the native coin and a token's receiver hook),
`ReentrantActor` (armed with the call it makes whenever its code runs) and `ReturnBomb` (answers every call with as
many bytes as the test sets, as a success or as a revert).

`test/kit/HostileFeed.sol` is the price feed: it answers in the shape of the aggregator interface most feeds use
(`latestRoundData`), and a test sets it to give an old answer, zero, a negative number, an incomplete round, other
decimals, or a revert. Each has one right reaction of the reader, written in the file's own notes.

The table is the catalogue. The rows the kit does not model (a keeper that is late, a market attacker, a receiver that
burns all its gas) depend on the app, and are written in the test's own world.

| The behaviour | What it models | What usually breaks |
| --- | --- | --- |
| A receiver that refuses the native coin | a wallet or contract with no payable `receive` | a push payment to it inside somebody else's call |
| A receiver that re-enters | code that runs in the middle of a payout and calls another entry point, or the same one | state written after the payout; a lock that covers one function and not its sibling |
| A receiver that reads | a contract that asks your views for a price during the payout | read-only re-entry: the view answers from half-written state |
| A receiver that sells or moves its position during the payout | the owner changes between the check and the end of the call | a payout to the old owner, or a write to the new one's record |
| A receiver that returns huge data | a long answer, or a long revert reason, copied to memory at the caller's cost | a low-level call that copies the whole answer |
| A receiver that burns all the gas it gets | a payee that never lets the call finish | a loop over payees nobody in the call chose |
| A caller that is a contract inside another protocol's callback | your entry point called in the middle of somebody's flash loan or swap | assumptions about who is awake and what the pools hold |
| A caller that makes several calls in one transaction | any batching wallet today | a mark kept in transient storage; a rule "once per transaction"; a rule "once per block" |
| A caller that chooses the gas | everyone does | code that goes on after a failed inner call |
| A keeper that is late, early, or never comes | an off-chain actor | value that waits for a press; a reward that grows with the delay |
| A market attacker | a sandwich around a call, liquidity added and removed inside one transaction, a flash loan | any price read from a pool in the same transaction |

**A receiver that never stops.** When the test sets no gas limit, a receiver that loops for ever keeps the run from
ending. Send that one call with a limit chosen by the test, and assert that it reverts whole or lands with the payee
credited.

## 6. Where to aim each one

Take each entry point of the map and ask what it does; the row names what to aim at it.

| The entry point | Aim |
| --- | --- |
| pulls a token | fee on transfer, no return value, `false`, a lie, re-entry, pause, a balance that cannot be read |
| pays a token | blocklist, pause, fee on the way out, re-entry, zero amount |
| pays the native coin | a receiver that refuses, re-enters, sells its position, returns huge data |
| pays several people, or a payee the caller did not choose | the first payee refuses; the last payee refuses; one payee burns its gas |
| prices something from a balance or a supply | rebase, donation, flash mint, a read that reverts or answers short |
| takes an arbitrary token address from the caller | all of section 4, an address with no code, the app's own address, the app's own share token |
| calls a contract a user or an owner chose (a hook, a strategy, a router) | one that reverts, re-enters, lies in its return value, and changes its answer between two calls |
| can be pressed by anyone | the stranger, twice in one second, at the moment that suits them best |
| builds metadata | hostile names and symbols |

For each pair decide the outcome before you write the test. There are two good ones: the call reverts whole with a
typed error and nothing moved, or it lands and books what arrived. A third state (part of the work done, or a record
that says "done" for something that was not) is the bug you are looking for.

## 7. When a hostile asset is a finding, and when it is not

An open app cannot make a bad token good. A token built to rob its own holders robs them with or without your
contract. The question is what it can do to anybody ELSE. An app that takes any token is not weaker for it, so the right
column below is not reported at all: not as a finding, not as a note, not as a "limit that remains".

| It is a finding when the asset can | It is not a finding when the asset only |
| --- | --- |
| take or lock value of a user who never touched it | makes its own transfers fail, so that calls that need them revert |
| stop an entry point that does not need it, for example an exit in another asset | loses value for people who chose to hold it |
| make the contract owe more of ANY asset than it holds | pays its own holders less because it taxes its own transfers, and the contract books what arrived |
| leave a stored mark that stays wrong after the asset behaves again | blocks its own path until it behaves again, after which the same call works |
| change what another asset's users are paid | was built by its author to break the integration, and harms only its own holders, or one person's claim in it, which that person can leave alone |

So every hostile test has two halves: what happens on the asset's own path, and that a user of another asset, and a
bystander, end exactly as in the run with an honest asset. The second half is the guarantee.

Two cases deserve a decision written in `audit/WHY.md`: an exit that carries several assets, one of which refuses
(does the whole exit wait, or can the user leave that one out?), and a payout to a payee who cannot be paid (credit
it, or revert).

## 8. Tests against a live chain

What they are for: the deployment plan on each target chain, the real tokens your users hold, and the addresses and
quirks of real dependencies. What they are not for: your arithmetic, which is faster and exact on a blank chain.

- **Off by default.** An environment variable names the chains (`FORK_CHAINS=none`, `all`, or a list of keys). A plain
  `forge test` needs no network and skips the layer by name.
- **One registry.** `test/fork/ChainRegistry.sol` holds, per chain: a key, the chain id, how the RPC address is found
  (an environment variable first, a public endpoint last), the addresses of the wrapped coin and of each dependency. A
  chain without a dependency is reported as skipped, loudly.
- **Pin the block.** Without a pin each run reads another state, nothing is served from the cache, and public
  endpoints start to answer with rate limits. Take a block some distance behind the head (64 blocks behind avoids most
  reorganisations), print the pins from a script, and record them beside the result. An endpoint that drops old state
  within minutes needs a fresher pin, taken right before the run.
- **An RPC failure is not a red.** Rule out a timeout, a rate limit, a missing old state and a wrong address before
  you call a failure a finding. Repeat a run after an infrastructure failure; never repeat an assertion failure until
  it passes.
- **Know the chain before you blame the contract**: the behaviour of its wrapped coin, its native coin's decimals and
  name, which fork rules it runs, its block gas limit.
- **Check a mock here.** If a dependency is mocked in the local suite, one test of this layer runs the same calls on
  the real one and compares.
- **A layout you depend on is pinned by behaviour.** If your contract reads another contract's raw storage or
  transient storage, a test moves the real contract through its states on every chain and reads that word each time.
  Finding the formula in the source proves nothing about the code that was deployed.
- Isolated calls on a copy of a chain are held to that chain's block gas limit by the engine. Foundry's
  `disable_block_gas_limit = true` turns the engine's check off; then the test itself compares each deployment with
  the chain's limit.
- Keep the number of parallel forks low on public endpoints (`eth_rpc_timeout` raises the wait per call).

## 9. Separate layers

A layer that is slow, needs the network or needs another engine setting runs on its own, so that the everyday run
stays fast and one layer's build does not hide another's errors.

| Layer | Where | How it runs |
| --- | --- | --- |
| Main suite | `test/**` | `forge test` |
| Gas ledger | `test/gas/` | `forge test --match-path 'test/gas/*' -vv`; part of the main suite too |
| Fork layer (coming Ethereum changes) | `test/roadmap/` | part of the main suite |
| Live chains | `test/fork/` | the chains switched on by an environment variable |
| Bug proofs | `audit-poc/` | its own source, build and cache folders ([framework.md](framework.md), step 12) |
| An audit firm's checklist | `test/external/` | a profile of its own; the default profile lists the folder in `skip` |
| Symbolic checks | `test/math/` | a profile of its own, so that the prover never writes into the tested build |
| Depth runs | the campaigns again | `FOUNDRY_PROFILE=deep`, one run per seed |

- A layer with a build of its own names its folders in the command: `FOUNDRY_OUT=out/<name>` and
  `FOUNDRY_CACHE_PATH=cache-<name>`. A test that reads an artifact reads it from the build that runs it: the folder
  `FOUNDRY_OUT` names, `out` when it names none. A missing artifact makes the read revert, so that the test fails and
  does not pass unread. `forge clean` empties everything under `out/`, these folders included.
- Every separate layer stands in the gate's list (step 13 of [framework.md](framework.md)). A layer that is on no list
  is not run.
- A single folder can run in its own build while you work on it:

  ```bash
  FOUNDRY_TEST=test/vault FOUNDRY_SCRIPT=test/vault FOUNDRY_OUT=out/vault FOUNDRY_CACHE_PATH=cache-vault forge test
  ```

  Its verdict helps you work. The verdict that counts is the whole tree after `forge clean`, because a contract's
  bytecode can differ by some bytes between the two builds ([compiler-pitfalls.md](compiler-pitfalls.md)).
