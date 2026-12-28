"""Every way a function can go on from one point: what the provers of `settled.py` follow a small value with.

The reader walks a function statement by statement and keeps what is certain: the value of a local variable when the code
fixes it (`false`, 0, a constant), the value of ONE mark the question is about (a stored variable, or a transient word), and
the first call on the way that hands control to outside code. Where two ways meet, only what both know stays known. It
follows internal calls with the values they are given, and the modifiers around a function in their order.

Three questions are asked with it:

  a call failed        start where a call answered `false` (or an address answered that it holds no code) and follow every
                       way from there: does each one end in a revert?
  a mark is set        start an entry point with the mark at the value a lock gives it: does every way end in a revert?
  a mark is left       start an entry point with the mark at zero: is it zero at every way out?

What it cannot follow is said and never skipped: a function called through a variable, a function without a body, a call
that goes round in circles, assembly that writes a word whose place is not fixed in the code. The walk then has a `lost`
line, and no proof rests on a walk that has one. A `for` or a `while` is walked until nothing new is learned, so a second
turn is part of the answer: in `for (...) { (ok, ) = a.call(d); } require(ok);` the first failure is forgotten by the second
turn, and the walk sees it.
"""
import re

from values import bare, ends, tstr

LIMIT = 900_000                 # steps for one project; past it every walk is lost, and nothing more is proved
SOME = "+"                      # a number that is certain to be above zero, and not more is known of it
OPEN = ("call", "delegatecall", "callcode", "transfer", "send", "staticcall")
KEPT = ("M", "O", "R")          # what outlives a function: the mark's value, the first call to outside code, and whether a stored
                                # value was read while the mark was not set (kept for a lock only)


class Dead(Exception):
    """This way ends in a revert."""


class Gone(Exception):
    """This way ends the whole call at once and keeps what it did (`return` or `stop` in assembly)."""


def join(a, b):
    """What is still certain where two ways meet."""
    if a is None or b is None:
        return b if a is None else a
    out = {k: v for k, v in a.items() if k not in ("O", "R") and b.get(k) == v and type(b.get(k)) is type(v)}
    for k in ("O", "R"):
        if k in a or k in b:
            out[k] = a.get(k) or b.get(k)
    return out


class Walk:
    """What one walk of one function found."""

    def __init__(self):
        self.end = None             # what is certain where the function returns; None when it never does
        self.rets = []              # (path, line, values, mark, was control handed out) of every return
        self.leaves = []            # (path, line, mark) of every `return` or `stop` in assembly
        self.calls = []             # (mark, path, line, text, kind) of every call that hands control to outside code
        self.still = []             # (path, line, text) of every call out that cannot write (static)
        self.sets = []              # (place, value, path, line) of every write whose place is fixed ("?" for a value that is not), and
                                    # (None, "tstore" | "sstore", path, line) of one in assembly whose place is not
        self.writes = []            # (line, name, first call out before it) of every stored value the function itself writes
        self.late = {}              # function -> (path, line) of a stored value it writes after outside code ran, wherever on the way that was
        self.why = []               # (path, line, text) of what ended a followed way in a revert
        self.friends = []           # (path, line, text) of what shows that a contract called is this one's own creation
        self.lost = []              # (path, line, text) of what could not be followed

    def take(self, o):
        """Another function's findings, met on the way."""
        for k, v in o.late.items():
            self.late.setdefault(k, v)
        for k in ("leaves", "calls", "still", "sets", "why", "friends", "lost"):
            mine = getattr(self, k)
            for q in getattr(o, k):
                if q not in mine:
                    mine.append(q)


class Ways:
    """All walks of one project. `mark`: the place the walks follow; `keeps`: does the mark keep its value while outside code
    runs (true for a lock whose every writer refuses while it is set)? `shut`: the value of the mark that keeps outside code
    from coming back; a call made while the mark has it is not counted as control handed out, and neither is one made before
    the mark was set when nothing stored had been read until then: all that follows is read after that code was done."""

    def __init__(self, world, mark=None, keeps=False, shut=None):
        self.w, self.mark, self.keeps, self.shut = world, mark, keeps, shut
        self.memo, self.steps = {}, 0
        self.friend = None          # says of a call whether it goes to a contract this one created, that calls nobody (locks.py)

    def walk(self, fid, args=(), m=None, target=None, value=None, handed=None):
        """One function, from its first line; with `target`, only the ways after that expression gave `value`."""
        r = _Way(self, fid, target, value)
        env = r.enter(args, m, handed)
        r.go((env, None) if target is not None else (None, env))
        return r.out

    def called(self, fid, args, m, handed, stack, read=False):
        tag = (fid, tuple(args), m if m is None else (type(m).__name__, m), bool(handed), bool(read))
        if tag not in self.memo:
            if fid in stack or len(stack) > 40 or self.steps > LIMIT:
                o, f = Walk(), self.w.file_of[fid]
                o.lost.append((f.path, f.line_of(self.w.fns[fid]["src"]), f"`{self.w.fns[fid].get('name')}` is reached in a circle, or lies too deep to follow"))
                o.end = {"O": (f.path, f.line_of(self.w.fns[fid]["src"]), "a call the reader did not follow")}
                return o
            r = _Way(self, fid, None, None, stack + (fid,))
            r.go((None, r.enter(args, m, handed, read)))
            self.memo[tag] = r.out
        return self.memo[tag]


class _Way:
    def __init__(self, ways, fid, target, value, stack=None):
        self.ws, self.w, self.fid, self.stack = ways, ways.w, fid, stack or (fid,)
        self.n, self.f = self.w.fns[fid], self.w.file_of[fid]
        self.target, self.value, self.hit = target, value, False
        self.un = not self.w.new(self.f.path)   # does arithmetic wrap here: inside `unchecked`, or under an old compiler?
        self.out, self.loops, self.returns, self.at = Walk(), [], [], 0
        self.over = self._over(self.n, target) if target is not None else set()
        self.failing = False                    # is the expression being read on the way where the target just gave `value`?
        self.loud = True                        # is it read on a followed way? What is met on the others is not written down
        self.mods = []
        for m in self.n.get("modifiers") or []:
            i = (m.get("modifierName") or {}).get("referencedDeclaration")
            if i in self.w.fns and self.w.fns[i]["nodeType"] == "ModifierDefinition":
                them = [k for k in self.w.kin.get(i, [i]) if self.w.fns[k].get("body")]
                if len(them) != 1:
                    self.lost(m, f"the modifier `{self.w.fns[i].get('name')}` is replaced in a contract that inherits: which one runs is not fixed here")
                else:
                    self.mods.append((them[0], m.get("arguments") or []))

    def _over(self, n, target):
        """The nodes that hold the target: only a statement among them is read twice."""
        out = set()

        def go(x):
            if x is target:
                return True
            hit = False
            for v in (x.values() if isinstance(x, dict) else x):
                if isinstance(v, (dict, list)) and go(v):
                    hit = True
            if hit:
                out.add(id(x))
            return hit
        go(n)
        return out

    # ── small helpers ──
    def line(self, e):
        return self.f.line_of(e["src"]) if isinstance(e, dict) and "src" in e else 0

    def txt(self, e, n=70):
        s = " ".join(self.f.slice(bare(e).get("src", "0:0:0")).split())
        return s if len(s) <= n else s[:n - 1] + "\u2026"

    def lost(self, e, why):
        q = (self.f.path, self.line(e), why)
        if self.loud and q not in self.out.lost:
            self.out.lost.append(q)

    def why(self, e, text):
        q = (self.f.path, self.line(e), text)
        if q not in self.out.why:
            self.out.why.append(q)

    def enter(self, args, m, handed, read=False):
        env = {}
        for p, v in zip((self.n.get("parameters") or {}).get("parameters") or [], args):
            if v is not None:
                env[p["id"]] = v
        for p in (self.n.get("returnParameters") or {}).get("parameters") or []:
            if ends(tstr(p)):
                env[p["id"]] = 0
        if m is not None:
            env["M"] = m
        if handed:
            env["O"] = handed
        if read:
            env["R"] = True
        return env

    # ── a function with its modifiers ──
    def go(self, S):
        S = self.layer(0, S)
        self.out.end = S[1]

    def layer(self, k, S):
        """The k-th modifier around the rest; past the last one, the body itself."""
        self.returns.append([])
        was = self.at
        self.at = k
        if k < len(self.mods):
            i, args = self.mods[k]
            mod, f, n = self.w.fns[i], self.f, self.n
            ps = (mod.get("parameters") or {}).get("parameters") or []
            S = self.each(S, args, lambda env: [self.ev(a, env) for a in args], lambda env, vals: self.bind(env, ps, vals))
            self.f, self.n = self.w.file_of[i], mod
            S = self.stmt(mod["body"], S)
            back = self.returns.pop()
            for s in back:
                S = self.meet(S, s)
            self.f, self.n = f, n
        else:
            S = self.stmt(self.n.get("body"), S)
            outs = (self.n.get("returnParameters") or {}).get("parameters") or []
            if S[1] is not None:
                vals = [S[1].get(p["id"]) for p in outs]
                self.returned(self.n, S[1], vals, end=True)
            for e in S:
                if e is not None:
                    e.update({("r", i): e[p["id"]] for i, p in enumerate(outs) if p["id"] in e})
            for s in self.returns.pop():
                S = self.meet(S, s)
        self.at = was
        return S

    def bind(self, env, ps, vals):
        for p, v in zip(ps, vals):
            env.pop(p["id"], None)
            if v is not None:
                env[p["id"]] = v

    def returned(self, s, env, vals, end=False):
        ln = self.f.pos(self.f.span(s["src"])[0] + max(self.f.span(s["src"])[1] - 1, 0))[0] if end else self.line(s)
        q = (self.f.path, ln, tuple(vals), env.get("M"), bool(env.get("O")))
        if q not in self.out.rets:
            self.out.rets.append(q)

    # ── the two states: (not there yet, on a followed way) ──
    def meet(self, a, b):
        return join(a[0], b[0]), join(a[1], b[1])

    def reads(self, S, node, f):
        """Read an expression in both states: a list of (followed?, what is certain after it, its value). Where the target
        lies in it, the first state goes on twice: once as if the call had worked, once as if it had just failed."""
        out = []
        for hot, env in enumerate(S):
            if env is None:
                continue
            modes = (False, True) if not hot and id(node) in self.over or node is self.target else (False,)
            if hot:
                modes = (False,)
            for fail in modes:
                e = dict(env)
                was, self.failing, self.loud = self.failing, fail, bool(hot or fail)
                try:
                    v = f(e)
                    out.append((1 if hot or fail else 0, e, v))
                except Dead as d:
                    if (hot or fail) and d.args:
                        self.why(d.args[0], d.args[1])
                except Gone as g:
                    if hot or fail:
                        self.out.leaves.append((self.f.path, self.line(g.args[0]), g.args[1]))
                self.failing, self.loud = was, True
        return out

    def each(self, S, node, f, then=None):
        """Read an expression for what it does; `then` keeps its value."""
        got = [None, None]
        for hot, env, v in self.reads(S, node, f):
            if then:
                then(env, v)
            got[hot] = join(got[hot], env) if got[hot] is not None else env
        return tuple(got)

    # ── statements ──
    def stmt(self, s, S):
        self.ws.steps += 1
        if not s or (S[0] is None and S[1] is None):
            return S
        if self.ws.steps > LIMIT:
            self.lost(s, "the project has too many ways to follow them all")
            return S
        nt = s.get("nodeType")
        if nt in ("Block", "UncheckedBlock"):
            was, self.un = self.un, self.un or nt == "UncheckedBlock"
            for q in s.get("statements") or []:
                S = self.stmt(q, S)
            self.un = was
            return S
        if nt == "ExpressionStatement":
            return self.each(S, s, lambda env: self.many(s["expression"], env))
        if nt == "VariableDeclarationStatement":
            return self.each(S, s, lambda env: self.many(s["initialValue"], env) if s.get("initialValue") else None,
                             lambda env, v: self.declare(s, env, v))
        if nt == "IfStatement":
            return self.fork(s, S, s["condition"], lambda env: self.ev(s["condition"], env),
                             lambda q: self.stmt(s.get("trueBody"), q), lambda q: self.stmt(s.get("falseBody"), q))
        if nt in ("ForStatement", "WhileStatement", "DoWhileStatement"):
            return self.loop(s, nt, S)
        if nt == "Return":
            e = s.get("expression")
            outs = (self.n.get("returnParameters") or {}).get("parameters") or []

            def keep(env, v):
                vals = [env.get(p["id"]) for p in outs] if e is None else (v if isinstance(v, list) and len(v) == len(outs) else [None] * len(outs))
                for i, one in enumerate(vals):
                    env.pop(("r", i), None)
                    if one is not None:
                        env[("r", i)] = one
                env["_r"] = tuple(vals)
            S = self.each(S, s, lambda env: self.many(e, env) if e is not None else None, keep)
            if S[1] is not None:
                self.returned(s, S[1], S[1].get("_r") or [S[1].get(("r", i)) for i in range(len(outs))])
            for q in S:
                if q is not None:
                    q.pop("_r", None)
            self.returns[-1].append(S)
            return None, None
        if nt == "RevertStatement":
            def ends_here(env):
                self.ev(s.get("errorCall"), env)
                raise Dead(s, f"`{self.txt(s)}` ends this way in a revert")
            return self.each(S, s, ends_here)
        if nt == "EmitStatement":
            return self.each(S, s, lambda env: self.ev(s.get("eventCall"), env))
        if nt == "TryStatement":
            S = self.each(S, s.get("externalCall"), lambda env: self.many(s.get("externalCall"), env))
            out = (None, None)
            for c in s.get("clauses") or []:
                out = self.meet(out, self.stmt(c.get("block"), tuple(None if q is None else dict(q) for q in S)))
            return out
        if nt == "InlineAssembly":
            self.ext = {r.get("src"): r for r in s.get("externalReferences") or []}
            top = s.get("AST") or {}
            self.yfns = {y.get("name"): y for y in top.get("statements") or [] if y.get("nodeType") == "YulFunctionDefinition"}
            self.asm = s
            return self.yul(top, S)
        if nt == "PlaceholderStatement":
            if self.at < len(self.mods) and self.n is self.w.fns[self.mods[self.at][0]]:
                f, n = self.f, self.n
                self.f, self.n = self.w.file_of[self.fid], self.w.fns[self.fid]
                S = self.layer(self.at + 1, S)
                self.f, self.n = f, n
                return S
            if S[1] is not None:                # a modifier walked by itself: the body it wraps is not known
                self.returned(s, S[1], [])
                self.lost(s, "the body this modifier wraps is not known here")
            return S
        if nt in ("Break", "Continue"):
            if self.loops:
                self.loops[-1][nt].append(S)
            return None, None
        return S

    def fork(self, s, S, c, read, yes, no):
        """An `if`: a way whose condition is certain takes one branch only."""
        out = (None, None)
        for hot, env, v in self.reads(S, c, read):
            one = lambda e: (e, None) if not hot else (None, e)
            a = b = None
            if v != 0 or v is None:
                a = self.refine(dict(env), c, True)
            if v is None or v == 0:
                b = self.refine(dict(env), c, False)
            ra = yes(one(a)) if a is not None else (None, None)
            rb = no(one(b)) if b is not None else (None, None)
            if hot and isinstance(v, int) and (ra if v else rb) == (None, None) and c.get("src"):
                self.why(c, f"`{self.txt(c)}` is {'true' if v else 'false'} on this way, and this way ends in a revert")
            out = self.meet(out, self.meet(ra, rb))
        return out

    def loop(self, s, nt, S):
        if s.get("initializationExpression"):
            S = self.stmt(s["initializationExpression"], S)
        c, out = s.get("condition"), (None, None)
        if nt == "DoWhileStatement":
            S, out = self.turn(s, S)
        for _ in range(12):
            go = stay = S
            if c:
                go, stay = (None, None), (None, None)
                for hot, env, v in self.reads(S, c, lambda env: self.ev(c, env)):
                    one = lambda e: (e, None) if not hot else (None, e)
                    if v is None or v != 0:
                        go = self.meet(go, one(self.refine(dict(env), c, True)))
                    if v is None or v == 0:
                        stay = self.meet(stay, one(self.refine(dict(env), c, False)))
            else:
                stay = (None, None)
            end, broke = self.turn(s, go)
            out = self.meet(out, broke)
            nxt = self.meet(S, end)
            if nxt == S:
                return self.meet(out, stay)
            S = nxt
        self.lost(s, "a loop whose turns do not settle")
        return self.meet(out, S)

    def turn(self, s, S):
        """One turn of a loop: (what holds before the next turn, what holds after a `break`)."""
        self.loops.append({"Break": [], "Continue": []})
        S = self.stmt(s.get("body"), S)
        got = self.loops.pop()
        for q in got["Continue"]:
            S = self.meet(S, q)
        if s.get("loopExpression"):
            S = self.stmt(s["loopExpression"], S)
        out = (None, None)
        for q in got["Break"]:
            out = self.meet(out, q)
        return S, out

    def declare(self, s, env, v):
        ds = s.get("declarations") or []
        if not s.get("initialValue"):
            v = [0 if d and ends(tstr(d)) else None for d in ds]
        for i, d in enumerate(ds):
            if d:
                env.pop(d["id"], None)
                if v and i < len(v) and v[i] is not None:
                    env[d["id"]] = v[i]

    # ── what a condition teaches ──
    def peek(self, e, env):
        """The value of an expression that does nothing: a name, a literal, a comparison of such."""
        x = bare(e)
        nt = x.get("nodeType")
        if nt in ("Literal", "Identifier"):
            return self.ev(x, env)
        if nt == "MemberAccess" and x.get("referencedDeclaration") in self.w.vars:
            return self.ev(x, env) if bare(x.get("expression")).get("nodeType") in ("Identifier", "MemberAccess") else None
        if nt == "UnaryOperation" and x.get("operator") == "!":
            v = self.peek(x["subExpression"], env)
            return None if not isinstance(v, int) else int(not v)
        if nt == "FunctionCall" and x.get("kind") == "typeConversion" and x.get("arguments"):
            v = self.peek(x["arguments"][0], env)
            r = ends(tstr(x))
            return v if isinstance(v, int) and r and r[0] <= v <= r[1] else None
        if nt == "BinaryOperation" and x.get("operator") in ("==", "!=", "&&", "||"):
            return self.op(x["operator"], self.peek(x["leftExpression"], env), self.peek(x["rightExpression"], env))
        return None

    def refine(self, env, c, truth):
        """What is certain once `c` is known to be true (or false); None when that cannot be."""
        x = bare(c)
        nt = x.get("nodeType")
        if nt is None or nt.startswith("Yul"):
            return env
        known = self.peek(x, env)
        if isinstance(known, int) and bool(known) != truth:
            return None
        if nt == "UnaryOperation" and x.get("operator") == "!":
            return self.refine(env, x["subExpression"], not truth)
        if nt == "BinaryOperation" and x.get("function") is None:
            op, l, r = x.get("operator"), x["leftExpression"], x["rightExpression"]
            if (op == "&&" and truth) or (op == "||" and not truth):
                env = self.refine(env, l, truth)
                return self.refine(env, r, truth) if env is not None else None
            if op in ("==", "!="):
                a, b = self.peek(l, env), self.peek(r, env)
                for one, x_, y_ in ((l, a, b), (r, b, a)):
                    if x_ is None and y_ is not None:
                        if (op == "==") == truth:
                            self.learn(one, y_, env)
                        elif y_ == 0 and (ends(tstr(one)) or (1, 0))[0] == 0:
                            self.learn(one, SOME, env)
            if op in (">", "<") and truth:
                one, zero = (l, r) if op == ">" else (r, l)
                if self.peek(zero, env) == 0 and self.peek(one, env) is None and (ends(tstr(one)) or (1, 0))[0] == 0:
                    self.learn(one, SOME, env)
            return env
        if tstr(x) == "bool":
            self.learn(x, int(truth), env)
        return env

    def learn(self, e, v, env):
        x = bare(e)
        if x.get("nodeType") == "Identifier":
            d = self.w.vars.get(x.get("referencedDeclaration"))
            if d is not None and not d.get("stateVariable") and not d.get("constant"):
                env[x["referencedDeclaration"]] = v
                return
        if self.ws.mark and x.get("nodeType") in ("Identifier", "MemberAccess") and self.place(x, env) == self.ws.mark:
            env["M"] = v

    # ── places ──
    def place(self, e, env):
        """The stored place an expression names, as a text that is the same wherever the same place is named; None when the
        code does not fix it."""
        x = bare(e)
        nt = x.get("nodeType")
        if nt == "Identifier":
            i = x.get("referencedDeclaration")
            d = self.w.vars.get(i)
            if d is None or d.get("constant"):
                return None
            if d.get("stateVariable"):
                return f"s{i}"
            v = env.get(i)
            return v[2:] if isinstance(v, str) and v.startswith("p:") else None
        if nt == "MemberAccess" and x.get("referencedDeclaration") in self.w.vars:
            b = bare(x.get("expression"))
            if self.w.vars[x["referencedDeclaration"]].get("stateVariable"):
                return f"s{x['referencedDeclaration']}"
            p = self.place(b, env)
            return f"{p}.{x['referencedDeclaration']}" if p else None
        if nt == "FunctionCall" and " storage" in tstr(x):
            v = self.ev(x, env)
            return v[2:] if isinstance(v, str) and v.startswith("p:") else None
        return None

    def write(self, t, v, env, node):
        """A place takes a value (None: any value)."""
        t = bare(t)
        nt = t.get("nodeType")
        if nt == "TupleExpression":
            for i, c in enumerate(t.get("components") or []):
                if c:
                    self.write(c, v[i] if isinstance(v, list) and i < len(v) else None, env, node)
            return
        if isinstance(v, list):
            v = v[0] if len(v) == 1 else None
        if nt == "Identifier":
            d = self.w.vars.get(t.get("referencedDeclaration")) or {}
            if not d.get("stateVariable"):
                env.pop(d.get("id"), None)
                if v is not None:
                    env[d["id"]] = v
                return
        x, field = t, None
        while x.get("nodeType") in ("MemberAccess", "IndexAccess"):
            if x.get("nodeType") == "IndexAccess" and x.get("indexExpression"):
                self.ev(x["indexExpression"], env)
            field = field or x.get("referencedDeclaration")
            x = bare(x.get("expression") or x.get("baseExpression"))
        if x.get("nodeType") == "Identifier":
            d = self.w.vars.get(x.get("referencedDeclaration")) or {}
            if not d.get("stateVariable") and "storage" not in (d.get("storageLocation") or ""):
                return                                      # a structure or a list in memory: nothing is kept of it
        elif x.get("nodeType") == "FunctionCall" and " storage" not in tstr(x):
            return
        p = self.place(t, env)
        self.stored(p, v, env, node, self.txt(t, 50), field or x.get("referencedDeclaration"))

    def stored(self, p, v, env, node, name, last=None):
        ln = self.line(node)
        if len(self.stack) == 1 and self.loud:
            q = (ln, name, env.get("O"))
            if q not in self.out.writes:
                self.out.writes.append(q)
        if env.get("O") and self.loud and not (self.ws.shut is not None and p == self.ws.mark):
            self.out.late.setdefault(self.fid, (self.f.path, ln))
        if p and self.loud:
            q = (p, "?" if v is None else v, self.f.path, ln)
            if q not in self.out.sets:
                self.out.sets.append(q)
        mark = self.ws.mark
        if not mark:
            return
        if p == mark:
            env.pop("M", None)
            if v is not None:
                env["M"] = v
            if self.ws.shut is not None and v == self.ws.shut and type(v) is type(self.ws.shut) and not env.get("R"):
                env.pop("O", None)          # the lock is taken, and nothing stored was read before: what ran before it is done
        elif p is None:
            # a place that is not fixed: it can be the mark when it names the same member (a word written by its number in
            # assembly is judged where it is written)
            if last and mark.split(".")[-1].lstrip("s") == str(last):
                env.pop("M", None)
        elif mark.startswith(p + "."):
            env.pop("M", None)

    def handed(self, env, e, text, kind):
        """Control goes to outside code here."""
        q = (env.get("M"), self.f.path, self.line(e), text, kind)
        if self.loud and q not in self.out.calls:
            self.out.calls.append(q)
        if self.ws.shut is None or env.get("M") != self.ws.shut or kind in ("delegatecall", "callcode", "pointer", "missing"):
            env.setdefault("O", (self.f.path, self.line(e), text))
        # code run by a `delegatecall` writes this contract's own words; any other code can only call back
        if self.ws.mark and (kind in ("delegatecall", "callcode", "pointer", "missing") or not self.ws.keeps and env.get("M") != 0):
            env.pop("M", None)

    def seen(self, env):
        """A stored value is read here."""
        if self.ws.shut is not None and env.get("M") != self.ws.shut:
            env["R"] = True

    def quiet(self, e, text):
        q = (self.f.path, self.line(e), f"`{self.txt(e, 60)}` {text}")
        if self.loud and q not in self.out.still:
            self.out.still.append(q)

    # ── expressions ──
    def op(self, op, a, b):
        if op == "&&":
            return 0 if a == 0 or b == 0 else 1 if isinstance(a, int) and isinstance(b, int) else None
        if op == "||":
            return 1 if (isinstance(a, int) and a) or (isinstance(b, int) and b) else 0 if a == 0 and b == 0 else None
        if SOME in (a, b):
            other = b if a == SOME else a
            if other == 0 and isinstance(other, int):
                return {"==": 0, "!=": 1}.get(op, 1 if op == (">" if a == SOME else "<") else SOME if op in ("+", "|") else 0 if op in ("*", "&") else None)
            return SOME if op == "|" else None
        if isinstance(a, str) and isinstance(b, str):
            return int(op == "==") if a == b != "h:" and op in ("==", "!=") else None
        if not isinstance(a, int) or not isinstance(b, int):
            return 0 if op in ("&", "*") and (a == 0 or b == 0) and type(a or b or 0) in (int, type(None)) else None
        got = {"==": a == b, "!=": a != b, "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}.get(op)
        if got is not None:
            return int(got)
        if op in ("&", "|", "^"):
            return {"&": a & b, "|": a | b, "^": a ^ b}[op]
        return a + b if op == "+" and a + b < 256 else None

    def ev(self, e, env):
        v = self.many(e, env)
        return v[0] if v and len(v) == 1 else None

    def many(self, e, env):
        """The values of an expression, one by one, None for each that is not fixed; and everything it does is done."""
        x = bare(e)
        self.ws.steps += 1
        got = self.raw(x, env)
        if x is self.target and x:
            self.hit = True
            return list(self.value) if self.failing else [None] * len(self.value)
        return got

    def raw(self, x, env):
        nt = x.get("nodeType")
        if nt == "Literal":
            if tstr(x) == "bool":
                return [int(x.get("value") == "true")]
            m = re.match(r"int_const (\d+)$", tstr(x))
            return [int(m.group(1)) if m else None]
        m = re.match(r"int_const (\d+)$", tstr(x))
        if m:
            return [int(m.group(1))]
        if nt == "Identifier":
            i = x.get("referencedDeclaration")
            d = self.w.vars.get(i)
            if d is None:
                return [None]
            if d.get("constant"):
                return [self.constant(i)]
            if d.get("stateVariable"):
                if self.ws.mark == f"s{i}":
                    return [env.get("M")]
                if d.get("mutability") != "immutable":
                    self.seen(env)
                return [f"p:s{i}" if ends(tstr(x)) is None else None]
            return [env.get(i)]
        if nt == "TupleExpression":
            return [self.ev(c, env) if c else None for c in x.get("components") or []]
        if nt == "UnaryOperation":
            op = x.get("operator")
            v = self.ev(x["subExpression"], env)
            if op == "!":
                return [int(not v) if isinstance(v, int) else None]
            if op in ("++", "--", "delete"):
                self.write(x["subExpression"], 0 if op == "delete" else None, env, x)
            return [None]
        if nt == "BinaryOperation":
            op, l, r = x.get("operator"), x["leftExpression"], x["rightExpression"]
            a = self.ev(l, env)
            if op in ("&&", "||"):
                stop = 0 if op == "&&" else 1
                if isinstance(a, int) and bool(a) == bool(stop):
                    return [stop]
                other = self.refine(dict(env), l, op == "&&")
                if other is None:
                    return [stop]
                try:
                    b = self.ev(r, other)
                except Dead:                    # the second half never comes back: only the ways that skip it go on
                    if isinstance(a, int):
                        raise
                    return [stop]
                left = dict(env)
                env.clear()
                env.update(join(left, other) if a is None else other)
                return [self.op(op, a, b)]
            b = self.ev(r, env)
            v = self.op(op, a, b) if x.get("function") is None else None
            if v is None and op == "+" and not self.un and (ends(tstr(x)) or (1, 0))[0] == 0 and any(q == SOME or isinstance(q, int) and q > 0 for q in (a, b)):
                v = SOME                        # checked arithmetic: a sum with a part above zero is above zero, or reverts
            return [v]
        if nt == "Conditional":
            c = self.ev(x["condition"], env)
            ways, dead = [], Dead()
            for truth, side in ((True, "trueExpression"), (False, "falseExpression")):
                if isinstance(c, int) and bool(c) != truth:
                    continue
                e = self.refine(dict(env), x["condition"], truth)
                if e is None:
                    continue
                try:
                    ways.append((self.many(x[side], e), e))
                except Dead as d:
                    dead = d
            if not ways:
                raise dead
            env_ = ways[0][1] if len(ways) == 1 else join(ways[0][1], ways[1][1])
            env.clear()
            env.update(env_)
            vals = ways[0][0]
            if len(ways) == 2:
                vals = [a if a == b and type(a) is type(b) else None for a, b in zip(vals, ways[1][0])] if len(vals) == len(ways[1][0]) else [None]
            return vals
        if nt == "Assignment":
            op = x.get("operator")
            v = self.many(x["rightHandSide"], env)
            if op != "=":
                a = self.ev(x["leftHandSide"], env)
                v = [self.op(op[:-1], a, v[0] if v and len(v) == 1 else None)]
            self.write(x["leftHandSide"], v, env, x)
            return v
        if nt == "MemberAccess":
            i = x.get("referencedDeclaration")
            d = self.w.vars.get(i)
            if d is not None and d.get("constant"):
                return [self.constant(i)]
            b = bare(x.get("expression"))
            v = self.ev(b, env) if b else None
            if d is not None:
                p = f"s{i}" if d.get("stateVariable") else f"{v[2:]}.{i}" if isinstance(v, str) and v.startswith("p:") else None
                if p:
                    if p == self.ws.mark:
                        return [env.get("M")]
                    self.seen(env)
                    return [f"p:{p}" if ends(tstr(x)) is None else None]
            return [None]
        if nt in ("IndexAccess", "IndexRangeAccess"):
            for k in ("baseExpression", "indexExpression", "startExpression", "endExpression"):
                if x.get(k):
                    self.ev(x[k], env)
            return [None]
        if nt == "FunctionCallOptions":
            for o in x.get("options") or []:
                self.ev(o, env)
            return self.many(x.get("expression"), env)
        if nt == "FunctionCall":
            return self.call(x, env)
        return [None]

    def constant(self, i):
        """A constant: its number, or its own text when it is no plain number (`keccak256("…")`), without the spaces."""
        d = self.w.vars[i]
        v = bare(d.get("value"))
        m = re.match(r"int_const (\d+)$", tstr(v))
        if m:
            return int(m.group(1))
        if tstr(v) == "bool" and v.get("nodeType") == "Literal":
            return int(v.get("value") == "true")
        if v.get("nodeType") == "Identifier" and (self.w.vars.get(v.get("referencedDeclaration")) or {}).get("constant") and v["referencedDeclaration"] != i:
            return self.constant(v["referencedDeclaration"])
        s = "".join(self.w.file_of[i].slice(v.get("src", "0:0:0")).split())
        return "k:" + s if s else None

    def call(self, x, env):
        ex, args = bare(x.get("expression")), x.get("arguments") or []
        kind = x.get("kind")
        if kind == "typeConversion":
            v = self.ev(args[0], env) if args else None
            r = ends(tstr(x))
            if v == SOME and (not r or (ends(tstr(args[0])) or (0, 0))[1] > r[1]):
                return [None]                   # a cut can leave zero
            return [v if isinstance(v, str) or (isinstance(v, int) and r and r[0] <= v <= r[1]) else None]
        if kind == "structConstructorCall":
            for a in args:
                self.ev(a, env)
            return [None]
        if ex.get("nodeType") == "FunctionCallOptions":
            for o in ex.get("options") or []:
                self.ev(o, env)
            ex = bare(ex.get("expression"))
        fid, name = ex.get("referencedDeclaration"), ex.get("name") or ex.get("memberName") or ""
        head = tstr(ex).split(" returns")[0]
        many = self.count(x)
        if ex.get("nodeType") == "Identifier" and name in ("require", "assert", "revert") and (fid or 0) < 0:
            vals = [self.ev(a, env) for a in args]
            if name == "revert":
                raise Dead(x, f"`{self.txt(x)}` ends this way in a revert")
            if vals and vals[0] == 0:
                raise Dead(x, f"`{self.txt(x)}` reverts on this way")
            got = self.refine(env, args[0], True) if args else env
            if got is None:
                raise Dead(x, f"`{self.txt(x)}` reverts on this way")
            return []
        if ex.get("nodeType") == "NewExpression":
            for a in args:
                self.ev(a, env)
            if tstr(x).startswith("contract "):
                self.handed(env, x, f"`{self.txt(x, 50)}` creates a contract, whose constructor runs", "new")
            return [None]
        base = bare(ex.get("expression")) if ex.get("nodeType") == "MemberAccess" else None
        # `token.f(…)`, the getter of a public variable included; not a call through a variable that holds an outside function
        if " external" in head and base and (fid in self.w.fns or tstr(base).startswith(("contract ", "type(contract "))):
            for a in self.w.args(x) if fid in self.w.fns else args:
                self.ev(a, env)
            self.ev(base, env)
            if (" view" in head or " pure" in head) and self.w.new(self.f.path):
                self.quiet(x, f"calls a function declared `{'view' if ' view' in head else 'pure'}`: the compiler makes it a static call, and the code it runs can change nothing, anywhere")
            else:
                own = self.ws.friend(self, x, ex, base, env) if self.ws.friend else None
                if own:
                    if self.loud:
                        self.out.friends += [q for q in own if q not in self.out.friends]
                else:
                    self.handed(env, x, f"`{self.txt(x, 60)}` hands control to the contract at that address", "contract")
            return [None] * many
        if fid not in self.w.fns or self.w.fns[fid].get("nodeType") != "FunctionDefinition":
            given = [self.ev(a, env) for a in args]
            if name == "keccak256" and (fid or 0) < 0:
                return ["h:"]
            if base:
                self.ev(base, env)
                if name in ("wrap", "unwrap") and len(given) == 1 and tstr(base).startswith("type("):
                    return [given[0]]
                if name in ("push", "pop") and " storage" in tstr(base):
                    self.stored(None, None, env, x, self.txt(base, 50), bare(base).get("referencedDeclaration"))
                    return [None]
                if name in OPEN and tstr(base) in ("address", "address payable"):
                    if name != "staticcall":
                        self.handed(env, x, f"`{self.txt(x, 60)}` hands control to the code at that address", name)
                    else:
                        self.quiet(x, "is a static call: the code it runs can change nothing, anywhere")
                    return [None] * many
            if head.startswith("function ") and (fid is None or fid in self.w.vars or ex.get("nodeType") not in ("Identifier", "MemberAccess")) \
                    and not (base and tstr(base).startswith(("type(", "abi")) or name in ("push", "pop", "concat") or (base or {}).get("name") == "abi"):
                self.lost(x, f"`{self.txt(x, 50)}` runs a function that a variable names")
                self.handed(env, x, f"`{self.txt(x, 50)}` runs a function that a variable names", "pointer")
            return [None] * many
        given = [self.ev(a, env) for a in self.w.args(x)]
        if len(given) == len(args) and ex.get("nodeType") == "MemberAccess":
            self.ev(ex.get("expression"), env)
        them = [k for k in self.w.kin.get(fid, [fid]) if self.w.fns[k].get("body")]
        if not them:
            self.lost(x, f"`{name}` has no body in the code that was read")
            self.handed(env, x, f"`{name}` has no body in the code that was read", "missing")
            return [None] * many
        end, vals = None, None
        for k in them:
            o = self.ws.called(k, given, env.get("M"), env.get("O"), self.stack, env.get("R"))
            if self.loud:
                self.out.take(o)
            if o.end is None:
                continue
            outs = (self.w.fns[k].get("returnParameters") or {}).get("parameters") or []
            got = [o.end.get(("r", i)) for i in range(len(outs))]
            vals = got if vals is None else [a if a == b and type(a) is type(b) else None for a, b in zip(vals, got)]
            kept = {q: o.end[q] for q in KEPT if q in o.end}
            end = join(end, kept) if end is not None else kept
        if end is None:
            raise Dead()
        was = env.pop("O", None)
        env.pop("M", None)
        env.update(end)
        if was and "O" in end:
            env["O"] = was
        return vals or ([None] * many if many else [])

    def count(self, x):
        t = tstr(x)
        if t == "tuple()":
            return 0
        if not t.startswith("tuple("):
            return 1
        depth, n = 0, 1
        for ch in t[6:-1]:
            depth += {"(": 1, "[": 1, ")": -1, "]": -1}.get(ch, 0)
            n += ch == "," and depth == 0
        return n

    # ── assembly ──
    def yul(self, y, S):
        self.ws.steps += 1
        if S[0] is None and S[1] is None:
            return S
        nt = y.get("nodeType")
        if nt == "YulBlock":
            for q in y.get("statements") or []:
                S = self.yul(q, S)
            return S
        if nt in ("YulVariableDeclaration", "YulAssignment"):
            names = y.get("variables") or y.get("variableNames") or []

            def keep(env, v):
                for nm in names:
                    self.yput(nm, v if len(names) == 1 else None, env, nt)
            return self.each(S, y, lambda env: self.yev(y["value"], env) if y.get("value") else 0, keep)
        if nt == "YulExpressionStatement":
            return self.each(S, y, lambda env: self.yev(y["expression"], env))
        if nt == "YulIf":
            return self.fork(y, S, y["condition"], lambda env: self.yev(y["condition"], env), lambda q: self.yul(y["body"], q), lambda q: q)
        if nt == "YulSwitch":
            out = (None, None)
            for hot, env, v in self.reads(S, y["expression"], lambda env: self.yev(y["expression"], env)):
                one = lambda e: (e, None) if not hot else (None, e)
                cases = [(None if c.get("value") == "default" else self.ylit(c["value"]), c) for c in y.get("cases") or []]
                named = [k for k, _ in cases if k is not None]
                took = False
                for k, c in cases:
                    if isinstance(v, int) and (k is not None and k != v or k is None and v in named):
                        continue
                    took = took or k is None or k == v
                    r = self.yul(c["body"], one(dict(env)))
                    if hot and isinstance(v, int) and r == (None, None):
                        self.why(y["expression"], f"`{self.txt(y['expression'])}` is {v} on this way, and the case for it ends in a revert")
                    out = self.meet(out, r)
                if not took:
                    out = self.meet(out, one(env))
            return out
        if nt == "YulForLoop":
            S = self.yul(y["pre"], S)
            out = (None, None)
            for _ in range(12):
                go, stay = (None, None), (None, None)
                for hot, env, v in self.reads(S, y["condition"], lambda env: self.yev(y["condition"], env)):
                    one = lambda e: (e, None) if not hot else (None, e)
                    if v is None or v != 0:
                        go = self.meet(go, one(dict(env)))
                    if v is None or v == 0:
                        stay = self.meet(stay, one(dict(env)))
                self.loops.append({"Break": [], "Continue": []})
                end = self.yul(y["body"], go)
                got = self.loops.pop()
                for q in got["Continue"]:
                    end = self.meet(end, q)
                for q in got["Break"]:
                    out = self.meet(out, q)
                end = self.yul(y["post"], end)
                nxt = self.meet(S, end)
                if nxt == S:
                    return self.meet(out, stay)
                S = nxt
            self.lost(self.asm, "a loop in assembly whose turns do not settle")
            return self.meet(out, S)
        if nt in ("YulBreak", "YulContinue"):
            if self.loops:
                self.loops[-1][nt[3:]].append(S)
            return None, None
        return S

    def ylit(self, y):
        try:
            v = str(y.get("value"))
            return {"true": 1, "false": 0}[v] if v in ("true", "false") else int(v, 0) if y.get("kind") != "string" else None
        except ValueError:
            return None

    def yput(self, nm, v, env, nt):
        r = self.ext.get(nm.get("src")) if nt == "YulAssignment" else None
        if r is None:
            env.pop(("y", nm.get("name")), None)
            if v is not None:
                env[("y", nm["name"])] = v
            return
        i, end = r.get("declaration"), r.get("suffix") or ("slot" if r.get("isSlot") else "offset" if r.get("isOffset") else "")
        env.pop(i, None)
        if end == "slot" and v is not None:
            env[i] = f"p:{self.word(v)}"
        elif not end and v is not None:
            env[i] = v

    def word(self, v):
        """The place a word's number stands for."""
        return v[1:] if isinstance(v, str) and v.startswith("@") else f"w({v})"

    def yev(self, y, env):
        nt = y.get("nodeType")
        if nt == "YulLiteral":
            return self.ylit(y)
        if nt == "YulIdentifier":
            r = self.ext.get(y.get("src"))
            if r is None:
                return env.get(("y", y.get("name")))
            i, end = r.get("declaration"), r.get("suffix") or ("slot" if r.get("isSlot") else "offset" if r.get("isOffset") else "")
            d = self.w.vars.get(i) or {}
            if end == "slot":
                if d.get("stateVariable"):
                    return f"@s{i}"
                v = env.get(i)
                return "@" + v[2:] if isinstance(v, str) and v.startswith("p:") else None
            if end:
                return None
            return self.constant(i) if d.get("constant") else env.get(i)
        if nt != "YulFunctionCall":
            return None
        name = (y.get("functionName") or {}).get("name") or ""
        vals = [self.yev(a, env) for a in reversed(y.get("arguments") or [])][::-1]
        v = self.ydo(name, vals, y, env)
        if y is self.target:
            self.hit = True
            return self.value[0] if self.failing else None
        return v

    def ydo(self, name, a, y, env):
        if name in ("revert", "invalid"):
            raise Dead(y, f"`{self.txt(y, 50)}` ends this way in a revert")
        if name in ("return", "stop", "selfdestruct"):
            raise Gone(y, env.get("M"))
        mark = self.ws.mark or ""
        if name in ("tload", "sload"):
            p = self.word(a[0]) if a and a[0] is not None else None
            p = "t:" + p if p and name == "tload" and p.startswith("w(") else p
            if p and p == mark:
                return env.get("M")
            self.seen(env)
            return None
        if name in ("tstore", "sstore"):
            p = self.word(a[0]) if a and a[0] is not None else None
            p = "t:" + p if p and name == "tstore" and p.startswith("w(") else p
            if p is None:
                if (name == "tstore") == mark.startswith("t:") or not mark.startswith(("t:", "w(")):
                    env.pop("M", None)
                q = (None, name, self.f.path, self.line(y))
                if self.loud and q not in self.out.sets:
                    self.out.sets.append(q)
            if p is not None or name == "sstore":
                self.stored(p, a[1], env, y, "a word written in assembly", 0)
            return None
        if name in ("call", "delegatecall", "callcode"):
            self.handed(env, y, f"`{self.txt(y, 60)}` hands control to the code at that address", name)
            return None
        if name == "staticcall":
            self.quiet(y, "is a static call: the code it runs can change nothing, anywhere")
            return None
        if name in ("create", "create2"):
            self.handed(env, y, f"`{self.txt(y, 50)}` creates a contract, whose first code runs", "new")
            return None
        if name in self.yfns:
            body = str(self.yfns[name])
            if "'name': 'sload'" in body or "'name': 'tload'" in body:
                self.seen(env)
            if re.search(r"'name': '(return|stop|selfdestruct|sstore|tstore|call|delegatecall|callcode|create|create2)'", body):
                self.lost(y, f"`{name}` is a function written in assembly that writes, calls out or ends the call")
                env.pop("M", None)
                env.setdefault("O", (self.f.path, self.line(y), f"`{name}`, a function written in assembly"))
            return None
        if name == "keccak256":
            return "h:"                     # a hash of what the call holds: never the number of a word the code fixes
        if name == "iszero":
            return 0 if a and a[0] == SOME else int(a[0] == 0) if a and isinstance(a[0], int) else None
        if name == "eq" and isinstance(a[0], int) and isinstance(a[1], int):
            return int(a[0] == a[1])
        if name in ("and", "mul") and any(isinstance(q, int) and q == 0 for q in a):
            return 0
        if name == "or" and all(isinstance(q, int) for q in a):
            return a[0] | a[1]
        if name == "and" and all(isinstance(q, int) for q in a):
            return a[0] & a[1]
        if name in ("lt", "gt") and all(isinstance(q, int) for q in a):
            return int(a[0] < a[1] if name == "lt" else a[0] > a[1])
        return None
