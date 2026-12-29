"""The tests a project wrote in another language than Solidity: JavaScript, TypeScript and Python.

The compiler's tree holds the Solidity tests only. Without this module a project whose tests run with Hardhat, Foundry's
neighbours or Ape would look as if it had none, and "no test reaches it" would be a false statement. The files are found by what
they hold, wherever the project keeps them; nothing is copied, nothing is run, and no parser from outside is used.

What is read of each test is its place, its titles, the functions of the project it calls and what it expects of those calls
(scriptwalk.py says how a call is tied to a function). It is a reading of the text, so it never shows that a test HOLDS a line of
the test plan: it lifts a line that no test was found for to "to read", with the name and the place of the test to open.

A file is left out, by name and with the reason, when it is larger than two million bytes, when it cannot be read, or when none of
its tests loads or calls a contract of the project (the tests of a front end, of a script, of a server).
"""
import os
import re

import compiler
import scriptwalk

LANGUAGES = {".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript", ".ts": "TypeScript", ".mts": "TypeScript", ".cts": "TypeScript", ".py": "Python"}
ORDER = ["Solidity", "TypeScript", "JavaScript", "Python"]
SKIP = compiler.SKIP_DIRS | {"dist", "build", ".next", "venv", ".venv", "env", "site-packages", "__pycache__", "vendor", ".tox", ".nox", ".yarn", "bower_components"}
MOST_FILES, MOST_NAMED = 20000, 200
# a file that only describes a block and calls the tests another file shares holds tests too
_JS_TEST = re.compile(r"(?<![\w$.])(?:it|test|specify|xit|fit|xspecify|describe|context|contract|suite)\b\s*(?:\.\s*\w+\s*)*(?:\(|`)|\b[\w$]+\.test\s*\(")
_PY_TEST = re.compile(r"(?m)^\s*(?:async\s+)?def\s+test")
_FORK = re.compile(r"\bforking\s*:|\bhardhat_reset\b|\banvil_reset\b|\bforkUrl\b|\bfork_url\b|\bmainnet-fork\b|\bnetworks\.fork\b|\bboa\.fork\b|\bboa\.env\.fork\b")
WHY = {"large": "is larger than two million bytes and was not read",
       "none": "loads no contract of the project and calls none",
       "page": "tests a page: it draws one, and loads no contract of the project"}


EMPTY = {"tests": [], "files": [], "out": [], "counts": {}, "skipped": 0, "deploys": [], "forks": "", "sets": [], "from": []}


# ── where they are ───────────────────────────────────────────────────────────────────────────────────────────────────
def listed(project):
    """Every file in one of these languages that belongs to the project: the ones git knows and does not ignore, or, without git, a
    walk that leaves out the folders of packages and of build output. The review's own website in the project is no file of it."""
    ends = tuple(LANGUAGES)
    told = project.git("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *("*" + e for e in ends))
    found = [p for p in (told or "").split("\0") if p] if told else []
    if not found:
        for base, dirs, names in os.walk(project.root):
            dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.startswith("."))
            found += [os.path.relpath(os.path.join(base, n), project.root).replace(os.sep, "/") for n in names if n.endswith(ends)]
            if len(found) > MOST_FILES:
                break
    import docs                                                  # it reads these tests too, so it is loaded when it is needed
    sites = tuple(d + "/" for d in {os.path.dirname(p) for p in found if p.endswith("/site.js")} if docs.is_website(project, d))
    return sorted(p for p in dict.fromkeys(found) if not set(p.split("/")[:-1]) & SKIP and not p.startswith(sites) and not p.endswith((".d.ts", ".d.mts", ".d.cts"))
                  and os.path.isfile(os.path.join(project.root, p)))[:MOST_FILES]


def stamp(project):
    """Changes when a file these tests could be read from is written, added or taken away."""
    t, n = 0.0, 0
    for p in listed(project) + ["tsconfig.json", "pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini"]:
        try:
            t, n = max(t, os.stat(os.path.join(project.root, p)).st_mtime), n + 1
        except OSError:
            pass
    return f"{t:.3f}:{n}"


def _python_names(project):
    """The names pytest collects a file by: `test_*.py` and `*_test.py`, or what the project's own configuration says."""
    import fnmatch
    globs = []
    for name in ("pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini"):
        m = re.search(r"(?m)^\s*python_files\s*=\s*(\[[^\]]*\]|[^\n]*(?:\n[ \t]+[^\n]+)*)", project._read(os.path.join(project.root, name)) or "")
        if m:
            globs = [g for g in re.split(r"[\s,\"'\[\]]+", m.group(1)) if g]
            break
    globs = globs or ["test_*.py", "*_test.py"]
    return lambda path: any(fnmatch.fnmatch(path.split("/")[-1], g) for g in globs)


def _candidates(project):
    """(the files that hold a test, by their text, [(a file that is too large to read, its bytes)])."""
    is_python_test, out, large = _python_names(project), [], []
    for p in listed(project):
        name = p.split("/")[-1]
        if re.search(r"\.config\.[mc]?[jt]s$", name) or name in ("conftest.py", "setup.py") or p.endswith(".py") and not is_python_test(p):
            continue
        full = os.path.join(project.root, p)
        try:
            size = os.path.getsize(full)
        except OSError:
            continue
        if size > scriptwalk.TOO_LARGE:
            # its name is all there is to go by: a bundle of a page's code is no test
            if re.search(r"(?i)(?:^|[/._-])(?:tests?|specs?)(?:[/._-]|$)", p):
                large.append((p, size))
            continue
        text = project._read(full)
        if text is None:
            try:
                with open(full, encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except (OSError, ValueError):
                continue
        if (_PY_TEST if p.endswith(".py") else _JS_TEST).search(text):
            out.append(p)
    return out, large


# ── what they show ───────────────────────────────────────────────────────────────────────────────────────────────────
def language(path):
    return LANGUAGES.get(os.path.splitext(path)[1], "")


def _loaded(mod, wanted, met):
    """Does this file, or a file of the project it loads, load a package that `wanted` names?"""
    if mod is None or mod.path in met:
        return False
    met.add(mod.path)
    return any(wanted.match(p) for p in mod.packages) or any(_loaded(m, wanted, met) for m in mod.uses)


def read(project, index=None):
    """The tests of the project in these languages, and what each shows. With an index, the functions are its own; without one the
    contracts are read from the text of the Solidity files and the same tests are found.

    {"tests": [...], "files": [{path, lang, tests}], "out": [{path, tests, why, reason}], "counts": {language: n}, "skipped": n,
     "deploys": [the contracts they deploy or load], "forks": where they speak of a copy of a live chain, "sets": [{file, line, name, loads}] the set-ups that several tests can share,
     "from": every file that was read for it, helpers included}"""
    paths, large = _candidates(project)
    if not paths and not large:
        return dict(EMPTY)
    book = scriptwalk.Book(project, index)
    walk = scriptwalk.Walk(project, book)
    mods = {p: walk.walk_file(p) for p in paths}
    for p in paths:
        walk.walk_idle(p)
    chain, page, by_file, out, deploys = {}, {}, {}, [{"path": p, "tests": None, "why": "large"} for p, _ in large], set()
    for (path, _), t in walk.tests.items():
        by_file.setdefault(path, []).append(t)
    for p, mod in mods.items():
        if mod is None:
            continue
        if mod.error:
            out.append({"path": p, "tests": None, "why": "unread", "said": mod.error[:200]})
            by_file.pop(p, None)
            continue
        chain[p], page[p] = _loaded(mod, scriptwalk.CHAIN_PACKAGES, set()), _loaded(mod, scriptwalk.PAGE_PACKAGES, set())
        have = {t.at for t in by_file.get(p, [])}
        for site in mod.sites:                                         # a test this walk did not come to is still a test of the file
            if site[0] not in have:
                by_file.setdefault(p, []).append(_unmet(mod, site))
    tests, files = [], []
    for path in sorted(by_file):
        rows, mod = by_file[path], walk.mods[path]
        if not rows:
            continue
        roots = {t.root.path for t in rows if t.root is not None} | {path}
        near, drawn = any(chain.get(r) for r in roots), any(page.get(r) for r in roots)
        loads = any(k for t in rows for k in t.uses) or path in walk.loads
        if not loads and (drawn or not near or not any(t.uses for t in rows) and not _names_one(mod, book)):
            out.append({"path": path, "tests": len(rows), "why": "page" if drawn else "none"})
            continue
        for t in rows:
            deploys |= {k for k in t.uses if k}
        lang = language(path)
        files.append({"path": path, "lang": lang, "tests": len(rows)})
        # a bare name is a call of the project's function only where the file works with contracts, and draws no page
        tests += [_shown(t, lang, index, near or loads, drawn) for t in sorted(rows, key=lambda t: (t.line, t.at))]
    for i, t in enumerate(tests):
        t["i"] = i
    for o in out:
        o["reason"] = reason(o)
    counts = {}
    for t in tests:
        counts[t["lang"]] = counts.get(t["lang"], 0) + 1
    return {"tests": tests, "files": files, "out": sorted(out, key=lambda o: o["path"]), "counts": counts, "skipped": sum(1 for t in tests if t["skip"]),
            "deploys": sorted(deploys),
            "forks": _forks(project, walk), "sets": [{"file": f, "line": n, "name": name, "loads": sorted(keys)} for (f, n), (name, keys) in sorted(walk.sets.items())][:60],
            "from": sorted({o["path"] for o in out} | _with_helpers(walk, [f["path"] for f in files]))}


def _with_helpers(walk, paths):
    """These files, and every file of the project they load, themselves or through another."""
    out, todo = set(), list(paths)
    while todo:
        path = todo.pop()
        mod = walk.mods.get(path)
        if path not in out and mod is not None:
            out.add(path)
            todo += [m.path for m in mod.uses]
    return out


def _forks(project, walk):
    """The first place where the tests or their configuration speak of a copy of a live chain, as `file:line`, or ""."""
    texts = [(n, project._read(os.path.join(project.root, n)) or "") for n in ("hardhat.config.ts", "hardhat.config.js", "hardhat.config.cjs", "hardhat.config.mjs", "ape-config.yaml", "brownie-config.yaml")]
    for path, text in texts + [(p, m.text) for p, m in walk.mods.items() if m is not None and p in walk.loads]:
        m = _FORK.search(text)
        if m:
            return f"{path}:{text.count(chr(10), 0, m.start()) + 1}"
    return ""


def _names_one(mod, book):
    """Does the text of a file name a contract of the project, as a word of its own between quotes?"""
    return any(book.named(w) and book.own(book.named(w)) for w in set(re.findall(r"[\"'`](?:[\w./-]+:)?([A-Z][\w$]*)[\"'`]", mod.text)))


def _unmet(mod, site):
    if mod.lang == "py":
        line, name, inside, says = site
        t = scriptwalk.Test(mod, line, line, name)
        t.under, t.says = list(inside), says.split("\n\n")[0].replace("\n", " ").strip()
    else:
        at, title, words, body = site
        t = scriptwalk.Test(mod, at, mod.line(at), title)
        t.skip = not body or bool(set(words) & {"skip", "todo", "xit", "xspecify", "fixme"})
        t.many = bool(set(words) & {"each", "for"})
    t.idle = not t.skip
    return t


def _shown(t, lang, index, by_name, drawn):
    """One test as the app and the scripts read it."""
    calls, checks, could, fns = {}, [], [], (index or {}).get("functions", {})
    rank = {"typed": 2, "face": 1, "name": 0}
    for c in t.calls:
        if c.how == "name" and (drawn or not by_name):
            continue
        for r in c.rows:
            went = "refused" if c.refused else "data" if c.data else "lands"
            had = calls.get(r["id"])
            if had is None:
                calls[r["id"]] = [c.how, went, c.line]
            else:
                had[0], had[1] = c.how if rank[c.how] > rank[had[0]] else had[0], max(had[1], went, key=("refused", "data", "lands").index)
        if c.could and by_name and not drawn:
            row = [c.name, sorted({r["id"] for r in c.could}), c.line]
            if row[:2] not in [x[:2] for x in could] and len(could) < 40:
                could.append(row)
    for i in t.checks:
        if i not in checks and i not in calls:
            checks.append(i)
    known = set(calls) | set(checks)
    # a call that changes state and is only written down as data, or tried on the side, is not seen to be made
    sure = _reached(fns, [i for i in known if i in checks or calls[i][0] != "name" and (calls[i][1] != "data" or not (fns.get(i) or {}).get("mutating", True))])
    reaches = _reached(fns, known)
    idle = t.idle and not t.skip
    return {"lang": lang, "file": t.mod.path, "line": t.line, "title": (t.title or "a test whose title is made while it runs")[:300], "under": [u[:200] for u in t.under][:12], "says": t.says[:400],
            "skip": bool(t.skip), "sometimes": bool(t.sometimes and not t.skip), "many": bool(t.many), "fuzz": bool(t.fuzz), "idle": bool(idle), "cut": bool(t.cut),
            "calls": calls, "checks": checks, "expects": {i: sorted(names) for i, names in t.expects.items() if i in known and names}, "maybe": could,
            # what it names and this walk could not tie to one call; what it reaches; what of that is not certain
            "loose": sorted(t.named - {n for names in t.expects.values() for n in names})[:40],
            "reaches": sorted(map(int, reaches)), "weak": sorted(map(int, reaches - sure)), "loads": sorted(k for k in t.uses if k)}


def _reached(fns, ids):
    """The project's functions these calls run, their own and what they call, as the index follows them."""
    out = set(ids)
    for i in ids:
        reach = (fns.get(i) or {}).get("reach") or {}
        out |= {str(x) for x in reach.get("ids", [])} | {str(x) for x in (reach.get("across") or {}).get("ids", [])}
    return {i for i in out if i in fns and fns[i]["where"] == "src" and fns[i]["contractKind"] != "interface"}


# ── what the other parts ask ─────────────────────────────────────────────────────────────────────────────────────────
def join(project, index):
    """Put what these tests show beside the index, under one key of its own. No function of the index changes, so an index that is
    served while the project is read again stays what it was. A failure of this reading is said, and stops nothing else."""
    if "functions" not in index:
        return index                                            # the contracts do not compile: there is nothing to tie a test to
    try:
        index["scripted"] = read(project, index)
    except Exception as e:  # one strange test file must not cost the whole review
        index["scripted"] = {**EMPTY, "failed": f"the tests in other languages could not be read: {type(e).__name__}: {str(e)[:200]}"}
    return index


def reason(o):
    """Why a file was left out, in a sentence that begins with what it holds."""
    if o["why"] == "unread":
        return f"it was not read: {o['said']}"
    return f"it {WHY[o['why']]}" + (f" ({o['tests']} test{'' if o['tests'] == 1 else 's'})" if o["tests"] else "")


def tests(index):
    return (index.get("scripted") or {}).get("tests", [])


def counts(index):
    """{language: how many tests}, Solidity first, only the languages the project uses."""
    got = {"Solidity": len(index.get("tests", [])), **(index.get("scripted") or {}).get("counts", {})}
    return {k: got[k] for k in ORDER if got.get(k)}


def total(index):
    return sum(counts(index).values())


def spoken(names):
    names = set(names)
    names = [n for n in ORDER if n in names]
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def sentence(index):
    """`312 tests: 280 in Solidity, 32 in TypeScript`; `32 tests, all in TypeScript`; `280 tests` when all are in Solidity."""
    by, n = counts(index), total(index)
    said = f"{n} test{'' if n == 1 else 's'}"
    if len(by) > 1:
        said += ": " + ", ".join(f"{k} in {lang}" for lang, k in by.items())
    elif by and "Solidity" not in by:
        said += f", {'all ' if n > 1 else ''}in {next(iter(by))}"
    off = (index.get("scripted") or {}).get("skipped", 0)
    return said + (f" ({off} of them {'is' if off == 1 else 'are'} written to be skipped)" if off else "")


def place(t):
    """A test by its title and its place, for a sentence. The title is the project's own text: it is cut, and it closes no quotes."""
    title = re.sub(r"\s+", " ", t["title"]).replace("`", "'").strip()
    return f"`{title[:80] + ('...' if len(title) > 80 else '')}` ({t['file']}:{t['line']})"


def some(rows, does, do):
    """`a test in TypeScript calls it, `books what arrives` (test/a.ts:4), and 2 more do`"""
    more = len(rows) - 1
    return f"a test in {rows[0]['lang']} {does}, {place(rows[0])}" + (f", and {more} more {does if more == 1 else do}" if more else "")


def about(index):
    """{the id of a function: what these tests show of it}: `calling` the tests that call it themselves, `looking` the ones that look at
    a call their set-up made, `reaching` the ones that come to it in any way, `sure` those of them for which this rests neither on a bare
    name nor on a call that is only written down as data, `maybe` [(test, name, line)] the ones with a call that can be this one.
    A test that is skipped, or that no file was seen to run, shows nothing."""
    out = {}

    def row(i):
        return out.setdefault(str(i), {"calling": [], "looking": [], "reaching": [], "sure": [], "maybe": []})
    for t in tests(index):
        if t["skip"] or t["idle"]:
            continue
        weak = set(t["weak"])
        for i in t["calls"]:
            row(i)["calling"].append(t)
        for i in t["checks"]:
            row(i)["looking"].append(t)
        for i in t["reaches"]:
            row(i)["reaching"].append(t)
            if i not in weak:
                row(i)["sure"].append(t)
        for name, ids, line in t["maybe"]:
            for i in ids:
                if i not in t["calls"]:
                    row(i)["maybe"].append((t, name, line))
    return out


_ID = re.compile(r"^\W*([A-Z][A-Za-z0-9]{0,7}?\d+[a-z]?)(?![\w])")


def names(index):
    """What a document or an answer can name one of these tests by, as rows beside the Solidity tests: its whole title (the name of a
    Python function), and the id when a title opens with one."""
    return [{"id": (_ID.findall(t["title"]) or [""])[0], "name": t["title"], "kind": "scripted", "file": t["file"], "line": t["line"], "notice": t["says"], "suite": ""}
            for t in tests(index)]
