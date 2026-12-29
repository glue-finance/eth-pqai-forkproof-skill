"""The Forks page: Ethereum's coming changes, tied to the functions of a project they touch.

What is read:
  <skill>/data/roadmap/eips.json                the registry: one row per EIP, box or feature of every upgrade, with its
                                                level, the date it was read, what a deployed contract sees and how a
                                                test can answer it
  <skill>/references/forks/roadmap.md           the dated snapshot of each upgrade, and what does not change
  <skill>/references/forks/forkproof-rules.md   the fifteen rules (Rule, Why, Smell, Instead)
  <skill>/app/knowledge/mechanisms.json         the upgrades in order, and the mechanisms that tie a row to code
  <project>/.forkproof/ties.json                the project's own answers: which of its tests answers which row
  <project>/<its own registry>                  a project that follows the roadmap itself names its registry in
                                                .forkproof/config.json (`"registry": "test/fixtures/roadmap/eips.json"`):
                                                the same rows, read in place of the skill's, and a row may name the
                                                tests that answer it (`tests`, `existing`), which ties it
  <project>/audit/FORK-EXPOSURE.md              where the project says it stands (read by docs.py)

Every function gets the features a change can touch, from the facts the indexer read in its code and in the code it
reaches. Two of them come from the project's own gas log, which proves what a scan can miss: a measured refund is
storage that was cleared, measured state gas is state that was created. A registry row touches the project when one of
its mechanisms names a feature some function has. What is true of every contract (it has a caller, its calls have an
order) is said once for the project, and only the functions where it decides something are named.

An answer is a test or a sentence. A point of FORK-EXPOSURE.md is open while its state says TO CHECK. It counts once,
however many changes it names. A point TO CHECK BEFORE THE DEPLOY sets no expiry date: a contract that is deployed does
not stop working because of it. A point with no state is shown as that, and counts as neither open nor answered.

Nothing here knows the future. A row says what its source said on the day it was read; the page shows that day.
"""
import json
import os
import re

import scripted
from depend import AMM_FNS, ORACLE_FNS
from indexer import strip_comments

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
SKILL = os.path.dirname(APP)
KNOW = os.path.join(APP, "knowledge", "mechanisms.json")
REGISTRY = os.path.join(SKILL, "data", "roadmap", "eips.json")
SNAPSHOT = os.path.join(SKILL, "references", "forks", "roadmap.md")
RULES = os.path.join(SKILL, "references", "forks", "forkproof-rules.md")

FACT_FEATURES = {
    "extcall": ["extcalls"], "lowcall": ["extcalls"], "safeerc": ["extcalls"], "try": ["tolerated", "extcalls"],
    "writeInCatch": ["tolerated"], "delegatecall": ["delegates"], "gasleft": ["gasread"], "gasopt": ["gasread"],
    "stipend": ["gasread", "pays"], "yulgas": ["gasread"], "tstore": ["tstore"], "tload": ["tstore"],
    "timestamp": ["timestamp"], "tscast": ["timestamp"], "blocknumber": ["blocknumber"], "keccak": ["keccak"],
    "codecheck": ["codecheck"], "ownbalance": ["ownbalance"], "valuecall": ["pays", "extcalls"], "create": ["create"],
    "sender": ["sender"], "cmpSender": ["sender"], "origin": ["origin"], "originAuth": ["origin"],
    "ecrecover": ["signature"], "permit": ["signature"], "sig1271": ["signature"], "precompile": ["precompile"],
    "blockhash": ["blockvalue"], "blobhash": ["blockvalue"], "prevrandao": ["blockvalue"],
    "selfdestruct": ["selfdestruct"], "clear": ["clears"], "loop": ["loops"], "asm": ["assembly"],
}
NOTHING_OWED = ("NOT OBSERVABLE", "DECLINED")
# where code names its caller; an event that only records the caller decides nothing, so it is taken out first
CALLER = re.compile(r"\bmsg\s*\.\s*sender\b|\b_?msgSender\s*\(\s*\)|\bcaller\s*\(\s*\)")
EVENT = re.compile(r"\bemit\b[^;]*;")
# a contract's bytecode, and not only its length
CODE_READ = re.compile(r"\.\s*code\b(?!\s*\.\s*length)")
# a price another transaction can move just before this one: a pool's or a feed's own reads, and a pool's raw storage
PRICE_FNS = AMM_FNS | ORACLE_FNS | {"extsload"}
TRADE = re.compile(r"^(swap|exactInput|exactOutput|(add|remove|modify|increase|decrease)_?liquidity|exchange$|exchange_)", re.I)
NUMBER = re.compile(r"^u?int\d*$")
# "TO CHECK BEFORE THE DEPLOY": the words between TO CHECK and the name or the colon. Nothing else says it: a sentence that
# only mentions a deploy can be about a contract that stops working after it
TO_CHECK = re.compile(r"STATE:\s*TO CHECK\b([^(:.]*)")
AT_DEPLOY = re.compile(r"^(?:only )?(?:before|on|at)\b(?!.*\b(?:after|forks?|upgrades?)\b)(?: [\w'-]+){0,6} deploy(?:ment)?s?$", re.I)


def registry_path(project):
    """The registry of changes: the skill's own, or the one the project keeps and names in its settings (`registry`)."""
    cfg = project._read_json(os.path.join(project.root, ".forkproof", "config.json")) or {}
    own = os.path.join(project.root, str(cfg["registry"])) if cfg.get("registry") else ""
    return own if own and os.path.isfile(own) else REGISTRY


def stamp(project):
    t = 0.0
    for p in (KNOW, REGISTRY, registry_path(project), SNAPSHOT, RULES, ties_path(project)):
        try:
            t = max(t, os.path.getmtime(p))
        except OSError:
            pass
    return t


def ties_path(project):
    """The project's answers: where the settings say, else beside its roadmap tests when the file is there (a project set up before 1.5.0),
    else in Forkproof's own folder."""
    said, old = project._within(project.config.get("ties")), os.path.join(project.test or "test", "roadmap", "ties.json")
    return os.path.join(project.root, said or (old if os.path.isfile(os.path.join(project.root, old)) else os.path.join(".forkproof", "ties.json")))


def _read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def firmness(level):
    """One word for a row's level, from the words it opens with. The full level is always shown beside it."""
    s = (level or "").lower()
    for word, firm in (("live", "live"), ("scheduled", "scheduled"), ("considered", "candidate"), ("proposed", "candidate"),
                       ("candidate", "candidate"), ("declined", "declined"), ("research", "research"),
                       ("speculation", "speculation"), ("networking", "listed"), ("informational", "listed")):
        if s.startswith(word):
            return firm
    return "research"


def row_keys(rows):
    """`fork|eip` when the row has an EIP number that no other row of its fork has, else `fork|title`."""
    seen = {}
    for r in rows:
        if r.get("eip"):
            seen[(r["fork"], r["eip"])] = seen.get((r["fork"], r["eip"]), 0) + 1
    for r in rows:
        if r.get("eip") and seen[(r["fork"], r["eip"])] == 1:
            r["key"] = f"{r['fork']}|{r['eip']}"
        else:
            r["key"] = f"{r['fork']}|{r['title']}"
    return rows


def belongs(row, m):
    """A row belongs to a mechanism by its EIP number, by its number on the shortlist, or by words of its TITLE.

    What a contract sees is prose and is not searched: a word found there ties a row to a mechanism it only mentions.
    """
    if row.get("eip") and row["eip"] in m.get("eips", []):
        return True
    if not row.get("eip") and row.get("feature") in m.get("shortlist", []):
        return True
    title = row.get("title") or ""
    if any(t.lower() in title.lower() for t in m.get("titles", [])):
        return True
    for w in m.get("words", []):
        if re.search(r"\b" + re.escape(w) + r"\b", title, 0 if w.isupper() else re.I):
            return True
    return False


def sections(text, level):
    out, cur, fence = [], None, False
    mark = "#" * level + " "
    for i, line in enumerate(text.split("\n")):
        if line.startswith("```"):
            fence = not fence
        if not fence and line.startswith(mark):
            cur = {"title": line[len(mark):].strip(), "line": i + 1, "lines": []}
            out.append(cur)
        elif cur is not None:
            if not fence and re.match(r"#{1,%d} " % (level - 1), line) if level > 1 else False:
                cur = None
            else:
                cur["lines"].append(line)
    return out


def rules():
    out = {}
    for sec in sections(_read(RULES), 2):
        m = re.match(r"(\d+)\.\s+(.*)", sec["title"])
        if not m:
            continue
        body = "\n".join(sec["lines"]).strip()

        def part(k):
            hit = re.search(r"\*\*" + k + r"\.\*\*\s*(.*?)(?=\n\*\*[A-Z][a-z]+\.\*\*|\Z)", body, re.S)
            return hit.group(1).strip() if hit else ""
        out[m.group(1)] = {"n": int(m.group(1)), "title": m.group(2), "rule": part("Rule"), "why": part("Why"),
                           "smell": part("Smell"), "instead": part("Instead"), "line": sec["line"],
                           "ref": "references/forks/forkproof-rules.md"}
    return out


def once(index):
    """The numbers the contracts keep once, for everybody: a state variable, or a field of a struct that no mapping and no
    list holds. By declaration."""
    decls = index.get("decls", {})
    held, many = {}, set()
    for d in decls.values():
        names = [x.split(".")[-1] for x in re.findall(r"struct ([\w.]+)", str(d.get("type") or ""))]
        if d["kind"] == "field":
            held.setdefault(d.get("struct"), set()).update(names)
        if names and re.match(r"mapping|.*\[\d*\]", d["type"]):
            many.update(names)
    grown = True
    while grown:                                    # a struct inside one that is kept many times is kept many times
        more = {n for s in many for n in held.get(s, ())} - many
        many |= more
        grown = bool(more)
    return {int(i) for i, d in decls.items() if NUMBER.match(str(d.get("type") or "")) and not d.get("transient")
            and (d["kind"] == "state" or (d["kind"] == "field" and d.get("struct") not in many))}


def reader(project):
    """text(f): the code of a function without its comments, "" when its file cannot be read."""
    files = {}

    def text(f):
        path = f.get("file") or ""
        if path not in files:
            files[path] = _read(os.path.join(project.root, path)).split("\n") if project and path else []
        return strip_comments("\n".join(files[path][f["line"] - 1:f.get("endLine", f["line"])]))
    return text


def itself(f, text):
    """The features a function has through its own code, beside those one fact is enough for."""
    out, body = set(), None
    for ft in f["facts"]:
        k, ops = ft["k"], ft.get("ops") or ()
        if k == "codecheck" and ft.get("what") in ("codehash", "extcodehash"):
            out.add("coderead")
        elif k == "codecheck" and ft.get("what") == "code":
            body = text(f) if body is None else body
            if not body or CODE_READ.search(body):  # the index says `code` for the bytes and for their length alike
                out.add("coderead")
        elif k == "asm":
            out.update({"extcodecopy": "coderead", "callcode": "callcode", "caller": "caller"}[o] for o in ops if o in ("extcodecopy", "callcode", "caller"))
        elif k == "extcall" and not ft.get("self"):
            if ft.get("fn") in PRICE_FNS:
                out.add("price")
            elif TRADE.match(ft.get("fn") or "") and not ft.get("view"):
                out.add("trade")
        elif k == "feedread":
            out.add("price")
        elif k == "cmpSender" and (ft.get("role", True) or ft.get("to", "").replace(" ", "") != "address(this)"):
            out.add("callerRule")                   # asking only "is it myself?" says nothing about who calls from outside
    # the caller's address, used for more than an event: by the text, and by the fact alone when the text cannot be read
    said = text(f) if body is None else body
    if CALLER.search(EVENT.sub("", said)) if said else any(ft["k"] == "sender" for ft in f["facts"]):
        out.add("caller")
    return out


def features(index, project=None, measured=None, hits=None):
    """{function id: {feature: "own" | "reach" | "measured"}} for the project's own code. `measured` is what the project's
    gas log proves (gas.proof): {function id: {"state", "refund", "rows"}}."""
    fns, out, text = index["functions"], {}, reader(project)
    alone = {}

    def mine(fid):
        if fid not in alone:
            alone[fid] = itself(fns[fid], text) if fns[fid]["where"] != "test" else set()
        return alone[fid]
    priced = {str(h["fn"]) for h in hits or [] if h.get("rule") == "ORACLE-3" and h.get("fn") is not None}
    # what everybody shares, and any caller's call can change
    shared, moved = once(index), set()
    for f in fns.values():
        if f.get("entry") and f["where"] == "src" and (f.get("guard") or {}).get("open", True):
            for x in [f["id"]] + (f.get("reach") or {}).get("ids", []):
                moved.update(w.get("part") or w.get("decl") for w in (fns.get(str(x)) or {"writes": []})["writes"])
    moved &= shared
    for fid, f in fns.items():
        if f["where"] != "src" or f["contractKind"] == "interface":
            continue
        own = set()
        for ft in f["facts"]:
            own.update(FACT_FEATURES.get(ft["k"], []))
        if f["writes"]:
            own.add("writes")
        if f["reads"]:
            own.add("reads")
        if f["mutability"] == "payable":
            own.add("payable")
        if f.get("entry"):
            own.add("entry")
        own |= mine(fid)
        if fid in priced:
            own.add("price")
        reach = set()
        r = f.get("reach") or {}
        for k in r.get("facts", []):
            reach.update(FACT_FEATURES.get(k, []))
        if r.get("writes"):
            reach.add("reachWrites")
            if not f["writes"]:
                reach.add("writes")
        for x in r.get("ids", []):
            fx = fns.get(str(x))
            if fx:
                reach |= mine(str(x))
                if fx["reads"]:
                    reach.add("reads")
                if str(x) in priced:
                    reach.add("price")
        guard = f.get("guard") or {}
        if guard.get("own") or not guard.get("open", True):
            reach.add("callerRule")                 # who may call, as the index settled it, a modifier by its name included
        acts = f["mutability"] not in ("view", "pure")
        for held, to in ((own, own), (reach, reach)):
            if "caller" in held:
                held.discard("caller")
                if acts:                            # a read that looks at its caller changes nothing for anybody
                    to.add("callerActs")
            if acts and any(q.get("decl") in moved for g in ([f] if held is own else [fns[str(x)] for x in r.get("ids", []) if str(x) in fns]) for q in g["reads"]):
                to.add("shared")
        x = {k: "own" for k in own}
        for k in reach - own:
            x[k] = "reach"
        for k, name in (("refund", "refunded"), ("state", "created")):
            if ((measured or {}).get(fid) or {}).get(k, 0) > 0:
                x[name] = "measured"
        if x:
            out[fid] = x
    return out


def proof(project, index):
    """What the project's own gas log proves of its functions, {} when there is no log to read."""
    try:
        import gas
        return {str(k): v for k, v in gas.proof(project, index).items()}
    except Exception:
        return {}


def points_of(exposure):
    """The points of the project's own FORK-EXPOSURE.md, in its order, each with what its state line says:

      fine      STATE: FINE
      check     STATE: TO CHECK                        a change may break the contracts: it holds the expiry date back
      deploy    STATE: TO CHECK BEFORE THE DEPLOY      about the day of the deploy: a deployed contract does not break from it
      none      no state is written                    nobody can tell from the document, so it is shown to be read
                (`unread`: words stand after STATE: and they are none of the above)"""
    out = []
    for p in exposure.get("points", []):
        state, text = p.get("state", "none"), re.sub(r"[*_`]", "", p.get("text") or "")
        said = TO_CHECK.search(text) if state != "fine" else None
        if said:                                        # also when what follows it is not in the form the document asks for
            state = "deploy" if AT_DEPLOY.match(" ".join(said.group(1).split())) else "check"
        out.append(dict(p, state=state, unread=state == "none" and "STATE:" in text))
    return out


def run(index, project, docs=None, hits=None, measured=None):
    know = json.loads(_read(KNOW))
    base = json.loads(_read(REGISTRY) or "{}")
    rpath = registry_path(project)
    own = rpath != REGISTRY                     # the project keeps its own registry: its rows, its dates, its tests
    reg = json.loads(_read(rpath) or "{}") if own else base
    rows = row_keys([dict(r) for r in reg.get("rows", [])])
    mech = know["mechanisms"]
    fns = index["functions"]
    measured = proof(project, index) if measured is None else measured
    feats = features(index, project, measured, hits)
    entry_ids = [fid for fid, f in fns.items() if f.get("entry") and f["where"] == "src" and f["contractKind"] != "interface"]

    # each mechanism: the functions that have one of its features, and the entry points that reach one
    for m in mech:
        want = set(m["features"])
        m["fns"] = sorted(int(fid) for fid, x in feats.items() if any(x.get(k) == "own" for k in want))
        m["entries"] = sorted(int(fid) for fid in entry_ids if want & set(feats.get(fid, {})))
        # what the gas log measured of them, and the ones only the log shows: the scan found nothing in their code
        m["figures"] = {fid: measured[fid][m["log"]] for fid in entry_ids if m.get("log") and (measured.get(fid) or {}).get(m["log"], 0) > 0}
        m["logged"] = sorted(int(fid) for fid in m["figures"] if not want & {k for k, how in feats[fid].items() if how != "measured"})
        m["rows"] = []
        m["hits"] = sorted({h["key"] for h in (hits or []) if h["rule"] in m.get("checks", [])})

    # the project's own answers
    tpath = ties_path(project)
    ties_doc = project._read_json(tpath) or {}
    ties = ties_doc.get("rows", {})
    mech_ties = ties_doc.get("mechanisms", {})
    test_ids = {}
    for t in index.get("tests", []) + scripted.names(index):
        if t.get("id"):
            test_ids.setdefault(t["id"], []).append(t)
        test_ids.setdefault(t["name"], []).append(t)
    known_keys = {r["key"] for r in rows}
    unknown_keys = sorted(k for k in ties if k not in known_keys) + sorted(k for k in mech_ties if k not in {m["id"] for m in mech})
    missing_tests = []

    for i, r in enumerate(rows):
        r["i"] = i
        r["firm"] = firmness(r.get("level"))
        r["mech"] = [m["id"] for m in mech if belongs(r, m)]
        touched = set()
        for m in mech:
            if m["id"] in r["mech"]:
                m["rows"].append(i)
                touched.update(m["entries"])
        r["entries"] = len(touched)
        tie = ties.get(r["key"]) or {}
        named = list(dict.fromkeys(list(r.get("tests") or []) + list(r.get("existing") or [])))
        if not tie and own and named:
            # a row of the project's own registry names the tests that answer it: that is its tie
            tie = {"tests": named, "note": str(r.get("note") or "")}
        # what the test of a project's own registry shows and where that ends: often one sentence says both
        if "limit" in r:
            r["limit"] = str(r["limit"] or "").strip() if str(r["limit"] or "").strip(" -—") else ""
        # a registry's own `breaks` is a sentence (what the change would break if it were adopted); the project's word that a
        # change breaks it is `"breaks": true` in its ties
        if isinstance(r.get("breaks"), str):
            r["wouldBreak"] = r["breaks"]
        r["tests"] = list(tie.get("tests", []))
        r["note"] = tie.get("note", "")
        r["breaks"] = tie.get("breaks") is True         # the project's own word that this change breaks it
        r["through"] = ""
        # the mechanisms of the row that this code touches; one the scan found nothing for needs no answer
        live = [m["id"] for m in mech if m["id"] in r["mech"] and m["entries"]]
        if not tie and live and all(mid in mech_ties for mid in live):
            # no answer of its own, and every mechanism through which it touches this code is answered as a whole
            for mid in live:
                r["tests"] += [t for t in mech_ties[mid].get("tests", []) if t not in r["tests"]]
            r["note"] = " ".join(mech_ties[mid].get("note", "") for mid in live).strip()
            r["through"] = ", ".join(live)
        if index.get("testsOk", False) or index.get("tests"):
            for t in r["tests"]:
                if t not in test_ids:
                    missing_tests.append(f"{r['key']}: `{t}`")
        if r["kind"] in NOTHING_OWED or (r["firm"] == "declined" and not r["tests"] and not r["note"]):
            # nothing a contract observes, or a proposal its fork declined: no answer is owed
            r["state"] = "nothing"
        elif r["tests"]:
            r["state"] = "tied"
        elif r["note"]:
            r["state"] = "answered"
        elif not r["mech"]:
            r["state"] = "read"
        elif not r["entries"]:
            r["state"] = "untouched"
        else:
            r["state"] = "owed"

    # the snapshot of each upgrade, and what does not change
    snap = _read(SNAPSHOT)
    snaps, unchanged = {}, ""
    checked = re.search(r"Checked\s+(\d{4}-\d{2}-\d{2})", snap)
    for sec in sections(snap, 2):
        if sec["title"].startswith("The snapshot"):
            for sub in sections("\n".join(sec["lines"]), 3):
                snaps[sub["title"]] = "\n".join(sub["lines"]).strip()
        if sec["title"].startswith("What does not change"):
            unchanged = "\n".join(sec["lines"]).strip()
    forks = [dict(f) for f in know["forks"]]
    for name in dict.fromkeys(r["fork"] for r in rows):
        if not any(f["key"] == name for f in forks):
            forks.append({"key": name, "title": name, "snapshot": name, "doc": "references/forks/roadmap.md", "blurb": ""})
    for f in forks:
        if f.get("snapshot"):
            hit = next(((k, v) for k, v in snaps.items() if k.startswith(f["snapshot"])), None)
            if hit:
                f["snapTitle"], f["snapText"] = re.sub(r"\s*-\s*\[[^\]]+\]\([^)]+\).*$", "", hit[0]), hit[1]
        mine = [r for r in rows if r["fork"] == f["key"]]
        f["rows"] = [r["i"] for r in mine]
        f["counts"] = {s: sum(1 for r in mine if r["state"] == s) for s in ("nothing", "untouched", "tied", "answered", "owed", "read")}
        f["counts"]["rows"] = len(mine)
        f["firm"] = {s: sum(1 for r in mine if r["firm"] == s) for s in ("live", "scheduled", "candidate", "research", "speculation", "declined", "listed")}

    total = {s: sum(1 for r in rows if r["state"] == s) for s in ("nothing", "untouched", "tied", "answered", "owed", "read")}
    sched = [r for r in rows if r["firm"] in ("scheduled", "live") and r["kind"] not in NOTHING_OWED]
    exposure = (docs or {}).get("exposure") or {}
    points = points_of(exposure)
    road = horizon(know, rows, mech, dict(exposure, points=points), hits or [])
    # an answer the code contradicts (it breaks a rule about that change) is written, and does not hold; nor does one about
    # which the project's own document still has something to check
    left = [x for g in road["gates"] for x in g["open"] + g["broken"]]
    unheld = {}
    for g in road["gates"]:
        for x in g["open"] + g["also"] + g["broken"]:
            for i in x["rows"]:
                unheld.setdefault(i, []).append(x["why"])
    for r in rows:
        r["unheld"] = unheld.get(r["i"], []) if r["state"] in ("tied", "answered", "untouched") else []
    firm = [x for x in left if x["row"] is not None and rows[x["row"]]["firm"] in ("scheduled", "live")]
    summary = {
        "rows": len(rows), "states": total,
        "scheduled": len(sched),
        "scheduledOwed": sum(1 for r in sched if r["state"] in ("owed", "read")),
        "scheduledAnswered": sum(1 for r in sched if r["state"] in ("tied", "answered")),
        "scheduledUntouched": sum(1 for r in sched if r["state"] == "untouched" and r["i"] not in unheld),
        "scheduledOpen": len(firm),                             # what is left to do: a point counts once, whatever it names
        "scheduledPoints": sum(1 for x in firm if "point" in x),
        "scheduledHeld": sum(1 for r in sched if r["state"] in ("tied", "answered") and r["i"] not in unheld),
        "points": {s: sum(1 for p in points if p["state"] == s) for s in ("fine", "check", "deploy", "none")},
    }
    of_eip = {}
    for r in rows:
        if r.get("eip"):
            of_eip.setdefault(r["eip"], []).append(r["i"])
    for p in points:
        p["rows"] = [i for e in p.get("eips", []) for i in of_eip.get(e, [])]
    for m in mech:
        m["points"] = [i for i, p in enumerate(points) if set(p.get("eips", [])) & set(m.get("eips", []))]
    return {
        "refreshed": reg.get("refreshed"), "checked": checked.group(1) if checked else reg.get("refreshed"),
        "source": reg.get("source", ""), "levels": reg.get("levels") or base.get("levels", {}), "kinds": reg.get("kinds") or base.get("kinds", {}),
        "registry": os.path.relpath(rpath, project.root) if own else "",
        "forks": forks, "rows": rows, "mechanisms": mech, "featureNames": know["features"], "features": feats,
        "rules": rules(), "unchanged": unchanged, "summary": summary, "horizon": road, "points": points, "reached": len(entry_ids),
        "ties": {"file": os.path.relpath(tpath, project.root), "exists": os.path.exists(tpath), "unknownKeys": unknown_keys,
                 "missingTests": missing_tests, "count": len(ties)},
    }


def horizon(know, rows, mech, exposure, hits):
    """How far along Ethereum's roadmap the contracts are shown to hold: the first upgrade that is not answered is
    their expiry date, and a project that answers every one, to the end of the roadmap, is ready for ossification.

    A gate is open when a change of it touches the code and has no answer, when the project's own FORK-EXPOSURE.md
    says a point about it is still to check, or when the code breaks a rule about what the change touches and nobody
    answered that. It is broken when the project says so (`"breaks": true` in its ties file).

    One entry of a gate's `open` is one thing left to do. {"row", "rows", "why"}: a change without an answer that holds;
    with "point", a point of the document, once, at the first gate of the changes it names. A later gate it also names
    is not reached either, and has it under `also`, which nothing counts. A point that is still to check and names no
    change that can be placed waits at the last gate, with no row. `deploy` and `unstated` are the points that set no date.

    This counts answers. It is no proof that a contract has no bug, and no promise about a roadmap that moves."""
    gates, order = {}, []
    for f in know["forks"]:
        g = f.get("gate", f["key"])
        if g not in gates:
            last = know["horizon"]["last"] if g == know["horizon"]["last"]["key"] else {}
            gates[g] = {"key": g, "forks": [], "when": last.get("when", f.get("when", "")), "dated": last.get("dated", f.get("dated", "")), "touch": 0, "answered": 0, "open": [], "also": [], "broken": []}
            order.append(g)
        gates[g]["forks"].append(f["key"])
    of = {k: g for g in gates.values() for k in g["forks"]}
    end_gate = gates[know["horizon"]["last"]["key"]]
    points = exposure.get("points", [])
    checks = [(i, p) for i, p in enumerate(points) if p.get("state") == "check"]
    said = {e for _, p in checks for e in p.get("eips", [])}
    failing = {h["key"]: h["rule"] for h in hits if h["sev"] == "fail" and not (h.get("answer") and not h["answer"].get("stale") and h["answer"].get("state") == "ok")}
    broken_rule = {m["id"]: failing[k] for m in mech for k in m["hits"] if k in failing}
    named = {}                                          # an EIP that a point still to check names: its rows, gate by gate
    for r in rows:
        g = of.get(r["fork"], end_gate)
        waits = bool(r.get("eip")) and r["eip"] in said
        # a change the scan found nothing for counts when the project itself says that it is still to check
        if r["state"] == "nothing" or (r["state"] == "untouched" and not waits):
            continue
        g["touch"] += 1
        if waits:
            named.setdefault(r["eip"], []).append((g["key"], r))
        why = ""
        if r["breaks"]:
            g["broken"].append({"row": r["i"], "rows": [r["i"]], "why": r["note"] or "the project says that this change breaks it"})
            continue
        if r["state"] == "owed":
            why = "it touches this code and has no answer"
        elif r["state"] == "read":
            why = "to be read by hand"
        elif r["firm"] in ("live", "scheduled") and any(m in broken_rule for m in r["mech"]):
            why = "the code breaks " + next(broken_rule[m] for m in r["mech"] if m in broken_rule) + ", a rule about what this changes"
        if why:
            g["open"].append({"row": r["i"], "rows": [r["i"]], "why": why})
        elif not waits:
            g["answered"] += 1
    rank = {"live": 0, "scheduled": 1}
    for i, p in checks:
        why, first = "the project still has to check: " + p.get("title", ""), True
        for key in order:
            mine = [r for e in p.get("eips", []) for k, r in named.get(e, []) if k == key]
            if mine:
                x = {"row": min(mine, key=lambda r: rank.get(r["firm"], 2))["i"], "rows": [r["i"] for r in mine], "why": why, "point": i, "title": p.get("title", "")}
                gates[key]["open" if first else "also"].append(x)
                first = False
        if first:
            end_gate["open"].append({"row": None, "rows": [], "why": why + " (it names no change of the registry that a contract can meet, so it stands at the end of the road)", "point": i, "title": p.get("title", "")})
    out, held = [gates[k] for k in order], True
    for g in out:
        g["state"] = "breaks" if g["broken"] else "open" if g["open"] or g["also"] else "holds"
        held = held and g["state"] == "holds"
        g["reached"] = held                             # every gate up to this one holds
    end = next((g for g in out if g["state"] != "holds"), None)
    past = [g for g in out if g["reached"]]
    left = [x for g in out for x in g["open"] + g["broken"]]
    return {"gates": out, "until": past[-1]["key"] if past else None, "expiry": end["key"] if end else None, "when": end["when"] if end else "", "dated": end["dated"] if end else "",
            "ready": end is None, "open": len(left), "openPoints": sum(1 for x in left if "point" in x), "told": any(r["state"] in ("tied", "answered") or r["breaks"] for r in rows),
            "deploy": [i for i, p in enumerate(points) if p.get("state") == "deploy"], "unstated": [i for i, p in enumerate(points) if p.get("state") == "none"],
            "dates": know["horizon"]["dates"], "about": know["horizon"]["about"]}


def _n(n, one, many):
    return f"{n} {one if n == 1 else many}"


def left_line(g):
    """What is left at one gate, in words: the changes without an answer that holds, and the points still to check."""
    points = sum(1 for x in g["open"] if "point" in x)
    changes = len(g["open"]) - points + len(g["broken"])
    return " and ".join(([_n(changes, "change", "changes") + " without an answer that holds"] if changes or not points else [])
                        + ([_n(points, "point", "points") + " the project itself still has to check"] if points else []))


def aside(run):
    """The points that set no expiry date and still have to be read: one sentence for each kind, or nothing."""
    h, titles = run["horizon"], lambda ids: "; ".join(run["points"][i]["title"] for i in ids[:3]) + (f"; and {len(ids) - 3} more" if len(ids) > 3 else "")
    out = []
    if h["deploy"]:
        out.append(f"Before the deploy, {_n(len(h['deploy']), 'point is', 'points are')} still to check: {titles(h['deploy'])}")
    if h["unstated"]:
        unread = any(run["points"][i].get("unread") for i in h["unstated"])
        out.append(f"{_n(len(h['unstated']), 'point of the fork-exposure document has', 'points of the fork-exposure document have')} no state written{' that can be read' if unread else ''}, "
                   f"so nobody can tell from it whether {'it is' if len(h['unstated']) == 1 else 'they are'} settled: {titles(h['unstated'])}")
    return out


def expiry_line(run):
    """One sentence for a terminal or a report: how far the contracts are shown to hold. What sets no date follows it."""
    h, name = run["horizon"], {f["key"]: f.get("name", f["key"]) for f in run["forks"]}
    tail = "".join(". " + x for x in aside(run))
    if h["ready"]:
        return "Expiry date: none. Every upgrade to the end of the roadmap is answered: ready for ossification" + tail
    g = next(g for g in h["gates"] if g["key"] == h["expiry"])
    what = left_line(g)
    if h["until"] is None:                              # what is live today is the first gate
        n, points = len(g["open"]) + len(g["broken"]), any("point" in x for x in g["open"])
        return "Expiry date: none yet, because " + (f"what is live today has {what}" if points else "a change that is live today has no answer that holds" if n == 1
                                                    else f"{n} changes that are live today have no answer that holds") + tail
    return (f"Expiry date: {name.get(g['key'], g['key'])}" + (f" ({g['when']})" if g["when"] else "")
            + f". Every change {'that is live today' if h['until'] == h['gates'][0]['key'] else 'up to ' + name.get(h['until'], h['until'])} is answered; "
            + f"{name.get(g['key'], g['key'])} has {what}") + tail


def self_check():
    """The registry and the knowledge agree: every mechanism has rows, every rule number exists, every check id exists."""
    know = json.loads(_read(KNOW))
    reg = json.loads(_read(REGISTRY) or "{}")
    rows = row_keys([dict(r) for r in reg.get("rows", [])])
    problems = []
    keys = [r["key"] for r in rows]
    if len(keys) != len(set(keys)):
        problems.append("two registry rows share a key: " + ", ".join(sorted({k for k in keys if keys.count(k) > 1})))
    rr = rules()
    checks = {c["id"] for c in json.loads(_read(os.path.join(APP, "knowledge", "checks.json")))["rules"]}
    eips = {r["eip"] for r in rows if r.get("eip")}
    for m in know["mechanisms"]:
        for n in m.get("rules", []):
            if str(n) not in rr:
                problems.append(f"mechanism {m['id']}: no fork-proof rule {n}")
        for c in m.get("checks", []):
            if c not in checks:
                problems.append(f"mechanism {m['id']}: no check {c}")
        for e in m.get("eips", []):
            if e not in eips:
                problems.append(f"mechanism {m['id']}: EIP-{e} is in no row of the registry")
        for k in m["features"]:
            if k not in know["features"]:
                problems.append(f"mechanism {m['id']}: no feature `{k}`")
    forks = {r["fork"] for r in rows}
    for f in know["forks"]:
        if f["key"] not in forks:
            problems.append(f"fork `{f['key']}` has no row in the registry")
        if f.get("doc") and not os.path.exists(os.path.join(SKILL, f["doc"])):
            problems.append(f"fork `{f['key']}`: {f['doc']} does not exist")
    return problems
