// SPDX-License-Identifier: MIT
pragma solidity >=0.8.1 <0.10.0;

/// @dev The cheatcodes this file uses, declared here so that it works in a project without forge-std.
interface CompiledCheats {
    struct Entry {
        string errorMessage;
        string path;
        uint64 depth;
        bool isDir;
        bool isSymlink;
    }

    struct Chain {
        uint256 forkId;
        uint256 chainId;
    }

    struct Word {
        address account;
        bytes32 slot;
        bool isWrite;
        bytes32 previousValue;
        bytes32 newValue;
        bool reverted;
    }

    /// @dev One step of a recording. Newer releases of forge add fields after `depth`: they are not read.
    struct Step {
        Chain chain;
        uint8 kind;
        address account;
        address accessor;
        bool initialized;
        uint256 oldBalance;
        uint256 newBalance;
        bytes deployedCode;
        uint256 value;
        bytes data;
        bool reverted;
        Word[] words;
        uint64 depth;
    }

    function readDir(string calldata path, uint64 depth) external view returns (Entry[] memory);
    function readFile(string calldata path) external view returns (string memory);
    function parseJson(string calldata json, string calldata key) external pure returns (bytes memory);
    function parseJsonBytes32(string calldata json, string calldata key) external pure returns (bytes32);
    function parseJsonKeys(string calldata json, string calldata key) external pure returns (string[] memory);
    function keyExistsJson(string calldata json, string calldata key) external view returns (bool);
    function getCode(string calldata name) external view returns (bytes memory);
    function getDeployedCode(string calldata name) external view returns (bytes memory);
    function deployCode(string calldata name) external returns (address);
    function etch(address who, bytes calldata code) external;
    function skip(bool yes, string calldata why) external;
    function deal(address who, uint256 coin) external;
    function warp(uint256 time) external;
    function roll(uint256 number) external;
    function getBlockTimestamp() external view returns (uint256);
    function getBlockNumber() external view returns (uint256);
    function stopPrank() external;
    function resetGasMetering() external;
    function startStateDiffRecording() external;
    function stopAndReturnStateDiff() external returns (Step[] memory);
}

/**
 * @title  Compiled - The App as Forge Built It, Read and Run Inside a Test
 * @notice What the generated tests of the Forkproof skill share (`Absent.sol`, `Arguments.sol`): which contracts of the
 *         build are the app, the code of each, the project's own suites created here with their `setUp`, and which of the
 *         contracts they created, or placed at an address, are the app's.
 *
 * @dev    A TEST THAT COULD NOT LOOK NEVER PASSES. Where the build is not there, is older than a source, or a suite does
 *         not run here, the test is skipped with the reason (`_undecided`).
 *
 *         NOTHING OF A RUN STAYS. A suite of the project is created and run in a call of this contract on itself that
 *         always reverts, and hands back what it saw as the bytes of that refusal (`_shown`, `_show`).
 *
 *         GAS. Reading the code of a large app takes more gas than forge gives a test. Before each long piece of work the call
 *         that does it is given back the gas it began with (`_spare`), so each suite of the project begins with about as
 *         much as forge gives a test.
 *
 *         It needs `getDeployedCode`, `parseJsonKeys`, `resetGasMetering` and `skip` with a reason, and it was tried with
 *         forge 1.5.1 and 1.10.1.
 */
abstract contract Compiled {
    CompiledCheats internal constant CHEATS = CompiledCheats(0x7109709ECfa91a80626fF3989D68f67F5b1DD12D);

    /// @dev One contract of the build, as its file in the output folder says it.
    struct Built {
        string name;
        string[] changes;
        string[] files;
        bool ships;
        bool old;
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // WHAT THE GENERATED TEST FILLS IN
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice The folder forge writes the build into.
    function _out() internal view virtual returns (string memory);

    /// @notice The folders of the contracts, one on each line. None: the contracts stand at the top of the project.
    function _folders() internal view virtual returns (string memory);

    /// @notice What stands in those folders and is not the app: a folder ends with `/`, a file is written whole.
    function _apart() internal view virtual returns (string memory);

    /// @notice Every contract of the app, `path:Name` on a line, and below it, after a space, each function that changes
    ///         state.
    function _contracts() internal view virtual returns (string memory);

    /// @notice Tests of the project that run the app: `path:Suite test_name()`, one on each line.
    function _flows() internal view virtual returns (string memory);

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE BUILD
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev Every contract with code whose source stands in the app's folders, from the files of the build. With `only`, a
    ///      path into the file: `files` then holds one entry when that path finds something, and nothing else is read.
    function _build(string memory id, string memory only) internal returns (Built[] memory built) {
        string[] memory folders = _lines(_folders());
        string memory names = "/";
        for (uint256 i; i < folders.length; ++i) {
            CompiledCheats.Entry[] memory sources = CHEATS.readDir(folders[i], 32);
            for (uint256 j; j < sources.length; ++j) if (_ends(sources[j].path, ".sol")) names = _text(names, _last(sources[j].path), "/");
        }
        CompiledCheats.Entry[] memory files = CHEATS.readDir(_out(), 8);
        built = new Built[](files.length);
        uint256 n;
        for (uint256 i; i < files.length; ++i) {
            if (files[i].isDir || !_ends(files[i].path, ".json")) continue;
            _spare();
            string memory folder = _last(_parent(files[i].path));
            if (!_ends(folder, ".sol") || folders.length != 0 && !_contains(names, _text("/", folder, "/"))) continue;
            (bool ok, bytes memory back) = address(this).staticcall(abi.encodeWithSignature("compiledArtifact(string,string)", files[i].path, only));
            if (!ok) _fail(_text(id, ": the file ", files[i].path, " of the build could not be read"));
            Built memory one = abi.decode(back, (Built));
            if (one.old) _undecided(id, _notHere(one.name));
            if (one.ships && _named(built, one.name) == 0) built[n++] = one;
        }
        if (n == 0) _undecided(id, _text("no contract of the app was found in ", _out(), ". Has it been built into another folder?"));
        assembly {
            mstore(built, n)
        }
    }

    /// @dev Called by this contract on itself, so that the text of a build file, which is long, leaves no memory behind.
    function compiledArtifact(string calldata path, string calldata only) external view returns (Built memory one) {
        string memory json = CHEATS.readFile(path);
        if (!CHEATS.keyExistsJson(json, ".metadata.settings.compilationTarget")) return one;
        string memory source = CHEATS.parseJsonKeys(json, ".metadata.settings.compilationTarget")[0];
        string memory name = _until(_last(path), ".");
        one.name = _text(source, ":", name);
        // An interface and an abstract contract have no code: `0x`, which comes back as an empty value
        if (!_mine(source) || CHEATS.parseJson(json, ".deployedBytecode.object").length < 96) return one;
        one.ships = _declared(source, name);
        one.old = one.ships && _isOld(one.name, json);
        if (one.old) return one;
        if (bytes(only).length != 0) {
            one.files = new string[](CHEATS.keyExistsJson(json, only) ? 1 : 0);
            return one;
        }
        string[] memory all = CHEATS.keyExistsJson(json, ".methodIdentifiers") ? CHEATS.parseJsonKeys(json, ".methodIdentifiers") : new string[](0);
        // Two questions, not one with an "or": forge's reader answers such a one with nothing when one side finds nothing
        string[] memory plain = _strings(CHEATS.parseJson(json, "$.abi[?(@.stateMutability == 'nonpayable')].name"));
        string[] memory paid = _strings(CHEATS.parseJson(json, "$.abi[?(@.stateMutability == 'payable')].name"));
        one.changes = new string[](all.length + 2);
        uint256 n;
        for (uint256 i; i < all.length; ++i) if (_has(plain, _until(all[i], "(")) || _has(paid, _until(all[i], "("))) one.changes[n++] = all[i];
        if (CHEATS.keyExistsJson(json, "$.abi[?(@.type == 'fallback')]")) one.changes[n++] = "fallback()";
        if (CHEATS.keyExistsJson(json, "$.abi[?(@.type == 'receive')]")) one.changes[n++] = "receive()";
        string[] memory changes = one.changes;
        string[] memory files = CHEATS.parseJsonKeys(json, ".metadata.sources");
        uint256 m;
        for (uint256 i; i < files.length; ++i) if (!_mine(files[i])) files[m++] = files[i];
        assembly {
            mstore(changes, n)
            mstore(files, m)
        }
        one.files = files;
    }

    /// @dev Whether a file of the build is of an older source. Asked only when forge did not compile the contract in this run: it
    ///      compiles a part of the project when it is asked for some tests only. The file names the hash of each source.
    function _isOld(string memory name, string memory json) internal view returns (bool) {
        try CHEATS.getDeployedCode(name) returns (bytes memory) {
            return false;
        } catch {}
        if (_lines(_folders()).length == 0) return true;
        string[] memory sources = CHEATS.parseJsonKeys(json, ".metadata.sources");
        for (uint256 i; i < sources.length; ++i) {
            if (!_mine(sources[i])) continue;
            bytes32 was = CHEATS.parseJsonBytes32(json, _text(".metadata.sources['", sources[i], "'].keccak256"));
            try CHEATS.readFile(sources[i]) returns (string memory text) {
                if (keccak256(bytes(text)) != was) return true;
            } catch {
                return true;
            }
        }
        return false;
    }

    function _notHere(string memory name) internal pure returns (string memory) {
        return _text("forge compiled only a part of the project in this run, and ", name, " is not in it as it is now. Run `forge test` without a filter, or `forge build` first");
    }

    /// @dev Whether a source stands in the app's folders and is not set apart there.
    function _mine(string memory source) internal view returns (bool) {
        string[] memory apart = _lines(_apart());
        for (uint256 i; i < apart.length; ++i) if (_begins(source, apart[i])) return false;
        string[] memory folders = _lines(_folders());
        for (uint256 i; i < folders.length; ++i) if (_begins(source, _text(folders[i], "/"))) return true;
        return folders.length == 0;
    }

    /// @dev Whether the source still declares the contract: forge leaves the file of a contract that was taken out. Where
    ///      the contracts stand at the top of the project their sources are not read, and every file of the build counts.
    function _declared(string memory source, string memory name) internal view returns (bool) {
        if (_lines(_folders()).length == 0) return true;
        try CHEATS.readFile(source) returns (string memory text) {
            return _contains(text, _text("contract ", name)) || _contains(text, _text("library ", name));
        } catch {
            return false;
        }
    }

    /// @dev What `parseJson` answers for a path that finds several texts: nothing, one text, or a list of them.
    function _strings(bytes memory found) internal pure returns (string[] memory out) {
        if (found.length < 96) return out;
        (, uint256 count, uint256 first) = abi.decode(found, (uint256, uint256, uint256));
        if (first == 32 * count) return abi.decode(found, (string[]));
        out = new string[](1);
        out[0] = abi.decode(found, (string));
    }

    /// @dev The code of a contract of the list, as it runs. The words that its constructor fills in are zero.
    function _code(string memory id, string memory name) internal returns (bytes memory code) {
        string memory from = _from(name);
        if (bytes(from).length == 0) _undecided(id, _notHere(name));
        return CHEATS.getDeployedCode(from);
    }

    /// @dev The name forge finds a contract by: `path:Name`, or its file in the build when forge did not compile it in this run
    ///      and the file is of the source as it is now. Nothing when neither is there.
    function _from(string memory name) internal view returns (string memory) {
        try CHEATS.getDeployedCode(name) returns (bytes memory code) {
            if (code.length != 0) return name;
        } catch {}
        string memory path = _text(_out(), "/", _last(_until(name, ":")), "/", _text(_after(name, ":"), ".json"));
        try CHEATS.getDeployedCode(path) returns (bytes memory code) {
            if (code.length != 0 && !_isOld(name, CHEATS.readFile(path))) return path;
        } catch {}
        return "";
    }

    /// @dev The code that creates a contract, without the code it leaves behind: its constructor.
    function _constructor(string memory name, bytes memory code) internal view returns (bytes memory out) {
        out = CHEATS.getCode(_from(name));
        bytes32 whole = keccak256(code);
        uint256 size = code.length;
        for (uint256 spot; spot + size <= out.length; ++spot) {
            bytes32 here;
            assembly {
                let from := add(add(out, 0x20), spot)
                let last := add(add(out, 0x20), sub(mload(out), size))
                let begins := mload(add(code, 0x20))
                for {} and(lt(from, last), iszero(eq(mload(from), begins))) {} { from := add(from, 1) }
                here := keccak256(from, size)
                spot := sub(from, add(out, 0x20))
            }
            if (here != whole) continue;
            for (uint256 i = spot; i + size < out.length; ++i) out[i] = out[i + size];
            assembly {
                mstore(out, sub(mload(out), size))
            }
            break;
        }
    }

    /// @dev The names of the contracts of the list.
    function _shipped() internal view returns (string[] memory names) {
        names = _lines(_contracts());
        uint256 n;
        for (uint256 i; i < names.length; ++i) if (bytes(names[i])[0] != " ") names[n++] = names[i];
        _must(n != 0, "this file names no contract of the app");
        assembly {
            mstore(names, n)
        }
    }

    /// @dev The functions written under a contract of the list.
    function _below(string[] memory lines, string memory name) internal pure returns (string[] memory out) {
        out = new string[](lines.length);
        uint256 n;
        bool here;
        for (uint256 i; i < lines.length; ++i) {
            if (bytes(lines[i])[0] != " ") here = _same(lines[i], name);
            else if (here) out[n++] = _cut(lines[i], 1, bytes(lines[i]).length);
        }
        assembly {
            mstore(out, n)
        }
    }

    function _named(Built[] memory built, string memory name) internal pure returns (uint256) {
        for (uint256 i; i < built.length; ++i) if (_same(built[i].name, name)) return i + 1;
        return 0;
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE PROJECT'S OWN TESTS, RUN HERE
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev Create a suite of the project and run its `setUp`, as forge does before each test: with the coin forge gives a
    ///      test contract, and without a prank that a run before this one left behind.
    function _world(string memory suite) internal returns (address world, string memory not_) {
        this.compiledCalm(8);
        _spare();
        try CHEATS.deployCode(suite) returns (address made) {
            world = made;
        } catch {
            // forge was asked for some tests only, and compiled no other: the build of the last whole run is read
            try CHEATS.deployCode(_text(_out(), "/", _last(_until(suite, ":")), "/", _text(_after(suite, ":"), ".json"))) returns (address made) {
                world = made;
            } catch {}
        }
        if (world == address(0)) return (world, _text(suite, " could not be created here: run `forge build` first, and write this file again when the test was renamed. A test whose code waits for the address of a library is created here only with `dynamic_test_linking = true`"));
        CHEATS.deal(world, address(this).balance);
        if (!_runs(world, abi.encodeWithSignature("setUp()"))) not_ = _text("the `setUp()` of ", suite, " does not pass when this file runs it");
    }

    /// @dev Give this call back the gas it began with. Called before each long piece of work.
    function _spare() internal {
        CHEATS.resetGasMetering();
    }

    /// @dev Call a contract of the project, and say whether the call landed.
    function _runs(address who, bytes memory data) internal returns (bool ok) {
        _spare();
        (ok,) = who.call(data);
        _spare();
    }

    /// @dev The same, with the contracts of the app that the suite and its `setUp` created or placed at an address.
    function _worldOf(string memory suite) internal returns (address world, address[] memory app, string memory not_) {
        CHEATS.startStateDiffRecording();
        (world, not_) = _world(suite);
        app = this.compiledCreated();
    }

    /// @dev Called by this contract on itself, so that the recording, which is long, leaves no memory behind.
    function compiledCreated() external returns (address[] memory) {
        return _ofApp(CHEATS.stopAndReturnStateDiff());
    }

    /// @dev Called by this contract on itself. A prank that was never stopped outlives the run that asked for it, and forge keeps it
    ///      for the depth of the contract that did: this one stands as deep as the suites created here, and then deeper.
    function compiledCalm(uint256 deeper) external {
        CHEATS.stopPrank();
        if (deeper != 0) this.compiledCalm(deeper - 1);
    }

    /// @dev The accounts of a recording that hold the code of a contract of the app, each once: one that was created, and one whose
    ///      code was placed at an address of the test's choice (`deployCodeTo`, `vm.etch`), which is seen when it is called.
    function _ofApp(CompiledCheats.Step[] memory steps) internal returns (address[] memory app) {
        bytes[] memory codes = _codes(_shipped());
        app = new address[](steps.length);
        uint256 n;
        address last;
        for (uint256 i; i < steps.length; ++i) {
            address who = steps[i].account;
            if (who == last || who.code.length == 0) continue;
            last = who;
            bool met;
            for (uint256 j; j < n && !met; ++j) met = app[j] == who;
            if (!met && _whose(who, codes) != 0) app[n++] = who;
        }
        assembly {
            mstore(app, n)
        }
    }

    /// @dev The code of each contract of the list, as it runs, and nothing for one that is not built as it is now.
    function _codes(string[] memory names) internal returns (bytes[] memory codes) {
        codes = new bytes[](names.length);
        for (uint256 i; i < names.length; ++i) {
            _spare();
            string memory from = _from(names[i]);
            if (bytes(from).length != 0) codes[i] = CHEATS.getDeployedCode(from);
        }
    }

    /// @dev The contract of the list whose code this account holds, counted from one. The code that runs differs from the
    ///      code of the build only where the constructor, or forge's linking, wrote into a word that the build leaves zero.
    function _whose(address who, bytes[] memory codes) internal view returns (uint256) {
        uint256 size = who.code.length;
        if (size == 0) return 0;
        bytes memory code;
        for (uint256 i; i < codes.length; ++i) {
            if (codes[i].length != size) continue;
            if (code.length == 0) code = who.code;
            bool same = true;
            for (uint256 spot; same && spot < size; spot += 32) {
                uint256 a = _word(code, spot);
                uint256 b = _word(codes[i], spot);
                if (a == b) continue;
                for (uint256 k; k < 256; k += 8) if ((b >> k) & 0xff != 0 && (b >> k) & 0xff != (a >> k) & 0xff) same = false;
            }
            if (same) return i + 1;
        }
        return 0;
    }

    /// @dev Run a function of this contract that always reverts with two texts, and read them.
    ///      The clock and the block number are put back too: forge keeps those a test set.
    function _shown(bytes memory data) internal returns (string memory a, string memory b) {
        (uint256 time, uint256 number) = (CHEATS.getBlockTimestamp(), CHEATS.getBlockNumber());
        (bool ok, bytes memory back) = address(this).call(data);
        CHEATS.warp(time);
        CHEATS.roll(number);
        // Anything else than the two texts is a refusal of its own, with its message
        if (ok || back.length < 4 || bytes4(back) != bytes4(keccak256("CompiledShown(string,string)"))) {
            assembly {
                revert(add(back, 0x20), mload(back))
            }
        }
        assembly {
            mstore(add(back, 0x04), sub(mload(back), 0x04))
            back := add(back, 0x04)
        }
        return abi.decode(back, (string, string));
    }

    function _show(string memory a, string memory b) internal pure {
        bytes memory out = abi.encodeWithSignature("CompiledShown(string,string)", a, b);
        assembly {
            revert(add(out, 0x20), mload(out))
        }
    }

    /// @dev Stop with a reason. It is written as data, because a project that compiles with `revert_strings = "strip"` loses
    ///      every text of a `revert` and of a `require`, and a red test without its reason helps nobody.
    function _fail(string memory why) internal pure {
        bytes memory out = abi.encodeWithSignature("Error(string)", why);
        assembly {
            revert(add(out, 0x20), mload(out))
        }
    }

    function _must(bool yes, string memory why) internal pure {
        if (!yes) _fail(why);
    }

    /// @dev Stop the test without an answer. It is shown as skipped, with the reason, and never as passed.
    function _undecided(string memory id, string memory why) internal {
        CHEATS.skip(true, _text(id, ": not decided. ", why));
        _fail(_text(id, ": not decided. ", why));
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // WORDS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev What to run when a list is not true any more.
    function _again() internal pure virtual returns (string memory);

    /// @notice The four bytes a function is called by.
    function _selector(string memory signature) internal pure returns (bytes4) {
        return bytes4(keccak256(bytes(signature)));
    }

    function _isFunction(string memory line) internal pure returns (bool) {
        return bytes(line)[0] != "(" && _ends(line, ")");
    }

    /// @dev The number a line begins with, written `0x...`.
    function _number(string memory line) internal pure returns (uint256 out) {
        bytes memory text = bytes(line);
        for (uint256 i = 2; i < text.length && text[i] != " "; ++i) {
            uint256 c = uint8(text[i]);
            out = 16 * out + (c > 0x60 ? c - 87 : c - 48);
        }
    }

    /// @dev The lines of a text, without the empty ones.
    function _lines(string memory text) internal pure returns (string[] memory out) {
        uint256 size = bytes(text).length;
        uint256 n;
        for (uint256 i = _spotOf(text, "\n", 0); i < size; i = _spotOf(text, "\n", i + 1)) ++n;
        out = new string[](n + 1);
        n = 0;
        for (uint256 from; from < size;) {
            uint256 i = _spotOf(text, "\n", from);
            if (i > from) out[n++] = _cut(text, from, i);
            from = i + 1;
        }
        assembly {
            mstore(out, n)
        }
    }

    function _cut(string memory text, uint256 from, uint256 to) internal pure returns (string memory) {
        bytes memory out = new bytes(to - from);
        assembly {
            let source := add(add(text, 0x20), from)
            let size := mload(out)
            for { let i := 0 } lt(i, size) { i := add(i, 0x20) } { mstore(add(add(out, 0x20), i), mload(add(source, i))) }
            // The bytes after the last one are zero, as in every text
            mstore(add(add(out, 0x20), size), 0)
        }
        return string(out);
    }

    /// @dev Where a character stands next in a text, from this place on, or the length of the text.
    function _spotOf(string memory text, bytes1 what, uint256 from) internal pure returns (uint256 spot) {
        assembly {
            let size := mload(text)
            let c := byte(0, what)
            spot := from
            for {} and(lt(spot, size), iszero(eq(byte(0, mload(add(add(text, 0x20), spot))), c))) {} { spot := add(spot, 1) }
            if gt(spot, size) { spot := size }
        }
    }

    /// @dev The text before the first of these characters, or all of it.
    function _until(string memory text, bytes1 spot) internal pure returns (string memory) {
        return _cut(text, 0, _spotOf(text, spot, 0));
    }

    /// @dev The text after the first of these characters, or nothing.
    function _after(string memory text, bytes1 spot) internal pure returns (string memory) {
        uint256 i = _spotOf(text, spot, 0);
        return i == bytes(text).length ? "" : _cut(text, i + 1, bytes(text).length);
    }

    /// @dev The last name of a path, and the path without it.
    function _last(string memory path) internal pure returns (string memory) {
        return _cut(path, _slash(path), bytes(path).length);
    }

    function _parent(string memory path) internal pure returns (string memory) {
        uint256 spot = _slash(path);
        return spot == 0 ? "" : _cut(path, 0, spot - 1);
    }

    function _slash(string memory path) internal pure returns (uint256 spot) {
        spot = bytes(path).length;
        while (spot != 0 && bytes(path)[spot - 1] != "/" && bytes(path)[spot - 1] != "\\") --spot;
    }

    function _same(string memory a, string memory b) internal pure returns (bool) {
        return keccak256(bytes(a)) == keccak256(bytes(b));
    }

    function _begins(string memory text, string memory with) internal pure returns (bool) {
        return _standsAt(text, with, 0);
    }

    function _ends(string memory text, string memory with) internal pure returns (bool) {
        return bytes(text).length >= bytes(with).length && _standsAt(text, with, bytes(text).length - bytes(with).length);
    }

    /// @dev Whether these characters stand at this place of a text.
    function _standsAt(string memory text, string memory what, uint256 spot) private pure returns (bool here) {
        if (spot + bytes(what).length > bytes(text).length) return false;
        assembly {
            let size := mload(what)
            here := eq(keccak256(add(add(text, 0x20), spot), size), keccak256(add(what, 0x20), size))
        }
    }

    function _contains(string memory text, string memory what) internal pure returns (bool) {
        bytes memory all = bytes(text);
        uint256 size = bytes(what).length;
        bytes32 want = keccak256(bytes(what));
        bytes1 first = bytes(what)[0];
        for (uint256 i = _spotOf(text, first, 0); i + size <= all.length; i = _spotOf(text, first, i + 1)) {
            bytes32 got;
            assembly {
                got := keccak256(add(add(all, 0x20), i), size)
            }
            if (got == want) return true;
        }
        return false;
    }

    function _has(string[] memory list, string memory what) internal pure returns (bool) {
        return _place(list, what) != 0;
    }

    function _place(string[] memory list, string memory what) internal pure returns (uint256) {
        for (uint256 i; i < list.length; ++i) if (_same(list[i], what)) return i + 1;
        return 0;
    }

    function _at(uint256[] memory list, uint256 what) internal pure returns (bool) {
        for (uint256 i; i < list.length; ++i) if (list[i] == what) return true;
        return false;
    }

    function _in(address[] memory list, address who) internal pure returns (bool) {
        for (uint256 i; i < list.length; ++i) if (list[i] == who) return true;
        return false;
    }

    function _join(address[] memory a, address[] memory b) internal pure returns (address[] memory out) {
        out = new address[](a.length + b.length);
        for (uint256 i; i < a.length; ++i) out[i] = a[i];
        for (uint256 i; i < b.length; ++i) out[a.length + i] = b[i];
    }

    function _text(string memory a, string memory b) internal pure returns (string memory) {
        return string(abi.encodePacked(a, b));
    }

    function _text(string memory a, string memory b, string memory c) internal pure returns (string memory) {
        return string(abi.encodePacked(a, b, c));
    }

    function _text(string memory a, string memory b, string memory c, string memory d) internal pure returns (string memory) {
        return string(abi.encodePacked(a, b, c, d));
    }

    function _text(string memory a, string memory b, string memory c, string memory d, string memory e) internal pure returns (string memory) {
        return string(abi.encodePacked(a, b, c, d, e));
    }

    /// @dev Four bytes as they are written in a selector.
    function _hex(uint256 number) internal pure returns (string memory) {
        return _digits(number, 8);
    }

    function _account(address who) internal pure returns (string memory) {
        return _digits(uint160(who), 40);
    }

    function _digits(uint256 number, uint256 size) internal pure returns (string memory) {
        bytes memory out = new bytes(size + 2);
        (out[0], out[1]) = ("0", "x");
        for (uint256 i = size + 1; i > 1; --i) {
            out[i] = bytes1(uint8((number & 0xf) + (number & 0xf < 10 ? 48 : 87)));
            number >>= 4;
        }
        return string(out);
    }

    function _decimal(uint256 number) internal pure returns (string memory) {
        uint256 size = 1;
        for (uint256 left = number; left > 9; left /= 10) ++size;
        bytes memory out = new bytes(size);
        for (uint256 i = size; i != 0; --i) {
            out[i - 1] = bytes1(uint8(48 + number % 10));
            number /= 10;
        }
        return string(out);
    }

    /// @dev The 32 bytes from this one on, with zeros where the code has ended, as the EVM reads it.
    function _word(bytes memory code, uint256 spot) internal pure returns (uint256 word) {
        if (spot >= code.length) return 0;
        assembly {
            word := mload(add(add(code, 0x20), spot))
        }
        uint256 left = code.length - spot;
        if (left < 32) word = (word >> (256 - 8 * left)) << (256 - 8 * left);
    }
}
