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
  <project>/.forkproof/gas.json               what the project says about its rows (settings()): ready-made mixes of actions ("a
                                              first day": three deposits and a withdrawal), which row is a function's usual
                                              call, which rows measure a call that runs one of its callbacks, where it shows
                                              what this page did not find, and the prices the page opens with
  <skill>/app/knowledge/gas.json              three calls everybody knows, measured on mainnet's own contracts, and what is
                                              known to move a price after Glamsterdam

A row of the ledger belongs to the function its text begins with ("deposit, new holder"), with or without the contract's
name before it (placed()). When several contracts have that function, one that inherits it included, the row counts for
none of them until it names the contract. A function without a row shows what the tests' own calls cost, when that was
measured, and says so. A function nobody measured says so: no figure is made up for it.

A function with several rows has no single price: the page shows the least and the most, unless the project names the row
that is its usual call. What only runs inside a call somebody sends to another function or contract (a callback, a function
only another part of the app may call, a `receive` or a fallback whose own code writes nothing) owes no row of its own
(inside()): the page shows the call that runs it.
"""
import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
KNOW = os.path.join(os.path.dirname(HERE), "knowledge", "gas.json")
MIXES = os.path.join(".forkproof", "gas.json")
LINE = re.compile(r"GAS\|([^|\n]+)\|([^|\n]*)\|(\d+)\|(\d+)\|(\d+)\|(\d+)(?:\|(\d+)\|(\d+)\|(\d+)\|(\d+))?(?:\|(landed|refused)\b)?")
SLOT = re.compile(r"^\s*\+ (\S+) (0x[0-9a-fA-F]{1,64})\s*$")      # a storage slot the call of the line above created, and where
FIT = re.compile(r"GASCAP\|([^|\n]+)\|([^|\n]*)\|(\d+)\|(\d+)")
CAP = 1 << 24                       # EIP-7825: the most regular gas one transaction may use
RULES = "amsterdam"                 # the rules every figure of the page is for
OLDER = {"frontier", "homestead", "tangerine", "spuriousdragon", "byzantium", "constantinople", "petersburg", "istanbul", "berlin", "london",
         "paris", "shanghai", "cancun", "prague", "osaka", "bpo1", "bpo2", "bpo3", "bpo4", "bpo5"}
REFUSED = re.compile(r"\b(refus|revert|reject)\w*", re.I)       # a text that speaks of a refusal: whose, only the row can say
OUTCOMES = ("landed", "refused")
NUMBERS = ("regular", "state", "refund", "paid", "cold", "changed", "created", "cleared")     # what the page reads of a row
OPENS = re.compile(r"([A-Z][\w-]*\d\w*)\s+(.+)$")                # a cell that opens with the row's id: "G1 deposit, new holder"
NAMED = re.compile(r"(?:([\w$]+)\.)?([\w$]+)(\([^()]*\))?(?![\w$.])")   # what a row's text begins with: "deposit", "Vault.deposit", "deposit(uint256)"
READS = re.compile(r"(?:read|view)\s+(?=[\w$])")                 # "read balanceOf, a holder": the word before the name of a view
SLOT_STATE, ACCOUNT_STATE, STATE_STEP = 97920, 183600, 12240      # EIP-8037: a new slot, a new account; slots and accounts alone always add up to a multiple of the third
# numbers that stand alone in a row's text: not "ERC-20", not "0.05%", not "#3", not an amount of money
NUMBER = re.compile(r"(?<![\w.,#$-])(?:\d{1,3}(?:,\d{3})+|\d+|(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b)"
                    r"(?![\w%-]|\.\d|,\d|\s*(?:%|bps|pips|percent|wei|gwei|ether|eth|weth|usdc|usdt|usd|dai|dollars?)\b)", re.I)
WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}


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
    named too (`run` above) and skipped. A column named `outcome` holds a word instead of a number: `landed`, `refused`, or
    nothing. Returns (the file from the project's root, the word, the columns), or None: a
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
    return (_read(os.path.join(project.root, mine[0])), mine[1:]) if mine else (_read(os.path.join(project.root, project.doc("gasFolder"), "ledger.txt")), None)


def files(project):
    """The gas records of a project, as paths from its root."""
    folder, mine = project.doc("gasFolder"), own(project)
    base = os.path.join(project.root, folder)
    return ([os.path.join(folder, n) for n in sorted(os.listdir(base)) if re.match(r"(ledger[-\w]*\.txt|(functions|measured)\.json)$", n)] if os.path.isdir(base) else []) + ([mine[0]] if mine else [])


def stamp(project):
    t = 0.0
    for p in [KNOW, os.path.join(project.root, MIXES), os.path.join(project.root, project.doc("gasCosts")), os.path.join(project.root, project.doc("gasFolder"))] + [os.path.join(project.root, f) for f in files(project)]:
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
        n = [int(x) for x in m.groups()[2:10] if x is not None]
        row = {"id": m.group(1).strip(), "what": m.group(2).strip(), "regular": n[0], "state": n[1], "refund": n[2], "paid": n[3]}
        if len(n) == 8:                     # why it is dear: accounts met cold, slots changed, created and cleared
            row.update(zip(NUMBERS[4:], n[4:]))
        if m.group(11):
            row["outcome"] = m.group(11)
        return row
    word, cols = shape
    m = re.search(r"(?<![A-Za-z0-9_])" + re.escape(word) + r"\|(.+)$", line)
    cells = [c.strip() for c in m.group(1).split("|")] if m else []
    for use in [cols] + ([cols[:-1]] if cols and cols[-1] == "outcome" else []):       # the outcome is the one cell a row may leave out
        names, numbers = cells[:-len(use)], cells[-len(use):]
        if names and names[0] and len(numbers) == len(use) and all(re.fullmatch(r"\d+", x) if c != "outcome" else x in OUTCOMES + ("",) for c, x in zip(use, numbers)):
            cols = use
            break
    else:
        return None
    opens = OPENS.match(names[0]) if len(names) == 1 else None
    both = names if len(names) == 2 else list(opens.groups()) if opens else ["", "|".join(names)]
    return {"id": both[0], "what": both[1], **{k: int(v) for k, v in zip(cols, numbers) if k in NUMBERS}, **{k: v for k, v in zip(cols, numbers) if k == "outcome" and v}}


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
    seen, cols, said = {}, None, None
    for line in text.split("\n") + [""]:
        if not line.lstrip().startswith("|"):
            cols = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cols is None:
            at = lambda word: next((i for i, c in enumerate(cells) if c.lower().startswith(word)), None)
            cols = {k: at(w) for k, w in (("regular", "regular"), ("state", "state"), ("refund", "refund"), ("paid", "paid"),
                                          ("cold", "cold acc"), ("changed", "slots chan"), ("created", "slots crea"), ("cleared", "slots clea"))}
            cols, said = {k: i for k, i in cols.items() if i is not None}, at("outcome")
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
            if said is not None and said < len(cells) and cells[said] in OUTCOMES:
                row["outcome"] = cells[said]
            seen[(row["id"], row["what"])] = row
    return list(seen.values())


def _find(rows, name, many=False):
    """The rows a name of .forkproof/gas.json stands for: the row's id and its text as the page prints them, its text alone,
    or an id that has one row. With `many`, also every row of an id, and every row that begins with what stands before a `*`."""
    name = " ".join(str(name).split())
    if many and name.endswith("*"):
        head = name[:-1]
        begins = lambda text: text.startswith(head) and not (head[-1:].isdigit() and text[len(head):len(head) + 1].isdigit())     # `G9*` is no G90
        return [r for r in rows if head.strip() and (begins(r["what"]) or begins(f"{r['id']} {r['what']}"))]
    for text in (lambda r: f"{r['id']} {r['what']}".strip(), lambda r: r["what"], lambda r: r["id"]):
        got = [r for r in rows if name and text(r) == name]
        if len(got) == 1 or got and many:
            return got
    return []


def _none(rows, name):
    """Why a name stands for no one row."""
    name = " ".join(str(name).split())
    same = sum(1 for r in rows if name in (r["id"], r["what"]))
    return f"{name}: " + (f"{same} rows of the ledger have it, so write the row's id and its text" if same > 1 else "the ledger has no such row")


def mixes(project, rows):
    """The ready-made mixes of <project>/.forkproof/gas.json, each part resolved to a row of the ledger:

      {"about": "...", "defaults": {"gasPriceGwei": 1, "ethUsd": 3000},
       "scenarios": [{"name": "A first day", "why": "...", "items": [["VG6 deposit, new holder", 3], ["VG9 withdraw, a part", 1]]}]}

    A part names a row by its id and its text as the page prints them, by its text alone, or by an id that has one row."""
    got = _json(os.path.join(project.root, MIXES))
    where, out, lost, dflt = MIXES.replace(os.sep, "/"), [], [], got.get("defaults") if isinstance(got.get("defaults"), dict) else {}
    for s in got.get("scenarios") if isinstance(got.get("scenarios"), list) else []:
        if not isinstance(s, dict) or not s.get("name"):
            continue
        items, whole = [], True
        for part in s.get("items") or []:
            name, times = (part[0], part[1]) if isinstance(part, list) and len(part) == 2 else (part, 1)
            row = _find(rows, name)
            if row:
                items.append([row[0]["id"], row[0]["what"], times if isinstance(times, int) and 0 < times < 1_000_000 else 1])
            else:
                whole = False
                lost.append(f"{where}: {s['name']}: {_none(rows, name)}")
        out.append({"name": str(s["name"]), "why": str(s.get("why") or ""), "items": items, "whole": whole and bool(items)})
    number = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 else None
    return {"exists": bool(got), "file": where, "about": str(got.get("about") or ""), "scenarios": out, "missing": lost,
            "gasPriceGwei": number(dflt.get("gasPriceGwei")), "ethUsd": number(dflt.get("ethUsd"))}


def missing(project, index=None):
    """One line for every row .forkproof/gas.json names and the project's ledger does not have; with the index, also for every
    function and every test it names and the project does not have. Empty without such a file, and without a ledger under
    Glamsterdam's rules: there is nothing to compare with yet."""
    rows = shown(project)[0].get(RULES)
    return mixes(project, rows)["missing"] + settings(project, index, rows)["missing"] if rows else []


def rules_of(project, rows):
    """The rules the main ledger was measured under: what gas_table.py wrote down, else what the figures show (only
    Glamsterdam's rules have state gas)."""
    noted = [k for k, v in (_json(os.path.join(project.root, project.doc("gasFolder"), "measured.json")).get("ledger") or {}).items() if isinstance(v, dict) and not v.get("other")]
    return noted[0] if len(noted) == 1 else RULES if any(r["state"] for r in rows) else "older"


def measured_under(project):
    """The rules of the project's main ledger, or "" when it has none. An answer in OLDER, or "older", is a ledger to
    measure again."""
    rows = ledger(*main_ledger(project))
    if not rows:
        return ""
    under = rules_of(project, rows)
    return RULES if under in OLDER | {"older"} and os.path.exists(os.path.join(project.root, project.doc("gasFolder"), f"ledger-{RULES}.txt")) else under


def belongs(what, f):
    """Does this row's text begin with this function's name? By the text alone: two contracts may have the function, and
    measured() is the rule that says which rows count for which."""
    m = re.match(r"(?:(\w+)\.)?" + re.escape(f["name"]) + r"(?![\w.])", what.strip("`"))
    return bool(m) and (not m.group(1) or m.group(1) == f["contract"])


# ── which function a row is about ──

def _book(index):
    """The names a row can begin with: {name: {function id: the contracts that have it}} of the project's contracts, with what
    they inherit and what their `fallback` passes to a library; the same of its other libraries; and {name: contracts} of the
    values a contract publishes with no function."""
    fns, every = index["functions"], index["contracts"]
    ours = {k: c for k, c in every.items() if c["where"] == "src" and c["kind"] == "contract"}
    under = {b for c in ours.values() if not c["abstract"] for b in c.get("linearNames", [])}
    has, lib, value, written = {}, {}, {}, {}
    for i, f in fns.items():                                    # by the contract that wrote it: the index lists no contract of a library folder
        if f["implemented"] and f["visibility"] in ("external", "public") and f["kind"] in ("function", "receive", "fallback"):
            written.setdefault(f["contract"], []).append((str(i), f))

    def take(out, c, homes):
        seen = set()
        for home in homes:                                      # the contract, then what it inherits, the nearest first
            for i, f in written.get(home, []):
                same = (f["name"], f["selector"] or tuple(p[0] for p in f["params"]))
                if same not in seen:                            # a function written again hides the one it inherits
                    seen.add(same)
                    out.setdefault(f["name"], {}).setdefault(i, set()).add(c.get("short") or c["name"])
    for key, c in ours.items():
        if not (c["abstract"] and key in under):                # its functions are those of the contracts that inherit it
            take(has, c, [key] + c.get("linearNames", []))
            for home in [key] + c.get("linearNames", []):
                value.setdefault(home, set()).add(c.get("short") or c["name"])
    for key, c in every.items():
        if c["where"] == "src" and c["kind"] == "library":
            take(lib, c, [key])
            for i, f in written.get(key, []):                   # a contract whose `fallback` passes unknown calls to a library answers for it
                for x in (fns.get(str(call["from"])) for call in f.get("calledBy", [])):
                    if x and x["kind"] == "fallback" and x["contract"] in ours:
                        has.setdefault(f["name"], {}).setdefault(i, set()).add(ours[x["contract"]].get("short") or x["contract"])
    public = {}
    for d in index["decls"].values():
        if d["kind"] in ("state", "constant", "immutable") and d.get("visibility") == "public" and d.get("contract") in value:
            public.setdefault(d["name"], set()).update(value[d["contract"]])
    return {"fns": fns, "has": has, "lib": lib, "public": public}


def _asks(book, i):
    return book["fns"][i]["mutability"] in ("view", "pure")


def _which(text, book):
    """({function id: the contracts that have it}, the name) of what a text begins with: `deposit, new holder`,
    `Vault.deposit`, `deposit(uint256) of a new holder`, `read balanceOf, a holder`. `deposit, new holder (Vault)` names its
    contract too. A value a contract publishes is in the answer under its name, `Vault.total`."""
    text = text.strip().replace("`", "")
    for t, only in ((text, False), (READS.sub("", text, count=1), True)):
        m = NAMED.match(t) if not only or READS.match(text) else None
        if not m:
            continue
        home, name, types = m.groups()
        got = dict(book["has"].get(name) or {i: c for i, c in book["lib"].get(name, {}).items() if _asks(book, i)})
        wrote = lambda i: _plain((book["fns"].get(i) or {}).get("contract", "")).split(".")[-1]      # the page names a function by who wrote it
        got = {i: c for i, c in got.items() if (not home or home in c or home == wrote(i)) and (not only or _asks(book, i))}
        if len(got) > 1 and types:
            got = {i: c for i, c in got.items() if "(" + ",".join(p[0] for p in book["fns"][i]["params"]) + ")" == types.replace(" ", "")} or got
        if len(got) > 1 and not home:
            said = set(re.findall(r"\(([\w$]+)\)", t))
            got = {i: c for i, c in got.items() if c & said} or got
        if not got and (only or home) and name in book["public"] and (not home or home in book["public"][name]):
            got = {f"{h}.{name}": {h} for h in ({home} if home else book["public"][name])}
        if got:
            return got, name
    return {}, ""


def _full(book, i, homes=()):
    """A function, or a published value, as a person names it: `Vault.deposit`, and who wrote it when another contract did."""
    f = book["fns"].get(i)
    if not f:
        return i
    home = _plain(f["contract"])
    return " and ".join(f"{h}.{f['name']}" + ("" if h == home else f" (through its fallback, by the library {home})" if f["contractKind"] == "library" else f" (inherited from {home})") for h in sorted(homes)) or f["short"]


def _plain(contract):
    """A contract's own name: two of one name are told apart by their file, after an `@`."""
    return contract.split("@")[0]


def _callers(f, fns):
    """What the project says, or shows, runs a function from another contract: the calls written in
    .forkproof/runtime-edges.json, and a call from another contract of the project."""
    for c in f.get("calledBy", []):
        x = fns.get(str(c["from"]))
        if x and x["contract"] != f["contract"] and (c["kind"] == "runtime" or c["kind"] in ("external", "via interface") and x["where"] == "src" and x["contractKind"] == "contract"):
            yield x


def _calls_back(f, index):
    """The contracts that alone may call a function, or "" ("this" when only the contract itself may). First by what the index
    read of each caller the function is compared with: a part of the same app, or a fixed outside contract that calls back. A
    caller the index could not tell is one when it is fixed for good (an immutable or a constant) and is a contract: its type
    says so, or the project shows a contract that makes this very call. A parameter counts only with that second proof. A
    stored address a key can replace is a key and never this."""
    g, fns, who = f["guard"], index["functions"], []
    if g["open"] or g.get("modifiers") or not g.get("by"):
        return ""
    kinds = {by.get("kind") for by in g["by"]}              # what the index read of each caller it is compared with
    if kinds <= {"self"}:
        return "this"
    if kinds <= {"self", "app", "outside"}:                 # a part of the same app, or a fixed contract that calls back
        bare = lambda t: (re.fullmatch(r"(?:(?:address|payable)\()*([\w$.\[\]]+)\)*", t.replace(" ", "")) or [None, t])[1]
        return ", ".join(dict.fromkeys(bare(by["to"]) for by in g["by"] if by.get("kind") != "self"))
    called, near = any(True for _ in _callers(f, fns)), {f["contract"]} | set(index["contracts"].get(f["contract"], {}).get("linearNames", []))
    for by in g["by"]:
        m = re.fullmatch(r"(?:(?:address|payable)\()*([\w$]+)\)*", by["to"].replace(" ", ""))
        if not m or m.group(1) in ("this", "msg"):
            return ""
        at = next((x for x in fns.values() if x["short"] == by["in"]), f)
        homes = near | {at["contract"]} | set(index["contracts"].get(at["contract"], {}).get("linearNames", []))
        d = next((d for d in index["decls"].values() if d.get("name") == m.group(1) and d.get("contract") in homes and d["kind"] in ("state", "immutable", "constant")), None)
        kind = d.get("type", "") if d else next((p[0] for p in at["params"] if len(p) > 1 and p[1] == m.group(1)), "")
        contract = bool(kind) and not re.match(r"(address|u?int\d*|bool|bytes\d*|string|mapping|function)\b", kind) and not kind.endswith("]")
        if not (d["kind"] != "state" and (contract or called) if d else contract and called):
            return ""
        who.append(m.group(1))
    return ", ".join(dict.fromkeys(who))


def inside(project, index, book=None):
    """{function id: why} for the functions that change state and that nobody sends a transaction to: each runs inside a call
    somebody sends to something else, and its cost is in that call. They owe no row of their own. A `receive` or a fallback
    whose own code writes state (a deposit by a plain transfer) is a call people send: it is not one of these."""
    book, out = book or _book(index), {}
    reached = {i for ids in book["has"].values() for i in ids}
    said = _said(project, index, book)[0]
    for fid in index["entryPoints"]:
        i, f = str(fid), index["functions"].get(str(fid))
        if not f or f["where"] != "src":
            continue
        books = bool(f.get("writes") or (f.get("reach") or {}).get("writes"))     # it changes the app's own state: people send it
        if f["kind"] == "receive" and not books:
            out[i] = "It runs when somebody sends the coin to the contract and names no function, and it writes nothing."
        elif f["kind"] == "fallback" and not books:
            out[i] = "It runs when a call names a function the contract does not have, and its own code writes nothing."
        elif i not in reached:
            out[i] = "Every contract that inherits it writes its own, so nobody can call this one by itself."
        elif said.get(i, {}).get("inside"):                     # one name or a list of them
            out[i] = "The project says that it runs inside a call sent to something else."
        else:
            who = _calls_back(f, index)
            if who == "this":
                out[i] = "Only the contract itself may call it: it runs inside a call somebody sends to the contract."
            elif who:
                out[i] = f"Only the contract held in `{who}` may call it: it runs inside a call somebody sends to that contract."
    return out


def _said(project, index, book):
    """({function id: what .forkproof/gas.json says of it}, the names it uses that the project does not have)."""
    got, out, lost, where = _json(os.path.join(project.root, MIXES)).get("functions"), {}, [], MIXES.replace(os.sep, "/")
    for name, x in (got.items() if isinstance(got, dict) else []):
        ids = [i for i in _which(name, book)[0]]
        if len(ids) == 1 and isinstance(x, dict):
            out[ids[0]] = x
        elif not isinstance(x, dict):
            lost.append(f"{where}: functions: {name}: what stands beside it must be an object")
        else:
            lost.append(f"{where}: functions: {name}: " + ("several functions have this name: write the contract before it, and its parameter types after it when one contract has the name twice, `Vault.deposit(uint256)`" if ids else "the code has no such function"))
    return out, lost


def settings(project, index, rows, book=None):
    """What a project says about its own rows in .forkproof/gas.json, beside the mixes. Every part can be left out:

      {"functions": {"Vault.deposit": {"usual": "G2 deposit, same holder again"},
                     "Factory.create": {"rows": ["G7 a new vault, no name"], "often": "once"},
                     "Hook.afterSwap": {"inside": ["G9*", "swap, no order waiting"]}},
       "evidence": {"meter": ["GasMethodTest"], "lengths": ["test_G4_oneHundredHolders"], "code": ["audit/GAS-COSTS.md"]}}

    `usual`   the row that is what people pay on most days. The page then shows it alone in place of the least and the most.
    `rows`    rows that measure this function and do not begin with its name.
    `inside`  rows that measure a call to something else, inside which this function runs.
    `often`   "once" for a step that is done one time, such as creating something: it stays out of the grade. "again" for a
              function that puts a new contract on the chain and that people do call often.
    `evidence` where the project shows what this page looks for in one form only: a test's id, a test's name, a suite, or a file."""
    said = _json(os.path.join(project.root, MIXES))
    out, where, proofs = {"functions": {}, "evidence": {}, "missing": []}, MIXES.replace(os.sep, "/"), said.get("evidence")
    if index is None:
        return out
    book = book or _book(index)
    mine, out["missing"] = _said(project, index, book)
    for i, x in mine.items():
        one = out["functions"][i] = {}
        for k in ("rows", "inside", "usual"):
            names = x.get(k)
            if names is None:
                continue
            for name in names if isinstance(names, list) else [names]:
                got = _find(rows, name, many=k != "usual")
                one.setdefault(k, []).extend(r for r in got if r not in one.get(k, []))
                if not got:
                    out["missing"].append(f"{where}: functions: {_full(book, i)}: {k}: {_none(rows, name)}")
        if x.get("often") in ("once", "again"):
            one["often"] = x["often"]
    tests = index.get("tests", [])
    for k, names in (proofs.items() if isinstance(proofs, dict) else []):
        for name in names if isinstance(names, list) else [names]:
            name = str(name)
            hit = [t for t in tests if name in (t["id"], t["name"], t["suite"], t["file"])]
            rel = os.path.normpath(name)
            if hit:
                out["evidence"].setdefault(k, []).append({"name": name, "tests": len(hit), "file": hit[0]["file"], "line": hit[0]["line"] if len(hit) == 1 else 1})
            elif not rel.startswith(("..", os.sep)) and os.path.isfile(os.path.join(project.root, rel)):
                out["evidence"].setdefault(k, []).append({"name": name, "tests": 0, "file": rel.replace(os.sep, "/"), "line": 1})
            else:
                out["missing"].append(f"{where}: evidence: {k}: {name}: the project has no such test, suite or file")
    return out


def placed(index, rows, said=None, book=None):
    """Where each row of the ledger belongs:

      own      {function id: rows}: the row's text begins with that function's name, or the project ties it to the function
      inside   {function id: rows}: the row measures a call to something else, inside which the function runs
      value    {"Vault.total": rows}: the row reads a value a contract publishes with no function
      foreign  [{"name", "rows"}]: a function a contract of the project inherits from a library it did not write
      unsure   [{"row", "names", "ids", "read"}]: several functions of the project have the name the row begins with
      rest     the rows that begin with no name of the project"""
    book, tied = book or _book(index), (said or {}).get("functions", {})
    out, fns = {"own": {}, "inside": {}, "value": {}, "foreign": [], "unsure": [], "rest": []}, book["fns"]
    key = lambda r: (r["id"], r["what"])
    own = {key(r): i for i, x in tied.items() for r in x.get("rows", []) + x.get("usual", [])}     # the usual call is a row of the function
    ran = {}
    for i, x in tied.items():
        for r in x.get("inside", []):
            ran.setdefault(key(r), []).append(i)
    # the calls the project itself says run one of its functions: a row that begins with such a call's name measures it
    runs = {}
    for fid in index["entryPoints"]:
        f = fns.get(str(fid))
        for x in _callers(f, fns) if f else []:
            if x["where"] != "src" or x["contractKind"] == "interface":
                runs.setdefault(x["name"], []).append((_plain(x["contract"]), str(fid)))
    foreign = {}
    for r in rows:
        if key(r) in own:
            i = own[key(r)]
            if i in fns and fns[i]["where"] != "src":           # a library wrote the function
                foreign.setdefault(_full(book, i, book["has"].get(fns[i]["name"], {}).get(i, ())), []).append(r)
            else:
                out["own" if i in fns else "value"].setdefault(i, []).append(r)
            continue
        for i in ran.get(key(r), []):
            out["inside"].setdefault(i, []).append(r)
        got, name = _which(r["what"], book)
        if len(got) > 1:
            out["unsure"].append({"row": r, "names": [_full(book, i, homes) for i, homes in sorted(got.items(), key=lambda x: sorted(x[1]))],
                                  "ids": [int(i) for i in got if i in fns], "read": all(i not in fns or _asks(book, i) for i in got)})
        elif got:
            i, homes = next(iter(got.items()))
            if i not in fns:
                out["value"].setdefault(i, []).append(r)
            elif fns[i]["where"] == "src":
                out["own"].setdefault(i, []).append(r)
            else:
                foreign.setdefault(_full(book, i, homes), []).append(r)
        elif key(r) not in ran:
            m = NAMED.match(r["what"].replace("`", ""))
            hit = [i for home, i in runs.get(m.group(2), []) if not m.group(1) or m.group(1) in (home, home[1:] if re.match(r"I[A-Z]", home) else home)] if m else []
            for i in dict.fromkeys(hit):
                if "inside" not in tied.get(i, {}):             # the project's own list of rows is the whole list
                    out["inside"].setdefault(i, []).append(r)
            if not any("inside" not in tied.get(i, {}) for i in hit):
                out["rest"].append(r)
    out["foreign"] = [{"name": k, "rows": v} for k, v in foreign.items()]
    return out


def measured(project, index):
    """{function id: its rows}: what counts as measured, the one rule of the Gas page and of the test plan. A row counts for
    the one function it names, or that the project ties it to; a call that was refused says nothing of what a function costs."""
    rows = shown(project)[0].get(RULES, [])
    if not rows:
        return {}
    book = _book(index)
    got = placed(index, rows, settings(project, index, rows, book), book)["own"]
    return {i: priced(rs) for i, rs in got.items() if priced(rs)}


def proof(project, index):
    """{function id (str): {"state": n, "refund": n, "rows": k}}: for each function of the project that the gas log measures,
    the largest state gas and the largest refund among its rows, and how many rows. Empty when the project has no log."""
    return {i: {"state": max(r["state"] for r in rows), "refund": max(r["refund"] for r in rows), "rows": len(rows)} for i, rows in measured(project, index).items()}


# ── what a row says ──

def outcome(row):
    """What is known of a measured call: "landed" or "refused" when the row records it; "landed" when its figures prove it (a
    call that reverts leaves no new state and gets no refund); "unknown" when only its text speaks of a refusal, which may be a
    wallet's or a token's inside a call that landed; "" when nothing speaks of one."""
    if row.get("outcome") in OUTCOMES:
        return row["outcome"]
    return "landed" if row["state"] or row["refund"] else "unknown" if REFUSED.search(row["what"]) else ""


def priced(rows):
    """The rows that say what a function costs: the calls that landed, else those nobody can tell. Never a refused call."""
    return [r for r in rows if outcome(r) in ("landed", "")] or [r for r in rows if outcome(r) == "unknown"]


def usual(rows):
    """One situation of a function, where only one can be shown: the middle one of its priced rows, the dearer of two. No
    ledger says that it is the usual one: a page that has the room shows the least and the most."""
    got = sorted(priced(rows), key=lambda r: r["paid"])
    return got[len(got) // 2] if got else None


def deploys(row):
    """Did this call put new code on the chain? Its state gas says so: what is left once its new slots, and any new accounts,
    are taken off is paid by the byte of code."""
    return bool((row["state"] - row["created"] * SLOT_STATE) % ACCOUNT_STATE if "created" in row and row["state"] >= row["created"] * SLOT_STATE else row["state"] % STATE_STEP)


def middle(values):
    v = sorted(values)
    return None if not v else v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2


def shown(project):
    """({rules: rows} of the ledger the page shows, the rows of the project's main ledger). Without any ledger the rows
    come from the tables of audit/GAS-COSTS.md, and the project's main ledger is empty."""
    base = os.path.join(project.root, project.doc("gasFolder"))
    main, sets = ledger(*main_ledger(project)), {}
    named = ledger(_read(os.path.join(base, f"ledger-{RULES}.txt")))
    if main and rules_of(project, main) not in OLDER | {"older"}:       # Glamsterdam's, or a later fork's the engine already runs
        sets[RULES] = main
    elif named:
        sets[RULES] = named
    elif not main:                                                      # no ledger at all: the document may hold one
        rows = table(_read(os.path.join(project.root, project.doc("gasCosts"))))
        if any(r["state"] for r in rows):                               # only Glamsterdam's rules have state gas
            sets[RULES] = rows
    return sets, main


def run(index, project, roadmap=None, checks=None):
    know = json.loads(_read(KNOW))
    base = os.path.join(project.root, project.doc("gasFolder"))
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

    book, rows = _book(index), sets.get(RULES, [])
    said, within = settings(project, index, rows, book), inside(project, index, book)
    at = placed(index, rows, said, book)
    mix = mixes(project, rows)
    mix["missing"] += said["missing"]
    shows = lambda r: {**r, "outcome": outcome(r)} if outcome(r) in ("refused", "unknown") else r        # the page marks a row that does not say what a call that lands costs
    out = []
    for fid in index["entryPoints"]:
        f, i = index["functions"].get(str(fid)), str(fid)
        if not f or f["where"] != "src" or not f["name"]:
            continue
        x = {"id": f["id"], "name": f["name"], "short": f["short"], "mutating": bool(f["mutating"]), "open": bool(f["guard"]["open"]), "rows": {}, "calls": {}, "now": {}}
        tied, one = said["functions"].get(i, {}), None
        if sets:
            x["rows"][RULES] = [shows(r) for r in at["own"].get(i, [])]
        for rules, rep in report.items():
            got = (rep.get("functions") or {}).get(f["key"]) or (rep.get("functions") or {}).get(f"{f['contract']}|{f['selector']}")
            if got:
                x["calls"][rules] = dict(zip(("calls", "min", "median", "max"), got))
        if i in within:                                         # its cost is in the call that runs it, and that call's rows say it
            mine = at["own"].get(i, [])
            x["inside"] = {"why": within[i], "rows": [shows(r) for r in mine + [r for r in at["inside"].get(i, []) if r not in mine]], "maybe": _maybe(f, at, index["functions"])}
        else:
            named = tied.get("usual", [])
            one = named[0] if named else usual(at["own"].get(i, []))
            if one:
                x["now"][RULES] = {**shows(one), "from": "ledger", "pick": "named" if named else "only" if len(priced(at["own"][i])) == 1 else "one of them"}
            elif RULES in x["calls"]:
                x["now"][RULES] = {"what": "the middle one of the tests' calls", "paid": x["calls"][RULES]["median"], "from": "tests", "pick": "one of them"}
        x["once"] = "the project says so" if tied.get("often") == "once" else "it puts a new contract on the chain" if one and "often" not in tied and all(deploys(r) for r in ([one] if tied.get("usual") else priced(at["own"][i]))) else ""
        fe = feats.get(str(f["id"]), feats.get(f["id"], {}))
        paid_back = any(r["refund"] for r in at["own"].get(i, []))               # a measured refund says it, whatever the scan saw
        x["moves"] = [n for n, m in enumerate(know["moves"]) if set(m["features"]) & set(fe) or (m.get("refund") and paid_back)]
        base_ = x["now"].get(RULES)
        if base_ and x["mutating"]:
            add = sum(m.get("add", 0) for n, m in enumerate(know["moves"]) if n in x["moves"] and m["fork"] == "Hegota")
            x["hegota"] = {"paid": base_["paid"] + add, "add": add}
            if base_["from"] == "ledger":
                x["noRefund"] = {"paid": base_["paid"] + base_["refund"], "add": base_["refund"]}
        out.append(x)

    reads = []                                                  # what is only asked: a view with a row, or with calls of the tests
    for i, f in index["functions"].items():
        rs, rep = at["own"].get(i, []), report.get(RULES, {}).get("functions") or {}
        got = f["where"] == "src" and f["contractKind"] in ("contract", "library") and f["mutability"] in ("view", "pure") and f["visibility"] in ("external", "public") \
            and (rep.get(f["key"]) or rep.get(f"{f['contract']}|{f['selector']}"))
        if f["where"] == "src" and f["mutability"] in ("view", "pure") and rs or got:
            reads.append({"id": f["id"], "name": f["name"], "short": f["short"], "rows": [shows(r) for r in rs], "calls": dict(zip(("calls", "min", "median", "max"), got)) if got else None})
    reads += [{"id": None, "name": k.split(".")[-1], "short": k, "rows": [shows(r) for r in rs], "calls": None} for k, rs in at["value"].items()]
    others = {RULES: [shows(r) for r in at["rest"]]} if sets else {}
    when = {}
    for rules in {**sets, **report}:
        s = (stamps.get("ledger") or {}).get(rules) or {}
        t = (report.get(rules) or {}).get("measured") or {}
        when[rules] = {"ledger": s, "tests": t, "ledgerOld": bool(s.get("code")) and s["code"] != now, "testsOld": bool(t.get("code")) and t["code"] != now}

    doors = [x for x in out if x["mutating"] and "inside" not in x]
    for n, m in enumerate(know["moves"]):                       # a change that meets every function says something of the project, not of a function
        met = [x for x in doors if n in x["moves"]]
        m["meets"] = len(met)
        m["reach"] = "none" if not met else "every" if len(met) == len(doors) else "most" if len(doors) >= 10 and 10 * len(met) >= 9 * len(doors) else "some"
        m["which"] = [x["id"] for x in (met if m["reach"] == "some" else doors if m["reach"] == "most" else []) if (n in x["moves"]) == (m["reach"] == "some")]
    lengths = series(at)
    return {"landmarks": {**{k: v for k, v in know["landmarks"].items() if k != "list"}, "list": list(marks.values())}, "rules": know["rules"], "moves": know["moves"],
            "functions": out, "reads": reads, "foreign": [{**x, "rows": [shows(r) for r in x["rows"]]} for x in at["foreign"]], "unsure": [{**u, "row": shows(u["row"])} for u in at["unsure"]], "others": others, "series": lengths, "when": when, "fits": fits, "code": now,
            "quality": grade(know["quality"], mix, rows, doors, marks["swap"][RULES]["paid"], {i for i, x in said["functions"].items() if x.get("often") == "again"}), "sets": sorted(sets), "reports": sorted(report), "oldRules": old_rules,
            "readFrom": project.doc("gasCosts") if sets and not main and not _read(os.path.join(base, f"ledger-{RULES}.txt")) else "", "mixes": mix,
            "habits": habits(index, doors, sets, when, others, checks, {"at": at, "series": lengths, "evidence": said["evidence"], "inside": len(out) - len(doors), "ownLog": bool(own(project)), "rows": rows})}


def _maybe(f, at, fns):
    """Rows no text ties to a callback, and that may measure the call it runs in: they hold its own name, the name of the call
    the project says runs it, or the word its name is made of (`afterSwap`: "swap"). A word proves nothing, so the page asks."""
    if f["kind"] != "function":
        return []
    m, had = re.match(r"(?:before|after|on)([A-Z][\w$]*)$", f["name"]), {(r["id"], r["what"]) for r in at["inside"].get(str(f["id"]), [])}
    words = {f["name"]} | ({m.group(1)} if m else set()) | {x["name"] for x in _callers(f, fns) if x["where"] != "src" or x["contractKind"] == "interface"}
    holds = re.compile(r"(?<![\w$])(?:" + "|".join(re.escape(w) + "s?" for w in sorted(words)) + r")(?![\w$])", re.I)
    return [r for r in at["rest"] + [u["row"] for u in at["unsure"]] if holds.search(r["what"]) and (r["id"], r["what"]) not in had]


def grade(know, mix, rows, doors, swap, again=()):
    """How dear the app is to use, as a share of one Uniswap swap, and what that rests on.

    A project that wrote how people use it (the mixes of .forkproof/gas.json) is graded on them: the average cost of one call
    in each. Otherwise on the functions, one figure each, whatever people use most. Either way a step that is done once is left
    out and named: a call that puts a new contract on the chain, unless the project says that people call the function often (its
    id is in `again`), or a function the project says is called once. The grade goes from the least to the most: two levels when
    they differ."""
    share, level = lambda paid: 100 * paid / swap, lambda paid: next(lv for lv in know["levels"] if lv["to"] is None or 100 * paid / swap <= lv["to"])
    of = {(r["id"], r["what"]): r for r in rows}
    often = {(r["id"], r["what"]) for x in doors if str(x["id"]) in again for r in x["rows"].get(RULES, [])}
    once = {(r["id"], r["what"]) for x in doors if x["once"] for r in x["rows"].get(RULES, [])} | {k for k, r in of.items() if deploys(r) and k not in often}
    parts, left = [], []
    for s in mix["scenarios"]:
        kept = [((i, what), n) for i, what, n in s["items"] if (i, what) not in once]
        calls = sum(n for _, n in kept)
        if s["whole"] and calls:                                # a mix that lost a row would be too cheap
            parts.append({"name": s["name"], "paid": round(sum(of[k]["paid"] * n for k, n in kept) / calls), "calls": calls})
            left += [{"id": None, "name": what, "why": "done once"} for i, what, _ in s["items"] if (i, what) in once]
    if parts:
        basis, parts = "mixes", sorted(parts, key=lambda p: p["paid"])
        low, mid, high = parts[0]["paid"], middle([p["paid"] for p in parts]), parts[-1]["paid"]
    else:
        known = [x for x in doors if RULES in x["now"]]
        known, basis = [x for x in known if x["open"]] or known, "functions"
        left, kept = [{"id": x["id"], "name": x["name"], "why": x["once"]} for x in known if x["once"]], [x for x in known if not x["once"]]
        if not kept:
            return None
        span = lambda x: [r["paid"] for r in priced(x["rows"].get(RULES, []))] if x["now"][RULES]["pick"] == "one of them" and x["now"][RULES]["from"] == "ledger" else [x["now"][RULES]["paid"]]
        low, mid, high = middle([min(span(x)) for x in kept]), middle([x["now"][RULES]["paid"] for x in kept]), middle([max(span(x)) for x in kept])
        parts = [{"name": x["short"], "paid": x["now"][RULES]["paid"], "calls": 1} for x in kept]
    a, b, c = level(low), level(mid), level(high)
    return {**b, "title": a["title"] if a is c else f"{a['title']} to {c['title'].lower()}", "paid": round(mid), "share": round(share(mid)), "low": round(share(low)), "high": round(share(high)),
            "rules": RULES, "of": len(parts), "basis": basis, "parts": parts if basis == "mixes" else [], "left": left, "rests": _rests(basis, parts, low == high, left)}


def _rests(basis, parts, same, left):
    """What the grade rests on and what stays out of it, in whole sentences: the page and the printed review say it alike."""
    n, where = len(parts), MIXES.replace(os.sep, "/")
    out = f" Left out, because it is done once: {_some([x['name'] for x in left])}." if left else ""
    if basis == "mixes":
        of = [f"{p['paid']:,} gas ({p['name']})" for p in (parts[0], parts[-1])]
        return f"The grade rests on the {f'{n} scenarios' if n > 1 else 'scenario'} the project wrote in `{where}`: the average cost of one call in " + (f"each, from {of[0]} to {of[1]}" if n > 1 else f"it, {of[0]}") + "." + out
    return (f"The grade rests on {n} function{'s' if n > 1 else ''}, each counted once, however often people call it: " + ("it is the middle one of their figures" if same else
            "the lower figure is the middle one when each function is taken at its cheapest situation, the higher one when each is taken at its dearest")
            + f".{out} A project that writes how people use it, as scenarios in `{where}`, is graded on those instead.")


# ── one shape at two sizes ──

ALIKE = {"has": "have", "is": "are", "was": "were", "does": "do", "its": "their"}


def _one(text):
    """A row's text with every word in one number, so that "1 season" and "5 seasons" read alike."""
    def word(m):
        w = m.group(0).lower()
        if w in ALIKE:
            return ALIKE[w]
        if len(w) < 3 or not w.endswith("s") or w.endswith(("ss", "us", "is")):
            return w
        return w[:-3] + "y" if w.endswith("ies") and len(w) > 4 else w[:-2] if w.endswith(("sses", "shes", "ches", "xes", "zes")) else w[:-1]
    return re.sub(r"[A-Za-z]+", word, text)


def _sizes(text):
    """[(the number, where it starts, where it ends, whether it stands between brackets)] of the numbers that stand alone."""
    out = []
    for m in NUMBER.finditer(text):
        n, before = m.group(0).lower(), text[:m.start()]
        out.append((WORDS[n] if n in WORDS else int(n.replace(",", "")), m.start(), m.end(), before.count("(") > before.count(")")))
    return out


def series(at):
    """The situations measured at more than one size: rows of one function, or of none, whose texts are the same but for one
    number ("harvest, 1 holder" and "harvest, 52 holders"). The ids play no part: each length may be a test of its own. What
    stands between brackets may follow the size ("a list of 10 (2 words)" and "a list of 200 (40 words)"). `most` is there
    when the size cannot go past another number: "step 3 of 5".

      [{"fn": a function's id or None, "key", "text": [before the number, after it], "points": [{"n", "id", "what"}], "most"}]"""
    groups = {}
    where = [(int(i), rs) for i, rs in at["own"].items()] + [(None, rs) for rs in list(at["value"].values()) + [x["rows"] for x in at["foreign"]] + [at["rest"] + [r for rs in at["inside"].values() for r in rs]]]
    for fn, rows in where:
        for r in rows:
            if outcome(r) == "refused":
                continue
            nums, cut, last = _sizes(r["what"]), "", 0
            for _, a, b, _ in nums:
                cut, last = cut + r["what"][last:a] + "\0", b
            for p, (n, a, b, deep) in enumerate(nums):          # every other number is the same, but for one that follows it in brackets
                same = tuple(m for q, (m, _, _, d) in enumerate(nums) if q != p and (deep or not d))
                groups.setdefault((fn, _one(cut + r["what"][last:]), p, same), {})[n] = (r, a, b)
    out = []
    for (fn, text, p, same), sizes in groups.items():
        if len(sizes) > 1:
            r, a, b = sizes[max(sizes)]
            most = next((n for n, a_, _, _ in _sizes(r["what"]) if a_ >= b and r["what"][b:a_] == " of "), None)
            out.append({"fn": fn, "key": f"{fn}|{p}|{r['id']} {r['what']}", "text": [r["what"][:a], r["what"][b:]], "points": [{"n": n, "id": sizes[n][0]["id"], "what": sizes[n][0]["what"]} for n in sorted(sizes)],
                        **({"most": most} if most and most >= max(sizes) else {})})
    return out


def _some(names, most=4):
    """The first names of a list, and how many more there are."""
    names = list(dict.fromkeys(names))
    return ", ".join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


def habits(index, doors, sets, when, others, checks, more=None):
    """The rules a gas suite keeps, each with what the project's own records show. A record this page knows in one form only
    and did not find is "unknown", never missing: the line says what was looked for, and how the project names its own."""
    more = more or {}
    at, own_, rows_of = more.get("at") or {}, more.get("evidence") or {}, lambda x: priced(next(iter(x["rows"].values()), []))
    n, where = sum(1 for x in doors if rows_of(x)), MIXES.replace(os.sep, "/")
    every = more.get("rows") or [r for rows in sets.values() for r in rows]
    over = sorted({r["what"] for r in every if r["regular"] > CAP})
    low = [r for rows in others.values() for r in rows if re.match(r"coin transfer\b", r["what"])]
    two = more["series"] if "series" in more else series({"own": {}, "value": {}, "foreign": [], "inside": {}, "rest": every})
    two = sorted(two, key=lambda s: -s["points"][-1]["n"] / max(1, s["points"][0]["n"]))       # the widest pair is the one to show
    loops = [x for x in doors if "loop" in {t["k"] for t in index["functions"][str(x["id"])]["facts"]} | set((index["functions"][str(x["id"])].get("reach") or {}).get("facts", []))]
    gas_marks = [h for h in (checks or {}).get("hits", []) if h["rule"].startswith("GAS-") and h["sev"] == "fail" and not ((h.get("answer") or {}).get("state") == "ok" and not h["answer"].get("stale"))]
    dated = [w for w in when.values() if w["ledger"].get("code")]
    out = []

    def add(what, ok, says):
        out.append({"what": what, "state": ok if isinstance(ok, str) else "good" if ok else "none" if ok is None else "warning", "says": says})

    def shown_by(k):
        """What the project names as its own evidence. This page finds it, and does not judge what it asserts."""
        return "the project names its own: " + _some([f"{e['name']} ({e['tests']} test{'s' if e['tests'] != 1 else ''}, {e['file']})" if e["tests"] else e["name"] for e in own_[k]]) + ". This page does not judge what it shows"

    unsure = [u for u in at.get("unsure") or [] if not u["read"]]
    dim = [x["name"] for x in doors if rows_of(x) and all(outcome(r) == "unknown" for r in rows_of(x))]
    add("Every function that changes state has a measured call in the ledger", bool(doors) and n == len(doors), f"{n} of {len(doors)}"
        + (f". {len(unsure)} more row{'s begin' if len(unsure) != 1 else ' begins'} with the name of such a function and count{'' if len(unsure) != 1 else 's'} for none, because several functions have that name (in several contracts, or in one with other parameters)" if unsure else "")
        + (f". Every row of {_some(dim)} speaks of a refusal and does not say whether the call landed: `landed` or `refused` at the end of its line says it" if dim else "")
        + (f". {more['inside']} other{'s run' if more['inside'] != 1 else ' runs'} only inside another call, and owe{'' if more['inside'] != 1 else 's'} no row" if more.get("inside") else ""))
    add("Every figure is measured under Glamsterdam's rules", bool(sets), "Glamsterdam's" if sets else "no ledger under them yet: run gas_table.py")
    old = any(w["ledgerOld"] for w in when.values())
    if sets and not dated and own_.get("code"):
        add("The figures are of the code as it is now", "own", shown_by("code"))
    else:
        add("The figures are of the code as it is now", ("unknown" if not dated else not old) if sets else None, "the code changed since: run gas_table.py again" if old else "same code" if dated
            else f"not found in the form this page reads: audit/gas/measured.json, where gas_table.py notes the code it measured. A project that shows it elsewhere names the place under `evidence`, `code` in {where}")
    add("No measured call needs more than one transaction may use", not over if every else None, ("over 16,777,216: " + ", ".join(over[:3])) if over else f"the largest uses {max(r['regular'] for r in every):,} of 16,777,216" if every else "nothing measured")
    wrong, what = [r for r in low if r["regular"] != 21000], "The meter has a control: a call whose cost is known reads that cost"
    quiet = _silent(index, every)
    if wrong or low:
        add(what, not wrong, f"the row \"{wrong[0]['id']} {wrong[0]['what']}\" reads {wrong[0]['regular']:,}, and a transfer of the coin uses 21,000" if wrong else "a coin transfer reads 21,000")
    elif own_.get("meter"):
        add(what, "own", shown_by("meter"))
    else:
        add(what, "unknown" if every else None, (f"not found in the form this page reads: a row that begins with \"coin transfer\". Tests that compare the meter with a plain transaction are a control too: name them under `evidence`, `meter` in {where}"
            + (f". Read these first, gas tests that print no row: {_some(quiet, 3)}" if quiet else "")) if every else "nothing measured")
    have = {s["fn"] for s in two}
    lack, pair = [x for x in loops if x["id"] not in have], lambda s: f"\"{s['points'][0]['what']}\" and \"{s['points'][-1]['what']}\""
    ask = f"For {_some([x['name'] for x in lack])}, no two rows differ only in a number. A loop of a fixed length needs none" if lack else ""
    what, shows = "What can grow is measured at two lengths", f"{len(loops) - len(lack)} of {len(loops)} functions with a loop in their code or in what they run"
    if not two and not loops:
        add(what, None, "no loop in a function that changes state and that somebody sends, nor in what such a function runs")
    elif not lack:
        add(what, True, _some([pair(s) for s in two], 2))
    elif own_.get("lengths"):
        add(what, "own", shown_by("lengths") + f". This page itself finds {shows}")
    else:
        add(what, "unknown" if every else False, f"found for {shows}" + (f", such as {pair(two[0])}" if two else "") + ". " + ask + (f". Other evidence is named under `evidence`, `lengths` in {where}" if every else ""))
    add("No gas number and no reading of gas in the contracts", not gas_marks, "none" if not gas_marks else f"{len(gas_marks)} place{'s' if len(gas_marks) != 1 else ''}: see the audit checks")
    return out


def _silent(index, rows):
    """The suites of the gas tests' folder whose tests print no row of the ledger and whose name speaks of the meter: a place
    to read, and no more than that."""
    ids, suites = {r["id"] for r in rows if r["id"]}, {}
    for t in index.get("tests", []):
        if re.search(r"(^|/)gas/", t["file"]) and t["kind"] == "unit" and re.search(r"meter|method|control|calibrat", t["suite"], re.I):
            suites.setdefault(t["suite"], []).append(t["id"])
    return sorted(s for s, had in suites.items() if ids and not any(i and any(i == r or r.startswith(i) and not r[len(i):len(i) + 1].isdigit() for r in ids) for i in had))
