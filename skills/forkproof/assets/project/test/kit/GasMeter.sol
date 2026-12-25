// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Vm, VmSafe} from "forge-std/Vm.sol";
import {StateDiff} from "./StateDiff.sol";

/// @notice The meter ran in a test that is not isolated: the call would share the test's own transaction.
/// @param  fix The line to add.
error MeterNotIsolated(string fix);
/// @notice The meter ran inside a call: what it would price is a part of a transaction, not a transaction.
/// @param  fix What to do instead.
error MeterNotTopLevel(string fix);
/// @notice The test has less gas left than the transaction it wants to send may use.
/// @param  fix What to change.
error MeterOutOfGas(string fix);
/// @notice `longest` found no length at which the call stops landing.
/// @param  why What it found instead.
error MeterNoEdge(string why);
/// @notice The figure is not whole: the engine reported no more than the gas the call was given.
/// @param  fix What to do instead.
error MeterFigureCut(string fix);

/// @dev The two cheatcodes the meter reads that forge-std 1.9.4 does not declare (forge 1.10.1 has both).
interface VmEngine {
    /// @notice The engine's figures of one top-level call.
    struct Gas {
        // The gas the call was given; the engine charges the intrinsic gas beside it
        uint64 gasLimit;
        // Regular gas used, the intrinsic gas included, before the refund
        uint64 gasTotalUsed;
        uint64 gasMemoryUsed;
        // The refund, already capped by the engine
        int64 gasRefunded;
        uint64 gasRemaining;
        // State gas used (EIP-8037); zero on an engine that has none
        int64 gasStateUsed;
    }

    /// @notice The figures of the last top-level call.
    function lastFrameGas() external view returns (Gas memory gas);

    /// @notice Whether every top-level call of this test is a transaction of its own.
    function isIsolateMode() external view returns (bool result);
}

/**
 * @title  GasMeter - What One Call Costs as a Transaction of Its Own
 * @notice Sends one call and returns what the engine says that transaction used. No price is written here and no
 *         figure is modelled: `regular`, `state` and `refund` are read from the engine, and `paid` is
 *         `regular + state - refund`. Beside them stand the counts that say WHY the call costs that: the accounts it
 *         met cold, and the storage slots it changed, created and cleared. `longest` finds the longest list one
 *         transaction can carry.
 *
 * @dev    HOW. In an isolated test forge runs every top-level call of the test function as a separate transaction:
 *         the storage and the accounts it meets are cold, the intrinsic gas is charged, the refund is capped. The
 *         meter makes that call and reads `lastFrameGas`. So it refuses to run
 *           - outside an isolated test (`MeterNotIsolated`). Set `default.isolate = true` in an inline configuration
 *             comment above the test or its contract (the error's message carries the line), also where your version
 *             of forge isolates by default;
 *           - anywhere but the test function's own frame (`MeterNotTopLevel`): inside `this.f()` or a helper contract
 *             the call is a frame of somebody else's transaction, with no intrinsic gas and warm storage. An internal
 *             function of the test is the same frame and is fine.
 *
 *         THE COUNTS come from forge's state-diff recording ({StateDiff}), which the meter starts before the call and
 *         ends after it. A recording the test had open ends there too. The recording changes no figure.
 *         NO CHEATCODE THAT TOUCHES FORGE'S METERING in a test that prices a call, nor in its `setUp`: after
 *         `vm.pauseGasMetering` (also once it is resumed) or `vm.resetGasMetering`, forge drops the gas and the refund
 *         of every inner call that earned a refund larger than its gas, and the figures are wrong.
 *
 *         A GAS LIMIT. The gas a test gives a call (`call{gas: g}`) is what its execution may use: the engine charges
 *         the intrinsic gas beside it. The meter's `gasLimit` is a transaction's, the intrinsic gas inside it, as a
 *         sender sets it. The meter measures the intrinsic gas and takes it off.
 *         STATE GAS UNDER A LIMIT. On a chain with EIP-8037 the sender attaches state gas above 2^24, and every call
 *         receives that part whole. A default run of forge keeps no such reserve: it takes state gas out of the
 *         limit, of which each nested call keeps 1/64. A call that lands here under `TX_CAP` plus its state gas
 *         therefore lands on a chain too, and a chain may take a longer one. The two are the same for a list that
 *         creates no state, and close for a list the called contract itself walks. Each call AROUND the list keeps 1/64
 *         of the state gas back as well: behind several of them the length found is too short.
 *
 *         THE RULES are the engine's: write `hardfork = "amsterdam"` in foundry.toml, so that a figure is Glamsterdam's.
 *
 *         VERIFIED on forge 1.10.1 with solc 0.8.28, on Glamsterdam's rules (`amsterdam`) and on those before (`osaka`):
 *           - a transfer of the coin to an account with no code reads 21,000 on both;
 *           - the figures equal those of the same call sent without the meter and without a recording, and do not
 *             depend on what the test touched before (asserted by the example's gas suite);
 *           - on Glamsterdam's rules a call that creates a storage slot reports state gas beside its regular gas; on
 *             the rules before it `state` is always zero;
 *           - the engine never reports more than the gas the call was given: a call that lands with
 *             less than its intrinsic gas to spare reads too low (`Gauge.cut`).
 *         ONE CASE WHERE `paid` IS TOO HIGH, on both: a call with large calldata that also earns a refund. When the
 *         calldata floor binds only after the refund is taken off, the engine reports a refund of zero and the
 *         regular gas before it, and the sender would pay the floor, which is less.
 *
 *         NOT VERIFIED: that a mainnet client charges the same as this engine; any other version of forge (one that
 *         has no `lastFrameGas` reverts and names the unknown cheatcode); a sender that is itself a contract.
 */
library GasMeter {
    Vm private constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));
    VmEngine private constant engine = VmEngine(address(uint160(uint256(keccak256("hevm cheat code")))));

    /// @dev EIP-7825: the most regular gas one transaction may use, its intrinsic gas included.
    uint256 internal constant TX_CAP = 1 << 24;
    /// @dev Three quarters of it. A call that uses no more than this lands in a transaction that carries `TX_CAP`,
    ///      whatever its inner calls keep: each keeps 1/64 of the gas it holds, and (63/64)^18 is above 3/4, so up to
    ///      eighteen calls one inside the other are covered. A call that uses more may be under `TX_CAP` and still run
    ///      out of gas: send it with a limit (`measure` with `gasLimit`), or find its longest list (`longest`).
    uint256 internal constant SURE_FIT = TX_CAP / 4 * 3;
    /// @dev Stands for "no limit": the call is given all the gas the test has.
    uint256 private constant AMPLE = type(uint256).max;

    /// @notice One call, priced by the engine.
    struct Gauge {
        // Whether the call landed; a call that reverts is priced too
        bool ok;
        // Regular gas, the intrinsic gas included, before the refund
        uint256 regular;
        // State gas (EIP-8037); zero where the engine has none
        uint256 state;
        // The refund, capped
        uint256 refund;
        // regular + state - refund
        uint256 paid;
        // Whether the call spent all the gas it was given: `regular` is then the least it used, not what it used
        bool cut;
        // Whether the counts below were taken
        bool counted;
        // Accounts the transaction met cold, the sender and the target left out
        uint256 cold;
        // Slots that held a value and hold another one now
        uint256 changed;
        // Slots that held nothing and hold a value now
        uint256 created;
        // Slots that held a value and hold nothing now
        uint256 cleared;
        // The created slots
        StateDiff.Word[] fresh;
    }

    /// @notice One transaction to send.
    struct Sent {
        address sender;
        address target;
        uint256 value;
        bytes data;
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // MEASURING ONE CALL
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice Send `sender`'s call to `target` as a transaction of its own and read what it used and why.
    /// @dev    The state stays as the call left it.
    /// @param  sender The account that sends it, one with no code. The call sees it as `msg.sender` and as `tx.origin`.
    /// @param  target The contract called.
    /// @param  value The coin sent with it.
    /// @param  data The calldata.
    /// @return g The figures and the counts.
    /// @return answer What the call returned, or its revert data.
    function measure(address sender, address target, uint256 value, bytes memory data)
        internal
        returns (Gauge memory g, bytes memory answer)
    {
        _requireOwnFrame();
        Sent memory t = Sent(sender, target, value, data);
        vm.startStateDiffRecording();
        (g, answer) = _send(t, AMPLE);
        _count(g, t, vm.stopAndReturnStateDiff());
    }

    /// @notice The same call in a transaction whose gas limit is `gasLimit`, the intrinsic gas inside it.
    /// @dev    A limit under the intrinsic gas or under the calldata floor is a transaction no node accepts: nothing is
    ///         sent, the state is untouched, and every field of `g` is zero or false.
    ///         Read `g.ok` and `answer` here. Take the figures and the counts from the same call given ample gas: near its
    ///         limit a call reads too low (`g.cut`), and the counts are not taken here (`g.counted` is false).
    /// @param  sender The account that sends it, one with no code.
    /// @param  target The contract called.
    /// @param  value The coin sent with it.
    /// @param  data The calldata.
    /// @param  gasLimit The transaction's gas limit. State gas is taken out of it too.
    /// @return g Whether it landed, and its figures.
    /// @return answer What the call returned, or its revert data.
    function measure(address sender, address target, uint256 value, bytes memory data, uint256 gasLimit)
        internal
        returns (Gauge memory g, bytes memory answer)
    {
        _requireOwnFrame();
        (uint256 intrinsic, uint256 least) = _entry(value, data);
        if (gasLimit < intrinsic || gasLimit < least) return (g, answer);
        (g, answer) = _send(Sent(sender, target, value, data), gasLimit - intrinsic);
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE LONGEST LIST
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice The longest list one transaction can carry: sent with `TX_CAP` of regular gas, and the state gas it needs
    ///         beside it, the call lands with `most` items and does not land with one more.
    /// @dev    WHY NOT THE GAS USED. Every inner call leaves 1/64 of the gas with its caller. That part pays for
    ///         nothing, so a list can use less than `TX_CAP` and still run out of gas inside.
    ///         USE. Write an internal function of the test that returns the transaction for `n` items, and pass its
    ///         name: `GasMeter.longest(_batchOf, 1, 400)`. It is called again for each try. What it changes,
    ///         and what the calls change, is undone, so the state is the same before and after.
    ///         HOW IT SEARCHES. Two short lists say what one item adds, which gives a first guess. From there it steps
    ///         away in steps that double until it has a list that lands and one that does not, and halves the space
    ///         between them. So the call must land at every length under the edge.
    ///         A list of `lo` items must land and one of `hi` must not, or it reverts `MeterNoEdge`: an edge that is only
    ///         the size of the test's world is no answer.
    ///         ITS OWN GAS. All the transactions of one test come out of the gas forge gives that test (`gas_limit`,
    ///         2^30 unless you set it). A search that needs more reverts `MeterOutOfGas`: bring `lo` and `hi` closer, or
    ///         raise `gas_limit` in foundry.toml.
    /// @param  at The transaction for `n` items.
    /// @param  lo A length that lands.
    /// @param  hi A length that does not.
    /// @return most The longest length that lands.
    /// @return g The figures at that length, taken with ample gas. The counts are not taken.
    function longest(function(uint256) internal returns (Sent memory) at, uint256 lo, uint256 hi)
        internal
        returns (uint256 most, Gauge memory g)
    {
        _requireOwnFrame();
        bool lands;
        (lands, g) = _fits(at, lo);
        if (!lands) revert MeterNoEdge("the shortest list does not land in a full transaction");
        most = lo;
        uint256 first = g.regular;
        // The shortest list known not to land; one past `hi` while none is known
        uint256 over = hi + 1;
        // The second short list, a sixteenth of the way up; then the guess, and the steps away from it
        uint256 next = lo + (hi - lo + 15) / 16;
        uint256 step;
        bool halving;
        while (over - most > 1) {
            bool before = lands;
            Gauge memory tried;
            (lands, tried) = _fits(at, next);
            if (lands) (most, g) = (next, tried);
            else over = next;
            if (step == 0) {
                // What an item adds, from the two short lists
                bool grows = tried.regular > first;
                next = grows ? lo + (TX_CAP - first) * (next - lo) / (tried.regular - first) : hi;
            } else {
                halving = halving || (step > 1 && lands != before);
                next = halving ? (most + over) / 2 : lands ? most + step : over - _least(step, over);
            }
            step = step == 0 ? 1 : 2 * step;
            // Always between what lands and what does not
            if (next <= most) next = most + 1;
            if (next >= over) next = over - 1;
        }
        if (over == hi + 1) revert MeterNoEdge("the longest list lands too: give a longer one, in a larger world");
    }

    /// @dev Whether the transaction for `n` items lands with `TX_CAP` of regular gas and its state gas beside it, and its
    ///      figures with ample gas.
    function _fits(function(uint256) internal returns (Sent memory) at, uint256 n)
        private
        returns (bool lands, Gauge memory ample)
    {
        // Every length tried writes its calldata to memory, and memory grows dearer with its size: hand it back after
        uint256 free;
        assembly ("memory-safe") {
            free := mload(0x40)
        }
        uint256 start = vm.snapshotState();
        Sent memory t = at(n);
        (Gauge memory seen,) = _send(t, AMPLE);
        vm.revertToStateAndDelete(start);
        if (!seen.ok && seen.cut) {
            revert MeterOutOfGas("bring `lo` and `hi` closer, or raise `gas_limit` in foundry.toml");
        }
        if (!seen.ok) revert MeterNoEdge("the call does not land with all the gas of the test either");
        // A call that uses more than the most a transaction may use needs no second try
        if (seen.regular <= TX_CAP) {
            start = vm.snapshotState();
            t = at(n);
            (uint256 intrinsic, uint256 least) = _entry(t.value, t.data);
            uint256 limit = TX_CAP + seen.state;
            if (limit >= intrinsic && limit >= least) {
                (Gauge memory full,) = _send(t, limit - intrinsic);
                lands = full.ok;
            }
            vm.revertToStateAndDelete(start);
        }
        (ample.ok, ample.regular, ample.state) = (true, seen.regular, seen.state);
        (ample.refund, ample.paid) = (seen.refund, seen.paid);
        // Nothing written since is used again: what goes back was written before it
        assembly ("memory-safe") {
            mstore(0x40, free)
        }
    }

    /// @dev The smaller of the two.
    function _least(uint256 a, uint256 b) private pure returns (uint256) {
        return a < b ? a : b;
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE LINES A SCRIPT READS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice One figure as text a script can read, `GAS|<id>|<what>|<regular>|<state>|<refund>|<paid>`, and after it
    ///         `|<cold>|<changed>|<created>|<cleared>` when the counts were taken. Each created slot follows on a line of
    ///         its own, `+ <the contract's label or address> <slot>`.
    /// @param  id The test's id.
    /// @param  what What was priced, with no `|` in it.
    /// @param  g The figures.
    /// @return text The line, or lines.
    function line(string memory id, string memory what, Gauge memory g) internal view returns (string memory text) {
        if (g.cut) revert MeterFigureCut("price the call with `measure` and no gas limit");
        text = _and(_and("GAS", id), what);
        text = _and(_and(_and(_and(text, g.regular), g.state), g.refund), g.paid);
        if (!g.counted) return text;
        text = _and(_and(_and(_and(text, g.cold), g.changed), g.created), g.cleared);
        for (uint256 i; i < g.fresh.length; ++i) {
            text = string.concat(text, "\n+ ", StateDiff.name(g.fresh[i].account));
            text = string.concat(text, " ", vm.toString(g.fresh[i].slot));
        }
    }

    /// @notice What `longest` found, as one line a script can read: `GASCAP|<id>|<what>|<most>|<regular at that length>`.
    /// @param  id The test's id.
    /// @param  what What was priced, with no `|` in it.
    /// @param  most The longest length that lands.
    /// @param  g The figures at that length.
    /// @return text The line.
    function capLine(string memory id, string memory what, uint256 most, Gauge memory g)
        internal
        pure
        returns (string memory text)
    {
        text = _and(_and(_and(_and("GASCAP", id), what), most), g.regular);
    }

    /// @dev A line and one more field.
    function _and(string memory text, string memory field) private pure returns (string memory) {
        return string.concat(text, "|", field);
    }

    /// @dev A line and one more figure.
    function _and(string memory text, uint256 figure) private pure returns (string memory) {
        return _and(text, vm.toString(figure));
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE PARTS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev Refuse to price what would not be a transaction of its own.
    function _requireOwnFrame() private view {
        if (!engine.isIsolateMode()) {
            revert MeterNotIsolated("add `/// forge-config: default.isolate = true` above the test or its contract");
        }
        // The test function's own caller is the runner's sender, which has no code; under any call it is a contract.
        if (msg.sender.code.length != 0) {
            revert MeterNotTopLevel("call the meter from the test function itself, not through an external call");
        }
    }

    /// @dev Send the call given `gas_` for its execution, and read the engine's figures.
    function _send(Sent memory t, uint256 gas_) private returns (Gauge memory g, bytes memory answer) {
        // Both `msg.sender` and `tx.origin` are the sender, as in a transaction it sends itself
        vm.prank(t.sender, t.sender);
        if (gas_ == AMPLE) (g.ok, answer) = t.target.call{value: t.value}(t.data);
        else (g.ok, answer) = t.target.call{value: t.value, gas: gas_}(t.data);
        VmEngine.Gas memory used = engine.lastFrameGas();
        if (gas_ != AMPLE && used.gasLimit != gas_) {
            revert MeterOutOfGas("make fewer calls in one test, or raise `gas_limit` in foundry.toml");
        }
        g.cut = used.gasRemaining == 0;
        g.regular = used.gasTotalUsed;
        g.state = _positive(used.gasStateUsed);
        g.refund = _positive(used.gasRefunded);
        g.paid = g.regular + g.state - g.refund;
    }

    /// @dev The counts of one recorded call, and the slots it created.
    function _count(Gauge memory g, Sent memory t, VmSafe.AccountAccess[] memory diff) private view {
        g.counted = true;
        g.cold = StateDiff.coldAccounts(diff, t.sender, t.target);
        StateDiff.Word[] memory words = StateDiff.words(diff);
        for (uint256 i; i < words.length; ++i) {
            if (words[i].was == bytes32(0)) words[g.created++] = words[i];
            else if (words[i].became == bytes32(0)) ++g.cleared;
            else ++g.changed;
        }
        uint256 created = g.created;
        assembly ("memory-safe") {
            mstore(words, created)
        }
        g.fresh = words;
    }

    /// @dev What a transaction with this value and this calldata is charged before its first instruction, and the least
    ///      gas limit a node accepts for it. Both are measured, so that no price is written here.
    /// @param  value The coin it carries.
    /// @param  data Its calldata.
    /// @return intrinsic The intrinsic gas.
    /// @return least The intrinsic gas, or the calldata floor when the floor is higher.
    function _entry(uint256 value, bytes memory data) private returns (uint256 intrinsic, uint256 least) {
        uint256 id = vm.snapshotState();
        // One contract stops at once. The other first burns gas in a loop that does not look at the calldata, more than
        // the floor can add: PUSH4 rounds JUMPDEST PUSH1 1 SWAP1 SUB DUP1 PUSH1 5 JUMPI STOP
        address idle = address(uint160(uint256(keccak256("gas meter: idle"))));
        address busy = address(uint160(uint256(keccak256("gas meter: busy"))));
        address payer = address(uint160(uint256(keccak256("gas meter: payer"))));
        vm.etch(idle, hex"00");
        vm.deal(payer, 2 * value);
        // What the loop burns: the first round, and then each further one as much as the second
        uint256 rounds = 3 * data.length + 1;
        uint256 one = _burning(payer, busy, 0, "", 1);
        uint256 burnt = one - _regular(payer, idle, 0, "");
        burnt += (rounds - 1) * (_burning(payer, busy, 0, "", 2) - one);
        least = _regular(payer, idle, value, data);
        uint256 whole = _burning(payer, busy, value, data, rounds);
        // The loop's own gas is above the floor, so the floor is not what was read
        assert(whole > least);
        intrinsic = whole - burnt;
        vm.revertToStateAndDelete(id);
    }

    /// @dev The regular gas of one call to a contract that burns gas for `rounds` rounds.
    function _burning(address payer, address busy, uint256 value, bytes memory data, uint256 rounds)
        private
        returns (uint256 gas_)
    {
        vm.etch(busy, abi.encodePacked(hex"63", uint32(rounds), hex"5b600190038060055700"));
        gas_ = _regular(payer, busy, value, data);
    }

    /// @dev The regular gas of one call that must land.
    function _regular(address sender, address target, uint256 value, bytes memory data) private returns (uint256 gas_) {
        (Gauge memory g,) = _send(Sent(sender, target, value, data), AMPLE);
        assert(g.ok);
        gas_ = g.regular;
    }

    /// @dev The engine's signed figure, which is never negative for a whole transaction; it would revert if it were.
    function _positive(int64 figure) private pure returns (uint256 amount) {
        assert(figure >= 0);
        amount = uint256(int256(figure));
    }
}
