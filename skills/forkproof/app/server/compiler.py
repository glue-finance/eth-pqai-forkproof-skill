"""The project and its compiler: where the sources are, which solc reads them, and the program tree it returns.

Nothing here generates code. The compiler is asked for the analysed program tree only (every name resolved to its
declaration), which takes about a second for a mid-sized project. Two ways, tried in this order:

1. `solc --standard-json` with `outputSelection: ast`, using the solc the project pins (found where Foundry's svm or
   Hardhat keeps its compilers, or on PATH). Foundry downloads a compiler only at its first build, so a machine where it
   was just installed has none: forge is then asked to fetch it, by building one empty contract in a temporary folder;
2. `forge build --ast`, reading the trees out of the build artifacts. It is a whole build, with the project's own optimiser
   settings: minutes, and many gigabytes, on a large project. So it runs only for what Foundry can solve and one solc cannot:
   files that ask for different compiler versions, an import that only Foundry can find, a machine with no solc that starts.
   An error in the source is no such thing: a build would meet it again, so the error is returned at once, with its file and
   line. The build goes into a temporary folder: reading a project writes nothing in it.
"""
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

SKIP_DIRS = {"node_modules", "lib", "out", "cache", "artifacts", "broadcast", ".git", "dependencies", "typechain",
             "typechain-types", "coverage", "audit-poc"}

# A folder INSIDE the source folder whose name says tests, mocks or a testing tool's harness. Its name alone decides
# nothing: `Project.helpers` reads who imports it and which deploy script names it before one file of it is left out
# of the app.
HELPER_DIRS = {"test", "tests", "testing", "mock", "mocks", "harness", "harnesses", "fixtures", "echidna", "medusa",
               "certora", "halmos", "fuzz"}
# Where a project keeps what deploys it, and the kinds of file read there.
DEPLOY_DIRS = ("script", "scripts", "deploy", "deployments", "ignition", "migrations", "tasks")
DEPLOY_EXTS = (".sol", ".js", ".ts", ".mjs", ".cjs", ".sh", ".py", ".json", ".toml", ".yml", ".yaml")
DEPLOY_FILES = {"makefile", "justfile", "taskfile", "procfile"}
_DEPLOYS = re.compile(r"(?i)\b(?:deploy\w*|broadcast|forge\s+create|forge\s+script|hardhat\s+run|ignition|cast\s+send)\b")
LOCK_FILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "foundry.lock", "soldeer.lock", "tsconfig.json"}
_IMPORT = re.compile(r"""\bimport\b[^"';]*?["']([^"'\n]+)["']""")
_DECLARES = re.compile(r"\b(?:abstract\s+)?(?:contract|library)\s+([A-Za-z_$][\w$]*)")
_COMMENT = re.compile(r'"(?:[^"\\\n]|\\.)*"|' r"'(?:[^'\\\n]|\\.)*'|" r"//[^\n]*|/\*.*?\*/", re.S)


def stop_tree(pid, itself=True):
    """Stop a program with every program it started, and what those started: a build runs a compiler for each version of the code,
    and a compiler goes on when only the build is stopped. With `itself=False` only what it started."""
    found = [pid]
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, timeout=30)
            return
        under = {}
        for line in subprocess.run(["ps", "-A", "-o", "pid=,ppid="], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30).stdout.split("\n"):
            two = line.split()
            if len(two) == 2 and two[0].isdigit() and two[1].isdigit():
                under.setdefault(int(two[1]), []).append(int(two[0]))
        for one in found:                                       # the list grows while it is read: the ones below, then the ones below those
            found += under.get(one, [])
    except (OSError, subprocess.SubprocessError):               # no `ps` here: the program itself, then
        pass
    for one in found if itself else found[1:]:
        try:
            os.kill(one, signal.SIGKILL)
        except OSError:
            pass


def run_whole(cmd, cwd, timeout, given=None, env=None):
    """(exit code, output, errors) of a program. When its time is over, or this program is interrupted, everything it started
    ends with it."""
    p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.PIPE if given is not None else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, encoding="utf-8", errors="replace", env=env)
    try:
        out, err = p.communicate(given, timeout=timeout)
        return p.returncode, out, err
    except BaseException:                                       # its time is over, or Ctrl-C: nothing is left running behind
        if p.poll() is None:
            stop_tree(p.pid)
        p.communicate()
        raise


def _no_comments(text):
    """The text with every comment blanked, each line where it was (a string keeps what it holds)."""
    def blank(m):
        t = m.group(0)
        return t if t[0] in "\"'" else re.sub(r"[^\n]", " ", t)
    return _COMMENT.sub(blank, text)

# A test file that stands beside the code it tests, and a script that does: `src/Vault.t.sol`, `src/Deploy.s.sol`. The name
# alone decides nothing here either (`Project.helpers`).
_BESIDE = re.compile(r"\.[ts]\.sol$")
# A function forge, a prover or a fuzzer runs as a test: what makes a Solidity file outside the test folder a test file.
# `function test() public {}` in a mock or a script tests nothing: it is the known way to keep the file out of a coverage report. Nor does a
# `test()` that gives a value back
IDLE_TEST = re.compile(r"\bfunction\s+test\s*\(\s*\)[^{;]*(?:\{\s*\}|\breturns\b)")
_TESTS = re.compile(r"(?!%s)\bfunction\s+(?:test|invariant|statefulFuzz|check_|prove_|echidna_)\w*\s*\(" % IDLE_TEST.pattern)
FOLDER = "audit"                         # where the documents of the standard stand when the project has no such folder yet

# The audit documents of the standard, each under the key a project uses in .forkproof/config.json, `documents`, to say
# that it keeps that document under a name of its own. `documents.folder` names another folder for all of them at once, but
# for the two in `.forkproof/`. A project that says nothing has the standard names.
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
    # Forkproof's own two lists of questions, answered for the project, stand in its own folder
    "sweep": ".forkproof/SWEEP.md",
    "firms": ".forkproof/firms",         # a folder: one file for each audit firm's list, and their index, README.md
    # what the scripts keep beside them: read by machines, and written by them
    "testPlan": "audit/TEST-PLAN.md",
    "claims": "audit/claims.json",
    "mutants": "audit/mutants.json",
    "mutationLog": "audit/mutation.json",
    "gasFolder": "audit/gas",
}
# Where 1.0.0 to 1.4.0 wrote those two lists. A project that has them there keeps them there.
OLDER = {"sweep": "audit/SWEEP.md", "firms": "audit/external"}
_LISTS = re.compile(r"\bnot an audit by\b|\bpublic lists, answered\b")          # the first lines of a file of a firm's list, and of their index


TEST_ID = re.compile(r"^(?:test|testFuzz|testFork|invariant|statefulFuzz|check|prove)_(?:coverage_)?([A-Z][A-Za-z0-9]*\d[a-z]?)(?:_|$)")


def id_of(name, notice="", own=False):
    """The id a test's name carries, or "". Where the tests keep their own names, one may be called `test_ERC20_pays`: there the word with
    the number is an id only when the test's notice opens with it."""
    m = TEST_ID.match(name)
    return m.group(1) if m and (not own or re.match(re.escape(m.group(1)) + r"\b", notice)) else ""


class Project:
    """A project on disk: its root, its folders, its compiler settings."""

    _fetched = {}       # version asked of forge -> why it gave none ("" when it did): asked once per run, not per read

    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.name = os.path.basename(self.root)
        self.kind = "plain"
        self.src = "src"            # the folder of the contracts; the first one, when the project keeps them in several (src_folders)
        self.test = "test"          # the folder of the tests; the first one, when it keeps them in several (test_folders)
        self.src_folders = ["src"]
        self.said = {}              # which file said where a folder is: {"src": "foundry.toml", ...}
        self.out = "out"
        self.libs = ["lib"]
        self.solc_version = None
        self.profile = {}       # the plain settings of foundry.toml's default profile, as written
        self.remappings = []
        self.config = {}        # .forkproof/config.json, as written
        self._helpers = None    # (when it was read, what `helpers` found)
        self._tests = None      # (when it was read, every folder of tests)
        self._names = None      # (when it was read, every file of the repository by its name)
        self._detect()

    # ── the project's own names ──
    @staticmethod
    def _within(path):
        """A path the settings name, as it is written in the project, or None when it is none or leaves the project."""
        if not isinstance(path, str) or not path.strip():
            return None
        rel = os.path.normpath(path.strip()).replace(os.sep, "/")
        return None if rel.startswith(("../", "/")) or rel in ("..", ".") or re.match(r"^[A-Za-z]:", rel) else rel

    def doc(self, key):
        """Where the project keeps one document of the standard: the standard's own path, unless
        .forkproof/config.json names another under `documents` (`{"documents": {"security": "docs/SECURITY-AUDIT.md"}}`), or
        another folder for all of them (`{"documents": {"folder": "docs/audit"}}`). A path that leaves the project is not
        taken. A document that was moved since is followed (`moved`). Forkproof's own two lists stand in `.forkproof/`, or
        where an older version wrote them (`OLDER`)."""
        own = self.config.get("documents") if isinstance(self.config.get("documents"), dict) else {}
        named, folder = self._within(own.get(key)), self._within(own.get("folder"))
        if named:
            return self.moved(named) or named
        if key in OLDER:
            older = (folder or FOLDER) + OLDER[key][len(FOLDER):]
            return older if self._listed(key, older) and not os.path.exists(os.path.join(self.root, DOCUMENTS[key])) else DOCUMENTS[key]
        return folder + DOCUMENTS[key][len(FOLDER):] if folder else DOCUMENTS[key]

    def _listed(self, key, path):
        """Did an older version of Forkproof write this list there? A folder `audit/external/` may hold the project's own papers about audit
        firms: it is Forkproof's only when a file in it opens as Forkproof's do."""
        full = os.path.join(self.root, path)
        if key == "sweep":
            return os.path.isfile(full)
        try:
            names = [n for n in sorted(os.listdir(full)) if n.endswith(".md")]
        except OSError:
            return False
        return any(_LISTS.search((self._read(os.path.join(full, n)) or "")[:600]) for n in names)

    def moved(self, path):
        """Where a file of the project went that the settings name and that is not there any more: the one file of the repository
        with its name. None when it is there, or when no file or more than one has the name: then nothing is guessed."""
        if os.path.exists(os.path.join(self.root, path)):
            return None
        there = [p for p in self._by_name().get(os.path.basename(path), []) if os.path.isfile(os.path.join(self.root, p))]
        return there[0] if len(there) == 1 else None

    def _by_name(self):
        now = time.monotonic()
        if not self._names or now - self._names[0] > 5:
            out = {}
            listed = [p for p in (self.git("-c", "core.quotepath=false", "ls-files", "--cached", "--others", "--exclude-standard") or "").split("\n") if p]
            if not listed:                                      # no git here, or a folder git ignores: the files as they stand
                for dirpath, dirnames, filenames in os.walk(self.root):
                    dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
                    listed += [os.path.relpath(os.path.join(dirpath, f), self.root).replace(os.sep, "/") for f in filenames]
                    if len(listed) > 50000:
                        break
            for p in listed:
                if not set(p.split("/")[:-1]) & SKIP_DIRS:
                    out.setdefault(p.rsplit("/", 1)[-1], []).append(p)
            self._names = (now, out)
        return self._names[1]

    def docs_named(self):
        """{standard path: the project's own path} for every document the project keeps under another name."""
        return {std: self.doc(key) for key, std in DOCUMENTS.items() if self.doc(key) != std}

    @property
    def finding(self):
        """The prefix of a finding's id: `F`, so `F-1`, unless the project numbers its findings under letters of its own
        (`{"ids": {"finding": "BUG"}}` reads `BUG-1`)."""
        own = (self.config.get("ids") or {}).get("finding") if isinstance(self.config.get("ids"), dict) else None
        return own if isinstance(own, str) and re.fullmatch(r"[A-Z][A-Za-z]{0,7}", own) else "F"

    @property
    def own_names(self):
        """Do the tests keep the names the project gave them (`{"ids": {"test": "own"}}`)? A project that had tests before Forkproof
        came does: its tests are named and cited as they are, and none owes an id."""
        return isinstance(self.config.get("ids"), dict) and self.config["ids"].get("test") == "own"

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
            self.said = {k: "foundry.toml" for k in ("src", "test") if k in prof}
            self.out = prof.get("out", "out")
            libs = prof.get("libs")
            if libs:
                self.libs = [(a or b).strip("/") for a, b in re.findall(r"\"([^\"]+)\"|'([^']+)'", libs)] or self.libs
            self.solc_version = prof.get("solc") or prof.get("solc_version")
        else:
            named = {}
            for f in ("hardhat.config.js", "hardhat.config.ts", "hardhat.config.cjs", "hardhat.config.mjs"):
                text = self._read(os.path.join(self.root, f))
                if text is not None:
                    self.kind = "hardhat"
                    self.src, self.test, self.out, self.libs = "contracts", "test", "artifacts", ["node_modules"]
                    block = re.search(r"\bpaths\s*:\s*\{([^{}]*)\}", _no_comments(text))
                    for key, word in (("src", "sources"), ("test", "tests")):
                        m = re.search(r"\b" + word + r"\s*:\s*[\"'`]([^\"'`$]+)[\"'`]", block.group(1)) if block else None
                        if m and self._within(m.group(1)):
                            named[key] = self._within(m.group(1))
                            self.said[key] = f
                    break
            self.src, self.test = named.get("src", self.src), named.get("test", self.test)
        for key, usual in (("src", ("src", "contracts")), ("test", ("test", "tests"))):
            # neither the settings nor the toolchain says where, and the usual folder holds no Solidity file: another usual one that
            # does, then the one folder at the top that holds Solidity files of that kind
            if not self._folders(cfg.get(key)) and key not in self.said and not self._walk(getattr(self, key)):
                there = [c for c in usual if self._walk(c)] or self._holding(tests=key == "test")
                if there and (len(there) == 1 or there[0] in usual):
                    setattr(self, key, there[0])
                    self.said[key] = "found"
        self.src_folders = self._folders(cfg.get("src")) or [self.src.strip("/")]
        self.src = self.src_folders[0]
        self.test = (self._folders(cfg.get("test")) or [self.test.strip("/")])[0]
        self.said.update({k: ".forkproof/config.json" for k in ("src", "test") if self._folders(cfg.get(k))})
        self.solc_version = cfg.get("solc", self.solc_version)
        self.remappings = self._remappings()

    @staticmethod
    def _folders(value):
        """The folders a setting names: one, or a list of them. One that leaves the project is not taken."""
        listed = [value] if isinstance(value, str) else value if isinstance(value, list) else []
        return [x for x in ("." if isinstance(v, str) and os.path.normpath(v.strip() or "..") == "." else Project._within(v) for v in listed) if x]

    def _holding(self, tests):
        """The folders at the top of the project that hold Solidity files: the ones with tests in them, or the ones without."""
        out = []
        try:
            names = sorted(os.listdir(self.root))
        except OSError:
            return out
        for name in names:
            if name in SKIP_DIRS or name in DEPLOY_DIRS or name.startswith(".") or not os.path.isdir(os.path.join(self.root, name)) or name in self.libs:
                continue
            files = self._walk(name)
            if files and any(_TESTS.search(_no_comments(self._read(os.path.join(self.root, p)) or "")) for p in files[:400]) == tests:
                out.append(name)
        return out

    @property
    def test_folders(self):
        """Every folder the project keeps Solidity tests in, the first one first: the one its toolchain names, the ones another
        profile of `foundry.toml` names, and the ones found by what they hold (a file with a function forge or a prover runs, in
        a folder that is neither the code, nor a library, nor a project of its own). The settings name them all when they are written
        as a list: then nothing is looked for."""
        named = self._folders(self.config.get("test"))
        if len(named) > 1:
            return named
        now = time.monotonic()
        if not self._tests or now - self._tests[0] > 5:
            self._tests = (now, self._read_tests())
        return [self.test] + [t for t in self._tests[1] if t != self.test]

    def _read_tests(self):
        """{folder: what says that tests are there}, without the first folder."""
        out, inside = {}, lambda p, d: p == d or p.startswith(d.rstrip("/") + "/")
        apart = lambda p: any(inside(p, d) for d in [self.test, *self.src_folders, *out])
        toml = self._read(os.path.join(self.root, "foundry.toml")) or ""
        profile = ""
        for line in toml.split("\n"):
            s = line.strip()
            if s.startswith("["):
                m = re.match(r"\[profile\.([\w-]+)\]$", s.replace(" ", ""))
                profile = m.group(1) if m else ""
            m = re.match(r"test\s*=\s*[\"']([^\"']+)[\"']", s)
            rel = self._within(m.group(1)) if m and profile and profile != "default" else None
            if rel and not apart(rel) and os.path.isdir(os.path.join(self.root, rel)):
                out[rel] = f"foundry.toml, profile {profile}"
        for path in sorted(p for name, ps in self._by_name().items() if name.endswith(".sol") for p in ps):
            top = path.split("/")
            if len(top) < 2 or apart(path) or top[0] in DEPLOY_DIRS or path.startswith(".") or self._own_project(path) or path.endswith(".s.sol") \
                    or inside(path, str(self.profile.get("script") or "script").strip("/")):
                continue
            if _TESTS.search(_no_comments(self._read(os.path.join(self.root, path)) or "")):
                # the folder at the top, unless the code or another known folder stands in it: then the file's own folder
                folder = top[0] if not any(inside(d, top[0]) for d in [self.test, *self.src_folders, *out]) else "/".join(top[:-1])
                out[folder] = "it holds tests"
        return out

    def _own_project(self, path):
        """Does a folder between the project and this file hold a toolchain's settings of its own? Then it is another project."""
        parts = path.split("/")[:-1]
        return any(os.path.isfile(os.path.join(self.root, *parts[:i], f)) for i in range(1, len(parts) + 1)
                   for f in ("foundry.toml", "hardhat.config.js", "hardhat.config.ts", "hardhat.config.cjs", "hardhat.config.mjs"))

    @staticmethod
    def _read(path):
        try:
            with open(path, encoding="utf-8") as f:
                return f.read()
        except (OSError, UnicodeDecodeError):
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
        """The plain `key = value` lines of `[profile.default]`, a list over several lines too (no TOML library: Python 3.9 has none)."""
        out, on, more = {}, False, None
        for line in toml.split("\n"):
            s = line.strip()
            if more:                                            # inside a list that did not end on its line
                s = re.sub(r"(^|\s)#.*$", "", s)
                out[more] += " " + s
                more = None if "]" in s else more
                continue
            if s.startswith("["):
                on = s.replace(" ", "") == "[profile.default]"
                continue
            if on and "=" in s and not s.startswith("#"):
                k, _, v = s.partition("=")
                v = v.split(" #")[0].strip()
                out[k.strip()] = v.strip('"').strip("'") if not v.startswith("[") else v
                more = k.strip() if v.startswith("[") and "]" not in v else None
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
    def _walk(self, folder):
        base = os.path.join(self.root, folder)
        found = []
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
            for f in filenames:
                if f.endswith(".sol"):
                    found.append(os.path.relpath(os.path.join(dirpath, f), self.root).replace(os.sep, "/"))
        return sorted(found)

    @staticmethod
    def _under(path, folder):
        return folder in ("", ".") or path == folder or path.startswith(folder + "/")

    def _walk_all(self, folders):
        """Every Solidity file under these folders, once and sorted. A folder of tests inside a folder of code is told apart by `helpers`."""
        return sorted({p for d in folders for p in self._walk(d)})

    def sources(self, folder):
        """Every .sol file under a folder of the project, relative to the root, sorted. `src` answers with every folder of
        contracts, without what `helpers` sets aside as test code, and `test` with every folder of tests, and that with them."""
        if folder == self.src:
            aside = self._aside()
            return [p for p in self._walk_all(self.src_folders) if not p.startswith(aside)] if aside else self._walk_all(self.src_folders)
        if folder == self.test:
            aside, code = self._aside(), self._walk_all(self.src_folders)
            found = {p for p in self._walk_all(self.test_folders) if not self.in_src(p)}
            return sorted(found | ({p for p in code if p.startswith(aside)} if aside else set()))
        return self._walk(folder)

    def in_src(self, path):
        if not any(self._under(path, d) for d in self.src_folders):
            return False
        if any(d in ("", ".") for d in self.src_folders) and (path.split("/")[0] in SKIP_DIRS | set(DEPLOY_DIRS) | set(self.libs) or self._under(path, self.test)):
            return False                                        # the contracts stand at the project's top, beside everything else
        aside = self._aside()
        return not (aside and path.startswith(aside))

    def in_test(self, path):
        if self.in_src(path):
            return False
        aside = self._aside()
        return any(d not in ("", ".") and path.startswith(d + "/") for d in self.test_folders) or bool(aside and path.startswith(aside))

    # ── what deploys the app ──
    def _deploy_files(self):
        """Every file that can hold the command that deploys: the deploy folders whole, and the files that sit at the
        project's root or among its workflows (a Makefile, a package.json, a shell script). (folder, path, text)."""
        if "_deploy" not in self.__dict__:
            found = []
            for folder in dict.fromkeys(list(DEPLOY_DIRS) + [x for x in (self.profile.get("script"),) if x] + ["", ".github/workflows"]):
                top = os.path.join(self.root, folder) if folder else self.root
                if not os.path.isdir(top) or folder and any(self._under(folder, d) for d in self.src_folders if d not in ("", ".")) or folder in self.test_folders:
                    continue
                for dirpath, dirnames, filenames in os.walk(top):
                    dirnames[:] = [] if folder in ("", ".github/workflows") else [x for x in dirnames if x not in SKIP_DIRS and not x.startswith(".")]
                    for f in sorted(filenames):
                        full = os.path.join(dirpath, f)
                        try:
                            if not (f.endswith(DEPLOY_EXTS) or f.lower() in DEPLOY_FILES) or f.lower() in LOCK_FILES or f.startswith(".") \
                                    or len(found) >= 4000 or os.path.getsize(full) > 2000000:
                                continue
                        except OSError:
                            continue
                        found.append((folder, os.path.relpath(full, self.root).replace(os.sep, "/"), self._read(full) or ""))
            self._deploy = found
        return self._deploy

    def by_hand(self):
        """The contracts of the source folder a deploy file creates directly: {name: "file:line"}. Whoever runs that file is
        the creator such a contract sees. A script that only talks to a contract already there does not create it."""
        if "_hand" not in self.__dict__:
            names, out = set(), {}
            for path in self.sources(self.src):
                names |= {m.group(1) for m in _DECLARES.finditer(_no_comments(self._read(os.path.join(self.root, path)) or ""))}
            for folder, rel, raw in self._deploy_files() if names else ():
                text = _no_comments(raw) if rel.endswith((".sol", ".js", ".ts", ".mjs", ".cjs")) else raw
                lines = None
                for m in re.finditer(r"(?<![\w$])[A-Za-z_$][\w$]*(?![\w$])", text):
                    n = m.group(0)
                    if n not in names or n in out:
                        continue
                    before, after = text[max(0, m.start() - 60):m.start()], text[m.end():m.end() + 24]
                    if rel.endswith(".sol"):
                        made = re.search(r"\bnew\s+$", before) or (re.search(r"\btype\s*\(\s*$", before) and re.match(r"\s*\)\s*\.\s*creationCode", after)) \
                            or re.search(r"\"[^\"\n]*$", before) and "import" not in before
                    else:
                        made = not re.search(r"(?:\bgetContractAt|\battach|\bimport\b[^\n]*|\brequire)\s*\(?\s*[\"'{][^\"'\n]*$", before)
                        if made and folder in ("", ".github/workflows"):
                            lines = lines or text.split("\n")
                            at = text.count("\n", 0, m.start())
                            made = _DEPLOYS.search("\n".join(lines[max(0, at - 3):at + 4]))
                    if made:
                        out[n] = f"{rel}:{text.count(chr(10), 0, m.start()) + 1}"
            self._hand = out
        return self._hand

    # ── test code kept inside the source folder ──
    def _aside(self):
        """What is set aside, each folder as a prefix that ends with `/` and each file whole: a tuple `str.startswith` takes."""
        return self.helpers()["prefixes"]

    def helpers(self):
        """The folders of the source folder that are test code, and the ones that only look like it.

        {"aside": [{"folder", "files", "read", "scripts"}], "kept": [{"folder", "by", "line", "text", "why"}], "prefixes": (...)}

        A file that stands beside the code and is named like a test or a script (`Vault.t.sol`, `Deploy.s.sol`) is read by the same
        rule, alone. A folder is set aside when THREE things hold, each read from the files on disk: its own name says tests or
        mocks (`HELPER_DIRS`, or it is the test folder the project's own settings name); no file of the source folder
        outside it imports one of its files; and no file of a deploy folder names one of its files or one of the
        contracts it declares. One import this reader cannot place, with the name of a file of the folder, keeps the
        folder with the app: the cautious side, with the line. A folder that is kept is read as the app."""
        now = time.monotonic()
        if self._helpers and now - self._helpers[0] < 5:
            return self._helpers[1]
        out = self._read_helpers()
        self._helpers = (time.monotonic(), out)
        return out

    def _read_helpers(self):
        folders, app, read = {}, [], set()              # a candidate folder or file -> its files; every other file of the source folders
        for top in self.src_folders:
            base = top + "/" if top not in ("", ".") else ""
            own_test = self.test + "/" if base and self.test.startswith(base) else None
            for path in self._walk(top):
                if path in read:
                    continue                                    # one source folder inside another
                read.add(path)
                parts = path[len(base):].split("/")[:-1]
                at = next((i for i, seg in enumerate(parts) if seg.lower() in HELPER_DIRS), None)
                named = base + "/".join(parts[:at + 1]) if at is not None else None
                if own_test and path.startswith(own_test) and (named is None or len(named) >= len(own_test) - 1):
                    folders.setdefault(own_test[:-1], []).append(path)
                elif named is not None:
                    folders.setdefault(named, []).append(path)
                elif _BESIDE.search(path):
                    folders.setdefault(path, []).append(path)
                else:
                    app.append(path)
        if not folders:
            return {"aside": [], "kept": [], "prefixes": ()}
        owner = lambda path: next((d for d in folders if path == d or path.startswith(d + "/")), None)
        shown = lambda d: f"`{d}`" if d.endswith(".sol") else f"`{d}/`"
        names = {d: {os.path.basename(f) for f in files} for d, files in folders.items()}
        kept = {}

        def keep(d, by, line, text, why):
            kept.setdefault(d, {"folder": d, "by": by, "line": line, "text": " ".join(text.split())[:160], "why": why})

        def imports_of(path, text):
            """Each import of a file: its line, its text, the candidate folder it reaches or None, whether it was placed."""
            for m in _IMPORT.finditer(text):
                imp, line = m.group(1), text.count("\n", 0, m.start()) + 1
                tries = []
                if imp.startswith("."):
                    tries.append(os.path.normpath(os.path.join(os.path.dirname(path), imp)).replace(os.sep, "/"))
                else:
                    for r in sorted(self.remappings, key=lambda r: -len(r.split("=")[0])):
                        pre, _, to = r.partition("=")
                        pre = pre.split(":")[-1]
                        if pre and imp.startswith(pre):
                            tries.append(os.path.normpath(os.path.join(to, imp[len(pre):])).replace(os.sep, "/"))
                    tries += [os.path.normpath(os.path.join(top, imp)).replace(os.sep, "/") for top in ["", *self.src_folders] + list(self.libs)]
                hit = next((owner(t) for t in tries if owner(t)), None)
                placed = hit is not None or any(os.path.isfile(os.path.join(self.root, t)) for t in tries)
                yield line, m.group(0), hit, placed, imp

        def read_sol(path, why_import, why_lost):
            text = _no_comments(self._read(os.path.join(self.root, path)) or "")
            for line, stmt, hit, placed, imp in imports_of(path, text):
                if hit:
                    keep(hit, path, line, stmt, why_import)
                elif not placed:
                    for d in folders:
                        if os.path.basename(imp) in names[d]:
                            keep(d, path, line, stmt, why_lost)
            return text

        for path in app:
            read_sol(path, "a file of the app imports it", "an import this reader could not place carries the name of one of its files")
        # the deploy folders: a script that names a file of the folder, or a contract the folder declares, deploys it
        declared = {}
        for d, files in folders.items():
            for f in files:
                for m in _DECLARES.finditer(_no_comments(self._read(os.path.join(self.root, f)) or "")):
                    declared.setdefault(d, set()).add(m.group(1))
        scripts = 0
        for folder, rel, raw in self._deploy_files():
            scripts += 1
            text = read_sol(rel, "a deploy script imports it", "an import of a deploy script that this reader could not place carries the name of one of its files") \
                if rel.endswith(".sol") else raw
            lines = text.split("\n")
            for d in folders:
                if d in kept:
                    continue
                hits = [m for n in sorted(declared.get(d, ())) for m in re.finditer(r"(?<![\w$])" + re.escape(n) + r"(?![\w$])", text)] \
                    + [m for p in folders[d] for m in re.finditer(re.escape(p), text)]
                for hit in sorted(hits, key=lambda m: m.start()):
                    line = text.count("\n", 0, hit.start()) + 1
                    # a file of a deploy folder deploys what it names; a file at the root or a workflow runs the tests and
                    # the analysers too, so there a name counts beside a word about deploying (three lines each way)
                    if folder not in ("", ".github/workflows"):
                        keep(d, rel, line, lines[line - 1], "a deploy script names it")
                    elif _DEPLOYS.search("\n".join(lines[max(0, line - 4):line + 3])):
                        keep(d, rel, line, lines[line - 1], "a line about deploying names it")
                    if d in kept:
                        break
        # a candidate that a KEPT candidate imports is used by the app too: until nothing changes
        again = True
        while again:
            again = False
            for d in [d for d in folders if d in kept]:
                for path in folders[d]:
                    for line, stmt, hit, placed, imp in imports_of(path, _no_comments(self._read(os.path.join(self.root, path)) or "")):
                        if hit and hit not in kept:
                            keep(hit, path, line, stmt, "a folder that is read as the app imports it")
                            again = True
        n = lambda k, one, many: f"{k} {one if k == 1 else many}"
        read = len(app) + sum(len(folders[d]) for d in kept)
        aside = [{"folder": d, "files": len(folders[d]), "read": read, "scripts": scripts,
                  "says": f"{shown(d)}{'' if d.endswith('.sol') else ' (' + n(len(folders[d]), 'file', 'files') + ')'} is read as test code and not as the app. Its name says so; "
                          f"{'the one other Solidity file' if read == 1 else f'none of the {read} other Solidity files'} of {' and '.join(f'`{x}/`' for x in self.src_folders)} "
                          f"{'does not import' if read == 1 else 'imports'} a file of it; and "
                          + (f"neither a deploy script nor a line about deploying, in a file at the project's root or in a workflow, names a "
                             f"file of it or a contract it declares ({n(scripts, 'file', 'files')} read)." if scripts
                             else "the project has no deploy script and no file at its root that could name it.")}
                 for d in sorted(folders) if d not in kept]
        for k in kept.values():
            k["says"] = f"{shown(k['folder'])} is named like test code and is read as the app, because {k['why']}: `{k['by']}:{k['line']}` (`{k['text']}`)."
        return {"aside": aside, "kept": [kept[d] for d in sorted(kept)], "prefixes": tuple(a["folder"] if a["folder"].endswith(".sol") else a["folder"] + "/" for a in aside)}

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
            return {"sources": {}}, [f"No .sol file under {' or '.join(f'`{d}/`' for d in self.src_folders)} of {self.root}."], "none"
        solc, ver = self.solc()
        why = ""
        if not solc and shutil.which("forge"):
            why = self._fetch_solc()
            solc, ver = self.solc()
        build = ""                                              # why Foundry can read what this solc could not, or nothing
        if solc:
            out, first, build = self._ask_solc(solc, files)
            if out is not None and (not first or out.get("sources")):
                return out, [self._said(e) for e in first], f"solc {ver}"
            first = [self._said(e) for e in first]
        else:
            first = [why or "No solc was found (looked where Foundry's svm and Hardhat keep compilers, and on PATH)."]
            build = "no solc was found"
        gone = next((m.group(1) for m in (re.search(r'Source "([^"]+)" not found', e) for e in first) if m), "")
        if gone and not build:
            lib = gone.split("/")[0]
            if self._imported_by_place(first, gone):
                print(f"`{gone}` is imported by its place and there is no such file", file=sys.stderr, flush=True)
            else:
                repo = " (forge install foundry-rs/forge-std)" if lib == "forge-std" else ""
                print(f"`{gone}` is imported and is not in the project: install the library `{lib}`{repo}. Until then "
                      "`forge build` fails too, and only what compiles without it is read", file=sys.stderr, flush=True)
        if build and self.kind == "foundry" and shutil.which("forge"):
            # this builds the project, which can take minutes on a large one: say so before it starts
            print(f"The compiler could not read the project in one run ({build}). Foundry builds it instead, which can "
                  "take minutes on a large project", file=sys.stderr, flush=True)
            out, errs = self._forge_ast(files)
            if out["sources"]:
                return out, errs, "forge build --ast"
            return out, first + errs, "none"
        return {"sources": {}}, first, "none"

    @staticmethod
    def _said(e):
        return e.get("formattedMessage") or e.get("message") or "" if isinstance(e, dict) else str(e)

    def _ask_solc(self, solc, files):
        """(what one run of solc answered or None, its errors, why Foundry can read what it could not or "")."""
        settings = {"remappings": self.remappings, "outputSelection": {"*": {"": ["ast"]}}}
        if re.match(r"^[a-zA-Z]+$", self.profile.get("evm_version") or ""):
            settings["evmVersion"] = self.profile["evm_version"].lower()      # an instruction of a later fork is an error without it
        cmd = [solc, "--standard-json", "--base-path", self.root, "--allow-paths", ",".join(self._allowed())]
        nm = os.path.join(self.root, "node_modules")
        beside = list(dict.fromkeys(([nm] if os.path.isdir(nm) else []) + self._listed_paths("include_paths")))
        for at in beside:
            cmd += ["--include-path", at]
        while True:
            inp = {"language": "Solidity", "sources": {p: {"urls": [p]} for p in files}, "settings": settings}
            try:
                code, said, err = run_whole(cmd, self.root, 600, json.dumps(inp))
                out = json.loads(said)
            except subprocess.TimeoutExpired:
                return None, ["solc read for ten minutes and had not ended, so it was stopped."], ""
            except (OSError, ValueError, subprocess.SubprocessError) as e:
                return None, [f"solc could not be run: {e}"], "solc could not be run"
            errors = [e for e in out.get("errors", []) if e.get("severity") == "error"]
            if "evmVersion" in settings and any("EVM version" in self._said(e) and not e.get("sourceLocation") for e in errors):
                del settings["evmVersion"]                      # this solc does not know that name: its own latest rules read the code
                continue
            self._placed(out, beside)
            return out, errors, self._for_foundry(errors) if errors and not out.get("sources") else ""

    def _placed(self, out, beside):
        """A file that solc found in a folder of libraries has the name of its import (`@acme/token/Token.sol`). Give it the name of
        its place (`node_modules/@acme/token/Token.sol`), as every other file has one: by it the text is read and kept."""
        named = {}
        for name in out.get("sources") or {}:
            if not os.path.isabs(name) and not os.path.isfile(os.path.join(self.root, name)):
                at = next((x for x in (os.path.join(top, name) for top in beside) if os.path.isfile(x)), None)
                if at:
                    rel = os.path.relpath(at, self.root).replace(os.sep, "/")
                    named[name] = at if rel.startswith("../") else rel
        if named:
            out["sources"] = {named.get(name, name): s for name, s in out["sources"].items()}
            for s in out["sources"].values():
                ast = s.get("ast") or {}
                for n in [ast, *(n for n in ast.get("nodes") or [] if n.get("nodeType") == "ImportDirective")]:
                    if n.get("absolutePath") in named:
                        n["absolutePath"] = named[n["absolutePath"]]

    def _for_foundry(self, errors):
        """Why Foundry can read what one solc could not, or "". Every error must be one that Foundry solves: a file that asks for
        another compiler version (what else is wrong in that file can come from the wrong version), an import whose file is
        somewhere Foundry looks, or a setting that solc refused. One error of the source among them, and a build would end in the
        same error after minutes: then there is no build."""
        at = lambda e: (e.get("sourceLocation") or {}).get("file") or ""
        other = {at(e) for e in errors if "requires different compiler version" in self._said(e)} - {""}
        why = ["its files ask for different compiler versions, which is no error"] if other else []
        for e in errors:
            said = self._said(e)
            gone = re.search(r'Source "([^"]+)" not found', said)
            if at(e) in other:
                continue
            if gone and not self._imported_by_place([said], gone.group(1)) and self._somewhere(gone.group(1)):
                why.append(f"`{gone.group(1)}` is imported, and this solc does not find it")
            elif not at(e) and e.get("type") == "JSONError":
                why.append("solc refused the settings: " + said.strip().split("\n")[0][:160])
            else:
                return ""
        return why[0] if why else ""

    def _imported_by_place(self, errors, name):
        """Is the file that is not found imported by its place, as `./Gone.sol`? No library and no remapping finds such a file."""
        for said in errors:
            if f'"{name}"' in said:
                m = re.search(r"-->\s*([^\n]+?):(\d+):\d+", said)
                lines = (self._read(os.path.join(self.root, m.group(1))) or "").split("\n") if m else []
                # an import can take several lines: the path is on the line named, or on one of the next
                text = "\n".join(lines[int(m.group(2)) - 1:int(m.group(2)) + 40]) if m else ""
                path = re.search(r"[\"']([^\"'\n]+)[\"']", text)
                if path:
                    return path.group(1).startswith(".")
        return False

    def _somewhere(self, name):
        """Is the file of that import in a place where Foundry looks: the project, its libraries, the folders its settings add? The
        import names a library and a path in it (`solmate/tokens/ERC20.sol`): the file must stand at that path in a folder with
        the library's name, or in its folder of code (`lib/solmate/src/tokens/ERC20.sol`). Another file that is called the same is
        not it."""
        lib, _, rest = name.strip("/").partition("/")
        base = os.path.basename(name)
        there = re.compile(r"/[^/]*" + re.escape(lib.lstrip("@")) + r"[^/]*(?:/(?:src|contracts|source))?/" + re.escape(rest) + "$" if rest else "/" + re.escape(lib) + "$", re.I)
        for top in [self.root] + self._listed_paths("include_paths") + self._listed_paths("allow_paths"):
            for folder, dirs, names in os.walk(top):
                if base in names and there.search("/" + os.path.relpath(os.path.join(folder, base), os.path.dirname(top)).replace(os.sep, "/")):
                    return True
                dirs[:] = [d for d in dirs if d not in (".git", "out", "cache", "artifacts", "broadcast", self.out)]
        return False

    def _listed_paths(self, key):
        """The folders a list of foundry.toml names, those that exist."""
        out = []
        for a, b in re.findall(r"\"([^\"]+)\"|'([^']+)'", self.profile.get(key) or ""):
            at = os.path.abspath(os.path.join(self.root, os.path.expanduser(a or b)))
            if os.path.isdir(at):
                out.append(at)
        return out

    def _allowed(self):
        """The folders solc may read: the project, and the real place of every folder of it that is a link (a `lib` or
        a `node_modules` linked from a monorepo's root). Without them solc refuses each import that resolves there."""
        allowed = [self.root] + self._listed_paths("allow_paths") + self._listed_paths("include_paths")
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

    def _forge_ast(self, files=()):
        """The trees of `files` and of what they import, out of a build. Only these files are asked for: a script or a test with an
        error in it does not end the reading of the contracts."""
        # A fresh build each time: one that reuses an earlier one numbers the changed files apart from the others.
        with tempfile.TemporaryDirectory(prefix="forkproof-") as d:
            built, cache = os.path.join(d, "out"), os.path.join(d, "cache")
            try:
                # `--build-info` keeps, for each run of a compiler, the tree of EVERY file of that run: the artifacts alone
                # hold one tree for a file two runs compiled, and which run wrote it changes from one build to the next
                cmd = ["forge", "build", "--ast", "--build-info", "--out", built, "--cache-path", cache]
                asked = list(files) if sum(len(f) + 1 for f in files) < 20_000 else \
                    [d for d in dict.fromkeys([*self.src_folders, *(self.test_folders if any(self.in_test(f) for f in files) else [])]) if os.path.isdir(os.path.join(self.root, d))]
                env = {**os.environ, "FOUNDRY_LINT_LINT_ON_BUILD": "false"}
                code, said, err = run_whole(cmd + asked, self.root, 1800, env=env)
                if code and asked and re.search(r"unexpected argument|wasn't expected", err):       # an older forge builds everything or nothing
                    code, said, err = run_whole(cmd, self.root, 1800, env=env)
            except subprocess.TimeoutExpired:
                return {"sources": {}}, ["`forge build` ran for half an hour and had not ended, so it was stopped."]
            except (OSError, subprocess.SubprocessError) as e:
                return {"sources": {}}, [f"forge could not be run: {e}"]
            if code != 0:
                return {"sources": {}}, [(err or said)[-4000:]]
            units = self._units(built, cache)
            sources = self._merge(units)
            lost = self._unjoined(sources, self.in_src)
            if lost:
                # nothing is read from trees with holes in them: a call through a lost reference would be missed in silence
                names = ", ".join(f"`{path}` ({n})" for path, n in lost[:4]) + (f" and {len(lost) - 4} more" if len(lost) > 4 else "")
                return {"sources": {}}, [f"Foundry compiled this project in {len(units)} runs, and {sum(n for _, n in lost)} references in the "
                                         f"contracts point at a declaration that no run's tree holds: {names}. A call through one of them "
                                         "would be missed, so nothing is read. A current Foundry keeps the trees of every run: `foundryup`."]
            return {"sources": sources}, []

    def _units(self, built, cache):
        """[{path: (file id, tree)}], one entry per run of a compiler: forge runs one solc for each version it needs, and
        each run numbers its files and its nodes from zero."""
        whole = []                                      # the runs as the compiler handed them back, each with all its files
        for info in sorted(glob.glob(os.path.join(built, "build-info", "*.json"))):
            given = ((self._read_json(info) or {}).get("output") or {}).get("sources") or {}
            unit = {}
            for path, v in given.items():
                ast = v.get("ast") if isinstance(v, dict) else None
                if isinstance(ast, dict) and isinstance(v.get("id"), int):
                    unit.setdefault(ast.get("absolutePath") or path, (v["id"], ast))
            if unit:
                whole.append(unit)
        if whole:
            # the largest run first, and two of one size in the order of their files: the same folder is read the same way twice
            return sorted(whole, key=lambda u: (-len(u), sorted(u)))
        # a forge that writes no tree into its build record: the artifacts, one tree for each file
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

    @staticmethod
    def _unjoined(sources, mine=lambda path: True):
        """[(file, how many)]: the references, in the files `mine` accepts, to a declaration that no tree holds. Trees joined
        out of several runs have such holes when one run's tree of a shared file is missing."""
        held, refs = set(), {}
        for path, s in sources.items():
            stack, own = [s["ast"]], mine(path)
            while stack:
                x = stack.pop()
                if isinstance(x, dict):
                    if "nodeType" in x and isinstance(x.get("id"), int):
                        held.add(x["id"])
                    r = x.get("referencedDeclaration")
                    if own and isinstance(r, int) and not isinstance(r, bool) and r >= 0:
                        refs.setdefault(path, []).append(r)
                    stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
                else:
                    stack.extend(v for v in x if isinstance(v, (dict, list)))
        out = [(path, sum(1 for r in rs if r not in held)) for path, rs in sorted(refs.items())]
        return [(path, n) for path, n in out if n]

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
