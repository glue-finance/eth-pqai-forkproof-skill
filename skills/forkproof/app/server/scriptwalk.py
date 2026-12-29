"""Which function of the project a test written in JavaScript, TypeScript or Python calls, followed from the text.

scripted.py finds the files; jsread.py and pyread.py turn them into rows. This module walks those rows the way the test would
run, without running anything: the code around the tests first, then the set-up of each block, then each test. On the way it
keeps what each name stands for (a contract, what deploys one, what a call gave back, a text, an object, a function) and
writes down every call of a contract.

A call is tied to a function of the project in one of three ways, and each test says which:

  typed    the thing it is called on was followed back to a contract of the project (`getContractFactory("Vault")`,
           `deployContract("Vault")`, `project.Vault.deploy`, `Vault__factory`, a fixture that gives one back)
  face     it was followed back to an interface that one contract of the project alone answers
  name     it could not be followed; only one function of the project and its tests has that name, and it takes as many arguments

When the name belongs to several functions the call is "one of" them: it is kept with its line and decides nothing. A thing
that was followed back to something else (a token of another package, an object of the test's own, a list) is no contract of
the project, whatever its methods are called.

A name this walk cannot follow is `UNK`, and stays so. Calls made in the set-up (`before`, `beforeEach`, `loadFixture`, a
fixture of pytest) are not the test's own. Each file is walked with a bound on its steps: a test the walk did not reach to its
end says so.
"""
import json
import os
import re

import jsread
import pyread
from jsread import Cls, Fn, Unreadable

# steps in one reading of a project, in one file, in one test; calls inside calls; values one name can have
STEPS, EACH_FILE, EACH_TEST, DEEP, WIDE = 12_000_000, 600_000, 60_000, 24, 8
TOO_LARGE = 2_000_000

UNK, EXT, NIL = ("unk",), ("ext",), ("nil",)                      # nobody knows what; surely no contract of the project; surely nothing
DESCRIBE = {"describe", "context", "suite", "xdescribe", "xcontext", "fdescribe", "contract"}
IT = {"it", "test", "specify", "xit", "fit", "xspecify"}
HOOKS = {"before", "beforeEach", "beforeAll", "setup", "suiteSetup"}
AFTER = {"after", "afterEach", "afterAll", "teardown", "suiteTeardown"}
TEST_PACKAGES = re.compile(r"^(?:mocha|vitest|jest|@jest/globals|node:test|bun:test|test)$")
KNOWN_PACKAGES = re.compile(r"^(?:node:.*|hardhat(?:[-/].*)?|@nomicfoundation/.*|@nomiclabs/.*|ethers(?:/.*)?|@ethersproject/.*|ethereum-waffle|@ethereum-waffle/.*|viem(?:/.*)?"
                            r"|chai(?:-.*)?|assert|fs|path|os|crypto|util|child_process|@openzeppelin/(?:test-helpers|hardhat-upgrades|truffle-upgrades|upgrades-core).*|web3(?:-.*)?|truffle.*"
                            r"|lodash.*|fast-check|bn\.js|bignumber\.js|dotenv.*|typescript|@noble/.*|merkletreejs|keccak256"
                            r"|ape(?:_\w+)?(?:\..*)?|brownie(?:\..*)?|boa(?:\..*)?|wake(?:\..*)?|web3\..*|eth_\w+(?:\..*)?|eth_tester(?:\..*)?|pytest|hypothesis(?:\..*)?|unittest(?:\..*)?|json|re|math|pathlib|typing|decimal)$")
# a package that runs contracts: only beside one of these, or beside a contract that was loaded, does a bare name count
CHAIN_PACKAGES = re.compile(r"^(?:hardhat(?:[-/].*)?|@nomicfoundation/.*|@nomiclabs/.*|ethereum-waffle|@ethereum-waffle/.*|@openzeppelin/(?:test-helpers|hardhat-upgrades|truffle-upgrades).*"
                            r"|truffle.*|@viem/anvil|prool.*|ganache.*|web3|ape(?:\..*)?|brownie(?:\..*)?|boa(?:\..*)?|wake(?:\..*)?|eth_tester(?:\..*)?|web3\..*)$")
PAGE_PACKAGES = re.compile(r"^(?:@testing-library/.*|react(?:[-/].*)?|vue(?:[-/].*)?|svelte(?:[-/].*)?|solid-js.*|preact.*|enzyme.*|cypress.*|@playwright/.*|playwright.*|jsdom.*|happy-dom.*|puppeteer.*|selenium.*|next(?:/.*)?|@angular/.*)$")

VIA = {"write", "read", "simulate", "callStatic", "functions", "methods", "estimateGas", "populateTransaction", "staticCall"}
TRIED = {"staticCall", "staticCallResult", "callStatic", "simulate", "estimateGas", "populateTransaction", "build_transaction", "buildTransaction", "call"}      # nothing stays changed
VIA_LOGS = {"getEvents", "events", "filters", "watchEvent", "createEventFilter"}
AFTER_NAME = {"staticCall", "send", "populateTransaction", "estimateGas", "call", "transact", "staticCallResult", "build_transaction", "buildTransaction", "delegateCall"}
OF = {"address", "target", "abi", "interface", "bytecode", "deployedBytecode", "contract_type", "contractName", "artifact", "receipt", "transactionHash", "getAddress", "getDeployedCode"}
FACTORIES = {"getContractFactory", "getFactory", "ContractFactory", "load_partial", "createInterface", "getInterface"}
MAKERS = re.compile(r"^(?:deploy\w*|\w+Deploy|\w*deployContract|getContract|getContractAt|get_contract|contractAt|getDeployedContract|upgradeProxy|upgradeBeacon|attach\w*|at|load|Contract|contract|clone|getContractInstance|forceImport)$")
NAMED_FOR_SURE = {"getContractFactory", "getContractAt", "deployContract", "readArtifact", "getArtifact"}
ARTIFACTS = {"readArtifact", "readArtifactSync", "getArtifact", "getArtifactSync", "getExtendedArtifact", "getOrNull"}
FILES = {"open", "read_text", "readFileSync", "readFile", "loads", "load", "parse", "Path"}
UNSURE = {"get", "at", "clone", "contract"}                                  # a list and a map have these too
FIXTURES = {"loadFixture", "createFixture", "setupFixture"}
REFUSES = {"revertedWithCustomError", "revertedWith", "reverted", "revertedWithPanic", "revertedWithoutReason", "revertedWithoutReasonString", "rejectedWith", "rejected", "rejects",
           "toThrow", "toThrowError", "throw", "throws", "Throw", "toBeRejected", "toBeRejectedWith", "revert", "revertWith", "revertWithCustomError",
           "revertWithCustomErrorWithArgs", "expectRevert", "expectCustomError", "expectRevertCustomError", "reverts", "fails", "raises", "must_revert", "expect_revert",
           "assertRaises", "assertRaisesRegex", "shouldFail", "unspecified", "toBeReverted", "toBeRevertedWith", "toBeRevertedWithCustomError"}
LOGS = {"emit", "emitWithArgs", "expectEvent", "eventEmitted", "inTransaction", "inLogs", "toEmit"}
# names a list, a map, a stream or a promise answers too: on a thing nobody followed they say nothing about a contract
COMMON = {"get", "set", "add", "delete", "has", "push", "pop", "shift", "call", "apply", "bind", "send", "then", "catch", "finally", "wait", "map", "filter", "find", "forEach", "log", "connect",
          "test", "exec", "join", "split", "slice", "includes", "keys", "values", "entries", "sort", "reduce", "toString", "open", "close", "start", "stop", "run", "next", "read", "write", "update",
          "append", "remove", "clear", "extend", "items", "format", "encode", "decode", "replace", "at", "from", "of", "length", "name", "reset", "load", "save", "create", "render", "click", "type",
          "emit", "on", "once", "off", "end", "resolve", "reject", "all", "assign", "match", "search", "trim", "concat", "fill", "every", "some", "index", "count", "insert", "copy", "mine", "increase"}
# what the languages and the tools give under a name of their own; any other name nobody declared is a thing nobody knows
PLAIN = {"Math", "Object", "JSON", "BigInt", "Number", "String", "Array", "Date", "console", "process", "Buffer", "Symbol", "Map", "Set", "WeakMap", "Boolean", "RegExp", "Error", "Promise", "parseInt",
         "parseFloat", "isNaN", "setTimeout", "setInterval", "clearTimeout", "Uint8Array", "TextEncoder", "TextDecoder", "structuredClone", "undefined", "NaN", "Infinity", "globalThis", "URL", "Reflect", "Proxy", "Intl",
         "print", "len", "range", "int", "str", "bytes", "float", "bool", "sum", "min", "max", "abs", "round", "sorted", "reversed", "enumerate", "zip", "isinstance", "hasattr", "getattr", "setattr", "hex", "open", "repr",
         "list", "dict", "set", "tuple", "Exception", "ValueError", "super", "type", "any", "all", "pow", "iter", "next", "map", "filter", "divmod", "object", "staticmethod", "classmethod", "property"}
TOOLS = {"ethers", "hre", "network", "web3", "artifacts", "config", "waffle", "upgrades", "deployments", "viem", "ignition", "expect", "chai", "assert", "require", "module", "exports", "vi", "jest", "fc", "getNamedAccounts",
         "project", "accounts", "chain", "networks", "interface", "ape", "brownie", "boa", "wake", "pytest", "helpers", "optimizedDeploy"} | DESCRIBE | IT | HOOKS | AFTER
NO_CONTRACT = re.compile(r"^(?:parse|format|hash|hex|keccak|sha|encode|decode|solidity|zero|toB|toU|toH|toN|toW|to_|from_|random|generate|privateKey|sign|recover|increase|setBalance|setCode|setNext|mine|snapshot|impersonate|stopImp"
                         r"|getSigner|getImpersonated|getAddress|getCreate|getWallet|getBlock|getBalance|getCode|getStorage|getTransaction|getPublicClient|getTestClient|getChain|getContractAddress|computeAddress|id$|isAddress|latest|provider)")
LIST_CALLS = {"map", "forEach", "filter", "flatMap", "find", "some", "every", "findLast", "findIndex", "reduce"}


class Enough(Exception):
    """The walk took as many steps as it may."""


# ── the contracts of the project ─────────────────────────────────────────────────────────────────────────────────────
_DECLARED = re.compile(r"\b(?:(abstract)\s+)?(contract|library|interface)\s+([A-Za-z_$][\w$]*)\s*(?:is\s+([^{;]*))?\{")
_FUNCTION = re.compile(r"\bfunction\s+([A-Za-z_$][\w$]*)\s*\(([^)]*)\)([^{;]*)([{;])|\b(receive|fallback)\s*\(([^)]*)\)([^{;]*)([{;])")
_SAID = re.compile(r"\b(event|error)\s+([A-Za-z_$][\w$]*)\s*\(")


class Book:
    """What the contracts of the project declare: from the text of the Solidity files, and, with an index, with the index's own
    numbers of the functions. Both name the same contracts, so the same tests are found with and without a compiler."""

    def __init__(self, project, index=None):
        self.all, self.short, self.errors, self.events = {}, {}, set(), set()
        if index:
            self._from_index(index)
        self._from_text(project)
        self.said = self.errors | self.events
        self.by_name = {}
        for c in self.all.values():
            for name, rows in c["fns"].items():
                for r in rows:
                    if r["done"] and c["kind"] != "interface":         # `$_mint`: what is internal, opened by the plugin hardhat-exposed
                        self.by_name.setdefault(name if r["open"] else "$" + name, []).append(r)
        self.names = set(self.by_name) | set(self.short)

    def _put(self, key, short, c):
        self.all[key] = c
        self.short.setdefault(short, []).append(key)

    def _from_index(self, index):
        fns, by_id = index["functions"], {c["id"]: k for k, c in index["contracts"].items() if c.get("id") is not None}
        for k, c in index["contracts"].items():
            if c["kind"] == "file":
                continue
            rows = {}
            for i in c["functions"]:
                f = fns.get(str(i))
                if f and f["kind"] != "modifier" and f["kind"] != "constructor":
                    rows.setdefault(f["name"] or f["kind"], []).append(
                        {"id": str(f["id"]), "n": len(f["params"]), "types": [p[0].split(" ")[0] for p in f["params"]], "where": f["where"], "open": f["visibility"] in ("public", "external"),
                         "quiet": f["mutability"] in ("view", "pure"), "done": f["implemented"], "in": k, "short": f["short"]})
            self._put(k, c.get("short") or k, {"key": k, "short": c.get("short") or k, "file": c["file"], "where": c["where"], "kind": c["kind"], "abstract": c["abstract"], "fns": rows,
                                               "line": [k] + [by_id[x] for x in (c.get("linear") or [])[1:] if x in by_id], "common": bool(c.get("standard"))})
        for d in index["decls"].values():
            if d["kind"] in ("error", "event"):
                (self.errors if d["kind"] == "error" else self.events).add(d["name"])

    def _from_text(self, project):
        import compiler
        known, bases = {(c["short"], c["file"]) for c in self.all.values()}, {}
        for path in dict.fromkeys(project.sources(project.src) + project.sources(project.test)):
            text = compiler._no_comments(project._read(os.path.join(project.root, path)) or "")
            for m in _SAID.finditer(text):
                (self.errors if m.group(1) == "error" else self.events).add(m.group(2))
            found = list(_DECLARED.finditer(text))
            for m, after in zip(found, found[1:] + [None]):
                short = m.group(3)
                if (short, path) in known:
                    continue
                key, rows = short if short not in self.all else f"{path}:{short}", {}
                for f in _FUNCTION.finditer(text, m.end(), after.start() if after else len(text)):
                    name, given, says, ends = f.group(1) or f.group(5), f.group(2) if f.group(1) else f.group(6), f.group(3) if f.group(1) else f.group(7), f.group(4) or f.group(8)
                    given = [p.split()[0] for p in given.split(",") if p.strip()]
                    rows.setdefault(name, []).append({"id": f"{path}:{short}.{name}({','.join(given)})", "n": len(given), "types": given, "where": "src" if project.in_src(path) else "test",
                                                      "open": bool(re.search(r"\b(?:public|external)\b", says)), "quiet": bool(re.search(r"\b(?:view|pure)\b", says)), "done": ends == "{",
                                                      "in": key, "short": f"{short}.{name}"})
                self._put(key, short, {"key": key, "short": short, "file": path, "where": "src" if project.in_src(path) else "test", "kind": m.group(2), "abstract": bool(m.group(1)), "fns": rows,
                                       "line": [key], "common": False})
                bases[key] = [re.split(r"[\s(]", b.strip())[0].split(".")[-1] for b in re.split(r",(?![^(]*\))", m.group(4) or "") if b.strip()]

        def line(key, met):
            out = [key]
            for b in reversed(bases.get(key, [])):
                for k in self.short.get(b, [])[:1]:
                    if k not in met:
                        out += [x for x in line(k, met | {k}) if x not in out] if k in bases else [x for x in self.all[k]["line"] if x not in out]
            return out
        for key in bases:
            self.all[key]["line"] = line(key, {key})

    def named(self, text, bare=True):
        """The contract a text names: `Vault`, `contracts/Vault.sol:Vault`, `out/Vault.sol/Vault.json`. None when it names none, or
        several of one name. `bare`: a word alone counts too."""
        got = self.among(text, bare)
        return got[0] if len(got) == 1 else None

    def among(self, text, bare=True):
        """Every contract such a text can name."""
        text = text.strip()
        path, _, last = text.rpartition(":") if ":" in text else ("", "", text)
        if not path:
            tail = re.split(r"[/\\]", last)[-1]
            word = re.sub(r"\.(?:json|sol|vy|abi|ts|js)$", "", tail)
            if word == last and not bare:
                return []
            last = word
        for name in (last, last[1:] if last.startswith("$") else last):          # `$Vault`: the plugin hardhat-exposed opens what is internal
            keys = self.short.get(name, [])
            near = [k for k in keys if path and (self.all[k]["file"] == path or self.all[k]["file"].endswith("/" + path))]
            if near or keys:
                return near or keys
        return []

    def own(self, key):
        return self.all[key]["where"] in ("src", "test")

    def says(self, name):
        return name in self.said

    def find(self, key, name, n=None, types=None):
        """The functions a call of `name` with `n` arguments runs on this contract: ("typed" | "face" | "of" | "else" | "", rows). "else": the
        contract has it, and it is not the project's own. "": it has none of that name."""
        c = self.all[key]
        inside = name.startswith("$") and name[1:] or ""
        met, rows = set(), []
        for k in c["line"]:
            for r in self.all[k]["fns"].get(name, []) + (self.all[k]["fns"].get(inside, []) if inside else []):
                if (r["open"] or inside) and (r["n"], tuple(r["types"])) not in met and (r["done"] or c["kind"] == "interface"):
                    met.add((r["n"], tuple(r["types"])))
                    rows.append(r)
        if not rows:
            return "", []
        fit = [r for r in rows if types is not None and [t.split(" ")[0] for t in r["types"]] == types] or (rows if n is None else [r for r in rows if r["n"] == n] or [r for r in rows if r["n"] == n - 1] or rows)
        if c["kind"] != "interface":
            own = [r for r in fit if r["where"] == "src"]
            return ("else", []) if not own else ("typed", own) if len(fit) == 1 else ("of", own)
        behind = {}
        for k, x in self.all.items():
            if x["kind"] == "contract" and not x["abstract"] and key in x["line"]:
                for r in self.find(k, name, n, types)[1] or [{"id": k, "where": "else"}]:
                    behind[r["id"]] = r
        own = [r for r in behind.values() if r["where"] == "src"]
        return ("else", []) if not own else ("face", own) if len(behind) == 1 and not c["common"] else ("of", own)

    def by_word(self, name, n):
        """The same for a thing nobody followed back to a contract: ("name" | "of" | "", rows)."""
        rows = {r["id"]: r for r in self.by_name.get(name, [])}
        own = [r for r in rows.values() if r["where"] == "src"]
        if not own:
            return "", []
        fits = n is None or own[0]["n"] in (n, n - 1)
        return ("name", own) if len(rows) == 1 and fits and name not in COMMON else ("of", own)


# ── what the walk holds ──────────────────────────────────────────────────────────────────────────────────────────────
class Obj:
    """An object of the test's own: what it holds, its class, and the contract its fields describe (`{ ...vault, functionName }`)."""
    __slots__ = ("fields", "cls", "speaks", "open")

    def __init__(self, fields=None, cls=None, open=False):
        self.fields, self.cls, self.speaks, self.open = fields if fields is not None else {}, cls, None, open      # open: it can hold more than was seen


class Env:
    __slots__ = ("vars", "up", "mod")

    def __init__(self, up, mod):
        self.vars, self.up, self.mod = {}, up, mod


class Call:
    """One call of a contract: the functions it runs, how it was tied, the ones it could be, whether the test expects it to be refused,
    and whether it was only written as data or tried without changing anything."""
    __slots__ = ("rows", "how", "could", "name", "keys", "own", "refused", "data", "deep", "quiet", "line")

    def __init__(self, rows=(), how="", could=(), name="", keys=(), own=False, deep=0, quiet=False, line=0):
        self.rows, self.how, self.could, self.name, self.keys, self.own, self.deep, self.quiet, self.line = list(rows), how, list(could), name, keys, own, deep, quiet, line
        self.refused = self.data = False


class Suite:
    __slots__ = ("title", "mod", "up", "hooks", "tests", "inner", "skip", "sometimes", "many")

    def __init__(self, title="", mod=None, up=None, skip=False, many=False):
        self.title, self.mod, self.up, self.hooks, self.tests, self.inner = title, mod, up, [], [], []
        self.skip = skip or bool(up and up.skip)
        self.sometimes, self.many = bool(up and up.sometimes), many or bool(up and up.many)


class Test:
    def __init__(self, mod, at, line, title):
        self.mod, self.at, self.line, self.title, self.under, self.says = mod, at, line, title, [], ""
        self.skip, self.sometimes, self.many, self.fuzz, self.walked, self.cut, self.idle = False, False, False, False, False, False, False
        self.calls, self.checks, self.expects, self.uses, self.named = [], [], {}, set(), set()
        self.root = None


class Mod:
    def __init__(self, path, lang):
        self.path, self.lang, self.rows, self.reader, self.sites, self.error = path, lang, [], None, [], ""
        self.env, self.suite, self.given, self.whole, self.stars, self.uses, self.packages = Env(None, self), Suite(mod=self), {}, None, [], [], []
        self.fixtures, self.text = {}, ""

    def line(self, at):
        return self.reader.line(at) if self.reader else at


class Frame:
    """What one statement mentions: the calls whose result it uses, the errors and events it names, whether it says `not`."""
    __slots__ = ("calls", "exact", "loose", "no")

    def __init__(self):
        self.calls, self.exact, self.loose, self.no = [], set(), set(), False


def join(values, each=False):
    """One name that can stand for several values: "all" when the test runs once for each of them, "any" when it is one of them."""
    out, values = [], list(values)
    if len(values) == 1 and values[0] is not None:
        return values[0]
    for v in values:
        for x in (v[1] if v is not None and v[0] in ("any", "all") else [v]):
            if v is not None and v[0] == "any":
                each = False
            if x is not None and x not in out:
                out.append(x)
    out = [x for x in out if x is not NIL] or out
    return UNK if not out else out[0] if len(out) == 1 else ("all" if each else "any", tuple(out[:WIDE]) + ((UNK,) if len(out) > WIDE else ()))


def _types(sig):
    """The argument types a signature names, `deposit(uint256,address)`, or None for a name alone."""
    return [t for t in sig[sig.index("(") + 1:].rstrip(")").split(",") if t] if "(" in sig and "((" not in sig and ",(" not in sig else None


def options(v):
    return v[1] if v[0] in ("any", "all") else (v,)


class Walk:
    def __init__(self, project, book):
        self.project, self.book, self.root = project, book, os.path.realpath(project.root)
        self.mods, self.tests, self.steps, self.limit, self.most, self.loads = {}, {}, 0, 0, 0, {}
        self.sets, self.put_up = {}, []                              # the set-ups that deploy or load a contract, by their place; each contract as it is made
        self.log, self.suite, self.cur, self.setup, self.deep, self.args_deep, self.fork = [], None, None, 0, 0, 0, 0
        self.frames, self.calls, self.made, self.running, self.this, self.file, self.paths = [], [], set(), [], None, None, None

    # ── files ──
    def load(self, path):
        """The module of a file of the project, read and its own rows walked once, or None when there is no such file."""
        if path in self.mods:
            return self.mods[path]
        full = os.path.join(self.root, path)
        lang = "py" if path.endswith(".py") else "js"
        try:
            size = os.path.getsize(full)
            mod = self.mods[path] = Mod(path, lang)
            if size > TOO_LARGE:
                mod.error = "large"
                return mod
            with open(full, encoding="utf-8", errors="replace", newline="") as fh:
                mod.text = fh.read()
        except OSError:
            self.mods[path] = None
            return None
        try:
            if lang == "py":
                mod.rows, mod.sites = pyread.read(mod.text)
            else:
                mod.reader = jsread.Reader(mod.text)
                mod.rows = mod.reader.rows()
                mod.sites = mod.reader.sites()
        except Unreadable as e:
            mod.error, mod.rows = str(e), []
            return mod
        except RecursionError:
            mod.error, mod.rows = "its brackets stand too deep in one another", []
            return mod
        kept = (self.log, self.suite, self.cur, self.setup, self.args_deep, self.fork, self.frames, self.calls, self.this, self.running)
        self.log, self.suite, self.cur, self.setup, self.args_deep, self.fork, self.frames, self.calls, self.running = [], mod.suite, None, 1, 0, 0, [], [], []
        self.this = Obj(open=True)
        try:
            self.rows(mod.rows, mod.env)
        finally:
            self.log, self.suite, self.cur, self.setup, self.args_deep, self.fork, self.frames, self.calls, self.this, self.running = kept
        return mod

    def place(self, spec, mod):
        """The file of the project an import names, or None."""
        here = os.path.dirname(mod.path)
        if mod.lang == "py":
            dots = len(spec) - len(spec.lstrip("."))
            tail = spec.lstrip(".").replace(".", "/")
            tops = [os.path.normpath(os.path.join(here, *[".."] * (dots - 1)))] if dots else ["", here]
            for top in tops:
                for end in (".py", "/__init__.py"):
                    p = os.path.normpath(os.path.join(top, tail) + end if tail else os.path.join(top, "__init__.py")).replace(os.sep, "/")
                    if self._is_ours(p):
                        return p
            return None
        tries = [os.path.join(here, spec)] if spec.startswith(".") else [spec.lstrip("/")] + self._aliased(spec)
        for t in tries:
            p = os.path.normpath(t).replace(os.sep, "/")
            stem = re.sub(r"\.[mc]?js$", "", p)
            for q in [p] + [stem + e for e in (".ts", ".mts", ".cts", ".js", ".mjs", ".cjs")] + [p + e for e in (".ts", ".js", ".mjs", ".cjs", ".mts", ".cts", ".json", "/index.ts", "/index.js", "/index.mjs", "/index.cjs")]:
                if self._is_ours(q):
                    return q
        return None

    def _is_ours(self, path):
        return not path.startswith(("..", "/")) and "node_modules" not in path.split("/") and path.endswith((".js", ".ts", ".mjs", ".cjs", ".mts", ".cts", ".py", ".json")) \
            and os.path.isfile(os.path.join(self.root, path)) and os.path.realpath(os.path.join(self.root, path)).startswith(self.root + os.sep)

    def _aliased(self, spec):
        """What the `paths` and the `baseUrl` of a tsconfig.json make of an import."""
        if self.paths is None:
            self.paths = []
            text = self.project._read(os.path.join(self.root, "tsconfig.json")) or ""
            text = re.sub(r'("(?:[^"\\\n]|\\.)*")|//[^\n]*|/\*.*?\*/', lambda m: m.group(1) or "", text, flags=re.S)
            try:
                opts = (json.loads(re.sub(r",(\s*[}\]])", r"\1", text)) or {}).get("compilerOptions") or {}
                base = str(opts.get("baseUrl") or ".")
                for k, to in (opts.get("paths") or {}).items():
                    self.paths += [(k, os.path.join(base, t)) for t in to if isinstance(t, str)]
                if opts.get("baseUrl"):
                    self.paths.append(("*", os.path.join(base, "*")))
            except (ValueError, AttributeError, TypeError):
                pass
        out = []
        for k, to in self.paths:
            head, star, tail = k.partition("*")
            if spec == k or star and spec.startswith(head) and spec.endswith(tail) and len(spec) >= len(head) + len(tail):
                out.append(to.replace("*", spec[len(head):len(spec) - len(tail)] if star else ""))
        return out

    # ── one file of tests ──
    def walk_file(self, path):
        """Walk every test of a file. What it finds stands in `self.tests`, and the contracts it loads in `self.loads`."""
        def walk():
            mod = self.load(path)
            if mod is not None and not mod.error:
                self.file = mod
                self._python(mod) if mod.lang == "py" else self._suite(mod.suite)
        self._bounded(walk)
        if any(self.made):
            self.loads[path] = {k for k in self.made if k}
        return self.mods.get(path)

    def walk_idle(self, path):
        """The tests that stand in a function no file of tests was seen to call: they are walked too, with nothing known of what the
        function is given, and say so."""
        mod = self.mods.get(path)
        if mod is None or mod.error or mod.lang == "py":
            return
        left = {at for at, *_ in mod.sites} - {at for p, at in self.tests if p == mod.path}

        def walk(fn):
            self.file, suite = mod, Suite(mod=mod)
            self.suite, self.setup, self.this, before = suite, 1, Obj(open=True), set(self.tests)
            self.call_fn(fn, [UNK] * 6, {}, self.this)
            self.setup = 0
            self._suite(suite)
            for k in set(self.tests) - before:
                self.tests[k].idle = True
        for v in list(mod.env.vars.values()):
            if left and v is not None and v[0] == "fn" and v[1].rows and any(v[1].at <= at <= v[1].end for at in left):
                self._bounded(lambda v=v: walk(v))
                left -= {at for p, at in self.tests if p == mod.path}

    def _bounded(self, walk):
        """Walk with a bound on the steps and on the depth, and leave every name as it was before."""
        self.most = self.limit = min(self.steps + EACH_FILE, STEPS)
        self.made, self.log, self.suite, self.this = set(), [], None, None
        try:
            walk()
        except (Enough, RecursionError):
            pass
        finally:
            self._undo(0)
            self.cur, self.setup, self.deep, self.args_deep, self.fork, self.frames, self.calls, self.running = None, 0, 0, 0, 0, [], [], []

    def _setting(self, fn, run, name=""):
        """Run a set-up, and keep its place and the contracts it makes."""
        n, got = len(self.put_up), run()
        keys = set(self.put_up[n:])
        if keys and fn[0] == "fn" and len(self.sets) < 400:
            mod = fn[2].mod
            self.sets.setdefault((mod.path, mod.line(fn[1].at)), (name or fn[1].name, set()))[1].update(keys)
        return got

    def _undo(self, mark):
        while len(self.log) > mark:
            d, k, old = self.log.pop()
            if old is self:
                d.pop(k, None)
            else:
                d[k] = old

    def put(self, d, k, v):
        self.log.append((d, k, d.get(k, self)))
        d[k] = v

    def _suite(self, suite, this=None):
        """The set-up of a block, then its tests, then the blocks inside it, each from the state the set-up left."""
        this = this or Obj(open=True)
        mark = len(self.log)
        self.setup += 1
        try:
            for _, fn in sorted(suite.hooks, key=lambda h: h[0] != "before"):
                self.suite, self.this = suite, this
                self._setting(fn, lambda: self._run(fn, [UNK], this))
        finally:
            self.setup -= 1
        for title, fn, at, how in suite.tests:
            here = len(self.log)
            self._test(suite, title, fn, at, how, this)
            self._undo(here)
        for inner in suite.inner:
            here = len(self.log)
            self._suite(inner, this)
            self._undo(here)
        self._undo(mark)

    def _test(self, suite, title, fn, at, how, this):
        mod = how["mod"]
        key = (mod.path, at)
        t = self.tests.get(key)
        if t is None:
            t = self.tests[key] = Test(mod, at, mod.line(at), title)
        if not t.under:
            s = suite
            while s is not None:
                if s.title and s.mod is mod:
                    t.under.insert(0, s.title)
                s = s.up
        t.root = t.root or self.file
        t.many = t.many or how.get("many", False) or suite.many
        t.sometimes = t.sometimes or how.get("sometimes", False) or suite.sometimes
        if how.get("skip") or suite.skip or fn is None:
            t.skip = t.skip or not t.walked
            return
        t.skip, t.walked = False, True
        kept = (self.cur, self.setup, self.args_deep, self.fork, self.frames, self.calls, self.suite, self.this)
        self.cur, self.setup, self.args_deep, self.fork, self.frames, self.calls, self.suite, self.this = t, 0, 0, 0, [], [], suite, this
        n, deep, running = len(t.calls), self.deep, len(self.running)
        self.limit = min(self.steps + EACH_TEST, self.most)
        try:
            self._run(fn, how.get("args") or [UNK, UNK, UNK], this)
        except (Enough, RecursionError):
            t.cut = True
            if self.steps >= self.most:
                raise Enough()
        finally:
            self.cur, self.setup, self.args_deep, self.fork, self.frames, self.calls, self.suite, self.this = kept
            self.deep, self.limit = deep, self.most
            del self.running[running:]
            t.uses |= self.made
            del t.calls[n + 4000:]

    def _run(self, fn, args, this):
        for f in options(fn):
            if f[0] == "fn":
                self.call_fn(f, args, {}, this)
            elif f[0] in ("nat", "pkg", "unk", "ext", "obj"):
                pass

    # ── Python: its tests, its fixtures ──
    def _python(self, mod):
        skipped = any(self._marks(m, "skip") for m in self._module_marks(mod))
        classes = {}
        for line, name, inside, says in mod.sites:
            key = (mod.path, line)
            t = self.tests[key] = Test(mod, line, line, name)
            t.under, t.says, t.root = list(inside), says.split("\n\n")[0].replace("\n", " ").strip(), mod
            cls = None
            env = mod.env
            for c in inside:
                v = (env.vars.get(c) if cls is None else None) or UNK
                cls = v[1] if v[0] == "cls" else None
            fn = cls.methods.get(name) if cls else (mod.env.vars.get(name) or UNK)[1] if (mod.env.vars.get(name) or UNK)[0] == "fn" else None
            if fn is None or fn.at != line and not any(True for _ in fn.marks):
                fn = next((r[1] for r in self._all_fns(mod.rows) if r[1].name == name and r[1].at == line), fn)
            if fn is None:
                continue
            marks = list(fn.marks) + (list(cls.marks) if cls else [])
            t.skip = skipped or any(self._marks(m, "skip") or self._marks(m, "xfail") for m in marks)
            t.sometimes = any(self._marks(m, "skipif") or self._marks(m, "skipIf") or self._marks(m, "skipUnless") for m in marks)
            t.many = any(self._marks(m, "parametrize") for m in marks)
            t.fuzz = any(pyread.dotted(m).split(".")[-1] == "given" for m in marks)
            if t.skip:
                continue
            t.walked = True
            self.setup, self.suite, self.this, me, here = 1, Suite(mod=mod), Obj(open=True), None, len(self.log)
            if cls:
                me = Obj(cls=("cls", cls, mod.env))
                for n, node, _ in cls.fields:
                    me.fields[n] = self.ev(node, mod.env) if node is not None else UNK
                for n in ("setup_class", "setUpClass", "setup_method", "setUp", "asyncSetUp"):
                    if n in cls.methods:
                        self.call_fn(("fn", cls.methods[n], mod.env, None), [("obj", me)], {}, None)
                for n, (f, c) in mod.fixtures.items():
                    if c is cls and any("autouse" in str(m) for m in f.marks):
                        self._fixture(n, mod, cls, me, 0)
            args = {}
            for to, default, _, _, rest in fn.params[1 if cls else 0:]:
                if not rest:
                    args[to[1]] = self._fixture(to[1], mod, cls, me, 0) if default is None else UNK
            self.cur, self.setup, self.frames, self.calls = t, 0, [], []
            self.limit = min(self.steps + EACH_TEST, self.most)
            try:
                self.call_fn(("fn", fn, mod.env, None), [("obj", me)] if cls else [], args, None)
            except (Enough, RecursionError):
                t.cut = True
                if self.steps >= self.most:
                    raise Enough()
            finally:
                self.cur, self.limit, self.deep = None, self.most, 0
                self.running, self.fork, self.args_deep = [], 0, 0
                t.uses |= self.made
                self._undo(here)

    @staticmethod
    def _marks(node, word):
        d = pyread.dotted(node)
        return d.split(".")[-1] == word and (d == word or d.startswith(("pytest.", "mark.", "unittest.")))

    @staticmethod
    def _module_marks(mod):
        for r in mod.rows:
            if r[0] == "let" and r[1][0] == "n" and r[1][1] == "pytestmark" and r[2]:
                for m in r[2][1] if r[2][0] == "l" else [r[2]]:
                    yield m

    @staticmethod
    def _all_fns(rows):
        for r in rows:
            if r[0] == "fn":
                yield r
            elif r[0] in ("if", "try"):
                for x in r[1:]:
                    if isinstance(x, list):
                        yield from Walk._all_fns(x)
            elif r[0] == "cl":
                for f in r[1].methods.values():
                    yield ("fn", f)

    def _fixture(self, name, mod, cls, me, deep):
        """What a fixture of pytest gives: from the class, from the file, from the `conftest.py` files above it."""
        if deep > 12:
            return UNK
        at, homes = os.path.dirname(mod.path), [mod]
        while True:
            conf = os.path.normpath(os.path.join(at, "conftest.py")).replace(os.sep, "/")
            if conf != mod.path and self._is_ours(conf):
                homes.append(self.load(conf))
            if not at:
                break
            at = os.path.dirname(at)
        for home in homes:
            f, owner = home.fixtures.get(name, (None, None)) if home and not home.error else (None, None)
            if f is None or owner is not None and owner is not cls:
                continue
            if name in self.running:
                continue                                         # a fixture that takes one of its own name from above
            self.running.append(name)
            self.setup += 1
            try:
                args = {to[1]: self._fixture(to[1], home, cls if owner else None, me if owner else None, deep + 1) for to, default, _, _, rest in f.params[1 if owner else 0:] if not rest}
                fn = ("fn", f, home.env, None)
                return self._setting(fn, lambda: self.call_fn(fn, [("obj", me)] if owner else [], args, None), name)
            finally:
                self.setup -= 1
                self.running.remove(name)
        key = self.book.named(name) if name[:1].isupper() else None       # Brownie gives each contract a fixture of its own name
        return ("fac", key) if key else ("nat", name) if name in ("project", "accounts", "chain", "networks", "interface", "w3", "monkeypatch") else UNK

    # ── statements ──
    def step(self, n=1):
        self.steps += n
        if self.steps > self.limit and self.limit:
            raise Enough()

    def rows(self, rows, env):
        for r in rows:                                               # a function can be called above the line that declares it
            if r[0] == "fn":
                self.put(env.vars, r[1].name, ("fn", r[1], env, None))
                if env.mod.lang == "py":
                    mark = next((m for m in r[1].marks if pyread.dotted(m).split(".")[-1] == "fixture"), None)
                    if mark is not None:
                        called = next((a[2][1] for a in (mark[2] if mark[0] == "c" else []) if a[0] == "kw" and a[1] == "name" and a[2][0] == "s"), r[1].name)
                        env.mod.fixtures[called] = (r[1], None)
        for r in rows:
            self.row(r, env)

    def row(self, r, env):
        k = r[0]
        self.step()
        if k == "e" or k == "assert" or k == "throw":
            self.frames.append(Frame())
            try:
                self.ev(r[1], env)
            finally:
                self._close(self.frames.pop())
        elif k == "let":
            self.frames.append(Frame())
            try:
                v = self.ev(r[2], env) if r[2] is not None else None
            finally:
                self._close(self.frames.pop())
            self.bind(r[1], v, env, env.mod.lang == "js" or r[1][0] in ("n", "l"), r[3])
        elif k == "ret":
            self.frames.append(Frame())
            try:
                v = self.ev(r[1], env)
            finally:
                self._close(self.frames.pop())
            if self.running and isinstance(self.running[-1], list):
                self.running[-1].append(v)
        elif k == "cl":
            v = ("cls", r[1], env)
            self.put(env.vars, r[1].name, v)
            if env.mod.lang == "py":
                for name, f in r[1].methods.items():
                    if any(pyread.dotted(m).split(".")[-1] == "fixture" for m in f.marks):
                        env.mod.fixtures[name] = (f, r[1])
        elif k == "block":
            self.rows(r[1], Env(env, env.mod) if env.mod.lang == "js" else env)
        elif k == "if":
            self.ev(r[1], env)
            self.fork += 1
            for part in (r[2], r[3]):
                self.rows(part, env)
            self.fork -= 1
        elif k == "for":
            over = self.ev(r[2], env)
            inside = Env(env, env.mod) if env.mod.lang == "js" else env
            if r[1] is not None:
                self.bind(r[1], self.items(over), inside, True, "")
            many = self.suite is not None and self.cur is None and not self.suite.many
            if many:
                self.suite.many = True
            self.rows(r[3], inside)
            if many:
                self.suite.many = False
        elif k == "try":
            self._try(r, env)
        elif k == "with":
            self._with(r, env)
        elif k == "imp":
            self._import(r, env)
        elif k == "exp":
            self._export(r, env)

    def _close(self, f):
        """The end of a statement. One that uses what a single call gave back and names an event or an error, says what that
        call did."""
        if self.cur is None or f.no:
            return
        acts = [c for c in f.calls if not c.quiet]
        if f.exact and len({id(c) for c in acts}) == 1:
            self.expect(acts[0], f.exact)
        elif self.frames and (f.exact or acts):                      # a callback inside a statement: its words belong to the statement
            up = self.frames[-1]
            up.exact |= f.exact
            up.calls += acts

    def expect(self, call, names):
        """The test looks at what this call did, and names these."""
        if self.cur is None:
            return
        for r in call.rows:
            if names:
                self.cur.expects.setdefault(r["id"], set()).update(names)
            if not call.own:
                self.cur.checks.append(r["id"])

    def _try(self, r, env):
        start = len(self.calls)
        js = env.mod.lang == "js"
        self.rows(r[1], Env(env, env.mod) if js else env)
        one = self._one(start)
        inside = Env(env, env.mod) if js else env
        if r[2] is not None:
            self.bind(r[2], ("tx", one) if one else UNK, inside, True, "")
        last = r[1][-1] if r[1] else None
        fails = last and (last[0] == "throw" or last[0] == "e" and last[1][0] == "c" and pyread.dotted(last[1]).split(".")[-1] in ("fail", "ok", "assert"))
        had = {k: set(v) for k, v in self.cur.expects.items()} if self.cur else {}
        self.rows(r[3], inside)
        if one and self.cur and (fails or any(self.cur.expects.get(x["id"], set()) != had.get(x["id"], set()) for x in one.rows)):
            one.refused = True
        self.rows(r[4], env)

    def _one(self, start, deep=None):
        """The one call that changes something among those made since `start`, or None when there are none or several. A call written
        inside the arguments of another is not asked about."""
        deep = self.args_deep if deep is None else deep
        got = [c for c in self.calls[start:] if c.deep <= deep]
        got = [c for c in got if not c.quiet] or got
        return got[-1] if got and len({(tuple(x["id"] for x in c.rows), c.name) for c in got}) == 1 else None

    def _with(self, r, env):
        refuses, names = False, set()
        for node, to in r[1]:
            self.frames.append(Frame())
            word = pyread.dotted(node).split(".")[-1]
            v = self.ev(node, env)
            f = self.frames.pop()
            if word in REFUSES:
                refuses = True
                names |= f.loose
            if to is not None:
                self.bind(to, v, env, True, "")
        start = len(self.calls)
        self.rows(r[2], env)
        if refuses:
            one = self._one(start)
            if one:
                one.refused = True
                self.expect(one, names & self.book.errors)
            else:
                for c in self.calls[start:]:                         # one of them is refused, and which one is not known
                    c.refused = True

    # ── imports and exports ──
    def _import(self, r, env):
        _, names, spec, at = r
        mod = env.mod
        if isinstance(spec, list):                                  # `import ape, tests.helpers as h`
            for (here, there), whole in zip(names, spec):
                v = self._module(whole, mod)
                self.put(env.vars, here, v if there == "*" or "." not in whole else ("nat", here) if v[0] == "nat" else UNK)
            return
        v = self._module(spec, mod)
        for here, there in names:
            if here == "*":
                if v[0] == "mod":
                    for n, x in v[1].env.vars.items():
                        self.put(env.vars, n, x if x is not None else UNK)
                elif spec.startswith(("brownie", "pytypes")):
                    for n in self.book.short:
                        k = self.book.named(n)
                        if k and self.book.own(k):
                            self.put(env.vars, n, ("fac", k))
                continue
            self.put(env.vars, here, v if there == "*" else self._from(v, there, spec, mod))

    def _module(self, spec, mod):
        """What an import of this name gives."""
        path = self.place(spec, mod) if spec else None
        if path and path.endswith(".json"):
            k = self.book.named(path, bare=False)
            return ("of", k) if k else UNK
        if path:
            m = self.load(path)
            if m is None or m.error:
                return UNK
            mod.uses.append(m)
            if m.whole is not None:
                return m.whole
            return ("mod", m)
        mod.packages.append(spec)
        k = self.book.named(spec, bare=False) if re.search(r"\.(?:json|sol)$", spec) else None
        if k:
            return ("of", k)
        if TEST_PACKAGES.match(spec):
            return ("nat", "") if spec != "node:test" else ("nat", "test")
        if mod.lang == "py" and not spec.startswith("."):
            return ("nat", spec.split(".")[0] if "." not in spec else spec)
        return ("nat", "") if KNOWN_PACKAGES.match(spec) else UNK if spec.startswith((".", "/")) else ("pkg", spec)

    def _from(self, v, name, spec, mod):
        word = re.match(r"^(\w+?)__factory$", name)
        k = self.book.named(word.group(1)) if word else None
        if k:
            return ("tcf", k)
        if v[0] == "mod":
            return self.given(v[1], name)
        if v[0] in ("of", "obj"):
            return v if name in ("default", "abi", "bytecode") and v[0] == "of" else self.attr(v, name, None)
        if v[0] in ("nat", "pkg"):
            if mod.lang == "py":
                k = self.book.named(name) if spec.startswith(("brownie", "pytypes")) else None
                return ("fac", k) if k else ("nat", name) if KNOWN_PACKAGES.match(spec) else ("pkg", spec)
            if v[0] == "nat":
                return ("nat", "test" if name in ("default", "test") and spec == "node:test" else {"chai": "chai"}.get(spec, spec.split(":")[-1].split("/")[0]) if name == "default" else name)
            return ("pkg", spec)
        return UNK

    def given(self, mod, name, deep=0):
        """What a module of the project gives under a name."""
        if name in mod.given:
            here = mod.given[name]
            v = mod.env.vars.get(here) if isinstance(here, str) else here
            return v if v is not None else UNK
        if mod.whole is not None:
            return self.attr(mod.whole, name, None)
        for other in mod.stars if deep < 8 else []:
            v = self.given(other, name, deep + 1)
            if v is not UNK:
                return v
        if mod.lang == "py":
            v = mod.env.vars.get(name)
            return v if v is not None else UNK
        return UNK

    def _export(self, r, env):
        _, names, spec = r
        mod = env.mod
        v = self._module(spec, mod) if spec is not None else None
        for here, there in names:
            if spec is None:
                mod.given[there] = here
            elif here == "*" and there == "*":
                if v[0] == "mod":
                    mod.stars.append(v[1])
            else:
                mod.given[there] = v if here == "*" else self._from(v, here, spec, mod)

    # ── names and values ──
    def bind(self, to, v, env, new, typ=""):
        k = to[0]
        if k == "n":
            if typ and (v is None or v[0] == "unk"):
                key = self.book.named(typ)
                if key and self.book.all[key]["kind"] != "library":
                    v = ("inst", key)
            home = env
            if not new:
                while home is not None and to[1] not in home.vars:
                    home = home.up
                if home is None:
                    home = env.mod.env
            old = home.vars.get(to[1])
            if old is not None and v is not None and not (new and env.mod.lang == "js"):
                if v[0] == "unk" and old[0] == "inst":
                    v = old                                          # `let vault: Vault` and a value nobody could follow
                elif self.fork and old != v and old[0] != "unk":
                    v = join([old, v])
            self.put(home.vars, to[1], v)
        elif k == "o":
            taken = [key for key, _ in to[1] if key]
            for key, node in to[1]:
                if key is None:
                    self.bind(node[1] if node[0] == "spread" else node, v or UNK, env, new)
                    continue
                self.bind(node, self.attr(v or UNK, key, None), env, new)
        elif k == "l":
            for i, node in enumerate(to[1]):
                if node[0] == "spread":
                    self.bind(node[1], ("list", (self.items(v or UNK),)), env, new)
                elif node[0] != "x":
                    self.bind(node, self.at(v or UNK, i), env, new)
        elif k == "=":
            self.bind(to[1], v if v is not None and v[0] != "unk" else self.ev(to[2], env), env, new)
        elif k == "as":
            self.bind(to[1], v, env, new)
        elif k == "spread":
            self.bind(to[1], UNK, env, new)
        elif k == "a":
            self._store(self.ev(to[1], env), to[2], v or UNK, env)
        elif k == "i":
            key, thing = self.ev(to[2], env), self.ev(to[1], env)
            if key[0] == "str":
                self._store(thing, key[1], v or UNK, env)
            for x in options(thing):
                if x[0] == "obj" and key[0] != "str":                 # `contracts[name] = ...`: it holds something under a name nobody knows
                    x[1].open = True

    def _store(self, thing, name, v, env):
        if thing[0] == "obj":
            old = thing[1].fields.get(name)
            if self.fork and old is not None and old != v and old[0] != "unk":
                v = join([old, v])
            self.put(thing[1].fields, name, v)
        elif thing == ("nat", "module") and name == "exports":
            env.mod.whole = v
        elif thing in (("nat", "exports"), ("nat", "module.exports")):
            env.mod.given[name] = v

    def look(self, name, env):
        e = env
        while e is not None:
            if name in e.vars:
                v = e.vars[name]
                return v if v is not None else UNK
            e = e.up
        m = re.match(r"^(\w+?)__factory$", name)
        k = self.book.named(m.group(1)) if m else None
        return ("tcf", k) if k else ("nat", name) if name in PLAIN or name in TOOLS else UNK

    def items(self, v):
        """One item of a list, as a loop meets them all."""
        out = []
        for x in options(v):
            if x[0] == "list":
                out += list(x[1])
            elif x[0] == "tx":
                out.append(x)
            else:
                out.append(UNK)
        return join(out, each=v[0] != "any") if out else UNK

    def at(self, v, i):
        out = []
        for x in options(v):
            out.append(x[1][i] if x[0] == "list" and i < len(x[1]) else x if x[0] in ("tx", "fac") else UNK)
        return join(out, each=v[0] == "all")

    def attr(self, v, name, env):
        """`v.name`, not called."""
        k = v[0]
        if k in ("any", "all"):
            return join([self.attr(x, name, env) for x in v[1]], each=k == "all")
        if k == "obj":
            o = v[1]
            if name in o.fields:
                return o.fields[name]
            cls, n = o.cls, 0
            while cls is not None and cls[0] == "cls" and n < 8:
                f = cls[1].methods.get(name)
                if f is not None:
                    fn = ("fn", f, cls[2], v)
                    return self.call_fn(fn, [], {}, o) if f.kind == "get" else fn
                cls, n = self.ev(cls[1].base, cls[2]) if cls[1].base is not None else None, n + 1
            if o.speaks and name in OF:
                return ("of", o.speaks)
            return UNK if o.cls is not None or o.open else NIL
        if k == "list":
            return EXT if name == "length" else UNK
        if k in ("inst", "fac", "tcf", "of"):
            if self.book.says(name) and self.book.find(v[1], name)[0] == "":
                self._mention(name)
                return ("said", name, v[1])
            if k == "inst":
                if self.book.find(v[1], name)[0]:
                    return ("meth", v, name)
                if name in VIA or name in VIA_LOGS:
                    return ("via", v, name)
                return ("of", v[1]) if name in OF else ("tx", Call()) if name == "deploymentTransaction" else EXT
            if k == "of":
                return v if name not in VIA_LOGS else ("via", ("inst", v[1]), name)
            return ("of", v[1]) if name in OF else ("via", ("inst", v[1]), name) if name in VIA_LOGS else EXT
        if k == "via":
            if v[2] in VIA_LOGS or self.book.says(name) and not self.book.by_name.get(name):
                self._mention(name)
                return ("said", name, v[1][1] if len(v[1]) > 1 else "")
            return ("meth", v[1], name, v[2])
        if k == "meth":
            return v
        if k == "tx":
            return ("exp", [v[1]], False, False) if name == "should" else v
        if k == "exp":
            if name in ("not", "never"):
                return ("exp", v[1], not v[2], v[3])
            if name in REFUSES and name not in ("rejects",):
                return self._matched(v, name, set(), set())
            if name == "rejects":
                self._refused(v[1], v[2])
            return v
        if k == "mod":
            return self.given(v[1], name)
        if k == "nat":
            key = self.book.named(name) if name[:1].isupper() and (v[1] in ("project", "ape.project") or v[1].startswith(("project.", "interface")) or v[1] in ("brownie", "pytypes")) else None
            if key and self.book.own(key):
                return ("fac", key)
            m = re.match(r"^(\w+?)__factory$", name)
            key = self.book.named(m.group(1)) if m else None
            return ("tcf", key) if key else ("nat", f"{v[1]}.{name}" if v[1] else name)
        if k == "cls":
            f = v[1].methods.get(name)
            if f is not None:
                return ("fn", f, v[2], v)
            node = next((x for n, x, _ in v[1].fields if n == name and x is not None), None)
            return self.ev(node, v[2]) if node is not None else UNK
        if k == "unk":
            m = re.match(r"^(\w+?)__factory$", name)
            key = self.book.named(m.group(1)) if m else None
            return ("tcf", key) if key else ("via", UNK, name) if name in VIA or name in VIA_LOGS else UNK
        return v if k == "pkg" else EXT

    def _mention(self, name):
        if self.cur is not None and not self.setup:
            self.cur.named.add(name)
        if self.frames:
            self.frames[-1].exact.add(name)
            self.frames[-1].loose.add(name)

    # ── expressions ──
    def ev(self, node, env):
        self.steps += 1
        if self.steps > self.limit and self.limit:
            raise Enough()
        k = node[0]
        if k == "n":
            if node[1] == "this":
                return self._this(env)
            v = self.look(node[1], env)
            if v[0] == "tx" and self.frames:
                self.frames[-1].calls.append(v[1])
            return v
        if k == "a":
            v = self.attr(self.ev(node[1], env), node[2], env)
            if v[0] == "tx" and self.frames:
                self.frames[-1].calls.append(v[1])
            return v
        if k == "c":
            return self.call(node, env)
        if k == "s":
            self._words(node[1])
            return ("str", node[1])
        if k == "f":
            return ("fn", node[1], env, None)
        if k == "o":
            return self._object(node, env)
        if k == "l":
            return ("list", tuple(x for n in node[1] for x in ((self.ev(n, env),) if n[0] != "spread" else self._spread(n, env))))
        if k == "i":
            v, key = self.ev(node[1], env), self.ev(node[2], env)
            if key[0] == "num":
                return self.at(v, key[1]) if key[1] >= 0 else self.items(v)
            if key[0] == "str":
                if v[0] in ("tx", "list", "unk", "ext", "nat", "pkg"):
                    named = self.book.named(key[1], bare=False) if v[0] != "tx" else None
                    return ("of", named) if named else v if v[0] in ("tx", "unk") else UNK
                return self.attr(v, key[1].split("(")[0], env)
            if v[0] == "obj":
                if key[0] in ("any", "all") and all(x[0] == "str" for x in key[1]):
                    return join([self.attr(v, x[1], env) for x in key[1]], each=key[0] == "all")
                return join([x for x in v[1].fields.values()], each=False) if v[1].fields else UNK
            return self.items(v) if v[0] == "list" else v if v[0] == "tx" else UNK
        if k == "?":
            if len(node) > 2 and node[2] is not None:
                self.ev(node[2], env)
            return join([self.ev(n, env) for n in node[1]])
        if k == "=":
            v = self.ev(node[2], env)
            self.bind(node[1], v, env, False)
            return v
        if k == "x":
            tx = None
            for n in node[1]:
                v = self.ev(n, env)
                tx = v if v[0] == "tx" and not v[1].quiet else tx
            return EXT
        if k == "t":
            for n in node[2]:
                self.ev(n, env)
            self._words(node[1])
            return ("str", node[1]) if not node[2] else self._template(node, env)
        if k == "as":
            v = self.ev(node[1], env)
            key = self.book.named(node[2]) if v[0] == "unk" and node[2] else None
            return ("inst", key) if key and self.book.all[key]["kind"] != "library" else v
        if k == "d":
            return ("num", int(node[1])) if node[1].isdigit() and len(node[1]) < 9 else EXT
        if k == "r":
            if self.frames:
                self.frames[-1].loose |= set(re.findall(r"[A-Za-z_$][\w$]*", node[1])) & self.book.said
            return EXT
        if k == "k":
            return ("cls", node[1], env)
        if k in ("spread", "kw"):
            return self.ev(node[-1], env)
        return UNK

    def _this(self, env):
        e = env
        while e is not None:
            if "this" in e.vars:
                return e.vars["this"]
            e = e.up
        return ("obj", self.this) if self.this is not None else UNK

    def _words(self, text):
        if self.frames and len(text) < 4000:
            f = self.frames[-1]
            word = text.split("(")[0]
            if word in self.book.said:
                f.exact.add(word)
                if self.cur is not None and not self.setup:
                    self.cur.named.add(word)
            f.loose |= set(re.findall(r"[A-Za-z_$][\w$]*", text)) & self.book.said

    def _template(self, node, env):
        """A template text whose code is plain text: `${name}Mock`, and each of its forms where a loop gives the name several."""
        got = [self.ev(n, env) for n in node[2]]
        vals, out = [options(v) for v in got], [[]]
        if any(x[0] != "str" for v in vals for x in v) or len(re.findall(r"\$?\{[^{}]*\}", node[1])) != len(vals):
            return UNK
        for v in vals:
            out = [had + [x[1]] for had in out for x in v][:WIDE + 1]
        if len(out) > WIDE:
            return UNK
        made = []
        for row in out:
            parts = iter(row)
            made.append(("str", re.sub(r"\$?\{[^{}]*\}", lambda m: next(parts, ""), node[1])))
        return join(made, each=all(v[0] != "any" for v in got))

    def _spread(self, node, env):
        v = self.ev(node[1], env)
        return v[1] if v[0] == "list" else () if v is NIL else (UNK,)

    def _object(self, node, env):
        o = Obj()
        for key, n in node[1]:
            v = self.ev(n, env)
            if key is None:
                if v[0] == "obj":
                    o.fields.update(v[1].fields)
                    o.speaks = o.speaks or v[1].speaks
                elif v[0] in ("inst", "of", "fac"):
                    o.speaks = v[1]
                else:
                    o.open = True
            elif key:
                o.fields[key] = v
        return ("obj", o)

    # ── calls ──
    def call_fn(self, fn, args, named, this):
        """Run through a function of the project with these arguments, and give what it gives back."""
        f, env = fn[1], fn[2]
        if self.deep >= DEEP or sum(1 for x in self.running if x is f) >= 2:
            return UNK
        self.step(2)
        inside = Env(env, env.mod)
        if not f.arrow:
            me = fn[3] if fn[3] is not None else this if isinstance(this, tuple) else ("obj", this) if this is not None else None
            if me is not None:
                inside.vars["this"] = me
        given = list(args)
        if env.mod.lang == "py" and fn[3] is not None and fn[3][0] == "obj":       # a method: its first parameter is the object
            given = [fn[3]] + given
        for i, (to, default, typ, member, rest) in enumerate(f.params):
            if rest:
                self.bind(to, ("list", tuple(given[i:])), inside, True)
                break
            v = given[i] if i < len(given) else named.get(to[1]) if to[0] == "n" else None
            if v is None or v is NIL and default is not None:
                v = self.ev(default, inside) if default is not None else UNK
            self.bind(to, v, inside, True, typ)
            if member and "this" in inside.vars:
                self._store(inside.vars["this"], to[1], inside.vars.get(to[1]) or UNK, inside)
        self.deep += 1
        self.running += [f, []]
        kept, self.fork = self.fork, 0
        try:
            self.rows(f.rows, inside)
            got = self.running[-1]
        finally:
            self.deep -= 1
            self.fork = kept
            del self.running[-2:]
        return join(got) if got else EXT

    def new(self, cls, args, named):
        """`new Helper(...)` for a class the project wrote."""
        o = Obj(cls=cls)
        me, chain, c = ("obj", o), [], cls
        while c is not None and c[0] == "cls" and len(chain) < 8:
            chain.append(c)
            c = self.ev(c[1].base, c[2]) if c[1].base is not None else None
        for c in reversed(chain):
            inside = Env(c[2], c[2].mod)
            inside.vars["this"] = me
            for name, node, typ in c[1].fields:
                self.put(o.fields, name, self.ev(node, inside) if node is not None else UNK)
        start = next((c for c in chain if "constructor" in c[1].methods or "__init__" in c[1].methods), None)
        if start is not None:
            f = start[1].methods.get("constructor") or start[1].methods["__init__"]
            self.call_fn(("fn", f, start[2], me), args, named, o)
        return me

    def call(self, node, env):
        _, what, nodes, at, new = node
        # what a call is made on comes first, then its arguments, in the order the code runs them
        base = name = types = None
        if what[0] == "a":
            base, name = self.ev(what[1], env), what[2]
        elif what[0] == "i":
            key = self.ev(what[2], env)
            if key[0] == "str":
                base, name = self.ev(what[1], env), key[1].split("(")[0]
                types = _types(key[1])
            elif any(x[0] == "inst" for x in options(self.ev(what[1], env))):
                base, name = self.ev(what[1], env), key if key[0] in ("any", "all") and all(x[0] == "str" for x in key[1]) else None
                if name is None:
                    base = ("lost", base)
        if base is None:
            callee = self.ev(what, env)
        start = len(self.calls)
        frame = Frame()
        self.frames.append(frame)
        self.args_deep += 1
        try:
            args, named, spread = [], {}, False
            for n in nodes:
                if n[0] == "kw":
                    named[n[1]] = self.ev(n[2], env)
                elif n[0] == "spread":
                    v = self.ev(n[1], env)
                    if v[0] == "list":
                        args += list(v[1])
                    elif v is NIL:
                        pass
                    elif v[0] == "obj":
                        named.update(v[1].fields)
                    else:
                        args.append(UNK)
                        spread = True
                else:
                    args.append(self.ev(n, env))
        finally:
            self.args_deep -= 1
            self.frames.pop()
        c = Asked(node, nodes, args, named, spread, start, frame, env, env.mod.line(what[3] if what[0] == "a" else at), types, new)
        if base is not None and base[0] == "lost":
            v = self._nameless(base[1], c)
        elif isinstance(name, tuple):                               # `vault[fn](...)` for each `fn` of a list
            v = join([self.on(base, x[1].split("(")[0], c.with_types(_types(x[1]))) for x in name[1]], each=name[0] == "all")
        else:
            v = self.on(base, name, c) if base is not None else self.plain(callee, c)
        if self.frames:
            up = self.frames[-1]
            if not c.taken:
                up.exact |= frame.exact
                up.loose |= frame.loose
                up.calls += frame.calls
            up.no = up.no or frame.no
            if v[0] == "tx":
                up.calls.append(v[1])
        return v

    def plain(self, v, c):
        """A call of a thing by its own name: `deposit(...)`, `new Helper(...)`."""
        k = v[0]
        if k == "fn":
            return self._helper(v, c, None)
        if k == "cls":
            return self.new(v, c.args, c.named)
        if k == "nat":
            return self.native(v[1], UNK, c)
        if k == "each":
            return self._each(v, c)
        if k in ("any", "all"):
            return join([self.plain(x, c) for x in v[1][:4]], each=k == "all")
        if k == "meth":
            return self._run_method(v, c)
        if k == "lost":
            return self._nameless(v[1], c)
        if k in ("fac", "tcf"):
            self._made(v[1])
            return ("fac", v[1]) if k == "tcf" else ("inst", v[1])          # `new Vault__factory(owner)`; `Vault(address)`
        if k in ("exp", "tx", "said"):
            return v
        got = self.special(self._last(c.node[1]), v, c)
        return got if got is not None else self._unknown(c, UNK if k in ("unk", "pkg") else EXT)

    @staticmethod
    def _last(what):
        return what[2] if what[0] == "a" else what[1] if what[0] == "n" else ""

    def _helper(self, v, c, this):
        """A function of the project the test calls. One that is named as a set-up and gives back a contract is a set-up."""
        name = v[1].name or self._last(c.node[1])
        lays = self.cur is not None and not self.setup and re.search(r"fixture|set_?up|deploy", name, re.I)
        start, held = len(self.calls), len(self.cur.calls) if self.cur else 0
        got = self.call_fn(v, c.args, c.named, this)
        if lays and self._holds(got):
            for x in self.calls[start:]:
                x.own = False
            del self.cur.calls[held:]
        return got

    def _holds(self, v, deep=0):
        if v[0] in ("inst", "fac"):
            return True
        inside = v[1] if v[0] in ("any", "all", "list") else v[1].fields.values() if v[0] == "obj" else ()
        return deep < 3 and any(self._holds(x, deep + 1) for x in inside)

    def on(self, v, name, c):
        """`v.name(...)`"""
        k = v[0]
        if k in ("any", "all"):
            if any(x[0] == "via" or x[0] == "inst" and self.book.find(x[1], name)[0] for x in v[1]):
                return self.contract(v, name, c)
            return join([self.on(x, name, c) for x in v[1][:4]], each=k == "all")
        if k == "inst":
            if self.book.find(v[1], name)[0]:
                return self.contract(v, name, c)
            if name in ("connect", "attach", "waitForDeployment", "deployed", "at", "bind"):
                return v
            if name in ("getFunction", "get_function_by_name") and c.args and not all(x[0] == "str" for x in options(c.args[0])):
                return ("lost", v)
            if name in ("getFunction", "get_function_by_name") and c.args and all(x[0] == "str" for x in options(c.args[0])):
                return join([("meth", v, x[1].split("(")[0], "", _types(x[1])) for x in options(c.args[0])], each=c.args[0][0] == "all")
            if name in ("getAddress",):
                return ("of", v[1])
            if name in ("queryFilter", "get_logs", "getLogs", "getPastEvents"):
                return self._last_logs(v[1], c)
            return self._told(v[1], name, c) or self._unknown(c, UNK if name not in OF else ("of", v[1]))
        if k == "via":
            if v[2] in VIA_LOGS:
                c.frame.exact.add(name)
                c.frame.loose.add(name)
                self._mention(name)
                return self._last_logs(v[1][1], c, name) if v[2] == "getEvents" and len(v[1]) > 1 else self._unknown(c, UNK)
            return self.contract(v[1], name, c, v[2])
        if k == "meth":
            return self._run_method(v, c) if name in AFTER_NAME else self._unknown(c, UNK)
        if k == "lost":
            return self._nameless(v[1], c) if name in AFTER_NAME else self._unknown(c, UNK)
        if k in ("fac", "tcf"):
            if name == "connect" and k == "fac" and c.env.mod.lang == "js":
                return v
            if name in ("deploy", "new", "deployed", "at", "attach", "connect", "deploy_as_blueprint", "deployProxy", "clone"):
                self._made(v[1])
                return ("inst", v[1])
            return self._told(v[1], name, c) or self._unknown(c, ("of", v[1]) if name in OF or name == "createInterface" else UNK)
        if k == "of":
            return self._told(v[1], name, c) or self._unknown(c, v if name in OF else UNK)
        if k == "tx":
            if name in TRIED:
                v[1].data = True
            if name in ("then", "catch", "finally"):
                got = [self.plain(a, c.with_args([v])) for a in c.args if a[0] == "fn"]
                return join([v] + [g for g in got if g[0] != "ext"]) if got and name != "then" else join(got) if got and got[0][0] not in ("ext", "unk") else v
            return v
        if k == "exp":
            return self._matched(v, name, c.frame.exact, c.frame.loose, c)
        if k == "obj":
            f = self.attr(v, name, c.env)
            if f[0] == "fn":
                return self._helper(f if f[3] is not None else ("fn", f[1], f[2], v), c, v[1])
            if f[0] in ("nat", "cls", "meth", "fac", "tcf", "any", "all", "each"):
                return self.plain(f, c)
            if name == "skip" and v[1] is self.this and not c.args:
                (self.cur if self.cur is not None else self.suite).sometimes = True
                return EXT
            known = v[1].cls is None and not v[1].open and v[1] is not self.this and name not in v[1].fields
            got = self.special(name, UNK, c)
            return got if got is not None else self._unknown(c, EXT if known else UNK)
        if k == "mod":
            return self.plain(self.given(v[1], name), c)
        if k == "cls":
            f = self.attr(v, name, c.env)
            return self._helper(f, c, None) if f[0] == "fn" else self._unknown(c, UNK)
        if k == "list":
            return self._on_list(v, name, c)
        if k == "fn":
            if name in ("call", "apply"):
                this = c.args[0] if c.args else UNK
                rest = c.args[1:] if name == "call" else list(c.args[1][1]) if len(c.args) > 1 and c.args[1][0] == "list" else []
                return self.call_fn(v, rest, {}, this)
            return v if name == "bind" else self._unknown(c, UNK)
        if k == "nat":
            return self.native(f"{v[1]}.{name}" if v[1] else name, v, c)
        if k == "each":
            return self._each(v, c)
        if k in ("str", "num", "ext", "said", "nil"):
            got = self._subtest(name, c) or (self.special(name, v, c) if k == "ext" else None)
            return got if got is not None else self._unknown(c, EXT)
        # nobody knows what it is called on: a maker of contracts by its name, a test inside a test, or a function by its name alone
        got = self._subtest(name, c)
        if got is None:
            got = self.special(name, v, c)
        if got is not None:
            return got
        if k == "unk" and name in self.book.by_name:
            return self.contract(UNK, name, c)
        return self._unknown(c, UNK)

    def _unknown(self, c, gives):
        """A call into code that is not read: what it is given is run through, and what comes back carries the call it speaks of."""
        tx = None
        for a in c.args + list(c.named.values()):
            if a[0] == "obj":
                a[1].open = True                                      # what is given away can come back with more in it
            if a[0] == "tx":
                tx = a
            elif a[0] == "fn" and self.deep < DEEP:
                got = self.call_fn(a, [UNK] * 4, {}, None)
                tx = got if got[0] == "tx" else tx
            elif a[0] == "obj" and any(x[0] == "tx" for x in a[1].fields.values()):
                tx = next(x for x in a[1].fields.values() if x[0] == "tx")
            elif a[0] == "list" and gives is not EXT:
                tx = next((x for x in a[1] if x[0] == "tx"), tx)
        return tx if tx is not None and gives in (UNK, EXT) else gives

    # ── a call of a contract ──
    def _targets(self, v):
        """(the contracts a value can be, whether it can also be something nobody knows, whether it is each of them in turn)"""
        keys, lost = [], False
        for x in options(v):
            x = x[1] if x[0] == "via" else x
            if x[0] in ("inst", "of", "fac"):
                keys += [x[1]] if x[1] not in keys else []
            elif x[0] == "unk":
                lost = True
        return keys, lost, v[0] == "all"

    def contract(self, v, name, c, via=""):
        """A call of a function by its name on a contract, or on something nobody could follow."""
        args = c.args
        if via in ("write", "read", "simulate", "estimateGas") and (args and args[0][0] in ("list", "obj") or not args):
            args = list(args[0][1]) if args and args[0][0] == "list" else []             # viem hands the arguments over as one list
        got = self._tie(v, name, None if c.spread else len(args), c)
        got[1].data = via in TRIED
        return got

    def _run_method(self, v, c):
        """A call of a method that was taken by its name before: `vault.deposit.staticCall(...)`, `vault.getFunction("deposit")(...)`."""
        c.types = c.types or (v[4] if len(v) > 4 else None)
        return self.contract(v[1], v[2], c, v[3] if len(v) > 3 and v[3] else "staticCall" if c.node[1][0] == "a" and c.node[1][2] in TRIED else "")

    def _tie(self, v, name, n, c):
        keys, lost, each = self._targets(v)
        rows, could, how = [], [], ""
        if keys and not lost:
            got = [self.book.find(k, name, n, c.types) for k in keys]
            all_ = {r["id"]: r for _, rs in got for r in rs}
            sure = all(h in ("typed", "face") for h, _ in got if h) and any(h for h, _ in got)
            if all_ and sure and (each or len(all_) == 1 and all(h for h, _ in got)):
                rows, how = list(all_.values()), "face" if any(h == "face" for h, _ in got) else "typed"
            else:
                could = list(all_.values())
        elif lost or not keys:
            how, rows = self.book.by_word(name, n)
            if how == "of":
                could, rows, how = rows, [], ""
        own = self.cur is not None and not self.setup
        call = Call(rows, how, could, name, tuple(keys), own, self.args_deep, bool(rows or could) and all(r["quiet"] for r in rows or could), c.line)
        self.calls.append(call)
        if rows or could:
            self._made(None)
        if own:
            self.cur.calls.append(call)
        self._unknown(c, UNK)
        return ("tx", call)

    def _nameless(self, v, c):
        """A call of a contract whose function is named by something this walk could not follow: it can be any that changes the contract."""
        rows = {r["id"]: r for x in options(v) if x[0] == "inst" for k in self.book.all[x[1]]["line"] for rs in self.book.all[k]["fns"].values() for r in rs if r["open"] and r["done"] and r["where"] == "src" and not r["quiet"]}
        call = Call((), "", rows.values(), "", (), self.cur is not None and not self.setup, self.args_deep, False, c.line)
        self.calls.append(call)
        if call.own:
            self.cur.calls.append(call)
        self._unknown(c, UNK)
        return ("tx", call)

    def _made(self, key):
        if key is None or self.book.own(key):
            self.made.add(key or "")
        if key and self.book.all[key]["where"] == "src":
            self.put_up.append(key)

    def _last_logs(self, key, c, name=""):
        """The logs of the last call: `vault.getEvents.Deposited()` and `vault.get_logs()` speak of it."""
        last = next((x for x in reversed(self.cur.calls if self.cur else []) if not x.quiet and (not x.keys or key in x.keys)), None)
        if last is None:
            return self._unknown(c, UNK)
        if name or c.frame.exact:
            self.expect(last, ({name} if name else set()) | c.frame.exact)
        return ("tx", last)

    def _told(self, key, name, c):
        """What is asked of a contract's interface: `vault.interface.encodeFunctionData("deposit", [...])`."""
        said = next((a[1] for a in c.args if a[0] == "str"), "") or (c.named.get("fn_name") or c.named.get("abi_element_identifier") or ("", ""))[1]
        if name in ("encodeFunctionData", "encodeABI", "encode_abi", "encodeFunctionCall", "encode_input", "getSighash", "getSelector") and said:
            rest = next((len(a[1]) for a in c.args[1:] if a[0] == "list"), None)
            c.types = _types(said)
            got = self._tie(("inst", key), said.split("(")[0], rest, c)
            got[1].data = True
            return got
        if name in ("getFunction",) and said:
            return ("meth", ("inst", key), said.split("(")[0])
        return None

    # ── what the packages give ──
    def native(self, path, v, c):
        parts = path.split(".")
        root, last = parts[0], parts[-1]
        if root in DESCRIBE | IT | HOOKS | AFTER and (c.args or root in HOOKS) and not (root == "contract" and c.env.mod.lang == "py"):
            return self._block(parts, c)
        if last == "require" and root == "require" and c.args and c.args[0][0] == "str":
            got = self._module(c.args[0][1], c.env.mod)
            return ("nat", "test") if c.args[0][1] == "node:test" else got
        if path in ("chai.expect", "expect", "expect.soft", "viem.expect") or last == "expect":
            return self._expect(c)
        got = self.special(last, v if v[0] != "unk" else ("nat", path), c, path)
        return got if got is not None else self._unknown(c, EXT if root in PLAIN or NO_CONTRACT.match(last) else UNK)

    def _expect(self, c):
        """`expect(...)`: which call the test looks at."""
        calls = []
        for v in options(c.args[0]) if c.args else ():
            if v[0] == "fn":
                v = self.call_fn(v, [UNK], {}, None)
            if v[0] == "tx":
                calls.append(v[1])
            elif v[0] == "list":
                calls += [x[1] for x in v[1] if x[0] == "tx"]
        if not calls:
            one = self._one(c.start, self.args_deep + 1)
            calls = [one] if one else []
        c.taken = True
        if self.frames:
            self.frames[-1].calls += [x for x in calls if not x.quiet]
            self.frames[-1].exact |= c.frame.exact
        return ("exp", calls, False, bool(c.args) and c.args[0][0] == "all")

    def _refused(self, calls, no):
        if not no:
            for x in calls:
                x.refused = True

    def _matched(self, v, name, exact, loose, c=None):
        """`.to.be.revertedWithCustomError(vault, "Paused")`, `.to.emit(vault, "Deposited")`, `.to.equal("Deposited")`"""
        calls, no = v[1], v[2]
        if c is not None:
            c.taken = True
            for a in c.args:
                if a[0] == "obj":
                    loose = loose | {w for x in a[1].fields.values() if x[0] == "str" for w in re.findall(r"[A-Za-z_$][\w$]*", x[1])} & self.book.said
        if no:
            if self.frames:
                self.frames[-1].no = True
            if self.cur is not None:
                self.cur.named -= loose | exact                      # a log the test says there is none of
        else:
            if name in REFUSES:
                self._refused(calls, no)
            names = loose & self.book.errors if name in REFUSES else loose & self.book.events if name in LOGS else exact
            # one call, or one that is each of several functions in turn; of several calls it is not known which one is meant
            if (v[3] or len({id(x) for x in calls}) == 1) and (names or name in REFUSES or name in LOGS):
                for x in calls:
                    self.expect(x, names)
        return ("exp", calls, False, v[3])

    def special(self, name, v, c, path=""):
        """What a call does that is known by its name, whoever it is called on: makes a contract, sets up, writes to one, expects a
        refusal or a log. None when the name says nothing."""
        args, js = c.args, c.env.mod.lang == "js"
        if name in FIXTURES or name == "fixture" and args and args[0][0] == "fn":
            if name == "createFixture":
                return args[0] if args and args[0][0] == "fn" else UNK
            self.setup += 1
            try:
                return join([self._setting(f, lambda f=f: self.call_fn(f, args[1:], {}, None)) for f in options(args[0]) if f[0] == "fn"]) if args else UNK
            finally:
                self.setup -= 1
        if name in ("writeContract", "readContract", "simulateContract", "estimateContractGas", "encodeFunctionData") and args and args[0][0] == "obj":
            o = args[0][1]
            fn = o.fields.get("functionName") or UNK
            given = o.fields.get("args")
            on = next((("inst", x[1]) for x in (o.fields.get("abi"), o.fields.get("address"), ("of", o.speaks) if o.speaks else None) if x is not None and x[0] in ("inst", "of", "fac", "tcf")), UNK)
            if fn[0] == "str":
                got = self._tie(on, fn[1].split("(")[0], None if given is not None and given[0] != "list" else len(given[1]) if given is not None else 0, c)
                got[1].data = name in ("encodeFunctionData", "simulateContract", "estimateContractGas")
                return got
            return UNK
        if name in ("sendTransaction", "send_transaction", "transfer") and (path or v[0] in ("unk", "nat", "ext")):
            o = args[0] if args else UNK
            to = (o[1].fields.get("to") if o[0] == "obj" else o if name == "transfer" else None) or UNK
            data = o[1].fields.get("data") if o[0] == "obj" else None
            if data is None and to[0] in ("inst", "of") and self.book.own(to[1]):
                for kind in ("receive", "fallback"):
                    if self.book.find(to[1], kind)[0]:
                        return self._tie(("inst", to[1]), kind, None, c)
            if name == "transfer" and to[0] not in ("inst", "of"):
                return None
            return self._unknown(c, UNK)
        if name in REFUSES or name in LOGS:
            if name in ("throw", "raises", "reverts", "must_revert", "expect_revert", "assertRaises") and not js:
                return UNK                                          # `with reverts(...)`: read where the block is
            self._outer(name, c)
            return UNK
        if name in ("doesNotReject", "eventNotEmitted", "notEmit") or name == "notEmitted":
            c.frame.no = True
            return self._unknown(c, UNK)
        if name in ("all", "allSettled", "race", "any") and args and args[0][0] == "list":
            return args[0]
        if name == "assign" and len(args) > 1 and args[0][0] == "obj":
            for a in args[1:]:
                for x in options(a):
                    if x[0] != "obj" or x[1].open:
                        args[0][1].open = True
                    if x[0] == "obj":
                        for k, f in x[1].fields.items():
                            self.put(args[0][1].fields, k, f if len(options(a)) == 1 else join([args[0][1].fields.get(k), f]) if k in args[0][1].fields else f)
            return args[0]
        if name == "fromEntries" and args and args[0][0] == "list":
            pairs = [x[1] for x in args[0][1] if x[0] == "list" and len(x[1]) == 2]
            o = Obj({p[0][1]: p[1] for p in pairs if p[0][0] == "str"})
            o.open = len(o.fields) < len(args[0][1])
            return ("obj", o)
        if name in ("entries", "values", "keys") and args and args[0][0] == "obj":
            f = args[0][1].fields
            return ("list", tuple(("list", (("str", k), x)) if name == "entries" else x if name == "values" else ("str", k) for k, x in f.items()))
        if name in ("skip",) and self.cur is not None and path.startswith("pytest"):
            self.cur.sometimes = True
            return EXT
        if name in ("join", "resolve") and path.startswith("path") and args and args[-1][0] == "str":
            return args[-1]
        if name == "buildModule" and args and args[-1][0] == "fn":
            return self.call_fn(args[-1], [UNK], {}, None)           # a module of Hardhat Ignition gives the contracts its function gives
        if name == "deploy" and args and args[0][0] == "obj" and self._holds(args[0]):
            return args[0]
        if name in ("assert", "asyncProperty", "property") and path.startswith("fc.") and self.cur is not None:
            self.cur.fuzz = True
            return self._unknown(c, UNK)
        return self._make(name, v, c, path)

    def _outer(self, name, c):
        """`assert.rejects(call, ...)`, `expectRevert(call, "Paused")`, `viem.assertions.emit(call, vault, "Deposited")`"""
        c.taken = True
        call = None
        for a in c.args[:1]:
            got = self.call_fn(a, [], {}, None) if a[0] == "fn" else a
            call = got[1] if got[0] == "tx" else self._one(c.start, self.args_deep + 1)
        if call is None:
            return
        words = set(c.frame.loose)
        for a in c.args[1:]:
            if a[0] == "obj":
                words |= {w for x in a[1].fields.values() if x[0] == "str" for w in re.findall(r"[A-Za-z_$][\w$]*", x[1])} & self.book.said
        if name in REFUSES:
            call.refused = True
        self.expect(call, words & (self.book.errors if name in REFUSES else self.book.events))

    def _make(self, name, v, c, path):
        """`getContractFactory("Vault")`, `deployContract("Vault")`, `new Contract(address, Vault.abi)`, `deployments.get("Vault")`"""
        factory = name in FACTORIES or name == "require" and "artifacts" in path
        artifact = name in ARTIFACTS or name in FILES or name == "get" and (path.endswith("deployments.get") or v[0] == "unk")
        if not factory and not artifact and not MAKERS.match(name):
            return None
        given = c.args + list(c.named.values())
        many = next((a for a in given if a[0] == "all" and any(x[0] in ("str", "fac", "of") for x in a[1])), None)
        if many:                                                     # each contract of a list in turn
            keys = [k for x in many[1] for k in (self.book.among(x[1]) if x[0] == "str" else [x[1]] if x[0] in ("fac", "of") else [None])[:1] or [None]]
        else:
            keys, text = [], next((x for a in given for x in options(a) if x[0] == "str"), None)
            if text is not None and (given[0][0] in ("str", "any") or name in NAMED_FOR_SURE):
                keys = self.book.among(text[1], bare=name not in FILES)
            if not keys and not (text is not None and name in NAMED_FOR_SURE and name != "getContractAt"):
                keys = [k for k in (self._speaks(a) for a in given) if k][:1]
            if not keys:
                if name in NAMED_FOR_SURE and text is not None:
                    self._unknown(c, UNK)
                    return EXT                                       # it is named, and the project has none of that name
                return None if name in ARTIFACTS or name in FILES or name in UNSURE else self._unknown(c, UNK)
        self._unknown(c, UNK)
        kind = "of" if artifact and not (name == "load" and path.startswith("boa")) else "fac" if factory else "inst"
        for k in keys:
            if k and kind != "of":
                self._made(k)
        return join([(kind, k) if k else EXT for k in keys], each=bool(many))

    def _speaks(self, v):
        """The contract an argument describes: a factory, an address, an artifact, `{ abi: Vault.abi }`, `{ contractName: "Vault" }`."""
        if v[0] in ("fac", "tcf", "of", "inst"):
            return v[1]
        if v[0] != "obj":
            return None
        f = v[1].fields
        more = next((y for y in (f.get("contract"), f.get("contractName"), f.get("abi"), f.get("artifact")) if y is not None and y[0] in ("str", "of", "fac", "tcf", "inst")), None)
        return self.book.named(more[1]) if more and more[0] == "str" else more[1] if more else v[1].speaks

    def _on_list(self, v, name, c):
        if name in LIST_CALLS and c.args and c.args[0][0] in ("fn", "nat"):
            if name == "map" and 1 < len(v[1]) <= 16 and self.steps + 2000 < self.limit:
                return ("list", tuple(self.plain(c.args[0], c.with_args([x, ("num", i)])) for i, x in enumerate(v[1])))
            one, many = self.items(v), self.suite is not None and self.cur is None and not self.suite.many
            if many:
                self.suite.many = True
            got = self.plain(c.args[0], c.with_args([one, UNK] if name != "reduce" else [c.args[1] if len(c.args) > 1 else UNK, one]))
            if many:
                self.suite.many = False
            return ("list", (got,)) if name in ("map", "flatMap") else v if name == "filter" else one if name.startswith("find") else got if name == "reduce" else EXT
        if name in ("push", "unshift", "concat", "append"):
            return ("list", v[1] + tuple(x for a in c.args for x in (a[1] if a[0] == "list" and name == "concat" else (a,)))[:200])
        if name in ("entries",):
            return ("list", tuple(("list", (EXT, x)) for x in v[1]))
        return v if name in ("slice", "flat", "reverse", "values", "sort") else self.at(v, 0) if name in ("at", "pop", "shift") else self._unknown(c, EXT)

    # ── the blocks and the tests ──
    def _words_of(self, node, env):
        """The title as it is written, or, when it is a name, what the name says."""
        k = node[0]
        if k in ("s", "t"):
            return node[1]
        if k == "x":
            return " ".join(w for w in (self._words_of(n, env) for n in node[1]) if w)
        v = self.ev(node, env) if k in ("n", "a", "i", "c") else UNK
        return " | ".join(x[1] for x in options(v) if x[0] == "str")[:200]

    def _root_at(self, node):
        while node[0] in ("a", "c", "i"):
            if node[0] == "a" and node[2] == "test" and node[1][0] != "a" and node[1][:2] not in (("n", "test"), ("n", "it")) and not self._is_test_name(node[1]):
                return node[3]
            node = node[1]
        return node[2] if node[0] == "n" else 0

    @staticmethod
    def _is_test_name(node):
        while node[0] in ("a", "c"):
            node = node[1]
        return node[0] == "n" and node[1] in IT | DESCRIBE

    def _block(self, parts, c, table=None, at=None):
        """`describe`, `it`, `beforeEach` and what stands after them (`.skip`, `.each(...)`)."""
        root, more = parts[0], parts[1:]
        if more and more[-1] in ("each", "for") and table is None:
            return ("each", parts[:-1], c.args[0] if c.args and c.args[0][0] == "list" else UNK, self._root_at(c.node[1]))
        if more and more[-1] in ("skipIf", "runIf"):
            return ("each", parts, None, self._root_at(c.node[1]))
        if more and more[-1] == "extend":
            return ("nat", root)
        if more and (more[-1] in DESCRIBE or more[-1] in HOOKS or more[-1] in AFTER):
            root = more[-1]
        elif more and more[-1] not in ("only", "skip", "todo", "failing", "concurrent", "sequential", "fails", "each", "for", "skipIf", "runIf", "serial", "parallel", "test", "it", "slow", "fixme", "shuffle"):
            return self._unknown(c, UNK)
        if root in AFTER:
            return EXT
        fn = next((a for a in reversed(c.args) if a[0] == "fn"), None)
        if fn is None:
            fn = next((a for a in c.args[1:] if a[0] not in ("obj", "num", "ext", "str")), None)
            if fn is not None and fn[0] not in ("fn", "any"):
                fn = ("fn", Fn([], [], 0, 0, arrow=True), c.env, None)      # a body this walk cannot see is a body
        if root in HOOKS:
            if fn is not None and self.suite is not None and self.cur is None:
                self.suite.hooks.append(("before" if root in ("before", "beforeAll", "suiteSetup") else "each", fn))
            return EXT
        opts = next((a[1].fields for a in c.args if a[0] == "obj"), {})
        skip = root.startswith("x") or "skip" in more or "todo" in more or "fixme" in more or "skip" in opts and opts["skip"][0] != "num"
        sometimes = "skipIf" in more or "runIf" in more
        many = table is not None and "skipIf" not in more and "runIf" not in more
        title = self._words_of(c.nodes[0], c.env) if c.nodes and c.nodes[0][0] != "f" else ""
        items = [UNK] * 4
        if many and table is not UNK:
            one = self.items(table)
            items = [self.at(one, i) for i in range(6)] if any(x[0] == "list" for x in options(one)) else [one, UNK]
        if root in DESCRIBE:
            suite = Suite(title, c.env.mod, self.suite, skip, many)
            suite.sometimes = suite.sometimes or sometimes
            if fn is None:
                return EXT
            kept, self.suite = self.suite, suite
            try:
                self.call_fn(fn, items if root != "contract" else [UNK], {}, self.this)
            finally:
                self.suite = kept
            if self.cur is not None:                                 # a block inside a test: its tests run there
                self._suite(suite, self.this)
            elif kept is not None:
                kept.inner.append(suite)
            return EXT
        at = self._root_at(c.node[1]) if at is None else at
        how = {"mod": c.env.mod, "skip": skip, "sometimes": sometimes, "many": many or bool(self.suite and self.suite.many), "args": items}
        if self.cur is not None or self.suite is None:
            suite = Suite(self.cur.title if self.cur else "", c.env.mod, self.suite)
            here = len(self.log)
            self._test(suite, title, fn, at, how, self.this)
            self._undo(here)
        else:
            self.suite.tests.append((title, fn, at, how))
        return EXT

    def _each(self, v, c):
        """The second call of `it.each(table)("...", ...)`."""
        return self._block(v[1], c, v[2] if v[2] is not None else UNK, v[3])

    def _subtest(self, name, c):
        """`t.test("...", ...)` inside a test of node:test."""
        if name in ("test", "it") and len(c.args) > 1 and c.args[0][0] in ("str", "unk") and any(a[0] == "fn" for a in c.args) and self.cur is not None:
            return self._block(["test"], c)
        return None


class Asked:
    """One call as it is written, with the values of its arguments."""
    __slots__ = ("node", "nodes", "args", "named", "spread", "start", "frame", "env", "line", "types", "new", "taken")

    def __init__(self, node, nodes, args, named, spread, start, frame, env, line, types, new):
        self.node, self.nodes, self.args, self.named, self.spread, self.start, self.frame, self.env = node, nodes, args, named, spread, start, frame, env
        self.line, self.types, self.new, self.taken = line, types, new, False

    def with_types(self, types):
        return Asked(self.node, self.nodes, self.args, self.named, self.spread, self.start, self.frame, self.env, self.line, types, self.new)

    def with_args(self, args):
        return Asked(self.node, self.nodes, args, {}, False, self.start, self.frame, self.env, self.line, None, False)
