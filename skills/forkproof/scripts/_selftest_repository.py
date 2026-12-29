"""The part of `selftest.py` that tries what is said of the repository itself: its record of planted bugs, and the suite that compares its
documents and its settings with the build.

Each rule has two small projects, made here with invented names: one where the rule must speak, and one that looks the same and where it must
stay silent. A bug counted as killed in a function that was removed, a total nobody corrected, a word between backticks taken for a function, a
file that only moved called gone: each of these stops the self-test.

The suite is written into one small project and run by forge there three times: with everything right and every page written again in other words,
with one thing wrong for each question, and with a page empty, a page gone and a contract renamed. The contracts are compiled where solc is there, and forge is skipped with a line
where it is missing.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from _common import SKILL, read, write
import compiler
import firmlists
import indexer
import planted
import repository

SOL = "// SPDX-License-Identifier: MIT\npragma solidity 0.8.28;\n"
TOML = "[profile.default]\nsrc = 'src'\ntest = 'test'\nsolc = '0.8.28'\n"
PUT = """    /// @notice Pays in.
    function put(uint256 n) external {
        held[msg.sender] += n;
    }
"""
TAKE = """    /// @notice Pays out.
    function take(uint256 n) external {
        require(n != 0);
        held[msg.sender] -= n;
    }
"""
TILL = SOL + "/// @title Till\n/// @notice Holds what people pay in.\ncontract Till {\n    /// @notice What each holds.\n    mapping(address => uint256) public held;\n%s}\n"
SAFE = SOL + """import {Till} from "../Till.sol";
import {Sums} from "./Sums.sol";
/// @title Safe
/// @notice A till with a limit.
contract Safe is Till {
    /// @notice The limit.
    uint256 public immutable cap;
    modifier once() { _; }
    constructor(uint256 c) { cap = c; }
    /// @notice Adds two numbers.
    function open(uint256 a, uint256 b) external once returns (uint256) { return Sums.add(a, b); }
}
"""
SUMS = SOL + "/// @title Sums\nlibrary Sums { function add(uint256 a, uint256 b) internal pure returns (uint256) { return a + b; } function _half(uint256 a) private pure returns (uint256) { return a / 2; } }\n"
OLD = SOL + "/// @title Old\ncontract Old { uint256 x; function go() external { x = 1; } }\n"
TEST = SOL + """import {Till} from "../src/Till.sol";
/// @title  Till - T1: a payment in
contract TillTest {
    /// @notice T1: a payment in is booked.
    function test_T1_aPaymentIsBooked() public { Till t = new Till(); t.put(3); require(t.held(address(this)) == 3, "T1"); }
}
"""


MADE = []


def made(files):
    """A folder with these files. `run` takes all of them away at its end."""
    root = tempfile.mkdtemp(prefix="forkproof-repository-")
    MADE.append(root)
    for rel, text in files.items():
        write(os.path.join(root, *rel.split("/")), text if isinstance(text, str) else json.dumps(text))
    return root


def script(name, *args):
    """What a script of the skill prints, and how it ends."""
    p = subprocess.run([sys.executable, "-B", os.path.join(SKILL, "scripts", name), *args], capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
    return p.returncode, p.stdout + p.stderr


def git(root, *args):
    return subprocess.run(["git", "-C", root, "-c", "user.name=a", "-c", "user.email=a@example.org", "-c", "commit.gpgsign=false", *args], capture_output=True, text=True)


def run(bad):
    try:
        tried(bad)
    finally:
        while MADE:
            shutil.rmtree(MADE.pop(), ignore_errors=True)


def tried(bad):
    def want(what, is_, must):
        if is_ != must:
            bad.append(f"repository: {what}: {is_!r}, and it should be {must!r}")
    ready = compiler.Project(made({"foundry.toml": TOML, "src/Till.sol": TILL % PUT}))
    if not indexer.build(ready, with_tests=False).get("ok"):
        print("skip  the record of planted bugs: solc 0.8.28 is not here, and the names of a contract are read from what it compiles to")
        return
    the_list(want)
    the_page(want)
    without_a_list(want)
    print("ok    a planted bug whose code is gone is named, with the total that counts it, and a word that is no function is passed over")
    the_questions(want)
    the_permissions(want)
    the_suite(want)
    print("ok    the tests about the repository are offered for what a project has, ask for no key and no private page, and each one names what is wrong")


# ── the record of planted bugs ──
BUGS = [{"id": "M1", "file": "src/Till.sol", "find": "held[msg.sender] += n;", "replace": "held[msg.sender] = n;", "what": "a payment overwrites"},
        {"id": "M2", "file": "src/Till.sol", "find": "held[msg.sender] -= n;", "replace": "held[msg.sender] = 0;", "what": "a payment out empties", "equivalent": "nobody can see it"},
        {"id": "M3", "file": "src/Till.sol", "find": "require(n != 0);", "replace": "", "what": "nothing is asked"},
        {"id": "M4", "file": "src/Old.sol", "find": "x = 1;", "replace": "x = 2;", "what": "another number", "notReached": "no way there"}]


def listed(bugs=BUGS):
    """A project with the list, its results and its tables, as a run left them."""
    import mutate
    import tests_list
    root = made({"foundry.toml": TOML, "src/Till.sol": TILL % (PUT + TAKE), "src/Old.sol": OLD, "test/Till.t.sol": TEST, "audit/mutants.json": {"note": "ours", "mutants": bugs},
                 "audit/MUTATION.md": "# Bugs\n\nThe 4 bugs of the list, of which 2 were killed.\n\n" + planted.START + "\n" + planted.END + "\n"})
    p = compiler.Project(root)
    bodies = {t["name"]: t["body"] for t in tests_list.scan(p)}
    results = {}
    for m in bugs:
        said = mutate.answered(m)
        results[m["id"]] = dict(said or {"verdict": "KILLED", "by": list(bodies), "why": ""}, code=mutate.code_of(p, m), tests=mutate.tests_of(p), bodies=bodies)
    write(os.path.join(root, "audit", "mutation.json"), json.dumps({"results": results}))
    a, _, b = read(os.path.join(root, "audit", "MUTATION.md")).partition(planted.START + "\n")
    write(os.path.join(root, "audit", "MUTATION.md"), a + planted.START + "\n" + mutate.table(p, indexer.build(p, with_tests=False), bugs, results, {}) + "\n" + b)
    return root


def lines(text, *words):
    return [l for l in text.split("\n") if l.startswith(words)]


def the_list(want):
    said = lambda root: planted.said(planted.block(compiler.Project(root)))
    root = listed()
    page, bugs = os.path.join(root, "audit", "MUTATION.md"), os.path.join(root, "audit", "mutants.json")
    want("a list in step", script("mutate.py", root, "--check"), (0, "4 bugs, each killed or explained, on today's code\n"))
    before = read(page)
    # a file that only moved: said, and nothing is wrong
    os.makedirs(os.path.join(root, "src", "deep"))
    os.rename(os.path.join(root, "src", "Old.sol"), os.path.join(root, "src", "deep", "Old.sol"))
    end, text = script("mutate.py", root, "--check")
    want("a file that moved is said and fails nothing", (end, [l[:52] for l in lines(text, "MOVED", "MISSING", "OUT")]), (0, ["MOVED        audit/mutants.json: M4 (src/Old.sol): i"]))
    # a function and a file that are gone, a bug that was explained among them
    os.remove(os.path.join(root, "src", "deep", "Old.sol"))
    write(os.path.join(root, "src", "Till.sol"), TILL % PUT)
    end, text = script("check_docs.py", root)
    want("check_docs.py names every bug whose function or file is gone", [l.split(" mutate.py")[0] for l in lines(text, "MISSING")],
         ["MISSING      audit/mutants.json: `Till.take` is gone, and M2 and M3 were planted in it.", "MISSING      audit/mutants.json: `Old.go` is gone, and M4 was planted in it."])
    want("and the totals that still count them", [l.split(" mutate.py")[0] for l in lines(text, "OUT OF DATE  audit/MUTATION")],
         ["OUT OF DATE  audit/MUTATION.md: it says `4 bugs in the list: 1 equivalent, 2 killed, 1 not reached.` and on the code of today it is `1 bug in the list: 1 killed.`",
          "OUT OF DATE  audit/MUTATION.md:3: it says 2 killed. That was the number of the list, and on the code of today it is 1",
          "OUT OF DATE  audit/MUTATION.md:3: it says 4 planted bugs. That was the number of the list, and on the code of today it is 1"])
    want("so the documents are not in step", end, 1)
    want("a check writes nothing", read(page), before)
    end, text = script("mutate.py", root, "--fix")
    want("--fix takes out what has no place any more", [m["id"] for m in json.loads(read(bugs))["mutants"]], ["M1"])
    want("prints each", [l.split(" (")[0] for l in lines(text, "taken out")], ["taken out    M2", "taken out    M3", "taken out    M4"])
    want("keeps what else the list holds", json.loads(read(bugs))["note"], "ours")
    want("and corrects the totals it wrote", said(root), (1, {"killed": 1}, 0))
    want("a sentence a person wrote stays as it is", read(page).split("\n")[2], "The 4 bugs of the list, of which 2 were killed.")
    want("and is named with the number it should have", [l.split(". When")[0] for l in lines(script("check_docs.py", root)[1], "NOT DECIDED  audit/MUTATION")],
         ["NOT DECIDED  audit/MUTATION.md:3: it says 2 killed, and the list gives 1", "NOT DECIDED  audit/MUTATION.md:3: it says 4 planted bugs, and the list gives 1"])
    # the function is there and the line is not: a person writes the bug again, and nothing counts it meanwhile
    root = listed()
    write(os.path.join(root, "src", "Till.sol"), TILL % (PUT + TAKE.replace("n != 0", "n > 0")))
    text = script("check_docs.py", root)[1]
    want("a line that changed in a function that is there", [l.split(". Write")[0] for l in lines(text, "MISSING", "TO WRITE     audit/mutants")],
         ["TO WRITE     audit/mutants.json: M3 (nothing is asked): `Till.take` is still there and the line is not: `require(n != 0);`"])
    script("mutate.py", root, "--fix")
    want("--fix keeps that bug, and counts it as no result", (len(json.loads(read(os.path.join(root, "audit", "mutants.json")))["mutants"]), said(root)), (4, (4, {"equivalent": 1, "killed": 1, "line gone": 1, "not reached": 1}, 0)))
    want("a second --fix changes nothing", (read(os.path.join(root, "audit", "MUTATION.md")), script("mutate.py", root, "--fix")[0])[0], read(os.path.join(root, "audit", "MUTATION.md")))
    # a line that stands in a function of another name now may be another line: not decided, and kept
    root = listed()
    desk = TILL.replace("Till", "Desk") % TAKE
    write(os.path.join(root, "src", "Till.sol"), TILL % PUT)
    write(os.path.join(root, "src", "Desk.sol"), desk.replace("function take", "function pay"))
    end, text = script("mutate.py", root, "--check")
    want("the same text in a function of another name", [l.split(". The same")[1].split(": when")[0] for l in lines(text, "NOT DECIDED  audit/mutants")], [" text stands in src/Desk.sol, in `Desk.pay`"] * 2)
    script("mutate.py", root, "--fix")
    want("and such a bug is not taken out", len(json.loads(read(os.path.join(root, "audit", "mutants.json")))["mutants"]), 4)
    write(os.path.join(root, "src", "Desk.sol"), desk)
    want("in a function of the same name it is the function that moved", len(lines(script("mutate.py", root, "--check")[1], "MOVED        audit/mutants")), 2)
    # contracts that do not compile say nothing about what is gone
    write(os.path.join(root, "src", "Till.sol"), TILL % "    function put( external {}\n")
    kept = read(os.path.join(root, "audit", "mutants.json"))
    want("--fix writes nothing while the contracts do not compile", (script("mutate.py", root, "--fix")[0], read(os.path.join(root, "audit", "mutants.json")) == kept), (2, True))


SPEAKS = {
    "a row for each bug": ("""# Bugs
3 bugs planted, three killed.

| Bug | Function | What | Killed by |
| --- | --- | --- | --- |
| 1 | `Till.put` | overwrites | `T1` |
| 2 | `Till.take` | pays twice | `T1` |
| 3 | `src/Gone.sol` | another number | `T1` |
""", ["MISSING 7: `Till.take` is gone", "MISSING 8: src/Gone.sol is gone", "OUT OF DATE 2: it says three killed: 1", "OUT OF DATE 2: it says 3 planted bugs: 1"]),
    "a row for each function, with its numbers": ("""# Bugs
Twelve bugs were planted.

| Function | Planted | Killed | Survived |
| --- | --- | --- | --- |
| `Till.put` | 5 | 5 | 0 |
| `Till.take` | 4 | 3 | 1 |
| `Safe.open` | 3 | 3 | 0 |
| **Total** | **12** | **11** | **1** |
""", ["MISSING 7: `Till.take` is gone", "OUT OF DATE 9: the total 12: 8", "OUT OF DATE 9: the total 11: 8", "OUT OF DATE 9: the total 1: 0", "OUT OF DATE 2: it says Twelve planted bugs: 8"]),
    "a column for the contract and one for the function": ("""# Bugs
| # | Contract | Function | What | Result |
| --- | --- | --- | --- | --- |
| 1 | `Till` | `put` | a | killed |
| 2 | `Safe` | `take()` | b | killed |
""", ["MISSING 5: `Safe.take` is gone"]),
    "rows under the name of their function": ("""# Bugs
## `Till.take`
2 mutants, 2 killed.

| Bug | Change | Killed by |
| --- | --- | --- |
| B1 | `-=` to `=` | `T1` |
| B2 | the check removed | `T1` |
## `Till.put`
| Bug | Change | Killed by |
| --- | --- | --- |
| B3 | `+=` to `=` | `T1` |
""", ["MISSING 7: `Till.take` is gone", "MISSING 8: `Till.take` is gone", "OUT OF DATE 3: it says 2 killed: 0", "OUT OF DATE 3: it says 2 planted bugs: 0"]),
    "a line of code that is not there": ("""# Bugs
| Where | Original | Planted | Result |
| --- | --- | --- | --- |
| `Till.put` | `held[msg.sender] += n - fee;` | `held[msg.sender] = n;` | killed |
| `src/Till.sol:900` | | x | killed |
""", ["MISSING 4: the line `held[msg.sender] += n - fee;` stands in no contract", "MISSING 5: src/Till.sol has 13 lines, and the row names line 900"]),
    "a number that cannot be followed": ("""# Bugs
The first round planted 40 bugs.

| Where | Bug | Result |
| --- | --- | --- |
| `Till.take`, `Till.put` | x | killed |
""", ["MISSING 6: `Till.take` is gone", "NOT DECIDED 2: it says 40 planted bugs"]),
    "a name that begins with an underscore": ("""# Bugs
| Function | Bug | Result |
| --- | --- | --- |
| `src/deep/Sums.sol` `_third` | x | killed |
| `Sums._third` | x | killed |
| `src/deep/Sums.sol` `half` | x | killed |
""", ["MISSING 4: `Sums._third` is gone", "MISSING 5: `Sums._third` is gone", "MISSING 6: `Sums.half` is gone"]),
    "a file that moved": ("""# Bugs
| File | Bug | Result |
| --- | --- | --- |
| `src/Sums.sol` | x | killed |
""", ["MOVED 4: src/Sums.sol is src/deep/Sums.sol now"]),
}
SILENT = """# Bugs
7 bugs, 6 killed. `rounding`, `uint256` and `Till.take` in a sentence are words.

| Where | Original | Bug | Killed by |
| --- | --- | --- | --- |
| `held`, `Till.held` | `held[...] += n` | `n` for `msg.sender`, `Math.max`, `Gone.thing` | `T1` |
| `Safe.put` | | the inherited one | `T1` |
| `Safe.constructor`, `once`, `cap` | | `uint256` | `test_T1_aPaymentIsBooked` |
| `Sums.add`, `deep/Safe.sol` | | x | `T1` |
| `src/deep/Sums.sol` `_half` | | x | `T1` |
| `Sums._half`, `_half()` | | x | `T1` |
| _Till.put_ | | x | `T1` |
| \\_half | | x | `T1` |
| the rounding, `rounding` | | x | `T1` |
| ~~`Till.take`~~ | | x | `T1` |

## No longer in the code

| Function | Bugs |
| --- | --- |
| `Till.take` | 4 |

## How to read it

| Verdict | Meaning |
| --- | --- |
| killed | a test of `Till.take` turned red |
"""


def the_page(want):
    root = made({"foundry.toml": TOML, "src/Till.sol": TILL % (PUT + TAKE), "src/deep/Safe.sol": SAFE, "src/deep/Sums.sol": SUMS})
    write(os.path.join(root, "src", "Till.sol"), TILL % PUT)
    p = compiler.Project(root)
    code = planted.Code(p, indexer.build(p, with_tests=False))

    def brief(text):
        page, out = planted.Page(code, "bugs.md", text), []
        for l in page.wrong + page.todo:
            kind, _, rest = l.partition("bugs.md:")
            line, _, words = rest.partition(": ")
            head = words.split(". ")[0].split(", and ")[0] if "it says" in words or "names line" not in words else words.split(". ")[0]
            head = head.split(": write that")[0].split(" counts ")[0]
            out.append(f"{kind.strip()} {line}: {head}" + (": " + words.rsplit("It should say ", 1)[1] if "It should say " in words else ""))
        return out
    for what, (text, must) in SPEAKS.items():
        want(what, brief(text), must)
    want("a page in which nothing is gone", brief(SILENT), [])
    want("the same rows, once their writer took out what is gone and corrected the total", brief(SPEAKS["a row for each bug"][0].replace("3 bugs planted, three", "1 bug planted, 1").split("| 2 |")[0]), [])


def without_a_list(want):
    """A project that keeps its record as a page of its own, under a name of its own, with Hardhat's settings beside it: no list is asked for."""
    text = "# Planted\n\n| Where | Bug | Result |\n| --- | --- | --- |\n| take | x | killed |\n| rounding | x | killed |\n| `Till.put` | x | killed |\n"
    root = made({"foundry.toml": TOML, "src/Till.sol": TILL % (PUT + TAKE), "notes/tried.md": text, ".forkproof/config.json": {"documents": {"mutation": "notes/tried.md"}}})
    end, said = script("mutate.py", root, "--check")
    want("a page with every function there", (end, "3 rows read, and none names code that is gone" in said), (0, True))
    write(os.path.join(root, "src", "Till.sol"), TILL % PUT)
    end, said = script("mutate.py", root, "--check")
    want("a bare word, with no history to look it up in, is not decided", (end, [l.split(" is no name")[0] for l in lines(said, "NOT DECIDED")]), (0, ["NOT DECIDED  notes/tried.md:5: `take`", "NOT DECIDED  notes/tried.md:6: `rounding`"]))
    write(os.path.join(root, "src", "Till.sol"), TILL % (PUT + TAKE))
    if git(root, "init").returncode:
        return
    git(root, "add", "-A")
    git(root, "commit", "-m", "one")
    write(os.path.join(root, "src", "Till.sol"), TILL % PUT)
    git(root, "commit", "-am", "two")
    end, said = script("mutate.py", root, "--check")
    want("git shows which word was a function, and which never was", (end, [l.split(" is gone")[0] for l in lines(said, "MISSING", "NOT DECIDED")]), (1, ["MISSING      notes/tried.md:5: `take`"]))
    want("a page kept by hand is not written to", (script("mutate.py", root, "--fix")[0], read(os.path.join(root, "notes", "tried.md")) == text), (1, True))


# ── the suite about the repository ──
BANK = SOL + """import {Safe} from "../lib/open-parts/src/Safe.sol";
import {IFeed} from "./IFeed.sol";
import {IBank} from "./IBank.sol";
contract Bank is IBank {
    uint256 public paid;
    IFeed public feed;
    function pay(uint256 a) external { paid += Safe.twice(a) * feed.price(); }
}
"""
BANKED = SOL + """import {Bank} from "../contracts/Bank.sol";
import {Drawer} from "../more/Drawer.sol";
interface Chain { function createSelectFork(string calldata a, uint256 b) external; function skip(bool a) external; }
/// @title  Bank - BK1 to BK2: payments
contract BankTest {
    Chain constant vm = Chain(address(uint160(uint256(keccak256("hevm cheat code")))));
    /// @notice BK1: a payment is counted.
    function test_BK1_aPaymentIsCounted() public { new Bank(); new Drawer(); }
    /// @notice BK2: the live feed answers.
    function test_BK2_theLiveFeedAnswers() public {
        // no node is asked here
        vm.skip(true);
        vm.createSelectFork("main", 19_000_000);
    }
}
"""
THREATS = """# Threats

Anyone calls `Bank.pay(uint256)` and `open()`.

| Who | Can | Cannot |
| --- | :-: | --- |
| Anyone | pay | take what is not theirs |

| Id | Rule | Test |
| --- | --- | --- |
| R-1 | a payment is counted | `BK1` |
| R-2 | the drawer opens once | no test: a person looks |
"""
DOCS = {"security": "docs/threats.md", "architecture": "docs/how-it-works.md", "dependencies": "docs/needs.md"}
WHOLE = {
    "foundry.toml": "[profile.default]\nsrc = 'contracts'\ntest = 'test'\nlibs = ['lib']\nsolc = '0.8.28'\n",
    ".gitignore": "out/\ncache/\n.env\nnotes/\n", ".forkproof/config.json": {"src": ["contracts", "more"], "documents": DOCS},
    "lib/open-parts/src/Safe.sol": SOL + "library Safe { function twice(uint256 a) internal pure returns (uint256) { return a * 2; } }\n", "lib/open-parts/package.json": {"version": "4.9.1"},
    "contracts/IFeed.sol": SOL + "interface IFeed { function price() external view returns (uint256); }\n", "contracts/IBank.sol": SOL + "interface IBank { function pay(uint256 a) external; }\n",
    "contracts/Bank.sol": BANK, "more/Drawer.sol": SOL + "contract Drawer { bool public shut; function open() external { shut = false; } receive() external payable {} }\n", "more/Errors.sol": SOL + "error No();\n",
    "docs/how-it-works.md": "# How it works\n\nPeople pay the `Bank`; the Drawer is beside it.\n", "docs/threats.md": THREATS,
    "docs/needs.md": "# What it needs\n\nThe price is read through `IFeed`.\n\n| Library | Version |\n| --- | --- |\n| Open Parts | 4.9.1 |\n",
    "script/Ship.s.sol": SOL + 'import {Bank} from "../contracts/Bank.sol";\ninterface Sender { function startBroadcast() external; }\n// the private key stays in the keystore\ncontract Ship { function run() external { Sender(address(1)).startBroadcast(); new Bank(); } }\n',
    "test/Bank.t.sol": BANKED,
}
EVERY = ["compiler", "helpers", "libraries", "licence", "leftovers", "architecture", "entry-points", "outside-parts", "rules", "roles", "switched-off", "live-block", "deploy-keys"]


def whole(change=None, tracked=True):
    """The whole project with some files changed, one that is None left out."""
    root = made({k: v for k, v in dict(WHOLE, **(change or {})).items() if v is not None})
    if tracked:
        git(root, "init")
        git(root, "add", "-A")
        git(root, "commit", "-m", "one")
    return root


def planned(root):
    project = compiler.Project(root)
    return project, repository.plan(project, indexer.build(project))


def the_questions(want):
    """A question is offered when the project has what it reads. Else it is left out, and the reason names the file."""
    _, rows = planned(whole())
    want("a project that has every document and setting gets every question", ([r["key"] for r in rows if r["state"] == "write"], [r for r in rows if r["state"] != "write"]), (EVERY, []))
    ids = {r["id"] for lst in firmlists.every() for r in lst["rows"]}
    want("every row a question says it answers is a row of the lists", [r["id"] for q in repository.data()["questions"] for r in q["rows"] if r["id"] not in ids], [])
    settings, needs = WHOLE["foundry.toml"], {"entry-points", "rules", "roles"}
    asked = dict(WHOLE[".forkproof/config.json"])
    for what, change, keys, word in (
        ("a page git ignores", {".gitignore": "docs/threats.md\n"}, needs, "docs/threats.md to read: git ignores it"),
        ("the ledger of the findings", {".forkproof/config.json": dict(asked, documents=dict(DOCS, findings="docs/threats.md"))}, needs, "it is the ledger of the findings"),
        ("a folder that holds a keystore", {"script/deployer.keystore": "x"}, {"deploy-keys"}, "it holds deployer.keystore"),
        ("a folder that holds a private file", {".gitignore": "test/mine/\n", "test/mine/notes.txt": "x"}, {"rules", "switched-off", "live-block"}, "git ignores test/mine/ in it"),
        ("a file the person keeps from every test", {"foundry.toml": settings + "fs_permissions = [{ access = 'read', path = 'docs' }, { access = 'none', path = 'docs/needs.md' }]\n"}, {"outside-parts"}, "keeps every test away from it"),
        ("a page that is empty", {"docs/how-it-works.md": "\n"}, {"architecture"}, "docs/how-it-works.md is empty"),
        ("a page that is not there", {"docs/needs.md": None}, {"outside-parts"}, "the project has no docs/needs.md"),
        ("a compiler nobody names", {"foundry.toml": settings.replace("solc = '0.8.28'\n", "")}, {"compiler"}, "names no exact compiler"),
        ("settings that differ on purpose", {"foundry.toml": settings + "compilation_restrictions = [{ paths = 'more/Drawer.sol', min_optimizer_runs = 9 }]\n"}, {"compiler"}, "on purpose"),
        ("a library whose version nothing says", {"lib/open-parts/package.json": {"name": "parts"}}, {"libraries"}, "which version of lib/open-parts is installed"),
        ("a page without tables", {"docs/threats.md": "`pay` and `open` are for anyone.\n"}, {"rules", "roles"}, "has no table"),
        ("a test in another language", {"test/bank.test.js": "describe('Bank', () => { it('pays', async () => { await ethers.getContractFactory('Bank'); }); });\n"}, {"rules"}, "in Solidity only"),
        ("no script and no live test", {"script/Ship.s.sol": None, "test/Bank.t.sol": BANKED.replace("createSelectFork", "roll")}, {"live-block", "deploy-keys"}, "no "),
    ):
        _, rows = planned(whole(change))
        left = {r["key"]: r["why"] for r in rows if r["state"] == "left"}
        want(f"{what} leaves out its questions and says why", (set(left), [w for w in left.values() if word not in w]), (keys, []))
    _, rows = planned(whole({"contracts/Bank.sol": BANK.replace('import {Safe} from "../lib/open-parts/src/Safe.sol";\n', "").replace("Safe.twice(a)", "a")}))
    want("with no library in the contracts, the test says that none is", ([r["key"] for r in rows if r["key"] in ("alone", "libraries")], [r["state"] for r in rows if r["key"] == "alone"]), (["alone"], ["write"]))
    for what, change, must in (
        ("the lock file of forge says a tag", {"foundry.lock": {"lib/open-parts": {"tag": {"name": "v4.9.1", "rev": "a" * 40}}}}, ("foundry.lock", "$['lib/open-parts'].tag.name")),
        ("the lock file of npm says it where git ignores the packages", {"lib/open-parts/package.json": None, "package-lock.json": {"packages": {"lib/open-parts": {"version": "4.9.1"}}}}, ("package-lock.json", ".packages['lib/open-parts'].version")),
    ):
        want(what, repository._version_of(compiler.Project(whole(change)), "lib/open-parts"), must)


def the_permissions(want):
    """What a test may read is asked for file by file, and nothing private is on the list."""
    project = compiler.Project(whole({"notes/plan.md": "x", ".env": "A=1", "keys/id_rsa": "x", "docs/secret-plan.pem": "x"}))
    for path, word in ((".", "every key"), ("", "every key"), (".env", "name of a key"), ("keys", "it holds id_rsa"), ("docs", "secret-plan.pem"), ("notes", "git ignores it"), ("notes/plan.md", "git ignores it"), ("../other", "not there"), ("nothing.md", "not there")):
        want(f"`{path}` is not asked for", word in repository.refused(project, path), True)
    os.symlink(os.path.join(project.root, ".env"), os.path.join(project.root, "more", "settings"))
    os.symlink(SKILL, os.path.join(project.root, "script", "skill"))
    want("a link is taken for what it leads to", ("name of a key" in repository.refused(project, "more"), "leads outside" in repository.refused(project, "script")), (True, True))
    want("a page, a folder of code and the build are", [repository.refused(project, p) for p in ("docs/threats.md", "contracts", "test")], ["", "", ""])
    os.makedirs(os.path.join(project.root, "out"))
    write(os.path.join(project.root, "out", "x.json"), "{}")
    want("the build is, though git ignores it", repository.refused(project, "out"), "")
    text = "[profile.default]\nfs_permissions = [ # why\n  { access = 'read', path = './out' }, # the build\n  { path = \"docs\", access = \"read\" },\n  { path = 'docs/a.md', access = 'none' },\n]\n[profile.ci]\nfs_permissions = [{ access = 'read', path = './' }]\n"
    given, clear = repository.granted(compiler.Project(whole({"foundry.toml": text})))
    want("the list of foundry.toml is read, and the one of another profile is not", (given, clear), ([("./out", "read"), ("docs", "read"), ("docs/a.md", "none")], True))
    want("the longest line decides", [repository._entry(p, given)[1] for p in ("out", "docs/b.md", "docs/a.md", "docsy")], ["read", "read", "none", ""])
    kept = compiler.Project(whole({"foundry.toml": text}))
    want("a folder that holds a file kept from every test", ("it holds docs/a.md" in repository.refused(kept, "docs"), repository.refused(kept, "docs/threats.md")), (True, ""))
    end, said = script("repository_tests.py", whole({"foundry.toml": WHOLE["foundry.toml"] + "fs_permissions = [{ access = 'read-write', path = './' }]\n"}), "--dry-run")
    want("a permission for the whole project is named, and the suite does not take it over", ("reach the whole project (`./`)" in said, ", ./," in said, end), (True, False, 0))


def the_suite(want):
    """The file is written once, runs, stays green when a page is only worded in another way, and is red for each thing that is wrong."""
    end, said = script("repository_tests.py", made({"hardhat.config.js": "module.exports = { solidity: '0.8.28' }\n", "contracts/A.sol": SOL + "contract A { }\n"}))
    want("a project forge does not build is told so", (end, "no foundry.toml" in said), (1, True))
    old = whole({".forkproof/config.json": dict(WHOLE[".forkproof/config.json"], ids={"test": "own"})})
    end, said = script("repository_tests.py", old, "--print", "--only", "licence,roles")
    want("a project with its own names gets tests with no id", (end, re.findall(r"function (test\w+)", said), "ID(" in said, "{{" in said, os.path.exists(os.path.join(old, "test", "Repository.t.sol"))),
         (0, ["test_everyFileOfTheContractsStatesItsLicence", "test_thePageSaysWhatEachRoleCanDoAndWhatItCannot"], False, False, False))
    root = whole({"test/Pages.t.sol": SOL + "/// @title  Pages - RP1: a page\ncontract PagesTest { /// @notice RP1: one page.\n function test_RP1_onePage() public {} }\n".replace("{}", "{ require(true); }")})
    before = read(os.path.join(root, "foundry.toml"))
    end, said = script("repository_tests.py", root, "--no-run")
    at = os.path.join(root, "test", "Repository.t.sol")
    suite = read(at) or ""
    want("the suite is written beside the other tests, under letters no test has", (end, len(re.findall(r"function test_RPO\d+_", suite)), "{{" in suite or "ID(" in suite or "//?" in suite), (0, len(EVERY), False))
    lines_ = re.findall(r'\{ access = "([\w-]+)", path = "([^"]*)" \}', suite)
    want("its list has each page by itself, to read alone, and stands above the contract", (lines_, bool(re.search(r"\n/// forge-config: default\.fs_permissions = \[[^\n]*\]\ncontract RepositoryTest \{", suite))), ([("read", p) for p in ("contracts", "docs/how-it-works.md", "docs/needs.md", "docs/threats.md", "lib/open-parts/package.json", "more", "out", "script", "test")], True))
    want("foundry.toml is the person's: it is not written to", read(os.path.join(root, "foundry.toml")) == before, True)
    end, said = script("repository_tests.py", root)
    want("a second run finds every question answered, and writes nothing", (end, "nothing to write" in said, read(at) == suite), (0, True, True))
    project = compiler.Project(root)
    index = indexer.build(project)
    held, part = repository.held(project, index), repository.held(project, index, whole=False)
    want("the rows a test holds are named with it", (held.get("CDS-21"), "CDS-24" in held, part.get("CDS-24", {}).get("tests"), bool(part.get("CDS-24", {}).get("left"))), (["RPO5"], False, ["RPO4"], True))
    bare = compiler.Project(whole())
    want("a tree without such a test holds no row", (repository.held(bare, indexer.build(bare)), repository.held(bare, indexer.build(bare), whole=False)), ({}, {}))
    write(at, suite.replace("/// @custom:repository licence", "///"))
    end, said = script("repository_tests.py", root)
    want("a file that exists is not written over", (end, "never writes over a file" in said), (1, True))
    write(at, suite)

    if not shutil.which("forge"):
        print("skip  the suite about the repository was written and not run: forge is not here")
        return
    os.remove(at)
    end, said = script("repository_tests.py", root)
    want("it runs what it wrote, with no line more in foundry.toml", (end, f"{len(EVERY)} passed; 0 failed" in said, read(at) == suite, read(os.path.join(root, "foundry.toml")) == before), (0, True, True, True))

    def forge():
        b = subprocess.run(["forge", "build", "--threads", "2"], cwd=root, capture_output=True, text=True, timeout=300)
        t = subprocess.run(["forge", "test", "--threads", "2", "--match-contract", "RepositoryTest"], cwd=root, capture_output=True, text=True, timeout=300)
        got = {n: why for why, n in re.findall(r"\[(PASS|FAIL[^\n]*)\] test_RPO(\d+)_", t.stdout)}
        if len(got) != len(EVERY):
            want("the suite is built and run", (b.stdout + b.stderr + t.stdout + t.stderr)[-1500:], "")
        return {EVERY[int(n) - 1]: why for n, why in got.items()}

    def change(rel, a, b):
        path = os.path.join(root, *rel.split("/"))
        want(f"the self-test finds what it changes in {rel}", a in (read(path) or ""), True)
        write(path, read(path).replace(a, b))
    # from here on the project takes the texts out of its reverts: the reasons below are read all the same
    change("foundry.toml", "solc = '0.8.28'\n", "solc = '0.8.28'\nrevert_strings = 'strip'\n")
    change("docs/threats.md", "Anyone calls `Bank.pay(uint256)` and `open()`.", "Two doors, for anyone at all:\n\n- `pay`, to pay in;\n- `open`, which moves nothing. It's free.")
    change("docs/how-it-works.md", "People pay the `Bank`; the Drawer is beside it.", "| Contract | Role |\n|---|---|\n| Bank | is paid |\n| Drawer | stands beside it |")
    change("docs/needs.md", "The price is read through `IFeed`.", "Nothing works without a price. IFeed gives it.")
    want("everything is right, in other words than before", {k: v for k, v in forge().items() if v != "PASS"}, {})
    write(os.path.join(root, "contracts", "New.sol"), "pragma solidity 0.8.28;\nimport {console} from \"../lib/forge-std/src/console.sol\";\n// TODO: finish\ncontract New { function poke() external { console.log(1); } }\ninterface IOracle { function look() external; }\n")
    write(os.path.join(root, "lib", "forge-std", "src", "console.sol"), SOL + "library console { function log(uint256) internal pure {} }\n")
    change("lib/open-parts/package.json", "4.9.1", "4.9.2")
    change("docs/threats.md", "take what is not theirs", "")
    change("docs/threats.md", "`BK1`", "`BK9`")
    change("test/Bank.t.sol", "import {Drawer}", 'import {New} from "../contracts/New.sol";\nimport {Drawer}')
    change("test/Bank.t.sol", "        // no node is asked here\n", "")
    change("test/Bank.t.sol", '"main", 19_000_000', '"main"')
    change("test/Bank.t.sol", "string calldata a, uint256 b", "string calldata a")
    change("script/Ship.s.sol", "function startBroadcast() external;", "function startBroadcast() external; function envUint(string calldata) external;")
    change("script/Ship.s.sol", "new Bank();", 'new Bank(); Sender(address(1)).envUint("PRIVATE_KEY");')
    change("test/Repository.t.sol", 'COMPILER = "0.8.28"', 'COMPILER = "0.8.27"')
    words = {"compiler": "was built by 0.8.28", "licence": "contracts/New.sol", "leftovers": "contracts/New.sol holds TODO", "helpers": "New is built from lib/forge-std/src/console.sol", "libraries": "lib/open-parts is installed at 4.9.2",
             "architecture": "`New` is not named", "entry-points": "`poke` is not named", "outside-parts": "`IOracle` is not named", "rules": "R-1 names no test", "roles": "what Anyone cannot do is not written",
             "switched-off": "test/Bank.t.sol line 14 skips a test", "live-block": "test/Bank.t.sol line 15 reads the newest block", "deploy-keys": "holds `private_key`"}
    got = forge()
    want("each test names the one thing that is wrong for it", {k: got.get(k) for k in EVERY if words[k] not in (got.get(k) or "")}, {})
    want("and names nothing that is right", [w for w in ("`Bank`", "`Drawer`", "`IFeed`", "`IBank`", "R-2", "Drawer.sol", "`pay`") if any(w in v for v in got.values())], [])
    write(os.path.join(root, "docs", "needs.md"), "\n")
    os.remove(os.path.join(root, "docs", "threats.md"))
    change("more/Drawer.sol", "contract Drawer", "contract Chest")
    change("test/Bank.t.sol", "Drawer}", "Chest}")
    change("test/Bank.t.sol", "new Drawer()", "new Chest()")
    write(os.path.join(root, "docs", "how-it-works.md"), "`Bank`, `New`, `Chest`.\n")
    got = forge()
    want("an empty page and a missing one are no pass", ("docs/needs.md is empty" in got.get("outside-parts", ""), got.get("entry-points", "PASS") != "PASS", got.get("roles", "PASS") != "PASS"), (True, True, True))
    want("the build of a contract that was renamed stays in the folder, and is not read", (os.path.exists(os.path.join(root, "out", "Drawer.sol", "Drawer.json")), got.get("architecture")), (True, "PASS"))


if __name__ == "__main__":
    wrong = []
    run(wrong)
    print("\n".join(wrong) or "all good")
    sys.exit(1 if wrong else 0)
