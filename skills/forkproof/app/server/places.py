"""Where each kind of thing is in a repository, as the repository itself keeps it.

A repository is organised by the people who build it. Forkproof reads its contracts, its tests and its documents where they
are, says how it knows that they are there, and says where a new one of the same kind goes: beside the ones that exist. It
moves nothing, copies nothing and renames nothing. What is only Forkproof's own is in one folder, `.forkproof/`.

  <project>/.forkproof/places.json     the map, folder by folder, written by scripts/places.py: an AI or a person reads there where
                                       everything is, and scripts/check_docs.py says when it is not true any more
  <project>/.forkproof/config.json     `src`, `test` (one folder, or a list), `documents`: only when the project has to say it

What a test is for is read from the test, not from its folder: an invariant is a function a fuzzer runs, a test of the gas
measures gas, a test against a live chain asks for one. A folder's name decides nothing but the word "gas". A proof is found the
same way, by proofs.py, and stays with its settings and its documents in the folder the project gave it.

Nothing here needs a compiler: `of` reads the files as text, and `homes` uses the index when there is one.
"""
import collections
import json
import os
import re
import time

import compiler
import livechain
import proofs
import scripted
import versions

FILE = ".forkproof/places.json"
MANY = 7                                # the most places one kind is listed with
OWN = ".forkproof"
GATE = ".forkproof/check.sh"            # where init.py writes the gate; a project set up before 1.5.0 has it in scripts/
KINDS = [
    ("unit", "unit and fuzz tests", "one call, one refusal, one rounding, with chosen or random numbers"),
    ("invariant", "invariants", "what must hold after any order of calls, run by a fuzzer"),
    ("gas", "gas tests", "what a call costs, measured"),
    ("live", "tests against a live chain", "the contracts beside the tokens and protocols that are already deployed"),
    ("symbolic", "symbolic tests", "a promise proved for every input, up to the bound the prover was given"),
]
KIND = {k: name for k, name, _ in KINDS}
_FN = re.compile(r"\bfunction\s+((?:test|invariant|statefulFuzz|check_|prove_|echidna_|property_)\w*)\s*\(([^)]*)\)([^{;]*)")
_OUTSIDE = re.compile(r"\b(?:public|external)\b")
_GAS = re.compile(r"\b(?:GasMeter|snapshotGasLastCall|startSnapshotGas|snapshotValue)\b")
_GAS_NAME = re.compile(r"(^|/)gas(?=[/._-]|$)|(^|[a-z0-9_/-])Gas(?=[A-Z0-9_.]|$)")
_TITLES = {"unit": "", "invariant": "Invariant", "gas": "Gas", "live": "Fork", "symbolic": "Symbolic"}
_FOLDERS = {"unit": "", "invariant": "invariant", "gas": "gas", "live": "fork", "symbolic": "symbolic"}      # the standard's own, for a project that has none
TOOLS = [("Echidna", re.compile(r"(^|/)echidna[\w.-]*\.ya?ml$")), ("Medusa", re.compile(r"(^|/)medusa[\w.-]*\.json$")), ("Wake", re.compile(r"(^|/)wake\.toml$")),
         ("Slither", re.compile(r"(^|/)slither[\w.-]*\.(?:json|ya?ml)$")), ("Aderyn", re.compile(r"(^|/)aderyn\.toml$")), ("Solhint", re.compile(r"(^|/)\.solhint[\w.-]*$"))]
# a document of the project that, by its name, may already be what one document of the standard is for. A name is no proof: it
# is said, and nobody is told that the two are one
ROLES = {
    "security": r"threat[-_ ]?model|security[-_ ]?(?:model|audit|assumptions|review|analysis)|trust[-_ ]?(?:model|assumptions)",
    "findings": r"findings|known[-_ ]?issues|issues[-_ ]?ledger|audit[-_ ]?findings",
    "why": r"why|design[-_ ]?(?:decisions|choices|rationale)|decisions|rationale",
    "architecture": r"architecture|system[-_ ]?(?:design|overview)|technical[-_ ]?overview",
    "dependencies": r"dependencies|external[-_ ]?dependencies",
    "attackMap": r"attack[-_ ]?(?:map|vectors|surface)",
    "forkExposure": r"fork[-_ ]?exposure|ethereum[-_ ]?(?:upgrades|forks)",
    "gasCosts": r"gas[-_ ]?(?:costs?|report|ledger|table)",
    "testsList": r"tests?[-_ ]?list",
    "mutation": r"mutation(?:[-_ ]?(?:testing|report|results))?",
}
_ROLE = {k: re.compile(r"(?:%s)" % rx, re.I) for k, rx in ROLES.items()}
# `SECURITY.md` is two things: the page where GitHub says how to report a bug, and in many projects the threat model
_REPORTS = re.compile(r"\breport(?:ing)?\s+(?:(?:an?|any|the|all|suspected|potential|possible|security)\s+)*(?:vulnerabilit|bug|issue|problem)|\bdisclos(?:e|ure|ing)\b|bug bounty|supported versions|security policy", re.I)
_THREATS = re.compile(r"^#{1,6}[^\n]*\b(?:threat|trust|assumption|guarantee|invariant|actor|attack|adversar)", re.I | re.M)
NAMES = {"security": "the threat model", "findings": "the ledger of findings", "why": "the reasons of the design", "architecture": "how the contracts fit together",
         "dependencies": "what the contracts need besides the chain", "attackMap": "the attacks that were tried", "forkExposure": "what Ethereum's coming changes do to the code",
         "gasCosts": "the gas table", "testsList": "the list of the tests", "mutation": "the bugs planted to try the tests", "claimsMap": "each promise of the comments and its test",
         "startHere": "the page for an auditor", "sweep": "the list of bug classes, answered", "firms": "the audit firms' public questions, answered"}
_READ, _KEPT, _OTHERS = {}, {}, {}
_BARE = {"functions": {}, "contracts": {}, "tests": [], "decls": {}}         # the proofs are found in the files as text: nothing has to be compiled
MODELS = "formal/"                       # where the first model of a project goes, when it has none


def _text(project, path):
    """The code of a file with its comments blanked, read again only when the file changed."""
    full = os.path.join(project.root, path)
    try:
        st = os.stat(full)
    except OSError:
        return ""
    key = (st.st_mtime_ns, st.st_size)
    if _READ.get(full, (None,))[0] != key:
        _READ[full] = (key, compiler._no_comments(project._read(full) or ""))
    return _READ[full][1]


def kinds_of(path, code, reach=()):
    """{kind: how many tests} of one file, by what each test is. In a file whose path says gas, every test that is no invariant is one of the gas.
    `reach`: where the tests begin that were followed to a call for a live chain (livechain.py). In a file that holds such a call and of
    which none was followed, each test is taken to need it."""
    out, live, named = collections.Counter(), not reach and bool(livechain.ASKS.search(code)), bool(_GAS_NAME.search(path.rsplit(".", 2)[0]))
    found = list(_FN.finditer(code))
    for m, then in zip(found, found[1:] + [None]):
        name, _, after = m.groups()
        if not _OUTSIDE.search(after) or name == "test" and compiler.IDLE_TEST.match(code, m.start()):
            continue                                            # a helper that is only named like one
        out["invariant" if name.startswith(("invariant", "statefulFuzz", "echidna_", "property_")) else "symbolic" if name.startswith(("check_", "prove_"))
            else "gas" if named or _GAS.search(code, m.end(), then.start() if then else len(code)) else "live" if live or m.start() in reach or name.startswith("testFork") else "unit"] += 1
    return dict(out)


def _cover(mine, every):
    """[{"at", "n", "among"}]: the folders that hold these files, the highest ones in which every file with a test is one of them. A folder
    that holds others too is said with `among`, or its few files one by one."""
    mine, out = set(mine), []

    def walk(folder):
        inside = [p for p in every if compiler.Project._under(p, folder)] if folder else list(every)
        got = [p for p in inside if p in mine]
        if not got:
            return
        if len(got) == len(inside) and folder:
            while all("/" in p[len(folder) + 1:] for p in got) and len({p[len(folder) + 1:].split("/")[0] for p in got}) == 1:
                folder += "/" + got[0][len(folder) + 1:].split("/")[0]                      # it holds nothing but one other folder
            out.append({"at": folder + "/", "n": len(got), "among": False})
            return
        depth = len(folder.split("/")) if folder else 0
        here = [p for p in got if len(p.split("/")) == depth + 1]
        if len(here) > 3:
            out.append({"at": (folder + "/") if folder else "./", "n": len(here), "among": True, "most": 2 * len(here) > sum(1 for p in inside if len(p.split("/")) == depth + 1)})
        else:
            out.extend({"at": p, "n": 1, "among": False} for p in here)
        for d in sorted({"/".join(p.split("/")[:depth + 1]) for p in got if len(p.split("/")) > depth + 1}):
            walk(d)
    walk("")
    if len(out) > MANY:                                         # the places that hold most of them, and how many more there are
        out.sort(key=lambda x: (-x["n"], x["at"]))
        out = sorted(out[:MANY - 1], key=lambda x: x["at"]) + [{"at": "", "n": sum(x["n"] for x in out[MANY - 1:]), "among": True, "more": len(out) - MANY + 1}]
    return out


def few(found, most=3):
    """The first folders of a list, as one phrase."""
    at = [x["at"] for x in found if x["at"]]
    more = len(at) - most + sum(x.get("more", 0) for x in found) if len(at) > most else sum(x.get("more", 0) for x in found)
    return ", ".join(at[:most]) + (f" and {more} more" if more else "")


def told(project):
    """{file: (its language, how many tests)} of the tests written in JavaScript, TypeScript or Python, read again only when one of those files changed."""
    now = scripted.stamp(project)
    if _OTHERS.get(project.root, ("",))[0] != now:
        _OTHERS[project.root] = (now, {x["path"]: (x["lang"], x["tests"]) for x in scripted.read(project)["files"]})
    return _OTHERS[project.root][1]


def proved(project):
    """[{"name", "speaks", "at", "files", "n", "solidity"}]: each tool that proves something about the contracts, and where the project keeps what it reads."""
    out = []
    for L in proofs.find(project, _BARE):
        files, helpers = L["files"] or L["settings"], _helpers(project, L)
        folder = L["home"] or (proofs._common([*L["files"], *L["settings"], *helpers]) if L["tool"] == "certora" else L["folder"])
        at = [folder + "/"] if folder else sorted({(os.path.dirname(p) + "/") if os.path.dirname(p) else p for p in files})
        out.append({"name": L["name"], "speaks": L["speaks"], "at": at, "files": len(files), "n": len(L["statements"]), "helpers": helpers})
    return out


def _helpers(project, layer):
    """The Solidity files only a prover reads: the harnesses the settings of a layer name, and the other ones of the folder they share with its rules,
    as long as no contract and no test of the project is in that folder."""
    mine = lambda p: not project.in_src(p) and not project.in_test(p) and not any(compiler.Project._under(p, d) for d in project.libs if d)
    named = set()
    for conf in layer["settings"]:
        said = (proofs._json(project._read(os.path.join(project.root, conf)) or "") or {}) if conf.endswith(".conf") else {}
        for x in said.get("files") if isinstance(said.get("files"), list) else []:
            p = project._within(str(x).split(":")[0])
            if p and p.endswith(".sol") and mine(p) and os.path.isfile(os.path.join(project.root, p)):
                named.add(p)
    top = proofs._common([*layer["files"], *layer["settings"], *named]) if layer["tool"] == "certora" else ""
    if top and not any(d in ("", ".") or compiler.Project._under(d, top) or compiler.Project._under(top, d) for d in [*project.src_folders, *project.test_folders]):
        named |= {p for ps in project._by_name().values() for p in ps if p.endswith(".sol") and p.startswith(top + "/") and mine(p)}
    return sorted(named)


def _named_like(files, contract):
    """The name of a new test file for a contract, written as these files are: `Box.test.ts`, `box.spec.js`, `test_box.py`."""
    names = [p.rsplit("/", 1)[-1] for p in files]
    if names[0].endswith(".py"):
        snake = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", contract).lower() if contract[:1] != "<" else contract
        return f"{snake}_test.py" if sum(n.endswith("_test.py") for n in names) * 2 > len(names) else f"test_{snake}.py"
    ends = collections.Counter(re.search(r"(?:\.(?:test|spec|behaviou?r|t))?\.[cm]?[jt]s$", n).group(0) for n in names)
    end, starts = ends.most_common(1)[0][0], [n for n in names if n[:1].isalpha()]
    if contract[:1] != "<" and sum(n[0].islower() for n in starts) * 2 > len(starts):
        contract = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", contract).lower() if any("-" in n for n in names) else contract[0].lower() + contract[1:]
    return contract + end


def _style(project, tests):
    """How the project names and sorts its test files: the end of their names, and whether a test stands where its contract stands."""
    ends = collections.Counter()
    for p in tests:
        m = re.search(r"((?:\.[a-z]+)?(?<![A-Z])(?:_?[Tt]ests?)?(?:\.t|\.test|\.invariants?)?\.sol)$", p.rsplit("/", 1)[-1])
        ends[".t.sol" if p.endswith(".t.sol") else ".test.sol" if p.endswith(".test.sol") else ("Test.sol" if p.endswith("Test.sol") else "Tests.sol" if p.endswith("Tests.sol") else ".sol") if m else ".sol"] += 1
    end = ends.most_common(1)[0][0] if ends else ".t.sol"
    where = {os.path.basename(p)[:-4]: os.path.dirname(p) for p in project.sources(project.src)}
    same = matched = 0
    for p in tests:
        name = os.path.basename(p)
        name = name[:-len(end)] if name.endswith(end) else name.split(".")[0]
        if name in where and _below(project, where[name]):
            matched += 1
            same += os.path.dirname(p).endswith("/" + _below(project, where[name]))
    return {"end": end, "mirror": matched >= 2 and same * 2 > matched, "flat": bool(tests) and all(os.path.dirname(p) in project.test_folders for p in tests)}


def _below(project, folder):
    """A folder of contracts as a path under the code's own folder: "" at its top."""
    for d in project.src_folders:
        if d not in ("", ".") and folder.startswith(d + "/"):
            return folder[len(d) + 1:]
    return "" if folder in project.src_folders else folder


def of(project):
    """The map of the files on disk, kept for five seconds. Paths are written from the project's root, a folder with `/` at its end."""
    now = time.monotonic()
    if project.root in _KEPT and now - _KEPT[project.root][0] < 5 and _KEPT[project.root][1] is project:
        return _KEPT[project.root][2]
    files = list(project.sources(project.test))
    reach = livechain.found(files, lambda p: _text(project, p))
    tests = {p: kinds_of(p, _text(project, p), reach.get(p, ())) for p in files}
    holds = {p: k for p, k in tests.items() if k}
    every = sorted(holds)
    kinds = {}
    for kind, *_ in KINDS:
        mine = [p for p in every if kind in holds[p]]
        if mine:
            kinds[kind] = [dict(x, tests=sum(holds[p][kind] for p in mine if p == x["at"] or x["at"] and p.startswith(x["at"]) or x["at"] == "./")) for x in _cover(mine, every)]
    names = [p for ps in project._by_name().values() for p in ps]
    code = set(project.sources(project.src))
    scripts = [d for d in dict.fromkeys([str(project.profile.get("script") or "").strip("/"), *compiler.DEPLOY_DIRS]) if d and any(
        p.startswith(d + "/") and p.endswith(compiler.DEPLOY_EXTS) and (p.endswith(".s.sol") or compiler._DEPLOYS.search(p + "\n" + _text(project, p))) for p in names)]
    known = lambda p: p in code or p in tests or any(compiler.Project._under(p, d) for d in [*scripts, *project.libs, "audit-poc", ".forkproof"] if d) or p.endswith(".s.sol")
    alone = sorted(p for p in names if p.endswith(".sol") and not known(p) and not project.in_src(p) and not project.in_test(p))
    others = sorted({_project_of(project, p) for p in names if project._own_project(p)} - {None})
    more, proof = told(project), proved(project)
    aside_ = {p for x in proof for p in x["helpers"]}
    got = {
        "others": more, "scripted": {lang: _cover([p for p, x in more.items() if x[0] == lang], sorted({*more, *every})) for lang in scripted.ORDER if any(x[0] == lang for x in more.values())},
        "code": [{"at": d + "/" if d not in ("", ".") else "./", "n": sum(1 for p in code if compiler.Project._under(p, d))} for d in project.src_folders],
        "folders": list(project.test_folders), "kinds": kinds, "files": holds,
        "helpers": _cover([p for p in tests if p not in holds], sorted(tests)),
        "scripts": scripts, "beside": sorted(p for p in names if p.endswith(".s.sol") and not any(p.startswith(d + "/") for d in scripts)),
        "tools": [{"name": n, "file": p} for p in sorted(names) for n, rx in TOOLS if rx.search(p) and not project._own_project(p)],
        "stray": [p for p in alone if not project._own_project(p) and p not in aside_], "projects": others, "proofs": proof,
        "runs": runs(project), "style": _style(project, every),
    }
    _KEPT[project.root] = (now, project, got)
    return got


def _project_of(project, path):
    parts = path.split("/")[:-1]
    return next(("/".join(parts[:i]) + "/" for i in range(1, len(parts) + 1) if any(os.path.isfile(os.path.join(project.root, *parts[:i], f)) for f in (
        "foundry.toml", "hardhat.config.js", "hardhat.config.ts", "hardhat.config.cjs", "hardhat.config.mjs"))), None)


# ── what runs the tests, and what compares the documents with the code ──
# what runs the tests of one language. `hardhat test` runs the ones in JavaScript and TypeScript, and from Hardhat 3 on the ones in Solidity too, so it
# stands for each of them unless package.json asks for an older Hardhat
_FORGE = re.compile(r"\bforge\s+(?:test|coverage|snapshot)\b")
RUNS = {"Solidity": re.compile(_FORGE.pattern + r"|\bhardhat\s+(?:--\S+\s+(?:[\w./-]+\s+)?)*(?:test|coverage)\b"),
        "JavaScript": re.compile(r"\bhardhat\s+(?:--\S+\s+(?:[\w./-]+\s+)?)*(?:test|coverage)\b|\b(?:mocha|vitest|jest|ava|truffle\s+test|bun\s+test|wtf)\b|\b(?:node|tsx|ts-node)\b[^\n&|;]*\s--test\b"),
        "Python": re.compile(r"\b(?:pytest|py\.test|(?:ape|brownie|wake|tox|nox|moccasin|mox)\s+(?:run\s+)?test|python\S*\s+-m\s+unittest|tox|nox)\b")}
RUNS["TypeScript"] = RUNS["JavaScript"]
_NPM = re.compile(r"\b(?:npm|pnpm|yarn|bun)\s+(?:(?:run|run-script)\s+(?:-\S+\s+)*([\w:.-]+)|(test|[\w:.-]+))")
# what checks a proof: the command itself, not the line that installs the tool
RUNS_PROOFS = re.compile(r"\bhalmos\b(?=\s*(?:$|[\\|;&>)]|--))|\bkontrol\s+prove\b|\bhevm\s+(?:test|symbolic|equivalence)\b|\bcertoraRun\b|\blake\s+(?:build|exe|test)\b|\bcoqc\b|\bdune\s+build\b"
                         r"|\bisabelle\s+build\b|\bdafny\s+(?:verify|/)|\bwhy3\s+(?:prove|replay)\b|\bkprove\b|\btlc2?\b\s+-|\btlc2\.TLC\b|\bact\s+hevm\b|\bproofs\.py\b[^\n]*\s--run\b|\bforkproof\S*\s+proofs\b[^\n]*\s--run\b", re.M)
_INSTALLS = re.compile(r"(?m)^.*\b(?:pip3?|pipx|uv|brew|apt|apt-get|npm|cargo)\b[^\n]*\b(?:install|add)\b.*$")
RUNS_DOCS = re.compile(r"\bcheck_docs\.py\b|\bforkproof\S*\s+check-docs\b")


def runs(project):
    """{file: ["docs", "tests", "proofs"]} of every script, workflow and command file of the project, by what it runs: itself, or through another."""
    return {n: ["docs"] * ("docs" in d) + ["tests"] * bool(d - {"docs", "proofs"}) + ["proofs"] * ("proofs" in d) for n, d in ran(project).items()}


def ran(project):
    """{file: {"docs", "proofs", and each language whose tests it runs}}."""
    root, texts = project.root, {}
    top = (project.git("rev-parse", "--show-toplevel") or "").strip()
    for folder, sub, ends in [(root, OWN, (".sh",)), (root, "scripts", (".sh",)), (root, "script", (".sh",)), (root, "bin", (".sh",)), (root, ".github/workflows", (".yml", ".yaml"))] \
            + ([(top, ".github/workflows", (".yml", ".yaml"))] if top and os.path.realpath(top) != os.path.realpath(root) else []):
        full = os.path.join(folder, *sub.split("/"))
        for n in sorted(os.listdir(full)) if os.path.isdir(full) else []:
            if n.endswith(ends):
                texts[f"{sub}/{n}"] = project._read(os.path.join(full, n)) or ""
    for n in ("Makefile", "makefile", "justfile", "Justfile", ".gitlab-ci.yml", ".circleci/config.yml"):
        if n in os.listdir(root) or "/" in n and os.path.isfile(os.path.join(root, n)):
            texts[n] = project._read(os.path.join(root, *n.split("/"))) or ""
    texts = {n: re.sub(r"(?m)(^|\s)#.*$", r"\1", t) for n, t in texts.items()}
    package = project._read_json(os.path.join(root, "package.json"))
    commands = package.get("scripts") if isinstance(package, dict) else None
    npm = {f"package.json ({n})": str(c) for n, c in commands.items()} if isinstance(commands, dict) else {}         # one command of it says nothing of the others
    texts.update(npm)
    asks = {n: {f"package.json ({a or b})" for a, b in _NPM.findall(t)} for n, t in texts.items()}
    asked = [package[k].get("hardhat") for k in ("dependencies", "devDependencies") if isinstance(package, dict) and isinstance(package.get(k), dict)]
    old = any(re.match(r"\s*[\^~>=v]*\s*[0-2]\.", str(v)) for v in asked if v)
    does = {n: {w for w, rx in ({**RUNS, **({"Solidity": _FORGE} if old else {})}.items()) if rx.search(t)} | ({"docs"} if RUNS_DOCS.search(t) else set()) | ({"proofs"} if RUNS_PROOFS.search(_INSTALLS.sub("", t)) else set())
            for n, t in texts.items()}
    for _ in range(3):                              # a workflow that only calls a script runs what that script runs
        for n, t in texts.items():
            for other in texts:
                called = (re.search(r"\bmake\b", t) if other.lower() == "makefile" else re.search(r"\bjust\s+\w", t) if other.lower() == "justfile"
                          else other in asks[n] if other in npm
                          else other in t if other.startswith(("script", "bin/", OWN)) else None)
                if called and other != n:
                    does[n] = does[n] | does[other]
    return does


def gate(project):
    """The one command of the project that runs the tests and compares the documents with the code, or the place of the one init.py writes."""
    whole = [n for n, d in runs(project).items() if n.endswith(".sh") and {"docs", "tests"} <= set(d)]
    return whole[0] if whole else GATE


# ── where a new one goes ──
ANY = re.compile(r"// Written by forkproof \w+\. Digest [0-9a-f]{16}")


def ours(project, file):
    """Whether a script of the skill wrote this test. It writes the file again whole, so nobody's own test goes there."""
    return bool(ANY.search(project._read(os.path.join(project.root, file)) or ""))


def _mostly(got, kind):
    """The files most of whose tests are of this kind."""
    return [p for p, k in got["files"].items() if kind in k and max(k, key=k.get) == kind]


def _most(files):
    """The folder that holds most of these files; of two that hold as many, the first by name."""
    return sorted(collections.Counter(os.path.dirname(p) for p in files).items(), key=lambda kv: (-kv[1], kv[0]))[0][0]


def main(project, kind):
    """The one place that holds most of the tests of a kind, or ""."""
    got = of(project)
    files = _mostly(got, kind) or [p for p, k in got["files"].items() if kind in k]
    return (_most(files) or ".") + "/" if files else ""


def new(project, kind, contract="", file=""):
    """(path, why) of the file for a new test of this kind: beside the ones of its kind, named as the project names its files. A project that has
    none of the kind gets the standard's folder, unless it keeps all its tests in one folder."""
    got = of(project)
    style, there = got["style"], got["kinds"].get(kind) or []
    top = (project.test_folders or ["test"])[0]
    name = (contract.split(".")[-1] or "<Contract>") + _TITLES[kind] + style["end"]
    files = _mostly(got, kind)
    if kind == "unit" and not files and got["others"]:                          # every test of the project is in another language: so is the next one
        lang = collections.Counter(x[0] for x in got["others"].values()).most_common(1)[0][0]
        mine = sorted(p for p, x in got["others"].items() if x[0] == lang)
        folder = _most(mine)
        return (folder + "/" if folder else "") + _named_like(mine, contract.split(".")[-1] or "<Contract>"), f"the tests of this project are in {lang}, and most of them are there"
    if kind == "unit" and style["mirror"]:
        below = _below(project, os.path.dirname(file)) if file else "<the contract's folder>"
        return "/".join(x for x in (top, below, name) if x), "the tests here stand in the same folders as the contracts"
    if files:
        folder = _most(files)
        there = sorted(p for p in files if os.path.dirname(p) == folder)
        plain = [p for p in there if not ours(project, p) and "@custom:repository" not in (project._read(os.path.join(project.root, p)) or "")]
        like = (plain or there)[0].rsplit("/", 1)[-1]           # a test written by a script, or one that reads documents, is no model for a test of a contract
        return f"{folder}/{name}" if folder else name, f"the {KIND[kind]} of this project are there, like {like}"
    if there:
        folder = there[0]["at"].rstrip("/")
        return f"{folder}/{name}" if there[0]["at"].endswith("/") else there[0]["at"], f"the {KIND[kind]} of this project are there"
    if style["flat"] or not got["files"] and kind == "unit":
        return f"{top}/{name}", "this project keeps its tests in one folder" if style["flat"] else "the project has no test yet"
    return "/".join(x for x in (top, _FOLDERS[kind], name) if x), f"this project has no {KIND[kind]} yet, and its tests are in folders"


def homes(index, project):
    """{an entry point's id: {"file", "new", "n", "why"}}: where a new test of it goes. The file that is most about it, then the file that is most about
    its contract, then a new file. A test that calls two functions is about each by a half, one that walks through forty says little about any; and of two
    files with as many such tests, the one that holds little else is more about it. So a suite of random walks is not taken for the home of everything. Files of invariants, of gas and of a live chain are not offered for one call, and neither is a test a script writes."""
    got = of(project)
    apart = {p for p, k in got["files"].items() if "unit" not in k or ours(project, p)}
    fns, size = index["functions"], collections.Counter()

    def tally(rows):
        """({a function, or a contract: {file: how much its tests are about it}}, {(function or contract, file): how many of them call it})."""
        about, calls = {}, collections.Counter()
        for file, called in rows:
            for key, n in [(x, 1) for x in called] + list(collections.Counter(fns[x]["contract"] for x in called).items()):
                about.setdefault(key, collections.Counter())[file] += n / len(called)
                calls[key, file] += 1
        return about, calls
    rows, texts = [], []
    for t in index.get("tests", []):
        size[t["file"]] += 1
        if t["file"] not in apart and t["kind"] not in ("invariant", "coverage walk", "symbolic"):
            rows.append((t["file"], [str(x) for x in t.get("calls", ()) if str(x) in fns]))
    for t in scripted.tests(index):
        size[t["file"]] += 1
        if not t["skip"]:
            texts.append((t["file"], [str(x) for x in t["calls"] if str(x) in fns]))
    asked = [tally(rows), tally(texts)]                          # a test in Solidity can be seen to hold a line of the plan, so its file comes first

    def first(key):
        for about, calls in asked:
            if about.get(key):
                p = sorted(about[key].items(), key=lambda kv: (-round(kv[1] ** 2 / size[kv[0]] ** 1.5, 6), kv[0]))[0][0]
                return p, calls[key, p]
        return None
    out = {}
    for i in map(str, index.get("entryPoints", [])):
        f = fns.get(i)
        if not f or f["where"] != "src":
            continue
        mine, near = first(i), first(f["contract"])
        if mine:
            p, n = mine
            out[i] = {"file": p, "new": False, "n": n, "why": f"{n:,} test{'s' * (n != 1)} there call{'s' * (n == 1)} it"}
        elif near:
            p, n = near
            out[i] = {"file": p, "new": False, "n": 0, "why": f"no test calls it yet, and {n:,} test{'s' * (n != 1)} of its contract {'are' if n != 1 else 'is'} there"}
        else:
            p, why = new(project, "unit", f["contract"], f["file"])
            out[i] = {"file": p, "new": not os.path.exists(os.path.join(project.root, p)), "n": 0, "why": why}
    return out


def model(project):
    """(folder, why) of the place for a new model of the contracts, in the language of a proof assistant: with the ones the project has."""
    have = sorted((x for x in of(project)["proofs"] if x["speaks"] == "model"), key=lambda x: (-x["n"], x["at"]))
    return (have[0]["at"][0], f"the {have[0]['name']} model of this project is there") if have else (MODELS, "this project has no model yet, and one gets a folder of its own")


# ── the documents ──
def documents(project):
    """[{"key", "path", "what", "exists", "said"}] of every document of the standard, under the project's own names. `said`: the settings name it."""
    own = project.config.get("documents") if isinstance(project.config.get("documents"), dict) else {}
    out = []
    for key, what in NAMES.items():
        path = project.doc(key)
        out.append({"key": key, "path": path + ("/" if key == "firms" else ""), "what": what, "exists": os.path.exists(os.path.join(project.root, path)), "said": bool(own.get(key)),
                    "moved": bool(project._within(own.get(key))) and project._within(own.get(key)) != path})
    return out


def apart(project):
    """The documents the project said are something else than what their names suggest (`places.py --apart`)."""
    own = project.config.get("documents") if isinstance(project.config.get("documents"), dict) else {}
    return {p for p in map(project._within, own.get("apart") if isinstance(own.get("apart"), list) else []) if p}


def alike(project):
    """{a document of the standard: [the project's own documents whose name says the same]}, without the ones the settings already name. A
    `SECURITY.md` counts unless it is the page that says how to report a bug, and a file of a firm's list is no document of the project."""
    taken = {project.doc(k) for k in compiler.DOCUMENTS} | apart(project)
    never = (".", "audit-poc/", project.doc("firms").rstrip("/") + "/", "audit/external/")
    skip = lambda p: p in taken or p.startswith(never) or p.split("/")[0] in {*project.libs, "forkproof"} or project._own_project(p)
    def threats(p):
        text = project._read(os.path.join(project.root, p)) or ""
        return bool(text.strip()) and (not _REPORTS.search(text) or bool(_THREATS.search(text)))

    out = {}
    for name, ps in project._by_name().items():
        stem, end = os.path.splitext(name)
        either = stem.lower() == "security"
        role = ("security" if either else next((k for k, rx in _ROLE.items() if rx.fullmatch(stem)), None)) if end.lower() in (".md", ".mdx") else None
        for p in ps if role else []:
            if not skip(p) and (not either or threats(p)):
                out.setdefault(role, []).append(p)
    return {k: sorted(v) for k, v in out.items()}


def twice(project):
    """[(what, the file Forkproof wrote, the project's own)]: two files for one thing, where one of the two is Forkproof's."""
    out = []
    named = project.config.get("documents") if isinstance(project.config.get("documents"), dict) else {}
    for key, found in alike(project).items():
        if not named.get(key) and os.path.isfile(os.path.join(project.root, project.doc(key))):
            out += [(NAMES[key], project.doc(key), p) for p in found]
    kit = kit_at(project)
    if kit:
        mine = {}
        for p in project.sources(project.test):
            for n in compiler._DECLARES.findall(_text(project, p)):
                mine.setdefault(n, []).append(p)
        for n, ps in sorted(mine.items()):
            ours = [p for p in ps if p.startswith(kit + "/")]
            out += [(f"the contract `{n}`", ours[0], p) for p in ps if ours and p not in ours]
    return out


def kit_at(project):
    """The folder of the test kit in this project, or "": the one the settings name, or the one init.py wrote."""
    said = project._within(project.config.get("kit"))
    for p in ([said] if said else []) + [f"{d}/kit" for d in project.test_folders]:
        if os.path.isfile(os.path.join(project.root, p, "HostileTokens.sol")) or os.path.isfile(os.path.join(project.root, p, "GasMeter.sol")):
            return p
    return ""


# ── the kept map ──
UNSAID = "not said yet: init.py looks at the names, writes it down and renames none"


def record(project):
    """The map as it is written into the project: the folders, how they are known, and for each kind of test the place that holds most of them. No
    count, so that a new test does not change it."""
    got = of(project)
    said = {"foundry.toml": "foundry.toml says so", ".forkproof/config.json": "the project's settings say so", "found": "the Solidity files are there"}
    how = lambda key: said.get(project.said.get(key), f"{project.said[key]} says so" if project.said.get(key) else "the usual folder")
    tests = {KIND[k]: {**({"at": main(project, k)} if k in got["kinds"] else {}), "new": new(project, k)[0]} for k in KIND}
    tests.update({f"tests in {lang}": {"at": (_most([p for p, x in got["others"].items() if x[0] == lang]) or ".") + "/"} for lang in got["scripted"]})
    built = [x["at"] for x in got["helpers"] if x["at"].endswith("/") and (not x["among"] or x["most"])]
    built = [d for d in built if not any(d != e and d.startswith(e) for e in built)]
    proof = {}
    for x in got["proofs"]:
        proof[x["name"]] = sorted({*proof.get(x["name"], []), *x["at"]})
    said = proofs.settings(project)
    out = {
        "about": "Where each kind of thing is in this repository, as the repository keeps it. Written by places.py of the forkproof skill, which moved and copied nothing. "
                 "`at` is the place that holds most of a kind, `new` where a new one goes. Run places.py --write again after a folder was moved.",
        "contracts": {"at": [x["at"] for x in got["code"]], "known": how("src")},
        "tests": {"at": [d + "/" for d in got["folders"]], "known": how("test"), **tests},
        "how the tests are named": "" if not got["files"] else "by the project's own names" if project.own_names else "with an id: test_<ID>_<whatItPromises>" if versions.of_project(project)["setUp"] else UNSAID,
        "what the tests are built on": built or sorted({os.path.dirname(x["at"].rstrip("/")) + "/" for x in got["helpers"] if x["at"]}),
        "proofs": {**{name: ", ".join(at) for name, at in proof.items()}, **{k: v for k, v in (("what checks them", said["check"]), ("what they suppose", said["assumptions"]), ("what ties the models to the contracts", said["pins"])) if v}} if proof else {},
        "deploy scripts": [d + "/" for d in got["scripts"]] + got["beside"],
        "documents": {d["what"]: d["path"] for d in documents(project) if d["exists"]},
        "the gate": gate(project) if os.path.isfile(os.path.join(project.root, gate(project))) else "",
        "what runs the tests": [n for n, d in got["runs"].items() if "tests" in d],
        "what runs the proofs": [n for n, d in got["runs"].items() if "proofs" in d],
        "other tools": {t["name"]: t["file"] for t in got["tools"]},
        "other projects in this repository": got["projects"],
        "Solidity files Forkproof does not read": got["stray"],
    }
    return {k: v for k, v in out.items() if v}


def kept(project):
    got = project._read_json(os.path.join(project.root, FILE))
    return got if isinstance(got, dict) else None


def _flat(x, at=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _flat(v, f"{at}, {k}" if at else k)
    elif isinstance(x, list):
        yield at, tuple(x)
    else:
        yield at, x


def changed(project):
    """[one line for each entry of the kept map that is not as the repository is now]; empty without a kept map."""
    old = kept(project)
    if old is None:
        return []
    was, now, out = dict(_flat({k: v for k, v in old.items() if k != "about"})), dict(_flat({k: v for k, v in record(project).items() if k != "about"})), []
    show = lambda v: "none" if not v else ", ".join(v) if isinstance(v, tuple) else v
    for k in list(was) + [k for k in now if k not in was]:
        if (was.get(k) or "") != (now.get(k) or "") and (was.get(k) or now.get(k)):
            out.append(f"{k}: the map says {show(was.get(k))}, and it is {show(now.get(k))}")
    return out


def check(project):
    """(what is wrong, what is to read), one line each, for check_docs.py."""
    wrong = [f"OUT OF DATE  {FILE}: {x}" for x in changed(project)]
    if wrong:
        wrong.append(f"             run places.py --write when this is how the repository is meant to be")
    own = project.config.get("documents") if isinstance(project.config.get("documents"), dict) else {}
    for key, value in own.items():
        path = project._within(value) if isinstance(value, str) else None
        if path and key in compiler.DOCUMENTS and key != "folder":
            new_ = project.moved(path)
            if new_:
                wrong.append(f"MOVED        {path} is now {new_}, and Forkproof reads it there: places.py --follow writes the new path into .forkproof/config.json")
    todo = [f"TWICE        {what}: {ours} and {own_}. When they are one thing, keep the project's own (places.py --use), and when they are not, say so (places.py --apart)" for what, ours, own_ in twice(project)]
    stray = of(project)["stray"]
    if stray:
        todo.append(f"NOT READ     {len(stray)} Solidity file{'s' * (len(stray) != 1)} in no folder of contracts or tests, so nothing here looked at {'them' if len(stray) != 1 else 'it'}: {', '.join(stray[:4])}"
                    + (f" and {len(stray) - 4} more" if len(stray) > 4 else "") + ". When one of them is deployed, name its folder in .forkproof/config.json, `src`")
    return wrong, todo


# ── for the page ──
def run(index, project, docs=None):
    """Everything the page "Repository" shows: each kind of thing, where it is, how that is known, and where a new one goes."""
    got = of(project)
    rec = record(project)
    row = lambda key, title, what, at, how="", new_="", why="", state="": {"key": key, "title": title, "what": what, "at": at, "how": how, "new": new_, "why": why, "state": state or ("there" if at else "none")}
    rows = [row("code", "The contracts", "what is deployed", got["code"], rec["contracts"]["known"])]
    for k, name, what in KINDS:
        there = got["kinds"].get(k, [])
        path, why = new(project, k)
        rows.append(row(k, name[0].upper() + name[1:], what, there, rec["tests"]["known"] if there and all(compiler.Project._under(x["at"].rstrip("/"), got["folders"][0]) for x in there if x["at"]) else
                        "found by what the files hold" if there else "", path, why))
    for lang, there in got["scripted"].items():
        mine = sorted(p for p, x in got["others"].items() if x[0] == lang)
        rows.append(row("scripted", f"Tests in {lang}", "read as text: they show which function a test calls and what it expects, and somebody reads whether they hold a line of the plan",
                        [dict(x, tests=sum(n for p, (_, n) in got["others"].items() if p == x["at"] or x["at"] and p.startswith(x["at"]) or x["at"] == "./")) for x in there],
                        "found by what the files hold", (_most(mine) + "/" if _most(mine) else "") + _named_like(mine, "<Contract>"), f"the tests in {lang} of this project are there"))
    rows.append(row("helpers", "What the tests are built on", "fixtures, mocks, hostile tokens, handlers", got["helpers"], "the Solidity files of the test folders with no test in them" if got["helpers"] else ""))
    own, spoken = proofs.settings(project), {"code": "about the contracts", "model": "about a model of them"}
    rows.append(row("proofs", "Proofs", "statements that hold for every value they speak of, each with what it supposes",
                    [{"at": at, "n": x["files"], "what": f"{x['name']}: {x['n']:,} statement{'s' * (x['n'] != 1)} {spoken[x['speaks']]}" if i == 0 else x["name"]} for x in got["proofs"] for i, at in enumerate(x["at"])]
                    + [{"at": own[k], "n": 0, "what": what} for k, what in (("assumptions", "what they suppose and what is not proved"), ("pins", "what ties the models to the contracts")) if got["proofs"] and own[k]],
                    "found by what the files hold" + (", and the project's settings name the rest" if own["assumptions"] or own["pins"] else "") if got["proofs"] else "", *model(project)))
    rows.append(row("scripts", "Deploy scripts", "how the contracts reach a chain", [{"at": d + "/", "n": 0} for d in got["scripts"]] + [{"at": p, "n": 1} for p in got["beside"]], "the usual names" if got["scripts"] else ""))
    dcs = [d for d in documents(project)]
    rows.append(row("documents", "Documents", "the threat model, the findings, the tables", [{"at": d["path"], "n": 0, "what": d["what"], "said": d["said"], "moved": d["moved"]} for d in dcs if d["exists"] and not d["path"].startswith(OWN + "/")],
                    "the project's settings name some of them" if any(d["said"] for d in dcs if d["exists"]) else "the standard names" if any(d["exists"] for d in dcs) else ""))
    g = rec.get("the gate", "")
    rows.append(row("gate", "What runs the tests and the proofs" if "what runs the proofs" in rec else "What runs the tests", "the one command before a change is done, and the workflows", [{"at": n, "n": 0, "what": " and ".join({"tests": "runs the tests", "docs": "compares the documents with the code", "proofs": "runs the proofs"}[w] for w in d)}
                    for n, d in got["runs"].items() if d], "read in each file" if any(got["runs"].values()) else "", "" if g else GATE, "" if g else "init.py writes it"))
    return {"rows": rows, "file": FILE, "named": rec.get("how the tests are named", ""), "kept": kept(project) is not None, "changed": changed(project), "tools": got["tools"], "projects": got["projects"], "stray": got["stray"],
            "twice": [{"what": w, "ours": a, "own": b} for w, a, b in twice(project)], "alike": {NAMES[k]: v for k, v in alike(project).items() if not os.path.isfile(os.path.join(project.root, project.doc(k)))},
            "homes": homes(index, project), "own": own_files(project)}


OWN_FILES = {
    "config.json": "the settings: only what the project has to say because the files do not", "places.json": "this map", "version.json": "the version these files are in step with",
    "review.json": "the answers to the audit checks", "dependencies.json": "what the contracts need besides the chain, and whose contracts they use", "seen.json": "what the tests were seen doing, the last time they ran",
    "seen-edges.json": "the calls a run showed and the code does not name", "public.json": "what a visitor saw at the repository's public address", "ties.json": "the answers to Ethereum's coming changes",
    "tour.md": "the guided tour", "gas.json": "mixes of calls for the gas page", "runtime-edges.json": "calls the compiler cannot see", "proofs.json": "what the proofs rest on, and when they last ran",
    "check.sh": "the gate: one command for every check", "SWEEP.md": NAMES["sweep"], "firms": NAMES["firms"],
}


def own_files(project):
    """[{file, what}] of what is in `.forkproof/`, each with what it is for."""
    try:
        names = sorted(os.listdir(os.path.join(project.root, OWN)))
    except OSError:
        return []
    folder = lambda n: os.path.isdir(os.path.join(project.root, OWN, n))
    return [{"file": f"{OWN}/{n}" + "/" * folder(n), "what": OWN_FILES.get(n, "")} for n in names if n != "marks.json" and (n in OWN_FILES or not folder(n))]


def write(project):
    """Write the map. True when it changed."""
    path, text = os.path.join(project.root, FILE), json.dumps(record(project), indent=2, ensure_ascii=False) + "\n"
    if (project._read(path) or "") == text:
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return True
