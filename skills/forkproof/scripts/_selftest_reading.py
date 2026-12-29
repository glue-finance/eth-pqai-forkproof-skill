"""The part of `selftest.py` that tries how a project is read when it does not stand still: an error in a file, a file that
changes during a reading, a reading that is stopped, an app that ends, the same files read twice.

Every project here is a small one made in a temporary folder, and what is kept goes to a temporary folder too. No whole build
of a large project is needed to see whether one is started: the door that starts it is counted.
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from _common import SKILL
import compiler
import indexer
import kept
import reading
import serve

HEAD = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.20;\n"
TILL = HEAD + "contract Till {\n    uint256 public kept;\n\n    function put(uint256 x) external { kept += x; }\n}\n"
TEST = HEAD + 'import {Till} from "../src/Till.sol";\n\ncontract TillTest {\n    Till t = new Till();\n\n    function test_T1_put() public {\n        t.put(1);\n        //\n    }\n}\n'
BASE = {"foundry.toml": '[profile.default]\nsrc = "src"\ntest = "test"\n', "src/Till.sol": TILL, "test/Till.t.sol": TEST}


def _put(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(path + ".new", path)                             # as an editor saves: the file is whole at every moment


def _made(tmp, name, files):
    root = os.path.join(tmp, name)
    for rel, text in {**BASE, **files}.items():
        _put(root, rel, text)
    return root


def _alive(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout.strip()
    return bool(state) and not state.startswith("Z")


def whole_builds(must, tmp):
    """A whole build is started only for what Foundry can solve and one solc cannot. An error in the source is said at once."""
    line = lambda text: TEST.replace("        //\n", f"        {text}\n")
    cases = [
        # (what is wrong, the files, the whole builds, do the contracts read, do the tests, where the error is said to be)
        ("nothing", {}, 0, True, True, ""),
        ("an import from a folder the settings add", {"foundry.toml": BASE["foundry.toml"] + 'include_paths = ["shared"]\n', "shared/tools/Far.sol": HEAD + "library Far {}\n",
                                                      "src/Till.sol": TILL.replace("contract", 'import {Far} from "tools/Far.sol";\ncontract', 1)}, 0, True, True, ""),
        ("rules of a later fork that this solc does not know", {"foundry.toml": BASE["foundry.toml"] + 'evm_version = "someday"\n'}, 0, True, True, ""),
        ("a half-typed line in a test", {"test/Till.t.sol": line("uint256 a = ")}, 0, True, False, "test/Till.t.sol:11"),
        ("a wrong type in a test", {"test/Till.t.sol": line('uint256 a = "x"; a;')}, 0, True, False, "test/Till.t.sol:10"),
        ("a half-typed line in a contract", {"src/Till.sol": TILL.replace("+= x;", "+= ")}, 0, False, None, "src/Till.sol:6"),
        ("an unknown name in a contract", {"src/Till.sol": TILL.replace("+= x;", "+= nobody;")}, 0, False, None, "src/Till.sol:6"),
        ("a library that is not installed", {"test/Till.t.sol": TEST.replace("import", 'import "far-std/Test.sol";\nimport', 1), "test/Test.sol": HEAD}, 0, True, False, "test/Till.t.sol:3"),
        ("a file imported by its place that is not there", {"test/Till.t.sol": TEST.replace("import", 'import "./Gone.sol";\nimport', 1), "lib/other/src/Gone.sol": HEAD}, 0, True, False, "test/Till.t.sol:3"),
        ("files that ask for two versions", {"src/Old.sol": HEAD.replace("^0.8.20", "0.8.20") + "contract Old {}\n", "src/Till.sol": TILL.replace("^0.8.20", "0.8.28")}, 1, True, True, ""),
        ("two versions, and an error beside them", {"src/Old.sol": HEAD.replace("^0.8.20", "0.8.20") + "contract Old {}\n", "src/New.sol": HEAD.replace("^0.8.20", "0.8.28") + "contract New {}\n", "src/Till.sol": TILL.replace("+= x;", "+= ")}, 0, False, None, "src/Till.sol:6"),
    ]
    real, calls, runs, ask = compiler.Project._forge_ast, [], [], compiler.Project._ask_solc
    compiler.Project._ask_solc = lambda self, solc, files: runs.append(1) or ask(self, solc, files)
    # the build itself is tried once, by the last case that needs it, and only where forge is: its door is what is counted
    compiler.Project._forge_ast = lambda self, files=(): calls.append(1) or (real(self, files) if shutil.which("forge") else ({"sources": {}}, []))
    try:
        for i, (what, files, builds, contracts, tests, at) in enumerate(cases):
            if builds and not shutil.which("forge"):
                continue
            calls.clear(), runs.clear()
            index = indexer.build(compiler.Project(_made(tmp, f"case{i}", files)))
            said = "\n".join(map(str, index.get("errors") or index.get("testErrors") or []))
            must(len(calls) == builds, f"{what}: {len(calls)} whole builds were started, and not {builds}")
            must(len(runs) == (2 if tests is False else 1), f"{what}: the compiler was run {len(runs)} times")
            must((index.get("ok"), index.get("testsOk")) == (contracts, tests), f"{what}: read as {(index.get('ok'), index.get('testsOk'))}, and not {(contracts, tests)}: {said[:200]}")
            must(at in said if at else not said, f"{what}: the error is not said with its place {at or '(none)'}: {said[:200]}")
    finally:
        compiler.Project._forge_ast, compiler.Project._ask_solc = real, ask
    # a library installed as a package is named by its place, so its text is read and the reading can be kept
    root = os.path.join(tmp, "packed")
    for rel, text in {"hardhat.config.js": 'module.exports = { solidity: "0.8.28" };\n', "contracts/Till.sol": TILL.replace("contract", 'import {Far} from "@far/std/Far.sol";\ncontract', 1).replace("+= x;", "+= Far.twice(x);"),
                      "node_modules/@far/std/Far.sol": HEAD + "library Far { function twice(uint256 x) internal pure returns (uint256) { return 2 * x; } }\n"}.items():
        _put(root, rel, text)
    os.environ["FORKPROOF_CACHE"] = os.path.join(tmp, "cache")
    index, again = indexer.build(compiler.Project(root)), indexer.build(compiler.Project(root))
    must(any(f["name"] == "twice" and f["file"] == "node_modules/@far/std/Far.sol" for f in (index.get("functions") or {}).values()) and again.get("kept"),
         "a library that is installed as a package must be read at its place, and the project kept")
    os.environ["FORKPROOF_CACHE"] = "off"
    # an import that solc does not find and whose file is there, under the library's folder: that is for Foundry
    root = _made(tmp, "found", {"lib/far-std/src/tools/Far.sol": HEAD, "src/Near.sol": HEAD})
    p = compiler.Project(root)
    for name, there in (("far-std/tools/Far.sol", True), ("@far-std/tools/Far.sol", True), ("far-std/Far.sol", False), ("other/tools/Far.sol", False), ("far-std/Near.sol", False)):
        must(p._somewhere(name) is there, f"`{name}` is {'not ' if there else ''}said to be where Foundry looks")
    refused = {"message": 'Source "far-std/tools/Far.sol" not found: File not found.', "type": "ParserError", "sourceLocation": {"file": "src/Till.sol"}}
    wrong = {"message": "Undeclared identifier.", "type": "DeclarationError", "sourceLocation": {"file": "src/Till.sol"}}
    must(p._for_foundry([refused]) and not p._for_foundry([refused, wrong]), "an error in the source beside an import only Foundry finds must start no build, and the import alone must")


def changes_under_the_compiler(must, tmp):
    """A file that changes while the compiler reads: the reading is not kept, and it begins again."""
    os.environ["FORKPROOF_CACHE"] = os.path.join(tmp, "cache")
    real, turns = compiler.Project.compile_ast, []

    def read(root, meanwhile):
        turns.clear()

        def compile_ast(self, with_tests=True):
            got = real(self, with_tests=with_tests)
            turns.append(1)
            meanwhile(len(turns))
            return got
        compiler.Project.compile_ast = compile_ast
        try:
            return indexer.build(compiler.Project(root), with_tests=False)
        finally:
            compiler.Project.compile_ast = real

    other = TILL.replace("function put", "function other")
    names = lambda index: {f["name"] for f in (index.get("functions") or {}).values() if f["name"]}
    root = _made(tmp, "moves", {})
    index = read(root, lambda n: None)
    must(len(turns) == 1 and index.get("ok") and not index.get("kept") and kept.index_get(compiler.Project(root), False), "a project nobody writes to is read once, and kept")
    _put(root, "src/Till.sol", TILL + "\n")
    index = read(root, lambda n: _put(root, "src/Till.sol", other) if n == 1 else None)
    must(len(turns) == 2 and "other" in names(index) and "put" not in names(index), "a contract that changed under the compiler must be read again as it is now")
    again = kept.index_get(compiler.Project(root), False)
    must(again and "other" in names(again), "what is kept after such a reading must be the second reading")
    _put(root, "src/Till.sol", TILL)
    index = read(root, lambda n: (_put(root, "src/Till.sol", other), _put(root, "src/Till.sol", TILL)) if n == 1 else None)
    must(len(turns) == 2 and "put" in names(index), "a file that was changed and put back while the compiler read it has the same bytes, and is read again all the same")
    _put(root, "src/Till.sol", TILL + "\n\n")
    index = read(root, lambda n: _put(root, "src/New.sol", HEAD + "contract New {}\n") if n == 1 else None)
    must(len(turns) == 2 and "src/New.sol" in kept._read(os.path.join(kept.folder(compiler.Project(root)), "index-src.meta.json"))["files"], "a contract that was added under the compiler must be read too")
    root = _made(tmp, "borrows", {"lib/far/src/Far.sol": HEAD + "library Far {}\n", "src/Till.sol": TILL.replace("contract", 'import {Far} from "../lib/far/src/Far.sol";\ncontract', 1)})
    index = read(root, lambda n: None)
    must(len(turns) == 1 and index.get("ok"), "a project that reads a library nobody writes to is read once")
    _put(root, "src/Till.sol", TILL.replace("contract", 'import {Far} from "../lib/far/src/Far.sol";\n\ncontract', 1))
    read(root, lambda n: _put(root, "lib/far/src/Far.sol", HEAD + "library Far { uint256 constant ONE = 1; }\n") if n == 1 else None)
    must(len(turns) == 2, "a library that changed under the compiler must be read again: its name is known only once the compiler has read it")
    _put(root, "src/Till.sol", TILL)
    index = read(root, lambda n: _put(root, "src/Till.sol", TILL + "\n" * (n + 1)))
    must(len(turns) == indexer.TURNS and index.get("ok") is False and "src/Till.sol" in index["errors"][0] and kept.index_get(compiler.Project(root), False) is None,
         "files that never stand still must end in a sentence that says so, and nothing is kept")


def last_good_reading(must, tmp):
    """The app keeps the last review that was read whole until the files compile again."""
    os.environ["FORKPROOF_CACHE"] = os.path.join(tmp, "cache")
    root = _made(tmp, "shown", {})
    state = serve.State(compiler.Project(root))

    def turn(**files):
        for rel, text in files.items():
            _put(root, {"src": "src/Till.sol", "test": "test/Till.t.sol"}[rel], text)
        state.begin()
        state.ensure()
        state._thread.join(120)
        now = state.status()
        return now["stamp"], now["behind"] or {}, json.loads(state.payload())
    half = TILL.replace("+= x;", "+= ")
    first, behind, page = turn()
    must(page.get("ok") and not behind, "the first review of a project that compiles must be served, with nothing beside it")
    stamp, behind, page = turn(src=half)
    must(stamp == first and page.get("ok") and behind.get("what") == "code" and behind.get("place") == "src/Till.sol:6" and "Expected" in behind.get("said", ""),
         f"a half-typed line must leave the page as it is, with the compiler's words and their place: {behind}")
    must(not state.baseline({}).get("ok"), "the code cannot become the one to compare with while it does not compile")
    must("does not compile" in serve.run_tests(state, {}).get("error", ""), "a run of the tests must say that the code does not compile")
    stamp, behind, page = turn(src=TILL, test=TEST.replace("t.put(1)", "t.pat(1)"))
    must(stamp == first and page["index"]["testsOk"] and behind.get("what") == "tests" and behind.get("place") == "test/Till.t.sol:9",
         f"a test that does not compile must leave the page as it is while the contracts are the same: {behind}")
    stamp, behind, page = turn(src=TILL.replace("put", "give"))
    must(stamp != first and not behind and page.get("ok") and page["index"]["testsOk"] is False and any(f["name"] == "give" for f in page["index"]["functions"].values()),
         "contracts that changed must be shown as they are, alone, when only the tests do not compile")
    last = stamp
    stamp, behind, page = turn(test=TEST.replace("t.put(1)", "t.give(1)"))
    must(stamp != last and not behind and page["index"]["testsOk"], "once everything compiles again the page must turn to the new review")
    _put(root, "src/Till.sol", half)
    later = serve.State(compiler.Project(root))                 # the app is closed and opened again while the line is still half typed
    later.begin()
    later._thread.join(120)
    must(json.loads(later.payload()).get("ok") and "asOf" in json.loads(later.payload()) and (later.status()["behind"] or {}).get("what") == "code",
         "an app that starts on code that does not compile must show the review of before, and say so")
    empty = serve.State(compiler.Project(_made(tmp, "never", {"src/Till.sol": half})))
    must(json.loads(empty.payload()).get("ok") is False and empty.status()["behind"] is None, "a project that never compiled has no review to show: the page says what the compiler said")


SLOW = '''import importlib.util, os, subprocess, sys, threading, time
sys.path.insert(0, %(server)r)
spec = importlib.util.spec_from_file_location("reading", %(real)r)
real = importlib.util.module_from_spec(spec)
spec.loader.exec_module(real)
if not os.path.exists(%(mark)r):
    threading.Thread(target=real._held, daemon=True).start()
    build = subprocess.Popen(["sh", "-c", "sleep 300 & sleep 300; true"])
    time.sleep(.4)
    below = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True).stdout.split("\\n")
    below = [l.split()[0] for l in below if len(l.split()) == 2 and l.split()[1] == str(build.pid)]
    with open(%(mark)r + ".new", "w") as fh:
        fh.write(" ".join([os.environ["TMPDIR"], str(os.getpid()), str(build.pid), *below]))
    os.replace(%(mark)r + ".new", %(mark)r)
    time.sleep(300)
real.main(*sys.argv[1:4])
'''


def stopped_whole(must, tmp):
    """A reading that is stopped takes every process it started with it: when a file changes, and when the app ends."""
    if os.name == "nt" or not shutil.which("ps"):
        print("skip  the stop of a reading was not tried: this computer has no `ps`")
        return
    os.environ["FORKPROOF_CACHE"] = "off"
    root, mark, keep = _made(tmp, "stops", {}), os.path.join(tmp, "started"), reading.__file__
    fake = os.path.join(tmp, "slow", "reading.py")
    # a reading whose compiler never ends, and which started a compiler of its own; the reading after it is a real one
    _put(tmp, "slow/reading.py", SLOW % {"server": os.path.dirname(keep), "real": keep, "mark": mark})

    def started():
        end = time.time() + 60
        while not os.path.exists(mark) and time.time() < end:
            time.sleep(.1)
        with open(mark) as fh:
            own, *pids = fh.read().split()
        return own, [int(p) for p in pids]

    def gone(pids, own):
        end = time.time() + 20
        while time.time() < end and (any(map(_alive, pids)) or os.path.exists(own)):
            time.sleep(.1)
        return not any(map(_alive, pids)) and not os.path.exists(own)
    pids = []
    try:
        reading.__file__ = fake
        state = serve.State(compiler.Project(root))
        state.begin()
        own, pids = started()
        must(len(pids) == 4 and all(map(_alive, pids)), "the fixture of a reading that never ends does not run")
        _put(root, "src/Till.sol", TILL.replace("put", "give"))
        page = json.loads(state.payload())
        must(gone(pids, own), "a file changed while a reading ran, and the reading or a process it started goes on, or its files stay")
        must(page.get("ok") and any(f["name"] == "give" for f in page["index"]["functions"].values()), "the reading after a stopped one must read the files as they are now")
        for how in (signal.SIGTERM, signal.SIGKILL):
            os.remove(mark)
            app = subprocess.Popen([sys.executable, "-c", "import sys, time\nsys.path[:0] = [%r, %r]\nimport compiler, reading, serve\nreading.__file__ = %r\nserve.State(compiler.Project(%r)).begin()\ntime.sleep(300)"
                                    % (os.path.dirname(keep), os.path.join(SKILL, "scripts"), fake, root)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            own, pids = started()
            app.send_signal(how)
            app.wait()
            must(gone(pids, own), f"the app was ended by {how.name}, and its reading or a process it started goes on")
    finally:
        reading.__file__ = keep
        for pid in pids:
            if _alive(pid):
                os.kill(pid, signal.SIGKILL)
    # a program that runs longer than it may takes the ones it started with it
    try:
        compiler.run_whole(["sh", "-c", f"sleep 300 & echo $! > {os.path.join(tmp, 'below')}; sleep 300; true"], tmp, 1)
        must(False, "a program that runs too long is not stopped")
    except subprocess.TimeoutExpired:
        with open(os.path.join(tmp, "below")) as fh:
            below = int(fh.read())
        must(gone([below], ""), "a program that ran too long was stopped, and one it started goes on")


def the_same_every_time(must, tmp):
    """Two readings of the same files give the same answer to the last byte, whatever order Python keeps a set in that day:
    a review that changes with no change of a file cannot be compared with the one before it."""
    doors = "".join(f"""
    address public to{i};

    function name{i}(address who) external {{
        if (msg.sender != owner) revert Bad();
        if (who == address(0) || who == address(this) || who == owner) revert Bad();
        to{i} = who;
    }}

    function pay{i}(uint256 much) external {{
        shares[msg.sender] -= much;
        (bool ok,) = to{i}.call{{value: much * total / {i + 1}}}("");
        if (!ok) revert Bad();
    }}
""" for i in range(1, 6))
    root = _made(tmp, "same", {"src/Till.sol": HEAD + "contract Till {\n    error Bad();\n    address public immutable owner = msg.sender;\n    mapping(address => uint256) public shares;\n"
                               "    uint256 public total;\n" + doors + "\n    function put() external payable { shares[msg.sender] += msg.value; total += msg.value; }\n}\n"})
    said = ("import sys, json, hashlib\nsys.path[:0] = [%r]\nimport compiler, indexer\nindex = indexer.build(compiler.Project(%r))\nassert index['ok']\n"
            "print(hashlib.sha256(json.dumps({k: v for k, v in index.items() if k not in ('builtAt', 'buildSeconds')}).encode()).hexdigest())"
            % (os.path.dirname(indexer.__file__), root))
    runs = [subprocess.Popen([sys.executable, "-c", said], env=dict(os.environ, PYTHONHASHSEED=str(seed)), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for seed in range(1, 5)]
    out = [run.communicate() for run in runs]
    must(all(o[0].strip() for o in out), "a project could not be read in a process of its own: " + " ".join(o[1][-300:] for o in out))
    must(len({o[0] for o in out}) == 1, "two readings of the same files give two different answers")


def run(bad):
    before, was = len(bad), os.environ.get("FORKPROOF_CACHE")

    def must(true, words):
        if not true:
            bad.append("reading: " + words)
    try:
        for part in (whole_builds, changes_under_the_compiler, last_good_reading, stopped_whole, the_same_every_time):
            os.environ["FORKPROOF_CACHE"] = "off"
            with tempfile.TemporaryDirectory(prefix="fp-selftest-") as tmp:
                part(must, os.path.realpath(tmp))
    finally:
        os.environ.pop("FORKPROOF_CACHE", None) if was is None else os.environ.__setitem__("FORKPROOF_CACHE", was)
    if len(bad) == before:
        print("ok    an error in the source starts no whole build and is said with its place; a file that changes under the compiler is read again; "
              "the page keeps the last whole review; a reading that is stopped leaves no process behind; the same files give the same answer every time")


if __name__ == "__main__":
    found = []
    run(found)
    print("\n".join(found))
    sys.exit(1 if found else 0)
