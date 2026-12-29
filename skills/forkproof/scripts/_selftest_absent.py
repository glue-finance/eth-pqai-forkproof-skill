"""The part of `selftest.py` that tries the two generated tests: the parts an app does not have (absent.py), and two arguments exchanged
with both ends of every setting (arguments.py).

What reads compiled code is tried first, on bytes written here: a number is found in each of the three forms the compiler writes, and not
found where it is no number of the code. Then each script writes its test into a small project made here, and forge runs it (skipped,
with a line that says so, where forge is missing). Every rule is tried twice: on the code the test was written from, where every test
must be green, and on the same code with one thing planted for each test, where exactly those tests must be red.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from _common import SKILL
import absent
import arguments
import compiled
import compiler
import features
import generated
import indexer
import repository
import runner
from keccak import selector

HEAD = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.20;\n"

# ── an app without the parts, and with the functions that say none of them: `owner`, `deposit`, `mint`, `withdraw` ──
TILL = HEAD + """import {Sums} from "../../vendor/Sums.sol";
interface IToken { function transfer(address to, uint256 amount) external returns (bool); function transferFrom(address from, address to, uint256 amount) external returns (bool); }
contract Till {
    using Sums for uint256;
    IToken public immutable token;
    address public owner;
    uint256 public total;
    mapping(address => uint256) public balanceOf;
    constructor(IToken token_) { token = token_; owner = msg.sender; }
    function deposit(uint256 amount) external { _mint(msg.sender, amount); require(token.transferFrom(msg.sender, address(this), amount)); }
    function mint(address to, uint256 amount) external { require(msg.sender == owner); _mint(to, amount); }
    function withdraw(uint256 amount) external { balanceOf[msg.sender] -= amount; total -= amount; require(token.transfer(msg.sender, amount)); }
    function _mint(address to, uint256 amount) internal { balanceOf[to] = balanceOf[to].plus(amount); total = total.plus(amount); }
}
"""
SUMS = HEAD + "library Sums { function plus(uint256 a, uint256 b) internal pure returns (uint256) { return a + b; } }\n"
TILL_TEST = HEAD + """import {Till, IToken} from "../contracts/core/Till.sol";
contract Coin { function transfer(address, uint256) external pure returns (bool) { return true; } function transferFrom(address, address, uint256) external pure returns (bool) { return true; } }
contract TillTest {
    Till till;
    function setUp() public { till = new Till(IToken(address(new Coin()))); }
    function test_TL1_keepsWhatIsPut() public { till.deposit(5); till.mint(address(1), 2); till.withdraw(3); require(till.total() == 4); }
}
"""
# what has to be held, whatever else is: no name of the app comes near one of these
HELD = {"feed", "lending", "flashloan", "vote", "nft", "bridge", "proxy", "clone", "wallet", "random", "native", "multicall", "transient", "merkle"}
# one planted thing for each test that must see it
PLANTS = (
    ("a contract that is on no list", "contracts/New.sol", None, HEAD + 'import {More} from "../vendor/More.sol";\ncontract New { function look() external pure returns (uint256) { return More.one(); } }\n', {1, 3}),
    ("a function that is on no list", "contracts/core/Till.sol", "    function _mint(", "    function fresh() external { total = 0; }\n    function _mint(", {2}),
    ("a function that takes the coin", "contracts/core/Till.sol", "    function _mint(", "    function pay() external payable {}\n    function _mint(", {2, 36}),
    ("the number of an NFT's function, written by hand", "contracts/core/Till.sol", "    function withdraw(uint256 amount) external { ",
     "    function withdraw(uint256 amount) external { (bool ok,) = address(token).call(abi.encodeWithSelector(0x42842e0e, 1, 2, 3)); ok; ", {4, 31}),
    ("an instruction only a random draw needs", "contracts/core/Till.sol", "    function _mint(", "    function past() external view returns (bytes32) { return blockhash(block.number - 1); }\n    function _mint(", {33}),
    ("a search that misses a form", "checks/kit/Absent.sol", "(next >> 232) & 0xff == 0x1b", "(next >> 232) & 0xff == 0x1c", {6}),
)
MORE = HEAD + "library More { function one() internal pure returns (uint256) { return 1; } }\n"

# ── a contract that hands a call it does not know to another one ──
FRONT = HEAD + """contract Front { address public immutable back; constructor(address to) { back = to; }
    fallback() external { address to = back; assembly { calldatacopy(0, 0, calldatasize()) let ok := staticcall(gas(), to, 0, calldatasize(), 0, 0) returndatacopy(0, 0, returndatasize()) if iszero(ok) { revert(0, returndatasize()) } return(0, returndatasize()) } } }
"""
FRONT_TEST = HEAD + """import {Front} from "../src/Front.sol";
contract Back { function ANSWERS(uint256) external pure returns (uint256) { return 7; } }
contract FrontTest { Front front; function setUp() public { front = new Front(address(new Back())); } function test_back() public view { require(front.back() != address(0)); } }
"""

# ── functions whose answer to an exchange, and whose ends, are known ──
RULES = HEAD + """contract Rules {
    address public owner = msg.sender;
    uint256 public fee; uint256 public low; uint256 public high; int16 public shift; uint256 public step; uint256 public seen; uint256 public cap;
    mapping(address => address) public heir; uint256[] public fees;
    modifier only() { require(msg.sender == owner, "owner"); _; }
    function setFee(uint256 bps) external only { require(bps <= 1000, "fee"); fee = bps; }
    function setCap(uint256 to) external only { require(to <= 500, "cap"); require(to * 2 < 600, "cap"); cap = to; }
    function setShift(int16 to) external only { require(to > -600 && to < 700, "shift"); shift = to; }
    function setStep(uint256 to) external only { require(to % 60 == 0, "step"); step = to; }
    function setFees(uint256[] calldata to) external only { fees = to; }
    function setBand(uint256 low_, uint256 high_) external only { require(low_ < high_ && high_ <= 1e6, "band"); low = low_; high = high_; }
    function note(uint256 a, uint256 b) external { seen = a + b; }
    function name(address from, address to) external { heir[from] = to; }
    function idle(uint256 a, uint256 b) external { seen = a * 2 + b; }
}
"""
RULES_TEST = HEAD + """import {Rules} from "../src/Rules.sol";
contract RulesTest {
    Rules rules;
    function setUp() public { rules = new Rules(); }
    function test_settings() public { rules.setFee(30); rules.setCap(10); rules.setShift(-7); rules.setStep(120); rules.setBand(5, 90); require(rules.fee() == 30 && rules.high() == 90 && rules.shift() == -7); }
    function test_calls() public { rules.note(1, 2); rules.name(address(1), address(2)); rules.idle(4, 4); uint256[] memory f = new uint256[](1); rules.setFees(f); require(rules.heir(address(1)) == address(2)); }
}
"""
OF = "src/Rules.sol:Rules "
WHY = "".join(f'            "{OF}{x}\\n"\n' for x in ("name(address,address) 1 2: each names an heir of its own", "idle(uint256,uint256) 1 2: it is called with equal numbers only",
                                                  "setStep(uint256) 1: test_settings writes a multiple of sixty", "setFees(uint256[]) 1: nobody reads it")).rstrip("\n") + ";"
RULE_PLANTS = (
    ("a limit that moved", "src/Rules.sol", "bps <= 1000", "bps <= 999", {3}),
    ("an order nobody checks any more", "src/Rules.sol", "low_ < high_ && ", "", {2, 3}),
    ("a function that is on no list", "src/Rules.sol", "    function idle(", "    function late(uint8 to) external only { fee = to; }\n    function idle(", {1}),
    ("trials that exchange nothing", "checks/kit/Arguments.sol", "        _swap(data, a, b, words);\n        (bool ok", "        (bool ok", {2, 4}),
)


# ── an app whose tests read files: one by the project's list, one by a list of its own, and one that needs the address of a library ──
SHOP = HEAD + """library Adds { function plus(uint256 a, uint256 b) external pure returns (uint256) { return a + b; } }
contract Shop {
    uint256 public total;
    uint256 public fee;
    function sell(uint256 n) external { total = Adds.plus(total, n); }
}
contract Shelf {
    uint256 public depth;
    address public owner = msg.sender;
    function setDepth(uint256 to) external { require(msg.sender == owner && to <= 9); depth = to; }
    function move(address from, address to) external { require(from != to); depth = 1; }
}
"""
READS = """interface Files { function readFile(string calldata) external view returns (string memory); }
Files constant FILES = Files(address(uint160(uint256(keccak256("hevm cheat code")))));
"""
SHOP_TESTS = {
    "test/Shop.t.sol": HEAD + 'import {Shop} from "../src/Shop.sol";\ncontract ShopTest {\n    Shop shop;\n    function setUp() public { shop = new Shop(); }\n    function test_SH1_sells() public { shop.sell(3); require(shop.total() == 3); }\n}\n',
    "test/Depth.t.sol": HEAD + 'import {Shelf} from "../src/Shop.sol";\n' + READS + 'contract DepthTest {\n    Shelf shelf;\n    uint256 to;\n    function setUp() public { shelf = new Shelf(); to = bytes(FILES.readFile("test/given/depth.txt")).length; }\n    function test_SH2_isAsDeepAsGiven() public { shelf.setDepth(to); require(shelf.depth() == 4); }\n}\n',
    "test/Move.t.sol": HEAD + 'import {Shelf} from "../src/Shop.sol";\n' + READS + '/// forge-config: default.fs_permissions = [{ access = "read", path = "moves" }]\ncontract MoveTest {\n    Shelf shelf;\n    function setUp() public { shelf = new Shelf(); require(bytes(FILES.readFile("moves/first.txt")).length == 2); }\n    function test_SH3_moves() public { shelf.move(address(1), address(2)); require(shelf.depth() == 1); }\n}\n',
}

# ── an app whose test places the code at an address of its choice, as the test of a pool's hook does, and a test that places other code there ──
HOOK = HEAD + """contract Hook {
    address public immutable owner;
    uint256 public fee;
    uint256 public total;
    constructor(address who) { owner = who; }
    function setFee(uint256 to) external { require(msg.sender == owner && to <= 500); fee = to; }
    function pass(address from, address to, uint256 amount) external { require(from < to); total += amount; }
}
"""
PLACED = HEAD + """import {Hook} from "../src/Hook.sol";
interface Places { function etch(address, bytes calldata) external; }
contract Other { uint256 public fee; uint256 public total; constructor(address) {} function setFee(uint256 to) external { fee = to; } function pass(address, address, uint256 amount) external { total += amount; } }
contract HookTest {
    Places constant PLACES = Places(address(uint160(uint256(keccak256("hevm cheat code")))));
    Hook hook = Hook(address(0x1234000000000000000000000000000000002840));
    function setUp() public {
        PLACES.etch(address(hook), abi.encodePacked(type(WHAT).creationCode, abi.encode(address(this))));
        (, bytes memory code) = address(hook).call("");
        PLACES.etch(address(hook), code);
    }
    function test_HK1_works() public { hook.setFee(100); hook.pass(address(1), address(2), 3); require(hook.fee() == 100 && hook.total() == 3); }
}
"""

# ── an app that has a function from an outside file, and a test of its own for it ──
TOKEN = HEAD + """contract Token {
    mapping(address => uint256) public held;
    function transferFrom(address from, address to, uint256 amount) public virtual { require(amount != 0); held[from] -= amount; held[to] += amount; }
}
"""
COIN = HEAD + """import {Token} from "../lib/Token.sol";
contract Coin is Token {
    uint256 public made;
    constructor() { held[address(1)] = 10; }
    function make(uint256 amount) external { made += amount; }
}
"""
COIN_TEST = HEAD + """import {Coin} from "../src/Coin.sol";
contract CoinTest {
    Coin coin;
    function setUp() public { coin = new Coin(); }
    function test_CN1_makes() public { coin.make(1); require(coin.made() == 1); }
    function test_CN2_moves() public { coin.transferFrom(address(1), address(2), 3); require(coin.held(address(2)) == 3); }
}
"""


def run(bad):
    before = len(bad)
    said = []
    want = lambda what, got, must: got == must or said.append(f"{what}: {got!r}, and it should be {must!r}")
    walk(want)
    parts(want)
    kinds(want)
    refusals(want)
    lends(want)
    bad += ["the generated tests, " + x for x in said]
    if len(bad) == before:
        print("ok    compiled code is read in the three forms a function's number has, and each function in data/parts.json says one part")
    if not shutil.which("forge"):
        print("skip  the generated tests were not run: forge is not installed. absent.py and arguments.py need it")
        return
    before, said[:] = len(bad), []
    for part in (no_part, handing_on, exchanged, reading, placed, inherited):
        with tempfile.TemporaryDirectory(prefix="fp-generated-") as top:
            part(want, os.path.realpath(top))
    bad += ["the generated tests, " + x for x in said]
    if len(bad) == before:
        print("ok    the generated tests are green on the code they were written from, and red on each thing planted in it")


# ── without forge ────────────────────────────────────────────────────────────────────────────────────────────────────
def walk(want):
    """The bytes of a code, and what the reader finds in them."""
    n, four = 0x42842e0e, bytes.fromhex("42842e0e")
    hash_ = bytes.fromhex("a264697066735822") + b"\x12\x20" + four + bytes(28) + bytes.fromhex("64736f6c6343") + bytes.fromhex("00081c") + b"\x00\x33"
    for what, code, there in (
            ("a number of its own", b"\x63" + four + b"\x14\x5b\x00", True),
            ("four bytes inside a longer number", b"\x7f" + bytes(9) + four + bytes(19) + b"\x5b\x00", True),
            ("a number without its low zero bits, shifted back", b"\x63" + (n >> 1).to_bytes(4, "big") + b"\x60\xe1\x1b\x5b\x00", True),
            ("the same number, and nothing shifts it", b"\x63" + (n >> 1).to_bytes(4, "big") + b"\x60\xe1\x01\x5b\x00", False),
            ("the code of a contract that this one creates", b"\x5b\x00\xfe\x60\x80\x60\x40\x52\x63" + four + b"\x14\x00", True),
            ("four bytes that begin inside one number and end in the next instruction", b"\x61\x42\x84\x2e\x0e\x5b\x00", False),
            ("the hash of the sources", b"\x5b\x00\xfe" + hash_, False),
            ("the hash of a contract that this one creates, and code behind it", b"\x5b\x00\xfe" + hash_ + b"\x5b\x63" + four + b"\x00", True)):
        want(what, n in compiled.numbers(code), there)
    want("an instruction, and the same byte inside a number", [0x40 in compiled.instructions(c) for c in (b"\x43\x40\x00", b"\x61\x40\x40\x00", b"\x5b\x00\xfe" + hash_ + b"\x40")], [True, False, True])


def parts(want):
    """data/parts.json: each part has its own number and its own functions, and every feature the reader knows is a part or says why it is none."""
    table = absent.table()
    rows, none = table["parts"], dict(table["none"])
    want("the features of features.py that data/parts.json does not have", sorted(set(features.FEATURES) - {p["key"] for p in rows} - set(none)), [])
    want("the parts of data/parts.json that features.py does not have", sorted(({p["key"] for p in rows} | set(none)) - set(features.FEATURES)), [])
    want("the numbers of the parts, each once", len({p["n"] for p in rows}), len(rows))
    whose = {}
    for p in rows:
        for f, _ in p["functions"]:
            whose.setdefault(selector(f), []).append((p["key"], f))
        want(f"what is written of {p['key']}", [f for f, _ in p["functions"] if not re.fullmatch(r"[A-Za-z_$][\w$]*\([\w,()\[\]]*\)", f)], [])
    want("a function that says two parts", sorted(v for v in whose.values() if len(v) > 1), [])
    everybody = {selector(f) for f in ("owner()", "transfer(address,uint256)", "balanceOf(address)", "deposit()", "deposit(uint256)", "withdraw(uint256)", "mint(address,uint256)", "burn(uint256)", "name()", "claim()",
                                       "approve(address,uint256)", "totalSupply()", "transferOwnership(address)")}
    want("a function many kinds of app have, taken for one part", sorted(whose[s] for s in everybody & set(whose)), [])
    want("a number known from its standard", (selector("ownerOf(uint256)"), selector("latestRoundData()")), ("6352211e", "feaf968c"))


def kinds(want):
    """The arguments of a function as the build writes them, and the person's part of a generated file."""
    one = lambda t, name, *inner: {"type": t, "name": name, "components": list(inner)}
    pair = one("tuple", "to", one("uint64", "least"), one("address", "who"), one("tuple", "more", one("int8", "x")))
    want("the numbers of a struct", arguments._numbers(pair, "2"), ({"2.1": "to.least", "2.3.1": "to.more.x"}, False))
    want("the numbers of a list, and of a struct with a list in it", (arguments._numbers(one("uint256[]", "f"), "1"), arguments._numbers(one("tuple", "t", one("uint256[]", "f")), "1"), arguments._numbers(one("address[]", "a"), "1")),
         (({}, True), ({}, True), ({}, False)))
    want("the reasons a person wrote, and one that is a comment", arguments.explained('\n    function _explained() internal {\n        return\n            "a.sol:A f(uint256) 1: why: so\\n"\n            // "a.sol:A g(uint256) 1: no\\n"\n            "a.sol:A h(uint256) 1: \\n";\n    }\n'),
         {"a.sol:A f(uint256) 1": "why: so"})
    text = generated.OPEN + "\nmine\n" + generated.SHUT + "\nrest\n" + generated.OPEN + "\ntwo\n" + generated.SHUT + "\n"
    want("the person's two parts", (generated.parted(text)[1], generated.parted(text.replace(generated.SHUT, "", 1))[1]), (["mine", "two"], None))


def refusals(want):
    """What is not decided is said, and nothing is written."""
    with tempfile.TemporaryDirectory(prefix="fp-generated-") as top:
        _files(top, {"hardhat.config.js": "module.exports = {};\n", "contracts/Till.sol": HEAD + "contract Till { uint256 public n; function set(uint256 a, uint256 b) external { n = a - b; } }\n"})
        for name in ("absent", "arguments"):
            code, out = _script(name, top, "--write")
            want(f"{name}.py in a project without Foundry", (code, "needs Foundry" in out, os.path.isdir(os.path.join(top, "test"))), (2, True, False))


def lends(want):
    """What a generated test is lent, so that the project's own tests can run inside it: what they read, never for writing, and no secret."""
    with tempfile.TemporaryDirectory(prefix="fp-generated-") as top:
        top = os.path.realpath(top)
        _files(top, {"foundry.toml": "[profile.default]\n", ".gitignore": "out/\n.env\nmine.txt\n", ".env": "A=1\n", "src/A.sol": HEAD + "contract A {}\n", "test/given/a.txt": "a", "test/given/mine.txt": "b", "data/a.json": "{}", "data/deep/id_rsa": "k",
                     "data/deep/b.json": "{}", "keys/id_rsa": "k", "keys/more/b.json": "{}", "notes/a.md": "a", "lib/one/a.sol": ""})
        if subprocess.run(["git", "-C", top, "init", "-q"], capture_output=True).returncode:
            print("skip  what a generated test is lent was not tried: git is not there")
            return
        project = compiler.Project(top)
        lent = lambda *given: repository.lent(project, given)
        want("a folder with nothing private in it", lent(("./notes", "read-write"), ("data/a.json", "read")), [("data/a.json", "read"), ("notes", "read")])
        want("a folder with a key in it", lent(("data", "read")), [("data/a.json", "read"), ("data/deep/b.json", "read")])
        want("a folder with a file git ignores", lent(("test", "read")), [("test/given/a.txt", "read")])
        want("the whole repository", lent(("./", "read-write")), [("data/a.json", "read"), ("foundry.toml", "read"), ("keys/more", "read"), ("notes", "read"), ("src", "read")])
        want("what is for writing alone, outside, or not there", lent(("notes", "write"), ("../other", "read"), ("/etc", "read"), ("gone", "read"), (".env", "read"), ("keys/id_rsa", "read")), [])
        want("what the project keeps every test away from", lent(("notes", "read"), ("notes/a.md", "none")), [("notes", "read"), ("notes/a.md", "none")])
        mine = [("out", "read"), ("notes", "read"), ("data/a.json", "read")]
        want("a list that the project's own still allows", (repository.wider(mine, [("out", "read"), ("./", "read-write")]), repository.wider(mine, [("out", "read"), ("notes/", "read"), ("data", "read"), ("test", "read")])), ([], []))
        want("a permission that was taken back", (repository.wider(mine, [("out", "read"), ("data", "read")]), repository.wider(mine, [("./", "read"), ("notes", "none")])), (["notes"], ["notes", "notes"]))


# ── with forge ───────────────────────────────────────────────────────────────────────────────────────────────────────
def no_part(want, root):
    _files(root, {"foundry.toml": '[profile.default]\nsrc = "contracts"\ntest = "checks"\nout = "built"\nlibs = ["vendor"]\n', "contracts/core/Till.sol": TILL, "vendor/Sums.sol": SUMS, "checks/Till.t.sol": TILL_TEST})
    code, out = _script("absent", root, "--write")
    want("absent.py --write", (code, "0 failed; 0 skipped" in out), (0, True))
    path = "checks/Absent.t.sol"
    held = _held(absent, root)
    want("the parts that are held", sorted(HELD - set(held)), [])
    want("the tests that hold one", held.get("nft"), ["ABS31", "ABS1", "ABS2"])
    want("absent.py --check", _script("absent", root, "--check")[0], 0)

    # the person's lines stay, and a line that is changed elsewhere stops everything
    text = _read(root, path)
    mine = text.replace(generated.SHUT, "// a line of a person\n" + generated.SHUT, 1)
    _files(root, {path: mine})
    want("a person's line between the two marks", (_script("absent", root, "--check")[0], _script("absent", root, "--write", "--no-run")[0], _read(root, path) == mine), (0, 0, True))
    changed = text.replace('" withdraw(uint256)\\n"', '""')
    _files(root, {path: changed})
    code, out = _script("absent", root, "--write")
    want("a line changed elsewhere", (_script("absent", root, "--check")[0], code, "changed by hand" in out, _read(root, path) == changed, _held(absent, root)), (1, 1, True, True, {}))
    os.rename(os.path.join(root, path), os.path.join(root, "kept"))
    _files(root, {path: HEAD + "contract Mine {}\n"})
    code, out = _script("absent", root, "--write")
    want("a file of that name that a person made", (code, _read(root, path)), (1, HEAD + "contract Mine {}\n"))
    os.replace(os.path.join(root, "kept"), os.path.join(root, path))
    _files(root, {path: text})

    # one part planted: that one is not held any more, and the others are
    _plant(want, root, PLANTS[3])
    want("a source that is newer than the build", ("run `forge build`" in _script("absent", root, "--no-build")[1], _held(absent, root)), (True, {}))
    code, out = _script("absent", root)
    now = _held(absent, root)
    # the call it stands in is one the sources cannot follow, so a vote is not called absent either
    want("one part planted by its number alone", (re.search(r"an NFT +NOT DECIDED: contracts/core/Till\.sol:Till holds 0x42842e0e", out) is not None, sorted(HELD - set(now))), (True, ["nft", "vote"]))
    _files(root, {"contracts/core/Till.sol": TILL, "vendor/More.sol": MORE})

    # every plant at once: exactly the tests that look for one of them are red
    for p in PLANTS:
        _plant(want, root, p)
    ran = _forge(root)
    want("the tests that are red when something is planted for each", sorted(k for k, v in ran.items() if v != "PASS"), sorted({f"ABS{n}" for p in PLANTS for n in p[4]}))
    want("what is held then", _held(absent, root), {})


def handing_on(want, root):
    """A contract with a fallback answers more than its code says: a contract that runs has to be asked."""
    _files(root, {"foundry.toml": "[profile.default]\n", "src/Front.sol": FRONT})
    code, out = _script("absent", root, "--write")
    want("a contract that hands calls on, and nothing creates one", ("[SKIP: ABS5: not decided. src/Front.sol:Front hands a call it does not know" in out, "0 failed; 2 skipped" in out, _held(absent, root)), (True, True, {}))
    _files(root, {"test/Front.t.sol": FRONT_TEST.replace("ANSWERS", "somethingElse")})
    out = _script("absent", root, "--write")[1]
    want("one that runs, and what is behind it has no such part", ("0 failed; 0 skipped" in out, _held(absent, root)), (True, {}))
    _script("run_tests", root)
    want("the same, once a kept run shows it", _held(absent, root).get("nft"), ["ABS31", "ABS1", "ABS2", "ABS5"])
    _files(root, {"test/Front.t.sol": FRONT_TEST.replace("ANSWERS", "ownerOf")})
    want("one that runs, and what is behind it answers for an NFT", sorted(k for k, v in _forge(root).items() if v != "PASS"), ["ABS5"])


def exchanged(want, root):
    _files(root, {"foundry.toml": '[profile.default]\ntest = "checks"\nbytecode_hash = "none"\ncbor_metadata = false\n', "src/Rules.sol": RULES, "checks/Rules.t.sol": RULES_TEST})
    code, out = _script("arguments", root, "--write")
    path = "checks/Arguments.t.sol"
    want("arguments.py --write", (code, "2 passed; 0 failed; 2 skipped" in out), (0, True))
    want("what came out for each exchange", re.search(r"\d+ exchanges.*", out).group(0) if "exchanges" in out else out[-300:],
         "4 exchanges of two arguments of one type: 1 refused, 1 leave the same, 0 explained by a person, 1 land, 1 not tried")
    P = arguments.plan(*_opened(root), generated_file(root, arguments))
    want("the ends that were found", {k.replace(OF, ""): v for k, v in P["ends"].items() if v != ("?", "?")},
         {"setFee(uint256) 1": ("0", "1000"), "setCap(uint256) 1": ("0", "299"), "setShift(int16) 1": ("-599", "699"), "setBand(uint256,uint256) 1": ("0", "89"), "setBand(uint256,uint256) 2": ("6", "1000000")})
    want("a line of the code that says another end than the one that was found, and one that says the same", [re.search(rf"{f}\(uint256\) 1 .*", out).group(0).endswith("WHICH IS NOT THE END THAT WAS FOUND") for f in ("setCap", "setFee")], [True, False])
    want("the ends of a number that is accepted here and there", "setStep(uint256) 1   (to)   NOT DECIDED" in out, True)
    want("what is held while something waits", _held(arguments, root), {})

    # the person says why, and all four are green. The kit of the other generated test, when it is older, is renewed with this one's
    text = _read(root, path)
    with open(os.path.join(generated.KITS, "Absent.sol"), encoding="utf-8") as fh:
        kit = fh.read()
    _files(root, {"checks/kit/Absent.sol": kit.replace("_worldOf(", "_olderName(")})
    want("the ends the file had, when it is not run, and an older kit file beside it", (_script("arguments", root, "--write", "--no-run")[0], _read(root, path) == text, _read(root, "checks/kit/Absent.sol") == kit), (0, True, True))
    at = text.rindex("    " + generated.SHUT)
    _files(root, {path: text[:at] + "    function _explained() internal pure override returns (string memory) {\n        return\n" + WHY + "\n    }\n" + text[at:]})
    want("arguments.py --check with a person's reasons", _script("arguments", root, "--check")[0], 0)
    _script("run_tests", root)
    want("what is held once nothing waits", _held(arguments, root), {"exchange": ["ARG2", "ARG1", "ARG4"], "ends": ["ARG3", "ARG1", "ARG4"]})
    for p in RULE_PLANTS[:3]:
        _plant(want, root, p)
    want("the tests that are red when something is planted for each", _red(root), sorted({f"ARG{n}" for p in RULE_PLANTS[:3] for n in p[4]}))
    want("what is held then", _held(arguments, root), {})
    _files(root, {"src/Rules.sol": RULES})
    _plant(want, root, RULE_PLANTS[3])
    want("the control, when the trials exchange nothing", "ARG4" in _red(root), True)


def reading(want, root):
    """The project's own tests read files inside the generated tests as they do alone, and one that cannot be created there is left for others."""
    allowed = 'fs_permissions = [{ access = "read-write", path = "./" }]\n'
    toml = "[profile.default]\ndynamic_test_linking = false\nrevert_strings = \"strip\"\n"
    _files(root, {"foundry.toml": toml + allowed, "src/Shop.sol": SHOP, **SHOP_TESTS, "test/given/depth.txt": "1234", "moves/first.txt": "12", ".env": "A=1\n"})
    code, out = _script("absent", root, "--write")
    want("absent.py, when the project's tests read files", (code, "0 failed; 0 skipped" in out, "do not pass in another test: test/Shop.t.sol:ShopTest\n" in out), (0, True, True))
    code, out = _script("arguments", root, "--write")
    want("arguments.py, when the project's tests read files", (code, "0 failed; 0 skipped" in out, "accepted from 0 to 9" in out, "1 refused, 0 leave the same" in out or "0 refused, 1 leave the same" in out), (0, True, True, True))
    line = generated.RIGHTS.search(_read(root, "test/Absent.t.sol")).group(1)
    want("the list the generated test brings", ([w for w in ("write", ".env", '"./"') if w in line], [w for w in ('"moves"', '"test"') if w not in line]), ([], []))
    want("the lists are in step", [_script(x, root, "--check")[0] for x in ("absent", "arguments")], [0, 0])
    # a project that takes the texts out of its reverts still reads why a test is red
    _files(root, {"src/Shop.sol": SHOP.replace("require(to <= 9)", "require(to <= 8)").replace("msg.sender == owner && to <= 9", "msg.sender == owner && to <= 8").replace("contract Shelf {", "contract Shelf {\n    function vote(uint256 on) external { depth = on; }")})
    got = subprocess.run(["forge", "test", "--root", root, "--threads", "2"], capture_output=True, text=True, env=runner.settings())
    want("the reasons of the red tests, where the project strips its texts", [w for w in ("ABS2: src/Shop.sol:Shelf has a function that changes state and is not on the list: vote(uint256)", "ARG1: src/Shop.sol:Shelf has a function that is not on the list: vote(uint256)", "ARG3: ") if w not in got.stdout], [])
    _files(root, {"src/Shop.sol": SHOP})
    _files(root, {"foundry.toml": toml + allowed.replace(" }]", ' }, { access = "none", path = "test/given" }]')})
    code, out = _script("absent", root, "--check")
    want("a permission the project took back", (code, "does not allow any more (test/given)" in out), (1, True))


def placed(want, root):
    """A contract that a test places at an address is one that runs, and other code at that address is not the app."""
    _files(root, {"foundry.toml": "[profile.default]\n", "src/Hook.sol": HOOK, "test/Hook.t.sol": PLACED.replace("WHAT", "Other")})
    out = [_script(x, root, "--write")[1] for x in ("arguments", "absent")]
    want("other code at the address", ("0 failed; 2 skipped" in out[0], "[SKIP: ABS5: not decided" in out[1]), (True, True))
    _files(root, {"test/Hook.t.sol": PLACED.replace("WHAT", "Hook")})
    out = [_script(x, root, "--write")[1] for x in ("arguments", "absent")]
    want("the app at the address", ("accepted from 0 to 500" in out[0], *("0 failed; 0 skipped" in x for x in out)), (True, True, True))


def inherited(want, root):
    """A test that calls a function the app has from an outside file is found for it, before a run is kept and after."""
    _files(root, {"foundry.toml": "[profile.default]\n", "lib/Token.sol": TOKEN, "src/Coin.sol": COIN, "test/Coin.t.sol": COIN_TEST})
    for when in ("without a kept run", "with one"):
        out = _script("arguments", root, "--write")[1]
        want(f"a function from an outside file, {when}", ("test_CN2_moves()" in "".join(generated.listed(generated_file(root, arguments)["text"], "_flows")), "1 refused, 0 leave the same, 0 explained by a person, 0 land, 0 not tried" in out), (True, True))
        os.remove(os.path.join(root, "test/Arguments.t.sol"))
        _script("run_tests", root)


# ── what they use ────────────────────────────────────────────────────────────────────────────────────────────────────
def _files(root, files):
    for path, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(root, path)), exist_ok=True)
        with open(os.path.join(root, path), "w", encoding="utf-8") as fh:
            fh.write(text)


def _read(root, path):
    with open(os.path.join(root, path), encoding="utf-8") as fh:
        return fh.read()


def _plant(want, root, plant):
    what, path, old, new, _ = plant
    if old is None:
        return _files(root, {path: new})
    text = _read(root, path)
    want(f"the place to plant {what}", text.count(old), 1)
    _files(root, {path: text.replace(old, new)})


def _script(name, root, *args):
    """(exit code, what it printed) of a script of the skill."""
    got = subprocess.run([sys.executable, os.path.join(SKILL, "scripts", name + ".py"), root, "--threads", "2", *args], capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    return got.returncode, got.stdout + got.stderr


def _opened(root):
    project = compiler.Project(root)
    return project, indexer.build(project)


def generated_file(root, module):
    return module.SHEET.read(compiler.Project(root))


def _held(module, root):
    return module.held(*_opened(root))


def _forge(root):
    """{the id of a test: PASS, FAIL or SKIP} of every generated test of the project."""
    got = subprocess.run(["forge", "test", "--root", root, "--threads", "2", "--json"], capture_output=True, text=True, env=runner.settings())
    try:
        suites = json.loads(got.stdout[got.stdout.index("{"):])
    except ValueError:
        return {"forge": (got.stdout + got.stderr)[-400:]}
    rows = {re.match(r"test_([A-Z]+\d+)_", t): r["status"] for name, s in suites.items() if re.search(r":(?:Absent|Arguments)Test$", name) for t, r in s["test_results"].items()}
    return {m.group(1): {"Success": "PASS", "Failure": "FAIL", "Skipped": "SKIP"}.get(v, v) for m, v in rows.items() if m}


def _red(root):
    return sorted(k for k, v in _forge(root).items() if v == "FAIL")
