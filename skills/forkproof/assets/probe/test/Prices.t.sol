// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

/// @dev The cheatcodes this file uses, declared here so that the folder needs no library (forge 1.10.1 or newer).
interface VmPrices {
    struct Gas {
        uint64 gasLimit;
        uint64 gasTotalUsed;
        uint64 gasMemoryUsed;
        int64 gasRefunded;
        uint64 gasRemaining;
        int64 gasStateUsed;
    }

    function lastFrameGas() external view returns (Gas memory);
    function isIsolateMode() external view returns (bool);
    function prank(address sender, address origin) external;
    function etch(address target, bytes calldata code) external;
    function store(address target, bytes32 slot, bytes32 value) external;
    function deal(address who, uint256 amount) external;
    function snapshotState() external returns (uint256 id);
    function revertToStateAndDelete(uint256 id) external returns (bool done);
    function toString(uint256 value) external pure returns (string memory);
}

/**
 * @title  PricesTest - P20-P24: the engine's own prices against the constants of the EIPs
 * @notice Each price is the difference between two transactions that differ by the one thing it prices, so that nothing
 *         else is in it. It prints one line for each, `PRICE|<what>|<the engine's>|<the EIP's>|<the EIP>`, and is red
 *         when the two differ: then either the engine or the constant below is not the fork's, and no figure of this
 *         engine is to be quoted before it is known which.
 *
 * @dev    WHERE THE CONSTANTS COME FROM. They were read in the EIPs' own pages on 2026-12-22, when each of them was Last
 *         Call and none Final (`references/forks/glamsterdam.md`, section 2). They are written here by hand, never read
 *         from the engine. After a change of an EIP, or a newer date in that file, correct them here first.
 *         WHAT THE ENGINE IS. Forge's, under Glamsterdam's rules, whatever hardfork the command names. It is one
 *         implementation: a green run does not show that a mainnet client charges the same.
 */
/// forge-config: default.isolate = true
/// forge-config: default.hardfork = "amsterdam"
contract PricesTest {
    VmPrices private constant vm = VmPrices(address(uint160(uint256(keccak256("hevm cheat code")))));

    event log(string line);

    address private constant SENDER = address(0xA11CE);
    /// @dev The contract every transaction calls. Its code is what the test prices.
    address private constant TARGET = address(0x7A26E7);
    /// @dev Another account, for the price of reaching one.
    address private constant OTHER = address(0x07E52);
    /// @dev A loop that burns 78,000 gas and looks at nothing: PUSH2 3000 JUMPDEST PUSH1 1 SWAP1 SUB DUP1 PUSH1 .. JUMPI.
    ///      It stands first in a code, so its jump goes to byte 3.
    bytes private constant BURN = hex"610bb85b6001900380600357";
    /// @dev PUSH1 1 SLOAD POP: slot 1 holds 5 before every transaction.
    bytes private constant READ = hex"60015450";

    /// @dev How many prices were not the EIP's.
    uint256 private wrong;

    function setUp() public {
        vm.deal(SENDER, 1 ether);
        vm.etch(OTHER, hex"00");
        vm.store(TARGET, bytes32(uint256(1)), bytes32(uint256(5)));
    }

    /// @dev One transaction to TARGET running `code`, and the engine's figures. What it changes is undone.
    function _run(bytes memory code, uint256 value, bytes memory data) private returns (VmPrices.Gas memory g) {
        require(vm.isIsolateMode(), "a price is read in an isolated test");
        uint256 id = vm.snapshotState();
        vm.etch(TARGET, code);
        vm.prank(SENDER, SENDER);
        (bool ok,) = TARGET.call{value: value}(data);
        require(ok, "the transaction did not land");
        g = vm.lastFrameGas();
        vm.revertToStateAndDelete(id);
    }

    /// @dev The regular gas of the same.
    function _gas(bytes memory code) private returns (uint256) {
        return _run(code, 0, "").gasTotalUsed;
    }

    /// @dev Print one price beside its constant.
    function _hold(string memory what, uint256 engine, uint256 constant_, string memory eip) private {
        if (engine != constant_) ++wrong;
        string memory line = string.concat("PRICE|", what, "|", vm.toString(engine), "|", vm.toString(constant_));
        emit log(string.concat(line, "|", eip, engine == constant_ ? "" : "|NOT THE SAME"));
    }

    /// @dev Red when a price of the running test was not the EIP's.
    function _end() private view {
        require(wrong == 0, "a price of the engine is not the EIP's: read the PRICE lines");
    }

    /// @notice P20: what a transaction costs before its first instruction, and what its calldata costs.
    function test_P20_theTransactionAndItsCalldata() public {
        uint256 bare = _gas(hex"00");
        _hold("a call with no value and no calldata", bare, 15_000, "EIP-2780");
        _hold("the same with value", _run(hex"00", 1, "").gasTotalUsed, 21_000, "EIP-2780");
        bytes memory zeros = new bytes(1_000);
        bytes memory ones = new bytes(1_000);
        for (uint256 i; i < 1_000; ++i) ones[i] = 0x01;
        // The contract's own work is above the floor here, so each byte costs its standard price
        bytes memory busy = bytes.concat(BURN, hex"00");
        uint256 work = _gas(busy);
        _hold("a calldata byte that is zero", (_run(busy, 0, zeros).gasTotalUsed - work) / 1_000, 4, "EIP-2028");
        _hold("a calldata byte that is not", (_run(busy, 0, ones).gasTotalUsed - work) / 1_000, 16, "EIP-2028");
        // And here there is no work, so the floor is what is paid
        _hold("the calldata floor, a zero byte", (_run(hex"00", 0, zeros).gasTotalUsed - bare) / 1_000, 64, "EIP-7976");
        _hold("the calldata floor, another byte", (_run(hex"00", 0, ones).gasTotalUsed - bare) / 1_000, 64, "EIP-7976");
        _end();
    }

    /// @notice P21: what a first and a further access to an account and to a slot cost.
    function test_P21_coldAndWarmAccess() public {
        uint256 bare = _gas(hex"00");
        // PUSH20 OTHER BALANCE POP. A PUSH and a POP are 5 gas
        bytes memory reach = abi.encodePacked(hex"73", OTHER, hex"3150");
        uint256 once = _gas(reach);
        _hold("an account, cold", once - bare - 5, 3_000, "EIP-8038");
        _hold("an account, warm", _gas(bytes.concat(reach, reach)) - once - 5, 100, "EIP-8038");
        once = _gas(READ);
        _hold("a storage slot read, cold", once - bare - 5, 2_100, "EIP-8038");
        _hold("a storage slot read, warm", _gas(bytes.concat(READ, READ)) - once - 5, 100, "EIP-8038");
        _end();
    }

    /// @notice P22: what a change of a slot costs, and what clearing one gives back.
    function test_P22_aChangedSlotAndAClearedOne() public {
        uint256 bare = _gas(hex"00");
        // PUSH1 6 PUSH1 1 SSTORE: two PUSHes are 6 gas
        bytes memory change = hex"6006600155";
        VmPrices.Gas memory g = _run(change, 0, "");
        _hold("the first change of a slot, cold", g.gasTotalUsed - bare - 6, 12_100, "EIP-8038");
        _hold("and its state gas", uint64(g.gasStateUsed), 0, "EIP-8037");
        _hold("the first change of a slot, warm", _gas(bytes.concat(READ, change)) - _gas(READ) - 6, 10_100, "EIP-8038");
        // A refund is at most a fifth of the gas used (EIP-3529): the loop uses enough for the whole of it to be paid
        g = _run(bytes.concat(BURN, hex"6000600155"), 0, "");
        _hold("the refund of a cleared slot", uint64(g.gasRefunded), 11_616, "EIP-8038");
        g = _run(bytes.concat(BURN, change, hex"6005600155"), 0, "");
        _hold("the refund of a slot written back to what it was", uint64(g.gasRefunded), 10_000, "EIP-8038");
        _end();
    }

    /// @notice P23: what a new slot costs, in the two kinds of gas, and what one created and cleared at once keeps.
    function test_P23_aNewSlot() public {
        // PUSH1 1 PUSH1 9 SSTORE: slot 9 holds nothing
        bytes memory create = hex"6001600955";
        VmPrices.Gas memory g = _run(create, 0, "");
        _hold("a new slot, its state gas", uint64(g.gasStateUsed), 97_920, "EIP-8037");
        _hold("a new slot, its regular gas", g.gasTotalUsed - _gas(hex"00") - 6, 12_100, "EIP-8038");
        g = _run(bytes.concat(create, hex"6000600955"), 0, "");
        _hold("a slot created and cleared in one transaction, its state gas", uint64(g.gasStateUsed), 0, "EIP-8037");
        _end();
    }

    /// @dev Code that creates a contract of `size` zero bytes: MSTORE of the creation code `PUSH2 size PUSH1 0 RETURN`,
    ///      then CREATE of its six bytes.
    function _creates(uint16 size) private pure returns (bytes memory) {
        return abi.encodePacked(hex"6561", size, hex"6000f3600052", hex"6006601a6000f050");
    }

    /// @notice P24: what a deployed byte and a new account cost in state gas.
    function test_P24_aNewContract() public {
        uint256 small = uint64(_run(_creates(100), 0, "").gasStateUsed);
        uint256 large = uint64(_run(_creates(1_100), 0, "").gasStateUsed);
        _hold("a byte of deployed code, its state gas", (large - small) / 1_000, 1_530, "EIP-8037");
        _hold("a new account, its state gas", small - 100 * 1_530, 183_600, "EIP-8037");
        _end();
    }
}
