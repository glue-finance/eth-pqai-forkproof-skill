"""The part of `selftest.py` that tries the scripts which check a project's tests, comments, documents and code.

Each script is run on a small project made here, in a temporary folder, with something wrong on purpose: a check that
stopped finding it would call a broken project sound. No forge and no internet are needed.
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

from _common import SKILL, read
import _bugs
import auditors
import check_dead_code
import check_deployed
import check_docs
import checks
import claims_map
import compiler
import docs
import firmlists
import indexer
import init
import mutate
import plan
import tests_list

HEAD = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.24;\n"
JAR = HEAD + """
import {Gone, Used} from "./Errors.sol";
import {IPlug} from "./Plug.sol";

/// @title  Jar - One Book per Account
/// @notice Anyone puts coins in, and takes only its own out. The rule is WHY-1, and not WHY-9.
contract Jar is IPlug {
    uint256 private constant OLD_LIMIT = 7;
    uint256[50] private __gap;
    uint256 private written;
    mapping(address => uint256) public balanceOf;
    event PutIn(address indexed who, uint256 amount);
    event Never();

    /// @notice Put coins in.
    /// @dev    - they are always booked to the caller, e.g. a contract;
    ///         - a second sentence that promises nothing.
    function putIn() external payable { balanceOf[msg.sender] += msg.value; written = 1; emit PutIn(msg.sender, msg.value); }

    /** @notice Take `amount` out. It is never more than the caller
     *          put in. */
    function takeOut(uint256 amount, uint256 spare) external {
        if (balanceOf[msg.sender] < amount) revert Used();
        uint256 left;
        balanceOf[msg.sender] -= amount;
        (bool ok,) = msg.sender.call{value: amount}("");
        require(ok);
    }

    function plugged(uint256 amount) external {}
    function _unreached() internal { _alsoUnreached(); }
    function _alsoUnreached() internal {}
}
"""
FILES = {
    "foundry.toml": '[profile.default]\nsrc = "src"\n',
    "src/Jar.sol": JAR,
    "src/Errors.sol": HEAD + "error Gone();\nerror Used();\n",
    "src/Plug.sol": HEAD + "interface IPlug { function plugged(uint256 amount) external; }\n"
                           "interface ITheirs { event Theirs(); function theirs(uint256 x) external; }\n",
    "test/Jar.t.sol": HEAD + 'import {Gone} from "../src/Errors.sol";\n'
                             "contract JarTest { /// @notice JR1: it holds.\n    function test_JR1_holds() public pure { revert Gone(); } }\n",
}
DEAD = {"Gone", "Jar.OLD_LIMIT", "Jar.written", "Jar.Never", "Jar.takeOut.spare", "Jar.takeOut.left", "Jar._unreached", "Jar._alsoUnreached", "src/Jar.sol:Gone"}


def _test(name, notice, file="test/A.t.sol", suite="A"):
    kind = tests_list.kind_of(name, "uint256 a" if name.startswith("testFuzz") else "")
    return {"file": file, "line": 1, "name": name, "id": compiler.id_of(name), "kind": kind, "notice": notice, "suite": suite}


def run(bad):
    before = len(bad)

    def must(true, words):
        if not true:
            bad.append(words)

    # the ids of the tests: which two tests may carry one id
    def found(*tests):
        return [x.split(" ")[0] + " " + x.split(" ")[1] for x in tests_list.problems(list(tests))]
    pair = (_test("test_VWD5_paysWhole", "VWD5: x."), _test("testFuzz_VWD5_paysWhole", "VWD5: x."))
    walk = (_test("invariant_VIN1_sums", "VIN1: x."), _test("test_coverage_VIN1_everyActionLands", "VIN1: x."))
    two = (_test("invariant_VIN1_sums", "VIN1: x."), _test("invariant_VIN1_sums", "VIN1: x.", "test/B.t.sol", "B"))
    must(not found(*pair) and not found(*walk) and not found(*two), "tests_list.py refuses an id the rules allow twice: a fuzz test and its control, an invariant and its walk, one invariant in two campaigns")
    must(found(_test("test_VWD5_a", "VWD5: x."), _test("test_VWD5_b", "VWD5: x.")) == ["SAME ID"], "tests_list.py does not see two unit tests with one id")
    must(found(pair[0], dict(pair[1], file="test/B.t.sol")) == ["SAME ID"], "tests_list.py does not see one id in two files")
    must(found(walk[0], _test("test_VIN1_other", "VIN1: x.")) == ["SAME ID"], "tests_list.py does not see a unit test that takes an invariant's id")
    must(not found(_test("test_V4D18_prefixWithADigit", "V4D18: x.")) and tests_list.family("V4D18") == "V4D" and tests_list.family("VD3b") == "VD",
         "tests_list.py does not read an id whose prefix holds a digit (V4D18, of the family V4D)")
    must(not tests_list.problems([_test("test_paysWhole", ""), _test("test_VWD5_a", "VWD5: x.")], own=True), "tests_list.py asks an id of a test in a project whose tests keep their own names")
    must(len(tests_list.problems([_test("test_VWD5_a", "VWD5: x."), _test("test_VWD5_b", "VWD5: x.")], own=True)) == 1, "tests_list.py lets two promises share an id where the tests keep their own names")
    must([compiler.id_of("test_ERC20_pays", n, own) for n, own in (("It pays.", True), ("ERC20: it pays.", True), ("ERC201: it pays.", True), ("It pays.", False))] == ["", "ERC20", "", "ERC20"],
         "a word with a number in a test's own name is taken for an id, or an id its notice opens with is not")
    must(found(_test("test_paysWhole", "It pays.")) == ["NO ID", "NOTICE "] or found(_test("test_paysWhole", "")) [0] == "NO ID", "tests_list.py does not see a test without an id")

    with tempfile.TemporaryDirectory(prefix="fp-selftest-") as tmp:
        root = os.path.join(os.path.realpath(tmp), "jar")

        def put(rel, text):
            os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
            with open(os.path.join(root, rel), "w", encoding="utf-8") as fh:
                fh.write(text)

        def drop(rel):
            shutil.rmtree(os.path.join(root, rel), ignore_errors=True)
        for rel, text in FILES.items():
            put(rel, text)
        project = compiler.Project(root)

        # the gate: a workflow that publishes a page is none
        put(".github/workflows/pages.yml", "jobs:\n  publish:\n    steps:\n      # forge test\n      - uses: actions/deploy-pages@v5\n")
        must(plan.gate(project)[0] == "todo", "plan.py takes a workflow that only publishes a page for the regression gate")
        put(".github/workflows/test.yml", "      - run: FOUNDRY_PROFILE=ci forge test -vv\n")
        must(plan.gate(project)[0] == "partly", "plan.py does not see that a workflow runs the tests and not the documents")
        put("scripts/check.sh", "forge test\npython3 $S/check_docs.py .\n")
        put(".github/workflows/test.yml", "      - run: bash scripts/check.sh\n")
        must(plan.gate(project)[0] == "done", "plan.py does not follow a workflow into the script it runs")
        drop("scripts")
        drop(".github")
        put("package.json", json.dumps({"scripts": {"test": "npx hardhat --network hardhat test"}}))
        must(plan.gate(project)[0] == "partly", "plan.py does not see the tests a package.json runs")
        os.remove(os.path.join(root, "package.json"))

        # code nobody runs
        out, errors, _how = project.compile_ast()
        must(not errors, f"the gates' own fixture does not compile: {str(errors[:1])[:200]}")
        names = {d["name"] for d in check_dead_code.dead(project, out["sources"])} if not errors else set()
        must(names == DEAD, f"check_dead_code.py finds {sorted(names - DEAD)} too much and misses {sorted(DEAD - names)}")
        _found, wrong = check_dead_code.judge([{"name": "Jar.OLD_LIMIT"}], {"Jar.OLD_LIMIT": "kept for the first readers", "Jar.sum": "used again since"})
        must(not _found and len(wrong) == 1 and "Jar.sum" in wrong[0], "check_dead_code.py does not hold its kept list to be true")

        # the promises of the comments
        said = {(c["where"], c["claim"]) for c in claims_map.claims(project)}
        want = {("Jar", "Anyone puts coins in, and takes only its own out."), ("Jar.putIn", "they are always booked to the caller, e.g. a contract;"),
                ("Jar.takeOut", "It is never more than the caller put in.")}
        must(said == want, f"claims_map.py reads {sorted(said ^ want)} otherwise than it must")
        found_ = claims_map.claims(project)
        entries = [dict(where=c["where"], claim=c["claim"], verdict="pinned", tests=["JR1"], note="") for c in found_]
        tests = tests_list.scan(project)
        must(claims_map.judge(found_, entries, tests) == ([], []), "claims_map.py finds something wrong in a map where every claim names a test")
        entries[0]["claim"] = "Anyone puts coins in, and takes its own out."
        entries[1]["tests"] = ["JR9"]
        lines = "\n".join(claims_map.judge(found_, entries, tests)[0])
        must(all(w in lines for w in ("UNTIED", "earlier wording", "GONE", "`JR9` is no test of")), "claims_map.py does not name a claim with no entry, an entry with no claim or a test that is gone")

        # the ids a document or a comment cites, and the attack map
        put("audit/WHY.md", "# Why\n\n### WHY-1. One book\n\nBecause.\n")
        put("audit/SECURITY.md", "# Security\n\n| Id | The promise | Held by |\n| --- | --- | --- |\n| G-1 | It pays. | `JR1` |\n\n*not answered yet: G-2 comes next*\n")
        put("audit/NOTES.md", "G-1 and WHY-1 stand; G-3 does not, F-3 has no ledger, EIP-G-4 and G-5-6 are no ids.\n")
        put("audit/next.md", "**The next id is G-8.** The next free number: `WHY-4`.\nThe next id after G-9 is free.\n")
        put("audit/firm.md", "G-7\n")
        put(".forkproof/config.json", json.dumps({"src": "src", "test": "test", "otherIds": ["audit/firm.md"]}))
        project = compiler.Project(root)
        cited = [x.split(" is cited")[0] for x in docs.cited(project)]
        must(cited == ["audit/NOTES.md:1: `G-3`", "audit/next.md:2: `G-9`", "src/Jar.sol:8: `WHY-9`"], f"docs.py looks up the cited ids wrongly: {cited}")
        put("audit/ATTACK-MAP.md", "| Attack | Tests | Outcome | What the attacker meets |\n| --- | --- | --- | --- |\n| a | `JR1` | holds | x |\n| b | `JR8` | holds | x |\n"
                                   "| c | none | holds | x |\n| d | none | fine | x |\n| e | none | open | x |\n| f | none | by design | WHY-1 |\n")
        kinds = [x.split("  ")[0] for x in check_docs.attack_map(project, tests)]
        must(kinds == ["MISSING", "NO TEST", "NOT READ", "NO FINDING"], f"check_docs.py reads the attack map wrongly: {kinds}")
        drop("audit")

        # what a planted bug is measured by
        red, ran, _ = mutate.outcome('{"test/A.t.sol:A":{"test_results":{"test_A1_x()":{"status":"Success"},"testFuzz_A2_y(uint256)":{"status":"Failure"},"setUp()":{"status":"Failure"}}}}', "")
        must(set(red) == {"testFuzz_A2_y", "setUp of A"} and "test_A1_x" in ran and mutate.drawn(["testFuzz_A2_y"]) and not mutate.drawn(["test_A1_x"]), "mutate.py reads the result of forge wrongly")
        must(mutate.outcome("", "Error: Compiler run failed:\nError (7576): Undeclared identifier.")[2].startswith("Error (7576)"), "mutate.py does not say why a copy does not build")
        must(mutate.place(project, {"file": "src/Jar.sol", "find": "external", "replace": "public"})[0] is None and mutate.place(project, {"file": "src/Jar.sol", "find": "written = 1;", "replace": ""})[0],
             "mutate.py must plant a bug only where its text stands exactly once")
        # a kill is kept while the test that made it is the same, and asked again once its body changed
        bug = {"id": "P1", "file": "src/Jar.sol", "find": "written = 1;", "replace": ""}
        kill = {"P1": {"verdict": "KILLED", "by": ["test_JR1_x"], "code": mutate.code_of(project, bug), "bodies": {"test_JR1_x": "aa"}}}
        must(mutate.current(project, bug, kill, "", {"test_JR1_x": "aa"}) and not mutate.current(project, bug, kill, "", {"test_JR1_x": "bb"}) and not mutate.current(project, bug, kill, "", {}),
             "mutate.py keeps a kill after the test that made it was rewritten or removed, or forgets one that stands")
        must(not docs.PLACEHOLDER.search(docs.EXPLAINS.sub("", "`not answered yet` marks what only a person can say.\n  STATE: FINE (who, YYYY-MM-DD): why."))
             and docs.PLACEHOLDER.search(docs.EXPLAINS.sub("", "*not answered yet: the first entry*")), "docs.py takes the words that explain a mark for the mark")
        try:
            mutate.Copy(project, os.path.join(root, "copy"), 1, [])
            bad.append("mutate.py takes a folder inside the project for its copy")
        except SystemExit:
            pass

        # the bugs the script reads off the contracts: each stands once in its file, changes it, and is written one time only
        index = indexer.build(compiler.Project(root), with_tests=False)
        first, could = _bugs.propose(project, index, [], 60)
        kinds = {m["kind"] for m in first}
        must({"guard", "write", "event"} <= kinds and len(first) == min(could, 60) >= 5, f"mutate.py --propose reads {could} bugs off the fixture, of the kinds {sorted(kinds)}")
        must(all((read(os.path.join(root, m["file"])) or "").count(m["find"]) == 1 and m["find"] != m["replace"] and mutate.place(project, m)[0] for m in first), "mutate.py --propose writes a bug that cannot be planted")
        again, _ = _bugs.propose(project, index, first, 60)
        must(len({m["id"] for m in first + again}) == len(first + again) and not {(m["find"], m["replace"]) for m in again} & {(m["find"], m["replace"]) for m in first}, "mutate.py --propose writes a bug that is in the list already, or gives two of them one id")
        must([_bugs.other_rounding(x, {"mulDiv", "mulDivUp"}) for x in ("mulDivUp", "mulDiv", "mulDivDown", "transfer")] == ["mulDiv", "mulDivUp", "mulDivUp", ""]
             and _bugs.other_rounding("mulDivUp", set()) == "mulDivDown", "mutate.py --propose names a rounding function the project does not have")
        must(len(_bugs.propose(project, index, [], 3)[0]) == 3, "mutate.py --propose does not hold to the number it was given")

        # the auditors' lists: started once, answered row by row, and an answer that does not stand is named
        def lists(*more):
            say, args = io.StringIO(), sys.argv
            sys.argv = ["auditors.py", root, *more]
            code = 0
            try:
                with contextlib.redirect_stdout(say):
                    auditors.main()
            except SystemExit as e:
                code = e.code or 0
            finally:
                sys.argv = args
            return code, say.getvalue()
        put("audit/WHY.md", "# Why\n\n### WHY-1. One book\n\nBecause.\n")
        lists("--start", "sweep", "dec")
        rel = ".forkproof/firms/dec.md"
        fresh = read(os.path.join(root, rel)) or ""
        dec = next(x for x in firmlists.firms() if x["key"] == "dec")
        mine = auditors.alone(next(x for x in auditors.look(project, False)["lists"] if x["key"] == "dec"))    # what the code answers has no line
        asked = [r for r in dec["rows"] if r["id"] not in mine]
        must(all((f"| {r['id']} |" in fresh) == (r in asked) for r in dec["rows"]) and len(asked) > 9 and "This is not an audit by" in fresh, "auditors.py --start leaves a row of a list out, or does not say that the firm audited nothing")
        must(lists("--check")[0] == 0 and lists("--strict")[0] == 1, "auditors.py --check refuses a list that was only started, or --strict takes it as answered")

        def answer(*rows):
            text = fresh
            for r, (verdict, tests_, why) in zip(asked, rows):
                line = next(x for x in fresh.split("\n") if x.startswith(f"| {r['id']} |"))
                text = text.replace(line, line.replace("|  |  |  |", f"| {verdict} | {tests_} | {why} |"))
            put(rel, text)
            return [x.split(": ", 2)[2] for x in lists("--check")[1].split("\n") if x.startswith("WRONG ANSWER")]
        wrong = answer(("ALREADY SAFE", "`JR1`", ""), ("ALREADY SAFE", "`JR9`", ""), ("NEW COVERAGE", "", ""), ("N/A", "", "no"), ("BY DESIGN", "", "WHY-1"), ("BY DESIGN", "", "WHY-7"),
                       ("OPEN FINDING", "", "F-9"), ("FINE", "", ""), ("READ", "", "Jar.takeOut, line by line: one path, and it checks first"))
        must(any("too short" in w for w in wrong), "auditors.py says that a short reason is no reason")
        must(sorted(w.split(" ")[0] for w in wrong) == ["`BY", "`JR9`", "`N/A`", "`NEW", "`OPEN", "the"], f"auditors.py judges the answers of a list wrongly: {wrong}")
        before_ = read(os.path.join(root, rel))
        lists("--start", "dec")
        must(read(os.path.join(root, rel)) == before_, "auditors.py --start changes answers that were written")
        gone = next(x for x in before_.split("\n") if x.startswith(f"| {asked[-1]['id']} |"))
        put(rel, before_.replace(gone + "\n", ""))
        lists("--start", "dec")
        must(gone in (read(os.path.join(root, rel)) or ""), "auditors.py --start does not add a row the skill's list has and the document has not")
        lists("--index")
        must("**None of these firms audited this project.**" in (read(os.path.join(root, ".forkproof", "firms", "README.md")) or ""), "auditors.py --index does not say that no firm audited the project")
        drop("audit")

        # setting a project up: what is there stays, and a second run writes nothing
        put("scripts/check.sh", "mine\n")
        args, say = sys.argv, io.StringIO()
        try:
            for _ in range(2):
                say = io.StringIO()
                sys.argv = ["init.py", root, "--auditors", "--ci"]
                with contextlib.redirect_stdout(say):
                    init.main()
        finally:
            sys.argv = args
        there = [f for f in ("audit/ARCHITECTURE.md", "audit/ATTACK-MAP.md", "audit/START-HERE.md", "AGENT-SYNC.md", ".claude/rules/fp-agent-handoff.md", ".github/workflows/forkproof-gate.yml")
                 if not os.path.isfile(os.path.join(root, f))]
        must(not there and not os.path.exists(os.path.join(root, "audit", "MUTATION.md")), f"init.py does not write {', '.join(there) or 'only what it should: MUTATION.md comes with a first result'}")
        must(read(os.path.join(root, "scripts", "check.sh")) == "mine\n" and os.path.isfile(os.path.join(root, ".forkproof", "check.sh")), "init.py wrote over a script of the project, or did not write its own gate")
        must("\n0 written" in say.getvalue() and "AGENT-SYNC.md" in (read(os.path.join(root, ".gitignore")) or ""), "a second run of init.py writes something, or git does not ignore the agents' log")
        text = read(os.path.join(root, "audit", "ARCHITECTURE.md")) or ""
        must("`Jar.balanceOf`" in text and "### `Jar.takeOut`" in text, "audit/ARCHITECTURE.md is written without the project's own storage and calls")
        index = indexer.build(compiler.Project(root), with_tests=False)
        must(index.get("ok") and check_docs.architecture(project, index) == ([], []), "check_docs.py finds a fault in an ARCHITECTURE.md that init.py has just written")
        gate = os.path.join(init.ASSETS, "check.sh")
        if shutil.which("bash") and subprocess.run(["bash", "-n", gate], capture_output=True).returncode:
            bad.append("assets/project/check.sh is no valid shell script")

    # the lists that ship: every row has a check, something to try and the firm's file, and its class is one of the skill's own
    classes, ids = {x[:2] for x in os.listdir(os.path.join(SKILL, "references", "audit", "bug-classes")) if x[:2].isdigit()}, set()
    for lst in firmlists.firms():
        for r in lst["rows"]:
            must(all(r.get(k) for k in ("id", "check", "try", "from")) and r.get("topic") in firmlists.TOPICS and (r.get("class") == "new" or r.get("class") in classes) and r["id"] not in ids,
                 f"data/auditors/{lst['key']}.json: the row {r.get('id')} is not whole, or its id stands twice")
            ids.add(r["id"])
        must(all(len(x["commit"]) == 40 and x.get("licence") for x in lst["sources"]) and lst["sources"], f"data/auditors/{lst['key']}.json names no commit or no licence of its source")
    n = len(firmlists.sweep()["rows"])
    must(len(firmlists.firms()) == 12 and len(ids) > 1000 and n > 300, f"the auditors' lists are {len(firmlists.firms())} with {len(ids)} rows, and the sweep has {n}")

    # the code on a chain against the code of a build
    meta = "a2646970667358221220" + "11" * 32 + "64736f6c634300081c0033"
    build = {"object": "6001" + "00" * 32 + "73__$aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa$__" + "5b" + meta, "immutables": {"7": [(2, 32)]}, "links": {"src/L.sol:L": [(35, 20)]}}
    chain = lambda cap="05", lib="22", body="5b", m=meta: bytes.fromhex("6001" + "00" * 31 + cap + "73" + lib * 20 + body + m)
    at = "0x" + "33" * 20
    same, other, fingerprint, short = (check_deployed.compare(build, c, at) for c in (chain(), chain(body="5c"), chain(m=meta.replace("11" * 32, "12" * 32)), chain()[:-1]))
    must(same["same"] and any("0x" + "22" * 20 in x for x in same["lines"]) and any(x.endswith("05") for x in same["lines"]), "check_deployed.py does not take the immutables and the libraries out, or does not say what they are")
    must(not other["same"] and not other["metadata"] and not short["same"], "check_deployed.py does not see one changed byte, or a missing one")
    must(not fingerprint["same"] and fingerprint["metadata"], "check_deployed.py does not tell a changed fingerprint from changed code")

    # the places of the audit checks that wait: counted once, the same in the gate and in the list of what is left
    def place(sev, state=None, stale=False):
        return {"sev": sev, "answer": {"state": state, "stale": stale} if state else None}
    counted = lambda *hits: [x.split("  ")[-1].split(" place")[0].strip() + (" broken" if "broken" in x else " to read") for x in check_docs.open_checks(list(hits))]
    must(counted(place("fail", "ok"), place("look"), place("look")) == ["2 to read"],
         f"check_docs.py counts a broken rule that has a written answer as waiting, or takes it off the places to read: {counted(place('fail', 'ok'), place('look'), place('look'))}")
    must(counted(place("fail", "issue"), place("look", "ok"), place("look", "ok", True), place("note")) == ["1 broken", "1 to read"],
         "check_docs.py must still count a broken rule recorded as an issue, and a place whose answer is about code that changed since")
    must(counted(place("fail"), place("look", "issue")) == ["1 broken"] and counted(place("fail", "ok"), place("look", "ok"), place("note")) == [],
         "check_docs.py must count a broken rule with no answer, and nothing where every place is answered")
    must([len(x) for x in checks.waiting([place("fail", "ok"), place("fail", "ok", True), place("look", "issue"), place("look")])] == [1, 1],
         "checks.waiting must give the places that break a rule and the places to read, each once")

    if len(bad) == before:
        print("ok    the checks of tests, comments, documents, dead code, planted bugs, the auditors' lists and deployed code find what is wrong, and nothing else")
