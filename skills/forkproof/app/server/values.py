"""How large a number can be, read from the code: the smallest and the largest value an expression can have at one line.

The reader walks a function from its first line to its last and keeps, for every number it can name, the two ends of what
that number can be. The ends come from the code alone:

  the type            a `uint64` is at most 2^64 - 1; the result of checked arithmetic (compiler 0.8 or later) fits its type
  a comparison        `if (x > CAP) revert`, `require(x <= CAP)`, `x > CAP ? CAP : x`, `assert`: after it, on the way that
                      goes on, `x` is at most `CAP`
  the operation       a shift, a mask, a remainder, a division, a constant, `type(uintN).max`
  another function    an internal function is read with the ends of what it is given; the parameter of an internal function
                      has the widest ends of what every call of it in the project passes
  the clock           `block.timestamp` stays under 2^39 until the year 19,390. This is the one end that does not come from
                      the code, and every proof that uses it says so in a line of its own

What it keeps is dropped as soon as something can change it: an assignment, a loop that assigns it, assembly that writes
it, a call that can write storage for what is read from storage, a function that is handed a memory structure for what is
read from memory. A stored value has the ends of its type and nothing better, whatever the functions that write it check.

What it does not see: what a modifier compares (it is not used, so it can only make an answer less precise), a function
called through a variable, how two numbers depend on each other beyond `a <= b` and `a < b` written in a comparison, and
the body of a loop more than once (what a loop assigns is dropped before the loop is read). Where it does not know, the
number has the ends of its type: the reader then says that it found no bound, never that there is one.
"""
import copy
import re
from fractions import Fraction

MAX = 2 ** 256 - 1
CLOCK = 2 ** 39 - 1
ARITH = {"+", "-", "*", "**", "/", "%"}
COMPARE = {"<", "<=", ">", ">=", "==", "!="}
FLIP = {"<": ">", "<=": ">=", ">": "<", ">=": "<=", "==": "==", "!=": "!="}
NOT = {"<": ">=", "<=": ">", ">": "<=", ">=": "<", "==": "!=", "!=": "=="}
WHY_MAX = 7                     # a proof of more lines than this is read by nobody
STEPS = 400_000                 # a stop for a project whose calls branch without end: past it every end is the type's


def tstr(e):
    return ((e or {}).get("typeDescriptions") or {}).get("typeString", "") or ""


def bare(e):
    """An expression without its parentheses."""
    while isinstance(e, dict) and e.get("nodeType") == "TupleExpression" and len(e.get("components") or []) == 1 \
            and not e.get("isInlineArray") and e["components"][0]:
        e = e["components"][0]
    return e if isinstance(e, dict) else {}


def ends(t):
    """(smallest, largest) of a type that is one number, or None."""
    m = re.match(r"(u?)int(\d+)$", t)
    if m:
        n = int(m.group(2))
        return (0, 2 ** n - 1) if m.group(1) else (-(2 ** (n - 1)), 2 ** (n - 1) - 1)
    if t in ("uint", "int"):
        return ends(t + "256")
    m = re.match(r"bytes(\d+)$", t)
    if m:
        return 0, 2 ** (8 * int(m.group(1))) - 1
    if t in ("address", "address payable") or t.startswith("contract "):
        return 0, 2 ** 160 - 1
    if t == "bool":
        return 0, 1
    if t.startswith("enum "):
        return 0, 255
    return None


def big(n):
    """A number as a person reads it: `2^64 - 1`, `10,000`, `below 2^87`."""
    if n < 0:
        return "-" + big(-n)
    if n < 10 ** 7:
        return f"{n:,}"
    k = (n + 1).bit_length() - 1
    if n + 1 == 2 ** k:
        return f"2^{k} - 1"
    if n == 2 ** (n.bit_length() - 1):
        return f"2^{n.bit_length() - 1}"
    return f"below 2^{n.bit_length()}"


def upto(n):
    """`at most 10,000`, `below 2^87`."""
    s = big(n)
    return s if s.startswith("below") else "at most " + s


def hull(a, b):
    """The ends that hold both. The lines that explain the wider end are kept."""
    why = a[2] if a[1] > b[1] else b[2] if b[1] > a[1] else join_why(a[2], b[2])
    return min(a[0], b[0]), max(a[1], b[1]), why


def join_why(*parts):
    out = []
    for p in parts:
        for q in p:
            if q not in out:
                out.append(q)
    return tuple(out[:WHY_MAX])


def stops(s):
    """Does this statement always end the call with a revert?"""
    s = s or {}
    nt = s.get("nodeType")
    if nt in ("Block", "UncheckedBlock"):
        return any(stops(q) for q in s.get("statements") or [])
    if nt == "RevertStatement":
        return True
    if nt == "ExpressionStatement":
        e = bare(s.get("expression"))
        x = bare(e.get("expression"))
        return e.get("nodeType") == "FunctionCall" and x.get("name") == "revert" and (x.get("referencedDeclaration") or 0) < 0
    if nt == "IfStatement":
        return bool(s.get("falseBody")) and stops(s.get("trueBody")) and stops(s["falseBody"])
    return False


class Env:
    """What is known at one line: the ends of the local variables, of other expressions by their text, and which of two
    expressions is known to be the smaller one. Every fact carries what it depends on, so that a write drops it."""
    __slots__ = ("loc", "facts", "rel")

    def __init__(self, loc=None, facts=None, rel=None):
        self.loc, self.facts, self.rel = loc or {}, facts or {}, rel or {}

    def copy(self):
        return Env(dict(self.loc), dict(self.facts), dict(self.rel))

    def kill_locals(self, ids):
        for i in ids:
            self.loc.pop(i, None)
        if ids:
            gone = {("l", i) for i in ids}
            self._drop(lambda deps: deps & gone)

    def _drop(self, hit):
        for k in [k for k, v in self.facts.items() if hit(v[1])]:
            del self.facts[k]
        for k in [k for k, v in self.rel.items() if hit(v[1])]:
            del self.rel[k]

    def kill(self, fx):
        """Drop what the writes of `fx` (see `World.effects`) can change."""
        if fx["heap"]:
            self._drop(lambda deps: any(d[0] in ("f", "i") for d in deps))
        if fx["state"]:
            self._drop(lambda deps: any(d[0] in ("s", "f", "i") for d in deps))
        tokens = {("s", i) for i in fx["vars"]} | {("f", i) for i in fx["fields"]} | ({("i", 0)} if fx["index"] else set())
        if tokens:
            self._drop(lambda deps: deps & tokens)
        self.kill_locals(fx["locals"])


def meet(a, b):
    """What holds after two ways come together: only what both know, with the wider ends."""
    if a is None or b is None:
        return b if a is None else a
    out = Env()
    for k in a.loc.keys() & b.loc.keys():
        out.loc[k] = hull(a.loc[k], b.loc[k])
    for k in a.facts.keys() & b.facts.keys():
        out.facts[k] = (hull(a.facts[k][0], b.facts[k][0]), a.facts[k][1])
    for k in a.rel.keys() & b.rel.keys():
        out.rel[k] = (a.rel[k][0] and b.rel[k][0], a.rel[k][1], a.rel[k][2])
    return out


class World:
    """The whole project's program tree, as this reader needs it: every function by its number, who calls it, and what every
    constant holds. `trees` is a list of (the tree of one file, its Source, "src" | "lib")."""

    def __init__(self, trees, new_compiler):
        self.fns, self.vars, self.file_of = {}, {}, {}
        self.sites = {}                     # function -> [(the function the call is in or None, the call)]
        self.as_value = set()               # functions passed around as a value: what they are called with is not known
        self.kin = {}                       # function -> the functions that replace it or that it replaces
        self.new = new_compiler             # file -> is it certain that its compiler is 0.8 or later (before it, arithmetic wraps)?
        self.done, self.running, self.const_, self.memo, self.steps = {}, set(), {}, {}, 0
        self._time, self.after, self.ends = {}, {}, {}      # `ends`: locks.py keeps there which functions end the call themselves
        self.assume = {}                    # helper functions taken on trust, for a question that names them (see `supposing`)
        for tree, f, kind in trees:
            self._declare(tree, f, kind)
        for tree, f, kind in trees:
            self._calls(tree, f)
        self._families()

    def supposing(self, helpers):
        """The same project, read once more as if each of these functions kept its word: `f(a, b, d)` never answers more than
        a × b ÷ d, rounded up. Nothing found this way is a proof: it names the one thing a proof would still need."""
        w = copy.copy(self)
        w.assume = {i: f"`{self.fns[i].get('name')}` is taken to answer a × b ÷ d" for i in helpers}
        w.done, w.running, w.memo, w._time, w.after, w.steps = {}, set(), {}, {}, {}, 0
        return w

    # ── the tree ──
    def _declare(self, tree, f, kind):
        stack = [tree]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack.extend(x)
            elif isinstance(x, dict):
                nt = x.get("nodeType")
                if nt in ("FunctionDefinition", "ModifierDefinition"):
                    self.fns[x["id"]] = x
                    self.file_of[x["id"]] = f
                elif nt == "VariableDeclaration" and "id" in x:
                    self.vars[x["id"]] = x
                    self.file_of[x["id"]] = f
                stack.extend(v for v in x.values() if isinstance(v, (dict, list)))

    def _calls(self, tree, f):
        def go(x, fn):
            if isinstance(x, list):
                for y in x:
                    go(y, fn)
                return
            if not isinstance(x, dict):
                return
            nt = x.get("nodeType")
            if nt in ("FunctionDefinition", "ModifierDefinition"):
                fn = x["id"]
            if nt == "FunctionCall" and x.get("kind") == "functionCall":
                e = bare(x.get("expression"))
                if e.get("nodeType") == "FunctionCallOptions":
                    e = bare(e.get("expression"))
                to = e.get("referencedDeclaration")
                if to in self.fns:
                    self.sites.setdefault(to, []).append((fn, x))
                    go(x.get("arguments"), fn)
                    go(e.get("expression"), fn)
                    ox = bare(x.get("expression"))
                    if ox.get("nodeType") == "FunctionCallOptions":
                        go(ox.get("options"), fn)
                    return
            if nt in ("Identifier", "MemberAccess", "IdentifierPath") and x.get("referencedDeclaration") in self.fns \
                    and self.fns[x["referencedDeclaration"]]["nodeType"] == "FunctionDefinition":
                self.as_value.add(x["referencedDeclaration"])
            if nt in ("BinaryOperation", "UnaryOperation") and x.get("function") is not None:
                self.as_value.add(x["function"])            # an operator a type defines for itself
            for k, v in x.items():
                if k not in ("baseFunctions", "overrides", "documentation") and isinstance(v, (dict, list)):
                    go(v, fn)
        go(tree, None)

    def _families(self):
        up = {}

        def root(i):
            while up.get(i, i) != i:
                i = up[i]
            return i
        for i, n in self.fns.items():
            for b in n.get("baseFunctions") or n.get("baseModifiers") or []:
                up[root(b)] = root(i)
        fam = {}
        for i in self.fns:
            fam.setdefault(root(i), []).append(i)
        self.kin = {i: v for v in fam.values() for i in v}

    # ── names of expressions ──
    def key(self, e):
        """(a text that names the expression, what it depends on), or None for one whose value is not the same when it is
        written twice (a call that can answer differently)."""
        e = bare(e)
        nt = e.get("nodeType")
        if nt == "Identifier":
            i = e.get("referencedDeclaration")
            v = self.vars.get(i)
            if v is None:
                return (f"@{e.get('name')}", frozenset()) if e.get("name") in ("msg", "block", "tx", "this") else None
            return f"#{i}", frozenset() if v.get("constant") else frozenset([("s" if v.get("stateVariable") else "l", i)])
        if nt == "Literal":
            return f"={e.get('value') if e.get('value') is not None else e.get('hexValue')}{e.get('subdenomination') or ''}", frozenset()
        if nt == "MemberAccess":
            t = tstr(e.get("expression"))
            if t.startswith("type("):
                return f"{t}.{e.get('memberName')}", frozenset()
            i = e.get("referencedDeclaration")
            if i in self.vars and self.vars[i].get("constant"):
                return f"#{i}", frozenset()
            b = self.key(e.get("expression"))
            if b is None or tstr(e).startswith("function "):
                return None
            if b[0] in ("@msg", "@block", "@tx"):
                return f"{b[0]}.{e.get('memberName')}", frozenset()
            return f"{b[0]}.{e.get('memberName')}", b[1] | {("f", i) if i in self.vars else ("i", 0)}
        if nt == "IndexAccess":
            b, i = self.key(e.get("baseExpression")), self.key(e.get("indexExpression"))
            return (f"{b[0]}[{i[0]}]", b[1] | i[1] | {("i", 0)}) if b and i else None
        if nt == "BinaryOperation" and e.get("function") is None:
            a, b = self.key(e.get("leftExpression")), self.key(e.get("rightExpression"))
            return (f"({a[0]}{e.get('operator')}{b[0]}):{tstr(e)}", a[1] | b[1]) if a and b else None
        if nt == "UnaryOperation" and e.get("operator") in ("-", "~", "!"):
            a = self.key(e.get("subExpression"))
            return (f"{e.get('operator')}{a[0]}:{tstr(e)}", a[1]) if a else None
        if nt == "FunctionCall" and len(e.get("arguments") or []) and not e.get("names"):
            ex = bare(e.get("expression"))
            if e.get("kind") == "typeConversion":
                a, was, to = self.key(e["arguments"][0]), ends(tstr(e["arguments"][0])), ends(tstr(e))
                # a conversion that loses nothing is the same number: a wider type, or the same width under another name
                same = a and was and to and (was == to or (to[0] <= was[0] and was[1] <= to[1]
                                                           and not (tstr(e) + tstr(e["arguments"][0])).startswith("bytes") and "bytes" not in tstr(e["arguments"][0])))
                return (a if same else (f"{tstr(e)}({a[0]})", a[1])) if a else None
            t = tstr(ex)
            if " pure" in t.split(" returns")[0] and "external" not in t.split(" returns")[0] and ex.get("referencedDeclaration") in self.fns:
                parts = [self.key(a) for a in self.args(e)]
                if all(parts) and not any(" memory" in tstr(a) or " calldata" in tstr(a) for a in self.args(e)):
                    return f"f{ex['referencedDeclaration']}({','.join(p[0] for p in parts)})", frozenset().union(*[p[1] for p in parts])
        return None

    def args(self, call):
        """What a call passes, parameter by parameter: the value `x` of `x.f(y)` for a library function comes first."""
        e = bare(call.get("expression"))
        if e.get("nodeType") == "FunctionCallOptions":
            e = bare(e.get("expression"))
        given = list(call.get("arguments") or [])
        fn = self.fns.get(e.get("referencedDeclaration"))
        ps = ((fn or {}).get("parameters") or {}).get("parameters") or []
        if call.get("names") and fn:
            at = dict(zip(call["names"], given))
            given = [at.get(p.get("name")) for p in ps]
            given = [g for g in given if g is not None]
        if fn and e.get("nodeType") == "MemberAccess" and len(ps) == len(given) + 1:
            given = [e.get("expression")] + given
        return given

    # ── what a piece of code can change ──
    def effects(self, *nodes, skip=None):
        """Everything the given expressions or statements can write: local variables, stored variables, fields, entries of a
        list or a mapping, and whether a call in them can write storage or memory. `skip` is left out itself (its parts
        are read)."""
        fx = {"locals": set(), "vars": set(), "fields": set(), "index": False, "heap": False, "state": False, "break": False, "next": False}
        for node in nodes:
            stack = [node]
            while stack:
                x = stack.pop()
                if isinstance(x, list):
                    stack.extend(x)
                    continue
                if not isinstance(x, dict):
                    continue
                nt = x.get("nodeType")
                if x is not skip:
                    if nt == "Assignment":
                        self._written(x.get("leftHandSide"), fx)
                    elif nt == "UnaryOperation" and x.get("operator") in ("++", "--", "delete"):
                        self._written(x.get("subExpression"), fx)
                    elif nt == "FunctionCall" and x.get("kind") == "functionCall":
                        self._called(x, fx)
                    elif nt == "VariableDeclaration" and "id" in x:
                        fx["locals"].add(x["id"])
                    elif nt == "InlineAssembly":
                        self._assembled(x, fx)
                        continue
                    elif nt == "PlaceholderStatement":
                        fx["heap"] = fx["state"] = True
                    elif nt in ("Break", "Continue"):
                        fx["break" if nt == "Break" else "next"] = True
                stack.extend(v for k, v in x.items() if k != "documentation" and isinstance(v, (dict, list)))
        return fx

    def _written(self, e, fx):
        e = bare(e)
        nt = e.get("nodeType")
        if nt == "TupleExpression":
            for c in e.get("components") or []:
                if c:
                    self._written(c, fx)
        elif nt == "Identifier":
            v = self.vars.get(e.get("referencedDeclaration"))
            if v is None:
                fx["heap"] = fx["state"] = True
            elif v.get("stateVariable"):
                fx["vars"].add(v["id"])
                if ends(tstr(e)) is None:
                    fx["heap"] = True
            else:
                fx["locals"].add(v["id"])
        elif nt == "MemberAccess" and e.get("referencedDeclaration") in self.vars:
            fx["fields"].add(e["referencedDeclaration"])
            if self.vars[e["referencedDeclaration"]].get("stateVariable"):
                fx["vars"].add(e["referencedDeclaration"])
            if ends(tstr(e)) is None:
                fx["heap"] = True
        elif nt == "IndexAccess" and ends(tstr(e)) is not None:
            fx["index"] = True
        else:
            fx["heap"] = fx["state"] = True

    def _called(self, x, fx):
        ex = bare(x.get("expression"))
        if ex.get("nodeType") == "FunctionCallOptions":
            fx["heap"] = fx["state"] = True
            return
        t = tstr(ex).split(" returns")[0]
        name = ex.get("name") or ex.get("memberName") or ""
        reads = " view" in t or " pure" in t
        if not reads:
            quiet = ex.get("nodeType") == "Identifier" and name in ("require", "assert", "revert", "keccak256", "gasleft", "ecrecover", "addmod", "mulmod")
            if not quiet and not (t.startswith("type(") or t.startswith("tuple(")):
                fx["heap"] = fx["state"] = True
        elif any(" memory" in tstr(a) for a in x.get("arguments") or []) or " memory" in tstr(ex.get("expression")):
            if (bare(ex.get("expression")).get("name") or "") != "abi" and name not in ("keccak256", "require", "assert", "revert", "sha256", "ripemd160"):
                fx["heap"] = True               # a function that only reads the chain may still write the memory it is handed

    def _assembled(self, x, fx):
        ext = {r.get("src"): r.get("declaration") for r in x.get("externalReferences") or []}
        fx["heap"] = fx["state"] = True
        stack = [x.get("AST") or {}]
        while stack:
            y = stack.pop()
            if isinstance(y, list):
                stack.extend(y)
            elif isinstance(y, dict):
                if y.get("nodeType") == "YulAssignment":
                    for nm in y.get("variableNames") or []:
                        if ext.get(nm.get("src")) is not None:
                            fx["locals"].add(ext[nm["src"]])
                stack.extend(v for v in y.values() if isinstance(v, (dict, list)))

    # ── whole functions ──
    def summary(self, fid):
        """What was found in one function, read once: `casts`, `ops`, `prods` by the number of their node, and `args` of
        every call it makes."""
        if fid in self.done:
            return self.done[fid]
        if fid in self.running or self.steps > STEPS:
            return None
        self.running.add(fid)
        run = Run(self, fid, self.given(fid), True)
        run.body()
        self.running.discard(fid)
        self.done[fid] = run
        return run

    def given(self, fid):
        """The ends of each parameter: what every call in the project passes, when no one else can call the function."""
        n = self.fns[fid]
        ps = (n.get("parameters") or {}).get("parameters") or []
        if n["nodeType"] == "ModifierDefinition" or not ps:
            return {}
        kin = self.kin.get(fid, [fid])
        if any(self.fns[k].get("visibility") in ("external", "public") or k in self.as_value for k in kin):
            return {}
        sites = [s for k in kin for s in self.sites.get(k, [])]
        if not sites or len(sites) > 60:
            return {}
        out = [None] * len(ps)
        for fn, call in sites:
            run = self.summary(fn) if fn is not None else None
            got = run.args.get(call["id"]) if run is not None else None
            if got is None or len(got) != len(ps):
                return {}
            for i, v in enumerate(got):
                if v is None:
                    out[i] = False
                elif out[i] is None:
                    out[i] = v
                elif out[i]:
                    out[i] = hull(out[i], v)
        res, f = {}, self.file_of[fid]
        for p, v in zip(ps, out):
            e = ends(tstr(p))
            if v and e and (v[0] > e[0] or v[1] < e[1]):
                note = (f.path, f.line_of(p["src"]), f"`{p.get('name')}` is given {upto(v[1])} by "
                        + ("the one call" if len(sites) == 1 else f"each of the {len(sites)} calls") + " of this function")
                res[p["id"]] = (v[0], v[1], join_why((note,), v[2]))
        return res

    def answers(self, call, vals, depth):
        """The ends of what an internal function returns for the ends of what it is given: a list, one for each returned
        value (None for one that is no number)."""
        ex = bare(call.get("expression"))
        fid = ex.get("referencedDeclaration")
        n = self.fns.get(fid)
        if not n or n["nodeType"] != "FunctionDefinition":
            return None
        if fid in self.assume and len(vals) == 3 and all(vals):
            (_, a, wa), (_, b, wb), (d, _, wd) = vals
            f = self.file_of[fid]
            return [(0, min(-(-a * b // max(d, 1)), MAX), join_why(((f.path, f.line_of(n["src"]), self.assume[fid]),), wa, wb, wd))]
        outs = (n.get("returnParameters") or {}).get("parameters") or []
        kin = [k for k in self.kin.get(fid, [fid]) if self.fns[k].get("body")]
        if not outs or not kin or depth > 5 or self.steps > STEPS:
            return None
        got = None
        for k in kin:
            tag = (k, tuple(vals))
            if tag not in self.memo:
                self.memo[tag] = None                       # a function that calls itself: the ends of its type
                ps = (self.fns[k].get("parameters") or {}).get("parameters") or []
                if len(ps) != len(vals):
                    return None
                run = Run(self, k, {p["id"]: v for p, v in zip(ps, vals) if v is not None}, False, depth + 1)
                run.body()
                self.memo[tag] = run.result()
            one = self.memo[tag]
            if one is None or (got is not None and len(one) != len(got)):
                return None
            got = one if got is None else [hull(a, b) if a and b else None for a, b in zip(got, one)]
        return got

    def leaves(self, fid):
        """What is known of a function's arguments once it has returned, because it reverts otherwise: `_checkFee(fee)`,
        `_validate(params)`. A list of (the parameter's place, the text after its name, its ends) and of the pairs of
        parameters it compared. Only a parameter nothing in it assigns, and what is read through one that lies in the call's
        own data, which nobody can write."""
        if fid not in self.after:
            self.after[fid] = ([], [])
            n = self.fns.get(fid) or {}
            ps = (n.get("parameters") or {}).get("parameters") or []
            if not n.get("body") or not ps or n.get("modifiers") or len(self.kin.get(fid, [fid])) != 1 or self.steps > STEPS:
                return self.after[fid]
            run = Run(self, fid, {}, False, 2)
            run.exits = []
            run.body()
            end = None
            for i, e in enumerate(run.exits):
                end = e if i == 0 else meet(end, e)
            if end is None:
                return self.after[fid]
            own = self.effects(n["body"])["locals"]
            at = {f"#{p['id']}": i for i, p in enumerate(ps) if p["id"] not in own}
            one, two = [], []
            for p in ps:
                k, r = f"#{p['id']}", ends(tstr(p))
                v = end.loc.get(p["id"])
                if k in at and r and v and (v[0] > r[0] or v[1] < r[1]):
                    one.append((at[k], "", v))
                if k in at and " calldata" in tstr(p):
                    one += [(at[k], q[len(k):], w[0]) for q, w in end.facts.items() if q.startswith(k + ".") and "#" not in q[len(k):] and "(" not in q]
            for (a, b), w in end.rel.items():
                if a in at and b in at:
                    two.append((at[a], at[b], w[0], w[2]))
            self.after[fid] = (one, two)
        return self.after[fid]

    def constant(self, i):
        """The ends of a constant, from the value it is declared with."""
        if i not in self.const_:
            v = self.vars[i]
            self.const_[i] = None
            if v.get("constant") and v.get("value") and ends(tstr(v)):
                run = Run(self, None, {}, False, 1, self.file_of[i])
                got = run.ev(v["value"], Env())
                e = ends(tstr(v))
                if got and e[0] <= got[0] and got[1] <= e[1]:
                    f = self.file_of[i]
                    self.const_[i] = (got[0], got[1], ((f.path, f.line_of(v["src"]), f"`{v.get('name')}` is the constant {big(got[1])}"),))
        return self.const_[i]


class Run:
    """One reading of one function."""

    def __init__(self, world, fid, params, keep, depth=0, file=None):
        self.w, self.fid, self.keep, self.depth = world, fid, keep, depth
        self.f = file or world.file_of[fid]
        self.n = world.fns.get(fid) or {}
        self.old = not world.new(self.f.path)
        self.un = False                         # inside an `unchecked` block
        self.casts, self.ops, self.prods, self.args, self.vals = {}, {}, {}, {}, {}
        self.rets, self.exits = [], None        # the answers of every return; what is known at each of them, when asked for
        self.params = params
        self.caught = {}                        # sums whose wrap the next line refuses: node -> the line
        self.fresh = []                         # the conversions of the statement being read that can lose something

    # ── small helpers ──
    def line(self, e):
        return self.f.line_of(e["src"])

    def txt(self, e, n=70):
        s = " ".join(self.f.slice(bare(e).get("src", "0:0:0")).split())
        return s if len(s) <= n else s[:n - 1] + "\u2026"

    def of_type(self, e, t=None):
        """The ends of an expression's type, with a line when the type is what bounds it."""
        r = ends(t or tstr(e))
        if r is None:
            return None
        if r == (0, MAX) or r[0] == -(2 ** 255):
            return r[0], r[1], ()
        return r[0], r[1], ((self.f.path, self.line(e), f"`{self.txt(e, 50)}` is {'an' if (t or tstr(e))[0] in 'aeiou' and not (t or tstr(e)).startswith('uint') else 'a'} `{(t or tstr(e)).replace('contract ', '')}`: {upto(r[1])}"),)

    def body(self):
        env = Env(dict(self.params))
        for p in (self.n.get("returnParameters") or {}).get("parameters") or []:
            if ends(tstr(p)):
                env.loc[p["id"]] = (0, 0, ())
        end = self.stmt(self.n.get("body"), env) if self.n.get("body") else env
        if end is not None:
            if self.exits is not None:
                self.exits.append(end)
            self.rets.append([end.loc.get(p["id"]) or self.of_type(p) if p.get("name") else (0, 0, ()) if ends(tstr(p)) else None
                              for p in (self.n.get("returnParameters") or {}).get("parameters") or []])

    def result(self):
        """The ends of what the function returns, over every way it returns."""
        outs = (self.n.get("returnParameters") or {}).get("parameters") or []
        got = None
        for r in self.rets:
            if r is None or len(r) != len(outs):
                return None
            got = r if got is None else [hull(a, b) if a and b else None for a, b in zip(got, r)]
        if got and self.n.get("modifiers"):         # a modifier that does not run the body leaves the answer at zero
            got = [hull(a, (0, 0, ())) if a else None for a in got]
        return got

    # ── statements ──
    def stmt(self, s, env):
        """What is known after a statement; None when no way goes on after it."""
        if env is None or not s:
            return env
        self.w.steps += 1
        if self.w.steps > STEPS:
            return Env()
        nt = s.get("nodeType")
        if nt in ("Block", "UncheckedBlock"):
            was, self.un = self.un, self.un or nt == "UncheckedBlock"
            was_fresh, self.fresh, last = self.fresh, [], None
            if self.keep:
                self.tested(s.get("statements") or [])
            for q in s.get("statements") or []:
                env = self.stmt(q, env)
                if env is None:
                    break
                if self.keep and (self.fresh or last):
                    now = [(c, [q]) for c in self.fresh]
                    after = [(c, st + [q]) for c, st in last or [] if q.get("nodeType") in ("IfStatement", "ExpressionStatement")]
                    for c, st in now + after:
                        self.compared(c, st, env)
                    last, self.fresh = now, []
            self.fresh = was_fresh
            self.un = was
            return env
        if nt == "ExpressionStatement":
            return self.effect(s.get("expression"), env)
        if nt == "VariableDeclarationStatement":
            return self.declare(s, env)
        if nt == "IfStatement":
            env = self.settle(s["condition"], env)
            a = self.stmt(s.get("trueBody"), self.refine(env.copy(), s["condition"], True))
            b = self.refine(env.copy(), s["condition"], False)
            return meet(a, self.stmt(s["falseBody"], b) if s.get("falseBody") else b)
        if nt in ("ForStatement", "WhileStatement", "DoWhileStatement"):
            return self.loop(s, nt, env)
        if nt == "Return":
            e = s.get("expression")
            outs = (self.n.get("returnParameters") or {}).get("parameters") or []
            if e is not None:
                env = self.settle(e, env, look=False)
            if self.exits is not None:
                self.exits.append(env.copy())
            if e is None:
                self.rets.append([env.loc.get(p["id"]) or self.of_type(p) if ends(tstr(p)) else None for p in outs])
                return None
            x = bare(e)
            if len(outs) > 1:
                many = [self.ev(c, env) if c else None for c in x["components"]] if x.get("nodeType") == "TupleExpression" else self.many(x, env)
                self.rets.append(many if many and len(many) == len(outs) else None)
            else:
                self.rets.append([self.ev(e, env)])
            return None
        if nt == "RevertStatement":
            self.look(s, env)
            return None
        if nt == "EmitStatement":
            return self.settle(s.get("eventCall"), env)
        if nt == "TryStatement":
            env = self.settle(s.get("externalCall"), env)
            env.kill({"heap": True, "state": True, "vars": set(), "fields": set(), "index": False, "locals": set()})
            out = None
            for c in s.get("clauses") or []:
                out = meet(out, self.stmt(c.get("block"), env.copy()))
            return out
        if nt == "InlineAssembly":
            return self.assembly(s, env)
        if nt == "PlaceholderStatement":
            env.kill(self.w.effects(s))
            return env
        if nt in ("Break", "Continue"):
            return None
        return env

    def tested(self, stmts):
        """`c = a + b;` and right after it `if (c < a) revert` (or `require(c >= a)`): a sum that passed the largest number of
        its type is below each of its two parts, so a run in which it wrapped ends there."""
        for s, nxt in zip(stmts, stmts[1:] + [None]):
            while s.get("nodeType") in ("UncheckedBlock", "Block") and s.get("statements"):
                s = s["statements"][-1]
            v, name = None, None
            if s.get("nodeType") == "VariableDeclarationStatement" and len(s.get("declarations") or []) == 1:
                v, name = bare(s.get("initialValue")), s["declarations"][0].get("id")
            elif s.get("nodeType") == "ExpressionStatement" and bare(s["expression"]).get("nodeType") == "Assignment" and bare(s["expression"]).get("operator") == "=":
                v, name = bare(bare(s["expression"])["rightHandSide"]), bare(bare(s["expression"])["leftHandSide"]).get("referencedDeclaration")
            if not v or v.get("nodeType") != "BinaryOperation" or v.get("operator") != "+" or not nxt or name not in self.w.vars or self.w.vars[name].get("stateVariable") \
                    or not ends(tstr(v)) or ends(tstr(v))[0] < 0 or tstr(self.w.vars[name]) != tstr(v):
                continue
            c, bad = None, False
            if nxt.get("nodeType") == "IfStatement" and not nxt.get("falseBody") and stops(nxt.get("trueBody")):
                c, bad = bare(nxt["condition"]), True
            elif nxt.get("nodeType") == "ExpressionStatement":
                e = bare(nxt["expression"])
                if e.get("nodeType") == "FunctionCall" and bare(e.get("expression")).get("name") in ("require", "assert") and e.get("arguments"):
                    c = bare(e["arguments"][0])
            if not c or c.get("nodeType") != "BinaryOperation":
                continue
            op, l, r = c.get("operator"), bare(c["leftExpression"]), bare(c["rightExpression"])
            if r.get("referencedDeclaration") == name and r.get("nodeType") == "Identifier":
                op, l, r = FLIP.get(op), r, l
            parts = [self.w.key(v["leftExpression"]), self.w.key(v["rightExpression"])]
            k = self.w.key(r)
            if l.get("nodeType") == "Identifier" and l.get("referencedDeclaration") == name and op == ("<" if bad else ">=") and k \
                    and k[0] in [q[0] for q in parts if q and ("l", name) not in q[1]]:
                self.caught[v["id"]] = (self.f.path, self.line(c), f"`{self.txt(c)}` is tested right after the sum: a sum that wrapped is below each of its parts, and the run ends here")

    def compared(self, c, stmts, env):
        """A conversion that can lose something, and the same or the next statement compares its result with the number it
        came from: a run in which something was lost ends there, and a revert undoes what it did."""
        a = c["arguments"][0]
        k, r = self.w.key(a), ends(tstr(c))
        if not k or not r:
            return
        for q in stmts:
            fx = self.w.effects(q)
            tokens = {("l", i) for i in fx["locals"]} | {("s", i) for i in fx["vars"]} | {("f", i) for i in fx["fields"]} | ({("i", 0)} if fx["index"] else set())
            if k[1] & tokens or ((fx["heap"] or fx["state"]) and any(d[0] != "l" for d in k[1])):
                return
        was, self.keep = self.keep, False
        v = self.ev(a, env)
        self.keep = was
        if v and r[0] <= v[0] and v[1] <= r[1]:
            self.casts[c["id"]] = (v, c)

    def settle(self, e, env, look=True):
        """An expression whose value is not kept: its writes are applied, its parts are read."""
        env.kill(self.w.effects(e))
        if look:
            self.ev(e, env)
        return env

    def look(self, node, env):
        """Read every expression below a node, for the places in it."""
        for v in (node.values() if isinstance(node, dict) else node if isinstance(node, list) else ()):
            if isinstance(v, dict) and v.get("nodeType") and tstr(v):
                env.kill(self.w.effects(v))
                self.ev(v, env)
            elif isinstance(v, (dict, list)):
                self.look(v, env)

    def declare(self, s, env):
        ds, v = s.get("declarations") or [], s.get("initialValue")
        if v is None:
            for d in ds:
                if d and ends(tstr(d)) and d.get("id") is not None:
                    env.kill_locals([d["id"]])
                    env.loc[d["id"]] = (0, 0, ())
            return env
        env.kill(self.w.effects(v))
        if len(ds) == 1 and ds[0]:
            self.put(ds[0]["id"], ds[0], v, self.ev(v, env), env)
            return env
        x = bare(v)
        many = [self.ev(c, env) if c else None for c in x["components"]] if x.get("nodeType") == "TupleExpression" else self.many(x, env)
        env.kill_locals([d["id"] for d in ds if d])
        for i, d in enumerate(ds):
            if d and ends(tstr(d)) and many and i < len(many) and many[i]:
                env.loc[d["id"]] = self.clip(many[i], tstr(d))
        return env

    def put(self, i, decl, value, v, env):
        """A local variable takes a value."""
        rel = self.below(value, env) if ends(tstr(decl)) else []
        env.kill_locals([i])
        if v is not None and ends(tstr(decl)):
            env.loc[i] = self.clip(v, tstr(decl))
            for k, strict, deps, why in rel:
                if ("l", i) not in deps:
                    env.rel[(f"#{i}", k)] = (strict, deps | {("l", i)}, why)
            # `y = x` and `y = a + b`: what is known of one is known of the other
            k = self.w.key(value)
            if k and ("l", i) not in k[1]:
                env.rel[(k[0], f"#{i}")] = (False, k[1] | {("l", i)}, ())
                env.rel[(f"#{i}", k[0])] = (False, k[1] | {("l", i)}, ())

    def below(self, e, env, depth=0):
        """The expressions this one is known not to be above: `(text, strictly, what it depends on, lines)`."""
        e = bare(e)
        nt, out = e.get("nodeType"), []
        if depth > 3:
            return out
        if nt == "Conditional":
            a = self.below(e["trueExpression"], self.refine(env.copy(), e["condition"], True) or env, depth + 1)
            b = self.below(e["falseExpression"], self.refine(env.copy(), e["condition"], False) or env, depth + 1)
            names = {q[0]: q for q in b}
            return [(k, s and names[k][1], d | names[k][2], join_why(w, names[k][3])) for k, s, d, w in a if k in names]
        k = self.w.key(e)
        if k and nt != "Literal":
            out.append((k[0], False, k[1], ()))
            out += [(b, v[0], v[1], v[2]) for (a, b), v in env.rel.items() if a == k[0]]
        if nt == "BinaryOperation" and ends(tstr(e)) and ends(tstr(e))[0] == 0:
            op, l, r = e.get("operator"), e["leftExpression"], e["rightExpression"]
            if op in ("/", "%", ">>", "&") or (op == "-" and (not self.un or self.ops.get(e.get("id"), (False,))[0])):
                out += self.below(l, env, depth + 1)
            if op == "&":
                out += self.below(r, env, depth + 1)
            if op == "%":
                out += [(q[0], True, q[2], q[3]) for q in self.below(r, env, depth + 1)]
        if nt == "FunctionCall" and e.get("kind") == "functionCall":
            fid = bare(e.get("expression")).get("referencedDeclaration")
            if fid in self.w.fns and depth < 2:
                args = self.w.args(e)
                for i, strict, why in self.w_below(fid):
                    if i < len(args):
                        kk = self.w.key(args[i])
                        if kk:
                            out.append((kk[0], strict, kk[1], why))
        return out

    def w_below(self, fid):
        """The parameters a function's one answer is never above: `min(a, b)` is at most `a` and at most `b`."""
        w = self.w
        if fid not in w._time:
            w._time[fid] = []
            n = w.fns[fid]
            outs = (n.get("returnParameters") or {}).get("parameters") or []
            ps = (n.get("parameters") or {}).get("parameters") or []
            kin = w.kin.get(fid, [fid])
            if len(outs) == 1 and ends(tstr(outs[0])) and n.get("body") and len(kin) == 1 and self.depth < 4 \
                    and not (n.get("visibility") == "external"):
                run = Run(w, fid, {}, False, self.depth + 1)
                run.ret_below = []
                run.body_below()
                common = None
                for b in run.ret_below:
                    names = {q[0]: q for q in b}
                    common = names if common is None else {k: (k, common[k][1] and names[k][1], common[k][2], join_why(common[k][3], names[k][3])) for k in common if k in names}
                own = w.effects(n["body"])["locals"]
                for i, p in enumerate(ps):
                    q = (common or {}).get(f"#{p['id']}")
                    if q and p["id"] not in own:
                        f = w.file_of[fid]
                        w._time[fid].append((i, q[1], ((f.path, f.line_of(n["src"]), f"`{n.get('name')}` never returns more than its argument `{p.get('name')}`"),)))
        return w._time[fid]

    def body_below(self):
        """Read the body once more and keep, at every return, what the answer is not above."""
        was = self.stmt

        def step(s, env):
            if env is not None and s and s.get("nodeType") == "Return" and s.get("expression"):
                env.kill(self.w.effects(s["expression"]))
                self.ev(s["expression"], env)
                self.ret_below.append(self.below(s["expression"], env))
                return None
            return was(s, env)
        self.stmt = step
        env = Env()
        out = (self.n.get("returnParameters") or {}).get("parameters") or []
        env.loc[out[0]["id"]] = (0, 0, ())
        end = self.stmt(self.n["body"], env)
        if end is not None:
            me = f"#{out[0]['id']}"
            self.ret_below.append([(b, v[0], v[1], v[2]) for (a, b), v in end.rel.items() if a == me])
        self.stmt = was

    def effect(self, e, env):
        """An expression that stands as a statement."""
        x = bare(e)
        nt = x.get("nodeType")
        if nt == "FunctionCall" and x.get("kind") == "functionCall" and bare(x.get("expression")).get("nodeType") == "Identifier" \
                and bare(x["expression"]).get("name") in ("require", "assert", "revert") and bare(x["expression"]).get("referencedDeclaration", 0) < 0:
            env = self.settle(x, env, look=False)
            args = x.get("arguments") or []
            for a in args:
                self.ev(a, env)
            if bare(x["expression"])["name"] == "revert":
                return None
            return self.refine(env, args[0], True) if args else env
        if nt == "Assignment":
            env.kill(self.w.effects(x, skip=x))
            return self.assign(x, env)
        if nt == "UnaryOperation" and x.get("operator") in ("++", "--", "delete"):
            env.kill(self.w.effects(x, skip=x))
            v = self.ev(x, env, top=True)
            fx = self.w.effects(x)
            t = bare(x.get("subExpression"))
            env.kill(fx)
            self.keep_value(t, v, env)
            return env
        if nt == "TupleExpression" and x.get("components"):
            for c in x["components"]:
                if c:
                    env = self.settle(c, env)
            return env
        return self.settle(x, env)

    def keep_value(self, t, v, env):
        """The place `t` holds `v` from here on."""
        r = ends(tstr(t))
        if v is None or r is None:
            return
        v = self.clip(v, tstr(t))
        if t.get("nodeType") == "Identifier" and not (self.w.vars.get(t.get("referencedDeclaration")) or {}).get("stateVariable"):
            env.loc[t["referencedDeclaration"]] = v
            return
        k = self.w.key(t)
        if k:
            env.facts[k[0]] = (v, k[1])

    def assign(self, x, env):
        t, op, rhs = bare(x["leftHandSide"]), x.get("operator"), x["rightHandSide"]
        if t.get("nodeType") == "TupleExpression":
            r = bare(rhs)
            many = [self.ev(c, env) if c else None for c in r["components"]] if r.get("nodeType") == "TupleExpression" else self.many(r, env)
            env.kill(self.w.effects(x))
            for i, c in enumerate(t.get("components") or []):
                if c and many and i < len(many) and many[i]:
                    self.keep_value(bare(c), many[i], env)
            return env
        if op == "=":
            v = self.ev(rhs, env)
            self.look_target(t, env)
            if t.get("nodeType") == "Identifier" and t.get("referencedDeclaration") in self.w.vars and not self.w.vars[t["referencedDeclaration"]].get("stateVariable"):
                self.put(t["referencedDeclaration"], t, rhs, v, env)
                return env
        else:
            v = self.arith(op[:-1], t, rhs, x, env)
            self.look_target(t, env)
        env.kill(self.w.effects(x))
        self.keep_value(t, v, env)
        return env

    def look_target(self, t, env):
        """The keys inside `list[uint64(i)] = …` are read too."""
        t = bare(t)
        while t.get("nodeType") in ("IndexAccess", "MemberAccess"):
            if t.get("indexExpression"):
                self.ev(t["indexExpression"], env)
            t = bare(t.get("baseExpression") or t.get("expression"))
        if t.get("nodeType") == "FunctionCall":
            self.ev(t, env)

    def loop(self, s, nt, env):
        if s.get("initializationExpression"):
            env = self.stmt(s["initializationExpression"], env)
        c, inner = s.get("condition"), [s.get("body"), s.get("loopExpression"), s.get("condition")]
        fx = self.w.effects(*[q for q in inner if q])
        env.kill(fx)
        start = env.copy()
        if c:
            self.ev(c, env)
        go = self.refine(env.copy(), c, True) if c and nt != "DoWhileStatement" else env.copy()
        after = self.stmt(s.get("body"), go)
        if s.get("loopExpression"):
            # the last step of a `for` runs after the body, and after a `continue` anywhere in it
            step = start.copy()
            if c:
                step = self.refine(step, c, True) or start.copy()
            inside = self.w.effects(s.get("body"))
            step.kill(inside)
            if after is None or inside["next"]:
                after = step
            self.stmt(s["loopExpression"], after)
        out = start
        if c and not fx["break"]:
            out = self.refine(start, c, False)
        return out

    # ── assembly ──
    def assembly(self, s, env):
        """The local variables a block of assembly assigns once and always: the ends of what they are given."""
        ext = {r.get("src"): r.get("declaration") for r in s.get("externalReferences") or [] if not r.get("isSlot") and not r.get("isOffset")
               and not r.get("suffix")}
        top = (s.get("AST") or {}).get("statements") or []
        count, lets, order = {}, {}, []

        def scan(y, first):
            if isinstance(y, list):
                for z in y:
                    scan(z, first)
                return
            if not isinstance(y, dict):
                return
            nt = y.get("nodeType")
            if nt in ("YulAssignment", "YulVariableDeclaration"):
                for nm in y.get("variableNames") or y.get("variables") or []:
                    k = ("d", ext[nm["src"]]) if nm.get("src") in ext and nt == "YulAssignment" else ("n", nm.get("name"))
                    count[k] = count.get(k, 0) + 1
                    if first and len(y.get("variableNames") or y.get("variables") or []) == 1 and y.get("value"):
                        order.append((k, y["value"], y))
            for z in y.values():
                if isinstance(z, (dict, list)):
                    scan(z, False)
        for y in top:
            scan(y, True)
        before = env.copy()
        out = {}

        def word(y, depth=0):
            nt = y.get("nodeType")
            if nt == "YulLiteral":
                try:
                    n = int(str(y.get("value")), 0)
                except ValueError:
                    return 0, MAX, ()
                return n, n, ()
            if nt == "YulIdentifier":
                d = ext.get(y.get("src"))
                if d is None:
                    return lets.get(y.get("name")) or (0, MAX, ())
                if count.get(("d", d)):
                    return out.get(d) if d in out and count[("d", d)] == 1 else (0, MAX, ())
                v = self.w.vars.get(d) or {}
                if v.get("constant"):
                    c = self.w.constant(d)
                    return c if c and c[0] >= 0 else (0, MAX, ())
                got = before.loc.get(d)
                # a narrow variable can hold more than its type here: assembly reads the whole word as it stands
                return got if got and got[0] >= 0 and ends(tstr(v)) == (0, MAX) else (0, MAX, ())
            if nt != "YulFunctionCall" or depth > 12:
                return 0, MAX, ()
            fn = (y.get("functionName") or {}).get("name")
            a = [word(z, depth + 1) for z in y.get("arguments") or []]
            at = ((self.f.path, self.f.line_of(y["src"]) if y.get("src") else self.line(s), f"`{' '.join(self.f.slice(y['src']).split())[:70] if y.get('src') else fn}` in assembly"),)
            if fn in ("iszero", "eq", "lt", "gt", "slt", "sgt") or fn in ("call", "staticcall", "delegatecall"):
                return 0, 1, at
            if fn == "and" and len(a) == 2:
                m = min(a, key=lambda q: q[1])
                return 0, m[1], join_why(at, m[2])
            if fn == "or" and len(a) == 2:
                n = max(a[0][1], a[1][1]).bit_length()
                return 0, 2 ** n - 1, join_why(at, a[0][2], a[1][2])
            if fn == "shr" and len(a) == 2:
                return (a[1][0] >> min(a[0][1], 256), a[1][1] >> min(a[0][0], 256), join_why(at, a[1][2]))
            if fn == "shl" and len(a) == 2 and a[0][1] <= 256 and a[1][1] << a[0][1] <= MAX:
                return a[1][0] << a[0][0], a[1][1] << a[0][1], join_why(at, a[1][2])
            if fn == "add" and len(a) == 2 and a[0][1] + a[1][1] <= MAX:
                return a[0][0] + a[1][0], a[0][1] + a[1][1], join_why(at, a[0][2], a[1][2])
            if fn == "mul" and len(a) == 2 and a[0][1] * a[1][1] <= MAX:
                return a[0][0] * a[1][0], a[0][1] * a[1][1], join_why(at, a[0][2], a[1][2])
            if fn == "sub" and len(a) == 2 and a[0][0] >= a[1][1]:
                return a[0][0] - a[1][1], a[0][1] - a[1][0], join_why(at, a[0][2], a[1][2])
            if fn == "div" and len(a) == 2:
                return a[0][0] // a[1][1] if a[1][0] else 0, a[0][1] // max(a[1][0], 1), join_why(at, a[0][2])
            if fn == "mod" and len(a) == 2:
                return 0, min(a[0][1], max(a[1][1] - 1, 0)), join_why(at, a[1][2])
            if fn == "byte":
                return 0, 255, at
            if fn == "timestamp":
                return self.clock(s)
            if fn in ("caller", "address", "origin", "coinbase"):
                return 0, 2 ** 160 - 1, at
            return 0, MAX, ()
        for k, value, y in order:
            v = word(value)
            if k[0] == "n":
                if count[k] == 1:
                    lets[k[1]] = v
            elif count[k] == 1:
                out[k[1]] = v
        env.kill(self.w.effects(s))
        for i, v in out.items():
            d = self.w.vars.get(i) or {}
            r = ends(tstr(d))
            if r and r[0] == 0 and v[1] <= r[1]:
                env.loc[i] = v
        # `leave`, `return` and `revert` in assembly end the call: nothing after them runs, and nothing more is known
        return env

    # ── refinement by a condition ──
    def refine(self, env, c, truth):
        """What is known when the condition holds (or fails); None when it cannot."""
        if env is None:
            return None
        c = bare(c)
        nt = c.get("nodeType")
        if nt == "Literal" and tstr(c) == "bool":
            return env if (c.get("value") == "true") == truth else None
        if nt == "UnaryOperation" and c.get("operator") == "!":
            return self.refine(env, c["subExpression"], not truth)
        if nt == "BinaryOperation":
            op, l, r = c.get("operator"), c["leftExpression"], c["rightExpression"]
            if op in ("&&", "||"):
                if (op == "&&") == truth:
                    return self.refine(self.refine(env, l, truth), r, truth)
                a = self.refine(env.copy(), l, truth)
                b = self.refine(self.refine(env.copy(), l, not truth), r, truth)
                return meet(a, b)
            if op in COMPARE and c.get("function") is None and ends(tstr(l)) or (op in COMPARE and tstr(l).startswith("int_const") and ends(tstr(r))):
                return self.compare(env, l, op if truth else NOT[op], r, c)
        return env

    def compare(self, env, l, op, r, c):
        was, self.keep = self.keep, False
        a, b = self.ev(l, env), self.ev(r, env)
        self.keep = was
        if a is None or b is None:
            return env
        ln = self.line(c)
        for x, vx, y, vy, o in ((l, a, r, b, op), (r, b, l, a, FLIP[op])):
            lo, hi, why = vx
            said = (self.f.path, ln, f"`{self.txt(x, 50)}` is compared with `{self.txt(y, 50)}`: past this line it is " + {"<": "below it", "<=": "not above it", "==": "equal to it", ">": "above it", ">=": "not below it", "!=": "not equal to it"}[o])
            if o in ("<", "<=", "=="):
                top = vy[1] - (1 if o == "<" else 0)
                if top < hi:
                    hi, why = top, join_why((said,), vy[2], vx[2] if vx[0] < 0 else ())
            if o in (">", ">=", "=="):
                low = vy[0] + (1 if o == ">" else 0)
                if low > lo:
                    lo = low
                    if vx[0] < 0 or vy[0] < 0:
                        why = join_why(why, (said,), vy[2])
            if o == "!=" and vy[0] == vy[1]:
                if vy[0] == lo:
                    lo += 1
                elif vy[0] == hi:
                    hi, why = hi - 1, join_why((said,), vy[2], vx[2])
            if lo > hi:
                return None
            if (lo, hi) != vx[:2]:
                self.learn(env, x, (lo, hi, why))
        ka, kb = self.w.key(l), self.w.key(r)
        if ka and kb:
            said = ((self.f.path, ln, f"`{self.txt(c, 80)}` is tested here"),)
            deps = ka[1] | kb[1]
            if op in ("<", "<=", "=="):
                env.rel[(ka[0], kb[0])] = (op == "<", deps, said)
            if op in (">", ">=", "=="):
                env.rel[(kb[0], ka[0])] = (op == ">", deps, said)
        return env

    def learn(self, env, e, v):
        """An expression is now known to lie between two ends."""
        e = bare(e)
        nt = e.get("nodeType")
        if nt == "Identifier":
            d = self.w.vars.get(e.get("referencedDeclaration"))
            if d is not None and not d.get("stateVariable"):
                env.loc[d["id"]] = v
                me = f"#{d['id']}"                          # what is not above it is under the same end, `y = x` included
                for (a, b), w in list(env.rel.items()):
                    if b == me and a != me and a in env.facts and env.facts[a][0][1] > v[1] >= env.facts[a][0][0]:
                        env.facts[a] = ((env.facts[a][0][0], v[1], join_why(v[2], w[2])), env.facts[a][1])
                    elif b == me and a != me and a not in env.facts and a.startswith("#") and "." in a and v[1] < MAX:
                        env.facts[a] = ((-(2 ** 255), v[1], join_why(v[2], w[2])), w[1])
                return
        if nt == "Assignment" and e.get("operator") == "=":     # `(y = f(x)) > CAP`
            t = bare(e["leftHandSide"])
            if t.get("nodeType") == "Identifier":
                self.learn(env, t, v)
            return
        if nt == "FunctionCall" and e.get("kind") == "typeConversion" and e.get("arguments"):
            a, ra, rt = e["arguments"][0], ends(tstr(e["arguments"][0])), ends(tstr(e))
            if ra and rt and rt[0] <= ra[0] and ra[1] <= rt[1]:     # a conversion that loses nothing: the same number
                self.learn(env, a, (max(v[0], ra[0]), min(v[1], ra[1]), v[2]))
        k = self.w.key(e)
        if k:
            env.facts[k[0]] = (v, k[1])

    # ── expressions ──
    def clip(self, v, t):
        r = ends(t)
        if r is None or (v[0] >= r[0] and v[1] <= r[1]):
            return v
        return max(v[0], r[0]), min(v[1], r[1]), v[2]

    def clock(self, e):
        return 0, CLOCK, ((self.f.path, self.line(e), "`block.timestamp` counts seconds: it stays under 2^39 until the year 19,390"),)

    def ev(self, e, env, top=False):
        """The two ends of an expression, with the lines that give them; None when it is not one number."""
        x = bare(e)
        self.w.steps += 1
        v = self.raw(x, env, top)
        if v is not None and env.facts and x.get("nodeType") not in ("Literal", None):
            k = self.w.key(x)
            got = env.facts.get(k[0]) if k else None
            if got:
                g = got[0]
                lo, hi = max(v[0], g[0]), min(v[1], g[1])
                if lo <= hi:
                    v = (lo, hi, g[2] if g[1] < v[1] else v[2])
        if self.keep and v is not None and "id" in x:
            had = self.vals.get(x["id"])
            self.vals[x["id"]] = v if had is None else hull(had, v)
        return v

    def raw(self, x, env, top):
        nt, t = x.get("nodeType"), tstr(x)
        if nt == "Literal":
            if x.get("kind") == "number":
                n = self.exact(x)
                return (n, n, ()) if n is not None else None
            if t == "bool":
                n = int(x.get("value") == "true")
                return n, n, ()
            return self.of_type(x)
        if t.startswith("int_const "):
            n = self.exact(x)
            return (n, n, ()) if n is not None else None
        if nt == "Identifier":
            i = x.get("referencedDeclaration")
            v = self.w.vars.get(i)
            if v is None:
                return self.of_type(x)
            if v.get("constant"):
                return self.w.constant(i) or self.of_type(x)
            if not v.get("stateVariable") and i in env.loc:
                got, own = env.loc[i], self.of_type(x)
                return (got[0], got[1], own[2]) if not got[2] and own and got[1] == own[1] else got
            return self.of_type(x)
        if nt == "MemberAccess":
            return self.member(x, env, t)
        if nt == "IndexAccess":
            if x.get("indexExpression"):
                self.ev(x["indexExpression"], env)
            self.ev(x.get("baseExpression"), env)
            return self.of_type(x)
        if nt == "BinaryOperation":
            return self.binary(x, env, t)
        if nt == "UnaryOperation":
            return self.unary(x, env, t, top)
        if nt == "Conditional":
            self.ev(x["condition"], env)
            a, b = self.refine(env.copy(), x["condition"], True), self.refine(env.copy(), x["condition"], False)
            va = self.ev(x["trueExpression"], a) if a is not None else False
            vb = self.ev(x["falseExpression"], b) if b is not None else False
            if va is False or vb is False:
                return (vb if va is False else va) or None
            return hull(va, vb) if va and vb else None
        if nt == "Assignment":
            v = self.ev(x["rightHandSide"], env) if x.get("operator") == "=" else self.arith(x["operator"][:-1], x["leftHandSide"], x["rightHandSide"], x, env)
            self.look_target(x["leftHandSide"], env)
            return self.clip(v, t) if v and ends(t) else v
        if nt == "FunctionCall":
            many = self.many(x, env)
            return many[0] if many and len(many) == 1 else self.of_type(x)
        if nt == "FunctionCallOptions":
            for o in x.get("options") or []:
                self.ev(o, env)
            self.ev(x.get("expression"), env)
            return None
        if nt == "TupleExpression":
            for c in x.get("components") or []:
                if c:
                    self.ev(c, env)
            return None
        if nt == "IndexRangeAccess":
            for k in ("baseExpression", "startExpression", "endExpression"):
                if x.get(k):
                    self.ev(x[k], env)
            return None
        return self.of_type(x) if t else None

    def exact(self, x):
        """The value of an expression the compiler computes itself: a whole number, or None."""
        n = self.fold(x)
        return int(n) if n is not None and n.denominator == 1 else None

    def fold(self, x):
        x = bare(x)
        nt = x.get("nodeType")
        m = re.match(r"int_const (-?\d+)$", tstr(x))
        if m:
            return Fraction(int(m.group(1)))
        if nt == "Literal" and x.get("kind") == "number":
            s = str(x.get("value") or "").replace("_", "")
            unit = {"seconds": 1, "minutes": 60, "hours": 3600, "days": 86400, "weeks": 604800, "wei": 1, "gwei": 10 ** 9, "ether": 10 ** 18}.get(x.get("subdenomination"), 1)
            try:
                return (Fraction(int(s, 16)) if s.lower().startswith("0x") else Fraction(s)) * unit
            except ValueError:
                return None
        if nt == "UnaryOperation" and x.get("operator") == "-":
            a = self.fold(x["subExpression"])
            return -a if a is not None else None
        if nt == "BinaryOperation" and (tstr(x).startswith("int_const") or tstr(x).startswith("rational_const")):
            a, b = self.fold(x["leftExpression"]), self.fold(x["rightExpression"])
            if a is None or b is None:
                return None
            op = x.get("operator")
            whole = a.denominator == 1 and b.denominator == 1
            try:
                if op == "**":
                    return a ** int(b) if b.denominator == 1 and abs(b) <= 1024 else None
                if op in ("<<", ">>", "&", "|", "^"):
                    if not whole or (op in ("<<", ">>") and not 0 <= b <= 1024):
                        return None
                    p, q = int(a), int(b)
                    return Fraction({"<<": p << q if op == "<<" else 0, ">>": p >> q if op == ">>" else 0, "&": p & q, "|": p | q, "^": p ^ q}[op])
                return {"+": a + b, "-": a - b, "*": a * b, "/": a / b if b else None, "%": a % b if b else None}.get(op)
            except (ValueError, OverflowError, ZeroDivisionError):
                return None
        return None

    def member(self, x, env, t):
        name, base = x.get("memberName"), bare(x.get("expression"))
        bt = tstr(base)
        if bt.startswith("type(") and name in ("max", "min"):
            r = ends(bt[5:-1])
            return (r[1], r[1], ()) if r and name == "max" else (r[0], r[0], ()) if r else None
        if base.get("nodeType") == "Identifier" and base.get("name") == "block" and base.get("referencedDeclaration", 0) < 0 and name == "timestamp":
            return self.clock(x)
        i = x.get("referencedDeclaration")
        if i in self.w.vars and self.w.vars[i].get("constant"):
            return self.w.constant(i) or self.of_type(x)
        if base.get("nodeType") in ("FunctionCall", "IndexAccess", "MemberAccess"):
            self.ev(base, env)
        if name == "length" and t == "uint256":
            if " memory" in bt or " calldata" in bt:
                return 0, 2 ** 64 - 1, ((self.f.path, self.line(x), f"`{self.txt(x, 50)}`: the compiler refuses a list or bytes of 2^64 entries or more in memory and in a call's data"),)
            m = re.match(r"bytes(\d+)$", bt)
            if m:
                return int(m.group(1)), int(m.group(1)), ()
        return self.of_type(x)

    def binary(self, x, env, t):
        op, l, r = x.get("operator"), x["leftExpression"], x["rightExpression"]
        if op in ("&&", "||"):
            self.ev(l, env)
            nxt = self.refine(env.copy(), l, op == "&&")
            if nxt is not None:
                self.ev(r, nxt)
            return 0, 1, ()
        if op in COMPARE or x.get("function") is not None:
            self.ev(l, env), self.ev(r, env)
            return self.of_type(x)
        return self.arith(op, l, r, x, env)

    def arith(self, op, l, r, x, env):
        """One operation on two numbers. A checked one either fits its type or reverts; an unchecked one is kept only when
        it cannot leave its type, and says so in `ops`."""
        t = tstr(x)
        lim = ends(t)
        a, b = self.ev(l, env), self.ev(r, env)
        if a is None or b is None or lim is None or t.startswith("bytes"):
            if self.keep and self.un and op in ARITH:
                self.ops[x["id"]] = (False, x, op, l, r)
            return self.of_type(x) if lim else None
        why = join_why(a[2], b[2])
        signed = lim[0] < 0
        wide, exactly = None, False
        if op == "+":
            wide = (a[0] + b[0], a[1] + b[1])
        elif op == "-":
            wide, why = (a[0] - b[1], a[1] - b[0]), (a[2] if b[0] == 0 else why)
            if not signed and wide[0] < 0:
                le = self.not_above(r, l, env)
                if le is not None:
                    wide, why = (0, max(wide[1], 0)), join_why(a[2], le)
        elif op == "*":
            c = [p * q for p in a[:2] for q in b[:2]]
            wide = (min(c), max(c))
            for p, q, vq in ((l, r, b), (r, l, a)):         # `(x / unit) * unit` is never further from zero than `x`
                p = bare(p)
                if p.get("nodeType") == "BinaryOperation" and p.get("operator") == "/" and vq[0] > 0:
                    kq, kd = self.w.key(q), self.w.key(p["rightExpression"])
                    if kq and kd and kq[0] == kd[0] and tstr(p) == t:
                        x0 = self.ev(p["leftExpression"], env)
                        if x0:
                            m = max(abs(x0[0]), abs(x0[1]))
                            wide = (max(wide[0], -m if x0[0] < 0 else 0), min(wide[1], m if x0[1] > 0 else 0))
                            why = join_why(x0[2], ((self.f.path, self.line(x), f"`{self.txt(x, 60)}` is `{self.txt(p['leftExpression'], 30)}` rounded towards zero to a multiple of `{self.txt(q, 20)}`"),))
        elif op == "/":
            if not signed:
                wide, why = (a[0] // b[1] if b[1] else 0, a[1] // max(b[0], 1)), (why if b[0] > 1 else a[2])
            else:
                m = max(abs(a[0]), abs(a[1]))
                wide = (-m, m) if a[0] < 0 or b[0] < 0 else (0, m)
        elif op == "%":
            m = max(abs(b[0]), abs(b[1])) - 1
            m = max(m, 0)
            top = max(abs(a[0]), abs(a[1]))
            why = a[2] if top <= m else b[2] + ((self.f.path, self.line(x), f"`{self.txt(x, 60)}` is a remainder: below `{self.txt(r, 40)}`"),)
            m = min(m, top)
            wide = (-m if a[0] < 0 else 0, m)
        elif op == "**":
            if b[1] <= 512 and b[0] >= 0 and max(abs(a[0]), abs(a[1])).bit_length() * b[1] <= 4096:
                top = max(abs(a[0]), abs(a[1])) ** b[1]
                wide = (-top if a[0] < 0 else 0 if a[0] == 0 else a[0] ** b[0], max(top, 1))
        elif op == "&":
            if a[0] >= 0 and b[0] >= 0:
                m, e = (a, l) if a[1] <= b[1] else (b, r)
                wide, exactly = (0, m[1]), True
                why = m[2] + ((self.f.path, self.line(x), f"`{self.txt(x, 60)}` keeps no bit above `{self.txt(e, 40)}`"),)
        elif op in ("|", "^"):
            if a[0] >= 0 and b[0] >= 0:
                wide, exactly = (0, 2 ** max(a[1], b[1]).bit_length() - 1), True
        elif op == "<<":
            if a[0] >= 0 and b[1] <= 512 and a[1] << b[1] <= lim[1]:
                wide, exactly = (a[0] << max(b[0], 0), a[1] << b[1]), True
        elif op == ">>":
            lo, hi = min(max(b[0], 0), 512), min(b[1], 512)
            c = [a[0] >> lo, a[0] >> hi, a[1] >> lo, a[1] >> hi]
            wide, exactly = (min(c), max(c)), True
            if lo:
                why = join_why(a[2], ((self.f.path, self.line(x), f"`{self.txt(x, 60)}` is shifted right by {lo if lo == hi else 'at least ' + str(lo)}: {upto(max(c))}"),))
        if self.keep and op == "*":
            self.prods[x["id"]] = (wide, why)
        fits = wide is not None and wide[0] >= lim[0] and wide[1] <= lim[1]
        # a shift to the left drops what passes the top of its type, inside `unchecked` and outside it: where somebody asks what
        # bounds the arithmetic, it is asked too
        if self.keep and self.un and (op in ARITH and not exactly or op == "<<"):
            had = self.ops.get(x["id"])
            if not fits and x["id"] in self.caught:
                fits, why = True, (self.caught[x["id"]],)
                self.ops[x["id"]] = (True, x, op, l, r, why)
                return self.of_type(x)
            self.ops[x["id"]] = (fits and (had is None or had[0]), x, op, l, r, why)
        if wide is None:
            return self.of_type(x)
        if fits:
            return wide[0], wide[1], join_why(why)
        if exactly or ((self.un or self.old) and op in ARITH):
            return self.of_type(x)                          # it can wrap: anything the type holds
        lo, hi = max(wide[0], lim[0]), min(wide[1], lim[1])
        if lo > hi:
            return self.of_type(x)
        return lo, hi, join_why(why) if wide[1] <= lim[1] else (self.of_type(x) or (0, 0, ()))[2]

    def not_above(self, small, large, env):
        """The lines that show `small <= large`, or None: the two were compared, or one was made from the other."""
        ks, kl = self.w.key(small), self.w.key(large)
        if not ks or not kl:
            return None
        if ks[0] == kl[0]:
            return ()
        seen, stack = {ks[0]}, [(ks[0], ())]
        while stack and len(seen) < 40:
            k, why = stack.pop()
            for (a, b), v in env.rel.items():
                if a == k and b not in seen:
                    got = join_why(why, v[2])
                    if b == kl[0]:
                        return got
                    seen.add(b)
                    stack.append((b, got))
        for q in self.below(small, env):
            if q[0] == kl[0]:
                return q[3]
        return None

    def unary(self, x, env, t, top):
        op, s = x.get("operator"), x["subExpression"]
        lim = ends(t)
        if op in ("++", "--"):
            a = self.ev(s, env)
            self.look_target(s, env)
            if a is None or lim is None:
                return None
            d = 1 if op == "++" else -1
            wide = (a[0] + d, a[1] + d)
            fits = lim[0] <= wide[0] and wide[1] <= lim[1]
            if self.keep and self.un:
                self.ops[x["id"]] = (fits, x, op, s, None, a[2])
            if not top:                                 # inside another expression: before or after the step
                return hull(a, (wide[0], wide[1], a[2])) if fits else self.of_type(x)
            return (wide[0], wide[1], a[2]) if fits else self.of_type(x) if self.un or self.old else (max(wide[0], lim[0]), min(wide[1], lim[1]), a[2])
        if op == "delete":
            self.look_target(s, env)
            return (0, 0, ()) if ends(tstr(s)) else None
        a = self.ev(s, env)
        if op == "!" or a is None or lim is None:
            return self.of_type(x) if lim else None
        if op == "-":
            fits = lim[0] <= -a[1] and -a[0] <= lim[1]
            if self.keep and self.un:
                self.ops[x["id"]] = (fits, x, op, s, None, a[2])
            why = join_why(a[2], (self.of_type(s) or (0, 0, ()))[2])
            return (-a[1], -a[0], why) if fits else self.of_type(x) if self.un or self.old else (max(-a[1], lim[0]), min(-a[0], lim[1]), why)
        if op == "~" and lim[0] == 0 and not t.startswith("bytes"):
            return lim[1] - a[1], lim[1] - a[0], ()
        return self.of_type(x)

    def many(self, x, env):
        """The values a call or a conversion gives, one by one."""
        if x.get("nodeType") != "FunctionCall":
            if x.get("nodeType") == "Conditional":
                self.ev(x["condition"], env)
                a = self.refine(env.copy(), x["condition"], True)
                b = self.refine(env.copy(), x["condition"], False)
                p = self.spread(x["trueExpression"], a) if a is not None else None
                q = self.spread(x["falseExpression"], b) if b is not None else None
                return [hull(u, v) if u and v else None for u, v in zip(p, q)] if p and q and len(p) == len(q) else None
            return None
        ex, t = bare(x.get("expression")), tstr(x)
        args = x.get("arguments") or []
        if x.get("kind") == "typeConversion":
            v = self.ev(args[0], env) if args else None
            if self.keep and args:
                had = self.casts.get(x["id"])
                self.casts[x["id"]] = (hull(had[0], v) if had and had[0] and v else v if had is None else None, x)
                r = ends(t)
                if r and (v is None or v[0] < r[0] or v[1] > r[1]):
                    self.fresh.append(x)
            return [self.convert(x, v, args[0], t)] if args else None
        if ex.get("nodeType") == "FunctionCallOptions":
            for o in ex.get("options") or []:
                self.ev(o, env)
            ex = bare(ex.get("expression"))
        fid = ex.get("referencedDeclaration")
        ext = " external" in tstr(ex).split(" returns")[0]
        given = self.w.args(x) if fid in self.w.fns else args
        if x.get("kind") == "structConstructorCall" or fid not in self.w.fns:
            for a in args:
                self.ev(a, env)
            if ex.get("nodeType") == "MemberAccess":
                b = bare(ex.get("expression"))
                nm = ex.get("memberName")
                if nm in ("wrap", "unwrap") and len(args) == 1 and tstr(b).startswith("type("):
                    v = self.ev(args[0], env)
                    return [v if v else self.of_type(x)]
                self.ev(b, env)
            elif ex.get("nodeType") == "Identifier" and ex.get("name") in ("mulmod", "addmod") and len(args) == 3:
                m = self.ev(args[2], env)
                if m:
                    return [(0, max(m[1] - 1, 0), m[2])]
            return self.typed(x, t)
        vals = [self.ev(a, env) for a in given]
        if len(given) == len(args) and ex.get("nodeType") == "MemberAccess" and bare(ex.get("expression")).get("nodeType") in ("FunctionCall", "IndexAccess", "MemberAccess"):
            self.ev(ex["expression"], env)
        if self.keep:
            self.args[x["id"]] = vals
        if ext:
            return self.typed(x, t)
        self.returned(fid, given, env)
        got = self.w.answers(x, vals, self.depth)
        kind = self.typed(x, t)
        if not got or not kind or len(got) != len(kind):
            return kind
        out = []
        for g, k in zip(got, kind):
            if g and k:
                out.append((max(g[0], k[0]), min(g[1], k[1]), g[2] if g[1] < k[1] else k[2] or g[2]))
            else:
                out.append(k)
        return out

    def returned(self, fid, given, env):
        """After a call: what the function would have refused is out of the way."""
        one, two = self.w.leaves(fid) if self.depth < 3 else ((), ())
        local = lambda e: (lambda x: x.get("nodeType") == "Identifier" and x.get("referencedDeclaration") in self.w.vars
                           and not self.w.vars[x["referencedDeclaration"]].get("stateVariable"))(bare(e))
        for i, rest, v in one:
            if i >= len(given):
                continue
            a = given[i]
            if rest:
                k = self.w.key(a)
                if k and " calldata" in tstr(a):
                    env.facts[k[0] + rest] = (v, k[1])
            elif local(a):
                was = env.loc.get(bare(a)["referencedDeclaration"]) or ends(tstr(a))
                if was and (v[0] > was[0] or v[1] < was[1]) and max(v[0], was[0]) <= min(v[1], was[1]):
                    env.loc[bare(a)["referencedDeclaration"]] = (max(v[0], was[0]), min(v[1], was[1]), v[2])
        for i, j, strict, why in two:
            if i < len(given) and j < len(given) and local(given[i]) and local(given[j]):
                a, b = self.w.key(given[i]), self.w.key(given[j])
                env.rel[(a[0], b[0])] = (strict, a[1] | b[1], why)

    def spread(self, e, env):
        x = bare(e)
        if x.get("nodeType") == "TupleExpression":
            return [self.ev(c, env) if c else None for c in x.get("components") or []]
        return self.many(x, env) or [self.ev(x, env)]

    def typed(self, x, t):
        if t.startswith("tuple("):
            depth, parts, cur = 0, [], ""
            for ch in t[6:-1]:
                depth += {"(": 1, "[": 1, ")": -1, "]": -1}.get(ch, 0)
                if ch == "," and depth == 0:
                    parts.append(cur)
                    cur = ""
                else:
                    cur += ch
            parts.append(cur)
            return [((ends(p) + ((((self.f.path, self.line(x), f"`{self.txt(x, 50)}` answers a `{p}`: {upto(ends(p)[1])}"),) if ends(p) != (0, MAX) else ()),)) if ends(p) else None) for p in parts]
        return [self.of_type(x)]

    def convert(self, x, v, arg, t):
        """`uint64(e)`: the same number when it fits, else anything the new type holds."""
        r = ends(t)
        if r is None:
            return None
        if v is None:
            return self.of_type(x)
        bt, at = t.startswith("bytes"), tstr(arg).startswith("bytes")
        if bt != at or bt:
            m, n = ends(tstr(arg)), r
            if m is None or m != n:
                return self.of_type(x)                  # `bytes4(word)` keeps the first bytes, not the last: another number
        if v[0] >= r[0] and v[1] <= r[1]:
            return v if v[2] or r == (0, MAX) or v[1] < r[1] else self.of_type(x)
        return self.of_type(x)
