// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Vm, VmSafe} from "forge-std/Vm.sol";

/**
 * @title  StateDiff - What a Recorded Call Changed
 * @notice Reads the state diff forge records (`vm.startStateDiffRecording`, then `vm.stopAndReturnStateDiff`): which
 *         storage words ended different from how they began, whose balance of the coin moved, which accounts were
 *         created, and which accounts were met cold. {GasMeter} counts with it and {TouchList} judges with it.
 *
 * @dev    WHAT COUNTS. Only what stayed: a write inside a call that reverted is no change, and neither is a word that
 *         was written and put back, whatever the call did in between.
 *         WHAT THE RECORDING DOES NOT HOLD: transient storage, an account's nonce, the code an EIP-7702 delegation
 *         gives an account, and the test contract's own words when the test writes them itself.
 *         VERIFIED on forge 1.10.1: with linked libraries the recording opens with forge's own creation of them, at call
 *         depth 0. No call of a test has that depth, so everything at depth 0 is left out.
 */
library StateDiff {
    Vm private constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));
    /// @dev The mark of an account that is warm until the transaction ends.
    uint256 private constant WARM = type(uint256).max;
    /// @dev Where `console.log` calls go. No real transaction calls it.
    address private constant CONSOLE = 0x000000000000000000636F6e736F6c652e6c6f67;

    /// @notice One storage word, and its value before the recording and after it.
    struct Word {
        address account;
        bytes32 slot;
        bytes32 was;
        bytes32 became;
    }

    /// @notice One account whose balance of the coin moved, and by how much.
    struct Coin {
        address account;
        int256 change;
    }

    /// @dev What {coldAccounts} knows while it walks a recording. In memory, so that a build through the compiler's
    ///      intermediate representation (`via_ir`) does not run out of stack.
    struct Met {
        address sender;
        address target;
        // The accounts met so far, in a table
        address[] who;
        // Of each: `WARM` when it is warm for good, or the call that reverted in which it was met
        uint256[] how;
        // Of the frame open at each depth: the outermost call that reverts around it, zero when it stays
        uint256[] undone;
    }

    /// @notice The storage words that ended different, in the order they were first written.
    /// @param  diff The recording.
    /// @return out The words.
    function words(VmSafe.AccountAccess[] memory diff) internal pure returns (Word[] memory out) {
        uint256 writes;
        for (uint256 i; i < diff.length; ++i) writes += diff[i].storageAccesses.length;
        out = new Word[](writes);
        // A table of positions in `out`, at most half full: a call that serves a long list writes thousands of words
        uint256[] memory table = new uint256[](_tableSize(writes));
        uint256 n;
        for (uint256 i; i < diff.length; ++i) {
            if (diff[i].depth == 0) continue;
            VmSafe.StorageAccess[] memory accesses = diff[i].storageAccesses;
            for (uint256 j; j < accesses.length; ++j) {
                if (accesses[j].isWrite && !accesses[j].reverted) n = _write(out, table, n, accesses[j]);
            }
        }
        // Keep the ones whose last value is not their first
        uint256 kept;
        for (uint256 i; i < n; ++i) if (out[i].was != out[i].became) out[kept++] = out[i];
        assembly ("memory-safe") {
            mstore(out, kept)
        }
    }

    /// @notice The accounts whose balance of the coin ended different, by the coin that calls carried.
    /// @param  diff The recording.
    /// @return out The accounts, in the order the coin reached them.
    function coins(VmSafe.AccountAccess[] memory diff) internal pure returns (Coin[] memory out) {
        out = new Coin[](2 * diff.length);
        uint256 n;
        for (uint256 i; i < diff.length; ++i) {
            VmSafe.AccountAccess memory x = diff[i];
            // A delegated call names a value and moves none
            bool moves = x.kind == VmSafe.AccountAccessKind.Call || x.kind == VmSafe.AccountAccessKind.Create
                || x.kind == VmSafe.AccountAccessKind.SelfDestruct;
            if (!moves || x.depth == 0 || x.reverted || x.value == 0 || x.account == x.accessor) continue;
            n = _move(out, n, x.accessor, -int256(x.value));
            n = _move(out, n, x.account, int256(x.value));
        }
        uint256 kept;
        for (uint256 i; i < n; ++i) if (out[i].change != 0) out[kept++] = out[i];
        assembly ("memory-safe") {
            mstore(out, kept)
        }
    }

    /// @notice The accounts the recorded calls created and that stayed.
    /// @param  diff The recording.
    /// @return out The accounts, in the order they were created.
    function created(VmSafe.AccountAccess[] memory diff) internal pure returns (address[] memory out) {
        out = new address[](diff.length);
        uint256 n;
        for (uint256 i; i < diff.length; ++i) {
            VmSafe.AccountAccess memory x = diff[i];
            if (x.kind == VmSafe.AccountAccessKind.Create && x.depth != 0 && !x.reverted) out[n++] = x.account;
        }
        assembly ("memory-safe") {
            mstore(out, n)
        }
    }

    /// @notice How many accounts one recorded transaction met cold: each one costs its caller the cold price.
    /// @dev    Warm from the start, so not counted: the sender, the target, the block's builder (EIP-3651) and the
    ///         precompiles. Warm from its creation: an account the transaction creates. An account first met inside a
    ///         call that reverted is cold again afterwards, and counts again. A call that reverts inside another one
    ///         that reverts is not told apart from it: the recording marks both the same.
    /// @param  diff The recording of ONE call made by the test.
    /// @param  sender The account that sent it.
    /// @param  target The contract called.
    /// @return n How many.
    function coldAccounts(VmSafe.AccountAccess[] memory diff, address sender, address target)
        internal
        view
        returns (uint256 n)
    {
        Met memory met;
        (met.sender, met.target) = (sender, target);
        met.who = new address[](_tableSize(diff.length));
        met.how = new uint256[](met.who.length);
        met.undone = new uint256[](_deepest(diff) + 2);
        for (uint256 i; i < diff.length; ++i) if (_meetsCold(met, diff[i], i + 1)) ++n;
    }

    /// @notice An account as a reader knows it: the label the test gave it, or its address.
    /// @param  account The account.
    /// @return text Its label or its address.
    function name(address account) internal view returns (string memory text) {
        text = vm.getLabel(account);
        // Of an account without a label forge says `unlabeled:<address>`
        if (bytes10(bytes(text)) == "unlabeled:") text = vm.toString(account);
    }

    /// @dev One access of the walk, the `nth`. Returns whether the transaction pays the cold price for it.
    function _meetsCold(Met memory met, VmSafe.AccountAccess memory x, uint256 nth) private view returns (bool cold) {
        if (x.depth == 0 || x.kind == VmSafe.AccountAccessKind.Resume) return false;
        // The access belongs to the frame that made it: when only the called code reverts, the account stays warm
        uint256 lost = met.undone[x.depth - 1];
        if (_opensFrame(x.kind)) met.undone[x.depth] = lost != 0 ? lost : x.reverted ? nth : 0;
        if (x.account == met.sender || x.account == met.target || x.account == block.coinbase) return false;
        if (_neverCold(x.account)) return false;
        uint256 at = _find(met.who, x.account);
        if (met.how[at] == WARM || (lost != 0 && met.how[at] == lost)) return false;
        (met.who[at], met.how[at]) = (x.account, lost != 0 ? lost : WARM);
        // An account the transaction creates is warm from then on, and its creation has a price of its own
        cold = x.kind != VmSafe.AccountAccessKind.Create;
    }

    /// @dev One write that stayed, into the list of words. Returns how many words the list holds now.
    function _write(Word[] memory out, uint256[] memory table, uint256 n, VmSafe.StorageAccess memory x)
        private
        pure
        returns (uint256)
    {
        uint256 mask = table.length - 1;
        uint256 at = uint256(keccak256(abi.encode(x.account, x.slot))) & mask;
        while (table[at] != 0) {
            Word memory known = out[table[at] - 1];
            if (known.account == x.account && known.slot == x.slot) {
                known.became = x.newValue;
                return n;
            }
            at = (at + 1) & mask;
        }
        out[n] = Word(x.account, x.slot, x.previousValue, x.newValue);
        table[at] = n + 1;
        return n + 1;
    }

    /// @dev One movement of the coin, into the list of accounts. Returns how many accounts the list holds now.
    function _move(Coin[] memory out, uint256 n, address account, int256 change) private pure returns (uint256) {
        for (uint256 i; i < n; ++i) {
            if (out[i].account == account) {
                out[i].change += change;
                return n;
            }
        }
        out[n] = Coin(account, change);
        return n + 1;
    }

    /// @dev Where `account` stands in a table of accounts, or the empty place it would take.
    function _find(address[] memory table, address account) private pure returns (uint256 at) {
        uint256 mask = table.length - 1;
        at = uint256(keccak256(abi.encode(account))) & mask;
        while (table[at] != address(0) && table[at] != account) at = (at + 1) & mask;
    }

    /// @dev A power of two, at least twice `entries`.
    function _tableSize(uint256 entries) private pure returns (uint256 size) {
        size = 4;
        while (size < 2 * entries) size *= 2;
    }

    /// @dev The largest call depth of a recording.
    function _deepest(VmSafe.AccountAccess[] memory diff) private pure returns (uint256 depth) {
        for (uint256 i; i < diff.length; ++i) if (diff[i].depth > depth) depth = diff[i].depth;
    }

    /// @dev Whether an access of this kind runs code of its own, in a frame of its own.
    function _opensFrame(VmSafe.AccountAccessKind kind) private pure returns (bool) {
        return kind == VmSafe.AccountAccessKind.Call || kind == VmSafe.AccountAccessKind.DelegateCall
            || kind == VmSafe.AccountAccessKind.CallCode || kind == VmSafe.AccountAccessKind.StaticCall
            || kind == VmSafe.AccountAccessKind.Create;
    }

    /// @dev The precompiles (0x01 to 0x11, and 0x100), the cheatcodes and the console.
    function _neverCold(address account) private pure returns (bool) {
        uint160 a = uint160(account);
        return (a != 0 && a <= 0x11) || a == 0x100 || account == address(vm) || account == CONSOLE;
    }
}
