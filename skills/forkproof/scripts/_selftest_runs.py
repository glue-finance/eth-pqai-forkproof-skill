"""The part of `selftest.py` that tries what is read from a run of the tests: whose error came back, whose event was
logged, what a failed, a skipped, a mocked or a fuzz test shows, which calls no source line shows, when a kept result is
out of date, and when a run refuses to start.

It needs no forge. The small project of app/selftest/seen was run once, and what forge printed is kept beside it in
recorded.json, cut down to what the reader looks at. Every rule is tried on two tests: one that shows a line of the plan,
and one that looks the same and shows nothing.

  python3 _selftest_runs.py --record      run that project again with forge, in a temporary folder, and write recorded.json
"""
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from _common import SKILL
import compiler
import indexer
import plan
import runner
import seen
import serve

ROOT = os.path.join(SKILL, "app", "selftest", "seen")
RECORD = os.path.join(ROOT, "recorded.json")


# ── the recording ────────────────────────────────────────────────────────────────────────────────────────────────────
def record():
    """Run the fixture with forge and keep what the reader looks at. A contract's code is cut to its first bytes and a hash
    of the rest, the same way in the build and in the traces, unless it has holes that are filled when it is created."""
    with tempfile.TemporaryDirectory(prefix="forkproof-selftest-") as tmp:
        at = os.path.join(tmp, "seen")
        shutil.copytree(ROOT, at, ignore=shutil.ignore_patterns("recorded.json", "out", "cache"))
        got = subprocess.run(["forge", "test", "--json", "-vvvv", "--allow-failure"], cwd=at, env=dict(runner.settings(), FOUNDRY_FUZZ_SEED=runner.SEED), capture_output=True, text=True)
        project = compiler.Project(at)
        arts, cuts = [], []
        for file, name, art in seen.built(project):
            row = {"methodIdentifiers": art.get("methodIdentifiers") or {}}
            for part in ("bytecode", "deployedBytecode"):
                p = art.get(part) or {}
                row[part] = {k: p[k] for k in ("object", "linkReferences", "immutableReferences") if p.get(k)}
                code = row[part].get("object", "")
                if len(code) > 400 and not row[part].get("immutableReferences") and not row[part].get("linkReferences"):
                    short = code[:seen.Code.HEAD] + hashlib.sha256(code.encode()).hexdigest()
                    cuts.append((code, short))
                    row[part]["object"] = short
            arts.append([file, name, row])
        cuts.sort(key=lambda c: -len(c[0]))

        def cut(data):
            for code, short in cuts:
                if data.startswith(code):
                    return short + data[len(code):]
            return data

        results = {}
        for suite, sig, r in seen.results(got.stdout):
            traces = []
            for phase, t in r["traces"]:
                arena = []
                for n in t["arena"]:
                    x = n["trace"]
                    kept = {k: x[k] for k in ("success", "address", "kind")}
                    kept["data"] = cut(x["data"])
                    kept["output"] = "0x" if x["kind"].startswith("CREATE") else x["output"]
                    logs = [{"address": l["address"], "raw_log": {"topics": l["raw_log"]["topics"][:1]}} for l in n["logs"]]
                    arena.append({"parent": n["parent"], "children": n["children"], "idx": n["idx"], "trace": kept, "logs": logs, "ordering": n["ordering"]})
                traces.append([phase, {"arena": arena}])
            kind = {k: {"runs": v["runs"]} if isinstance(v, dict) and "runs" in v else {} for k, v in r["kind"].items()}
            row = {"status": r["status"], "kind": kind, "traces": traces}
            if r.get("invariant_predicate_results"):
                row["invariant_predicate_results"] = r["invariant_predicate_results"]
            results.setdefault(suite, {"test_results": {}})["test_results"][sig] = row
    forge = re.search(r"\d+\.\d+\.\d+", subprocess.run(["forge", "--version"], capture_output=True, text=True).stdout)
    with open(RECORD, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"about": "What `forge test --json -vvvv` printed for this small project, cut down by scripts/_selftest_runs.py --record",
                             "forge": forge.group(0) if forge else "", "artifacts": arts, "results": results}, separators=(",", ":")).replace('"test/', '\n"test/') + "\n")
    print(f"wrote {RECORD}: {os.path.getsize(RECORD)} bytes, {sum(len(c['test_results']) for c in results.values())} results")


# ── the fixture, as a project with a kept run ────────────────────────────────────────────────────────────────────────
class Ran:
    def __init__(self, at):
        with open(RECORD, encoding="utf-8") as fh:
            rec = json.load(fh)
        self.project = compiler.Project(at)
        self.plain = indexer.build(self.project)                # before any run is kept
        if not self.plain.get("ok") or not self.plain.get("testsOk"):
            return
        self.bare = copy.deepcopy(self.plain)
        reader, rests, self.data = seen.Reader(self.plain, seen.Code(self.project, self.plain, rec["artifacts"])), seen.Rests(self.project, self.plain), {"contracts": {}, "forge": rec["forge"], "at": "a day"}
        for suite, sig, result in seen.results("warning: a line forge prints first\n" + json.dumps(rec["results"])):
            c = self.data["contracts"].setdefault(suite, {"hash": rests.of(suite.rsplit(":", 1)[0]), "tests": {}, "edges": []})
            rows, edges = reader.rows(sig, result, tuple(suite.rsplit(":", 1)))
            c["tests"].update(rows)
            c["edges"] += [e + [sig.partition("(")[0]] for e in edges]
        for c in self.data["contracts"].values():
            c["edges"] = seen.hashed(self.plain, c["edges"])
        seen.save(self.project, self.data)
        self.edges = seen.save_edges(self.project, self.plain, self.data)
        self.index = indexer.build(self.project)
        self.untested = []
        self.before, self.after = self.planned(self.bare), self.planned(self.index)
        self.by = {f["short"]: f for f in self.index["functions"].values() if f["where"] == "src"}

    @staticmethod
    def _lines(P):
        return {e["short"]: e for e in P["entries"]}

    def planned(self, index):
        data = serve.build_all(self.project, index)
        self.untested.append(next(q["text"] for p in data["crops"]["properties"] for q in p["questions"] if q["id"] == "S-TESTS"))
        return data["plan"]

    def test(self, i):
        return self.index["functions"][str(i)]["name"].split("_")[1] if i is not None else ""

    def line(self, short, kind, word=""):
        """[(state, who says so, the test it names, its note)] of the plan's lines of one kind that hold a word."""
        return [(i["state"], i["by"], self.test(i.get("test")), i.get("note", "")) for i in self._lines(self.after)[short]["items"] if i["kind"] == kind and word in i["text"]]

    def calls(self, test):
        return next(t for c in self.data["contracts"].values() for n, t in c["tests"].items() if f"_{test}_" in n)


def run(bad):
    was = os.environ.get("FORKPROOF_CACHE")
    os.environ["FORKPROOF_CACHE"] = "off"
    before = len(bad)

    def want(what, got, must):
        if got != must:
            bad.append(f"the runs of the tests, {what}: {got!r}, and it must be {must!r}")

    try:
        with tempfile.TemporaryDirectory(prefix="forkproof-selftest-") as tmp:
            at = os.path.join(tmp, "seen")
            shutil.copytree(ROOT, at, ignore=shutil.ignore_patterns("recorded.json", "out", "cache", ".forkproof"))
            r = Ran(at)
            if not r.plain.get("ok") or not r.plain.get("testsOk"):
                bad.append("the fixture of the runs does not compile: " + str(r.plain.get("errors") or r.plain.get("testErrors"))[:300])
                return
            errors(r, want)
            events(r, want)
            landings(r, want)
            others(r, want)
            edges(r, want)
            never_worse(r, want)
            out_of_date(r, want)
            starting(r, want)
    finally:
        os.environ.pop("FORKPROOF_CACHE", None)
        if was is not None:
            os.environ["FORKPROOF_CACHE"] = was
    if len(bad) == before:
        print("ok    what the tests really ran: whose error and whose event, what shows nothing, calls no source line shows, results out of date, when a run refuses")


HELD = lambda test: [("held", "run", test, "")]


def errors(r, want):
    want("an error the function raised itself, expected from this call", r.line("Till.take", "refuses", "TooMuch"), HELD("RF1"))
    # RF2 gets `NotYours` from `take`, raised by the gate. RF4 gets it from `take` itself and expects it there
    want("RF2, the same error raised by another contract", [(c["by"], c["asked"]) for c in r.calls("RF2")["calls"] if "err" in c], [("other", "named")])
    want("an error the function raised itself, beside a test that gets it from another contract", r.line("Till.take", "refuses", "NotYours"), HELD("RF4"))
    want("an error read off the answer with no `expectRevert`", r.line("Till.close", "refuses", "NotYours"), HELD("RF5"))
    want("RF4, an error of `close` in a test that expects that error of `take`",
         seen_of(r, "Till.close")["errs"][_sel(r, "NotYours")].get("loose", {}).get("n"), 1)
    # `put` is refused in the calls of a helper alone, and RF3 expects the error from another contract: no run holds the line
    want("an error only a helper contract of the tests got", [x[1:] for x in r.line("Till.put", "refuses", "Closed")], [("source", "HP1", "helper")])
    want("RF3, an `expectRevert` that caught another contract's call", sorted((c["f"], c.get("err", "")) for c in r.calls("RF3")["calls"]),
         [("Annex.put(uint256)", _sel(r, "Closed")), ("Till.put(uint256)", "")])


def _sel(r, name):
    return next(d["sel"] for d in r.index["decls"].values() if d["name"] == name and d.get("sel"))


def seen_of(r, short):
    return r.index["seen"]["fns"][str(r.by[short]["id"])]


def events(r, want):
    want("an event the function logged in this call", r.line("Till.put", "emits", "Put"), HELD("LG1"))
    want("an event expected of the second call", r.line("Till.pause", "emits", "Shut"), HELD("LG2"))
    want("the same event, logged by the call before it", [x[1:] for x in r.line("Till.close", "emits", "Shut")], [("source", "LG2", "loose")])
    want("an event no test asks for", [x[1:] for x in r.line("Till.take", "emits", "Taken")], [("source", "LG3", "loose")])


def landings(r, want):
    want("a `receive` reached by a plain transfer", r.line("Till.receive", "lands"), HELD("RN1"))
    want("the same, in the list of the tests that reach it", [r.test(t) for t in r.by["Till.receive"]["tests"]], ["RN1"])
    want("before the run, no test is found to reach the `receive`", [e["tests"] for e in r.before["entries"] if e["short"] == "Till.receive"], [0])
    want("the CROPS answer names the `receive` as reached by no test, before the run and after it", ["Till.receive" in t for t in r.untested], [True, False])
    want("a call through a proxy lands in the code behind it", [c["f"] for c in r.calls("RN4")["calls"]], ["Till.bar(address)", "Till.barred(address)"][:1])
    want("a call of code put at another address", [c["f"] for c in r.calls("RN5")["calls"]], ["Relay.pass(bytes)"])
    want("a mocked call runs nothing", [c for c in r.calls("RN3")["calls"] if "collect" in c["f"]] + [k for k in r.calls("RN3")["ran"] if "collect" in k], [])
    want("two contracts with the same code stay unnamed", r.calls("RN6")["calls"], [])
    want("a test that failed", (r.calls("RD1")["is"], r.calls("RD1").get("calls"), r.calls("RD1").get("ran")), ("fail", None, None))
    want("a test that was skipped", (r.calls("RN2")["is"], r.calls("RN2").get("calls")), ("skip", None))
    want("the failed test in none of the lists", ["RD1" in [r.test(t) for t in f.get("testsSeen", [])] for f in r.by.values()].count(True), 0)
    want("a call in `setUp` holds nothing", "Till.put(uint256)" in [c["f"] for c in r.calls("RN1")["calls"]] + r.calls("RN1")["ran"], False)


def others(r, want):
    # one case of sixteen, and one sequence of two: said, and not more
    fuzz = r.calls("RN12")
    want("a fuzz test", (fuzz["kind"], fuzz["runs"], [c["f"] for c in fuzz["calls"]]), ("fuzz", 16, ["Till.put(uint256)"]))
    camp, second = r.calls("CP1"), r.calls("CP2")
    want("a campaign's calls are its handler's", (camp["kind"], [c["f"] for c in camp["calls"]], camp["ran"]), ("invariant", [], ["Till.put(uint256)"]))
    want("the second invariant of one campaign", (second["is"], second["with"].partition("(")[0]), ("pass", "invariant_CP1_nothingIsLost"))
    want("two calls in one transaction", r.line("Till.once", "frames"), HELD("RN9"))
    want("two calls in two transactions (AP1), and a second one that is refused (RN10)", [x[:2] for x in r.line("Till.single", "frames")], [("read", "source")])
    want("a second call made inside the first", [x[:2] for x in r.line("Till.ask", "frames")], [("read", "source")])
    want("a tolerated call that failed", r.line("Till.mark", "tolerated", "fails"), HELD("RN11"))
    want("one of two tolerated calls failed", [x[:2] for x in r.line("Till.tell", "tolerated", "fails")], [("read", "source")])


def edges(r, want):
    got = {(e["fromRef"], e["toRef"]): e for e in r.index["runtime"]}
    want("the calls no source line shows", sorted(got), [("IPost.send(uint256)", "Till.onPaid(uint256)"), ("Relay.pass(bytes)", "Till.bar(address)")])
    want("their origin and the tests that made them", sorted((e["origin"], e["test"].split("_")[1], e["ok"]) for e in got.values()), [("run", "RN5", True), ("run", "RN7", True)])
    want("who calls `bar`, with the test that showed it", [(r.index["functions"][str(c["from"])]["short"], c["seen"].split("_")[1]) for c in r.by["Till.bar"]["calledBy"] if "seen" in c], [("Relay.pass", "RN5")])
    # RN8: the gate, which is a contract of the tests, calls `onPaid` back as well. A hostile token does that on purpose, and it is no call of the app
    want("a call back by a contract of the tests", [k for k in got if "IGate" in k[0]], [])
    path = os.path.join(r.project.root, ".forkproof", "runtime-edges.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"edges": [{"from": "Relay.pass", "to": "Till.bar", "why": "written by hand"}]}, fh)
    with open(path, encoding="utf-8") as fh:
        hand = fh.read()
    seen.save_edges(r.project, r.plain, r.data)
    again = indexer.build(r.project)
    bar = next(f for f in again["functions"].values() if f["short"] == "Relay.pass")
    want("the same call written by hand stands once, as it was written", [("seen" in c, c.get("why")) for c in bar["calls"] if again["functions"].get(str(c["to"]), {}).get("short") == "Till.bar"], [(False, "written by hand")])
    with open(path, encoding="utf-8") as fh:
        want("the file written by hand", fh.read(), hand)
    os.remove(path)


def never_worse(r, want):
    order, worse = {"owed": 0, "read": 1, "held": 2}, []
    for a, b in zip(r.before["entries"], r.after["entries"]):
        worse += [(a["short"], x["text"][:60]) for x, y in zip(a["items"], b["items"]) if order[y["state"]] < order[x["state"]] or x["kind"] != y["kind"]]
        want(f"the lines of {a['short']}", len(b["items"]), len(a["items"]))
    want("lines that a run made worse", worse, [])
    want("a run holds more than the source showed", r.after["summary"]["held"] > r.before["summary"]["held"] and r.after["run"]["held"] > 0 and "held" not in r.before["run"].get("was", {}), True)


def out_of_date(r, want):
    """The hash of a test contract follows the files it rests on, and an old result shows nothing."""
    def change(name, more):
        with open(os.path.join(r.project.root, name), "a", encoding="utf-8") as fh:
            fh.write(more)

    def states():
        index = copy.deepcopy(r.bare)
        seen.join(r.project, index)
        return index, index["seen"]["contracts"], index["seen"]["oldNames"]

    all_ = len(seen.suites(r.plain))
    want("every result is of today", states()[1], {"all": all_, "current": all_, "old": 0, "never": 0})
    change("test/Refused.t.sol", "// a line\n")
    index, count, names = states()
    want("a changed test file", (count["current"], names), (all_ - 2, ["test/Refused.t.sol:HelperTest", "test/Refused.t.sol:RefusedTest"]))
    P = {e["short"]: e for e in plan.run(index, r.project)["entries"]}
    want("an old result holds no line", [i["by"] for i in P["Till.take"]["items"] if "TooMuch" in i["text"]], ["source"])
    todo = sorted(runner.Run(r.project).plan(r.plain)[1])
    want("only its contracts run again", todo, names)
    want("a contract with a new test file is asked for by name", runner.Run(r.project).plan(r.plain, only=["RanTest"])[1], [])
    change("src/Till.sol", "// a line\n")
    want("a changed contract of the project", states()[1]["old"], all_)
    broken = seen.load(r.project)
    want("a file of another reader", (bool(broken["contracts"]), broken.get("older")), (True, None))
    with open(os.path.join(r.project.root, seen.FILE), "w", encoding="utf-8") as fh:
        fh.write('{"reader": 0, "contracts": {"x": {}}}')
    want("a kept file from before this reader", (states()[1]["current"], states()[0]["seen"]["older"]), (0, True))


def starting(r, want):
    """When a run refuses, what it hands forge, and how it cuts the work."""
    root, here = r.project.root, {1: r.project.root, 2: os.path.join(r.project.root, "test"), 3: os.path.dirname(r.project.root), 4: None}
    busy = lambda pid, line: bool(runner.at_work(root, [(pid, line.split())], here.get))
    want("another forge in the folder", (busy(1, "forge test"), busy(2, "/x/forge build"), busy(3, "forge test --root seen"), busy(3, "forge test --root=seen")), (True, True, True, True))
    want("a forge in another folder, and one that builds nothing", (busy(3, "forge test"), busy(3, "forge build --root other"), busy(1, "forge remappings"), busy(1, "forge --version")), (False, False, False, False))
    want("a forge whose folder cannot be read", runner.at_work(root, [(os.getpid(), ["forge", "test"])], lambda pid: None)[:19], "A forge is running ")
    one, two = runner.Lock(r.project), runner.Lock(r.project)
    one.take()
    try:
        two.take()
        want("a second run while one holds the lock", "it started", "it is refused")
    except runner.Refused as e:
        want("a second run while one holds the lock", str(os.getpid()) in str(e), True)
    one.leave()
    two.take()
    two.leave()
    tame = runner.tame('[profile.default]\nffi = true\nfs_permissions = [{ access = "read-write", path = "./" }, { access = "read", path = "out" }, {access = true, path = "x"}]\n')
    want("a configuration that lets a test call programs and write files", re.findall(r"ffi = \w+|access = \S+", tame), ["ffi = false", 'access = "read",', 'access = "read",', 'access = "read",'])
    want("what such a configuration allows", (len(runner.risky({"ffi": True, "fs_permissions": [{"access": True}]})), runner.risky({"ffi": False, "fs_permissions": [{"access": "read"}]})), (2, []))
    env = runner.settings({"FOUNDRY_FFI": "true", "FOUNDRY_PROFILE": "deep", "FOUNDRY_ETH_RPC_URL": "x", "HOME": "h"})
    want("the shell's settings for forge", ("FOUNDRY_FFI" in env, "FOUNDRY_PROFILE" in env, env.get("FOUNDRY_ETH_RPC_URL"), env["HOME"], env["FORGE_SNAPSHOT_EMIT"]), (False, False, "x", "h", "false"))
    names = {"t/A.t.sol:A": ["test_1"] * 3, "t/B.t.sol:B": ["test_2"] * 3, "u/B.t.sol:B": ["test_3"] * 3, "t/C.t.sol:C": ["invariant_1", "invariant_2"] + [f"test_{i}" for i in range(9)]}
    parts = runner.parts_of(list(names), names, 5)
    want("the parts of a run", [(p["contracts"], p["tests"]) for p in parts],
         [(["t/A.t.sol:A"], 3), (["t/B.t.sol:B", "u/B.t.sol:B"], 6), (["t/C.t.sol:C"], 2), (["t/C.t.sol:C"], 5), (["t/C.t.sol:C"], 4)])
    want("the invariants of one contract run together", parts[2]["args"][-1], r"^(invariant_1|invariant_2)(\(|$)")


if __name__ == "__main__":
    if "--record" in sys.argv:
        record()
    else:
        found = []
        run(found)
        print("\n".join("FAIL  " + b for b in found) or "the runs of the tests: passed")
        sys.exit(1 if found else 0)
