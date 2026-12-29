"""The part of `selftest.py` that tries what a kept result of a test contract rests on (app/server/rests.py and loads.py): which
change of a file puts it out of date, and which does not.

Each case is a small project written into a temporary folder. It is one test file, `test/T.t.sol`, and what stands beside it is
the same everywhere (`BESIDE`). A case names the files whose change must be seen (`moves`) and the files whose change must
not (`stays`). Every rule has a case where the short answer is right, and one that looks the same and where only the cautious
answer is. No compiler and no forge run here: the imports are read from the files' own lines.
"""
import builtins
import json
import os
import re
import tempfile

import compiler
import loads
import rests
import seen

TOML = '[profile.default]\nsrc = "src"\ntest = "test"\nout = "out"\nlibs = ["lib"]\nbytecode_hash = "none"\ncbor_metadata = false\nfs_permissions = [{ access = "read", path = "./src" }, { access = "read-write", path = "test" }]\n'
VM = "interface Vm { function readFile(string calldata path) external view returns (string memory); function getCode(string calldata what) external view returns (bytes memory); }\ncontract Test { Vm internal constant vm = Vm(address(uint160(uint256(keccak256(\"hevm cheat code\"))))); }\n"
CHEATS = ("contract StdCheats is Test {\n  function deployCode(string memory what) internal virtual returns (address at) { bytes memory b = abi.encodePacked(vm.getCode(what)); }\n"
          "  function deployCodeTo(string memory what, address where) internal virtual { deployCodeTo(what, \"\", 0, where); }\n"
          "  function deployCodeTo(string memory what, bytes memory args, uint256 value, address where) internal virtual { bytes memory c = vm.getCode(what); vm.etch(where, abi.encodePacked(c, args)); }\n}\n")
BESIDE = {
    "src/App.sol": 'import "./Lib.sol";\n/// @notice An app.\ncontract App { function f() external pure returns (uint256) { return 1; } }\n',
    "src/Lib.sol": "library Lib { function g() internal pure returns (uint256) { return 2; } }\n",
    "src/Other.sol": "contract Other {} // the other one\n",
    "src/old/App.sol": "contract AppV0 {}\n",
    "lib/forge-std/src/Test.sol": VM + CHEATS,
    "test/README.md": "words\n", "test/data/a.json": "{}\n", "test/data/b.json": "{}\n", "test/data/deep/c.json": "{}\n", "test/more/d.json": "{}\n",
}
APP, OTHER = ["src/App.sol", "src/Lib.sol"], ["src/Other.sol", "src/old/App.sol"]
A, REST = "test/data/a.json", ["test/data/b.json", "test/more/d.json", "test/README.md"]
FILES = [x for x in BESIDE if not x.startswith("lib/")]                # what stands beside the test: a test that rests on everything rests on these


def test_file(body, head="", over=""):
    return f'import "../lib/forge-std/src/Test.sol";\n{head}\n{over}\ncontract T is StdCheats {{\n{body}\n}}\n'


class Alone(compiler.Project):
    """A project read without asking forge anything."""

    def _remappings(self):
        return []


class Small:
    """A small project on disk, and the hash of its test."""

    def __init__(self, folder, files, toml=TOML, unread=()):
        self.root, self.unread = folder, unread             # unread: files the compiler did not read
        for path, text in dict(BESIDE, **files, **{"foundry.toml": toml}).items():
            self.write(path, text)

    def write(self, path, text):
        at = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(at), exist_ok=True)
        with open(at, "wb") as fh:
            fh.write(text.encode("utf-8", "surrogateescape"))

    def read(self, path):
        try:
            with open(os.path.join(self.root, path), "rb") as fh:
                return fh.read().decode("utf-8", "surrogateescape")
        except OSError:
            return None

    def imports(self):
        out = {}
        for at, dirs, names in os.walk(self.root):
            dirs[:] = [d for d in dirs if d not in ("out", "cache")]
            for n in names:
                if n.endswith(".sol"):
                    path = os.path.relpath(os.path.join(at, n), self.root).replace(os.sep, "/")
                    out[path] = [os.path.normpath(os.path.join(os.path.dirname(path), x)) for x in re.findall(r'(?m)^import (?:\{.*?\} from |\* as \w+ from )?"([^"]+)"', self.read(path))]
        return out

    def rests(self):
        return rests.Rests(Alone(self.root), {"imports": {k: v for k, v in self.imports().items() if k not in self.unread}})

    def hash(self):
        return self.rests().of("test/T.t.sol")

    def after(self, path, change, ask=None):
        """The hash once a file is changed, or made, or taken away, or another answer. The file is then as it was."""
        at, was = os.path.join(self.root, path), self.read(path)
        new, time = change(was), os.stat(at) if was is not None else None
        os.remove(at) if new is None else self.write(path, new)
        try:
            return ask() if ask else self.hash()
        finally:
            os.remove(at) if was is None else self.write(path, was)
            if time:
                os.utime(at, ns=(time.st_atime_ns, time.st_mtime_ns))


def touched(path):
    """A change of a file that counts whatever the file is: code for a contract, a sign for anything else."""
    return lambda was: (was or "") + ("contract Zz {}\n" if path.endswith(".sol") else "x\n")


def run(bad):
    before = len(bad)

    def want(what, got, must):
        if got != must:
            bad.append(f"what a test's result rests on, {what}: {got!r}, and it must be {must!r}")

    def case(what, text, moves=(), stays=(), toml=TOML, lost=0, **more):
        """One project: which changes are seen, which are not, and how many lines could not be followed."""
        files = {"test/T.t.sol": text if "contract T" in text else test_file(text)}
        files.update(more.get("files", {}))
        with tempfile.TemporaryDirectory(prefix="forkproof-selftest-") as tmp:
            p = Small(tmp, files, toml, more.get("unread", ()))
            base, lines = p.hash(), p.rests().where("test/T.t.sol")
            want(f"{what}: how many lines could not be followed", len(lines), lost)
            for path in moves:
                want(f"{what}: a change of {path}", "seen" if p.after(path, touched(path)) != base else "not seen", "seen")
            for path in stays:
                want(f"{what}: a change of {path}", "seen" if p.after(path, touched(path)) != base else "not seen", "not seen")
            for name, path, change, seen_ in more.get("also", []):
                want(f"{what}: {name}", "seen" if p.after(path, change) != base else "not seen", "seen" if seen_ else "not seen")
            want(f"{what}: the hash of the same files", p.hash(), base)
            return lines

    never_opened(want)
    names_of_contracts(case)
    names_of_files(case)
    inputs(case, want)
    not_followed(case, want)
    everything(case)
    comments(case)
    kept_before(want)
    kept_file(want)
    seen_loading(want)
    if len(bad) == before:
        print("ok    what a test's result rests on: loads by name, comments, what cannot be followed, results of an earlier version, why one is out of date")


def never_opened(want):
    """A `.env` file holds secrets: whatever a test asks for, nothing here opens it."""
    body = '  function test_a() public { vm.readFile(".env"); vm.readFile(".envelope"); vm.readFile("test/link"); vm.readFile(string.concat(vm.envOr("FOUNDRY_OUT", string("out")), "/x.json")); vm.readFile(vm.envString("X")); }'
    with tempfile.TemporaryDirectory(prefix="forkproof-selftest-") as tmp:
        p = Small(tmp, {"test/T.t.sol": test_file(body), ".env": "KEY=1\n", "test/.env": "KEY=2\n", "test/.env.local": "KEY=3\n", ".envelope": "x\n"})
        os.symlink("../.env", os.path.join(tmp, "test", "link"))
        opened, real = [], builtins.open
        builtins.open = lambda file, *a, **k: (opened.append(os.path.realpath(file)), real(file, *a, **k))[1]
        try:
            r = p.rests()
            hashed, text = r.of("test/T.t.sol"), repr(r.short("test/T.t.sol"))
            r.current("test/T.t.sol", {"hash": "0" * 20})
        finally:
            builtins.open = real
        want("the files that were opened", (sorted({os.path.basename(x) for x in opened if ".env" in x}), any(x.endswith("a.json") for x in opened), hashed != ""), ([".envelope"], True, True))
        want("the `.env` files are among what the test rests on", [x in text for x in ("('.env',", "('test/.env',", "('test/.env.local',", "('test/link',")], [True] * 4)


# ── a contract by its name ───────────────────────────────────────────────────────────────────────────────────────────
def names_of_contracts(case):
    one = lambda name, how="vm.getCode": f'  function test_a() public {{ {how}("{name}"); }}'
    data = [A, "test/README.md"]
    for name in ("App.sol:App", "src/App.sol:App", "App", "App.sol:App:0.8.30", "App:0.8.30"):
        case(f"`getCode` of `{name}`", one(name), APP, OTHER + data)
    # two files of one name: which of them forge takes, or that it takes none, depends on both
    case("`getCode` of `out/App.sol/App.json`", one("out/App.sol/App.json"), APP + ["src/old/App.sol"], ["src/Other.sol"] + data)
    case("`getCode` of `App.sol`", one("App.sol"), APP + ["src/old/App.sol"], ["src/Other.sol"] + data)
    case("`getCode` beside a file whose name ends the same", one("App.sol:App"), APP + ["src/App.sol"], ["src/MyApp.sol"], files={"src/MyApp.sol": "contract App {}\n"})
    # its imports are in no list, so what it is made of is not known
    side = {"script/Side.sol": 'import "../src/Other.sol";\ncontract Side {}\n'}
    case("a contract loaded by name that the compiler read", one("Side.sol:Side"), ["script/Side.sol", "src/Other.sol"], APP + data, files=side)
    case("a contract loaded by name that the compiler did not read", one("Side.sol:Side"), ["script/Side.sol", "src/Other.sol"] + APP + data, files=side, unread=["script/Side.sol"])
    case("`getCode` of `old/App.sol`", one("old/App.sol"), ["src/old/App.sol"], APP + ["src/Other.sol"])
    case("`getCode` of a contract its file does not declare", one("App.sol:Nobody"), [], FILES, also=[("a file that begins to declare it", "src/old/App.sol", lambda t: t + "contract Nobody {}", True)])
    case("`getCode` of a contract nobody wrote yet", one("New.sol:New"), [], FILES, also=[("the file is made", "src/New.sol", lambda t: "contract New {}", True)])
    case("`getDeployedCode`", one("App.sol:App", "vm.getDeployedCode"), APP, OTHER + data)
    case("the cheatcode `deployCode`", one("App.sol:App", "vm.deployCode"), APP, OTHER + data)
    case("`deployCode` of forge's library", one("App.sol:App", "deployCode"), APP, OTHER + data)
    case("`deployCodeTo` of forge's library", '  function test_a() public { deployCodeTo("App.sol:App", address(9)); }', APP, OTHER + data)
    case("`deployCodeTo` with a name of the shell's", '  function test_a() public { deployCodeTo(vm.envString("WHICH"), address(9)); }', FILES, lost=1)
    case("`getCode` of a name of the shell's", '  function test_a() public { vm.getCode(vm.envString("WHICH")); }', FILES, lost=1)
    case("`getCode` with the name of a contract put together", '  function test_a(uint8 n) public { vm.getCode(string.concat("App", vm.toString(n))); }', FILES, lost=1)
    case("`getCode` of an artifact whose contract is not known", '  function test_a(uint8 n) public { vm.getCode(string.concat("out/App.sol/App", vm.toString(n), ".json")); }', APP + ["src/old/App.sol"], ["src/Other.sol"] + data)
    # what is loaded loads something itself
    case("a contract loaded by name that loads another", one("Host.sol:Host"), ["test/Host.sol", "src/Other.sol"], APP + data,
         files={"test/Host.sol": 'import "../lib/forge-std/src/Test.sol";\ncontract Host is Test { function go() public { vm.getCode("Other.sol:Other"); } }\n'})
    case("`type(App).name`", '  function test_a() public { vm.getCode(type(App).name); }', APP, OTHER + data, files={"test/T.t.sol": test_file("  function test_a() public { vm.getCode(type(App).name); }", 'import "../src/App.sol";')})


# ── a file by its path ───────────────────────────────────────────────────────────────────────────────────────────────
def names_of_files(case):
    read = lambda name, more="": f"{more}\n  function test_a() public {{ string memory s = vm.readFile({name}); }}"
    nothing = [x for x in FILES if x != A]
    case("no load at all", "  function test_a() public {}", [], FILES)
    case("a word of a load in a comment and in a text", '  // vm.readFile(x)\n  function test_a() public { require(true, "readFile failed"); }', [], FILES)
    case("`readFile` of a path written out", read('"test/data/a.json"'), [A], nothing)
    case("a path with `./` before it", read('"./test/data/a.json"'), [A], nothing)
    case("`readLine` and `readFileBinary`", '  function test_a() public { vm.readLine("test/data/a.json"); vm.readFileBinary("test/more/d.json"); }', [A, "test/more/d.json"], ["test/data/b.json", "test/README.md"])
    case("a constant of the same contract", read("PATH", '  string constant PATH = "test/data/a.json";'), [A], nothing)
    case("a constant of another file", test_file(read("Paths.A"), 'import "./Paths.sol";'), [A], nothing, files={"test/Paths.sol": 'library Paths { string internal constant DIR = "test/data/"; string internal constant A = string.concat(DIR, "a.json"); }\n'})
    case("texts put together", read('string.concat("test/", "data", "/a.json")'), [A], nothing)
    case("texts put together with `abi.encodePacked`", read('string(abi.encodePacked(DIR, "/a.json"))', '  string constant DIR = "test/data";'), [A], nothing)
    case("the project's folder before a path", read('string.concat(vm.projectRoot(), "/test/data/a.json")'), [A], nothing)
    case("one of two paths", read('(block.timestamp > 5 ? "test/data/a.json" : "test/more/d.json")'), [A, "test/more/d.json"], ["test/data/b.json", "test/README.md"])
    case("JSON read from a file that is named", '  function test_a() public { vm.parseJsonUint(vm.readFile("test/data/a.json"), ".x"); }', [A], nothing)
    case("JSON in memory, and the project's folder alone", '  function test_a() public { vm.parseJson(\'{"a":1}\'); string memory r = vm.projectRoot(); }', [], FILES)
    # a file asked for before it is there
    case("`exists` of a file that is not there", '  function test_a() public { if (vm.exists("test/data/new.json")) { } }', [], FILES, also=[("the file is made", "test/data/new.json", lambda t: "{}", True)])
    case("a function of the project named `exists`", '  function test_a() public { pool.exists(7); }', [], FILES)
    # a part known only while the test runs
    folder = ["test/data/a.json", "test/data/b.json", "test/data/deep/c.json"]
    case("a name whose beginning is a folder", read('string.concat("test/data/", vm.toString(n), ".json")', "  uint256 n;"), folder, ["test/more/d.json", "test/README.md"] + APP,
         also=[("a file is added to the folder", "test/data/new.json", lambda t: "{}", True)])
    case("the same, in a file with a text that climbs out of a folder", read('string.concat("test/data/", vm.toString(n), ".json")', '  uint256 n;\n  string constant UP = "../more/d.json";'), FILES, lost=1)
    case("a name whose beginning is not a whole folder", read('string.concat("test", vm.toString(n))', "  uint256 n;"), FILES, lost=1)
    case("a list of a folder", '  function test_a() public { vm.readDir("test/data", 2); }', [], FILES, also=[("a file is added to it", "test/data/new.json", lambda t: "{}", True), ("a file is added elsewhere", "test/more/new.json", lambda t: "{}", False)])
    case("the files a list of a folder names", '  function test_a() public { Vm.DirEntry[] memory e = vm.readDir("test/data"); for (uint256 i; i < e.length; i++) vm.readFile(e[i].path); }', folder, ["test/more/d.json", "test/README.md"])
    case("a list of a folder the shell names", '  function test_a() public { vm.readDir(vm.envString("DIR")); }', FILES, lost=1)
    # an artifact, or a contract, read as a file: its words count
    note = lambda t: t.replace("An app", "One app")
    case("the code of an artifact", '  function test_a() public { vm.getCode("out/App.sol/App.json"); }', APP, ["src/Other.sol"], also=[("a comment", "src/App.sol", note, False)])
    case("an artifact read as a file", read('"out/App.sol/App.json"'), APP, ["src/Other.sol", "test/README.md"], also=[("a comment", "src/App.sol", note, True)])
    case("a contract read as a file", read('"src/App.sol"'), ["src/App.sol"], ["src/Lib.sol", "src/Other.sol"], also=[("a comment", "src/App.sol", note, True)])
    # forge's own variable for the build folder has its default in a run
    out = lambda name, more="": f'  function test_a() public {{ {more} vm.readFile(string.concat(vm.envOr("{name}", string("out")), "/App.sol/App.json")); }}'
    case("a variable of forge with its default", out("FOUNDRY_OUT"), APP, ["src/Other.sol", "test/README.md"])
    case("a variable of the shell with a default", out("MY_OUT"), FILES, lost=1)
    case("the build folder where the project has a `.env` file: a run sets it", out("FOUNDRY_OUT"), APP, ["src/Other.sol", "test/README.md"], files={".env": "KEY=1\n"})
    case("the build folder a test asks for with no default", out("FOUNDRY_OUT").replace('envOr("FOUNDRY_OUT", string("out"))', 'envString("FOUNDRY_OUT")'), APP, ["src/Other.sol", "test/README.md"])
    case("another variable of forge where the project has a `.env` file", out("FOUNDRY_CACHE_PATH"), FILES, lost=1, files={".env": "KEY=1\n"})
    case("a variable of forge where the project has a folder named `.env`", out("FOUNDRY_OUT"), APP, ["src/Other.sol", "test/README.md"], files={".env/bin/x": "1\n"})
    case("a `.env` file, and a test that asks for no variable", read('"test/data/a.json"'), [A], nothing + [".env"], files={".env": "KEY=1\n"})
    case("a test that reads the `.env` file itself", read('".env"'), [".env"], FILES, files={".env": "KEY=1\n"})
    case("a file beside it whose name only begins the same", read('".envelope"'), [".envelope"], FILES, files={".envelope": "x\n"})
    case("a variable of forge that the test sets", out("FOUNDRY_OUT", 'vm.setEnv("FOUNDRY_OUT", "x");'), FILES, lost=1)


# ── a name that comes from elsewhere ─────────────────────────────────────────────────────────────────────────────────
def inputs(case, want):
    helper = '  function load(string memory name) internal returns (string memory) { return vm.readFile(string.concat("test/data/", name)); }\n'
    others = [x for x in FILES if x != A]
    case("a helper, by what its callers hand in", helper + '  function test_a() public { load("a.json"); }', [A], others)
    case("a helper one caller hands an unknown name", helper + '  function test_a() public { load("a.json"); load(vm.envString("X")); }', [A, "test/data/b.json"], ["test/more/d.json", "test/README.md"])
    case("a helper handed on as a value", helper + "  function test_a() public { go(load); }\n  function go(function(string memory) internal returns (string memory) f) internal {}", [A, "test/data/b.json"], ["test/README.md"])
    case("a helper with two inputs", '  function load(string memory dir, string memory name) internal { vm.readFile(string.concat(dir, name)); }\n  function test_a() public { load("test/data/", "a.json"); load("test/more/", "d.json"); }', [A, "test/more/d.json"], ["test/data/b.json"],
         also=[("the first folder with the second name", "test/data/d.json", lambda t: "{}", False)])
    case("a helper called with names for its inputs", helper + '  function test_a() public { load({name: "a.json"}); }', [A], others)
    files = {"test/Files.sol": 'import "../lib/forge-std/src/Test.sol";\nlibrary Files { Vm constant vm = Vm(address(0)); function slurp(string memory path) internal returns (string memory) { return vm.readFile(path); } }\n'}
    slurp = lambda call, how='import "./Files.sol";': test_file(f'  using Files for string;\n  string constant PATH = "test/data/a.json";\n  function test_a() public {{ {call} }}', how)
    case("a helper of a library, called on the path", slurp("PATH.slurp();"), [A], others, files=files)
    case("a helper of a library, called on a path that is no name", slurp('string("test/data/a.json").slurp();'), FILES, lost=1, files=files)
    case("a helper of a library, called by the library's name", slurp('Files.slurp("test/data/a.json");'), [A], others, files=files)
    case("a helper of a library, called behind the name of its file", slurp('M.Files.slurp("test/data/a.json");', 'import * as M from "./Files.sol";'), [A], others, files=files)
    case("a helper of a library behind another name, which a second library has too", slurp('M.Disk.slurp("test/data/a.json");', 'import * as M from "./Names.sol";\nimport "./Disk.sol";'), [A], others,
         files=dict(files, **{"test/Names.sol": 'import {Files as Disk} from "./Files.sol";\n', "test/Disk.sol": "library Disk { function size() internal pure returns (uint256) { return 1; } }\n"}))
    case("what a function gives back", '  function path(string memory n) internal pure returns (string memory) { return string.concat("test/data/", n, ".json"); }\n  function test_a() public { vm.readFile(path("a")); }', [A], others)
    case("what a function with a named output gives back", '  function path(bool x) internal pure returns (string memory p) { p = "test/data/a.json"; if (x) p = "test/more/d.json"; }\n  function test_a() public { vm.readFile(path(true)); }', [A, "test/more/d.json"], ["test/data/b.json", "test/README.md"])
    case("a variable set in `setUp`", '  string path;\n  function setUp() public { path = "test/data/a.json"; }\n  function test_a() public { vm.readFile(path); }', [A], others)
    case("a variable one function sets from outside", '  string path;\n  function setUp() public { path = "test/data/a.json"; }\n  function set(string memory p) public { path = p; }\n  function invariant_a() public { vm.readFile(path); }', FILES, lost=1)
    case("a local variable", '  function test_a() public { string memory p = "test/data/a.json"; vm.readFile(p); }', [A], others)
    case("a local variable with a second value", '  function test_a(bool x) public { string memory p = "test/data/a.json"; if (x) p = "test/more/d.json"; vm.readFile(p); }', [A, "test/more/d.json"], ["test/data/b.json"])
    case("a list of names", '  function test_a() public { string[2] memory n = ["a.json", "deep/c.json"]; for (uint256 i; i < 2; i++) vm.readFile(string.concat("test/data/", n[i])); }', [A, "test/data/deep/c.json"], ["test/data/b.json", "test/README.md"])
    case("a list filled one by one", '  function test_a() public { string[] memory n = new string[](1); n[0] = "test/data/a.json"; vm.readFile(n[0]); }', [A], others)
    case("a name written as bytes", '  function test_a() public { vm.readFile(string(hex"61")); }', FILES, lost=1)
    case("a list a helper fills", '  function fill(string[] memory n) internal { n[0] = vm.envString("X"); }\n  function test_a() public { string[] memory n = new string[](1); n[0] = "test/data/a.json"; fill(n); vm.readFile(n[0]); }', FILES, lost=1)
    case("an input the fuzzer chooses", "  function test_a(string memory p) public { vm.readFile(p); }", FILES, lost=1)
    case("a variable written in assembly", '  function test_a() public { string memory p = "test/data/a.json"; assembly { p := mload(0x40) } vm.readFile(p); }', FILES, lost=1)
    case("one of two values a call gives back", '  function two() internal returns (string memory a, string memory b) { a = "test/data/a.json"; b = vm.envString("B"); }\n  function test_a() public { (, string memory p) = two(); vm.readFile(p); }', FILES, lost=1)
    case("a variable a call fills beside another", '  function two() internal returns (string memory a, string memory b) { a = "test/data/a.json"; b = vm.envString("B"); }\n  function test_a() public { string memory p = "test/data/a.json"; string memory q; (q, p) = two(); vm.readFile(p); }', FILES, lost=1)
    case("a field of a struct", '  struct Row { string path; }\n  function test_a() public { Row memory r = Row("test/data/a.json"); vm.readFile(r.path); }', FILES, lost=1)
    case("a text variable nobody set yet", '  string dir;\n  function test_a() public { vm.readFile(string.concat(dir, "test/data/a.json")); }', [A], others)


# ── what cannot be followed, and what that costs ─────────────────────────────────────────────────────────────────────
def not_followed(case, want):
    case("a program that is called", '  function test_a() public { string[] memory c = new string[](1); c[0] = "ls"; vm.ffi(c); }', FILES, lost=1)
    lines = case("the line that could not be followed", '  // one\n\n  function test_a() public {\n    string memory p = vm.envString("X");\n    vm.readFile(p); // here\n  }', ["test/README.md"], lost=1)
    want("the line that is named", lines, ["test/T.t.sol:9"])
    case("the cheatcode's own bytes", "  function test_a() public { address(vm).call(abi.encodeWithSelector(0x60f9bb11, PATH)); }\n  bytes PATH;", FILES, lost=1)
    case("other bytes that look the same", "  function test_a() public { address(vm).call(abi.encodeWithSelector(0x60f9bb12, PATH)); }\n  bytes PATH;", [], FILES)
    case("the cheatcode's signature as a text", '  function test_a() public { address(vm).call(abi.encodeWithSignature("readFile(string)", PATH)); }\n  bytes PATH;', FILES, lost=1)
    case("the cheatcode's selector", "  function test_a() public { address(vm).call(abi.encodeWithSelector(vm.readFile.selector, PATH)); }\n  bytes PATH;", FILES, lost=1)
    case("a contract with a function named like a cheatcode", test_file('  function test_a() public { Disk.readFile("x"); }', 'import "./Disk.sol";'), [], FILES, files={"test/Disk.sol": "library Disk { function readFile(string memory) internal pure {} }\n"})


def everything(case):
    """What "everything" is: what the build configuration lets a test read, when that can be read for certain."""
    lost = '  function test_a() public { vm.readFile(vm.envString("X")); }'
    line = re.search(r"fs_permissions.*\n", TOML).group(0)
    allow = lambda *paths: TOML.replace(line, "fs_permissions = [" + ", ".join(f'{{ access = "read", path = "{p}" }}' for p in paths) + "]\n")
    case("everything, with one folder allowed", lost, [A, "test/data/b.json"], ["test/README.md", "test/more/d.json"] + APP, allow("./test/data"), 1)
    case("everything, with one file allowed", lost, [A], ["test/data/b.json"] + APP, allow("test/data/a.json"), 1)
    case("everything, with the whole folder allowed", lost, FILES, ["LICENSE"], allow("./"), 1)
    case("everything, with a second file of settings", lost, FILES, [], allow("test/data") + 'extends = "base.toml"\n', 1)
    case("everything, with the list of another profile alone", lost, ["src/App.sol", "src/Other.sol"], [A, "test/README.md"], TOML.replace(line, "") + "[profile.ci]\n" + line, 1)
    case("everything, with no list: the build folder", lost, ["src/App.sol", "src/Other.sol"], [A, "test/README.md"], TOML.replace(line, ""), 1)
    case("everything, with the build folder allowed", lost, ["src/App.sol", "src/Other.sol", A], ["test/README.md"], allow("out", "test/data"), 1, also=[("a comment", "src/Other.sol", lambda t: t + "// a word\n", True)])
    case("everything, with a folder that is not allowed", lost, [A], ["test/more/d.json"], TOML.replace(line, 'fs_permissions = [{ access = "read", path = "test/data" }, { access = "none", path = "test/more" }]\n'), 1)
    case("everything, with a list this reader does not know", lost, FILES, [], TOML.replace(line, 'fs_permissions = [{ access = "read", path = "test/data", deep = true }]\n'), 1)
    # a test that brings a list of its own, in a comment forge reads: it counts beside the one of the settings
    own = lambda says, body=lost: test_file(body, f"/// forge-config: default.fs_permissions = {says}")
    page = '[{ access = "read", path = "LICENSE" }]'
    case("everything, with a list the test brings", own(page), [A, "LICENSE"], ["test/data/b.json", "test/README.md"] + APP, allow("test/data/a.json"), 1)
    case("everything, with the same list where the settings give the whole folder", own(page), FILES + ["LICENSE"], [], allow("./"), 1)
    case("everything, with a list the test brings for the whole folder", own('[{ access = "read", path = "./" }]'), FILES, ["LICENSE"], allow("test/data/a.json"), 1)
    case("everything, with a list the test brings that this reader does not know", own('[{ access = "read", path = "LICENSE", deep = true }]'), FILES, ["LICENSE"], allow("test/data/a.json"), 1)
    case("everything, with a list in a file the test imports", test_file(lost, 'import "./Base.sol";'), [A, "LICENSE"], ["test/README.md"], allow("test/data/a.json"), 1, files={"test/Base.sol": f"contract Base {{ /** forge-config: default.fs_permissions = {page} */ function test_b() public {{}} }}\n"})
    case("a list the test brings, and names that are all known", own(page, '  function test_a() public { vm.readFile("test/data/a.json"); }'), [A], ["LICENSE", "test/README.md"], allow("test/data/a.json"))
    # a project that keeps its contracts and its tests in several folders
    more = {"core/One.sol": "contract One {}\n", "core/table.csv": "1\n", "checks/data/e.json": "{}\n"}
    case("everything, in several folders", lost, FILES + list(more), [], allow("./"), 1, files=dict(more, **{".forkproof/config.json": '{"src": ["src", "core"], "test": ["test", "checks"]}'}))
    case("everything, in one folder of each kind", lost, FILES, ["checks/data/e.json", "core/table.csv"], allow("./"), 1, files=more)
    # a contract that cannot be followed is every contract, whatever the list says
    case("every contract, with one folder allowed", '  function test_a() public { vm.getCode(vm.envString("X")); }', ["src/App.sol", "src/Other.sol", "src/old/App.sol", A], ["test/README.md"], allow("test/data"), 1)
    case("the settings", "  function test_a() public {}", ["foundry.toml", "remappings.txt"], [], also=[("a comment in the settings", "foundry.toml", lambda t: t + "\n# a word\n", False), ("a sign after a text in the settings", "foundry.toml", lambda t: t.replace('"src"', '"src#"', 1), True)])


# ── comments ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def comments(case):
    app = 'import "../src/App.sol";'
    plain = test_file("  function test_a() public { new App(); }", app)
    add = lambda more: lambda t: t.replace("contract App", more + "contract App")
    in_ = lambda a, b: lambda t: t.replace(a, b)
    app_code = 'contract App { string constant S = "http://a /* b"; int256 constant N = 1 - -1; }\n'
    case("a comment", plain, [], [], also=[
        ("a line", "src/App.sol", add("// a word\n"), False), ("a block", "src/App.sol", add("/* a word */ "), False), ("a documentation comment", "src/App.sol", add("/// a word\n"), False),
        ("another word in one", "src/App.sol", in_("An app", "One app"), False), ("a quote in one", "src/App.sol", add("// don't\n"), False), ("the layout", "src/App.sol", in_("{ return", "{\n\n    return"), False),
        ("code after a comment", "src/App.sol", add("/* a */ contract B {} "), True), ("code that becomes a comment", "src/App.sol", in_("return 1;", "/* return 1; */"), True),
        ("code on the line after one that ends with a carriage return alone", "src/App.sol", add("// a\rcontract B {}\n"), True),
        ("a setting of forge in one", "src/App.sol", add("/// forge-config: default.isolate = true\n"), True), ("a word of the compiler in one", "src/App.sol", add('/// @solidity memory-safe-assembly\n'), True),
        ("a comment in the test", "test/T.t.sol", in_("contract T", "// a word\ncontract T"), False), ("a file taken away", "src/Lib.sol", lambda t: None, True)])
    case("a text that holds the signs of a comment", plain, files={"src/App.sol": app_code}, also=[
        ("another text behind `//`", "src/App.sol", in_("//a", "//b"), True), ("another text behind `/*`", "src/App.sol", in_("/* b", "/* c"), True), ("a space in a text", "src/App.sol", in_("/* b", "/*  b"), True),
        ("two signs joined", "src/App.sol", in_("- -1", "--1"), True), ("a space between two signs", "src/App.sol", in_("1 - -1", "1  -  -1"), False)])
    # the metadata hash holds the comments: it counts where code looks at code
    word = [("a comment", "src/App.sol", in_("An app", "One app"), True)]
    none = [("a comment", "src/App.sol", in_("An app", "One app"), False)]
    hashed = TOML.replace('bytecode_hash = "none"\ncbor_metadata = false\n', "")
    uses = lambda code: test_file(f"  function test_a() public {{ App a = new App(); {code} }}", app)
    case("the hash of the sources in the code, and nobody looks", uses("a.f();"), toml=hashed, also=none)
    for code in ("a.f.address.codehash;", "address(a).code;", "type(App).creationCode;", "new App{salt: 0}();", "uint256 g = gasleft();", "assembly { let h := extcodehash(a) }"):
        case(f"the hash of the sources in the code, and `{code}`", uses(code), toml=hashed, also=word)
        case(f"no hash of the sources in the code, and `{code}`", uses(code), also=none)
    case("only `cbor_metadata = false`", uses("address(a).codehash;"), toml=TOML.replace('bytecode_hash = "none"\n', ""), also=none)
    case("the size of the code", uses("address(a).code.length;"), toml=hashed, also=none)
    case("the address of a library", uses("address(Lib);"), toml=hashed, also=word)
    case("the address of a contract", uses("address(a);"), toml=hashed, also=none)
    case("gas, in one transaction", uses("gasleft();"), toml=hashed + "isolate = false\n", also=none)
    case("a creation of its own, in one transaction but for this test", test_file("  /// forge-config: default.isolate = true\n  function test_a() public { new App(); }", app), toml=hashed + "isolate = false\n", also=word)
    # the numbers of the compiler
    doc = lambda more, seen_: [("a documentation comment more", "src/App.sol", in_("contract App {", "contract App { /// more\n"), more), ("another word in one", "src/App.sol", in_("An app", "One app"), False), ("a plain comment more", "src/App.sol", add("// more\n"), seen_)]
    case("comments under `via_ir`", plain, toml=TOML + "via_ir = true\n", also=doc(True, False))
    case("comments under `via_ir` of a part of the settings", plain, toml=TOML + "[profile.default.optimizer_details]\nx = { via_ir = true }\n", also=doc(True, False))
    case("comments without `via_ir`", plain, toml=TOML + "via_ir = false\n", also=doc(False, False))


# ── results of an earlier version, and the kept file ─────────────────────────────────────────────────────────────────
OLD_TEST = test_file('  // a word\n  function test_a() public { vm.readFile("test/data/a.json"); }', 'import "../src/App.sol";')
# what seen.py of version 1.4.0 made of these files. Not to be worked out again here: that would compare the code with itself
OLD = {"test/T.t.sol": "e2d38e97c22ceb6021cb", "test/Plain.t.sol": "368acc3d37daeea5e45f"}


def old_project(tmp):
    return Small(tmp, {"test/T.t.sol": OLD_TEST, "test/Plain.t.sol": 'import "../src/App.sol";\ncontract Plain {}\n'})


def kept_before(want):
    with tempfile.TemporaryDirectory(prefix="forkproof-selftest-") as tmp:
        p = old_project(tmp)
        today = lambda file="test/T.t.sol": p.rests().current(file, {"hash": OLD[file]})
        want("a result of version 1.4.0, with the files as they were", (today(), today("test/Plain.t.sol")), (True, True))
        want("the hash it gets", (p.hash()[:2], p.hash() == OLD["test/T.t.sol"]), (rests.FORMULA, False))

        def after(path, change, file="test/T.t.sol"):
            was = p.read(path)
            p.write(path, change(was))
            got = today(file)
            p.write(path, was)
            return got
        # the earlier version took in comments, and with one word of a load every file of the tests
        want("a result of version 1.4.0 after a comment", after("src/App.sol", lambda t: t + "// a word\n"), False)
        want("a result of version 1.4.0 after a change of a file it does not name", (after("test/README.md", touched("")), after("test/README.md", touched(""), "test/Plain.t.sol")), (False, True))
        want("a result of version 1.4.0 of a file that is gone", p.rests().current("test/Gone.t.sol", {"hash": OLD["test/T.t.sol"]}), False)
        want("a result with no hash", [p.rests().current("test/T.t.sol", x) for x in (None, {}, {"hash": ""}, {"hash": 7}, {"hash": rests.FORMULA})], [False] * 5)
        want("why a result of version 1.4.0 is out of date", "earlier version" in p.rests().why("test/T.t.sol", {"hash": "0" * 20}), True)


def kept_file(want):
    """What stands in the kept file beside the hash: which files a result rests on. It names the file that changed, and decides nothing."""
    with tempfile.TemporaryDirectory(prefix="forkproof-selftest-") as tmp:
        p = old_project(tmp)
        r = p.rests()
        row = lambda file, **more: dict({"hash": r.of(file), "rests": r.short(file), "tests": {}, "edges": []}, **more)
        at = os.path.join(tmp, seen.FILE)
        seen.save(r.project, {"contracts": {"test/T.t.sol:T": row("test/T.t.sol"), "test/Plain.t.sol:Plain": row("test/Plain.t.sol", more=[["readFile", "x"]]), "test/Old.t.sol:Old": {"hash": "0", "tests": {}}}})
        kept = seen.load(r.project)["contracts"]
        want("the files of a result, written and read again", (kept["test/T.t.sol:T"]["rests"], len(kept["test/T.t.sol:T"]["rests"]) > 5), (r.short("test/T.t.sol"), True))
        want("a load only a run showed, written and read again", (kept["test/Plain.t.sol:Plain"]["more"], "more" in kept["test/T.t.sol:T"], kept["test/Old.t.sol:Old"]["rests"]), ([["readFile", "x"]], False, ()))
        with open(at, encoding="utf-8") as fh:
            data = json.load(fh)
        want("each file stands once in the kept file", (len(data["files"]), all(isinstance(c.get("rests", ""), str) for c in data["contracts"].values())), (len({tuple(x) for x in data["files"]}), True))
        for name, change in (("no table of files", lambda d: d.pop("files")), ("a table that is a text", lambda d: d.update(files="x")), ("a number past the table", lambda d: d["contracts"]["test/T.t.sol:T"].update(rests="0,999999")),
                             ("words for numbers", lambda d: d["contracts"]["test/T.t.sol:T"].update(rests="a-b")), ("a list for numbers", lambda d: d["contracts"]["test/T.t.sol:T"].update(rests=[1])), ("rows of another shape", lambda d: d.update(files=[1, ["a"], None] * 9))):
            bent = json.loads(json.dumps(data))
            change(bent)
            with open(at, "w", encoding="utf-8") as fh:
                json.dump(bent, fh)
            got = seen.load(r.project)["contracts"].get("test/T.t.sol:T") or {}
            want(f"{name}: the result still counts by its hash, and what changed is not known", (r.current("test/T.t.sol", got), got.get("rests")), (True, () if name != "a number past the table" else got.get("rests")))
        bent = dict(data, contracts={k: dict(c, more="all") if k.startswith("test/Plain") else c for k, c in data["contracts"].items()})
        with open(at, "w", encoding="utf-8") as fh:
            json.dump(bent, fh)
        want("a load of another shape counts as one nothing is known of", seen.load(r.project)["contracts"]["test/Plain.t.sol:Plain"]["more"], [["ffi", ""]])
        # why a result is out of date
        had = row("test/T.t.sol")

        def why(path, change):
            was = p.read(path)
            new = change(was)
            os.remove(os.path.join(tmp, path)) if new is None else p.write(path, new)
            got = p.rests().why("test/T.t.sol", had)
            os.remove(os.path.join(tmp, path)) if was is None else p.write(path, was)
            return got
        want("why: nothing changed", why("test/README.md", touched("")), "")
        want("why: never run", r.why("test/T.t.sol", None), "never run")
        want("why: a contract changed", why("src/Lib.sol", touched("x.sol")), "`src/Lib.sol` changed")
        want("why: a file is gone", why("test/data/a.json", lambda t: None), "`test/data/a.json` is gone")
        want("why: it rests on one file more", why("test/T.t.sol", lambda t: t.replace('"test/data/a.json"', '"test/data/b.json"')), "`test/T.t.sol` changed, and 2 more")
        want("why: the compiler did not read it", r.why("test/Gone.t.sol", had), "the compiler did not read its file")
        want("why: a result that says nothing of its files", "did not write down" in r.why("test/T.t.sol", dict(had, hash="2:0", rests=())), True)


def seen_loading(want):
    """A run shows every load. One that was not read from the source is kept with the result, which then rests on everything."""
    text = lambda x: f"{32:064x}{len(x.encode()):064x}" + x.encode().hex()
    call = lambda sel, data, to=seen.VM: {"trace": {"address": to, "data": sel + data, "kind": "CALL"}}
    result = lambda *nodes: {"status": "Success", "traces": [["Setup", {"arena": [nodes[0]]}], ["Execution", {"arena": list(nodes[1:])}]]}
    read, code, ffi = ("0x" + s for s in ("60f9bb11", "8d1cc925", "89160467"))
    want("the loads of a run", seen.loaded(result(call(read, text("test/data/a.json")), call(code, text("App.sol:App")), call(ffi, text("ls")), call(read, text("no"), "0x" + "11" * 20), call("0x60f9bb12", text("no")))),
         {("readFile", "test/data/a.json"), ("getCode", "App.sol:App"), ("ffi", "")})
    want("a load whose name cannot be read", seen.loaded(result(call(read, text("abc")[:-1]))), {("ffi", "")})
    with tempfile.TemporaryDirectory(prefix="forkproof-selftest-") as tmp:
        p = Small(tmp, {"test/T.t.sol": test_file('  function test_a() public { vm.readFile("test/data/a.json"); vm.getCode("App.sol:App"); vm.exists("test/data/new.json"); }')})
        r = p.rests()
        miss = lambda *x: r.missed("test/T.t.sol", set(x))
        want("loads that were read from the source", miss(("readFile", "test/data/a.json"), ("readFile", tmp + "/test/data/a.json"), ("readFile", os.path.realpath(tmp) + "/./test/data/a.json"), ("getCode", "App.sol:App"), ("getCode", "src/App.sol"), ("exists", "test/data/new.json")), [])
        want("loads that were not", miss(("readFile", "test/data/b.json"), ("getCode", "Other.sol"), ("ffi", ""), ("readDir", "test/data"), ("readFile", "src/App.sol")),
             [["ffi", ""], ["getCode", "Other.sol"], ["readDir", "test/data"], ["readFile", "src/App.sol"], ["readFile", "test/data/b.json"]])
        more = [["readFile", "test/data/b.json"]]
        with tempfile.TemporaryDirectory(prefix="forkproof-selftest-") as two:
            q = Small(two, {"test/T.t.sol": test_file("  function test_a() public {}")}, TOML.replace('"./src"', '"test/data"').replace('"test" }', '"test/more" }'))
            got = {"hash": q.rests().of("test/T.t.sol", more), "more": more}
            want("such a result rests on every contract, whatever a test may read", [q.after(x, touched(x), lambda: q.rests().current("test/T.t.sol", got)) for x in ("src/Other.sol", "test/README.md")], [False, True])
        want("a run that loaded nothing", r.missed("test/T.t.sol", None), [])
        kept = {"hash": r.of("test/T.t.sol", more), "more": more, "rests": r.short("test/T.t.sol", more)}
        want("the hash with such a load", (kept["hash"] != r.of("test/T.t.sol"), r.current("test/T.t.sol", kept), r.current("test/T.t.sol", dict(kept, more=[]))), (True, True, False))
        p.write("test/README.md", "other words")
        want("such a result rests on everything", (p.rests().current("test/T.t.sol", kept), p.rests().why("test/T.t.sol", kept)), (False, "`test/README.md` changed"))
        p.write("test/L.t.sol", test_file('  function test_a() public { vm.readFile(vm.envString("X")); }').replace("contract T ", "contract L "))
        want("loads of a test that rests on everything", p.rests().missed("test/L.t.sol", {("readFile", "test/data/b.json"), ("readDir", "test")}), [])


if __name__ == "__main__":
    os.environ["FORKPROOF_CACHE"] = "off"
    found = []
    run(found)
    print("\n".join("FAIL  " + b for b in found) or "what a result rests on: passed")
