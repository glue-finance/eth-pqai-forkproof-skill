// SPDX-License-Identifier: MIT
pragma solidity >=0.8.1 <0.10.0;

import {Arguments} from "../kit/Arguments.sol";

// Written by forkproof arguments. Digest 56e7758e5be1d331. `npx forkproof arguments --write` (scripts/arguments.py of the skill) writes it again from the build; what stands
// between two lines "yours" is kept, here and near the end. To change anything else, change the code of the app: the lists follow it.

// ── yours: what stands from here to the next line of this kind is kept when the file is written again ──
// Nothing is needed here.
// ── end of yours ──

/**
 * @title  ArgumentsTest - Two Arguments Exchanged, and Both Ends of Every Setting, ARG1 to ARG4
 * @notice Each two arguments of one type are exchanged in a call that works, and each number a person writes into a
 *         setting is written at its two ends and one past them. The calls that work are the ones the project's own
 *         tests make (`_flows`). What was not tried is skipped with the reason, and never passes.
 */
/// forge-config: default.fs_permissions = [{ access = "read", path = "out" }, { access = "read", path = "src" }, { access = "read", path = "test/fixtures" }]
/// forge-config: default.isolate = false
contract ArgumentsTest is Arguments {
    /// @notice ARG1: every function of the app that changes state and takes a number, or two arguments of one type, is on the list of `_contracts`, and no other is.
    function test_ARG1_everyFunctionWithSuchArgumentsIsOnTheList() public {
        _onlyTheseArguments("ARG1");
    }

    /// @notice ARG2: a call that works, made again with two arguments of one type exchanged, is refused, or leaves the same, or `_explained` says why nobody is harmed.
    function test_ARG2_twoArgumentsExchangedAreRefusedOrHarmNobody() public {
        _refusedOrHarmless("ARG2");
    }

    /// @notice ARG3: each number a person writes into a setting is accepted at the two ends `_ends` names, and refused one past each.
    function test_ARG3_everySettingEndsWhereTheFileSays() public {
        _endsAreTheseOnes("ARG3");
    }

    /// @notice ARG4: the same trials, on a contract whose answers are known, find what is refused, what lands, what leaves the same and where a number ends.
    function test_ARG4_theTrialsTellWhatLandsFromWhatIsRefused() public {
        _trialsSee("ARG4");
    }

    // ── the lists, read from the build and from the run that wrote this file ──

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

    /// @dev Each contract of the app with such a function, and below it the functions and the names of their arguments.
    function _contracts() internal pure override returns (string memory) {
        return
            "src/Vault.sol:Vault\n"
            " deposit(uint256,address) assets,receiver\n"
            " depositWithPermit(uint256,address,uint256,uint8,bytes32,bytes32) assets,receiver,deadline,v,r,s\n"
            " setSettings(uint64,address,uint256,bool,address) fee_,treasury_,capUsd_,depositsPaused_,yieldSource_\n"
            " withdraw(uint256,address) shares,receiver\n";
    }

    /// @dev The libraries of the app: their functions are called by its contracts and by nobody else.
    function _libraries() internal pure override returns (string memory) {
        return
            "src/Math512.sol:Math512\n";
    }

    /// @dev Each number a person writes into a setting, the lowest that is accepted and the highest. `last`: the end of its type.
    function _ends() internal pure override returns (string memory) {
        return
            "src/Vault.sol:Vault setSettings(uint64,address,uint256,bool,address) 1 0 200000000000000000\n"
            "src/Vault.sol:Vault setSettings(uint64,address,uint256,bool,address) 3 0 last\n";
    }

    /// @dev Numbers of settings that stand in a list of the call: they are not tried here.
    function _notFollowed() internal pure override returns (string memory) {
        return "";
    }

    /// @dev The exchanges that were refused, or left the same, when this file was written.
    function _refused() internal pure override returns (string memory) {
        return
            "src/Vault.sol:Vault depositWithPermit(uint256,address,uint256,uint8,bytes32,bytes32) 1 3\n"
            "src/Vault.sol:Vault depositWithPermit(uint256,address,uint256,uint8,bytes32,bytes32) 5 6\n";
    }

    /// @dev Tests of the project that make the calls.
    function _flows() internal pure override returns (string memory) {
        return
            "test/vault/VaultDeposit.t.sol:VaultDepositTest test_VD24_anotherHoldersSignatureMovesNobodysTokens()\n"
            "test/vault/VaultDeposit.t.sol:VaultDepositTest test_VD25_aTokenWithNoPermitFallsBackToTheAllowance()\n"
            "test/vault/VaultHostile.t.sol:VaultHostileTest test_VX15_aStoppedTokenStopsOnlyItsOwnVault()\n"
            "test/vault/VaultHostile.t.sol:VaultHostileTest test_VX16_aBlockedVaultLosesNothing()\n"
            "test/vault/VaultHostile.t.sol:VaultHostileTest test_VX22_aPayeeThatRefusesStopsOnlyItself()\n"
            "test/vault/VaultHostile.t.sol:VaultHostileTest test_VX29_anyOtherAnswerIsARefusal()\n"
            "test/vault/VaultHostile.t.sol:VaultHostileTest test_VX30_aLongerAnswerThatStartsWithTrueIsAccepted()\n"
            "test/vault/VaultHostile.t.sol:VaultHostileTest test_VX4_aTokenThatAnswersNothingIsServedTheSame()\n"
            "test/vault/VaultHostile.t.sol:VaultHostileTest test_VX5_anAnswerOfFalseIsARefusal()\n"
            "test/vault/VaultHostile.t.sol:VaultHostileTest test_VX6_aRefusalStopsOnlyTheCallsThatNeedIt()\n"
            "test/vault/VaultHostile.t.sol:VaultHostileTest test_VX8_aFailedSupplyReadStopsNothing()\n"
            "test/vault/VaultHostile.t.sol:VaultHostileTest test_VX9_aShortAnswerIsNeverTakenAsDone()\n"
            "test/vault/VaultProofs.t.sol:VaultProofsTest test_VP1_theThreeCallersWorkedByHand()\n";
    }

    // ── yours: what stands from here to the next line of this kind is kept when the file is written again ──
    /// @dev An exchange that lands, and why nobody is harmed by it.
    function _explained() internal pure override returns (string memory) {
        return
            "src/Vault.sol:Vault setSettings(uint64,address,uint256,bool,address) 2 5: the owner writes both again, and no holder waits for it: a harvest asks the treasury for yield and is refused, and deposits and withdrawals use neither\n";
    }
    // ── end of yours ──
}
