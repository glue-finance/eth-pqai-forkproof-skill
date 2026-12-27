"""The project and its compiler: where the sources are, which solc reads them, and the program tree it returns.

Nothing here generates code. The compiler is asked for the analysed program tree only (every name resolved to its
declaration), which takes about a second for a mid-sized project. Two ways, tried in this order:

1. `solc --standard-json` with `outputSelection: ast`, using the solc the project pins (found where Foundry's svm or
   Hardhat keeps its compilers, or on PATH). Foundry downloads a compiler only at its first build, so a machine where it
   was just installed has none: forge is then asked to fetch it, by building one empty contract in a temporary folder;
2. `forge build --ast`, reading the trees out of the build artifacts (slower: it is a whole build). It serves the
   projects one solc cannot read, such as one whose files name different versions. It builds into a temporary folder:
   reading a project writes nothing in it.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

SKIP_DIRS = {"node_modules", "lib", "out", "cache", "artifacts", "broadcast", ".git", "dependencies", "typechain",
             "typechain-types", "coverage", "audit-poc"}

# The audit documents of the standard, each under the key a project uses in .forkproof/config.json, `documents`, to say
# that it keeps that document under a name of its own. A project that says nothing has the standard names.
DOCUMENTS = {
    "security": "audit/SECURITY.md",
    "why": "audit/WHY.md",
    "findings": "audit/FINDINGS.md",
    "forkExposure": "audit/FORK-EXPOSURE.md",
    "dependencies": "audit/DEPENDENCIES.md",
    "testsList": "audit/TESTS-LIST.md",
    "gasCosts": "audit/GAS-COSTS.md",
    "architecture": "audit/ARCHITECTURE.md",
    "attackMap": "audit/ATTACK-MAP.md",
    "claimsMap": "audit/CLAIMS-MAP.md",
    "mutation": "audit/MUTATION.md",
    "startHere": "audit/START-HERE.md",
    "sweep": "audit/SWEEP.md",
    "firms": "audit/external",           # a folder: one file for each audit firm's list, and their index, README.md
}


class Project:
    """A project on disk: its root, its folders, its compiler settings."""

    _fetched = {}       # version asked of forge -> why it gave none ("" when it did): asked once per run, not per read

    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.name = os.path.basename(self.root)
        self.kind = "plain"
        self.src = "src"
        self.test = "test"
        self.out = "out"
        self.libs = ["lib"]
        self.solc_version = None
        self.profile = {}       # the plain settings of foundry.toml's default profile, as written
        self.remappings = []
        self.config = {}        # .forkproof/config.json, as written
        self._detect()

    # ── the project's own names ──
    def doc(self, key):
        """Where the project keeps one document of the standard: the standard's own path, unless
        .forkproof/config.json names another under `documents` (`{"documents": {"security": "docs/SECURITY-AUDIT.md"}}`).
        A path that leaves the project is not taken."""
        own = (self.config.get("documents") or {}).get(key) if isinstance(self.config.get("documents"), dict) else None
        if isinstance(own, str) and own.strip():
            rel = os.path.normpath(own.strip()).replace(os.sep, "/")
            if not rel.startswith(("../", "/")) and rel != "..":
                return rel
        return DOCUMENTS[key]

    def docs_named(self):
        """{standard path: the project's own path} for every document the project keeps under another name."""
        return {std: self.doc(key) for key, std in DOCUMENTS.items() if self.doc(key) != std}

    @property
    def finding(self):
        """The prefix of a finding's id: `F`, so `F-1`, unless the project numbers its findings under letters of its own
        (`{"ids": {"finding": "BUG"}}` reads `BUG-1`)."""
        own = (self.config.get("ids") or {}).get("finding") if isinstance(self.config.get("ids"), dict) else None
        return own if isinstance(own, str) and re.fullmatch(r"[A-Z][A-Za-z]{0,7}", own) else "F"

    # ── layout ──
    def _detect(self):
        cfg = self._read_json(os.path.join(self.root, ".forkproof", "config.json")) or {}
        self.config = cfg if isinstance(cfg, dict) else {}
        cfg = self.config
        toml = self._read(os.path.join(self.root, "foundry.toml"))
        if toml is not None:
            self.kind = "foundry"
            prof = self.profile = self._profile(toml)
            self.src = prof.get("src", "src")
            self.test = prof.get("test", "test")
            self.out = prof.get("out", "out")
            libs = prof.get("libs")
            if libs:
                self.libs = re.findall(r'"([^"]+)"', libs) or self.libs
            self.solc_version = prof.get("solc") or prof.get("solc_version")
        elif any(os.path.exists(os.path.join(self.root, f)) for f in
                 ("hardhat.config.js", "hardhat.config.ts", "hardhat.config.cjs", "hardhat.config.mjs")):
            self.kind = "hardhat"
            self.src, self.test, self.out, self.libs = "contracts", "test", "artifacts", ["node_modules"]
        else:
            for cand in ("src", "contracts"):
                if os.path.isdir(os.path.join(self.root, cand)):
                    self.src = cand
                    break
        self.src = cfg.get("src", self.src).strip("/")
        self.test = cfg.get("test", self.test).strip("/")
        self.solc_version = cfg.get("solc", self.solc_version)
        self.remappings = self._remappings()

    @staticmethod
    def _read(path):
        try:
            with open(path, encoding="utf-8") as f:
                return f.read()
        except OSError:
            return None

    @staticmethod
    def _read_json(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    @staticmethod
    def _profile(toml):
        """The plain `key = value` lines of `[profile.default]` (no TOML library: Python 3.9 has none)."""
        out, on = {}, False
        for line in toml.split("\n"):
            s = line.strip()
            if s.startswith("["):
                on = s.replace(" ", "") == "[profile.default]"
                continue
            if on and "=" in s and not s.startswith("#"):
                k, _, v = s.partition("=")
                v = v.split(" #")[0].strip()
                out[k.strip()] = v.strip('"').strip("'") if not v.startswith("[") else v
        return out

    def _remappings(self):
        maps = []
        if self.kind == "foundry" and shutil.which("forge"):
            try:
                p = subprocess.run(["forge", "remappings"], cwd=self.root, capture_output=True, text=True, timeout=30)
                if p.returncode == 0:
                    maps = [l.strip() for l in p.stdout.split("\n") if "=" in l]
            except (OSError, subprocess.SubprocessError):
                pass
        if not maps:
            txt = self._read(os.path.join(self.root, "remappings.txt"))
            if txt:
                maps = [l.strip() for l in txt.split("\n") if "=" in l and not l.strip().startswith("#")]
        if not maps:
            for lib in self.libs:
                base = os.path.join(self.root, lib)
                if lib == "node_modules" or not os.path.isdir(base):
                    continue
                for name in sorted(os.listdir(base)):
                    d = os.path.join(base, name)
                    if os.path.isdir(d):
                        sub = "src/" if os.path.isdir(os.path.join(d, "src")) else ""
                        maps.append(f"{name}/={lib}/{name}/{sub}")
        return maps

    # ── files ──
    def sources(self, folder):
        """Every .sol file under a folder of the project, relative to the root, sorted."""
        base = os.path.join(self.root, folder)
        found = []
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
            for f in filenames:
                if f.endswith(".sol"):
                    found.append(os.path.relpath(os.path.join(dirpath, f), self.root).replace(os.sep, "/"))
        return sorted(found)

    def in_src(self, path):
        return path == self.src or path.startswith(self.src + "/")

    def in_test(self, path):
        return path.startswith(self.test + "/") and not self.in_src(path)

    # ── the compiler ──
    def _pragma_minor(self):
        for p in self.sources(self.src)[:40]:
            m = re.search(r"pragma\s+solidity\s+[^;]*?(\d+)\.(\d+)\.(\d+)", self._read(os.path.join(self.root, p)) or "")
            if m:
                return int(m.group(1)), int(m.group(2)), int(m.group(3))
        return None

    def _pragma_exact(self):
        """The one version the sources name exactly (`pragma solidity 0.8.20;`), or None: a newer solc refuses them."""
        found = set()
        for p in self.sources(self.src):
            m = re.search(r"pragma\s+solidity\s+=?\s*(\d+\.\d+\.\d+)\s*;", self._read(os.path.join(self.root, p)) or "")
            if m:
                found.add(m.group(1))
        return found.pop() if len(found) == 1 else None

    def _fetch_solc(self):
        """Ask forge for the compiler this project needs. Returns "" when forge fetched one, or the reason it did not."""
        want = self.solc_version or self._pragma_exact()
        exact = bool(want and re.match(r"^\d+\.\d+\.\d+$", want))
        prag = self._pragma_minor() or (0, 8, 24)
        ask = want if exact else "^" + ".".join(str(x) for x in prag)
        if ask in Project._fetched:
            return Project._fetched[ask]
        print(f"no Solidity compiler here yet: asking Foundry to download one ({ask})", file=sys.stderr, flush=True)
        why = ""
        with tempfile.TemporaryDirectory(prefix="forkproof-") as d:
            os.mkdir(os.path.join(d, "src"))
            with open(os.path.join(d, "foundry.toml"), "w", encoding="utf-8") as f:
                f.write("[profile.default]\nlibs = []\n")
            with open(os.path.join(d, "src", "Empty.sol"), "w", encoding="utf-8") as f:
                f.write(f"// SPDX-License-Identifier: MIT\npragma solidity {ask};\n\ncontract Empty {{}}\n")
            try:
                p = subprocess.run(["forge", "build", "--root", d], cwd=d, capture_output=True, text=True, timeout=300)
                if p.returncode != 0:
                    why = "Foundry could not download a Solidity compiler: " + (p.stderr or p.stdout).strip()[-600:]
            except (OSError, subprocess.SubprocessError) as e:
                why = f"Foundry could not download a Solidity compiler: {e}"
        Project._fetched[ask] = why
        return why

    def solc(self):
        """(path of a solc that can read this project, its version) or (None, None)."""
        homes = [os.path.expanduser("~/Library/Application Support/svm"), os.path.expanduser("~/.local/share/svm"),
                 os.path.expanduser("~/.svm"), os.path.join(os.environ.get("XDG_DATA_HOME", ""), "svm")]
        installed = {}
        for h in homes:
            if h and os.path.isdir(h):
                for v in os.listdir(h):
                    cand = os.path.join(h, v, "solc-" + v)
                    if re.match(r"^\d+\.\d+\.\d+$", v) and os.path.exists(cand):
                        installed[v] = cand
        for pat in ("~/Library/Caches/hardhat-nodejs/compilers-v2/*/solc-*", "~/.cache/hardhat-nodejs/compilers-v2/*/solc-*"):
            for cand in glob.glob(os.path.expanduser(pat)):
                m = re.search(r"v(\d+\.\d+\.\d+)", os.path.basename(cand))
                if m and os.access(cand, os.X_OK) and not cand.endswith((".json", ".js")):
                    installed.setdefault(m.group(1), cand)
        want = self.solc_version or self._pragma_exact()
        if want and want in installed:
            return installed[want], want

        def key(v):
            return tuple(int(x) for x in v.split("."))
        prag = self._pragma_minor()
        if installed:
            fits = [v for v in installed if not prag or (key(v)[:2] == prag[:2] and key(v) >= prag)]
            if fits:
                best = max(fits, key=key)
                return installed[best], best
        path = shutil.which("solc")
        if path:
            try:
                out = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=20).stdout
                m = re.search(r"(\d+\.\d+\.\d+)", out)
                return path, (m.group(1) if m else "?")
            except (OSError, subprocess.SubprocessError):
                pass
        return None, None

    def compile_ast(self, with_tests=False):
        """{"sources": {path: {"id": n, "ast": {...}}}}, the errors, how it was read.

        `with_tests` adds the test folder to the job, so a test's calls resolve into the contracts.
        """
        files = self.sources(self.src)
        if with_tests:
            files = files + [p for p in self.sources(self.test) if p not in files]
        if not files:
            return {"sources": {}}, [f"No .sol file under `{self.src}/` of {self.root}."], "none"
        solc, ver = self.solc()
        why = ""
        if not solc and shutil.which("forge"):
            why = self._fetch_solc()
            solc, ver = self.solc()
        if solc:
            settings = {"remappings": self.remappings, "outputSelection": {"*": {"": ["ast"]}}}
            inp = {"language": "Solidity", "sources": {p: {"urls": [p]} for p in files}, "settings": settings}
            cmd = [solc, "--standard-json", "--base-path", self.root, "--allow-paths", ",".join(self._allowed())]
            nm = os.path.join(self.root, "node_modules")
            if os.path.isdir(nm):
                cmd += ["--include-path", nm]
            try:
                p = subprocess.run(cmd, input=json.dumps(inp), capture_output=True, text=True, cwd=self.root, timeout=600)
                out = json.loads(p.stdout)
                errors = [e.get("formattedMessage", e.get("message", "")) for e in out.get("errors", [])
                          if e.get("severity") == "error"]
                if not errors or out.get("sources"):
                    return out, errors, f"solc {ver}"
                first = errors
            except (OSError, ValueError, subprocess.SubprocessError) as e:
                first = [f"solc could not be run: {e}"]
        else:
            first = [why or "No solc was found (looked where Foundry's svm and Hardhat keep compilers, and on PATH)."]
        if self.kind == "foundry" and shutil.which("forge"):
            # the fallback builds the whole project, which can take minutes on a large one: say so before it starts
            why = first[0].strip().split("\n")[0][:200] if first else "no error text"
            if "requires different compiler version" in why:
                why = "its files ask for different compiler versions, which is no error"
            gone = re.search(r'Source "([^"]+)" not found', why)
            if gone:
                lib = gone.group(1).split("/")[0]
                repo = " (forge install foundry-rs/forge-std)" if lib == "forge-std" else ""
                print(f"`{gone.group(1)}` is imported and is not in the project: install the library `{lib}`{repo}. Until then "
                      "`forge build` fails too, and only what compiles without it is read", file=sys.stderr, flush=True)
            else:
                print(f"The compiler could not read the whole project in one run ({why}). Foundry builds it instead, which can "
                      "take minutes on a large project", file=sys.stderr, flush=True)
            out, errs = self._forge_ast()
            if out["sources"]:
                return out, errs, "forge build --ast"
            return out, first + errs, "none"
        return {"sources": {}}, first, "none"

    def _allowed(self):
        """The folders solc may read: the project, and the real place of every folder of it that is a link (a `lib` or
        a `node_modules` linked from a monorepo's root). Without them solc refuses each import that resolves there."""
        allowed = [self.root]
        base = os.path.realpath(self.root)
        if base != self.root:
            allowed.append(base)
        try:
            names = os.listdir(self.root)
        except OSError:
            names = []
        for name in names:
            full = os.path.join(self.root, name)
            if not os.path.isdir(full) or name in (".git", "out", "cache"):
                continue
            real = os.path.realpath(full)
            if real != os.path.join(base, name) and real not in allowed:
                allowed.append(real)
            if name in ("lib", "node_modules", "dependencies"):          # one level down: a linked package
                try:
                    inner = os.listdir(full)
                except OSError:
                    inner = []
                for sub in inner[:2000]:
                    f2 = os.path.join(full, sub)
                    if os.path.islink(f2):
                        r2 = os.path.realpath(f2)
                        if os.path.isdir(r2) and not r2.startswith(base + os.sep) and r2 not in allowed:
                            allowed.append(r2)
        return allowed

    def _forge_ast(self):
        # A fresh build each time: one that reuses an earlier one numbers the changed files apart from the others.
        with tempfile.TemporaryDirectory(prefix="forkproof-") as d:
            built, cache = os.path.join(d, "out"), os.path.join(d, "cache")
            try:
                p = subprocess.run(["forge", "build", "--ast", "--out", built, "--cache-path", cache], cwd=self.root,
                                   capture_output=True, text=True, timeout=1800)
            except (OSError, subprocess.SubprocessError) as e:
                return {"sources": {}}, [f"forge could not be run: {e}"]
            if p.returncode != 0:
                return {"sources": {}}, [(p.stderr or p.stdout)[-4000:]]
            return {"sources": self._merge(self._units(built, cache))}, []

    def _units(self, built, cache):
        """[{path: (file id, tree)}], one entry per run of a compiler: forge runs one solc for each version it needs, and
        each run numbers its files and its nodes from zero."""
        run_of = {}                                     # artifact, relative to `built` -> the id of its run
        files = (self._read_json(os.path.join(cache, "solidity-files-cache.json")) or {}).get("files") or {}
        stack = list(files.values())
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                if isinstance(x.get("path"), str) and x.get("build_id"):
                    run_of[os.path.normpath(x["path"])] = x["build_id"]
                else:
                    stack.extend(x.values())
        ids, units = {}, {}
        for info in glob.glob(os.path.join(built, "build-info", "*.json")):
            named = (self._read_json(info) or {}).get("source_id_to_path") or {}
            ids[os.path.basename(info)[:-5]] = {v: int(k) for k, v in named.items()}
        for art in sorted(glob.glob(os.path.join(built, "**", "*.json"), recursive=True)):
            rel = os.path.normpath(os.path.relpath(art, built))
            if rel.split(os.sep)[0] == "build-info":
                continue
            ast = (self._read_json(art) or {}).get("ast")
            if not isinstance(ast, dict) or "absolutePath" not in ast:
                continue
            run, path = run_of.get(rel, ""), ast["absolutePath"]
            unit = units.setdefault(run, {})
            if path in unit:
                continue
            fid = ids.get(run, {}).get(path)
            if fid is None:
                m = re.match(r"\d+:\d+:(\d+)", ast.get("src", ""))
                fid = int(m.group(1)) if m else len(unit)
            unit[path] = (fid, ast)
        return sorted(units.values(), key=len, reverse=True)

    # the fields of a tree that hold a node's id (a number, or a list of them), and those that hold a place in a file
    _ID_KEYS = {"id", "referencedDeclaration", "overloadedDeclarations", "scope", "declaration", "assignments",
                "linearizedBaseContracts", "contractDependencies", "functionReturnParameters", "baseFunctions",
                "baseModifiers", "superFunction", "usedErrors", "usedEvents", "sourceUnit", "exportedSymbols"}
    _PLACE = re.compile(r"^(-?\d+:-?\d+):(\d+)$")
    _STEP = 100_000_000

    @classmethod
    def _merge(cls, units):
        """One set of trees out of several runs: every run's numbers are moved apart, and a file two runs compiled (a
        library both versions import) is kept once, with the second run's references joined to the kept one."""
        sources = {}
        for k, unit in enumerate(units):
            nodes, files = {}, {}                       # this run's number -> the number of the kept twin
            fresh = {}
            for path, (fid, ast) in unit.items():
                if path in sources:
                    files[fid] = sources[path]["id"]
                    cls._pair(ast, sources[path]["ast"], nodes)
                else:
                    fresh[path] = (fid, ast)
            for path, (fid, ast) in fresh.items():
                if k:
                    cls._renumber(ast, nodes, files, k * cls._STEP)
                sources[path] = {"id": files.get(fid, fid + k * cls._STEP), "ast": ast}
        return sources

    @classmethod
    def _pair(cls, a, b, nodes):
        """Two trees of one file, walked together: the id of each node of `a` -> the id of the same node of `b`."""
        stack = [(a, b)]
        while stack:
            x, y = stack.pop()
            if isinstance(x, dict) and isinstance(y, dict):
                if x.get("nodeType") != y.get("nodeType"):
                    continue
                if isinstance(x.get("id"), int) and isinstance(y.get("id"), int):
                    nodes[x["id"]] = y["id"]
                stack.extend((v, y[key]) for key, v in x.items() if key in y and isinstance(v, (dict, list)))
            elif isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
                stack.extend(zip(x, y))

    @classmethod
    def _renumber(cls, tree, nodes, files, step):
        def number(v):
            if isinstance(v, bool) or v is None:
                return v
            if isinstance(v, int):                      # a negative one is the language's own (`msg`, `block`)
                return v if v < 0 else nodes.get(v, v + step)
            if isinstance(v, list):
                return [number(i) if isinstance(i, int) else i for i in v]
            if isinstance(v, dict):                     # exportedSymbols: {name: [ids]}
                return {n: number(i) for n, i in v.items()}
            return v

        stack = [tree]
        while stack:
            x = stack.pop()
            for key, v in (list(x.items()) if isinstance(x, dict) else enumerate(x)):
                if isinstance(x, dict) and key in cls._ID_KEYS and not (isinstance(v, dict) and "nodeType" in v):
                    x[key] = number(v)
                elif isinstance(v, str):
                    m = cls._PLACE.match(v)
                    if m:
                        fid = int(m.group(2))
                        x[key] = f"{m.group(1)}:{files.get(fid, fid + step)}"
                elif isinstance(v, (dict, list)):
                    stack.append(v)

    # ── the built code (sizes), when a build exists ──
    def runtime_sizes(self):
        """{contract name: {"runtime": bytes, "init": bytes}} from the build artifacts, for contracts of src/."""
        sizes = {}
        base = os.path.join(self.root, self.out)
        if not os.path.isdir(base):
            return sizes
        if self.kind == "hardhat":
            pattern = os.path.join(base, "contracts", "**", "*.json")
        else:
            pattern = os.path.join(base, "*.sol", "*.json")
        for art in glob.glob(pattern, recursive=True):
            if art.endswith(".dbg.json"):
                continue
            data = self._read_json(art) or {}
            dep = data.get("deployedBytecode")
            init = data.get("bytecode")
            dep = dep.get("object") if isinstance(dep, dict) else dep
            init = init.get("object") if isinstance(init, dict) else init
            if not isinstance(dep, str) or len(dep) < 4:
                continue
            src_path = ""
            meta = data.get("metadata")
            if isinstance(meta, dict):
                tgt = (meta.get("settings") or {}).get("compilationTarget") or {}
                src_path = next(iter(tgt.keys()), "")
            if not src_path:
                src_path = data.get("sourceName", "") or (data.get("ast") or {}).get("absolutePath", "")
            if src_path and not self.in_src(src_path):
                continue
            name = data.get("contractName") or os.path.basename(art)[:-5]
            hexlen = lambda h: (len(h) - 2) // 2 if h.startswith("0x") else len(h) // 2
            sizes[name] = {"runtime": hexlen(dep), "init": hexlen(init) if isinstance(init, str) else 0,
                           "builtAt": os.path.getmtime(art)}
        return sizes

    def git(self, *args):
        try:
            return subprocess.run(["git", "-C", self.root, *args], capture_output=True, text=True, timeout=20).stdout.rstrip()
        except (OSError, subprocess.SubprocessError):
            return ""
