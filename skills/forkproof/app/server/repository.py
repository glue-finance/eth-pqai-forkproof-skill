"""The questions about the repository itself that a test can hold: which ones this project has the files for, what the test may read for them, and
which rows of the lists a test of this project's tree answers today.

Many rows ask about the project and not about its code: one compiler, a licence in every file, the versions of the outside code, a page with
every contract on it. `scripts/repository_tests.py` writes one Solidity file whose tests answer them by reading the documents, where this
project keeps them, beside the build. `data/repository-questions.json` says which rows each question answers, and what it leaves.

A question is left out when the project does not have its document or its setting, and the reason is said. It is left out as well when a file it
needs is not to be read by a test: `refused` says which are not. The suite brings the list of what it may read, for its own tests alone, but a
library those tests call can read it as well: so a file git ignores, an environment file, a key and a keystore are never asked for, nor a folder that holds one. The ledger of findings
is asked for by no question, and a folder that holds it is not asked for. The one exception is the folder of the build, which git ignores and which holds what the compiler made from the sources.

A test says which question it answers in its own comment: `@custom:repository licence`. So a test that was moved or renamed is found again, and a
project that has a test of its own for a question puts that line above it, and is not offered another one.
"""
import json
import os
import re

import files as secrets
import places

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(os.path.dirname(HERE))
TAG = re.compile(r"@custom:repository\s+([\w-]+)")
# from the end of that word: the rest of the comment, then the function it stands above
ABOVE = re.compile(r"[^\n]*\n(?:[ \t]*(?:///|/?\*)[^\n]*\n|[ \t]*\n)*[ \t]*function\s+(\w+)")
VERSION = re.compile(r"^\d+\.\d+\.\d+$")
PREFIXES = ("RP", "RPO", "REPO", "RPS", "RPT")
LIBRARY = re.compile(r"^((?:.*/)?node_modules/(?:@[^/]+/)?[^/]+)/")
CODE_NAMES = re.compile(r"`([^`]+)`")


def data():
    with open(os.path.join(SKILL, "data", "repository-questions.json"), encoding="utf-8") as fh:
        return json.load(fh)


# ── what the tests of the tree hold ──
def answered(project, tests):
    """{question: [the ids of the tests that say they answer it]}. Read from the text of the test files, so that the answer is the same
    whether the tests were compiled or only listed. `tests`: the ones that are known, compiled or not."""
    name, out = {(t.get("file"), t.get("name")): t.get("id") or t.get("name") for t in tests}, {}
    for path in project.sources(project.test):
        text = project._read(os.path.join(project.root, path)) or ""
        for m in TAG.finditer(text) if "@custom:repository" in text else ():
            f = ABOVE.match(text, m.end())
            if f and (path, f.group(1)) in name:
                out.setdefault(m.group(1), []).append(name[path, f.group(1)])
    return out


def held(project, index, whole=True):
    """{row of a list: [ids of the tests that hold it]}: the rows that tests of this project's tree answer to their end. With `whole=False`,
    the rows of which they answer a part: {row: {"tests": [ids], "left": what they do not say}}. A row that one test answers to its end is
    never in the second. This reads the text of the tests and runs none: whether they pass is for the run to say."""
    have, full, part = answered(project, index.get("tests") or []), {}, {}
    for q in data()["questions"]:
        for row in q["rows"] if q["key"] in have else []:
            if not row["left"]:
                full.setdefault(row["id"], []).extend(x for x in have[q["key"]] if x not in full.get(row["id"], []))
            else:
                p = part.setdefault(row["id"], {"tests": [], "left": []})
                p["tests"] += [x for x in have[q["key"]] if x not in p["tests"]]
                p["left"] += [row["left"]] if row["left"] not in p["left"] else []
    return full if whole else {i: {"tests": p["tests"], "left": "; ".join(p["left"])} for i, p in part.items() if i not in full}


# ── what a test may read ──
def refused(project, path, apart=True):
    """Why a test is not to be given this file or folder to read, or "" when it may have it. Only names are looked at: nothing is opened.
    `apart=False`: the list that is written also keeps the test away from what foundry.toml keeps every test away from."""
    rel = str(path).strip("/")
    if rel in ("", "."):
        return "every key and every private page is in it"
    full = os.path.join(project.root, rel)
    if not os.path.exists(full):
        return "it is not there"
    given = granted(project)[0]
    if _entry(rel, given)[1] == "none":
        return "foundry.toml keeps every test away from it (`access = \"none\"`)"
    inside = next((p for p, access in given if access == "none" and re.sub(r"^\./", "", p).strip("/").startswith(rel + "/")), "") if apart else ""
    if inside:
        return f"it holds {inside}, which foundry.toml keeps every test away from, and a folder is read whole"
    real, root = os.path.realpath(full), os.path.realpath(project.root)
    if not real.startswith(root + os.sep):
        return "it leads outside the repository"
    if rel == project.out.strip("/"):
        return ""                                               # the build: git ignores it, and the compiler made all of it from the sources
    ledger = project.doc("findings")
    if os.path.isfile(os.path.join(project.root, ledger)) and (rel == ledger or ledger.startswith(rel + "/")):
        return "it is the ledger of the findings" if rel == ledger else f"it holds the ledger of the findings, {ledger}, and a folder is read whole"
    secret = lambda name: secrets.SECRET.search(name) and not name.endswith((".sol", ".md"))
    for part in rel.split("/"):
        if secret(part):
            return f"`{part}` is the name of a key or of a secret"
    if os.path.isdir(full):
        for base, dirs, names in os.walk(full):
            for n in sorted(names + dirs):
                at, end = os.path.relpath(os.path.join(base, n), full).replace(os.sep, "/"), os.path.realpath(os.path.join(base, n))
                if secret(n) or secret(os.path.basename(end)):
                    return f"it holds {at}, which has the name of a key or of a secret: a folder is read whole, so move that file out of it"
                if not end.startswith(root + os.sep):
                    return f"it holds {at}, a link that leads outside the repository, and a folder is read whole"
        inside = [p for p in project.git("ls-files", "--others", "--ignored", "--exclude-standard", "--directory", "--", rel).split("\n") if p and os.path.basename(p.rstrip("/")) != ".DS_Store"]
        if inside:
            return "git ignores it" if inside[0].rstrip("/") in (rel, ".") else f"git ignores {inside[0]} in it, and a folder is read whole"
    if project.git("check-ignore", "--", rel):
        return "git ignores it, so it is private to this machine"
    return ""


def granted(project):
    """[(path, access)] of `fs_permissions` in the default profile of `foundry.toml`, and whether the list could be read."""
    text = project._read(os.path.join(project.root, "foundry.toml")) or ""
    text = re.sub(r'(?m)^((?:[^"\'#\n]|"[^"\n]*"|\'[^\'\n]*\')*)#[^\n]*', r"\1", text)
    default = re.search(r"(?ms)^\s*\[profile\.default\]\s*$(.*?)(?=^\s*\[(?!\s*[{\"'])[\w.\"-]+\]\s*$|\Z)", text)
    m = re.search(r"(?m)^\s*fs_permissions\s*=\s*\[", default.group(1)) if default else None
    if not m:
        return [], not re.search(r"(?m)^\s*\[\[profile\.default\.fs_permissions\]\]", text)
    body, deep, end = default.group(1)[m.end():], 1, 0
    for end, c in enumerate(body):
        deep += (c == "[") - (c == "]")
        if not deep:
            break
    out = []
    for one in re.findall(r"\{([^}]*)\}", body[:end]):
        path, access = re.search(r"path\s*=\s*[\"']([^\"']*)", one), re.search(r"access\s*=\s*[\"']?([\w-]+)", one)
        if path and access:
            out.append((path.group(1), access.group(1)))
    return out, True


def _clean(path):
    """A path of a list of permissions as the rest of the skill writes paths: the whole repository is ""."""
    return "" if path in (".", "./") else re.sub(r"^\./", "", path).strip("/")


def _entry(path, given):
    """(path, access) of the entry that decides over a path: the longest one that covers it, as in forge. ("", "") when none does."""
    return max((x for x in given if not _clean(x[0]) or path == _clean(x[0]) or path.startswith(_clean(x[0]) + "/")), key=lambda x: len(_clean(x[0])), default=("", ""))


def lent(project, given):
    """[(path, access)] a generated test needs to run the project's own tests inside itself: what `given`, the lists those tests run under, let them
    read. Nothing is lent for writing, and nothing `refused` keeps from every test: of a folder that holds such a file, the other files and
    folders are lent, two levels down and no further."""
    out = {}
    for path, access in given:
        rel = _clean(path)
        if os.path.isabs(path) or ".." in rel.split("/") or re.search(r"[\"\\\n]", rel) or access == "write":
            continue
        if access in ("none", "false"):
            out[rel or "./"] = "none"
        else:
            for p in _open_parts(project, rel, 2):
                out.setdefault(p, "read")
    return sorted(out.items())


def _open_parts(project, rel, deep):
    """The path itself when a test may read it, or what is in it and may be read."""
    if rel and not refused(project, rel, False):
        return [rel]
    full = os.path.join(project.root, rel)
    if not deep or not os.path.isdir(full) or os.path.islink(full):
        return []
    skip = secrets.SKIP | set(project.libs) if not rel else ()
    return [p for n in sorted(os.listdir(full)) if not n.startswith(".") and n not in skip for p in _open_parts(project, f"{rel}/{n}" if rel else n, deep - 1)]


def wider(mine, given):
    """Of the list a generated test brings, `mine`, what the lists the project's own tests run under do not let them read today."""
    mine = [(_clean(p), access) for p, access in mine]
    return [p or "./" for p, access in mine if access != "none" and _entry(p, given)[1] in ("", "none", "false", "write")] + \
           [p for p, access in given if access in ("none", "false") and (_clean(p), "none") not in mine]


def _no(project, path):
    """The sentence for a path that is not given to a test, or ""."""
    why = refused(project, path)
    return f"no test is to be given {'the whole repository' if path in ('', '.') else path} to read: {why}" if why else ""


# ── the questions this project has the files for ──
def _closure(project, index):
    """{a file outside the folders of the contracts that is compiled into them}: what their imports reach."""
    seen, todo = set(), [p for p in project.sources(project.src)]
    while todo:
        p = todo.pop()
        if p not in seen:
            seen.add(p)
            todo += (index.get("imports") or {}).get(p, [])
    return sorted(p for p in seen if not project.in_src(p))


def _library(project, path):
    """The folder of the library a file belongs to, or "" when it is in none."""
    m = LIBRARY.match(path)
    if m:
        return m.group(1)
    for d in project.libs:
        d = d.strip("/")
        if path.startswith(d + "/") and path.count("/") > d.count("/") + 1:
            return "/".join(path.split("/")[:d.count("/") + 2])
    return ""


def _version_of(project, folder):
    """(file, key in it) that says which version of a library is installed, or None: forge's lock file, the library's own package file, then the
    lock file of npm. A file a test is not to read is passed over."""
    lock = project._read_json(os.path.join(project.root, "foundry.lock"))
    got = lock.get(folder) if isinstance(lock, dict) else None
    if isinstance(got, dict) and not refused(project, "foundry.lock"):
        for kind in ("tag", "branch", "rev"):
            if isinstance(got.get(kind), dict):
                name = "name" if kind == "tag" and got[kind].get("name") else "rev"
                if got[kind].get(name):
                    return "foundry.lock", f"$['{folder}'].{kind}.{name}"
            elif kind == "rev" and isinstance(got.get("rev"), str):
                return "foundry.lock", f"$['{folder}'].rev"
    own = folder + "/package.json"
    said = project._read_json(os.path.join(project.root, own))
    if isinstance(said, dict) and isinstance(said.get("version"), str) and said["version"] and not refused(project, own):
        return own, ".version"
    npm = project._read_json(os.path.join(project.root, "package-lock.json"))
    if isinstance(npm, dict) and isinstance((npm.get("packages") or {}).get(folder), dict) and npm["packages"][folder].get("version") and not refused(project, "package-lock.json"):
        return "package-lock.json", f".packages['{folder}'].version"
    return None


def _page(project, role):
    """(the page this project keeps for a purpose, why there is none). A page whose name says the purpose is taken when it is the only one."""
    rel = project.doc(role)
    if not os.path.isfile(os.path.join(project.root, rel)):
        found = places.alike(project).get(role, [])
        if len(found) != 1:
            return "", f"the project has no {rel}" + (f", and {' and '.join(found)} may each be it: places.py --use {role}=<file> says which" if found else "")
        rel = found[0]
    no = _no(project, rel) or ("" if (project._read(os.path.join(project.root, rel)) or "").strip() else f"{rel} is empty")
    return ("", no) if no else (rel, "")


def _tables(text):
    """[(the head, its rows)] of a page, as lists of cells."""
    out, now = [], None
    for line in text.split("\n"):
        line = line.strip()
        if not line.startswith("|"):
            now = None
            continue
        cells = [c.strip().strip("`*") for c in line.strip("|").split("|")]
        if now is None:
            now = (cells, [])
            out.append(now)
        elif not re.match(r"^\|\s*:?-", line):
            now[1].append(cells)
    return out


def _outside_interfaces(index):
    """The interfaces of the project's own files that no contract of it implements."""
    keys = {}
    for f in index["functions"].values():
        if f.get("selector"):
            keys.setdefault(f["contract"], set()).add(f["selector"])
    own = [set().union(*(keys.get(x, set()) for x in [n] + list(c.get("linearNames") or []))) for n, c in index["contracts"].items() if c["where"] == "src" and c["kind"] in ("contract", "library")]
    return sorted(c.get("short") or n for n, c in index["contracts"].items() if c["where"] == "src" and c["kind"] == "interface" and keys.get(n) and not any(keys[n] <= o for o in own))


def plan(project, index):
    """[{"key", "asks", "state", "why", "reads", "slots"}] for every question, in its order. `state` is `write` (this project has the files for it),
    `held` (a test of the tree says it answers it) or `left` (it is left out, and `why` says so). `reads` are the files and folders its test
    reads, `slots` what the template needs to know."""
    have, got = answered(project, index.get("tests") or []), places.of(project)
    src = [d.strip("/") for d in project.src_folders]
    aside = sorted(project._aside() or ())
    tests = [d for d in dict.fromkeys(x.strip("/") for x in got["folders"]) if not any(d.startswith(o.strip("/") + "/") for o in got["folders"] if o != d)] if got["folders"] else []
    texts = [project._read(os.path.join(project.root, p)) or "" for p in project.sources(project.test)]
    outside = _closure(project, index)
    folders = sorted({_library(project, p) for p in outside})
    built = [c for c in index["contracts"].values() if c["where"] == "src" and c["kind"] in ("contract", "library")]
    out, looked = [], {}

    def no(path):
        """Why this path is not asked for, looked up once: git is asked each time."""
        if path not in looked:
            looked[path] = _no(project, path) if path != project.out.strip("/") or os.path.exists(os.path.join(project.root, path)) else ""
        return looked[path]

    def add(key, reads=(), why="", **slots):
        q = next(q for q in data()["questions"] if q["key"] == key)
        reads = [r for r in dict.fromkeys(reads) if r]
        why = why or next((x for x in map(no, reads) if x), "")
        state = "held" if key in have else "left" if why else "write"
        out.append({"key": key, "asks": q["asks"], "state": state, "why": ", ".join(have[key]) if state == "held" else why, "reads": reads if state == "write" else [], "slots": slots})
    code = ["."] if any(d in ("", ".") for d in src) else src
    build = [project.out.strip("/")] + code
    base = {"SOURCES": code, "APART": aside, "OUT": project.out.strip("/")}
    none = "" if built else "the project has no contract yet"
    solc = str(project.profile.get("solc") or project.profile.get("solc_version") or "")
    apart = re.search(r"(?m)^\s*(compilation_restrictions|additional_compiler_profiles)\s*=", project._read(os.path.join(project.root, "foundry.toml")) or "")
    add("compiler", build, none or (f"foundry.toml builds some contracts with other settings on purpose (`{apart.group(1)}`): the documents should say which" if apart else "" if VERSION.match(solc) else "foundry.toml names no exact compiler (`solc = \"0.8.30\"`), so forge picks one on the day: name it, and run this again"), COMPILER=solc, **base)
    add("helpers", build, none, HELPERS=sorted({*aside, *(d.strip("/") + "/" for d in got["folders"] if d.strip("/") not in ("", ".") and not any((s + "/").startswith(d.strip("/") + "/") for s in src))}), **base)
    if not outside:
        add("alone", build, none, **base)
    else:
        versions = {f: _version_of(project, f) for f in folders if f}
        lost = [p for p in outside if not _library(project, p)]
        blind = [f for f, v in versions.items() if not v]
        pages = [p for p, _ in (_page(project, "dependencies"), _page(project, "security")) if p]
        why = none or (f"{lost[0]} is compiled into the contracts and stands in no folder of a library" if lost else f"no file a test may read says which version of {blind[0]} is installed (foundry.lock, its package.json, package-lock.json)" if blind else
                       "" if pages else _page(project, "dependencies")[1])
        add("libraries", build + [v[0] for v in versions.values() if v] + pages, why, LIBRARIES=list(versions), VERSION_FILES=[v[0] for v in versions.values() if v], VERSION_KEYS=[v[1] for v in versions.values() if v], LIBRARY_PAGES=pages, **base)
    add("licence", code, none, **base)
    add("leftovers", code, none, **base)
    page, why = _page(project, "architecture")
    readmes = []
    if page:
        text = project._read(os.path.join(project.root, page)) or ""
        missing = [c for c in built if not re.search(r"(?<![\w$])" + re.escape(c.get("short") or c["name"]) + r"(?![\w$])", text)]
        for d in sorted({os.path.dirname(c["file"]) for c in missing}):          # a project may keep a contract's row in the README.md of its folder
            r = f"{d}/README.md"
            if os.path.isfile(os.path.join(project.root, r)) and not refused(project, r):
                readmes.append(r)
    add("architecture", build + [page] + readmes, none or why, ARCHITECTURE=[page] + readmes, **base)
    security, why = _page(project, "security")
    said = _tables(project._read(os.path.join(project.root, security)) or "") if security else []
    writes = [i for i in index["entryPoints"] if index["functions"][str(i)]["where"] == "src" and index["functions"][str(i)].get("mutating")]
    add("entry-points", build + [security], none or why or ("" if writes else "no function of the contracts changes state"), SECURITY=[security], **base)
    outer = _outside_interfaces(index)
    page, gone = _page(project, "dependencies")
    add("outside-parts", build + [page], none or ("" if outer else "the contracts' own files declare no interface of an outside contract") or gone, DEPENDENCIES=[page], **base)
    ruled = any(re.match(r"^[A-Za-z_$]{1,12}-?\d+[a-z]?$", r[0]) for h, rows in said if re.search(r"test|held|checked|campaign", " ".join(h), re.I) for r in rows)
    other = next((x[0] for x in got["others"].values()), "")
    add("rules", tests + [security], why or (f"{security} has no table of rules with a number and a column for the test that holds each" if not ruled else
        f"some tests of the project are in {other}, and a test in Solidity finds the names of the ones in Solidity only" if other else "" if texts else "the project has no test in Solidity yet"), TESTS=tests, SECURITY=[security])
    roles = any(any(re.match(r"can(?!not| not| never)", c, re.I) for c in h) and any(re.match(r"cannot|can not|can never", c, re.I) for c in h) and rows for h, rows in said)
    add("roles", [security], why or ("" if roles else f"{security} has no table with a column `Can` and a column `Cannot`"), SECURITY=[security])
    solidity = "" if texts else "the project has no test in Solidity yet"
    add("switched-off", tests, solidity, TESTS=tests)
    live = any(re.search(r"\bcreate(?:Select)?Fork\s*\(", t) for t in texts)
    add("live-block", tests, solidity or ("" if live else "no test reads a live chain"), TESTS=tests)
    scripts = [d.strip("/") for d in got["scripts"]] + got["beside"]
    add("deploy-keys", scripts, "" if scripts else "no script that deploys was found", SCRIPTS=scripts)
    return out


def prefix(index):
    """Letters for the ids of the new tests that no test of the project has."""
    taken = {m.group(1) for t in index.get("tests") or [] for m in [re.match(r"([A-Z][A-Za-z0-9]*?)\d+[a-z]?$", t.get("id") or "")] if m}
    return next((p for p in PREFIXES if p not in taken), PREFIXES[0] + "X")


def gates(project):
    """The questions about the repository that a script of the skill answers better than a test: [(what is asked, which script)]."""
    return [(g["asks"], g["by"]) for g in data()["gates"] if not g["reads"] or os.path.isfile(os.path.join(project.root, project.doc(g["reads"])))]
