// SPDX-License-Identifier: MIT
pragma solidity >=0.8.1 <0.10.0;

import {Compiled, CompiledCheats} from "./Compiled.sol";

/**
 * @title  Absent - A Part the App Does Not Have, Held by a Test
 * @notice What a test needs to say "this app has no price feed" about the code that ships, and to turn red on the day
 *         somebody adds one: a search for a function's four bytes in compiled code, a call of that function on every
 *         contract, and three closed lists (the contracts and their functions, the outside files, what the app calls).
 *         `scripts/absent.py` of the Forkproof skill writes the test that uses it, with the lists read from the build.
 *
 * @dev    THE SEARCH walks the code instruction by instruction, as the EVM does, and never looks at two instructions as
 *         one text. The compiler writes a function's four bytes in three forms, and each is looked for: as a number of
 *         their own, inside a longer number, and as a number without its low zero bits that the next two instructions
 *         shift back. After the last instruction the compiler attaches the contracts this one creates and its long
 *         constants. That part is searched at every byte, so that nothing in it is missed. The hash of the sources that
 *         the compiler writes last is left out.
 *
 *         WHAT IT DOES NOT SEE: a number the code puts together while it runs, from a text or from what a caller hands
 *         in. The recording of what the app calls (`_asksOnlyThese`) sees those, in the tests it runs.
 *
 *         THREE ANSWERS. Green: held. Red: the part is there, or a list is not true any more. Skipped, with the
 *         reason: not decided. A test that could not look never passes.
 *
 *         `Compiled.sol` says what it needs of forge, and with which releases it was tried.
 */
abstract contract Absent is Compiled {
    /// @dev Where a contract's code is put to be called. No transaction reaches this address.
    address internal constant STAGE = address(uint160(uint256(keccak256("forkproof.absent.stage"))));

    /// @dev The gas of one try: a contract that refuses with an old `assert` takes all it is given.
    uint256 private constant ONE_TRY = 3_000_000;

    /// @dev The highest address Ethereum keeps for its own functions (precompiles).
    uint160 private constant LAST_PRECOMPILE = 0x1ff;

    /// @dev One part, as the generated test hands it over.
    struct Part {
        string id;
        string title;
        string[] functions;
        string[] words;
        string[] instructions;
        uint256[] numbers;
        uint256[] codes;
    }

    /// @notice Every file that is compiled into the app and does not stand in its folders.
    function _outside() internal view virtual returns (string memory);

    /// @notice What the app calls on other contracts, one function on each line.
    function _asks() internal view virtual returns (string memory);

    /// @notice The contracts whose `fallback` hands a call it does not know to another contract.
    function _handsOn() internal view virtual returns (string memory);

    /// @notice The functions of every absent part, one text for each part.
    function _parts() internal view virtual returns (string[] memory);

    // ═══════════════════════════════════════════════════════════════════════════════
    // WHAT A PERSON MAY ADD
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice Contracts of the app as they run, deployed here by whoever knows how: a proxy in front of its code, a
    ///         contract the project's own tests do not create. Each is asked for every function of every absent part.
    /// @return who The addresses.
    function _live() internal virtual returns (address[] memory who) {}

    /// @notice What else the app is meant to call, one function on each line. `(no data)` is a plain payment in the coin,
    ///         and `precompile 1` is the function of Ethereum's own at address 1.
    function _alsoAsks() internal view virtual returns (string memory) {
        return "";
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // ONE PART
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice Assert that no contract of the app has this part: none holds one of these four-byte numbers, none uses one
    ///         of these instructions (its constructor included), and each answers a call of one of these functions as it answers a call nobody made up.
    /// @param  id The test's id, the first word of every message.
    /// @param  part The part in words.
    /// @param  functions The functions that say this part, one on each line.
    /// @param  words Other numbers of four bytes that say it, each followed by what it is.
    /// @param  instructions Instructions that say it, each followed by its name.
    function _absent(string memory id, string memory part, string memory functions, string memory words, string memory instructions) internal {
        _spare();
        Part memory p;
        (p.id, p.title, p.functions, p.words, p.instructions) = (id, part, _lines(functions), _lines(words), _lines(instructions));
        p.numbers = _numbers(p.functions, p.words);
        p.codes = _numbers(new string[](0), p.instructions);
        string[] memory names = _shipped();
        for (uint256 i; i < names.length; ++i) {
            _spare();
            bytes memory code = _code(id, names[i]);
            _noNumber(p, names[i], code);
            _noInstruction(p, names[i], code);
            _noAnswer(p, names[i], code);
            code = _constructor(names[i], code);
            _noNumber(p, _text("the constructor of ", names[i]), code);
            _noInstruction(p, _text("the constructor of ", names[i]), code);
        }
    }

    function _noNumber(Part memory p, string memory name, bytes memory code) private pure {
        (uint256 found, uint256 spot) = _find(code, p.numbers);
        if (found == 0) return;
        string memory what = found <= p.functions.length ? p.functions[found - 1] : p.words[found - 1 - p.functions.length];
        what = _text(" holds ", _hex(p.numbers[found - 1]), " at byte ", _decimal(spot), _text(", which is ", what));
        _fail(_text(p.id, ": ", name, what, _now(p.title)));
    }

    function _noInstruction(Part memory p, string memory name, bytes memory code) private pure {
        if (p.codes.length == 0) return;
        (uint256 found, uint256 spot) = _findInstruction(code, p.codes);
        if (found == 0) return;
        string memory what = _text(" uses the instruction ", p.instructions[found - 1], " at byte ", _decimal(spot));
        _fail(_text(p.id, ": ", name, what, _now(p.title)));
    }

    /// @dev Put the code of a contract at an address of its own and ask it for each function.
    function _noAnswer(Part memory p, string memory name, bytes memory code) private {
        if (p.functions.length == 0) return;
        CHEATS.etch(STAGE, code);
        string memory answered = _answered(STAGE, _refusal(STAGE, code), p.functions);
        if (bytes(answered).length != 0) _fail(_text(p.id, ": ", name, _text(" answers a call of ", answered), _now(p.title)));
    }

    /// @notice Assert that no function of the app takes the coin, `receive` and `fallback` included.
    /// @param  id The test's id.
    function _takesNoCoin(string memory id) internal {
        _spare();
        Built[] memory built = _build(id, "$.abi[?(@.stateMutability == 'payable')].type");
        for (uint256 i; i < built.length; ++i) {
            if (built[i].files.length != 0) _fail(_text(id, ": ", built[i].name, " has a function, a constructor or a `receive` that takes the coin", _now("the native coin")));
        }
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE CLOSED LISTS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice Assert that the build holds the contracts of the list and no other.
    function _onlyTheseContracts(string memory id) internal {
        _spare();
        Built[] memory built = _build(id, "");
        string[] memory names = _shipped();
        for (uint256 i; i < built.length; ++i) {
            if (!_has(names, built[i].name)) _fail(_text(id, ": ", built[i].name, " is a contract of the app that the list does not name.", _again()));
        }
        for (uint256 i; i < names.length; ++i) {
            if (_mine(names[i]) && _named(built, names[i]) == 0) _fail(_text(id, ": ", names[i], " is on the list, and the build has no such contract.", _again()));
        }
    }

    /// @notice Assert that each contract of the app changes state through the functions of the list and no other.
    function _onlyTheseFunctions(string memory id) internal {
        _spare();
        Built[] memory built = _build(id, "");
        string[] memory lines = _lines(_contracts());
        for (uint256 i; i < built.length; ++i) {
            string[] memory listed = _below(lines, built[i].name);
            _sameFunctions(id, built[i].name, built[i].changes, listed, " has a function that changes state and is not on the list: ");
            _sameFunctions(id, built[i].name, listed, built[i].changes, " has no such function any more, and the list names it: ");
        }
    }

    /// @dev Every function of `some` is among `all`.
    function _sameFunctions(string memory id, string memory name, string[] memory some, string[] memory all, string memory says) private pure {
        for (uint256 i; i < some.length; ++i) {
            if (!_has(all, some[i])) _fail(_text(id, ": ", name, _text(says, some[i], "."), _again()));
        }
    }

    /// @notice Assert that the app is compiled with the outside files of the list and no other.
    function _onlyTheseOutsideFiles(string memory id) internal {
        _spare();
        Built[] memory built = _build(id, "");
        string[] memory listed = _lines(_outside());
        bool[] memory used = new bool[](listed.length);
        for (uint256 i; i < built.length; ++i) {
            for (uint256 j; j < built[i].files.length; ++j) {
                uint256 spot = _place(listed, built[i].files[j]);
                if (spot == 0) _fail(_text(id, ": ", built[i].name, _text(" is compiled with an outside file that is not on the list: ", built[i].files[j], "."), _again()));
                used[spot - 1] = true;
            }
        }
        for (uint256 i; i < listed.length; ++i) {
            if (!used[i]) _fail(_text(id, ": ", listed[i], " is on the list of the outside files, and the app is compiled without it.", _again()));
        }
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE APP AS IT RUNS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice Run the tests of the list and assert that the contracts of the app call nothing on other contracts but
    ///         what the lists name. Skipped, with the reason, when a test of the list did not pass here.
    function _asksOnlyThese(string memory id) internal {
        _spare();
        string[] memory flows = _lines(_flows());
        if (flows.length == 0) _undecided(id, "no test of this project runs the app in a way this file can follow, so what the app calls was not watched");
        string memory failed = "";
        for (uint256 i; i < flows.length; ++i) {
            _spare();
            (string memory not_, string memory more) = _shown(abi.encodeWithSignature("absentFlow(string)", flows[i]));
            if (bytes(more).length != 0) _fail(_text(id, ": in ", flows[i], _text(" the app calls ", more, ", which no list of this file names."), " When the app is meant to, name it in `_alsoAsks()`"));
            if (bytes(not_).length != 0 && !_contains(failed, not_)) failed = _text(failed, bytes(failed).length == 0 ? "" : "; ", not_);
        }
        if (bytes(failed).length != 0) _undecided(id, failed);
    }

    /// @notice Ask every contract of the app that the project's own tests deploy, and every one of `_live`, for every
    ///         function of every absent part, and assert that none answers.
    function _nobodyAnswers(string memory id) internal {
        _spare();
        string memory seen = "";
        string memory failed = "";
        string[] memory flows = _lines(_flows());
        for (uint256 i; i < flows.length; ++i) {
            string memory suite = _until(flows[i], " ");
            if (i != 0 && _same(_until(flows[i - 1], " "), suite)) continue;
            (string memory not_, string memory met) = _shown(abi.encodeWithSignature("absentWorld(string,string)", id, suite));
            if (bytes(not_).length != 0) failed = _text(failed, bytes(failed).length == 0 ? "" : "; ", not_, "");
            seen = _text(seen, met);
        }
        address[] memory who = _live();
        string[] memory names = _shipped();
        bytes[] memory codes = _codes(names);
        for (uint256 i; i < who.length; ++i) {
            _must(who[i].code.length != 0, _text(id, ": `_live()` names an address that holds no code"));
            _noneAnswers(id, who[i], "a contract of `_live()`");
            uint256 spot = _whose(who[i], codes);
            if (spot != 0) seen = _text(seen, names[spot - 1], "\n");
        }
        string[] memory met_ = _lines(seen);
        string[] memory must = _lines(_handsOn());
        for (uint256 i; i < must.length; ++i) {
            if (!_has(met_, must[i])) _undecided(id, _text(must[i], " hands a call it does not know to another contract, and none that runs was asked: no test of the project creates one in its `setUp`, or calls one it placed there, and `_live()` names none"));
        }
        if (met_.length == 0 && who.length == 0) {
            _undecided(id, bytes(failed).length != 0 ? failed : "no contract of the app that runs was asked: no test of the project creates one in its `setUp`, or calls one it placed there, and `_live()` names none");
        }
    }

    /// @dev Called by this contract on itself, and always reverts with what it saw, so that nothing of the run stays: create the
    ///      suite, and run one of its tests from the state its `setUp` left.
    function absentFlow(string calldata flow) external {
        (address world, address[] memory app, string memory not_) = _worldOf(_until(flow, " "));
        if (bytes(not_).length != 0) _show(not_, "");
        CHEATS.startStateDiffRecording();
        bool ok = _runs(world, abi.encodeWithSelector(_selector(_after(flow, " "))));
        CompiledCheats.Step[] memory steps = CHEATS.stopAndReturnStateDiff();
        if (!ok) _show(_text(flow, " does not pass when this file runs it"), "");
        app = _join(app, _ofApp(steps));
        if (app.length == 0) _show(_text(flow, " runs no contract of the app as it is built now"), "");
        _show("", _unlisted(steps, app));
    }

    /// @dev Called by this contract on itself, and always reverts with what it saw.
    function absentWorld(string calldata id, string calldata suite) external {
        (, address[] memory app, string memory not_) = _worldOf(suite);
        if (bytes(not_).length != 0) _show(not_, "");
        string[] memory names = _shipped();
        bytes[] memory codes = _codes(names);
        string memory met = "";
        for (uint256 i; i < app.length; ++i) {
            _spare();
            string memory name = names[_whose(app[i], codes) - 1];
            _noneAnswers(id, app[i], name);
            met = _text(met, name, "\n");
        }
        _show("", met);
    }

    /// @dev Called by this contract on itself: one call, undone, and what came back of it.
    function absentTry(address who, bytes calldata data) external {
        (bool ok, bytes memory back) = who.call{gas: ONE_TRY}(data);
        bytes32 digest = keccak256(abi.encode(ok, back));
        assembly {
            mstore(0x00, digest)
            revert(0x00, 0x20)
        }
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE CONTROLS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice Plant each function of each absent part in a small piece of code, in each of the three forms the compiler
    ///         writes, and assert that the search finds it; then hide it where it is no number of the code, and assert
    ///         that the search does not.
    function _findsWhatIsPlanted(string memory id) internal {
        _spare();
        string[] memory parts = _parts();
        for (uint256 i; i < parts.length; ++i) {
            string[] memory functions = _lines(parts[i]);
            _spare();
            for (uint256 j; j < functions.length; ++j) {
                uint256[] memory one = new uint256[](1);
                one[0] = uint256(uint32(_selector(functions[j])));
                for (uint256 form; form < 7; ++form) {
                    (uint256 found,) = _find(_planted(one[0], form), one);
                    if ((found != 0) != (form < 4)) _fail(_text(id, form < 4 ? ": the search misses " : ": the search finds, where it is no number of the code, ", functions[j], " in form ", _decimal(form)));
                }
            }
        }
    }

    /// @notice Assert that the same search finds what the contracts of the app do hold: each function that changes state in
    ///         the contract that answers it, and each function the app asks others for in one contract or more.
    function _findsWhatIsThere(string memory id) internal {
        _spare();
        string[] memory names = _shipped();
        string[] memory asks = _lines(_asks());
        bool[] memory met = new bool[](asks.length);
        uint256 found;
        uint256[] memory one = new uint256[](1);
        for (uint256 i; i < names.length; ++i) {
            _spare();
            bytes memory code = _code(id, names[i]);
            string[] memory own = _below(_lines(_contracts()), names[i]);
            for (uint256 j; j < own.length; ++j) {
                if (_same(own[j], "fallback()") || _same(own[j], "receive()")) continue;
                one[0] = uint256(uint32(_selector(own[j])));
                (found,) = _find(code, one);
                if (found == 0) _fail(_text(id, ": the search does not find ", own[j], ", a function of ", names[i]));
            }
            bytes memory making = _constructor(names[i], code);
            for (uint256 j; j < asks.length; ++j) {
                if (met[j] || !_isFunction(asks[j])) continue;
                one[0] = uint256(uint32(_selector(asks[j])));
                (found,) = _find(code, one);
                if (found == 0) (found,) = _find(making, one);
                met[j] = found != 0;
            }
        }
        for (uint256 j; j < asks.length; ++j) {
            if (!met[j] && _isFunction(asks[j])) _fail(_text(id, ": the search does not find ", asks[j], ", which the list of what the app calls names.", _again()));
        }
    }

    /// @dev A piece of code with the number in it. 0: a number of its own. 1: inside a longer number. 2: without its low
    ///      zero bits, and shifted back. 3: in the code of a contract that this one creates. 4: over the end of a number,
    ///      so that two of its bytes are instructions. 5: in the hash the compiler writes last. 6: not at all.
    function _planted(uint256 number, uint256 form) private pure returns (bytes memory) {
        bytes4 four = bytes4(uint32(number));
        if (form == 0) return abi.encodePacked(hex"5f35", hex"63", four, hex"14", hex"5b00");
        if (form == 1) return abi.encodePacked(hex"5f", hex"7f", bytes9(0), four, bytes19(0), hex"5b00");
        if (form == 2) {
            uint256 zeros = 224;
            for (; number & 1 == 0; number >>= 1) ++zeros;
            return abi.encodePacked(hex"5f", hex"63", bytes4(uint32(number)), hex"60", uint8(zeros), hex"1b", hex"5b00");
        }
        if (form == 3) return abi.encodePacked(hex"5b00", hex"fe", hex"6080604052", hex"5f35", hex"63", four, hex"14", hex"5b00");
        if (form == 4) return abi.encodePacked(hex"61", bytes2(four), bytes2(four << 16), hex"5b00");
        bytes memory hash = abi.encodePacked(bytes12(0), form == 5 ? four : bytes4(0), bytes18(0));
        return abi.encodePacked(hex"5b00", hex"fe", hex"a264697066735822", hash, hex"64736f6c6343", hex"00081c", hex"0033");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // READING COMPILED CODE
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice The first of these numbers that the code holds.
    /// @param  code The code of a contract, as it runs.
    /// @param  wanted Numbers of four bytes.
    /// @return found Its place in `wanted`, counted from one, and zero when the code holds none.
    /// @return spot The byte of the instruction that carries it.
    function _find(bytes memory code, uint256[] memory wanted) internal pure returns (uint256 found, uint256 spot) {
        // One bit for each last byte that is asked for: most numbers are left out by it at once
        uint256 mask;
        for (uint256 i; i < wanted.length; ++i) mask |= 1 << (wanted[i] & 0xff);
        bool attached;
        while (true) {
            spot = _next(code, spot, mask, attached);
            if (spot >= code.length) return (0, 0);
            uint256 op = _word(code, spot) >> 248;
            if (op == 0xfe || op > 0xa0 && op < 0xa5) {
                uint256 hash = _metadata(code, op == 0xfe ? spot + 1 : spot);
                if (hash != 0) {
                    spot = (op == 0xfe ? spot + 1 : spot) + hash;
                    attached = true;
                    continue;
                }
                // An instruction that stops the call. What follows is code again only when a jump can land on it
                if (op == 0xfe && _word(code, spot + 1) >> 248 != 0x5b) attached = true;
            }
            uint256 size = op > 0x5f && op < 0x80 ? op - 0x5f : 0;
            if (size != 0) found = _inNumber(code, spot, size, wanted, mask);
            if (found == 0 && attached && code.length - spot > 3) found = _among(_word(code, spot) >> 224, wanted, mask);
            if (found != 0) return (found, spot);
            spot += attached ? 1 : size + 1;
        }
    }

    /// @dev The first of `wanted` in the number that the instruction at this byte carries, as it is or shifted by the next two.
    function _inNumber(bytes memory code, uint256 spot, uint256 size, uint256[] memory wanted, uint256 mask) private pure returns (uint256 found) {
        uint256 number = _word(code, spot + 1) >> (256 - 8 * size);
        uint256 next = _word(code, spot + 1 + size);
        found = size > 4 ? _inside(number, size, wanted, mask) : _among(number, wanted, mask);
        if (found == 0 && next >> 248 == 0x60 && (next >> 232) & 0xff == 0x1b) found = _inside(number << ((next >> 240) & 0xff), 32, wanted, mask);
    }

    /// @dev Walk on from this byte to the next one that has to be looked at: a number that can hold one of four bytes, an
    ///      instruction that stops the call, the beginning of a hash. Where contracts are attached, every byte is walked.
    function _next(bytes memory code, uint256 spot, uint256 mask, bool attached) private pure returns (uint256 to) {
        assembly {
            let first := add(code, 0x20)
            let end := add(first, mload(code))
            let p := add(first, spot)
            for {} lt(p, end) {} {
                let here := mload(p)
                let op := byte(0, here)
                if or(eq(op, 0xfe), lt(sub(op, 0xa1), 4)) { break }
                let size := 0
                if lt(sub(op, 0x60), 32) { size := sub(op, 0x5f) }
                if attached {
                    if and(shr(byte(3, here), mask), 1) { break }
                }
                if size {
                    let after := mload(add(p, add(size, 1)))
                    if and(eq(byte(0, after), 0x60), eq(byte(2, after), 0x1b)) { break }
                    if and(gt(size, 4), iszero(attached)) { break }
                    if and(iszero(attached), and(shr(byte(size, here), mask), 1)) { break }
                }
                switch attached
                case 0 { p := add(p, add(size, 1)) }
                default { p := add(p, 1) }
            }
            to := sub(p, first)
        }
    }

    /// @notice The first of these instructions that the code uses. The bytes of a number are no instruction.
    /// @return found Its place in `wanted`, counted from one, and zero when the code uses none.
    /// @return spot The byte where it stands.
    function _findInstruction(bytes memory code, uint256[] memory wanted) internal pure returns (uint256 found, uint256 spot) {
        uint256 mask;
        for (uint256 i; i < wanted.length; ++i) mask |= 1 << wanted[i];
        while (true) {
            spot = _nextInstruction(code, spot, mask);
            if (spot >= code.length) return (0, 0);
            uint256 op = _word(code, spot) >> 248;
            if (op == 0xfe || op > 0xa0 && op < 0xa5) {
                uint256 hash = _metadata(code, op == 0xfe ? spot + 1 : spot);
                if (hash != 0) {
                    spot = (op == 0xfe ? spot + 1 : spot) + hash;
                    continue;
                }
            }
            for (uint256 i; i < wanted.length; ++i) if (wanted[i] == op) return (i + 1, spot);
            ++spot;
        }
    }

    /// @dev Walk on from this byte to the next one that is one of these instructions, stops the call or begins a hash.
    function _nextInstruction(bytes memory code, uint256 spot, uint256 mask) private pure returns (uint256 to) {
        mask |= (1 << 0xfe) | (0xf << 0xa1);
        assembly {
            let first := add(code, 0x20)
            let end := add(first, mload(code))
            let p := add(first, spot)
            for {} lt(p, end) {} {
                let op := byte(0, mload(p))
                if and(shr(op, mask), 1) { break }
                p := add(p, 1)
                if lt(sub(op, 0x60), 32) { p := add(p, sub(op, 0x5f)) }
            }
            to := sub(p, first)
        }
    }

    /// @dev The length of the hash of the sources that begins at this byte, its two last bytes included, and zero when
    ///      none does. It is a small table (CBOR) of names and values, and its last two bytes say how long the table is.
    function _metadata(bytes memory code, uint256 from) private pure returns (uint256) {
        uint256 head = _word(code, from);
        uint256 pairs = head >> 248;
        if (pairs < 0xa1 || pairs > 0xa4) return 0;
        uint256 name = head >> 208;
        // The first name: "ipfs", "solc", "bzzr0" or "bzzr1", or "experimental"
        if (uint40(name) != 0x6469706673 && uint40(name) != 0x64736f6c63 && uint40(name) != 0x65627a7a72 && uint40(name) != 0x6c65787065) return 0;
        uint256 spot = from + 1;
        for (uint256 left = 2 * (pairs - 0xa0); left != 0; --left) {
            uint256 kind = _word(code, spot) >> 248;
            if (kind == 0x58 || kind == 0x78) spot += 2 + ((_word(code, spot) >> 240) & 0xff);
            else if (kind > 0x3f && kind < 0x78) spot += 1 + (kind & 0x1f);
            else if (kind == 0xf4 || kind == 0xf5) spot += 1;
            else return 0;
        }
        return spot + 2 <= code.length && _word(code, spot) >> 240 == spot - from ? spot + 2 - from : 0;
    }

    /// @dev The first of `wanted` that is four bytes in a row of a number of `size` bytes.
    function _inside(uint256 number, uint256 size, uint256[] memory wanted, uint256 mask) private pure returns (uint256 found) {
        for (uint256 i; i + 4 <= size; ++i) {
            if ((mask >> (number & 0xff)) & 1 != 0) {
                found = _among(number & 0xffffffff, wanted, mask);
                if (found != 0) return found;
            }
            number >>= 8;
        }
    }

    /// @dev The place of a number in a list, counted from one, and zero when it is not there.
    function _among(uint256 number, uint256[] memory wanted, uint256 mask) private pure returns (uint256) {
        if ((mask >> (number & 0xff)) & 1 == 0) return 0;
        for (uint256 i; i < wanted.length; ++i) if (wanted[i] == number) return i + 1;
        return 0;
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // ASKING A CONTRACT
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev Ask a contract that runs for each function of each absent part.
    function _noneAnswers(string memory id, address who, string memory name) private {
        string[] memory parts = _parts();
        bytes32 nobody = _refusal(who, who.code);
        for (uint256 i; i < parts.length; ++i) {
            _spare();
            string memory answered = _answered(who, nobody, _lines(parts[i]));
            if (bytes(answered).length != 0) _fail(_text(id, ": ", name, _text(" answers a call of ", answered, ", a function of a part that this file calls absent. When the app has it now, that is no fault of the code."), _again()));
        }
    }

    /// @dev What the contract answers to a number that is no function of it: one that its code does not hold.
    function _refusal(address who, bytes memory code) private returns (bytes32) {
        uint256[] memory none = new uint256[](1);
        for (uint256 i;; ++i) {
            none[0] = uint256(uint32(bytes4(keccak256(abi.encode("a function nobody has", i)))));
            (uint256 held,) = _find(code, none);
            if (held == 0) return _try(who, bytes4(uint32(none[0])));
        }
        return 0;
    }

    /// @dev The first of these functions that the contract answers in another way than a number that is no function of it.
    function _answered(address who, bytes32 nobody, string[] memory functions) private returns (string memory) {
        for (uint256 i; i < functions.length; ++i) if (_try(who, _selector(functions[i])) != nobody) return functions[i];
        return "";
    }

    /// @dev What comes back of one call with ten empty words. The call is undone.
    function _try(address who, bytes4 selector) private returns (bytes32 digest) {
        (, bytes memory back) = address(this).call(abi.encodeWithSignature("absentTry(address,bytes)", who, abi.encodePacked(selector, new bytes(320))));
        return abi.decode(back, (bytes32));
    }

    /// @dev The calls the app makes to others in a recording that no list names, as one text.
    function _unlisted(CompiledCheats.Step[] memory steps, address[] memory app) private view returns (string memory more) {
        string[] memory listed = _lines(_text(_asks(), _alsoAsks()));
        uint256[] memory numbers = _numbers(listed, new string[](0));
        uint256[] memory own = _ownNumbers();
        string[] memory told = new string[](steps.length);
        for (uint256 i; i < steps.length; ++i) {
            // A call, a delegatecall, a callcode and a staticcall, from a contract of the app to another account
            if (steps[i].kind > 3 || !_in(app, steps[i].accessor) || _in(app, steps[i].account)) continue;
            string memory what = _notNamed(steps[i], listed, numbers, own);
            if (bytes(what).length == 0 || _has(told, what)) continue;
            told[i] = what;
            more = _text(more, bytes(more).length == 0 ? "" : ", ", what, _text(" on the account ", _account(steps[i].account)));
        }
    }

    /// @dev One call as a line of the list would say it, or nothing when a line does.
    function _notNamed(CompiledCheats.Step memory step, string[] memory listed, uint256[] memory numbers, uint256[] memory own) private pure returns (string memory what) {
        if (uint160(step.account) <= LAST_PRECOMPILE) what = _text("precompile ", _decimal(uint160(step.account)));
        else if (step.data.length == 0) what = "(no data)";
        if (bytes(what).length != 0) return _has(listed, what) ? "" : what;
        uint256 number = _word(step.data, 0) >> 224;
        return _at(numbers, number) || _at(own, number) ? "" : _hex(number);
    }

    /// @dev The numbers of the functions of the app that change state: one contract of the app calls another.
    function _ownNumbers() private view returns (uint256[] memory numbers) {
        string[] memory lines = _lines(_contracts());
        numbers = new uint256[](lines.length);
        for (uint256 i; i < lines.length; ++i) if (bytes(lines[i])[0] == " ") numbers[i] = uint256(uint32(_selector(_cut(lines[i], 1, bytes(lines[i]).length))));
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // WORDS
    // ═══════════════════════════════════════════════════════════════════════════════

    function _now(string memory part) private pure returns (string memory) {
        return _text(". This file says that the app has no such part (", part, "). When the app has it now, that is no fault of the code.", _again());
    }

    function _again() internal pure override returns (string memory) {
        return " Run `npx forkproof absent --write` (scripts/absent.py), which writes the lists again from the build";
    }

    /// @dev The numbers of these functions, then the numbers these lines begin with. A line that names no function, such
    ///      as `precompile 1`, gives a number of more than four bytes, which no code holds.
    function _numbers(string[] memory functions, string[] memory words) private pure returns (uint256[] memory out) {
        out = new uint256[](functions.length + words.length);
        for (uint256 i; i < functions.length; ++i) out[i] = _isFunction(functions[i]) ? uint256(uint32(_selector(functions[i]))) : type(uint256).max;
        for (uint256 i; i < words.length; ++i) out[functions.length + i] = _number(words[i]);
    }
}
