"""The guided tour: a path through the code that a person of the project wrote, one step at a time.

  <project>/.forkproof/tour.md     the tour. Absent, the page shows a starter made from the entry points, says that it was
                                   made by the app, and gives it as a text to copy into that file

The file is plain Markdown:

  # Any title
  What this tour is for, in one or two paragraphs.

  ## 1. The title of the step
  id: a-short-name
  contract: Vault
  read: Vault.deposit, Vault._pull, Vault.previewDeposit(uint256)

  The text of the step: what happens here and in which order.

  Things to check:
  - one question a reader can answer from the code

`id`, `contract` and `read` are optional and stand right under the heading. `read` lists functions in the order to read
them; a name without its types means every function of that name. A name that the code no longer has is reported:
`missing(index, project)` gives one line for each.
"""
import os
import re

FILE = os.path.join(".forkproof", "tour.md")
FIELD = re.compile(r"^(id|contract|read):\s*(.*)$", re.I)
FENCE = re.compile(r"^\s*(```|~~~)")
MOST_READ = 12          # a generated step names at most this many functions
MOST_STEPS = 40         # above this many entry points, the generated tour has one step for a contract


def path(project):
    return os.path.join(project.root, FILE)


def stamp(project):
    try:
        return os.path.getmtime(path(project))
    except OSError:
        return 0.0


def _read(project):
    try:
        with open(path(project), encoding="utf-8") as fh:
            return fh.read()
    except (OSError, UnicodeDecodeError):
        return ""


def _split(text):
    """The names of a `read:` line: split at the commas that stand outside a pair of brackets."""
    out, cur, depth = [], "", 0
    for ch in text:
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth <= 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    return [x.strip().strip("`") for x in out + [cur] if x.strip().strip("`")]


def parse(text):
    """{title, intro, steps: [{n, title, id, contract, read, text, line}]} of a tour file."""
    title, intro, steps, cur, fence = "", [], [], None, False
    for i, line in enumerate(text.split("\n")):
        if FENCE.match(line):
            fence = not fence
        if not fence and line.startswith("## "):
            m = re.match(r"(?:(\d+)[.)]\s*)?(.*)", line[3:].strip())
            cur = {"n": len(steps) + 1, "title": m.group(2).strip() or f"Step {len(steps) + 1}", "id": "", "contract": "", "read": [], "body": [], "line": i + 1, "head": True}
            steps.append(cur)
            continue
        if cur is None:
            if not title and not intro and line.startswith("# "):
                title = line[2:].strip()
            else:
                intro.append(line)
            continue
        if cur["head"]:
            m = FIELD.match(line)
            if m:
                key, value = m.group(1).lower(), m.group(2).strip()
                cur[key] = cur["read"] + _split(value) if key == "read" else value.strip("`")
                continue
            if line.strip():
                cur["head"] = False
        cur["body"].append(line)
    for s in steps:
        s["text"] = "\n".join(s.pop("body")).strip()
        s.pop("head")
        s["id"] = s["id"] or re.sub(r"[^a-z0-9]+", "-", s["title"].lower()).strip("-")[:60] or f"step-{s['n']}"
    return {"title": title, "intro": "\n".join(intro).strip(), "steps": steps}


def _finder(index):
    """name -> the ids of the functions it stands for: `Contract.name(types)` first, then `Contract.name`."""
    keys, shorts = {}, {}
    for f in index["functions"].values():
        if f["where"] == "src":
            keys.setdefault(f["key"], []).append(f)
            shorts.setdefault(f["short"], []).append(f)
    order = lambda fs: [f["id"] for f in sorted(fs, key=lambda f: (f["contractKind"] == "interface", f["file"], f["line"]))]

    def find(ref):
        name = re.sub(r"\s+", "", ref)
        return order(keys.get(name) or shorts.get(name) or ([] if name.endswith(")") else shorts.get(name.split("(")[0]) or []))
    return find


def _resolved(tour, index):
    find, names, missing = _finder(index), {c["name"] for c in index["contracts"].values()} | {c["short"] for c in index["contracts"].values()}, []
    for s in tour["steps"]:
        got = [{"ref": r, "fns": find(r)} for r in s["read"]]
        s["read"] = got
        missing += [f"{s['title']}: {r['ref']}" for r in got if not r["fns"]]
        if s["contract"] and s["contract"] not in names:
            missing.append(f"{s['title']}: contract {s['contract']}")
    return missing


def _sentence(text):
    text = " ".join((text or "").split())
    m = re.match(r"(.+?[.!?])(?:\s|$)", text)
    return m.group(1) if m else text


def _reached(index, f):
    """The functions of the contracts that `f` runs, in the order its code calls them, itself first."""
    fns, out, seen = index["functions"], [], set()

    def walk(x):
        if x["id"] in seen or len(out) >= MOST_READ:
            return
        seen.add(x["id"])
        out.append(x)
        for c in sorted(x["calls"], key=lambda c: c.get("line") or 0):
            y = fns.get(str(c["to"]))
            if y and y["where"] == "src" and y["contractKind"] != "interface":
                walk(y)
    walk(f)
    return out


def _questions(f):
    """What a reader checks in an entry point, from what the compiler says of it."""
    out = []
    guard = f.get("guard") or {}
    if f.get("mutating"):
        out.append(f"Who may call it: {'anyone. Is that meant?' if guard.get('open') else 'only ' + str(guard.get('by') or 'some callers') + '. Is every other caller refused before anything is written?'}")
    if f["writes"]:
        out.append("It writes " + ", ".join(f"`{w}`" for w in dict.fromkeys(w["field"] for w in f["writes"])) + ". Is each of them right when the call ends, and when it is made twice?")
    if any(c["kind"] not in ("internal", "modifier") for c in f["calls"]) or f.get("lowlevel"):
        out.append("It calls another contract. What is already written when that contract's code runs?")
    if f["params"]:
        out.append("What does it do with a zero, with the largest value, and with the contract's own address?")
    return out


def starter(index, project):
    """The text of a tour made from the entry points, for a project that has none."""
    fns = index["functions"]
    doors = [fns[str(i)] for i in index["entryPoints"] if str(i) in fns]
    doors = [f for f in doors if f["where"] == "src" and f["contractKind"] != "interface" and f.get("mutating") and f["name"]]
    by = {}
    for f in doors:
        by.setdefault(f["contract"], []).append(f)
    lines = [f"# {project.name}: a guided tour", "",
             "One step for each entry point that changes state, in the order the files declare them. Change the order to the one a "
             "reader needs, and replace each text by what you know and the code does not say.", ""]
    n = 0
    for name, group in by.items():
        c = next((c for c in index["contracts"].values() if c["short"] == name and c["where"] == "src"), None) or {}
        about = _sentence((c.get("natspec") or {}).get("notice"))
        steps = [[f] for f in group] if len(doors) <= MOST_STEPS else [group]
        for fs in steps:
            n += 1
            f, many = fs[0], len(fs) > 1
            read = [x for f_ in fs for x in ([f_] if many else _reached(index, f_))]
            lines += [f"## {n}. {name if many else f['short']}", f"id: {re.sub(r'[^a-z0-9]+', '-', (name if many else f['short']).lower()).strip('-')}", f"contract: {name}",
                      "read: " + ", ".join(dict.fromkeys(x["key"] for x in read)), ""]
            say = about if many else _sentence((f.get("natspec") or {}).get("notice"))
            lines += [say or f"`{name if many else f['short']}` has no comment that says what it does.", ""]
            asks = ["Which of these functions anyone may call, and what stops the others?"] if many else _questions(f)
            if asks:
                lines += ["Things to check:", *("- " + a for a in asks), ""]
    return "\n".join(lines).rstrip() + "\n" if n else ""


def run(index, project):
    """The tour of the project, each name resolved to the functions it stands for."""
    text = _read(project)
    made = not text.strip()
    source = starter(index, project) if made else text
    tour = parse(source)
    lost = _resolved(tour, index)
    return {"exists": not made, "file": FILE.replace(os.sep, "/"), **tour, "missing": [] if made else lost, "source": source if made else ""}


def missing(index, project):
    """One line for every function or contract the project's tour names and the code does not have. Empty without a tour."""
    text = _read(project)
    return [f"{FILE.replace(os.sep, '/')}: {x}: the code has no such name" for x in _resolved(parse(text), index)] if text.strip() else []
