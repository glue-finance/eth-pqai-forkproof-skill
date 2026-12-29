"""The part of `selftest.py` that tries the reading of tests written in JavaScript, TypeScript and Python.

Small invented projects are written to a temporary folder and read. Nothing of them is run, and none of their tools has to be
installed. Each rule has a case where the answer is right and a twin that looks the same and is not: a title that names a function
the test never calls, a call in a comment or in a text, a thing with a method of the same name that is no contract, a skipped test,
an error another function raises, a function two contracts have, the test of a page. A test that is said to call what it does not
call would turn an owed line into "to read", so each twin stops the self-test when it is taken for the real one.

A Solidity compiler is needed for the last part. No forge, no Node.js, no package and no internet are.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

from _common import SKILL
import compiler
import firmlists
import indexer
import plan
import scripted
import tests_list

SOL = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.24;\n"
CELLAR = SOL + """
interface ICellar { function store(uint256 amount) external; function lend(uint256 amount) external; }

contract Cellar {
    error Shut();
    error TooMuch(uint256 asked);
    error NotKeeper();
    event Stored(address indexed who, uint256 amount);
    event Taken(address indexed who, uint256 amount);

    address public keeper = msg.sender;
    bool public shut;
    uint256 public total;
    mapping(address => uint256) public held;

    function store(uint256 amount) external { if (shut) revert Shut(); held[msg.sender] += amount; total += amount; emit Stored(msg.sender, amount); }
    function take(uint256 amount) external { if (amount > held[msg.sender]) revert TooMuch(amount); held[msg.sender] -= amount; total -= amount; emit Taken(msg.sender, amount); }
    function close(bool on) external { if (msg.sender != keeper) revert NotKeeper(); shut = on; }
    function room(address who) external view returns (uint256) { return held[who]; }
    receive() external payable { total += msg.value; }
}
"""
BARREL = SOL + """
contract Barrel {
    event Rolled(uint256 far);
    uint256 public far;
    function store(uint256 amount) external { far += amount; }
    function roll(uint256 by) external { far += by; emit Rolled(by); }
    function turn(uint256 by) external { far -= by; }
    function turn(uint256 by, bool back) external { far = back ? far - by : far + by; }
}
"""
BASE = {"contracts/Cellar.sol": CELLAR, "contracts/Barrel.sol": BARREL, "hardhat.config.js": 'require("@nomicfoundation/hardhat-toolbox");\nmodule.exports = { solidity: "0.8.24" };\n'}
STORE, TAKE, CLOSE, ROOM = "Cellar.store", "Cellar.take", "Cellar.close", "Cellar.room"
HEAD = """const { ethers } = require("hardhat");
const { expect } = require("chai");
const { loadFixture } = require("@nomicfoundation/hardhat-toolbox/network-helpers");
async function setUp() {
  const [owner, bob] = await ethers.getSigners();
  const Cellar = await ethers.getContractFactory("Cellar");
  const cellar = await Cellar.deploy();
  await cellar.store(1);
  return { cellar, owner, bob };
}
"""


def _write(root, files):
    for path, text in files.items():
        full = os.path.join(root, *path.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(text)


def _read(files, base=BASE, before=None):
    """What scripted.py reads of a project of these files."""
    root = tempfile.mkdtemp(prefix="forkproof-scripted-")
    try:
        _write(root, {**base, **files})
        if before:
            before(root)
        return scripted.read(compiler.Project(root))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def _short(i):
    return i.split(":")[-1].split("(")[0]


def _seen(t):
    """What one test shows, in short names: its calls with how each went, what it looks at, what it expects, what is undecided."""
    return {"calls": {_short(i): went for i, (_, went, _) in t["calls"].items()}, "checks": sorted(_short(i) for i in t["checks"]),
            "expects": {_short(i): names for i, names in t["expects"].items()}, "maybe": sorted({m[0] for m in t["maybe"]})}


class Check:
    def __init__(self, bad):
        self.bad = bad

    def same(self, what, got, want):
        if got != want:
            self.bad.append(f"scripted: {what}: {got!r}, expected {want!r}")

    def test(self, got, title, calls=None, expects=None, maybe=None, checks=None, **flags):
        """The one test of this title, against what it must show."""
        rows = [t for t in got["tests"] if t["title"] == title]
        if len(rows) != 1:
            self.bad.append(f"scripted: {len(rows)} tests are called {title!r}, and one is")
            return {}
        t, seen = rows[0], _seen(rows[0])
        for key, want in (("calls", calls), ("expects", expects), ("maybe", maybe), ("checks", checks)):
            if want is not None:
                self.same(f"the {key} of the test {title!r}", seen[key], want)
        for key, want in flags.items():
            self.same(f"`{key}` of the test {title!r}", t[key], want)
        return t


def _hardhat(c):
    """A test of Hardhat with ethers and chai, in JavaScript, and what only looks like one."""
    got = _read({"test/cellar.js": HEAD + """
describe("Cellar", function () {
  describe("store", function () {
    it("books what arrives", async function () {
      const { cellar, bob } = await loadFixture(setUp);
      await cellar.connect(bob).store(5);
      expect(await cellar.room(bob.address)).to.equal(5);
    });
    it("tells about it", async () => {
      const { cellar } = await loadFixture(setUp);
      await expect(cellar.store(5)).to.emit(cellar, "Stored").withArgs(1, 5);
    });
    it("is refused when it is shut", async () => {
      const { cellar } = await loadFixture(setUp);
      await cellar.close(true);
      await expect(cellar.store(5)).to.be.revertedWithCustomError(cellar, "Shut");
    });
    it("store and take are described here, and only take is called", async () => {
      const { cellar } = await loadFixture(setUp);
      await cellar.take(1);
    });
    it("does not end in Shut", async () => {
      const { cellar } = await loadFixture(setUp);
      await expect(cellar.store(5)).to.not.be.revertedWithCustomError(cellar, "Shut");
    });
    it("is not refused at all", async () => {
      const { cellar } = await loadFixture(setUp);
      await expect(cellar.store(5)).to.not.be.reverted;
      await expect(cellar.take(5)).not.rejects.toThrow("TooMuch");
    });
    it("tells nothing about it", async () => {
      const { cellar } = await loadFixture(setUp);
      await expect(cellar.take(5)).to.not.emit(cellar, "Stored");
    });
    it("one of the two is refused", async () => {
      const { cellar } = await loadFixture(setUp);
      await expect(Promise.all([cellar.store(5), cellar.take(5)])).to.be.revertedWithCustomError(cellar, "TooMuch");
    });
    it("an error of another call", async () => {
      const { cellar, bob } = await loadFixture(setUp);
      await cellar.store(5);
      await expect(cellar.connect(bob).take(5)).to.be.revertedWithCustomError(cellar, "TooMuch");
    });
    it("only words", async () => {
      const { cellar } = await loadFixture(setUp);
      // await cellar.store(5);
      /* await cellar.take(5); */
      const a = "await cellar.close(true)", b = `cellar.store(5) ${1 + 1} cellar.take(5)`, r = /cellar.close\\(/;
      expect(a.length + b.length).to.be.above(0);
    });
    it("code inside a template is code", async () => {
      const { cellar } = await loadFixture(setUp);
      console.log(`left: ${await cellar.take(1)}`);
    });
    it.skip("is left out for now", async () => {
      const { cellar } = await loadFixture(setUp);
      await cellar.take(1);
    });
    it("has no body yet");
  });
  xdescribe("a whole block that does not run", () => {
    it("inside it", async () => { const { cellar } = await loadFixture(setUp); await cellar.take(1); });
  });
  it("sends the coin", async () => {
    const { cellar, owner } = await loadFixture(setUp);
    await owner.sendTransaction({ to: cellar.target, value: 1 });
  });
  it("tries it without changing anything", async () => {
    const { cellar } = await loadFixture(setUp);
    expect(await cellar.store.staticCall(5)).to.equal(undefined);
    const data = cellar.interface.encodeFunctionData("take", [5]);
  });
  it("both ways, close", async () => {
    const { cellar } = await loadFixture(setUp);
    try { await cellar.close(true); expect.fail("it did not refuse"); } catch (e) { expect(e.message).to.include("NotKeeper"); }
  });
});
"""})
    c.same("the languages of a project with one JavaScript file", got["counts"], {"JavaScript": 17})
    c.same("the tests that do not run", got["skipped"], 3)
    t = c.test(got, "books what arrives", {STORE: "lands", ROOM: "lands"}, {}, [], under=["Cellar", "store"], file="test/cellar.js", skip=False, lang="JavaScript")
    c.same("the line of a test", t.get("line"), 14)
    c.test(got, "tells about it", {STORE: "lands"}, {STORE: ["Stored"]})
    c.test(got, "is refused when it is shut", {CLOSE: "lands", STORE: "refused"}, {STORE: ["Shut"]})
    c.test(got, "store and take are described here, and only take is called", {TAKE: "lands"}, {})
    c.test(got, "does not end in Shut", {STORE: "lands"}, {})
    c.test(got, "is not refused at all", {STORE: "lands", TAKE: "lands"}, {})
    c.test(got, "tells nothing about it", {TAKE: "lands"}, {}, loose=[])
    c.test(got, "one of the two is refused", expects={}, loose=["TooMuch"])
    c.test(got, "an error of another call", {STORE: "lands", TAKE: "refused"}, {TAKE: ["TooMuch"]})
    c.test(got, "only words", {}, {}, [])
    c.test(got, "code inside a template is code", {TAKE: "lands"})
    c.test(got, "is left out for now", {}, skip=True)
    c.test(got, "has no body yet", {}, skip=True)
    c.test(got, "inside it", {}, skip=True)
    c.test(got, "sends the coin", {"Cellar.receive": "lands"})
    c.test(got, "tries it without changing anything", {STORE: "data", TAKE: "data"})
    c.test(got, "both ways, close", {CLOSE: "refused"}, {CLOSE: ["NotKeeper"]})


def _ties(c):
    """What a call is tied to: the thing it is made on, never its name alone when that says nothing."""
    got = _read({"test/ties.js": HEAD + """
const seen = { store(x) { return x; }, take: x => x };
class Shelf { store(x) { return x; } }
describe("ties", () => {
  it("an object of the test", async () => { seen.store(5); seen.take(5); new Shelf().store(1); });
  it("a contract that is not of the project", async () => {
    const other = await ethers.deployContract("SomebodyElse");
    await other.close(true);
  });
  it("two contracts have it", async () => { const { thing } = await elsewhere(); await thing.store(5); });
  it("one contract has it", async () => { const { thing } = await elsewhere(); await thing.roll(5); });
  it("the other contract", async () => { const barrel = await ethers.deployContract("Barrel"); await barrel.store(5); });
  it("the name of a full path", async () => { const b = await ethers.getContractAt("contracts/Barrel.sol:Barrel", x); await b["turn(uint256,bool)"](1, true); });
  it("by the number of arguments", async () => { const b = await ethers.deployContract("Barrel"); await b.turn(1); });
  it("an interface one contract does not answer", async () => { const b = await ethers.getContractAt("ICellar", x); await b.lend(1); });
  it("a name that is made while it runs", async () => { const b = await ethers.deployContract("Cellar"); await b[pick()](1); });
  for (const fn of ["store", "take"]) {
    it(`${fn} in a loop`, async () => { const { cellar } = await loadFixture(setUp); await cellar[fn](1); });
  }
  it("one of two contracts", async () => {
    const b = flag ? await ethers.deployContract("Cellar") : await ethers.deployContract("Barrel");
    await b.store(1);
  });
});
""", "test/page.test.js": """import { render } from "@testing-library/react";
import { ethers } from "ethers";
test("draws the cellar", () => { const cellar = useCellar(); cellar.roll(5); expect(render("Cellar")).toBeTruthy(); });
""", "test/wallet.test.js": """import { render } from "@testing-library/react";
import Web3 from "web3";
test("draws a wallet", () => { const cellar = useCellar(); cellar.roll(5); expect(render("Cellar")).toBeTruthy(); });
""", "test/both.test.js": """import { render } from "@testing-library/react";
import { ethers } from "hardhat";
test("draws what the contract says", async () => { const cellar = await ethers.deployContract("Cellar"); await cellar.take(1); render(cellar); });
test("draws a wheel", () => { const wheel = render("wheel"); wheel.roll(5); });
""", "test/faces.js": """const { ethers } = require("hardhat");
it("a face two contracts have", async () => { const b = await ethers.getContractAt("IRoll", x); await b.spin(1); });
it("a face one contract has", async () => { const b = await ethers.getContractAt("IStop", x); await b.halt(1); });
it("two functions of one name and one number of arguments", async () => { const b = await ethers.deployContract("One"); await b.put(x); });
it("a face a mock has too", async () => { const b = await ethers.getContractAt("ILift", x); await b.lift(1); });
it("and the signature says which", async () => { const b = await ethers.deployContract("One"); await b["put(address)"](x); });
""", "test/Fake.sol": SOL + 'import "../contracts/Wheels.sol";\ncontract Fake is ILift { function lift(uint256 by) external {} }\n',
        "contracts/Wheels.sol": SOL + """
interface ILift { function lift(uint256 by) external; }
interface IRoll { function spin(uint256 by) external; }
interface IStop { function halt(uint256 by) external; }
contract One is IRoll, IStop, ILift { uint256 public n; function lift(uint256 by) external { n = by; } function spin(uint256 by) external { n = by; } function halt(uint256 by) external { n -= by; } function put(uint256 x) external { n = x; } function put(address x) external { n = uint160(x); } }
contract Two is IRoll { uint256 public n; function spin(uint256 by) external { n += by; } }
"""})
    c.test(got, "a face two contracts have", {}, {}, ["spin"])
    t = c.test(got, "a face one contract has", {"One.halt": "lands"}, {}, [])
    c.same("how a call through an interface is tied", [h for h, _, _ in t.get("calls", {}).values()], ["face"])
    c.test(got, "a face a mock has too", {}, {}, ["lift"])
    c.test(got, "two functions of one name and one number of arguments", {}, {}, ["put"])
    t = c.test(got, "and the signature says which", {"One.put": "lands"}, {}, [])
    c.same("the function of that signature", [i.split(":")[-1] for i in t.get("calls", {})], ["One.put(address)"])
    c.test(got, "draws what the contract says", {TAKE: "lands"})
    c.test(got, "draws a wheel", {}, {}, [])
    c.test(got, "an object of the test", {}, {}, [])
    c.test(got, "a contract that is not of the project", {}, {}, [])
    c.test(got, "two contracts have it", {}, {}, ["store"])
    t = c.test(got, "one contract has it", {"Barrel.roll": "lands"}, {}, [])
    c.same("how a call on something nobody followed is tied", [h for h, _, _ in t.get("calls", {}).values()], ["name"])
    c.test(got, "the other contract", {"Barrel.store": "lands"}, {}, [])
    t = c.test(got, "the name of a full path", {"Barrel.turn": "lands"}, {}, [])
    c.same("the overload a signature names", [i.split(":")[-1] for i in t.get("calls", {})], ["Barrel.turn(uint256,bool)"])
    t = c.test(got, "by the number of arguments", {"Barrel.turn": "lands"}, {}, [])
    c.same("the overload the number of arguments names", [i.split(":")[-1] for i in t.get("calls", {})], ["Barrel.turn(uint256)"])
    c.test(got, "an interface one contract does not answer", {}, {}, [])
    t = c.test(got, "a name that is made while it runs", {}, {}, [""])
    c.same("what a call without a name can be", sorted(_short(i) for m in t.get("maybe", []) for i in m[1]), ["Cellar.close", "Cellar.receive", "Cellar.store", "Cellar.take"])
    c.test(got, "${fn} in a loop", {STORE: "lands", TAKE: "lands"}, many=True)
    c.test(got, "one of two contracts", {}, {}, ["store"])
    c.same("the tests of a page are left out", got["out"], [{"path": f"test/{n}.test.js", "tests": 1, "why": "page", "reason": "it tests a page: it draws one, and loads no contract of the project (1 test)"} for n in ("page", "wallet")])


def _shared(c):
    """Set-up, shared behaviours, helpers of another file, `this`, and what a test looks at that its set-up did."""
    got = _read({"test/shared/behaves.js": """const { expect } = require("chai");
function behavesLikeACellar(amount) {
  describe("like a cellar", function () {
    it("takes back", async function () { await this.cellar.take(amount); });
    it("told about the set-up", async function () { await expect(this.tx).to.emit(this.cellar, "Stored"); });
  });
}
function nobodyCallsThis() { it("never runs", async function () { await this.cellar.take(1); }); }
module.exports = { behavesLikeACellar, nobodyCallsThis };
""", "test/shared/help.js": """const fill = async (cellar, n) => { await inner(cellar, n); };
async function inner(cellar, n) { await cellar.store(n); }
exports.fill = fill;
class Helper { constructor(cellar) { this.cellar = cellar; } async shut() { return this.cellar.close(true); } }
module.exports.Helper = Helper;
""", "test/cellar.test.js": HEAD + """
const { behavesLikeACellar } = require("./shared/behaves");
const { fill, Helper } = require("./shared/help");
describe("Cellar", function () {
  beforeEach(async function () {
    Object.assign(this, await loadFixture(setUp));
    this.tx = this.cellar.store(3);
  });
  behavesLikeACellar(5);
  it("only looks", async function () { expect(await this.cellar.room(this.bob)).to.equal(0); });
  it("through a helper", async function () { await fill(this.cellar, 5); });
  it("through an object that helps", async function () { const h = new Helper(this.cellar); await h.shut(); });
  it("sets itself up in the test", async function () { const { cellar } = await setUp(); await cellar.take(1); });
});
"""})
    c.test(got, "takes back", {TAKE: "lands"}, file="test/shared/behaves.js", idle=False)
    c.test(got, "told about the set-up", {}, {STORE: ["Stored"]}, checks=[STORE])
    c.test(got, "only looks", {ROOM: "lands"}, {}, checks=[])
    c.test(got, "through a helper", {STORE: "lands"})
    c.test(got, "through an object that helps", {CLOSE: "lands"})
    c.test(got, "sets itself up in the test", {TAKE: "lands"})
    c.test(got, "never runs", idle=True)


def _typescript(c):
    """TypeScript: viem and its plugin, node:test, typechain, a variable with the type of a contract, Hardhat Ignition."""
    got = _read({"test/cellar.ts": """import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { network } from "hardhat";
import type { Cellar } from "../typechain-types";
import { Cellar__factory } from "../typechain-types";
const { viem, networkHelpers } = await network.connect();
async function deploy(): Promise<{ cellar: any }> { const cellar = await viem.deployContract("Cellar"); return { cellar }; }
describe("Cellar", async () => {
  it("writes", async () => { const { cellar } = await networkHelpers.loadFixture(deploy); await cellar.write.store([5n], { account: 1 as unknown as number }); });
  it("is refused", async () => {
    const cellar = await viem.deployContract("Cellar");
    await viem.assertions.revertWithCustomError(cellar.write.close([true]), cellar, "NotKeeper");
  });
  it("emits", async () => {
    const cellar = await viem.deployContract("Cellar");
    await viem.assertions.emitWithArgs(cellar.write.store([1n]), cellar, "Stored", [1, 1n]);
  });
  it("rejects", async () => { const cellar = await viem.deployContract("Cellar"); await assert.rejects(cellar.write.take([9n]), /TooMuch/); });
  it("typechain", async () => { const cellar = await new Cellar__factory(owner).deploy(); await cellar.take(1n); });
  it("connected by typechain", async () => { const cellar = Cellar__factory.connect(address, owner); await cellar.close(true); });
  it("typed", async () => { let cellar: Cellar; cellar = await somewhere(); await cellar.store(1n); });
  it("by its function name", async () => {
    const artifact = await hre.artifacts.readArtifact("Cellar");
    await walletClient.writeContract({ address, abi: artifact.abi, functionName: "take", args: [1n] });
    await publicClient.readContract({ address, abi: artifact.abi, functionName: "room", args: [address] });
  });
  it("reads the logs", async () => {
    const cellar = await viem.deployContract("Cellar");
    await cellar.write.store([2n]);
    const logs = await cellar.getEvents.Stored();
    assert.equal(logs.length, 1);
  });
  it("has parts", async t => { await t.test("a part", async () => { const cellar = await viem.deployContract("Cellar"); await cellar.write.take([1n]); }); });
});
""", "test/mod.ts": """import { expect } from "chai";
import hre from "hardhat";
import CellarModule from "../ignition/modules/Cellar";
describe("module", () => { it("from a module", async () => { const { cellar } = await hre.ignition.deploy(CellarModule); await cellar.store(1); }); });
""", "ignition/modules/Cellar.ts": """import { buildModule } from "@nomicfoundation/hardhat-ignition/modules";
export default buildModule("Cellar", m => { const cellar = m.contract("Cellar"); return { cellar }; });
""", "test/types.d.ts": "declare function it(a: string): void;\nit(\"no test\");\n"})
    c.same("the languages of a TypeScript project", got["counts"], {"TypeScript": 12})
    c.test(got, "writes", {STORE: "lands"}, lang="TypeScript")
    c.test(got, "is refused", {CLOSE: "refused"}, {CLOSE: ["NotKeeper"]})
    c.test(got, "emits", {STORE: "lands"}, {STORE: ["Stored"]})
    c.test(got, "rejects", {TAKE: "refused"}, {TAKE: ["TooMuch"]})
    c.test(got, "typechain", {TAKE: "lands"})
    c.test(got, "connected by typechain", {CLOSE: "lands"})
    c.test(got, "typed", {STORE: "lands"})
    c.test(got, "by its function name", {TAKE: "lands", ROOM: "lands"})
    c.test(got, "reads the logs", {STORE: "lands"}, {STORE: ["Stored"]})
    c.test(got, "a part", {TAKE: "lands"}, under=["Cellar", "has parts"])
    c.test(got, "has parts", {})
    c.test(got, "from a module", {STORE: "lands"})


def _python(c):
    """Python: Ape, Brownie, Wake, web3.py on a test chain, with pytest's fixtures, marks and classes."""
    got = _read({"tests/conftest.py": """import pytest
@pytest.fixture
def owner(accounts): return accounts[0]
@pytest.fixture(scope="module")
def cellar(owner, project):
    made = owner.deploy(project.Cellar)
    made.store(1, sender=owner)
    yield made
""", "tests/test_ape.py": '''import ape
import pytest
from .steps import fill
@pytest.fixture
def full(cellar, owner):
    cellar.store(9, sender=owner)
    return cellar
def test_store(cellar, owner):
    """Books what arrives.

    More words."""
    receipt = cellar.store(5, sender=owner)
    assert receipt.events.filter(cellar.Stored)[0].amount == 5
def test_only_reads(full, owner):
    assert full.room(owner) == 10
def test_close(cellar, bob):
    with ape.reverts(cellar.NotKeeper):
        cellar.close(True, sender=bob)
def test_two_in_one(cellar, bob):
    with pytest.raises(Exception, match="TooMuch"):
        cellar.store(1, sender=bob)
        cellar.take(5, sender=bob)
def test_raises_an_event_name(cellar, bob):
    with pytest.raises(Exception, match="Stored"): cellar.take(5, sender=bob)
@pytest.mark.skip(reason="cellar.take(1)")
def test_skipped(cellar): cellar.take(1)
@pytest.mark.parametrize("amount", [1, 2])
def test_many(cellar, owner, amount): fill(cellar, amount, owner)
class TestCellar:
    @pytest.fixture(autouse=True)
    def begin(self, cellar): self.cellar = cellar
    def test_in_a_class(self, owner): self.cellar.take(1, sender=owner)
def test_text(cellar):
    # cellar.take(1)
    said = "cellar.take(1)"
    assert said
def helper_store(cellar): cellar.store(1)
''', "tests/steps.py": "def fill(cellar, amount, who):\n    cellar.store(amount, sender=who)\n", "tests/__init__.py": "",
        "tests/test_brownie.py": """import brownie
from brownie import Barrel, accounts
def test_roll():
    barrel = accounts[0].deploy(Barrel)
    tx = barrel.roll(1, {"from": accounts[0]})
    assert "Rolled" in tx.events
def test_turn():
    barrel = Barrel.deploy({"from": accounts[0]})
    with brownie.reverts(): barrel.turn(5)
""", "tests/web3_test.py": """import json
from web3 import Web3, EthereumTesterProvider
def test_web3():
    w3 = Web3(EthereumTesterProvider())
    art = json.load(open("out/Cellar.sol/Cellar.json"))
    cellar = w3.eth.contract(address="0x0", abi=art["abi"])
    cellar.functions.take(5).transact({"from": "0x1"})
    assert cellar.functions.room("0x1").call() == 0
""", "tests/test_plain.py": "def test_sum(): assert 1 + 1 == 2\n", "tests/new_words.py": "def test_not_collected(cellar): cellar.store(1)\n"})
    c.same("the languages of a Python project", got["counts"], {"Python": 12})
    t = c.test(got, "test_store", {STORE: "lands"}, {STORE: ["Stored"]}, says="Books what arrives.", lang="Python")
    c.same("the line of a Python test", t.get("line"), 8)
    c.test(got, "test_only_reads", {ROOM: "lands"}, {})
    c.test(got, "test_close", {CLOSE: "refused"}, {CLOSE: ["NotKeeper"]})
    c.test(got, "test_two_in_one", {STORE: "refused", TAKE: "refused"}, {})
    c.test(got, "test_raises_an_event_name", {TAKE: "refused"}, {})
    c.test(got, "test_skipped", {}, skip=True)
    c.test(got, "test_many", {STORE: "lands"}, many=True)
    c.test(got, "test_in_a_class", {TAKE: "lands"}, under=["TestCellar"])
    c.test(got, "test_text", {}, {}, [])
    c.test(got, "test_roll", {"Barrel.roll": "lands"}, {"Barrel.roll": ["Rolled"]})
    c.test(got, "test_turn", {"Barrel.turn": "refused"}, {})
    c.test(got, "test_web3", {TAKE: "lands", ROOM: "data"})
    c.same("a Python file that touches no contract is left out", got["out"], [{"path": "tests/test_plain.py", "tests": 1, "why": "none", "reason": "it loads no contract of the project and calls none (1 test)"}])


def _files(c):
    """Where the files are looked for, and what is said of the ones that are left out."""
    a = "const { ethers } = require('hardhat');\nit('%s', async () => { const x = await ethers.deployContract('Cellar'); await x.store(1); });\n"

    def before(root):
        with open(os.path.join(root, "test", "large.test.js"), "w", encoding="utf-8") as fh:
            fh.write(a % "in a large file" + "// " + "x" * 2_000_001)
    files = {"spec/deep/any name.js": a % "under any name", "src-tests/x.mjs": a % "a module", "node_modules/p/t.js": a % "of a package", "lib/p/test/t.js": a % "of a library",
             "coverage/t.js": a % "of a build", "scripts/deploy.js": "const { ethers } = require('hardhat');\nethers.deployContract('Cellar');\n", "test/broken.js": a % "in a broken file" + "describe('x', () => {",
             "vitest.config.js": a % "of a configuration", "server/api.test.js": "test('answers', () => { expect(server.store(1)).toBe(1); });\n"}
    got = _read(files, before=before)
    c.same("the files that hold tests, wherever they are", [f["path"] for f in got["files"]], ["spec/deep/any name.js", "src-tests/x.mjs"])
    c.same("what is left out, and why", [(o["path"], o["why"]) for o in got["out"]], [("server/api.test.js", "none"), ("test/broken.js", "unread"), ("test/large.test.js", "large")])
    if shutil.which("git"):
        def git(root):
            before(root)
            _write(root, {".gitignore": "private/\n", "private/t.test.js": a % "git leaves it out"})
            subprocess.run(["git", "-C", root, "init", "-q"], check=False, capture_output=True)
        c.same("what git ignores is no test of the project", [t["title"] for t in _read(files, before=git)["tests"]], ["under any name", "a module"])
    c.same("a project with no such file", _read({}), scripted.EMPTY)


def _bounds(c):
    """A test that would never end is walked to its bound, says so, and leaves the tests after it as they are."""
    deep = "".join(f"const f{i} = async x => {{ await f{i + 1}(x); await f{i + 1}(x); await f{i + 1}(x); }};\n" for i in range(18))
    got = _read({"test/long.js": HEAD + deep + "const f18 = async x => { await x.take(1); };\nconst round = async x => { await round(x); };\n" + """
it("never ends", async () => { const { cellar } = await loadFixture(setUp); await f0(cellar); });
it("calls itself", async () => { const { cellar } = await loadFixture(setUp); await round(cellar); await cellar.take(1); });
it("comes after", async () => { const { cellar } = await loadFixture(setUp); await cellar.store(1); });
"""})
    c.test(got, "never ends", cut=True)
    c.test(got, "calls itself", {TAKE: "lands"}, cut=False)
    c.test(got, "comes after", {STORE: "lands"}, cut=False)


SOLIDITY = SOL + """
import "../contracts/Cellar.sol";
interface Vm { function expectRevert(bytes calldata) external; function expectRevert(bytes4) external; }
contract CellarTest {
    Vm constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));
    Cellar cellar = new Cellar();
    /// @notice CEL1: what is stored is booked whole.
    function test_CEL1_storeBooks() external { cellar.store(5); require(cellar.held(address(this)) == 5); }
    /// @notice CEL2: nobody takes more than they stored.
    function test_CEL2_takeRefuses() external { vm.expectRevert(abi.encodeWithSelector(Cellar.TooMuch.selector, 9)); cellar.take(9); }
}
"""
SPEC = HEAD + """
describe("Cellar", () => {
  it("takes what is there", async () => { const { cellar } = await loadFixture(setUp); await cellar.take(1); });
  it("does not take more", async () => { const { cellar } = await loadFixture(setUp); await expect(cellar.take(9)).to.be.revertedWithCustomError(cellar, "TooMuch"); });
  it("stores", async () => { const { cellar } = await loadFixture(setUp); await expect(cellar.store(9)).to.emit(cellar, "Stored"); });
  it("only the keeper closes", async () => { const { cellar, bob } = await loadFixture(setUp); await expect(cellar.connect(bob).close(true)).to.be.revertedWithCustomError(cellar, "NotKeeper"); });
  it("names Shut in another place", async () => { const { cellar } = await loadFixture(setUp); await cellar.store(2); const said = await why(); expect(said).to.equal("Shut"); });
  it("rolls", async () => { const { thing } = await elsewhere(); await thing.roll(1); });
  it.skip("turns", async () => { const barrel = await ethers.deployContract("Barrel"); await barrel.turn(1); });
});
"""


class Joined:
    """A project read whole: the compiler's index with these tests beside it, and the plan."""

    def __init__(self, files):
        self.root = tempfile.mkdtemp(prefix="forkproof-scripted-")
        _write(self.root, {**BASE, **files})
        self.project = compiler.Project(self.root)
        self.index = indexer.build(self.project)
        self.plan = plan.run(self.index, self.project) if self.index.get("ok") else None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        shutil.rmtree(self.root, ignore_errors=True)

    def line(self, short, kind, word=""):
        """The state of one line of the plan, who speaks for it, and its text."""
        i = next(i for e in self.plan["entries"] if e["short"] == short for i in e["items"] if i["kind"] == kind and word in i["text"])
        return i["state"], [scripted.tests(self.index)[n]["title"] for n in i.get("scripts", [])], i["text"]

    def step(self, n):
        s = next(s for s in self.plan["ladder"] if s["n"] == n)
        return s["state"], "; ".join(s["evidence"])


def _joined(c):
    """What such a test does to the plan: it lifts an owed line to "to read", it holds none, and a line a Solidity test holds stays as it is."""
    with Joined({"test/Cellar.t.sol": SOLIDITY, "test/cellar.ts": SPEC}) as mixed, Joined({"test/Cellar.t.sol": SOLIDITY}) as alone, Joined({"test/cellar.ts": SPEC}) as lone, Joined({}) as none:
        if not mixed.plan:
            c.bad.append(f"scripted: the invented contracts do not compile: {mixed.index.get('errors', [])[:1]}")
            return
        for short, kind, word in (("Cellar.store", "lands", ""), ("Cellar.take", "refuses", "TooMuch")):
            c.same(f"a line a Solidity test holds, {short} {kind}, with a TypeScript test beside it", mixed.line(short, kind, word), alone.line(short, kind, word))
            c.same(f"and it is held, {short} {kind}", mixed.line(short, kind, word)[0], "held")
        for where in (mixed, lone):
            for short, kind, word, title in (("Cellar.take", "lands", "", "takes what is there"), ("Cellar.store", "emits", "Stored", "stores"), ("Cellar.close", "refuses", "NotKeeper", "only the keeper closes"),
                                             ("Cellar.store", "refuses", "Shut", "names Shut in another place"), ("Barrel.roll", "lands", "", "rolls")):
                if (where, short, kind) == (mixed, "Cellar.take", "lands"):
                    continue                                        # a Solidity test calls it itself, so the line is held
                state, by, text = where.line(short, kind, word)
                c.same(f"who speaks for {short} {kind} {word}", (state, by, f"`{title}` (test/cellar.ts:" in text), ("read", [title], True))
            c.same("a call every test expects to be refused does not land", (where.line("Cellar.close", "lands")[0], "No test was found in which the call lands" in where.line("Cellar.close", "lands")[2]), ("owed", True))
            c.same("a skipped test speaks for nothing", where.line("Barrel.turn", "lands")[:2], ("owed", []))
            c.same("the set-up of a test is not its call", where.line("Cellar.store", "refuses", "Shut")[1], ["names Shut in another place"])
            c.same("a line about who may call names the test to open", (where.line("Cellar.close", "guard")[:2], "a test in TypeScript reaches it, `only the keeper closes` (test/cellar.ts:16)" in where.line("Cellar.close", "guard")[2]),
                   (("read", ["only the keeper closes"]), True))
            c.same("a name alone is said to be one", "known by the name of the function alone" in where.line("Barrel.roll", "lands")[2], True)
        c.same("no test in TypeScript holds a line", [i["text"] for e in lone.plan["entries"] for i in e["items"] if i["state"] == "held"], [])
        c.same("the sentence of a mixed project", mixed.plan["summary"]["told"], "9 tests: 2 in Solidity, 7 in TypeScript (1 of them is written to be skipped)")
        c.same("the sentence of a project with TypeScript alone", lone.plan["summary"]["told"], "7 tests, all in TypeScript (1 of them is written to be skipped)")
        c.same("the sentence of a project with Solidity alone", alone.plan["summary"]["told"], "2 tests")
        c.same("the count of the tests", [x.plan["summary"]["tests"] for x in (mixed, lone, alone, none)], [9, 7, 2, 0])
        c.same("the entry points no test was found to reach", [x.plan["summary"]["untested"] for x in (mixed, lone, alone, none)], [4, 4, 6, 8])
        c.same("a project with Solidity alone keeps its plan", [alone.index["scripted"], [i for e in alone.plan["entries"] for i in e["items"] if "scripts" in i]], [scripted.EMPTY, []])
        _steps(c, mixed, lone, alone, none)
        _asked(c, mixed, lone, none)
        for key in ("skip", "idle"):
            rows = [{**t, key: True} for t in scripted.tests(lone.index)]
            c.same(f"a test with `{key}` shows nothing, whatever was read of it", scripted.about({"scripted": {"tests": rows}}), {})
        _lists(c, mixed, lone)
        _website(c, mixed)
        _pages(c, mixed, alone)
        _watched(c, mixed)
    with Joined({"test/data.js": HEAD + """
it("writes close down", async () => { const { cellar } = await loadFixture(setUp); cellar.interface.encodeFunctionData("close", [true]); });
it("tries take on the side", async () => { const { cellar } = await loadFixture(setUp); await cellar.take.staticCall(1); });
it("reads the room", async () => { const { cellar, bob } = await loadFixture(setUp); await cellar.room.staticCall(bob.address); });
it("pulls", async () => { const b = await ethers.deployContract("Two"); await b.pull(x); });
it("pulls a number", async () => { const b = await ethers.deployContract("Two"); await b["pull(uint256)"](x); });
""", "lib/far/Far.sol": SOL + "contract Far { uint256 public far; function pull(bytes32 x) external { far = uint256(x); } }\n",
                 "contracts/Two.sol": SOL + 'import "../lib/far/Far.sol";\ncontract Two is Far { uint256 public n; function pull(uint256 x) external { n = x; } }\n'}) as told:
        got = told.index["scripted"]
        c.test(got, "pulls", {}, {}, ["pull"])
        t = c.test(got, "pulls a number", None, {}, [])
        c.same("the function of that signature, beside one of a package", [told.index["functions"][i]["key"] for i in t.get("calls", {})], ["Two.pull(uint256)"])
        about = scripted.about(told.index)
        seen = {f["short"]: [len(about[i][k]) for k in ("reaching", "sure")] for i, f in told.index["functions"].items() if i in about}
        c.same("a call that is only written down, or tried on the side, is not certain, and a read is", {k: seen.get(k) for k in (CLOSE, TAKE, ROOM)}, {CLOSE: [1, 0], TAKE: [1, 0], ROOM: [1, 1]})
        state, by, text = told.line(CLOSE, "lands")
        c.same("the line says that the call is written as data", (state, by, "writes the call as data" in text), ("read", ["writes close down"], True))


def _steps(c, mixed, lone, alone, none):
    """The steps of the framework that speak of the tests."""
    c.same("step 1 of a project with TypeScript alone", lone.step(1), ("done", "7 tests in TypeScript are there, and a set-up deploys or loads `Cellar`: test/cellar.ts:4"))
    c.same("step 1 of a project with no test", none.step(1)[0], "todo")
    state, said = lone.step(2)
    c.same("step 2 says who reaches the entry points", (state, "4 of 8 entry points that change state are reached by a test, all of them only by tests in TypeScript, which are read as text" in said,
                                                         "for `Barrel.roll` this is not certain" in said), ("partly", True, True))
    c.same("step 2 of a mixed project", "4 of 8 entry points that change state are reached by a test, 2 of them only by tests in TypeScript" in mixed.step(2)[1], True)
    c.same("step 2 of a project with Solidity alone", alone.step(2), ("partly", "2 of 8 entry points that change state are reached by a test"))
    c.same("step 3 asks no id of a test in TypeScript", lone.step(3)[1], "the tests in TypeScript are named by their titles and owe no id; audit/TESTS-LIST.md is not generated yet")
    c.same("step 3 counts the ids of the Solidity tests", mixed.step(3)[1].split(";")[0], "2 of 2 tests in Solidity carry an id")

    def gate(files, languages):
        root = tempfile.mkdtemp(prefix="forkproof-scripted-")
        try:
            _write(root, {**BASE, **files})
            state, said = plan.gate(compiler.Project(root), languages)
            return state, said[0]
        finally:
            shutil.rmtree(root, ignore_errors=True)
    both, run = ("Solidity", "TypeScript"), "npx hardhat test\n"
    c.same("a gate that runs the TypeScript tests alone", gate({"scripts/check.sh": run, "package.json": '{"devDependencies": {"hardhat": "^2.22.0"}}'}, both),
           ("partly", "scripts/check.sh runs the tests in TypeScript, and no script or workflow was found that runs the ones in Solidity"))
    c.same("a Hardhat that runs both", gate({"scripts/check.sh": run, "package.json": '{"devDependencies": {"hardhat": "^3.0.0"}}'}, both), ("partly", "scripts/check.sh runs the tests"))
    c.same("a gate that runs both", gate({"scripts/check.sh": run + "forge test\n"}, both), ("partly", "scripts/check.sh runs the tests"))
    c.same("a gate that runs all and compares the documents", gate({"scripts/check.sh": run + "python3 check_docs.py .\n"}, ("TypeScript",))[0], "done")
    c.same("a gate that runs forge alone, in a project with no Solidity test", gate({"scripts/check.sh": "forge test\n"}, ("TypeScript",))[0], "todo")
    c.same("a command in a comment runs nothing", gate({"scripts/check.sh": "# npx hardhat test\n"}, ("TypeScript",))[0], "todo")


def _asked(c, mixed, lone, none):
    """The question of CROPS that asks whether a test reaches every function, and what a document or an answer can name."""
    import serve
    said = lambda x: next(q for p in serve.build_all(x.project, x.index)["crops"]["properties"] for q in p["questions"] if q["id"] == "S-TESTS")
    c.same("CROPS of a project with no test", said(none)["answer"], "no")
    half = {**{k: "" for k in BASE if k.endswith(".sol")}, "contracts/Wheel.sol": SOL + "contract Wheel { uint256 public n; function spin(uint256 by) external { n += by; } function halt() external { n = 0; } }\n"}
    test = "const { ethers } = require('hardhat');\nit('spins', async () => { const w = await ethers.deployContract('Wheel'); await w.spin(1); %s });\n"
    for more, want in (("await w.halt();", "yes"), ("const { thing } = await elsewhere(); await thing.halt();", "partly"), ("", "partly")):
        with Joined({**half, "test/wheel.js": test % more}) as x:
            c.same(f"CROPS where every function is reached for certain, by its name, or not ({more})", said(x)["answer"], want)
            c.same(f"and step 2 of the framework ({more})", x.step(2)[0], {"yes": "done"}.get(want, want))
    got = said(lone)
    c.same("CROPS of a project with TypeScript alone", (got["answer"], "4 others are reached only by tests in TypeScript, which are read as text." in got["text"], "For `Barrel.roll` this is not certain" in got["text"]), ("partly", True, True))
    names = firmlists.known_tests(lone.index["tests"] + scripted.names(lone.index))
    c.same("an answer can name a test by its whole title", firmlists.judge(("ALREADY SAFE", "`takes what is there`", "The call takes what was stored.", ""), names, set(), set()), "")
    c.same("and not by a title no test has", bool(firmlists.judge(("ALREADY SAFE", "`takes what is not there`", "The call takes what was stored.", ""), names, set(), set())), True)


def _lists(c, mixed, lone):
    """tests_list.py: a part of their own, by file, and no id asked of them."""
    for x, first in ((mixed, "2 tests in Solidity: 2 unit. Together with the tests in other languages, 9 tests: 2 in Solidity, 7 in TypeScript"), (lone, "0 tests in Solidity. Together with the tests in other languages, 7 tests, all in TypeScript")):
        more, rows = scripted.read(x.project), tests_list.scan(x.project)
        text = tests_list.render(rows, "", more)
        c.same("the list counts every test", first in text, True)
        c.same("the list has them by file, with their titles", "### test/cellar.ts\n\n- Cellar > takes what is there\n" in text and "- Cellar > turns (skipped)" in text, True)
        c.same("no id is asked of them", tests_list.problems(rows), [])
        c.same("the list and the index see the same tests", [t["title"] for t in more["tests"]], [t["title"] for t in scripted.tests(x.index)])
    def run(script, *more):
        return subprocess.run([sys.executable, "-B", os.path.join(SKILL, "scripts", script), lone.root, *more], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, encoding="utf-8").stdout
    c.same("tests_list.py writes the list", run("tests_list.py").strip(), "wrote audit/TESTS-LIST.md: 7 tests, all in TypeScript (1 of them is written to be skipped)")
    c.same("the list is in step, for tests_list.py and for check_docs.py", (run("tests_list.py", "--check").startswith("audit/TESTS-LIST.md is in step"), "TESTS-LIST.md: run" in run("check_docs.py")), (True, False))
    c.same("step 3 is done once the list is there", plan.run(lone.index, lone.project)["ladder"][3]["state"], "done")
    _write(lone.root, {"test/cellar.ts": SPEC.replace("takes what is there", "takes all of it")})
    c.same("a new title puts it out of date", ("is in step" in run("tests_list.py", "--check"), "TESTS-LIST.md: run tests_list.py" in run("check_docs.py")), (False, True))
    _write(lone.root, {"test/cellar.ts": SPEC})
    out = {**scripted.EMPTY, "tests": scripted.tests(lone.index)[:1], "counts": {"TypeScript": 1}, "out": [{"path": "web/a.test.ts", "tests": 2, "why": "none"}]}
    c.same("a file that is left out stands in the list with the reason", "- web/a.test.ts: it loads no contract of the project and calls none (2 tests)" in tests_list.render([], "", out), True)


def _more_steps(c):
    """Numbers a tool makes up, tests on a copy of a live chain, and a run of forge where there is nothing for it to run."""
    import runner
    given = "".join(f"@given(amount=st.integers())\ndef test_any_{n}(amount):\n    cellar = accounts[0].deploy(project.Cellar)\n    cellar.store(amount)\n" for n in "abc")
    with Joined({"foundry.toml": "[profile.default]\nsrc = 'contracts'\n", "tests/test_any.py": "from ape import accounts, project\nfrom hypothesis import given, strategies as st\n" + given,
                 "ape-config.yaml": "name: cellar\nethereum:\n  mainnet-fork:\n    default_provider: foundry\n"}) as x:
        c.same("step 5 counts the tests whose numbers a tool makes up", x.step(5), ("done", "0 fuzz tests in Solidity; 3 in Python whose numbers a tool makes up"))
        c.same("step 10 says where a copy of a live chain is spoken of", x.step(10), ("optional", "ape-config.yaml:3 speaks of a copy of a live chain: read whether the tests run against it"))
        try:
            runner.Run(x.project).plan(x.index)
            said = "it did not refuse"
        except runner.Refused as e:
            said = str(e)
        c.same("a run of forge with no Solidity test", said, "There is no test in Solidity to run. Its other tests are run with the project's own command.")


def _website(c, mixed):
    """The review as a website is out of date when one of these tests changed, and its own scripts are no files of the project."""
    import website
    out = os.path.join(mixed.root, "forkproof")
    website.build(mixed.project, out, argparse.Namespace(publish_open=True, workflow=False, check=False))
    c.same("the scripts of the review's own website are not read", [p for p in scripted.listed(mixed.project) if p.startswith("forkproof/")], [])
    c.same("the website is in step", website.out_of_date(mixed.project, out, mixed.index), [])
    path = os.path.join(mixed.root, "test", "cellar.ts")
    with open(path, encoding="utf-8") as fh:
        was = fh.read()
    _write(mixed.root, {"test/cellar.ts": was + "// a line more\n"})
    for index in (mixed.index, None):
        c.same("a changed test makes the website out of date", ["test/cellar.ts" in line for line in website.out_of_date(mixed.project, out, index)], [True])
    _write(mixed.root, {"test/cellar.ts": was})


PAGES = r"""
const fs = require("fs"), vm = require("vm"), [, , web, data] = process.argv, given = JSON.parse(fs.readFileSync(data, "utf8"));
const code = ["charts.js", "long.js", "scripted.js"].map(n => fs.readFileSync(`${web}/${n}`, "utf8").replace(/^"use strict";$/m, "")).join("\n");
const helpers = `
let D = null; const use = d => { D = d; };
const esc = s => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"), F = id => D.index.functions[String(id)], enc = encodeURIComponent, icon = () => "";
const plural = (n, one, many) => n.toLocaleString("en-US") + " " + (n === 1 ? one : many || one + "s"), fnLink = id => "<a>" + esc(F(id).short) + "</a>", pageTests = (p, m) => { m.innerHTML = "all"; };
`;
const app = vm.createContext({ console });
vm.runInContext(helpers + code + "\nthis.app = { use, testsSaid, testsReaching, scriptedPane, scriptedNaming, scriptedPart, pageScripted, langParts };", app);
const A = app.app, said = h => h.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim(), out = {}, m = {};
for (const [name, d] of Object.entries(given)) {
  A.use(d);
  const by = Object.fromEntries(Object.values(d.index.functions).filter(f => f.where === "src" && f.contractKind !== "interface").map(f => [f.key, f]));
  A.pageScripted("test/cellar.ts", m);
  out[name] = { said: A.testsSaid(), take: A.testsReaching(by["Cellar.take(uint256)"]), turn: A.testsReaching(by["Barrel.turn(uint256)"]), pane: said(A.scriptedPane(by["Cellar.close(bool)"])),
    naming: said(A.scriptedNaming("TooMuch")), loose: said(A.scriptedNaming("Shut")), part: said(A.scriptedPart()), page: said(m.innerHTML), raw: /<img|<script/.test(m.innerHTML + A.scriptedPart() + A.scriptedPane(by["Cellar.take(uint256)"]) + A.scriptedNaming("TooMuch")) };
}
console.log(JSON.stringify(out));
"""


def _pages(c, mixed, alone):
    """What the pages of the app say of these tests, run by `node` without a page. A title is the project's own text: it never becomes a part of
    the page. An index of an older version has no such tests, and the pages then say what they said."""
    node = shutil.which("node")
    if not node:
        print("skip  the pages of the tests in other languages were not tried: node is not installed. The app does not need it")
        return
    odd = json.loads(json.dumps(mixed.index["scripted"]))
    for t in odd["tests"]:
        t["title"], t["under"], t["says"] = "<img src=x> " + t["title"], ["<script>1</script>"], "<img src=y>"
    odd["out"] = [{"path": "web/<img>.test.ts", "tests": 1, "why": "none", "reason": "it <script> loads no contract"}]
    old = {k: v for k, v in alone.index.items() if k != "scripted"}
    path = os.path.join(mixed.root, "pages.json")
    still = {**mixed.index["scripted"], "tests": [{**t, "skip": n % 2 == 0, "idle": n % 2 == 1} for n, t in enumerate(mixed.index["scripted"]["tests"])]}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"still": {"index": {**mixed.index, "scripted": still}}, "mixed": {"index": mixed.index}, "odd": {"index": {**mixed.index, "scripted": odd}}, "old": {"index": old}}, fh)
    p = subprocess.run([node, "-", os.path.join(SKILL, "app", "web"), path], input=PAGES, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, encoding="utf-8")
    try:
        got = json.loads(p.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        c.bad.append("scripted: app/web/scripted.js could not be tried without a page: " + next((l for l in p.stderr.splitlines() if "Error" in l), "no answer")[:300])
        return
    new, old = got["mixed"], got["old"]
    c.same("the page's sentence of a mixed project", new["said"], "9 tests: 2 in Solidity, 7 in TypeScript")
    c.same("the tests of a function are counted in every language, and a skipped one is not", (new["take"], new["turn"]), (3, 0))
    c.same("a test that does not run is counted for no function", (got["still"]["take"], got["still"]["pane"]), (1, ""))
    c.same("the pane of a function names the test, its place and what it expects", "Cellar &gt; only the keeper closes test/cellar.ts:16 line 16, expects it to be refused, and expects NotKeeper" in new["pane"], True)
    c.same("the pane of an error names the test", "Tests in TypeScript that name TooMuch 1 Cellar &gt; does not take more" in new["naming"], True)
    c.same("and a test that names it away from its call", "names Shut in another place" in new["loose"], True)
    c.same("the page of a file says what is skipped", "turns skipped" in new["page"] and "7 tests in TypeScript" in new["page"], True)
    c.same("a title of the project never becomes a part of the page", (got["odd"]["raw"], "&lt;img src=x&gt; takes what is there" in got["odd"]["page"], "web/&lt;img&gt;.test.ts : it &lt;script&gt; loads no contract" in got["odd"]["part"]), (False, True, True))
    c.same("an index of an older version", old, {"said": "2 tests", "take": 1, "turn": 0, "pane": "", "naming": "", "loose": "", "part": "", "page": "all", "raw": False})


def _watched(c, mixed):
    """A changed test file is part of what makes a kept reading out of date, and a reading that fails is said."""
    import serve
    state = serve.State(mixed.project)
    first = state.stamp()
    c.same("nothing changed", state.stamp(), first)
    alone = scripted.stamp(mixed.project)
    path = os.path.join(mixed.root, "test", "cellar.ts")
    with open(path, "a", encoding="utf-8") as fh:
        fh.write("// a line more\n")
    os.utime(path, (os.path.getmtime(path) + 5,) * 2)
    second = state.stamp()
    c.same("the app sees a changed test file", second != first, True)
    c.same("and so does the stamp of these files alone", scripted.stamp(mixed.project) != alone, True)
    alone = scripted.stamp(mixed.project)
    _write(mixed.root, {"test/new.py": "def test_x(): pass\n"})
    os.utime(os.path.join(mixed.root, "test", "new.py"), (1, 1))
    c.same("a new test file is seen, however old its date is", scripted.stamp(mixed.project) != alone, True)
    real, scripted.read = scripted.read, lambda *_: 1 / 0
    try:
        got = scripted.join(mixed.project, dict(mixed.index))["scripted"]
    finally:
        scripted.read = real
    c.same("a reading that fails is said and counts nothing", (got["tests"], got.get("failed", "").startswith("the tests in other languages could not be read: ZeroDivisionError")), ([], True))


def run(bad):
    before, c = len(bad), Check(bad)
    for part in (_hardhat, _ties, _shared, _typescript, _python, _files, _bounds, _joined, _more_steps):
        part(c)
    if len(bad) == before:
        print("ok    tests in JavaScript, TypeScript and Python: which function each calls and what it expects of it, on the right case and on its "
              "twin; such a test lifts a line of the plan to read and holds none")
