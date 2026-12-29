// SPDX-License-Identifier: {{LICENCE}}
pragma solidity >=0.8.13 <0.9.0;

/// @dev The cheatcodes of forge this suite calls. All of them read or cut a text: none writes a file, and none runs a program.
interface Reader {
    struct Entry {
        string errorMessage;
        string path;
        uint64 depth;
        bool isDir;
        bool isSymlink;
    }

    function projectRoot() external view returns (string memory);
    function exists(string calldata path) external view returns (bool);
    function readFile(string calldata path) external view returns (string memory);
    function readDir(string calldata path, uint64 depth) external view returns (Entry[] memory);
    function indexOf(string calldata text, string calldata word) external pure returns (uint256);
    function split(string calldata text, string calldata by) external pure returns (string[] memory);
    function trim(string calldata text) external pure returns (string memory);
    function toLowercase(string calldata text) external pure returns (string memory);
    function keyExistsJson(string calldata json, string calldata key) external view returns (bool);
    function parseJsonKeys(string calldata json, string calldata key) external pure returns (string[] memory);
    function parseJsonString(string calldata json, string calldata key) external pure returns (string memory);
    function parseJsonUint(string calldata json, string calldata key) external pure returns (uint256);
    function parseJsonBool(string calldata json, string calldata key) external pure returns (bool);
    function toString(uint256 value) external pure returns (string memory);
}

/**
 * @title  Repository - {{IDS}}: the documents and the settings beside the build
 * @notice These tests deploy nothing. They read the files named below and the build forge has just made, and compare the two. The
 *         question each one answers is the sentence above it.
 * @dev    HOW A TEST DECIDES. Each question has one function that names what is wrong in a text. The test first hands that function
 *         something wrong, and fails when it is not named; then it reads the real files. A file that is missing or empty fails. A name is
 *         looked up as a whole word, and no sentence is compared: a page can be written again and every test stays green, as long as
 *         the names are on it.
 *
 *         WHAT IT MAY READ stands in the line above the contract: each file and each folder by itself, to read and not to write, for
 *         these tests and no other. `foundry.toml` stays as it is. The whole folder (`./`) is better given nowhere: one changed line in
 *         any library a test calls could then read an `.env` file, a keystore or an unpublished finding, and send it away inside the
 *         address of an RPC call, on your machine or on the one that runs your CI.
 *
 *         `repository_tests.py` of the `forkproof` skill wrote this file once, from what the project had that day. It is yours: move
 *         it, rename it, change it. The last line of the comment above a test, `custom:repository`, says which question the test
 *         answers, and is how the skill finds it again.
 */
{{RIGHTS}}
contract {{NAME}} {
    Reader private constant vm = Reader(address(uint160(uint256(keccak256("hevm cheat code")))));

    // ═══════════════════════════════════════════════════════════════════════════════
    // WHERE THIS PROJECT KEEPS THINGS
    // ═══════════════════════════════════════════════════════════════════════════════
    //? built

    /// @dev The folder forge writes the build into.
    string private constant OUT = "{{OUT}}";
    //?
    //? compiler

    /// @dev The compiler `foundry.toml` names. It is written here because no test should read that file: the address of a node in it
    ///      often carries a key.
    string private constant COMPILER = "{{COMPILER}}";
    //?
    //? src

    /// @dev The folders of the contracts.
    function _sources() private pure returns (string[] memory at) {
        {{LIST:SOURCES}}
    }

    /// @dev What stands in those folders and is no contract of the project: files that only tests or scripts use.
    function _apart() private pure returns (string[] memory at) {
        {{LIST:APART}}
    }
    //?
    //? helpers

    /// @dev The folders of test code. No contract is built from a file in them.
    function _helpers() private pure returns (string[] memory at) {
        {{LIST:HELPERS}}
    }
    //?
    //? tests

    /// @dev The folders of the tests.
    function _testFolders() private pure returns (string[] memory at) {
        {{LIST:TESTS}}
    }
    //?
    //? deploy-keys

    /// @dev The folders and the files of the scripts that deploy.
    function _scripts() private pure returns (string[] memory at) {
        {{LIST:SCRIPTS}}
    }
    //?
    //? libraries

    /// @dev The outside code that is compiled into the contracts: the folder of each library.
    function _libraries() private pure returns (string[] memory at) {
        {{LIST:LIBRARIES}}
    }

    /// @dev The file that says which version of it is installed, and the key in that file, in the same order.
    function _versions() private pure returns (string[] memory at, string[] memory key) {
        {{LIST:VERSION_FILES}}
        {{LIST:VERSION_KEYS:key}}
    }

    /// @dev The pages that name the outside code.
    function _libraryPages() private pure returns (string[] memory at) {
        {{LIST:LIBRARY_PAGES}}
    }
    //?
    //? architecture

    /// @dev The pages that show the whole system.
    function _architecture() private pure returns (string[] memory at) {
        {{LIST:ARCHITECTURE}}
    }
    //?
    //? entry-points rules roles

    /// @dev The page that says what the contracts promise, who may call what, and which test holds each rule.
    function _security() private pure returns (string[] memory at) {
        {{LIST:SECURITY}}
    }
    //?
    //? outside-parts

    /// @dev The page that names what the contracts need besides themselves.
    function _dependencies() private pure returns (string[] memory at) {
        {{LIST:DEPENDENCIES}}
    }
    //?
    //? compiler helpers alone libraries

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE BUILD
    // ═══════════════════════════════════════════════════════════════════════════════
    //?
    //? compiler

    /// @notice ID(compiler): one compiler, the one `foundry.toml` names, and one set of settings built every contract.
    /// @dev A build that an older setting left in the folder counts too: `forge clean` takes it out.
    /// @custom:repository compiler
    function test_ID(compiler)_oneCompilerAndOneSetOfSettingsBuiltEveryContract() public view {
        Built[] memory all = _shipped();
        (string memory compiler, string memory settings) = (all[0].compiler, all[0].settings);
        all[0].compiler = "0.0.1+commit.00000000";
        _caught("ID(compiler)", _otherBuild(all));
        all[0].compiler = compiler;
        Built[] memory two = new Built[](2);
        (two[0], two[1]) = (all[0], Built(all[0].name, all[0].file, compiler, string.concat(settings, ", and one more"), true, "", ""));
        _caught("ID(compiler)", _otherBuild(two));
        _none("ID(compiler)", _otherBuild(all));
    }

    /// @dev The contracts another compiler built, or other settings than the first one's.
    function _otherBuild(Built[] memory all) private pure returns (string memory bad) {
        for (uint256 i; i < all.length; ++i) {
            if (!_starts(all[i].compiler, string.concat(COMPILER, "+"))) bad = _add(bad, string.concat(all[i].name, " was built by ", all[i].compiler, ", and this file says ", COMPILER));
            if (!_same(all[i].settings, all[0].settings)) bad = _add(bad, string.concat(all[i].name, " was built with ", all[i].settings, ", and ", all[0].name, " with ", all[0].settings));
        }
    }
    //?
    //? helpers

    /// @notice ID(helpers): no contract has a test, a mock, a test library or a console compiled into it.
    /// @custom:repository helpers
    function test_ID(helpers)_noTestCodeIsCompiledIntoAContract() public view {
        _caught("ID(helpers)", _testCode("lib/forge-std/src/console.sol"));
        _caught("ID(helpers)", _testCode("src/mocks/Coin.sol"));
        Built[] memory all = _shipped();
        string memory bad;
        for (uint256 i; i < all.length; ++i) {
            string[] memory from = vm.split(all[i].deployed ? all[i].sources : "", "\n");
            for (uint256 j; j < from.length; ++j) {
                string memory one = _testCode(from[j]);
                if (bytes(one).length != 0) bad = _add(bad, string.concat(all[i].name, " is built from ", one));
            }
        }
        _none("ID(helpers)", bad);
    }

    /// @dev The path, when it is one of test code: by the folders of this project, or by a name that says so.
    function _testCode(string memory path) private pure returns (string memory) {
        string[] memory ours = _helpers();
        for (uint256 i; i < ours.length; ++i) if (_starts(path, ours[i])) return path;
        string[10] memory words = ["forge-std", "ds-test", "hardhat/", "console.sol", "console2.sol", ".t.sol", "/test/", "/tests/", "/mock/", "/mocks/"];
        string memory low = string.concat("/", vm.toLowercase(path));
        for (uint256 i; i < words.length; ++i) if (_holds(low, words[i])) return path;
        return "";
    }
    //?
    //? alone

    /// @notice ID(alone): every line that is compiled into a contract stands in the project's own folders: no outside library is part of it.
    /// @custom:repository alone
    function test_ID(alone)_noOutsideCodeIsCompiledIntoAContract() public view {
        _caught("ID(alone)", _outside("lib/some-library/src/Thing.sol", _sources()));
        Built[] memory all = _shipped();
        string memory bad;
        for (uint256 i; i < all.length; ++i) {
            string[] memory from = vm.split(all[i].deployed ? all[i].sources : "", "\n");
            for (uint256 j; j < from.length; ++j) {
                string memory one = bytes(from[j]).length == 0 ? "" : _outside(from[j], _sources());
                if (bytes(one).length != 0) bad = _add(bad, string.concat(all[i].name, " is built from ", one, ": name the library and its version, with repository_tests.py"));
            }
        }
        _none("ID(alone)", bad);
    }
    //?
    //? libraries

    /// @notice ID(libraries): every outside library that is compiled into a contract is named in the documents with the version that is installed.
    /// @custom:repository libraries
    function test_ID(libraries)_theDocumentsNameEveryLibraryWithItsVersion() public view {
        string memory page = _pages(_libraryPages());
        _caught("ID(libraries)", _unnamed(page, _libraries()[0], "987.654.321"));
        _caught("ID(libraries)", _outside("lib/some-library/src/Thing.sol", _libraries()));
        string memory bad;
        (string[] memory file, string[] memory key) = _versions();
        for (uint256 i; i < file.length; ++i) {
            string memory version = _version(vm.parseJsonString(_read(file[i]), key[i]));
            string memory one = _unnamed(page, _libraries()[i], version);
            if (bytes(one).length != 0) bad = _add(bad, one);
        }
        Built[] memory all = _shipped();
        for (uint256 i; i < all.length; ++i) {
            string[] memory from = vm.split(all[i].deployed ? all[i].sources : "", "\n");
            for (uint256 j; j < from.length; ++j) {
                if (bytes(from[j]).length != 0 && bytes(_outside(from[j], _sources())).length != 0 && bytes(_outside(from[j], _libraries())).length != 0) {
                    bad = _add(bad, string.concat(all[i].name, " is built from ", from[j], ", which is in no library this test knows"));
                }
            }
        }
        _none("ID(libraries)", bad);
    }

    /// @dev What is missing when no line and no paragraph of the page holds both the name of the library and its version.
    function _unnamed(string memory page, string memory folder, string memory version) private pure returns (string memory) {
        string[] memory parts = vm.split(folder, "/");
        string memory name = parts[parts.length - 1];
        string memory letters = _letters(vm.toLowercase(name));
        string[] memory blocks = vm.split(page, "\n\n");
        for (uint256 i; i < blocks.length; ++i) {
            // a row of a table speaks of one library, and a paragraph as a whole
            string[] memory lines = _starts(vm.trim(blocks[i]), "|") ? vm.split(blocks[i], "\n") : vm.split(blocks[i], "\n\n");
            for (uint256 j; j < lines.length; ++j) {
                if (_holds(lines[j], version) && _holds(_letters(vm.toLowercase(lines[j])), letters)) return "";
            }
        }
        return string.concat(folder, " is installed at ", version, ", and no page names the two together");
    }

    /// @dev A version without the `v` of its tag; of a commit, the first seven letters.
    function _version(string memory said) private pure returns (string memory) {
        bytes memory b = bytes(said);
        _must(b.length != 0, "a version is empty");
        if (b.length == 40) return _slice(said, 0, 7);
        return b[0] == "v" ? _slice(said, 1, b.length) : said;
    }

    /// @dev The text without anything but letters and digits: `OpenZeppelin Contracts` and `openzeppelin-contracts` are one name.
    function _letters(string memory text) private pure returns (string memory) {
        bytes memory b = bytes(text);
        bytes memory kept = new bytes(b.length);
        uint256 n;
        for (uint256 i; i < b.length; ++i) {
            if ((b[i] >= "a" && b[i] <= "z") || (b[i] >= "A" && b[i] <= "Z") || (b[i] >= "0" && b[i] <= "9")) kept[n++] = b[i];
        }
        return _slice(string(kept), 0, n);
    }
    //?
    //? alone libraries

    /// @dev The path, when it is in none of these folders.
    function _outside(string memory path, string[] memory folders) private pure returns (string memory) {
        for (uint256 i; i < folders.length; ++i) if (_starts(path, string.concat(folders[i], "/"))) return "";
        return path;
    }
    //?
    //? licence leftovers

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE SOURCES
    // ═══════════════════════════════════════════════════════════════════════════════
    //?
    //? licence

    /// @notice ID(licence): every file of the contracts states its licence.
    /// @custom:repository licence
    function test_ID(licence)_everyFileOfTheContractsStatesItsLicence() public view {
        _must(!_licensed("pragma solidity ^0.8.0;"), "ID(licence): control, a file without a licence is seen");
        _must(!_licensed("// SPDX-License-Identifier:\npragma solidity ^0.8.0;"), "ID(licence): control, a licence that is left empty is seen");
        string[] memory files = _contracts();
        string memory bad;
        for (uint256 i; i < files.length; ++i) if (!_licensed(_read(files[i]))) bad = _add(bad, files[i]);
        _none("ID(licence)", bad);
    }

    function _licensed(string memory text) private pure returns (bool) {
        string[] memory parts = vm.split(text, "SPDX-License-Identifier:");
        return parts.length > 1 && bytes(vm.trim(vm.split(parts[1], "\n")[0])).length != 0;
    }
    //?
    //? leftovers

    /// @notice ID(leftovers): no file of the contracts holds a mark of work that is not done.
    /// @custom:repository leftovers
    function test_ID(leftovers)_noOpenTaskIsLeftInTheContracts() public view {
        _caught("ID(leftovers)", _tasks("uint256 a; // TODO: round up"));
        _none("ID(leftovers)", _tasks("uint256 TODOS; // no mark: the word is another one"));
        string[] memory files = _contracts();
        string memory bad;
        for (uint256 i; i < files.length; ++i) {
            string memory one = _tasks(_read(files[i]));
            if (bytes(one).length != 0) bad = _add(bad, string.concat(files[i], " holds", one));
        }
        _none("ID(leftovers)", bad);
    }

    function _tasks(string memory text) private view returns (string memory bad) {
        string[4] memory words = ["TODO", "FIXME", "HACK", "XXX"];
        for (uint256 i; i < words.length; ++i) if (this.has(text, words[i])) bad = string.concat(bad, " ", words[i]);
    }
    //?
    //? architecture entry-points outside-parts rules roles

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE DOCUMENTS
    // ═══════════════════════════════════════════════════════════════════════════════
    //?
    //? architecture

    /// @notice ID(architecture): the architecture page names every contract of the build.
    /// @custom:repository architecture
    function test_ID(architecture)_theArchitecturePageNamesEveryContract() public view {
        string memory page = _pages(_architecture());
        _caught("ID(architecture)", this.absent(page, _list("NoContractHasThisName")));
        Built[] memory all = _shipped();
        string[] memory names = new string[](all.length);
        for (uint256 i; i < all.length; ++i) if (all[i].deployed) names[i] = all[i].name;
        _none("ID(architecture)", this.absent(page, names));
    }
    //?
    //? entry-points

    /// @notice ID(entry-points): the security page names, as code, every function of the build that can change state.
    /// @custom:repository entry-points
    function test_ID(entry-points)_theSecurityPageNamesEveryFunctionThatChangesState() public view {
        string memory code = _code(_pages(_security()));
        _caught("ID(entry-points)", this.absent(code, _list("noFunctionHasThisName")));
        string[] memory files = _contracts();
        for (uint256 i; i < files.length; ++i) files[i] = this.changes(files[i]);
        string memory names = _join(files, "");
        _must(bytes(names).length != 0, "ID(entry-points): the build has no function that changes state, so nothing was compared");
        _none("ID(entry-points)", this.absent(code, vm.split(names, "\n")));
    }

    /// @dev The functions that can change state of every contract of one file, by name, one on a line. External: the memory it
    ///      reads the build into is given back when it returns.
    function changes(string calldata file) external view returns (string memory names) {
        string[] memory metas = _metadata(file);
        for (uint256 i; i < metas.length; ++i) {
            if (bytes(metas[i]).length == 0) continue;
            for (uint256 j;; ++j) {
                string memory at = string.concat(".output.abi[", vm.toString(j), "]");
                if (!vm.keyExistsJson(metas[i], at)) break;
                if (!_same(vm.parseJsonString(metas[i], string.concat(at, ".type")), "function")) continue;
                string memory how = vm.parseJsonString(metas[i], string.concat(at, ".stateMutability"));
                if (_same(how, "nonpayable") || _same(how, "payable")) names = string.concat(names, vm.parseJsonString(metas[i], string.concat(at, ".name")), "\n");
            }
        }
    }
    //?
    //? outside-parts

    /// @notice ID(outside-parts): the dependency page names every interface of the project's own files that no contract of the project implements.
    /// @dev Such an interface is how a contract speaks to code that is not its own: a token, a feed, another protocol.
    /// @custom:repository outside-parts
    function test_ID(outside-parts)_theDependencyPageNamesEveryOutsidePart() public view {
        string memory page = _pages(_dependencies());
        _caught("ID(outside-parts)", this.absent(page, _list("INobodyHasThisName")));
        Built[] memory all = _shipped();
        string[] memory names = new string[](all.length);
        uint256 read;
        for (uint256 i; i < all.length; ++i) {
            if (all[i].deployed || bytes(all[i].methods).length == 0 || _own(all[i].methods, all)) continue;
            names[read++] = all[i].name;
        }
        _must(read != 0, "ID(outside-parts): the project declares no interface of an outside part, so nothing was compared");
        _none("ID(outside-parts)", this.absent(page, names));
    }

    /// @dev Does one contract of the project answer every function of the interface?
    function _own(string memory methods, Built[] memory all) private pure returns (bool) {
        string[] memory asked = vm.split(methods, "\n");
        for (uint256 i; i < all.length; ++i) {
            if (!all[i].deployed) continue;
            string memory has_ = string.concat("\n", all[i].methods, "\n");
            uint256 n;
            for (uint256 j; j < asked.length; ++j) if (_holds(has_, string.concat("\n", asked[j], "\n"))) ++n;
            if (n == asked.length) return true;
        }
        return false;
    }
    //?
    //? rules

    /// @notice ID(rules): every rule of the security page that has a number names a test that exists.
    /// @dev A rule is a row whose first cell is an id, in a table with a column for what holds it. A row that no test can hold says
    ///      `no test` and why.
    /// @custom:repository rules
    function test_ID(rules)_everyRuleNamesATestThatExists() public view {
        string memory names = _testNames();
        (string memory bad, uint256 read) = _rules("| Id | Rule | Held by |\n| --- | --- | --- |\n| R-1 | a rule | `noTestHasThisName` |\n", names);
        _caught("ID(rules)", bad);
        (bad, read) = _rules(_pages(_security()), names);
        _must(read != 0, "ID(rules): no rule was found in the security page, so nothing was compared");
        _none("ID(rules)", bad);
    }

    function _rules(string memory page, string memory names) private pure returns (string memory bad, uint256 read) {
        string[] memory lines = vm.split(page, "\n");
        bool table;
        bool held;
        for (uint256 i; i < lines.length; ++i) {
            string memory line = vm.trim(lines[i]);
            if (!_starts(line, "|")) {
                table = false;
                continue;
            }
            if (!table) {
                string memory head = vm.toLowercase(line);
                (table, held) = (true, _holds(head, "test") || _holds(head, "held") || _holds(head, "checked") || _holds(head, "campaign"));
                continue;
            }
            string memory id = _cell(line, 1);
            if (!held || !_isId(id)) continue;
            ++read;
            if (_holds(vm.toLowercase(line), "no test")) continue;
            string[] memory code = vm.split(line, "`");
            bool found;
            for (uint256 j = 1; j < code.length && !found; j += 2) found = _isTest(names, code[j]);
            if (!found) bad = _add(bad, string.concat(id, " names no test of the test folders"));
        }
    }

    /// @dev Letters, then a number: `G-1`, `INV3`.
    function _isId(string memory text) private pure returns (bool) {
        bytes memory b = bytes(text);
        uint256 i;
        while (i < b.length && _letter(b[i]) && !(b[i] >= "0" && b[i] <= "9")) ++i;
        if (i == 0 || i > 12) return false;
        if (i < b.length && b[i] == "-") ++i;
        uint256 first = i;
        while (i < b.length && b[i] >= "0" && b[i] <= "9") ++i;
        return i > first && b.length - i <= 1;
    }

    /// @dev A test is named by its whole name or by the id inside it: `test_AB1_whatItSays` or `AB1`.
    function _isTest(string memory names, string memory word) private pure returns (bool) {
        word = vm.trim(vm.split(string.concat(word, "("), "(")[0]);
        if (bytes(word).length == 0) return false;
        return _holds(names, string.concat("|", word, "|")) || _holds(names, string.concat("_", word, "_")) || _holds(names, string.concat("_", word, "|"));
    }

    function _testNames() private view returns (string memory names) {
        string[] memory files = _files(_testFolders(), ".sol");
        for (uint256 i; i < files.length; ++i) files[i] = this.namesIn(files[i]);
        names = _join(files, "");
        _must(bytes(names).length != 0, "ID(rules): no test was found in the test folders");
    }

    /// @dev The names of the tests of one file, each between two bars.
    function namesIn(string calldata file) external view returns (string memory) {
        string[] memory parts = vm.split(vm.readFile(file), "function ");
        parts[0] = "";
        for (uint256 i = 1; i < parts.length; ++i) {
            string memory name = vm.split(parts[i], "(")[0];
            bool test = _starts(name, "test") || _starts(name, "invariant") || _starts(name, "statefulFuzz") || _starts(name, "check_") || _starts(name, "prove_");
            parts[i] = test ? string.concat("|", name, "|") : "";
        }
        return _join(parts, "");
    }
    //?
    //? roles

    /// @notice ID(roles): the security page says of every role what it can do and what it cannot.
    /// @custom:repository roles
    function test_ID(roles)_thePageSaysWhatEachRoleCanDoAndWhatItCannot() public view {
        (string memory bad, uint256 read) = _roles("| Actor | Can | Cannot |\n| --- | --- | --- |\n| Owner | set the fee | |\n");
        _caught("ID(roles)", bad);
        (bad, read) = _roles(_pages(_security()));
        _must(read != 0, "ID(roles): no table with a column `Can` and a column `Cannot` was found, so nothing was compared");
        _none("ID(roles)", bad);
    }

    function _roles(string memory page) private pure returns (string memory bad, uint256 read) {
        string[] memory lines = vm.split(page, "\n");
        (uint256 can, uint256 cannot) = (0, 0);
        bool table;
        for (uint256 i; i < lines.length; ++i) {
            string memory line = vm.trim(lines[i]);
            if (!_starts(line, "|")) {
                (table, can, cannot) = (false, 0, 0);
                continue;
            }
            if (!table) {
                table = true;
                uint256 cells = vm.split(line, "|").length;
                for (uint256 j = 1; j + 1 < cells; ++j) {
                    string memory head = vm.toLowercase(_cell(line, j));
                    if (_starts(head, "cannot") || _starts(head, "can not") || _starts(head, "can never")) cannot = j;
                    else if (_starts(head, "can")) can = j;
                }
                continue;
            }
            if (can == 0 || cannot == 0 || _starts(line, "| -") || _starts(line, "|-") || _starts(line, "|:") || _starts(line, "| :")) continue;
            ++read;
            if (!_said(_cell(line, can))) bad = _add(bad, string.concat("what ", _cell(line, 1), " can do is not written"));
            if (!_said(_cell(line, cannot))) bad = _add(bad, string.concat("what ", _cell(line, 1), " cannot do is not written"));
        }
    }

    /// @dev Three letters or more, and no answer that is still to come.
    function _said(string memory cell) private pure returns (bool) {
        return bytes(cell).length > 2 && !_holds(vm.toLowercase(cell), "not answered yet");
    }
    //?
    //? rules roles

    /// @dev One cell of a row, without the marks around it. The first one is 1.
    function _cell(string memory line, uint256 at) private pure returns (string memory) {
        string[] memory cells = vm.split(line, "|");
        if (at >= cells.length) return "";
        bytes memory b = bytes(vm.trim(cells[at]));
        (uint256 a, uint256 z) = (0, b.length);
        while (a < z && (b[a] == "`" || b[a] == "*")) ++a;
        while (z > a && (b[z - 1] == "`" || b[z - 1] == "*")) --z;
        return _slice(string(b), a, z);
    }
    //?
    //? switched-off live-block deploy-keys

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE TESTS AND THE SCRIPTS
    // ═══════════════════════════════════════════════════════════════════════════════
    //?
    //? switched-off

    /// @notice ID(switched-off): no test is switched off without a reason beside it or above its function, in a comment, or empty.
    /// @custom:repository switched-off
    function test_ID(switched-off)_noTestIsSwitchedOffInSilence() public view {
        // the marks are put together here, so that this file holds none of them
        string memory skip = string.concat("vm", ".skip(true);");
        string memory named = string.concat("function ", "test_aPayment() public ");
        _caught("ID(switched-off)", _off(skip));
        _caught("ID(switched-off)", _off(string.concat("// ", named, "{ pay(); }")));
        _caught("ID(switched-off)", _off(string.concat("/*\n", named, "{ pay(); }\n*/")));
        _caught("ID(switched-off)", _off(string.concat(named, "{}")));
        _caught("ID(switched-off)", _off(string.concat("function x", "test_aPayment() public {")));
        _caught("ID(switched-off)", _off(string.concat("/// @notice A payment lands.\n", named, "{\n", skip, "\npay(); }")));
        _none("ID(switched-off)", _off(string.concat("// the chain has no such token yet\n", skip, "\n", named, "{ pay(); }")));
        _none("ID(switched-off)", _off(string.concat("/// @notice A payment lands. Skipped where the chain has no such token.\n", named, "{\nif (none()) {\n", skip, "\n} pay(); }")));
        _none("ID(switched-off)", _off(string.concat("emit log_string(\"the chain has no such token yet\");\n", skip)));
        _none("ID(switched-off)", _off(string.concat("found = holds(text, \"function x", "test_\");")));
        string[] memory files = _files(_testFolders(), ".sol");
        string memory bad;
        for (uint256 i; i < files.length; ++i) {
            string memory one = this.off(files[i]);
            if (bytes(one).length != 0) bad = _add(bad, string.concat(files[i], one));
        }
        _none("ID(switched-off)", bad);
    }

    function off(string calldata file) external view returns (string memory) {
        return _off(vm.readFile(file));
    }

    function _off(string memory text) private pure returns (string memory bad) {
        uint256[] memory at = _places(text, string.concat("vm", ".skip("));
        for (uint256 i; i < at.length; ++i) {
            (string memory line, string memory above) = _around(text, at[i]);
            if (!_comment(line) && !_holds(line, "//") && !_holds(line, "\"") && !_comment(above) && !_printed(above) && !_told(text, at[i])) bad = _add(bad, string.concat(_number(text, at[i]), " skips a test and gives no reason"));
        }
        string[2] memory open = [string.concat("function ", "test"), string.concat("function ", "invariant")];
        for (uint256 k; k < 2; ++k) {
            at = _places(text, open[k]);
            for (uint256 i; i < at.length; ++i) if (_commented(bytes(text), at[i])) bad = _add(bad, string.concat(_number(text, at[i]), " is a test in a comment"));
        }
        string[] memory parts = vm.split(text, "*/");
        uint256 end;
        for (uint256 i; i + 1 < parts.length; ++i) {
            uint256 from = vm.indexOf(parts[i], "/*");
            string memory inside = from == type(uint256).max ? "" : _slice(parts[i], from, bytes(parts[i]).length);
            if (_holds(inside, open[0]) && _holds(inside, "{")) bad = _add(bad, string.concat(_number(text, end + from + vm.indexOf(inside, open[0])), " is a test in a comment"));
            end += bytes(parts[i]).length + 2;
        }
        string[2] memory nothing = [string.concat("{", "}"), string.concat("{ ", "}")];
        for (uint256 k; k < 2; ++k) {
            at = _places(text, nothing[k]);
            for (uint256 i; i < at.length; ++i) {
                (string memory line,) = _around(text, at[i]);
                if (_starts(line, open[0]) && !_starts(line, "function test()") && _ends(line, nothing[k])) bad = _add(bad, string.concat(_number(text, at[i]), " is a test that does nothing"));
            }
        }
        string[3] memory named = [string.concat("function x", "test"), string.concat("function skip", "_test"), string.concat("function disabled", "_test")];
        for (uint256 k; k < 3; ++k) {
            at = _places(text, named[k]);
            for (uint256 i; i < at.length; ++i) {
                // the word in a text, of a test that looks for it, is no function
                (string memory line,) = _around(text, at[i]);
                if (_starts(line, named[k])) bad = _add(bad, string.concat(_number(text, at[i]), " is a test whose name keeps it from running"));
            }
        }
    }

    /// @dev Is the line one that prints a text?
    function _printed(string memory line) private pure returns (bool) {
        return _holds(line, "\"") && (_starts(line, "emit ") || _starts(line, "console"));
    }

    /// @dev Does the comment above the function that this place stands in say that it is skipped?
    function _told(string memory text, uint256 at) private pure returns (bool) {
        string[] memory lines = vm.split(_slice(text, 0, at), "\n");
        uint256 i = lines.length;
        while (i != 0 && !_starts(vm.trim(lines[i - 1]), "function ")) --i;
        for (; i > 1; --i) {
            string memory line = vm.trim(lines[i - 2]);
            if (!_comment(line)) return false;
            if (_holds(vm.toLowercase(line), "skip")) return true;
        }
        return false;
    }

    /// @dev Does the place stand right behind the two bars of a comment? Behind three of them it stands in the text about a function.
    function _commented(bytes memory b, uint256 at) private pure returns (bool) {
        while (at != 0 && (b[at - 1] == " " || b[at - 1] == "\t")) --at;
        return at > 1 && b[at - 1] == "/" && b[at - 2] == "/" && (at == 2 || b[at - 3] != "/");
    }
    //?
    //? live-block

    /// @notice ID(live-block): every test that reads a live chain reads it at a block it names.
    /// @custom:repository live-block
    function test_ID(live-block)_everyTestOnALiveChainNamesItsBlock() public view {
        string memory open = string.concat("createSelect", "Fork(");
        _caught("ID(live-block)", _newest(string.concat("vm.", open, "vm.rpcUrl(\"main\"));")));
        _none("ID(live-block)", _newest(string.concat("vm.", open, "vm.rpcUrl(\"main\"), 19_000_000);")));
        string[] memory files = _files(_testFolders(), ".sol");
        string memory bad;
        uint256 read;
        for (uint256 i; i < files.length; ++i) {
            (string memory one, bool live) = this.newest(files[i]);
            if (live) ++read;
            if (bytes(one).length != 0) bad = _add(bad, string.concat(files[i], one));
        }
        _must(read != 0, "ID(live-block): no test reads a live chain, so nothing was compared");
        _none("ID(live-block)", bad);
    }

    function newest(string calldata file) external view returns (string memory bad, bool live) {
        string memory text = vm.readFile(file);
        return (_newest(text), _holds(text, string.concat("createSelect", "Fork(")) || _holds(text, string.concat("create", "Fork(")));
    }

    /// @dev The forks of a text that take the newest block: one argument, and no block set later in the file. A declaration is no call.
    function _newest(string memory text) private pure returns (string memory bad) {
        if (_holds(text, string.concat("roll", "Fork("))) return "";
        string[2] memory open = [string.concat("createSelect", "Fork("), string.concat("create", "Fork(")];
        for (uint256 k; k < 2; ++k) {
            uint256[] memory at = _places(text, open[k]);
            for (uint256 i; i < at.length; ++i) {
                (string memory line,) = _around(text, at[i]);
                if (!_comment(line) && !_two(bytes(text), at[i] + bytes(open[k]).length) && !_holds(line, string.concat("function ", open[k]))) bad = _add(bad, string.concat(_number(text, at[i]), " reads the newest block"));
            }
        }
    }

    /// @dev Does the call whose arguments begin at this place have two of them or more?
    function _two(bytes memory b, uint256 at) private pure returns (bool) {
        uint256 deep = 1;
        for (uint256 i = at; i < b.length && deep != 0; ++i) {
            if (b[i] == "(") ++deep;
            else if (b[i] == ")") --deep;
            else if (b[i] == "," && deep == 1) return true;
        }
        return false;
    }
    //?
    //? deploy-keys

    /// @notice ID(deploy-keys): no script that deploys reads a private key or runs an outside program.
    /// @custom:repository deploy-keys
    function test_ID(deploy-keys)_noScriptReadsAKeyOrRunsAProgram() public view {
        _caught("ID(deploy-keys)", _keys("uint256 k = vm.envUint(\"PRIVATE_KEY\");"));
        _caught("ID(deploy-keys)", _keys(string.concat("bytes memory got = vm", ".ffi(command);")));
        _none("ID(deploy-keys)", _keys("// the private key stays in the keystore\nvm.startBroadcast();"));
        string[] memory files = _files(_scripts(), "");
        string memory bad;
        uint256 read;
        for (uint256 i; i < files.length; ++i) {
            if (!_script(files[i])) continue;
            ++read;
            string memory one = this.keys(files[i]);
            if (bytes(one).length != 0) bad = _add(bad, string.concat(files[i], one));
        }
        _must(read != 0, "ID(deploy-keys): no script was found, so nothing was read");
        _none("ID(deploy-keys)", bad);
    }

    function _script(string memory path) private pure returns (bool) {
        string[7] memory ends = [".sol", ".js", ".ts", ".mjs", ".cjs", ".sh", ".py"];
        for (uint256 i; i < ends.length; ++i) if (_ends(path, ends[i])) return true;
        return false;
    }

    function keys(string calldata file) external view returns (string memory) {
        return _keys(vm.readFile(file));
    }

    function _keys(string memory text) private pure returns (string memory bad) {
        string[9] memory words = ["private_key", "privatekey", "private-key", "mnemonic", "seed_phrase", "seedphrase", "derivekey(", "rememberkey(", ".ffi("];
        string[] memory lines = vm.split(vm.toLowercase(text), "\n");
        for (uint256 i; i < lines.length; ++i) {
            string memory line = vm.trim(lines[i]);
            if (_comment(line) || _starts(line, "#")) continue;
            for (uint256 j; j < words.length; ++j) {
                if (_holds(line, words[j])) bad = _add(bad, string.concat("line ", vm.toString(i + 1), " holds `", words[j], "`"));
            }
        }
    }
    //?

    // ═══════════════════════════════════════════════════════════════════════════════
    // READING
    // ═══════════════════════════════════════════════════════════════════════════════
    //? built

    /// @dev One contract of the build. `deployed` is false for an interface and for an abstract contract: they have no code of their own.
    struct Built {
        string name;
        string file;
        string compiler;
        string settings;
        bool deployed;
        string sources;
        string methods;
    }

    /// @dev Every contract, library and interface of the project's own files, as forge built them.
    function _shipped() private view returns (Built[] memory all) {
        string[] memory files = _contracts();
        Built[][] memory by = new Built[][](files.length);
        uint256 n;
        for (uint256 i; i < files.length; ++i) {
            by[i] = this.built(files[i]);
            n += by[i].length;
        }
        _must(n != 0, string.concat("nothing of the contracts was found in ", OUT, "/: run forge build"));
        all = new Built[](n);
        n = 0;
        for (uint256 i; i < by.length; ++i) for (uint256 j; j < by[i].length; ++j) all[n++] = by[i][j];
    }

    /// @dev What forge built from one file. External: the memory it reads the build into is given back when it returns.
    function built(string calldata file) external view returns (Built[] memory all) {
        string[] memory at = _artifacts(file);
        string memory code = vm.readFile(file);
        uint256 n;
        all = new Built[](at.length);
        for (uint256 i; i < at.length; ++i) {
            string memory json = vm.readFile(at[i]);
            string memory meta = _metaOf(json, file, code);
            if (bytes(meta).length == 0) continue;
            string[] memory methods = vm.keyExistsJson(json, ".methodIdentifiers") ? vm.parseJsonKeys(json, ".methodIdentifiers") : new string[](0);
            all[n++] = Built(
                vm.parseJsonString(meta, string.concat(".settings.compilationTarget['", file, "']")),
                file,
                vm.parseJsonString(meta, ".compiler.version"),
                _settings(meta),
                bytes(vm.parseJsonString(json, ".bytecode.object")).length > 2,
                _join(vm.parseJsonKeys(meta, ".sources"), "\n"),
                _join(methods, "\n")
            );
        }
        assembly ("memory-safe") {
            mstore(all, n) // the places that stayed empty are cut off
        }
        _found(n, file);
    }

    /// @dev A file whose contracts are not in the build was compared with nothing, so it is no pass.
    function _found(uint256 n, string memory file) private view {
        if (n == 0 && _declares(vm.readFile(file))) _fail(string.concat("the build has nothing of ", file, ": run forge build. When that does not help, no test and no contract imports the file"));
    }

    function _settings(string memory meta) private view returns (string memory) {
        return string.concat(
            vm.keyExistsJson(meta, ".settings.optimizer.enabled") && vm.parseJsonBool(meta, ".settings.optimizer.enabled") ? "the optimizer on" : "the optimizer off",
            vm.keyExistsJson(meta, ".settings.optimizer.runs") ? string.concat(" (", vm.toString(vm.parseJsonUint(meta, ".settings.optimizer.runs")), " runs)") : "",
            vm.keyExistsJson(meta, ".settings.viaIR") && vm.parseJsonBool(meta, ".settings.viaIR") ? ", via IR" : "",
            vm.keyExistsJson(meta, ".settings.evmVersion") ? string.concat(", for ", vm.parseJsonString(meta, ".settings.evmVersion")) : ""
        );
    }

    /// @dev The files of the build that may hold the contracts of one source. Two sources of one name are kept apart by their folders.
    function _artifacts(string memory file) private view returns (string[] memory at) {
        string[] memory parts = vm.split(file, "/");
        string[] memory found = new string[](512);
        uint256 n;
        string memory path;
        for (uint256 i = parts.length; i != 0; --i) {
            path = bytes(path).length == 0 ? parts[i - 1] : string.concat(parts[i - 1], "/", path);
            string memory folder = string.concat(OUT, "/", path);
            if (!vm.exists(folder)) continue;
            Reader.Entry[] memory entries = vm.readDir(folder, 1);
            for (uint256 j; j < entries.length && n < found.length; ++j) if (_ends(entries[j].path, ".json")) found[n++] = entries[j].path;
        }
        at = new string[](n);
        for (uint256 i; i < n; ++i) at[i] = found[i];
    }

    /// @dev What the compiler wrote about a contract, when it was built from this file and the file still declares it; else nothing. Forge
    ///      leaves the build of a contract that was renamed or taken out where it is.
    function _metaOf(string memory json, string memory file, string memory code) private view returns (string memory meta) {
        if (!vm.keyExistsJson(json, ".rawMetadata")) return "";
        meta = vm.parseJsonString(json, ".rawMetadata");
        if (bytes(meta).length == 0) return "";
        string[] memory target = vm.parseJsonKeys(meta, ".settings.compilationTarget");
        if (target.length != 1 || !_same(target[0], file)) return "";
        string memory name = vm.parseJsonString(meta, string.concat(".settings.compilationTarget['", file, "']"));
        return this.has(code, string.concat("contract ", name)) || this.has(code, string.concat("library ", name)) || this.has(code, string.concat("interface ", name)) ? meta : "";
    }

    /// @dev Does the file declare a contract, a library or an interface? One that holds only errors or constants has no build.
    function _declares(string memory text) private pure returns (bool) {
        string[] memory lines = vm.split(text, "\n");
        for (uint256 i; i < lines.length; ++i) {
            string memory line = vm.trim(lines[i]);
            if (_starts(line, "contract ") || _starts(line, "abstract contract ") || _starts(line, "library ") || _starts(line, "interface ")) return true;
        }
        return false;
    }
    //?
    //? entry-points

    /// @dev What the compiler wrote about each contract of one file that has code of its own.
    function _metadata(string memory file) private view returns (string[] memory metas) {
        string[] memory at = _artifacts(file);
        string memory code = vm.readFile(file);
        metas = new string[](at.length);
        uint256 n;
        for (uint256 i; i < at.length; ++i) {
            string memory json = vm.readFile(at[i]);
            string memory meta = _metaOf(json, file, code);
            if (bytes(meta).length != 0) ++n;
            if (bytes(meta).length != 0 && bytes(vm.parseJsonString(json, ".bytecode.object")).length > 2) metas[i] = meta;
        }
        _found(n, file);
    }
    //?
    //? src

    /// @dev The Solidity files of the contracts, without the ones that only tests or scripts use.
    function _contracts() private view returns (string[] memory files) {
        string[] memory all = _files(_sources(), ".sol");
        string[] memory apart = _apart();
        uint256 n;
        for (uint256 i; i < all.length; ++i) {
            bool ours = !_ends(all[i], ".t.sol") && !_ends(all[i], ".s.sol");
            for (uint256 j; j < apart.length; ++j) if (_starts(all[i], apart[j])) ours = false;
            if (ours) all[n++] = all[i];
        }
        _must(n != 0, "no file of the contracts was found");
        files = new string[](n);
        for (uint256 i; i < n; ++i) files[i] = all[i];
    }
    //?
    //? files

    /// @dev Every file whose name ends so in these folders, as a path from the root of the project. A path of one file is that file.
    function _files(string[] memory folders, string memory end) private view returns (string[] memory files) {
        uint256 root = bytes(vm.projectRoot()).length + 1;
        uint256 n;
        for (uint256 pass; pass < 2; ++pass) {
            if (pass == 1) files = new string[](n);
            n = 0;
            for (uint256 i; i < folders.length; ++i) {
                if (_isFile(folders[i])) {
                    if (pass == 1) files[n] = folders[i];
                    ++n;
                    continue;
                }
                Reader.Entry[] memory entries = vm.readDir(folders[i], 16);
                for (uint256 j; j < entries.length; ++j) {
                    if (entries[j].isDir || !_ends(entries[j].path, end)) continue;
                    if (pass == 1) files[n] = _slice(entries[j].path, root, bytes(entries[j].path).length);
                    ++n;
                }
            }
        }
        _must(n != 0, string.concat("no file was found in ", folders[0]));
    }

    /// @dev A path whose last part has an ending names a file.
    function _isFile(string memory path) private pure returns (bool) {
        string[] memory parts = vm.split(path, "/");
        return _holds(parts[parts.length - 1], ".");
    }
    //?
    //? pages

    /// @dev The text of these pages, one after the other.
    function _pages(string[] memory at) private view returns (string memory text) {
        for (uint256 i; i < at.length; ++i) text = string.concat(text, _read(at[i]), "\n\n");
    }

    //?
    //? read

    /// @dev The text of a file. An empty one is no answer to anything.
    function _read(string memory path) private view returns (string memory text) {
        text = vm.readFile(path);
        _must(bytes(vm.trim(text)).length != 0, string.concat(path, " is empty"));
    }
    //?
    //? architecture entry-points outside-parts

    /// @dev The names the text does not hold as whole words. External: the text is then read where it stands and not copied for each name.
    function absent(string calldata text, string[] calldata names) external pure returns (string memory bad) {
        for (uint256 i; i < names.length; ++i) if (bytes(names[i]).length != 0 && !_word(text, names[i])) bad = _add(bad, string.concat("`", names[i], "` is not named"));
    }

    function _list(string memory one) private pure returns (string[] memory list) {
        list = new string[](1);
        list[0] = one;
    }
    //?
    //? entry-points

    /// @dev What a page writes as code, the words between backticks and the blocks of code: everything else becomes a space.
    function _code(string memory page) private pure returns (string memory) {
        bytes memory b = bytes(page);
        (bool fenced, bool ticked) = (false, false);
        for (uint256 i; i < b.length; ++i) {
            if (b[i] == "`") {
                bool fence = i + 2 < b.length && b[i + 1] == "`" && b[i + 2] == "`";
                (fenced, ticked) = fence ? (!fenced, false) : (fenced, !ticked);
                b[i] = " ";
                if (fence) (b[i + 1], b[i + 2], i) = (" ", " ", i + 2);
            } else if (b[i] == "\n") {
                if (i + 1 < b.length && b[i + 1] == "\n") ticked = false; // a backtick nobody closed ends with its paragraph
            } else if (!fenced && !ticked) {
                b[i] = " ";
            }
        }
        return string(b);
    }
    //?
    //? leftovers built

    /// @dev Does the text hold the word, and not only as a part of a longer one?
    function has(string calldata text, string calldata word) external pure returns (bool) {
        return _word(text, word);
    }

    function _word(string calldata text, string calldata word) private pure returns (bool) {
        bytes calldata b = bytes(text);
        for (uint256 from; from < b.length;) {
            uint256 at = vm.indexOf(string(b[from:]), word);
            if (at == type(uint256).max) return false;
            at += from;
            uint256 end = at + bytes(word).length;
            if ((at == 0 || !_letter(b[at - 1])) && (end == b.length || !_letter(b[end]))) return true;
            from = at + 1;
        }
        return false;
    }
    //?
    //? leftovers built rules

    /// @dev A character a name can hold.
    function _letter(bytes1 c) private pure returns (bool) {
        return (c >= "a" && c <= "z") || (c >= "A" && c <= "Z") || (c >= "0" && c <= "9") || c == "_" || c == "$";
    }
    //?
    //? switched-off live-block deploy-keys

    //?
    //? switched-off live-block

    /// @dev Each place where the text holds a word.
    function _places(string memory text, string memory word) private pure returns (uint256[] memory at) {
        if (!_holds(text, word)) return at;
        string[] memory parts = vm.split(text, word);
        at = new uint256[](parts.length - 1);
        uint256 end;
        for (uint256 i; i < at.length; ++i) {
            at[i] = end + bytes(parts[i]).length;
            end = at[i] + bytes(word).length;
        }
    }

    /// @dev The line a place stands in, and the last line above it that is not empty.
    function _around(string memory text, uint256 at) private pure returns (string memory line, string memory above) {
        bytes memory b = bytes(text);
        (uint256 from, uint256 to) = (at, at);
        while (from != 0 && b[from - 1] != "\n") --from;
        while (to < b.length && b[to] != "\n") ++to;
        line = vm.trim(_slice(text, from, to));
        while (from != 0 && bytes(above).length == 0) {
            to = --from;
            while (from != 0 && b[from - 1] != "\n") --from;
            above = vm.trim(_slice(text, from, to));
        }
    }

    function _number(string memory text, uint256 at) private pure returns (string memory) {
        return string.concat("line ", vm.toString(vm.split(_slice(text, 0, at), "\n").length));
    }
    //?
    //? switched-off live-block deploy-keys

    function _comment(string memory line) private pure returns (bool) {
        return _starts(line, "//") || _starts(line, "/*") || _starts(line, "*");
    }
    //?

    /// @dev Stop with a reason. It is written as data, because a project that compiles with `revert_strings = "strip"` loses
    ///      every text of a `revert` and of a `require`, and a red test without its reason helps nobody.
    function _fail(string memory why) private pure {
        bytes memory out = abi.encodeWithSignature("Error(string)", why);
        assembly {
            revert(add(out, 0x20), mload(out))
        }
    }

    function _must(bool yes, string memory why) private pure {
        if (!yes) _fail(why);
    }

    /// @dev The control of a test: what is wrong on purpose has to be named.
    function _caught(string memory id, string memory bad) private pure {
        _must(bytes(bad).length != 0, string.concat(id, ": control, something wrong was read and not named"));
    }

    function _none(string memory id, string memory bad) private pure {
        _must(bytes(bad).length == 0, string.concat(id, ":", bad));
    }

    /// @dev What is wrong, one after the other. The list stops where nobody reads on.
    function _add(string memory list, string memory one) private pure returns (string memory) {
        if (bytes(one).length == 0 || bytes(list).length > 3000 && _ends(list, "; and more")) return list;
        return string.concat(list, bytes(list).length == 0 ? " " : "; ", bytes(list).length > 3000 ? "and more" : one);
    }
    //? built rules entry-points

    /// @dev One text of many, with a mark between them: written once, because a text that grows piece by piece is copied each time.
    function _join(string[] memory parts, string memory by) private pure returns (string memory text) {
        uint256 n;
        for (uint256 i; i < parts.length; ++i) n += bytes(parts[i]).length + bytes(by).length;
        text = new string(n + 32);
        uint256 at;
        for (uint256 i; i < parts.length; ++i) at = _put(text, _put(text, at, i == 0 ? "" : by), parts[i]);
        assembly ("memory-safe") {
            mstore(text, at)
        }
    }

    /// @dev Writes a part into a text from a place on, and says where it ends. The text has room for 32 bytes more than its parts take.
    function _put(string memory text, uint256 at, string memory part) private pure returns (uint256) {
        assembly ("memory-safe") {
            let to := add(add(text, 32), at)
            for { let i := 0 } lt(i, mload(part)) { i := add(i, 32) } { mstore(add(to, i), mload(add(add(part, 32), i))) }
        }
        return at + bytes(part).length;
    }
    //?

    function _holds(string memory text, string memory part) private pure returns (bool) {
        return vm.indexOf(text, part) != type(uint256).max;
    }

    function _same(string memory a, string memory b) private pure returns (bool) {
        return keccak256(bytes(a)) == keccak256(bytes(b));
    }

    function _starts(string memory text, string memory with) private pure returns (bool) {
        return _stands(text, with, 0);
    }

    function _ends(string memory text, string memory with) private pure returns (bool) {
        return bytes(text).length >= bytes(with).length && _stands(text, with, bytes(text).length - bytes(with).length);
    }

    function _stands(string memory text, string memory part, uint256 at) private pure returns (bool) {
        (bytes memory a, bytes memory b) = (bytes(text), bytes(part));
        if (a.length < at + b.length) return false;
        for (uint256 i; i < b.length; ++i) if (a[at + i] != b[i]) return false;
        return true;
    }

    function _slice(string memory text, uint256 from, uint256 to) private pure returns (string memory) {
        bytes memory b = bytes(text);
        bytes memory part = new bytes(to - from);
        for (uint256 i; i < part.length; ++i) part[i] = b[from + i];
        return string(part);
    }
}
