"""Where a stored value goes.

A key of a project (an owner, an admin, the holder of one entry among many) can write some stored values. What that key
can do to other people is what those values do where they are read: a value compared with the caller names who holds a
key, a value in the condition of a refusal can stop a call, a value in an amount changes what somebody is paid, a value
that is called chooses code, a value a view hands back as text is a picture.

This module follows every stored value from the places that write it to the places that read it, across functions and
across the contracts of the project:

1. Each function with a body is read ONCE (`_Walk`). The result says, in terms of the function's own parameters and of
   the stored places it reads, what it hands back, what it writes, whom it pays, what it refuses and what it calls.
2. Every entry point is then walked with what its caller gives (`Follow._ctx`): a call binds the arguments to the
   parameters of the function called, so `_pay(treasury, cut)` and `_pay(msg.sender, rest)` stay two payments, each with
   its own receiver and its own amount. A call to an interface is followed into every contract of the project that
   implements it, and a function into every function that overrides it.
3. A value written into another stored place carries on from there (`Follow.finish`).

A value carries, for each origin, HOW it comes from it:
  "="       it is that value (through casts, locals and arguments);
  "part"    it is `base * value / scale` of a base that does not hold the value: at most the base when the value is
            at most the scale;
  "rest"    it is that base less such a part;
  "~"       it is worked out from it some other way;
  "c"       it does not hold the value, but whether or which is decided by it (a condition, an index).

What this module cannot follow is written down, never guessed (`lost`): a value stored or loaded in assembly at a slot
no declaration names, a value kept in transient storage, a call through a function kept in a variable, a function that
calls itself, and a function or a modifier of the contract itself whose body is kept in a folder of dependencies (a base
contract, a library) and that can write: only a `view` or `pure` one hands back what it was given and nothing else. A
value one of those lines touches is "not decided" for whoever reads the result.

It reads the compiler's tree only. It runs nothing and knows no project by name.
"""
import re

import alike
import flow
import samekey

CALLER, OWN, THIS, EXT, UNPLACED, TRANSIENT = ("caller",), ("own",), ("this",), ("ext",), ("u",), ("t",)
PERSONS = (CALLER, OWN)
MOVES = {"safeTransfer": ("pay", 1, 2), "safeTransferFrom": ("pull", 1, 3), "safeTransferETH": ("coin", 0, 1),
         "forceSafeTransferETH": ("coin", 0, 1), "sendValue": ("coin", 0, 1), "safeMint": ("pay", 1, 2)}
TOKEN_NAME = re.compile(r"^_?(token|currency|asset|coin)\d?_?$", re.I)      # what an interface calls the address of a token
YUL_READS, YUL_WRITES = {"sload"}, {"sstore"}
LIMIT = 250000          # contexts walked; past it the result says so and decides nothing


def _type(n):
    return (n.get("typeDescriptions") or {}).get("typeString", "") or "" if isinstance(n, dict) else ""


def _tid(n):
    return (n.get("typeDescriptions") or {}).get("typeIdentifier", "") or "" if isinstance(n, dict) else ""


def _unwrap(e):
    while isinstance(e, dict) and e.get("nodeType") == "TupleExpression" and len(e.get("components") or []) == 1 \
            and not e.get("isInlineArray") and e["components"][0]:
        e = e["components"][0]
    return e if isinstance(e, dict) else {}


def _join_form(a, b):
    if a is None or a == b:
        return b
    if b is None:
        return a
    for low in ("z", "c"):                         # a weaker tie gives way to a stronger one
        if a == low:
            return b
        if b == low:
            return a
    return "~"


def _add(out, atom, form):
    out[atom] = _join_form(out.get(atom), form)


def join(*taints):
    out = {}
    for t in taints:
        for a, f in (t or {}).items():
            _add(out, a, f)
    return out


def weak(t):
    """The same origins, the value now worked out from them."""
    return {a: (f if f in ("c", "z") else "~") for a, f in (t or {}).items()}


def answered(to):
    """Whether a call to this address was refused, as an origin of its own: `y` and the place the address came from."""
    return {("y",) + a: "~" for a, f in (to or {}).items() if a[0] in ("s", "p") and f in ("=", "~")}


def ctrl(t):
    """What a condition holds, as what it decides."""
    return {a: ("z" if f == "z" else "c") for a, f in (t or {}).items()}


def keyed(t):
    """What an index holds, as what picks the place: exactly a value ("="), or decided by it."""
    return {a: (f if f in ("=", "z") else "c") for a, f in (t or {}).items()}


def zero_ctrl(t):
    """What a test "is this zero" decides. Of a stored value itself it is a switch like any other. Of an amount worked
    out from a value it only says whether there is anything to do: the lines under it are skipped when the amount is
    nothing, which is what they would do with nothing. That weaker tie is written "z" and is never followed into
    storage; a parameter tested this way is settled when the caller's value is known."""
    out = {}
    for a, f in (t or {}).items():
        if f == "c" or (f == "=" and a[0] != "p"):
            out[a] = "c"
        else:
            out[a] = "z"
    return out


def compose(outer, inner, atom=("s",)):
    """How a line holds an origin, when it holds a parameter in the way `inner` and the caller's value for that
    parameter holds the origin in the way `outer`. A part named by its function is returned as it is: the caller of
    this function turns it into one named with the caller's values. A test "is this zero" of a parameter is a switch
    only once the value passed is a stored value itself; while it is still a parameter of the caller it stays open."""
    if outer == "z":
        return "z"
    if inner == "z":
        return "c" if (outer == "c" or (outer == "=" and atom[0] != "p")) else "z"
    if inner == "=":
        return outer
    if inner == "c" or outer == "c":
        return "c"
    if outer == "=":
        return inner
    return "~"


def freeze(t):
    return frozenset(t.items()) if t else frozenset()


def in_order(items):
    """Origins with their forms, in one order whatever the run. The bases of parts are numbered in the order they are met, so where a
    number is given the order must not hang on how a set is laid out in memory: two readings of the same files give the same answer
    to the last byte."""
    return sorted(items, key=repr)


def thaw(t):
    """`freeze` undone, in one order where a part is named."""
    return dict(in_order(t)) if any(isinstance(f, tuple) for _, f in t) else dict(t)


_LOC = re.compile(r" (memory|calldata|storage pointer|storage ref|storage)$")


def _plain(t):
    return _LOC.sub("", t or "")


def _scalar(t):
    """A type that is one value: a number, an address, a flag, a fixed number of bytes. Never a struct, a list or a text."""
    t = _plain(t)
    return bool(t) and "struct " not in t and "[" not in t and not t.startswith(("mapping", "function ", "tuple")) and t not in ("bytes", "string")


def _struct_name(t):
    t = _plain(t)
    m = re.match(r"^struct ([\w.]+)$", t)
    return m.group(1) if m else None


def _fits(a, b):
    """Can what a place of type `a` holds be, whole, what a place of type `b` holds? One value for one value, a struct for
    the same struct, the same type for the same type. An element of a list, or a field of a struct, is never the whole."""
    if _scalar(a) and _scalar(b):
        return True
    if _struct_name(a) is not None and _struct_name(a) == _struct_name(b):
        return True
    return bool(_plain(a)) and _plain(a) == _plain(b)


def _range(f):
    """One limit as the whole numbers it leaves: (lowest, highest), None where it leaves that side open."""
    n, op = f.get("n"), f.get("op")
    if n is None or f.get("other") is not None:
        return None
    return {"==": (n, n), "<=": (None, n), "<": (None, n - 1), ">=": (n, None), ">": (n + 1, None)}.get(op)


def _implied(b, facts):
    """Does one of these facts, about the same value, already say what limit `b` says?"""
    rb = _range(b)
    for f in facts:
        if f["atom"] != b["atom"]:
            continue
        if f.get("op") == b.get("op") and f.get("n") == b.get("n") and f.get("other") == b.get("other") and b.get("op") != "?":
            return True
        rf = _range(f)
        if rb is None or rf is None:
            continue
        lo_ok = rb[0] is None or (rf[0] is not None and rf[0] >= rb[0])
        hi_ok = rb[1] is None or (rf[1] is not None and rf[1] <= rb[1])
        if lo_ok and hi_ok:
            return True
    return False


class Given(frozenset):
    """What a call gave for one parameter and, when it gave a struct built in memory, what it gave for each field of
    it. Without this a struct handed to a function is one value, and every field of it holds everything."""

    def __new__(cls, items, by):
        o = super().__new__(cls, items)
        o.key = frozenset(by)
        o.by = dict(o.key)
        return o

    def __hash__(self):
        return hash((frozenset.__hash__(self), self.key))

    def __eq__(self, other):
        return frozenset.__eq__(self, other) and getattr(other, "key", None) == self.key

    def __ne__(self, other):
        return not self.__eq__(other)


def when_refused(fn, call):
    """What the function does when this low-level call (`to.call{value: x}("")`, `to.send(x)`) is refused. "on": it goes on, because
    every place that reads its yes or no does so without a refusal (an `if` with no refusal in either branch, an event, a line that
    only names it), or nothing keeps it. "stops": the yes or no is asked in a `require`, or in an `if` that refuses. "back": it is only
    given back, or kept in a name: this function goes on, and the reader follows the yes or no itself (an atom `y`) to each line that
    refuses on it. "": it is handed to another function or read any other way, and what is done with it is not known here."""
    def inside(x, test):
        stack = [x]
        while stack:
            y = stack.pop()
            if isinstance(y, list):
                stack.extend(y)
            elif isinstance(y, dict):
                if test(y):
                    return True
                stack.extend(v for v in y.values() if isinstance(v, (dict, list)))
        return False

    me = lambda y: y.get("id") == call.get("id") and y.get("nodeType") == "FunctionCall"
    refuses = lambda y: y.get("nodeType") == "RevertStatement" or y.get("nodeType") == "FunctionCall" and (_unwrap(y.get("expression")) or {}).get("name") in ("require", "assert", "revert") \
        or y.get("nodeType") == "InlineAssembly"
    flag, kept, todo = None, False, [fn.get("body") or {}]
    while todo:                                        # the statement the call stands in
        y = todo.pop()
        if isinstance(y, list):
            todo.extend(y)
        elif isinstance(y, dict):
            k = y.get("nodeType")
            if k == "ExpressionStatement" and me(_unwrap(y.get("expression"))):
                return "on"
            if k == "FunctionCall" and (_unwrap(y.get("expression")) or {}).get("name") in ("require", "assert") and me(_unwrap((y.get("arguments") or [{}])[0])):
                return "stops"
            if k == "VariableDeclarationStatement" and me(_unwrap(y.get("initialValue"))):
                d = (y.get("declarations") or [None])[0]
                flag, kept = (d or {}).get("id"), True
            if k == "ExpressionStatement" and _unwrap(y.get("expression")).get("nodeType") == "Assignment" and me(_unwrap(y["expression"].get("rightHandSide"))):
                left = y["expression"].get("leftHandSide") or {}         # `(done, ) = to.call(data);`: kept in a name of the function
                d = _unwrap((left.get("components") or [None])[0] or {}) if left.get("nodeType") == "TupleExpression" else _unwrap(left)
                if d and d.get("nodeType") != "Identifier":
                    return ""
                flag, kept = (d or {}).get("referencedDeclaration"), True
            todo.extend(v for v in y.values() if isinstance(v, (dict, list)))
    if not kept:
        return ""
    if flag is None:
        return "on"

    names = lambda x: inside(x, lambda y: y.get("nodeType") in ("Identifier", "YulIdentifier") and y.get("referencedDeclaration") == flag)

    def alone(e, op):
        """Does the name decide this condition by itself: `ok`, `!ok`, `ok == false`, or one side of `op`?"""
        e = _unwrap(e) or {}
        if e.get("nodeType") == "BinaryOperation" and e.get("operator") == op:
            return alone(e.get("leftExpression"), op) or alone(e.get("rightExpression"), op)
        while e.get("nodeType") == "UnaryOperation" and e.get("operator") == "!":
            e = _unwrap(e.get("subExpression")) or {}
        if e.get("nodeType") == "BinaryOperation" and e.get("operator") in ("==", "!=") and any((_unwrap(e.get(k)) or {}).get("nodeType") == "Literal" for k in ("leftExpression", "rightExpression")):
            return alone(e.get("leftExpression"), "") or alone(e.get("rightExpression"), "")
        return e.get("nodeType") == "Identifier" and e.get("referencedDeclaration") == flag

    def asked(y):
        """Does every run that made the call come to a refusal on this name alone? One that stands under another question is not
        said to: `if (strict) require(ok)`."""
        for z in (y or {}).get("statements") or []:
            k, x = z.get("nodeType"), _unwrap(z.get("expression")) or {}
            if k == "ExpressionStatement" and x.get("nodeType") == "FunctionCall" and (_unwrap(x.get("expression")) or {}).get("name") in ("require", "assert") and alone((x.get("arguments") or [{}])[0], "&&") \
                    or k == "IfStatement" and alone(z.get("condition"), "||") and inside([z.get("trueBody"), z.get("falseBody")], refuses) \
                    or k in ("Block", "UncheckedBlock") and asked(z):
                return True
            if k in ("IfStatement", "ForStatement", "WhileStatement", "DoWhileStatement"):
                if any(inside(w, me) and asked(w if "statements" in w else {"statements": [w]}) for w in (z.get("trueBody"), z.get("falseBody"), z.get("body")) if w):
                    return True
        return False

    def held(y):
        """Is the name read below here in a way that may refuse?"""
        if isinstance(y, list):
            return any(held(z) for z in y)
        if not isinstance(y, dict):
            return False
        k = y.get("nodeType")
        if k == "IfStatement" and names(y.get("condition")):
            return inside([y.get("trueBody"), y.get("falseBody")], refuses) or inside([y.get("trueBody"), y.get("falseBody")], lambda z: z.get("nodeType") == "Return" and z.get("expression")) \
                or held(y.get("trueBody")) or held(y.get("falseBody"))
        if k == "EmitStatement" or k == "ExpressionStatement" and _unwrap(y.get("expression")).get("nodeType") == "Identifier":
            return False
        if k == "Identifier" and y.get("referencedDeclaration") == flag or k == "InlineAssembly" and names(y.get("externalReferences") or []):
            return True
        return any(held(v) for v in y.values() if isinstance(v, (dict, list)))
    def passed(y):
        """Is the name read here in any way but as a part of what is given back, or of what another name of this function takes?"""
        if isinstance(y, list):
            return any(passed(z) for z in y)
        if not isinstance(y, dict):
            return False
        k, x = y.get("nodeType"), _unwrap(y.get("expression")) or {}
        plain = lambda e: not inside(e, lambda z: z.get("nodeType") == "FunctionCall" and z.get("kind") != "typeConversion" and names(z.get("arguments") or []))
        if k == "Return" and names(x):
            return not plain(x)
        if k == "ExpressionStatement" and x.get("nodeType") == "Assignment" and names(x.get("rightHandSide") or {}):
            return (_unwrap(x.get("leftHandSide")) or {}).get("nodeType") != "Identifier" or not plain(x["rightHandSide"])
        if k == "EmitStatement" or k == "ExpressionStatement" and x.get("nodeType") == "Identifier":
            return False
        if k == "ExpressionStatement" and x.get("nodeType") == "Assignment" and me(_unwrap(x.get("rightHandSide"))):
            return False                                                 # where the call itself puts it
        if k == "Identifier" and y.get("referencedDeclaration") == flag or k == "InlineAssembly" and names(y.get("externalReferences") or []):
            return True
        return any(passed(v) for v in y.values() if isinstance(v, (dict, list)))

    body = fn.get("body") or {}
    given = flag in [p.get("id") for p in (fn.get("returnParameters") or {}).get("parameters") or []]
    return "stops" if asked(body) else "back" if (given or held(body)) and not passed(body) else "" if held(body) else "on"


def _walk_yul(node, out):
    if isinstance(node, dict):
        if node.get("nodeType") == "YulFunctionCall":
            out.add((node.get("functionName") or {}).get("name", ""))
        for v in node.values():
            if isinstance(v, (dict, list)):
                _walk_yul(v, out)
    elif isinstance(node, list):
        for v in node:
            _walk_yul(v, out)


def _has(node, kinds):
    """Does this statement hold a statement of one of these kinds (not inside a nested function)?"""
    if isinstance(node, dict):
        if node.get("nodeType") in kinds:
            return True
        return any(_has(v, kinds) for k, v in node.items() if isinstance(v, (dict, list)) and k != "documentation")
    if isinstance(node, list):
        return any(_has(v, kinds) for v in node)
    return False


def _calls(node):
    """Does this expression call a function (a change of type is not a call)?"""
    if isinstance(node, dict):
        if node.get("nodeType") == "FunctionCall" and node.get("kind") != "typeConversion":
            return True
        return any(_calls(v) for v in node.values() if isinstance(v, (dict, list)))
    if isinstance(node, list):
        return any(_calls(v) for v in node)
    return False


def _refuses(st):
    """Does this statement do nothing but refuse: `revert X();`, `revert("…")`, a block of those?"""
    if not isinstance(st, dict):
        return False
    k = st.get("nodeType")
    if k == "RevertStatement":
        return True
    if k == "Block":
        ss = st.get("statements") or []
        return bool(ss) and all(_refuses(s) for s in ss)
    if k == "ExpressionStatement":
        e = _unwrap(st.get("expression"))
        x = _unwrap(e.get("expression")) if e.get("nodeType") == "FunctionCall" else {}
        return x.get("nodeType") == "Identifier" and x.get("name") == "revert"
    return False


def _still(E, fresh):
    """Of the stored places known to equal something else where a function was called, the ones that still do at one of its lines
    (`fresh`: the places its body wrote before that line, None when any place may have changed)."""
    return tuple(x for x in E if x[0] not in fresh) if E and fresh is not None else ()


def _leaves(st):
    """Does this statement always leave the lines under it: a `return`, a refusal, the next turn of a loop?"""
    if not isinstance(st, dict):
        return False
    k = st.get("nodeType")
    if k == "Block":
        return any(_leaves(x) for x in st.get("statements") or [])
    if k == "IfStatement":
        return _leaves(st.get("trueBody")) and _leaves(st.get("falseBody"))
    return k in ("Return", "Continue", "Break") or _refuses(st)


class Summary:
    """What one function does, in terms of its own parameters."""
    __slots__ = ("fid", "params", "ret", "retf", "sinks", "calls", "lost", "busy", "proved", "outs", "puts", "mixed")

    def __init__(self, fid):
        self.fid, self.params, self.ret, self.sinks, self.calls, self.lost, self.busy = fid, [], [], [], [], [], True
        self.proved = []                # the limits on its own parameters that hold whenever the function hands back
        self.retf = []                  # for each value handed back: what each field of a struct built in memory holds
        self.outs = False               # it makes a call that can write, to code outside: any stored place may have changed after it
        self.puts = set()               # the stored places it writes, the ones written by the functions it runs included
        self.mixed = False              # it reads a stored value of this project at another address, which may be a second copy of it


class Follow:
    def __init__(self, functions, variables, decls, nodes, place, is_caller, own_entry, impls, mul_div, entry_structs, asts,
                 points=None, passed=None, hands_back=None):
        self.functions, self.variables, self.decls, self.nodes = functions, variables, decls, nodes
        self.points, self.passed, self.hands_back = points or {}, passed or {}, hands_back or {}
        self.soft = {}                  # a place known only by the function that hands its pointer -> its name
        self.place, self.is_caller, self.own_entry, self.impls, self.mul_div = place, is_caller, own_entry, impls, mul_div
        self.summaries = {}
        self._ptypes = {}
        self.bases = []                 # a base of a part, as its function names it: {"key", "text", "taint", "scale", "param", "fn", "line"}
        self.never = lambda did: False  # is this function proved never to return (flow.never_returns)? The indexer hands its own proof
        self.alone = {}                 # a contract no other contract of the project inherits -> itself and its bases
        self.rbases, self._rbase = [], {}   # the same once the caller's values are known
        self.lost = []                  # the lines this module could not follow
        self._holders = self._built = None
        self.picks = {}                 # a line -> the stored values that picked for which address it runs
        self.fresh = {}                 # a line -> the stored places its body wrote before it; None: any of them may hold something else
        self.fields, self.entry_fields = {}, set()
        for i, d in decls.items():
            if d.get("kind") == "field":
                self.fields.setdefault(d.get("of"), []).append(i)
                if d.get("of") in entry_structs:
                    self.entry_fields.add(i)
        self.over = {}                  # a function -> the functions that replace it
        for i, r in functions.items():
            for b in (r.get("overrides") or []) if r.get("where") != "test" else []:       # a stand-in of the tests is deployed nowhere
                self.over.setdefault(b, set()).add(i)
        self.consts = {}                # a constant -> the tree of its value
        for ast in asts:
            self._constants(ast)
        self._const_seen = {}
        # walking
        self.ctx, self.ctx_sinks, self.ctx_kids, self.reach = {}, [], [], {}
        self.resolved, self._resolved = [], {}
        self.alike = {}                 # a call only a key can make -> what it does that anybody can do as well
        self.overflow = False

    # ───────────────────────────────────────────────────────────── constants ──
    def _constants(self, node):
        if isinstance(node, dict):
            k = node.get("nodeType")
            if k == "VariableDeclaration" and node.get("constant") and isinstance(node.get("value"), dict):
                self.consts[node["id"]] = node["value"]
            if k in ("SourceUnit", "ContractDefinition"):
                for v in node.get("nodes", []):
                    self._constants(v)

    def number(self, e, depth=0):
        """The number an expression is at every call (a literal, a constant, sums and products of those), or None."""
        e = flow.bare(e or {})
        m = re.match(r"^int_const (-?\d+)$", _type(e))
        if m:
            return int(m.group(1))
        k = e.get("nodeType")
        if k in ("Identifier", "MemberAccess") and e.get("referencedDeclaration") in self.consts and depth < 12:
            return self.number(self.consts[e["referencedDeclaration"]], depth + 1)
        if k == "BinaryOperation" and depth < 12:
            a, b = self.number(e.get("leftExpression"), depth + 1), self.number(e.get("rightExpression"), depth + 1)
            if a is None or b is None:
                return None
            op = e.get("operator")
            try:
                if op == "+":
                    return a + b
                if op == "-":
                    return a - b
                if op == "*":
                    return a * b
                if op == "/" and b:
                    return a // b
                if op == "**" and 0 <= b <= 256:
                    return a ** b
                if op == "<<" and 0 <= b <= 256:
                    return a << b
            except (OverflowError, ValueError):
                return None
        if k == "FunctionCall" and e.get("kind") == "functionCall":       # type(uint64).max
            return None
        if k == "MemberAccess" and e.get("memberName") in ("max", "min"):
            t = re.match(r"^type\((u?)int(\d+)\)$", _type(e.get("expression")))
            if t:
                bits = int(t.group(2))
                if e["memberName"] == "max":
                    return 2 ** (bits - (0 if t.group(1) else 1)) - 1
                return 0 if t.group(1) else -(2 ** (bits - 1))
        return None

    # ───────────────────────────────────────────────────────────── stored places ──
    def roots(self, e, seen=()):
        """The stored places an expression can name. A field on the way names it (every entry of a struct's field is
        one place). Else the variable at its root: a state variable; for a pointer, what it was pointed at and what
        callers pass for it. A pointer a function builds in assembly is named by that function: every read and write
        through it meets there, and the place is marked as known that way only (`soft`), because two functions could
        build the same slot."""
        x = _unwrap(e)
        for _ in range(24):
            nt = x.get("nodeType")
            if nt == "MemberAccess":
                d = self.decls.get(x.get("referencedDeclaration"))
                if d and d.get("kind") == "field":
                    return {x["referencedDeclaration"]}
                x = _unwrap(x.get("expression") or {})
            elif nt in ("IndexAccess", "IndexRangeAccess"):
                x = _unwrap(x.get("baseExpression") or {})
            else:
                break
        nt = x.get("nodeType")
        if nt == "Identifier":
            d = x.get("referencedDeclaration")
            v = self.variables.get(d)
            if v is None:
                return set()
            if v["state"]:
                return {d}
            if d in seen or len(seen) > 8:
                return set()
            out = set()
            for p in list(self.points.get(d, [])) + list(self.passed.get(d, [])):
                if isinstance(p, dict):
                    out |= self.roots(p, seen + (d,))
            return out
        if nt == "FunctionCall" and x.get("kind") == "functionCall":
            c = _unwrap(x.get("expression"))
            ref = c.get("referencedDeclaration")
            if ref is None or ref in seen or len(seen) > 8:
                return set()
            named, given = self.hands_back.get(ref, (None, []))
            out = set()
            if named is not None:
                out |= self.roots({"nodeType": "Identifier", "referencedDeclaration": named}, seen + (ref,))
            for g in given or []:
                if isinstance(g, dict):
                    out |= self.roots(g, seen + (ref,))
            if not out and ref in self.functions:
                out = {-ref}
                self.soft[-ref] = "what `" + self.functions[ref]["short"] + "()` points at"
            return out
        return set()

    # ───────────────────────────────────────────────────────────── structs ──
    def all_fields(self, type_string, depth=0):
        m = re.search(r"struct ([\w.]+)", type_string or "")
        if not m or depth > 6:
            return []
        out = []
        for i in self.fields.get(m.group(1), []):
            out.append(i)
            t = self.decls[i].get("type", "")
            if "struct " in t and not t.startswith("mapping"):
                out += self.all_fields(t, depth + 1)
        return out

    def only_field(self, taint, fd, type_string):
        """Of what a whole struct holds, what one of its fields holds: the other fields' stored values fall away, and a
        parameter is narrowed to that field of it."""
        sib = set(self.all_fields(type_string))
        d = self.decls.get(fd) or {}
        keep = {fd} | set(self.all_fields(d.get("type", "")) if "struct " in d.get("type", "") else [])
        out = {}
        for a, f in taint.items():
            if a[0] == "s" and a[1] in sib and a[1] not in keep:
                continue
            _add(out, (a[0], a[1], fd) if a[0] == "p" and len(a) == 2 else a, f)
        return out

    def narrowed(self, items, atom, by=None):
        """What the caller gave for a parameter, cut to the field the function reads of it."""
        if len(atom) == 2:
            return items
        if by is None:
            by = getattr(items, "by", None)
        if by is not None and atom[2] in by:
            got = by[atom[2]]
            return list(got.items()) if isinstance(got, dict) else list(got)
        d = self.decls.get(atom[2]) or {}
        sib = set(self.fields.get(d.get("of"), []))
        keep = {atom[2]} | set(self.all_fields(d.get("type", "")) if "struct " in d.get("type", "") else [])
        return [(a, f) for a, f in items if not (a[0] == "s" and a[1] in sib and a[1] not in keep)]

    def lone(self, key):
        """Does this stored value stand once in a contract? A value of its own, or a field of a struct that is kept in one place.
        An entry of a mapping or of a list, and a field of a struct kept in two places, share one name between several values."""
        if self._holders is None:
            self._holders, self._built = {}, {}
            for i, t in [(i, v.get("type", "")) for i, v in self.variables.items() if v.get("state")] \
                    + [(i, d.get("type", "")) for i, d in self.decls.items() if d.get("kind") == "field"]:
                for name in re.findall(r"struct ([\w.]+)", t):
                    self._holders.setdefault(name, []).append((i, _struct_name(t) == name))
            for fid, (node, _) in self.nodes.items():       # a pointer placed in assembly: which struct, and in how many functions
                for a in samekey._all(node, ("InlineAssembly",)):
                    for r in a.get("externalReferences") or []:
                        name = _struct_name((self.variables.get(r.get("declaration")) or {}).get("type", "")) if r.get("isSlot") else None
                        if name:
                            asked = bool((node.get("parameters") or {}).get("parameters"))
                            self._built.setdefault(name, set()).add((fid, asked))
        seen = set()
        while key not in seen:
            seen.add(key)
            if (self.variables.get(key) or {}).get("state"):
                t = self.variables[key].get("type", "")
                return not t.startswith("mapping") and "[" not in t
            of = (self.decls.get(key) or {}).get("of")
            if of is None:
                return False
            holds, built = self._holders.get(of, []), self._built.get(of, set())
            if not holds:
                return len(built) == 1 and not next(iter(built))[1]
            if len(holds) > 1 or not holds[0][1] or built:
                return False
            key = holds[0][0]
        return False

    # ───────────────────────────────────────────────────────────── one function ──
    def summary(self, fid):
        s = self.summaries.get(fid)
        if s is not None:
            return s
        s = self.summaries[fid] = Summary(fid)
        node, f = self.nodes[fid]
        s.params = [p["id"] for p in (node.get("parameters") or {}).get("parameters", [])]
        _Walk(self, s, node, f).run()
        s.busy = False
        return s

    def targets(self, ref):
        """The bodies a call of this declaration can run inside the project."""
        out, seen, todo = [], set(), [ref]
        while todo:
            x = todo.pop()
            if x in seen:
                continue
            seen.add(x)
            if x in self.nodes:
                out.append(x)
            todo += list(self.over.get(x, ()))
            todo += [i for i in self.impls.get(x, []) if i in self.nodes]
        return out

    def stand_ins(self, ref):
        """The bodies a call inside one contract can run: the one it names, and every one a contract that inherits writes in its place."""
        out, todo = [], [ref]
        while todo:
            x = todo.pop()
            if x in self.nodes and x not in out:
                out.append(x)
                todo += sorted(self.over.get(x, ()))
        return out

    # ───────────────────────────────────────────────────────────── every entry point ──
    def subst(self, taint, P, far, E=()):
        """What a line holds, said with what the caller gave. `E`: the stored places that are known to equal something else where
        this call was made (`if (asset == feeToken) _burn(x);`, with `_burn` reading `feeToken` itself)."""
        out = {}
        for a, f in taint.items():
            same = next((t for k, t in E if a == ("s", k)), None)
            if same is not None:
                for a2, f2 in same:
                    g = compose(f2, f, a2)
                    _add(out, a2, self._res_form(g, P, far) if g is f else g)
            elif a[0] == "y":
                for a2, f2 in self.subst({a[1:]: "="}, P, far, E).items():
                    if f2 not in ("c", "z"):
                        _add(out, ("y",) + a2, f)
            elif a[0] == "p":
                src = self.narrowed(P[a[1]] if a[1] < len(P) else (), a)
                for a2, f2 in src:
                    g = compose(f2, f, a2)
                    _add(out, a2, self._res_form(g, P, far) if g is f else g)
            elif a == CALLER and far:
                _add(out, THIS, f)
            else:
                _add(out, a, self._res_form(f, P, far))
        return out

    def _res_form(self, f, P, far):
        """A part or a rest named by its function becomes one named with what the caller gave."""
        if isinstance(f, tuple) and f[0] in ("part", "rest"):
            b = self.bases[f[1]]
            key = (f[1], freeze(self.subst(b["taint"], P, far)))
            n = self._rbase.get(key)
            if n is None:
                n = self._rbase[key] = len(self.rbases)
                self.rbases.append(dict(b, taint=dict(key[1]), of=f[1]))
            return ("Part" if f[0] == "part" else "Rest", n)
        return f

    def ptypes(self, fid):
        got = self._ptypes.get(fid)
        if got is None:
            node = self.nodes[fid][0]
            got = self._ptypes[fid] = [_type(p) for p in (node.get("parameters") or {}).get("parameters", [])]
        return got

    def origin(self, fid, atom, O, want, far=False):
        """The ONE place a value comes from, said from the entry point: an argument of it (`("arg", 2)`), one field of a
        struct argument (`("arg", 2, field)`), a stored value. `O` holds that place for each parameter of the function
        being read. None when the value is not exactly one such place: an element of a list, a field below the first, a
        parameter that was given a sum. A limit and a write meet only on the same place: a limit checked on one field of a
        struct says nothing about another field of it."""
        if atom[0] != "p":
            return THIS if (atom == CALLER and far) else atom
        i = atom[1]
        base = O[i] if i < len(O) else None
        if base is None:
            return None
        types = self.ptypes(fid)
        mine = types[i] if i < len(types) else ""
        if len(atom) == 2:
            return base if (not want or _fits(mine, want)) else None
        if base[0] != "arg":
            return None
        ft = (self.decls.get(atom[2]) or {}).get("type", "")
        if not ft or (want and not _fits(ft, want)) or not (_scalar(ft) or _struct_name(ft)):
            return None
        return base + (atom[2],)

    def _one(self, taint):
        """The one value an expression holds exactly, or None: (the atom)."""
        data = [(a, f) for a, f in (taint or {}).items() if f not in ("c", "z")]
        if len(data) != 1 or data[0][1] != "=":
            return None
        return data[0][0]

    def _handed(self, e, a):
        """The type of what an entry point is handed: one parameter, or one field of a struct it is given."""
        types = self.ptypes(e)
        return str((self.decls.get(a[2]) or {}).get("type") or "") if len(a) > 2 else types[a[1]] if a[1] < len(types) else ""

    def _value_origin(self, fid, sk, O, far):
        """Where the value a line stores comes from, when it is exactly one place."""
        atom = self._one(sk["roles"].get("value"))
        if atom is None or atom[0] != "p":
            return None
        key = sk.get("key")
        d = self.decls.get(key) or self.variables.get(key) or {}
        got = self.origin(fid, atom, O, sk.get("vty") or "?", far)      # the type of the very place written (an entry of a mapping, a field)
        if got is None and len(atom) == 2 and atom[1] < len(O) and O[atom[1]] is not None and O[atom[1]][0] == "arg":
            # a struct handed whole to the same struct kept in storage: each field stored is that field of what was given
            types = self.ptypes(fid)
            mine = _struct_name(types[atom[1]]) if atom[1] < len(types) else None
            if mine is not None and d.get("of") == mine:
                return O[atom[1]] + (key,)
        return got

    def _ctx(self, fid, P, C, far, B, O=None, Z=(), H="", E=(), K=()):
        """`Z`: for each parameter, 0 when the call hands a zero in, 1 when what it hands in is not zero, None when that is not known.
        `H`: the contract whose code runs, when it is one nothing inherits (`alone`): no sister contract's code runs in it."""
        if O is None:
            O = tuple(None for _ in P)
        runs = lambda when: all(i >= len(Z) or Z[i] is None or (Z[i] == 0) == zero for i, zero in when or ())
        key = (fid, P, C, far, B, O, Z, H, E, K)
        n = self.ctx.get(key)
        if n is not None:
            return n
        n = self.ctx[key] = len(self.ctx_sinks)
        self.ctx_sinks.append([])
        self.ctx_kids.append([])
        if n > LIMIT:
            self.overflow = True
            return n
        s = self.summary(fid)
        Cd = dict(C)
        for sk in s.sinks:
            if not runs(sk.get("when")):
                continue                               # what this call hands in never takes the branch this line stands in
            roles, explicit = {}, set()
            for name, t in sk["roles"].items():
                r = self.subst(t, P, far, _still(E, self.fresh.get(sk["id"])))
                roles[name] = r
                explicit |= set(r)
            extra = {a: f for a, f in Cd.items() if a not in explicit}
            if extra:
                roles["ctrl"] = join(roles.get("ctrl"), extra)
            told = {a[1:]: "=" for a in roles.pop("asked", None) or {} if a[0] == "y"}
            if any(a[0] == "s" for a in told):
                roles["refused"] = {a: f for a, f in told.items() if a[0] == "s"}
            about = join(roles.get("cond" if sk["k"] == "gate" else "target"), told) if sk["k"] in ("extcall", "pay", "pull", "delegate", "gate") else None
            if about:                                  # the address this line asks something of is the one a stored value picked
                own = {k: "=" for k, t in K + self._picks(self.picks.get(sk["id"]), P, far) if any(f == "=" and about.get(a) in ("=", "~") for a, f in t)}
                if own:
                    roles["picks"] = {("s", k): "=" for k in own}
            bounds = B | frozenset(self._bounds(fid, sk.get("checks"), P, far, O))
            vo = self._value_origin(fid, sk, O, far) if sk["k"] == "write" else None
            direct, low = None, frozenset()
            if sk["k"] == "gate" and sk.get("direct") is not None:
                placed = lambda atoms: frozenset(a[1] for a in (a if a[0] == "s" else self.origin(fid, tuple(a), O, "", far) for a in atoms)
                                                 if a is not None and a[0] == "s" and len(a) == 2)
                direct = placed(sk["direct"])
                low = placed(sk["sides"][0]) - placed(sk["sides"][1])
            rk = (sk["id"], tuple(sorted((k, freeze(v)) for k, v in roles.items() if v)), bounds if sk["k"] == "write" else frozenset(), vo, direct, low)
            i = self._resolved.get(rk)
            if i is None:
                i = self._resolved[rk] = len(self.resolved)
                self.resolved.append({"site": sk, "roles": roles, "bounds": bounds, "entries": set(), "vo": vo, "direct": direct, "low": low, "in": set()})
            self.ctx_sinks[n].append(i)
            self.resolved[i]["in"].add(n)
        for c in s.calls:
            if not runs(c.get("when")):
                continue
            here = _still(E, c.get("fresh"))
            args = [self.subst(a, P, far, here) for a in c["args"]]
            down = () if c["far"] else tuple(sorted(dict(list(here) + [(k, freeze(self.subst(thaw(t), P, far, here))) for k, t in c.get("same") or ()]).items(), key=lambda x: x[0]))
            ks = tuple(sorted(set(K + self._picks(c.get("picks"), P, far)), key=repr))
            explicit = set()
            for a in args:
                explicit |= set(a)
            cc = join(ctrl(self.subst(c["ctrl"], P, far)), Cd)
            cc = {a: f for a, f in cc.items() if a not in explicit}
            b2 = B | frozenset(self._bounds(fid, c.get("checks"), P, far, O))
            zs = tuple(z if not isinstance(z, tuple) else 1 if z[1] else Z[z[0]] if z[0] < len(Z) else None for z in c.get("zero") or ())
            for t in c["to"]:
                f = self.functions.get(t) or {}
                if H and not c["far"] and f.get("contractKind") == "contract" and f.get("contract") not in self.alone[H]:
                    continue
                want = len(self.summary(t).params)
                fl = c.get("fields") or ()
                pa = tuple((self._given(args[i], fl[i] if i < len(fl) else None, P, far) if i < len(args) else frozenset()) for i in range(want))
                tt = self.ptypes(t)
                oa = []
                for i in range(want):
                    atom = self._one(c["args"][i]) if i < len(c["args"]) else None
                    oa.append(None if atom is None or i >= len(tt) else self.origin(fid, atom, O, tt[i], far))
                self.ctx_kids[n].append(self._ctx(t, pa, freeze(cc), far or c["far"], b2, tuple(oa), zs if len(zs) == want else (), "" if c["far"] else H, down, ks))
        return n

    def _picks(self, picks, P, far):
        return tuple((k, freeze(self.subst(thaw(t), P, far))) for k, t in picks or ())

    def _given(self, arg, fields, P, far):
        """One argument as its function receives it: the whole and, of a struct built in memory, each field."""
        if not fields:
            return freeze(arg)
        return Given(arg.items(), [(fd, freeze(self.subst(t, P, far))) for fd, t in fields.items()])

    def _bounds(self, fid, checks, P, far, O):
        """The limits that hold where a line stands, each on the one place its value comes from (`origin`)."""
        out = []
        for ck in checks or ():
            atom = ck["atom"]
            if atom[0] == "p":
                a = self.origin(fid, atom, O, ck.get("ty") or "", far)
                if a is None:
                    continue
            else:
                t = self.subst({atom: "="}, P, far)
                if len(t) != 1 or next(iter(t.values())) != "=":
                    continue
                a = next(iter(t))
            other = ck.get("other")
            if other is not None:
                if other[0] == "p":
                    other = self.origin(fid, other, O, ck.get("oty") or "", far) or ("?",)
                else:
                    o = self.subst({other: "="}, P, far)
                    other = next(iter(o)) if len(o) == 1 and next(iter(o.values())) == "=" else ("?",)
            out.append((a, ck["op"], ck.get("n"), other, ck["text"], ck["file"], ck["line"]))
        return out

    def _held(self, r, args):
        """The limits that hold on the value a line stores. A limit read as a number counts on the very place the value comes
        from and on no other. A check that was not read (`?`) counts when it asks about that place or about the struct it is a
        field of. When the place of the value is not known (an element of a list), a check on a part of the same argument is
        kept as a check whose reach was not followed (`~`): nobody then says that no line limits the value."""
        vo, out = r.get("vo"), []
        for b in sorted(r["bounds"], key=lambda b: (b[5], b[6], repr(b))):
            if b[0][0] != "arg":
                continue
            if vo is not None:
                if b[0] == vo or (b[1] in ("?", "@") and b[0] == vo[:len(b[0])]):
                    out.append(b)
            elif args and b[0][1] == args[0]:
                out.append(b if b[1] in ("?", "@") else (b[0], "~", None, None) + tuple(b[4:]))
        return out

    def enter(self, fid):
        """Walk one entry point with what its caller gives. Returns the lines its call can reach."""
        s = self.summary(fid)
        P = tuple(frozenset({(("arg", i), "=")}) for i in range(len(s.params)))
        root = self._ctx(fid, P, frozenset(), False, frozenset(), tuple(("arg", i) for i in range(len(s.params))),
                         H=(self.functions.get(fid) or {}).get("contract") if (self.functions.get(fid) or {}).get("contract") in self.alone else "")
        seen, todo, out = set(), [root], set()
        while todo:
            x = todo.pop()
            if x in seen:
                continue
            seen.add(x)
            out.update(self.ctx_sinks[x])
            todo += self.ctx_kids[x]
        for i in out:
            self.resolved[i]["entries"].add(fid)
        self.reach[fid] = seen
        return out


    # ───────────────────────────────────────────────────────────── the result ──
    def order(self):
        """Every function with a body, the ones it calls first, so that reading one seldom has to stop to read another."""
        seen, out = set(), []
        for start in self.nodes:
            if start in seen:
                continue
            seen.add(start)
            stack = [(start, iter(self._callees(start)))]
            while stack:
                x, it = stack[-1]
                nxt = next((c for c in it if c not in seen), None)
                if nxt is None:
                    out.append(x)
                    stack.pop()
                else:
                    seen.add(nxt)
                    stack.append((nxt, iter(self._callees(nxt))))
        return out

    def _callees(self, fid):
        out = []
        for c in (self.functions.get(fid) or {}).get("calls") or []:
            out += self.targets(c.get("to"))
        return out

    def name_of_key(self, i):
        if i in self.soft:
            return self.soft[i]
        d = self.decls.get(i) or {}
        v = self.variables.get(i) or {}
        return (d.get("struct") + "." if d.get("struct") else "") + (d.get("name") or v.get("name") or "?")

    def grown(self, key):
        """Every place that writes one stored value: the calls that reach it, and how the amount written comes from what they
        are given. Asked after `finish`, for a counter a key-only call is paid out of."""
        out = []
        others = [r for r in self.resolved if r["site"]["k"] == "write" and r["site"]["how"] == "add" and r["site"]["key"] != key and r["entries"]]
        for r in self.resolved:
            sk = r["site"]
            if sk["k"] == "write" and sk["key"] == key and r["entries"]:
                shared = {a for a, f in (r["roles"].get("value") or {}).items() if isinstance(f, tuple) and a[0] != "s"}
                # the same call adds the whole of that amount somewhere else: a share put here was then not taken out of it
                twice = sorted({o["site"]["key"] for o in others if o["entries"] & r["entries"]
                                for a, f in (o["roles"].get("value") or {}).items() if a in shared and f == "="})
                out.append({"entries": sorted(e for e in r["entries"] if sk["fn"] not in self.alike.get(e, ())), "op": sk["how"], "const": sk.get("const", ""), "file": sk["file"], "line": sk["line"], "text": sk["text"], "twice": twice,
                            "value": [[list(a), list(f) if isinstance(f, tuple) else f] for a, f in sorted((r["roles"].get("value") or {}).items(), key=lambda x: str(x[0]))]})
        return out

    def sums(self, writes):
        """Does this call, at this line, only make the number larger? `kept += amount` does where the compiler checks it. Inside
        `unchecked` a sum can wrap to a small number: it cannot when the same run of the same function also adds the same amount,
        checked, to ONE counter that is only ever added to and taken from, and is taken from only where the same number is written as
        well. That counter then holds at least as much as every entry it counts, and it refuses first."""
        wrote = {k: set().union(*(self.resolved[i]["entries"] for i in ws)) for k, ws in writes.items()}

        def counter(k, key):
            ws = [self.resolved[i] for i in writes.get(k, ()) if self.resolved[i]["entries"]]
            return k != key and all(w["site"]["how"] in ("add", "sub") and not w["roles"].get("keys") and (w["site"]["how"] == "add" or w["entries"] <= wrote[key]) for w in ws)

        def beside(n, sk):
            return any(o["k"] == "write" and o["how"] == "add" and not o.get("wraps") and o.get("puts") == sk["puts"] and counter(o["key"], sk["key"])
                       for o in (self.resolved[j]["site"] for j in self.ctx_sinks[n]))

        def raises(i, e):
            r = self.resolved[i]
            sk = r["site"]
            runs = r["in"] & self.reach.get(e, set())
            return sk["how"] == "add" and (not sk.get("wraps") or sk.get("puts") is not None and bool(runs) and all(beside(n, sk) for n in runs))
        return raises

    def finish(self, entries, ctors, audience):
        """Walk every entry point and every constructor, then say, for each stored value an entry point that is not open
        to everybody can write: who writes it, within which limits, and every place that reads it or a value made from
        it. `audience(fid)` says who may call an entry point."""
        for fid in self.order():
            self.summary(fid)
        ctor = set(ctors)
        for fid in list(entries) + list(ctors):
            if fid in self.nodes:
                self.enter(fid)
        for r in self.resolved:
            if r["site"]["k"] == "answer":             # what a view hands back counts where the view is what was called
                r["entries"] &= {r["site"]["fn"]}
        live = [(i, r) for i, r in enumerate(self.resolved) if r["entries"]]
        writes, edges, turns, same = {}, {}, {}, {}
        for i, r in live:
            sk = r["site"]
            if sk["k"] != "write":
                continue
            writes.setdefault(sk["key"], []).append(i)
            for role in ("value", "ctrl"):
                for a, f in (r["roles"].get(role) or {}).items():
                    if a[0] != "s" or a[1] == sk["key"] or f == "z":
                        continue
                    if sk["how"] in ("add", "sub") and (isinstance(f, tuple) or f == "c" or role == "ctrl"):
                        continue                       # an amount put on a pile or taken off it: the pile is where it goes, not what it is
                    if f == "c" or role == "ctrl":
                        turns.setdefault(a[1], {}).setdefault(sk["key"], i)   # a place set one way or another by a switch
                    else:
                        edges.setdefault(a[1], set()).add(sk["key"])
                        if sk["how"] == "set" and role == "value" and f == "=":
                            same.setdefault(a[1], set()).add(sk["key"])   # the place takes the value itself, unchanged
        who = {fid: ("deploy" if fid in ctor else audience(fid)) for fid in list(entries) + list(ctors)}
        # what a key's call does that anybody can do as well (`alike.py`) is nobody's power: neither what it writes there nor what it calls
        self.alike = alike.run(self.nodes, who, self.targets, self._callees)
        anybody = lambda e, r: r["site"]["fn"] in self.alike.get(e, ())
        adds = self.sums(writes)
        everybody = {(r["site"]["fn"], r["site"]["line"]) for ws in writes.values() for r in (self.resolved[i] for i in ws) if any(who.get(x, "anyone") in ("anyone", "own") for x in r["entries"])}
        # the values an entry point that is not open to everybody can write
        sources = {}
        for key, ws in writes.items():
            for i in ws:
                r = self.resolved[i]
                val = {a: f for a, f in (r["roles"].get("value") or {}).items()}
                given = [a for a, f in val.items() if a[0] == "arg" and f in ("=", "~")]
                for e in r["entries"]:
                    kind = who.get(e, "anyone")
                    if kind not in ("key", "unknown", "own") or anybody(e, r):
                        continue                       # open to everybody, the deployment, another contract: nobody's key
                    if kind == "own" and not (r["site"]["how"] in ("set", "mix") and (given or (not val and r["site"].get("const") in ("true", "false")))):
                        continue                       # the holder of one entry: what the holder sets, not the bookkeeping of amounts
                    sources.setdefault(key, {})[(i, e)] = kind

        def closure(starts, skip=(), over=None):
            seen, todo = set(), list(starts)
            while todo:
                x = todo.pop()
                for y in (edges if over is None else over).get(x, ()):
                    if y not in seen and y not in skip:
                        seen.add(y)
                        todo.append(y)
            return seen

        by_atom, asked = {}, {}
        for i, r in live:
            if r["site"]["k"] == "empty":               # a question about a value, and no use of it
                for a in r["roles"].get("a") or {}:
                    if a[0] == "s":
                        asked.setdefault(a[1], []).append({"file": r["site"]["file"], "line": r["site"]["line"], "text": r["site"]["text"], "entries": sorted(r["entries"])})
                continue
            for role, t in r["roles"].items():
                for a in t:
                    if a[0] == "s":
                        by_atom.setdefault(a[1], set()).add(i)
        out_sinks, keep = {}, set()
        values = {}
        for key, ws in sources.items():
            near = closure([key], (key,))
            copies = closure([key], (key,), same)      # the places that take this value itself; every other place holds an amount worked out from it
            # one switch deep: the places this value, or a value made from it, sets one way or another, and what is made from those
            first = {}
            for x in [key] + sorted(near):
                for y, i in turns.get(x, {}).items():
                    if y != key and y not in near:
                        first.setdefault(y, i)
            far = (set(first) | closure(list(first), (key,))) - near - {key}
            left = {}
            for x in sorted(far):                      # a second switch is not followed: its line is said
                for y, i in turns.get(x, {}).items():
                    if y != key and y not in near and y not in far:
                        left.setdefault(i, y)
            uses, cut = [], False
            for k2, through in [(key, False)] + [(x, False) for x in sorted(near)] + [(x, True) for x in sorted(far)]:
                for i in sorted(by_atom.get(k2, ())):
                    r = self.resolved[i]
                    for role, t in r["roles"].items():
                        f = t.get(("s", k2))
                        if f is None:
                            continue
                        if len(uses) >= 4000:
                            cut = True
                            break
                        u = {"sink": i, "role": role, "form": list(f) if isinstance(f, tuple) else f, "via": k2 if k2 != key else None}
                        if through:
                            u["switch"] = True
                        elif k2 != key and k2 not in copies:
                            u["made"] = True
                        uses.append(u)
                        keep.add(i)
            writers = []
            for (i, e), kind in sorted(ws.items()):
                r = self.resolved[i]
                sk = r["site"]
                val = r["roles"].get("value") or {}
                args = [a[1] for a, f in val.items() if a[0] == "arg" and f == "="]
                data = [a for a, f in val.items() if f not in ("c", "z")]
                how = "const" if not data else ("arg" if len(data) == 1 and args else ("caller" if data == [CALLER] else "worked"))
                writers.append({"entry": e, "who": kind, "fn": sk["fn"], "file": sk["file"], "line": sk["line"], "text": sk["text"], "op": sk["how"], "raises": adds(i, e),
                                # the same line runs in calls open to everybody too
                                "shared": (sk["fn"], sk["line"]) in everybody,
                                "exact": bool(sk.get("exact", sk["how"] == "set")),
                                "how": how, "arg": args[0] if how == "arg" else None, "const": sk.get("const", "") if how == "const" else "",
                                "from": sorted({a[1] for a in data if a[0] == "s"}),
                                "args": sorted({a[1] for a in data if a[0] == "arg"}),
                                # does the call hand in a number of its own, or only the contract or the record the code then asks about
                                "number": any(not re.match(r"struct |contract |address", self._handed(e, a)) for a in data if a[0] == "arg"),
                                "bounds": [list(b[1:]) for b in self._held(r, args) if how == "arg"],
                                # a value WORKED OUT from what the caller gives (a packed word, a sum): a check that keeps one of those
                                # arguments under something limits it in a way this reader does not turn into a number for the stored
                                # value (a check that only keeps an argument above something, or off zero, is no upper limit)
                                "checked": [list(b[1:]) for b in sorted(r["bounds"], key=lambda b: (b[5], b[6], repr(b)))
                                            if how == "worked" and b[0][0] == "arg" and ("arg", b[0][1]) in data and b[1] in ("<", "<=", "==", "?", "@")]})
                keep.add(i)
            for i in list(first.values()) + list(left):
                keep.add(i)
            d = self.decls.get(key) or {}
            v = self.variables.get(key) or {}
            values[key] = {"name": self.resolved[next(iter(ws))[0]]["site"].get("name") or v.get("name", "?"), "soft": key < 0,
                           "type": d.get("type") or v.get("type", ""), "writers": writers, "uses": uses, "cut": cut,
                           "public": d.get("visibility") == "public" or d.get("kind") == "field" or key < 0,
                           "asked": asked.get(key) or [],      # the lines that ask whether it is there at all
                           "reach": sorted(near), "turns": {y: i for y, i in first.items()}, "far": sorted(far),
                           "left": [{"sink": i, "to": y} for i, y in sorted(left.items())],
                           "deploy": sorted({self.resolved[i]["site"]["line"] for i in writes.get(key, []) if self.resolved[i]["entries"] & ctor})}
        # the stored addresses that are compared with the caller: who holds what, and every call that stores one
        held = {}
        for i, r in live:
            if r["site"]["k"] != "cmp":
                continue
            a, b = r["roles"].get("a") or {}, r["roles"].get("b") or {}
            for x, y in ((a, b), (b, a)):
                if y.get(CALLER) == "=":
                    for at, f in x.items():
                        if at[0] == "s" and f == "=":
                            held.setdefault(at[1], set()).update(r["entries"])
        owners = {}
        for o, es in held.items():
            ws = []
            for i in writes.get(o, []):
                r = self.resolved[i]
                sk = r["site"]
                data = [a for a, f in (r["roles"].get("value") or {}).items() if f not in ("c", "z")]
                how = "const" if not data else ("caller" if data == [CALLER] else ("arg" if all(a[0] == "arg" for a in data) else "worked"))
                for e in sorted(r["entries"]):
                    ws.append({"entry": e, "who": who.get(e, "anyone"), "how": how, "file": sk["file"], "line": sk["line"], "text": sk["text"]})
            owners[o] = {"name": self.name_of_key(o), "guards": sorted(es), "writes": ws}
        # where a person's own deposit is kept: a place a caller credits to itself with the amount it names
        credits = {}
        for i, r in live:
            sk = r["site"]
            if sk["k"] == "write" and sk["how"] in ("add", "set") and (r["roles"].get("keys") or {}).get(CALLER) == "=" \
                    and any(a[0] == "arg" and f in ("=", "~") for a, f in (r["roles"].get("value") or {}).items()):
                credits.setdefault(sk["key"], set()).update(r["entries"])
        # what a call does for a person: it writes an entry kept under the caller's own address, or takes value from the
        # caller and books what came in for the account the caller names. `open_to.py` asks this of a call only the people
        # on a list can make: a member's own deposit, or the staff at work?
        given, pulls = {}, {e for i, r in live if r["site"]["k"] == "pull" and (r["roles"].get("from") or {}).get(CALLER) == "=" for e in r["entries"]}
        for i, r in live:
            sk = r["site"]
            if sk["k"] != "write":
                continue
            keys, d = r["roles"].get("keys") or {}, self.decls.get(sk["key"]) or {}
            mine = keys.get(CALLER) == "="
            named = sk["how"] == "add" and "address =>" in (d.get("type") or "") and not d.get("keyThing") and any(a[0] == "arg" and f == "=" for a, f in keys.items())
            for e in r["entries"] if mine or named else ():
                if mine or e in pulls:
                    given.setdefault(e, []).append({"key": sk["key"], "name": self.name_of_key(sk["key"]), "file": sk["file"], "line": sk["line"], "text": sk["text"], "mine": mine})
        # the books kept per person: a place the code reads or writes for the caller or for the holder of an entry, or
        # whose stored amount itself is paid to somebody
        books, why_book = set(), {}
        owned = {(self.decls.get(o) or {}).get("of") for o in held} - {None}
        for i, r in live:
            sk = r["site"]
            if sk["k"] == "write" and ((r["roles"].get("keys") or {}).get(CALLER) == "="
                                       or (sk.get("entry") and (self.decls.get(sk["key"]) or {}).get("of") in owned)):
                books.add(sk["key"])
                why_book.setdefault(sk["key"], f'{sk["file"]}:{sk["line"]}')
            elif sk["k"] in ("pay", "pull"):
                side = r["roles"].get("to" if sk["k"] == "pay" else "from") or {}
                if any(a[0] in ("caller", "arg", "own") and f not in ("c", "z") for a, f in side.items()):
                    for a, f in (r["roles"].get("amount") or {}).items():
                        if a[0] == "s" and f == "=":
                            books.add(a[1])
                            why_book.setdefault(a[1], f'{sk["file"]}:{sk["line"]}')
        # what an entry point that is not open to everybody does by itself: it pays, pulls, runs other code, creates
        direct = {}
        for i, r in live:
            sk = r["site"]
            credit = sk["k"] == "write" and sk["how"] == "add" and any(a[0] == "arg" for a in r["roles"].get("keys") or {}) \
                and any(a[0] == "arg" and f == "=" for a, f in (r["roles"].get("value") or {}).items())
            if sk["k"] in ("pay", "pull", "delegate", "create", "lost") or credit or (sk["k"] == "extcall" and not sk.get("view")):
                for e in r["entries"]:
                    if who.get(e) not in ("anyone", "deploy", "self", "own") and not anybody(e, r):
                        direct.setdefault(e, []).append(i)
                        keep.add(i)
        for i in keep:
            r = self.resolved[i]
            sk = r["site"]
            o = {k: v for k, v in sk.items() if k not in ("roles", "checks", "id", "when", "sides")}
            o["roles"] = {role: [[list(a), list(f) if isinstance(f, tuple) else f] for a, f in sorted(t.items(), key=lambda x: str(x[0]))] for role, t in r["roles"].items()}
            o["entries"] = sorted(r["entries"])
            if "direct" in o:
                o["direct"] = sorted(r["direct"]) if r.get("direct") is not None else None
                o["low"] = sorted(r["low"])
            out_sinks[i] = o
        used_bases = set()
        for o in out_sinks.values():
            for t in o["roles"].values():
                for a, f in t:
                    if isinstance(f, list) and f and f[0] in ("Part", "Rest"):
                        used_bases.add(f[1])
        bases = {n: {"text": b["text"], "scale": b["scale"], "file": b["file"], "line": b["line"], "as": b.get("as", ""),
                     "taint": [[list(a), list(f) if isinstance(f, tuple) else f] for a, f in sorted(b["taint"].items(), key=lambda x: str(x[0]))]}
                 for n, b in enumerate(self.rbases) if n in used_bases}
        names = {}
        for o in out_sinks.values():
            if o["k"] == "write" and o["key"] not in names:
                names[o["key"]] = o.get("name") or "?"
        for k in list(credits) + list(owners) + list(books):
            names.setdefault(k, self.name_of_key(k))
        for o in out_sinks.values():
            for t in o["roles"].values():
                for a, f in t:
                    if a[0] == "s" and a[1] not in names:
                        d = self.decls.get(a[1]) or {}
                        v = self.variables.get(a[1]) or {}
                        names[a[1]] = self.soft.get(a[1]) or (d.get("struct") + "." if d.get("struct") else "") + (d.get("name") or v.get("name") or "?")
        lost = []
        seen_lost = set()
        for rec in self.lost:
            k = (rec["file"], rec["line"], rec["why"])
            if k not in seen_lost:
                seen_lost.add(k)
                lost.append(rec)
        return {"ok": not self.overflow, "values": values, "sinks": out_sinks, "bases": bases, "names": names, "lost": lost[:400],
                "who": who, "direct": direct, "given": given, "owners": owners, "credits": {k: sorted(v) for k, v in credits.items()}, "books": sorted(books), "bookedAt": why_book, "writtenBy": {k: sorted({e for i in ws for e in self.resolved[i]["entries"]}) for k, ws in writes.items() if k in names or k in values},
                "count": {"functions": len(self.summaries), "contexts": len(self.ctx_sinks), "lines": len(self.resolved)}}


class _Walk:
    """Reads one function body."""

    def __init__(self, fw, s, node, f):
        self.fw, self.s, self.node, self.f = fw, s, node, f
        self.env = {}                    # a local, or (a local, a field of it) -> what it holds
        self.ctrls = []                  # the conditions the line being read stands under
        self.when = []                   # what those conditions ask of a parameter alone: (its number, True: it is zero, False: it is not)
        self.moved = None                # the names this body gives another value to
        self.sticky = {}                 # conditions that ended the function early for some calls
        self.checks = []                 # the limits proved so far, each list one block
        self.assigned = set()            # the parameters and locals that are given a value after their first
        self.alias = {}                  # while a small helper's answer is read in place: its parameter -> what was passed
        self.alt = None                  # ... and the file that helper stands in
        self.in_try = False
        self.params = {p: i for i, p in enumerate(s.params)}
        self.rets = [p["id"] for p in (node.get("returnParameters") or {}).get("parameters", [])]
        self.returned = [dict() for _ in self.rets]
        self.ret_types = [_type(p) for p in (node.get("returnParameters") or {}).get("parameters", [])]
        self.returnedf = [None for _ in self.rets]    # None: nothing handed back yet; False: something whose fields are not known apart
        self.mf, self.last_retf = [], None
        self.depth = 0
        self.unchecked = 0               # inside `unchecked { }`: a subtraction below zero wraps, and refuses nothing
        self.sure = set()                # the calls that are a statement of their own: they ran whenever the next line runs
        self.early = False               # a `return` inside a branch was met: a later refusal no longer holds at every return
        self.same = {}                   # under `if (asset == stored)`: ("v", a local) or ("s", a stored place) -> what the other side holds; ("k", the stored place) -> the same, for the whole branch
        self.ran = 0                     # the calls met so far that can write: what a stored place held before one may have changed

    # ── helpers ──
    def line(self, n):
        return self.f.line_of(n["src"]) if isinstance(n, dict) and "src" in n else 0

    def off(self, n):
        try:
            return int(n["src"].split(":")[0])
        except (KeyError, ValueError, AttributeError):
            return 0

    def text(self, n, cap=110):
        t = (self.alt or self.f).slice(n["src"]) if isinstance(n, dict) and "src" in n else ""
        return re.sub(r"\s+", " ", t)[:cap]

    def ctrl(self):
        return join(self.sticky, *self.ctrls)

    def decides(self, cond):
        """What a condition decides for the lines under it."""
        c = _unwrap(cond)
        k = c.get("nodeType")
        if k == "BinaryOperation" and c.get("operator") in ("||", "&&"):
            return join(self.decides(c.get("leftExpression")), self.decides(c.get("rightExpression")))
        if k == "UnaryOperation" and c.get("operator") == "!":
            return self.decides(c.get("subExpression"))
        if k == "BinaryOperation" and c.get("operator") in ("==", "!=", ">", "<"):
            a, b = c.get("leftExpression"), c.get("rightExpression")
            for x, zero in ((a, b), (b, a)):
                if self.fw.number(zero) == 0 and not (c["operator"] == ">" and x is b) and not (c["operator"] == "<" and x is a):
                    t = self.ev(x)
                    if _type(x) in flow.ADDRESS or _type(x).startswith("contract "):
                        self.empty(c, t)
                    return zero_ctrl(t)
        return ctrl(self.ev(cond))

    def asks(self, cond):
        """`p == 0` or `p != address(0)`, asked of a parameter that keeps the value it was given: (its number, True when the
        condition holds for zero). A call that hands a zero in, or a value that was refused when it is zero, runs one side only."""
        c = _unwrap(cond)
        if c.get("nodeType") == "UnaryOperation" and c.get("operator") == "!":      # a yes or no handed in: `if (strict)`, `if (!strict)`
            got = self.asks(c.get("subExpression"))
            return got and (got[0], not got[1])
        if c.get("nodeType") == "Identifier" and _type(c) == "bool" and self.param(c) is not None:
            return self.param(c), False
        if c.get("nodeType") != "BinaryOperation" or c.get("operator") not in ("==", "!="):
            return None
        for x, y in ((c.get("leftExpression"), c.get("rightExpression")), (c.get("rightExpression"), c.get("leftExpression"))):
            i = self.param(x)
            if i is not None and self.fw.number(y) == 0:
                return i, c["operator"] == "=="
        return None

    def param(self, e):
        """The number of the parameter this expression is, when no line of the body gives it another value."""
        return self.params.get(self.kept(e))

    def kept(self, e):
        """The parameter or the local this expression is, when no line of the body gives it another value."""
        b = flow.bare(e or {})
        d = b.get("referencedDeclaration") if b.get("nodeType") == "Identifier" else None
        if d is None or (self.fw.variables.get(d) or {}).get("state") or d not in self.params and d not in self.env:
            return None
        if self.moved is None:
            self.moved = {t.get("referencedDeclaration") for t in samekey._targets(self.node)} \
                | {r.get("declaration") for a in samekey._all(self.node, ("InlineAssembly",)) for r in a.get("externalReferences") or []}
        return None if d in self.moved else d

    def handed(self, e):
        """What a call hands in, as far as zero goes: 0, 1 (a number that is not zero), a parameter of this function with
        whether a line above refused it when it is zero, or None."""
        b = flow.bare(e or {})
        n = int(b.get("value") == "true") if b.get("nodeType") == "Literal" and b.get("kind") == "bool" else self.fw.number(e) if e else None
        if n is not None:
            return min(abs(n), 1)
        i = self.param(e)
        return None if i is None else (i, any(b["atom"] == ("p", i) and b.get("n") == 0 and b["op"] in ("!=", ">") for b in self.active()))

    def active(self):
        return [c for block in self.checks for c in block]

    def sink(self, kind, node, roles, **extra):
        sk = {"id": _next_id(self.fw), "k": kind, "fn": self.s.fid, "file": self.f.path, "line": self.line(node),
              "text": self.text(node), "roles": {k: v for k, v in roles.items() if v}, "checks": self.active(),
              "try": self.in_try, "when": tuple(self.when)}
        self.fw.fresh[sk["id"]] = self.fresh()
        self.fw.picks[sk["id"]] = self.picked()
        c = self.ctrl()
        if c:
            explicit = set()
            for v in sk["roles"].values():
                explicit |= set(v)
            c = {a: f for a, f in ctrl(c).items() if a not in explicit}
            if c:
                sk["roles"]["ctrl"] = c
        sk.update(extra)
        self.s.sinks.append(sk)
        return sk

    def other_side(self, cond, yes):
        """`if (asset == feeToken) feeToken.burn(x);`: under that line the two are one address. Whoever writes `feeToken` decides
        whether the branch runs, and not which contract runs in it: that is `asset`, which the call was about already. So inside the
        branch the stored value is read as the other side of the comparison. Two addresses only, and only while no call that can
        write came between the comparison and the use (a local nobody gives another value to keeps what it held).
        What its writer does decide is for WHICH address the branch runs, and a call in it that this one address refuses stops
        the calls about it: that stays marked for the whole branch (`k`)."""
        c = _unwrap(cond)
        k, op = c.get("nodeType"), c.get("operator")
        if k == "UnaryOperation" and op == "!":
            return self.other_side(c.get("subExpression"), not yes)
        if k == "BinaryOperation" and op == ("&&" if yes else "||"):
            return {**self.other_side(c.get("leftExpression"), yes), **self.other_side(c.get("rightExpression"), yes)}
        if k != "BinaryOperation" or op != ("==" if yes else "!="):
            return {}
        a, b = c.get("leftExpression"), c.get("rightExpression")
        if not all(_type(x) in flow.ADDRESS or _type(x).startswith("contract ") for x in (a, b)) or _has(c, ("Assignment", "NewExpression")):
            return {}
        ta, tb = self.quiet(a), self.quiet(b)
        for x, tx, y, ty in ((a, ta, b, tb), (b, tb, a, ta)):
            mine = [q[1] for q, f in tx.items() if q[0] == "s" and f == "="]
            if len(mine) != 1 or any(f not in ("c", "z") for q, f in tx.items() if q != ("s", mine[0])):
                continue                                   # not one stored value itself
            if ("s", mine[0]) in ty or any(q in (UNPLACED, TRANSIENT) for q in ty):
                continue                                   # where the other side comes from is not known, or it is the same value
            if not ty and not (self.fw.variables.get(flow.bare(y).get("referencedDeclaration")) or {}).get("const"):
                continue
            d = self.kept(x)
            if d is not None:
                return {("v", d): ty, ("k", mine[0]): ty}
            if flow.bare(x).get("nodeType") == "Identifier" and not (self.fw.variables.get(flow.bare(x).get("referencedDeclaration")) or {}).get("state"):
                continue                                   # a local that is given another value on some line
            if self.fw.lone(mine[0]) and not self.asks_outside(x):
                return {("s", mine[0]): ty, ("k", mine[0]): ty}
        return {}

    def asks_outside(self, e):
        """Does this expression ask another address for a value (`vault.asset()`)? A second copy of a contract keeps its own."""
        return any(_tid(_unwrap(c.get("expression") or {})).startswith(("t_function_external", "t_function_bare")) for c in samekey._all(e, ("FunctionCall",)))

    def fresh(self):
        """The stored places written so far in this body; None once any of them may hold something else (a call to code outside
        that can write), or once a value of the same name was read at another address."""
        return None if self.ran or self.s.mixed else frozenset(self.s.puts)

    def picked(self):
        """The stored values that decided, by a comparison with an address, that this line runs for that address."""
        return tuple((k[1], freeze(t)) for k, t in self.same.items() if k[0] == "k" and t)

    def under(self, cond, yes, ran):
        """What holds from here on because `cond` was met (or was not). A comparison followed by a call that can write, in the same
        condition, says nothing about a stored place any more."""
        got = self.other_side(cond, yes)
        return got if self.ran == ran else {k: t for k, t in got.items() if k[0] != "s"}

    def back(self, was, ran):
        """At the end of a branch: what held before it, less what it may have changed."""
        self.same = {k: t for k, t in was.items() if k[0] != "s" or self.ran == ran and k[1] not in self.s.puts}

    def quiet(self, e):
        """What an expression holds, with nothing written down: it was read once already."""
        marks, ran, same = [len(x) for x in (self.s.sinks, self.s.calls, self.fw.lost)], self.ran, self.same
        t = self.ev(e)
        for x, n in zip((self.s.sinks, self.s.calls, self.fw.lost), marks):
            del x[n:]
        self.ran, self.same = ran, same
        return t

    def wrote(self, targets=None):
        """A call that can write was met. Code outside may change any stored place before it hands back; a function of the
        contract itself that calls nobody changes the places it writes, and no other."""
        own = [self.fw.summary(t) for t in targets or ()]
        if own and not any(s.busy or s.outs for s in own):
            for s in own:
                self.s.puts |= s.puts
            self.same = {k: t for k, t in self.same.items() if k[0] != "s" or not any(k[1] in s.puts for s in own)}
            return
        self.ran += 1
        self.s.outs = True
        self.same = {k: t for k, t in self.same.items() if k[0] != "s"}

    def swapped(self, t):
        """The same value, with a stored place that is known to equal something else read as that."""
        if not any(k[0] == "s" and (k in t or ("y",) + k in t) for k in self.same):
            return t
        out = {}
        for a, f in t.items():
            if a[0] == "y" and a[1:] in self.same:
                out = join(out, {q: f for q in answered(self.same[a[1:]])})
                continue
            for a2, f2 in (self.same[a].items() if a in self.same else ((a, "="),)):
                _add(out, a2, f if a2 == a else compose(f2, f, a2))
        return out

    def lose(self, node, why, taint=None, **more):
        rec = {"file": self.f.path, "line": self.line(node), "why": why, "fn": self.s.fid, "text": self.text(node, 90)}
        self.fw.lost.append(rec)
        self.sink("lost", node, {"value": taint or {}}, why=why, **more)

    # ── storage ──
    def skeys(self, e, pl):
        got = self.fw.roots(e)
        if not got and pl.get("decl") is not None:
            got = {pl["decl"]}
        return sorted(got)

    def keys_of(self, e):
        """What the indexes on the way to a stored value hold."""
        out, x = {}, _unwrap(e)
        for _ in range(24):
            nt = x.get("nodeType")
            if nt == "MemberAccess":
                x = _unwrap(x.get("expression") or {})
            elif nt in ("IndexAccess", "IndexRangeAccess"):
                if isinstance(x.get("indexExpression"), dict):
                    out = join(out, self.ev(x["indexExpression"]))
                x = _unwrap(x.get("baseExpression") or {})
            else:
                break
        if x.get("nodeType") == "FunctionCall":            # `slot(a, b).field`: what picks the slot
            for a in x.get("arguments") or []:
                out = join(out, self.ev(a))
        return out

    def sread(self, e, pl):
        ty, keys = _type(e), self.skeys(e, pl)
        key = keys[0] if keys else None
        out = ctrl(self.keys_of(e))
        if pl.get("transient"):
            _add(out, TRANSIENT, "~")
            return out
        if "struct " in ty and not ty.startswith("mapping"):
            fs = self.fw.all_fields(ty)
            for i in fs:
                _add(out, ("s", i), "=")
            if not fs and key is not None:
                _add(out, ("s", key), "~")
        elif key is None:
            _add(out, UNPLACED, "~")
            self.fw.lost.append({"file": self.f.path, "line": self.line(e), "why": "reads storage that no declaration names", "fn": self.s.fid,
                                 "text": self.text(e, 90), "read": True})
        else:
            if len(keys) == 1 and not out and ("s", key) in self.same:
                return dict(self.same[("s", key)])
            whole = len(keys) == 1 and not (ty.startswith("mapping") or ty.endswith(" storage ref") or ty.endswith(" storage pointer"))
            for k in keys:
                _add(out, ("s", k), "=" if whole else "~")
        if self.fw.own_entry(flow.bare(e)):
            _add(out, OWN, "=")
        return out

    def swrite(self, lhs, pl, taint, how, node, by_field=None, const=""):
        puts = self.kept(node.get("rightHandSide")) if node.get("nodeType") == "Assignment" else None
        ty, places = _type(lhs), self.skeys(lhs, pl)
        key = places[0] if places else None
        keys = keyed(self.keys_of(lhs))
        exact = how == "set"                           # `=`: what is stored is the value itself (`+=` stores a sum of it)
        if pl.get("transient"):
            if any(a[0] in ("s", "p") for a in taint):
                self.lose(node, "keeps a value in transient storage, where this reader does not follow it", taint)
            return
        if "struct " in ty and not ty.startswith("mapping"):
            for i in self.fw.all_fields(ty):
                t = self.field_value(by_field, i, taint) if by_field is not None else taint
                self.same.pop(("s", i), None)
                self.s.puts.add(i)
                self.sink("write", node, {"value": t, "keys": keys}, key=i, how=how, name=self.name_of(i), const=const if not t else "",
                          entry=i in self.fw.entry_fields, exact=exact, vty=(self.fw.decls.get(i) or {}).get("type", ""))
            return
        if key is None:
            self.lose(node, "writes storage that no declaration names", taint)
            self.wrote()
            return
        for key in places:
            self.same.pop(("s", key), None)
            self.s.puts.add(key)
            self.sink("write", node, {"value": taint, "keys": keys}, key=key, how=how if len(places) == 1 else "mix", name=self.name_of(key),
                      const=const if not taint else "", entry=key in self.fw.entry_fields, exact=exact, vty=ty, wraps=bool(self.unchecked), puts=puts)

    def name_of(self, i):
        if i in self.fw.soft:
            return self.fw.soft[i]
        d = self.fw.decls.get(i) or {}
        v = self.fw.variables.get(i) or {}
        return (d.get("struct") + "." if d.get("struct") else "") + (d.get("name") or v.get("name") or "?")

    # ── expressions ──
    def ev(self, e):
        e = _unwrap(e)
        if not e:
            return {}
        k = e.get("nodeType")
        if k == "Literal":
            return {}
        if k in ("Identifier", "MemberAccess", "FunctionCall") and _type(e) in flow.ADDRESS and self.fw.is_caller(e):
            if k == "FunctionCall":
                self.call(e)                          # the helper that hands the caller back is still a call
            return {CALLER: "="}
        if k == "Identifier":
            return self.ident(e)
        if k == "MemberAccess":
            return self.member(e)
        if k in ("IndexAccess", "IndexRangeAccess"):
            pl = self.fw.place(e)
            if pl:
                return self.sread(e, pl)
            out = join(self.ev(e.get("baseExpression")), ctrl(self.ev(e.get("indexExpression"))))
            for x in ("startExpression", "endExpression"):
                if isinstance(e.get(x), dict):
                    out = join(out, ctrl(self.ev(e[x])))
            return out
        if k == "FunctionCall":
            got = self.call(e)
            return join(*got) if isinstance(got, list) else got
        if k == "FunctionCallOptions":
            return join(self.ev(e.get("expression")), *[self.ev(o) for o in e.get("options") or []])
        if k == "BinaryOperation":
            return self.binary(e)
        if k == "UnaryOperation":
            t = self.ev(e.get("subExpression"))
            if e.get("operator") in ("++", "--"):
                self.assign(e.get("subExpression"), weak(t), "add", e)
            if e.get("operator") == "delete":
                self.assign(e.get("subExpression"), {}, "set", e, const="delete")
                return {}
            return weak(t)
        if k == "Conditional":
            n = self.ran
            c = self.decides(e.get("condition"))
            was, ran, got = self.same, self.ran, []
            for x, yes in ((e.get("trueExpression"), True), (e.get("falseExpression"), False)):
                self.same = {**was, **self.under(e.get("condition"), yes, n)}
                got.append(self.ev(x))
                self.back(was, ran)
            a, b = got
            za, zb = self.fw.number(e.get("trueExpression")) == 0, self.fw.number(e.get("falseExpression")) == 0
            out = {}
            for atom in set(a) | set(b):
                fa, fb = a.get(atom), b.get(atom)
                if fa is None:
                    out[atom] = fb if (za or fb in ("c", "~")) else ("=" if fb == "=" else "~")
                elif fb is None:
                    out[atom] = fa if (zb or fa in ("c", "~")) else ("=" if fa == "=" else "~")
                else:
                    out[atom] = _join_form(fa, fb)
            return join(out, c)
        if k == "Assignment":
            return self.assignment(e)
        if k == "TupleExpression":
            return join(*[self.ev(c) for c in e.get("components") or [] if c])
        if k == "NewExpression":
            return {}
        return {}

    def ident(self, e):
        d = e.get("referencedDeclaration")
        if d in self.alias:
            al, alt, self.alias, self.alt = self.alias, self.alt, {k: v for k, v in self.alias.items() if k != d}, None
            try:
                return self.ev(al[d])
            finally:
                self.alias, self.alt = al, alt
        v = self.fw.variables.get(d)
        if v is None:
            return {THIS: "="} if e.get("name") == "this" else {}
        if v["const"]:
            return {}
        if v["state"]:
            pl = self.fw.place(e)
            return self.sread(e, pl) if pl else {}
        if v["loc"] == "storage":                     # a pointer into storage, read whole
            pl = self.fw.place(e)
            return self.sread(e, pl) if pl else {UNPLACED: "~"}
        if ("v", d) in self.same:
            return dict(self.same[("v", d)])
        out = dict(self.env.get(d, {}))
        if d in self.params and d not in self.env:
            out = {("p", self.params[d]): "="}
        for (dd, fld), t in [(k2, t2) for k2, t2 in self.env.items() if isinstance(k2, tuple) and k2[0] == d]:
            out = join(out, t)
        return out

    def member(self, e):
        name, base = e.get("memberName"), _unwrap(e.get("expression"))
        if base.get("nodeType") == "Identifier" and base.get("name") in ("msg", "block", "tx", "abi") and base.get("referencedDeclaration", -1) < 0:
            return {}
        code = base if name == "length" and base.get("nodeType") == "MemberAccess" else e
        if code.get("memberName") in ("code", "codehash") and _type(code.get("expression")) in flow.ADDRESS:      # is a contract there?
            t = self.ev(code.get("expression"))
            self.empty(e, t)
            return weak(t)
        d = e.get("referencedDeclaration")
        v = self.fw.variables.get(d)
        if v is not None and v["const"]:
            return {}
        pl = self.fw.place(e)
        if pl:
            return self.sread(e, pl)
        fd = self.fw.decls.get(d) or {}
        if fd.get("kind") == "field":                 # a field of a struct in memory
            if base.get("nodeType") == "Identifier" and not (self.fw.variables.get(base.get("referencedDeclaration")) or {}).get("state"):
                return self.mem_field(base.get("referencedDeclaration"), d, _type(base))
            return self.fw.only_field(self.ev(base), d, _type(base))
        if _type(e).startswith("enum ") or _type(e).startswith("type("):
            return {}
        if name in ("length", "balance", "code", "codehash", "selector", "address"):
            return weak(self.ev(base))
        return self.ev(base) if base else {}

    def top_fields(self, type_string):
        m = re.search(r"struct ([\w.]+)", type_string or "")
        if not m:
            return []
        return self.fw.fields.get(m.group(1), [])

    def mem_struct(self, e):
        """The local an expression names, when it is a struct kept in memory (a parameter or a local, never storage)."""
        x = _unwrap(e)
        if x.get("nodeType") != "Identifier" or "struct " not in _type(x) or _type(x).startswith("mapping"):
            return None
        d = x.get("referencedDeclaration")
        v = self.fw.variables.get(d)
        if v is None or v["state"] or v["loc"] == "storage" or d in self.alias:
            return None
        return d

    def ev_struct(self, e):
        """What an expression holds and, when it is a struct in memory whose fields are known apart (built in place, a
        local, or handed back by a function that built it), what each field holds. One reading of the expression."""
        x = _unwrap(e)
        if not isinstance(x, dict) or not x:
            return {}, None
        ty = _type(x)
        if "struct " not in ty or ty.startswith("mapping") or ty.endswith("[] memory") or ty.endswith("]"):
            return self.ev(e), None
        if x.get("nodeType") == "FunctionCall":
            if x.get("kind") == "structConstructorCall":
                f = self.struct_fields(x)
                return join(*f.values()), f
            self.last_retf = None
            t = self.ev(x)
            lr, self.last_retf = self.last_retf, None
            f = lr[1][0] if lr and lr[0] == id(x) and lr[1] and len(lr[1]) == 1 else None
            return t, f
        d = self.mem_struct(x)
        if d is not None:
            return self.ev(x), ({i: self.mem_field(d, i, ty) for i in self.top_fields(ty)} or None)
        return self.ev(e), None

    def note_ret(self, i, f, c):
        """One more value handed back in place i: its fields stay known apart only while every one handed back is."""
        if i >= len(self.ret_types) or "struct " not in self.ret_types[i] or self.ret_types[i].startswith("mapping"):
            return
        if not f:
            self.returnedf[i] = False
        elif self.returnedf[i] is None:
            self.returnedf[i] = {fd: join(t, c) for fd, t in f.items()}
        elif self.returnedf[i] is not False:
            old = self.returnedf[i]
            self.returnedf[i] = {fd: join(old.get(fd), f.get(fd), c) for fd in set(old) | set(f)}

    def field_value(self, by_field, i, whole):
        """What a field is given by a struct built field by field: its own value, or the value of the field it sits in."""
        if i in by_field:
            return by_field[i]
        out = None
        for j, t in by_field.items():
            ty = (self.fw.decls.get(j) or {}).get("type", "")
            if "struct " in ty and i in self.fw.all_fields(ty):
                out = join(out, t)
        return out if out is not None else whole

    def set_struct(self, d, by_field, c):
        """A local struct in memory is given each of its fields: every field keeps its own value."""
        for k2 in [k2 for k2 in self.env if isinstance(k2, tuple) and k2[0] == d]:
            del self.env[k2]
        self.env[d] = dict(c)
        for i, t in by_field.items():
            self.env[(d, i)] = join(t, c)

    def mem_field(self, root, fd, type_string):
        """What one field of a struct in memory holds: what the whole was given, cut to that field, and what the
        field was given apart."""
        whole = self.env.get(root)
        if whole is None and root in self.params:
            whole = {("p", self.params[root]): "="}
        return join(self.fw.only_field(whole or {}, fd, type_string), self.env.get((root, fd)))

    def part_of(self, e):
        """(the base, the share, the scale) of `base * share / scale`, written with `*` and `/` or with a library's
        multiply-then-divide. The caller tries both orders of the first two."""
        x = _unwrap(e)
        if x.get("nodeType") == "BinaryOperation" and x.get("operator") == "/":
            top = flow.bare(x.get("leftExpression") or {})
            if top.get("nodeType") == "BinaryOperation" and top.get("operator") == "*":
                return top.get("leftExpression"), top.get("rightExpression"), x.get("rightExpression")
        if x.get("nodeType") == "FunctionCall" and x.get("kind") == "functionCall":
            c = _unwrap(x.get("expression"))
            args = list(x.get("arguments") or [])
            if "attached_to" in _tid(c) or "bound_to" in _tid(c):
                args = [c.get("expression")] + args
            if self.fw.mul_div.search(c.get("memberName") or c.get("name") or "") and len(args) == 3:
                return args[0], args[1], args[2]
        return None

    def base_key(self, e):
        b = flow.bare(e or {})
        return ("d", b["referencedDeclaration"]) if b.get("nodeType") == "Identifier" and b.get("referencedDeclaration") is not None else ("t", self.text(b, 200))

    def binary(self, e):
        op = e.get("operator")
        three = self.part_of(e)
        if three and self.fw.number(three[2]):
            got = self.part_form(e, three)
            if got is not None:
                return got
        n, a = self.ran, self.ev(e.get("leftExpression"))
        was, ran = self.same, self.ran
        if op in ("&&", "||"):                         # the right side is read only when the left one holds (`&&`) or does not (`||`)
            self.same = {**was, **self.under(e.get("leftExpression"), op == "&&", n)}
        b = self.ev(e.get("rightExpression"))
        self.back(was, ran)
        if op in ("==", "!=") and any(_type(e.get(k)) in flow.ADDRESS or _type(e.get(k)).startswith("contract ") for k in ("leftExpression", "rightExpression")):
            self.empty(e, a if flow.Flow._nobody(e.get("rightExpression")) or self.fw.number(e.get("rightExpression")) == 0 else {})
            self.empty(e, b if flow.Flow._nobody(e.get("leftExpression")) or self.fw.number(e.get("leftExpression")) == 0 else {})
        if op == "-":
            bk, out = self.base_key(e.get("leftExpression")), {}
            for atom, f in b.items():
                if isinstance(f, tuple) and f[0] == "part" and self.fw.bases[f[1]]["key"] == bk and atom not in a:
                    out[atom] = ("rest", f[1])
            if out:
                for atom, f in list(a.items()) + list(b.items()):
                    if atom not in out:
                        _add(out, atom, f if f in ("c", "z") else "~")
                return out
            self.below_zero(e, a, b)
        return join(weak(a), weak(b))

    def empty(self, node, t):
        """This line asks whether an address is there at all: it is compared with zero, its code is looked at, or assembly reads it."""
        t = {a: "=" for a, f in t.items() if f == "=" and a[0] in ("s", "p")}
        if t:
            self.sink("empty", node, {"a": t})

    def below_zero(self, node, a, b):
        """Something is taken out of a stored number itself (`kept -= amount`, `kept - amount`): the compiler refuses the
        call when more is taken than is kept, so what is kept decides a refusal, as it decides a written
        `require(amount <= kept)`. Without this line a number that is only ever taken from would be read by nothing.
        What is taken out keeps flowing with the result, and is judged where the result goes. (A number worked out
        first is no such place, and neither is the rest of an amount after a part of it, read with the share's limits.)"""
        kept = {atom: "~" for atom, f in (a or {}).items() if f == "=" and atom[0] == "s"}
        if self.unchecked or not kept or not _type(node).startswith("uint"):
            return
        # what is taken, when it is one value itself (a stored number, or what a caller handed in unchanged): a value that
        # is larger than what is kept makes this line refuse, so it stands in the refusal as the kept number does
        taken = {atom: "=" for atom, f in (b or {}).items() if f == "=" and atom not in kept}
        self.sink("gate", node, {"cond": kept, "taken": taken} if taken else {"cond": kept}, cond=self.text(node, 120), eq=False, sub=True)

    def part_form(self, e, three):
        """What `base * share / scale` holds: a part of the base for a share that is one value exactly. None when
        neither of the two is."""
        scale = self.fw.number(three[2])
        ta, tb = self.ev(three[0]), self.ev(three[1])
        out = {}
        for base, tbase, share, tshare in ((three[0], ta, three[1], tb), (three[1], tb, three[0], ta)):
            for a, f in in_order(tshare.items()):
                if f == "=" and a[0] in ("s", "p") and a not in tbase:
                    bid = len(self.fw.bases)
                    bk = self.base_key(base)
                    self.fw.bases.append({"key": bk, "text": self.text(base, 60), "taint": dict(tbase), "scale": scale,
                                          "param": self.params.get(bk[1]) if bk[0] == "d" and bk[1] not in self.assigned else None,
                                          "fn": self.s.fid, "file": self.f.path, "line": self.line(e), "as": self.text(e, 90)})
                    out[a] = ("part", bid)
        if out:
            for a, f in list(ta.items()) + list(tb.items()):
                if a not in out:
                    _add(out, a, f if f in ("c", "z") else "~")
            return out
        return join(weak(ta), weak(tb)) if e.get("nodeType") == "FunctionCall" else None

    def assignment(self, e):
        op = e.get("operator", "=")
        rhs = e.get("rightHandSide")
        lhs = _unwrap(e.get("leftHandSide"))
        if lhs.get("nodeType") == "TupleExpression" and op == "=":
            parts = self.multi(rhs, len(lhs.get("components") or []))
            fs = list(self.mf) + [None] * len(parts)
            cc = self.ctrl()
            for c, t, f in zip(lhs.get("components") or [], parts, fs):
                if c:
                    self.assign(c, join(t, cc), "set", e, {i: join(v, cc) for i, v in f.items()} if f else None)
            return join(*parts)
        how = "set" if op == "=" else ("add" if op == "+=" else ("sub" if op == "-=" else "mix"))
        t, by_field = self.ev_struct(rhs) if op == "=" else (self.ev(rhs), None)
        if op == "-=":
            self.below_zero(e, self.ev(lhs), t)      # `kept -= amount` refuses an amount above what is kept
        const = self.text(rhs, 40) if not t else ""
        if by_field is not None:
            c = self.ctrl()
            by_field = {i: join(v, c) for i, v in by_field.items()}
        self.assign(lhs, join(t, self.ctrl()), how, e, by_field, const)
        return t

    def struct_fields(self, call):
        ids = self.fw.fields.get(re.sub(r"^struct ", "", _type(call)).split(" ")[0], [])
        args, names = call.get("arguments") or [], call.get("names") or []
        out = {}
        if names:
            by_name = {self.fw.decls[i].get("name"): i for i in ids}
            for n, a in zip(names, args):
                if n in by_name:
                    out[by_name[n]] = self.ev(a)
        else:
            for i, a in zip(ids, args):
                out[i] = self.ev(a)
        return out

    def assign(self, lhs, taint, how, node, by_field=None, const=""):
        lhs = _unwrap(lhs)
        k = lhs.get("nodeType")
        if k == "TupleExpression":
            for c in lhs.get("components") or []:
                if c:
                    self.assign(c, taint, how, node)
            return
        pl = self.fw.place(lhs)
        if pl:
            v = self.fw.variables.get(lhs.get("referencedDeclaration")) if k == "Identifier" else None
            if v is not None and not v["state"] and v["loc"] == "storage" and how == "set":
                return                                 # a pointer is pointed elsewhere: nothing is written
            self.swrite(lhs, pl, taint, how, node, by_field, const)
            return
        if k == "Identifier":
            d = lhs.get("referencedDeclaration")
            if d is None:
                return
            if d in self.env or d in self.params:
                self.assigned.add(d)
            old = self.env.get(d)
            if old is None and d in self.params:
                old = {("p", self.params[d]): "="}
            if how == "set" and self.depth == 0 and by_field and self.mem_struct(lhs) is not None:
                tops = set(self.top_fields(_type(lhs)))
                self.set_struct(d, {i: t for i, t in by_field.items() if i in tops}, {a: f for a, f in taint.items() if f in ("c", "z")})
            elif how == "set" and self.depth == 0:
                self.env[d] = dict(taint)
                for k2 in [k2 for k2 in self.env if isinstance(k2, tuple) and k2[0] == d]:
                    del self.env[k2]
            elif how == "set":
                self.env[d] = join(old, taint)
            else:
                self.env[d] = join(weak(old), weak(taint))
            return
        if k == "MemberAccess":
            base = _unwrap(lhs.get("expression"))
            if base.get("nodeType") == "Identifier" and (self.fw.decls.get(lhs.get("referencedDeclaration")) or {}).get("kind") == "field":
                key = (base.get("referencedDeclaration"), lhs["referencedDeclaration"])
                self.env[key] = dict(taint) if how == "set" and self.depth == 0 else join(weak(self.env.get(key)), weak(taint) if how != "set" else taint)
                return
            self.assign(base, weak(taint), "mix", node)
            return
        if k in ("IndexAccess", "IndexRangeAccess"):
            self.assign(lhs.get("baseExpression"), join(weak(taint), ctrl(self.ev(lhs.get("indexExpression")))), "mix", node)

    def multi(self, e, n):
        """What each of the n values of an expression holds."""
        x = _unwrap(e)
        if x.get("nodeType") == "TupleExpression" and len(x.get("components") or []) == n:
            both = [self.ev_struct(c) if c else ({}, None) for c in x["components"]]
            self.mf = [b[1] for b in both]             # of each value that is a struct in memory: its fields, apart
            return [b[0] for b in both]
        if x.get("nodeType") == "FunctionCall":
            self.last_retf = None
            got = self.call(x)
            lr, self.last_retf = self.last_retf, None
            if isinstance(got, list) and len(got) == n:
                self.mf = list(lr[1]) if lr and lr[0] == id(x) and len(lr[1]) == n else [None] * n
                return got
            self.mf = [None] * n
            t = join(*got) if isinstance(got, list) else got
            return [dict(weak(t)) if n > 1 else t for _ in range(n)]
        if x.get("nodeType") == "Conditional":
            c = self.decides(x.get("condition"))
            a, b = self.multi(x.get("trueExpression"), n), self.multi(x.get("falseExpression"), n)
            self.mf = [None] * n
            return [join(weak(p), weak(q), c) for p, q in zip(a, b)]
        t = self.ev(e)
        self.mf = [None] * n
        return [dict(t) for _ in range(n)]

    # ── calls ──
    def call(self, e):
        kind = e.get("kind")
        args = list(e.get("arguments") or [])
        if kind == "typeConversion":
            return self.ev(args[0]) if args else {}
        if kind == "structConstructorCall":
            return join(*[self.ev(a) for a in args])
        x = _unwrap(e.get("expression"))
        opts = {}
        if x.get("nodeType") == "FunctionCallOptions":
            opts = dict(zip(x.get("names") or [], x.get("options") or []))
            x = _unwrap(x.get("expression"))
        tid = _tid(x)
        m = re.match(r"^t_function_([a-z0-9]+)_", tid)
        fk = m.group(1) if m else ""
        name = x.get("memberName") or x.get("name") or ""
        base = x.get("expression") if x.get("nodeType") == "MemberAccess" else None
        value = self.ev(opts["value"]) if "value" in opts else {}
        if fk in ("barecall", "transfer", "send"):
            to = self.ev(base)
            amount = value if fk == "barecall" else (self.ev(args[0]) if args else {})
            data = join(*[self.ev(a) for a in args]) if fk == "barecall" else {}
            if amount or fk != "barecall" or "value" in opts:
                self.sink("pay", e, {"to": to, "amount": amount, "data": data}, how="coin", runs=True, stipend=fk != "barecall",
                          then="stops" if fk == "transfer" else when_refused(self.fw.nodes[self.s.fid][0], e))
            if fk == "barecall" and args and not (_unwrap(args[0]).get("nodeType") == "Literal" and not _unwrap(args[0]).get("value")):
                self.sink("extcall", e, {"target": to, "args": data}, name="call", view=False, ours=False, then=when_refused(self.fw.nodes[self.s.fid][0], e))
            self.wrote()
            said = answered(to) if when_refused(self.fw.nodes[self.s.fid][0], e) == "back" else {}
            return [{**said, EXT: "~"}, join(weak(to), weak(data), {EXT: "~"})] if fk == "barecall" else join(weak(to), {EXT: "~"}, said)
        if fk in ("baredelegatecall", "barestaticcall"):
            to, data = self.ev(base), join(*[self.ev(a) for a in args])
            self.sink("delegate" if fk == "baredelegatecall" else "extcall", e, {"target": to, "args": data}, name=fk[4:], view=fk == "barestaticcall", ours=False,
                      then=when_refused(self.fw.nodes[self.s.fid][0], e))
            if fk == "baredelegatecall":
                self.wrote()
            said = answered(to) if when_refused(self.fw.nodes[self.s.fid][0], e) == "back" else {}
            return [{**said, EXT: "~"}, join(weak(to), weak(data), {EXT: "~"})]
        if fk in ("require", "assert"):
            if args:
                self.gate(args[0], e, required=True)
            return {}
        if fk == "revert":
            if self.yes_or_no():
                self.sink("gate", e, {"asked": self.yes_or_no()}, cond=self.text(e, 120))
            return {}
        if fk in ("arraypush", "arraypop", "bytesarraypush"):
            t = join(*[self.ev(a) for a in args])
            pl = self.fw.place(base) if base else None
            if pl:
                self.swrite(base, pl, join(weak(t), self.ctrl()), "mix", e)
            elif base:
                self.assign(base, weak(t), "mix", e)
            return {}
        if fk == "creation":
            t = join(*[self.ev(a) for a in args], value)
            self.sink("create", e, {"args": t})
            self.wrote()
            return {}
        if fk in ("event", "error"):
            for a in args:
                self.ev(a)
            return {}
        ref = x.get("referencedDeclaration")
        if ref is not None and ref in self.fw.variables:
            v = self.fw.variables[ref]
            if v["state"] and not str(v.get("type", "")).startswith("function "):      # the getter of a public stored value
                tb = self.ev(base) if base is not None else {}
                keys = ctrl(join(*[self.ev(a) for a in args]))
                if base is not None and fk == "external":
                    self.s.mixed = True
                    self.sink("extcall", e, {"target": tb, "args": keys}, name=name, view=True, ours=True, nargs=len(args), sig=[])
                if v["const"]:
                    return {}
                fs = self.fw.all_fields(v.get("type", ""))
                return join(keys, {("s", i): "=" for i in fs} if fs else {("s", ref): "="})
            t = join(*[self.ev(a) for a in args], self.ev(x))
            self.lose(e, "calls a function kept in a variable: which one runs is not followed", t)
            self.wrote()
            return weak(t)
        if fk in ("internal", "delegatecall") and ref in self.fw.functions and self.fw.functions[ref].get("mutability") == "pure":
            three = self.part_of(e)                    # a multiply-then-divide is arithmetic: its own overflow refusal is no rule of the app
            if three:
                if self.fw.number(three[2]):
                    return self.part_form(e, three)
                return join(*[weak(self.ev(a)) for a in three])
        if fk in ("internal", "delegatecall", "external") and ref is not None and ref in self.fw.functions:
            if "attached_to" in tid or "bound_to" in tid:
                args = [base] + args
            exact = isinstance(base, dict) and _unwrap(base).get("nodeType") == "Identifier" and _unwrap(base).get("name") == "super"
            return self.fn_call(e, ref, args, e.get("names") or [], fk == "external", base, value, name, exact)
        # a builtin, or something this reader has no body for: what goes in may come out
        t = join(*[self.ev(a) for a in args], value)
        if base is not None and fk not in ("abiencode", "abiencodepacked", "abiencodewithselector", "abiencodecall", "abiencodewithsignature", "abidecode"):
            t = join(t, self.ev(base))
        if fk == "selfdestruct":
            self.sink("pay", e, {"to": t, "amount": {}}, how="coin", runs=False, all=True)
        return weak(t)

    def fn_call(self, e, ref, args, names, far, base, value, name, exact=False):
        r = self.fw.functions[ref]
        targets = ([ref] if ref in self.fw.nodes else []) if exact else self.fw.targets(ref)
        if far and not (isinstance(base, dict) and _unwrap(base).get("name") == "this"):
            targets = [t for t in targets if t != self.s.fid]
        plist = [p[1] if isinstance(p, (list, tuple)) and len(p) > 1 else "" for p in r.get("params") or []]
        if names and len(names) == len(args):
            order = {n: a for n, a in zip(names, args)}
            args = [order.get(p) for p in plist]
        both = [self.ev_struct(a) if a else ({}, None) for a in args]
        ats, afs = [b[0] for b in both], [b[1] for b in both]
        tb = self.ev(base) if (far and base is not None) else {}
        view = r.get("mutability") in ("view", "pure")
        # a lending of storage to a function this reader has no body for: what goes in is written there
        lent = False
        if not targets:
            for a, t in zip(args, ats):
                if a and (" storage " in _type(a) + " ") and not view:
                    pl = self.fw.place(a)
                    if pl:
                        others = join(*[weak(o) for o in ats if o is not t])
                        self.swrite(a, pl, join(others, self.ctrl()), "mix", e)
                        lent = True
        # a function of the contract itself that can write and whose body this reader does not hold (a base contract or a
        # library kept in a folder of dependencies): what it books, pays or calls with what it is given is not followed.
        # Said as that line, never passed over: a value that goes in is "not decided", and so is a call only a key can make
        if not targets and not far and not view and not lent and name not in MOVES:
            self.lose(e, f"runs `{name or r.get('name') or 'a function'}`, whose body is kept outside the code this reader follows (a base contract "
                         "or a library of a dependency): what that body does with what it is given is not followed", join(*ats, tb, value))
        if far:
            # `pool.take(token, to, amount)`: the called contract's own declaration says which address is the token and which one is
            # paid. The token is nobody who is paid, as long as another address stands beside it
            who = [i for i, a in enumerate(args) if a and _type(a) in flow.ADDRESS]
            paid = [i for i in who if not (i < len(plist) and TOKEN_NAME.match(plist[i] or ""))]
            addr = join(*[ats[i] for i in paid or who])
            num = join(*[t for a, t in zip(args, ats) if a and re.match(r"^u?int\d*$", _type(a))])
            self.sink("extcall", e, {"target": tb, "addr": addr, "num": num, "args": join(*ats), "value": value}, name=name, view=view,
                      ours=bool(targets), nargs=len(args), sig=[_type(a) if a else "" for a in args])
            self.token_move(e, name, args, ats, tb, bool(targets))
        elif not targets and name in MOVES:
            how, to_i, amt_i = MOVES[name]
            if how == "pull" and len(ats) >= 4:
                self.sink("pull", e, {"from": ats[1], "to": ats[2], "amount": ats[3], "target": ats[0]}, how="token")
            elif len(ats) > max(to_i, amt_i):
                self.sink("pay", e, {"to": ats[to_i], "amount": ats[amt_i], "target": ats[0] if how == "pay" else {}}, how="coin" if how == "coin" else "token",
                          runs=how == "coin")
        if not targets:
            told = {a[1:]: "~" for t in ats for a in t if a[0] == "y"}
            if told:
                self.lose(e, f"hands on whether a call was refused, to `{name or r.get('name') or 'a function'}`, whose body this reader does not hold", told, told=True)
            if not view:
                self.wrote()
            out = join(*[weak(t) for t in ats], weak(tb), weak(value))
            if far:
                _add(out, EXT, "~")
            n = len(r.get("returns") or [])
            return [dict(out) for _ in range(n)] if n > 1 else out
        rets, retf = None, None
        for t in targets:
            s = self.fw.summary(t)
            if s.busy:
                self.lose(e, "a function that can call itself: its answer is not followed", join(*ats))
                got = [join(*[weak(a) for a in ats])] * max(1, len(self.fw.functions[t].get("returns") or []))
                gf = [None] * len(got)
            else:
                got = [self.bind(rt, s, args, ats, far, afs) for rt in s.ret]
                gf = [({fd: self.bind(ft, s, args, ats, far, afs) for fd, ft in f.items()} if f else None) for f in (list(s.retf) + [None] * len(got))[:len(got)]]
            if rets is None:
                retf = gf
            elif len(rets) == len(got):
                retf = [({fd: join(a.get(fd), b.get(fd)) for fd in set(a) | set(b)} if (a and b) else None) for a, b in zip(retf, gf)]
            rets = got if rets is None else [join(a, b) for a, b in zip(rets, got)] if len(rets) == len(got) else rets
        self.last_retf = (id(e), retf or [])
        self.s.calls.append({"to": targets, "args": ats, "fields": afs, "ctrl": self.ctrl(), "far": far, "line": self.line(e), "checks": self.active(),
                             "when": tuple(self.when), "zero": tuple(self.handed(a) for a in args), "fresh": self.fresh(),
                             "same": tuple((k2[1], freeze(t2)) for k2, t2 in self.same.items() if k2[0] == "s"), "picks": self.picked()})
        self.s.mixed = self.s.mixed or far or any(self.fw.summary(t).mixed for t in targets)
        if not far and view and not any(self.fw.summary(t).mixed for t in targets):
            rets = [self.swapped(t) for t in rets or []]
        if not view:
            self.wrote(None if far else targets)
        if not far and len(targets) == 1 and id(e) in self.sure and not self.in_try:
            # a function of the app that refuses what it is given, called as a statement of its own: once it has handed back,
            # what it refused is ruled out for every line that follows (`_check(o); _write(o);`, `fee = _checked(f);`)
            cs, cnode = self.fw.summary(targets[0]), self.fw.nodes[targets[0]][0]
            if not cs.busy and not cnode.get("modifiers"):
                for pb in list(cs.proved):
                    nb = self.lift(pb, args)
                    if nb is not None:
                        self.checks[-1].append(nb)
                        self.prove(nb)
        rets = rets or []
        return rets if len(rets) != 1 else rets[0]

    def bind(self, taint, s, args, ats, far, afs=()):
        """What a called function hands back, said with the values this call gave it."""
        out = {}
        for a, f in thaw(taint.items()).items():
            if a[0] == "p":
                src = self.fw.narrowed(list((ats[a[1]] if a[1] < len(ats) else {}).items()), a, afs[a[1]] if a[1] < len(afs) else None)
                for a2, f2 in src:
                    g = compose(f2, f, a2)
                    _add(out, a2, self.rebase(g, s, args, ats) if (g is f and isinstance(f, tuple)) else g)
            elif a[0] == "y":
                for a2, f2 in self.bind({a[1:]: "="}, s, args, ats, far, afs).items():
                    if f2 not in ("c", "z") and a2[0] in ("s", "p"):
                        _add(out, ("y",) + a2, f)
            elif a == CALLER and far:
                _add(out, THIS, f)
            else:
                _add(out, a, self.rebase(f, s, args, ats) if isinstance(f, tuple) else f)
        return out

    def rebase(self, f, s, args, ats):
        """A part of one of the called function's parameters is a part of what this call gave for it."""
        b = self.fw.bases[f[1]]
        i = b.get("param")
        if i is None or i >= len(args) or not args[i]:
            return "~"
        bid = len(self.fw.bases)
        self.fw.bases.append(dict(b, key=self.base_key(args[i]), text=self.text(args[i], 60), taint=dict(ats[i]),
                                  param=self.params.get(self.base_key(args[i])[1]) if self.base_key(args[i])[0] == "d" else None,
                                  fn=self.s.fid))
        return (f[0], bid)

    def token_move(self, e, name, args, ats, target, ours):
        """A call that moves a token, by the name the standards give it. Left out when the project holds the body: the
        body itself is followed."""
        if ours:
            return
        core = name.lower()
        addr = [i for i, a in enumerate(args) if a and _type(a) in flow.ADDRESS + ("address payable",)]
        nums = [i for i, a in enumerate(args) if a and re.match(r"^u?int\d*$", _type(a))]
        if core in ("transferfrom", "safetransferfrom") and len(addr) >= 2 and nums:
            self.sink("pull", e, {"from": ats[addr[0]], "to": ats[addr[1]], "amount": ats[nums[-1]], "target": target}, how="token")
        elif core in ("transfer", "safetransfer", "mint", "safemint", "mintto") and addr and nums:
            self.sink("pay", e, {"to": ats[addr[0]], "amount": ats[nums[-1]], "target": target}, how="mint" if "mint" in core else "token", runs=False)
        elif core in ("burn", "burnfrom") and addr and nums:
            self.sink("pull", e, {"from": ats[addr[0]], "to": {}, "amount": ats[nums[-1]], "target": target}, how="burn")

    # ── refusals ──
    def refuses(self, st):
        """Does this statement do nothing but refuse: a `revert`, a block of them, or one call of a function that is proved
        never to return (`flow.never_returns`)?"""
        if _refuses(st):
            return True
        k = (st or {}).get("nodeType") if isinstance(st, dict) else None
        if k == "Block":
            ss = st.get("statements") or []
            return bool(ss) and all(self.refuses(x) for x in ss)
        if k == "ExpressionStatement":
            e = _unwrap(st.get("expression"))
            if e.get("nodeType") == "FunctionCall" and e.get("kind") == "functionCall":
                did = _unwrap(e.get("expression") or {}).get("referencedDeclaration")
                return did is not None and self.fw.never(did)
        return False

    def yes_or_no(self, t=None):
        """Whether a call was refused, where a refusal of this function stands on it: in its condition, or in one it stands under."""
        return {a: "~" for x in [t or {}] + self.ctrls for a in x if a[0] == "y"}

    def gate(self, cond, node, required=False):
        """A condition that ends in a refusal: `if (cond) revert`, or `require(cond)`."""
        t = self.ev(cond)
        found, plain = self.eqs(cond, required)
        self.sink("gate", node, {"cond": t, "asked": self.yes_or_no(t)}, cond=self.text(cond, 120), eq=bool(plain and found), direct=sorted(self.stands(cond), key=repr),
                  sides=[sorted(x, key=repr) for x in self.sides(cond, required)])
        for a, b, fires, za, zb in found:
            ta, tb = a, b
            if ta or tb:
                self.sink("cmp", node, {"a": ta, "b": tb}, cond=self.text(cond, 120), fires=fires, az=za, bz=zb)
        facts = self.limits(cond, required, cond)
        for b in facts:
            self.checks[-1].append(b)
            self.prove(b)
        # a refusal that reads what the function was given, and that this reader turned into no limit on it (a product, a sum
        # kept in a local, a comparison with the time): kept as a check NOT READ, so that nobody says of that value that no
        # line limits it
        read = {b["atom"] for b in facts}
        for a, f in sorted(t.items(), key=repr):
            if a[0] == "p" and f not in ("c", "z") and a not in read:
                b = {"atom": a, "op": "?", "n": None, "other": None, "text": self.text(cond, 60), "file": self.f.path, "line": self.line(node)}
                self.checks[-1].append(b)
                self.prove(b)

    def stands(self, cond, depth=0):
        """The values that stand in a condition THEMSELVES: a stored value read there or copied to a local that is read there
        (`require(amount <= cap)`, `require(block.timestamp >= start + delay)`), and a parameter (each call that reaches the
        line says what it gave for it). An amount worked out earlier, by other lines, and compared here is no such value:
        whether its size can make the line refuse is another question."""
        c, out = _unwrap(cond), set()
        k = c.get("nodeType")
        if depth > 10 or not k:
            return out
        if k == "BinaryOperation":
            return self.stands(c.get("leftExpression"), depth + 1) | self.stands(c.get("rightExpression"), depth + 1)
        if k == "UnaryOperation":
            return self.stands(c.get("subExpression"), depth + 1)
        if k == "Conditional":
            return self.stands(c.get("condition"), depth + 1) | self.stands(c.get("trueExpression"), depth + 1) | self.stands(c.get("falseExpression"), depth + 1)
        if k == "FunctionCall":
            if c.get("kind") == "typeConversion" and c.get("arguments"):
                return self.stands(c["arguments"][0], depth + 1)
            return out.union(*(self.inside(h, lambda x: self.stands(x, depth + 1)) for h in self.helpers(c) if h))
        if k not in ("Identifier", "MemberAccess", "IndexAccess"):
            return out
        one = self.single(c)
        if one is not None and one[0] in ("s", "p"):
            return {one}
        b = self.real(c)
        t = None
        if b.get("nodeType") == "Identifier" and b.get("referencedDeclaration") in self.env:
            t = self.env[b["referencedDeclaration"]]
        elif b.get("nodeType") == "MemberAccess":
            root = self.mem_struct(b.get("expression"))
            fd = b.get("referencedDeclaration")
            if root is not None and (self.fw.decls.get(fd) or {}).get("kind") == "field":
                t = self.mem_field(root, fd, _type(_unwrap(b.get("expression"))))
        if not t:                                      # a read of storage that is not one place (an entry behind a pointer): every place it may be
            pl = self.fw.place(b) if b.get("nodeType") in ("Identifier", "MemberAccess", "IndexAccess") else None
            if pl and not pl.get("transient"):
                return {("s", x) for x in self.skeys(b, pl) if x >= 0}
            return out
        return {a for a, f in t.items() if a[0] in ("s", "p") and f == "="}

    def sides(self, cond, required, depth=0):
        """(the values that stand by themselves where MORE of them never makes this refusal fire, every other value that stands in
        it): `if (kept < amount) revert`, `require(amount <= kept)`. A number a key can only add to stops nobody at such a line."""
        c, low, high = _unwrap(cond), set(), set()
        k, op = c.get("nodeType"), c.get("operator")
        if k == "BinaryOperation" and op in ("&&", "||") and depth < 8:
            for x in (c.get("leftExpression"), c.get("rightExpression")):
                a, b = self.sides(x, required, depth + 1)
                low, high = low | a, high | b
            return low, high
        if k == "UnaryOperation" and op == "!" and depth < 8:
            return self.sides(c.get("subExpression"), not required, depth + 1)
        if k == "BinaryOperation" and op in ("<", "<=", ">", ">="):
            a, b = c.get("leftExpression"), c.get("rightExpression")
            less, more = (a, b) if (op in ("<", "<=")) != required else (b, a)
            if _unwrap(less).get("nodeType") in ("Identifier", "MemberAccess", "IndexAccess"):
                return self.stands(less), self.stands(more)
        return set(), self.stands(cond)

    def prove(self, b):
        """A limit on a parameter that stands at the top of the body, before any `return` inside a branch: it holds
        whenever the function hands back, so it holds for every line of the caller after the call."""
        if self.depth == 0 and len(self.checks) == 2 and not self.early and not self.unchecked and b["atom"][0] == "p":
            self.s.proved.append(b)

    def lift(self, pb, args):
        """A limit a called function proved on its parameters, said on what this call gave for them. None when what was
        given is not one place (a sum, an element of a list, a field below the first)."""
        def up(atom):
            i = atom[1]
            if i >= len(args) or not args[i]:
                return None
            ca = self.single(args[i])
            if ca is None or ca == THIS:
                return None
            if len(atom) == 2:
                return ca
            return (ca[0], ca[1], atom[2]) if ca[0] == "p" and len(ca) == 2 else None
        a = up(pb["atom"])
        if a is None:
            return None
        other = pb.get("other")
        if other is not None and other[0] == "p":
            other = up(other)
            if other is None:
                return None
        return dict(pb, atom=a, other=other)

    def mark(self, e):
        """A call that is a statement of its own, or the whole value a statement stores: it always ran before the next line."""
        x = _unwrap(e)
        if x.get("nodeType") == "Assignment" and x.get("operator") == "=":
            x = _unwrap(x.get("rightHandSide"))
        if x.get("nodeType") == "FunctionCall" and x.get("kind") == "functionCall":
            self.sure.add(id(x))

    def fixed(self, i):
        """Is this parameter kept in calldata, where nothing can change it after a check?"""
        pid = self.s.params[i] if i < len(self.s.params) else None
        return (self.fw.variables.get(pid) or {}).get("loc") == "calldata"

    def fact(self, tx, o, n, oa, words, at, x, other=None, cond=None):
        f = {"atom": tx, "op": o, "n": n, "other": oa, "text": words, "file": self.f.path, "line": self.line(at), "ty": _type(_unwrap(x))}
        if other is not None:
            f["oty"] = _type(_unwrap(other))
        for a in (tx, oa):
            if a is not None and len(a) == 3 and a[0] == "p" and not self.fixed(a[1]):
                # a field of a struct kept in memory can be given another value after the check (by this function, by one it
                # is handed to): the check is kept as one whose value may have changed (`@`), never as a limit
                f.update(op="@", n=None, other=None, text=self.text(cond, 60) if cond is not None else words)
        return f

    def addends(self, e, depth=0):
        """The amounts a plain sum of unsigned amounts is made of (`a + b + c`, each perhaps widened). Nothing when a part
        of it is no unsigned amount, or is cut to a smaller type."""
        b = _unwrap(e)
        if depth > 6:
            return []
        if b.get("nodeType") == "FunctionCall" and b.get("kind") == "typeConversion" and b.get("arguments"):
            inner = _unwrap(b["arguments"][0])
            mo, mi = re.match(r"^uint(\d*)$", _type(b)), re.match(r"^uint(\d*)$", _type(inner))
            if not mo or not mi or int(mi.group(1) or 256) > int(mo.group(1) or 256):
                return []
            return self.addends(inner, depth + 1)
        if b.get("nodeType") == "BinaryOperation" and b.get("operator") == "+":
            l, r = self.addends(b.get("leftExpression"), depth + 1), self.addends(b.get("rightExpression"), depth + 1)
            return l + r if l and r else []
        return [b] if re.match(r"^(uint\d*|int_const \d+)$", _type(b)) else []

    def helper(self, e):
        """A call of a small internal function that does nothing but answer a condition: (that condition, what each of
        its parameters was given, its file). Read in place, so that `if (bad(x)) revert` proves about `x` what the
        condition inside `bad` says. When a contract that inherits writes another body in its place, no single one is read."""
        its = self.helpers(e)
        return its[0] if len(its) == 1 else None

    def helpers(self, e):
        """The same for every body the call can run, None in the place of one that is not that small."""
        c = _unwrap(e)
        if c.get("nodeType") != "FunctionCall" or c.get("kind") != "functionCall" or len(self.alias) > 24:
            return []
        x = _unwrap(c.get("expression"))
        return [self.answers(c, self.fw.nodes[i], x.get("nodeType") == "Identifier") for i in self.fw.stand_ins(x.get("referencedDeclaration"))]

    def answers(self, c, got, here):
        node = got[0]
        if node.get("stateMutability") not in ("view", "pure") or node.get("visibility") not in ("internal", "private") + (("public",) if here else ()):
            return None
        ss = (node.get("body") or {}).get("statements") or []
        if len(ss) != 1 or ss[0].get("nodeType") != "Return" or not isinstance(ss[0].get("expression"), dict):
            return None
        ps = [q["id"] for q in (node.get("parameters") or {}).get("parameters", [])]
        args = c.get("arguments") or []
        if len(ps) != len(args) or len((node.get("returnParameters") or {}).get("parameters", [])) != 1 or _calls(ss[0]["expression"]):
            return None
        return ss[0]["expression"], dict(zip(ps, args)), got[1]

    def inside(self, h, fn):
        expr, al, f = h
        was = self.alias, self.alt
        merged = dict(self.alias)
        merged.update(al)
        self.alias, self.alt = merged, f
        try:
            return fn(expr)
        finally:
            self.alias, self.alt = was

    def eqs(self, cond, required, depth=0):
        """The comparisons of two addresses inside the condition of a refusal: (what each side holds, "eq" when the
        refusal fires because the two are the same, whether a side is the number zero). And whether the condition is
        made of nothing but such comparisons that fire on "the same": then it can fire only for those values."""
        c = _unwrap(cond)
        k = c.get("nodeType")
        if depth > 8:
            return [], False
        if k == "BinaryOperation" and c.get("operator") in ("==", "!="):
            a, b = c.get("leftExpression"), c.get("rightExpression")
            if _type(flow.bare(a)) in flow.ADDRESS or _type(flow.bare(b)) in flow.ADDRESS or _type(a).startswith("contract ") or _type(b).startswith("contract "):
                fires = "eq" if (c["operator"] == "==") != required else "ne"
                return [(self.ev(a), self.ev(b), fires, self.fw.number(a) == 0, self.fw.number(b) == 0)], fires == "eq"
            return [], False
        if k == "BinaryOperation" and c.get("operator") in ("||", "&&"):
            l, lp = self.eqs(c.get("leftExpression"), required, depth + 1)
            r, rp = self.eqs(c.get("rightExpression"), required, depth + 1)
            return l + r, lp and rp and c["operator"] == ("&&" if required else "||")
        if k == "UnaryOperation" and c.get("operator") == "!":
            return self.eqs(c.get("subExpression"), not required, depth + 1)
        h = self.helper(c)
        if h:
            return self.inside(h, lambda x: self.eqs(x, required, depth + 1))
        return [], False

    def limits(self, cond, required, at=None, depth=0):
        """What a refusal proves about one value, for every line after it: `if (x < A || x > B) revert` proves
        A <= x <= B; `require(x <= B)` proves x <= B; `if (bad(x)) revert` proves what the condition inside `bad` says."""
        out, c = [], _unwrap(cond)
        at = cond if at is None else at
        if depth > 8:
            return out
        split = "&&" if required else "||"
        if c.get("nodeType") == "BinaryOperation" and c.get("operator") == split:
            return self.limits(c.get("leftExpression"), required, at, depth + 1) + self.limits(c.get("rightExpression"), required, at, depth + 1)
        if c.get("nodeType") == "UnaryOperation" and c.get("operator") == "!":
            return self.limits(c.get("subExpression"), not required, at, depth + 1)
        if c.get("nodeType") == "BinaryOperation" and c.get("operator") in ("&&", "||"):
            # the other operator: the call passes when ONE of the two sides lets it (`if (x != 0 && (x < A || x > B)) revert`
            # passes for zero and for A..B). A limit holds only when each side, alone, says it
            left = self.limits(c.get("leftExpression"), required, at, depth + 1)
            right = self.limits(c.get("rightExpression"), required, at, depth + 1)
            return [b for b in left if _implied(b, right)] + [b for b in right if _implied(b, left) and b not in left]
        h = self.helper(c)
        if h:
            return self.inside(h, lambda x: self.limits(x, required, at, depth + 1))
        if c.get("nodeType") != "BinaryOperation" or c.get("operator") not in ("<", ">", "<=", ">=", "==", "!="):
            # a refusal that asks a function about a value, and the function's body is no single comparison this reader can
            # read (assembly, several steps, another contract): what was asked about is kept as a limit NOT READ, so that
            # nobody says of that value that no line limits it
            if c.get("nodeType") == "FunctionCall" and c.get("kind") == "functionCall":
                ex = _unwrap(c.get("expression") or {})
                asked = [a for a in c.get("arguments") or [] if a]
                got = self.fw.nodes.get(ex.get("referencedDeclaration"))
                if ex.get("nodeType") == "MemberAccess" and got \
                        and len((got[0].get("parameters") or {}).get("parameters", [])) == len(asked) + 1:
                    asked.append(ex.get("expression"))      # `value.fits()`: the value is the function's first parameter
                for x in asked:
                    tx = self.single(x)
                    if tx is not None and tx != THIS:
                        out.append({"atom": tx, "op": "?", "n": None, "other": None, "text": self.text(c, 60), "file": self.f.path, "line": self.line(at)})
            return out
        op = c["operator"]
        for x, other, flip in ((c.get("leftExpression"), c.get("rightExpression"), False), (c.get("rightExpression"), c.get("leftExpression"), True)):
            tx = self.single(x)
            o = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}.get(op, op) if flip else op
            if not required:                           # the refusal fires when the comparison holds: what passes is its opposite
                o = {"<": ">=", ">": "<=", "<=": ">", ">=": "<", "==": "!=", "!=": "=="}[o]
            given = self.real(other)
            moved, other = given is not flow.bare(other or {}), given
            n = self.fw.number(other)
            if tx is None or tx == THIS:
                # a sum of unsigned amounts kept under a number keeps each of them under it: outside `unchecked` a sum never wraps
                if o in ("<", "<=") and n is not None and not self.unchecked:
                    parts = self.addends(x)
                    for leaf in parts if len(parts) > 1 else []:
                        tl = self.single(leaf)
                        if tl is not None and tl != THIS:
                            out.append(self.fact(tl, o, n, None, self.text(other, 60), at, leaf, cond=c))
                continue
            oa = self.single(other) if n is None else None
            if n is None and oa is None:
                continue
            was, self.alt = self.alt, None if moved else self.alt
            words = "the contract itself" if oa == THIS else self.text(other, 60)
            self.alt = was
            out.append(self.fact(tx, o, n, oa, words, at, x, other, c))
        return out

    def real(self, e):
        """An expression, with a helper's parameter replaced by what was passed for it."""
        b = flow.bare(e or {})
        for _ in range(8):
            if b.get("nodeType") == "Identifier" and b.get("referencedDeclaration") in self.alias:
                b = flow.bare(self.alias[b["referencedDeclaration"]])
            else:
                break
        return b

    def single(self, e):
        """The one origin an expression is exactly (a parameter never given another value, a stored value), or None."""
        b = self.real(e)
        if b.get("nodeType") == "Identifier" and b.get("name") == "this" and b.get("referencedDeclaration") not in self.fw.variables:
            return THIS
        if b.get("nodeType") == "Identifier" and b.get("referencedDeclaration") in self.params and b["referencedDeclaration"] not in self.assigned \
                and b["referencedDeclaration"] not in self.env:
            return ("p", self.params[b["referencedDeclaration"]])
        if b.get("nodeType") in ("Identifier", "MemberAccess", "IndexAccess"):
            pl = self.fw.place(b)
            if pl and not pl.get("transient"):
                keys = self.skeys(b, pl)
                if len(keys) == 1 and keys[0] >= 0 and "struct " not in _type(b):
                    return ("s", keys[0])
        if b.get("nodeType") == "MemberAccess":
            base = self.real(b.get("expression"))
            d, fd = base.get("referencedDeclaration"), b.get("referencedDeclaration")
            decl = self.fw.decls.get(fd) or {}
            if base.get("nodeType") == "Identifier" and d in self.params and d not in self.assigned and d not in self.env \
                    and (d, fd) not in self.env and decl.get("kind") == "field" and _scalar(decl.get("type", "")) \
                    and (self.fw.variables.get(d) or {}).get("loc") in ("calldata", "memory"):
                return ("p", self.params[d], fd)       # one field, itself one value, of a struct this function was given
        if b.get("nodeType") == "Identifier" and b.get("referencedDeclaration") in self.env:
            t = self.env[b["referencedDeclaration"]]
            if len(t) == 1 and next(iter(t.values())) == "=" and b["referencedDeclaration"] not in self.assigned:
                return next(iter(t))
        return None

    # ── statements ──
    def run(self):
        node = self.node
        self.checks.append([])
        for m in node.get("modifiers") or []:
            ref = (m.get("modifierName") or {}).get("referencedDeclaration")
            if m.get("kind") == "baseConstructorSpecifier" or ref is None:
                for a in m.get("arguments") or []:
                    self.ev(a)
                continue
            ts = self.fw.targets(ref)
            ats = [self.ev(a) for a in m.get("arguments") or []]
            if ts:
                for t in ts:
                    self.fw.summary(t)
                self.wrote(ts)
                self.s.calls.append({"to": ts, "args": ats, "ctrl": {}, "far": False, "line": self.line(m), "checks": []})
            elif any(ats):
                # a modifier of a dependency, given a value: whether it refuses on it, or keeps it, is in a body nobody followed
                self.lose(m, f"runs the modifier `{(m.get('modifierName') or {}).get('name') or '?'}`, whose body is kept outside the code this reader "
                             "follows (a base contract of a dependency): what that body does with what it is given is not followed", join(*ats))
        body = node.get("body")
        if isinstance(body, dict):
            self.block(body)
        for i, d in enumerate(self.rets):
            named = d in self.env or any(isinstance(k2, tuple) and k2[0] == d for k2 in self.env)
            if d in self.env:
                self.returned[i] = join(self.returned[i], self.env[d])
            for k2, t2 in self.env.items():
                if isinstance(k2, tuple) and k2[0] == d:
                    self.returned[i] = join(self.returned[i], t2)
            if named and "struct " in self.ret_types[i] and not self.ret_types[i].startswith("mapping"):
                v = self.fw.variables.get(d) or {}
                tops = self.top_fields(self.ret_types[i])
                self.note_ret(i, {fd: self.mem_field(d, fd, self.ret_types[i]) for fd in tops} if tops and v.get("loc") != "storage" else None, {})
        self.s.ret = self.returned
        self.s.retf = [f if isinstance(f, dict) and f else None for f in self.returnedf]
        r = self.fw.functions.get(self.s.fid) or {}
        if r.get("visibility") in ("external", "public") and r.get("mutability") in ("view", "pure") and r.get("where") == "src":
            for i, t in enumerate(self.returned):
                types = r.get("returns") or []
                ty = types[i][0] if i < len(types) and isinstance(types[i], (list, tuple)) else ""
                if t:
                    self.sink("answer", node, {"value": t}, type=ty, slot=i)

    def block(self, b):
        self.checks.append([])
        was, ran = self.same, self.ran
        for st in b.get("statements") or []:
            self.stmt(st)
        self.back(was, ran)
        self.checks.pop()

    def branch(self, st):
        if not isinstance(st, dict):
            return
        self.depth += 1
        if st.get("nodeType") == "Block":
            self.block(st)
        else:
            self.checks.append([])
            was, ran = self.same, self.ran
            self.stmt(st)
            self.back(was, ran)
            self.checks.pop()
        self.depth -= 1

    def stmt(self, st):
        if not isinstance(st, dict):
            return
        k = st.get("nodeType")
        if k == "UncheckedBlock":
            self.unchecked += 1
            self.block(st)
            self.unchecked -= 1
        elif k == "Block":
            self.block(st)
        elif k == "ExpressionStatement":
            self.mark(st.get("expression"))
            self.ev(st.get("expression"))
        elif k == "VariableDeclarationStatement":
            ds = st.get("declarations") or []
            init = st.get("initialValue")
            self.mark(init)
            if init is None:
                for d in ds:
                    if d:
                        self.env[d["id"]] = {}
                return
            if len(ds) != 1:
                parts = self.multi(init, len(ds))
                fs = list(self.mf) + [None] * len(ds)
            else:
                t, f = self.ev_struct(init)
                parts, fs = [t], [f]
            for d, t, f in zip(ds, parts, fs):
                if not d:
                    continue
                if d.get("storageLocation") == "storage":
                    continue                           # a pointer: reads and writes through it are placed where they happen
                if f and "struct " in _type(d):        # a struct in memory: each field keeps its own value
                    self.set_struct(d["id"], f, self.ctrl())
                    continue
                self.env[d["id"]] = join(t, self.ctrl())
        elif k == "IfStatement":
            cond = st.get("condition")
            n = self.ran
            if self.refuses(st.get("trueBody")) and not st.get("falseBody"):
                self.gate(cond, st)
                self.same = {**self.same, **self.under(cond, False, n)}
                return
            t, asks = self.decides(cond), self.asks(cond)
            self.ctrls.append(t)
            for body, yes in ((st.get("trueBody"), True), (st.get("falseBody"), False)):
                self.when += [(asks[0], asks[1] == yes)] if asks else []
                was, ran = self.same, self.ran
                self.same = {**was, **(self.under(cond, yes, n) if isinstance(body, dict) else {})}
                self.branch(body)
                self.back(was, ran)
                self.when = self.when[:-1] if asks else self.when
            self.ctrls.pop()
            if _has([st.get("trueBody"), st.get("falseBody")], ("Return", "Break", "Continue")):
                self.sticky = join(self.sticky, t)
            if _leaves(st.get("trueBody")) and not st.get("falseBody"):        # `if (asset != feeToken) { …; return; }`: what is left is the other case
                self.same = {**self.same, **self.under(cond, False, n)}
        elif k in ("ForStatement", "WhileStatement", "DoWhileStatement"):
            if isinstance(st.get("initializationExpression"), dict):
                self.stmt(st["initializationExpression"])
            for _ in range(2):                         # twice: a value set at the end of a turn is read at the start of the next
                t = self.decides(st.get("condition")) if isinstance(st.get("condition"), dict) else {}
                self.ctrls.append(t)
                self.branch(st.get("body"))
                if isinstance(st.get("loopExpression"), dict):
                    self.depth += 1
                    self.stmt(st["loopExpression"])
                    self.depth -= 1
                self.ctrls.pop()
        elif k == "Return":
            if self.depth > 0 or len(self.checks) > 2:
                self.early = True
            e = st.get("expression")
            if e is not None and self.rets:
                if len(self.rets) != 1:
                    parts = self.multi(e, len(self.rets))
                    fs = list(self.mf)
                else:
                    t, f = self.ev_struct(e)
                    parts, fs = [t], [f]
                c = self.ctrl()
                for i, t in enumerate(parts[:len(self.rets)]):
                    self.returned[i] = join(self.returned[i], t, c)
                    self.note_ret(i, fs[i] if i < len(fs) else None, c)
        elif k == "EmitStatement":
            self.ev(st.get("eventCall"))
        elif k == "RevertStatement":
            self.ev(st.get("errorCall"))
            if self.yes_or_no():
                self.sink("gate", st, {"asked": self.yes_or_no()}, cond=self.text(st, 120))
        elif k == "TryStatement":
            was, self.in_try = self.in_try, True
            call = _unwrap(st.get("externalCall"))
            got = self.call(call) if call.get("nodeType") == "FunctionCall" else self.ev(call)
            self.in_try = was
            got = got if isinstance(got, list) else [got]
            whole = join(*got)
            cx = _unwrap(call.get("expression")) if call.get("nodeType") == "FunctionCall" else {}
            if cx.get("nodeType") == "FunctionCallOptions":
                cx = _unwrap(cx.get("expression"))
            decided = join(ctrl(self.ev(cx.get("expression"))) if cx.get("nodeType") == "MemberAccess" else {}, {EXT: "c"})
            for i, cl in enumerate(st.get("clauses") or []):
                ps = (cl.get("parameters") or {}).get("parameters", []) if cl.get("parameters") else []
                for j, p in enumerate(ps):
                    self.env[p["id"]] = (got[j] if i == 0 and j < len(got) and len(got) == len(ps) else weak(whole)) if i == 0 else weak(join(whole, {EXT: "~"}))
                self.ctrls.append(decided)
                self.branch(cl.get("block"))
                self.ctrls.pop()
        elif k == "InlineAssembly":
            self.assembly(st)

    def held_answer(self, ops):
        """What a refusal of a call made in assembly does to the function. A block that has no way to end the call by itself hands
        the yes or no, and the answer, to the names it writes, and each line that refuses on one of those is read as such: the
        refusal alone stops nothing. Not known when the block can end the call, or when a second block could read the memory."""
        ends = ops & {"revert", "return", "invalid", "stop", "selfdestruct"}
        return "" if ends or len(samekey._all(self.node, ("InlineAssembly",))) != 1 else "on"

    def assembly(self, st):
        ops = set()
        _walk_yul(st.get("AST") or {}, ops)
        mixed, locs, slots = {}, [], []
        for ref in st.get("externalReferences") or []:
            d = ref.get("declaration")
            v = self.fw.variables.get(d)
            if v is None:
                continue
            if ref.get("isSlot") or ref.get("isOffset"):
                slots.append(d)
            elif v["const"]:
                continue
            elif v["state"]:
                slots.append(d)
            else:
                locs.append(d)
                t = self.ident({"referencedDeclaration": d, "nodeType": "Identifier"})
                self.empty(st, t)
                mixed = join(mixed, weak(t))
        keys = []
        for d in slots:
            v = self.fw.variables[d]
            fs = self.fw.all_fields(v.get("type", ""))
            keys += fs if fs else ([d] if v["state"] else [])
        if ops & YUL_READS:
            if keys:
                for i in keys:
                    _add(mixed, ("s", i), "~")
                    self.empty(st, {("s", i): "="})
            else:
                _add(mixed, UNPLACED, "~")
                self.fw.lost.append({"file": self.f.path, "line": self.line(st), "why": "loads storage in assembly at a slot no declaration names",
                                     "fn": self.s.fid, "text": "assembly", "read": True})
        if "tload" in ops:
            _add(mixed, TRANSIENT, "~")
        if ops & {"call", "staticcall", "delegatecall", "callcode", "returndatacopy", "extcodesize", "balance", "selfbalance"}:
            _add(mixed, EXT, "~")
        mixed = join(mixed, self.ctrl())
        if ops & YUL_WRITES:
            if keys:
                for i in keys:
                    self.same.pop(("s", i), None)
                    self.s.puts.add(i)
                    self.sink("write", st, {"value": mixed}, key=i, how="mix", name=self.name_of(i) if i in self.fw.decls else self.fw.variables.get(i, {}).get("name", "?"),
                              const="", entry=i in self.fw.entry_fields)
            else:
                self.lose(st, "stores in assembly at a slot no declaration names", mixed)
                self.wrote()
        if "tstore" in ops and any(a[0] in ("s", "p") for a in mixed):
            self.lose(st, "keeps a value in transient storage in assembly, where this reader does not follow it", mixed)
        if ops & {"call", "callcode"}:
            self.sink("pay", st, {"to": mixed, "amount": mixed}, how="coin", runs=True, asm=True, then="")
            self.sink("extcall", st, {"target": mixed, "args": mixed}, name="call", view=False, ours=False, then="")
        if "delegatecall" in ops:
            self.sink("delegate", st, {"target": mixed, "args": mixed}, name="delegatecall", view=False, ours=False)
        if "staticcall" in ops:
            self.sink("extcall", st, {"target": mixed, "args": mixed}, name="staticcall", view=True, ours=False, then=self.held_answer(ops))
        if "revert" in ops and mixed:
            self.sink("gate", st, {"cond": mixed}, cond="assembly")
        if ops & {"create", "create2"}:
            self.sink("create", st, {"args": mixed})
        if ops & {"call", "callcode", "delegatecall", "create", "create2"}:
            self.wrote()
        if "selfdestruct" in ops:
            self.sink("pay", st, {"to": mixed, "amount": {}}, how="coin", runs=False, all=True)
        for d in locs:
            old = self.env.get(d)
            if old is None and d in self.params:
                old = {("p", self.params[d]): "="}
                self.assigned.add(d)
            self.env[d] = join(old, mixed)
        for i, d in enumerate(self.rets):
            if d in locs:
                self.returnedf[i] = False
            if d in locs and ("return" in ops):
                self.returned[i] = join(self.returned[i], mixed)
        if "return" in ops:
            for i in range(len(self.returned)):
                self.returned[i] = join(self.returned[i], mixed)
                self.returnedf[i] = False


def _next_id(fw):
    fw._sid = getattr(fw, "_sid", 0) + 1
    return fw._sid
