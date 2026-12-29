"""Which numbers are packed into one word, read from every line that writes the word.

A contract often keeps several small numbers in one stored word and takes each of them out by a shift and a cut:
`uint32(word >> 48)`. That cut loses the other numbers on purpose. The same line can also be a mistake: a large amount
shifted and cut, whose upper bits were part of it. The two look alike where they are read; they differ where the word is
WRITTEN. So the reader collects every value the project ever gives to the word and the bits each one can fill:

  `a | b`                    the bits of `a` and the bits of `b`
  `rows << 48`               the bits of `rows`, 48 places up (how many bits `rows` can fill comes from values.py)
  `word & ~(mask << 48)`     the word as it was, less the bits the mask clears
  `word + (1 << 80)`         from bit 80 up everything can change (a carry), below it nothing
  a function that returns such a value is read with what this call gives it

A cut is on purpose when no value written to the word lies across one of its two ends: whatever is in those bits is then
taken out whole. When one write is not understood it counts as a value that can fill all 256 bits, and the answer is no.

What it cannot see, and then it gives no answer for the word: a slot written by hand in assembly (one such line in the
project ends the reading of every stored word, unless it names the variable whose slot it writes), a pointer whose slot
assembly sets, a list or a structure that comes from outside (an argument of a function anyone can call, the answer of
another contract).
"""
import re

from values import MAX, STEPS, Run, bare, ends, tstr

ALL = 256
LIMIT = 6000                    # steps for one question: a word whose writes branch past this gets no answer


class Words:
    def __init__(self, world, trees):
        self.w = world
        self.given, self.puts, self.structs, self.struct_of = {}, [], {}, {}
        self.rets, self.up, self.bad, self.outside_ = {}, {}, set(), None
        self.blind = False                      # assembly writes a slot worked out by hand
        self.steps, self.runs = 0, {}
        for tree, f, _ in trees:
            self._structs(tree)
        for tree, f, _ in trees:
            self._read(tree, f, None)
        self._flows()
        self.writes = {}
        for target, value, fn in self.puts:
            k = self.place(target)
            if k is not None:
                self.writes.setdefault(k, []).append((value, fn))
        self.lost = any(self.place(t) is None for t, _, _ in self.puts)

    # ── reading the tree once ──
    def _structs(self, tree):
        stack = [tree]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack.extend(x)
            elif isinstance(x, dict):
                if x.get("nodeType") == "StructDefinition":
                    self.structs[x["id"]] = x
                    for m in x.get("members") or []:
                        self.struct_of[m["id"]] = x["id"]
                stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
        self.by_name = {}
        for i, s in self.structs.items():
            for nm in {s.get("name"), s.get("canonicalName")}:
                self.by_name.setdefault(nm, set()).add(i)

    def _read(self, x, f, fn):
        if isinstance(x, list):
            for y in x:
                self._read(y, f, fn)
            return
        if not isinstance(x, dict):
            return
        nt = x.get("nodeType")
        if nt in ("FunctionDefinition", "ModifierDefinition"):
            fn = x["id"]
            for p in (x.get("parameters") or {}).get("parameters") or []:
                if nt == "FunctionDefinition" and x.get("visibility") in ("external", "public"):
                    self._outside(tstr(p))
                    self.bad.add(p["id"])
        elif nt == "VariableDeclaration" and x.get("stateVariable") and x.get("value") and not x.get("constant"):
            self.puts.append(({"nodeType": "Identifier", "referencedDeclaration": x["id"], "typeDescriptions": x.get("typeDescriptions")}, x["value"], None))
        elif nt == "VariableDeclarationStatement" and x.get("initialValue"):
            ds, v = x.get("declarations") or [], bare(x["initialValue"])
            if len(ds) == 1:
                self.given.setdefault(ds[0]["id"], []).append((v, fn))
            else:
                parts = v.get("components") if v.get("nodeType") == "TupleExpression" and len(v.get("components") or []) == len(ds) else None
                for i, d in enumerate(ds):
                    if d:
                        self.given.setdefault(d["id"], []).append((parts[i] if parts else {"nodeType": "@part", "call": v, "at": i}, fn))
        elif nt == "Assignment":
            t, v = bare(x["leftHandSide"]), bare(x["rightHandSide"])
            if t.get("nodeType") == "TupleExpression":
                cs = t.get("components") or []
                parts = v.get("components") if v.get("nodeType") == "TupleExpression" and len(v.get("components") or []) == len(cs) else None
                for i, c in enumerate(cs):
                    if c:
                        self._put(bare(c), parts[i] if parts else {"nodeType": "@part", "call": v, "at": i}, fn)
            else:
                self._put(t, v if x.get("operator") == "=" else x, fn)
        elif nt == "UnaryOperation" and x.get("operator") in ("++", "--"):
            self._put(bare(x["subExpression"]), x, fn)
        elif nt == "Return" and x.get("expression") and fn is not None:
            self.rets.setdefault(fn, []).append(x["expression"])
        elif nt == "FunctionCall":
            e = bare(x.get("expression"))
            if x.get("kind") == "structConstructorCall":
                s = self.structs.get(e.get("referencedDeclaration"))
                ms = (s or {}).get("members") or []
                by = {m.get("name"): m for m in ms}
                pairs = [(by.get(n), a) for n, a in zip(x["names"], x.get("arguments") or [])] if x.get("names") else list(zip(ms, x.get("arguments") or []))
                for m, a in pairs:
                    if m:
                        self.puts.append(({"nodeType": "MemberAccess", "referencedDeclaration": m["id"], "expression": x, "typeDescriptions": m.get("typeDescriptions")}, a, fn))
            elif e.get("nodeType") == "MemberAccess" and e.get("memberName") == "push" and x.get("arguments"):
                b = bare(e["expression"])
                self.puts.append(({"nodeType": "IndexAccess", "baseExpression": b, "typeDescriptions": x["arguments"][0].get("typeDescriptions")}, x["arguments"][0], fn))
            elif " external" in tstr(e).split(" returns")[0] or (e.get("memberName") or "").startswith("decode"):
                self._outside(tstr(x))
        elif nt == "TryStatement":
            for c in x.get("clauses") or []:
                for p in ((c or {}).get("parameters") or {}).get("parameters") or []:
                    self._outside(tstr(p))
                    self.bad.add(p["id"])
        elif nt == "InlineAssembly":
            self._assembly(x, f, fn)
            return
        for k, v in x.items():
            if k != "documentation" and isinstance(v, (dict, list)):
                self._read(v, f, fn)

    def _put(self, t, v, fn):
        d = self.w.vars.get(t.get("referencedDeclaration")) if t.get("nodeType") == "Identifier" else None
        if d is not None and not d.get("stateVariable"):
            self.given.setdefault(d["id"], []).append((v, fn))
        else:
            self.puts.append((t, v, fn))

    def _outside(self, t):
        """A structure that comes from outside can hold anything in each of its fields."""
        for nm in re.findall(r"struct ([\w.]+)", t):
            for i in self.by_name.get(nm, ()):
                self._spoil(i)

    def _spoil(self, i, deep=0):
        for m in self.structs[i].get("members") or []:
            if m["id"] not in self.bad:
                self.bad.add(m["id"])
                for nm in re.findall(r"struct ([\w.]+)", tstr(m)):
                    for j in self.by_name.get(nm, ()):
                        self._spoil(j, deep + 1)

    def _assembly(self, x, f, fn):
        ext = {r.get("src"): r for r in x.get("externalReferences") or []}
        stack, stores = [x.get("AST") or {}], []
        while stack:
            y = stack.pop()
            if isinstance(y, list):
                stack.extend(y)
            elif isinstance(y, dict):
                if y.get("nodeType") == "YulAssignment":
                    for nm in y.get("variableNames") or []:
                        r = ext.get(nm.get("src"))
                        if r is not None:
                            self.given.setdefault(r["declaration"], []).append(({"nodeType": "@assembly", "typeDescriptions": {}}, fn))
                            if r.get("isSlot") or r.get("suffix") == "slot":
                                self.bad.add(r["declaration"])
                if y.get("nodeType") == "YulFunctionCall" and (y.get("functionName") or {}).get("name") == "sstore":
                    stores.append((y.get("arguments") or [{}])[0])
                stack.extend(v for v in y.values() if isinstance(v, (dict, list)))
        for s in stores:
            r = ext.get(s.get("src")) if s.get("nodeType") == "YulIdentifier" else None
            v = self.w.vars.get((r or {}).get("declaration"))
            if r is None or v is None or not (r.get("isSlot") or r.get("suffix") == "slot"):
                if not (v is not None and v.get("constant")):
                    self.blind = True
                continue
            self.bad.add(v["id"])
            self._outside(tstr(v))

    # ── which names are one place ──
    def _find(self, k):
        while self.up.get(k, k) != k:
            k = self.up[k]
        return k

    def _join(self, a, b):
        a, b = self._find(a), self._find(b)
        if a != b:
            self.up[a] = b

    def _flows(self):
        """Two names of one list or one mapping (a pointer, a parameter, what a function returns) are one place."""
        w = self.w

        def tie(i, e):
            if ends(tstr(e)) is not None or "struct" in tstr(e).split(" ")[:1]:
                return
            k = self.place(e)
            self._join(i, k if k is not None else "@unknown")
        for i, vs in self.given.items():
            t = tstr(w.vars.get(i))
            if ends(t) is None and not t.startswith("struct"):
                for v, _ in vs:
                    if v.get("nodeType") in ("@part", "@assembly"):
                        self._join(i, "@unknown")
                    elif v.get("nodeType") != "FunctionCall" or bare(v.get("expression")).get("nodeType") != "NewExpression":
                        tie(i, v)
        for fid, sites in w.sites.items():
            ps = ((w.fns[fid].get("parameters") or {}).get("parameters")) or []
            for _, call in sites:
                args = w.args(call)
                for p, a in zip(ps, args) if len(args) == len(ps) else ():
                    if ends(tstr(p)) is None and not tstr(p).startswith("struct"):
                        tie(p["id"], a)
        for fid, es in self.rets.items():
            outs = (w.fns[fid].get("returnParameters") or {}).get("parameters") or []
            if len(outs) == 1 and ends(tstr(outs[0])) is None and not tstr(outs[0]).startswith("struct"):
                for e in es:
                    tie(("fn", fid), e)
                if outs[0].get("name"):
                    self._join(("fn", fid), outs[0]["id"])
        for t, v, _ in self.puts:
            if ends(tstr(t)) is None and not tstr(t).startswith("struct") and v.get("nodeType") not in ("@part", "@assembly"):
                k = self.place(t)
                if k is not None and (v.get("nodeType") != "FunctionCall" or bare(v.get("expression")).get("nodeType") != "NewExpression"):
                    tie(k, v)

    def place(self, e):
        """The one name of the stored place an expression reads or writes: a variable, a field, the list or the mapping an
        entry is in. None when it cannot be told."""
        e = bare(e)
        for _ in range(12):
            nt = e.get("nodeType")
            if nt in ("Identifier", "MemberAccess"):
                i = e.get("referencedDeclaration")
                return self._find(i) if i in self.w.vars else None
            if nt == "IndexAccess":
                e = bare(e.get("baseExpression"))
                continue
            if nt == "FunctionCall" and e.get("kind") == "functionCall":
                i = bare(e.get("expression")).get("referencedDeclaration")
                return self._find(("fn", i)) if i in self.w.fns else None
            return None
        return None

    def known(self, k):
        """Is every write of this place seen?"""
        if k is None or self.blind or self.lost or k == self._find("@unknown"):
            return False
        now = len(self.up), len(self.bad)                       # both only grow, so the places written from outside are found again when one did
        if self.outside_ is None or self.outside_[0] != now:
            self.outside_ = now, {self._find(b) for b in self.bad}
        return k not in self.outside_[1]

    # ── the bits a value can fill ──
    def bits(self, e, run):
        """[(lowest bit, the bit after the highest, (file, line, words))] for everything an expression can hold."""
        self.steps, self.table = 0, {}
        for _ in range(8):
            # A word is often written from itself (`w = (w & ~mask) | x`). While a value is being read, its own name inside it
            # answers what the round before found; the answer stands once a whole round changes nothing.
            self.open_, self.memo, self.used = set(), {}, {}
            out = self._bits(e, run)
            if self.steps > LIMIT:
                return None
            if all(self.table.get(k) == v for k, v in self.used.items()):
                return out
        return None

    def _again(self, tag):
        """A value met while it is being read: what the last round found for it."""
        self.used[tag] = self.table.get(tag, [])
        return self.used[tag]

    def _one(self, e, run, width):
        return [(0, width, (run.f.path, run.line(e) if e.get("src") else 0, run.txt(e, 60) if e.get("src") else ""))] if width else []

    def _bits(self, e, run):
        e = bare(e)
        self.steps += 1
        if self.steps > LIMIT:
            return []
        r = ends(tstr(e))
        v = run.vals.get(e.get("id")) or r or (0, MAX)
        width = ALL if v[0] < 0 else v[1].bit_length()
        whole = self._one(e, run, width)
        if r is None and not tstr(e).startswith("int_const") and e.get("nodeType") not in ("@part",):
            return self._one(e, run, ALL)
        tag = (e.get("id") or id(e), id(run))
        if tag in self.memo:
            return self.memo[tag]
        if tag in self.open_:
            return self._again(tag)
        self.open_.add(tag)
        got = self._parts(e, run, v, width, whole)
        self.open_.discard(tag)
        got = sorted({(a, min(b, width), t) for a, b, t in got if a < min(b, width)}, key=lambda q: (q[0], q[1], q[2]))
        self.memo[tag] = self.table[tag] = got if len(got) <= 80 else whole
        return self.memo[tag]

    def _parts(self, e, run, v, width, whole):
        nt = e.get("nodeType")
        if v[0] == v[1] and nt != "@part":
            n = v[0]
            return [((n & -n).bit_length() - 1, n.bit_length(), whole[0][2])] if n > 0 else [] if n == 0 else whole
        if nt == "@part":
            return self._returned(e["call"], e["at"], run) or self._one(e, run, ALL)
        if nt == "Conditional":
            return self._bits(e["trueExpression"], run) + self._bits(e["falseExpression"], run)
        if nt == "Assignment":
            op = e.get("operator")
            return self._bits(e["rightHandSide"], run) if op == "=" else self._op(op[:-1], e["leftHandSide"], e["rightHandSide"], e, run, whole)
        if nt == "BinaryOperation" and e.get("function") is None:
            return self._op(e.get("operator"), e["leftExpression"], e["rightExpression"], e, run, whole)
        if nt == "FunctionCall":
            if e.get("kind") == "typeConversion" and e.get("arguments"):
                a = e["arguments"][0]
                ra, rt = ends(tstr(a)), ends(tstr(e))
                if ra and rt and ("bytes" in tstr(a) or "bytes" in tstr(e)) and ra != rt:
                    return whole
                return self._bits(a, run) if (ra and ra[0] >= 0) or tstr(a).startswith("int_const") else whole
            return self._returned(e, 0, run) or whole
        if nt == "Identifier":
            i = e.get("referencedDeclaration")
            d = self.w.vars.get(i)
            if d is None:
                return whole
            if not d.get("stateVariable"):
                return self._local(i, run, whole)
        if nt in ("Identifier", "MemberAccess", "IndexAccess"):
            k = self.place(e)
            if not self.known(k):
                return whole
            key = ("place", k)
            if key in self.open_:
                return self._again(key)
            if key in self.memo:
                return self.memo[key]
            self.open_.add(key)
            out = []
            for value, fn in self.writes.get(k, []):
                s = self.w.summary(fn) if fn is not None else None
                if s is None:
                    out = None
                    break
                out += self._bits(value, s)
            self.open_.discard(key)
            self.memo[key] = self.table[key] = whole if out is None else sorted(set(out), key=lambda q: (q[0], q[1], q[2]))
            return self.memo[key]
        return whole

    def _local(self, i, run, whole):
        """A local variable or a parameter: everything it is given."""
        bind = getattr(run, "bind", None) or {}
        if i in bind:
            a, caller = bind[i]
            return self._bits(a, caller) + [q for v, _ in self.given.get(i, []) for q in self._given(v, run, whole)]
        n = run.n
        ps = [p["id"] for p in (n.get("parameters") or {}).get("parameters") or []]
        out = []
        if i in ps:
            kin = self.w.kin.get(run.fid, [run.fid])
            if n.get("nodeType") == "ModifierDefinition" or any(self.w.fns[k].get("visibility") in ("external", "public") or k in self.w.as_value for k in kin):
                return whole
            sites = [s for k in kin for s in self.w.sites.get(k, [])]
            if not sites or len(sites) > 40:
                return whole
            for fn, call in sites:
                s = self.w.summary(fn) if fn is not None else None
                args = self.w.args(call)
                if s is None or len(args) != len(ps):
                    return whole
                out += self._bits(args[ps.index(i)], s)
        for v, _ in self.given.get(i, []):
            out += self._given(v, run, whole)
        return out

    def _given(self, v, run, whole):
        return [(0, ALL, whole[0][2] if whole else (run.f.path, 0, ""))] if v.get("nodeType") == "@assembly" else self._bits(v, run)

    def _returned(self, call, at, run):
        """The bits of one value a function of the project returns, for what this call gives it."""
        call = bare(call)
        ex = bare(call.get("expression"))
        fid = ex.get("referencedDeclaration")
        n = self.w.fns.get(fid)
        if call.get("nodeType") != "FunctionCall" or not n or not n.get("body") or len(self.w.kin.get(fid, [fid])) != 1 \
                or " external" in tstr(ex).split(" returns")[0] or n.get("modifiers"):
            return None
        ps, args = (n.get("parameters") or {}).get("parameters") or [], self.w.args(call)
        outs = (n.get("returnParameters") or {}).get("parameters") or []
        if len(ps) != len(args) or at >= len(outs):
            return None
        vals = tuple((run.vals.get(bare(a).get("id")) or ends(tstr(a)) or (None,))[:2] for a in args)
        tag = (fid, vals, call.get("id"), id(run))
        if tag not in self.runs:
            if len(self.runs) > 400:
                return None
            sub = Run(self.w, fid, {p["id"]: (v[0], v[1], ()) for p, v in zip(ps, vals) if v[0] is not None and ends(tstr(p))}, True, 1)
            sub.bind = {p["id"]: (a, run) for p, a in zip(ps, args)}
            sub.body()
            self.runs[tag] = sub
        sub, out = self.runs[tag], []
        if self.w.steps > STEPS:
            return None
        for e in self.rets.get(fid, []):
            x = bare(e)
            if len(outs) > 1:
                if x.get("nodeType") != "TupleExpression":
                    out += self._returned(x, at, sub) or [(0, ALL, (sub.f.path, sub.line(x), sub.txt(x, 60)))]
                    continue
                x = x["components"][at]
            if x.get("id") in sub.vals or tstr(x).startswith("int_const"):
                out += self._bits(x, sub)               # a `return` no run of this call reaches says nothing
        if outs[at].get("name"):
            for v, _ in self.given.get(outs[at]["id"], []):
                out += self._given(v, sub, None)
        return out

    def _op(self, op, l, r, e, run, whole):
        a = lambda: self._bits(l, run)
        b = lambda: self._bits(r, run)
        const = lambda x: (lambda v: v[0] if v and v[0] == v[1] else None)(run.vals.get(bare(x).get("id")))
        here = (run.f.path, run.line(e), run.txt(e, 60))
        if op in ("|", "^"):
            return a() + b()
        if op == "&":
            m, x = (const(r), l) if const(r) is not None else (const(l), r)
            if m is None:
                p, q = a(), b()
                return p if sum(s[1] - s[0] for s in p) <= sum(s[1] - s[0] for s in q) else q
            out = []
            for lo, hi, t in self._bits(x, run):
                part = (m >> lo) & ((1 << (hi - lo)) - 1)
                if part:
                    out.append((lo + (part & -part).bit_length() - 1, lo + part.bit_length(), t))
            return out
        if op == "<<":
            k = run.vals.get(bare(r).get("id"))
            if not k or k[0] < 0:
                return whole
            if k[0] == k[1]:
                return [(lo + k[0], min(hi + k[0], ALL), here) for lo, hi, t in a() if lo + k[0] < ALL]
            return [(lo + k[0], min(hi + k[1], ALL), here) for lo, hi, t in a() if lo + k[0] < ALL]
        if op == ">>":
            k = const(r)
            return [(max(lo - k, 0), hi - k, t) for lo, hi, t in a() if hi > k] if k is not None else whole
        if op in ("+", "-"):
            p, q = a(), b()
            if len(p) <= 1 and len(q) <= 1 and whole and whole[0][1] < ALL:
                return whole
            if op == "+" and len(q) > len(p):
                p, q = q, p
            if not q:
                return p
            k = min(s[0] for s in q)
            touched = [s for s in p if s[1] > k]
            return [s for s in p if s[1] <= k] + [(min([k] + [s[0] for s in touched]), ALL, here)]
        return whole

    # ── the answer ──
    def field(self, arg, run, width):
        """The proof that a cut to `width` bits takes one number out of a packed word: (the first bit, the lines), or None."""
        x, shift = bare(arg), 0
        while x.get("nodeType") == "FunctionCall" and x.get("kind") == "typeConversion" and x.get("arguments") and ends(tstr(x)) and ends(tstr(x))[1] == MAX \
                and "bytes" not in tstr(x["arguments"][0]):
            x = bare(x["arguments"][0])
        if x.get("nodeType") == "BinaryOperation" and x.get("operator") == ">>":
            k = run.vals.get(bare(x["rightExpression"]).get("id"))
            if not k or k[0] != k[1]:
                return None
            shift, x = k[0], bare(x["leftExpression"])
        if x.get("nodeType") not in ("Identifier", "MemberAccess", "IndexAccess"):
            return None
        got = self.bits(x, run)
        if not got:
            return None
        end = shift + width
        inside = [s for s in got if shift <= s[0] and s[1] <= end]
        if not inside or any(s[0] < shift < s[1] or s[0] < end < s[1] for s in got):
            return None
        above = [s for s in got if s[0] >= end]
        below = [s for s in got if s[1] <= shift]
        say = lambda s, what: (s[2][0], s[2][1], f"`{s[2][2]}` {what}")
        span = lambda s: f"bits {s[0]} to {s[1] - 1}" if s[1] - s[0] > 1 else f"bit {s[0]}"
        lines, seen = [], set()
        for s, what in [(q, "fills " + span(q) + ", inside the cut") for q in inside[:3]] + \
                       [(q, "fills " + span(q) + ", which belong to another number") for q in below[-1:] + above[:2]]:
            if s[2][1] and s[2] not in seen:
                seen.add(s[2])
                lines.append(say(s, what))
        return shift, end, bool(above), lines, len(got)

    # ── where a number comes from, unchanged ──
    def origin(self, e, fn, seen=None):
        """The stored places a number is copied from without a change, or None when something else made it."""
        seen = seen if seen is not None else set()
        e = bare(e)
        nt = e.get("nodeType")
        if len(seen) > 200:
            return None
        if nt == "FunctionCall" and e.get("kind") == "typeConversion" and e.get("arguments"):
            a = e["arguments"][0]
            ra, rt = ends(tstr(a)), ends(tstr(e))
            return self.origin(a, fn, seen) if ra and rt and rt[0] <= ra[0] and ra[1] <= rt[1] else None
        if nt == "Conditional":
            a, b = self.origin(e["trueExpression"], fn, seen), self.origin(e["falseExpression"], fn, seen)
            return a | b if a is not None and b is not None else None
        if nt == "Literal":
            return set()
        if nt == "Identifier":
            i = e.get("referencedDeclaration")
            d = self.w.vars.get(i)
            if d is None:
                return None
            if d.get("constant"):
                return set()
            if not d.get("stateVariable"):
                if i in seen:
                    return set()
                seen.add(i)
                n = self.w.fns.get(fn) or {}
                ps = [p["id"] for p in (n.get("parameters") or {}).get("parameters") or []]
                srcs = list(self.given.get(i, []))
                if i in ps:
                    kin = self.w.kin.get(fn, [fn])
                    if any(self.w.fns[k].get("visibility") in ("external", "public") or k in self.w.as_value for k in kin):
                        return None
                    for k in kin:
                        for at, call in self.w.sites.get(k, []):
                            args = self.w.args(call)
                            if len(args) != len(ps):
                                return None
                            srcs.append((args[ps.index(i)], at))
                return self._all(srcs, seen)
        if nt in ("Identifier", "MemberAccess", "IndexAccess") and ends(tstr(e)):
            k = self.place(e)
            if k is None:
                return None
            base = tstr(e.get("expression")) if nt == "MemberAccess" else ""
            if " memory" in base and self.known(k):
                if ("m", k) in seen:
                    return set()
                seen.add(("m", k))
                return self._all(self.writes.get(k, []), seen)
            return {k} if " memory" not in base and " calldata" not in base else None
        return None

    def _all(self, srcs, seen):
        out = set()
        for v, at in srcs:
            if v.get("nodeType", "").startswith("@"):
                return None
            got = self.origin(v, at, seen)
            if got is None:
                return None
            out |= got
        return out if srcs else None
