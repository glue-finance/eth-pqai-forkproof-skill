"""The Gas page: what every function of the project costs, from Glamsterdam's rules on.

Every figure is under Glamsterdam's rules or worked out from one that is. A ledger measured under the rules before it is
not shown: the page says that it is old and which command measures it again.

What is read, and nothing is estimated:
  <project>/audit/gas/ledger.txt              the gas tests' own lines, under Glamsterdam's rules
  <project>/audit/gas/ledger-<rules>.txt      the same tests under other rules, for a chain that has not adopted them
  the log the project names itself            a project that already keeps the log of its gas tests in another file, with
                                              another word in front of each line, says so in .forkproof/config.json
                                              (`gasLedger`, see own()); it is then read in place of audit/gas/ledger.txt
  <project>/audit/GAS-COSTS.md                only when there is no such file: its tables whose columns are regular gas,
                                              state gas, refund and paid. The page says that it read them there
  <project>/audit/gas/functions.json          every call the whole test suite makes, by function (gas_table.py --functions)
  <project>/audit/gas/measured.json           when each of them was measured, and on which code
  <project>/.forkproof/gas.json               ready-made mixes of actions the project wrote ("a first day": three deposits and
                                              a withdrawal), each naming rows of the ledger, and the prices the page opens with
  <skill>/app/knowledge/gas.json              three calls everybody knows, measured on mainnet's own contracts, and what is
                                              known to move a price after Glamsterdam

A row of the ledger belongs to the entry point its text begins with ("deposit, new holder"), with or without the
contract's name before it. A function without a row shows what the tests' own calls cost, when that was measured, and
says so. A function nobody measured says "not measured": no figure is made up for it.
"""
import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
KNOW = os.path.join(os.path.dirname(HERE), "knowledge", "gas.json")
FOLDER = os.path.join("audit", "gas")
MIXES = os.path.join(".forkproof", "gas.json")
TABLE = os.path.join("audit", "GAS-COSTS.md")
LINE = re.compile(r"GAS\|([^|\n]+)\|([^|\n]*)\|(\d+)\|(\d+)\|(\d+)\|(\d+)(?:\|(\d+)\|(\d+)\|(\d+)\|(\d+))?")
SLOT = re.compile(r"^\s*\+ (\S+) (0x[0-9a-fA-F]{1,64})\s*$")      # a storage slot the call of the line above created, and where
FIT = re.compile(r"GASCAP\|([^|\n]+)\|([^|\n]*)\|(\d+)\|(\d+)")
CAP = 1 << 24                       # EIP-7825: the most regular gas one transaction may use
RULES = "amsterdam"                 # the rules every figure of the page is for
OLDER = {"frontier", "homestead", "tangerine", "spuriousdragon", "byzantium", "constantinople", "petersburg", "istanbul", "berlin", "london",
         "paris", "shanghai", "cancun", "prague", "osaka", "bpo1", "bpo2", "bpo3", "bpo4", "bpo5"}
REFUSED = re.compile(r"\b(refused|refuses|reverts?|rejected)\b", re.I)
NUMBERS = ("regular", "state", "refund", "paid", "cold", "changed", "created", "cleared")     # what the page reads of a row
OPENS = re.compile(r"([A-Z][\w-]*\d\w*)\s+(.+)$")                # a cell that opens with the row's id: "G1 deposit, new holder"


def _read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def _json(path):
    try:
        got = json.loads(_read(path) or "{}")
        return got if isinstance(got, dict) else {}
    except ValueError:
        return {}


def own(project):
    """A project that already keeps the log of its gas tests in another file, with another word in front of each line, says
    so in .forkproof/config.json:

      {"gasLedger": {"file": "audit/gas/raw.txt", "line": "MEASURED",
                     "columns": ["regular", "state", "refund", "paid", "run", "cold", "changed", "created", "cleared"]}}

    A row of that file is `MEASURED|G1 deposit, new holder|50000|97920|0|147920|…`: the word, the row's id and its text (in
    one cell or in two), then one whole number for each column named, in that order. A column the page does not read is
    named too (`run` above) and skipped. Returns (the file from the project's root, the word, the columns), or None: a
    path that leaves the project, a word that is not capital letters, or columns without the four figures are not taken."""
    got = (getattr(project, "config", None) or {}).get("gasLedger")
    if not isinstance(got, dict):
        return None
    file, word, cols = got.get("file"), got.get("line", "GAS"), got.get("columns", list(NUMBERS[:4]))
    if not (isinstance(file, str) and file.strip() and isinstance(word, str) and re.fullmatch(r"[A-Z][A-Z0-9_]{0,15}", word)
            and isinstance(cols, list) and all(isinstance(c, str) for c in cols) and set(NUMBERS[:4]) <= set(cols)):
        return None
    rel = os.path.normpath(file.strip())
    return None if rel == ".." or rel.startswith((".." + os.sep, os.sep)) else (rel, word, cols)


def main_ledger(project):
    """(the text of the project's main ledger, the shape of its rows): the log it names itself, with its word and columns,
    else audit/gas/ledger.txt in the standard's own shape (None)."""
    mine = own(project)
    return (_read(os.path.join(project.root, mine[0])), mine[1:]) if mine else (_read(os.path.join(project.root, FOLDER, "ledger.txt")), None)


def files(project):
    """The gas records of a project, as paths from its root."""
    base, mine = os.path.join(project.root, FOLDER), own(project)
    return ([os.path.join(FOLDER, n) for n in sorted(os.listdir(base)) if re.match(r"(ledger[-\w]*\.txt|(functions|measured)\.json)$", n)] if os.path.isdir(base) else []) + ([mine[0]] if mine else [])


def stamp(project):
    t = 0.0
    for p in [KNOW, os.path.join(project.root, MIXES), os.path.join(project.root, TABLE), os.path.join(project.root, FOLDER)] + [os.path.join(project.root, f) for f in files(project)]:
        try:
            t = max(t, os.path.getmtime(p))
        except OSError:
            pass
    return t


def code_hash(project):
    """One hash of the contracts' code, comments and spacing left out: a figure is of the code it was measured on."""
    h = hashlib.sha256()
    base = os.path.join(project.root, project.src)
    for path in sorted(project.sources(project.src)):
        full = path if os.path.isabs(path) else os.path.join(project.root, path)
        text = re.sub(r"(\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*')|//[^\n]*|/\*.*?\*/", lambda m: m.group(1) or " ", _read(full), flags=re.S)
        h.update((os.path.relpath(full, base) + "\n" + " ".join(text.split()) + "\n").encode("utf-8"))
    return h.hexdigest()[:16]


def _row(line, shape):
    """The row one line of a ledger holds, or None: in the standard's shape, or in the project's own (own())."""
    if not shape:
        m = LINE.search(line)
        if not m:
            return None
        n = [int(x) for x in m.groups()[2:] if x is not None]
        row = {"id": m.group(1).strip(), "what": m.group(2).strip(), "regular": n[0], "state": n[1], "refund": n[2], "paid": n[3]}
        if len(n) == 8:                     # why it is dear: accounts met cold, slots changed, created and cleared
            row.update(zip(NUMBERS[4:], n[4:]))
        return row
    word, cols = shape
    m = re.search(r"(?<![A-Za-z0-9_])" + re.escape(word) + r"\|(.+)$", line)
    cells = [c.strip() for c in m.group(1).split("|")] if m else []
    names, numbers = cells[:-len(cols)], cells[-len(cols):]
    if not names or not names[0] or len(numbers) < len(cols) or not all(re.fullmatch(r"\d+", x) for x in numbers):
        return None
    opens = OPENS.match(names[0]) if len(names) == 1 else None
    both = names if len(names) == 2 else list(opens.groups()) if opens else ["", "|".join(names)]
    return {"id": both[0], "what": both[1], **{k: int(v) for k, v in zip(cols, numbers) if k in NUMBERS}}


def ledger(text, shape=None):
    """The rows of a ledger, the last line of each row, with the storage slots its call created when the gas test printed
    them under it (`+ vault 0x..`). `shape` is the word and the columns of a log the project named itself (own())."""
    seen, row = {}, None
    for line in text.split("\n"):
        got = _row(line, shape)
        if not got:
            at = SLOT.match(line)
            if at and row is not None:
                row.setdefault("slots", []).append([at.group(1), at.group(2)])
            elif line.strip():
                row = None
            continue
        row = got
        seen[(row["id"], row["what"])] = row
    return list(seen.values())


def table(text):
    """The rows of every table of a document that has the four columns of a gas ledger: regular gas, state gas, refund and
    paid, in any order. The cells before them name the row: an id and a text, or one cell that opens with the id."""
    seen, cols = {}, None
    for line in text.split("\n") + [""]:
        if not line.lstrip().startswith("|"):
            cols = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cols is None:
            at = lambda word: next((i for i, c in enumerate(cells) if c.lower().startswith(word)), None)
            cols = {k: at(w) for k, w in (("regular", "regular"), ("state", "state"), ("refund", "refund"), ("paid", "paid"),
                                          ("cold", "cold acc"), ("changed", "slots chan"), ("created", "slots crea"), ("cleared", "slots clea"))}
            cols = {k: i for k, i in cols.items() if i is not None}
            if not {"regular", "state", "refund", "paid"} <= set(cols) or not min(cols.values()):
                cols = {}
            continue
        numbers = {k: re.match(r"\d[\d,]*", cells[i]) for k, i in cols.items() if i < len(cells)}
        if not cols or len(numbers) < len(cols) or not all(numbers.values()):
            continue
        names = [c for c in cells[:min(cols.values())] if c]
        both = names if len(names) > 1 else list(re.match(r"([A-Z][\w-]*\d\w*)\s+(.+)$", names[0]).groups()) if names and re.match(r"[A-Z][\w-]*\d\w*\s+\S", names[0]) else [""] + names
        if len(both) >= 2 and both[1]:
            row = {"id": both[0].strip("`"), "what": " ".join(both[1:]), **{k: int(m.group(0).replace(",", "")) for k, m in numbers.items()}}
            seen[(row["id"], row["what"])] = row
    return list(seen.values())


def mixes(project, rows):
    """The ready-made mixes of <project>/.forkproof/gas.json, each part resolved to a row of the ledger:

      {"about": "...", "defaults": {"gasPriceGwei": 1, "ethUsd": 3000},
       "scenarios": [{"name": "A first day", "why": "...", "items": [["VG6 deposit, new holder", 3], ["VG9 withdraw, a part", 1]]}]}

    A part names a row by its id and its text as the page prints them, by its text alone, or by an id that has one row."""
    got = _json(os.path.join(project.root, MIXES))
    where, both, text, ids = MIXES.replace(os.sep, "/"), {}, {}, {}
    for r in rows:
        both[f"{r['id']} {r['what']}"] = r
        text.setdefault(r["what"], []).append(r)
        ids.setdefault(r["id"], []).append(r)
    out, lost, dflt = [], [], got.get("defaults") if isinstance(got.get("defaults"), dict) else {}
    for s in got.get("scenarios") if isinstance(got.get("scenarios"), list) else []:
        if not isinstance(s, dict) or not s.get("name"):
            continue
        items = []
        for part in s.get("items") or []:
            name, times = (part[0], part[1]) if isinstance(part, list) and len(part) == 2 else (part, 1)
            name = " ".join(str(name).split())
            row = both.get(name) or next((x[0] for x in (text.get(name, []), ids.get(name, [])) if len(x) == 1), None)
            if row:
                items.append([row["id"], row["what"], times if isinstance(times, int) and 0 < times < 1_000_000 else 1])
            else:
                lost.append(f"{where}: {s['name']}: {name}: the ledger has no such row")
        out.append({"name": str(s["name"]), "why": str(s.get("why") or ""), "items": items})
    number = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 else None
    return {"exists": bool(got), "file": where, "about": str(got.get("about") or ""), "scenarios": out, "missing": lost,
            "gasPriceGwei": number(dflt.get("gasPriceGwei")), "ethUsd": number(dflt.get("ethUsd"))}


def missing(project):
    """One line for every row a ready-made mix names and the project's ledger does not have. Empty without such a file, and
    without a ledger under Glamsterdam's rules: there is nothing to compare with yet."""
    rows = shown(project)[0].get(RULES)
    return mixes(project, rows)["missing"] if rows else []


def rules_of(project, rows):
    """The rules the main ledger was measured under: what gas_table.py wrote down, else what the figures show (only
    Glamsterdam's rules have state gas)."""
    noted = [k for k, v in (_json(os.path.join(project.root, FOLDER, "measured.json")).get("ledger") or {}).items() if isinstance(v, dict) and not v.get("other")]
    return noted[0] if len(noted) == 1 else RULES if any(r["state"] for r in rows) else "older"


def measured_under(project):
    """The rules of the project's main ledger, or "" when it has none. An answer in OLDER, or "older", is a ledger to
    measure again."""
    rows = ledger(*main_ledger(project))
    if not rows:
        return ""
    under = rules_of(project, rows)
    return RULES if under in OLDER | {"older"} and os.path.exists(os.path.join(project.root, FOLDER, f"ledger-{RULES}.txt")) else under


def belongs(what, f):
    """Is this row of the ledger about this function?"""
    m = re.match(r"(?:(\w+)\.)?" + re.escape(f["name"]) + r"(?![\w.])", what.strip("`"))
    return bool(m) and (not m.group(1) or m.group(1) == f["contract"])


def usual(rows):
    """The row that stands for a function: the middle one of the calls that landed, the dearer of two."""
    landed = sorted((r for r in rows if not REFUSED.search(r["what"])), key=lambda r: r["paid"]) or sorted(rows, key=lambda r: r["paid"])
    return landed[len(landed) // 2] if landed else None


def middle(values):
    v = sorted(values)
    return None if not v else v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2


def shown(project):
    """({rules: rows} of the ledger the page shows, the rows of the project's main ledger). Without any ledger the rows
    come from the tables of audit/GAS-COSTS.md, and the project's main ledger is empty."""
    base = os.path.join(project.root, FOLDER)
    main, sets = ledger(*main_ledger(project)), {}
    named = ledger(_read(os.path.join(base, f"ledger-{RULES}.txt")))
    if main and rules_of(project, main) not in OLDER | {"older"}:       # Glamsterdam's, or a later fork's the engine already runs
        sets[RULES] = main
    elif named:
        sets[RULES] = named
    elif not main:                                                      # no ledger at all: the document may hold one
        rows = table(_read(os.path.join(project.root, TABLE)))
        if any(r["state"] for r in rows):                               # only Glamsterdam's rules have state gas
            sets[RULES] = rows
    return sets, main


def run(index, project, roadmap=None, checks=None):
    know = json.loads(_read(KNOW))
    base = os.path.join(project.root, FOLDER)
    sets, main = shown(project)
    old_rules = bool(main) and not sets                         # there is a ledger, and it is of the rules before Glamsterdam
    report, stamps, now = {k: v for k, v in _json(os.path.join(base, "functions.json")).get("rules", {}).items() if k == RULES}, _json(os.path.join(base, "measured.json")), code_hash(project)
    feats = (roadmap or {}).get("features", {})
    marks = {m["key"]: {k: m[k] for k in ("id", "name", "one", "what")} | {r["key"]: {"regular": m[r["key"]][0], "state": m[r["key"]][1], "refund": m[r["key"]][2], "paid": m[r["key"]][0] + m[r["key"]][1] - m[r["key"]][2]} for r in know["rules"]}
             for m in ({**m, "key": m["id"]} for m in know["landmarks"]["list"])}
    check = sum(m.get("add", 0) for m in know["moves"] if m["fork"] == "Hegota")
    for m in know["landmarks"]["list"]:                         # a sale checks the seller's signature, as a function here may
        got = marks[m["id"]]
        got["hegota"] = {"paid": got[RULES]["paid"] + check * m.get("signatures", 0)}
        got["noRefund"] = {"paid": got[RULES]["paid"] + got[RULES]["refund"]}

    fits = [{"id": m.group(1).strip(), "what": m.group(2).strip(), "most": int(m.group(3)), "regular": int(m.group(4))} for m in FIT.finditer(main_ledger(project)[0] or _read(os.path.join(base, f"ledger-{RULES}.txt")))]

    out, taken = [], set()
    for fid in index["entryPoints"]:
        f = index["functions"].get(str(fid))
        if not f or f["where"] != "src" or not f["name"]:
            continue
        x = {"id": f["id"], "name": f["name"], "short": f["short"], "mutating": bool(f["mutating"]), "open": bool(f["guard"]["open"]), "rows": {}, "calls": {}, "now": {}}
        for rules, rows in sets.items():
            x["rows"][rules] = [r for r in rows if belongs(r["what"], f)]
            taken.update((r["id"], r["what"]) for r in x["rows"][rules])
        for rules, rep in report.items():
            got = (rep.get("functions") or {}).get(f["key"]) or (rep.get("functions") or {}).get(f"{f['contract']}|{f['selector']}")
            if got:
                x["calls"][rules] = dict(zip(("calls", "min", "median", "max"), got))
        for rules in {**sets, **report}:
            one = usual(x["rows"].get(rules, []))               # one situation stands for the function in every column
            if one:
                x["now"][rules] = {**one, "from": "ledger"}
            elif rules in x["calls"]:
                x["now"][rules] = {"what": "the middle one of the tests' calls", "paid": x["calls"][rules]["median"], "from": "tests"}
        fe = feats.get(str(f["id"]), feats.get(f["id"], {}))
        paid_back = any(r["refund"] for rows in x["rows"].values() for r in rows)               # a measured refund says it, whatever the scan saw
        x["moves"] = [i for i, m in enumerate(know["moves"]) if set(m["features"]) & set(fe) or (m.get("refund") and paid_back)]
        base_ = x["now"].get(RULES)
        if base_ and x["mutating"]:
            add = sum(m.get("add", 0) for i, m in enumerate(know["moves"]) if i in x["moves"] and m["fork"] == "Hegota")
            x["hegota"] = {"paid": base_["paid"] + add, "add": add}
            if base_["from"] == "ledger":
                x["noRefund"] = {"paid": base_["paid"] + base_["refund"], "add": base_["refund"]}
        out.append(x)

    others = {rules: [r for r in rows if (r["id"], r["what"]) not in taken] for rules, rows in sets.items()}
    when = {}
    for rules in {**sets, **report}:
        s = (stamps.get("ledger") or {}).get(rules) or {}
        t = (report.get(rules) or {}).get("measured") or {}
        when[rules] = {"ledger": s, "tests": t, "ledgerOld": bool(s.get("code")) and s["code"] != now, "testsOld": bool(t.get("code")) and t["code"] != now}

    doors = [x for x in out if x["mutating"]]
    quality = None
    everyday = [x for x in doors if x["open"] and RULES in x["now"]] or [x for x in doors if RULES in x["now"]]
    if everyday:
        paid = middle([x["now"][RULES]["paid"] for x in everyday])
        share = 100 * paid / marks["swap"][RULES]["paid"]
        level = next(lv for lv in know["quality"]["levels"] if lv["to"] is None or share <= lv["to"])
        quality = {**level, "paid": round(paid), "share": round(share), "rules": RULES, "of": len(everyday), "about": know["quality"]["says"]}
    return {"landmarks": {**{k: v for k, v in know["landmarks"].items() if k != "list"}, "list": list(marks.values())}, "rules": know["rules"], "moves": know["moves"],
            "functions": out, "others": others, "when": when, "fits": fits, "code": now, "quality": quality, "sets": sorted(sets), "reports": sorted(report), "oldRules": old_rules,
            "readFrom": TABLE.replace(os.sep, "/") if sets and not main and not _read(os.path.join(base, f"ledger-{RULES}.txt")) else "", "mixes": mixes(project, sets.get(RULES, [])),
            "habits": habits(index, doors, sets, when, others, checks)}


def habits(index, doors, sets, when, others, checks):
    """The rules a gas suite keeps, each with what the project's own records show."""
    n = sum(1 for x in doors if any(x["rows"].values()))
    every = [r for rows in sets.values() for r in rows]
    over = sorted({r["what"] for r in every if r["regular"] > CAP})
    low = [r for rows in others.values() for r in rows if re.match(r"coin transfer\b", r["what"])]
    pairs = {}                                                  # "harvest, 2 holders" and "harvest, 52 holders": one shape at two lengths
    for rules, rows in sets.items():
        for r in rows:
            if re.search(r"\d", r["what"]):
                pairs.setdefault((rules, r["id"], re.sub(r"\d[\d,]*", "#", r["what"])), []).append(r)
    two = [v for v in pairs.values() if len({r["what"] for r in v}) > 1]
    loops = [f for f in index["functions"].values() if f["where"] == "src" and any(t["k"] == "loop" for t in f["facts"])]
    gas_marks = [h for h in (checks or {}).get("hits", []) if h["rule"].startswith("GAS-") and h["sev"] == "fail" and not ((h.get("answer") or {}).get("state") == "ok" and not h["answer"].get("stale"))]
    dated = [w for w in when.values() if w["ledger"].get("code")]
    out = []

    def add(what, ok, says):
        out.append({"what": what, "state": "good" if ok else "none" if ok is None else "warning", "says": says})
    add("Every entry point that changes state has a row of the ledger", bool(doors) and n == len(doors), f"{n} of {len(doors)}")
    add("Every figure is measured under Glamsterdam's rules", bool(sets), "Glamsterdam's" if sets else "no ledger under them yet: run gas_table.py")
    add("The figures are of the code as it is now", bool(dated) and not any(w["ledgerOld"] for w in when.values()) if sets else None, "the code changed since: run gas_table.py again" if any(w["ledgerOld"] for w in when.values()) else "same code" if dated else "not recorded: run gas_table.py")
    add("No measured call needs more than one transaction may use", not over if every else None, ("over 16,777,216: " + ", ".join(over[:3])) if over else f"the largest uses {max(r['regular'] for r in every):,} of 16,777,216" if every else "nothing measured")
    add("The meter has a control: a coin transfer reads 21,000", bool(low) and all(r["regular"] == 21000 for r in low), "21,000" if low and all(r["regular"] == 21000 for r in low) else "no such row in the ledger")
    add("What can grow is measured at two lengths", bool(two) if (loops or two) else None, "; ".join(dict.fromkeys(" and ".join(sorted({r["what"] for r in v})) for v in two)) if two else f"{len(loops)} function{'s' if len(loops) != 1 else ''} with a loop, none measured at two lengths" if loops else "no loop in the code")
    add("No gas number and no reading of gas in the contracts", not gas_marks, "none" if not gas_marks else f"{len(gas_marks)} place{'s' if len(gas_marks) != 1 else ''}: see the audit checks")
    return out
