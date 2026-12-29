"""The part of `selftest.py` that tries whether a repository is read as its builders keep it, and stays as they keep it.

Each rule has two small repositories, made here with invented names: one where the answer is right, and one that looks the same
and is not. A mock with a function `test()` that would turn its folder into a test folder, two files of one name of which one
would be guessed, a page of GitHub about security that is no threat model, a workflow that names a test command and runs none, a
suite of random walks taken for the home of every new test, a second gate beside the project's own: each of these would send an AI to
the wrong place, or write a thing twice, and stops the self-test.

The last part writes: `init.py` in a project with its own order, twice, and every file of the project is as it was.

No compiler, no forge and no internet are needed: the places are read from the files as text.
"""
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile

from _common import SKILL
import compiler
import docs
import init
import places
import reading
import roadmap
import tests_list
import versions

SOL = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.24;\n"
BOX = SOL + "contract Box { uint256 public held; function put(uint256 n) external { held += n; } function drop() external { held = 0; } }\n"
LID = SOL + "contract Lid { function shut() external {} }\n"
MOCK = SOL + "contract Coin { function test() external pure returns (bool) { return true; } function mint(address to, uint256 n) external {} }\n"


def suite(name, *tests, more=""):
    return SOL + "contract %s {\n%s%s}\n" % (name, more, "".join(f"    function {t}() public {{ }}\n" for t in tests))


def made(files):
    """A folder with these files."""
    root = tempfile.mkdtemp(prefix="forkproof-places-")
    for rel, text in files.items():
        full = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(text)
    return root


def hashes(root):
    out = {}
    for base, _, names in os.walk(root):
        for n in names:
            full = os.path.join(base, n)
            with open(full, "rb") as fh:
                out[os.path.relpath(full, root)] = hashlib.sha256(fh.read()).hexdigest()
    return out


def opened(files):
    return compiler.Project(made(files))


def script(name, *args):
    """What a script of the skill prints, and how it ends."""
    p = subprocess.run([sys.executable, "-B", os.path.join(SKILL, "scripts", name), *args], capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    return p.returncode, p.stdout + p.stderr


def run(bad):
    def want(what, is_, must):
        if is_ != must:
            bad.append(f"places: {what}: {is_!r}, and it should be {must!r}")
    folders(want)
    kinds(want)
    live(want)
    a_new_test(want, bad)
    several_projects(want)
    documents(want, bad)
    own_lists(want)
    who_runs_the_tests(want)
    where_the_proofs_are(want)
    the_map(want, bad)
    set_up(want, bad)
    names(want, bad)
    apart(want, bad)
    print("ok    a repository is read as its builders keep it, and nothing of it is moved, renamed or written twice")


def folders(want):
    """Where the contracts and the tests are: the settings of the project, those of its toolchain, then what the files hold."""
    toml = "[profile.default]\nsrc = 'contracts'\ntest = 'spec'\n[profile.deep]\ntest = 'spec/deep'\n[profile.live]\ntest = 'onchain'\n"
    p = opened({"foundry.toml": toml, "contracts/Box.sol": BOX, "spec/Box.t.sol": suite("BoxTest", "test_put"), "onchain/Live.t.sol": SOL + "contract Live is BoxTest {}\n",
                "checks/More.t.sol": suite("More", "test_more"), "mocks/Coin.sol": MOCK, "test/readme.txt": "nothing"})
    want("the contracts, where foundry.toml says", p.src_folders, ["contracts"])
    want("the tests: the folder of the toolchain, the one of another profile, and one found by its tests", sorted(p.test_folders), ["checks", "onchain", "spec"])
    want("how the test folder is known", p.said.get("test"), "foundry.toml")
    want("a folder of mocks is read by nothing, and said", places.of(p)["stray"], ["mocks/Coin.sol"])
    # the settings of the project come first, and may name several folders
    p = opened({"foundry.toml": toml, ".forkproof/config.json": json.dumps({"src": ["contracts", "periphery"], "test": ["spec", "trials"]}), "contracts/Box.sol": BOX,
                "periphery/Lid.sol": LID, "spec/Box.t.sol": suite("BoxTest", "test_put"), "trials/Lid.t.sol": suite("LidTest", "test_shut")})
    want("two folders of contracts", p.src_folders, ["contracts", "periphery"])
    want("a test file of the second folder is a test", p.in_test("trials/Lid.t.sol"), True)
    want("a folder whose name only begins like one of them", p.in_src("contracts-old/Box.sol"), False)
    # a list of the toolchain's settings, in either quotes and over several lines
    for libs in ('["one", "two"]', "['one', 'two/']", '[\n  "one",   # ours\n  "two",\n]'):
        want("the libraries of foundry.toml written as " + repr(libs), opened({"foundry.toml": "[profile.default]\nlibs = " + libs + "\nsrc = 'code'\n", "code/Box.sol": BOX}).libs, ["one", "two"])
    # a path out of the project is not followed
    p = opened({"foundry.toml": "", ".forkproof/config.json": json.dumps({"src": "../elsewhere", "test": "/etc"}), "src/Box.sol": BOX, "test/Box.t.sol": suite("BoxTest", "test_put")})
    want("a setting that leaves the project", (p.src_folders, p.test_folders), (["src"], ["test"]))


def kinds(want):
    """What a test is for is read from the test."""
    k = places.kinds_of
    want("one file with two kinds", k("test/A.t.sol", suite("A", "test_a", "invariant_b")), {"unit": 1, "invariant": 1})
    want("a helper that is named like a test and that nobody outside may call", k("test/A.t.sol", SOL + "contract A { function testHelper() internal {} function test_a() public {} }"), {"unit": 1})
    want("a test that measures", k("test/A.t.sol", SOL + "contract A { function test_a() public { vm.startSnapshotGas(\"a\"); } function test_b() public {} }"), {"gas": 1, "unit": 1})
    want("a test that measures, after one that does not", k("test/A.t.sol", SOL + "contract A { function test_b() public {} function test_a() public { vm.startSnapshotGas(\"a\"); } }"), {"unit": 1, "gas": 1})
    want("a file whose path says gas", k("test/gas/Costs.t.sol", suite("Costs", "test_a")), {"gas": 1})
    want("a word that only holds gas", k("test/Gasket.t.sol", suite("Gasket", "test_a")), {"unit": 1})
    want("a file that only declares the call in an interface", k("test/A.t.sol", SOL + "interface Vm { function createSelectFork(string calldata url) external returns (uint256); }\ncontract A { function test_a() public {} }"), {"unit": 1})
    want("a test that asks for a live chain", k("test/A.t.sol", suite("A", "test_a", more='    function setUp() public { vm.createSelectFork("main"); }\n')), {"live": 1})
    want("a test a prover runs", k("test/A.t.sol", suite("A", "check_a", "prove_b")), {"symbolic": 2})
    want("the empty `test()` that keeps a mock out of a coverage report", k("test/A.sol", SOL + "contract A { function test() public {} function test_a() public {} }"), {"unit": 1})
    want("a test that is only called test", k("test/A.sol", SOL + "contract A { function test() public { assert(true); } }"), {"unit": 1})
    want("a test in a comment", k("test/A.t.sol", compiler._no_comments(SOL + "contract A { // function test_a() public {}\n}")), {})


def live(want):
    """A test that reaches a live chain through the contract it inherits is one, and a test that only inherits it is not."""
    base = SOL + """abstract contract Chains {
        modifier onMain() { _on("main"); _; }
        function setUp() public virtual { _on("main"); }
        function _on(string memory url) internal { try Chains(payable(address(this))).ask{gas: 1}(url) {} catch {} }
        function ask(string memory url) external { require(bytes(url).length != 0, "one ) } in a string"); bytes memory b = bytes('and ) } another'); vm.createSelectFork(url); }
        function each(bytes4 what) internal { (bool ok,) = address(this).call(abi.encodeWithSelector(what)); require(ok); }
    }
    library Web { function open(string memory url) internal { vm.createFork(url); } }
    """
    empty = "function setUp() public override { box = 1; }"                         # the same contract, whose own setUp takes the place of the one that asks
    one = lambda body, head="contract A is Chains", more=None: places.of(opened({"foundry.toml": "", "src/Box.sol": BOX, "test/base/Chains.sol": base, "test/A.t.sol": SOL + 'import "./base/Chains.sol";\n' + head + " { uint box; " + body + " }\n", **(more or {})}))
    got = lambda *a, **b: one(*a, **b)["files"]["test/A.t.sol"]
    yes, no = {"live": 1}, {"unit": 1}
    want("a test whose inherited setUp asks for a chain", got("function test_a() public {}"), yes)
    want("one whose own setUp takes its place", got(empty + " function test_a() public {}"), no)
    want("one whose own setUp calls it too", got("function setUp() public override { super.setUp(); } function test_a() public {}"), yes)
    want("two tests, of which one asks", got(empty + ' function test_a() public { _on("main"); } function test_b() public { box = 2; }'), {"live": 1, "unit": 1})
    want("a test under a modifier that asks", got(empty + " function test_a() public onMain {}"), yes)
    want("a test that hands its own function to a helper", got(empty + " function test_a() public { each(this.run.selector); } function run() external onMain {}"), yes)
    want("one whose function asks for nothing", got(empty + " function test_a() public { each(this.run.selector); } function run() external { box = 3; }"), no)
    want("a test that calls a library that asks", got('function test_a() public { Web.open("main"); }', "contract A"), yes)
    want("a test that only names it", got("function test_a() public { box = type(Web).creationCode.length; }", "contract A"), no)
    want("a function of the same name with other parameters", got(empty + " function _on(uint n) internal { box = n; } function test_a() public { _on(4); }"), yes)
    want("a function that takes the place of the one that asks", got(empty + " function _on(string memory) internal override {} function test_a() public onMain {}"), no)
    want("a call of that name on another contract", got(empty + " Other other; function test_a() public { other.ask(\"main\"); }"), no)
    want("a test of a contract two inheritances away", got("function test_a() public {}", "abstract contract Mid is Chains {} contract A is Mid"), yes)
    # a base two files declare: the one the file imports, and none when nothing says which
    twin = {"test/other/Chains.sol": SOL + "abstract contract Chains { function setUp() public virtual {} }\n", "test/B.t.sol": SOL + "contract B is Chains { function test_b() public {} }\n"}
    want("a base whose name two files have, and nothing says which", one("function test_a() public {}", more=twin)["files"]["test/B.t.sol"], no)
    # one file, a contract that runs on a chain and one that does not
    both = one("function test_a() public {}", more={"test/C.t.sol": SOL + 'contract C { function setUp() public { vm.createSelectFork("main"); } function test_c() public {} }\ncontract D { function test_d() public {} }\n'})
    want("a file with a contract on a live chain and one that is not", both["files"]["test/C.t.sol"], {"live": 1, "unit": 1})
    want("how many tests run against a live chain", sum(x["tests"] for x in both["kinds"]["live"]), 2)


def a_new_test(want, bad):
    """Beside the tests of its kind, named as the project names its files, and never where a suite of random walks is."""
    new = lambda files, kind, c="Box", f="": places.new(opened(files), kind, c, f)[0]
    flat = {"foundry.toml": "", "src/Box.sol": BOX, "test/LidTest.sol": suite("LidTest", "test_shut"), "test/HatTest.sol": suite("HatTest", "test_hat")}
    want("a project with all its tests in one folder", new(flat, "unit"), "test/BoxTest.sol")
    want("and its first invariant", new(flat, "invariant"), "test/BoxInvariantTest.sol")
    sorted_ = {"foundry.toml": "", "src/Box.sol": BOX, "test/unit/Lid.t.sol": suite("A", "test_a"), "test/walks/Lid.t.sol": suite("B", "invariant_a")}
    want("a project with a folder for each kind, a unit test", new(sorted_, "unit"), "test/unit/Box.t.sol")
    want("a project with a folder for each kind, an invariant", new(sorted_, "invariant"), "test/walks/BoxInvariant.t.sol")
    want("a kind it has none of", new(sorted_, "gas"), "test/gas/BoxGas.t.sol")
    want("a project with no test yet", new({"foundry.toml": "", "src/Box.sol": BOX}, "unit"), "test/Box.t.sol")
    mirror = {"foundry.toml": "", "src/core/Box.sol": BOX, "src/core/Lid.sol": LID, "src/side/Hat.sol": LID.replace("Lid", "Hat"), "src/side/Pin.sol": LID.replace("Lid", "Pin"),
              "test/core/Lid.t.sol": suite("A", "test_a"), "test/core/Box.t.sol": suite("C", "test_a"), "test/side/Hat.t.sol": suite("B", "test_a")}
    want("a project whose tests stand as its contracts do", new(mirror, "unit", "Pin", "src/side/Pin.sol"), "test/side/Pin.t.sol")
    # a project whose tests are in another language: the next one is in it too, beside them, and named as they are
    call = "import { ethers } from 'hardhat';\ndescribe('Lid', () => { it('shuts', async () => { const lid = await ethers.deployContract('Lid'); await lid.shut(); }); });\n"
    hard = {"hardhat.config.ts": "export default { solidity: '0.8.24' };\n", "contracts/Box.sol": BOX, "contracts/Lid.sol": LID}
    want("a project tested in TypeScript", new({**hard, "test/unit/Lid.test.ts": call}, "unit"), "test/unit/Box.test.ts")
    want("one that writes its names small", new({**hard, "test/lid.spec.ts": call, "test/hat-box.spec.ts": call}, "unit", "BigBox"), "test/big-box.spec.ts")
    want("a script that only holds the word test", new({**hard, "tools/test.ts": "export const test = 1;\n"}, "unit"), "test/Box.t.sol")
    snake = "from ape import project\n\ndef test_shut(accounts):\n    lid = accounts[0].deploy(project.Lid)\n    lid.shut(sender=accounts[0])\n"
    want("a project tested in Python", new({**hard, "tests/test_lid.py": snake}, "unit", "BigBox"), "tests/test_big_box.py")
    want("a project with a test of its own in Solidity too", new({**hard, "test/Lid.test.ts": call, "test/Lid.t.sol": suite("LidTest", "test_shut")}, "unit"), "test/Box.t.sol")
    # a test a script of the skill writes is no model for a person's own, and no home for one
    mark = "// Written by forkproof absent. Digest 0123456789abcdef. It is written again from the build.\n"
    beside = {"foundry.toml": "", "src/Box.sol": BOX, "test/Absent.t.sol": suite("AbsentTest", "test_a").replace("contract", mark + "contract", 1), "test/Put.t.sol": suite("Put", "test_put")}
    why = lambda files: places.new(opened(files), "unit", "Box")[1]
    want("a new test beside a generated one is told to be like a person's own", why(beside).rsplit(" ", 1)[1], "Put.t.sol")
    pages = suite("AboutTest", "test_a").replace("    function", "    /// @custom:repository licence\n    function", 1)
    want("nor like one that compares documents", why({**beside, "test/About.t.sol": pages}).rsplit(" ", 1)[1], "Put.t.sol")
    want("the same file without the mark is a person's own", why({**beside, "test/Absent.t.sol": suite("AbsentTest", "test_a")}).rsplit(" ", 1)[1], "Absent.t.sol")
    called = {"functions": {"0": {"contract": "Box", "file": "src/Box.sol", "where": "src"}}, "entryPoints": [0], "tests": [{"file": f, "calls": [0], "kind": "unit"} for f in ("test/Absent.t.sol", "test/Absent.t.sol", "test/Put.t.sol")]}
    want("an entry point a generated test calls more often than a person's", places.homes(called, opened(beside))["0"]["file"], "test/Put.t.sol")
    # the home of an entry point: the file that is about it, not the one that calls everything
    fns = {str(n): {"contract": "Box", "file": "src/Box.sol", "where": "src"} for n in range(10)}
    test = lambda file, calls, kind="unit": {"file": file, "calls": calls, "kind": kind}
    walk = [test("test/Walk.t.sol", list(range(9))) for _ in range(20)]
    p = opened({"foundry.toml": "", "src/Box.sol": BOX, "test/Walk.t.sol": suite("Walk", "test_all"), "test/Put.t.sol": suite("Put", "test_put", "test_putNothing"), "test/Any.t.sol": suite("Any", "invariant_x")})
    homes = places.homes({"functions": fns, "entryPoints": [0, 1, 9], "tests": walk + [test("test/Put.t.sol", [0]), test("test/Put.t.sol", [0]), test("test/Any.t.sol", [1], "invariant")]}, p)
    want("the home of an entry point two small tests are about", homes["0"]["file"], "test/Put.t.sol")
    want("the home of one only the walk calls", (homes["1"]["file"], homes["1"]["new"]), ("test/Walk.t.sol", False))
    want("an entry point no test calls goes where its contract is tested", (homes["9"]["n"], homes["9"]["new"]), (0, False))
    told = lambda file, calls, skip=False: {"file": file, "calls": {str(x): ["typed", "lands", 1] for x in calls}, "skip": skip}
    homes = places.homes({"functions": fns, "entryPoints": [0, 1, 2], "tests": [test("test/Put.t.sol", [0])], "scripted": {"tests": [told("test/box.ts", [0]), told("test/box.ts", [1]), told("test/off.ts", [2], True)]}}, p)
    want("a test in Solidity comes before one in TypeScript, and that before none", (homes["0"]["file"], homes["1"]["file"], homes["2"]["file"], homes["2"]["n"]), ("test/Put.t.sol", "test/box.ts", "test/Put.t.sol", 0))
    homes = places.homes({"functions": fns, "entryPoints": [0, 1, 9], "tests": walk + [test("test/Put.t.sol", [0]), test("test/Put.t.sol", [0]), test("test/Any.t.sol", [1], "invariant")]}, p)
    if "no test calls it yet" not in homes["9"]["why"]:
        bad.append("places: the reason for the home of an untested entry point does not say that no test calls it: " + homes["9"]["why"])


def several_projects(want):
    """A repository of several projects: each folder with settings of its own is a project of its own."""
    p = opened({"foundry.toml": "", "src/Box.sol": BOX, "test/Box.t.sol": suite("BoxTest", "test_put"), "packages/other/foundry.toml": "", "packages/other/src/Lid.sol": LID,
                "packages/other/test/Lid.t.sol": suite("LidTest", "test_shut"), "loose/Old.sol": LID, "tools/Again.s.sol": SOL + "contract Again { function run() external {} }", "script/Deploy.s.sol": SOL + "contract Deploy { function run() external {} }"})
    got = places.of(p)
    want("the other project is named", got["projects"], ["packages/other/"])
    want("its tests are not this one's", sorted(got["files"]), ["test/Box.t.sol"])
    want("a contract in no folder that is read is named, and a script is not", got["stray"], ["loose/Old.sol"])


def documents(want, bad):
    """A document that was moved is followed when one file has its name; a name that looks alike is said, and decides nothing."""
    said = {"foundry.toml": "", "src/Box.sol": BOX, ".forkproof/config.json": json.dumps({"documents": {"security": "docs/THREATS.md"}})}
    one = opened({**said, "papers/THREATS.md": "# Threats\n"})
    want("a named document that was moved", one.doc("security"), "papers/THREATS.md")
    if not any("MOVED" in x and "papers/THREATS.md" in x for x in places.check(one)[0]):
        bad.append("places: a document the settings name and that was moved is not said")
    two = opened({**said, "papers/THREATS.md": "# Threats\n", "old/THREATS.md": "# Threats\n"})
    want("a name that two files have", two.doc("security"), "docs/THREATS.md")
    there = opened({**said, "docs/THREATS.md": "# Threats\n", "old/THREATS.md": "# Threats\n"})
    want("one that is where the settings say", there.doc("security"), "docs/THREATS.md")

    base = {"foundry.toml": "", "src/Box.sol": BOX}
    p = opened({**base, "foundry.toml": "[profile.default]\nlibs = ['needs']\n", "SECURITY.md": "# Report a vulnerability\n", "docs/threat-model.md": "# Threats\n",
                "needs/dep/docs/architecture.md": "# Theirs\n", "packages/other/foundry.toml": "", "packages/other/docs/findings.md": "# Its own\n"})
    want("GitHub's page about security is no threat model, and a library's document or another project's is not this one's", places.alike(p), {"security": ["docs/threat-model.md"]})
    # `SECURITY.md` is GitHub's page, or the threat model, or both on one page: what it says decides, not where it is
    policy, model = "# Security\n\nTo report a vulnerability, write to us.\n", "# Security\n\n## Trust assumptions\n\nThe owner is trusted.\n"
    for text, at, told in ((policy, "SECURITY.md", {}), (policy, "docs/SECURITY.md", {}), (model, "SECURITY.md", {"security": ["SECURITY.md"]}), (model + "\n## Reporting a bug\n\nReport the bug to us.\n", "docs/SECURITY.md", {"security": ["docs/SECURITY.md"]}),
                           ("# Security\n\nThe box owes each person what they put in.\n", "docs/audits/security.md", {"security": ["docs/audits/security.md"]}), ("\n", "SECURITY.md", {}),
                           ("# Security\n\nBugs: see our responsible disclosure.\n", "SECURITY.md", {}), (model, "audit/SECURITY.md", {})):
        want(f"a security page at {at} that says {text[:60]!r}", places.alike(opened({**base, at: text})), told)
    want("a name that looks alike decides nothing", os.path.isfile(os.path.join(p.root, p.doc("security"))), False)
    p = opened({**base, "docs/threat-model.md": "# Threats\n", "audit/SECURITY.md": "# Threat model\n"})
    want("two files for one thing", places.twice(p), [("the threat model", "audit/SECURITY.md", "docs/threat-model.md")])
    p = opened({**base, "docs/threat-model.md": "# Threats\n", "audit/SECURITY.md": "# Threat model\n", ".forkproof/config.json": json.dumps({"documents": {"apart": ["docs/threat-model.md"]}})})
    want("a document the project said is another thing", places.twice(p), [])
    kit = SOL + "contract HostileCoin {}\n"
    p = opened({**base, "test/kit/HostileTokens.sol": kit, "test/mocks/Hostile.sol": kit, "test/A.t.sol": suite("A", "test_a")})
    want("a mock that exists twice, once from the kit", places.twice(p), [("the contract `HostileCoin`", "test/kit/HostileTokens.sol", "test/mocks/Hostile.sol")])


def own_lists(want):
    """The two lists Forkproof asks a project to answer stand in its own folder, and where an older version wrote them they are read there. A
    folder of the project with the same name is the project's."""
    base = {"foundry.toml": "", "src/Box.sol": BOX}
    firm, index = "# Quarry: their public list, answered for this project\n\n**This is not an audit by Quarry.**\n", "# The audit firms' public lists, answered\n"
    at = lambda more: (lambda p: (p.doc("sweep"), p.doc("firms")))(opened({**base, **more}))
    new = (".forkproof/SWEEP.md", ".forkproof/firms")
    want("a project that has neither list", at({}), new)
    want("one whose documents are in a folder of its own", at({".forkproof/config.json": json.dumps({"documents": {"folder": "docs/audit"}})}), new)
    want("one set up with an older version", at({"audit/SWEEP.md": "# The sweep\n", "audit/external/quarry.md": firm}), ("audit/SWEEP.md", "audit/external"))
    want("one of them, with its index alone", at({"audit/external/README.md": index}), (new[0], "audit/external"))
    want("one set up with an older version, in a folder of its own", at({".forkproof/config.json": json.dumps({"documents": {"folder": "docs/audit"}}), "docs/audit/SWEEP.md": "# The sweep\n", "docs/audit/external/quarry.md": firm}),
         ("docs/audit/SWEEP.md", "docs/audit/external"))
    want("a folder of the project's own papers about audit firms", at({"audit/external/quarry.md": "# What Quarry found\n\nThey read the code in May.\n", "audit/external/README.md": "# Our auditors\n"}), new)
    want("both places", at({"audit/SWEEP.md": "# Old\n", ".forkproof/SWEEP.md": "# The sweep\n", "audit/external/quarry.md": firm, ".forkproof/firms/quarry.md": firm}), new)
    want("the settings name them", at({".forkproof/config.json": json.dumps({"documents": {"sweep": "docs/bugs.md", "firms": "docs/firms"}}), "audit/SWEEP.md": "# Old\n"}), ("docs/bugs.md", "docs/firms"))
    # they are documents of the project, and nothing else in that folder is
    p = opened({**base, "README.md": "# Box\n", "audit/WHY.md": "# Why\n\n### WHY-1. One\n\nBecause.\n", ".forkproof/SWEEP.md": "# The sweep\n\nIt says WHY-1 and WHY-9.\n", ".forkproof/firms/quarry.md": firm + "\nWHY-8\n",
                ".forkproof/firms/.cache/quarry/theirs.md": "# Theirs\n", ".forkproof/notes.md": "# Notes\n"})
    want("the documents of a project", docs._markdown(p), [".forkproof/SWEEP.md", ".forkproof/firms/quarry.md", "README.md", "audit/WHY.md"])
    want("a reason that the list cites and that does not exist", [x.split(":")[0] + " " + x.split("`")[1] for x in docs.cited(p)], [".forkproof/SWEEP.md WHY-9"])
    subprocess.run(["git", "init", "-q", p.root], check=True)
    want("the same with git", docs._markdown(p), [".forkproof/SWEEP.md", ".forkproof/firms/quarry.md", "README.md", "audit/WHY.md"])
    want("what is only Forkproof's own", [x["file"] for x in places.own_files(p) if x["what"]], [".forkproof/SWEEP.md", ".forkproof/firms/"])


def who_runs_the_tests(want):
    """What runs the tests is read in the commands, through the ones they call; a word in a comment runs nothing."""
    base = {"foundry.toml": "", "src/Box.sol": BOX}
    both = "forge test\npython3 $SKILL/scripts/check_docs.py .\n"
    p = opened({**base, "scripts/all.sh": both, ".github/workflows/ci.yml": "jobs:\n  a:\n    steps:\n      - run: bash scripts/all.sh\n"})
    want("the project's own gate is used", places.gate(p), "scripts/all.sh")
    want("a script that compares the documents and runs no test", places.gate(opened({**base, "scripts/docs.sh": "python3 $SKILL/scripts/check_docs.py .\n"})), places.GATE)
    want("a workflow that only calls it", places.runs(p).get(".github/workflows/ci.yml"), ["docs", "tests"])
    p = opened({**base, "scripts/all.sh": "# forge test and check_docs.py run elsewhere\nforge build\n"})
    want("a script that only speaks of them", (places.gate(p), places.runs(p)["scripts/all.sh"]), (places.GATE, []))
    p = opened({**base, "scripts/py.sh": "python3 -m pytest tests\n", "scripts/js.sh": "npx mocha\n"})
    want("what runs the tests of one language", (places.ran(p)["scripts/py.sh"], sorted(places.ran(p)["scripts/js.sh"])), ({"Python"}, ["JavaScript", "TypeScript"]))
    p = opened({**base, "package.json": json.dumps({"scripts": {"test": "npm run test:sol", "test:sol": "forge test", "lint": "solhint src", "ready": "npm run lint"}}),
                ".github/workflows/ci.yml": "steps:\n  - run: npm run lint\n"})
    got = places.runs(p)
    want("an npm command that calls one that runs the tests", got["package.json (test)"], ["tests"])
    want("a workflow that calls another npm command", (got[".github/workflows/ci.yml"], got["package.json (ready)"]), ([], []))


LEAN = "/-- Two halves are never more than the whole. -/\ntheorem halves (n : Nat) : n / 2 + n / 2 ≤ n := by omega\n"
RULES = 'methods { function held() external returns (uint256) envfree; }\n\n/// @title Putting adds.\nrule putAdds(uint256 n) { env e; uint256 before = held(); put(e, n); assert held() == before + n; }\n'


def where_the_proofs_are(want):
    """A proof is found by what is written in the files and stays in the folder the project gave it; a folder with a promising name holds none by that."""
    base = {"foundry.toml": "", "src/Box.sol": BOX, "test/Box.t.sol": suite("BoxTest", "test_put")}
    said = lambda p: {k: v for k, v in places.record(p).items() if k in ("proofs", "what runs the proofs", "Solidity files Forkproof does not read")}
    p = opened({**base, "maths/lean/lakefile.toml": 'name = "box"\n', "maths/lean/Box/Halves.lean": LEAN, "maths/lean/NOTES.md": "# What it supposes\n",
                ".forkproof/config.json": json.dumps({"formal": {"check": "bash scripts/maths.sh", "assumptions": "maths/lean/NOTES.md"}}), "scripts/maths.sh": "cd maths/lean && lake build\n"})
    want("a model in the project's own folder", said(p), {"proofs": {"Lean": "maths/lean/", "what checks them": "bash scripts/maths.sh", "what they suppose": "maths/lean/NOTES.md"}, "what runs the proofs": ["scripts/maths.sh"]})
    want("the next model goes beside it", places.model(p)[0], "maths/lean/")
    p = opened({**base, "formal/README.md": "# Later\nWe want proofs in Lean.\n", "formal/wires.v": "module wires(input a, output b);\nassign b = a;\nendmodule\n",
                "scripts/setup.sh": "pip install halmos\n# halmos --contract Box\necho 'halmos comes later'\n",
                ".forkproof/config.json": json.dumps({"formal": {"check": "make proofs"}})})
    want("a folder called formal with no proof in it", said(p), {})
    want("the first model of a project", places.model(p)[0], "formal/")
    # rules for a service, and the contracts that only they use
    conf = json.dumps({"files": ["certora/helpers/BoxHarness.sol", "certora/helpers/Coin.sol:Coin"], "verify": "BoxHarness:certora/rules/Box.spec"})
    harness = SOL + 'import "../../src/Box.sol";\ncontract BoxHarness is Box {}\n'
    p = opened({**base, "certora/rules/Box.spec": RULES, "certora/Box.conf": conf, "certora/helpers/BoxHarness.sol": harness, "certora/helpers/Coin.sol": MOCK, "certora/helpers/Base.sol": LID})
    want("the harnesses of a project's rules", said(p), {"proofs": {"Certora Prover": "certora/"}})
    p = opened({**base, "certora/rules/Box.spec": RULES, "certora/Box.conf": conf, "certora/helpers/BoxHarness.sol": harness, "certora/helpers/Coin.sol": MOCK, "periphery/Lid.sol": LID})
    want("a contract nobody reads, in a project that has rules", said(p).get("Solidity files Forkproof does not read"), ["periphery/Lid.sol"])
    p = opened({**base, "Box.spec": RULES, "Box.conf": conf.replace("certora/helpers/", "").replace("certora/rules/", ""), "BoxHarness.sol": harness, "Coin.sol": MOCK, "Vault.sol": LID})
    want("rules at the top of the project do not make everything beside them theirs", said(p).get("Solidity files Forkproof does not read"), ["Vault.sol"])
    p = opened({**base, "test/BoxProofs.t.sol": SOL + 'import {SymTest} from "halmos-cheatcodes/SymTest.sol";\ncontract BoxProofs is SymTest {\n    function check_put(uint256 n) public { assert(n == n); }\n}\n',
                "scripts/prove.sh": "halmos --contract BoxProofs\n"})
    want("a check in Solidity is a proof and a test of its kind", (said(p), places.main(p, "symbolic"), places.runs(p)["scripts/prove.sh"]), ({"proofs": {"Halmos": "test/"}, "what runs the proofs": ["scripts/prove.sh"]}, "test/", ["proofs"]))
    p = opened({**base, "scripts/all.sh": "forge test\npython3 $SKILL/scripts/check_docs.py .\nhalmos\n"})
    want("a gate that runs the proofs too is the gate", (places.gate(p), places.runs(p)["scripts/all.sh"]), ("scripts/all.sh", ["docs", "tests", "proofs"]))


def the_map(want, bad):
    """The kept map is true until a folder moves, and a new test in a known folder does not change it."""
    p = opened({"foundry.toml": "", "src/Box.sol": BOX, "test/unit/Box.t.sol": suite("BoxTest", "test_put")})
    places.write(p)
    want("a map that was just written", places.check(compiler.Project(p.root))[0], [])
    with open(os.path.join(p.root, "test", "unit", "Lid.t.sol"), "w", encoding="utf-8") as fh:
        fh.write(suite("LidTest", "test_shut"))
    places._KEPT.clear()
    want("after one more test in the same folder", places.check(compiler.Project(p.root))[0], [])
    os.rename(os.path.join(p.root, "test", "unit"), os.path.join(p.root, "test", "small"))
    places._KEPT.clear()
    if not any("test/small/" in x for x in places.check(compiler.Project(p.root))[0]):
        bad.append("places: the test folder was renamed and the kept map is called true")
    code, out = script("places.py", p.root, "--check")
    want("places.py --check after a folder moved ends with", code, 1)
    want("places.py --use of a file that is not there ends with", script("places.py", p.root, "--use", "security=docs/none.md")[0], 1)
    want("places.py --use of a path outside ends with", script("places.py", p.root, "--use", "security=../x.md")[0], 1)
    want("places.py --has a kind it has none of", script("places.py", p.root, "--has", "gas")[0], 1)
    want("places.py --new of a contract whose tests exist", script("places.py", p.root, "--new", "unit", "Box")[1].split("\n")[0], "test/small/Box.t.sol exists: add it there")


def set_up(want, bad):
    """`init.py` in a repository with its own order: only `.forkproof/` and the documents it has none of are new, and the project's files are the same."""
    own = {"foundry.toml": "[profile.default]\nsrc = 'contracts'\ntest = 'spec'\n", "contracts/Box.sol": BOX, "spec/Box.t.sol": suite("BoxTest", "test_put"), "spec/mocks/Coin.sol": MOCK,
           "docs/threat-model.md": "# Threats\nOurs.\n", "scripts/all.sh": "forge test\npython3 check_docs.py\n", "README.md": "# Box\n", ".gitignore": "out/\n"}
    root = made(own)
    before = hashes(root)
    code, out = script("init.py", root, "--documents", "docs/audit")
    want("init.py ends with", code, 0)
    after = hashes(root)
    touched = sorted(p for p in before if after.get(p) != before[p])
    want("files of the project that init.py changed", [p for p in touched if p != ".gitignore"], [])
    fresh = sorted(set(after) - set(before))
    want("new files outside .forkproof/ and the folder that was named", [p for p in fresh if not p.startswith((".forkproof/", "docs/audit/", ".claude/", "AGENT", "CLAUDE", "GEMINI"))], [])
    want("a second gate beside the project's own", ".forkproof/check.sh" in fresh, False)
    want("a test kit in a project that has tests", [p for p in fresh if "HostileTokens" in p or "GasMeter" in p], [])
    if "docs/threat-model.md" not in out:
        bad.append("places: init.py does not name the project's own document that may be the threat model")
    code, out = script("init.py", root, "--documents", "docs/audit")
    again = hashes(root)
    want("files the second run of init.py changed", sorted(p for p in again if again[p] != after.get(p) and not p.startswith(".forkproof/cache/")), [])
    # a part of the kit, where the project keeps such files
    script("init.py", root, "--kit", "HostileTokens", "--kit-to", "spec/mocks")
    want("a part of the kit that was asked for", os.path.isfile(os.path.join(root, "spec", "mocks", "HostileTokens.sol")), True)
    # a project set up before 1.5.0 keeps its gate and its answers where they are
    old = compiler.Project(made({"foundry.toml": "", "src/Box.sol": BOX, "test/Box.t.sol": suite("BoxTest", "test_put"), "test/roadmap/ties.json": "{}", "scripts/check.sh": "forge test\npython3 check_docs.py\n"}))
    want("the answers of an older set-up", os.path.relpath(roadmap.ties_path(old), old.root), os.path.join("test", "roadmap", "ties.json"))
    want("the gate of an older set-up", places.gate(old), "scripts/check.sh")
    new = compiler.Project(made({"foundry.toml": "", "src/Box.sol": BOX}))
    want("the answers of a new one", os.path.relpath(roadmap.ties_path(new), new.root), os.path.join(".forkproof", "ties.json"))


def names(want, bad):
    """Tests that were there first keep their names, and a project that numbers its tests is still asked for the ones without a number."""
    def begun(*tests, more=None):
        root = made({"foundry.toml": "", "src/Box.sol": BOX, "test/Box.t.sol": suite("BoxTest", *tests), **(more or {})})
        script("init.py", root)
        return root, script("tests_list.py", root)[1], *script("tests_list.py", root, "--check")
    # a repository nobody set up: the map says nothing about the names, also once the map itself was written there
    bare = compiler.Project(made({"foundry.toml": "", "src/Box.sol": BOX, "test/Box.t.sol": suite("BoxTest", "testPut")}))
    want("the names in a repository nobody set up", places.record(bare)["how the tests are named"], places.UNSAID)
    script("places.py", bare.root, "--write")
    want("the names once only the map was written", places.record(compiler.Project(bare.root))["how the tests are named"], places.UNSAID)
    root, _, code, out = begun("testPut", "test_ERC20_drop", "test_ERC20_put")
    want("a project with its own names: the list of the tests ends with", code, 0)
    want("a project with its own names: the settings", compiler.Project(root).own_names, True)
    want("a project with its own names: ids read out of ERC20", [t["id"] for t in tests_list.scan(compiler.Project(root))], ["", "", ""])
    want("a project with its own names: what the map says", places.record(compiler.Project(root))["how the tests are named"], "by the project's own names")
    # a document cites a test by its whole name, and a name nobody has any more is said. The proof of an open finding is no test of the tree
    os.makedirs(os.path.join(root, "audit"), exist_ok=True)
    with open(os.path.join(root, "audit", "WHY.md"), "w", encoding="utf-8") as fh:
        fh.write("# Why\n\n### WHY-1. The box empties\n\nIt does.\n\n**Without it.** It stays full.\n\n**In the code:** `Box.drop` **Tests:** `testPut`, `testGone`, `test_ERC20_drop`, `test_POC_empties`\n")
    held = compiler.Project(root)
    index = {"functions": {"1": {"short": "Box.drop", "name": "drop"}}, "contracts": {}, "decls": {}, "files": {}, "entryPoints": [], "tests": tests_list.scan(held)}
    want("tests a document names that do not exist", [x for x in docs.run(index, held)["outOfStep"] if "WHY-1" in x], ["WHY-1: `testGone` is no test of the test tree"])
    script("places.py", root, "--names", "ids")
    code, out = script("tests_list.py", root, "--check")
    want("the same project once it wants ids", (code, out.count("NO ID")), (1, 1))
    want("the settings once it wants ids", "ids" in json.load(open(os.path.join(root, ".forkproof", "config.json"))), False)
    # it looks the same, and it numbers its tests: the one without a number is a mistake
    numbered = SOL + "contract BoxTest {\n    /// @notice BX1: it holds.\n    function test_BX1_put() public { }\n    /// @notice BX2: it empties.\n    function test_BX2_drop() public { }\n    /// @notice It holds.\n    function testPut() public { }\n}\n"
    root, _, code, out = begun(more={"test/Box.t.sol": numbered})
    want("a project that numbers its tests: the list ends with", (code, out.count("NO ID")), (1, 1))
    want("a project that numbers its tests: the settings", compiler.Project(root).own_names, False)
    want("a project that numbers its tests: what the map says", places.record(compiler.Project(root))["how the tests are named"], "with an id: test_<ID>_<whatItPromises>")
    # a document named before the project is set up: the set-up begins all the same, with its stamp, and the tests keep their names
    root = made({"foundry.toml": "", "src/Box.sol": BOX, "test/Box.t.sol": suite("BoxTest", "testPut"), "docs/RISKS.md": "# Threats\n"})
    settings = lambda: json.load(open(os.path.join(root, ".forkproof", "config.json")))
    script("places.py", root, "--use", "security=docs/RISKS.md")
    want("before the set-up", (settings(), versions.run(compiler.Project(root))["state"], places.record(compiler.Project(root))["how the tests are named"]), ({"setUp": False, "documents": {"security": "docs/RISKS.md"}}, "none", places.UNSAID))
    script("init.py", root, "--dry-run")
    want("after a look at what the set-up would do", settings(), {"setUp": False, "documents": {"security": "docs/RISKS.md"}})
    script("init.py", root)
    want("after the set-up", (settings(), versions.run(compiler.Project(root))["state"]), ({"sizeLimits": "eip-170", "documents": {"security": "docs/RISKS.md"}, "ids": {"test": "own"}}, "same"))
    want("no second threat model", os.path.exists(os.path.join(root, "audit", "SECURITY.md")), False)
    script("places.py", root, "--use", "why=docs/RISKS.md")
    want("a setting changed later leaves it set up", versions.run(compiler.Project(root))["state"], "same")
    # settings an older version wrote, with no stamp: the project was set up, whatever places.py adds
    root = made({"foundry.toml": "", "src/Box.sol": BOX, "docs/RISKS.md": "# Threats\n", ".forkproof/config.json": '{"sizeLimits": "eip-7954"}'})
    script("places.py", root, "--use", "security=docs/RISKS.md")
    script("init.py", root)
    want("a project of a version that wrote no stamp", (settings(), versions.of_project(compiler.Project(root))["version"]), ({"sizeLimits": "eip-7954", "documents": {"security": "docs/RISKS.md"}}, versions.FIRST))
    # a project set up before is told, and its settings are not changed
    root, _, code, out = begun("testPut", more={".forkproof/config.json": '{"ids": {"finding": "BUG"}}'})
    said = script("init.py", root)[1]
    want("a project set up before: its settings", json.load(open(os.path.join(root, ".forkproof", "config.json"))), {"ids": {"finding": "BUG"}})
    want("a project set up before: the list ends with", code, 1)
    if "--names own" not in said:
        bad.append("places: init.py does not say how a project set up before keeps the names of its tests")
    script("places.py", root, "--names", "own")
    want("a project set up before, once it said so", json.load(open(os.path.join(root, ".forkproof", "config.json"))), {"ids": {"finding": "BUG", "test": "own"}})
    # only the test `forge init` writes: the project begins here, and its tests get ids
    root, _, code, out = begun(more={"test/Box.t.sol": "", "test/Counter.t.sol": suite("CounterTest", "test_Increment")})
    want("the sample of forge init: the settings", compiler.Project(root).own_names, False)


def apart(want, bad):
    """A reading in a process of its own that ends early is said, and is never an empty review."""
    class Say:
        steps = []
        def step(self, name, detail=""): self.steps.append(name)
        def say(self, *a): pass
        def skip(self, *a): pass
    root = made({"foundry.toml": "", "src/Box.sol": BOX})
    keep = reading.__file__
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            for body, name in (("import sys\nprint('[\"step\", \"compile\"]', flush=True)\nsys.exit('the disk is full')\n", "the disk is full"), ("import os, signal\nos.kill(os.getpid(), signal.SIGKILL)\n", "signal 9"),
                               ("pass\n", "before it was done")):
                fake = made({"reading.py": body})
                reading.__file__ = os.path.join(fake, "reading.py")
                try:
                    raw = reading.apart(root, Say())
                    bad.append(f"places: a reading that ended early gave a review of {len(raw)} bytes")
                except reading.Ended as e:
                    if name not in str(e):
                        bad.append(f"places: a reading that ended early says {str(e)!r}, and not {name!r}")
    finally:
        reading.__file__ = keep
    want("the steps of a reading are passed on", Say.steps, ["compile"])


if __name__ == "__main__":
    found = []
    run(found)
    print("\n".join(found))
    sys.exit(1 if found else 0)
