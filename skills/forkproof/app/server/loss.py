"""What the contracts state as the largest loss: the limits the code itself puts on what one bug could cost.

A limit is a comparison that ends in a refusal, on a call that takes value in or pays value out, where one side is a total
that this very call raises (or what the contract holds, asked from the token or the market it rests in) and the other side
is a maximum: a constant, or a stored number that only a key can move. Two shapes are read: `total + amount > most`, and
the room left, `most - total`, that the amount must fit into.

It is said, not counted, when it is a limit for one account (one person can open many), when the maximum is what other
people put in (a check that the money is there is no limit), when the compared number counts something else than the value
the call moves, and when no refusal follows. A variable named "cap" that no line compares is nothing at all.

For a stored maximum the module finds every call that writes it, and whether a refusal bounds the new value: a cap that a
key can raise as far as it likes is said as that. "Kept apart" is a third thing, and only said: what a person puts in is
booked under their own entry and a way out debits the caller's own, but all of it rests in one contract, so a bug in that
contract is not limited by it.

What it cannot see: a limit another contract enforces, and a limit written in assembly.
"""
import re

import origin
import sides

NONE = "No limit was found: one bug could cost everything the contract holds."
TIME = ("block.timestamp", "block.number")


# ── while the index is built ──
def read(s):
    """{"in": [the calls that take value], "out": [the calls that pay], "limits": [...], "apart": [...]}."""
    ways = {"in": {}, "out": {}}
    limits, apart = {}, {}
    for cid, fid in s.doors:
        if s.fn[fid].get("kind") == "constructor":
            continue
        pays, pulls = s.moves(fid)
        coin = s.mk("env", "msg.value")
        paid_in = s.fn[fid].get("stateMutability") == "payable" and (s.fn[fid].get("kind") == "receive" or
                                                                     any(coin in s.inside(x) for t in s.acts(fid) if t[0] != "set" or not s.passing(t[4]) for x in _uses(t)))
        taken = [t[7] for t in pulls if not s.is_this(t[5])] + ([coin] if paid_in else [])
        given = [t[6] for t in pays if not s.is_this(t[5])]
        for flow, amounts in (("in", taken), ("out", given)):
            if amounts:
                ways[flow][fid] = s.short(cid, fid)
                for lim in _limits(s, fid, flow, amounts):
                    lim["calls"] = [fid]
                    key = (flow, lim["file"], lim["line"], lim["stock"], lim["most"]["text"])
                    if key in limits:
                        if fid not in limits[key]["calls"]:
                            limits[key]["calls"].append(fid)
                    else:
                        limits[key] = lim
        for row in _apart(s, fid, taken, given):
            apart.setdefault((row["flow"], row["var"], row["place"]), dict(row, calls=[]))["calls"].append(fid)
    both = [k[1:] for k in apart if k[0] == "in" and ("out",) + k[1:] in apart]
    lost = {(s.short(cid, fid), t[4]): list(s.spot(t[1], t[2])) for cid, fid in s.doors for t in s.acts(fid) if t[0] == "lost"}
    return {"lost": [[n, x] + at for (n, x), at in lost.items()][:20], "in": [[f, n] for f, n in ways["in"].items()], "out": [[f, n] for f, n in ways["out"].items()],
            "limits": list(limits.values()),
            "apart": [{"place": k[1], "in": apart[("in",) + k]["calls"], "out": apart[("out",) + k]["calls"], "at": apart[("out",) + k]["at"], "atIn": apart[("in",) + k]["at"]} for k in both]}


def _amount(s, amounts):
    """A test: does a value rest on the amounts a call moves?"""
    names = {p for a in amounts for p, how in s.given(a) if "k" not in how and "x" not in how}

    def rests(n):
        if any("k" not in how and p in names for p, how in s.given(n)):
            return True
        for x in s.inside(n):
            t = s.N[x]
            if x in amounts and t[0] != "c" or t[0] == "call" and t[4] and any(s.moves(g)[1] for g in t[1]):
                return True
        return False
    return rests


def _uses(t):
    """The values a fact moves or books: where the coin of a call goes. A comparison only looks at it."""
    return [t[6]] if t[0] in ("set", "pay") else [t[7]] if t[0] == "pull" else []


def _near(s, n, depth=0, minus=False):
    """What a value is a sum, a product or a share of: the parts that make it grow. The arguments of a call count, its
    inner arithmetic does not; with `minus`, what is taken away counts too."""
    t, out = s.N[n], {n}
    k = t[0]
    if depth > 12:
        return out
    if k == "any":
        kids = t[2]
    elif k == "op":
        kids = t[2] if t[1] in ("+", "*", "/") or minus and t[1] == "-" else t[2][:1] if t[1] in ("-", ">>", "<<") else t[2][1:] if t[1] == "?" else ()
    elif k == "call":
        ps = s.params(t[1][0])
        kids = [x for p, x in zip(ps, t[3]) if s.number_type(p.get("typeName"))] + ([s.inner(n)] if not t[3] or s.fn[t[1][0]].get("stateMutability") == "view" else [])
    else:
        kids = ()
    for x in kids:
        out |= _near(s, x, depth + 1, minus)
    return out


def _rooms(s, n):
    """The rooms left inside a value, `most - total`: [(most, total)], written out or through a function that subtracts."""
    out = []
    for x in _near(s, n, 0, True):
        t = s.N[x]
        if t[0] == "op" and t[1] == "-" and len(t[2]) == 2:
            out.append(t[2])
        elif t[0] == "call" and len(t[3]) == 2:
            if any(s.N[y][:2] == ("op", "-") and s.N[y][2] == t[3] for y in s.inside(s.inner(x))):
                out.append(t[3])
    return out


def _limits(s, fid, flow, amounts):
    rests = _amount(s, set(amounts))
    fs, out, seen = s.acts(fid), [], set()
    timed = lambda n: any(s.N[x][0] == "env" and s.N[x][1] in TIME for x in s.leaves(n))
    raised, set_back, spent = {}, {}, set()          # a stored total this call raises by the amount, one it writes anew, one it lowers by the amount
    exact = lambda n: all(x in amounts or s.N[x][0] == "op" and s.N[x][1] == "-" and any(s.N[y][0] == "call" and s.N[y][4] and any(s.moves(g)[1] for g in s.N[y][1]) for y in (n,))
                          for x in s.alternatives(n))
    for t in fs:
        if t[0] != "set":
            continue
        grown = [x for x in _near(s, t[6]) if s.N[x][0] == "op" and s.N[x][1] == "+" and t[4] in s.N[x][2]] if t[5] == "=" else []
        cut = [x for x in _near(s, t[6]) if s.N[x][0] == "op" and s.N[x][1] == "-" and s.N[x][2][0] == t[4]] if t[5] == "=" else []
        if (t[5] == "+" or grown) and rests(t[6]):
            added = [t[6]] if t[5] == "+" else [y for x in grown for y in s.N[x][2] if y != t[4]]
            raised[t[4]] = (t, all(exact(y) for y in added))
        elif (t[5] == "-" or cut) and rests(t[6]):
            spent.add(t[4])
        elif t[5] in ("clear", "="):
            set_back.setdefault(t[4], []).append(t[6])
    asks_time = any(t[0] == "cmp" and (timed(t[5]) or timed(t[6])) and any(s.N[x][0] == "s" for y in t[5:7] for x in _near(s, y, 0, True)) for t in fs)

    def stocks(n):
        """The totals a value grows with: what this call raises, and what other contracts say this one holds."""
        near = _near(s, n)
        got = [x for x in near if x in raised]
        return got or [x for x in near if _holds(s, x)] if flow == "in" else got

    def most(n):
        """The maximum a side stands for: its constants and stored numbers, or None when it is something else."""
        near = [x for x in _near(s, n) if s.N[x][0] not in ("op", "any", "call", "rec")]
        if not near or rests(n) or stocks(n) or any(s.N[x][0] not in ("c", "s", "env") for x in near):
            return None
        held = [x for x in near if s.N[x][0] == "s"]
        if any(not s.number_type(s.type_at(s.N[x][1], s.N[x][2])) for x in held):
            return None
        t = s.N[s.through(n)]
        if not held:
            named = t[0] == "c" and re.match(r"^[A-Za-z_]\w*$", t[1])
            if t[0] != "c" or not named and t[2] is None or isinstance(t[2], int) and t[2] < 10 ** 4:
                return None                                     # a count of things (`MAX_MARKETS = 20`) is no amount of value
        return {"text": s.brief(n) if t[0] == "s" and s.N[n][0] == "s" else s.show(n)[:120], "number": t[2] if t[0] == "c" and isinstance(t[2], int) else None, "held": held, "time": timed(n)}

    for t in fs:
        if t[0] != "cmp" or not t[7] or t[4] == "==":
            continue
        a, b = t[5], t[6]
        found = None
        for big, small in [(a, b)] if t[4] in (">", ">=") else [(b, a)] if t[4] in ("<", "<=") else []:
            m = most(small)
            if m and stocks(big):
                found = (stocks(big), m)
            elif rests(big) and not stocks(big):                 # a budget: the amount against a stored number it is then taken from
                for q in _near(s, small):
                    fills = [v for v in set_back.get(q, []) if timed(v)]
                    if q in spent and fills and not _stocked(s, q):
                        held = sorted({x for v in fills for x in _near(s, v) if s.N[x][0] == "s" and x != q and s.number_type(s.type_at(s.N[x][1], s.N[x][2]))})
                        found = ([q], {"text": s.brief(q) + ", which refills with time", "number": None, "held": held, "time": True})
        if not found and (rests(a) or rests(b)):
            for left, right in _rooms(s, a) + _rooms(s, b):
                m = most(left) if stocks(right) else None
                if m:
                    found = (stocks(right), m)
                    break
        if not found:
            continue
        them, m = found
        q = sorted(them, key=lambda x: (_whose(s, x) == "person", len(s.N[x][3]) if s.N[x][0] == "s" else 9, x))[0]
        t0 = s.N[q]
        clock = m["time"] or t0[0] == "s" and any(timed(k) for k in t0[3]) or q in set_back and asks_time
        file, line, text = s.spot(t[1], t[2])
        key = (file, line, q, m["text"])
        if key in seen:
            continue
        seen.add(key)
        out.append({"flow": flow, "file": file, "line": line, "text": text, "stock": f"`{s.brief(q)}`" if t0[0] == "s" else f"what this contract holds, read through `{t0[1] if t0[0] == 'ext' else s.nm(t0[1][0])}`",
                    "whose": _whose(s, q) if t0[0] == "s" or not any(s.N[x][3] for x in m["held"]) else "entry",
                    "counts": q not in raised or raised[q][1], "late": q in raised and not rests(a) and not rests(b) and raised[q][0][1] == t[1] and raised[q][0][2] > t[2],
                    "always": any(s.together(fid, t, x) for x in ([raised[q][0]] if q in raised else [y for y in s.moves(fid)[flow == "in"]] or [y for y in fs if y[0] == "set"])),
                    "alone": t[7] == "alone", "other": _others(s, fs, t) if t[7] != "alone" else "", "period": bool(clock),
                    "most": {"text": m["text"], "number": str(m["number"]) if m["number"] is not None else None, "held": [_held(s, x) for x in m["held"]]}})
    return out


def _holds(s, x):
    """Is this what other contracts say this one holds: a read of theirs that is asked about this contract's address?"""
    t = s.N[x]
    if t[0] == "ext":
        return bool(t[3]) and any(s.is_this(a) for a in t[4][1:])
    return t[0] == "call" and any(s.is_this(a) for a in t[3]) and any(s.N[y][0] == "ext" and s.N[y][3] for y in s.inside(s.inner(x)))


def _stocked(s, q):
    """Does any call raise this stored number by what it takes in? Then it is what the contract holds, no budget."""
    t = s.N[q]
    for door, w in s.writes_of(t[1], t[2]):
        taken = {x[7] for x in s.moves(door)[1]}
        if w[5] == "+" and taken and _amount(s, taken)(w[6]):
            return True
    return False


def _others(s, fs, t):
    """The other half of a refusal that needs two answers (`cap != 0 && total > cap`)."""
    for x in fs:
        if x[0] in ("cmp", "yes") and x[1:3] == t[1:3] and x is not t and x[-1] in ("with another", True, False):
            return f"{s.show(x[5])} {x[4]} {s.show(x[6])}"[:120] if x[0] == "cmp" else s.show(x[4])[:120]
    return "another condition"


def _whose(s, q):
    """Whose total is it: "all" of the contract's, one "entry" of a list (a market, a token), or one "person"'s."""
    t = s.N[q]
    if t[0] != "s" or not t[3]:
        return "all"
    at = [i for i, m in enumerate(t[2]) if m == "[]"]
    if all(s.N[x][0] in ("env", "c") for k in t[3] for x in s.leaves(k)):
        return "all"                                             # one entry for each day: the total of that day
    for i, k in zip(at, t[3]):
        y = s.N[s.through(k)]
        typed = s.kind_of((s.var.get(y[1]) or {}).get("typeName")) if y[0] == "p" and not y[2] else ("", None, None)
        named = s.abi((s.var.get(y[1]) or {}).get("typeName")) == "address" if y[0] == "p" and not y[2] else False
        if any(s.N[x][0] == "caller" for x in s.alternatives(k)) or named and typed[0] != "contract" and (t[1], t[2][:i + 1]) not in s.things():
            return "person"
    return "entry"


def _held(s, x, deep=0):
    """A stored maximum: its name, and every call that writes it, each with what bounds the new value. A call that only
    carries over a value kept elsewhere (`cap = pendingCap`, after a wait) names who wrote that one: `via`."""
    t = s.N[x]
    out = {"name": s.brief(x), "writers": []}
    for door, w in s.writes_of(t[1], t[2]):
        val = s.given_there(w, t[2])
        v = s.N[s.through(val)]
        bound = "a constant" if v[0] == "c" else ""
        for c in s.acts(door):
            if c[0] != "cmp" or c[7] != "alone" or c[4] == "==" or not s.together(door, c, w):
                continue
            for big, small, op in ((c[5], c[6], c[4]), (c[6], c[5], {">": "<", ">=": "<=", "<": ">", "<=": ">="}.get(c[4], c[4]))):
                if op in (">", ">=") and (big == val or s.through(big) == s.through(val)):
                    z = s.N[s.through(small)]
                    if z[0] == "c":
                        bound = f"at most `{z[1]}`"
                    elif z[0] == "s" and z[1:3] == t[1:3]:
                        bound = "only lower than it is"
                    elif not bound:
                        bound = "?" + s.show(small)[:80]
        file, line, text = s.spot(w[1], w[2])
        row = {"fn": door, "name": s.nm(door), "bound": bound, "file": file, "line": line, "text": text, "deploy": s.fn[door].get("kind") == "constructor"}
        if v[0] == "s" and v[1:3] != t[1:3] and not deep:
            row["via"] = [r for r in _held(s, s.through(val), 1)["writers"] if r["bound"] != "a constant" or not r["fn"] == door]
        if row not in out["writers"]:
            out["writers"].append(row)
    return out


def _apart(s, fid, taken, given):
    """What a call books under one person's entry: raised by what comes in, or debited from the caller's own by what goes out."""
    out = []
    for flow, amounts, sign in (("in", taken, "+"), ("out", given, "-")):
        if not amounts:
            continue
        rests = _amount(s, set(amounts))
        for t in s.acts(fid):
            if t[0] != "set" or not t[3] or s.N[t[4]][0] != "s" or not s.N[t[4]][3]:
                continue
            q = s.N[t[4]]
            key = s.N[s.through(q[3][-1])]
            back = [x for x in s.inside(t[6]) if s.N[x][0] == "op" and s.N[x][1] == sign and s.N[x][2][0] == t[4]] if t[5] == "=" else []
            if (t[5] == sign or back) and rests(t[6]) and (flow == "in" and key[0] in ("caller", "p", "any") or key[0] == "caller"):
                file, line, text = s.spot(t[1], t[2])
                name = s.place_name(("s", q[1], q[2], tuple(s.mk("c", "…", None) for _ in q[3])))
                out.append({"flow": flow, "var": str(q[1]), "place": name, "at": [file, line, text]})
    return out


# ── the answer ──
def _some(names):
    return ", ".join(f"`{n}`" for n in names[:4]) + (f" and {len(names) - 4} more" if len(names) > 4 else "")


def run(index, dep):
    """The answer to "Largest loss stated", from what `read` kept with the index."""
    d = (index.get("sides") or {}).get("loss")
    if d is None:
        why = sides.stopped(index)
        return {"answer": "unknown", "text": why, "from": "code", "proof": origin.stuck("", 0, why), "items": []}
    fns = index["functions"]
    is_open = lambda f: (fns.get(str(f)) or {}).get("guard", {"open": True}).get("open", True)
    name = lambda f: (fns.get(str(f)) or {}).get("short") or next((n for k in ("in", "out") for i, n in d[k] if i == f), "")
    items, good = [], []
    for lim in d["limits"]:
        held = lim["most"]["held"]
        writers, anybody = [], False
        for w in [w for h in held for w in h["writers"] if not w["deploy"]]:
            if not is_open(w["fn"]) or w["bound"] == "a constant" and not w.get("via"):
                writers.append(w)
            elif w.get("via") and not any(is_open(v["fn"]) and v["bound"] != "a constant" for v in w["via"]):
                writers += [v for v in w["via"] if not is_open(v["fn"])]
            else:
                anybody = True
        if anybody:
            continue                                            # anybody moves it: a check that the money is there, no maximum
        writers = [w for i, w in enumerate(writers) if w not in writers[:i]]
        loose = [w for w in writers if not w["bound"] or w["bound"].startswith("?")]
        said = lambda w: f"`{name(w['fn']) or w['name']}`"
        free, tied = sorted({said(w) for w in loose if not w["bound"]}), sorted({f"{said(w)} (against `{w['bound'][1:]}`)" for w in loose if w["bound"]})
        ways = d["in"] if lim["flow"] == "in" else d["out"]
        here = {n.split(".")[0] for f, n in ways if f in lim["calls"]}
        missed = [n for f, n in ways if f not in lim["calls"] and n.split(".")[0] in here]
        beside = [n for f, n in ways if f not in lim["calls"] and n.split(".")[0] not in here]
        what = "what comes in" if lim["flow"] == "in" else "what goes out"
        number = f"{int(lim['most']['number']):,}" if lim["most"]["number"] else None
        most = f"`{lim['most']['text']}`" + (f" ({number})" if number and number.replace(",", "") != lim["most"]["text"].replace("_", "") else "")
        says = {"all": f"{lim['stock']} may not pass {most}", "entry": f"{lim['stock']} may not pass {most}, entry by entry",
                "person": f"one account's {lim['stock']} may not pass {most}"}[lim["whose"]] + (" in one period" if lim["period"] else "")
        notes = []
        if lim["whose"] == "person":
            notes.append("It is a limit for one account, and one person can use many.")
        if lim["whose"] == "entry":
            notes.append("It limits each entry of the list, not all of them together.")
        if not lim["counts"]:
            notes.append(f"{lim['stock']} counts something worked out from the amount, not the amount itself.")
        if lim["late"]:
            notes.append("It is asked before the amount of the call is added, so one call can go past it.")
        if not lim["alone"]:
            notes.append(f"It refuses only while another condition holds too: `{lim['other']}`.")
        if not lim["always"]:
            notes.append("It is asked in some runs of the call only.")
        if free:
            notes.append("A key can raise it without a bound: " + ", ".join(free) + ".")
        if tied:
            notes.append("A key can raise it, and what the new value is compared with is no fixed number: " + ", ".join(tied) + ".")
        if writers and not loose:
            notes.append("A key can move it, and a refusal bounds the new value: " + ", ".join(sorted({f"{said(w)} ({w['bound']})" for w in writers})) + ".")
        if missed:
            notes.append(f"It does not stand on {_some(missed)}, which {'move' if len(missed) > 1 else 'moves'} value too.")
        if d.get("lost"):
            notes.append(f"What `{d['lost'][0][1]}` does, in `{d['lost'][0][0]}`, could not be read, so another way in or out may stand without it.")
        if beside:
            notes.append(f"Another contract moves value without it: {_some(beside)}.")
        kind = "account" if lim["whose"] == "person" else "period" if lim["period"] else "cap"
        items.append({"kind": kind, "flow": lim["flow"], "says": says, "about": what, "notes": notes, "number": number, "file": lim["file"], "line": lim["line"], "text": lim["text"],
                      "calls": [name(f) for f in lim["calls"]], "writers": [{"name": name(w["fn"]) or w["name"], "bound": w["bound"].lstrip("?"), "file": w["file"], "line": w["line"], "text": w["text"]} for w in writers],
                      "whole": not notes or notes == [x for x in notes if x.startswith("A key can move it")]})
        if kind != "account":
            good.append(items[-1])
    for a in d["apart"]:
        items.append({"kind": "apart", "says": f"what a person puts in is booked under `{a['place']}`, and {_some([name(f) for f in a['out']])} {'take' if len(a['out']) > 1 else 'takes'} from the caller's own entry",
                      "notes": ["All of it still rests in one contract, so this limits what one person can take by the rules, not what a bug can cost."],
                      "file": a["at"][0], "line": a["at"][1], "text": a["at"][2], "calls": [name(f) for f in a["out"]], "writers": [], "whole": False})
    lines = lambda xs: [origin.line(x["file"], x["line"], x["says"], x["text"]) for x in xs] + [origin.line(w["file"], w["line"], f"`{w['name']}` writes the maximum", w["text"]) for x in xs for w in x["writers"][:3]]
    if not good:
        read_ = [origin.line(fns[str(f)]["file"], fns[str(f)]["line"], f"`{n}` {'takes value in' if k == 'in' else 'pays value out'}, and no refusal compares a total with a maximum")
                 for k in ("in", "out") for f, n in d[k] if str(f) in fns][:12]
        read_ = read_ or [origin.line(c["file"], c["line"], f"no call of `{c['name']}` was found that takes value in or pays it out, and nothing in it states a maximum")
                          for c in index["contracts"].values() if c["where"] == "src" and c["kind"] == "contract"][:12]
        return {"answer": "no", "text": NONE, "from": "code", "proof": origin.proved("No line compares a total with a maximum and refuses what passes it.", read_) if read_ else None, "items": items}
    whole = [x for x in good if x["whole"]]
    if whole:
        text = "The contracts refuse more than a stated amount: " + "; ".join(x["says"] for x in whole[:2]) + "."
        return {"answer": "yes", "text": text, "from": "code", "proof": origin.proved("These lines compare a total with a maximum and refuse what passes it.", lines(whole)), "items": items}
    x = good[0]
    text = f"A limit was found, with a gap: {x['says']}. {' '.join(x['notes'])}" + (f" {len(good) - 1} more limit{'s' if len(good) > 2 else ''} below." if len(good) > 1 else "")
    return {"answer": "partly", "text": text, "from": "code", "proof": origin.proved("These lines compare a total with a maximum and refuse what passes it, and each leaves a gap.", lines(good[:4])), "items": items}
