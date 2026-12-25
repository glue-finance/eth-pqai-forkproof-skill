// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Vm} from "forge-std/Vm.sol";
import {VaultWorld} from "../VaultWorld.sol";
import {Forwarder, RefusingReceiver} from "../kit/HostileActors.sol";
import {Vault} from "../../src/Vault.sol";
import {BadState, NoFunds} from "../../src/Errors.sol";

/**
 * @title  VaultRoadmap - VR1-VR19: what the vault relies on, or refuses to, so that the next forks change nothing
 * @notice Two kinds of test. A STRUCTURAL PIN reads the sources or the built bytecode and fails when a construction
 *         the coming changes of Ethereum break appears in them. A BEHAVIOUR test runs the vault under what a change
 *         allows. `ties.json`, beside this file, says which test answers which row of the skill's roadmap registry.
 * @dev    The source pins read the whole text, comments included: a comment that has to name a forbidden word spells
 *         it apart. The read of `src` needs `fs_permissions` in `foundry.toml`.
 */
contract VaultRoadmapTest is VaultWorld {
    // ═══════════════════════════════════════════════════════════════════════════════
    // READING THE SOURCES AND THE BYTECODE
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev How often `word` stands in the Solidity files of `src`, and the last file it stands in.
    function _count(string memory word) internal view returns (uint256 times, string memory where) {
        Vm.DirEntry[] memory entries = vm.readDir("src", 8);
        uint256 read;
        for (uint256 i; i < entries.length; ++i) {
            if (entries[i].isDir || !_endsWith(entries[i].path, ".sol")) continue;
            ++read;
            uint256 found = vm.split(vm.readFile(entries[i].path), word).length - 1;
            if (found != 0) (times, where) = (times + found, entries[i].path);
        }
        assertGt(read, 0, "the pin read at least one file");
    }

    function _endsWith(string memory text, string memory end) internal pure returns (bool) {
        (bytes memory t, bytes memory e) = (bytes(text), bytes(end));
        if (t.length < e.length) return false;
        for (uint256 i; i < e.length; ++i) if (t[t.length - e.length + i] != e[i]) return false;
        return true;
    }

    /// @dev None of the words stands in any file of `src`.
    function _absent(string memory id, string[] memory words) internal view {
        for (uint256 i; i < words.length; ++i) {
            (uint256 times, string memory where) = _count(words[i]);
            assertEq(times, 0, string.concat(id, ": `", words[i], "` stands in ", where));
        }
    }

    /// @dev Which opcodes the code can execute: walked instruction by instruction, the data of a PUSH skipped and
    ///      without the compiler's metadata at the end. After an instruction that ends the run or jumps away, nothing
    ///      is executed before the next JUMPDEST: the compiler keeps long constants there, as data it copies.
    function _opcodes(bytes memory code) internal pure returns (bool[256] memory seen) {
        uint256 end = _codeEnd(code);
        bool live = true;
        for (uint256 i; i < end; ++i) {
            uint8 op = uint8(code[i]);
            if (op == 0x5b) live = true;
            if (live) seen[op] = true;
            // STOP, JUMP, RETURN, REVERT, INVALID, SELFDESTRUCT
            if (op == 0x00 || op == 0x56 || op == 0xf3 || op >= 0xfd) live = false;
            if (op >= 0x60 && op <= 0x7f) i += op - 0x5f;
        }
    }

    /// @dev Where the instructions end. The metadata is a map (its first byte is 0xa1 to 0xa4) whose length is in the
    ///      last two bytes; a project built with `cbor_metadata = false` has none, and the whole code is walked.
    function _codeEnd(bytes memory code) internal pure returns (uint256 end) {
        end = code.length;
        uint256 tail = 2 + ((uint256(uint8(code[end - 2])) << 8) | uint8(code[end - 1]));
        if (tail < end && code[end - tail] >= 0xa1 && code[end - tail] <= 0xa4) end -= tail;
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // STRUCTURAL PINS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VR1: no source reads the gas left, writes a gas number, or sends the coin with a fixed stipend.
    function test_VR1_noSourceDependsOnAGasPrice() public view {
        string[] memory words = new string[](6);
        (words[0], words[1], words[2], words[3], words[4]) = ("gasleft", "gas:", ".transfer(", ".send(", "gas()");
        words[5] = "tx.gasprice";
        _absent("VR1", words);
        (uint256 times,) = _count(".call(");
        assertEq(times, 1, "VR1: control, the scan finds the one low-level call there is");
    }

    /// @notice VR2: no source asks who started the transaction, or whether its caller has code.
    function test_VR2_noSourceAsksWhatKindOfAccountCalls() public view {
        string[] memory words = new string[](4);
        (words[0], words[1], words[2], words[3]) = ("tx.origin", "msg.sender.code", "isContract", "extcodesize");
        _absent("VR2", words);
        (uint256 times,) = _count("msg.sender");
        assertGt(times, 0, "VR2: control, the scan finds the caller itself");
    }

    /// @notice VR3: no source recovers a signer: a signed approval is checked by the token that holds the allowance.
    function test_VR3_noSourceChecksASignature() public view {
        string[] memory words = new string[](3);
        (words[0], words[1], words[2]) = ("ecrecover", "ECDSA", "isValidSignature");
        _absent("VR3", words);
        (uint256 times,) = _count(".permit(");
        assertEq(times, 1, "VR3: control, the scan finds the one signature the vault hands on");
    }

    /// @notice VR4: no source counts time in blocks or reads a block's hash.
    function test_VR4_noSourceCountsBlocks() public view {
        string[] memory words = new string[](3);
        (words[0], words[1], words[2]) = ("block.number", "blockhash", "block.prevrandao");
        _absent("VR4", words);
        (uint256 times,) = _count("block.timestamp");
        assertGt(times, 0, "VR4: control, the scan finds the seconds it counts");
    }

    /// @notice VR5: the bytecode reads no origin, gas price, block number or hash, and never destroys itself.
    function test_VR5_theBytecodeHoldsNoneOfTheseInstructions() public view {
        bool[256] memory seen = _opcodes(address(vault).code);
        assertFalse(seen[0x32], "VR5: ORIGIN");
        assertFalse(seen[0x3a], "VR5: GASPRICE");
        assertFalse(seen[0x40], "VR5: BLOCKHASH");
        assertFalse(seen[0x43], "VR5: NUMBER");
        assertFalse(seen[0x44], "VR5: PREVRANDAO");
        assertFalse(seen[0xf2], "VR5: CALLCODE");
        assertFalse(seen[0xf4], "VR5: DELEGATECALL");
        assertFalse(seen[0xff], "VR5: SELFDESTRUCT");
        assertTrue(seen[0x33] && seen[0x42] && seen[0xf1], "VR5: control, the walk sees CALLER, TIMESTAMP and CALL");
    }

    /// @notice VR6: the vault fits every chain: runtime under 24,576 bytes, creation code under 49,152.
    /// @dev    These are the limits before EIP-7954; the limits after it are higher, 65,536 and 131,072.
    function test_VR6_theVaultFitsTheSmallestSizeLimit() public view {
        assertLt(address(vault).code.length, 24_576, "VR6: the runtime");
        // The three constructor arguments travel with the creation code, a word each
        assertLt(type(Vault).creationCode.length + 96, 49_152, "VR6: the creation code");
        assertGt(address(vault).code.length, 1_000, "VR6: control, there is a runtime");
    }

    /// @notice VR7: one place in the sources goes on after a failed call, and the reason stands beside it.
    function test_VR7_oneFailedCallIsToleratedAndItIsWrittenDown() public view {
        (uint256 tries, string memory where) = _count(" try ");
        assertEq(tries, 1, "VR7: one `try`");
        assertTrue(_endsWith(where, "Vault.sol"), "VR7: in the vault");
        (uint256 reasons,) = _count("THE ONE PLACE THAT GOES ON AFTER A FAILED CALL");
        assertEq(reasons, 1, "VR7: with its reason");
        // The one low-level call reads its answer: the line after it reverts on a refusal
        (uint256 checked,) = _count("if (!ok) revert BadAsset();");
        assertEq(checked, 1, "VR7: and the one low-level call is checked");
    }

    /// @dev Whether an opcode is an instruction of Ethereum today: every instruction up to the Osaka upgrade, and
    ///      0xfe, which halts by definition.
    function _defined(uint256 op) internal pure returns (bool) {
        if (op <= 0x0b || (op >= 0x10 && op <= 0x1e) || op == 0x20) return true;
        // The environment, the block (0x4a is BLOBBASEFEE), the stack and memory, PUSH, DUP and SWAP, LOG
        if ((op >= 0x30 && op <= 0x4a) || (op >= 0x50 && op <= 0xa4)) return true;
        return (op >= 0xf0 && op <= 0xf5) || op == 0xfa || op >= 0xfd;
    }

    /// @dev The first opcode of the code that is no instruction today, or zero.
    function _undefined(bytes memory code) internal pure returns (uint256 op) {
        bool[256] memory seen = _opcodes(code);
        for (uint256 i = 1; i < 256; ++i) if (seen[i] && !_defined(i)) return i;
    }

    /// @notice VR12: the bytecode holds only instructions defined today, never a byte that a fork gives a meaning.
    function test_VR12_theBytecodeHoldsNoByteAForkCanDefine() public view {
        bytes memory code = address(vault).code;
        assertEq(_undefined(code), 0, "VR12: no such byte is executed as an instruction");
        // Control: SLOTNUM, the reserved byte, DUPN and SETSELFDELEGATE are found when they are planted
        bytes1[4] memory planted = [bytes1(0x4b), 0xae, 0xe6, 0xa7];
        for (uint256 i; i < planted.length; ++i) {
            assertEq(_undefined(bytes.concat(planted[i], code)), uint8(planted[i]), "VR12: control, planted");
            // As the data of a PUSH1 the same byte is no instruction
            assertEq(_undefined(bytes.concat(hex"60", planted[i], code)), 0, "VR12: control, pushed");
        }
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // BEHAVIOUR
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev One step of a batch on the vault.
    function _step(bytes memory data) internal view returns (Forwarder.Step memory step) {
        step = Forwarder.Step({target: address(vault), value: 0, data: data});
    }

    /// @notice VR8: several calls in one transaction end as the same calls made apart: no lock is left behind.
    function test_VR8_callsInOneTransactionLeaveNoMarkBehind() public {
        Forwarder wallet = new Forwarder();
        _fundOne(token, vault, address(wallet));
        _deposit(alice, 1_000 * ONE);
        source.setReady(100 * ONE);
        // Every entry point that takes the lock, each called after the one before it returned
        Forwarder.Step[] memory steps = new Forwarder.Step[](6);
        steps[0] = _step(abi.encodeCall(Vault.deposit, (1_000 * ONE, address(0))));
        steps[1] = _step(abi.encodeCall(Vault.depositWithPermit, (500 * ONE, address(0), T0, 27, 0, 0)));
        steps[2] = _step(abi.encodeCall(Vault.harvest, ()));
        steps[3] = _step(abi.encodeCall(Vault.withdraw, (700 * ONE, address(0))));
        steps[4] = _step(abi.encodeCall(Vault.takeCredit, ()));
        steps[5] = _step(abi.encodeCall(Vault.withdraw, (1 * ONE, address(0))));

        // Control: the same six calls, one transaction each when the test is isolated
        uint256 id = _snap();
        for (uint256 i; i < steps.length; ++i) wallet.forward(steps[i].target, 0, steps[i].data);
        bytes32 apart =
            keccak256(abi.encode(_books(), vault.sharesOf(address(wallet)), token.balanceOf(address(wallet))));
        _back(id);

        wallet.batch(steps);
        bytes32 together =
            keccak256(abi.encode(_books(), vault.sharesOf(address(wallet)), token.balanceOf(address(wallet))));
        assertEq(together, apart, "VR8: the same books, shares and wallet, to the unit");
        assertEq(vault.sharesOf(address(wallet)), 799 * ONE, "VR8: control, all six calls landed");
    }

    /// @dev The books, and what two contract wallets have in the vault and beside it.
    function _endOf(Forwarder one, Forwarder two) internal view returns (bytes32 end) {
        bytes32 ones = keccak256(
            abi.encode(vault.sharesOf(address(one)), vault.creditOf(address(one)), token.balanceOf(address(one)))
        );
        bytes32 twos = keccak256(
            abi.encode(vault.sharesOf(address(two)), vault.creditOf(address(two)), token.balanceOf(address(two)))
        );
        end = keccak256(abi.encode(_books(), ones, twos));
    }

    /// @notice VR19: any two calls with another's deposit between them end the same in one transaction as in three.
    function test_VR19_everyPairOfCallsMayShareOneTransaction() public {
        Forwarder wallet = new Forwarder();
        Forwarder other = new Forwarder();
        _fundOne(token, vault, address(wallet));
        _fundOne(token, vault, address(other));
        wallet.forward(address(vault), 0, abi.encodeCall(Vault.deposit, (1_000 * ONE, address(0))));
        // The wallet presses a harvest, so it has a credit; the hour passes and the source has yield again
        source.setReady(100 * ONE);
        wallet.forward(address(vault), 0, abi.encodeCall(Vault.harvest, ()));
        vm.warp(T0 + RELEASE);
        source.setReady(100 * ONE);

        // Every entry point that takes the lock, and between each two of them the other wallet's deposit
        bytes[5] memory calls = [
            abi.encodeCall(Vault.deposit, (100 * ONE, address(0))),
            abi.encodeCall(Vault.depositWithPermit, (70 * ONE, address(0), T0, 27, 0, 0)),
            abi.encodeCall(Vault.withdraw, (300 * ONE, address(0))),
            abi.encodeCall(Vault.harvest, ()),
            abi.encodeCall(Vault.takeCredit, ())
        ];
        Forwarder.Step[] memory steps = new Forwarder.Step[](3);
        bytes memory between = abi.encodeCall(Vault.deposit, (50 * ONE, address(0)));
        steps[1].target = address(other);
        steps[1].data = abi.encodeCall(Forwarder.forward, (address(vault), 0, between));
        uint256 landed;
        for (uint256 i; i < 25; ++i) {
            (steps[0], steps[2]) = (_step(calls[i / 5]), _step(calls[i % 5]));
            uint256 id = _snap();
            bool apart = true;
            for (uint256 k; k < 3; ++k) {
                bytes memory one = abi.encodeCall(Forwarder.forward, (steps[k].target, 0, steps[k].data));
                (bool ok,) = address(wallet).call(one);
                apart = apart && ok;
            }
            bytes32 end = _endOf(wallet, other);
            _back(id);
            id = _snap();
            (bool together,) = address(wallet).call(abi.encodeCall(Forwarder.batch, (steps)));
            string memory pair = string.concat("pair ", vm.toString(i / 5), ", ", vm.toString(i % 5));
            assertEq(together, apart, _idMsg("VR19", string.concat(pair, ": lands together as apart")));
            if (together) assertEq(_endOf(wallet, other), end, _idMsg("VR19", string.concat(pair, ": the same end")));
            if (together) ++landed;
            _back(id);
        }
        // Control: two pairs are refused, a second harvest inside the hour and a second taking of one credit
        assertEq(landed, 23, "VR19: control, every other pair landed");
    }

    /// @notice VR9: the hour between two harvests is counted in seconds, however many blocks pass in it.
    function test_VR9_theHourDoesNotDependOnTheBlockTime() public {
        _deposit(alice, ONE);
        _harvest(ONE);
        // A thousand blocks and no time: still closed
        vm.roll(vm.getBlockNumber() + 1_000);
        _expectTyped(BadState.selector, address(vault));
        vm.prank(keeper);
        vault.harvest();
        // The hour, and not one block more: open
        vm.warp(T0 + 1 hours);
        assertEq(_harvest(ONE), ONE, "VR9: open after an hour of seconds");
    }

    /// @dev How many storage slots the call created: a write from zero to another value that nothing later cleared.
    function _created(address who, bytes memory data) internal returns (uint256 slots) {
        vm.startStateDiffRecording();
        vm.prank(who);
        (bool ok,) = address(vault).call(data);
        Vm.AccountAccess[] memory accesses = vm.stopAndReturnStateDiff();
        assertTrue(ok, "the recorded call landed");
        for (uint256 i; i < accesses.length; ++i) {
            for (uint256 j; j < accesses[i].storageAccesses.length; ++j) {
                Vm.StorageAccess memory a = accesses[i].storageAccesses[j];
                if (a.isWrite && a.previousValue == 0 && a.newValue != 0) ++slots;
                if (a.isWrite && a.previousValue != 0 && a.newValue == 0) --slots;
            }
        }
    }

    /// @notice VR10: a new holder's deposit creates one storage slot, and every later deposit of that holder none.
    function test_VR10_onlyANewHolderCreatesAStorageSlot() public {
        _deposit(alice, ONE);
        bytes memory data = abi.encodeCall(Vault.deposit, (ONE, address(0)));
        assertEq(_created(bob, data), 1, "VR10: the new holder's shares");
        assertEq(_created(bob, data), 0, "VR10: nothing more for the same holder");
    }

    /// @notice VR11: nothing a stranger does makes a holder's withdrawal create a storage slot.
    function test_VR11_aWithdrawalNeverCreatesAStorageSlot() public {
        _deposit(alice, 1_000 * ONE);
        for (uint160 i = 1; i <= 20; ++i) {
            vm.prank(attacker);
            vault.deposit(ONE, address(uint160(0xA0000) + i));
        }
        _harvest(100 * ONE);
        assertEq(_created(alice, abi.encodeCall(Vault.withdraw, (100 * ONE, address(0)))), 0, "VR11: none");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // TIME, THE BLOCK AND THE ORDER IN IT
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev Let `time` seconds pass in blocks `spacing` seconds apart; zero stands for one block after all of them.
    function _passes(uint256 time, uint256 spacing) internal {
        vm.warp(vm.getBlockTimestamp() + time);
        vm.roll(vm.getBlockNumber() + (spacing == 0 ? 1 : time / spacing));
    }

    /// @dev Two hours of the vault with `step` seconds between its calls, in blocks `spacing` seconds apart, and what
    ///      everybody has at the end. The state is put back.
    function _twoHours(uint256 step, uint256 spacing) internal returns (bytes32 end) {
        uint256 id = _snap();
        _deposit(alice, 1_000 * ONE);
        _harvest(100 * ONE);
        _passes(step, spacing);
        _deposit(bob, 700 * ONE);
        _passes(step, spacing);
        _withdraw(alice, 300 * ONE);
        _passes(2 * step, spacing);
        _harvest(50 * ONE);
        _passes(step, spacing);
        _withdraw(bob, vault.sharesOf(bob));
        vm.prank(keeper);
        vault.takeCredit();
        end = keccak256(abi.encode(_books(), vault.liveAssets(), vault.previewDeposit(ONE)));
        _back(id);
    }

    /// @notice VR13: the same calls at the same seconds pay the same, however many blocks those seconds hold.
    function test_VR13_paymentsDoNotDependOnTheBlockTime() public {
        bytes32 today = _twoHours(15 minutes, 12);
        uint256[6] memory spacings = [uint256(0), 1, 4, 6, 10, 900];
        for (uint256 i; i < spacings.length; ++i) {
            assertEq(_twoHours(15 minutes, spacings[i]), today, "VR13: another block time, or a run of empty slots");
        }
        // Control: the comparison sees time itself. Twelve seconds more between two calls change what they pay
        assertNotEq(_twoHours(15 minutes + 12, 12), today, "VR13: control, the release counts seconds");
    }

    /// @dev Two calls in one second, in the order given; then an hour passes, and what each of the three has is read:
    ///      its wallet, its credit, and what its shares are worth. The state is put back.
    function _ends(address[2] memory who, bytes[2] memory data, bool swapped)
        internal
        returns (uint256[4] memory ends, uint256 landed)
    {
        uint256 id = _snap();
        for (uint256 i; i < 2; ++i) {
            uint256 k = swapped ? 1 - i : i;
            vm.prank(who[k]);
            (bool ok,) = address(vault).call(data[k]);
            if (ok) ++landed;
        }
        vm.warp(vm.getBlockTimestamp() + RELEASE);
        address[3] memory all = [alice, bob, carol];
        for (uint256 i; i < 3; ++i) {
            ends[i] = token.balanceOf(all[i]) + vault.previewWithdraw(vault.sharesOf(all[i]));
        }
        ends[3] = vault.creditOf(keeper) + vault.creditOf(stranger);
        _back(id);
    }

    /// @notice VR14: two calls of one second land in either order, and every account ends with the same.
    function test_VR14_theOrderOfTwoCallsChangesNobodysMoney() public {
        _deposit(alice, 1_000 * ONE);
        _deposit(bob, 500 * ONE);
        _harvestReleased(77 * ONE);
        source.setReady(100 * ONE);
        bytes memory deposit = abi.encodeCall(Vault.deposit, (333_333_333, address(0)));
        bytes memory withdraw = abi.encodeCall(Vault.withdraw, (222_222_222, address(0)));
        bytes memory harvest = abi.encodeCall(Vault.harvest, ());

        address[2][4] memory who = [[carol, keeper], [alice, keeper], [carol, alice], [keeper, stranger]];
        bytes[2][4] memory data = [[deposit, harvest], [withdraw, harvest], [deposit, withdraw], [harvest, harvest]];
        for (uint256 i; i < 4; ++i) {
            string memory pair = string.concat("pair ", vm.toString(i));
            (uint256[4] memory one, uint256 landed) = _ends(who[i], data[i], false);
            (uint256[4] memory other, uint256 landedToo) = _ends(who[i], data[i], true);
            // Of two pressers of one second the first is served and the second is refused
            assertEq(landed, i == 3 ? 1 : 2, _idMsg("VR14", string.concat(pair, ", calls that land")));
            assertEq(landedToo, landed, _idMsg("VR14", string.concat(pair, ", in either order")));
            for (uint256 j; j < 4; ++j) {
                // Two roundings of a unit each: the call's own, and the reading of what the shares are worth
                assertApproxEqAbs(one[j], other[j], 2, _idMsg("VR14", string.concat(pair, ", what each ends with")));
            }
        }
        // Control: the comparison sees who comes late. Carol a minute after the harvest misses a minute of its yield
        (uint256[4] memory together,) = _ends(who[0], data[0], false);
        vm.prank(keeper);
        vault.harvest();
        vm.warp(vm.getBlockTimestamp() + 1 minutes);
        uint256 shares = _deposit(carol, 333_333_333);
        vm.warp(vm.getBlockTimestamp() + RELEASE);
        uint256 late = token.balanceOf(carol) + vault.previewWithdraw(shares);
        assertLt(late + 2, together[2], "VR14: control, a minute later she earns less");
    }

    /// @notice VR16: what the block says of itself besides its time changes no book.
    function test_VR16_theOtherInputsOfTheBlockChangeNothing() public {
        bytes32 before = _twoHours(15 minutes, 12);
        vm.prevrandao(bytes32(uint256(0xF00D)));
        vm.coinbase(attacker);
        vm.fee(500 gwei);
        vm.blobBaseFee(300 gwei);
        vm.txGasPrice(900 gwei);
        vm.roll(vm.getBlockNumber() + 5_000_000);
        assertEq(block.prevrandao, 0xF00D, "VR16: control, the block says something else");
        assertEq(block.coinbase, attacker, "VR16: control, and somebody else built it");
        assertEq(_twoHours(15 minutes, 12), before, "VR16: the same two hours");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // WHO IS CALLED, AND WHO CALLS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VR15: a recorded run of every entry point shows the vault calling its token, feed and source only.
    function test_VR15_theVaultCallsNoPrecompileAndNoSystemContract() public {
        _settings(1_000_000_000e8, false, source);
        source.setReady(100 * ONE);
        bytes32 digest = token.permitDigest(alice, address(vault), 10 * ONE, T0);
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(keyOf[alice], digest);
        vm.startStateDiffRecording();
        _deposit(alice, 1_000 * ONE);
        vm.prank(alice);
        vault.depositWithPermit(10 * ONE, address(0), T0, v, r, s);
        vm.prank(keeper);
        vault.harvest();
        _withdraw(alice, 100 * ONE);
        vm.prank(keeper);
        vault.takeCredit();
        vm.startPrank(owner);
        vault.setSettings(FEE, treasury, 0, false, source);
        vault.offerOwnership(carol);
        vm.stopPrank();
        vm.prank(carol);
        vault.acceptOwnership();
        vm.prank(carol);
        vault.renounceOwnership();
        Vm.AccountAccess[] memory accesses = vm.stopAndReturnStateDiff();

        uint256 made;
        uint256 signerChecks;
        for (uint256 i; i < accesses.length; ++i) {
            (address by, address to) = (accesses[i].accessor, accesses[i].account);
            // Control: the record holds calls to precompiles, the token's own check of the signature
            if (by == address(token) && to == address(1)) ++signerChecks;
            if (by != address(vault) || to == address(vault)) continue;
            ++made;
            assertTrue(
                to == address(token) || to == address(feed) || to == address(source),
                _idMsg("VR15", string.concat("the vault called ", vm.toString(to)))
            );
        }
        assertEq(signerChecks, 1, "VR15: control, a call to a precompile is recorded");
        assertGt(made, 10, "VR15: control, the vault's own calls are recorded");
    }

    /// @dev A holder's life from the moment its address may have code: it is credited, deposits again, takes its
    ///      credit and leaves, and what it has at the end. The state is put back.
    function _holdersLife(bytes memory code) internal returns (bytes32 end) {
        uint256 id = _snap();
        _deposit(alice, 1_000 * ONE);
        if (code.length != 0) vm.etch(alice, code);
        source.setReady(100 * ONE);
        vm.prank(alice);
        vault.harvest();
        vm.warp(T0 + RELEASE / 2);
        _deposit(alice, 500 * ONE);
        vm.prank(alice);
        vault.takeCredit();
        vm.warp(T0 + RELEASE);
        _withdraw(alice, vault.sharesOf(alice));
        end = keccak256(abi.encode(_books(), token.balanceOf(alice)));
        assertEq(alice.code.length != 0, code.length != 0, "VR17: control, whether the holder has code");
        assertGt(token.balanceOf(alice), WEALTH, "VR17: control, the holder left with yield");
        _back(id);
    }

    /// @notice VR17: a holder whose address gets code, or a delegation to code, keeps its shares and its rights.
    function test_VR17_aHolderWhoseAddressGetsCodeIsServedTheSame() public {
        bytes32 plain = _holdersLife("");
        assertEq(_holdersLife(address(new Forwarder()).code), plain, "VR17: a wallet's code");
        RefusingReceiver refusing = new RefusingReceiver();
        assertEq(_holdersLife(address(refusing).code), plain, "VR17: code that refuses the coin");
        // EIP-7702's delegation. The one EIP-7851 writes, 0xef0101, cannot be planted: this engine refuses it as code
        assertEq(_holdersLife(abi.encodePacked(hex"ef0100", refusing)), plain, "VR17: a delegation to that code");
    }

    /// @notice VR18: shares deposited as the shared caller `0xaa` are the receiver's it names, or else anybody's.
    function test_VR18_sharesOfTheSharedCallerBelongToTheReceiverItNames() public {
        // EIP-8141, a draft: a frame in the default mode calls as this one address, whoever sent the transaction. The
        // vault sees two people who use it as one caller
        address shared = address(0xaa);
        _fundOne(token, vault, shared);

        // Naming a receiver: the shares are Alice's, and no later call as the shared address reaches them
        vm.prank(shared);
        uint256 alices = vault.deposit(100 * ONE, alice);
        _expectTyped(NoFunds.selector, address(vault));
        vm.prank(shared);
        vault.withdraw(1, attacker);
        assertEq(vault.sharesOf(alice), alices, "VR18: the receiver holds them");

        // Naming nobody: they are the shared address's own, and the next one to call as it takes them
        vm.prank(shared);
        uint256 nobodys = vault.deposit(10 * ONE, address(0));
        assertEq(vault.sharesOf(shared), nobodys, "VR18: booked for the caller, as for every caller");
        vm.prank(shared);
        assertEq(vault.withdraw(nobodys, attacker), 10 * ONE, "VR18: paid to whoever that caller names");
        assertEq(token.balanceOf(attacker), WEALTH + 10 * ONE, "VR18: a stranger has the 10 tokens");

        // Control: Alice takes her own out, less the 1,000 units behind the dead shares
        assertEq(_withdraw(alice, alices), 100 * ONE - DEAD_SHARES, "VR18: control, the receiver is paid");
    }
}
