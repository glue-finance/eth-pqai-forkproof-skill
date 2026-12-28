"""Numbers that start again at zero on purpose: the seconds in 32 bits, and a running total that wraps.

A 32-bit count of seconds passes its largest value in 2106 and starts again at zero. That is harmless when every line that
reads it asks one question only: how much time has passed SINCE a second that was written down? `now - then`, without the
compiler's check and in the same type, answers it across the restart, as long as less than one whole turn lies between the
two. The same holds for a running total and a mark that is a copy of it.

Both halves have to be shown, and are:

  the left side      is the number of this moment: `uint32(block.timestamp)` itself, or a local variable or an argument that
                     only ever takes it. For a running total: the one stored total, to which every write adds without the check
  the right side     is a copy of the same number, taken earlier: every value ever given to it, in the whole project, is the
                     left side's, another such copy, or zero. A deadline (`then + 1 days`) is no such copy: `deadline - now`
                     turns into a huge number the second after the deadline

And every other line that reads a copy must do no more than copy it again, compare it with `==`, put it in an event or
answer it. `b - a` WITH the check reverts on the day of the restart and closes every path it lies on; `b > a` answers wrong;
so does a subtraction in a wider type. The first such line keeps the proof from closing.
"""
import re

import origin
from outcomes import walk
from values import bare, ends, tstr


class Circles:
    def __init__(self, world, blind=False):
        """`blind`: a line of assembly somewhere writes a stored word it works out by hand (words.py). Which variable that is
        cannot be read, so nothing here is certain of a stored number."""
        self.w, self.blind = world, blind
        self.uses, self.good, self.old = None, {}, {}

    # ── what the project does with each variable ──
    def index(self):
        """Every use of every variable, declaration -> [(node, the nodes above it, function, unchecked?)], and every value given
        to one, declaration -> [(expression, function)] with (None, …) for a value the reader cannot name."""
        if self.uses is not None:
            return
        self.uses, self.given, self.calls, self.members = {}, {}, {}, {}
        for v in sorted(self.w.vars.values(), key=lambda v: v["id"]):
            self.members.setdefault(v.get("scope"), []).append(v)
            if v.get("value") and v.get("stateVariable"):
                self.given.setdefault(v["id"], []).append((v["value"], None))
        for fid, n in self.w.fns.items():
            self._go(n, (), not self.w.new(self.w.file_of[fid].path), fid)

    def _go(self, x, up, un, fid):
        if isinstance(x, list):
            for y in x:
                self._go(y, up, un, fid)
            return
        if not isinstance(x, dict):
            return
        nt = x.get("nodeType")
        un = un or nt == "UncheckedBlock"
        give = lambda i, e: self.given.setdefault(i, []).append((e, fid))
        if nt in ("Identifier", "MemberAccess") and x.get("referencedDeclaration") in self.w.vars:
            self.uses.setdefault(x["referencedDeclaration"], []).append((x, up, fid, un))
        elif nt == "InlineAssembly":
            for e in x.get("externalReferences") or []:
                self.uses.setdefault(e.get("declaration"), []).append((x, up, fid, None))
                give(e.get("declaration"), None)
            return
        elif nt == "Assignment":
            l, r = bare(x["leftHandSide"]), bare(x["rightHandSide"])
            if l.get("nodeType") == "TupleExpression":
                rs = r.get("components") if r.get("nodeType") == "TupleExpression" else [None] * len(l.get("components") or [])
                for a, b in zip(l.get("components") or [], rs):
                    if a:
                        give(self.name(a), b)
            else:
                give(self.name(l), r if x.get("operator") == "=" else x)
        elif nt == "VariableDeclarationStatement":
            ds, v = x.get("declarations") or [], bare(x.get("initialValue"))
            vs = [v] if len(ds) == 1 else v.get("components") if v.get("nodeType") == "TupleExpression" else [None] * len(ds)
            for a, b in zip(ds, vs or []):
                if a and x.get("initialValue"):
                    give(a["id"], b)
        elif nt == "UnaryOperation" and x.get("operator") in ("++", "--"):
            give(self.name(x["subExpression"]), x)
        elif nt == "FunctionCall" and x.get("kind") == "structConstructorCall":
            them = self.members.get(bare(x.get("expression")).get("referencedDeclaration"), [])
            for k, a in enumerate(x.get("arguments") or []):
                m = next((v for v in them if v.get("name") == x["names"][k]), None) if x.get("names") else them[k] if k < len(them) else None
                if m is not None:
                    give(m["id"], a)
        elif nt == "FunctionCall" and x.get("kind") == "functionCall":
            self.calls[id(x)] = (x, up, fid, un)
            i = bare(x.get("expression")).get("referencedDeclaration")
            for k in self.w.kin.get(i, [i]):
                ps = ((self.w.fns.get(k) or {}).get("parameters") or {}).get("parameters") or []
                for p, a in zip(ps, self.w.args(x)):
                    give(p["id"], a)
        q = up if nt is None else up + (x,)
        for v in x.values():
            if isinstance(v, (dict, list)):
                self._go(v, q, un, fid)

    def name(self, e):
        """The variable or the member an expression writes; an entry of a list or a mapping goes by the list's own name."""
        e = bare(e)
        while e.get("nodeType") == "IndexAccess":
            e = bare(e.get("baseExpression"))
        return e.get("referencedDeclaration") if e.get("nodeType") in ("Identifier", "MemberAccess") else None

    def values(self, i):
        """Every value the variable ever takes, or None when some are not known: assembly, an argument from outside."""
        out = self.given.get(i, [])
        if any(e is None for e, _ in out):
            return None
        v = self.w.vars[i]
        fn = self.w.fns.get(v.get("scope"))
        if fn is not None and any(p["id"] == i for p in (fn.get("parameters") or {}).get("parameters") or []) \
                and (fn.get("visibility") in ("external", "public") or any(k in self.w.as_value for k in self.w.kin.get(fn["id"], [fn["id"]]))):
            return None
        return out

    # ── the two sides of a distance ──
    def fresh(self, e, kind, seen=()):
        """Is this the number of this moment?"""
        e = bare(e)
        if kind[0] == "clock":
            a = bare((e.get("arguments") or [{}])[0]) if e.get("nodeType") == "FunctionCall" and e.get("kind") == "typeConversion" and tstr(e) == kind[1] else {}
            if a.get("memberName") == "timestamp" and bare(a.get("expression")).get("name") == "block":
                return True
        elif e.get("nodeType") == "Identifier" and e.get("referencedDeclaration") == kind[2]:
            return True
        i = e.get("referencedDeclaration") if e.get("nodeType") == "Identifier" else None
        d = self.w.vars.get(i)
        if d is None or d.get("stateVariable") or d.get("constant") or tstr(d) != kind[1] or i in seen or len(seen) > 12:
            return False
        got = self.values(i)
        return bool(got) and all(self.fresh(v, kind, seen + (i,)) for v, _ in got)

    def past(self, i, kind):
        """Is every value this variable ever takes a copy of that number? (A variable met again on the way is taken as one:
        only another value can say no.)"""
        tag = (i, kind)
        if tag not in self.old:
            self.old[tag] = True
            d, got = self.w.vars.get(i), None
            if d is not None and tstr(d) == kind[1] or d is not None and tstr(d).endswith("=> " + kind[1] + ")"):
                got = self.values(i)
            self.old[tag] = got is not None and all(tstr(v) == "int_const 0" or self.fresh(v, kind) or self.copy(v, kind) for v, _ in got) \
                and any(tstr(v) != "int_const 0" for v, _ in got)
        return self.old[tag]

    def stale(self, l, r, kind, fid, op):
        """The seconds of a block stay the same during a call. A running total does not: when the left side is a local copy of it,
        could the mark on the right have been written after that copy was taken? Then the difference is below zero."""
        i = bare(l).get("referencedDeclaration")
        if kind[0] == "clock" or i == kind[2]:
            return False
        n, m = self.w.fns[fid], self.name(r)
        if any(p["id"] == i for p in (n.get("parameters") or {}).get("parameters") or []):
            return True                                     # copied in the function that calls this one
        start = lambda x: int(x["src"].split(":")[0])
        loop = any(y.get("nodeType") in ("ForStatement", "WhileStatement", "DoWhileStatement") and start(y) <= start(op) < start(y) + int(y["src"].split(":")[1]) for y in walk(n))
        for y in walk(n):
            nt = y.get("nodeType")
            if nt == "Assignment" and any(self.name(c) == m for c in ([y["leftHandSide"]] + (bare(y["leftHandSide"]).get("components") or [])) if c):
                if y.get("operator") != "=" or bare(y["rightHandSide"]).get("referencedDeclaration") != i:
                    return True
            elif nt == "VariableDeclarationStatement" and any(d and d["id"] == m for d in y.get("declarations") or []):
                return True
            elif nt == "FunctionCall" and y.get("kind") == "functionCall" and (loop or start(y) < start(op)):
                e = bare(y.get("expression"))
                e = bare(e.get("expression")) if e.get("nodeType") == "FunctionCallOptions" else e
                if not re.search(r" (view|pure)( |$)", tstr(e).split(" returns")[0]):
                    return True                             # the code that runs there may write the mark
        return False

    def copy(self, e, kind):
        e = bare(e)
        return tstr(e) == kind[1] and self.name(e) in self.w.vars and self.past(self.name(e), kind)

    # ── every line that reads one ──
    def read(self, x, up, fid, un, kind):
        """None when this use asks how far, copies, compares with `==`, shows or answers the number; else (path, line, why)."""
        f, t = self.w.file_of[fid], kind[1]
        no = lambda e, why: (f.path, f.line_of(e["src"]), f"`{' '.join(f.slice(e.get('src', '0:0:0')).split())[:70]}` {why}")
        k = len(up) - 1
        while k >= 0 and (up[k].get("nodeType") == "TupleExpression" and len(up[k].get("components") or []) == 1
                          or up[k].get("nodeType") == "IndexAccess" and bare(up[k].get("baseExpression")) is x):
            x, k = up[k], k - 1
        if k < 0:
            return None
        p, nt = up[k], up[k].get("nodeType")
        me = lambda e: bare(e) is bare(x)
        if nt in ("ExpressionStatement", "EmitStatement"):
            return None
        if nt == "UnaryOperation" and p.get("operator") == "delete":
            return None
        if nt == "BinaryOperation" and p.get("operator") in ("==", "!="):
            return None
        if nt == "BinaryOperation" and p.get("operator") == "-" and p.get("function") is None:
            l, r = p["leftExpression"], p["rightExpression"]
            if tstr(p) != t or tstr(bare(l)) != t or tstr(bare(r)) != t:
                return no(p, f"is worked out in a `{tstr(p)}`: it does not start again where a `{t}` does")
            if not un:
                return no(p, "is checked by the compiler: on the day the number starts again at zero, it reverts")
            if not self.fresh(l, kind):
                return no(p, "does not take the number of this moment on its left side: it is not the time, or the sum, since a mark")
            if not (self.name(r) in self.w.vars and self.past(self.name(r), kind)) and not self.fresh(r, kind):
                return no(p, "subtracts a number that is not always an earlier copy of the same one")
            if self.stale(l, r, kind, fid, p):
                return no(p, "takes a copy of the total on its left side, and the mark on the right can be written after that copy was taken")
            return None
        if nt == "BinaryOperation":
            return no(p, "reads the number as an amount: the answer is wrong once the number has started again at zero")
        if nt == "Assignment":
            l = bare(p["leftHandSide"])
            if me(l) or any(c and me(c) for c in l.get("components") or []):
                return None if p.get("operator") == "=" or kind[0] == "sum" and un else no(p, "changes the number by an amount")
            i = self.name(l)
            if p.get("operator") != "=" or i not in self.w.vars or tstr(l) != t:
                return no(p, f"keeps the number where the reader does not follow it, or in a type that does not start again where a `{t}` does")
            return self.right(i, kind)
        if nt == "VariableDeclarationStatement":
            ds = p.get("declarations") or []
            return self.right(ds[0]["id"], kind) if len(ds) == 1 and ds[0] and tstr(ds[0]) == t else no(p, f"puts the number into another type, which does not start again where a `{t}` does")
        if nt == "FunctionCall":
            if p.get("kind") == "typeConversion":
                return self.read(p, up[:k], fid, un, kind) if tstr(p) == t else no(p, f"puts the number into a `{tstr(p)}`, which does not start again where a `{t}` does")
            if k and up[k - 1].get("nodeType") == "EmitStatement":
                return None
            i = bare(p.get("expression")).get("referencedDeclaration")
            if p.get("kind") == "structConstructorCall":
                them = self.members.get(i, [])
                j = next((j for j, a in enumerate(p.get("arguments") or []) if me(a)), None)
                m = None if j is None else next((v for v in them if v.get("name") == p["names"][j]), None) if p.get("names") else them[j] if j < len(them) else None
                return self.right(m["id"], kind) if m is not None and tstr(m) == t else no(p, "keeps the number where the reader does not follow it")
            j = next((j for j, a in enumerate(self.w.args(p)) if me(a)), None)
            for q in self.w.kin.get(i, [i]) if i in self.w.fns and j is not None else ():
                ps = (self.w.fns[q].get("parameters") or {}).get("parameters") or []
                bad = self.right(ps[j]["id"], kind) if j < len(ps) and tstr(ps[j]) == t and self.w.fns[q].get("body") else no(p, "hands the number to code the reader does not follow")
                if bad:
                    return bad
            return None if i in self.w.fns and j is not None else no(p, "hands the number to code the reader does not follow")
        if nt == "Return":
            n = self.w.fns[fid]
            if len((n.get("returnParameters") or {}).get("parameters") or []) != 1 or tstr(n["returnParameters"]["parameters"][0]) != t:
                return no(p, "hands the number on in a way the reader does not follow")
            for q in self.w.kin.get(fid, [fid]):
                for _, call in self.w.sites.get(q, []):
                    bad = self.read(*self.calls[id(call)], kind) if id(call) in self.calls else no(p, "hands the number on in a way the reader does not follow")
                    if bad:
                        return bad
            return None
        return no(p, "uses the number in a way the reader does not follow")

    def right(self, i, kind):
        """None when every line reads this variable as `read` allows. One met again on the way is taken as right."""
        tag = (i, kind)
        if tag not in self.good:
            self.good[tag] = None
            f, d = self.w.file_of[i], self.w.vars[i]
            for x, up, fid, un in self.uses.get(i, []):
                bad = (self.w.file_of[fid].path, self.w.file_of[fid].line_of(x["src"]), f"`{d.get('name')}` is used in assembly") if un is None else self.read(x, up, fid, un, kind)
                if bad:
                    self.good[tag] = bad
                    break
        return self.good[tag]

    # ── TIME-2 ──
    def clock(self, q, node, n, f, r):
        t = tstr(node)
        bits = ends(t)[1].bit_length() if ends(t) and ends(t)[0] == 0 else 0
        if bits < 32:
            return origin.stuck(f.path, q["line"], f"a `{t}` of seconds starts again at zero after {2 ** max(bits, 1):,} seconds: what is worked out from it after that is wrong")
        if self.blind:
            return origin.stuck(f.path, q["line"], "a line of assembly in this project writes a stored word it works out by hand: the reader cannot tell every line that uses these seconds")
        self.index()
        kind = ("clock", t)
        up, un = self.above(n, node)
        bad = self.read(node, up, n["id"], un, kind)
        if bad:
            return origin.stuck(*bad)
        return origin.proved(f"Starts again at zero on purpose: every line that reads this number asks only how many seconds have passed since one that was written down, without the compiler's check and in the same `{t}`. "
                             f"The answer is right across the restart, as long as less than {round(2 ** bits / 31_557_600)} years pass between the two.",
                             [origin.line(f.path, q["line"], f"the seconds are put into a `{t}` here")] + self.shown(kind))

    def shown(self, kind):
        """The distances that read such a number, and what else answers it to whoever asks."""
        out = []
        for (i, k), bad in self.good.items():
            if k != kind or bad:
                continue
            for x, up, g, un in self.uses.get(i, []):
                p = next((y for y in reversed(up) if y.get("nodeType") != "TupleExpression"), {})
                if p.get("nodeType") == "BinaryOperation" and p.get("operator") == "-":
                    f = self.w.file_of[g]
                    q = origin.line(f.path, f.line_of(p["src"]), f"`{' '.join(f.slice(p['src']).split())[:70]}`: how far, without the check, in a `{kind[1]}`")
                    if q not in out:
                        out.append(q)
        return out[:12]

    def above(self, n, node):
        """The nodes above one, and whether arithmetic wraps there."""
        def go(x, up, un):
            if x is node:
                return up, un
            nt = x.get("nodeType") if isinstance(x, dict) else None
            for v in (x.values() if isinstance(x, dict) else x):
                if isinstance(v, (dict, list)):
                    got = go(v, up + (x,) if nt else up, un or nt == "UncheckedBlock")
                    if got:
                        return got
            return None
        return go(n, (), not self.w.new(self.w.file_of[n["id"]].path)) or ((), False)

    # ── MATH-4 ──
    def total(self, i):
        """The kind of a stored number to which every write only adds, without the check, or None."""
        d = self.w.vars.get(i)
        if d is None or not d.get("stateVariable") or d.get("constant") or not tstr(d).startswith("uint"):
            return None
        for x, up, fid, un in self.uses.get(i, []):
            if un is None:
                return None
            p = next((y for y in reversed(up) if y.get("nodeType") != "TupleExpression"), {})
            if p.get("nodeType") == "Assignment" and self.name(p.get("leftHandSide")) == i and bare(p["leftHandSide"]) is x:
                r = bare(p["rightHandSide"])
                adds = p.get("operator") == "+=" or p.get("operator") == "=" and r.get("nodeType") == "BinaryOperation" and r.get("operator") == "+" \
                    and i in (self.name(r["leftExpression"]), self.name(r["rightExpression"]))
                if not adds or not un:
                    return None
            elif p.get("nodeType") == "UnaryOperation" and (p.get("operator") != "++" or not un):
                return None
            elif p.get("nodeType") == "Assignment" and bare(p["leftHandSide"]).get("nodeType") == "TupleExpression":
                return None
        return ("sum", tstr(d), i)

    def wraps(self, op, f, fid):
        """The lines that show that this unchecked operation may wrap and that nothing is lost by it, or None. `op`: `a - b`
        with a running total on the left and earlier copies of it on the right; or the addition to such a total."""
        if self.blind:
            return None
        self.index()
        nt, o = op.get("nodeType"), op.get("operator")
        ln = f.line_of(op["src"])
        if nt == "BinaryOperation" and o == "-":
            l, r = bare(op["leftExpression"]), bare(op["rightExpression"])
            t = tstr(op)
            if tstr(l) != t or tstr(r) != t or self.name(r) not in self.w.vars:
                return None
            kinds = [("clock", t)] if ends(t) and ends(t)[1].bit_length() >= 32 else []
            for i in {self.name(l)} | {self.name(v) for v, _ in self.given.get(self.name(l), []) if v is not None}:
                got = self.total(i)
                kinds += [got] if got else []
            for kind in kinds:
                if self.fresh(l, kind) and self.past(self.name(r), kind) and not self.stale(l, r, kind, fid, op):
                    d = self.w.vars[self.name(r)]
                    g = self.w.file_of[d["id"]]
                    what = "the seconds of this moment" if kind[0] == "clock" else f"the running total `{self.w.vars[kind[2]].get('name')}`, to which every write adds"
                    return ((f.path, ln, f"the left side is {what}"),
                            (g.path, g.line_of(d["src"]), f"`{d.get('name')}` only ever takes an earlier copy of the same number: the difference is right even when the number has started again at zero in between"))
            return None
        i = self.name(op.get("leftHandSide") or op.get("subExpression") or {})
        if nt == "BinaryOperation" and o == "+":
            i = next((k for k in (self.name(op["leftExpression"]), self.name(op["rightExpression"])) if self.total(k)), None)
        elif nt == "Assignment" and o != "+=" or nt == "UnaryOperation" and o != "++":
            return None
        kind = self.total(i)
        if kind is None or self.right(i, kind):
            return None
        lines = [(q["file"], q["line"], q["says"]) for q in self.shown(kind)]
        return ((f.path, ln, f"`{self.w.vars[i].get('name')}` is a running total that may start again at zero: every line that reads it asks only how much was added since a mark"),) + tuple(lines) if lines else None
