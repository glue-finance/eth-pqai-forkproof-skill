"""The project's own audit documents, read live, and the skill's reference library.

What is read in the project (each file as it is on disk; a file that is absent is reported as absent):
  audit/WHY.md            each choice of the design: what the code does, what goes wrong without it, what it leaves
  audit/SECURITY.md       the guarantees, the invariants, the trust assumptions
  audit/FINDINGS.md       the ledger of findings: open entries and the closed table
  audit/FORK-EXPOSURE.md  where the project stands on the fork-proof rules, and its weak points with their state lines
  audit/TESTS-LIST.md, audit/GAS-COSTS.md, audit/DEPENDENCIES.md and every other Markdown file git does not ignore

Every name a document gives (a function after "In the code:", a test id after "Tests:") is looked up in the index:
one that no longer exists is reported, so that a document cannot keep describing code that is gone. An entry point
that changes state and has no row in section 3 of audit/SECURITY.md is reported too, and so is every `WHY-n`, `G-n` and
`F-n` that a document or a comment of the contracts and the tests cites and that its own document does not define.

Only what is about this project is shown: a row marked `(example)` or `EXAMPLE` was copied from somewhere else to show a
shape. It is dropped here, and it still counts as unfinished work in its document.
"""
import os
import re

import firmlists

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(os.path.dirname(HERE))

EXPECTED = [
    ("audit/SECURITY.md", "What the contracts promise, to whom, under which assumptions"),
    ("audit/WHY.md", "The reason of every design choice, and what goes wrong without it"),
    ("audit/FINDINGS.md", "The ledger of findings, each with its two tests"),
    ("audit/FORK-EXPOSURE.md", "Where the contracts stand on Ethereum's coming changes"),
    ("audit/DEPENDENCIES.md", "What the app needs besides its own code: other contracts, off-chain parts, keys"),
    ("audit/TESTS-LIST.md", "Every test by id, generated from the test tree"),
    ("audit/GAS-COSTS.md", "The gas of every user flow and the size of every contract, measured"),
]
# Documents a project has when it wants them. One that is there is listed beside the others, with what it still leaves to
# answer; one that is not there is not reported as missing, so a project set up before they existed owes nothing new.
OPTIONAL = [
    ("audit/ARCHITECTURE.md", "How the contracts fit together: who calls whom, what is stored, where value rests"),
    ("audit/ATTACK-MAP.md", "The attacks that were tried, their tests, and what each attacker meets"),
    ("audit/CLAIMS-MAP.md", "Every promise the comments of the contracts make, and the test that holds it"),
    ("audit/MUTATION.md", "The bugs planted in a copy of the contracts, and the test that noticed each one"),
    ("audit/START-HERE.md", "What an auditor from outside needs before reading the first line"),
    ("audit/SWEEP.md", "Every class of bug the skill knows, answered for this project"),
    ("audit/external/README.md", "The audit firms' public lists: how many rows of each are answered, and how"),
]
SKIP_DIRS = {"node_modules", "lib", "out", "cache", "artifacts", "broadcast", ".git", "audit-poc", "dependencies", "typechain-types", ".forkproof"}
# What is still to answer. `EXAMPLE` and `(example)` are matched as written: a document may say "for example".
INVENTED = re.compile(r"\(example\)|\bEXAMPLE\b")
PLACEHOLDER = re.compile(r"\(example\)|\bEXAMPLE\b|(?i:not answered yet)|YYYY-MM-DD|(?i:nobody yet)")
# the words of a template that explain the marks, not the marks: "`not answered yet` marks what ...", a sample line of a list
EXPLAINS = re.compile(r"`not answered yet`|\"not answered yet\"|^\s*STATE: (FINE|TO CHECK) \(who, YYYY-MM-DD\): \w+\.\s*$", re.M | re.I)
REF_GROUPS = [
    ("design", "Design", "How to design a contract that holds value"),
    ("forks", "Ethereum's coming changes", "What each fork changes for a deployed contract, and the rules that survive them"),
    ("testing", "Testing", "The framework, step by step, and its rules"),
    ("audit", "Audit", "The method, the findings' life cycle and the bug classes"),
    ("working", "Working", "Documents in step, one reading per sentence, decisions in full"),
]


def _read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except (OSError, UnicodeDecodeError):
        return ""


def stamp(project):
    t = 0.0
    for path in _markdown(project):
        try:
            t = max(t, os.path.getmtime(os.path.join(project.root, path)))
        except OSError:
            pass
    return t


def _markdown(project):
    """Every Markdown file of the project that git does not ignore; without git, a walk that skips build folders."""
    listed = project.git("ls-files", "--cached", "--others", "--exclude-standard", "--", "*.md")
    if listed is not None and listed.strip():
        files = [p for p in listed.split("\n") if p.strip() and not (set(p.split("/")[:-1]) & SKIP_DIRS)]
    else:
        files = []
        for base, dirs, names in os.walk(project.root):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
            for n in names:
                if n.lower().endswith(".md"):
                    files.append(os.path.relpath(os.path.join(base, n), project.root))
    return sorted(p for p in files if os.path.isfile(os.path.join(project.root, p)) and not is_website(project, os.path.dirname(p)))[:400]


def is_website(project, folder):
    """Did website.py write this folder of the project? It is a copy of the review, so nothing in it is a document."""
    return bool(folder) and "website.py" in _read(os.path.join(project.root, folder, "site.json"))[:200]


def websites(project):
    """The folders of the project that website.py wrote: `forkproof`, unless the builder chose another."""
    listed = (project.git("ls-files", "--cached", "--others", "--exclude-standard", "--", "site.json", "*/site.json") or "").split("\n")
    return sorted({os.path.dirname(p) for p in listed + ["forkproof/site.json"] if p and is_website(project, os.path.dirname(p))})


def _head(text):
    """(title, first paragraph) of a Markdown text."""
    title, para, fence = "", [], False
    for line in text.split("\n"):
        if line.startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        if line.startswith("---") and not title and not para:
            continue
        if not title and line.startswith("# "):
            title = line[2:].strip()
            continue
        if title or not line.startswith("#"):
            s = line.strip()
            if s and not s.startswith(("#", "|", "<", "name:", "description:")):
                para.append(s)
            elif para:
                break
    text = re.sub(r"\*\*|`", "", " ".join(para))
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^What this file is for:\s*", "", text)
    text = re.split(r"\s*Open next:", text)[0].strip()
    if len(text) > 300:
        text = text[:300].rsplit(" ", 1)[0] + " ..."
    return title, (text[:1].upper() + text[1:])


def _sections(text, level):
    out, cur, fence = [], None, False
    mark = "#" * level + " "
    for i, line in enumerate(text.split("\n")):
        if line.startswith("```"):
            fence = not fence
        if not fence and line.startswith(mark):
            cur = {"title": line[len(mark):].strip(), "line": i + 1, "lines": []}
            out.append(cur)
        elif not fence and level > 1 and re.match(r"#{1,%d} " % (level - 1), line):
            cur = None
        elif cur is not None:
            cur["lines"].append(line)
    return out


def _bullets(lines):
    """Top-level bullets of a block, each with its continuation lines; fenced code is skipped."""
    out, cur, fence = [], None, False
    for i, line in enumerate(lines):
        if line.strip().startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        if line.startswith("- "):
            cur = [line[2:], i]
            out.append(cur)
        elif cur is not None and (line.startswith("  ") or not line.strip()):
            cur[0] += "\n" + line.strip()
        else:
            cur = None
    return [(t.strip(), i) for t, i in out]


def _table(lines):
    """Rows of the first Markdown table in a block, as lists of cells, without its header and rule."""
    rows, seen_rule = [], False
    for line in lines:
        if not line.startswith("|"):
            if rows or seen_rule:
                break
            continue
        if re.match(r"^\|\s*:?-{3,}", line):
            seen_rule = True
            continue
        if seen_rule:
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
            rows.append(cells)
    return rows


def _flat(s):
    return re.sub(r"\s*\n\s*", " ", s or "").strip()


def _names(text):
    return re.findall(r"`([^`]+)`", text or "")


COMMENT = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*.*?\*/', re.S)
CITED = re.compile(r"(?<![\w-])(WHY|G|F)-([1-9]\d*)\b(?!-?\d)")
# where each kind of id is defined, and the lines that define one
HOMES = {"WHY": ("audit/WHY.md", re.compile(r"(?m)^###\s+`?WHY-(\d+)\b")),
         "G": ("audit/SECURITY.md", re.compile(r"(?m)^\|\s*`?G-(\d+)\b")),
         "F": ("audit/FINDINGS.md", re.compile(r"(?m)^(?:###\s+|\|\s*)`?F-(\d+)\b"))}


def cited(project):
    """One line for every cited `WHY-n`, `G-n` or `F-n` that its document does not define. A kind of id whose document does
    not exist is not looked up. A document that numbers something of its own in the same way (a firm's report) is named in
    .forkproof/config.json, `otherIds`; `audit/external/` and the folders of the AI tools are never read."""
    known = {k: {int(n) for n in rx.findall(_read(os.path.join(project.root, home)))} for k, (home, rx) in HOMES.items()
             if os.path.isfile(os.path.join(project.root, home))}
    cfg = project._read_json(os.path.join(project.root, ".forkproof", "config.json")) or {}
    others = tuple(str(p).rstrip("/") for p in cfg.get("otherIds") or []) if isinstance(cfg.get("otherIds"), list) else ()
    apart = lambda rel: rel.startswith(("audit/external/", ".")) or rel == "AGENT-SYNC.md" or any(rel == o or rel.startswith(o + "/") for o in others)
    out = []

    def look(rel, text, at=1):
        for m in CITED.finditer(text):
            kind, n = m.group(1), int(m.group(2))
            if "not answered yet" in text[text.rfind("\n", 0, m.start()) + 1:].split("\n", 1)[0]:
                continue                                        # a template that names the first id to write
            if kind in known and n not in known[kind] and (rel, kind, n) not in seen:
                seen.add((rel, kind, n))
                out.append(f"{rel}:{at + text.count(chr(10), 0, m.start())}: `{kind}-{n}` is cited and {HOMES[kind][0]} defines no such id. Correct the number, or name "
                           f"{rel} in .forkproof/config.json, `otherIds`, if it numbers something of its own")
    seen = set()
    for rel in _markdown(project):
        if not apart(rel):
            look(rel, _read(os.path.join(project.root, rel)))
    for path in dict.fromkeys(project.sources(project.src) + project.sources(project.test or "test")):
        rel = (os.path.relpath(path, project.root) if os.path.isabs(path) else path).replace(os.sep, "/")
        if not apart(rel):
            text = _read(os.path.join(project.root, rel))
            for m in COMMENT.finditer(text):
                if m.group(0)[0] == "/":
                    look(rel, m.group(0), 1 + text.count("\n", 0, m.start()))
    return out


def run(index, project):
    fns = index["functions"]
    shorts = {f["short"] for f in fns.values()}
    bare = {f["name"] for f in fns.values()}
    contracts = set(index["contracts"])
    tests = index.get("tests", [])
    test_ids = {t["id"] for t in tests if t.get("id")} | {t["name"] for t in tests}
    have_tests = bool(tests)
    out_of_step = []

    def check_fn(doc, name):
        n = name.split("(")[0].strip()
        if not re.match(r"^[A-Za-z_][\w.]*$", n) or n in contracts:
            return
        if n not in shorts and n.split(".")[-1] not in bare:
            out_of_step.append(f"{doc}: `{name}` is no function of the code")

    def check_test(doc, name):
        if have_tests and re.match(r"^[A-Z]{1,5}\d+[a-z]?$", name) and name not in test_ids:
            out_of_step.append(f"{doc}: `{name}` is no test id of the test tree")

    def text_of(rel):
        return _read(os.path.join(project.root, rel))

    # WHY.md
    why = []
    wtext = text_of("audit/WHY.md")
    for sec in _sections(wtext, 3):
        m = re.match(r"WHY-(\d+)\.\s*(.*)", sec["title"])
        if not m or INVENTED.search(sec["title"]):
            continue
        body = "\n".join(sec["lines"]).strip()

        def part(label, body=body):
            hit = re.search(r"\*\*" + re.escape(label) + r"\*\*\s*(.*?)(?=\n\s*\n\*\*|\n\*\*In the code|\Z)", body, re.S)
            return hit.group(1).strip() if hit else ""
        code = re.search(r"\*\*In the code:\*\*\s*(.*?)(?=\*\*Tests:\*\*|\Z)", body, re.S)
        tst = re.search(r"\*\*Tests:\*\*\s*(.*)", body, re.S)
        text = re.split(r"\n\*\*(?:Without it\.|What it leaves, by design\.|In the code:)\*\*", "\n" + body)[0].strip()
        e = {"n": int(m.group(1)), "id": f"WHY-{m.group(1)}", "title": m.group(2), "line": sec["line"], "text": text,
             "without": part("Without it."), "leaves": part("What it leaves, by design."),
             "code": _names(code.group(1)) if code else [], "tests": _names(tst.group(1)) if tst else []}
        for n in e["code"]:
            check_fn(e["id"], n)
        for n in e["tests"]:
            check_test(e["id"], n)
        why.append(e)

    # FINDINGS.md
    ftext = text_of("audit/FINDINGS.md")
    open_f, closed_f = [], []
    for sec in _sections(ftext, 2):
        if sec["title"].lower().startswith("open"):
            for sub in _sections("\n".join(sec["lines"]), 3):
                m = re.match(r"(F-\d+)\.\s*(.*)", sub["title"])
                if not m or INVENTED.search(sub["title"]):
                    continue
                body = "\n".join(sub["lines"])

                def field(label, body=body):
                    hit = re.search(r"\*\*" + re.escape(label) + r"[.:]?\*\*:?\s*(.*?)(?=\n- \*\*|\Z)", body, re.S)
                    return _flat(hit.group(1)) if hit else ""
                sev = field("Severity")
                e = {"id": m.group(1), "title": m.group(2), "line": sec["line"] + sub["line"], "severity": sev,
                     "sev": (re.match(r"[A-Za-z]+", sev) or [""])[0].lower() if sev else "",
                     "state": field("State"), "happens": field("What happens"), "shape": field("Shape"),
                     "witness": field("Witness"), "body": body.strip()}
                open_f.append(e)
        if sec["title"].lower().startswith("closed"):
            for c in _table(sec["lines"]):
                if len(c) >= 3 and re.match(r"F-\d+", c[0]):
                    closed_f.append({"id": c[0], "state": c[1], "holds": c[2]})

    # SECURITY.md
    stext = text_of("audit/SECURITY.md")
    guarantees, invariants, limits, actors, scope, listed = [], [], [], [], [], None
    for sec in _sections(stext, 2):
        t = sec["title"].lower()
        rows = [c for c in _table(sec["lines"]) if not INVENTED.search(" ".join(c))]
        if "scope" in t:
            scope = [{"item": c[0], "value": c[1]} for c in rows if len(c) >= 2]
        elif "actors" in t:
            actors = [{"actor": c[0], "can": c[1], "cannot": c[2]} for c in rows if len(c) >= 3]
        elif "entry points" in t:
            listed = {n.split("(")[0].strip() for c in rows for n in _names(c[0])}
            for n in sorted(listed):
                check_fn("audit/SECURITY.md, section 3", n)
        elif "guarantees" in t:
            for c in rows:
                if len(c) >= 3 and re.match(r"`?G-\d+", c[0]):
                    g = {"id": re.match(r"`?(G-\d+)", c[0]).group(1), "promise": c[1], "held": c[2], "tests": _names(c[2]),
                         "red": bool(re.search(r"\bred\b|F-\d+", c[2]))}
                    for n in g["tests"]:
                        check_test(g["id"], n)
                    guarantees.append(g)
        elif "invariants" in t:
            for c in rows:
                if len(c) >= 3:
                    invariants.append({"id": c[0].strip("` ").split(" ")[0].strip("`"), "text": c[1], "campaign": c[2], "walk": c[3] if len(c) > 3 else ""})
        elif "limitation" in t or "trust" in t:
            for b, _ in _bullets(sec["lines"]):
                if INVENTED.search(b):
                    continue
                m = re.match(r"\*\*(.+?)\*\*\s*(.*)", b, re.S)
                limits.append({"title": (m.group(1) if m else b[:60]).strip(" ."), "text": _flat(m.group(2) if m else b)})

    # FORK-EXPOSURE.md
    etext = text_of("audit/FORK-EXPOSURE.md")
    points, rule_rows, tolerated = [], [], []
    for sec in _sections(etext, 2):
        t = sec["title"]
        if re.match(r"2\.", t):
            for c in _table(sec["lines"]):
                m = re.match(r"(\d+)\.\s*(.*)", c[0]) if c else None
                if m and len(c) >= 3:
                    rule_rows.append({"n": int(m.group(1)), "title": m.group(2), "stands": c[1], "test": c[2],
                                      "answered": not re.search(r"not answered yet", c[1], re.I) and not re.match(r"EXAMPLE", c[1])})
        elif re.match(r"3\.", t):
            for c in _table(sec["lines"]):
                if len(c) >= 2 and not INVENTED.search(" ".join(c)):
                    tolerated.append({"cells": c})
        elif re.match(r"[45]\.", t):
            for b, ln in _bullets(sec["lines"]):
                m = re.match(r"\*\*(.+?)\*\*\s*(.*)", b, re.S)
                st = re.search(r"STATE:\s*(FINE|TO CHECK)[^(:]*(?:\(([^)]*)\))?:\s*(.*?\.)(?=\s|$)", b, re.S)
                if (not m and not st) or INVENTED.search(b):
                    continue
                points.append({"title": (m.group(1) if m else b[:60]).strip(" ."), "text": _flat(b), "section": t,
                               "line": sec["line"] + ln + 1, "eips": sorted({int(x) for x in re.findall(r"EIP-(\d{3,5})", b)}),
                               "state": ("fine" if st.group(1) == "FINE" else "check") if st else "none",
                               "by": _flat(st.group(2)) if st else "", "why": _flat(st.group(3)) if st else "",
                               "unanswered": bool(st and re.search(r"nobody yet|YYYY", st.group(2) or ""))})
    exposure = {"exists": bool(etext), "points": points, "rules": rule_rows, "tolerated": tolerated,
                "fine": sum(1 for p in points if p["state"] == "fine"),
                "check": sum(1 for p in points if p["state"] != "fine"),
                "rulesAnswered": sum(1 for r in rule_rows if r["answered"])}

    out_of_step += cited(project)

    # every document, with its first paragraph
    docs = []
    wanted = EXPECTED + [(p, w) for p, w in OPTIONAL if os.path.isfile(os.path.join(project.root, p))]
    expected = {p for p, _ in wanted}
    for rel in _markdown(project):
        text = text_of(rel)
        title, purpose = _head(text)
        docs.append({"path": rel, "title": title or os.path.basename(rel), "purpose": purpose, "lines": text.count("\n") + 1,
                     "group": "audit" if rel in expected else (os.path.dirname(rel) or "."),
                     "placeholders": 0 if rel not in expected else firmlists.unanswered(text) if rel == firmlists.SWEEP else len(PLACEHOLDER.findall(EXPLAINS.sub("", text)))})
    # entry points that change state and that section 3 of SECURITY.md does not name (nothing to say without that section)
    unlisted = [] if listed is None else sorted({fns[str(i)]["short"] for i in index["entryPoints"] if fns[str(i)]["where"] == "src"
                                                 and fns[str(i)]["contractKind"] == "contract" and fns[str(i)].get("mutating")} - listed)
    present = {d["path"] for d in docs} | {p for p, _ in wanted if os.path.isfile(os.path.join(project.root, p))}
    return {
        "why": why, "findings": {"open": open_f, "closed": closed_f}, "guarantees": guarantees, "invariants": invariants,
        "limits": limits, "actors": actors, "scope": scope, "exposure": exposure, "docs": docs,
        "expected": [{"path": p, "what": w, "exists": p in present,
                      "placeholders": next((d["placeholders"] for d in docs if d["path"] == p), 0)} for p, w in wanted],
        "outOfStep": out_of_step, "unlisted": unlisted, "refs": references(),
    }


def references():
    """The skill's own reference files, by group, for the app's library."""
    out = []
    base = os.path.join(SKILL, "references")
    for key, title, what in REF_GROUPS:
        folder = os.path.join(base, key)
        files = []
        for root, _dirs, names in sorted(os.walk(folder)):
            for n in sorted(names):
                if not n.endswith(".md"):
                    continue
                full = os.path.join(root, n)
                t, purpose = _head(_read(full))
                files.append({"path": os.path.relpath(full, SKILL), "title": t or n, "purpose": purpose,
                              "sub": os.path.relpath(root, folder) if root != folder else ""})
        if files:
            out.append({"key": key, "title": title, "what": what, "files": files})
    return out


def doc_text(project, rel):
    """A Markdown document of the project, by its path inside the project. None when the path leaves the project."""
    full = os.path.realpath(os.path.join(project.root, rel))
    if not (full + os.sep).startswith(os.path.realpath(project.root) + os.sep) or not full.lower().endswith(".md"):
        return None
    return _read(full) if os.path.isfile(full) else None


def ref_text(rel):
    """A reference file of the skill, by its path inside the skill. None when the path leaves the skill."""
    full = os.path.realpath(os.path.join(SKILL, rel))
    if not (full + os.sep).startswith(os.path.realpath(SKILL) + os.sep) or not full.lower().endswith(".md"):
        return None
    return _read(full) if os.path.isfile(full) else None
