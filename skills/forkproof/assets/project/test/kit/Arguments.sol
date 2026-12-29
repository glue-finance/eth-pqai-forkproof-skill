// SPDX-License-Identifier: MIT
pragma solidity >=0.8.1 <0.10.0;

import {Compiled, CompiledCheats} from "./Compiled.sol";

/// @dev The cheatcodes this file uses besides the ones of `Compiled.sol`.
interface ArgumentsCheats {
    struct Log {
        bytes32[] topics;
        bytes data;
        address emitter;
    }

    function recordLogs() external;
    function getRecordedLogs() external returns (Log[] memory);
    function envOr(string calldata name, bool otherwise) external view returns (bool);
}

/// @dev What a call is made of, read from the function's signature: the types of its arguments, and the words each takes.
library ArgumentsWords {
    /// @notice The types between the outer brackets of a signature, or of a struct, one for each argument.
    function kinds(string memory signature) internal pure returns (string[] memory out) {
        bytes memory all = bytes(signature);
        uint256 from;
        while (all[from] != "(") ++from;
        out = new string[](all.length);
        uint256 n;
        uint256 depth;
        uint256 start = from + 1;
        for (uint256 i = start; i < all.length; ++i) {
            if (depth == 0 && (all[i] == "," || all[i] == ")")) {
                if (i > start) out[n++] = cut(all, start, i);
                start = i + 1;
                if (all[i] == ")") break;
            } else if (all[i] == "(") {
                ++depth;
            } else if (all[i] == ")") {
                --depth;
            }
        }
        assembly {
            mstore(out, n)
        }
    }

    /// @notice How many words an argument of this type takes in the first part of a call, and whether its length can change:
    ///         such a one takes one word there, which says where its bytes begin.
    function size(string memory kind) internal pure returns (uint256 words, bool grows) {
        bytes memory all = bytes(kind);
        uint256 last = all.length - 1;
        if (all[last] == "]") {
            uint256 open = last;
            while (all[open] != "[") --open;
            if (open + 1 == last) return (1, true);
            (words, grows) = size(cut(all, 0, open));
            if (grows) return (1, true);
            uint256 count;
            for (uint256 i = open + 1; i < last; ++i) count = 10 * count + uint8(all[i]) - 48;
            return (words * count, false);
        }
        if (all[0] == "(") {
            string[] memory inner = kinds(kind);
            for (uint256 i; i < inner.length; ++i) {
                (uint256 more, bool any) = size(inner[i]);
                if (any) return (1, true);
                words += more;
            }
            return (words, false);
        }
        bytes32 name = keccak256(all);
        return (1, name == keccak256("bytes") || name == keccak256("string"));
    }

    /// @notice The first word of an argument in the first part of a call.
    function place(string[] memory types, uint256 which) internal pure returns (uint256 first) {
        for (uint256 i; i < which; ++i) {
            (uint256 words,) = size(types[i]);
            first += words;
        }
    }

    function cut(bytes memory all, uint256 from, uint256 to) internal pure returns (string memory) {
        bytes memory out = new bytes(to - from);
        for (uint256 i; i < out.length; ++i) out[i] = all[from + i];
        return string(out);
    }

    /// @notice Whether two types are the same.
    function same(string memory a, string memory b) internal pure returns (bool) {
        return keccak256(bytes(a)) == keccak256(bytes(b));
    }

    /// @notice The word of a call's arguments with this place.
    function word(bytes memory data, uint256 which) internal pure returns (uint256 out) {
        assembly {
            out := mload(add(add(data, 0x24), mul(which, 0x20)))
        }
    }

    function put(bytes memory data, uint256 which, uint256 what) internal pure {
        assembly {
            mstore(add(add(data, 0x24), mul(which, 0x20)), what)
        }
    }
}

/// @dev What the trials say, as numbers that can stand together. For an exchange: the two are equal, it is refused, it leaves the same, it
///      lands and leaves something else, it took all its gas. For a number: its ends are the ones the file says, they are other
///      ones, it is accepted here and there.
library ArgumentsSay {
    uint256 internal constant EQUAL = 1;
    uint256 internal constant REFUSED = 2;
    uint256 internal constant NOTHING = 4;
    uint256 internal constant LANDS = 8;
    uint256 internal constant GAS = 16;
    uint256 internal constant HELD = 1;
    uint256 internal constant FOUND = 2;
    uint256 internal constant SCATTERED = 4;
}

/// @dev One number a caller writes into a setting: where it stands in the call, the ends of its type, and the ends the
///      generated file says. Numbers with a sign are moved by 2^255, so that all are compared in one order.
struct ArgumentsEnd {
    uint256 place;
    uint256 first;
    uint256 last;
    uint256 low;
    uint256 high;
    bool sign;
    bool known;
    uint256 state;
}

/// @dev What the trials write down, and what is asked of them. A contract of its own, so that the app's storage is not used.
contract ArgumentsDesk {
    bool private _held;
    string[] private _signatures;
    ArgumentsEnd[][] private _ends;
    mapping(uint256 => mapping(bytes4 => uint256)) private _watched;
    mapping(uint256 => mapping(uint256 => uint256)) private _pairs;

    function watch(uint256 contract_, string calldata signature, ArgumentsEnd[] calldata ends) external {
        _signatures.push(signature);
        _watched[contract_][bytes4(keccak256(bytes(signature)))] = _signatures.length;
        _ends.push();
        for (uint256 i; i < ends.length; ++i) _ends[_ends.length - 1].push(ends[i]);
    }

    /// @notice The function that this contract is watched for, counted from one, and zero for any other and during a trial.
    function wants(uint256 contract_, bytes4 selector) external view returns (uint256) {
        return _held ? 0 : _watched[contract_][selector];
    }

    function hold(bool yes) external {
        _held = yes;
    }

    function asked(uint256 which) external view returns (string memory signature, ArgumentsEnd[] memory ends) {
        return (_signatures[which], _ends[which]);
    }

    function tell(uint256 which, uint256 pair, uint256 what) external {
        _pairs[which][pair] |= what;
    }

    function tellEnd(uint256 which, uint256 end, uint256 state, uint256 low, uint256 high) external {
        ArgumentsEnd storage e = _ends[which][end];
        (e.state, e.low, e.high) = (state, low, high);
    }

    function cameOut(uint256 which, uint256 pair) external view returns (uint256) {
        return _pairs[which][pair];
    }
}

/// @dev Stands where a contract of the app stood in a suite of the project, and hands every call to that contract's code, which
///      now lies at another address and runs here as before: same address, same storage, same caller, same coin. A call of a
///      function that is watched is tried in other forms first, and nothing of a trial stays.
contract ArgumentsStand {
    CompiledCheats private constant CHEATS = CompiledCheats(0x7109709ECfa91a80626fF3989D68f67F5b1DD12D);
    address private immutable CODE;
    address private immutable TRIAL;
    ArgumentsDesk private immutable DESK;
    uint256 private immutable CONTRACT;

    constructor(address code, address trial, ArgumentsDesk desk, uint256 contract_) {
        (CODE, TRIAL, DESK, CONTRACT) = (code, trial, desk, contract_);
    }

    receive() external payable {
        _hand();
    }

    fallback() external payable {
        if (msg.data.length > 3) {
            uint256 which = DESK.wants(CONTRACT, msg.sig);
            // In a call that may not write, the trials stop at once, and the call is handed on untried
            if (which != 0) {
                (bool done,) = TRIAL.delegatecall(abi.encodeWithSelector(ArgumentsTrial.argumentsTrials.selector, DESK, CODE, which - 1, msg.data));
                done;
                // The gas of the trials is given back, so that the call itself has what it would have had
                CHEATS.resetGasMetering();
            }
        }
        _hand();
    }

    function _hand() private {
        address code = CODE;
        assembly {
            calldatacopy(0, 0, calldatasize())
            let ok := delegatecall(gas(), code, 0, calldatasize(), 0, 0)
            returndatacopy(0, 0, returndatasize())
            if iszero(ok) { revert(0, returndatasize()) }
            return(0, returndatasize())
        }
    }
}

/// @dev The trials of one call. Its code runs in the place of the contract that is called, and it keeps nothing there.
contract ArgumentsTrial {
    error TooLittleGasIsLeftForATrial();

    CompiledCheats private constant CHEATS = CompiledCheats(0x7109709ECfa91a80626fF3989D68f67F5b1DD12D);
    address private immutable SELF = address(this);

    struct Trial {
        ArgumentsDesk desk;
        address code;
        uint256 which;
        uint256 gas_;
        bytes32 left;
        bool burnt;
    }

    /// @notice Make the call as it is. When it lands, make it again with each two arguments of one type exchanged, and with
    ///         each number at the ends the file names and one past them. Every one of these calls is undone.
    function argumentsTrials(ArgumentsDesk desk, address code, uint256 which, bytes calldata data) external payable {
        desk.hold(true);
        Trial memory t;
        (t.desk, t.code, t.which) = (desk, code, which);
        (bool ok,, uint256 used, bytes32 left) = _once(t, data, true);
        if (ok) {
            // A form that is refused by an old `assert`, or that never ends, takes all the gas it is given
            (t.gas_, t.left) = (10 * used + 1_000_000, left);
            (string memory signature, ArgumentsEnd[] memory ends) = desk.asked(which);
            string[] memory kinds = ArgumentsWords.kinds(signature);
            if (data.length >= 4 + 32 * ArgumentsWords.place(kinds, kinds.length)) {
                _exchangeAll(t, data, kinds);
                for (uint256 i; i < ends.length; ++i) if (ends[i].state == 0) _tryEnds(t, data, ends[i], i);
            }
        }
        desk.hold(false);
    }

    /// @dev One call, undone. It always reverts, with whether the call landed, whether it took all the gas it was given, the gas
    ///      it used, and one word that stands for all it left: what it stored, paid, logged and answered.
    function argumentsOnce(address code, bytes calldata data, uint256 gas_, bool look) external payable {
        if (look) {
            ArgumentsCheats(address(CHEATS)).recordLogs();
            CHEATS.startStateDiffRecording();
        }
        uint256 before = gasleft();
        (bool ok, bytes memory back) = gas_ == 0 ? code.delegatecall(data) : code.delegatecall{gas: gas_}(data);
        uint256 used = before - gasleft();
        bytes32 left;
        if (look) left = keccak256(abi.encode(_changes(CHEATS.stopAndReturnStateDiff()), ArgumentsCheats(address(CHEATS)).getRecordedLogs(), back));
        bytes memory out = abi.encode(ok, !ok && gas_ != 0 && used >= gas_ - gas_ / 32, used, left);
        assembly {
            revert(add(out, 0x20), mload(out))
        }
    }

    function _once(Trial memory t, bytes memory data, bool look) private returns (bool ok, bool burnt, uint256 used, bytes32 left) {
        CHEATS.resetGasMetering();
        if (t.gas_ != 0 && gasleft() <= 2 * t.gas_ + 1_000_000) revert TooLittleGasIsLeftForATrial();
        (, bytes memory back) = SELF.delegatecall(abi.encodeWithSelector(this.argumentsOnce.selector, t.code, data, t.gas_, look));
        return abi.decode(back, (bool, bool, uint256, bytes32));
    }

    // ── two arguments exchanged ──
    function _exchangeAll(Trial memory t, bytes memory data, string[] memory kinds) private {
        uint256 pair;
        for (uint256 i; i < kinds.length; ++i) {
            for (uint256 j = i + 1; j < kinds.length; ++j) {
                if (ArgumentsWords.same(kinds[i], kinds[j])) t.desk.tell(t.which, pair++, _exchange(t, data, kinds, i, j));
            }
        }
    }

    function _exchange(Trial memory t, bytes memory data, string[] memory kinds, uint256 i, uint256 j) private returns (uint256) {
        (uint256 words, bool grows) = ArgumentsWords.size(kinds[i]);
        (uint256 a, uint256 b) = (ArgumentsWords.place(kinds, i), ArgumentsWords.place(kinds, j));
        if (grows ? _bytesOf(data, kinds, a) == _bytesOf(data, kinds, b) : _hash(data, a, words) == _hash(data, b, words)) return ArgumentsSay.EQUAL;
        _swap(data, a, b, words);
        (bool ok, bool burnt,, bytes32 left) = _once(t, data, true);
        _swap(data, a, b, words);
        if (burnt) return ArgumentsSay.GAS;
        if (!ok) return ArgumentsSay.REFUSED;
        return left == t.left ? ArgumentsSay.NOTHING : ArgumentsSay.LANDS;
    }

    function _swap(bytes memory data, uint256 a, uint256 b, uint256 words) private pure {
        for (uint256 k; k < words; ++k) {
            uint256 kept = ArgumentsWords.word(data, a + k);
            ArgumentsWords.put(data, a + k, ArgumentsWords.word(data, b + k));
            ArgumentsWords.put(data, b + k, kept);
        }
    }

    function _hash(bytes memory data, uint256 from, uint256 words) private pure returns (bytes32 out) {
        assembly {
            out := keccak256(add(add(data, 0x24), mul(from, 0x20)), mul(words, 0x20))
        }
    }

    /// @dev The bytes of an argument whose length can change, from where its word points to where the next one's begin.
    function _bytesOf(bytes memory data, string[] memory kinds, uint256 place) private pure returns (bytes32 out) {
        uint256 from = ArgumentsWords.word(data, place);
        uint256 end = data.length - 4;
        if (from > end) return bytes32(from);
        uint256 word;
        for (uint256 i; i < kinds.length; ++i) {
            (uint256 words, bool grows) = ArgumentsWords.size(kinds[i]);
            uint256 other = grows ? ArgumentsWords.word(data, word) : 0;
            if (other > from && other < end) end = other;
            word += words;
        }
        assembly {
            out := keccak256(add(add(data, 0x24), from), sub(end, from))
        }
    }

    // ── both ends of a number ──
    function _tryEnds(Trial memory t, bytes memory data, ArgumentsEnd memory e, uint256 which) private {
        t.burnt = false;
        uint256 was = _order(ArgumentsWords.word(data, e.place), e.sign);
        uint256 state;
        if (e.known && _endsAre(t, data, e)) {
            state = ArgumentsSay.HELD;
        } else {
            t.burnt = false;
            _search(t, data, e, was);
            state = _scattered(t, data, e, was) ? ArgumentsSay.SCATTERED : ArgumentsSay.FOUND;
        }
        ArgumentsWords.put(data, e.place, _order(was, e.sign));
        t.desk.tellEnd(t.which, which, t.burnt ? ArgumentsSay.GAS : state, e.low, e.high);
    }

    /// @dev Both ends are accepted, and one past each is refused, the first number that the type cannot hold included.
    function _endsAre(Trial memory t, bytes memory data, ArgumentsEnd memory e) private returns (bool) {
        return _takes(t, data, e, e.low) && _takes(t, data, e, e.high) && (e.low == 0 || !_takes(t, data, e, e.low - 1)) && (e.high == type(uint256).max || !_takes(t, data, e, e.high + 1));
    }

    /// @dev Walk from the number of the call, which is accepted, to the next one that is not, on each side, by halves.
    function _search(Trial memory t, bytes memory data, ArgumentsEnd memory e, uint256 was) private {
        (e.low, e.high) = (e.first, e.last);
        if (!_takes(t, data, e, e.first)) {
            uint256 no = e.first;
            for (e.low = was; e.low - no > 1 && !t.burnt;) {
                uint256 half = no + (e.low - no) / 2;
                if (_takes(t, data, e, half)) e.low = half;
                else no = half;
            }
        }
        if (!_takes(t, data, e, e.last)) {
            uint256 no = e.last;
            for (e.high = was; no - e.high > 1 && !t.burnt;) {
                uint256 half = e.high + (no - e.high) / 2;
                if (_takes(t, data, e, half)) e.high = half;
                else no = half;
            }
        }
    }

    /// @dev Whether a number past one of the ends that were found is accepted all the same: the accepted numbers are then not
    ///      one row from end to end (only every tenth, say), and "the highest" was not found. Looked for one, two, four, ...
    ///      steps past each end, and at some multiples of the number of the call.
    function _scattered(Trial memory t, bytes memory data, ArgumentsEnd memory e, uint256 was) private returns (bool) {
        uint256 zero = e.sign ? 1 << 255 : 0;
        uint256 much = was > zero ? was - zero : zero - was;
        for (uint256 k; k < 266 && !t.burnt; ++k) {
            uint256 step = k < 256 ? 1 << k : much * (k - 255) / (much >> 250 == 0 ? 1 : 16);
            if (step == 0) continue;
            if (step <= e.last - e.high && _takes(t, data, e, e.high + step)) return true;
            if (step <= e.low - e.first && _takes(t, data, e, e.low - step)) return true;
        }
        return false;
    }

    function _takes(Trial memory t, bytes memory data, ArgumentsEnd memory e, uint256 number) private returns (bool ok) {
        bool burnt;
        ArgumentsWords.put(data, e.place, _order(number, e.sign));
        (ok, burnt,,) = _once(t, data, false);
        if (burnt) t.burnt = true;
    }

    /// @dev A number as it is compared from a word of a call, and back.
    function _order(uint256 word, bool sign) private pure returns (uint256) {
        return sign ? word ^ (1 << 255) : word;
    }

    // ── what a call left ──
    /// @dev One number for what a recording changed: each place of storage that ends with another value than it began with, each
    ///      payment in the coin, each account that was created. The order in which they came does not count.
    function _changes(CompiledCheats.Step[] memory steps) private pure returns (uint256 sum) {
        uint256 n;
        for (uint256 i; i < steps.length; ++i) n += steps[i].words.length;
        CompiledCheats.Word[] memory last = new CompiledCheats.Word[](n);
        n = 0;
        unchecked {
            for (uint256 i; i < steps.length; ++i) {
                CompiledCheats.Step memory s = steps[i];
                if (!s.reverted && s.value != 0 && (s.kind == 0 || s.kind == 4)) sum += uint256(keccak256(abi.encode("coin", s.accessor, s.account, s.value)));
                if (!s.reverted && s.kind == 4) sum += uint256(keccak256(abi.encode("created", s.account, s.deployedCode)));
                for (uint256 j; j < s.words.length; ++j) {
                    CompiledCheats.Word memory w = s.words[j];
                    if (!w.isWrite || w.reverted) continue;
                    uint256 k;
                    while (k < n && (last[k].slot != w.slot || last[k].account != w.account)) ++k;
                    if (k == n) last[n++] = w;
                    else last[k].newValue = w.newValue;
                }
            }
            for (uint256 k; k < n; ++k) if (last[k].newValue != last[k].previousValue) sum += uint256(keccak256(abi.encode(last[k].account, last[k].slot, last[k].newValue)));
        }
    }
}

/// @dev What the control tries: functions whose answer is known.
contract ArgumentsPlanted {
    mapping(address => uint256) public given;
    uint256 public level;
    int256 public shift;
    uint256[2] public pair;
    bytes32 public text;

    /// @notice Takes its two numbers in one order only.
    function inOrder(uint256 low, uint256 high) external {
        require(low < high);
        level = high - low;
    }

    /// @notice Leaves the same whichever comes first.
    function eitherWay(uint256 a, uint256 b) external {
        level = a + b;
    }

    /// @notice Takes two accounts in both orders, and leaves something else.
    function bothWays(address from, address to) external payable {
        given[from] = 1;
        given[to] = 2;
    }

    /// @notice Two arguments that take more than one word each, and two whose length can change.
    function longOnes(uint256[2] calldata a, uint256[2] calldata b, bytes calldata c, string calldata d, bytes calldata e) external {
        require(a[0] < b[0] || a[1] > b[1]);
        pair = [a[1], b[0]];
        text = keccak256(abi.encode(c, d, e));
    }

    function setLevel(uint16 number) external {
        require(number > 2 && number < 78);
        level = number;
    }

    function setShift(int24 number) external {
        require(number >= -50 && number <= 60);
        shift = number;
    }

    function setAny(uint256 number) external {
        level = number;
    }

    function setTens(uint256 number) external {
        require(number % 10 == 0);
        level = number;
    }

    function setRounds(uint256 number) external {
        for (uint256 i; i < number; ++i) level += i;
    }
}

/**
 * @title  Arguments - Two Arguments Exchanged, and Both Ends of Every Setting
 * @notice A caller who hands two arguments of one type in the wrong order, and a person who writes a number at the edge of
 *         what a setting takes. `scripts/arguments.py` of the Forkproof skill writes the test that uses this file: the
 *         functions come from the build, and the calls that work come from the project's own tests.
 *
 * @dev    WHERE A CALL THAT WORKS COMES FROM. A suite of the project is created here and its `setUp` is run. Each contract
 *         of the app it created or placed is replaced by one that hands every call to the same code (`ArgumentsStand`). Then a test of
 *         the suite runs as it is. When it calls a function of the list, and the call as the test makes it lands, the call is
 *         made again in other forms, each in a call that is undone, and then the test goes on with its own.
 *
 *         TWO ARGUMENTS EXCHANGED. The call is refused, or it leaves the same (what it stored, paid, logged and answered), or
 *         a person says in `_explained()` why nobody is harmed. A function that only reads is not on the list: it leaves
 *         nothing, whatever it is asked.
 *
 *         BOTH ENDS OF EVERY SETTING. The file says the lowest and the highest number the call accepts. Both are tried, and
 *         one past each, which must be refused. They are the ends in the state the project's test made, with the other
 *         arguments as they were there.
 *
 *         THREE ANSWERS. Green: held. Red: an exchange lands that did not, or an end is another one. Skipped, with the
 *         reason: something was never tried, or waits for a person. What was not tried never passes.
 *
 *         WHAT IS NOT WATCHED: a contract that a test creates in its own body and not in `setUp`, and one whose code `setUp`
 *         places at an address (`vm.etch`) and never calls.
 */
abstract contract Arguments is Compiled {
    address private constant CONSOLE = 0x000000000000000000636F6e736F6c652e6c6f67;

    /// @dev How many open answers one message holds.
    uint256 private constant MOST_TOLD = 20;

    /// @dev One function of the list.
    struct Function {
        string name;
        string signature;
        string names;
        uint256 contract_;
        uint256 pairs;
        uint256[] ends;
    }

    /// @dev What the runs found: for each function and each of its pairs what came out, and for each number its ends.
    struct Found {
        uint256[][] pairs;
        string[][] where;
        ArgumentsEnd[] ends;
        string failed;
        string[] refused;
        string[] explained;
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // WHAT THE GENERATED TEST FILLS IN
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice Each number a person can write into a setting: the contract, the function, which argument (counted from one, and
    ///         `2.1` for the first field of the second), the lowest number accepted and the highest. `first` and `last` are the
    ///         ends of the type, and `?` one that nobody measured yet.
    function _ends() internal view virtual returns (string memory);

    /// @notice The exchanges that were refused, or left the same, when this file was written: the contract, the function, the two
    ///         arguments. One of them that lands today is an error, and one that is not here waits for a person.
    function _refused() internal view virtual returns (string memory);

    /// @notice Numbers of settings that stand in a list or in a text of the call, which this file does not take apart: the contract, the
    ///         function, the argument.
    function _notFollowed() internal view virtual returns (string memory);

    /// @notice The libraries of the app, which nobody calls on their own.
    function _libraries() internal view virtual returns (string memory);

    /// @notice Why an exchange that lands harms nobody, or why something cannot be tried, one reason on each line:
    ///         `path:Name function(types) 1 2: the reason`, and for a number `path:Name function(types) 1: the reason`.
    function _explained() internal view virtual returns (string memory) {
        return "";
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE TESTS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice Assert that the list names every function of the app that changes state and takes a number, or two arguments of
    ///         one type, and no other.
    function _onlyTheseArguments(string memory id) internal {
        _spare();
        Built[] memory built = _build(id, "");
        string[] memory lines = _lines(_contracts());
        string[] memory libraries = _lines(_libraries());
        for (uint256 i; i < built.length; ++i) {
            if (_has(libraries, built[i].name)) continue;
            _spare();
            string[] memory listed = _below(lines, built[i].name);
            for (uint256 j; j < listed.length; ++j) {
                listed[j] = _until(listed[j], " ");
                if (!_has(built[i].changes, listed[j])) _fail(_text(id, ": ", built[i].name, _text(" has no such function any more, and the list names it: ", listed[j], "."), _again()));
            }
            for (uint256 j; j < built[i].changes.length; ++j) {
                string memory one = built[i].changes[j];
                if (_counts(one) && !_has(listed, one)) _fail(_text(id, ": ", built[i].name, _text(" has a function that is not on the list: ", one, "."), _again()));
            }
        }
        string[] memory names = _shipped();
        for (uint256 i; i < names.length; ++i) {
            // One of an outside file, which the app creates, is not looked for there
            if (_mine(names[i]) && _named(built, names[i]) == 0) _fail(_text(id, ": ", names[i], " is on the list, and the build has no such contract.", _again()));
        }
    }

    /// @notice Assert that every exchange of two arguments of one type is refused, leaves the same, or is explained.
    function _refusedOrHarmless(string memory id) internal {
        _spare();
        Function[] memory all = _functions();
        Found memory found = _run(id, all, false);
        string[] memory open = new string[](all.length);
        (found.refused, found.explained) = (_lines(_refused()), _lines(_explained()));
        for (uint256 i; i < all.length; ++i) {
            _spare();
            open[i] = _exchangesOf(id, all[i], found, i);
        }
        _nothingOpen(id, open, found.failed);
    }

    /// @dev What is still open about the exchanges of one function, or nothing.
    function _exchangesOf(string memory id, Function memory f, Found memory found, uint256 spot) private pure returns (string memory open) {
        uint256 pair;
        string[] memory kinds = ArgumentsWords.kinds(f.signature);
        for (uint256 a; a < kinds.length; ++a) {
            for (uint256 b = a + 1; b < kinds.length; ++b) {
                if (!_same(kinds[a], kinds[b])) continue;
                string memory which = _text(_text(f.name, " ", f.signature, " "), _decimal(a + 1), " ", _decimal(b + 1));
                open = _joined(open, _oneExchange(id, which, _namesOf(f.names, a, b), found, spot, pair));
                ++pair;
            }
        }
    }

    /// @dev What is still open about one exchange, or nothing. An exchange that lands and that no list names stops the test.
    function _oneExchange(string memory id, string memory which, string memory names, Found memory found, uint256 spot, uint256 pair) private pure returns (string memory) {
        uint256 saw = found.pairs[spot][pair];
        bool said = _begun(found.explained, _text(which, ":"));
        if (saw & ArgumentsSay.LANDS != 0) {
            if (said) return "";
            if (!_has(found.refused, which)) return _text(which, names, " lands exchanged too, and leaves something else: refuse it in the contract, or say in `_explained()` why nobody is harmed");
            _fail(_text(id, ": in ", found.where[spot][pair], _text(" the call of ", which, names, " lands with these two arguments exchanged, and it did not when this file was written."), " Refuse it in the contract, or say in `_explained()` why nobody is harmed"));
        }
        if (said && saw & (ArgumentsSay.REFUSED | ArgumentsSay.NOTHING) != 0) _fail(_text(id, ": `_explained()` says why the exchange of ", which, " harms nobody, and in every call that was tried it is refused or leaves the same. Take the line out"));
        if (saw & (ArgumentsSay.REFUSED | ArgumentsSay.NOTHING) != 0 || said) return "";
        if (saw & ArgumentsSay.GAS != 0) return _text(which, names, " took all the gas it was given when it was exchanged");
        return _text(which, names, saw & ArgumentsSay.EQUAL != 0 ? " was called with two equal values only: write a test that calls it with two different ones" : " was never called in a way that lands: write a test that calls it");
    }

    /// @notice Assert that each number a person can write into a setting is accepted at the two ends the file names, and refused
    ///         one past each of them.
    function _endsAreTheseOnes(string memory id) internal {
        _spare();
        Found memory found = _run(id, _functions(), true);
        string[] memory lines = _lines(_ends());
        (string[] memory lists, string[] memory explained) = (_lines(_notFollowed()), _lines(_explained()));
        string[] memory open = new string[](lines.length + lists.length);
        for (uint256 i; i < lines.length; ++i) {
            _spare();
            if (!_begun(explained, _text(_words(lines[i], 0, 3), ":"))) open[i] = _oneEnd(id, lines[i], found.ends[i]);
        }
        for (uint256 i; i < lists.length; ++i) {
            if (!_begun(explained, _text(lists[i], ":"))) open[lines.length + i] = _text(lists[i], " holds its numbers in a list, which this file does not take apart: say in `_explained()` which test tries its ends");
        }
        _nothingOpen(id, open, found.failed);
    }

    /// @dev What is still open about one number, or nothing. A number whose ends are not the ones of the list stops the test.
    function _oneEnd(string memory id, string memory line, ArgumentsEnd memory e) private pure returns (string memory) {
        string memory which = _words(line, 0, 3);
        if (e.state == ArgumentsSay.HELD) return "";
        if (e.state == ArgumentsSay.FOUND) {
            string memory are = _text(which, " is accepted from ", _number(e.low, e), " to ", _number(e.high, e));
            if (!e.known) return _text(are, ", and this file does not say so yet");
            are = _text(are, ", and this file says ", _words(line, 3, 4), " to ", _words(line, 4, 5));
            _fail(_text(id, ": ", are, ". When the limit was changed on purpose, that is no fault of the code.", _again()));
        }
        if (e.state == ArgumentsSay.SCATTERED) return _text(which, " is accepted here and there and not from one end to the other, so its ends were not found");
        if (e.state == ArgumentsSay.GAS) return _text(which, " took all the gas it was given for some number");
        return _text(which, " was never written by a call that lands: write a test that calls it");
    }

    function _joined(string memory all, string memory more) private pure returns (string memory) {
        return bytes(more).length == 0 ? all : _text(all, bytes(all).length == 0 ? "" : "; ", more);
    }

    /// @notice Try functions whose answer is known, through the same code, and assert that each answer is that one.
    function _trialsSee(string memory id) internal {
        ArgumentsPlanted planted = new ArgumentsPlanted();
        ArgumentsDesk desk = new ArgumentsDesk();
        string[] memory calls = _lines("inOrder(uint256,uint256)\neitherWay(uint256,uint256)\nbothWays(address,address)\nlongOnes(uint256[2],uint256[2],bytes,string,bytes)\nsetLevel(uint16)\nsetShift(int24)\nsetAny(uint256)\nsetTens(uint256)\nsetRounds(uint256)\n");
        for (uint256 i; i < calls.length; ++i) {
            ArgumentsEnd[] memory ends = new ArgumentsEnd[](i < 4 ? 0 : 1);
            if (i > 3) ends[0] = _end(calls[i], "1", "?", "?");
            desk.watch(0, calls[i], ends);
        }
        _replace(address(planted), new ArgumentsTrial(), desk, 0);
        planted.inOrder(3, 3 + 4);
        planted.eitherWay(3, 4);
        planted.bothWays{value: 0}(address(1), address(2));
        planted.longOnes([uint256(1), 2], [uint256(3), 2], "one", "two", "three");
        _must(desk.cameOut(0, 0) == 2 && desk.cameOut(1, 0) == 4 && desk.cameOut(2, 0) == 8, _text(id, ": an exchange that is refused, one that leaves the same and one that lands are not told apart"));
        _must(desk.cameOut(3, 0) == 2 && desk.cameOut(3, 1) == 8, _text(id, ": arguments of more than one word, or of a length that can change, are not exchanged as they should be"));
        planted.bothWays(address(3), address(3));
        planted.longOnes([uint256(1), 2], [uint256(3), 2], "same", "two", "same");
        _must(desk.cameOut(2, 0) == 9 && desk.cameOut(3, 1) == 9, _text(id, ": a call with two equal arguments counts as a trial"));
        _must(planted.given(address(1)) == 1 && planted.given(address(2)) == 2 && planted.level() == 7, _text(id, ": something of a trial stayed"));
        planted.setLevel(20);
        planted.setShift(-7);
        planted.setAny(5);
        planted.setTens(40);
        planted.setRounds(2);
        _must(_isEnd(desk, 4, 2, 3, 77) && _isEnd(desk, 5, 2, (1 << 255) - 50, (1 << 255) + 60) && _isEnd(desk, 6, 2, 0, type(uint256).max), _text(id, ": the ends of a number are not the ones the code has"));
        _must(_isState(desk, 7, 4), _text(id, ": numbers that are accepted here and there pass for one row"));
        _must(_isState(desk, 8, 16), _text(id, ": a call that takes all its gas passes for one that is refused"));
    }

    function _isEnd(ArgumentsDesk desk, uint256 which, uint256 state, uint256 low, uint256 high) private view returns (bool) {
        (, ArgumentsEnd[] memory ends) = desk.asked(which);
        return ends[0].state == state && ends[0].low == low && ends[0].high == high;
    }

    function _isState(ArgumentsDesk desk, uint256 which, uint256 state) private view returns (bool) {
        (, ArgumentsEnd[] memory ends) = desk.asked(which);
        return ends[0].state == state;
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE RUNS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev Run every test of the list, one after the other, each from a new `setUp`.
    function _run(string memory id, Function[] memory all, bool ends) private returns (Found memory found) {
        string[] memory flows = _lines(_flows());
        if (flows.length == 0) _undecided(id, "no test of this project calls the app in a way this file can follow. Write one, then write this file again");
        found.pairs = new uint256[][](all.length);
        found.where = new string[][](all.length);
        for (uint256 i; i < all.length; ++i) (found.pairs[i], found.where[i]) = (new uint256[](all[i].pairs), new string[](all[i].pairs));
        found.ends = _endsOf(_lines(_ends()));
        for (uint256 i; i < flows.length; ++i) {
            _spare();
            (string memory not_, string memory saw) = _shown(abi.encodeWithSelector(this.argumentsFlow.selector, flows[i], all, found.ends, ends));
            if (bytes(not_).length != 0) {
                found.failed = _text(found.failed, bytes(found.failed).length == 0 ? "" : "; ", not_);
                _log(_text("flow | ", flows[i], " | ", not_));
                continue;
            }
            uint256[][] memory pairs;
            (pairs, found.ends) = abi.decode(bytes(saw), (uint256[][], ArgumentsEnd[]));
            for (uint256 j; j < all.length; ++j) {
                _spare();
                for (uint256 k; k < pairs[j].length; ++k) {
                    if (pairs[j][k] & ArgumentsSay.LANDS != 0 && found.pairs[j][k] & ArgumentsSay.LANDS == 0) found.where[j][k] = flows[i];
                    if (pairs[j][k] != 0) _log(_text(_text("pair | ", all[j].name, " ", all[j].signature), _text(" | ", _decimal(k), " | "), _text(_decimal(pairs[j][k]), " | ", flows[i])));
                    found.pairs[j][k] |= pairs[j][k];
                }
            }
        }
        if (!ends) return found;
        string[] memory lines = _lines(_ends());
        for (uint256 i; i < lines.length; ++i) {
            ArgumentsEnd memory e = found.ends[i];
            _spare();
            _log(_text(_text("end | ", _words(lines[i], 0, 3), " | "), _text(_decimal(e.state), " | "), _text(_number(e.low, e), " | ", _number(e.high, e))));
        }
    }

    /// @dev Called by this contract on itself, and always reverts with what it saw: one test of the project, run with every
    ///      contract of the app replaced by one that tries the calls of the list.
    function argumentsFlow(string calldata flow, Function[] memory all, ArgumentsEnd[] memory e, bool measure) external {
        string memory suite = _until(flow, " ");
        (address world, address[] memory app, string memory not_) = _worldOf(suite);
        if (bytes(not_).length != 0) _show(not_, "");
        if (app.length == 0) _show(_text("the `setUp()` of ", suite, " creates or calls no contract of the list"), "");
        ArgumentsDesk desk = _desk(all, e, measure);
        _replaceAll(app, desk);
        if (!_runs(world, abi.encodeWithSelector(_selector(_after(flow, " "))))) _show(_text(flow, " does not pass when this file runs it"), "");
        _show("", string(abi.encode(_read(all, e, desk, measure), e)));
    }

    /// @dev What the desk holds after a run: what came out for each exchange, and in `e` the ends of each number.
    function _read(Function[] memory all, ArgumentsEnd[] memory e, ArgumentsDesk desk, bool measure) private returns (uint256[][] memory pairs) {
        pairs = new uint256[][](all.length);
        for (uint256 i; i < all.length; ++i) {
            _spare();
            pairs[i] = new uint256[](all[i].pairs);
            for (uint256 j; j < pairs[i].length; ++j) pairs[i][j] = desk.cameOut(i, j);
            if (!measure) continue;
            (, ArgumentsEnd[] memory mine) = desk.asked(i);
            for (uint256 j; j < mine.length; ++j) e[all[i].ends[j]] = mine[j];
        }
    }

    function _replaceAll(address[] memory app, ArgumentsDesk desk) private {
        bytes[] memory codes = _codes(_shipped());
        ArgumentsTrial trial = new ArgumentsTrial();
        for (uint256 i; i < app.length; ++i) _replace(app[i], trial, desk, _whose(app[i], codes) - 1);
    }

    function _desk(Function[] memory all, ArgumentsEnd[] memory e, bool measure) private returns (ArgumentsDesk desk) {
        desk = new ArgumentsDesk();
        for (uint256 i; i < all.length; ++i) {
            _spare();
            ArgumentsEnd[] memory mine = new ArgumentsEnd[](measure ? all[i].ends.length : 0);
            for (uint256 j; j < mine.length; ++j) mine[j] = e[all[i].ends[j]];
            desk.watch(all[i].contract_, all[i].signature, mine);
        }
    }

    /// @dev Move the code of a contract to another address, and put one in its place that hands every call to it.
    function _replace(address who, ArgumentsTrial trial, ArgumentsDesk desk, uint256 contract_) private {
        address code = address(uint160(uint256(keccak256(abi.encode("forkproof.arguments.code", who)))));
        CHEATS.etch(code, who.code);
        CHEATS.etch(who, address(new ArgumentsStand(code, address(trial), desk, contract_)).code);
    }

    /// @dev A line that `scripts/arguments.py` reads. forge prints no line of a test that is skipped, so the script asks, with a word
    ///      of the environment, for a refusal instead (`_nothingOpen`).
    function _log(string memory line) private view {
        (bool done,) = CONSOLE.staticcall(abi.encodeWithSignature("log(string)", _text("arguments | ", line)));
        done;
    }

    /// @dev Stop the test without an answer when one of these says something. The first ones are told, and how many follow.
    function _nothingOpen(string memory id, string[] memory open, string memory failed) private {
        string memory all = "";
        uint256 n;
        for (uint256 i; i < open.length; ++i) if (bytes(open[i]).length != 0 && ++n <= MOST_TOLD) all = _joined(all, open[i]);
        if (n == 0) return;
        if (n > MOST_TOLD) all = _text(all, "; and ", _decimal(n - MOST_TOLD), " more, which `npx forkproof arguments` names");
        if (bytes(failed).length != 0) all = _text(all, ". What did not run: ", failed);
        if (ArgumentsCheats(address(CHEATS)).envOr("FORKPROOF_READS", false)) _fail(_text(id, ": not decided. ", all));
        _undecided(id, all);
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE LISTS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev The functions of the list, each with its contract, how many exchanges it has, and its numbers.
    function _functions() private returns (Function[] memory all) {
        string[] memory lines = _lines(_contracts());
        string[] memory ends = _lines(_ends());
        bytes32[] memory owners = new bytes32[](ends.length);
        for (uint256 i; i < ends.length; ++i) owners[i] = keccak256(bytes(_words(ends[i], 0, 2)));
        all = new Function[](lines.length);
        uint256 n;
        uint256 contract_;
        string memory name;
        for (uint256 i; i < lines.length; ++i) {
            if (bytes(lines[i])[0] != " ") {
                name = lines[i];
                ++contract_;
                continue;
            }
            _spare();
            Function memory f = all[n++];
            string memory line = _cut(lines[i], 1, bytes(lines[i]).length);
            (f.name, f.signature, f.names, f.contract_) = (name, _until(line, " "), _after(line, " "), contract_ - 1);
            f.pairs = _pairsOf(f.signature);
            f.ends = _placesOf(owners, keccak256(bytes(_text(name, " ", f.signature))));
        }
        assembly {
            mstore(all, n)
        }
    }

    /// @dev The places of a word in a list.
    function _placesOf(bytes32[] memory list, bytes32 what) private pure returns (uint256[] memory out) {
        uint256 n;
        for (uint256 i; i < list.length; ++i) if (list[i] == what) ++n;
        out = new uint256[](n);
        for (uint256 i = list.length; n != 0; --i) if (list[i - 1] == what) out[--n] = i - 1;
    }

    function _pairsOf(string memory signature) private pure returns (uint256 n) {
        string[] memory kinds = ArgumentsWords.kinds(signature);
        for (uint256 i; i < kinds.length; ++i) for (uint256 j = i + 1; j < kinds.length; ++j) if (_same(kinds[i], kinds[j])) ++n;
    }

    /// @dev Whether a function takes a number, or two arguments of one type.
    function _counts(string memory signature) private pure returns (bool) {
        if (bytes(_after(signature, "(")).length < 2) return false;
        string memory types = _text(",", _after(signature, "("));
        return _pairsOf(signature) != 0 || _contains(types, ",int") || _contains(types, ",uint") || _contains(types, "(int") || _contains(types, "(uint");
    }

    function _endsOf(string[] memory lines) private pure returns (ArgumentsEnd[] memory out) {
        out = new ArgumentsEnd[](lines.length);
        for (uint256 i; i < lines.length; ++i) out[i] = _end(_words(lines[i], 1, 2), _words(lines[i], 2, 3), _words(lines[i], 3, 4), _words(lines[i], 4, 5));
    }

    /// @dev One number of the list. `which` is the place of its argument, and of a field in it.
    function _end(string memory signature, string memory which, string memory low, string memory high) private pure returns (ArgumentsEnd memory e) {
        string[] memory kinds = ArgumentsWords.kinds(signature);
        string memory left = which;
        string memory kind;
        while (true) {
            uint256 spot = _value(_until(left, ".")) - 1;
            e.place += ArgumentsWords.place(kinds, spot);
            kind = kinds[spot];
            left = _after(left, ".");
            if (bytes(left).length == 0) break;
            kinds = ArgumentsWords.kinds(kind);
        }
        e.sign = bytes(kind)[0] == "i";
        uint256 bits = _value(_cut(kind, e.sign ? 3 : 4, bytes(kind).length));
        (e.first, e.last) = e.sign ? ((1 << 255) - (1 << (bits - 1)), (1 << 255) + (1 << (bits - 1)) - 1) : (0, type(uint256).max >> (256 - bits));
        e.known = !_same(low, "?") && !_same(high, "?");
        if (e.known) (e.low, e.high) = (_bound(low, e), _bound(high, e));
    }

    function _bound(string memory text, ArgumentsEnd memory e) private pure returns (uint256) {
        if (_same(text, "first")) return e.first;
        if (_same(text, "last")) return e.last;
        if (bytes(text)[0] == "-") return (1 << 255) - _value(_cut(text, 1, bytes(text).length));
        return (e.sign ? 1 << 255 : 0) + _value(text);
    }

    /// @dev A number as the list writes it.
    function _number(uint256 number, ArgumentsEnd memory e) private pure returns (string memory) {
        if (number == e.last) return "last";
        if (e.sign && number == e.first) return "first";
        if (!e.sign) return _decimal(number);
        return number < 1 << 255 ? _text("-", _decimal((1 << 255) - number)) : _decimal(number - (1 << 255));
    }

    function _value(string memory digits) private pure returns (uint256 out) {
        for (uint256 i; i < bytes(digits).length; ++i) out = 10 * out + uint8(bytes(digits)[i]) - 48;
    }

    /// @dev Some words of a line, from this one to the one before that one.
    function _words(string memory line, uint256 from, uint256 to) private pure returns (string memory) {
        uint256 start;
        uint256 word;
        for (uint256 i = _spotOf(line, " ", 0);; i = _spotOf(line, " ", i + 1)) {
            if (++word == from) start = i + 1;
            if (word == to) return _cut(line, start, i);
            if (i == bytes(line).length) return "";
        }
        return "";
    }

    /// @dev Whether a line of the list begins with this text.
    function _begun(string[] memory lines, string memory with) private pure returns (bool) {
        for (uint256 i; i < lines.length; ++i) if (_begins(lines[i], with)) return true;
        return false;
    }

    /// @dev The names of two arguments, as the contract gives them: ` (low, high)`.
    function _namesOf(string memory names, uint256 a, uint256 b) private pure returns (string memory) {
        for (; a != 0; --a) {
            names = _after(names, ",");
            --b;
        }
        string memory first = _until(names, ",");
        for (; b != 0; --b) names = _after(names, ",");
        return _text(" (", first, ", ", _until(names, ","), ")");
    }

    function _again() internal pure override returns (string memory) {
        return " Run `npx forkproof arguments --write` (scripts/arguments.py), which writes the lists again from the build";
    }
}
