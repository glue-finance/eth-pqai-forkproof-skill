"""What happens after a call failed, after an address answered "no code", after a `try` caught, and at the end of a transient mark.

Four checks ask what the code does on a way nobody likes to think of. Each is decided by following that way (ways.py):

  a low-level call     its flag is taken to be `false`, and every way from there must end in a revert. A function that hands
                       the flag to its callers passes the question on: then every call of it is followed the same way
  a `try`              every `catch` must end in a revert, and an answer of `true` or `false` that nobody reads leaves it open
  "no code there"      the address is taken to hold no code, and every way from there must end in a revert; the answer is
                       compared with zero and used for nothing else, and the address is used for nothing but being called
                       here, so nobody relies on today's answer tomorrow
  a transient mark     every entry point that can write it is walked from its first line with the mark at zero, and the mark
                       must be zero at every way out

Everything else stays open, with the line where a way goes on. "Refuses an address that HOLDS code" is never settled: that is
the question whether the caller is a person, which code cannot answer.
"""
import origin
import ways
from values import bare, ends, tstr

DEEP = 8                        # a flag handed on through more functions than this is not followed


class Outcomes:
    def __init__(self, world, functions, contracts):
        self.w, self.functions, self.contracts = world, functions, contracts
        self.free = ways.Ways(world)
        self.done, self.slots, self.kids = {}, {}, {}

    def name(self, fid):
        return (self.functions.get(fid) or {}).get("short") or self.w.fns[fid].get("name") or "a function"

    # ── every way after an expression gave one value ──
    def refused(self, fid, node, value, what, seen=()):
        """(True, lines) when every way after `node` gave `value` ends in a revert, (False, (path, line, why)) when one goes
        on, None when nothing in the project gets there."""
        tag = (fid, id(node), str(value))
        if tag not in self.done:
            self.done[tag] = None
            self.done[tag] = self._refused(fid, node, value, what, seen)
        return self.done[tag]

    def _refused(self, fid, node, value, what, seen):
        o = self.free.walk(fid, target=node, value=value)
        n, f = self.w.fns[fid], self.w.file_of[fid]
        here = f.line_of(node["src"])
        if o.leaves:
            p, ln, _ = o.leaves[0]
            return False, (p, ln, f"{what}, and this ends the call without a revert")
        if o.lost:
            return False, o.lost[0]
        if o.end is None:
            return (True, list(o.why)) if o.why else None
        outs = (n.get("returnParameters") or {}).get("parameters") or []
        # the first way back whose answer says nothing of the failure
        for p, ln, vals, _, _ in o.rets:
            if not any(isinstance(v, int) for v in vals):
                return False, (p, ln, f"{what}, and `{self.name(fid)}` goes on and returns here")
        vals = [o.end.get(("r", i)) if isinstance(o.end.get(("r", i)), int) else None for i in range(len(outs))]
        if all(v is None for v in vals):
            p, ln = o.rets[0][:2] if o.rets else (f.path, here)
            return False, (p, ln, f"{what}, and `{self.name(fid)}` goes on and returns here")
        said = ", ".join("anything" if v is None else ("false" if v == 0 else "true") if tstr(q) == "bool" else str(v) for v, q in zip(vals, outs))
        said = f"({said})" if len(outs) > 1 else said
        if n.get("nodeType") != "FunctionDefinition" or n.get("visibility") in ("external", "public") and (self.functions.get(fid) or {}).get("contractKind") != "library":
            return False, (o.rets[0][0], o.rets[0][1], f"{what}, and `{self.name(fid)}` answers {said} to whoever called it from outside")
        kin = self.w.kin.get(fid, [fid])
        if any(k in self.w.as_value for k in kin):
            return False, (f.path, f.line_of(n["src"]), f"`{self.name(fid)}` is also run through a variable: who reads its answer is not known")
        sites = [s for k in kin for s in self.w.sites.get(k, [])]
        if not sites or len(seen) >= DEEP:
            return None
        lines = list(o.why) + [(o.rets[0][0], o.rets[0][1], f"{what}: `{self.name(fid)}` then answers {said}")]
        for caller, call in sites:
            if caller is None or caller in seen:
                return False, (f.path, f.line_of(n["src"]), f"`{self.name(fid)}` is called from a place the reader does not follow")
            got = self.refused(caller, call, vals, f"`{self.name(fid)}` answers {said}", seen + (fid,))
            if got is None:
                continue                                    # nobody gets to this call
            if not got[0]:
                return got
            g = self.w.file_of[caller]
            lines += [(g.path, g.line_of(call["src"]), f"`{self.name(caller)}` calls it")] + got[1]
        return True, lines

    def answer(self, got, says, first):
        if got is None:
            return None
        if not got[0]:
            return origin.stuck(*got[1])
        lines = []
        for q in first + got[1]:
            if q not in lines:
                lines.append(q)
        # `if (!ok) revert`: the condition says it already, so the `revert` beside it needs no line of its own
        told = {(p, ln + d) for p, ln, s in lines if s.endswith("on this way, and this way ends in a revert") for d in range(4)}
        lines = [q for q in lines if not (q[2].endswith("ends this way in a revert") and (q[0], q[1]) in told)]
        return origin.proved(says, [origin.line(*q) for q in lines])

    # ── CALL-2 ──
    def low(self, q, node, n, f, r):
        if q.get("checked") is True:
            return None
        nodes = [node]
        if node.get("nodeType") == "InlineAssembly":
            op = q.get("op", "").split(" ")[-1]
            nodes = [y for y in yul_calls(node.get("AST")) if (y.get("functionName") or {}).get("name") == op and f.line_of(y["src"]) == q["line"]]
        got = []
        for x in nodes:
            value = [0] if x.get("nodeType") == "YulFunctionCall" or tstr(x) == "bool" else [0, None]
            got.append(self.refused(n["id"], x, value, "the call failed"))
        if not got or any(g is None for g in got):
            return None
        bad = next((g for g in got if not g[0]), None)
        lines = [x for g in got if g[0] for x in g[1]]
        return self.answer(bad or (True, lines), "A failure always reverts: with the flag at `false`, every way from this call ends in a revert.",
                           [(f.path, q["line"], "the call whose flag is followed")])

    # ── CALL-1 ──
    def tries(self, q, node, n, f, r):
        """`node`: the TryStatement."""
        lines, clauses = [], node.get("clauses") or []
        for c in clauses[1:]:
            o = self.block(n["id"], c.get("block"))
            ln = f.line_of(c["src"])
            if o.leaves or o.lost or o.end is not None or o.rets:
                p, at, why = (o.lost or [(f.path, o.rets[0][1] if o.rets else ln, "a way through this `catch` goes on without a revert")])[0]
                return origin.stuck(p, at, why)
            lines.append((f.path, ln, "this `catch` ends in a revert on every way: the whole call is undone, and it can be made again"))
        ps = ((clauses[0].get("parameters") or {}).get("parameters") or []) if clauses else []
        t = tstr(bare(node.get("externalCall")))
        if any(tstr(p) == "bool" and not (p.get("name") and names(clauses[0].get("block"), p["id"])) for p in ps) or (not ps and "bool" in t):
            return origin.stuck(f.path, f.line_of(node["src"]), "the function called answers `true` or `false`, and no line reads that answer: `false` goes on as if it had worked")
        if not lines:
            return None
        return origin.proved("Never goes on after a failure: every `catch` of this `try` ends in a revert.", [origin.line(*x) for x in lines])

    def block(self, fid, b):
        """One block of a function, walked with nothing known before it."""
        r = ways._Way(self.free, fid, None, None)
        r.returns.append([])
        r.at = len(r.mods)
        r.loops.append({"Break": [], "Continue": []})           # the loop this block may stand in: `break` and `continue` go on after it
        r.out.end = r.stmt(b, (None, {}))[1]
        for q in [q for them in r.loops.pop().values() for q in them]:
            r.out.end = r.out.end if r.out.end is not None else q[1] if q[1] is not None else q[0]
        return r.out

    # ── ID-2 ──
    def code(self, q, node, n, f, r):
        w = self.w
        if q.get("what") == "extcodehash" or q.get("what") == "codehash":
            return None
        if node.get("nodeType") == "InlineAssembly":
            calls = [y for y in yul_calls(node.get("AST")) if (y.get("functionName") or {}).get("name") == "extcodesize"]
            if len(calls) != 1:
                return None
            x, who = calls[0], (calls[0].get("arguments") or [{}])[0]
            ref = next((e.get("declaration") for e in node.get("externalReferences") or [] if e.get("src") == who.get("src")), None)
            up = yul_parent(node.get("AST"), x)
            if up.get("nodeType") != "YulFunctionCall" or (up.get("functionName") or {}).get("name") != "iszero":
                target = (up.get("variableNames") or [{}])[0] if up.get("nodeType") == "YulAssignment" else {}
                var = next((e.get("declaration") for e in node.get("externalReferences") or [] if e.get("src") == target.get("src")), None)
                if var is None or not self.zero_only(n, var):
                    return origin.stuck(f.path, f.line_of(x["src"]), "the length of the code is used for more than a comparison with zero")
        else:
            x = self.up(n, node)
            if x is None or x.get("memberName") != "length":
                return None
            up = self.up(n, x)
            if up is None or not compares_zero(up, x):
                var = up["declarations"][0]["id"] if up is not None and up.get("nodeType") == "VariableDeclarationStatement" and len(up.get("declarations") or []) == 1 else None
                if var is None or not self.zero_only(n, var):
                    return origin.stuck(f.path, f.line_of(x["src"]), "the length of the code is used for more than a comparison with zero")
            who = bare(node.get("expression"))
            ref = who.get("referencedDeclaration") if who.get("nodeType") == "Identifier" else None
        d = w.vars.get(ref)
        if d is None:
            return origin.stuck(f.path, f.line_of(node["src"]), "whose address this is, and where else it is used, is not one name the reader can follow")
        got = self.refused(n["id"], x, [0], "the address holds no code")
        if got is None or not got[0]:
            return self.answer(got, "", [])
        kept = self.kept(n, ref, d, f)
        if kept:
            return origin.stuck(*kept)
        return self.answer(got, "Only refuses: with no code at the address, every way from this question ends in a revert. The question is asked again at every call, and the address is used here for nothing but being called.",
                           [(f.path, q["line"], "the question: does the address hold code?")])

    def zero_only(self, n, var):
        """Is this local variable compared with zero, and used for nothing else?"""
        some = False
        for x, up in uses(n, var):
            if up is not None and compares_zero(up, x):
                some = True
            elif up is None or up.get("nodeType") != "Assignment" or bare(up.get("leftHandSide")) is not x:
                return False
        return some

    def kept(self, n, ref, d, f):
        """The line where the address goes somewhere its code may be relied on later, or None."""
        if d.get("stateVariable") and d.get("mutability") not in ("immutable", "constant"):
            return f.path, f.line_of(d["src"]), f"`{d.get('name')}` is stored: a later call relies on an answer given in this one"
        for x, up in uses(n, ref):
            top, p = x, up
            while p is not None and p.get("nodeType") == "FunctionCall" and p.get("kind") == "typeConversion":
                top, p = p, self.up(n, p)
            if p is None:
                return f.path, f.line_of(x["src"]), f"`{d.get('name')}` is used here in a way the reader does not follow"
            nt = p.get("nodeType")
            if nt == "MemberAccess" and (p.get("memberName") in ("code", "balance") or tstr(p).startswith("function ")):
                continue                                    # asked again, or called
            if nt == "BinaryOperation" and p.get("operator") in ("==", "!="):
                continue
            if nt == "FunctionCall":
                above = self.up(n, p)
                if above is not None and above.get("nodeType") in ("EmitStatement", "RevertStatement"):
                    continue
            return f.path, f.line_of(x["src"]), f"`{d.get('name')}` goes on from here: whether it still holds code later is not asked again where it is used"
        return None

    def up(self, n, node):
        """The node an expression stands in, without the parentheses around it."""
        if n["id"] not in self.kids:
            at, stack = {}, [(n, None)]
            while stack:
                x, p = stack.pop()
                if isinstance(x, list):
                    stack.extend((y, p) for y in x)
                elif isinstance(x, dict):
                    if x.get("nodeType"):
                        at[id(x)] = p
                        p = p if x.get("nodeType") == "TupleExpression" and len(x.get("components") or []) == 1 else x
                    stack.extend((v, p) for v in x.values() if isinstance(v, (dict, list)))
            self.kids[n["id"]] = at
        return self.kids[n["id"]].get(id(node))

    # ── STORE-1 ──
    def mark(self, q, node, n, f, r):
        """`node`: the assembly that holds a `tstore`, or the assignment of a `transient` variable."""
        places, first = [], None
        o = ways._Way(self.free, n["id"], None, None)
        if node.get("nodeType") == "InlineAssembly":
            for y in yul_calls(node.get("AST")):
                if (y.get("functionName") or {}).get("name") == "tstore":
                    p = self.slot(n, node, y["arguments"][0])
                    if p is None:
                        return origin.stuck(f.path, f.line_of(y["src"]), "the place of this mark is worked out while the contract runs, or handed in: the reader cannot tell which line clears it")
                    places.append(p)
        else:
            e = {}
            t = bare(node.get("leftHandSide") or node.get("subExpression") or {})
            p = o.place(t, e)
            if p is None:
                return origin.stuck(f.path, f.line_of(node["src"]), "which entry of the list or the mapping this writes is not fixed in the code: the reader cannot tell which line clears it")
            places.append(p)
        lines = []
        for p in dict.fromkeys(places):
            got = self.clean(p)
            if got is None:
                return None
            if not got[0]:
                return origin.stuck(*got[1])
            lines += [x for x in got[1] if x not in lines]
        return origin.proved("Cleared on every way out: every entry point that can write this mark was followed from its first line to every return, and the mark is zero at each. "
                             "A second call in the same transaction meets the mark as if it were the first.", [origin.line(*x) for x in lines])

    def slot(self, n, asm, y):
        """The place a word's number in assembly stands for, when the code fixes it."""
        w = ways._Way(self.free, n["id"], None, None)
        w.ext = {e.get("src"): e for e in asm.get("externalReferences") or []}
        w.yfns = {}
        env = {}
        ref = w.ext.get(y.get("src"))
        i = ref.get("declaration") if ref else None
        d = self.w.vars.get(i)
        if d is not None and not d.get("constant") and not d.get("stateVariable"):
            v = only_value(n, i)
            got = w.peek(v, {}) if v is not None else None
            if got is None:
                return None
            env[i] = got
        v = w.yev(y, env)
        if v is None or v == "h:":
            return None
        p = w.word(v)
        return "t:" + p if p.startswith("w(") else p

    def clean(self, place):
        """(True, lines) when every entry point that can write the mark leaves it at zero, (False, (path, line, why)) else."""
        if place in self.slots:
            return self.slots[place]
        self.slots[place] = None
        ws, w = ways.Ways(self.w, mark=place), self.w
        # the functions that write transient words at all, and every entry point that reaches one
        direct = {i for i, r in self.functions.items() if any(q["k"] == "tstore" for q in r["facts"]) and i in w.fns}
        ran = []
        for i, r in self.functions.items():
            n = w.fns.get(i)
            if n is None or n.get("nodeType") != "FunctionDefinition" or not n.get("body") or r["where"] == "test" or r["contractKind"] == "library" \
                    or n.get("visibility") not in ("external", "public") and n.get("kind") != "constructor" or not self.reaches(i) & direct:
                continue
            ran.append((i, r, n, ws.walk(i, m=0)))
        # a transient word is the contract's own: only the entry points of the contracts that write this one count, with those
        # they inherit and those that inherit them
        homes = {r["contract"] for i, r, n, o in ran if any(s[0] == place for s in o.sets)}
        homes = {c for c in self.contracts if any(c == h or c in self.line_of(h) or h in self.line_of(c) for h in homes)}
        lines, count, writers = [], 0, []
        for i, r, n, o in ran:
            if r["contract"] not in homes:
                continue
            sets = [s for s in o.sets if s[0] == place]
            s = next((s for s in o.sets if s[0] is None and s[1] == "tstore"), None)
            if s:
                self.slots[place] = (False, (s[2], s[3], f"`{self.name(i)}` also writes a transient word whose place is worked out while it runs: the reader cannot rule out that it is this one"))
                return self.slots[place]
            if o.lost:
                self.slots[place] = (False, o.lost[0])
                return self.slots[place]
            bad = next(((p, ln) for p, ln, m in o.leaves if m != 0), None)
            if bad is None and o.end is not None and o.end.get("M") != 0:
                f = w.file_of[i]
                bad = next(((p, ln) for p, ln, _, m, _ in o.rets if m != 0), None) if not n.get("modifiers") else None
                bad = bad or (f.path, f.line_of(n["src"]))
            if bad:
                self.slots[place] = (False, bad + (f"`{self.name(i)}` can end here with the mark still set: the reader found no line that clears it on this way",))
                return self.slots[place]
            if not sets:
                continue
            count += 1
            writers.append(self.name(i))
            for s in sets:
                x = (s[2], s[3], "the mark is set back to zero" if s[1] == 0 else "the mark is set" + (f" to {s[1]}" if isinstance(s[1], int) else ""))
                if x not in lines:
                    lines.append(x)
        if not count:
            return None
        some = ", ".join(f"`{x}`" for x in writers[:6]) + (f" and {len(writers) - 6} more" if len(writers) > 6 else "")
        f0 = lines[0] if lines else None
        if f0 is None:
            return None
        lines.append((f0[0], f0[1], f"entry points that can write it, each followed to every way out: {some}"))
        self.slots[place] = (True, lines)
        return self.slots[place]

    def line_of(self, c):
        return (self.contracts.get(c) or {}).get("linearNames") or []

    def reaches(self, i):
        """Every function a call of this one runs in the same contract: internal calls, libraries, modifiers, and what replaces
        them in a contract that inherits."""
        if i not in self.kids.setdefault("reach", {}):
            seen, stack = set(), [i]
            while stack:
                x = stack.pop()
                if x in seen:
                    continue
                seen.add(x)
                stack.extend(self.w.kin.get(x, ()))
                for c in (self.functions.get(x) or {}).get("calls") or ():
                    if c["kind"] not in ("external", "runtime", "self-external"):
                        stack.append(c["to"])
                n = self.w.fns.get(x) or {}
                stack.extend((m.get("modifierName") or {}).get("referencedDeclaration") for m in n.get("modifiers") or [])
            self.kids["reach"][i] = seen
        return self.kids["reach"][i]


# ── small readers of the tree ──
def walk(x):
    stack = [x]
    while stack:
        y = stack.pop()
        if isinstance(y, list):
            stack.extend(y)
        elif isinstance(y, dict):
            yield y
            stack.extend(v for v in y.values() if isinstance(v, (dict, list)))


def yul_calls(ast):
    return [y for y in walk(ast) if y.get("nodeType") == "YulFunctionCall"]


def yul_parent(ast, node):
    for y in walk(ast):
        for v in y.values():
            if v is node or isinstance(v, list) and any(q is node for q in v):
                return y
    return {}


def names(x, i):
    return any(y.get("referencedDeclaration") == i and y.get("nodeType") == "Identifier" for y in walk(x)) \
        or any(e.get("declaration") == i for y in walk(x) if y.get("nodeType") == "InlineAssembly" for e in y.get("externalReferences") or [])


def uses(n, i):
    """Every use of a variable in a function, with the node it stands in; a use inside assembly comes with None."""
    out, stack = [], [(n, None)]
    while stack:
        x, p = stack.pop()
        if isinstance(x, list):
            stack.extend((y, p) for y in x)
        elif isinstance(x, dict):
            if x.get("nodeType") == "Identifier" and x.get("referencedDeclaration") == i:
                out.append((x, p))
            if x.get("nodeType") == "InlineAssembly" and any(e.get("declaration") == i for e in x.get("externalReferences") or []):
                sized = [y["arguments"][0].get("src") for y in yul_calls(x.get("AST")) if (y.get("functionName") or {}).get("name") == "extcodesize"]
                out += [(x, None) for e in x["externalReferences"] if e.get("declaration") == i and e.get("src") not in sized
                        and not any(y.get("nodeType") == "YulAssignment" and any(v.get("src") == e.get("src") for v in y.get("variableNames") or [])
                                    and (y.get("value") or {}).get("nodeType") == "YulFunctionCall" and (y["value"].get("functionName") or {}).get("name") == "extcodesize" for y in walk(x.get("AST")))]
            q = p if x.get("nodeType") == "TupleExpression" and len(x.get("components") or []) == 1 else x if x.get("nodeType") else p
            stack.extend((v, q) for v in x.values() if isinstance(v, (dict, list)))
    return out


def only_value(n, i):
    """The expression a local variable is declared with, when nothing assigns it again."""
    got = None
    for x in walk(n):
        if x.get("nodeType") == "VariableDeclarationStatement" and len(x.get("declarations") or []) == 1 and (x["declarations"][0] or {}).get("id") == i:
            got = x.get("initialValue")
        if x.get("nodeType") == "Assignment" and any(y.get("referencedDeclaration") == i for y in walk(x.get("leftHandSide")) if y.get("nodeType") == "Identifier"):
            return None
        if x.get("nodeType") == "InlineAssembly":
            ext = {e.get("src") for e in x.get("externalReferences") or [] if e.get("declaration") == i}
            if any(v.get("src") in ext for y in walk(x.get("AST")) if y.get("nodeType") == "YulAssignment" for v in y.get("variableNames") or []):
                return None
    return got


def compares_zero(up, x):
    if up.get("nodeType") != "BinaryOperation" or up.get("operator") not in ("==", "!=", ">"):
        return False
    other = bare(up["rightExpression"] if bare(up["leftExpression"]) is x else up["leftExpression"])
    if up["operator"] == ">" and bare(up["leftExpression"]) is not x:
        return False
    return tstr(other) == "int_const 0"
