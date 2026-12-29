"""The part of `selftest.py` that tries the project's proofs: `app/server/proofs.py`, which finds and reads them,
`app/server/prover.py`, which reads what a tool printed, `scripts/proofs.py`, and the page (`app/web/proofs.js`).

Every rule is tried twice: on the case it is for, and on one that looks the same and would mislead a reader: a hole that is only
a word in a comment, a Verilog file called like a Rocq one, a run that ended well and checked nothing, a pin whose function changed
through a constant. No prover is started here. What a tool prints is written down below: for Halmos 0.3.3, Lean 4.35.0 and
the checker of solc 0.8.28 in the shape a real run printed, for hevm, Kontrol and TLC as the reader expects it, with no run behind it.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

from _common import SKILL
import compiler
import indexer
import proofs
import prover
import serve

SCRIPT = os.path.join(SKILL, "scripts", "proofs.py")
EMPTY = {"functions": {}, "contracts": {}, "tests": [], "decls": {}, "imports": {}, "files": {}}


def _put(root, rel, text):
    at = os.path.join(root, rel)
    os.makedirs(os.path.dirname(at), exist_ok=True)
    with open(at, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def _change(root, rel, old, new):
    at = os.path.join(root, rel)
    with open(at, encoding="utf-8") as fh:
        text = fh.read()
    assert old in text, (rel, old)
    _put(root, rel, text.replace(old, new, 1))


def run(bad):
    before = len(bad)

    def must(ok, what):
        if not ok:
            bad.append("the proofs: " + what)
    with tempfile.TemporaryDirectory(prefix="fp-proofs-") as tmp:
        def find(files, index=EMPTY):
            root = tempfile.mkdtemp(dir=tmp)
            for rel, text in files.items():
                _put(root, rel, text)
            return {L["id"]: L for L in proofs.find(compiler.Project(root), index)}
        _words(must)
        _solidity(find, must)
        _settings(find, must)
        _certora(find, must)
        _lean(find, must)
        _others(find, must)
        _where(tmp, must)
        _printed(must)
        _record(tmp, must)
    _page(must)
    if len(bad) == before:
        print("ok    the proofs: thirteen tools are found by what is written; a hole, a bound, a condition and a model tied to nothing are said; "
              "a result and a pin end with the change of what they rest on")


def names(L):
    return [s["name"] for s in L["statements"]] if L else []


def holes(L):
    return [(h["what"], h["in"]) for h in L["holes"]] if L else []


def st(L, name):
    return next((s for s in L["statements"] if s["name"] == name), {"holes": [], "assumes": [], "bounds": [], "about": [], "says": "", "over": []}) if L else {}


# ── text without comments and strings ────────────────────────────────────────────────────────────────────────────────
def _words(must):
    t = proofs.Text('a // "one\nb /* two */ "c // d" e\n', "sol")
    must("one" not in t.code and "two" not in t.code and "d" not in t.code.replace("b", "") and "e" in t.code, "a comment or a string is read as code")
    must(len(t.code) == len(t.raw) and t.line(t.raw.rindex("e")) == 2, "a place in the code lost its line")
    t = proofs.Text("/- a /- sorry -/ sorry -/ theorem x\n", "lean")
    must("sorry" not in t.code and "theorem x" in t.code, "a comment inside a comment ends the outer one")
    t = proofs.Text("def c := '\"'\n-- sorry\ntheorem y' : t := by simp\n", "lean")
    must("theorem y'" in t.code and "sorry" not in t.code, "a quote written as a character opens a string, or a name with a prime does")
    t = proofs.Text('(* it says "*)" here *) Lemma z\n', "coq")
    must("Lemma z" in t.code and "here" not in t.code, "a string inside a comment ends the comment")
    said = proofs.first_sentence("/// @notice Nobody is paid twice, e.g. by a\n///         second call. More words.\n/// @dev why")
    must(said == "Nobody is paid twice, e.g. by a second call.", f"the first sentence of a comment is read as {said!r}")


# ── Halmos, Kontrol, hevm ────────────────────────────────────────────────────────────────────────────────────────────
HALMOS = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
import {SymTest} from "halmos-cheatcodes/SymTest.sol";
contract PierSym is SymTest {
    function setUp() public { vm.assume(block.timestamp > 5); }

    /// @notice A fee above the cap is refused. Whoever asks.
    function check_fee(uint256 fee, address who) public {
        vm.assume(fee > 10);
        if (who == address(0)) return;
        uint256 small = bound(fee, 1, 9);
        // vm.assume(fee < 3);
        string memory s = "vm.assume(fee < 4)";
        if (fee == 7) { fee = 8; }
        assert(small < fee && bytes(s).length > 0);
    }

    /// @custom:halmos --loop 5 --array-lengths xs=3
    function check_sum(uint256[] calldata xs, bytes calldata more) external { assert(xs.length + more.length > 0); }

    // function check_old(uint256 a) public { assert(a > 0); }
    function check_inner(uint256 a) internal { assert(a > 0); }
    function test_check(uint256 a) public { check_inner(a); }
}
interface ILike { function check_far(uint256 a) external; }
"""


def _solidity(find, must):
    H = find({"foundry.toml": "[profile.default]\n", "src/A.sol": "contract A { function check_in(address a) public { } }\n", "test/Pier.t.sol": HALMOS}).get("halmos")
    must(names(H) == ["check_fee", "check_sum"], f"the checks of Halmos are read as {names(H)}: one in a comment, an internal one, one of an interface or a function of the app is no statement")
    s = st(H, "check_fee")
    must(s["says"] == "A fee above the cap is refused." and s["line"] == 8 and s["over"] == ["uint256 fee", "address who"], "a check loses its sentence, its line or its inputs")
    said = [a["text"] for a in s["assumes"]]
    must(len(said) == 3 and "`fee > 10`" in said[0] and "left out" in said[1] and "limits" in said[2], f"what a check supposes is read as {said}")
    must(any("block.timestamp" in a["text"] and a["in"] == "setUp" for a in H["assumes"]), "a condition of setUp is not said")
    must(st(H, "check_sum")["bounds"] == ["A loop is followed for at most 5 turns.", "An array holds 0, 1 or 2 entries, or what `xs=3` says.", "A text or a list of bytes is 0, 65 or 1024 bytes long."],
         f"the bounds of a check are read as {st(H, 'check_sum')['bounds']}")
    must(st(H, "check_fee")["bounds"] == ["A loop is followed for at most 2 turns."], "the bound of a check with no option is not the tool's own")
    H = find({"halmos.toml": "[global]\nloop = 4 # turns\n", "test/Pier.t.sol": HALMOS}).get("halmos")
    must(st(H, "check_fee")["bounds"] == ["A loop is followed for at most 4 turns."] and "5 turns" in st(H, "check_sum")["bounds"][0], "a bound of halmos.toml does not count, or counts above the option of one check")
    plain = "contract P {{ function {0}(uint256 a) public {{ assert(a > 0); }} }}\n"
    got = find({"test/P.t.sol": plain.format("check_a")})
    must(names(got.get("halmos")) == ["check_a"] and "looks for" in (got["halmos"].get("guess") or ""), "a check that nothing says who reads is not marked as a guess")
    got = find({"kontrol.toml": "", "test/P.t.sol": plain.format("check_a"), "test/H.t.sol": HALMOS})
    must(names(got.get("symbolic")) == ["check_a"] and names(got.get("halmos")) == ["check_fee", "check_sum"], "with two tools set up, a check that names none is given to one of them")
    got = find({"kontrol.toml": "[prove.default]\nbmc-depth = 7\nmatch-test = [\n  \"P.test_a\",\n]\n", "test/P.t.sol": plain.format("test_a") + plain.format("test_b").replace("contract P", "contract Q"), "test/R.t.sol": plain.format("prove_c")})
    must(names(got.get("kontrol")) == ["test_a", "prove_c"] and "7 turns" in st(got["kontrol"], "test_a")["bounds"][0], f"the tests Kontrol's settings name are read as {names(got.get('kontrol'))}")
    got = find({"test/R.t.sol": plain.format("prove_c") + plain.format("proven").replace("contract P", "contract Q")})
    must(list(got) == ["hevm"] and names(got["hevm"]) == ["prove_c"], "a check of hevm is not found, or another name is taken for one")
    got = find({"test/P.t.sol": plain.format("invariant_a"), "test/Q.t.sol": plain.format("testFuzz_b")})
    must(not got, "an invariant that forge runs with random calls, or a fuzz test, is called a proof")


# ── the SMTChecker ───────────────────────────────────────────────────────────────────────────────────────────────────
def _settings(find, must):
    src = "contract Till {\n    function pay(uint256 a) public pure {\n        assert(a >= 0);\n        // assert(a > 1);\n    }\n}\n"
    fn = {"id": 1, "where": "src", "file": "src/Till.sol", "line": 2, "endLine": 5, "contract": "Till", "name": "pay", "kind": "function", "key": "Till.pay(uint256)"}
    index = dict(EMPTY, functions={"1": fn})
    on = "[profile.default]\nsrc = 'src'\n[profile.formal.model_checker]\nengine = 'bmc'\ntargets = ['assert', 'overflow']\n"
    L = find({"foundry.toml": on, "src/Till.sol": src}, index).get("smtchecker")
    must(names(L) == ["assert 1 in pay"] and L["statements"][0]["line"] == 3 and L["statements"][0]["about"] == [1], f"the asserts Solidity's checker looks at are read as {names(L)}")
    must(any("not proved for every number of calls" in b for b in L["bounds"]), "the engine that only finds errors is not said to prove less")
    must(not find({"foundry.toml": on.replace("'bmc'", "'none'"), "src/Till.sol": src}, index), "a checker that is switched off counts as a proof")
    must(not find({"foundry.toml": "[profile.default]\n# [profile.default.model_checker]\n", "src/Till.sol": src}, index), "a checker in a comment of the settings counts as a proof")
    L = find({"foundry.toml": on.replace("'assert', ", ""), "src/Till.sol": src}, index).get("smtchecker")
    must(L and not L["statements"] and any("assert" in n for n in L["notes"]), "asserts are listed though the settings do not ask for them")
    L = find({"foundry.toml": on + "contracts = { 'src/Other.sol' = ['Other'] }\n", "src/Till.sol": src}, index).get("smtchecker")
    must(L and not L["statements"], "an assert of a contract the settings leave out is listed")
    hard = "module.exports = { solidity: { settings: { modelChecker: { engine: 'chc', targets: ['assert'] } } } };\n"
    must("smtchecker" in find({"hardhat.config.js": hard, "contracts/Till.sol": src}, dict(EMPTY, functions={"1": dict(fn, file="contracts/Till.sol")})), "the checker in the settings of Hardhat is not found")
    must(not find({"hardhat.config.js": "// " + hard, "contracts/Till.sol": src}, index), "the checker in a comment of Hardhat's settings is found")


# ── Certora, Act ─────────────────────────────────────────────────────────────────────────────────────────────────────
CONF = """{
    // the scene
    "files": ["certora/harness/TillHarness.sol", "https://example.invalid/a.sol"],
    "verify": "TillHarness:certora/specs/Till.spec",
    "loop_iter": "3",
    "optimistic_loop": true,
}
"""
SPEC = """import "base.spec";
using Coin as coin;

methods {
    function total() external returns (uint256) envfree;
    function _.price() external => NONDET;
    function Lib.half(uint256 a) internal returns (uint256) => ghostHalf(a);
}

/// @title A payment never passes the total. It may equal it.
rule payNeverPassesTotal(env e, uint256 a) {
    require a > 0;
    // require a > 5;
    pay@withrevert(e, a);
    assert !lastReverted => a <= total();
}

rule canPay(env e, uint256 a) {
    pay(e, a);
    satisfy true;
}

invariant solvent() total() >= 0
    { preserved { requireInvariant paidOnce(); } }

rule anyMethod(method f) { env e; calldataarg args; f(e, args); assert true; }
"""
BASE = """/* rule gone { assert true; } */
invariant paidOnce() true;
ghost uint256 g { axiom g < 9; }
use builtin rule sanity;
"""


def _certora(find, must):
    f = lambda i, name, **k: dict({"id": i, "where": "src", "file": "src/Till.sol", "contract": "Till", "name": name, "entry": True, "mutating": True, "implemented": True, "line": i, "endLine": i, "kind": "function", "key": f"Till.{name}()"}, **k)
    index = dict(EMPTY, functions={"1": f(1, "pay"), "2": f(2, "total", mutating=False), "3": f(3, "close")}, contracts={"Till": {"id": 9, "name": "Till", "where": "src", "functions": [1, 2, 3], "linear": [9], "file": "src/Till.sol"}})
    files = {"certora/confs/Till.conf": CONF, "certora/specs/Till.spec": SPEC, "certora/specs/base.spec": BASE, "certora/harness/TillHarness.sol": 'import "../../src/Till.sol";\ncontract TillHarness is Till { }\n',
             "packaging/till.spec": "Name: till\nVersion: 1\n%build\nmake\n%files\nrule x\n", "tools/app.spec": "a = Analysis(['app.py'])\n", "server/app.conf": "verify = on\n"}
    L = find(files, index).get("certora")
    must(set(names(L)) == {"payNeverPassesTotal", "canPay", "solvent", "anyMethod", "paidOnce", "sanity"}, f"the rules of Certora are read as {names(L)}: a package recipe or a commented rule is no specification")
    must(L["settings"] == ["certora/confs/Till.conf"], "a settings file of another program is taken for Certora's, or one with a comment and a last comma is not read")
    s = st(L, "payNeverPassesTotal")
    must(s.get("in") == "TillHarness" and s["says"] == "A payment never passes the total." and s["about"] == [1, 2], f"a rule is not tied to the functions it calls through a harness: {s.get('about')}")
    must(len(s["assumes"]) == 1 and "`a > 0`" in s["assumes"][0]["text"], "a condition of a rule is lost, or one in a comment counts")
    must(st(L, "paidOnce").get("in") == "TillHarness", "a rule of an imported file is not tied to the contract")
    must(st(L, "anyMethod").get("every") and not s.get("every") and L["scenes"]["TillHarness"] == [1, 3], "a rule over every function is not told from a rule about one")
    must("can happen" in st(L, "canPay").get("shows", "") and not s.get("shows"), "a rule that shows one case is read as one that holds always")
    must(any("paidOnce" in a["text"] and "proved too" in a["text"] for a in st(L, "solvent")["assumes"]), "an invariant that rests on another does not say so")
    said = " ".join(a["text"] for a in L["assumes"])
    must("price" in said and "may answer anything" in said and "half" in said and "replaced by" in said and "optimistic_loop" in said and "g < 9" in said, f"what the layer supposes is read as {said!r}")
    must("total" not in said, "a method that is only declared is called a supposition")
    must(any("3 turns" in b for b in L["bounds"]) and any("rule_sanity" in n for n in L["notes"]), "the loop bound or the missing question for empty rules is not said")
    must(find({"certora/specs/Till.spec": SPEC}, index)["certora"]["notes"][0].startswith("No settings file names"), "a specification that no settings file names is not marked")
    act = "constructor of Till\ninterface constructor()\n\nbehaviour pay of Till\ninterface pay(uint256 a)\n// behaviour old of Till\n"
    L = find({"till.act": act, "play.act": "Act one. Enter a king.\n"}, index).get("act")
    must(names(L) == ["constructor", "pay"] and st(L, "pay")["about"] == [1] and L["files"] == ["till.act"], "the specifications of Act are not read, or a play is")


# ── Lean ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
LEAN = """/-- The model. sorry -/
namespace Till
def pay (a b : Nat) : Nat := a * b / 100

-- theorem old : 1 = 2 := by sorry
/-- What is paid never passes what was asked. A second sentence. -/
@[simp] theorem pay_le (a b : Nat) (h : b ≤ 100) : pay a b ≤ a := by
  have s := "sorry"
  exact Nat.div_le_of_le_mul (by simp [h])

private lemma open_step : 1 < 2 := by
  sorry
theorem sorry_not_here : True := trivial
theorem quick : 3 < 4 := by native_decide
theorem quicker : 3 < 4 := by decide +native
end Till
axiom rate_ok : 0 < 1
theorem _root_.outside : True := trivial
"""


def _lean(find, must):
    got = find({"proofs/lakefile.toml": 'name = "till"\n', "proofs/Till.lean": LEAN, "proofs/.lake/packages/x/X.lean": "theorem x : True := trivial\n", "other/Two.lean": "theorem two : True := trivial\n"})
    must(sorted(got) == ["lean:other", "lean:proofs"], f"two Lean folders are read as {sorted(got)}: a package that was fetched is not the project's")
    L = got.get("lean:proofs")
    must(names(L) == ["Till.pay_le", "Till.open_step", "Till.sorry_not_here", "Till.quick", "Till.quicker", "outside"], f"the theorems of Lean are read as {names(L)}")
    must(st(L, "Till.pay_le")["says"] == "What is paid never passes what was asked." and L["speaks"] == "model", "a theorem loses its sentence, or a model is called the contract")
    must(holes(L) == [("sorry", "Till.open_step"), ("native_decide", "Till.quick"), ("native_decide", "Till.quicker"), ("axiom", "rate_ok")], f"the holes of Lean are read as {holes(L)}: one in a comment, a string or a name is none")
    must("(h : b ≤ 100)" in st(L, "Till.pay_le").get("text", ""), "the conditions of a theorem are not shown in its own words")
    must(st(L, "Till.open_step")["holes"] == ["sorry"] and not st(L, "Till.pay_le")["holes"], "a hole is put on another statement")
    must(not find({"tools/Defs.lean": "def a := 1\n"}), "a file of definitions alone is called a proof")


# ── the other provers ────────────────────────────────────────────────────────────────────────────────────────────────
COQ = """Require Import Arith.
(* Lemma old : False. Admitted. *)
(** A half is never more than the whole. *)
Lemma half_le : forall n, n / 2 <= n.
Proof. intros. apply Nat.div_le_upper_bound; auto. Qed.
Theorem left_open : 1 = 2.
Proof. admit. Admitted.
Axiom rate : nat.
Section S.
Hypothesis small : 1 < 2.
End S.
Module Type Shape. Parameter size : nat. End Shape.
"""
VERILOG = "// Lemma for the adder\nmodule adder(input a, output b);\n  assign b = a;\n  Lemma u1 (.a(a));\nendmodule\n"
THY = """theory Till imports Main begin
(* lemma old: "False" sorry *)
text \\<open>A lemma we could not finish: sorry\\<close>
lemma pay_le: "a div 2 \\<le> (a::nat)" by simp
theorem left_open: "P" sorry
axiomatization rate :: nat where rate_pos: "rate > 0"
end
"""
DFY = """// lemma Old() { assume false; }
/// The sum never goes down.
lemma SumGrows(a: nat, b: nat) ensures a + b >= a { }
lemma Stated(a: nat) ensures a in {a, 1}
lemma Pair(a: nat) ensures {a} == {a, a}
lemma {:axiom} Trusted(a: nat) ensures a > 0
method Pay(a: nat) returns (r: nat) requires a > 0 ensures r <= a { assume {:axiom} a < 9; r := a; }
method Quiet(a: nat) { }
lemma Next() ensures true { var s := "assume false"; }
"""
WHY3 = """module Till
  use int.Int
  (* goal old: false *)
  lemma pos: forall x:int. x >= 0 -> x + 1 > 0
  axiom rate: 1 < 2
  let pay (a: int) : int requires { a > 0 } ensures { result <= a } = assume { a < 9 }; a
  val far (a: int) : int ensures { result > a }
end
"""
KSPEC = """module TILL-SPEC
  imports EVM
  // claim [old]: <k> a => b </k>
  claim [pay.ok]: <kevm> #execute => #halt </kevm>
  claim [given]: <kevm> a => b </kevm> [trusted]
  rule A +Int 0 => A [simplification]
endmodule
"""
TLA = """---- MODULE Till ----
EXTENDS Naturals
CONSTANT Max
VARIABLE paid
\\* Invariant old
Init == paid = 0
Next == paid' = paid + 1
Spec == Init /\\ [][Next]_paid
\\* Never more than the limit.
Bounded == paid <= Max
====
"""


def _others(find, must):
    got = find({"coq/_CoqProject": "-R . Till\n", "coq/Till.v": COQ, "chip/adder.v": VERILOG})
    L = got.get("coq:coq")
    must(list(got) == ["coq:coq"] and names(L) == ["half_le", "left_open"], f"Rocq is read as {[(k, names(v)) for k, v in got.items()]}: a Verilog file is none")
    must([h[0] for h in holes(L)] == ["admit", "Admitted", "Axiom"] and any("small" in a["text"] for a in L["assumes"]) and st(L, "half_le")["says"] == "A half is never more than the whole.",
         f"the holes of Rocq are read as {holes(L)}, and a section's condition as {L and L['assumes']}")
    L = find({"thy/ROOT": "session Till = HOL + theories Till\n", "thy/Till.thy": THY, "notes/x.thy": "a list of words\n"}).get("isabelle:thy")
    must(names(L) == ["pay_le", "left_open"] and [h[0] for h in holes(L)] == ["sorry", "axiomatization"], f"Isabelle is read as {names(L)} with the holes {holes(L)}")
    L = find({"dfy/Till.dfy": DFY}).get("dafny:dfy")
    must(names(L) == ["SumGrows", "Stated", "Pair", "Trusted", "Pay", "Next"] and holes(L) == [("no body", "Stated"), ("no body", "Pair"), ("axiom", "Trusted"), ("assume", "Pay")],
         f"Dafny is read as {names(L)} with the holes {holes(L)}: a set in a promise is no body, and a word in a string no hole")
    must(st(L, "SumGrows")["says"] == "The sum never goes down.", "a lemma of Dafny loses its sentence")
    L = find({"why/till.mlw": WHY3}).get("why3:why")
    must(names(L) == ["pos", "pay"] and holes(L) == [("axiom", "rate"), ("assume", "pay")] and any("far" in a["text"] for a in L["assumes"]), f"Why3 is read as {names(L)} with the holes {holes(L)}")
    got = find({"k/till-spec.k": KSPEC, "k/lang.k": "module LANG\n  syntax A ::= \"a\"\n  rule a => b\nendmodule\n", "data/trace.k": "1 2 3\n"})
    L = got.get("k:k")
    must(list(got) == ["k:k"] and names(L) == ["pay.ok", "given"] and holes(L) == [("trusted", "given")] and L["speaks"] == "code" and any("simplification" in a["text"] or "+Int" in a["text"] for a in L["assumes"]),
         f"the claims of K are read as {names(L)} with the holes {holes(L)}")
    must(find({"k/s-spec.k": KSPEC.replace("imports EVM", "imports LANG").replace("kevm", "k")})["k:k"]["speaks"] == "model", "a claim about a small language of its own is said to speak of the contract")
    cfg = "SPECIFICATION Spec\nINVARIANT Bounded\nCONSTANT Max = 3\n"
    got = find({"tla/Till.tla": TLA, "tla/Till.cfg": cfg, "tla/Free.tla": TLA.replace("Till", "Free")})
    L = got.get("tla:tla")
    must(list(got) == ["tla:tla"] and names(L) == ["Bounded"] and st(L, "Bounded")["says"] == "Never more than the limit." and any("Max = 3" in b for b in L["bounds"]), f"TLA+ is read as {[(k, names(v)) for k, v in got.items()]}")
    must(names(find({"tla/Till.tla": TLA, "tla/Till.cfg": cfg.replace("INVARIANT", "\\* INVARIANT")}).get("tla:tla")) == [], "an invariant in a comment of the settings is listed")


# ── which files are looked at ────────────────────────────────────────────────────────────────────────────────────────
def _where(tmp, must):
    root = tempfile.mkdtemp(dir=tmp)
    lean = "theorem a : True := trivial\n"
    for rel in ("formal/A.lean", "lib/dep/B.lean", "node_modules/x/C.lean", "out/D.lean", "drafts/E.lean", ".hidden/F.lean"):
        _put(root, rel, lean)
    _put(root, ".gitignore", "drafts/\n")
    got = {L["id"] for L in proofs.find(compiler.Project(root), EMPTY)}
    must(got == {"lean:formal", "lean:drafts"}, f"outside git, the folders looked at are {sorted(got)}: a library is not the project's own work")
    who = ["-c", "user.name=Selftest", "-c", "user.email=selftest@example.invalid", "-c", "init.defaultBranch=main"]
    subprocess.run(["git", "-C", root, *who, "init", "-q"], check=True, capture_output=True, env=dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1"))
    got = {L["id"] for L in proofs.find(compiler.Project(root), EMPTY)}
    must(got == {"lean:formal"}, f"what git ignores is read as the project's: {sorted(got)}")
    _put(root, "formal/Big.lean", lean + "-- " + "x" * proofs.MOST_BYTES)
    f = proofs.Files(compiler.Project(root))
    must(f.raw("formal/Big.lean") == "" and f.large == ["formal/Big.lean"], "a file over the size limit is read, or left out with no word")


# ── what a tool printed ──────────────────────────────────────────────────────────────────────────────────────────────
def _printed(must):
    L = {"statements": [{"key": f"test/T.t.sol:T.{n}", "name": n, "file": "test/T.t.sol", "line": i} for i, n in enumerate(("check_a", "check_b", "check_c", "check_d", "check_e", "check_f", "check_g", "check_h", "check_i"))]}
    one = lambda name, code, paths, loops=0, models=None: {"name": name + "(uint256)", "exitcode": code, "num_models": len(models or []), "models": models, "num_paths": paths, "time": [0.1, 0.1, 0.0], "num_bounded_loops": loops}
    data = {"exitcode": 1, "test_results": {"test/T.t.sol:T": [
        one("check_a", 0, [11, 6, 0]), one("check_b", 2, [18, 2, 0]), one("check_c", 0, [4, 1, 0], 1), one("check_d", 1, [5, 1, 0], 0, [{"is_valid": True, "model": {"p_a_uint256_1": {"variable_name": "a", "value": 0}}}]),
        one("check_e", 0, [3, 0, 0]), one("check_f", 1, [5, 1, 0], 0, [{"is_valid": False, "model": {}}]), one("check_g", 0, [9, 2, 0]), one("check_i", 0, [9, 2, 1]), one("check_x", 0, [1, 1, 0])], "test/Other.t.sol:T": [one("check_h", 0, [1, 1, 0])]}}
    got = prover.halmos(data, L, "WARNING check_g(uint256): incomplete execution due to the specified limit: --width 2")
    is_ = lambda n: got.get(f"test/T.t.sol:T.{n}", {}).get("is")
    must([is_(n) for n in ("check_a", "check_b", "check_d")] == ["proved", "undecided", "refuted"], "a pass, a time-out or a counterexample of Halmos is read wrongly")
    must("a = 0" in got["test/T.t.sol:T.check_d"]["note"], "the values of a counterexample are not said")
    must(is_("check_c") == "proved" and got["test/T.t.sol:T.check_c"]["cut"] == 1 and "not for more" in got["test/T.t.sol:T.check_c"]["note"], "a loop that was cut leaves no word beside \"proved\"")
    must(is_("check_e") == "undecided" and is_("check_f") == "undecided" and is_("check_g") == "undecided" and is_("check_i") == "undecided", "a pass with no path that landed or with one that was not followed, a counterexample the tool doubts or a search that stopped at a limit is taken as an answer")
    must(is_("check_h") is None and len(got) == 8, "a result of another contract with the same name lands on a statement")
    must(prover.halmos({"exitcode": 0, "test_results": {"test/T.t.sol:T": []}}, L) == {} and prover.halmos([], L) == {}, "an empty answer of Halmos proves something")
    pair = {"statements": [{"key": "t:T.check_a", "name": "check_a"}, {"key": "t:T.check_a#2", "name": "check_a"}]}
    two = [one("check_a", 0, [2, 1, 0]), dict(one("check_a", 2, [2, 1, 0]), name="check_a(address)")]
    for order in (two, two[::-1]):
        must({v["is"] for v in prover.halmos({"test_results": {"t:T": order}}, pair).values()} == {"undecided"}, "of two checks with one name, the better answer stands for both")
    said = prover.named("[PASS] check_a(uint256) (paths: 3)\n[FAIL. Reason: x] check_b() (gas: 1)\nRunning check_c()\n[PASS] check_d(uint8)\n[FAIL] check_d(uint8)\n[TIMEOUT] check_e()", L)
    must({k.split(".")[-1]: v["is"] for k, v in said.items()} == {"check_a": "proved", "check_b": "refuted", "check_d": "refuted", "check_e": "undecided"}, f"the lines of a tool are read as {said}")

    msg = lambda sev, data, line=1: json.dumps({"severity": sev, "pos": {"line": line, "column": 0}, "data": data, "kind": "[anonymous]"})
    keys = {n: n for n in ("Till.a", "Till.b", "Till.c", "Till.d", "Till.e", "Till.f")}
    got = prover.lean("\n".join(["not json", msg("information", "'Till.a' depends on axioms: [propext, Classical.choice, Quot.sound]"), msg("information", "'Till.b' depends on axioms: [propext, sorryAx]"),
                                 msg("information", "'_private._unknown.0.Till.c' does not depend on any axioms"), msg("information", "'Till.d' depends on axioms: [rate_ok]"),
                                 msg("information", "'Till.e' depends on axioms: [propext, Till.e._native.native_decide.ax_1]"), msg("error", "Unknown constant `Till.f`", 9)]), keys)
    must([got[k]["is"] for k in keys] == ["proved", "hole", "proved", "hole", "hole", "undecided"], f"the axioms of Lean are read as {[got[k]['is'] for k in keys]}")
    must("left open" in got["Till.b"]["note"] and "compiled code" in got["Till.e"]["note"] and "nobody proved" in got["Till.d"]["note"] and "Unknown constant" in got["Till.f"]["note"], "what a statement of Lean rests on is not said")

    L = {"statements": [{"key": "a", "name": "assert 1 in f", "file": "src/A.sol", "line": 6}, {"key": "b", "name": "assert 1 in g", "file": "src/A.sol", "line": 9}]}
    broken = "Warning (6328): CHC: Assertion violation happens here.\nCounterexample:\na = 0\n --> src/A.sol:6:51:\n"
    safe = "Info (1391): CHC: {} verification condition(s) proved safe! Enable the model checker option \"show proved safe\" to see all of them.\n"
    must([prover.smtchecker(0, broken + safe.format(1), L)[k]["is"] for k in "ab"] == ["refuted", "proved"], "the line of a broken assert is not read")
    must([prover.smtchecker(0, broken + "Warning (5840): CHC: 1 verification condition(s) could not be proved.", L)[k]["is"] for k in "ab"] == ["refuted", "undecided"], "an assert the checker could not decide is called proved")
    must([prover.smtchecker(0, "Compiler run successful!", L)[k]["is"] for k in "ab"] == ["undecided"] * 2 and prover.smtchecker(0, safe.format(1), L)["a"]["is"] == "undecided", "a build that says nothing, or proves fewer conditions than there are asserts, proves them all")

    L = {"statements": [{"key": "a", "name": "Bounded", "kind": "invariant"}, {"key": "b", "name": "Calm", "kind": "invariant"}, {"key": "c", "name": "T", "kind": "theorem"}]}
    must([prover.tlc("Model checking completed. No error has been found.\n", L)[k]["is"] for k in "abc"] == ["proved", "proved", "undecided"], "a full walk of TLC is not read, or stands for a written proof")
    must([prover.tlc("Error: Invariant Bounded is violated.\n", L)[k]["is"] for k in "ab"] == ["refuted", "undecided"], "a walk that ended at an error proves the other invariants")


# ── pins, results, the gate, the script ──────────────────────────────────────────────────────────────────────────────
TILL = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

library Rate {
    /// @notice A part of an amount.
    function part(uint256 a, uint256 b) internal pure returns (uint256) { return a * b / 100; }
}

/// @title Till
contract Till {
    uint256 internal constant STEP = 2;
    uint256 public constant CAP = STEP * 10;
    uint256 public total;

    /// @notice Pay in. The fee is under the cap.
    function pay(uint256 a) external {
        require(a <= CAP, "cap");
        total += Rate.part(a, 50);
    }

    /// @notice Take everything out.
    function close() external { total = 0; }
}
"""
SUITE = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
import {Till} from "../src/Till.sol";
import {Help} from "./Help.sol";

/// @custom:halmos --loop 3
contract TillSym is Help {
    Till internal till;
    function setUp() public { till = new Till(); }
    /// @notice TS1: nobody pays above the cap.
    function check_TS1_cap(uint256 a) public { till.pay(a); assert(a <= till.CAP()); }
    /// @notice TS2: closing leaves nothing.
    function test_TS2_close() public { till.close(); assert(till.total() == 0); }
}
"""
MODEL = """namespace Till
def part (a b : Nat) : Nat := a * b / 100
/-- A part never passes the whole. -/
theorem part_le (a b : Nat) (h : b ≤ 100) : part a b ≤ a := Nat.div_le_of_le_mul (by rw [Nat.mul_comm]; exact Nat.mul_le_mul_right a h)
end Till
"""


class Shop:
    """One project with a symbolic test and a model, read again after each change."""

    def __init__(self, root):
        self.root = root
        for rel, text in {"foundry.toml": "[profile.default]\nsrc = 'src'\ntest = 'test'\n", "src/Till.sol": TILL, "test/TillSym.t.sol": SUITE, "test/Help.sol": "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.20;\ncontract Help { }\n",
                          "formal/lakefile.toml": 'name = "till"\n', "formal/Till.lean": MODEL, "formal/README.md": "What it supposes: nothing.\n", "test/fixtures/till.json": "[1, 2]\n", "README.md": "Till\n"}.items():
            _put(root, rel, text)
        self.read()

    def read(self):
        self.project = compiler.Project(self.root)
        self.index = indexer.build(self.project)
        self.P = proofs.run(self.index, self.project)
        self.out, self.todo = proofs.gate(self.project, self.index, self.P)
        return self

    def layer(self, lid):
        return next(L for L in self.P["layers"] if L["id"] == lid)

    def state(self, lid):
        return [s["state"] for s in self.layer(lid)["statements"]]

    def cli(self, *args):
        p = subprocess.run([sys.executable, "-B", SCRIPT, self.root, *args], capture_output=True, text=True, stdin=subprocess.DEVNULL, env=dict(os.environ, FORKPROOF_CACHE="off"))
        return p.returncode, p.stdout + p.stderr


def _record(tmp, must):
    s = Shop(os.path.join(tmp, "till"))
    must(s.index.get("ok") and s.index.get("testsOk"), f"the small project does not compile: {s.index.get('errors') or s.index.get('testErrors')}")
    if not s.index.get("ok"):
        return
    fid = {f["short"]: f["id"] for f in s.index["functions"].values() if f["where"] == "src"}
    must([L["id"] for L in s.P["layers"]] == ["halmos", "lean:formal"] and s.state("halmos") == ["written"], "a check nobody ran is not said to be written and never run")
    must(fid["Till.pay"] in s.layer("halmos")["statements"][0]["about"] and [0, 0] in s.P["by"].get(str(fid["Till.pay"]), []) and str(fid["Till.close"]) not in s.P["by"], "the functions a check calls are not named, or one it does not call is")
    must(s.layer("lean:formal")["ties"]["how"] == "none" and s.layer("lean:formal")["checks"][3][0] == "no" and s.layer("halmos")["checks"][3][0] == "yes", "a model that nothing ties to the contract does not say so")
    must(not s.out and not s.todo, f"proofs that nobody recorded anything about make the gate red: {s.out + s.todo}")
    must(proofs.step(s.P)[0] == "partly", "a project whose proofs never ran has done the step")

    # a pin: who compared, and what the function was that day
    code, said = s.cli("--pin", "lean:formal", "Till.pay")
    must(code != 0 and "--by" in said, "a pin is written without saying who compared the two")
    must(s.cli("--pin", "halmos", "Till.pay", "--by", "Ada")[0] != 0 and s.cli("--pin", "formal/Till.lean", "Till.gone", "--by", "Ada")[0] != 0, "a pin is written for a tool that reads the code, or to a function that is not there")
    s.cli("--pin", "formal/Till.lean", "Rate.part", "--by", "Ada")
    s.cli("--pin", "formal/Till.lean:Till.part_le", "Till.pay", "--by", "Ada")
    s.cli("--vectors", "lean:formal", "test/fixtures/till.json", "test_TS2_close", "--print", "printf '[1,  2]'")
    s.read()
    T = s.layer("lean:formal")["ties"]
    must([p["state"] for p in T["pins"]] == ["same", "same"] and T["how"] == "pins" and not s.out, f"two pins written now are read as {[p['state'] for p in T['pins']]}: {s.out}")
    must([v["state"] for v in T["vectors"]] == ["never"] and any("never compared" in x for x in s.todo), "a file of the model's answers that nobody compared passes for compared")
    must([0, 0] in s.P["by"].get(str(fid["Till.pay"]), []) and [1, 0] in s.P["by"].get(str(fid["Rate.part"]), []), "a pinned function does not show the statements about it")
    _change(s.root, "src/Till.sol", "/// @notice A part of an amount.", "/// @notice One part of an amount, rounded down.")
    must(not s.read().out, "a changed comment makes a pin out of date")

    # results: they end with the change of what they rest on
    code, said = s.cli("--record", "halmos", "--outcome", "proved", "--by", "Ada", "--at", "2026-01-02", "--link", "javascript:alert(1)")
    must(code != 0, "a link that is no web address is written down")
    s.cli("--record", "halmos", "--outcome", "proved", "--by", "Ada", "--at", "2026-01-02")
    s.cli("--record", "lean:formal", "--outcome", "proved", "--by", "Ada", "--at", "2026-01-02")
    s.read()
    must(s.state("halmos") == ["proved"] and s.state("lean:formal") == ["proved"] and s.layer("halmos")["runs"][0]["by"] == "Ada", "a recorded result is not read back, or does not say who wrote it")
    must(any("did not see this run" in x for x in proofs.lines(s.P)), "the report does not say that Forkproof did not see a run")
    must(any("3 turns" in x for x in proofs.lines(s.P) if "check_TS1_cap" in x), "the report says \"proved\" without the bound")
    _change(s.root, "test/Help.sol", "contract Help { }", "// a comment\ncontract Help { }")
    must(s.read().state("halmos") == ["proved"], "a changed comment ends a result")
    _change(s.root, "test/Help.sol", "contract Help { }", "contract Help { uint256 internal x; }")
    must(s.read().state("halmos") == ["stale"] and s.state("lean:formal") == ["proved"] and any("RUN AGAIN" in x and "check_TS1_cap" in x for x in s.todo), "a changed file that a check imports leaves its result standing, or ends the result of another tool")
    _change(s.root, "test/Help.sol", "{ uint256 internal x; }", "{ }")
    must(s.read().state("halmos") == ["proved"], "a file that is as it was does not count again")
    _change(s.root, "test/TillSym.t.sol", "--loop 3", "--loop 2")
    must(s.read().state("halmos") == ["stale"], "a changed option in a comment, which the tool reads, leaves a result standing")
    _change(s.root, "test/TillSym.t.sol", "--loop 2", "--loop 3")

    # the constant behind the pinned function, two names away
    _change(s.root, "src/Till.sol", "STEP = 2;", "STEP = 3;")
    s.read()
    must([p["to"] for p in s.layer("lean:formal")["ties"]["pins"] if p["state"] == "changed"] == ["Till.pay"] and any(x.startswith("OUT OF DATE") and "Till.pay" in x and "Ada" in x for x in s.out), "a constant behind a pinned function changed, and the pin says the same")
    must(s.state("lean:formal") == ["stale"] and s.layer("lean:formal")["statements"][0]["moved"] == ["Till.pay"], "a proof about a model that is older than the contract still counts")
    must(s.cli("--check")[0] == 1, "the check is green while a pin is out of date")
    must(proofs.step(s.P)[0] == "partly" and any("changed since a model" in x for x in proofs.step(s.P)[1]), "the step of the ladder is done while a pin is out of date")
    _change(s.root, "src/Till.sol", "STEP = 3;", "STEP = 2;")
    must(s.read().state("lean:formal") == ["proved"] and not s.out, "a function that is as it was when somebody compared it is still out of date")
    _change(s.root, "src/Till.sol", "return a * b / 100;", "return b * a / 100;")
    must(s.read().state("lean:formal") == ["stale"], "a pin of a whole file of the model says nothing about its statements")
    _change(s.root, "src/Till.sol", "return b * a / 100;", "return a * b / 100;")
    for cut, says in ((1, "A loop is followed for at most 3 turns."), (0, "No loop needed more than 3 turns.")):
        data = proofs.load(s.project)
        next(iter(data["runs"]["halmos"]["statements"].values()))["cut"] = cut
        proofs.save(s.project, data)
        must(s.read().layer("halmos")["statements"][0]["bounds"] == [says], "a run that cut a loop is said to have needed no more turns, or the other way round")

    # which document says what is supposed: one that speaks of it, never one that only stands there
    said = lambda: s.read().layer("lean:formal")["checks"][2]
    _put(s.root, "formal/README.md", "Build it with `lake build`. We trust you read this.\n")
    must(said()[0] == "open" and "stands beside it" in said()[2], "a document that only says how to build counts as the one that says what is supposed")
    _put(s.root, "formal/A-LIST.md", "`Till.pay` 1234\n")
    must(said()[0] == "open" and "stand beside it" in said()[2], "a list of names counts as the document that says what is supposed")
    _put(s.root, "formal/README.md", "The proofs assume that a price is under a thousand. Not proved: that the token pays.\n")
    must(said()[0] == "yes" and "`formal/README.md`" in said()[2] and "does not judge" in said()[2], "the document that says what is supposed is not the one that is named")
    os.remove(os.path.join(s.root, "formal/A-LIST.md"))
    _put(s.root, "formal/README.md", "")
    must(said()[0] == "open" and "No document" in said()[2], "an empty document counts as one that says what is supposed")
    _put(s.root, ".forkproof/config.json", json.dumps({"formal": {"assumptions": "formal/README.md"}}))
    must(said()[0] == "open", "an empty document that the settings name counts as one that says what is supposed")
    _put(s.root, "formal/README.md", "What it supposes: nothing.\n")
    must(said()[0] == "yes" and "settings name" in said()[2], "the document that the settings name is not taken")

    # the project's own ties: Forkproof asks for none of its own
    _put(s.root, ".forkproof/config.json", json.dumps({"formal": {"check": "bash check.sh", "assumptions": "formal/README.md", "pins": "formal/PINS.md"}}))
    _put(s.root, "formal/PINS.md", "The model follows `Till.close`, and Rate.part.\n")
    s.read()
    T = s.layer("lean:formal")["ties"]
    must(T["how"] == "project" and any(p["to"] == "Till.close" and p["state"] == "project" for p in T["pins"]) and [1, -1] in s.P["by"].get(str(fid["Till.close"]), []) and "bash check.sh" in s.layer("lean:formal")["checks"][3][2], "a project that holds its own pins is not believed, or its functions are not named")
    must(s.layer("lean:formal")["command"] == {"text": "bash check.sh", "from": "settings"} and s.layer("halmos")["command"]["from"] == "usual", "the project's own command is not taken, or is taken for a tool it does not speak of")
    marker = os.path.join(s.root, "ran.txt")
    _put(s.root, "check.sh", "echo ran > ran.txt\n")
    code, said = s.cli("--run", "lean:formal")
    must(code == 2 and "bash check.sh" in said and not os.path.exists(marker), "a command of the project's settings runs before anybody agreed")
    code, said = s.cli("--run", "--show")
    must(code == 0 and "bash check.sh" in said and not os.path.exists(marker), "--show runs something")
    fn = lambda i, file, name, types="", where="src": {"id": i, "where": where, "file": file, "name": name.split(".")[1], "short": name, "key": f"{name}({types})"}
    index = {"functions": {f["id"]: f for f in (fn(1, "src/a/Till.sol", "Till.pay"), fn(2, "src/a/Till.sol", "Till.add", "uint256"), fn(3, "src/a/Till.sol", "Till.add", "uint256,address"),
                                                fn(4, "src/b/Shop.sol", "Shop.pay"), fn(5, "src/b/Till.sol", "Old.pay"), fn(6, "test/Till.t.sol", "TillTest.test_pay", "", "test"))}}
    for text, want, open_ in (
            ("the model of `Shop.pay`, and Till.add(uint256, address)", [4, 3], []),
            ("Till.add is modelled", [], ["Till.add"]),                                    # two functions have that name
            ("| `src/a/Till.sol` | `pay` | `Model.pay` | `25552e95` |", [1], []),
            ("| src/b/Shop.sol | pay | 25552e95 |", [4], []),
            ("`./src/a/Till.sol`: `add(uint256)`", [2], []),
            ("| `Till.sol` | `pay` |", [], ["Till.sol: pay"]),                             # two files have that name
            ("| `src/a/Till.sol` | `src/b/Shop.sol` | `pay` |", [], []),                   # a line about two files
            ("We pay for `src/a/Till.sol` as it is, and add nothing.", [], []),            # words of a sentence
            ("`src/a/Till.sol`\n`pay`", [], []),
            ("| `src/a/Till.sol` | pay when asked |", [], []),
            ("`other/a/Till.sol` `pay`, and `Model.Till.pay`", [], []),
            ("`test/Till.t.sol` `test_pay`", [], [])):                                     # a test is no function a model is written from
        got, unclear = proofs.named_in(index, text)
        must(([f["id"] for f in got], unclear) == (want, open_), f"the functions a project's own pins name are read wrong: {text!r} gives {[f['key'] for f in got]}, {unclear}")
    must(proofs.settings(_Config({"formal": {"assumptions": "../secret.md", "pins": "/etc/hosts", "check": "a\nb", "commands": {"lean": 5}}})) == {"check": "", "assumptions": "", "pins": "", "commands": {}}, "a path that leaves the project, or a value of another shape, is taken from the settings")

    # a command of the project's own for the checks: what it does not name is not decided
    _put(s.root, ".forkproof/config.json", json.dumps({"formal": {"commands": {"halmos": "echo '[PASS] check_TS1_cap(uint256) (paths: 2)'"}}}))
    code, said = s.cli("--run", "halmos", "--yes")
    must(code == 0 and s.read().state("halmos") == ["proved"] and s.layer("halmos")["runs"][0].get("own"), f"a command of the project's own that names the check is not read: {said}")
    _put(s.root, ".forkproof/config.json", json.dumps({"formal": {"commands": {"halmos": "echo all is well"}}}))
    code, said = s.cli("--run", "halmos", "--yes")
    must(code == 1 and s.read().state("halmos") == ["undecided"], "a command that ends well and names no check proves it")
    _put(s.root, ".forkproof/config.json", json.dumps({"formal": {"commands": {"halmos": "echo '// more' >> src/Till.sol; echo ' uint256 constant Z = 1;' >> src/Till.sol; echo '[PASS] check_TS1_cap(uint256)'"}}}))
    code, said = s.cli("--run", "halmos", "--yes")
    must(code == 1 and "changed while it ran" in said and s.read().state("halmos") == ["undecided"], "a result of files that changed while the tool ran is recorded")
    _put(s.root, "src/Till.sol", TILL)
    os.remove(os.path.join(s.root, ".forkproof", "config.json"))

    # a hole: named between backticks in a document, or not
    _change(s.root, "formal/Till.lean", "end Till", "theorem next_one : 1 < 2 := by\n  sorry\nend Till")
    s.read()
    must("hole" in s.state("lean:formal") and any("NOT WRITTEN" in x and "next_one" in x for x in s.todo) and not any("next_one" in x for x in s.out), "an open proof that no document names passes")
    _put(s.root, "formal/README.md", "What it supposes: nothing. The step next_one is open.\n")
    must(any("NOT WRITTEN" in x for x in s.read().todo), "a hole counts as named by a sentence that does not write its name as a name")
    _put(s.root, "formal/README.md", "What it supposes: `next_one` is not proved yet.\n")
    must(not any("NOT WRITTEN" in x for x in s.read().todo) and "hole" in s.state("lean:formal"), "a hole that a document names is still asked for, or is no hole any more")

    s.cli("--record", "lean:formal", "--statement", "Till.next_one", "--outcome", "undecided", "--by", "Ada", "--at", "2026-01-03")
    was = {x["name"]: x.get("result", {}).get("run") for x in s.read().layer("lean:formal")["statements"]}
    must(was == {"Till.part_le": 1, "Till.next_one": 0} and [r["at"] for r in s.layer("lean:formal")["runs"]] == ["2026-01-03", "2026-01-02"], f"a run of one statement forgets what an earlier run said of the others: {was}")

    held = open(os.path.join(s.root, proofs.FILE), encoding="utf-8").read()
    proofs.save(s.project, proofs.load(s.project))
    must(open(os.path.join(s.root, proofs.FILE), encoding="utf-8").read() == held and '""' not in held, "reading the record and writing it again changes the file")

    # what is gone is said, and taken out only on request
    _change(s.root, "test/TillSym.t.sol", "check_TS1_cap", "check_TS1_limit")
    must(any("check_TS1_cap" in x and "not there any more" in x for x in s.read().out), "a proved check that was taken out leaves no word")
    s.cli("--forget")
    must(not any("check_TS1_cap" in x for x in s.read().out) and s.layer("lean:formal")["ties"]["pins"], "--forget keeps what is gone, or takes out what is not")

    # a file written by hand
    was = proofs.load(s.project)
    _put(s.root, proofs.FILE, json.dumps({"pins": [{"what": 5}, "x"], "vectors": {"a": 1}, "runs": {"halmos": {"runs": [{"command": "c", "tool": "t", "at": "yesterday", "outcome": "o"}], "statements": {"k": {"is": "proved", "rests": "x", "run": 0}}}, "lean": 7}}))
    must(proofs.load(s.project) == {"pins": [], "vectors": [], "runs": {"halmos": {"runs": [None], "statements": {}}}}, "a record with another shape is taken, or stops the reading")
    _put(s.root, proofs.FILE, "[")
    must(proofs.load(s.project)["pins"] == [] and s.read().P["layers"], "a broken record stops the reading")
    proofs.save(s.project, was)

    # a tool that sends the code away is never started; a project with no proof is never behind
    _put(s.root, "certora/Till.conf", '{"verify": "Till:certora/Till.spec"}')
    _put(s.root, "certora/Till.spec", "rule one { assert true; }\n")
    code, said = s.cli("--run", "certora")
    must(code == 2 and "certoraRun certora/Till.conf" in said and "--record" in said, "Certora is started, or the reader is not told how to record its answer")
    _put(s.root, "certora/TillHarness.sol", "contract TillHarness { uint256 a; }\n")
    s.cli("--record", "certora", "--outcome", "proved", "--by", "Ada")
    must(s.read().state("certora") == ["proved"], "a recorded answer of the service is not read back")
    _change(s.root, "certora/TillHarness.sol", "uint256 a;", "uint128 a;")
    must(s.read().state("certora") == ["stale"], "a changed harness leaves the answer of the service standing")
    for rel in ("certora", "formal", "test", ".forkproof"):
        shutil.rmtree(os.path.join(s.root, rel))
    s.read()
    must(s.P["layers"] == [] and not s.out and not s.todo and proofs.step(s.P)[0] == "optional" and s.cli("--check")[0] == 0, "a project with no proof is behind")
    must(any("no fault" in x for x in proofs.lines(s.P)), "the report blames a project with no proof")
    built = serve.build_all(s.project, s.index)
    must(built["proofs"]["layers"] == [] and [x["state"] for x in built["plan"]["ladder"] if x["n"] == 14] == ["optional"], "the review of a project with no proof has no such part, or its step 14 is not optional")


class _Config:
    def __init__(self, config):
        self.config = config


# ── the page ─────────────────────────────────────────────────────────────────────────────────────────────────────────
TRY = r"""
const fs = require("fs"), vm = require("vm"), web = process.argv[2];
const code = ["charts.js", "long.js", "proofs.js"].map(n => fs.readFileSync(`${web}/${n}`, "utf8").replace(/^"use strict";$/m, "")).join("\n");
const helpers = `
let D = { index: { functions: {}, files: {}, entryPoints: [] } };
const esc = s => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"), F = id => D.index.functions[String(id)], enc = encodeURIComponent, OKG = "ok";
const plural = (n, one, many) => n + " " + (n === 1 ? one : many || one + "s"), icon = () => "", st = (k, g, t) => "<st " + k + ">" + esc(t) + "</st>", seg = () => "", sectionTitle = (k, t) => "<h1>" + t + "</h1>";
const codeHref = (f, l) => "#/code/" + f + "/" + l, fnLink = (id, t) => "<a>" + esc(t || F(id).short) + "</a>", nameLink = () => null, ticked = s => esc(s), longDay = d => d, cmdLine = t => "<cmd>" + esc(t) + "</cmd>";
const laterPage = (m, k, t, part) => { m.innerHTML = "LATER " + part; };
`;
const app = vm.createContext({ console });
vm.runInContext(helpers + code + "\nthis.app = { D, pageProofs, proofsOf, proofCount };", app);
const A = app.app, bad = [], must = (ok, why) => { if (!ok) bad.push(why); }, draw = parts => { const m = { innerHTML: "", querySelectorAll: () => [] }; A.pageProofs(parts || ["proofs"], m); return m.innerHTML; };
must(draw() === "LATER proofs" && A.proofCount() === "" && A.proofsOf({ id: 1 }) === "", "a review made by an older version, which has no proofs, breaks a page");
const none = { layers: [], count: {}, by: {}, wrong: [], todo: [], large: [] };
A.D.proofs = none; must(/no proof, and nothing is wrong/.test(draw()) && /<cmd>/.test(draw()) && A.proofCount() === "", "a project with no proof is not told what to say to its AI");
const evil = '<img src=x onerror="alert(1)">', s = { key: "k", name: "check_a" + evil, kind: "check", file: "t/" + evil, line: 3, says: evil, text: evil, holes: [evil], assumes: [{ text: evil, file: evil, line: 1 }], bounds: ["A loop is followed for at most 3 turns." + evil], about: [1], in: evil, over: [evil], state: "proved", result: { note: evil, axioms: [evil], run: 0, fresh: true }, moved: [evil] };
const layer = { id: "lean:f", tool: "lean", name: "Lean" + evil, speaks: "model", how: evil, leaves: evil, folder: evil, settings: [evil], files: [evil], statements: [s], holes: [{ what: evil, why: evil, file: evil, line: 1, in: evil, named: "" }, { what: "x", why: "y", file: "z", line: 1, in: "", named: evil }], assumes: [{ text: evil, file: evil, line: 1 }], bounds: [evil], notes: [evil], command: { text: evil, from: "settings" },
  runs: [{ command: evil, tool: evil, at: evil, outcome: evil, by: evil, link: "javascript:alert(1)", own: true, n: 0 }], checks: [["yes", evil, evil], [evil, "a", "b"]], ties: { how: "pins", pins: [{ what: evil, to: evil, by: evil, at: evil, st: evil, state: "changed", fn: 1 }, { what: "a", to: evil, by: "", at: "", st: null, state: evil }, { what: "f", to: "Till.pay", by: "Ada", at: "2026-01-02", st: null, state: "changed", fn: 1 }], vectors: [{ file: evil, test: evil, print: evil, at: "", state: "differs", says: evil }], loose: [evil] } };
A.D.index.functions = { 1: { id: 1, short: "Till.pay" + evil, key: "k", mutating: true }, 2: { id: 2, short: "Till.close", key: "c", mutating: true } }; A.D.index.entryPoints = [1, 2];
A.D.proofs = { layers: [layer], count: { proved: 1, stale: 0 }, by: { 1: [[0, 0], [0, -1]] }, wrong: ["OUT OF DATE  " + evil], todo: [evil], large: [evil], over: true };
const html = draw() + draw(["proofs", "0", "0"].slice(0, 2)) + A.proofsOf(A.D.index.functions[1]) + A.proofCount();
must(!/<img/.test(html) && !/onerror="/.test(html), "text of a project is drawn as part of the page");
must(!/href="javascript/.test(html), "a link that is no web address can be clicked");
must(!/undefined|\[object|NaN/.test(html), "the page shows a value that is not there");
const row = html.slice(html.indexOf("proof-0-0"), html.indexOf("What no statement"));
must(row.indexOf("at most 3 turns") > 0 && row.indexOf("at most 3 turns") < row.indexOf("check_a"), "the bound of a statement does not stand beside what the run said");
must(/Till.close/.test(html.slice(html.indexOf("What no statement"))) && /1 of the 2 functions/.test(html), "the functions no statement speaks of are not named");
must(/did not see the run/.test(html), "a run somebody wrote down is shown as one Forkproof saw");
must(/has to be read again/.test(A.proofsOf(A.D.index.functions[1])) && A.proofsOf(A.D.index.functions[2]) === "", "a function whose model is out of date does not say so on its own page");
layer.runs[0].link = "https://example.invalid/r"; must(/href="https:\/\/example.invalid\/r"/.test(draw()), "the address of a report is not shown");
console.log(JSON.stringify(bad));
"""


def _page(must):
    node = shutil.which("node")
    if not node:
        print("skip  the page Proofs was not tried: node is not installed. The app does not need it")
        return
    p = subprocess.run([node, "-", os.path.join(SKILL, "app", "web")], input=TRY, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, encoding="utf-8")
    try:
        found = json.loads(p.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        must(False, "app/web/proofs.js could not be tried without a page: " + next((x for x in p.stderr.splitlines() if "Error" in x), "no answer")[:300])
        return
    for x in found:
        must(False, x)
