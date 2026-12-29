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

A project that already has these documents under names of its own says so in .forkproof/config.json (`documents`), and
a project that numbers its findings under letters of its own says that too (`ids`): every path and every id below is
then read as the project writes it. The forms a document may take are widened for what such projects write: a finding's
heading may carry its state last (`### F-3 — what goes wrong — OPEN`) and its fields may be paragraphs; a guarantee may
carry an id of the project's own family (`LG3`) beside `G-n`; the table of entry points may group several under one row.
"""
import os
import re

import compiler
import firmlists
import scripted

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(os.path.dirname(HERE))

# (the document's key in .forkproof/config.json `documents`, what it is for). The path is the standard's own unless the
# project names another: `expected(project)` gives the paths of one project.
EXPECTED = [
    ("security", "What the contracts promise, to whom, under which assumptions"),
    ("why", "The reason of every design choice, and what goes wrong without it"),
    ("findings", "The ledger of findings, each with its two tests"),
    ("forkExposure", "Where the contracts stand on Ethereum's coming changes"),
    ("dependencies", "What the app needs besides its own code: other contracts, off-chain parts, keys"),
    ("testsList", "Every test by its id or its name, generated from the test tree"),
    ("gasCosts", "The gas of every user flow and the size of every contract, measured"),
]
# Documents a project has when it wants them. One that is there is listed beside the others, with what it still leaves to
# answer; one that is not there is not reported as missing, so a project set up before they existed owes nothing new.
OPTIONAL = [
    ("architecture", "How the contracts fit together: who calls whom, what is stored, where value rests"),
    ("attackMap", "The attacks that were tried, their tests, and what each attacker meets"),
    ("claimsMap", "Every promise the comments of the contracts make, and the test that holds it"),
    ("mutation", "The bugs planted in a copy of the contracts, and the test that noticed each one"),
    ("startHere", "What an auditor from outside needs before reading the first line"),
    ("sweep", "Every class of bug the skill knows, answered for this project"),
    ("firms/README.md", "The audit firms' public lists: how many rows of each are answered, and how"),
]


def _path(project, key):
    """The path of a document: a key of the standard, mapped to the project's own name, or a path as it is."""
    if "/" not in key:
        return project.doc(key)
    head, rest = key.split("/", 1)                 # `firms/README.md`: a file of a folder the project may have renamed
    return project.doc(head).rstrip("/") + "/" + rest if head in compiler.DOCUMENTS else key


def expected(project):
    """[(path, what)] of the documents every project has, under this project's own names."""
    return [(_path(project, k), w) for k, w in EXPECTED]


def optional(project):
    """[(path, what)] of the documents a project has when it wants them, under this project's own names."""
    return [(_path(project, k), w) for k, w in OPTIONAL]
SKIP_DIRS = {"node_modules", "lib", "out", "cache", "artifacts", "broadcast", ".git", "audit-poc", "dependencies", "typechain-types", ".forkproof"}
# What is still to answer. `EXAMPLE` and `(example)` are matched as written: a document may say "for example".
INVENTED = re.compile(r"\(example\)|\bEXAMPLE\b")
PLACEHOLDER = re.compile(r"\(example\)|\bEXAMPLE\b|(?i:not answered yet)|YYYY-MM-DD|(?i:nobody yet)")
# the words of a template that explain the marks, not the marks: "`not answered yet` marks what ...", a sample line of a list
EXPLAINS = re.compile(r"`not answered yet`|\"not answered yet\"|^\s*STATE: (FINE|TO CHECK(?: BEFORE THE DEPLOY)?) \(who, YYYY-MM-DD\): \w+\.\s*$", re.M | re.I)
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
    listed = project.git("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*.md")          # -z: a name is given as it is
    ours = lists_of(project)
    if listed is not None and listed.strip():
        files = [p for p in listed.split("\0") if p.strip() and not (set(p.split("/")[:-1]) & SKIP_DIRS and p not in ours)]
    else:
        files = sorted(p for p in ours if p.startswith("."))    # the walk goes into no folder whose name begins with a dot
        for base, dirs, names in os.walk(project.root):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
            for n in names:
                if n.lower().endswith(".md"):
                    files.append(os.path.relpath(os.path.join(base, n), project.root))
    return sorted(p for p in files if os.path.isfile(os.path.join(project.root, p)) and not is_website(project, os.path.dirname(p)))[:400]


def lists_of(project):
    """The files of the two lists Forkproof asks this project to answer: the sweep, the firms' lists and their index. They stand in `.forkproof/`,
    where nothing else is a document of the project."""
    folder = project.doc("firms").rstrip("/")
    full = os.path.join(project.root, folder)
    return {project.doc("sweep")} | ({f"{folder}/{n}" for n in os.listdir(full) if n.lower().endswith(".md")} if os.path.isdir(full) else set())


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


def _tables(lines):
    """Rows of every Markdown table in a block (a section whose tables stand under sub-headings), without headers and rules."""
    rows, seen_rule = [], False
    for line in lines:
        if not line.startswith("|"):
            seen_rule = False
            continue
        if re.match(r"^\|\s*:?-{3,}", line):
            seen_rule = True
            continue
        if seen_rule:
            rows.append([c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))])
    return rows


GRADES = ["critical", "high", "medium", "low", "minor", "informational", "info", "gas", "note"]
GRADE = "(" + "|".join(GRADES) + ")"
TAKEN = r"\W*(?:ACCEPTED|BY DESIGN)\b(?!.*\bOPEN\b)"                         # the state of a finding that stays in the code by the builder's decision


def _accepted(text, prefix):
    """The findings the builder accepted, outside the part "Open": the lines of every table whose state says so, and the full entries
    kept elsewhere (a part of its own called "Accepted" as well). Each is {id, title, line, severity, sev, state}. How grave one is
    stands in a column of its own, beside the state ("ACCEPTED (high)"), or in the sentence as "severity: high" or "high severity";
    `sev` is empty when its line does not say it. The state is read in any letters here: a finding too many is named, never lost."""
    out, taken = {}, re.compile(TAKEN, re.S | re.I)
    fid = re.compile(r"[`*\[\s]*(" + prefix + r"-\d+)\b")
    worst = lambda text: min((x.lower() for x in re.findall(r"\b" + GRADE + r"\b", text, re.I)), key=GRADES.index, default="")
    for sec in _sections(text, 2):
        name = sec["title"].lower()
        if name.startswith("open") or name.startswith("how"):
            continue
        whole, at = bool(taken.match(sec["title"])), None                # a part called "Accepted": everything in it is
        for n, line in enumerate(sec["lines"]):
            if not line.startswith("|"):
                at = None
                continue
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
            if at is None:                                              # the head of a table: where its severity stands, or -1
                at = next((i for i, c in enumerate(cells) if re.match(r"\W*severity", c, re.I)), -1)
                continue
            m = fid.match(cells[0])
            if not m or INVENTED.search(line) or not (whole or any(taken.match(c) for c in cells[1:3])):
                continue
            state = next((i for i, c in enumerate(cells) if i and taken.match(c)), 0)
            sev = worst(cells[at]) if 0 < at < len(cells) else ""
            sev = sev or (worst(cells[state]) if state else "")
            sev = sev or worst(" ".join(a or b for c in cells[1:] for a, b in re.findall(r"(?i)\bseverity\W{0,6}" + GRADE + r"\b|\b" + GRADE + r"[ -]severity\b", c)))
            says = [c for i, c in enumerate(cells[1:], 1) if i not in (at, state) and c]
            out.setdefault(m.group(1), {"id": m.group(1), "title": _flat(re.sub(r"[*`]", "", says[0])) if says else "", "line": sec["line"] + n + 1, "severity": sev, "sev": sev,
                                        "state": cells[state] if state else sec["title"]})
        for sub in _sections("\n".join(sec["lines"]), 3):
            m = fid.match(sub["title"])
            body = "\n".join(sub["lines"])
            told = re.search(r"\*\*(?:State|Status)[.:]?\*\*:?\s*([^\n]*)", body)
            last = re.search(r"\s(?:—|–|-)\s((?:ACCEPTED|BY DESIGN)[^—–]*)$", sub["title"])
            if not m or INVENTED.search(sub["title"]) or not (whole or last or (told and taken.match(told.group(1)))):
                continue
            how = re.search(r"\*\*Severity[.:]?\*\*:?\s*([^\n]*)", body)
            title = re.sub(r"^[\s`.:—–-]+", "", (sub["title"][:last.start()] if last else sub["title"])[m.end():])
            out[m.group(1)] = {"id": m.group(1), "title": title.strip(), "line": sec["line"] + sub["line"], "severity": how.group(1).strip() if how else "",
                               "sev": (re.match(r"[A-Za-z]+", how.group(1).strip()) or [""])[0].lower() if how else "", "state": told.group(1).strip() if told else last.group(1).strip() if last else sec["title"]}
    return list(out.values())


def _flat(s):
    return re.sub(r"\s*\n\s*", " ", s or "").strip()


def _names(text):
    return re.findall(r"`([^`]+)`", text or "")


COMMENT = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*.*?\*/', re.S)
def homes(project):
    """{kind of id: (the document that defines it, the lines that define one)}, with the project's own finding prefix and
    its own document names. A finding is defined by its entry in the ledger, or by its row in the table of findings the
    security document may keep (a project whose ledger is private publishes that table)."""
    f = re.escape(project.finding)
    return {"WHY": (project.doc("why"), re.compile(r"(?m)^###\s+`?WHY-(\d+)\b")),
            "G": (project.doc("security"), re.compile(r"(?m)^\|\s*`?G-(\d+)\b")),
            project.finding: (project.doc("findings"), re.compile(r"(?m)^(?:###\s+|\|\s*)`?" + f + r"-(\d+)\b"))}


def cited_rx(project):
    return re.compile(r"(?<![\w-])(WHY|G|" + re.escape(project.finding) + r")-([1-9]\d*)\b(?!-?\d)")


NEXT = re.compile(r"\bnext (?:free )?(?:id|number)(?: is|:|,)?[\s*`_:]*$", re.I)


def cited(project):
    """One line for every cited `WHY-n`, `G-n` or `F-n` that its document does not define. A kind of id whose document does
    not exist is not looked up. A document that numbers something of its own in the same way (a firm's report) is named in
    .forkproof/config.json, `otherIds`; the firms' lists and the folders of the AI tools are never read."""
    HOMES, CITED = homes(project), cited_rx(project)
    known = {k: {int(n) for n in rx.findall(_read(os.path.join(project.root, home)))} for k, (home, rx) in HOMES.items()
             if os.path.isfile(os.path.join(project.root, home))}
    fk = project.finding                 # a finding closed in the security document's own table is defined there too
    if fk in known:
        known[fk] |= {int(n) for n in HOMES[fk][1].findall(_read(os.path.join(project.root, project.doc("security"))))}
    cfg = project.config
    others = tuple(str(p).rstrip("/") for p in cfg.get("otherIds") or []) if isinstance(cfg.get("otherIds"), list) else ()
    sweep, never = project.doc("sweep"), ("audit/external/", project.doc("firms").rstrip("/") + "/", ".")
    apart = lambda rel: rel.startswith(never) and rel != sweep or rel == "AGENT-SYNC.md" or any(rel == o or rel.startswith(o + "/") for o in others)
    out = []

    def look(rel, text, at=1):
        for m in CITED.finditer(text):
            kind, n = m.group(1), int(m.group(2))
            if "not answered yet" in text[text.rfind("\n", 0, m.start()) + 1:].split("\n", 1)[0]:
                continue                                        # a template that names the first id to write
            if NEXT.search(text[text.rfind("\n", 0, m.start()) + 1:m.start()]):
                continue                                        # "The next id is F-12": the number the next entry gets, no entry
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


# a test cited by its whole name. The proof of an open finding (`test_POC_...`) stands outside the test tree
TEST_NAME = re.compile(r"^(?!test_POC_)(?:test|testFuzz|testFork|invariant|statefulFuzz)(?:_|[A-Z])\w+$")


def run(index, project):
    fns = index["functions"]
    shorts = {f["short"] for f in fns.values()}
    bare = {f["name"] for f in fns.values()}
    contracts = set(index["contracts"])
    # every other thing the code declares: a constant, a state variable, a struct and its fields, an event, an error, an
    # enum, a modifier. A document that names one names code that exists.
    declared = {d.get("name") for d in index.get("decls", {}).values()} | {c.get("short") or c.get("name") for c in index["contracts"].values()}
    tests = index.get("tests", []) + scripted.names(index)
    test_ids = firmlists.known_tests(tests)      # ids, names, the further ids a name carries, an id without its letter
    have_tests = bool(index.get("tests")) or any(t["id"] for t in tests)
    out_of_step = []
    F = re.escape(project.finding)
    WHY_DOC, SEC_DOC, FIND_DOC, FORK_DOC = project.doc("why"), project.doc("security"), project.doc("findings"), project.doc("forkExposure")

    def check_fn(doc, name):
        n = name.split("(")[0].strip()
        if not re.match(r"^[A-Za-z_][\w.]*$", n) or n in contracts:
            return                                                  # a path, a sentence, a contract
        last = n.split(".")[-1]
        if n in shorts or last in bare or last in declared or n.split(".")[0] in declared:
            return
        if "." in n and os.path.exists(os.path.join(project.root, n)):
            return                                                  # a file of the project, named by its path
        if n[:1].isupper() and (n + ".sol") in files:
            return                                                  # a file of the code, named without its ending
        out_of_step.append(f"{doc}: `{name}` is no function and no declaration of the code")

    files = {os.path.basename(f) for f in (index.get("files") or {})}

    def check_test(doc, name):
        if have_tests and re.match(r"^[A-Z][A-Za-z0-9]{0,7}?\d+[a-z]?$", name) and name not in test_ids:
            out_of_step.append(f"{doc}: `{name}` is no test of the test tree")
        elif have_tests and TEST_NAME.match(name) and name not in test_ids:
            out_of_step.append(f"{doc}: `{name}` is no test of the test tree")

    def text_of(rel):
        return _read(os.path.join(project.root, rel))

    # WHY.md
    why = []
    wtext = text_of(WHY_DOC)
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
    ftext = text_of(FIND_DOC)
    open_f, closed_f, accepted_f, unread_f, said_f = [], [], [], [], ""
    STATES = r"OPEN|FIXED|ACCEPTED(?: BY DESIGN)?|BY DESIGN|NOT REPRODUCIBLE|OUTSIDE SCOPE|OUT OF SCOPE|CLOSED"
    for sec in _sections(ftext, 2):
        if sec["title"].lower().startswith("open"):
            # the sentence that says that nothing is open: without it, and with no entry, the ledger is empty and says nothing
            said_f = said_f or next((x.strip() for x in sec["lines"] if re.search(r"[A-Za-z]{2}", x)), "")
            for sub in _sections("\n".join(sec["lines"]), 3):
                # `F-3. What goes wrong`, or with the state last: `F-3 — WHAT GOES WRONG — OPEN`
                m = re.match(r"`?(" + F + r"-\d+)`?\s*(?:\.|:|—|–|-)\s*(.*)", sub["title"])
                if not m or INVENTED.search(sub["title"]):
                    if not m and not INVENTED.search(sub["title"]):
                        unread_f.append({"title": sub["title"], "line": sec["line"] + sub["line"]})     # a heading with no id: a finding, or not?
                    continue
                title = m.group(2).strip()
                st = re.search(r"\s(?:—|–|-)\s(" + STATES + r")\s*$", title)
                if st:
                    title = title[:st.start()].strip()
                    if st.group(1) != "OPEN" and not re.match(TAKEN, st.group(1)):
                        continue                                    # an entry kept under "Open" after it was closed
                body = "\n".join(sub["lines"])

                def field(label, body=body):
                    # a field is a bullet (`- **Severity:** low`) or a paragraph (`**Severity.** Low, ...`)
                    hit = re.search(r"\*\*" + re.escape(label) + r"[.:]?\*\*:?[ \t]*(.*?)(?=\n- \*\*|\n\s*\n\*\*[A-Z]|\Z)", body, re.S)
                    return _flat(hit.group(1)) if hit else ""
                sev = field("Severity")
                e = {"id": m.group(1), "title": title, "line": sec["line"] + sub["line"], "severity": sev,
                     "sev": (re.match(r"[A-Za-z]+", sev) or [""])[0].lower() if sev else "",
                     "state": field("State") or field("Status"), "happens": field("What happens") or field("What this entry is"),
                     "shape": field("Shape"), "witness": field("Witness"), "body": body.strip()}
                # one whose heading or state says, in the ledger's own capital letters, that the builder accepted it is not open, and
                # it is not gone either. "Accepted as a real bug" in small letters is no such state: that one stays open
                if re.match(TAKEN, e["state"], re.S) or (st and re.match(TAKEN, st.group(1)) and not re.match(r"\W*OPEN\b", e["state"])):
                    accepted_f.append(e)
                    closed_f.append({"id": e["id"], "state": "ACCEPTED", "holds": title})
                else:
                    open_f.append(e)
        if sec["title"].lower().startswith("closed"):
            for c in _table(sec["lines"]):
                if len(c) >= 3 and re.match(F + r"-\d+", c[0]):
                    closed_f.append({"id": c[0], "state": c[1], "holds": c[2]})
    accepted_f += [x for x in _accepted(ftext, F) if x["id"] not in {y["id"] for y in accepted_f + open_f}]

    # SECURITY.md
    stext = text_of(SEC_DOC)
    guarantees, invariants, limits, actors, scope, listed, campaigns = [], [], [], [], [], None, []
    bare_listed = set()
    for sec in _sections(stext, 2):
        t = sec["title"].lower()
        rows = [c for c in _table(sec["lines"]) if not INVENTED.search(" ".join(c))]
        if "scope" in t:
            scope = [{"item": c[0], "value": c[1]} for c in rows if len(c) >= 2]
        elif "actors" in t:
            actors = [{"actor": c[0], "can": c[1], "cannot": c[2]} for c in rows if len(c) >= 3]
        elif "entry points" in t:
            # one row for one entry point (`Vault.deposit` in the first cell), or one row for a group of them, their names
            # in any cell. A name written without its contract (`deposit`) lists every entry point of that name.
            first = {n.split("(")[0].strip() for c in rows for n in _names(c[0])}
            grouped = not any("." in n for n in first) and any(len(_names(x)) > 1 for c in rows for x in c[1:2])
            cells = [x for c in rows for x in (c if grouped else c[:1])]
            listed = set()
            for x in cells:
                for n in _names(x):
                    n = n.split("(")[0].strip()
                    if not re.match(r"^[A-Za-z_][\w.]*$", n):
                        continue
                    if "." in n:
                        listed.add(n)
                    elif n in bare:
                        bare_listed.add(n)
                    elif not grouped:
                        listed.add(n)
            for n in sorted(listed):
                check_fn(f"{SEC_DOC}, section 3", n)
        elif "guarantees" in t:
            for c in rows:
                # `G-1`, or an id of the project's own family (`LG3`, `I-13`)
                gid = re.match(r"`?(G-\d+|[A-Z][A-Za-z]{0,7}-?\d+[a-z]?)`?\s*$", c[0]) if c else None
                if len(c) >= 3 and gid:
                    g = {"id": gid.group(1), "promise": c[1], "held": c[2], "tests": _names(c[2]),
                         "red": bool(re.search(r"\bred\b|" + F + r"-\d+", c[2]))}
                    if gid.group(1).startswith("G-"):
                        for n in g["tests"]:
                            check_test(g["id"], n)
                    guarantees.append(g)
        elif "invariants" in t:
            for c in rows:
                if len(c) >= 3:
                    invariants.append({"id": c[0].strip("` ").split(" ")[0].strip("`"), "text": c[1], "campaign": c[2], "walk": c[3] if len(c) > 3 else ""})
        elif "campaign" in t:
            # the stateful campaigns, when the document lists them by campaign: its name, its walk, its runs
            for c in rows:
                if len(c) >= 2:
                    campaigns.append({"campaign": c[0].strip("` "), "walk": c[1], "runs": c[2] if len(c) > 2 else ""})
        elif "limitation" in t or "trust" in t:
            for b, _ in _bullets(sec["lines"]):
                if INVENTED.search(b):
                    continue
                m = re.match(r"\*\*(.+?)\*\*\s*(.*)", b, re.S)
                limits.append({"title": (m.group(1) if m else b[:60]).strip(" ."), "text": _flat(m.group(2) if m else b)})

    # FORK-EXPOSURE.md
    etext = text_of(FORK_DOC)
    points, rule_rows, tolerated = [], [], []
    for sec in _sections(etext, 2):
        t = sec["title"]
        if re.match(r"2\.", t):
            for c in _table(sec["lines"]):
                m = re.match(r"(\d+)\.\s*(.*)", c[0]) if c else None
                if m and len(c) >= 2:                               # the third column, the test that pins it, may be said in the second
                    rule_rows.append({"n": int(m.group(1)), "title": m.group(2), "stands": c[1], "test": c[2] if len(c) > 2 else "",
                                      "answered": not re.search(r"not answered yet", c[1], re.I) and not re.match(r"EXAMPLE", c[1])})
        elif re.match(r"3\.", t):
            for c in _tables(sec["lines"]):                         # one table, or one under each sub-heading
                if len(c) >= 2 and not INVENTED.search(" ".join(c)):
                    tolerated.append({"cells": c})
        elif re.match(r"[45][a-z]?\.", t):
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
                "check": sum(1 for p in points if p["state"] == "check"),     # a point with no state is neither: the fork page names it
                "rulesAnswered": sum(1 for r in rule_rows if r["answered"])}

    out_of_step += cited(project)

    # every document, with its first paragraph
    docs = []
    wanted = expected(project) + [(p, w) for p, w in optional(project) if os.path.isfile(os.path.join(project.root, p))]
    SWEEP_DOC = project.doc("sweep")
    standard = {p for p, _ in wanted}
    for rel in _markdown(project):
        text = text_of(rel)
        title, purpose = _head(text)
        docs.append({"path": rel, "title": title or os.path.basename(rel), "purpose": purpose, "lines": text.count("\n") + 1,
                     "group": "audit" if rel in standard else (os.path.dirname(rel) or "."),
                     "placeholders": 0 if rel not in standard else firmlists.unanswered(text) if rel == SWEEP_DOC else len(PLACEHOLDER.findall(EXPLAINS.sub("", text)))})
    # a document of the standard that git ignores (a ledger kept private) is not in the list above, and still exists
    for rel in sorted(standard - {d["path"] for d in docs}):
        text = text_of(rel)
        if text:
            title, purpose = _head(text)
            docs.append({"path": rel, "title": title or os.path.basename(rel), "purpose": purpose, "lines": text.count("\n") + 1, "group": "audit",
                         "private": True, "placeholders": len(PLACEHOLDER.findall(EXPLAINS.sub("", text)))})
    # entry points that change state and that section 3 of SECURITY.md does not name (nothing to say without that section)
    unlisted = [] if listed is None else sorted(s for s in {fns[str(i)]["short"] for i in index["entryPoints"] if fns[str(i)]["where"] == "src"
                                                            and fns[str(i)]["contractKind"] == "contract" and fns[str(i)].get("mutating")} - listed
                                                if s.split(".")[-1] not in bare_listed)
    present = {d["path"] for d in docs} | {p for p, _ in wanted if os.path.isfile(os.path.join(project.root, p))}
    return {
        "why": why, "findings": {"open": open_f, "closed": closed_f, "accepted": accepted_f, "unread": unread_f, "said": _flat(said_f)[:300]}, "guarantees": guarantees, "invariants": invariants,
        "limits": limits, "actors": actors, "scope": scope, "exposure": exposure, "docs": docs, "campaigns": campaigns,
        "names": {"security": SEC_DOC, "why": WHY_DOC, "findings": FIND_DOC, "forkExposure": FORK_DOC, "finding": project.finding},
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
