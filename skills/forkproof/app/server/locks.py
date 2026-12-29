"""A stored value is written after a call that leaves the contract: can code that is called in the middle come back to it?

Two proofs, tried in this order (ways.py follows the ways):

  nothing runs     on every way to the writes of this function, no outside code ran before them: the calls made before are
                   static (the code they run can change nothing, anywhere), or go to a contract this contract created itself,
                   whose function hands control to nobody. An address handed in from outside is never such a contract, whatever
                   type the code gives it
  a lock           one mark, a stored variable or a transient word, for which all of this was read in the code:
                     every entry point that reaches the write reverts on every way when the mark is set,
                     each of them has set the mark at every call that leaves the contract and that this write can follow,
                     every other entry point that uses the value, or writes the mark, reverts on every way when it is set,
                     and every function that only reads and answers this value from outside refuses too, or answers no number

A modifier with the name of a lock proves nothing: its code does, or does not.

When no lock is proved, and the entry points begin with the same function, the reader names that function as the `cause` of the
open question. Many places then wait for one answer: does that function refuse a second entry? What is not under it is named
in the question: the entry points that reach the value without it, and the functions that answer the value while a first
call is still running.
"""
import re

import origin
import ways
from values import bare, ends, tstr
from outcomes import walk, yul_calls

NAMED = re.compile(r"nonreentr|noreentr|\block\b|^lock|guard|mutex", re.I)
NUMBER = re.compile(r"^(u?int\d*|bytes\d+|address( payable)?|bool|enum .*|contract .*)$")


def answers_number(n):
    """Does an outside caller get a figure it may pay on? By the types a function returns: `string` is text, and so is `bytes`
    when nothing is encoded into it (see `Decide.shows`); every number, every structure or list that can hold one, every
    fixed `bytesN`, an address and a `bool` keep the question open. `n`: the function's node."""
    return [p for p in (n.get("returnParameters") or {}).get("parameters") or [] if not re.match(r"string( |$)", tstr(p))]


def loaded(n):
    """Every word a function loads in assembly: (the variable whose slot it names, or None, `sload` or `tload`)."""
    out = []
    for a in walk(n.get("body") or {}):
        if a.get("nodeType") != "InlineAssembly":
            continue
        slots = {e.get("src"): e.get("declaration") for e in a.get("externalReferences") or [] if e.get("isSlot") or e.get("suffix") == "slot"}
        out += [(slots.get(((y.get("arguments") or [{}])[0]).get("src")), y["functionName"]["name"]) for y in yul_calls(a.get("AST")) if (y.get("functionName") or {}).get("name") in ("sload", "tload")]
    return out


def hands_back(world, i):
    """Does assembly in function `i` end the call with an answer of its own? Each function is read once: many entry points reach
    the same ones."""
    if i not in world.ends:
        n = world.fns.get(i) or {}
        world.ends[i] = any((y.get("functionName") or {}).get("name") == "return" for a in walk(n.get("body") or {}) if a.get("nodeType") == "InlineAssembly" for y in yul_calls(a.get("AST")))
    return world.ends[i]


class Locks:
    def __init__(self, world, functions, contracts, after):
        self.w, self.functions, self.contracts, self.after = world, functions, contracts, after
        self.free = after.free
        self.free.friend = self.friend
        self.marks, self.locks, self.made, self.runs, self.holds, self.words = {}, {}, {}, {}, {}, {}
        self.entries = [i for i, r in functions.items() if self.outside(i, r)]
        self.reach = {e: after.reaches(e) for e in self.entries}
        self.structs = {}
        for i, v in world.vars.items():
            s = re.match(r"struct ([\w.]+)", tstr(v))
            if v.get("scope") is not None and not v.get("stateVariable"):
                self.structs.setdefault(v.get("scope"), []).append(v)

    def outside(self, i, r):
        n = self.w.fns.get(i)
        return bool(n) and n.get("nodeType") == "FunctionDefinition" and bool(n.get("body")) and r["where"] == "src" and r["contractKind"] == "contract" \
            and (n.get("visibility") in ("external", "public")) and n.get("kind") != "constructor"

    def answers(self, e):
        return bool(answers_number(self.w.fns[e])) or any(hands_back(self.w, i) for i in self.reach[e])

    def reads_only(self, i):
        r = self.functions[i]
        return r["mutability"] in ("view", "pure") or bool((r.get("onlyReads") or {}).get("decided"))

    # ── a contract this contract created itself ──
    def friend(self, way, x, ex, base, env):
        """The line that shows it when `base` can only hold a contract the running contract created with `new`, and the
        function called there hands control to nobody; else None."""
        b = bare(base)
        i = b.get("referencedDeclaration") if b.get("nodeType") == "Identifier" else None
        d = self.w.vars.get(i)
        if not d or not d.get("stateVariable"):
            return None
        if i not in self.made:
            self.made[i] = self.creator(i, d)
        got = self.made[i]
        if not got:
            return None
        cname, line = got
        # the function that runs is the one of the contract created, not the one of the type the variable is declared with
        names = [cname] + ((self.contracts.get(cname) or {}).get("linearNames") or [])
        them = [k for k in self.w.kin.get(ex.get("referencedDeclaration"), [ex.get("referencedDeclaration")])
                if k in self.w.fns and self.w.fns[k].get("body") and (self.functions.get(k) or {}).get("contract") in names]
        them.sort(key=lambda k: names.index(self.functions[k]["contract"]))
        if not them:
            return None
        o = self.free.walk(them[0])
        if o.calls or o.lost:
            return None
        return line, (self.w.file_of[them[0]].path, self.w.file_of[them[0]].line_of(self.w.fns[them[0]]["src"]), f"`{self.after.name(them[0])}` calls no other contract: nobody else's code runs in it")

    def creator(self, i, d):
        """(the contract's name, the line) when every value a stored variable ever takes is `new C(…)` of the project's own."""
        found = []
        if d.get("value"):
            found.append((bare(d["value"]), self.w.file_of[i]))
        for fid, n in self.w.fns.items():
            f = self.w.file_of[fid]
            for y in walk(n):
                if y.get("nodeType") == "Assignment" and any(z.get("nodeType") == "Identifier" and z.get("referencedDeclaration") == i for z in self.targets(y["leftHandSide"])):
                    if bare(y["leftHandSide"]).get("nodeType") != "Identifier" or y.get("operator") != "=":
                        return None
                    found.append((bare(y["rightHandSide"]), f))
                elif y.get("nodeType") == "UnaryOperation" and y.get("operator") == "delete" and bare(y.get("subExpression")).get("referencedDeclaration") == i:
                    return None
                elif y.get("nodeType") == "InlineAssembly" and any(e.get("declaration") == i for e in y.get("externalReferences") or []):
                    return None
        names = set()
        for v, f in found:
            while v.get("nodeType") == "FunctionCall" and v.get("kind") == "typeConversion":
                v = bare(v["arguments"][0])
            ex = bare(v.get("expression"))
            if ex.get("nodeType") == "FunctionCallOptions":
                ex = bare(ex.get("expression"))
            if v.get("nodeType") != "FunctionCall" or ex.get("nodeType") != "NewExpression" or not tstr(v).startswith("contract "):
                return None
            names.add((tstr(v)[len("contract "):], f.path, f.line_of(v["src"])))
        if len({q[0] for q in names}) != 1:
            return None
        c, p, ln = sorted(names)[0]
        if (self.contracts.get(c) or {}).get("where") != "src":
            return None
        return c, (p, ln, f"`{d.get('name')}` can only hold the `{c}` this contract creates here")

    def targets(self, e):
        e = bare(e)
        return [y for c in e.get("components") or [] if c for y in self.targets(c)] if e.get("nodeType") == "TupleExpression" else [e]

    # ── RE-1 ──
    def late(self, fid, q):
        """The proof, the open step, or the cause of one "written after a call out". Returns (proof or None, cause or None)."""
        n, f = self.w.fns.get(fid), self.w.file_of.get(fid)
        if n is None:
            return None, None
        o = self.free.walk(fid)
        after = [x for x in o.writes if x[2]]
        mine = [e for e in self.entries if fid in self.reach[e] and not self.reads_only(e)]
        if not mine:
            return None, None
        if not o.lost and o.writes and not after and all(self.early(e, fid) for e in mine):
            lines = [origin.line(*x) for x in o.still] + [origin.line(*x) for x in o.friends]
            lines += [origin.line(p, ln, f"{t}; after this call no way reaches a write of `{self.after.name(fid)}`") for _, p, ln, t, _ in o.calls]
            lines.append(origin.line(f.path, q["line"], "the write the check marked: read from the first line of " + self.some(mine)
                                     + ", and no outside code runs on any way before it"))
            return origin.proved("No outside code can run before these writes: on every way to them, the calls made before are static, or go to a contract this one created and that calls nobody.", lines), None
        names = {x[0] for x in after} or {q["line"]}
        fields = [w for w in self.functions[fid]["writes"]]
        held = None
        for e in mine:
            here = self.locks_of(e, fid)
            held = here if held is None else [k for k in held if k in here]
            if not held:
                break
        first = None
        for mark in held or []:
            got = self.covers(mark, mine, fields)
            if got[0]:
                return got[1], None
            first = got[1] if first is None or got[1].get("lock") and not first.get("lock") else first
        if first:
            return first, None
        return self.before(fid, o, after, mine), self.cause(fid, mine, fields)

    def before(self, fid, o, after, mine):
        """The open step when no lock was proved: the call that hands control to outside code before the write."""
        if o.lost:
            return origin.stuck(*o.lost[0])
        if after:
            p, ln, t = after[0][2]
            return origin.stuck(p, ln, f"{t}, before this write, and the reader found no lock that refuses who comes back")
        for e in mine:
            w = self.free.walk(e)
            if w.lost or fid in w.late:
                p, ln, t = w.lost[0] if w.lost else w.calls[0][1:4] if w.calls else (*w.late[fid], "outside code runs")
                return origin.stuck(p, ln, f"{t}, on a way of `{self.after.name(e)}` that comes to this write, and the reader found no lock that refuses who comes back")
        return None

    def early(self, e, fid):
        """Does no way through this entry point reach a write of `fid` after outside code ran? The outside code may have run in
        another function: a payment made twice in a row writes the second time after the first payee's code."""
        o = self.free.walk(e)
        return not o.lost and fid not in o.late

    def some(self, ids):
        return ", ".join(f"`{self.after.name(i)}`" for i in ids[:8]) + (f" and {len(ids) - 8} more" if len(ids) > 8 else "")

    def covers(self, mark, mine, fields):
        """Does every other function that uses these values refuse while the mark is set? (True, proof) or (False, stuck). A stuck one
        with `lock` says that the lock itself is proved, and that only a read of the value stays open."""
        place, value = mark
        users, shown = [], []
        for e in self.entries:
            if e in mine or not self.family(e, mine):
                continue
            touches = self.touches(e, fields)
            if self.reads_only(e):
                if touches and self.answers(e) and not self.refuses(e, mark):
                    shown.append(e)
                continue
            if (touches or self.writes_mark(e, place)) and not self.refuses(e, mark):
                n = self.w.fns[e]
                return False, origin.stuck(self.w.file_of[e].path, self.w.file_of[e].line_of(n["src"]),
                                           f"`{self.after.name(e)}` uses the same value, or writes the mark of the lock, and does not refuse while the lock is held")
            if touches:
                users.append(e)
        lock = self.shown(mark, mine)
        # a public variable answers its value without any function written for it
        for w in fields:
            d = self.w.vars.get(w.get("decl")) or {}
            if d.get("stateVariable") and d.get("visibility") == "public" and not re.match(r"string( |$)", tstr(d)):
                g = self.w.file_of[w["decl"]]
                return False, dict(origin.stuck(g.path, g.line_of(d["src"]), f"the lock is proved, and `{d.get('name')}` is public: code that runs in the middle reads its value of before"), lock=True)
        if shown:
            e = shown[0]
            return False, dict(origin.stuck(self.w.file_of[e].path, self.w.file_of[e].line_of(self.w.fns[e]["src"]),
                                            f"the lock is proved, and `{self.after.name(e)}` answers this value without it: code that runs in the middle reads the number of before"
                                            + (f" ({len(shown) - 1} more functions do)" if len(shown) > 1 else "")), lock=True)
        f = self.w.file_of[mine[0]]
        lines = lock + [origin.line(f.path, f.line_of(self.w.fns[mine[0]]["src"]), f"entry points that reach this write, each read with the mark set (every way reverts) and without it (the mark is set at every call out that a way leads from to this write): {self.some(mine)}")]
        if users:
            g = self.w.file_of[users[0]]
            lines.append(origin.line(g.path, g.line_of(self.w.fns[users[0]]["src"]), f"the other entry points that use these values, each of which reverts on every way while the mark is set: {self.some(users)}"))
        else:
            lines.append(origin.line(f.path, f.line_of(self.w.fns[mine[0]]["src"]), "no other entry point uses these values, and no function that only reads answers a number from them"))
        return True, origin.proved("One lock covers every use of these values: code that is called in the middle and comes back is refused.", lines)

    def shown(self, mark, mine):
        """The lines of the lock itself: where it refuses, where it is set, where it is freed."""
        place, value = mark
        out, ws = [], self.runs[mark]
        o = ws.walk(mine[0], m=value)
        for p, ln, t in o.why[:3]:
            out.append(origin.line(p, ln, f"with the mark set: {t}"))
        o = ws.walk(mine[0])
        for s in o.sets:
            if s[0] == place:
                x = origin.line(s[2], s[3], "the lock takes the mark" if s[1] == value else "the lock frees the mark")
                if x not in out:
                    out.append(x)
        return out

    def locks_of(self, e, fid):
        """The marks (place, value) that lock this entry point for the writes of `fid`: it reverts when the mark is set, and the
        mark is set at every call that leaves the contract and that a write of `fid` can follow."""
        if (e, fid) not in self.locks:
            self.locks[(e, fid)] = []
            o = self.free.walk(e)
            for place, v in dict.fromkeys((s[0], s[1]) for s in o.sets if s[0] and s[1] != "?" and s[1] != 0 and not (isinstance(s[1], str) and s[1] != ways.SOME) and "h:" not in s[0]):
                mark = (place, v)
                if self.refuses(e, mark) and self.held(e, mark, fid):
                    self.locks[(e, fid)].append(mark)
        return self.locks[(e, fid)]

    def ways(self, mark):
        if mark not in self.runs:
            self.runs[mark] = ways.Ways(self.w, mark=mark[0], keeps=True, shut=mark[1])
            self.runs[mark].friend = self.friend
        return self.runs[mark]

    def refuses(self, e, mark):
        """With the mark set, does every way through this function end in a revert?"""
        if (e, mark) not in self.holds:
            o = self.ways(mark).walk(e, m=mark[1])
            self.holds[(e, mark)] = o.end is None and not o.leaves and not o.lost and not any(c[4] in ("delegatecall", "callcode") for c in o.calls)
        return self.holds[(e, mark)]

    def held(self, e, mark, fid):
        o = self.ways(mark).walk(e)
        return not o.lost and fid not in o.late and any(c[0] == mark[1] for c in o.calls) and not any(c[4] in ("delegatecall", "callcode") for c in o.calls)

    def writes_mark(self, e, place):
        o = self.free.walk(e)
        return bool(o.lost) or any(s[0] == place or s[0] is None for s in o.sets) or any(c[4] in ("delegatecall", "callcode") for c in o.calls)

    def family(self, e, mine):
        """Can this entry point run on the storage of the same contract?"""
        a = self.functions[e]["contract"]
        return any(a == b or b in self.after.line_of(a) or a in self.after.line_of(b) or any(a in self.after.line_of(c) and b in self.after.line_of(c) for c in self.contracts)
                   for b in {self.functions[m]["contract"] for m in mine})

    # ── which functions use the same stored value ──
    def touches(self, e, fields):
        for i in self.reach[e]:
            r = self.functions.get(i)
            for w in (r["writes"] + r["reads"]) if r else ():
                if any(self.same(w, x) for x in fields):
                    return True
            if self.loads(i, fields):
                return True
        return False

    def loads(self, i, fields):
        """Can assembly in this function read one of these values? It can when it loads a word it does not name as the slot of
        another stored variable: a word worked out by hand, handed in, or written as a number can be any."""
        if i not in self.words:
            self.words[i] = [(d, part) for d, part in loaded(self.w.fns.get(i) or {})]
        for d, name in self.words[i]:
            v = self.w.vars.get(d)
            for x in fields:
                y = self.w.vars.get(x.get("decl")) or {}
                if (name == "tload") != (y.get("storageLocation") == "transient" or y.get("stateVariable") is True and "transient" in str(y.get("mutability"))) and y:
                    continue
                if v is None or not v.get("stateVariable") or not y.get("stateVariable") or d == x.get("decl"):
                    return True
        return False

    def same(self, a, b):
        """Can two records name the same stored value? Two different state variables cannot; a member of a structure can when
        the names are the same, or when one is found inside the other's type; a write made in assembly always can."""
        if a.get("decl") is None or b.get("decl") is None:
            return True
        x, y = self.w.vars.get(a["decl"]), self.w.vars.get(b["decl"])
        if x is None or y is None:
            return True
        if x.get("stateVariable") and y.get("stateVariable"):
            return a["decl"] == b["decl"] and not (a.get("part") and b.get("part") and a["part"] != b["part"])
        if a["field"] == b["field"] or a["decl"] == b["decl"]:
            return True
        own = lambda v: None if v.get("stateVariable") else v.get("scope")
        return own(x) in self.inner(y) or own(y) in self.inner(x)

    def inner(self, v, deep=0):
        """Every structure found inside a variable's type, by the number of its declaration."""
        out, t = set(), v.get("typeName") or {}
        stack = [t]
        while stack:
            z = stack.pop()
            if isinstance(z, list):
                stack.extend(z)
            elif isinstance(z, dict):
                i = z.get("referencedDeclaration")
                if i in self.structs and i not in out:
                    out.add(i)
                    stack.extend(q.get("typeName") for q in self.structs[i])
                stack.extend(q for q in z.values() if isinstance(q, (dict, list)))
        return out

    # ── the one thing many places wait for ──
    def gates(self, e):
        """The project's functions an entry point runs before anything else and that could be a lock: they write a mark, or
        call out (another contract may then be the one that refuses)."""
        n, out = self.w.fns[e], []
        ids = [(m.get("modifierName") or {}).get("referencedDeclaration") for m in n.get("modifiers") or []]
        for s in ((n.get("body") or {}).get("statements") or [])[:3]:
            if s.get("nodeType") not in ("ExpressionStatement", "IfStatement"):
                break
            here = [bare(y.get("expression")).get("referencedDeclaration") for y in walk(s) if y.get("nodeType") == "FunctionCall" and y.get("kind") == "functionCall"]
            if any(y.get("nodeType") in ("Assignment",) for y in walk(s)) or not here or any(h not in self.w.fns or self.w.fns[h].get("visibility") == "external" for h in here):
                break
            ids += here
        for i in ids:
            if i in self.w.fns and i in self.functions and i not in out:
                o = self.free.walk(i)
                if any(s[0] and "h:" not in s[0] and isinstance(s[1], int) for s in o.sets) or o.calls or NAMED.search(self.w.fns[i].get("name") or ""):
                    out.append(i)
        return out

    def cause(self, fid, mine, fields):
        """The functions these entry points begin with, when no lock was proved: {"ids", "without", "views"} or None."""
        count = {}
        for e in mine:
            for g in self.gates(e):
                count.setdefault(g, set()).add(e)
        if not count:
            return None
        most = max(len(v) for v in count.values())
        them = [g for g, v in count.items() if len(v) == most]
        under = count[them[0]]
        them = [g for g in them if count[g] == under]
        if len(under) < 2 and len(mine) > 1 or len(under) * 2 < len(mine):
            return None
        views = [e for e in self.entries if self.reads_only(e) and self.family(e, mine) and self.answers(e) and self.touches(e, fields)]
        return {"kind": "lock", "ids": them, "under": sorted(under), "without": sorted(e for e in mine if e not in under), "views": views}
