// SPDX-License-Identifier: MIT
pragma solidity >=0.8.1 <0.10.0;

import {Absent} from "../kit/Absent.sol";

// Written by forkproof absent. Digest 76a18ee87add2427. `npx forkproof absent --write` (scripts/absent.py of the skill) writes it again from the build; what stands
// between two lines "yours" is kept, here and near the end. To change anything else, change the code of the app: the lists follow it.

// ── yours: what stands from here to the next line of this kind is kept when the file is written again ──
// What the functions below need: imports, a contract of your own.
// ── end of yours ──

/**
 * @title  AbsentTest - The Parts This App Does Not Have, ABS1 to ABS39
 * @notice Each test from ABS11 on says that the app has no part of one kind: a price feed, a loan, a vote. It is red on the day
 *         somebody adds one. The tests before them keep the lists closed that those tests read, and prove that their search
 *         finds what is there.
 *
 * @dev    What the app calls is watched while the tests of `_flows` run, and only there. A contract that only a deploy
 *         script creates, from a file outside the folders of the contracts, is not read.
 */
/// forge-config: default.fs_permissions = [{ access = "read", path = "out" }, { access = "read", path = "src" }, { access = "read", path = "test/fixtures" }]
/// forge-config: default.isolate = false
contract AbsentTest is Absent {
    /// @notice ABS1: the app is made of the contracts of `_contracts`, and of no other.
    function test_ABS1_everyContractOfTheAppIsOnTheList() public {
        _onlyTheseContracts("ABS1");
    }

    /// @notice ABS2: every function of the app that changes state is on the list of `_contracts`, and the list names no other.
    function test_ABS2_everyFunctionThatChangesStateIsOnTheList() public {
        _onlyTheseFunctions("ABS2");
    }

    /// @notice ABS3: the app is compiled with the outside files of `_outside`, and with no other.
    function test_ABS3_everyOutsideFileIsOnTheList() public {
        _onlyTheseOutsideFiles("ABS3");
    }

    /// @notice ABS4: while the project's own tests run, the app calls nothing on another contract but what `_asks` names.
    function test_ABS4_theAppCallsOnlyWhatIsOnTheList() public {
        _asksOnlyThese("ABS4");
    }

    /// @notice ABS5: no contract of the app that the project's own tests deploy answers a function of an absent part.
    function test_ABS5_noContractThatRunsAnswersForAnAbsentPart() public {
        _nobodyAnswers("ABS5");
    }

    /// @notice ABS6: the search finds each function of each absent part in planted code, in every form the compiler writes, and nowhere it is not.
    function test_ABS6_theSearchFindsEachPlantedFunction() public {
        _findsWhatIsPlanted("ABS6");
    }

    /// @notice ABS7: the search finds in the app's code the functions the app answers and the ones it calls.
    function test_ABS7_theSearchFindsWhatTheAppHolds() public {
        _findsWhatIsThere("ABS7");
    }

    /// @notice ABS14: the app has no part of this kind: lending or liquidation. No contract of the app answers a function of this part, and none holds one of its numbers.
    function test_ABS14_theAppHasNoLoan() public {
        _absent("ABS14", "lending or liquidation", _lending(), "", "");
    }

    /// @notice ABS15: the app has no part of this kind: a leveraged position. No contract of the app answers a function of this part, and none holds one of its numbers.
    function test_ABS15_theAppHasNoLeverage() public {
        _absent("ABS15", "a leveraged position", _leverage(), "", "");
    }

    /// @notice ABS16: the app has no part of this kind: a flash loan given or taken. No contract of the app answers a function of this part, and none holds one of its numbers.
    function test_ABS16_theAppHasNoFlashLoan() public {
        _absent("ABS16", "a flash loan given or taken", _flashloan(), "", "");
    }

    /// @notice ABS18: the app has no part of this kind: an auction. No contract of the app answers a function of this part, and none holds one of its numbers.
    function test_ABS18_theAppHasNoAuction() public {
        _absent("ABS18", "an auction", _auction(), "", "");
    }

    /// @notice ABS19: the app has no part of this kind: a choice that is hidden first and opened later. No contract of the app answers a function of this part, and none holds one of its numbers.
    function test_ABS19_theAppHasNoHiddenChoice() public {
        _absent("ABS19", "a choice that is hidden first and opened later", _reveal(), "", "");
    }

    /// @notice ABS21: the app has no part of this kind: a Merkle proof or a zero-knowledge proof. No contract of the app answers a function of this part, and none holds one of its numbers.
    function test_ABS21_theAppHasNoProof() public {
        _absent("ABS21", "a Merkle proof or a zero-knowledge proof", _merkle(),
            "0x30644e72 the first bytes of the two primes of the curve BN254, on which pairing proofs are checked\n", "");
    }

    /// @notice ABS22: the app has no part of this kind: a bridge or a message from another chain. No contract of the app answers a function of this part, and none holds one of its numbers.
    function test_ABS22_theAppHasNoBridge() public {
        _absent("ABS22", "a bridge or a message from another chain", _bridge(), "", "");
    }

    /// @notice ABS23: the app has no part of this kind: a vote or a proposal. No contract of the app answers a function of this part, and none holds one of its numbers.
    function test_ABS23_theAppHasNoVote() public {
        _absent("ABS23", "a vote or a proposal", _vote(), "", "");
    }

    /// @notice ABS25: the app has no part of this kind: code that can be replaced after the deployment. No contract of the app answers a function of this part, and none holds one of its numbers.
    function test_ABS25_theAppHasNoUpgrade() public {
        _absent("ABS25", "code that can be replaced after the deployment", _upgrade(),
            "0x360894a1 the storage word in which ERC-1967 keeps the address of the code\n"
            "0xa3f0ad74 the storage word in which ERC-1967 keeps the address of the beacon\n"
            "0xb5312768 the storage word in which ERC-1967 keeps the admin\n"
            "0xc5f16f0f the storage word in which ERC-1822 keeps the address of the code\n", "");
    }

    /// @notice ABS26: the app has no part of this kind: a proxy, or a delegatecall to other code. No contract of the app answers a function of this part, and none holds one of its numbers or uses one of its instructions.
    function test_ABS26_theAppHasNoProxy() public {
        _absent("ABS26", "a proxy, or a delegatecall to other code", _proxy(), "",
            "0xf4 DELEGATECALL\n"
            "0xf2 CALLCODE\n");
    }

    /// @notice ABS27: the app has no part of this kind: a clone (a small proxy made by a factory). No contract of the app answers a function of this part, and none holds one of its numbers.
    function test_ABS27_theAppHasNoClone() public {
        _absent("ABS27", "a clone (a small proxy made by a factory)", _clone(),
            "0x363d3d37 the first bytes of the code of a minimal proxy (ERC-1167)\n"
            "0x365f5f37 the first bytes of the code of a minimal proxy written with PUSH0\n"
            "0x5af43d82 the bytes with which a minimal proxy hands a call on (ERC-1167)\n"
            "0x5af43d5f the bytes with which a minimal proxy written with PUSH0 hands a call on\n", "");
    }

    /// @notice ABS28: the app has no part of this kind: an `initialize` function. No contract of the app answers a function of this part, and none holds one of its numbers.
    function test_ABS28_theAppHasNoInitialize() public {
        _absent("ABS28", "an `initialize` function", _initializer(), "", "");
    }

    /// @notice ABS29: the app has no part of this kind: a smart account (ERC-4337, ERC-7579 or EIP-7702). No contract of the app answers a function of this part, and none holds one of its numbers.
    function test_ABS29_theAppHasNoSmartAccount() public {
        _absent("ABS29", "a smart account (ERC-4337, ERC-7579 or EIP-7702)", _wallet(), "", "");
    }

    /// @notice ABS30: the app has no part of this kind: a trusted forwarder (ERC-2771). No contract of the app answers a function of this part, and none holds one of its numbers.
    function test_ABS30_theAppHasNoForwarder() public {
        _absent("ABS30", "a trusted forwarder (ERC-2771)", _forwarder(), "", "");
    }

    /// @notice ABS31: the app has no part of this kind: an NFT. No contract of the app answers a function of this part, and none holds one of its numbers.
    function test_ABS31_theAppHasNoNft() public {
        _absent("ABS31", "an NFT", _nft(),
            "0x80ac58cd the number of ERC-721 in ERC-165\n"
            "0xd9b67a26 the number of ERC-1155 in ERC-165\n", "");
    }

    /// @notice ABS33: the app has no part of this kind: a random draw. No contract of the app answers a function of this part, and none holds one of its numbers or uses one of its instructions.
    function test_ABS33_theAppHasNoRandomDraw() public {
        _absent("ABS33", "a random draw", _random(), "",
            "0x44 PREVRANDAO\n"
            "0x40 BLOCKHASH\n"
            "0x49 BLOBHASH\n");
    }

    /// @notice ABS34: the app has no part of this kind: a validator of Ethereum's own staking. No contract of the app answers a function of this part, and none holds one of its numbers.
    function test_ABS34_theAppHasNoValidator() public {
        _absent("ABS34", "a validator of Ethereum's own staking", _validator(),
            "0x219ab540 the address of the deposit contract\n"
            "0x0961ef48 the address that takes withdrawal requests (EIP-7002)\n"
            "0xbbddc7ce the address that takes consolidation requests (EIP-7251)\n"
            "0x0f3df6d7 the address that answers the beacon roots (EIP-4788)\n", "");
    }

    /// @notice ABS36: the app has no part of this kind: the native coin. No contract of the app answers a function of this part, and none holds one of its numbers or uses one of its instructions.
    function test_ABS36_theAppHasNoCoin() public {
        _absent("ABS36", "the native coin", _native(), "",
            "0x47 SELFBALANCE\n"
            "0x31 BALANCE\n");
        _takesNoCoin("ABS36");
    }

    /// @notice ABS39: the app has no part of this kind: several calls in one (a multicall). No contract of the app answers a function of this part, and none holds one of its numbers.
    function test_ABS39_theAppHasNoMulticall() public {
        _absent("ABS39", "several calls in one (a multicall)", _multicall(), "", "");
    }

    // ── the lists, read from the build ──

    /// @dev The folder of the build.
    function _out() internal pure override returns (string memory) {
        return "out";
    }

    /// @dev The folders of the contracts.
    function _folders() internal pure override returns (string memory) {
        return
            "src\n";
    }

    /// @dev What stands there and is not the app.
    function _apart() internal pure override returns (string memory) {
        return "";
    }

    /// @dev Each contract of the app, and below it the functions that change state.
    function _contracts() internal pure override returns (string memory) {
        return
            "src/Math512.sol:Math512\n"
            "src/Vault.sol:Vault\n"
            " acceptOwnership()\n"
            " deposit(uint256,address)\n"
            " depositWithPermit(uint256,address,uint256,uint8,bytes32,bytes32)\n"
            " harvest()\n"
            " offerOwnership(address)\n"
            " renounceOwnership()\n"
            " setSettings(uint64,address,uint256,bool,address)\n"
            " takeCredit()\n"
            " withdraw(uint256,address)\n";
    }

    /// @dev The outside files the app is compiled with.
    function _outside() internal pure override returns (string memory) {
        return "";
    }

    /// @dev What the app may call on another contract: the functions whose number stands in its code.
    function _asks() internal pure override returns (string memory) {
        return
            "balanceOf(address)\n"
            "decimals()\n"
            "harvest()\n"
            "latestRoundData()\n"
            "permit(address,address,uint256,uint256,uint8,bytes32,bytes32)\n"
            "transfer(address,uint256)\n"
            "transferFrom(address,address,uint256)\n";
    }

    /// @dev Tests of the project that run the app.
    function _flows() internal pure override returns (string memory) {
        return
            "test/vault/VaultHostile.t.sol:VaultHostileTest test_VX9_aShortAnswerIsNeverTakenAsDone()\n"
            "test/vault/VaultOwner.t.sol:VaultOwnerTest test_VO15_aRenouncedOwnershipIsAnnounced()\n"
            "test/vault/VaultOwner.t.sol:VaultOwnerTest test_VO7_onlyTheAccountNamedAccepts()\n";
    }

    /// @dev The contracts whose `fallback` hands a call it does not know to another contract.
    function _handsOn() internal pure override returns (string memory) {
        return "";
    }

    /// @dev The functions of every absent part.
    function _parts() internal pure override returns (string[] memory all) {
        all = new string[](19);
        all[0] = _lending();
        all[1] = _leverage();
        all[2] = _flashloan();
        all[3] = _auction();
        all[4] = _reveal();
        all[5] = _merkle();
        all[6] = _bridge();
        all[7] = _vote();
        all[8] = _upgrade();
        all[9] = _proxy();
        all[10] = _clone();
        all[11] = _initializer();
        all[12] = _wallet();
        all[13] = _forwarder();
        all[14] = _nft();
        all[15] = _random();
        all[16] = _validator();
        all[17] = _native();
        all[18] = _multicall();
    }

    // ── what says each part (data/parts.json of the skill) ──

    function _lending() private pure returns (string memory) {
        return
            "borrow(uint256)\n"
            "repayBorrow(uint256)\n"
            "repayBorrowBehalf(address,uint256)\n"
            "liquidateBorrow(address,uint256,address)\n"
            "borrowBalanceCurrent(address)\n"
            "borrowBalanceStored(address)\n"
            "redeemUnderlying(uint256)\n"
            "accrueInterest()\n"
            "seize(address,address,uint256)\n"
            "enterMarkets(address[])\n"
            "exitMarket(address)\n"
            "getAccountLiquidity(address)\n"
            "absorb(address,address[])\n"
            "isLiquidatable(address)\n"
            "isBorrowCollateralized(address)\n"
            "buyCollateral(address,uint256,uint256,address)\n"
            "supply(address,uint256,address,uint16)\n"
            "borrow(address,uint256,uint256,uint16,address)\n"
            "repay(address,uint256,uint256,address)\n"
            "repayWithATokens(address,uint256,uint256)\n"
            "liquidationCall(address,address,address,uint256,bool)\n"
            "getUserAccountData(address)\n"
            "setUserUseReserveAsCollateral(address,bool)\n"
            "getReserveNormalizedVariableDebt(address)\n"
            "supplyCollateral((address,address,address,address,uint256),uint256,address,bytes)\n"
            "withdrawCollateral((address,address,address,address,uint256),uint256,address,address)\n"
            "borrow((address,address,address,address,uint256),uint256,uint256,address,address)\n"
            "repay((address,address,address,address,uint256),uint256,uint256,address,bytes)\n"
            "liquidate((address,address,address,address,uint256),address,uint256,uint256,bytes)\n"
            "borrow(uint256,address)\n"
            "repay(uint256,address)\n"
            "pullDebt(uint256,address)\n"
            "liquidate(address,address,uint256,uint256)\n"
            "frob(bytes32,address,address,address,int256,int256)\n"
            "bark(bytes32,address,address)\n"
            "bite(bytes32,address)\n"
            "openTrove(uint256,uint256,address,address)\n"
            "closeTrove()\n"
            "liquidateTroves(uint256)\n"
            "borrow(address,uint256)\n"
            "repay(uint256)\n"
            "repay(address,uint256)\n"
            "liquidate(address)\n"
            "liquidate(address,uint256)\n"
            "liquidate(uint256)\n"
            "healthFactor(address)\n"
            "getHealthFactor(address)\n"
            "debtOf(address)\n"
            "isLiquidatable(uint256)\n";
    }

    function _leverage() private pure returns (string memory) {
        return
            "increasePosition(address,address,address,uint256,bool)\n"
            "decreasePosition(address,address,address,uint256,uint256,bool,address)\n"
            "liquidatePosition(address,address,address,bool,address)\n"
            "updateCumulativeFundingRate(address,address)\n"
            "modifyPosition(int256,uint256)\n"
            "currentFundingRate()\n"
            "liquidatePosition(address)\n"
            "remainingMargin(address)\n"
            "transferMargin(int256)\n"
            "openPosition(uint256,uint256,bool)\n"
            "closePosition(uint256)\n"
            "fundingRate()\n"
            "openInterest()\n"
            "leverageOf(address)\n";
    }

    function _flashloan() private pure returns (string memory) {
        return
            "flashLoan(address,address,uint256,bytes)\n"
            "maxFlashLoan(address)\n"
            "flashFee(address,uint256)\n"
            "onFlashLoan(address,address,uint256,uint256,bytes)\n"
            "flashLoan(address,address[],uint256[],uint256[],address,bytes,uint16)\n"
            "flashLoanSimple(address,address,uint256,bytes,uint16)\n"
            "executeOperation(address[],uint256[],uint256[],address,bytes)\n"
            "executeOperation(address,uint256,uint256,address,bytes)\n"
            "flashLoan(address,address[],uint256[],bytes)\n"
            "receiveFlashLoan(address[],uint256[],uint256[],bytes)\n"
            "uniswapV2Call(address,uint256,uint256,bytes)\n"
            "flash(address,uint256,uint256,bytes)\n"
            "uniswapV3FlashCallback(uint256,uint256,bytes)\n"
            "flashLoan(address,uint256,bytes)\n"
            "onMorphoFlashLoan(uint256,bytes)\n";
    }

    function _auction() private pure returns (string memory) {
        return
            "kick(uint256,uint256,address,address)\n"
            "take(uint256,uint256,uint256,address,bytes)\n"
            "createBid(uint256)\n"
            "settleAuction()\n"
            "settleCurrentAndCreateNewAuction()\n"
            "bid()\n"
            "bid(uint256)\n"
            "bid(uint256,uint256)\n"
            "placeBid(uint256)\n"
            "placeBid(uint256,uint256)\n"
            "endAuction()\n"
            "endAuction(uint256)\n"
            "auctionEnd()\n"
            "highestBid()\n"
            "highestBidder()\n"
            "createAuction(address,uint256,uint256,uint256)\n";
    }

    function _reveal() private pure returns (string memory) {
        return
            "commit(bytes32)\n"
            "commitments(bytes32)\n"
            "reveal(bytes32)\n"
            "reveal(uint256,bytes32)\n"
            "reveal(uint256,uint256,bytes32)\n"
            "revealVote(uint256,uint256,uint256)\n"
            "commitVote(uint256,bytes32)\n";
    }

    function _merkle() private pure returns (string memory) {
        return
            "merkleRoot()\n"
            "claim(uint256,address,uint256,bytes32[])\n"
            "setMerkleRoot(bytes32)\n"
            "claim(uint256,bytes32[])\n"
            "claim(address,uint256,bytes32[])\n"
            "verify(bytes32[],bytes32,bytes32)\n"
            "root()\n"
            "isKnownRoot(bytes32)\n"
            "verifyProof(uint256[2],uint256[2][2],uint256[2],uint256[1])\n"
            "verifyProof(uint256[2],uint256[2][2],uint256[2],uint256[2])\n"
            "verifyProof(uint256[2],uint256[2][2],uint256[2],uint256[3])\n"
            "verifyProof(bytes32,bytes,bytes)\n"
            "verify(bytes,bytes32,bytes32)\n"
            "verify(bytes,bytes32[])\n"
            "validateProof(uint256,(uint256,uint256,uint256,uint256,uint256,uint256[8]))\n";
    }

    function _bridge() private pure returns (string memory) {
        return
            "lzReceive((uint32,bytes32,uint64),bytes32,bytes,address,bytes)\n"
            "send((uint32,bytes32,bytes,bytes,bool),address)\n"
            "setPeer(uint32,bytes32)\n"
            "allowInitializePath((uint32,bytes32,uint64))\n"
            "send((uint32,bytes32,uint256,uint256,bytes,bytes,bytes),(uint256,uint256),address)\n"
            "lzReceive(uint16,bytes,uint64,bytes)\n"
            "send(uint16,bytes,bytes,address,address,bytes)\n"
            "ccipReceive((bytes32,uint64,bytes,bytes,(address,uint256)[]))\n"
            "ccipSend(uint64,(bytes,bytes,(address,uint256)[],address,bytes))\n"
            "receiveWormholeMessages(bytes,bytes[],bytes32,uint16,bytes32)\n"
            "publishMessage(uint32,bytes,uint8)\n"
            "parseAndVerifyVM(bytes)\n"
            "completeTransfer(bytes)\n"
            "handle(uint32,bytes32,bytes)\n"
            "dispatch(uint32,bytes32,bytes)\n"
            "process(bytes,bytes)\n"
            "execute(bytes32,string,string,bytes)\n"
            "executeWithToken(bytes32,string,string,bytes,string,uint256)\n"
            "callContract(string,string,bytes)\n"
            "validateContractCall(bytes32,string,string,bytes32)\n"
            "sendMessage(address,bytes,uint32)\n"
            "xDomainMessageSender()\n"
            "finalizeBridgeERC20(address,address,address,address,uint256,bytes)\n"
            "depositTransaction(address,uint256,uint64,bool,bytes)\n"
            "createRetryableTicket(address,uint256,uint256,address,address,uint256,uint256,bytes)\n"
            "sendTxToL1(address,bytes)\n"
            "depositForBurn(uint256,uint32,bytes32,address)\n"
            "depositForBurn(uint256,uint32,bytes32,address,bytes32,uint256,uint32)\n"
            "receiveMessage(bytes,bytes)\n"
            "xReceive(bytes32,uint256,address,address,uint32,bytes)\n"
            "crosschainMint(address,uint256)\n"
            "crosschainBurn(address,uint256)\n";
    }

    function _vote() private pure returns (string memory) {
        return
            "propose(address[],uint256[],bytes[],string)\n"
            "castVote(uint256,uint8)\n"
            "castVoteWithReason(uint256,uint8,string)\n"
            "quorum(uint256)\n"
            "proposalThreshold()\n"
            "votingPeriod()\n"
            "votingDelay()\n"
            "execute(address[],uint256[],bytes[],bytes32)\n"
            "queue(address[],uint256[],bytes[],bytes32)\n"
            "proposalVotes(uint256)\n"
            "propose(address[],uint256[],string[],bytes[],string)\n"
            "castVote(uint256,bool)\n"
            "getPriorVotes(address,uint256)\n"
            "getCurrentVotes(address)\n"
            "getVotes(address)\n"
            "getPastVotes(address,uint256)\n"
            "getPastTotalSupply(uint256)\n"
            "delegates(address)\n"
            "create_lock(uint256,uint256)\n"
            "increase_unlock_time(uint256)\n"
            "vote_for_gauge_weights(address,uint256)\n"
            "submitTransaction(address,uint256,bytes)\n"
            "confirmTransaction(uint256)\n"
            "revokeConfirmation(uint256)\n"
            "vote(uint256)\n"
            "vote(uint256,bool)\n"
            "vote(uint256,uint8)\n"
            "vote(address)\n"
            "propose(address,uint256,bytes)\n"
            "propose(string)\n";
    }

    function _upgrade() private pure returns (string memory) {
        return
            "proxiableUUID()\n"
            "upgradeTo(address)\n"
            "upgradeToAndCall(address,bytes)\n"
            "UPGRADE_INTERFACE_VERSION()\n"
            "changeAdmin(address)\n"
            "upgrade(address,address)\n"
            "upgradeAndCall(address,address,bytes)\n"
            "getProxyImplementation(address)\n"
            "diamondCut((address,uint8,bytes4[])[],address,bytes)\n"
            "setImplementation(address)\n"
            "changeImplementation(address)\n"
            "setCode(bytes)\n"
            "upgradeBeaconTo(address)\n";
    }

    function _proxy() private pure returns (string memory) {
        return
            "implementation()\n"
            "facets()\n"
            "facetAddress(bytes4)\n"
            "facetFunctionSelectors(address)\n"
            "facetAddresses()\n"
            "masterCopy()\n";
    }

    function _clone() private pure returns (string memory) {
        return
            "clone(address)\n"
            "cloneDeterministic(address,bytes32)\n"
            "createClone(address)\n"
            "predictDeterministicAddress(address,bytes32)\n"
            "predictDeterministicAddress(address,bytes32,address)\n"
            "createProxyWithNonce(address,bytes,uint256)\n";
    }

    function _initializer() private pure returns (string memory) {
        return
            "initialize()\n"
            "initialize(address)\n"
            "initialize(address,address)\n"
            "initialize(address,address,address)\n"
            "initialize(address,uint256)\n"
            "initialize(address,address,uint256)\n"
            "initialize(bytes)\n"
            "initialize(string,string)\n"
            "initialize(string,string,address)\n"
            "initialize(string,string,uint8)\n"
            "init()\n"
            "init(address)\n"
            "init(bytes)\n"
            "setup(bytes)\n"
            "setUp(bytes)\n"
            "reinitialize()\n"
            "reinitialize(uint64)\n";
    }

    function _wallet() private pure returns (string memory) {
        return
            "validateUserOp((address,uint256,bytes,bytes,uint256,uint256,uint256,uint256,uint256,bytes,bytes),bytes32,uint256)\n"
            "validatePaymasterUserOp((address,uint256,bytes,bytes,uint256,uint256,uint256,uint256,uint256,bytes,bytes),bytes32,uint256)\n"
            "handleOps((address,uint256,bytes,bytes,uint256,uint256,uint256,uint256,uint256,bytes,bytes)[],address)\n"
            "postOp(uint8,bytes,uint256)\n"
            "validateUserOp((address,uint256,bytes,bytes,bytes32,uint256,bytes32,bytes,bytes),bytes32,uint256)\n"
            "validatePaymasterUserOp((address,uint256,bytes,bytes,bytes32,uint256,bytes32,bytes,bytes),bytes32,uint256)\n"
            "handleOps((address,uint256,bytes,bytes,bytes32,uint256,bytes32,bytes,bytes)[],address)\n"
            "postOp(uint8,bytes,uint256,uint256)\n"
            "executeUserOp((address,uint256,bytes,bytes,bytes32,uint256,bytes32,bytes,bytes),bytes32)\n"
            "getNonce(address,uint192)\n"
            "onInstall(bytes)\n"
            "onUninstall(bytes)\n"
            "isModuleType(uint256)\n"
            "installModule(uint256,address,bytes)\n"
            "uninstallModule(uint256,address,bytes)\n"
            "isModuleInstalled(uint256,address,bytes)\n"
            "execute(bytes32,bytes)\n"
            "executeFromExecutor(bytes32,bytes)\n"
            "supportsExecutionMode(bytes32)\n"
            "accountId()\n"
            "execTransaction(address,uint256,bytes,uint8,uint256,uint256,uint256,address,address,bytes)\n"
            "execTransactionFromModule(address,uint256,bytes,uint8)\n"
            "enableModule(address)\n"
            "addOwnerWithThreshold(address,uint256)\n"
            "checkSignatures(bytes32,bytes,bytes)\n"
            "execute(address,uint256,bytes)\n"
            "executeBatch(address[],bytes[])\n"
            "executeBatch(address[],uint256[],bytes[])\n"
            "executeBatch((address,uint256,bytes)[])\n";
    }

    function _forwarder() private pure returns (string memory) {
        return
            "isTrustedForwarder(address)\n"
            "trustedForwarder()\n"
            "execute((address,address,uint256,uint256,uint48,bytes,bytes))\n"
            "verify((address,address,uint256,uint256,uint48,bytes,bytes))\n"
            "execute((address,address,uint256,uint256,uint256,bytes),bytes)\n"
            "verify((address,address,uint256,uint256,uint256,bytes),bytes)\n"
            "executeMetaTransaction(address,bytes,bytes32,bytes32,uint8)\n";
    }

    function _nft() private pure returns (string memory) {
        return
            "ownerOf(uint256)\n"
            "safeTransferFrom(address,address,uint256)\n"
            "safeTransferFrom(address,address,uint256,bytes)\n"
            "setApprovalForAll(address,bool)\n"
            "isApprovedForAll(address,address)\n"
            "getApproved(uint256)\n"
            "tokenURI(uint256)\n"
            "tokenOfOwnerByIndex(address,uint256)\n"
            "tokenByIndex(uint256)\n"
            "onERC721Received(address,address,uint256,bytes)\n"
            "safeTransferFrom(address,address,uint256,uint256,bytes)\n"
            "safeBatchTransferFrom(address,address,uint256[],uint256[],bytes)\n"
            "balanceOfBatch(address[],uint256[])\n"
            "uri(uint256)\n"
            "onERC1155Received(address,address,uint256,uint256,bytes)\n"
            "onERC1155BatchReceived(address,address,uint256[],uint256[],bytes)\n";
    }

    function _random() private pure returns (string memory) {
        return
            "requestRandomWords((bytes32,uint256,uint16,uint32,uint32,bytes))\n"
            "rawFulfillRandomWords(uint256,uint256[])\n"
            "requestRandomWords(bytes32,uint64,uint16,uint32,uint32)\n"
            "rawFulfillRandomness(bytes32,uint256)\n"
            "requestWithCallback(address,bytes32)\n"
            "_entropyCallback(uint64,address,bytes32)\n"
            "random()\n"
            "draw()\n"
            "drawWinner()\n"
            "pickWinner()\n"
            "enterRaffle()\n"
            "rollDice()\n";
    }

    function _validator() private pure returns (string memory) {
        return
            "deposit(bytes,bytes,bytes,bytes32)\n"
            "get_deposit_root()\n"
            "get_deposit_count()\n"
            "stake(bytes,bytes,bytes32)\n"
            "startCheckpoint(bool)\n"
            "verifyStaleBalance(uint64,(bytes32,bytes),(bytes32[],bytes))\n";
    }

    function _native() private pure returns (string memory) {
        return
            "unwrapWETH9(uint256,address)\n"
            "wrapETH(uint256)\n"
            "refundETH()\n"
            "withdrawETH(uint256)\n"
            "withdrawETH(uint256,address)\n"
            "depositETH()\n"
            "depositETH(address)\n"
            "sweepETH(address)\n"
            "rescueETH(address)\n";
    }

    function _multicall() private pure returns (string memory) {
        return
            "multicall(bytes[])\n"
            "multicall(uint256,bytes[])\n"
            "multicall(bytes32,bytes[])\n"
            "aggregate((address,bytes)[])\n"
            "aggregate3((address,bool,bytes)[])\n"
            "aggregate3Value((address,bool,uint256,bytes)[])\n"
            "tryAggregate(bool,(address,bytes)[])\n"
            "batch(bytes[],bool)\n"
            "multiSend(bytes)\n";
    }

    // ── yours: what stands from here to the next line of this kind is kept when the file is written again ──
    // Contracts of the app as they run, when no test of the project creates them in its `setUp`: deploy them here and give their addresses.
    // function _live() internal override returns (address[] memory who) {
    //     who = new address[](1);
    //     who[0] = address(new Proxy(address(new App())));
    // }

    // What else the app is meant to call. The test names what it saw: one function on each line, `(no data)` or `precompile 1`.
    // function _alsoAsks() internal pure override returns (string memory) {
    //     return "approve(address,uint256)\n";
    // }
    // ── end of yours ──
}
