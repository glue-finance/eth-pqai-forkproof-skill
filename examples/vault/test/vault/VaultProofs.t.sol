// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {stdStorage, StdStorage} from "forge-std/Test.sol";
import {VaultWorld} from "../VaultWorld.sol";
import {Math512} from "../../src/Math512.sol";
import {Vault} from "../../src/Vault.sol";
import {IYieldSource} from "../../src/Interfaces.sol";
import {Unauthorized, BadInput} from "../../src/Errors.sol";

/**
 * @title  VaultProofs - VP1-VP4: what holds for every caller and every number, and the model's answers
 * @notice The functions named `check_` are proofs: Halmos runs the compiled code with inputs that stand for every value at
 *         once. `forge test` does not run them, so each has a control here with values worked by hand. VP4 runs the answers
 *         of the model in `formal/` through the vault.
 */
contract VaultProofsTest is VaultWorld {
    using stdStorage for StdStorage;

    /// @dev The largest fee, restated from the specification.
    uint256 internal constant MAX_FEE = 0.2e18;

    // ═══════════════════════════════════════════════════════════════════════════════
    // EVERY CALLER, EVERY NUMBER
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VP1: whoever calls `setSettings` and whatever it asks for, only the owner's call lands, and never above 20%.
    function check_VP1_onlyTheOwnerWritesTheSettings(
        address caller,
        uint64 fee,
        address payee,
        uint256 cap,
        bool paused,
        address from
    ) public {
        vm.prank(caller);
        (bool ok,) = address(vault).call(abi.encodeCall(Vault.setSettings, (fee, payee, cap, paused, IYieldSource(from))));
        if (ok) {
            assert(caller == owner);
            assert(fee <= MAX_FEE && vault.fee() == fee);
            assert(payee != address(0) && vault.treasury() == payee);
        } else {
            assert(vault.fee() == FEE && vault.treasury() == treasury && !vault.depositsPaused());
        }
    }

    /// @notice VP1: a stranger, a fee one unit too high and the highest fee, by hand (the control of the proof).
    function test_VP1_theThreeCallersWorkedByHand() public {
        vm.prank(stranger);
        _expectTyped(Unauthorized.selector);
        vault.setSettings(FEE, treasury, 0, false, source);
        vm.startPrank(owner);
        _expectTyped(BadInput.selector);
        vault.setSettings(uint64(MAX_FEE) + 1, treasury, 0, false, source);
        vault.setSettings(uint64(MAX_FEE), treasury, 0, false, source);
        vm.stopPrank();
        assertEq(vault.fee(), MAX_FEE, "VP1: control, the owner's highest fee lands");
    }

    /// @notice VP2: whatever arrives first, the first deposit gives all of it in shares but the thousand dead ones.
    function check_VP2_theFirstDepositLeavesTheDeadShares(uint256 assets) public view {
        uint256 shares = vault.previewDeposit(assets);
        assert(assets <= DEAD_SHARES ? shares == 0 : shares == assets - DEAD_SHARES);
    }

    /// @notice VP2: at the edge and at the largest word, by hand (the control of the proof).
    function test_VP2_theFirstDepositWorkedByHand() public view {
        assertEq(vault.previewDeposit(1_000), 0, "VP2: nothing is left");
        assertEq(vault.previewDeposit(1_001), 1, "VP2: one share");
        assertEq(vault.previewDeposit(type(uint256).max), type(uint256).max - 1_000, "VP2: the largest word");
    }

    /// @notice VP3: for all numbers of 256 bits, the ceiling of a division is its floor or one more.
    function check_VP3_theCeilingIsTheFloorOrOneMore(uint256 a, uint256 b, uint256 d) public pure {
        uint256 floor = Math512.mulDiv(a, b, d);
        uint256 ceiling = Math512.mulDivUp(a, b, d);
        assert(ceiling == floor || ceiling == floor + 1);
    }

    /// @notice VP3: a division that comes out even and one that does not, by hand (the control of the proof).
    function test_VP3_theTwoRoundingsWorkedByHand() public pure {
        assertEq(Math512.mulDivUp(6, 3, 2), Math512.mulDiv(6, 3, 2), "VP3: 18 / 2 is even");
        assertEq(Math512.mulDivUp(7, 3, 2), Math512.mulDiv(7, 3, 2) + 1, "VP3: 21 / 2 is not");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE MODEL'S ANSWERS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VP4: for each state of the books that the model prints, the vault answers what the model answers.
    function test_VP4_theVaultAnswersWhatTheModelAnswers() public {
        string memory file = vm.readFile("test/fixtures/vault-model.json");
        uint256[] memory totalShares = vm.parseJsonUintArray(file, ".totalShares");
        uint256[] memory totalAssets = vm.parseJsonUintArray(file, ".totalAssets");
        uint256[] memory lockedYield = vm.parseJsonUintArray(file, ".lockedYield");
        uint256[] memory elapsed = vm.parseJsonUintArray(file, ".elapsed");
        assertEq(totalShares.length, 17, "VP4: every row is read");
        for (uint256 i; i < totalShares.length; ++i) {
            stdstore.target(address(vault)).sig("totalShares()").checked_write(totalShares[i]);
            stdstore.target(address(vault)).sig("totalAssets()").checked_write(totalAssets[i]);
            stdstore.target(address(vault)).sig("lockedYield()").checked_write(lockedYield[i]);
            vm.warp(vault.lastHarvest() + elapsed[i]);
            _sameAsTheModel(file, i);
        }
    }

    /// @dev One row of the file: the three answers of the vault, for the books written just before.
    function _sameAsTheModel(string memory file, uint256 i) internal view {
        uint256 assets = vm.parseJsonUintArray(file, ".assets")[i];
        uint256 shares = vm.parseJsonUintArray(file, ".shares")[i];
        assertEq(vault.liveAssets(), vm.parseJsonUintArray(file, ".liveAssets")[i], "VP4: what the shares are worth");
        assertEq(vault.previewDeposit(assets), vm.parseJsonUintArray(file, ".previewDeposit")[i], "VP4: a deposit");
        assertEq(vault.previewWithdraw(shares), vm.parseJsonUintArray(file, ".previewWithdraw")[i], "VP4: a withdrawal");
    }
}
