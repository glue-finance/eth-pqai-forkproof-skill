// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Vm} from "forge-std/Vm.sol";
import {StateDiff} from "./StateDiff.sol";

/// @notice A storage word changed that the test did not declare.
/// @param  account The contract whose word it is.
/// @param  slot The word.
/// @param  was Its value before.
/// @param  became Its value after.
/// @param  more How many other changes were not declared either; each is printed as a line of the log.
error UndeclaredWord(address account, bytes32 slot, bytes32 was, bytes32 became, uint256 more);
/// @notice An account's balance of the coin moved and the test did not declare it.
/// @param  account The account.
/// @param  change By how much.
/// @param  more How many other changes were not declared either.
error UndeclaredCoin(address account, int256 change, uint256 more);
/// @notice An account was created and the test did not declare it.
/// @param  account The account.
/// @param  more How many other changes were not declared either.
error UndeclaredAccount(address account, uint256 more);
/// @notice The view named to `behind` reads no word of that contract, or it reverted: there is nothing to declare.
/// @param  account The contract.
/// @param  data The view's calldata.
error NoWordBehind(address account, bytes data);

/**
 * @title  TouchList - What a Call May Change, and Nothing Else
 * @notice A test declares the storage words and the accounts a call may change, runs the call, and is red on every
 *         other change. A balance check sees the accounts somebody thought of. This sees the record of a bystander, a
 *         total, a setting, and a write into a contract nobody was looking at, also when no balance has moved yet.
 *
 * @dev    USE, with `using TouchList for TouchList.List;` in the suite:
 *
 *             TouchList.List memory may;
 *             may.behind(address(vault), abi.encodeCall(vault.sharesOf, (alice)));
 *             may.behind(address(vault), abi.encodeCall(vault.totalShares, ()));
 *             may.whole(address(token));
 *             TouchList.start();
 *             vm.prank(alice);
 *             vault.deposit(ONE, alice);
 *             may.stop();
 *
 *         Declare before `start`: `behind` makes a call of its own. Everything the test calls between `start` and `stop`
 *         is judged, the calls that only read included.
 *         A WORD IS THE UNIT. When the compiler packs several fields into one word, declaring one of them declares its
 *         neighbours: assert those beside the list.
 *         KEEP IT TIGHT. `stop` returns how many declared words did not change. A list that names more than the call
 *         changes lets a wrong write through, so a test asserts that this count is zero, or says why it is not.
 *         WHAT IT CANNOT SEE is what the recording does not hold ({StateDiff}): transient storage, nonces, and words the
 *         test contract writes itself. {GasMeter} opens a recording of its own: do not measure between `start` and
 *         `stop`.
 */
library TouchList {
    Vm private constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));

    /// @dev forge prints it from -vv, like the event of its own test base.
    event log_string(string text);

    /// @notice What a call may change.
    struct List {
        // Words, each with the contract it is in
        address[] at;
        bytes32[] slots;
        // Contracts whose every word may change, and accounts that may be created
        address[] all;
        // Accounts whose balance of the coin may move
        address[] payers;
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // DECLARING
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice One storage word may change.
    /// @param  may The list.
    /// @param  account The contract the word is in.
    /// @param  slot The word.
    function word(List memory may, address account, bytes32 slot) internal pure {
        uint256 n = may.at.length;
        (address[] memory at, bytes32[] memory slots) = (new address[](n + 1), new bytes32[](n + 1));
        for (uint256 i; i < n; ++i) (at[i], slots[i]) = (may.at[i], may.slots[i]);
        (at[n], slots[n]) = (account, slot);
        (may.at, may.slots) = (at, slots);
    }

    /// @notice The words a view reads may change: name a getter instead of working out its slot.
    /// @dev    Every word of `account` that the view reads is declared, so name a view that reads one record. Words the
    ///         view reads in other contracts are not declared.
    /// @param  may The list.
    /// @param  account The contract the view is on.
    /// @param  data The view's calldata, `abi.encodeCall(vault.sharesOf, (alice))`.
    function behind(List memory may, address account, bytes memory data) internal {
        vm.record();
        (bool ok,) = account.staticcall(data);
        (bytes32[] memory slots,) = vm.accesses(account);
        if (!ok || slots.length == 0) revert NoWordBehind(account, data);
        for (uint256 i; i < slots.length; ++i) if (!_declared(may, account, slots[i])) word(may, account, slots[i]);
    }

    /// @notice Every word of a contract may change, and it may be created. For a contract the test is not about: a token
    ///         of the kit, a pool of somebody else's protocol.
    /// @param  may The list.
    /// @param  account The contract.
    function whole(List memory may, address account) internal pure {
        may.all = _with(may.all, account);
    }

    /// @notice An account's balance of the coin may move. Whoever pays and whoever is paid are declared each.
    /// @param  may The list.
    /// @param  account The account.
    function coin(List memory may, address account) internal pure {
        may.payers = _with(may.payers, account);
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // JUDGING
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice Begin to record. The call under test comes next.
    function start() internal {
        vm.startStateDiffRecording();
    }

    /// @notice End the recording and revert on the first change that is not on the list, after printing every one.
    /// @param  may The list.
    /// @return changed How many words changed, all of them declared. Zero means that the test looked at nothing.
    /// @return idle How many of the words declared one by one did not change.
    function stop(List memory may) internal returns (uint256 changed, uint256 idle) {
        Vm.AccountAccess[] memory diff = vm.stopAndReturnStateDiff();
        StateDiff.Word[] memory words = StateDiff.words(diff);
        StateDiff.Coin[] memory coins = StateDiff.coins(diff);
        address[] memory made = StateDiff.created(diff);
        // The first change of each kind that is not on the list, counted from one
        uint256[3] memory first;
        uint256 bad;
        for (uint256 i; i < words.length; ++i) {
            if (_declared(may, words[i].account, words[i].slot)) continue;
            if (first[0] == 0) first[0] = i + 1;
            ++bad;
            emit log_string(_say(words[i]));
        }
        for (uint256 i; i < coins.length; ++i) {
            if (_has(may.payers, coins[i].account)) continue;
            if (first[1] == 0) first[1] = i + 1;
            ++bad;
            emit log_string(string.concat(
                    "NOT DECLARED  the coin of ", StateDiff.name(coins[i].account), ": ", vm.toString(coins[i].change)
                ));
        }
        for (uint256 i; i < made.length; ++i) {
            if (_has(may.all, made[i])) continue;
            if (first[2] == 0) first[2] = i + 1;
            ++bad;
            emit log_string(string.concat("NOT DECLARED  the creation of ", StateDiff.name(made[i])));
        }
        if (first[0] != 0) {
            StateDiff.Word memory w = words[first[0] - 1];
            revert UndeclaredWord(w.account, w.slot, w.was, w.became, bad - 1);
        }
        if (first[1] != 0) revert UndeclaredCoin(coins[first[1] - 1].account, coins[first[1] - 1].change, bad - 1);
        if (first[2] != 0) revert UndeclaredAccount(made[first[2] - 1], bad - 1);
        changed = words.length;
        idle = _idle(may, words);
    }

    /// @dev How many of the declared words are not among the changed ones.
    function _idle(List memory may, StateDiff.Word[] memory words) private pure returns (uint256 idle) {
        for (uint256 i; i < may.at.length; ++i) {
            bool found;
            for (uint256 j; j < words.length && !found; ++j) {
                found = words[j].account == may.at[i] && words[j].slot == may.slots[i];
            }
            if (!found) ++idle;
        }
    }

    /// @dev Whether a word may change.
    function _declared(List memory may, address account, bytes32 slot) private pure returns (bool) {
        for (uint256 i; i < may.at.length; ++i) if (may.at[i] == account && may.slots[i] == slot) return true;
        return _has(may.all, account);
    }

    /// @dev Whether a list holds an account.
    function _has(address[] memory list, address account) private pure returns (bool) {
        for (uint256 i; i < list.length; ++i) if (list[i] == account) return true;
        return false;
    }

    /// @dev A copy of a list with one account more.
    function _with(address[] memory list, address account) private pure returns (address[] memory out) {
        out = new address[](list.length + 1);
        for (uint256 i; i < list.length; ++i) out[i] = list[i];
        out[list.length] = account;
    }

    /// @dev One undeclared word as a line of the log.
    function _say(StateDiff.Word memory w) private view returns (string memory text) {
        text = string.concat("NOT DECLARED  ", StateDiff.name(w.account), " slot ", vm.toString(w.slot));
        text = string.concat(text, ": ", vm.toString(w.was), " -> ", vm.toString(w.became));
    }
}
