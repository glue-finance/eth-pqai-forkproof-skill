"""Who answered each place an audit check marked, and which places wait for one answer together.

checks.py finds the places; settled.py writes on each one what the code itself decides. This file puts the two together with
the answers written in `.forkproof/review.json`, so that the page, the gate and the report say the same of every place:

  proof     (`origin.proved`)  every line of the place is settled by the code
  stuck     (`origin.stuck`)   one line is not, and this is where the reader stopped
  answer                       what somebody wrote. It is kept and shown whatever the code proves, and a written "it is an issue" stays
                               an issue
  noteWhy   (`origin.proved`)  the place is no question: nothing outside can pay on what it answers (texts.py)
  wait                         the key of the one question this place waits for, together with others
  from                         who settled it: `code`, or the writer (`ai`, `builder`); empty while it waits

One question per cause. Thirty places can wait for one thing the reader cannot see: whether one function refuses a second
entry, or whether one multiply-then-divide keeps its word. It is asked once, in `asks`, and one answer settles them all. It is
kept beside the other answers, with a hash of the function in question, of every function of the project that one runs and, for
a lock, of the list of entry points that do without it: when any of these changes, the answer is out of date for the whole
group, and it is asked again. A place that has an answer of its own keeps it, and no longer waits.

A written "it is right here" settles a place that is only marked to be read. It never settles a place that breaks a rule: the
code still breaks it, so the place stays a broken rule, with the reason beside it (`excused`), it is counted and named as that
on the page and in the gate, and the answer to "Audit checks" stays under yes until the code changes.
"""
import hashlib
import re

import origin

# the two causes the reader can name: the rule a question goes by in the gate, and its words
ASK = {"lock": "LOCK", "helper": "HELPER"}


def settle(hits, index, answers):
    """Write on every hit who answered it, and return `asks`: the questions several places wait for together."""
    fns, groups = index["functions"], {}
    for h in hits:
        parts = h.pop("parts", [])
        a = h.get("answer")
        said = valid(a, "ok", "issue")
        open_ = [p for p in parts if not (p[1] and p[1]["decided"])]
        if parts and not open_:
            h["proof"] = joined(parts)
            if h["sev"] == "fail" and not valid(a, "issue"):
                h["marked"], h["sev"] = "fail", "look"          # the check says a rule is broken here, and the code shows that it is not
        elif open_:
            first = next((p[1] for p in open_ if p[1]), None)
            if first:
                h["stuck"] = dict(first, settled=len(parts) - len(open_), of=len(parts)) if len(parts) > 1 else first
            fn = fns.get(str(h["fn"])) if h["fn"] is not None else None
            if fn and fn.get("answersText") and h["sev"] == "look" and not valid(a, "issue"):
                h["sev"], h["noteWhy"] = "note", fn["answersText"]
            causes = {repr(sorted(p[2]["ids"])) for p in open_ if p[2]}
            if h["sev"] == "look" and len(causes) == 1 and all(p[2] for p in open_):
                c = next(p[2] for p in open_)
                g = groups.setdefault((c["kind"], tuple(sorted(c["ids"]))), {"kind": c["kind"], "ids": c["ids"], "hits": [], "under": set(), "without": set(), "views": set()})
                g["hits"].append(h)
                for p in open_:
                    for k in ("under", "without", "views"):
                        g[k].update(p[2].get(k, ()))
        h["from"] = "code" if h.get("proof") and not valid(a, "issue") else origin.written(a) if said else ""
        if excused(h):
            h["excused"] = True                                 # a broken rule with a written reason: named as that, never as fine
    out = []
    for g in groups.values():
        if len(g["hits"]) > 1:
            out.append(ask(g, fns, answers))
    out.sort(key=lambda x: (x["file"], x["line"]))
    return out


def ask(g, fns, answers):
    """One question for several places: its key, its words, the places, and the answer when there is one."""
    them = [fns[str(i)] for i in g["ids"]]
    f = them[0]
    key = ASK[g["kind"]] + "|" + "+".join(x["key"] for x in them)
    listed = {k: sorted(fns[str(i)]["short"] for i in g[k]) for k in ("under", "without", "views")}
    q = {"key": key, "rule": ASK[g["kind"]], "kind": g["kind"], "sev": "look", "fn": f["id"], "short": " + ".join(x["short"] for x in them), "contract": f["contract"],
         "file": f["file"], "line": f["line"], "fns": [x["id"] for x in them], "places": [h["key"] for h in g["hits"]],
         "rules": sorted({h["rule"] for h in g["hits"]}), "hash": hash_of(g, them, fns), "from": ""}
    q.update({k: v for k, v in listed.items() if v})
    name = " and ".join(f"`{x['short']}`" for x in them)
    n = len(g["hits"])
    if g["kind"] == "lock":
        q["asks"] = f"Does {name} refuse a second entry while the first call still runs?" if len(them) == 1 else \
            f"Do {name}, which the same entry points begin with, refuse a second entry while the first call still runs?"
        q["why"] = (f"{n} places write a stored value after a call that leaves the contract, and {'every' if not listed['without'] else 'nearly every'} entry point that reaches them begins with "
                    f"{name}. The reader did not find the refusal in the project's own code. When code called in the middle cannot come back, {'both' if n == 2 else f'all {n}'} places are right.")
        if listed["without"]:
            q["why"] += " " + some(listed["without"]) + (" reaches" if len(listed["without"]) == 1 else " reach") + " one of the places without it, and what refuses there was not read."
        if listed["views"]:
            q["why"] += f" {some(listed['views'])} {'answers' if len(listed['views']) == 1 else 'answer'} one of these values to anybody, also in the middle of a call, and whether somebody pays on it then was not read."
    else:
        q["asks"] = f"Does {name} never answer more than a \u00d7 b \u00f7 d, rounded up, for its three arguments a, b and d?"
        q["why"] = (f"{n} places are settled once that is so: the reader followed every other step, and cannot follow the arithmetic inside {name}. A test of the function against "
                    "whole numbers of any size answers it.")
    a = answers.get(key)
    if isinstance(a, dict):
        q["answer"] = told(a, q["hash"])
        if valid(q["answer"], "ok", "issue"):
            q["from"] = origin.written(a)
    for h in g["hits"]:
        h["wait"] = key
        if not h["from"] and q["from"]:
            h["from"], h["together"] = q["from"], q["answer"]["state"]
    return q


def some(names, most=4):
    return ", ".join(f"`{x}`" for x in names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


def hash_of(g, them, fns):
    """What an answer about a cause is tied to."""
    h = hashlib.sha256()
    runs = {i for x in them for i in [x["id"]] + list((x.get("reach") or {}).get("ids", []))}
    for r in sorted((fns[str(i)] for i in runs if str(i) in fns), key=lambda r: r["key"]):
        h.update(f"{r['key']}={r['hash']};".encode("utf-8"))
    for k in ("without", "views") if g["kind"] == "lock" else ():
        h.update((k + "=" + ",".join(sorted(fns[str(i)]["key"] for i in g[k])) + ";").encode("utf-8"))
    return h.hexdigest()[:16]


def joined(parts):
    """The proof of a place that is several lines: every line's own proof, together."""
    says, lines = [], []
    for ln, p, _ in parts:
        if p["says"] not in [s for _, s in says]:
            says.append((ln, p["says"]))
        lines += [x for x in p["lines"] if x not in lines]
    return origin.proved(says[0][1] if len(says) == 1 else " ".join(f"Line {ln}: {s}" for ln, s in says), lines)


def told(a, hash_):
    """An answer as it is kept, with whether the code it was written about has changed since."""
    return {"state": a.get("state", ""), "note": a.get("note", ""), "at": a.get("at", ""), "by": a.get("by", ""), "from": origin.written(a), "stale": bool(hash_) and a.get("hash", "") != hash_}


def valid(a, *states):
    return bool(a) and a.get("state") in states and not a.get("stale")


def excused(h):
    """Does this place break a rule, with a written reason why it stays? It waits for nobody, and it is no "fine" either."""
    return h["sev"] == "fail" and valid(h.get("answer"), "ok")


def sentence(note):
    """Is a written reason a whole sentence: words enough to say what was read and what it showed? (A script written without spaces
    between its words is counted by its signs.)"""
    words = re.findall(r"[^\W\d_][\w'’.]*", str(note or ""))
    return len(words) >= 5 or len(re.findall(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]", str(note or ""))) >= 10


def settled(h):
    """Does this place wait for nobody? A place that breaks a rule waits until somebody wrote why it stays (`excused`: it still
    counts as a broken rule); one recorded as an issue still waits. A place to read waits until the code settled it, or it has an
    answer, "right" or "an issue", of its own or together with the others that wait for the same thing."""
    a = h.get("answer")
    if h["sev"] == "note" or valid(a, "ok"):
        return True
    if h["sev"] == "fail":
        return False
    return valid(a, "issue") or bool(h.get("proof")) or bool(h.get("together"))


def waiting(hits, asks=()):
    """The questions that still wait for a person, as two lists: the places that break a rule, and what is left to read. Places
    that wait for one thing together are one question: `asks` holds its words, and without `asks` the first of the places
    stands for it, so that every count is the same."""
    by, seen, looks = {q["key"]: q for q in asks}, set(), []
    for h in hits:
        if h["sev"] != "look" or settled(h):
            continue
        k = h.get("wait")
        if k is None or k not in seen:
            looks.append(by.get(k, h))
        seen.add(k)
    return [h for h in hits if h["sev"] == "fail" and not settled(h)], looks


def counts(hits, asks):
    """How many places there are, and who settled each. `answered` counts the places somebody wrote an answer for, whatever
    the code proves besides; `proved` the places the code settles, and `provedAlone` those of them nobody wrote about; `excused`
    the places that break a rule and have a written reason."""
    asked = [h for h in hits if h["sev"] in ("fail", "look")]
    written = [h for h in asked if valid(h.get("answer"), "ok", "issue")]
    proved = [h for h in asked if h["from"] == "code"]
    fails, looks = waiting(hits, asks)
    return {"open": len(fails) + len(looks), "answered": len(written), "proved": len(proved), "provedAlone": sum(1 for h in proved if h not in written),
            "grouped": sum(1 for h in asked if h.get("together") and not h.get("proof") and h not in written),
            "waiting": sum(1 for h in asked if not settled(h)), "excused": sum(1 for h in asked if excused(h)), "asks": len(asks)}
