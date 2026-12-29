# Tests list

Generated from the test tree by `scripts/tests_list.py` of the `forkproof` skill. Do not edit it: change the
test's name or its notice, then run the script again. Search this file before you write a test.

280 tests: 259 unit, 10 fuzz, 7 invariants, 1 coverage walk, 3 symbolic.

This file counts test functions. `forge test` can print a smaller total: some versions of forge count the
invariants of one contract as one test.

## Families

The prefix of a test's id names a subject. A new test takes the next number of its subject's family; a new prefix is
for a subject that stands in no row here.

| Prefix | Subject | Tests | Where |
| --- | --- | ---: | --- |
| `ABS` | AbsentTest - The Parts This App Does Not Have, ABS1 to ABS39 | 26 | `test/vault/Absent.t.sol` |
| `ARG` | ArgumentsTest - Two Arguments Exchanged, and Both Ends of Every Setting, ARG1 to ARG4 | 4 | `test/vault/Arguments.t.sol` |
| `RP` | the documents and the settings beside the build | 11 | `test/vault/Repository.t.sol` |
| `VB` | the clock of a campaign, free and on a grid of blocks | 4 | `test/invariant/VaultBlocks.t.sol` |
| `VD` | what `deposit` and `depositWithPermit` mint, for whom, and everything they refuse | 32 | `test/vault/VaultDeposit.t.sol` |
| `VG` | what each entry point costs as a transaction of its own, and the controls of the meter | 21 | `test/gas/VaultGas.t.sol` |
| `VH` | how yield is split and released, who may press `harvest`, and a broken source | 23 | `test/vault/VaultHarvest.t.sol` |
| `VI` | the books of the vault under a random life | 8 | `test/invariant/VaultInvariant.t.sol` |
| `VK` | why a call costs what it costs, what a gas limit does to it, and the longest list | 7 | `test/gas/VaultMeter.t.sol` |
| `VM` | `Math512` against an arithmetic that shares no step with it | 7 | `test/vault/VaultMath.t.sol` |
| `VO` | what the owner may do, what nobody else may, and what not even the owner can | 15 | `test/vault/VaultOwner.t.sol` |
| `VP` | what holds for every caller and every number, and the model's answers | 7 | `test/vault/VaultProofs.t.sol` |
| `VR` | what the vault relies on, or refuses to, so that the next forks change nothing | 19 | `test/roadmap/VaultRoadmap.t.sol` |
| `VS` | the properties the sweep of the known bug classes asked for and no test held | 36 | `test/vault/VaultSweep.t.sol` |
| `VT` | what each call may change, and the controls of the touch list | 9 | `test/vault/VaultTouch.t.sol` |
| `VW` | what `withdraw` and `takeCredit` pay, who keeps the rounding, what they refuse | 19 | `test/vault/VaultWithdraw.t.sol` |
| `VX` | the vault with tokens, payees and sources that misbehave as real ones do | 32 | `test/vault/VaultHostile.t.sol` |

## Helpers

What the tests are built on. Use one of these before you write another.

| Helper | Kind | What it is | Where |
| --- | --- | --- | --- |
| `VaultRule` | helper | What a test expects of a yield is worked out here, with the kit's own arithmetic. | `test/VaultWorld.sol` |
| `VaultWorld` | base | A token with 6 decimals and signed approvals, a feed that prices it at $2.00 (8 decimals), a yield source, and the vault: a fee of 10%, no cap, deposits open. | `test/VaultWorld.sol` |
| `Meets` | helper | Reads the balance of `who` in a call to itself, which reverts when the test says so, and then once more. | `test/gas/VaultMeter.t.sol` |
| `Clock` | handler | The two waits of the kit's handler behind external calls, with the grid set by the test. | `test/invariant/VaultBlocks.t.sol` |
| `VaultHandler` | handler | Five accounts deposit, withdraw, press harvests, take credits and send tokens and coin straight to the vault, while its owner rewrites every setting (the fee, the treasury, the cap, the yield source, whether deposits are open), the feed's price moves, stops and goes old, and the ownership is offered, accepted and withdrawn. | `test/invariant/VaultInvariant.t.sol` |
| `Absent` | base | What a test needs to say "this app has no price feed" about the code that ships, and to turn red on the day somebody adds one: a search for a function's four bytes in compiled code, a call of that function on every contract, and three closed lists (the contracts and their functions, the outside files, what the app calls). | `test/kit/Absent.sol` |
| `ArgumentsWords` | kit | What a call is made of, read from the function's signature: the types of its arguments, and the words each takes. | `test/kit/Arguments.sol` |
| `ArgumentsSay` | kit | What the trials say, as numbers that can stand together. For an exchange: the two are equal, it is refused, it leaves the same, it lands and leaves something else, it took all its gas. | `test/kit/Arguments.sol` |
| `ArgumentsDesk` | kit | What the trials write down, and what is asked of them. A contract of its own, so that the app's storage is not used. | `test/kit/Arguments.sol` |
| `ArgumentsStand` | kit | Stands where a contract of the app stood in a suite of the project, and hands every call to that contract's code, which now lies at another address and runs here as before: same address, same storage, same caller, same coin. | `test/kit/Arguments.sol` |
| `ArgumentsTrial` | kit | The trials of one call. Its code runs in the place of the contract that is called, and it keeps nothing there. | `test/kit/Arguments.sol` |
| `ArgumentsPlanted` | kit | What the control tries: functions whose answer is known. | `test/kit/Arguments.sol` |
| `Arguments` | base | A caller who hands two arguments of one type in the wrong order, and a person who writes a number at the edge of what a setting takes. | `test/kit/Arguments.sol` |
| `Compiled` | base | What the generated tests of the Forkproof skill share (`Absent.sol`, `Arguments.sol`): which contracts of the build are the app, the code of each, the project's own suites created here with their `setUp`, and which of the contracts they created, or placed at an address, are the app's. | `test/kit/Compiled.sol` |
| `GasMeter` | kit | Sends one call and returns what the engine says that transaction used. | `test/kit/GasMeter.sol` |
| `HandlerBase` | handler | What every handler needs and none should rewrite: an actor picked from a fuzzed seed, a count of how often each action was called, landed, was refused (and with which error) and had nothing to do, a clock, and the assertion of the coverage walk. | `test/kit/HandlerBase.sol` |
| `Forwarder` | hostile | Forwards any call as itself, one or several in one transaction, and passes a refusal on whole. | `test/kit/HostileActors.sol` |
| `RefusingReceiver` | hostile | Refuses the native coin, and refuses a token whose transfer calls its receiver ({HookToken} with the receive hook on). | `test/kit/HostileActors.sol` |
| `ReentrantActor` | hostile | Whenever its code runs (the coin arrives, a token hook calls it, or the app calls any function on it) it calls `target` with the calldata the test armed, at most `times` times, and records whether that inner call succeeded. | `test/kit/HostileActors.sol` |
| `ReturnBomb` | hostile | Answers every call with `size` zero bytes, as a success or as a revert. | `test/kit/HostileActors.sol` |
| `HostileFeed` | hostile | Answers like an honest feed until a test tells it otherwise. Then it can: go on answering an old price (`setAt` with a past time, or simply let the test's clock run), answer zero or a negative number (`set`), answer for a round that never completed (`setIncomplete`), refuse (`setRefuses`), or change its decimals (`setDecimals`). | `test/kit/HostileFeed.sol` |
| `PlainToken` | control | Models a token that does what the standard says. It is the CONTROL of every hostile token below: a test that aims a hostile token at an entry point is honest only when the same call lands with this one. | `test/kit/HostileTokens.sol` |
| `FeeOnTransferToken` | hostile | Models a taxed token: the sender pays `amount`, the receiver gets less, the token keeps the rest. | `test/kit/HostileTokens.sol` |
| `NoReturnToken` | hostile | Models USDT on mainnet: `transfer`, `transferFrom` and `approve` do their work and return no data, and `approve` refuses to change one non-zero allowance into another. | `test/kit/HostileTokens.sol` |
| `FalseReturnToken` | hostile | Models old tokens whose refusal is an answer: while `refusing` is on, `transfer` and `transferFrom` move nothing and return false. | `test/kit/HostileTokens.sol` |
| `OddAnswerToken` | hostile | Models a token written outside the standard, or by a compiler that encodes an answer in another way: `transfer` and `transferFrom` do their work and return exactly the bytes set, of any length. | `test/kit/HostileTokens.sol` |
| `RevertingToken` | hostile | Models an upgraded or broken token. `transfer`, `transferFrom`, `balanceOf` and `totalSupply` can each be set to revert with an error, to revert with no data at all (as a bare `revert()` does), or to answer 16 bytes (fewer than the 32 a word needs) and do nothing else. | `test/kit/HostileTokens.sol` |
| `RebasingToken` | hostile | Models staked-ether style tokens: a holder owns shares, and `rebase` changes what every share is worth, up (yield) or down (a loss). | `test/kit/HostileTokens.sol` |
| `BlocklistToken` | hostile | Models USDC: a transfer reverts when its caller, its sender or its receiver is on the issuer's list. | `test/kit/HostileTokens.sol` |
| `PausableToken` | hostile | Models tokens with an emergency stop: while paused, every transfer reverts and every read answers. | `test/kit/HostileTokens.sol` |
| `HookToken` | hostile | Models ERC-777: the sender is called BEFORE the balances move, the receiver AFTER, each only when it is set to be called (ERC-777's own hooks carry an operator and two data fields more). | `test/kit/HostileTokens.sol` |
| `PermitToken` | hostile | Models a token whose holder signs an allowance off chain and anyone submits it. | `test/kit/HostileTokens.sol` |
| `KitTest` | base | Named actors and the few helpers that make the testing rules easy to follow: an honest control from one snapshot, a typed refusal that also names WHO refused, an assert message that starts with the test's id, and amounts bounded to what people really move. | `test/kit/Kit.sol` |
| `Reference` | reference | `a * b / d` computed the way it is done on paper: the product in two 256-bit halves from four half-word products, then a long division, one bit at a time. | `test/kit/Reference.sol` |
| `StateDiff` | kit | Reads the state diff forge records (`vm.startStateDiffRecording`, then `vm.stopAndReturnStateDiff`): which storage words ended different from how they began, whose balance of the coin moved, which accounts were created, and which accounts were met cold. | `test/kit/StateDiff.sol` |
| `TouchList` | kit | A test declares the storage words and the accounts a call may change, runs the call, and is red on every other change. | `test/kit/TouchList.sol` |
| `MockFeed` | mock | Answers the price and the time the test set, or reverts while it is `down`. | `test/mocks/MockFeed.sol` |
| `MockYieldSource` | mock | Each `harvest` mints the yield the test set and sends it to its caller, once, or reverts while it is `down`. | `test/mocks/MockYieldSource.sol` |
| `ReadingSource` | helper | A yield source that reads the vault from inside its own call, as a contract that prices the shares could. | `test/vault/VaultHarvest.t.sol` |
| `MathGate` | helper | The Library Behind an External Call, So That a Test Can Expect Its Refusals. | `test/vault/VaultMath.t.sol` |
| `GreedyToken` | helper | Models the tokens for which `transferFrom(max)` moves the payer's whole balance and answers true. | `test/vault/VaultSweep.t.sol` |
| `LoudToken` | helper | While `loud` it moves the tokens and answers a megabyte that starts with a word of 1; while `refusing` it reverts with a megabyte. | `test/vault/VaultSweep.t.sol` |
| `CappedToken` | helper | A Token That Refuses a Transfer Above a Size. | `test/vault/VaultSweep.t.sol` |
| `AnyCallToken` | helper | Models the wrapped coins whose fallback takes every call: a `permit` lands on them and approves nothing. | `test/vault/VaultSweep.t.sol` |
| `RawAnswer` | helper | A Contract That Answers Every Call With the Bytes the Test Wrote. | `test/vault/VaultSweep.t.sol` |
| `SlotSource` | helper | Each `harvest` writes `slots` words that were empty and sends 100 tokens. | `test/vault/VaultSweep.t.sol` |
| `Empty` | helper | A contract with nothing in it, for {Loose} to create. | `test/vault/VaultTouch.t.sol` |
| `Loose` | helper | Each function credits `to` and does one thing more that a test of balances would not see. | `test/vault/VaultTouch.t.sol` |

## test/gas/VaultGas.t.sol

Every figure is the engine's, read by the kit's meter in an isolated test and printed as one line, `GAS|<id>|<what>|<regular>|<state>|<refund>|<paid>|<accounts met cold>|<slots changed>|<created>|<cleared>`, with a line `+ <contract> <slot>` after it for each slot created. Ids: `VG` (21).

- `test_VG1_aPlainTransferReadsItsKnownPrice`: VG1: the meter reads 21,000 for a plain transfer of the coin, the whole transaction and nothing else.
- `test_VG2_theMeterChangesNoFigure`: VG2: the meter's figures are those of the same call sent without it, whatever the test touched before.
- `test_VG3_theMeterRefusesASharedTransaction`: VG3: the meter refuses a test that is not isolated and names the line to add.
- `test_VG4_theMeterRefusesAnInnerCall`: VG4: the meter refuses to price a call from inside another call.
- `test_VG5_theFirstDepositOfAVault`: VG5: the first deposit of an empty vault fits one transaction.
- `test_VG6_aFurtherDepositIsCheaperThanAFirst`: VG6: a holder's further deposit costs less than the first deposit of a new holder.
- `test_VG7_theCapCostsOneReadingOfTheFeed`: VG7: a cap set by the owner makes a deposit dearer by the reading of the price, and by nothing larger.
- `test_VG8_aSignedDepositIsCheaperThanTwoTransactions`: VG8: a deposit with a signed approval costs less than an approval and a deposit in two transactions.
- `test_VG9_aPartialWithdrawal`: VG9: a withdrawal of a part fits one transaction and creates no state.
- `test_VG10_aFullWithdrawalClearsItsRecord`: VG10: a withdrawal of everything earns a refund for the record it clears.
- `test_VG11_aPressersFirstHarvestIsTheDearest`: VG11: a harvest by a presser with no credit yet costs more than one by a presser who has one.
- `test_VG12_aHarvestCostsTheSameForAnyNumberOfHolders`: VG12: a harvest's cost does not depend on how many holders the vault has.
- `test_VG13_takingACredit`: VG13: taking a credit fits one transaction.
- `test_VG14_theOwnersEntryPoints`: VG14: each of the owner's entry points fits one transaction.
- `test_VG15_aRefusedCallCostsLessThanTheOneThatLands`: VG15: a refused call is priced too, and costs its caller less than the call that lands.
- `test_VG16_theReleaseCostsOneReading`: VG16: while a yield is released a call reads one slot more than after it, and creates no state.
- `test_VG17_noEntryPointPaysTheCalldataFloor`: VG17: the price of every entry point is set by its work, never by the floor on its calldata.
- `test_VG18_aHarvestAfterAnEmptyOneCreatesASlot`: VG18: a harvest creates the slot of its yield only when the harvest before it brought nothing.
- `test_VG19_creatingTheVault`: VG19: creating the vault fits one transaction, and the state it pays for is its code and two slots.
- `test_VG20_theFiguresTheExposureFileQuotes`: VG20: the two figures `audit/FORK-EXPOSURE.md` quotes are the engine's, on the rules it quotes them for.
- `test_VG21_theLongestBatchOfDeposits`: VG21: how many deposits for new holders a contract wallet can put in one transaction.

## test/gas/VaultMeter.t.sol

The controls of what the meter says beside a figure: the counts are worked by hand and held against the engine's own prices, the recording behind them changes no figure, a transaction's gas limit is taken as a sender sets it, and the longest list is the one that lands, not the one whose gas is under 2^24. Ids: `VK` (7).

- `test_VK1_theRecordingChangesNoFigure`: VK1: the recording behind the counts changes no figure: the same calls sent without it cost the same.
- `test_VK2_theCountsAreTheOnesWorkedByHand`: VK2: the counts of a first deposit, a further one and a last withdrawal are the ones worked by hand.
- `test_VK3_anAccountMetInARevertedCallIsColdAgain`: VK3: an account first met inside a call that reverted counts twice, as the engine charges it.
- `test_VK4_theGasLimitIsATransactionsAndNotACalls`: VK4: a transaction whose gas limit is exactly what its call used lands, and with one unit less it fails.
- `test_VK5_aLimitUnderTheCalldataFloorSendsNothing`: VK5: a gas limit under the floor on its calldata is a transaction no node accepts: nothing is sent.
- `test_VK6_aListUnderTheCapCanStillRunOut`: VK6: a list whose gas is under 2^24 runs out all the same when its calls are nested.
- `test_VK7_anEdgeThatIsTheWorldsSizeIsRefused`: VK7: a search whose longest list still lands has found the size of its world, and the meter refuses it.

## test/invariant/VaultBlocks.t.sol

A chain has a block only every so many seconds. The handler's clock is held to that when the campaign asks for it, and one walk of the vault's own handler runs on the grid. Ids: `VB` (4).

- `testFuzz_VB1_aWaitEndsAtABlock`: VB1: on a grid every wait ends at a block's time, and the block number moves by the blocks that passed.
- `test_VB2_noWaitIsTheSameBlock`: VB2: two actions that wait for nothing share one block, and time never goes back.
- `test_VB3_offTheGridTimeIsFree`: VB3: off the grid any second can hold a call, and the block number stays.
- `test_VB4_theSettingComesFromTheEnvironment`: VB4: the setting reaches a campaign from the environment: `BLOCK_SECONDS` is what the handler opens with.

## test/invariant/VaultInvariant.t.sol

The invariants compare the vault's books with the token's own balances and with the handler's ghosts. Ids: `VI` (8).

- `invariant_VI1_everyTokenIsInOneBook`: VI1: every token the vault holds is booked to the shareholders, booked as a credit, or was donated.
- `invariant_VI2_theSharesAddUp`: VI2: the shares of the holders and the dead shares are all the shares there are.
- `invariant_VI3_aShareIsNeverWorthLess`: VI3: no action ever leaves a share worth less of the released assets than before it.
- `invariant_VI4_nothingAppearsAndNothingIsLost`: VI4: what came in is what went out and what is still there, to the unit.
- `invariant_VI5_everyHolderCanLeave`: VI5: the holders' withdrawals together ask for no more than is released, and that is all booked.
- `invariant_VI6_noCallEndsOtherwiseThanItsRule`: VI6: every call lands or is refused exactly as the vault's rules say, and no withdrawal is refused.
- `invariant_VI8_everyPriceFollowsTheRelease`: VI8: the yield is released by its rule at every moment, and every deposit and payment is priced on it.
- `test_coverage_VI7_everyActionLandsAndEveryRefusalIsMet`: VI7: the campaign's walk reaches every action, every refusal and every state its invariants speak of.

## test/roadmap/VaultRoadmap.t.sol

Two kinds of test. A STRUCTURAL PIN reads the sources or the built bytecode and fails when a construction the coming changes of Ethereum break appears in them. Ids: `VR` (19).

- `test_VR1_noSourceDependsOnAGasPrice`: VR1: no source reads the gas left, writes a gas number, or sends the coin with a fixed stipend.
- `test_VR2_noSourceAsksWhatKindOfAccountCalls`: VR2: no source asks who started the transaction, or whether its caller has code.
- `test_VR3_noSourceChecksASignature`: VR3: no source recovers a signer: a signed approval is checked by the token that holds the allowance.
- `test_VR4_noSourceCountsBlocks`: VR4: no source counts time in blocks or reads a block's hash.
- `test_VR5_theBytecodeHoldsNoneOfTheseInstructions`: VR5: the bytecode reads no origin, gas price, block number or hash, and never destroys itself.
- `test_VR6_theVaultFitsTheSmallestSizeLimit`: VR6: the vault fits every chain: runtime under 24,576 bytes, creation code under 49,152.
- `test_VR7_oneFailedCallIsToleratedAndItIsWrittenDown`: VR7: one place in the sources goes on after a failed call, and the reason stands beside it.
- `test_VR12_theBytecodeHoldsNoByteAForkCanDefine`: VR12: the bytecode holds only instructions defined today, never a byte that a fork gives a meaning.
- `test_VR8_callsInOneTransactionLeaveNoMarkBehind`: VR8: several calls in one transaction end as the same calls made apart: no lock is left behind.
- `test_VR19_everyPairOfCallsMayShareOneTransaction`: VR19: any two calls with another's deposit between them end the same in one transaction as in three.
- `test_VR9_theHourDoesNotDependOnTheBlockTime`: VR9: the hour between two harvests is counted in seconds, however many blocks pass in it.
- `test_VR10_onlyANewHolderCreatesAStorageSlot`: VR10: a new holder's deposit creates one storage slot, and every later deposit of that holder none.
- `test_VR11_aWithdrawalNeverCreatesAStorageSlot`: VR11: nothing a stranger does makes a holder's withdrawal create a storage slot.
- `test_VR13_paymentsDoNotDependOnTheBlockTime`: VR13: the same calls at the same seconds pay the same, however many blocks those seconds hold.
- `test_VR14_theOrderOfTwoCallsChangesNobodysMoney`: VR14: two calls of one second land in either order, and every account ends with the same.
- `test_VR16_theOtherInputsOfTheBlockChangeNothing`: VR16: what the block says of itself besides its time changes no book.
- `test_VR15_theVaultCallsNoPrecompileAndNoSystemContract`: VR15: a recorded run of every entry point shows the vault calling its token, feed and source only.
- `test_VR17_aHolderWhoseAddressGetsCodeIsServedTheSame`: VR17: a holder whose address gets code, or a delegation to code, keeps its shares and its rights.
- `test_VR18_sharesOfTheSharedCallerBelongToTheReceiverItNames`: VR18: shares deposited as the shared caller `0xaa` are the receiver's it names, or else anybody's.

## test/vault/Absent.t.sol

Each test from ABS11 on says that the app has no part of one kind: a price feed, a loan, a vote. Ids: `ABS` (26).

- `test_ABS1_everyContractOfTheAppIsOnTheList`: ABS1: the app is made of the contracts of `_contracts`, and of no other.
- `test_ABS2_everyFunctionThatChangesStateIsOnTheList`: ABS2: every function of the app that changes state is on the list of `_contracts`, and the list names no other.
- `test_ABS3_everyOutsideFileIsOnTheList`: ABS3: the app is compiled with the outside files of `_outside`, and with no other.
- `test_ABS4_theAppCallsOnlyWhatIsOnTheList`: ABS4: while the project's own tests run, the app calls nothing on another contract but what `_asks` names.
- `test_ABS5_noContractThatRunsAnswersForAnAbsentPart`: ABS5: no contract of the app that the project's own tests deploy answers a function of an absent part.
- `test_ABS6_theSearchFindsEachPlantedFunction`: ABS6: the search finds each function of each absent part in planted code, in every form the compiler writes, and nowhere it is not.
- `test_ABS7_theSearchFindsWhatTheAppHolds`: ABS7: the search finds in the app's code the functions the app answers and the ones it calls.
- `test_ABS14_theAppHasNoLoan`: ABS14: the app has no part of this kind: lending or liquidation. No contract of the app answers a function of this part, and none holds one of its numbers.
- `test_ABS15_theAppHasNoLeverage`: ABS15: the app has no part of this kind: a leveraged position. No contract of the app answers a function of this part, and none holds one of its numbers.
- `test_ABS16_theAppHasNoFlashLoan`: ABS16: the app has no part of this kind: a flash loan given or taken. No contract of the app answers a function of this part, and none holds one of its numbers.
- `test_ABS18_theAppHasNoAuction`: ABS18: the app has no part of this kind: an auction. No contract of the app answers a function of this part, and none holds one of its numbers.
- `test_ABS19_theAppHasNoHiddenChoice`: ABS19: the app has no part of this kind: a choice that is hidden first and opened later. No contract of the app answers a function of this part, and none holds one of its numbers.
- `test_ABS21_theAppHasNoProof`: ABS21: the app has no part of this kind: a Merkle proof or a zero-knowledge proof. No contract of the app answers a function of this part, and none holds one of its numbers.
- `test_ABS22_theAppHasNoBridge`: ABS22: the app has no part of this kind: a bridge or a message from another chain. No contract of the app answers a function of this part, and none holds one of its numbers.
- `test_ABS23_theAppHasNoVote`: ABS23: the app has no part of this kind: a vote or a proposal. No contract of the app answers a function of this part, and none holds one of its numbers.
- `test_ABS25_theAppHasNoUpgrade`: ABS25: the app has no part of this kind: code that can be replaced after the deployment. No contract of the app answers a function of this part, and none holds one of its numbers.
- `test_ABS26_theAppHasNoProxy`: ABS26: the app has no part of this kind: a proxy, or a delegatecall to other code. No contract of the app answers a function of this part, and none holds one of its numbers or uses one of its instructions.
- `test_ABS27_theAppHasNoClone`: ABS27: the app has no part of this kind: a clone (a small proxy made by a factory). No contract of the app answers a function of this part, and none holds one of its numbers.
- `test_ABS28_theAppHasNoInitialize`: ABS28: the app has no part of this kind: an `initialize` function. No contract of the app answers a function of this part, and none holds one of its numbers.
- `test_ABS29_theAppHasNoSmartAccount`: ABS29: the app has no part of this kind: a smart account (ERC-4337, ERC-7579 or EIP-7702). No contract of the app answers a function of this part, and none holds one of its numbers.
- `test_ABS30_theAppHasNoForwarder`: ABS30: the app has no part of this kind: a trusted forwarder (ERC-2771). No contract of the app answers a function of this part, and none holds one of its numbers.
- `test_ABS31_theAppHasNoNft`: ABS31: the app has no part of this kind: an NFT. No contract of the app answers a function of this part, and none holds one of its numbers.
- `test_ABS33_theAppHasNoRandomDraw`: ABS33: the app has no part of this kind: a random draw. No contract of the app answers a function of this part, and none holds one of its numbers or uses one of its instructions.
- `test_ABS34_theAppHasNoValidator`: ABS34: the app has no part of this kind: a validator of Ethereum's own staking. No contract of the app answers a function of this part, and none holds one of its numbers.
- `test_ABS36_theAppHasNoCoin`: ABS36: the app has no part of this kind: the native coin. No contract of the app answers a function of this part, and none holds one of its numbers or uses one of its instructions.
- `test_ABS39_theAppHasNoMulticall`: ABS39: the app has no part of this kind: several calls in one (a multicall). No contract of the app answers a function of this part, and none holds one of its numbers.

## test/vault/Arguments.t.sol

Each two arguments of one type are exchanged in a call that works, and each number a person writes into a setting is written at its two ends and one past them. Ids: `ARG` (4).

- `test_ARG1_everyFunctionWithSuchArgumentsIsOnTheList`: ARG1: every function of the app that changes state and takes a number, or two arguments of one type, is on the list of `_contracts`, and no other is.
- `test_ARG2_twoArgumentsExchangedAreRefusedOrHarmNobody`: ARG2: a call that works, made again with two arguments of one type exchanged, is refused, or leaves the same, or `_explained` says why nobody is harmed.
- `test_ARG3_everySettingEndsWhereTheFileSays`: ARG3: each number a person writes into a setting is accepted at the two ends `_ends` names, and refused one past each.
- `test_ARG4_theTrialsTellWhatLandsFromWhatIsRefused`: ARG4: the same trials, on a contract whose answers are known, find what is refused, what lands, what leaves the same and where a number ends.

## test/vault/Repository.t.sol

These tests deploy nothing. They read the files named below and the build forge has just made, and compare the two. Ids: `RP` (11).

- `test_RP1_oneCompilerAndOneSetOfSettingsBuiltEveryContract`: RP1: one compiler, the one `foundry.toml` names, and one set of settings built every contract.
- `test_RP2_noTestCodeIsCompiledIntoAContract`: RP2: no contract has a test, a mock, a test library or a console compiled into it.
- `test_RP3_noOutsideCodeIsCompiledIntoAContract`: RP3: every line that is compiled into a contract stands in the project's own folders: no outside library is part of it.
- `test_RP4_everyFileOfTheContractsStatesItsLicence`: RP4: every file of the contracts states its licence.
- `test_RP5_noOpenTaskIsLeftInTheContracts`: RP5: no file of the contracts holds a mark of work that is not done.
- `test_RP6_theArchitecturePageNamesEveryContract`: RP6: the architecture page names every contract of the build.
- `test_RP7_theSecurityPageNamesEveryFunctionThatChangesState`: RP7: the security page names, as code, every function of the build that can change state.
- `test_RP8_theDependencyPageNamesEveryOutsidePart`: RP8: the dependency page names every interface of the project's own files that no contract of the project implements.
- `test_RP9_everyRuleNamesATestThatExists`: RP9: every rule of the security page that has a number names a test that exists.
- `test_RP10_thePageSaysWhatEachRoleCanDoAndWhatItCannot`: RP10: the security page says of every role what it can do and what it cannot.
- `test_RP11_noTestIsSwitchedOffInSilence`: RP11: no test is switched off without a reason beside it or above its function, in a comment, or empty.

## test/vault/VaultDeposit.t.sol

Every figure is worked by hand from the rule (shares = what arrived x all shares / the released assets, rounded down) or taken from the test's own reference arithmetic. Ids: `VD` (32).

- `test_VD1_theFirstDepositMintsOneSharePerUnitLessTheDeadOnes`: VD1: the first deposit mints one share per unit, 1,000 of them to nobody.
- `test_VD2_aLaterDepositMintsAtTheCurrentPrice`: VD2: a later deposit mints shares at the price the vault stands at after its yield.
- `test_VD3_sharesRoundDownForTheDepositor`: VD3: the shares a deposit mints are rounded down.
- `test_VD4_theReceiverNamedIsTheOneWhoGetsTheShares`: VD4: the shares go to the receiver the caller names, and to the caller when it names nobody.
- `test_VD5_aDepositNeverTakesFromTheOtherHolders`: VD5: somebody else's deposit never lowers what a holder's shares pay.
- `test_VD6_aDonationDoesNotMoveTheSharePrice`: VD6: tokens sent straight to the vault do not change what a deposit mints.
- `testFuzz_VD7_aDepositMintsWhatThePreviewSaid`: VD7: a deposit of any amount, at any second of a release, mints exactly what `previewDeposit` said.
- `test_VD8_thePreviewAndTheDepositAtAPointWorkedByHand`: VD8: the preview and the deposit agree at a point worked by hand (the control of VD7).
- `test_VD31_thePreviewOfTheFirstDeposit`: VD31: in an empty vault the preview is what the first deposit mints, and zero where it is refused.
- `test_VD9_aClosedVaultRefusesDeposits`: VD9: while the owner has closed deposits a deposit is refused `BadState`.
- `test_VD10_aDepositOfNothingIsRefused`: VD10: a deposit of nothing is refused `BadInput`.
- `test_VD11_theVaultIsNoReceiverOfItsOwnShares`: VD11: the vault itself is refused as the receiver, `BadInput`.
- `test_VD12_aPaymentTheTokenRefusesIsRefused`: VD12: a payment the token refuses is refused `BadAsset`.
- `test_VD13_aPaymentThatNeverArrivesIsRefused`: VD13: a payment of which nothing arrives is refused `NoFunds`.
- `test_VD14_aPriceThatIsNotPositiveIsRefused`: VD14: with a cap set, a price of zero or below is refused `BadState`.
- `test_VD15_aPriceOlderThanAnHourIsRefused`: VD15: with a cap set, a price is taken up to one hour old and refused `BadState` a second later.
- `test_VD16_theCapHoldsToTheUnit`: VD16: the cap is reached to the unit, and one unit above it is refused `BadState`.
- `test_VD32_theUsdValueRoundsDown`: VD32: the value compared with the cap is rounded down to one unit of the feed's price.
- `test_VD17_withNoCapTheFeedCannotStopADeposit`: VD17: with no cap the feed is not read: a deposit lands while the feed is down.
- `test_VD18_aFirstDepositMustLeaveAShare`: VD18: a first deposit that leaves its depositor no share is refused `BadInput`.
- `test_VD19_aDepositWorthLessThanAShareIsRefused`: VD19: a later deposit worth less than one share is refused `BadInput`, never taken for nothing.
- `test_VD20_theRefusalsSpeakInTheirOrder`: VD20: when several refusals apply, the state of the vault speaks first and the arguments second.
- `test_VD21_aSignedDepositNeedsNoEarlierApproval`: VD21: a signed approval and the deposit land in one transaction, and the allowance is used up.
- `test_VD22_aSignatureUsedFirstBySomebodyElseStopsNothing`: VD22: a stranger who uses the signature first does not stop the deposit or change what it mints.
- `test_VD23_anExpiredSignatureMovesNothing`: VD23: an expired signature with no allowance behind it is refused `BadAsset` and moves nothing.
- `test_VD24_anotherHoldersSignatureMovesNobodysTokens`: VD24: nobody can deposit with a signature another holder gave: the vault asks for its caller's own.
- `test_VD25_aTokenWithNoPermitFallsBackToTheAllowance`: VD25: a token without signed approvals still takes a signed deposit when the allowance is there.
- `test_VD28_aSignedDepositAnnouncesWhatWasBooked`: VD28: a signed deposit announces who paid, who holds the shares, what arrived and what was minted.
- `testFuzz_VD29_aSignedDepositMintsByTheRule`: VD29: a signed deposit of any amount, at any second of a release, mints the rule's shares.
- `test_VD30_aSignedDepositAtAPointWorkedByHand`: VD30: a signed deposit during a release, at a point worked by hand (the control of VD29).
- `test_VD26_aDepositPaysForTheUnitTheLockRoundsAway`: VD26: a deposit counts the yield still locked rounded down, worked by hand (a control of VD7).
- `test_VD27_theCapCountsTheYieldStillLocked`: VD27: the cap counts a yield from its harvest on, the part still locked included.

## test/vault/VaultHarvest.t.sol

The split is worked by hand: the fee is a tenth of the yield rounded up, the presser's part is a tenth of the fee rounded down, the treasury gets the rest of the fee and the holders the rest of the yield. Ids: `VH` (23).

- `test_VH1_theYieldIsSplitAsWritten`: VH1: a harvest shares the yield between the holders, the treasury and whoever pressed it.
- `test_VH2_theRoundingGoesToTheTreasury`: VH2: the fee rounds up and the presser's part rounds down, so one unit of yield is all treasury.
- `testFuzz_VH3_everyUnitOfYieldLandsInOnePlace`: VH3: any yield under any fee the owner may set is split by the rule, to the unit.
- `test_VH4_theSplitAtAPointWorkedByHand`: VH4: the split at a point worked by hand (the control of VH3).
- `test_VH21_aSecondCreditIsAnnouncedWithTheWholeCredit`: VH21: a credit added to one that waits is announced with its amount and with the whole credit.
- `test_VH22_aCreditOfNothingIsNotAnnounced`: VH22: a payee whose part of a yield is nothing is announced no credit.
- `test_VH5_aDonationIsNotYield`: VH5: tokens somebody sent to the vault are not counted as yield.
- `test_VH6_anyoneMayPress`: VH6: anyone may press a harvest, and whoever presses is credited the same part.
- `test_VH7_theGateOpensAtItsExactSecond`: VH7: a second harvest is refused `BadState` until one hour has passed, and lands at that second.
- `test_VH8_anEmptyPressDelaysAndLosesNothing`: VH8: a press while there is no yield lands, takes the hour, and costs the holders no yield.
- `test_VH9_withNoSourceThereIsNothingToPress`: VH9: without a yield source a harvest is refused `BadState`.
- `test_VH10_aFailedHarvestCanBePressedAgainAtOnce`: VH10: a source that reverts stops the harvest with its own error, and the hour is not taken.
- `test_VH11_aDeadSourceStopsNothingElse`: VH11: a source that reverts stops neither deposits nor withdrawals nor credits.
- `test_VH12_yieldBeforeTheFirstDepositGoesToTheFirstHolder`: VH12: yield that arrives before the first deposit goes to the first holder, less the dead part.
- `test_VH13_aDepositAroundTheHarvestTakesNoYield`: VH13: a deposit around a harvest takes nothing of the yield its holders earned.
- `test_VH14_theYieldIsReleasedSecondBySecond`: VH14: nothing is released at the harvest, one 3,600th of the yield each second, all after an hour.
- `test_VH15_aDepositorEarnsOnlyWhatIsReleasedAfterItCame`: VH15: a holder who comes during a release earns its part of what is released after it came, no more.
- `test_VH16_aHolderWhoLeavesEarlyLeavesTheRestToTheOthers`: VH16: a holder who leaves during a release leaves its part of the rest to the holders who stay.
- `testFuzz_VH17_theReleaseIsAStraightLine`: VH17: at every second the released assets are what is booked less the locked part of the last yield.
- `test_VH18_theReleaseAtAPointWorkedByHand`: VH18: the released assets at a point worked by hand (the control of VH17).
- `test_VH19_eachHarvestLocksItsOwnYieldOnly`: VH19: the next harvest finds the last one released in full, and locks its own yield only.
- `test_VH23_aReadFromInsideAHarvestAnswersAsBeforeIt`: VH23: a read made while the yield source runs inside a harvest answers what it answered before it.
- `test_VH20_theLastHolderLeavesTheUnreleasedYieldBehind`: VH20: yield not released when the last holder leaves stays behind the dead shares for good.

## test/vault/VaultHostile.t.sol

Each token of the kit has a vault of its own here and is aimed at the entry points that move value. Ids: `VX` (32).

- `test_VX1_aTaxedDepositBooksWhatArrived`: VX1: a deposit of a token that keeps a part books what arrived, not what was sent.
- `test_VX31_aLaterTaxedDepositIsPricedOnWhatArrived`: VX31: a later deposit of a token that keeps a part mints shares for what arrived, and the holders lose nothing.
- `test_VX32_theCapCountsWhatArrived`: VX32: the cap counts what arrived of a token that keeps a part, not what was sent.
- `test_VX2_aTaxedWithdrawalIsPaidByItsReceiver`: VX2: the tax on a withdrawal falls on the one who withdraws, never on the holders who stay.
- `test_VX3_aTaxedHarvestSharesWhatArrived`: VX3: a harvest of a token that keeps a part shares what arrived.
- `test_VX4_aTokenThatAnswersNothingIsServedTheSame`: VX4: a token that answers nothing works at every entry point exactly as one that answers true.
- `test_VX5_anAnswerOfFalseIsARefusal`: VX5: a token that answers false is refused `BadAsset` by every entry point that moves it.
- `test_VX6_aRefusalStopsOnlyTheCallsThatNeedIt`: VX6: a refused transfer stops only the calls that need it, `BadAsset`: deposits in, payments out.
- `test_VX7_aFailedBalanceReadNeverStopsAPayment`: VX7: a token whose balance cannot be read stops the calls that measure, and never a payment.
- `test_VX8_aFailedSupplyReadStopsNothing`: VX8: no entry point depends on the token's `totalSupply`.
- `test_VX9_aShortAnswerIsNeverTakenAsDone`: VX9: a short answer to a transfer is refused `BadAsset`, a short balance reverts with no data.
- `test_VX29_anyOtherAnswerIsARefusal`: VX29: an answer that is not 1 in a full word is refused `BadAsset`, although the tokens moved.
- `test_VX30_aLongerAnswerThatStartsWithTrueIsAccepted`: VX30: an answer longer than a word whose first word is 1 is `true`: the token is served the same.
- `test_VX10_aTokenWithNoCodeIsNeverTakenAsPaid`: VX10: a token whose code is gone is refused `BadAsset` at a payment, never taken as paid.
- `test_VX11_aRebaseUpIsInNoBook`: VX11: a balance that grows by itself changes nobody's shares, price or payment.
- `test_VX12_aRebaseDownNeverBurnsSharesForNothing`: VX12: after a balance shrank by itself, a payment the vault cannot cover is refused and burns nothing.
- `test_VX13_aBlockedHolderIsPaidElsewhere`: VX13: a holder the token refuses keeps its shares and can be paid at another address.
- `test_VX14_aBlockedPayeeNeverStopsAHarvest`: VX14: a treasury and a presser the token refuses stop no harvest, and their credits wait for them.
- `test_VX15_aStoppedTokenStopsOnlyItsOwnVault`: VX15: a token stopped by its issuer stops its own vault only, which goes on once it is released.
- `test_VX16_aBlockedVaultLosesNothing`: VX16: a vault the token's issuer refuses pays nobody and loses nothing, and pays again once released.
- `test_VX17_aDepositInsideADepositIsNotCounted`: VX17: a deposit started inside another deposit's payment is refused `Reentrancy`: none counts twice.
- `test_VX18_aRefusalInsideTheHookRevertsTheWholeDeposit`: VX18: when the hook passes the lock's refusal on, the whole outer deposit reverts and nothing moved.
- `test_VX19_aPayeeThatCallsBackDuringAWithdrawalIsPaidOnce`: VX19: a payee that calls any entry point back while it is withdrawing is refused, and is paid once.
- `test_VX20_aPayeeThatCallsBackDuringACreditIsPaidOnce`: VX20: a payee that calls any entry point back while it takes its credit is refused, and is paid once.
- `test_VX21_aDepositInsideAHarvestIsNotYield`: VX21: a deposit a yield source makes inside a harvest is refused `Reentrancy`, and is no yield.
- `test_VX22_aPayeeThatRefusesStopsOnlyItself`: VX22: a payee that refuses its payment stops its own call only, and can be paid at another address.
- `test_VX23_aLargeAnswerOfTheSourceStopsNothing`: VX23: a source that answers a megabyte of data stops no harvest: the answer is not read.
- `test_VX24_aLargeRefusalOfTheSourceStopsOnlyTheHarvest`: VX24: a source that refuses with a megabyte of data stops the harvest and nothing else.
- `test_VX25_aContractWalletIsServedTheSame`: VX25: a contract wallet is served exactly as an account with a key.
- `test_VX26_theVaultTakesNoCoin`: VX26: the vault takes no coin, with a call or without one, so none can be stuck in it.
- `test_VX27_theKitsTokensMisbehaveAsTheySay`: VX27: each hostile token of the kit does what its notice says, on a plain transfer.
- `test_VX28_theKitsCounterpartsMisbehaveAsTheySay`: VX28: the kit's counterparts refuse, call back and answer as their notices say.

## test/vault/VaultMath.t.sol

The library multiplies with `mulmod` and divides with a modular inverse; the kit's `Reference` multiplies half-words and divides bit by bit. Ids: `VM` (7).

- `testFuzz_VM1_mulDivIsTheReferenceRoundedDown`: VM1: `mulDiv` is the reference's floor for every input that fits, and `Overflow512` for every other.
- `test_VM2_theFloorsWorkedByHand`: VM2: `mulDiv` and the reference both give the floors worked by hand (the control of VM1).
- `testFuzz_VM3_mulDivUpIsTheReferenceRoundedUp`: VM3: `mulDivUp` is the reference's ceiling for every input whose ceiling fits.
- `test_VM4_theCeilingsWorkedByHand`: VM4: `mulDivUp` and the reference both give the ceilings worked by hand (the control of VM3).
- `test_VM5_theLimitOfTheQuotientIsExact`: VM5: a quotient one unit past 256 bits is refused `Overflow512`; the largest that fits is given.
- `test_VM6_aDivisorOfZeroIsRefused`: VM6: a divisor of zero is refused `DivisionByZero` by both functions, whatever the product.
- `test_VM7_aCeilingThatDoesNotFitIsRefused`: VM7: a ceiling one unit past 256 bits is refused `Overflow512`; the largest that fits is given.

## test/vault/VaultOwner.t.sol

Every owner entry point is called by every actor. The limits of the owner's power are measured on what a holder is paid, against the same withdrawal with the settings untouched. Ids: `VO` (15).

- `test_VO1_onlyTheOwnerActsAsTheOwner`: VO1: every owner entry point refuses everybody but the owner, `Unauthorized`.
- `test_VO2_theCreatorOwnsAnOpenVault`: VO2: the owner is whoever created the vault, and the vault starts open, with no fee, cap or source.
- `test_VO3_theSettingsAreWrittenAsGiven`: VO3: the owner's settings are stored exactly as written.
- `test_VO4_theFeeStopsAtAFifth`: VO4: a fee above 20% is refused `BadInput`; exactly 20% is taken.
- `test_VO5_theTreasuryMustBeAbleToTakeItsCredit`: VO5: a treasury of zero or of the vault itself is refused `BadInput`: neither can take a credit.
- `test_VO6_theOwnershipMovesInTwoSteps`: VO6: the ownership moves only when the account it was offered to accepts it.
- `test_VO7_onlyTheAccountNamedAccepts`: VO7: nobody but the account it was offered to can accept the ownership, the owner included.
- `test_VO8_aWithdrawnOfferIsGone`: VO8: an offer the owner withdrew cannot be accepted.
- `test_VO9_theVaultCannotOwnItself`: VO9: the vault itself is refused as the next owner, `BadInput`: it could never accept.
- `test_VO10_aRenouncedVaultHasNoOwnerEver`: VO10: a renounced vault has no owner for good, an offer made before included.
- `test_VO15_aRenouncedOwnershipIsAnnounced`: VO15: giving the ownership up is announced with the zero address as the owner.
- `test_VO11_noSettingTakesWhatAHolderHas`: VO11: the worst settings the owner can write take nothing a holder already has.
- `test_VO12_aHigherFeeReachesOnlyLaterYield`: VO12: a fee the owner raises applies to the yield of later harvests, not to yield already shared.
- `test_VO13_theCreationRefusesMissingAddresses`: VO13: a vault is not created without an asset, a feed or a treasury that can take a credit.
- `test_VO14_theAssetsDecimalsHaveLimits`: VO14: an asset is taken with 6 to 18 decimals and refused `BadAsset` outside them.

## test/vault/VaultProofs.t.sol

The functions named `check_` are proofs: Halmos runs the compiled code with inputs that stand for every value at once. Ids: `VP` (7).

- `check_VP1_onlyTheOwnerWritesTheSettings`: VP1: whoever calls `setSettings` and whatever it asks for, only the owner's call lands, and never above 20%.
- `test_VP1_theThreeCallersWorkedByHand`: VP1: a stranger, a fee one unit too high and the highest fee, by hand (the control of the proof).
- `check_VP2_theFirstDepositLeavesTheDeadShares`: VP2: whatever arrives first, the first deposit gives all of it in shares but the thousand dead ones.
- `test_VP2_theFirstDepositWorkedByHand`: VP2: at the edge and at the largest word, by hand (the control of the proof).
- `check_VP3_theCeilingIsTheFloorOrOneMore`: VP3: for all numbers of 256 bits, the ceiling of a division is its floor or one more.
- `test_VP3_theTwoRoundingsWorkedByHand`: VP3: a division that comes out even and one that does not, by hand (the control of the proof).
- `test_VP4_theVaultAnswersWhatTheModelAnswers`: VP4: for each state of the books that the model prints, the vault answers what the model answers.

## test/vault/VaultSweep.t.sol

`.forkproof/SWEEP.md` and the audit firms' lists were answered row by row on this vault. Ids: `VS` (36).

- `test_VS1_aSignedDepositMeetsEveryRuleOfAPlainOne`: VS1: the cap, the price's age and the receiver rule bind a signed deposit exactly as a plain one.
- `test_VS2_aPreviewIsThePriceAndNotAPermission`: VS2: a deposit's preview reads neither the pause nor the cap: it is what the deposit mints once open.
- `test_VS3_aQuoteOfAWithdrawalIsAFloor`: VS3: whatever strangers do in the same second in front of a withdrawal, it pays at least what was quoted.
- `test_VS4_theLastRoomUnderTheCapGoesToWhoeverComesFirst`: VS4: a stranger's unit can make a deposit of exactly the room under the cap fail, and takes nothing else.
- `test_VS5_aFeedThatIsDownStopsDepositsOnly`: VS5: with a cap set, a feed that is down stops deposits with its own error, and never a withdrawal.
- `test_VS6_aPriceFromTheFutureIsRefused`: VS6: a price dated later than now is refused `BadState`, the largest date included.
- `test_VS7_theCapIsInTheFeedsOwnDecimals`: VS7: a feed with 18 decimals and a cap written in them bind to the unit.
- `test_VS8_aMalformedPriceIsNeverRead`: VS8: a feed's answer that is too short or wider than its type is refused by the decoder, with no data.
- `test_VS9_noVaultOnAnAssetThatCannotSayItsDecimals`: VS9: a vault is not created on an asset without code or whose `decimals` fails, is short or is no byte.
- `test_VS10_aLifeAtEighteenDecimals`: VS10: a life at 18 decimals pays what each preview said, and keeps every unit it booked.
- `test_VS11_decimalsAreReadOnceAndForAll`: VS11: an asset that changes its decimals later changes no share and no payment, only itself.
- `test_VS12_theVaultIsNotItsOwnSource`: VS12: the vault itself is refused as its own yield source, `BadInput`: every harvest would revert.
- `test_VS13_everyChangeOfTheOwnerIsAnnounced`: VS13: the creation and its settings, an offer and its withdrawal are announced, and the ends are stored.
- `test_VS14_anyOtherReceiverIsTheCallersChoice`: VS14: the vault refuses only itself as a receiver: a caller that names another contract pays that one.
- `test_VS15_anAssetWithoutCodeMovesNothing`: VS15: an asset whose code is gone moves nothing: payments say `BadAsset`, calls that measure revert bare.
- `test_VS16_aSourceWithoutCodeStopsTheHarvestOnly`: VS16: a yield source without code stops the harvest, takes no hour, and stops no withdrawal.
- `test_VS17_theLargestAmountBooksWhatArrived`: VS17: "everything I have" as the amount of a deposit books what arrived and nothing more.
- `test_VS18_aLargeAnswerOfTheAssetStopsNoPayment`: VS18: an asset that answers a megabyte cannot keep a holder in, and one that refuses with it moves nothing.
- `test_VS19_aBlockedPersonsCreditAndSharesAreApart`: VS19: a person the asset refuses keeps its credit, and still takes its shares' money to another address.
- `test_VS20_everyEntryPointIsClosedInsideAPaymentAndASource`: VS20: no entry point that moves value runs inside a deposit's payment or inside the yield source's call.
- `test_VS21_aReadInsideAPaymentIsNeverHalfDone`: VS21: what the vault answers to a read made inside a payment is a state a caller could meet outside it.
- `testFuzz_VS22_partsNeverPayMoreThanTheWhole`: VS22: a withdrawal cut into parts pays at most the whole one, and at most one unit less for each part.
- `test_VS23_aSourceThatCreatesStorageNeverHalvesAHarvest`: VS23: a source that creates storage while it is asked leaves a harvest whole or undone, at every gas limit.
- `test_VS24_yieldWithNoHolderGoesToTheFirstDepositor`: VS24: yield harvested while nobody holds a share belongs to the first depositor, who can leave with it.
- `test_VS25_theEventsAddUpToTheBooks`: VS25: the vault's own events, added up, give its assets, each holder's shares and each credit.
- `test_VS26_theLargestNumberIsRefusedOrExact`: VS26: the largest number as an argument is refused with a typed error, or answered exactly.
- `test_VS27_aTokenThatCapsATransfer`: VS27: an asset that caps a transfer is left in parts by a holder; a credit above the cap waits, whole.
- `test_VS28_aPermitThatDoesNothingIsNoApproval`: VS28: a `permit` that lands and approves nothing moves nothing: the deposit needs the allowance itself.
- `test_VS29_aSignatureIsUsedOnce`: VS29: one signature pays for one deposit: the same call again finds no allowance and moves nothing.
- `test_VS30_theTreasuryMayPress`: VS30: a treasury that presses the harvest itself is credited both parts, each announced with its sum.
- `test_VS31_onlyOneAccountHasThePowersAtATime`: VS31: while an offer stands the owner keeps its powers and the other has none; after it, the reverse.
- `test_VS32_forcedCoinChangesNothing`: VS32: coin forced into the vault changes no share, no payment and no credit, and stays there.
- `test_VS33_aReplacedSourceKeepsItsYield`: VS33: a harvest asks the source of that moment only; the yield of a replaced one waits in it, whole.
- `test_VS34_aCapUnderWhatIsInsideStopsDepositsOnly`: VS34: a cap of any size may be written: under what is inside it closes deposits and pays every holder.
- `testFuzz_VS35_partsNeverMintMoreThanTheWhole`: VS35: a deposit cut into parts mints at most what the whole one does, and lowers nobody's payment.
- `test_VS36_everyCallIsWholeOrUndoneAtEveryGasLimit`: VS36: a deposit, a signed deposit, a withdrawal and a credit are whole or undone at every gas limit.

## test/vault/VaultTouch.t.sol

A call that moves value is run against the list of the storage words it may change, in the vault and in the token. Ids: `VT` (9).

- `test_VT1_aDepositChangesFiveWords`: VT1: a deposit changes the two totals, the receiver's shares and two balances, and no other word.
- `test_VT2_aWithdrawalChangesFiveWords`: VT2: a withdrawal while a yield is released changes the same five words, and nobody else's record.
- `test_VT3_aHarvestChangesItsOwnBooksOnly`: VT3: a harvest changes the booked total, the yield and its time, two credits, and what the source moved.
- `test_VT4_takingACreditChangesThreeWords`: VT4: taking a credit changes that credit and two balances.
- `test_VT5_aBystandersRecordIsRed`: VT5: a call that also writes a bystander's record is red, and the refusal names the word and its values.
- `test_VT6_coinThatMovedIsRedUntilDeclared`: VT6: coin that reaches somebody the test did not declare is red, and green once both ends are declared.
- `test_VT7_aCreatedContractIsRedUntilDeclared`: VT7: a contract the call creates is red until the test declares it.
- `test_VT8_whatDoesNotStayIsNoChange`: VT8: a word written and put back, and a write inside a call that reverted, are no change.
- `test_VT9_aViewThatReadsNothingIsRefused`: VT9: a view that reads no word declares nothing, and naming it is refused instead of passing in silence.

## test/vault/VaultWithdraw.t.sol

Every figure is worked by hand from the rule (assets = shares x the released assets / all shares, rounded down) or taken from the test's own reference arithmetic. Ids: `VW` (19).

- `test_VW1_aWithdrawalPaysItsPartOfAllAssets`: VW1: a withdrawal burns the shares and pays their part of all assets, released yield included.
- `test_VW2_theReceiverNamedIsTheOneWhoIsPaid`: VW2: the asset goes to the receiver the caller names, and to the caller when it names nobody.
- `test_VW3_theDustStaysInTheVault`: VW3: the fraction of a unit a withdrawal does not pay stays with the holders who remain.
- `testFuzz_VW4_aRoundTripNeverPaysAProfit`: VW4: a deposit taken out at once, at any second of a release, never pays a profit.
- `test_VW5_theRoundTripAtAPointWorkedByHand`: VW5: the round trip at a point worked by hand loses exactly one unit (the control of VW4).
- `test_VW6_thePreviewOfAnEmptyVaultIsZero`: VW6: with no shares in the vault a withdrawal's preview is zero, not a revert.
- `test_VW7_nothingElseCanStopAWithdrawal`: VW7: a holder is paid whatever else is broken: deposits closed, the feed dead, the yield source dead.
- `test_VW8_theVaultLivesOnAfterTheLastHolderLeaves`: VW8: after the last holder leaves, only the dead shares stay, and the vault still takes a deposit.
- `test_VW9_aFirstDepositorsDonationTakesNothingFromTheNext`: VW9: the first depositor cannot take from the second by sending tokens to the vault.
- `test_VW10_raisingThePriceThroughYieldCostsFarMoreThanItTakes`: VW10: raising the price of a share through the yield costs a thousand times what a depositor can lose.
- `test_VW11_aWithdrawalOfNothingIsRefused`: VW11: a withdrawal of no shares is refused `BadInput`.
- `test_VW12_theVaultIsNoReceiverOfItsOwnAssets`: VW12: the vault itself is refused as the receiver, `BadInput`.
- `test_VW13_nobodyBurnsSharesItDoesNotHold`: VW13: a holder cannot burn more shares than it holds, `NoFunds`; the others' and the dead ones stay.
- `test_VW14_aRefusedPaymentLeavesTheSharesInPlace`: VW14: a payment the token refuses reverts `BadAsset`, burns nothing, and lands when it is allowed.
- `test_VW15_aCreditIsPaidOnce`: VW15: a credit is paid whole to the account it was booked for, once.
- `test_VW16_nobodyTakesAnotherPayeesCredit`: VW16: an account with no credit is refused `NoFunds`, whoever else has one.
- `test_VW17_aCreditIsNotPaidOutOfTheHoldersAssets`: VW17: taking a credit changes nothing for the holders of shares.
- `test_VW18_aCreditOutlivesAChangeOfTreasury`: VW18: a credit stays with the payee it was booked for when the owner names another treasury.
- `test_VW19_aPaymentNeverHoldsAUnitThatIsNotReleased`: VW19: a payment counts the yield still locked rounded up, worked by hand (a control of VW4).
