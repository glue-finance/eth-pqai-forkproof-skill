"""The Forks page: Ethereum's coming changes, tied to the functions of a project they touch.

What is read:
  <skill>/data/roadmap/eips.json                the registry: one row per EIP, box or feature of every upgrade, with its
                                                level, the date it was read, what a deployed contract sees and how a
                                                test can answer it
  <skill>/references/forks/roadmap.md           the dated snapshot of each upgrade, and what does not change
  <skill>/references/forks/forkproof-rules.md   the fifteen rules (Rule, Why, Smell, Instead)
  <skill>/app/knowledge/mechanisms.json         the upgrades in order, and the mechanisms that tie a row to code
  <project>/test/roadmap/ties.json              the project's own answers: which of its tests answers which row
  <project>/<its own registry>                  a project that follows the roadmap itself names its registry in
                                                .forkproof/config.json (`"registry": "test/fixtures/roadmap/eips.json"`):
                                                the same rows, read in place of the skill's, and a row may name the
                                                tests that answer it (`tests`, `existing`), which ties it
  <project>/audit/FORK-EXPOSURE.md              where the project says it stands (read by docs.py)

Every function gets the features a change can touch, from the facts the indexer read in its code and in the code it
reaches. A registry row touches the project when one of its mechanisms names a feature some function has.

Nothing here knows the future. A row says what its source said on the day it was read; the page shows that day.
"""
import json
import os
import re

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
    cfg = project._read_json(os.path.join(project.root, ".forkproof", "config.json")) or {}
    return os.path.join(project.root, cfg.get("ties", os.path.join(project.test or "test", "roadmap", "ties.json")))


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


def features(index):
    """{function id: {feature: "own" | "reach"}} for the project's own code."""
    fns, out = index["functions"], {}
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
            if fx and fx["reads"]:
                reach.add("reads")
        x = {k: "own" for k in own}
        for k in reach - own:
            x[k] = "reach"
        if x:
            out[fid] = x
    return out


def run(index, project, docs=None, hits=None):
    know = json.loads(_read(KNOW))
    base = json.loads(_read(REGISTRY) or "{}")
    rpath = registry_path(project)
    own = rpath != REGISTRY                     # the project keeps its own registry: its rows, its dates, its tests
    reg = json.loads(_read(rpath) or "{}") if own else base
    rows = row_keys([dict(r) for r in reg.get("rows", [])])
    mech = know["mechanisms"]
    fns = index["functions"]
    feats = features(index)
    entry_ids = [fid for fid, f in fns.items() if f.get("entry") and f["where"] == "src" and f["contractKind"] != "interface"]

    # each mechanism: the functions that have one of its features, and the entry points that reach one
    for m in mech:
        want = set(m["features"])
        m["fns"] = sorted(int(fid) for fid, x in feats.items() if any(x.get(k) == "own" for k in want))
        m["entries"] = sorted(int(fid) for fid in entry_ids if want & set(feats.get(fid, {})))
        m["rows"] = []
        m["hits"] = sorted({h["key"] for h in (hits or []) if h["rule"] in m.get("checks", [])})

    # the project's own answers
    tpath = ties_path(project)
    ties_doc = project._read_json(tpath) or {}
    ties = ties_doc.get("rows", {})
    mech_ties = ties_doc.get("mechanisms", {})
    test_ids = {}
    for t in index.get("tests", []):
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
        if own and not r.get("test") and str(r.get("limit") or "").strip(" -—"):
            r["test"] = "What the test engine cannot show: " + str(r["limit"])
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
    summary = {
        "rows": len(rows), "states": total,
        "scheduled": len(sched),
        "scheduledOwed": sum(1 for r in sched if r["state"] in ("owed", "read")),
        "scheduledAnswered": sum(1 for r in sched if r["state"] in ("tied", "answered")),
        "scheduledUntouched": sum(1 for r in sched if r["state"] == "untouched"),
    }
    exposure = (docs or {}).get("exposure") or {}
    road = horizon(know, rows, mech, exposure, hits or [])
    # an answer the code contradicts (it breaks a rule about that change) is written, and does not hold
    unheld = {x["row"] for g in road["gates"] for x in g["open"] + g["broken"]}
    summary["scheduledOpen"] = sum(1 for r in sched if r["i"] in unheld)
    summary["scheduledHeld"] = sum(1 for r in sched if r["state"] in ("tied", "answered") and r["i"] not in unheld)
    for m in mech:
        m["points"] = [i for i, p in enumerate(exposure.get("points", [])) if set(p.get("eips", [])) & set(m.get("eips", []))]
    return {
        "refreshed": reg.get("refreshed"), "checked": checked.group(1) if checked else reg.get("refreshed"),
        "source": reg.get("source", ""), "levels": reg.get("levels") or base.get("levels", {}), "kinds": reg.get("kinds") or base.get("kinds", {}),
        "registry": os.path.relpath(rpath, project.root) if own else "",
        "forks": forks, "rows": rows, "mechanisms": mech, "featureNames": know["features"], "features": feats,
        "rules": rules(), "unchanged": unchanged, "summary": summary, "horizon": road,
        "ties": {"file": os.path.relpath(tpath, project.root), "exists": os.path.exists(tpath), "unknownKeys": unknown_keys,
                 "missingTests": missing_tests, "count": len(ties)},
    }


def horizon(know, rows, mech, exposure, hits):
    """How far along Ethereum's roadmap the contracts are shown to hold: the first upgrade that is not answered is
    their expiry date, and a project that answers every one, to the end of the roadmap, is ready for ossification.

    A gate is open when a change of it touches the code and has no answer, when the project's own FORK-EXPOSURE.md
    says a point about it is still to check, or when the code breaks a rule about what the change touches and nobody
    answered that. It is broken when the project says so (`"breaks": true` in its ties file).

    This counts answers. It is no proof that a contract has no bug, and no promise about a roadmap that moves."""
    gates, order = {}, []
    for f in know["forks"]:
        g = f.get("gate", f["key"])
        if g not in gates:
            last = know["horizon"]["last"] if g == know["horizon"]["last"]["key"] else {}
            gates[g] = {"key": g, "forks": [], "when": last.get("when", f.get("when", "")), "dated": last.get("dated", f.get("dated", "")), "touch": 0, "answered": 0, "open": [], "broken": []}
            order.append(g)
        gates[g]["forks"].append(f["key"])
    of = {k: g for g in gates.values() for k in g["forks"]}
    weak = {e: p.get("title", "") for p in exposure.get("points", []) if p.get("state") != "fine" for e in p.get("eips", [])}
    failing = {h["key"]: h["rule"] for h in hits if h["sev"] == "fail" and not (h.get("answer") and not h["answer"].get("stale") and h["answer"].get("state") == "ok")}
    broken_rule = {m["id"]: failing[k] for m in mech for k in m["hits"] if k in failing}
    for r in rows:
        g = of.get(r["fork"], gates[know["horizon"]["last"]["key"]])
        if r["state"] in ("nothing", "untouched"):
            continue
        g["touch"] += 1
        why = ""
        if r["breaks"]:
            g["broken"].append({"row": r["i"], "why": r["note"] or "the project says that this change breaks it"})
            continue
        if r["state"] == "owed":
            why = "it touches this code and has no answer"
        elif r["state"] == "read":
            why = "to be read by hand"
        elif r.get("eip") in weak:
            why = "the project still has to check: " + weak[r["eip"]]
        elif r["firm"] in ("live", "scheduled") and any(m in broken_rule for m in r["mech"]):
            why = "the code breaks " + next(broken_rule[m] for m in r["mech"] if m in broken_rule) + ", a rule about what this changes"
        if why:
            g["open"].append({"row": r["i"], "why": why})
        else:
            g["answered"] += 1
    out, held = [gates[k] for k in order], True
    for g in out:
        g["state"] = "breaks" if g["broken"] else "open" if g["open"] else "holds"
        held = held and g["state"] == "holds"
        g["reached"] = held                             # every gate up to this one holds
    end = next((g for g in out if g["state"] != "holds"), None)
    past = [g for g in out if g["reached"]]
    return {"gates": out, "until": past[-1]["key"] if past else None, "expiry": end["key"] if end else None, "when": end["when"] if end else "", "dated": end["dated"] if end else "",
            "ready": end is None, "open": sum(len(g["open"]) + len(g["broken"]) for g in out), "dates": know["horizon"]["dates"], "about": know["horizon"]["about"]}


def expiry_line(run):
    """One sentence for a terminal or a report: how far the contracts are shown to hold."""
    h, name = run["horizon"], {f["key"]: f.get("name", f["key"]) for f in run["forks"]}
    if h["ready"]:
        return "Expiry date: none. Every upgrade to the end of the roadmap is answered: ready for ossification"
    g = next(g for g in h["gates"] if g["key"] == h["expiry"])
    n = len(g["open"]) + len(g["broken"])
    what = f"{n} change{'s' if n != 1 else ''} without an answer that holds"
    if h["until"] is None:
        first = "a change that is live today" if g is h["gates"][0] and n == 1 else f"{n} changes that are live today" if g is h["gates"][0] else ""
        return ("Expiry date: none yet, because " + (f"{first} {'has' if n == 1 else 'have'} no answer that holds" if first
                                                     else f"{name.get(g['key'], g['key'])}, the next upgrade, has {what}"))
    return (f"Expiry date: {name.get(g['key'], g['key'])}" + (f" ({g['when']})" if g["when"] else "")
            + f". Every change up to {name.get(h['until'], h['until'])} is answered; {name.get(g['key'], g['key'])} has {what}")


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
