"""The part of `selftest.py` that tries the answers the code gives to the auditors' lists by itself.

Every rule has two projects made here: one where the answer is right, and one that looks the same and has the thing under a
name or a shape that is easy to miss. The second one must stay open: a wrong "does not apply" is the worst this can do.
"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile

from _common import SKILL, read
import absent
import arguments
import auditors
import checks
import compiler
import depend
import features
import firmlists
import indexer
import rowanswers
import tests_list

HEAD = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.24;\n"
TOKEN = HEAD + """interface IToken {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
}
"""


def till(more="", head="", bases=""):
    """A contract that keeps tokens and gives them back, with `more` in it."""
    return HEAD + 'import {IToken} from "./IToken.sol";\n' + head + "contract Till" + bases + """ {
    IToken public immutable token;
    address public immutable boss;
    mapping(address => uint256) public kept;
    error Short();
    constructor(IToken token_) { token = token_; boss = msg.sender; }
    function put(uint256 amount) external {
        kept[msg.sender] += amount;
        if (!token.transferFrom(msg.sender, address(this), amount)) revert Short();
    }
    function take(uint256 amount) external {
        kept[msg.sender] -= amount;
        if (!token.transfer(msg.sender, amount)) revert Short();
    }
""" + more + "}\n"


PRECOMPILE = """    function open(bytes32 a, uint256 b, uint256 c, uint256 d) external {
        address who;
        assembly {
            let m := mload(0x40)
            mstore(m, a) mstore(add(m, 32), b) mstore(add(m, 64), c) mstore(add(m, 96), d)
            if iszero(staticcall(gas(), %s, m, 128, m, 32)) { revert(0, 0) }
            who := mload(m)
        }
        kept[who] = 0;
    }
"""
LIBRARY = HEAD + """library Paper {
    function who(bytes32 a, bytes memory b) internal pure returns (address) {
        (bytes32 x, bytes32 y, uint8 z) = abi.decode(b, (bytes32, bytes32, uint8));
        return ecrecover(a, z, x, y);
    }
    function unused(address to) internal { (bool ok,) = to.delegatecall(""); require(ok); }
}
"""
# (the feature, what makes the project look harmless, the files that differ from the clean project)
SNEAKY = [
    ("signature", "the precompile at address 1, called in assembly", {"src/Till.sol": till(PRECOMPILE % "1")}),
    ("signature", "the same with the address in a constant", {"src/Till.sol": till("    uint256 private constant DOOR = 1;\n" + (PRECOMPILE % "to").replace("let m :=", "let to := DOOR\n            let m :="))}),
    ("signature", "another contract that is asked", {"src/Till.sol": till("    function open(IDoor door, bytes32 a, bytes calldata b) external {\n        if (door.isValidSignature(a, b) != 0x1626ba7e) revert Short();\n        kept[address(door)] = 0;\n    }\n",
                                                                          "interface IDoor { function isValidSignature(bytes32 a, bytes calldata b) external view returns (bytes4); }\n")}),
    ("signature", "another contract that is asked, under a name that says nothing", {"src/Till.sol": till("    function open(IDoor door, bytes32 a, bytes calldata b) external {\n        if (!door.fine(a, b)) revert Short();\n        kept[address(door)] = 0;\n    }\n",
                                                                                                         "interface IDoor { function fine(bytes32 a, bytes calldata b) external view returns (bool); }\n")}),
    ("signature", "a library's function with a name that says nothing", {"lib/paper/Paper.sol": LIBRARY, "src/Till.sol": till("    function open(bytes32 a, bytes calldata b) external { kept[Paper.who(a, b)] = 0; }\n", 'import {Paper} from "../lib/paper/Paper.sol";\n')}),
    ("signature", "a file in another language beside the contracts", {"src/Door.vy": "# @version 0.4.0\n"}),
    ("feed", "a number of another contract, under a name that says nothing", {"src/Till.sol": till("    function worthy(IBoard board, uint256 x) external view returns (uint256) { return x * board.reading() / 1e18; }\n",
                                                                                                "interface IBoard { function reading() external view returns (uint256); }\n")}),
    ("feed", "a raw read of another contract", {"src/Till.sol": till("    function level(address board) external view returns (uint256) {\n        (bool ok, bytes memory b) = board.staticcall(abi.encodeWithSelector(bytes4(0x50d25bcd)));\n        require(ok);\n        return abi.decode(b, (uint256));\n    }\n")}),
    ("feed", "a number that one person writes", {"src/Till.sol": till("    uint256 public level;\n    function tell(uint256 x) external { if (msg.sender != boss) revert Short(); level = x; }\n")}),
    ("proxy", "one delegatecall, in a fallback", {"src/Till.sol": till("    address private at;\n    fallback() external {\n        address to = at;\n        assembly {\n            calldatacopy(0, 0, calldatasize())\n            let ok := delegatecall(gas(), to, 0, calldatasize(), 0, 0)\n"
                                                                      "            returndatacopy(0, 0, returndatasize())\n            if iszero(ok) { revert(0, returndatasize()) }\n            return(0, returndatasize())\n        }\n    }\n")}),
    ("upgrade", "the same", {"src/Till.sol": till("    address private at;\n    function put2(address to) external { if (msg.sender != boss) revert Short(); at = to; }\n    fallback() external { (bool ok,) = at.delegatecall(msg.data); require(ok); }\n")}),
    ("wallet", "a list of calls that its owner hands in", {"src/Till.sol": till("    struct Step { address to; bytes body; }\n    function act(Step[] calldata steps) external {\n        if (msg.sender != boss) revert Short();\n        for (uint256 i; i < steps.length; i++) _act(steps[i].to, steps[i].body);\n    }\n"
                                                                                "    function _act(address to, bytes memory body) private { (bool ok,) = to.call(body); if (!ok) revert Short(); }\n")}),
    ("lending", "a payment out that is written on the account's tab", {"src/Till.sol": till("    mapping(address => uint256) public tab;\n    function have(uint256 x) external {\n        tab[msg.sender] += x;\n        if (!token.transfer(msg.sender, x)) revert Short();\n    }\n")}),
    ("bridge", "one entry point that a messenger calls", {"src/Till.sol": till("    function handle(uint32 from, bytes32 who, bytes calldata body) external { if (msg.sender != boss) revert Short(); kept[address(uint160(uint256(who)))] += body.length + from; }\n")}),
    ("merkle", "a list of hashes under other names", {"src/Till.sol": till("    bytes32 public top;\n    function open(bytes32 a, bytes32[] calldata path) external {\n        for (uint256 i; i < path.length; i++) a = keccak256(abi.encode(a, path[i]));\n        if (a != top) revert Short();\n        kept[msg.sender] += 1;\n    }\n")}),
]
# (the row, the check that answers it, what the check does not see or finds, the files)
FIRES = [
    ("TOB-12", "`tx.origin` in the app", {"src/Till.sol": till("    function only() external { if (msg.sender != tx.origin) revert Short(); kept[msg.sender] = 0; }\n")}),
    ("TOB-12", "the same question asked by a library", {"lib/paper/Plain.sol": HEAD + "library Plain { function plain(address a) internal view returns (bool) { return a.code.length == 0; } }\n",
                                                       "src/Till.sol": till("    function only() external { if (!Plain.plain(msg.sender)) revert Short(); kept[msg.sender] = 0; }\n", 'import {Plain} from "../lib/paper/Plain.sol";\n')}),
    ("C16-3", "a failed payment that is only announced", {"src/Till.sol": till("    event Paid(bool ok);\n    function pay(address to) external { (bool ok,) = to.call(\"\"); emit Paid(ok); }\n")}),
    ("C16-3", "a failed payment after which the function goes on", {"src/Till.sol": till("    uint256 public paid;\n    function pay(address to) external { (bool ok,) = to.call(\"\"); if (ok) { paid += 1; } }\n")}),
    ("HEX-8", "a delegatecall to an address handed in", {"src/Till.sol": till("    function run(address to) external { (bool ok,) = to.delegatecall(\"\"); require(ok); }\n")}),
    ("CYF-101", "`selfdestruct`", {"src/Till.sol": till("    function end() external { if (msg.sender != boss) revert Short(); selfdestruct(payable(boss)); }\n")}),
    ("C14-3", "a period counted in blocks", {"src/Till.sol": till("    uint256 public last;\n    function tick() external { if (block.number < last + 7200) revert Short(); last = block.number; }\n")}),
    ("CYF-98", "the contract's own balance, read through a variable", {"src/Till.sol": till("    function held() external view returns (uint256) { address me = address(this); return me.balance; }\n")}),
]
REVERTS = [
    '(bool ok,) = to.call{value: v}(""); require(ok, "x");', "(bool ok,) = to.call(d);\n if (!ok) revert X();", "(bool ok, bytes memory r) = to.call(d); if (!ok || r.length == 0) revert X();",
    "(bool ok, bytes memory r) = to.call(d); if (!ok) { if (r.length > 0) { assembly { let s := mload(r) revert(add(32, r), s) } } else { revert X(); } }",
    "(bool ok, bytes memory r) = to.call(d); return verifyCallResultFromTarget(to, ok, r);", "require(to.send(1));",
    "assembly { let ok := call(gas(), to, v, 0, 0, 0, 0)\n if iszero(ok) { revert(0, 0) } }", "assembly {\n if iszero(call(gas(), to, v, 0, 0, 0, 0)) {\n mstore(0, 1)\n revert(0x1c, 4)\n }\n }",
    "bool ok;\n assembly {\n ok := and(\n or(eq(mload(0), 1), iszero(returndatasize())),\n call(gas(), to, 0, 0, 68, 0, 32)\n )\n }\n require(ok);",
]
GOES_ON = [
    '(bool ok,) = to.call{value: v}(""); emit Paid(ok);', "(bool ok,) = to.call(d); if (ok) { paid = true; }", "(bool ok, bytes memory r) = to.call(d); if (!ok) { if (r.length > 0)\n revert X();\n }",
    "(bool ok,) = to.call(d); if (early) return; require(ok);", "(bool ok,) = to.call(d); if (strict) { require(ok); }", "to.call(d);", "return to.call(d);", "(bool ok,) = to.call(d); require(ok || soft);",
    "(bool ok,) = to.call(d); if (!ok) { if (soft) { return; } revert X(); }", "(bool ok,) = to.call(d); if (!ok && hard) revert X();", "for (uint i; i < n; i++) { (ok,) = to[i].call(d); } require(ok);",
    "if (!to.send(1)) { credit[to] += 1; }", "assembly { pop(call(gas(), to, v, 0, 0, 0, 0)) }", "assembly { let ok := or(1, call(gas(), to, v, 0, 0, 0, 0))\n if iszero(ok) { revert(0, 0) } }",
    "assembly { if iszero(call(gas(), to, v, 0, 0, 0, 0)) { sstore(0, 1) } }",
]


def run(bad):
    before = len(bad)

    def must(ok, message):
        if not ok:
            bad.append("the lists: " + message)
    rows = {r["id"]: r for x in firmlists.every() for r in x["rows"]}

    # the data: every feature and every check a row names exists, and each feature is used by a row
    rules = {r["id"] for r in checks.load_rules()["rules"]}
    for r in rows.values():
        must(all(n in features.FEATURES for n in r.get("needs", [])) and r.get("needs") != [], f"the row {r['id']} names a feature that features.py does not know: {r.get('needs')}")
        must(all(c in rules and c in rowanswers.SEARCH for c in r.get("proved_by", [])) and r.get("proved_by") != [], f"the row {r['id']} names a check that cannot answer it: {r.get('proved_by')}")
    used = {n for r in rows.values() for n in r.get("needs", [])}
    must(used == set(features.FEATURES), f"features.py knows a feature that no row needs: {sorted(set(features.FEATURES) - used)}")
    must(rowanswers.CLEAN_ONLY <= {i for i, r in rows.items() if r.get("proved_by")}, "rowanswers.py is strict about a row that no check answers")
    must(sum(1 for i, r in rows.items() if r.get("needs") and re.match(r"C\d", i)) > 50, "the sweep's classes lost the lines that say which feature they need")

    # does a function revert when its low-level call fails?
    call = re.compile(r"\.\s*(?:call|send)\s*[({]|(?<![\w.])call\s*\(")
    for text, want in [(t, True) for t in REVERTS] + [(t, False) for t in GOES_ON]:
        must(rowanswers.fails_whole(text, call.search(text).start()) is want, f"a failed call is read wrongly ({'it reverts' if want else 'the function goes on'}): {' '.join(text.split())}")

    with tempfile.TemporaryDirectory() as tmp:
        n = [0]

        def made(files, name=None):
            """(the index, the project) of the clean project with `files` in the place of its own."""
            n[0] += 1
            root = os.path.join(tmp, name or f"p{n[0]}")
            for rel, text in {"foundry.toml": '[profile.default]\nsrc = "src"\n', "src/IToken.sol": TOKEN, "src/Till.sol": till(), **files}.items():
                os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
                with open(os.path.join(root, rel), "w", encoding="utf-8") as fh:
                    fh.write(text)
            project = compiler.Project(root)
            index = indexer.build(project)
            if not index.get("ok"):
                raise SystemExit(f"the lists: a project of the self-test does not compile: {index.get('errors')}")
            return index, project

        def asked(index, project):
            return rowanswers.Rows(index, project, checks.run(index, project), depend.run(index, project))

        def answer(said, row):
            key = said.key(rows[row])
            return said.keys[key] if key else {"state": ""}
        clean = asked(*made({}, "clean"))
        for feature in sorted({f for f, *_ in SNEAKY}):
            must(clean.features[feature]["state"] == "absent", f"a project without {features.FEATURES[feature][0]} is said to have one: {clean.features[feature]['traces'][:1]}")
        about = [r for r in rows.values() if r.get("needs") == ["signature"]]
        must(len(about) > 25 and all(clean.keys[clean.key(r)]["state"] == "na" for r in about), "the rows about a signature stay open in a project without one")
        got = answer(clean, about[0]["id"])
        must(got["proof"]["says"] == "No trace of a signature check in the code" and got["proof"]["from"] == "code" and "ecrecover" in str(got["proof"]["lines"]), f"an answer by a feature does not say what was looked for: {got}")
        must(not clean.key(rows["C01-1"]), "a row that every app has is answered by the code")

        for feature, what, files in SNEAKY:
            said = asked(*made(files))
            state = said.features[feature]
            must(state["state"] != "absent" and state["traces"] and state["traces"][0]["file"], f"{features.FEATURES[feature][0]} is missed: {what}")
            row = next((r for r in rows.values() if r.get("needs") == [feature]), None) or next(r for r in rows.values() if feature in r.get("needs", []))
            got = answer(said, row["id"])
            must(got["state"] == "" and got["found"]["file"], f"the row {row['id']} is answered by the code: {what}")

        for row, what, files in FIRES:
            must(answer(asked(*made({"src/Till.sol": till("    function pay(address to) external { (bool ok,) = to.call(\"\"); require(ok); }\n")})) if row == "C16-3" else clean, row)["state"] == "read" and answer(clean, row)["proof"]["from"] == "code", f"the row {row} stays open in a project where its check finds nothing: {answer(clean, row)}")
            got = answer(asked(*made(files)), row)
            must(got["state"] == "" and got["stuck"]["stuck"]["line"] > 0, f"the row {row} is answered by the code: {what}")

        # a place the check finds, with an answer that stands, and with one written about code that changed since
        index, project = made({"src/Till.sol": till("    function only() external { if (msg.sender != tx.origin) revert Short(); kept[msg.sender] = 0; }\n")}, "answered")
        hit = next(h for h in checks.run(index, project)["hits"] if h["rule"] == "ID-1")
        for hash_, want in ((hit["hash"], "read"), ("0" * len(hit["hash"]), "")):
            os.makedirs(os.path.join(project.root, ".forkproof"), exist_ok=True)
            with open(os.path.join(project.root, ".forkproof", "review.json"), "w", encoding="utf-8") as fh:
                json.dump({"answers": {hit["key"]: {"state": "ok", "note": "it stops nobody", "by": "an AI", "hash": hash_}}}, fh)
            got = answer(asked(index, project), "TOB-12")
            must(got["state"] == want and (not want or got["proof"]["from"] == "ai"), f"an answer of the audit checks {'does not answer' if want else 'that is out of date still answers'} the row TOB-12")

        lists(must, made, rows)
        named(must, made)
        by_itself(must, made)
    if len(bad) == before:
        print(f"ok    the auditors' lists: {sum(1 for r in rows.values() if r.get('needs'))} rows name the feature they need and {sum(1 for r in rows.values() if r.get('proved_by'))} the check that answers them; "
              f"{len({f for f, *_ in SNEAKY})} features are seen in {len(SNEAKY)} forms that are easy to miss, and {len(FIRES)} rows stay open when their check fires")


def lists(must, made, rows):
    """The documents: what `--start` leaves out, what comes back, what a person wrote, and the tests that are proposed."""
    test = HEAD + """import {Till, IToken} from "../src/Till.sol";
contract TillTest {
    Till till;
    /// @notice TL1: a token transfer that failed is not treated as done, also when the token answers false or nothing.
    function test_TL1_aFailedTransferIsRefused() public { till.take(1); }
    /// @notice TL2: the address of the token is the one of the constructor.
    function test_TL2_theToken() public view { till.token(); }
}
"""
    index, project = made({"test/Till.t.sol": test}, "started")

    def script(*more):
        say, args, code = io.StringIO(), sys.argv, 0
        sys.argv = ["auditors.py", project.root, *more]
        try:
            with contextlib.redirect_stdout(say):
                auditors.main()
        except SystemExit as e:
            code = e.code or 0
        finally:
            sys.argv = args
        return code, say.getvalue()

    def state():
        index = indexer.build(project)
        got = firmlists.run(index, project, checks.run(index, project), depend.run(index, project))
        return got, {r["id"]: r for x in got["lists"] for r in x["rows"]}
    script("--start", "tob", "cyf")
    rel = os.path.join(project.root, ".forkproof", "firms", "cyf.md")
    text = read(rel) or ""
    must("| CYF-1 |" in text and "| CYF-166 |" not in text and "## Signatures" not in text, "auditors.py --start writes a row that the code answers, or leaves out one it does not")
    got, by_id = state()
    must(by_id["CYF-166"]["state"] == "na" and by_id["CYF-166"]["byCode"] and got["auto"][by_id["CYF-166"]["key"]]["proof"], "a row that has no line because the code answers it counts as open")
    cyf = next(x for x in got["lists"] if x["key"] == "cyf")
    must(cyf["byCode"] == sum(1 for r in cyf["rows"] if r.get("byCode")) > 20 and cyf["count"]["open"] == text.count("|  |  |  |"), "the counts of a list are not its rows")
    bare = firmlists.run({**index, "tests": [], "functions": indexer.build(project, with_tests=False)["functions"]}, project, checks.run(index, project), depend.run(index, project))
    must([x["byCode"] for x in bare["lists"]] == [x["byCode"] for x in got["lists"]], "the code answers other rows when the tests are not read")
    must(by_id["CYF-77"].get("propose") == [["TL1", "Till.take"]] and by_id["CYF-77"]["state"] == "open", f"the test that ran the code of a row is not proposed, or the proposal closed the row: {by_id['CYF-77']}")

    # what a person wrote stays, also where the code says the same, and a wrong answer is not covered by the code
    row = next(x for x in text.split("\n") if x.startswith("| CYF-1 |"))
    line = lambda i, verdict, why: f"| {i} | {rows[i]['check'].replace('|', chr(92) + '|')} | {verdict} |  | {why} |"
    with open(rel, "w", encoding="utf-8") as fh:
        fh.write(text.replace(row, "\n".join([row, line("CYF-166", "N/A", "nobody signs anything here"), line("CYF-167", "N/A", "no")])))
    got, by_id = state()
    must(by_id["CYF-166"]["why"] == "nobody signs anything here" and not by_id["CYF-166"].get("byCode") and by_id["CYF-166"]["key"], "a written answer is lost when the code gives the same")
    must(by_id["CYF-167"]["state"] == "open" and any("CYF-167" in p for p in got["problems"]), "an answer that does not stand is hidden by the answer of the code")
    written = text
    with open(rel, "w", encoding="utf-8") as fh:
        fh.write(written)

    # the day a signature comes into the code
    with open(os.path.join(project.root, "src", "Till.sol"), "w", encoding="utf-8") as fh:
        fh.write(till(PRECOMPILE % "1"))
    got, by_id = state()
    found = got["auto"][by_id["CYF-166"]["key"]].get("found", {})
    must(by_id["CYF-166"]["state"] == "open" and by_id["CYF-166"]["listed"] is False and found.get("file") == "src/Till.sol" and found.get("line"), f"a row does not open again when its feature comes into the code: {by_id['CYF-166']}")
    must("src/Till.sol:" in script("--next", "400")[1], "auditors.py --next does not name the line where a feature was found")
    script("--start", "cyf")
    after = read(rel) or ""
    must("| CYF-166 |" in after and all(x in after for x in written.split("\n") if x.startswith("| CYF-")), "auditors.py --start does not write the row that opened again, or loses one")
    must(script("--strict")[0] == 1, "auditors.py --strict passes with a row that opened again")


def named(must, made):
    """What an answer names: a test beside every verdict is kept and must exist, a word that only looks like a test is none, the counts go by
    the test a row names, and the rows no test can hold wait for a day or a person."""
    test = HEAD + """import {Till, IToken} from "../src/Till.sol";
contract TillTest {
    Till till;
    /// @notice TL1: what was put in comes out.
    function test_TL1_put() public { till.take(1); }
    /// @notice TL2a: nothing in the till reads a price.
    function test_TL2a_noPrice() public view { till.token(); }
    function testTakesAll() public { till.take(2); }
}
"""
    index, project = made({"test/Till.t.sol": test, "audit/WHY.md": "# Why\n\n### WHY-1. One token\n\nBecause.\n", "audit/FINDINGS.md": "# Findings\n\n## F-1. The till is short\n\nOpen.\n"}, "named")
    lst = next(x for x in firmlists.firms() if x["key"] == "cds")
    ids = [r["id"] for r in lst["rows"] if not r.get("later")]
    later = {r["id"]: r["later"] for r in lst["rows"] if r.get("later")}
    must(set(later.values()) <= {"deploy", "person"} and "CDS-13" in later, f"a row about the deployment is not marked, or its mark has another word: {later}")
    marks = [r["later"] for x in firmlists.every() for r in x["rows"] if r.get("later")]
    must(marks.count("deploy") > 5 and marks.count("person") > 2 and len(marks) < 40, f"the rows no test can hold are {len(marks)}: the mark is for people, keys and a deployment, not for work that is left")

    def answered(cells):
        """The state of the project with these answers: {id: (verdict, tests, why)}."""
        by = {}
        for r in lst["rows"]:
            by.setdefault(r["topic"], []).append(r)
        text = "# CD\n"
        for topic, rs in by.items():
            text += f"\n## {firmlists.title_of(lst, topic)}\n\n{auditors.HEAD}\n" + "\n".join(f"| {r['id']} | {r['check'].replace('|', chr(92) + '|')} | " + " | ".join(cells.get(r["id"], ("", "", ""))) + " |" for r in rs) + "\n"
        path = os.path.join(project.root, ".forkproof", "firms", "cds.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        got = firmlists.run(index, project, checks.run(index, project), depend.run(index, project))
        x = next(x for x in got["lists"] if x["key"] == "cds")
        return got, x, {r["id"]: r for r in x["rows"]}
    said = "the whole of the till was read for this row"
    good = {ids[0]: ("BY DESIGN", "`TL1`", "WHY-1: one token on purpose"), ids[1]: ("READ", "`test_TL1_put`, TL2", said), ids[2]: ("N/A", "`TL2a`", "the till has no such part"),
            ids[3]: ("OPEN FINDING", "`testTakesAll`", "F-1"), ids[4]: ("ALREADY SAFE", "`TL1`", ""), ids[5]: ("N/A", "", "the till has no such part")}
    got, x, by = answered(good)
    want = {ids[0]: ["TL1"], ids[1]: ["test_TL1_put", "TL2"], ids[2]: ["TL2a"], ids[3]: ["testTakesAll"], ids[4]: ["TL1"], ids[5]: []}
    must(not got["problems"] and {i: by[i]["tests"] for i in want} == want, f"a row loses the test it names because of its verdict: { {i: by[i]['tests'] for i in want} } {got['problems']}")
    must(x["held"]["test"] == 4 and x["held"]["reading"] == 1 and x["count"]["finding"] == 1, f"the rows held by a test are not counted by what they name, or a finding counts as held: {x['held']}")
    text = firmlists.index_text(got, project)
    must(f"| {x['firm']} | 4 | 1 |" in text and got["summary"]["test"] == 4 and got["summary"]["reading"] == 1, "the index of the lists or the summary counts the rows held by a test in another way than the list")
    old = os.path.join(project.root, ".forkproof", "firms", "README.md")
    for older, right in ((True, True), (False, True)):
        with open(old, "w", encoding="utf-8") as fh:
            fh.write(firmlists.index_text(got, project, older=older))
        must(bool(firmlists.index_problem(project, got)) is not right, "an index written by an older version, whose counts are right, is called out of date")
    with open(old, "a", encoding="utf-8") as fh:
        fh.write("| changed |\n")
    must(firmlists.index_problem(project, got), "an index whose counts are not the lists' own is not seen")

    # a test that is gone, beside every verdict; and what only looks like the name of one
    for verdict, why in (("BY DESIGN", "WHY-1: one token on purpose"), ("READ", said), ("N/A", "the till has no such part"), ("OPEN FINDING", "F-1"), ("ALREADY SAFE", ""), ("NEW COVERAGE", "")):
        for cell in ("`TL9`", "`TL1`, `TL9`", "`test_TL9_gone`", "TL9", "`invariant_gone`", "`the till refuses a deposit of zero`"):
            got, x, by = answered({ids[0]: (verdict, cell, why)})
            must(by[ids[0]]["state"] == "open" and len(got["problems"]) == 1 and "in no test" in got["problems"][0], f"`{verdict}` that names the test {cell}, which does not exist, stands: {got['problems']}")
    for cell in ("`Till.take`", "`take(uint256)`", "`src/Till.sol`", "`src/V2.sol:12`", "`WHY-1`", "`F-1`", "`ERC20`", "none: the till has no ERC4626 and no V4 pool", "-", "`IToken`", "`forge build --sizes`", "`audit/WHY.md`", "TL"):
        got, x, by = answered({ids[0]: ("READ", cell, said)})
        must(by[ids[0]]["state"] == "read" and not by[ids[0]]["tests"] and not got["problems"], f"{cell} is taken for the name of a test: {by[ids[0]]['tests']} {got['problems']}")
    got, x, by = answered({ids[0]: ("READ", "`TL1`", "`TL9` stood here before, and `gone()` is a function that was read")})
    must(by[ids[0]]["tests"] == ["TL1"] and not got["problems"], f"a word of the reason is taken for the name of a test: {got['problems']}")

    # the rows that are about a deployment, about people or about keys
    open_ = lambda x: x["count"]["open"]
    got, x, by = answered({i: ("N/A", "", "this small till has nothing of it") for i in ids})
    must(open_(x) == len(later) == sum(x["later"].values()) and firmlists.waits(x) == 0 and all(by[i].get("later") == w for i, w in later.items()), f"the rows no test can hold are counted as work: {open_(x)} {x['later']}")
    got, x, by = answered({i: ("N/A", "", "this small till has nothing of it") for i in ids[1:]})
    must(firmlists.waits(x) == 1, "a row that waits for work is hidden among the ones no test can hold")
    got, x, by = answered({"CDS-13": ("READ", "", "each address was opened on the explorer after the deployment")})
    must(by["CDS-13"]["state"] == "read" and x["later"]["deploy"] == list(later.values()).count("deploy") - 1, "a row about the deployment that somebody answered still waits for that day")
    say, args = io.StringIO(), sys.argv
    try:
        for more, there, gone in ((["--next", "500"], ids[0], "CDS-32"), (["--later"], "CDS-32", ids[0]), (["--no-test", "9"], "CDS-13", ids[0])):
            say = io.StringIO()
            sys.argv = ["auditors.py", project.root, *more]
            with contextlib.redirect_stdout(say):
                auditors.main()
            must(there + " " in say.getvalue() and gone + " " not in say.getvalue(), f"auditors.py {more[0]} does not name {there}, or names {gone}")
    finally:
        sys.argv = args


def by_itself(must, made):
    """A test that a script of the skill wrote holds its rows with nobody naming it: the part that is not there, and the question about the
    repository. One that a person changed, one of two features, and one that says a part of a row, hold nothing by themselves."""
    folder = "test/kit"
    part = lambda n, key, title: [f"    function test_NOPART{n}_theAppHasNo{key.title()}() public {{", f'        _absent("NOPART{n}", "{title}", _{key}(), "", "");', "    }", ""]
    sheet = absent.SHEET
    made_of = sheet.head("test/Absent.t.sol", folder, None, absent.TOP) + ["contract AbsentTest is Absent {", *part(22, "bridge", "a bridge"), *part(20, "signature", "a signature check")] + sheet.foot(None, absent.HAND)
    text, project = sheet.seal(made_of), made({}, "bare")[1]
    kit = {name: want for name, want, _ in sheet.kit(project, folder)}
    about = HEAD + """contract PagesTest {
    /// @notice PG1: no file of the contracts holds a mark of work that is not done.
    /// @custom:repository leftovers
    function test_PG1_noOpenTask() public {}
    /// @notice PG2: every file says its licence.
    /// @custom:repository licence
    function test_PG2_licence() public {}
}
"""
    files = {**kit, "test/Absent.t.sol": text, "test/Pages.t.sol": about}

    def state(name, change=None, answers=()):
        index, project = made({**files, **(change or {})}, name)
        index = {**index, "tests": tests_list.scan(project), "testsOk": True}
        os.makedirs(os.path.join(project.root, ".forkproof", "firms"))
        for key in ("cyf", "cds", "tob", "slm"):
            lst = next(x for x in firmlists.firms() if x["key"] == key)
            with open(os.path.join(project.root, ".forkproof", "firms", key + ".md"), "w", encoding="utf-8") as fh:
                fh.write("# A list\n\n" + auditors.HEAD + "\n" + "\n".join(f"| {i} | - | {verdict} |  | {why} |" for i, verdict, why in answers if i in {r["id"] for r in lst["rows"]}) + "\n")
        got = firmlists.run(index, project, checks.run(index, project), depend.run(index, project))
        return got, {r["id"]: r for x in got["lists"] for r in x["rows"]}
    both = "TOB-105"                                # it needs a signature, a Merkle proof or a bridge, and two of the three have a test
    got, by = state("itself", answers=[("CYF-177", "N/A", "no message leaves the till")])
    must(by["CYF-176"]["state"] == "na" and by["CYF-176"]["tests"] == ["NOPART22"] and by["CYF-176"]["byCode"], f"a part held absent by a generated test is not said to be held by it: {by['CYF-176']}")
    must(by["CYF-177"]["tests"] == ["NOPART22"] and by["CYF-177"]["why"], "an answer a person wrote does not get the generated test that holds it")
    must(by[both]["state"] == "na" and not by[both]["tests"], f"a row that needs two features counts as held when one of them has a test: {both} {by[both]}")
    must(by["CDS-21"]["state"] == "safe" and by["CDS-21"]["tests"] == ["PG1"] and by["CDS-21"]["byCode"] == "test", f"a question about the repository that a test answers is open: {by['CDS-21']}")
    must(by["CDS-24"]["state"] == "open" and by["CDS-24"]["part"]["tests"] == ["PG2"] and by["CDS-24"]["part"]["left"], f"a test that answers a part of a row closes it, or is not named: {by['CDS-24']}")
    s, x = got["summary"], next(x for x in got["lists"] if x["key"] == "cds")
    must(x["held"]["test"] == 1 and s["test"] == sum(1 for r in by.values() if r["tests"]) and s["test"] + s["reading"] + s["code"] == s["answered"], f"the rows a test holds by itself are counted twice or not at all: {s}")
    must("also have a test that a script of the skill wrote" in firmlists.index_text(got), "the index does not say that a script wrote the tests of some rows")
    must(not any(by[i].get("part") for i in ("TOB-31", "TOB-26")), "a row about exchanged arguments is held in part, and no test tries any")
    turned = arguments.SHEET
    tries = turned.seal(turned.head("test/Arguments.t.sol", folder, None, arguments.TOP) + ["contract ArgumentsTest is Arguments {", "    function test_SWAP2_twoArgumentsExchanged() public {", "    }"] + turned.foot(None, arguments.HAND))
    more = {name: want for name, want, _ in turned.kit(project, folder)}
    _, by = state("turned", {**more, "test/Arguments.t.sol": tries})
    must(by["TOB-31"]["state"] == "open" and by["TOB-31"]["part"]["tests"] == ["SWAP2"] and by["TOB-31"]["part"]["left"], f"the generated test of exchanged arguments is not named beside its row, or closes it: {by['TOB-31']}")
    must(not by["TOB-26"].get("part"), "a file with no test of the ends of a setting is named beside the row about them")
    _, by = state("turned-by-hand", {**more, "test/Arguments.t.sol": tries.replace("test_SWAP2_two", "test_SWAP2_the")})
    must(not by["TOB-31"].get("part"), "a generated test that a person changed is still named beside its row")
    for what, change in (("a person changed", {"test/Absent.t.sol": text.replace('"a bridge"', '"a bridge or none"')}), ("stands on another kit", {"test/kit/Absent.sol": kit["test/kit/Absent.sol"] + "// mine\n"})):
        _, by = state(what.split()[-1], change)
        must(by["CYF-176"]["state"] == "na" and not by["CYF-176"]["tests"], f"a generated test that {what} still holds its rows")
    _, by = state("bridged", {"src/Till.sol": till("\n    function lzReceive(bytes calldata message) external { }")})
    must(by["CYF-176"]["state"] == "open" and not by["CYF-176"]["tests"], "the bridge came into the code, and the old test still answers its rows")


if __name__ == "__main__":
    found = []
    run(found)
    print("\n".join(found), end="\n" if found else "")
    sys.exit(1 if found else 0)
