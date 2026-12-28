"""What the contracts publish about a person beyond what the call already shows, field by field.

A transaction is public: who called, every argument, every token that moved. An event adds something only when one of its
fields carries more than that. This module follows each field of each `emit` back to where its value comes from, seen from
the function somebody called, and calls it public anyway when that is

    the caller, an argument of the call, a constant, a value of the block or of the transaction;
    an amount or an address that a token's own transfer of the same call shows;
    a stored value that a public function hands to anybody who asks, or that an earlier event carried when it was written;
    a number the contract keeps once, for everybody: it is about no person;
    the answer of another contract's read function;
    or a value worked out from those alone.

What is left is named. An address, a text or a number kept for one person, that no public function returns and no event
carried before, ADDS something about that person. A value that rests on something this reader cannot place is not decided,
with the line. A function that returns a value only under a condition somebody can set (`if (!shared[id]) return ""`) does
not make the value public.

What it cannot see: whether an address named in an argument is a person, and what somebody learns by putting two events
together. A stored value is never secret on a public chain: anybody can read the storage. The question here is what the
contracts themselves write out for everybody.
"""
import origin
import sides

WHY = {"caller": "whoever called", "argument": "an argument of the call", "constant": "a constant", "block": "a value of the block or of the transaction",
       "paid": "what a token's own transfer of the same call shows", "view": "a stored value that a public function returns",
       "told": "a stored value that an event carried when it was written", "total": "a number kept once for the whole contract",
       "outside": "the answer of another contract's read function"}


# ── while the index is built ──
def read(s):
    """{"events", "fields", "why": {reason: fields}, "rows": [...]}: one row for each field that is not public anyway."""
    rows, state, events = {}, {}, {}
    for cid, fid in s.doors:
        door = None
        for t in s.acts(fid):
            if t[0] == "more":
                rows.setdefault(("", "", s.short(cid, fid)), _row(s, "stuck", t, "", "", s.short(cid, fid), "this function reaches more code than the reader keeps"))
            if t[0] == "asm" and any(o.startswith("log") for o in t[5]):
                at = s.spot(t[1], t[2])
                rows.setdefault(("log", at[0], at[1]), _row(s, "stuck", t, "", "", s.short(cid, fid), "an event written in assembly: its fields have no names to follow"))
            if t[0] == "lost" or t[0] == "emit" and t[4] not in s.event:
                at = s.spot(t[1], t[2])
                rows.setdefault(("lost", at[0], at[1]), _row(s, "stuck", t, "", "", s.short(cid, fid),
                                                             "the trees of the compiler do not hold the " + ("event it names" if t[0] == "emit" else f"code of `{t[4]}`, so what it publishes is not read")))
            if t[0] != "emit" or t[4] not in s.event:
                continue
            door = door or _door(s, fid)
            ev = s.event[t[4]]
            events[t[4]] = ev["name"]
            for p, v in zip((ev.get("parameters") or {}).get("parameters") or [], t[5]):
                key = (t[4], p["id"])
                bad, good = _judge(s, v, door)
                state.setdefault(key, set()).update(good)
                for verdict, why, x in bad:
                    old = rows.get(key)
                    if old is None or old["verdict"] == "stuck" and verdict == "adds":
                        rows[key] = _row(s, verdict, t, ev["name"], p.get("name") or "", s.short(cid, fid), why, x)
                    if len(rows[key]["calls"]) < 12 and s.short(cid, fid) not in rows[key]["calls"]:
                        rows[key]["calls"].append(s.short(cid, fid))
    why = {}
    for key, good in state.items():
        if key not in rows:
            for g in sorted(good):
                why[g] = why.get(g, 0) + 1
    first = next((s.spot(t[1], t[2]) for _, fid in s.doors for t in s.acts(fid) if t[0] == "emit"), None)
    return {"events": len(events), "fields": len(state), "public": len([k for k in state if k not in rows]), "why": why,
            "rows": sorted(rows.values(), key=lambda r: (r["verdict"] != "adds", r["event"], r["field"])),
            "first": list(first) if first else None}


def _row(s, verdict, t, event, field, call, why, x=None):
    file, line, text = s.spot(t[1], t[2])
    out = {"verdict": verdict, "event": event, "field": field, "why": why, "file": file, "line": line, "text": text, "calls": [call]}
    if x is not None and s.N[x][0] == "un" and s.N[x][2]:
        out["at"] = [s.N[x][2], s.N[x][3]]
    return out


def _door(s, fid):
    """What the call itself shows, for one function anybody can call."""
    pays, pulls = s.moves(fid)
    kept = {}
    for t in s.acts(fid):
        if t[0] == "set" and isinstance(s.N[t[4]][1], tuple) and s.N[t[4]][1][0] == "t":
            kept.setdefault(s.N[t[4]][1][1], []).append(t[6])
    return {"paid": {x for t in pays + pulls if t[3] for x in t[5:-1]}, "params": {p["id"] for p in s.params(fid)}, "kept": kept, "in": frozenset()}


def _judge(s, n, door, depth=0):
    """([(verdict, why, the leaf)] of what is not public anyway, {the reasons of what is})."""
    t = s.N[n]
    k = t[0]
    if n in door["paid"]:
        return [], {"paid"}
    kids = t[2] if k == "any" else [s.inner(n)] if k == "call" and depth < 10 and s.fn[t[1][0]].get("stateMutability") != "pure" else t[1] if k == "tup" else \
        [x for x in t[1:3] if x is not None] if k == "arr" else [x for _, x in t[2]] + ([t[1]] if t[1] is not None else []) if k == "st" else None
    bad, good = [], set()
    if kids is not None:
        for x in kids:
            b, g = _judge(s, x, door, depth + 1)
            bad += b
            good |= g
        return bad, good
    asis = k in ("s", "p", "caller", "tl")                       # the value itself, or something worked out from its leaves
    for x in s.leaves(n):
        verdict, why = _leaf(s, x, door, asis, depth)
        if verdict == "ok":
            good.add(why)
        else:
            bad.append((verdict, why, x))
    return bad, good


def _leaf(s, x, door, asis, depth):
    t = s.N[x]
    k = t[0]
    if k == "caller":
        return "ok", "caller"
    if k == "p":
        return ("ok", "argument") if t[1] in door["params"] else ("stuck", f"it holds `{s.show(x)}`, an argument the reader could not follow to the call")
    if k in ("c", "this", "rec"):
        return "ok", "constant"
    if k == "env":
        return "ok", "block"
    if k == "ext":
        return ("ok", "outside") if t[3] else ("stuck", f"it holds what another contract answered in the call (`{t[1]}`), and only that contract shows what the answer says about a person")
    if k == "tl":
        if t[1] in door["in"]:
            return "ok", "constant"                             # what stood there before, put back: judged where it was put first
        got = door["kept"].get(t[1])
        if not got:
            return "stuck", "it holds a value kept for the length of the transaction, and the reader did not find what was put there"
        bad = [b for v in got for b in _judge(s, v, dict(door, **{"in": door["in"] | {t[1]}}), depth)[0]]
        return bad[0][:2] if bad else ("ok", "argument")
    if k != "s":
        return "stuck", f"it rests on {t[1]}"
    by = s.shown_by(x)
    if by and by[0][2] is None:
        return "ok", "view"
    if s.told(x) is not None:
        return "ok", "told"
    kind = s.type_at(t[1], t[2])
    if not t[3] and s.number_type(kind):
        return "ok", "total"
    name = s.brief(x)
    if by:
        when = s.show(by[0][2])
        when = when[1:-1] if s.N[by[0][2]][0] == "op" and when[:1] + when[-1:] == "()" else when
        return "stuck", f"it holds `{name}`, which `{s.nm(by[0][1])}` returns only under a condition: `{when[:90]}`"
    if kind is None or not asis:
        return "stuck", f"it is worked out from `{name}`, which no public function returns" if kind is not None else f"it rests on `{name}`, a stored value whose type the reader does not know"
    if not _person(s, t, kind):
        return "stuck", f"it is `{name}`, which no public function returns, and the code does not say whether that is about a person"
    return "adds", f"it is `{name}`, a stored value that no public function returns and no event carried when it was written"


def _person(s, t, kind):
    """Is a stored value one about a person? An address (but not one the code declares as a contract) and a text are; a
    number and a packed word are when they are kept under somebody's address."""
    what = s.kind_of(kind)[0]
    if what == "contract":
        return False
    if (s.abi(kind) or "") in ("address", "string", "bytes"):
        return True
    root = (s.var.get(t[1]) or {}).get("typeName") if isinstance(t[1], int) else s.slot_type.get(t[1])
    at, under = root, []
    for i, m in enumerate(t[2]):
        k, r, of = s.kind_of(at)
        if m == "[]":
            if k == "mapping" and s.kind_of(at.get("keyType"))[0] != "contract" and (t[1], t[2][:i + 1]) not in s.things():
                under.append(s.abi(at.get("keyType")))
            at = of
        else:
            at = next((x.get("typeName") for x in (s.struct.get(r) or {}).get("members", []) if x.get("name") == m), None)
    return "address" in under


# ── the answer ──
def run(index, dep):
    """The answer to "What it publishes", from what `read` kept with the index."""
    d = (index.get("sides") or {}).get("publishes")
    if d is None:
        why = sides.stopped(index)
        return {"answer": "unknown", "text": why, "from": "code", "proof": origin.stuck("", 0, why), "items": []}
    rows, n, m = d["rows"], d["events"], d["fields"]
    adds, open_ = [r for r in rows if r["verdict"] == "adds"], [r for r in rows if r["verdict"] == "stuck"]
    items = [{"event": r["event"], "field": r["field"], "verdict": r["verdict"], "why": r["why"], "file": r["file"], "line": r["line"], "text": r["text"], "calls": r["calls"],
              "at": r.get("at")} for r in rows]
    if not m and not rows:
        return {"answer": "yes", "text": "The contracts publish no event, so they add nothing to what a transaction already shows.", "from": "code",
                "proof": None, "items": []}
    fields = lambda k: f"{k} field{'' if k == 1 else 's'}"
    count = f"{n} event{'' if n == 1 else 's'} with {fields(m)}"
    known = sorted(d["why"].items(), key=lambda kv: -kv[1])
    if not rows:
        lines = [origin.line(d["first"][0], d["first"][1], f"{fields(k)} of {m} hold {WHY[w]}" if k != 1 else f"1 field of {m} holds {WHY[w]}", d["first"][2]) for w, k in known]
        return {"answer": "yes", "text": f"The events publish nothing beyond what the calls already show. Read: {count}.", "from": "code",
                "proof": origin.proved("Every field of every event is public before the event says it.", lines), "items": []}
    names = lambda rs: ", ".join(f"`{r['event']}.{r['field']}`" if r["event"] else f"`{r['calls'][0]}`" for r in rs[:4]) + (f" and {len(rs) - 4} more" if len(rs) > 4 else "")
    if adds:
        text = f"{len(adds)} of the {fields(m)} the events carry say something the call does not show: {names(adds)}." if len(adds) != 1 else \
            f"1 of the {fields(m)} the events carry says something the call does not show: {names(adds)}."
        if open_:
            text += f" {len(open_)} more could not be decided."
        return {"answer": "partly", "text": text, "from": "code",
                "proof": origin.proved("These fields hold a stored value that nothing else publishes.", [origin.line(r["file"], r["line"], f"`{r['event']}.{r['field']}`: {r['why']}", r["text"]) for r in adds]),
                "items": items}
    r = open_[0]
    at = r.get("at") or [r["file"], r["line"]]
    return {"answer": "unknown", "text": f"{d['public']} of the {fields(m)} the {n} events carry are public anyway. Not decided: {names(open_)}.", "from": "code",
            "proof": origin.stuck(at[0], at[1], f"`{r['event']}.{r['field']}`: {r['why']}." if r["event"] else r["why"] + ".", r["text"] if at[0] == r["file"] and at[1] == r["line"] else ""), "items": items}
