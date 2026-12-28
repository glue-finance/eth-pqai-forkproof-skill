"""What every value of the code is, in the terms of the call that computed it.

`flow.py` follows one value, the caller. This module follows all of them: for an expression it answers with a small tree
whose leaves are the caller, an argument of the function, a constant, a stored value (with the keys it is kept under), the
answer of another contract, the time. A local variable is read as everything it is ever given, a call of the project's own
code as what that code returns for those arguments, assembly by the values it names. `direct.py` asks it what an argument
is used for, `loss.py` what an amount is compared with, `publishes.py` where a field of an event comes from.

It never guesses. What it cannot follow (memory read at an address no variable names, a function held in a variable, a
storage slot computed in assembly) is a leaf of its own, `un`, with its line, and whoever asks has to treat it as unknown.
Where a variable is given several values, all of them count: the answer says what the value can be, never which one it is.

It reads the compiler's tree of every file, a dependency's too: a payment or an event of an inherited library is the
project's own.

The nodes, each a tuple kept once and named by its number:

  ("c", text, number)                a literal, a constant, an immutable, a member of an enum
  ("caller",) ("this",) ("env", x)   whoever calls, this contract, a value of the block or of the transaction
  ("p", variable, path)              an argument of the function; `path` names the member of a struct, "[]" an element
  ("s", root, path, keys)            a stored place, and what is read from it; one key for each "[]" of the path
  ("st", rest, members) ("arr", x, n) ("tup", xs)    a struct, a list, several values
  ("op", sign, xs, once) ("hash", xs) ("sig", xs)    computed, hashed, recovered from a signature
  ("enc", xs, name)                  packed into bytes; `name`: the function whose call it is, when it is one
  ("any", variable, xs)              one of several values
  ("call", fns, at, args, once, far)    what a function of the project answers; `inner` works it out for these arguments
  ("ext", name, fn, view, xs, once, at)    what another contract answers
  ("tl", slot)                       a value kept for the length of the transaction
  ("rec", x)                         the same value again (a loop)
  ("un", why, file, line)            not followed
"""
import re

import flow

BLOCK = {"timestamp": "block.timestamp", "number": "block.number", "chainid": "block.chainid", "coinbase": "block.coinbase",
         "prevrandao": "block.prevrandao", "difficulty": "block.prevrandao", "gaslimit": "block.gaslimit", "basefee": "block.basefee",
         "blobbasefee": "block.blobbasefee"}
UNITS = {"wei": 1, "gwei": 10 ** 9, "ether": 10 ** 18, "seconds": 1, "minutes": 60, "hours": 3600, "days": 86400, "weeks": 604800}
MOVES = {"transfer", "transferFrom", "safeTransfer", "safeTransferFrom", "safeTransferETH", "sendValue", "safeTransferFrom2", "safeMint"}
COMPARES = ("==", "!=", "<", "<=", ">", ">=")
FLIP = {"<": ">", "<=": ">=", ">": "<", ">=": "<=", "==": "==", "!=": "!="}
NOT = {"<": ">=", "<=": ">", ">": "<=", ">=": "<", "==": "!=", "!=": "=="}
MOST = 9000                          # the most facts one function keeps, its callees' included; past it the reader says so
DEEP = 70                            # the deepest chain of calls it follows


def _type(n):
    return ((n or {}).get("typeDescriptions") or {}).get("typeString", "") or ""


def _name(e):
    return (e or {}).get("memberName") or (e or {}).get("name") or ""


class Values:
    def __init__(self, asts, files, decls, functions, impls, who, where, conditions, runtime=()):
        """`asts`: path -> the compiler's tree. `files`: file id -> its text. `functions`, `impls`, `who`, `where`: the
        indexer's records, which function of the project answers one of an interface, who the caller is, and whose file a
        path is. `conditions`: the indexer's reader of the conditions that refuse a call. `runtime`: hand-written edges."""
        self.functions, self.impls, self.who, self.decls, self.where = functions, impls, who, decls, where
        self.conditions = conditions
        self.N, self._ids = [], {}
        self.fn, self.var, self.struct, self.enum, self.udvt, self.contract, self.event = {}, {}, {}, {}, {}, {}, {}
        self.home, self.source, self.slot_type = {}, {}, {}
        self.by_path = {f.path: f for f in files.values()}
        for path, s in asts.items():
            f = self.by_path.get(path)
            if f is not None:
                for top in s["ast"].get("nodes", []):
                    self._declare(top, f, None)
        self.replaced = {}
        for fid, n in self.fn.items():
            for b in n.get("baseFunctions") or n.get("baseModifiers") or []:
                self.replaced.setdefault(b, []).append(fid)
        self.edges = {}
        for e in runtime:
            if e.get("ok") and e.get("returnsTo") != "caller":
                self.edges.setdefault(e["from"], []).append(e["to"])
        self._defs, self._lets, self._e, self._v, self._ret, self._facts, self._own, self._mut, self._subst = {}, {}, {}, {}, {}, {}, {}, {}, {}
        self._open, self._hit, self._tried, self.kept = set(), set(), {}, {}
        self._params, self._leaves, self._inner, self._inside, self._back = {}, {}, {}, {}, {}
        self.ZERO = self.mk("c", "0", 0)

    # ── the tree of declarations ──
    def _declare(self, n, f, contract):
        nt, i = n.get("nodeType"), n.get("id")
        if nt == "ContractDefinition":
            self.contract[i] = n
            self.source[i] = f
            for x in n.get("nodes", []):
                self._declare(x, f, i)
        elif nt in ("FunctionDefinition", "ModifierDefinition"):
            self.fn[i] = n
            self.home[i], self.source[i] = contract, f
            for x in ((n.get("parameters") or {}).get("parameters") or []) + ((n.get("returnParameters") or {}).get("parameters") or []):
                self.var[x["id"]] = x
        elif nt == "VariableDeclaration":
            self.var[i] = n
            self.home[i], self.source[i] = contract, f
        elif nt == "StructDefinition":
            self.struct[i] = n
            for x in n.get("members", []):
                self.home[x["id"]] = i
        elif nt == "EnumDefinition":
            self.enum[i] = n
        elif nt == "UserDefinedValueTypeDefinition":
            self.udvt[i] = n
        elif nt == "EventDefinition":
            self.event[i] = n
            self.home[i], self.source[i] = contract, f

    def _typed(self, t):
        """The declaration a type's name stands for. A tree put together from several runs of the compiler can hold a
        number that no declaration has: the name decides then, when one declaration alone carries it."""
        r = t.get("referencedDeclaration")
        if r in self.struct or r in self.enum or r in self.contract or r in self.udvt or r is None:
            return r
        name = ((t.get("pathNode") or {}).get("name") or t.get("name") or "").split(".")[-1]
        them = [i for of in (self.struct, self.enum, self.contract, self.udvt) for i, n in of.items() if n.get("name") == name]
        return them[0] if len(them) == 1 else r

    def abi(self, t):
        """The type of a parameter as a signature writes it, or None for one that no call can carry."""
        nt = (t or {}).get("nodeType")
        if nt == "ElementaryTypeName":
            name = t.get("name", "")
            return {"uint": "uint256", "int": "int256", "byte": "bytes1", "address payable": "address"}.get(name, name)
        if nt == "UserDefinedTypeName":
            r = self._typed(t)
            if r in self.struct:
                inner = [self.abi(m.get("typeName")) for m in self.struct[r].get("members", [])]
                return None if None in inner else "(" + ",".join(inner) + ")"
            return "uint8" if r in self.enum else "address" if r in self.contract else self.abi(self.udvt[r].get("underlyingType")) if r in self.udvt else None
        if nt == "ArrayTypeName":
            base = self.abi(t.get("baseType"))
            m = re.search(r"\[(\d*)\](?: \w+(?: \w+)?)?$", _type(t))
            return None if base is None or not m else base + "[" + m.group(1) + "]"
        return None

    def kind_of(self, t):
        """(kind, declaration, the type of an element) of a type's node: value, struct, enum, contract, array, mapping."""
        nt = (t or {}).get("nodeType")
        if nt == "UserDefinedTypeName":
            r = self._typed(t)
            return ("struct" if r in self.struct else "enum" if r in self.enum else "contract" if r in self.contract else "value", r, None)
        if nt == "ArrayTypeName":
            return ("array", None, t.get("baseType"))
        if nt == "Mapping":
            return ("mapping", None, t.get("valueType"))
        return ("value", None, None)

    def type_at(self, root, path):
        """The type's node of what stands at a stored place, or None: the variable's own, followed down the path."""
        t = (self.var.get(root) or {}).get("typeName") if isinstance(root, int) else self.slot_type.get(root) if root[0] == "slot" else \
            (self.var.get(root[1]) or {}).get("typeName") if root[0] == "p" else None
        for m in path:
            kind, r, of = self.kind_of(t)
            if m == "[]":
                t = of
            else:
                t = next((x.get("typeName") for x in (self.struct.get(r) or {}).get("members", []) if x.get("name") == m), None)
        return t

    def number_type(self, t):
        """Is this the type of a number, a yes or no, or a choice of a list?"""
        kind, r, _ = self.kind_of(t)
        if kind == "enum":
            return True
        name = self.abi(t) or ""
        return kind == "value" and bool(re.match(r"^(u?int\d*|bool)$", name))

    # ── nodes ──
    def mk(self, *t):
        i = self._ids.get(t)
        if i is None:
            i = self._ids[t] = len(self.N)
            self.N.append(t)
        return i

    def un(self, why, f, node):
        return self.mk("un", why, f.path if f else "", f.line_of(node["src"]) if f and isinstance(node, dict) and "src" in node else 0)

    def any(self, v, xs):
        got = []
        for x in xs:
            for y in (self.N[x][2] if self.N[x][0] == "any" and self.N[x][1] == v else (x,)):
                if y not in got and self.N[y] != ("rec", v):
                    got.append(y)
        return got[0] if len(got) == 1 else self.mk("any", v, tuple(got)) if got else self.mk("rec", v)

    def member(self, n, m):
        """The member `m` of a value."""
        t = self.N[n]
        k = t[0]
        if k == "st":
            got = [x for name, x in t[2] if name == m]
            if t[1] is not None:
                got.append(self.member(t[1], m))
            return self.any(0, got) if got else self.ZERO
        if k == "p":
            return self.mk("p", t[1], t[2] + (m,))
        if k == "s":
            return self.mk("s", t[1], t[2] + (m,), t[3])
        if k == "any":
            return self.any(t[1], [self.member(x, m) for x in t[2]])
        if k == "tup":
            return t[1][m] if isinstance(m, int) and m < len(t[1]) else n
        if k == "arr":
            return (t[2] if t[2] is not None else self.ZERO) if m == "length" else n
        if k == "call":
            return self.mk("call", t[1], t[2] + (m,), t[3], t[4], t[5])
        if k == "ext":
            return self.mk("ext", t[1], t[2], t[3], t[4], t[5], t[6] + (m,))
        if k == "rec":
            return n
        return n if m != "length" else self.mk("op", "length", (n,), 0)

    def element(self, n, i):
        """An element of a list, or the entry of a mapping under the key `i`."""
        t = self.N[n]
        k = t[0]
        if k == "p":
            return self.mk("p", t[1], t[2] + ("[]",))
        if k == "s":
            return self.mk("s", t[1], t[2] + ("[]",), t[3] + (i,))
        if k == "any":
            return self.any(t[1], [self.element(x, i) for x in t[2]])
        if k == "arr":
            return t[1] if t[1] is not None else self.ZERO
        if k == "st":
            got = [x for name, x in t[2] if name == "[]"] + ([self.element(t[1], i)] if t[1] is not None else [])
            return self.any(0, got) if got else self.ZERO
        if k == "call":
            return self.mk("call", t[1], t[2] + ("[]",), t[3], t[4], t[5])
        if k == "ext":
            return self.mk("ext", t[1], t[2], t[3], t[4], t[5], t[6] + ("[]",))
        return n if k in ("un", "rec", "c", "env") else self.mk("op", "[]", (n, i), 0)

    def at(self, n, path):
        for m in path:
            n = self.element(n, self.ZERO) if m == "[]" else self.member(n, m)
        return n

    # ── what a function's variables are given ──
    def defs(self, fid):
        """{variable: [(path, kind, ...)]} of one function: everything it is given, whole or in a part."""
        got = self._defs.get(fid)
        if got is not None:
            return got
        got = self._defs[fid] = {}
        lets = self._lets[fid] = {}
        n = self.fn[fid]

        def give(target, how):
            t, path = flow._unwrap(target) if isinstance(target, dict) else {}, []
            if t.get("nodeType") == "TupleExpression":
                for i, c in enumerate(t.get("components") or []):
                    if c:
                        give(c, ("part", how, i))
                return
            while t.get("nodeType") in ("MemberAccess", "IndexAccess"):
                path.insert(0, t.get("memberName") if t["nodeType"] == "MemberAccess" else "[]")
                t = flow._unwrap(t.get("expression") if t["nodeType"] == "MemberAccess" else t.get("baseExpression"))
            v = self.var.get(t.get("referencedDeclaration")) if t.get("nodeType") == "Identifier" else None
            if not v or v.get("stateVariable") or (path and v.get("storageLocation") == "storage"):
                return
            got.setdefault(v["id"], []).append((tuple(path), how))

        stack = [n.get("body") or {}]                   # every local variable first: what is given to one can stand above it
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack.extend(x)
            elif isinstance(x, dict):
                if x.get("nodeType") == "VariableDeclaration" and "id" in x:
                    self.var[x["id"]] = x
                stack.extend(v for k, v in x.items() if k not in ("documentation", "typeDescriptions") and isinstance(v, (dict, list)))
        stack = [n.get("body") or {}]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack.extend(x)
                continue
            if not isinstance(x, dict):
                continue
            nt = x.get("nodeType")
            if nt == "VariableDeclarationStatement":
                ds = x.get("declarations") or []
                if x.get("initialValue"):
                    for i, d in enumerate(ds):
                        if d:
                            how = ("e", x["initialValue"]) if len(ds) == 1 else ("part", ("e", x["initialValue"]), i)
                            got.setdefault(d["id"], []).append(((), how))
            elif nt == "Assignment":
                give(x.get("leftHandSide"), ("e", x.get("rightHandSide")) if x.get("operator") == "=" else
                     ("op", x.get("operator", "")[:-1], [x.get("leftHandSide"), x.get("rightHandSide")], x["id"]))
            elif nt == "UnaryOperation" and x.get("operator") in ("++", "--"):
                give(x.get("subExpression"), ("op", x["operator"], [x.get("subExpression")], x["id"]))
            elif nt == "InlineAssembly":
                self._yul_defs(x, got, lets)
                continue
            elif nt == "FunctionCall" and x.get("kind") == "functionCall":
                # a list or a struct in memory that is handed on can be written by the function that gets it
                b = self.bind(x, fid)
                if b and b["targets"]:
                    for j, a in enumerate(b["args"]):
                        t, path = flow._unwrap(a), []
                        while t.get("nodeType") in ("MemberAccess", "IndexAccess"):
                            path.insert(0, t.get("memberName") if t["nodeType"] == "MemberAccess" else "[]")
                            t = flow._unwrap(t.get("expression") if t["nodeType"] == "MemberAccess" else t.get("baseExpression"))
                        v = self.var.get(t.get("referencedDeclaration")) if t.get("nodeType") == "Identifier" else None
                        if v and not v.get("stateVariable") and v.get("storageLocation") == "memory" and _type(a).endswith(("memory", "memory ptr", "memory pointer")) or \
                                (v and not v.get("stateVariable") and v.get("storageLocation") == "memory" and " memory" in _type(a) + " "):
                            got.setdefault(v["id"], []).append((tuple(path), ("mut", x, j)))
            stack.extend(v for k, v in x.items() if k != "documentation" and isinstance(v, (dict, list)))
        # a second name for the same place in memory (`Row memory r = rows[i]`): what is written through one is read by the other
        for v, ds in list(got.items()):
            if (self.var.get(v) or {}).get("storageLocation") != "memory":
                continue
            for path, how in list(ds):
                if path or how[0] != "e":
                    continue
                t, up = flow._unwrap(how[1]), []
                while t.get("nodeType") in ("MemberAccess", "IndexAccess"):
                    up.insert(0, t.get("memberName") if t["nodeType"] == "MemberAccess" else "[]")
                    t = flow._unwrap(t.get("expression") if t["nodeType"] == "MemberAccess" else t.get("baseExpression"))
                o = self.var.get(t.get("referencedDeclaration")) if t.get("nodeType") == "Identifier" else None
                if o and not o.get("stateVariable") and o.get("storageLocation") == "memory" and o["id"] != v:
                    got.setdefault(o["id"], []).extend((tuple(up) + p2, h2) for p2, h2 in ds if p2)
        return got

    def _yul_defs(self, x, got, lets):
        ext = {q.get("src"): q for q in x.get("externalReferences") or []}
        stack = [x.get("AST") or {}]
        while stack:
            y = stack.pop()
            if isinstance(y, list):
                stack.extend(y)
                continue
            if not isinstance(y, dict):
                continue
            nt = y.get("nodeType")
            if nt == "YulVariableDeclaration" and y.get("value"):
                for i, q in enumerate(y.get("variables") or []):
                    lets.setdefault((x["id"], q.get("name")), []).append(y["value"])
            elif nt == "YulAssignment":
                for q in y.get("variableNames") or []:
                    r = ext.get(q.get("src"))
                    if r is None:
                        lets.setdefault((x["id"], q.get("name")), []).append(y.get("value"))
                    elif r.get("suffix") == "slot" or r.get("isSlot"):
                        got.setdefault(r.get("declaration"), []).append(((), ("slot", y.get("value"), x)))
                    elif r.get("suffix") in ("offset", "length") or r.get("isOffset"):
                        got.setdefault(r.get("declaration"), []).append((("[]",), ("yul", y.get("value"), x)))
                    else:
                        got.setdefault(r.get("declaration"), []).append(((), ("yul", y.get("value"), x)))
            elif nt == "YulFunctionCall" and (y.get("functionName") or {}).get("name") in ("mstore", "mstore8", "mcopy", "calldatacopy", "returndatacopy"):
                # memory written through a variable: its content is given what is written
                into = []
                s2 = [(y.get("arguments") or [None])[0]]
                while s2:
                    z = s2.pop()
                    if isinstance(z, list):
                        s2.extend(z)
                    elif isinstance(z, dict):
                        if z.get("nodeType") == "YulIdentifier" and ext.get(z.get("src")) is not None:
                            into.append(ext[z["src"]].get("declaration"))
                        s2.extend(v for v in z.values() if isinstance(v, (dict, list)))
                for d in into:
                    v = self.var.get(d) or {}
                    if v.get("storageLocation") == "memory" and not v.get("stateVariable"):
                        got.setdefault(d, []).append((("[]",), ("yulmem", y, x)))
            stack.extend(v for v in y.values() if isinstance(v, (dict, list)))

    def _how(self, how, fid):
        k = how[0]
        f = self.source[fid]
        if k == "e":
            return self.value(how[1], fid)
        if k == "part":
            return self.member(self._how(how[1], fid), how[2])
        if k == "op":
            return self.mk("op", how[1], tuple(self.value(x, fid) for x in how[2]), how[3])
        if k == "yul":
            return self.yul(how[1], how[2], fid)
        if k == "yulmem":
            args = how[1].get("arguments") or []
            if how[1]["functionName"]["name"] in ("calldatacopy",):
                return self.mk("env", "the call's own data")
            if how[1]["functionName"]["name"] == "returndatacopy":
                return self._block(how[2], fid)
            return self.mk("op", "bytes", tuple(self.yul(a, how[2], fid) for a in args[1:2]), 0)
        if k == "slot":
            return self._slot(how[1], how[2], fid)
        if k == "mut":
            return None
        return self.un("a value given in a way the reader does not know", f, {})

    def variable(self, v, fid):
        """Everything a local variable or an argument can hold."""
        got = self._v.get((v, fid))
        if got is not None:
            return got
        if v in self._open:
            self._hit.add(v)
            return self.mk("rec", v)
        self._open.add(v)
        n = self.var.get(v) or {}
        whole, parts = [], {}
        ps = [p.get("id") for p in (self.fn[fid].get("parameters") or {}).get("parameters") or []]
        if v in ps:
            whole.append(self.mk("s", ("p", v), (), ()) if n.get("storageLocation") == "storage" else self.mk("p", v, ()))
        for path, how in self.defs(fid).get(v, ()):
            if how[0] == "mut":
                for name, x in self._mutated(how[1], how[2], fid):
                    if path:
                        x, name = self.mk("st", None, ((name, x),)), path[-1]
                        for m in reversed(path[:-1]):
                            x, name = self.mk("st", None, ((name, x),)), m
                    parts.setdefault(name, []).append(x)
                continue
            x = self._how(how, fid)
            if how[0] == "slot" and self.N[x][0] == "s":
                self.slot_type[self.N[x][1]] = n.get("typeName")
            if not path:
                whole.append(x)
            else:
                for m in reversed(path[1:]):
                    x = self.mk("st", None, ((m, x),))
                parts.setdefault(path[0], []).append(x)
        rest = self.any(v, whole) if whole else None
        if parts:
            mem = []
            for name, xs in sorted(parts.items(), key=lambda kv: str(kv[0])):
                sts = [x for x in dict.fromkeys(xs) if self.N[x][0] == "st" and self.N[x][1] is None]
                if len(sts) > 1:                                # parts of one inner struct, given one by one
                    inner = {}
                    for s in sts:
                        for m, y in self.N[s][2]:
                            inner.setdefault(m, []).append(y)
                    xs = [x for x in xs if x not in sts] + [self.mk("st", None, tuple((m, self.any(0, ys)) for m, ys in sorted(inner.items(), key=lambda kv: str(kv[0]))))]
                mem.append((name, self.any(0, xs)))
            out = self.mk("st", rest, tuple(mem))
        else:
            out = rest if rest is not None else self.ZERO
        self._open.discard(v)
        self._hit.discard(v)
        if not (self._hit & self._open):
            self._v[(v, fid)] = out
        return out

    def _mutated(self, call, j, fid):
        """What a call writes into the list or the struct it is given as argument `j`: [(member, value)]."""
        b = self.bind(call, fid)
        out = []
        for g in b["targets"]:
            ps = [p.get("id") for p in (self.fn[g].get("parameters") or {}).get("parameters") or []]
            if j >= len(ps) or not self.fn[g].get("body"):
                continue
            if not self.writes_into(g, j):
                continue
            t = self.N[self.variable(ps[j], g)]
            if t[0] == "st":
                env = self.env(b, g, fid)
                out += [(m, self.subst(x, env)) for m, x in t[2]]
        return out

    def writes_into(self, g, j):
        """Can this function write into the list or the struct in memory it is given as argument `j`?"""
        got = self._mut.get((g, j))
        if got is None:
            self._mut[(g, j)] = False
            ps = [p.get("id") for p in (self.fn[g].get("parameters") or {}).get("parameters") or []]
            got = False
            for path, how in self.defs(g).get(ps[j], ()) if j < len(ps) else ():
                if how[0] == "mut":
                    b = self.bind(how[1], g)
                    got = got or any(self.writes_into(h, how[2]) for h in b["targets"] if self.fn[h].get("body"))
                else:
                    got = got or bool(path)
            self._mut[(g, j)] = got
        return got

    # ── a call ──
    def targets(self, t, plain=False):
        """A function and, unless it is named through `super`, every function that replaces it."""
        out, stack = [], [t]
        while stack:
            x = stack.pop()
            if x in out or x not in self.fn:
                continue
            out.append(x)
            if not plain:
                stack.extend(self.replaced.get(x, ()))
        return [x for x in out if self.fn[x].get("body")]

    def bind(self, x, fid):
        """What a call runs: {"targets": the functions of the code it can run, "args": the expressions in the order of their
        parameters, "far": it is a call of another contract, "to", "name", "id"}; None for a built-in."""
        got = self.kept.get(("bind", x.get("id")))
        if got is not None:
            return got or None
        e, opts = x.get("expression") or {}, {}
        if e.get("nodeType") == "FunctionCallOptions":
            opts = dict(zip(e.get("names") or [], e.get("options") or []))
            e = e.get("expression") or {}
        e = flow._unwrap(e)
        t, out = e.get("referencedDeclaration"), None
        args = x.get("arguments") or []
        base = flow._unwrap(e.get("expression")) if e.get("nodeType") == "MemberAccess" else {}
        bt = _type(base)
        if t not in self.fn and t not in self.var:
            t = self._lost(e, t, args, bt)
        if t in self.fn:
            d = self.fn[t]
            ps = (d.get("parameters") or {}).get("parameters") or []
            if x.get("names"):
                by = dict(zip(x["names"], args))
                args = [by.get(p.get("name")) or {} for p in ps if p.get("name") in by]
            home = self.contract.get(self.home.get(t)) or {}
            far = e.get("nodeType") == "MemberAccess" and bt.startswith("contract ") and base.get("name") != "super" and home.get("contractKind") != "library"
            if len(ps) == len(args) + 1 and e.get("nodeType") == "MemberAccess" and not far:
                args = [e.get("expression")] + args
            plain = base.get("name") == "super" or bt.startswith("type(contract")
            if not far:
                out = {"targets": self.targets(t, plain), "args": args, "far": False}
            else:
                own = [i for i in ([t] if d.get("body") and home.get("contractKind") == "contract" else []) + list(self.impls.get(t, ()))
                       if i in self.fn and self.where(self.source[i].path) == "src"]
                out = {"targets": sorted({y for i in own for y in self.targets(i)}), "args": args, "far": True}
                if self.edges.get(t):
                    here = self._line_of_contracts(fid)
                    back = [i for i in self.edges[t] if i in self.fn and (not here or self.home.get(i) in here)] or [i for i in self.edges[t] if i in self.fn]
                    if back and not out["targets"]:
                        out["targets"], out["back"] = back, True
            out.update(id=t, name=d.get("name") or d.get("kind"), to=bt, base=e.get("expression") if e.get("nodeType") == "MemberAccess" else None, opts=opts)
        self.kept[("bind", x.get("id"))] = out or False
        return out

    def _lost(self, e, t, args, on):
        """A call whose number no tree holds: several runs of the compiler were put together, and the run that wrote this
        file left no tree of the library it calls. The one function of the code with that name, in a library and with as many
        arguments, is the one; two of them, and the call stays unknown."""
        if e.get("nodeType") != "MemberAccess" or not isinstance(t, int) or t < 0 or " external" in _type(e).split(" returns")[0]:
            return t
        if "libraries" not in self.kept:
            by = self.kept["libraries"] = {}
            for i, d in self.fn.items():
                if (self.contract.get(self.home.get(i)) or {}).get("contractKind") == "library" and d.get("body"):
                    by.setdefault((d.get("name"), len((d.get("parameters") or {}).get("parameters") or [])), []).append(i)
        them = self.kept["libraries"].get((e.get("memberName"), len(args) + (0 if on.startswith("type(library") else 1)), [])
        return them[0] if len(them) == 1 else t

    def _line_of_contracts(self, fid):
        """The contracts whose code may be running when this function runs in its own contract: those that inherit it. Empty
        for a library, whose code runs in whichever contract called it."""
        c = self.home.get(fid)
        if c is None or (self.contract.get(c) or {}).get("contractKind") == "library":
            return set()
        return {i for i, d in self.contract.items() if c in (d.get("linearizedBaseContracts") or [])} | set((self.contract.get(c) or {}).get("linearizedBaseContracts") or [])

    def env(self, b, g, fid):
        """The arguments of a call as the callee's own names: a sorted tuple of (parameter, value), and whether the caller
        of the callee is this contract."""
        ps = [p.get("id") for p in (self.fn[g].get("parameters") or {}).get("parameters") or []]
        vals = [self.value(a, fid) if a else self.ZERO for a in b["args"]]
        if b.get("back"):           # what the other contract hands on is its own affair, unless it is one packed value
            of = [v for a, v in zip(b["args"], vals) if _type(a).startswith("bytes ")]
            vals = of if len(ps) == 1 and len(of) == 1 else [self.mk("env", "an argument of the call back")] * len(ps)
        return (tuple((p, v) for p, v in zip(ps, vals) if p is not None), "back" if b.get("back") else "far" if b["far"] else "")

    def answer(self, g):
        """What a function returns, in its own names: one value, or a `tup` of several."""
        got = self._ret.get(g)
        if got is not None:
            return got
        key = ("f", g)
        if key in self._open:
            self._hit.add(key)
            return self.mk("rec", key)
        if len(self._open) > DEEP:
            return self.un("the chain of calls is too deep to follow", self.source[g], self.fn[g])
        self._open.add(key)
        n = self.fn[g]
        outs = (n.get("returnParameters") or {}).get("parameters") or []
        vals = [[] for _ in outs]
        named = self.defs(g)
        for i, p in enumerate(outs):
            if p.get("name") and named.get(p["id"]):
                vals[i].append(self.variable(p["id"], g))
        stack = [n.get("body") or {}]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack.extend(x)
            elif isinstance(x, dict):
                if x.get("nodeType") == "Return" and x.get("expression"):
                    v = self.value(x["expression"], g)
                    for i in range(len(outs)):
                        vals[i].append(v if len(outs) == 1 else self.member(v, i))
                elif x.get("nodeType") != "InlineAssembly":
                    stack.extend(v for k, v in x.items() if k != "documentation" and isinstance(v, (dict, list)))
        got = [self.any(0, v) if v else self.ZERO for v in vals]
        out = got[0] if len(got) == 1 else self.mk("tup", tuple(got))
        self._open.discard(key)
        self._hit.discard(key)
        if not (self._hit & self._open):
            self._ret[g] = out
        return out

    def subst(self, n, env):
        """A value of a callee, in the names of the function that called it."""
        memo = self._subst.setdefault(env, {})
        by, far = dict(env[0]), env[1]

        def go(n):
            got = memo.get(n)
            if got is not None:
                return got
            t = self.N[n]
            k = t[0]
            if k == "p":
                out = self.at(by[t[1]], t[2]) if t[1] in by else n
            elif k == "s":
                keys = tuple(go(x) for x in t[3])
                if isinstance(t[1], tuple) and t[1][0] == "p" and t[1][1] in by:
                    out = by[t[1][1]]
                    ks = list(keys)
                    for m in t[2]:
                        out = self.element(out, ks.pop(0)) if m == "[]" else self.member(out, m)
                else:
                    out = self.mk("s", t[1], t[2], keys)
            elif k == "caller":
                out = self.mk("this") if far == "far" else self.mk("env", "the contract that calls back") if far == "back" else n
            elif k == "st":
                out = self.mk("st", go(t[1]) if t[1] is not None else None, tuple((m, go(x)) for m, x in t[2]))
            elif k == "arr":
                out = self.mk("arr", go(t[1]) if t[1] is not None else None, go(t[2]) if t[2] is not None else None)
            elif k in ("tup", "hash", "sig"):
                out = self.mk(k, tuple(go(x) for x in t[1]))
            elif k == "enc":
                out = self.mk(k, tuple(go(x) for x in t[1]), t[2])
            elif k == "op":
                xs = tuple(go(x) for x in t[2])
                out = self._decoded(xs[0], xs[0], t[3]) if t[1].startswith("decode") else self.mk("op", t[1], xs, t[3])
            elif k == "any":
                out = self.any(t[1], [go(x) for x in t[2]])
            elif k == "call":
                out = self.mk("call", t[1], t[2], tuple(go(x) for x in t[3]), t[4], t[5])
            elif k == "ext":
                out = self.mk("ext", t[1], t[2], t[3], tuple(go(x) for x in t[4]), t[5], t[6])
            else:
                out = n
            memo[n] = out
            return out

        return go(n)

    def _decoded(self, n, whole, i):
        """The item `i` of what `abi.decode` reads out of a value: the item that was packed, when the packing is in sight."""
        t = self.N[n]
        if t[0] == "enc" and i < len(t[1]):
            return t[1][i]
        if t[0] == "any":
            return self.any(t[1], [self._decoded(x, x, i) for x in t[2]])
        if t[0] == "call":
            x = self.inner(n)
            if self.N[x][0] in ("enc", "any"):
                return self._decoded(x, whole, i)
        return self.mk("op", "decode", (whole,), i)

    def inner(self, n):
        """What the functions of a `call` answer for its arguments, one step in: a call inside the answer stays a call."""
        got = self._inner.get(n)
        if got is None:
            self._inner[n] = self.mk("rec", n)
            _, fns, path, args, _, far = self.N[n]
            xs = []
            for g in fns:
                ps = [p.get("id") for p in (self.fn[g].get("parameters") or {}).get("parameters") or []]
                xs.append(self.subst(self.at(self.answer(g), path), (tuple(zip(ps, args)), far)))
            got = self._inner[n] = self.any(0, xs)
        return got

    def through(self, n, depth=0):
        """A value with the calls around it opened: what the functions hand back, never a `call` itself."""
        while self.N[n][0] == "call" and depth < 12:
            n, depth = self.inner(n), depth + 1
        return n

    # ── an expression ──
    def value(self, e, fid):
        e = flow._unwrap(e) if isinstance(e, dict) else {}
        i = e.get("id")
        got = self._e.get((i, fid))
        if got is not None:
            return got
        out = self._value(e, fid)
        if not (self._hit & self._open):
            self._e[(i, fid)] = out
        return out

    def _value(self, e, fid):
        nt, f = e.get("nodeType"), self.source[fid]
        if self.who.is_caller(e):
            return self.mk("caller")
        V = lambda x: self.value(x, fid)
        if nt == "Literal":
            return self.mk("c", str(e.get("value") if e.get("value") is not None else e.get("hexValue") or "")[:80], self.number(e))
        if nt == "Identifier":
            return self._named(e, fid)
        if nt == "MemberAccess":
            return self._member(e, fid)
        if nt == "IndexAccess":
            if not e.get("indexExpression") or _type(e).startswith("type("):
                return self.mk("c", f.slice(e["src"])[:60], None)
            b, bt = V(e.get("baseExpression")), _type(e.get("baseExpression"))
            return self.mk("op", "[]", (b, V(e["indexExpression"])), 0) if re.match(r"^bytes\d+$", bt) else self.element(b, V(e["indexExpression"]))
        if nt == "IndexRangeAccess":
            return V(e.get("baseExpression"))
        if nt == "TupleExpression":
            xs = [V(c) if c else self.ZERO for c in e.get("components") or []]
            return self.mk("arr", self.any(0, xs) if xs else None, self.mk("c", str(len(xs)), len(xs))) if e.get("isInlineArray") else self.mk("tup", tuple(xs))
        if nt == "BinaryOperation":
            return self.mk("op", e.get("operator"), (V(e.get("leftExpression")), V(e.get("rightExpression"))), 0)
        if nt == "UnaryOperation":
            if e.get("operator") == "delete":
                return self.ZERO
            return self.mk("op", e.get("operator"), (V(e.get("subExpression")),), e["id"] if e.get("operator") in ("++", "--") else 0)
        if nt == "Conditional":
            return self.mk("op", "?", (V(e.get("condition")), V(e.get("trueExpression")), V(e.get("falseExpression"))), 0)
        if nt == "Assignment":
            return V(e.get("rightHandSide"))
        if nt == "FunctionCall":
            return self._called(e, fid)
        if nt in ("ElementaryTypeNameExpression", "NewExpression"):
            return self.mk("c", f.slice(e.get("src", "0:0:0"))[:60], None)
        if nt == "FunctionCallOptions":
            return V(e.get("expression"))
        return self.un("an expression the reader does not know", f, e)

    def number(self, e, depth=0):
        """The number a constant expression is, or None."""
        e = flow.bare(e) if isinstance(e, dict) else {}
        nt = e.get("nodeType")
        if depth > 6:
            return None
        if nt == "Literal":
            v = str(e.get("value") or "").replace("_", "")
            try:
                n = int(v, 0) if re.match(r"^(0x[0-9a-fA-F]+|\d+)$", v) else float(v) if re.match(r"^[\d.]+(e-?\d+)?$", v) else 1 if v == "true" else 0 if v == "false" else None
            except ValueError:
                n = None
            if isinstance(n, float):
                m = re.match(r"^(\d*)\.?(\d*)(?:e(-?\d+))?$", v)
                p = int(m.group(3) or 0) - len(m.group(2)) if m else None
                unit = UNITS.get(e.get("subdenomination") or "wei", 1)
                whole = int((m.group(1) + m.group(2)) or 0) * unit if m else None
                return whole * 10 ** p if whole is not None and p >= 0 else whole // 10 ** -p if whole is not None and whole % 10 ** -p == 0 else None
            return n * UNITS.get(e.get("subdenomination") or "wei", 1) if n is not None else None
        if nt == "BinaryOperation":
            a, b = self.number(e.get("leftExpression"), depth + 1), self.number(e.get("rightExpression"), depth + 1)
            if a is None or b is None:
                return None
            op = e.get("operator")
            if op == "**":
                return a ** b if 0 <= b <= 512 and abs(a) <= 2 ** 64 else None
            return a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a // b if op == "/" and b else a << b if op == "<<" and 0 <= b <= 256 else None
        if nt in ("Identifier", "MemberAccess"):
            v = self.var.get(e.get("referencedDeclaration"))
            if v and v.get("constant") and v.get("value"):
                return self.number(v["value"], depth + 1)
            if nt == "MemberAccess" and e.get("memberName") == "max":
                m = re.match(r"^(u?)int(\d*)$", _type(e))
                return 2 ** (int(m.group(2) or 256) - (0 if m.group(1) else 1)) - 1 if m else None
        return None

    def _called_name(self, how, e):
        """The name of the function a packed call is for (`abi.encodeCall(f, …)`, `f.selector`, its signature as text)."""
        e = flow._unwrap(e) if isinstance(e, dict) else {}
        if how == "encodeWithSignature":
            return str(e.get("value") or "").split("(")[0]
        if how not in ("encodeWithSelector", "encodeCall"):
            return ""
        if e.get("memberName") == "selector":
            e = flow._unwrap(e.get("expression"))
        if e.get("nodeType") == "Literal":
            return {"0xa9059cbb": "transfer", "0x23b872dd": "transferFrom"}.get(str(e.get("value") or "").lower(), "")
        v = self.var.get(e.get("referencedDeclaration"))
        if v is not None and v.get("constant"):
            return self._called_name(how, v.get("value"))
        return _name(e)

    def _state(self, v, name=""):
        """A state variable: a constant and an immutable are part of the code, everything else is a stored place."""
        if v.get("constant") or v.get("mutability") in ("constant", "immutable"):
            return self.mk("c", v.get("name") or name, self.number(v["value"]) if v.get("constant") and v.get("value") else None)
        return self.mk("s", v["id"], (), ())

    def _named(self, e, fid):
        r, f = e.get("referencedDeclaration"), self.source[fid]
        if e.get("name") == "this":
            return self.mk("this")
        if r not in self.var:
            self.defs(fid)                                          # a local variable: read when its function is first asked for
        v = self.var.get(r)
        if v is None:
            if r in self.fn or r in self.contract or r in self.struct or r in self.enum or r in self.event or r in self.udvt or (r is not None and r < 0) or r in self.decls:
                return self.mk("c", e.get("name") or "", None)
            return self.un(f"`{e.get('name')}`, a name the reader cannot place", f, e)
        return self._state(v) if v.get("stateVariable") or v.get("constant") else self.variable(r, fid)

    def _member(self, e, fid):
        base, m, r = flow._unwrap(e.get("expression")), e.get("memberName"), e.get("referencedDeclaration")
        bt, bn = _type(base), base.get("name") if base.get("nodeType") == "Identifier" else None
        if bn == "msg" and m in ("value", "data", "sig"):
            return self.mk("env", "msg." + m)
        if bn == "block":
            return self.mk("env", BLOCK.get(m, "block." + str(m)))
        if bn == "tx":
            return self.mk("env", "tx." + str(m))
        v = self.var.get(r)
        if v is not None and v.get("stateVariable") and not bt.startswith("struct "):
            if not bt.startswith("contract ") or bn in ("super", "this"):
                return self._state(v)
        if bt.startswith("type(") or m in ("selector", "address", "interfaceId", "creationCode", "runtimeCode", "name", "min", "max") and bt.startswith(("type(", "function ")):
            return self.mk("c", self.source[fid].slice(e["src"])[:60], self.number(e))
        if bt in ("address", "address payable"):
            return self.mk("ext", m, None, True, (self.value(base, fid),), 0, ())      # the coin an address holds, its code: anybody reads them
        return self.member(self.value(base, fid), m)

    def _called(self, x, fid):
        kind, args, f = x.get("kind"), x.get("arguments") or [], self.source[fid]
        V = lambda a: self.value(a, fid)
        if kind == "typeConversion":
            return V(args[0]) if args else self.ZERO
        if kind == "structConstructorCall":
            r = flow._unwrap(x.get("expression")).get("referencedDeclaration")
            names = [m.get("name") for m in (self.struct.get(r) or {}).get("members", [])]
            pairs = list(zip(x["names"], args)) if x.get("names") else list(zip(names, args))
            return self.mk("st", None, tuple(sorted((n, V(a)) for n, a in pairs)))
        e = x.get("expression") or {}
        opts = {}
        if e.get("nodeType") == "FunctionCallOptions":
            opts = dict(zip(e.get("names") or [], e.get("options") or []))
            e = e.get("expression") or {}
        e = flow._unwrap(e)
        nm, nt, r = _name(e), e.get("nodeType"), e.get("referencedDeclaration")
        base = flow._unwrap(e.get("expression")) if nt == "MemberAccess" else {}
        bt = _type(base)
        if nt == "Identifier" and (r is None or r < 0 or r not in self.fn) and r not in self.var:
            if nm in ("keccak256", "sha256", "ripemd160"):
                return self.mk("hash", tuple(V(a) for a in args))
            if nm == "ecrecover":
                return self.mk("sig", tuple(V(a) for a in args))
            if nm in ("addmod", "mulmod"):
                return self.mk("op", "*", tuple(V(a) for a in args), 0)
            if nm in ("blockhash", "blobhash", "gasleft"):
                return self.mk("env", nm)
            return self.mk("tup", ())
        if nt == "MemberAccess" and base.get("name") == "abi" and base.get("nodeType") == "Identifier":
            if nm == "decode":
                d = V(args[0]) if args else self.ZERO
                kinds = flow._unwrap(args[1]).get("components") or [1] if len(args) > 1 and flow._unwrap(args[1]).get("nodeType") == "TupleExpression" else [1]
                got = [self._decoded(d, d, i) for i in range(len(kinds))]
                return got[0] if len(got) == 1 else self.mk("tup", tuple(got))
            if nm == "encodeCall" and len(args) > 1:
                inner = flow._unwrap(args[1])
                args = [args[0]] + (inner.get("components") or []) if inner.get("nodeType") == "TupleExpression" else args
            return self.mk("enc", tuple(V(a) for a in (args[1:] if nm.startswith("encodeWith") or nm == "encodeCall" else args)), self._called_name(nm, args[0] if args else None))
        if nt == "MemberAccess" and nm == "concat" and bt.startswith("type("):
            return self.mk("enc", tuple(V(a) for a in args), "")
        if nt == "MemberAccess" and nm in ("wrap", "unwrap") and bt.startswith("type(") and args:
            return V(args[0])
        if nt == "NewExpression":
            if (e.get("typeName") or {}).get("nodeType") in ("ArrayTypeName", "ElementaryTypeName"):
                return self.mk("arr", None, V(args[0]) if args else None)
            return self.mk("ext", "new " + _type(e.get("typeName") or {}).replace("contract ", ""), None, True, tuple(V(a) for a in args), x["id"], ())
        if nt == "MemberAccess" and nm in ("push", "pop") and r not in self.fn:
            return self.element(V(base), self.ZERO)
        if nt == "MemberAccess" and bt in ("address", "address payable") and r not in self.fn:
            view = nm == "staticcall"
            return self.mk("ext", nm, None, view, tuple(V(a) for a in [base] + args + ([opts["value"]] if "value" in opts else [])), x["id"], ())
        b = self.bind(x, fid)
        if b and b["targets"] and not b.get("back"):
            outs = (self.fn[b["targets"][0]].get("returnParameters") or {}).get("parameters") or []
            if not outs:
                return self.mk("tup", ())
            if any(o.get("storageLocation") == "storage" for o in outs):        # a place in storage: the place itself
                return self.any(0, [self.subst(self.answer(g), self.env(b, g, fid)) for g in b["targets"]])
            vals, fns, far = tuple(V(a) if a else self.ZERO for a in b["args"]), tuple(b["targets"]), "far" if b["far"] else ""
            once = 0 if self.fn[b["id"]].get("stateMutability") in ("pure", "view") else x["id"]
            if len(outs) == 1:
                return self.mk("call", fns, (), vals, once, far)
            return self.mk("tup", tuple(self.mk("call", fns, (i,), vals, once, far) for i in range(len(outs))))
        if b:                                                       # another contract, or a declaration whose code is not here
            view = self.fn[b["id"]].get("stateMutability") in ("pure", "view")
            xs = ([V(b["base"])] if b["far"] and b.get("base") else []) + [V(a) for a in b["args"] if a]
            return self.mk("ext", b["name"], b["id"], view, tuple(xs), 0 if view else x["id"], ())
        if r in self.var and self.var[r].get("stateVariable") and nt == "MemberAccess" and bt.startswith("contract "):
            return self.mk("ext", self.var[r]["name"], r, True, tuple([V(base)] + [V(a) for a in args]), 0, ())       # a public value of another contract
        why = "a call through a variable that holds a function" if r in self.var else "a call of a function whose declaration the compiler's trees do not hold"
        return self.un(f"{why} (`{f.slice(e.get('src', '0:0:0'))[:50]}`)", f, x)

    # ── assembly ──
    def _slot(self, y, block, fid):
        """The storage pointer an assembly block sets: a place of its own, named by the slot it is given."""
        k = self.yul(y, block, fid)
        t = self.N[k]
        return self.mk("s", ("slot", k), (), ()) if t[0] == "c" else self.un("a storage slot computed in assembly", self.source[fid], y)

    def _block(self, block, fid):
        """What the memory of an assembly block can hold: everything the block names, stores there, or is answered."""
        key = ("block", block["id"], fid)
        if key in self._open:
            self._hit.add(key)
            return self.mk("rec", key)
        self._open.add(key)
        got, stack = [], [block.get("AST") or {}]
        ext = {q.get("src"): q for q in block.get("externalReferences") or []}
        while stack:
            y = stack.pop()
            if isinstance(y, list):
                stack.extend(y)
            elif isinstance(y, dict):
                if y.get("nodeType") == "YulIdentifier" and y.get("src") in ext:
                    got.append(self.yul(y, block, fid))
                elif y.get("nodeType") == "YulFunctionCall":
                    nm = (y.get("functionName") or {}).get("name")
                    if nm in ("sload", "tload", "call", "staticcall", "delegatecall", "callcode", "calldataload", "calldatacopy", "caller", "extcodecopy", "create", "create2"):
                        got.append(self.yul(y, block, fid))
                stack.extend(v for v in y.values() if isinstance(v, (dict, list)))
        self._open.discard(key)
        self._hit.discard(key)
        return self.mk("op", "memory", tuple(dict.fromkeys(got)), 0) if got else self.un("memory read in assembly at an address no variable names", self.source[fid], block)

    def yul(self, y, block, fid):
        nt, f = (y or {}).get("nodeType"), self.source[fid]
        Y = lambda z: self.yul(z, block, fid)
        if nt == "YulLiteral":
            v = y.get("value") or y.get("hexValue") or ""
            try:
                return self.mk("c", str(v), int(str(v), 0))
            except ValueError:
                return self.mk("c", str(v), None)
        if nt == "YulIdentifier":
            r = next((q for q in block.get("externalReferences") or [] if q.get("src") == y.get("src")), None)
            if r is not None:
                v = self.var.get(r.get("declaration")) or {}
                if (r.get("suffix") == "slot" or r.get("isSlot")) and v.get("stateVariable"):
                    return self.mk("c", f"the slot of {v.get('name')}", None)
                if (r.get("suffix") == "slot" or r.get("isSlot")):
                    return self.variable(r["declaration"], fid)
                if r.get("suffix") == "offset" or r.get("isOffset"):
                    return self.mk("c", "0", 0)
                if v.get("stateVariable") or v.get("constant"):
                    return self._state(v)
                n = self.variable(r["declaration"], fid)
                return self.member(n, "length") if r.get("suffix") == "length" else n
            key = (block["id"], y.get("name"))
            if key in self._open:
                self._hit.add(key)
                return self.mk("rec", key)
            self.defs(fid)
            given = self._lets[fid].get(key)
            if not given:
                return self.un(f"`{y.get('name')}`, a name of an assembly function", f, y)
            self._open.add(key)
            out = self.any(key, [Y(z) for z in given])
            self._open.discard(key)
            self._hit.discard(key)
            return out
        if nt == "YulFunctionCall":
            nm, args = (y.get("functionName") or {}).get("name"), y.get("arguments") or []
            if nm == "caller":
                return self.mk("caller")
            if nm == "address":
                return self.mk("this")
            if nm == "callvalue":
                return self.mk("env", "msg.value")
            if nm in BLOCK:
                return self.mk("env", BLOCK[nm])
            if nm in ("origin", "gasprice", "gas", "selfbalance", "codesize", "blobhash", "blockhash", "pc", "msize"):
                return self.mk("env", nm)
            if nm in ("calldataload", "calldatasize"):
                return self.mk("env", "the call's own data")
            if nm == "sload":
                k = self.N[Y(args[0])]
                if k[0] == "c" and k[1].startswith("the slot of "):
                    ref = next((q for q in block.get("externalReferences") or [] if q.get("src") == args[0].get("src")), {})
                    if ref.get("declaration") in self.var:
                        return self.mk("s", ref["declaration"], (), ())
                return self.mk("s", ("slot", self.mk(*k)), (), ()) if k[0] == "c" else self.un("a storage slot computed in assembly", f, y)
            if nm == "tload":
                k = Y(args[0])
                return self.mk("tl", k) if self.N[k][0] == "c" else self.un("a transient slot computed in assembly", f, y)
            if nm in ("mload", "keccak256", "returndatasize"):
                if nm == "returndatasize":
                    return self.mk("env", "the size of an answer")
                named = [z for z in self._refs(args[0], block)]
                got = [self.variable(z, fid) for z in named if (self.var.get(z) or {}).get("storageLocation") in ("memory", "calldata")]
                got = got if got and nm == "keccak256" else got + [self._block(block, fid)]
                return self.mk("hash", tuple(got)) if nm == "keccak256" else self.mk("op", "memory", tuple(dict.fromkeys(got)), 0)
            if nm in ("call", "staticcall", "delegatecall", "callcode", "create", "create2", "extcodesize", "extcodehash", "balance"):
                view = nm in ("staticcall", "extcodesize", "extcodehash", "balance", "create", "create2")
                to = args[1] if nm in ("call", "staticcall", "delegatecall", "callcode") and len(args) > 1 else args[0] if args else None
                return self.mk("ext", "assembly " + nm, None, view, (Y(to),) if to else (), f.span(y.get("src", "0:0:0"))[0] if not view else 0, ())
            if nm in ("add", "sub", "mul", "div", "mod", "sdiv", "smod", "exp", "and", "or", "xor", "not", "shl", "shr", "sar", "byte", "signextend", "lt", "gt",
                      "slt", "sgt", "eq", "iszero", "addmod", "mulmod", "clz"):
                sign = {"add": "+", "sub": "-", "mul": "*", "div": "/", "lt": "<", "gt": ">", "eq": "=="}.get(nm, nm)
                xs = tuple(Y(a) for a in args)
                if nm in ("and", "shr", "shl") and any(self.N[x][0] == "c" for x in xs):
                    keep = [x for x in xs if self.N[x][0] != "c"]
                    if nm == "and" and len(keep) == 1 and (self.N[[x for x in xs if x not in keep][0]][2] or 0) in (2 ** 160 - 1,):
                        return keep[0]                      # an address cut to its own width
                return self.mk("op", sign, xs, 0)
            return self.un(f"`{nm}` in assembly", f, y)
        return self.un("a step of assembly", f, y or {})

    @staticmethod
    def _refs(y, block):
        ext = {q.get("src"): q.get("declaration") for q in block.get("externalReferences") or []}
        out, stack = [], [y]
        while stack:
            z = stack.pop()
            if isinstance(z, list):
                stack.extend(z)
            elif isinstance(z, dict):
                if z.get("nodeType") == "YulIdentifier" and z.get("src") in ext:
                    out.append(ext[z["src"]])
                stack.extend(v for v in z.values() if isinstance(v, (dict, list)))
        return out

    @staticmethod
    def _width(n):
        """Is this number the largest one that a type of the language holds (2^8 - 1, …, 2^255 - 1, 2^256 - 1)?"""
        return isinstance(n, int) and n > 0 and (n & (n + 1)) == 0 and n.bit_length() >= 8 and n.bit_length() % 8 in (0, 7)

    # ── what a function does with values ──
    # A fact is a tuple: its kind, the function and the line it stands at, whether nothing before it in its function can
    # skip it, then its values:
    #   ("set", at, line, sure, place, op, value)          a stored place is written (op: "=", "+", "-", "push", "clear")
    #   ("emit", at, line, sure, event, values)
    #   ("cmp", at, line, sure, op, left, right, refuses)  a comparison; refuses: True when the call is refused where it
    #                                                      holds, None when it only chooses a branch
    #   ("yes", at, line, sure, value, refuses)            a yes or no that decides: refuses is the answer that refuses
    #   ("pay", at, line, sure, token, to, amount, name)   a token or the coin leaves this contract (token None: the coin)
    #   ("pull", at, line, sure, token, from, to, amount, name)
    #   ("ext", at, line, sure, name, fn, view, target, args, when)    a call of another contract; when: the conditions it is under
    #   ("sig", at, line, sure, values)  ("asm", at, line, sure, values, ops)  ("more", at, line, sure)  the list was cut
    #   ("lost", at, line, sure, text)                     a call whose code no tree holds, so what it does is not read
    def own(self, fid):
        """The facts of one function's own lines, and the calls it makes: [(call record, line, sure)]."""
        got = self._own.get(fid)
        if got is not None:
            return got
        n, f, facts, calls = self.fn[fid], self.source[fid], [], []
        refusing = {}
        for cond, when in self.conditions(n.get("body"))[2]:
            refusing[(cond or {}).get("id")] = when
        # its own variables first, so that a value is worked out with nothing half done
        V = lambda x: self.value(x, fid)
        line = lambda x: f.line_of(x["src"]) if "src" in x else n and f.line_of(n["src"])
        add = lambda kind, x, sure, *vals: facts.append((kind, fid, line(x), sure) + vals)

        pure = n.get("stateMutability") == "pure"

        def decide(v, x, sure, when, alone=True):
            """A yes or no, taken apart: `when` is the answer that refuses the call, None when it refuses nothing."""
            v = self.through(v)
            t = self.N[v]
            if pure and when is None:
                return None                         # arithmetic: what a pure function branches on refuses nothing
            if t[0] == "op" and t[1] in ("!", "iszero"):
                return decide(t[2][0], x, sure, None if when is None else not when, alone)
            if t[0] == "op" and t[1] in ("&&", "||"):
                # `a || b` that refuses when true refuses for each; `a && b` that refuses when true needs both
                ok = alone and (when is None or (t[1] == "||") == when)
                for y in t[2]:
                    decide(y, x, sure, when, ok)
                return None
            if t[0] == "op" and t[1] in COMPARES:
                op = t[1] if when in (True, None) else NOT[t[1]]
                if any(self.N[y][0] == "c" and self._width(self.N[y][2]) for y in t[2]):
                    return None                     # what fits in a number of so many bits, no choice of the project
                add("cmp", x, sure, op, t[2][0], t[2][1], None if when is None else ("alone" if alone else "with another"))
                return None
            if t[0] == "any":
                for y in t[2]:
                    decide(y, x, sure, when, alone)
                return None
            return add("yes", x, sure, v, when)

        def store(target, x, sure, op, val):
            t = flow._unwrap(target) if isinstance(target, dict) else {}
            if t.get("nodeType") == "TupleExpression":
                for i, c in enumerate(t.get("components") or []):
                    if c:
                        store(c, x, sure, op, self.member(val, i) if val is not None else None)
                return
            root = t
            while root.get("nodeType") in ("MemberAccess", "IndexAccess"):
                root = flow._unwrap(root.get("expression") if root["nodeType"] == "MemberAccess" else root.get("baseExpression"))
            v = self.var.get(root.get("referencedDeclaration")) if root.get("nodeType") == "Identifier" else None
            if v is not None and not v.get("stateVariable") and (v.get("storageLocation") != "storage" or root is t):
                return                                          # memory, or a pointer that is moved
            p = V(t)
            for q in (self.N[p][2] if self.N[p][0] == "any" else (p,)):
                if self.N[q][0] == "s":
                    zero = val is not None and self.N[val][0] == "c" and self.N[val][2] == 0
                    add("set", x, sure, q, "clear" if op == "=" and zero else op, val if val is not None else self.ZERO)

        def leaves_early(x):
            """Does this statement hold a way to leave the function before its end?"""
            stack = [x]
            while stack:
                y = stack.pop()
                if isinstance(y, list):
                    stack.extend(y)
                elif isinstance(y, dict):
                    if y.get("nodeType") in ("Return", "InlineAssembly", "Break", "Continue"):
                        return True
                    stack.extend(v for v in y.values() if isinstance(v, (dict, list)))
            return False

        def walk(x, sure, when):
            if isinstance(x, list):
                for y in x:
                    walk(y, sure, when)
                return
            if not isinstance(x, dict):
                return
            nt = x.get("nodeType")
            if nt in ("Block", "UncheckedBlock"):
                for s in x.get("statements") or []:
                    walk(s, sure, when)
                    if (s or {}).get("nodeType") in ("IfStatement", "ForStatement", "WhileStatement", "DoWhileStatement", "InlineAssembly", "TryStatement") and leaves_early(s):
                        sure = False
                return
            if nt == "IfStatement":
                c = V(x.get("condition"))
                decide(c, x.get("condition"), sure, refusing.get((x.get("condition") or {}).get("id")))
                walk(x.get("condition"), sure, when)
                walk(x.get("trueBody"), False, when + ((c, True),))
                walk(x.get("falseBody"), False, when + ((c, False),))
                return
            if nt in ("ForStatement", "WhileStatement", "DoWhileStatement"):
                if x.get("condition"):
                    decide(V(x["condition"]), x["condition"], sure, None)
                for k in ("initializationExpression", "condition", "loopExpression", "body"):
                    walk(x.get(k), sure and k == "initializationExpression", when)
                return
            if nt == "Conditional":
                c = V(x.get("condition"))
                decide(c, x.get("condition"), sure, None)
                walk(x.get("condition"), sure, when)
                walk(x.get("trueExpression"), False, when + ((c, True),))
                walk(x.get("falseExpression"), False, when + ((c, False),))
                return
            if nt == "BinaryOperation" and x.get("operator") in ("&&", "||"):
                walk(x.get("leftExpression"), sure, when)
                walk(x.get("rightExpression"), False, when)
                return
            if nt == "TryStatement":
                walk(x.get("externalCall"), sure, when)
                walk(x.get("clauses"), False, when)
                return
            if nt == "EmitStatement":
                c = x.get("eventCall") or {}
                ev = flow._unwrap(c.get("expression")).get("referencedDeclaration")
                args = c.get("arguments") or []
                if ev not in self.event:                          # the trees lost its number: its name decides, when one event alone has it
                    said = flow._unwrap(c.get("expression"))
                    them = [i for i, n in self.event.items() if n.get("name") == (said.get("memberName") or said.get("name")) and len((n.get("parameters") or {}).get("parameters") or []) == len(args)]
                    ev = them[0] if len(them) == 1 else ev
                if c.get("names"):
                    order = [p.get("name") for p in ((self.event.get(ev) or {}).get("parameters") or {}).get("parameters") or []]
                    by = dict(zip(c["names"], args))
                    args = [by[k] for k in order if k in by]
                add("emit", x, sure, ev, tuple(V(a) for a in args))
                walk(args, sure, when)
                return
            if nt == "Assignment":
                op = x.get("operator")
                store(x.get("leftHandSide"), x, sure, "=" if op == "=" else op[:-1], V(x.get("rightHandSide")))
                walk(x.get("leftHandSide"), sure, when)
                walk(x.get("rightHandSide"), sure, when)
                return
            if nt == "UnaryOperation" and x.get("operator") in ("++", "--", "delete"):
                store(x.get("subExpression"), x, sure, {"++": "+", "--": "-", "delete": "clear"}[x["operator"]], self.mk("c", "1", 1))
                walk(x.get("subExpression"), sure, when)
                return
            if nt == "InlineAssembly":
                self._asm(x, fid, sure, add, line)
                return
            if nt == "ModifierInvocation":
                m = (x.get("modifierName") or {}).get("referencedDeclaration")
                if m in self.fn:
                    calls.append(({"targets": self.targets(m), "args": x.get("arguments") or [], "far": False, "id": m, "name": self.fn[m].get("name")}, line(x), sure, when))
                walk(x.get("arguments"), sure, when)
                return
            if nt == "FunctionCall" and x.get("kind") == "functionCall":
                self._did(x, fid, sure, when, add, calls, line, decide)
                walk(x.get("expression"), sure, when)
                walk(x.get("arguments"), sure, when)
                return
            for k, v in x.items():
                if k != "documentation" and isinstance(v, (dict, list)):
                    walk(v, sure, when)

        for m in n.get("modifiers") or []:
            walk(dict(m, nodeType="ModifierInvocation"), True, ())
        walk(n.get("body") or {}, True, ())
        self._own[fid] = (facts, calls)
        return self._own[fid]

    def _did(self, x, fid, sure, when, add, calls, line, decide):
        """The facts of one call."""
        V = lambda a: self.value(a, fid)
        args = x.get("arguments") or []
        e, opts = x.get("expression") or {}, {}
        if e.get("nodeType") == "FunctionCallOptions":
            opts = dict(zip(e.get("names") or [], e.get("options") or []))
            e = e.get("expression") or {}
        e = flow._unwrap(e)
        nm, nt, r = _name(e), e.get("nodeType"), e.get("referencedDeclaration")
        base = flow._unwrap(e.get("expression")) if nt == "MemberAccess" else {}
        bt = _type(base)
        kind = _type(e).split(" returns")[0]                      # a number no tree holds, and code that can change something
        lost = isinstance(r, int) and r > 0 and r not in self.fn and r not in self.var and kind.startswith("function ") and not re.search(r" (pure|view)\b", kind) \
            and not re.search(r"_function_(error|event)", (e.get("typeDescriptions") or {}).get("typeIdentifier") or "")
        if nt == "Identifier" and r not in self.fn and r not in self.var:
            if lost:
                add("lost", x, sure, self.source[fid].slice(x.get("src", "0:0:0"))[:60])
            elif nm in ("require", "assert") and args:
                decide(V(args[0]), args[0], sure, False)
            elif nm == "ecrecover":
                add("sig", x, sure, tuple(V(a) for a in args))
            return
        if nt == "MemberAccess" and nm in ("push", "pop") and r not in self.fn and " storage" in bt + " ":
            p = V(base)
            for q in (self.N[p][2] if self.N[p][0] == "any" else (p,)):
                if self.N[q][0] == "s":
                    add("set", x, sure, self.element(q, self.member(q, "length")), "push" if nm == "push" else "clear", V(args[0]) if args else self.ZERO)
            return
        if nt == "MemberAccess" and bt in ("address", "address payable") and r not in self.fn:
            if nm in ("transfer", "send"):
                add("pay", x, sure, None, V(base), V(args[0]) if args else self.ZERO, nm)
            elif nm == "call" and "value" in opts:
                add("pay", x, sure, None, V(base), V(opts["value"]), "call")
            data = V(args[0]) if args else self.ZERO
            if nm in ("call", "delegatecall", "staticcall"):
                add("ext", x, sure, nm, None, nm == "staticcall", V(base), (data,), when)
            return
        b = self.bind(x, fid)
        if not b and lost and bt.startswith("contract ") and " external" in kind:      # another contract: its code is not this one's
            add("ext", x, sure, nm, None, False, V(base), tuple(V(a) for a in args), when)
        elif not b and lost:
            add("lost", x, sure, self.source[fid].slice(x.get("src", "0:0:0"))[:60])
        if not b:
            if nt != "NewExpression" and not (nt == "MemberAccess" and (base.get("name") == "abi" or bt.startswith("type("))) and nt is not None \
                    and x.get("kind") == "functionCall" and _type(e).startswith("function ") and r in self.var and not (self.var.get(r) or {}).get("stateVariable"):
                add("ext", x, sure, "a function held in a variable", None, False, self.un("a function held in a variable", self.source[fid], x), tuple(V(a) for a in args), when)
            elif nt == "NewExpression" and (e.get("typeName") or {}).get("nodeType") not in ("ArrayTypeName", "ElementaryTypeName"):
                add("ext", x, sure, "new", None, False, self.ZERO, tuple(V(a) for a in args), when)
            return
        lib = (self.contract.get(self.home.get(b["id"])) or {}).get("contractKind") == "library"
        vals = [V(a) if a else self.ZERO for a in b["args"]]
        if nm in MOVES and (b["far"] or lib):
            # the token's own functions, called on the token or through a library that wraps them
            self.kept.setdefault(("moved by", fid, line(x)), set()).add(b["id"])
            token = V(b["base"]) if b["far"] and b.get("base") else vals[0] if vals else self.ZERO
            rest = vals if b["far"] else vals[1:]
            core = nm.replace("safe", "", 1).lower()
            if core.startswith("transfereth") or nm == "sendValue":
                add("pay", x, sure, None, vals[0] if vals else self.ZERO, vals[1] if len(vals) > 1 else self.ZERO, nm)
                return
            counted = lambda i: i < len(b["args"]) and _type(b["args"][i]).startswith(("uint", "int_const"))
            many = 1 if core.startswith("transferfrom") and counted(3 if b["far"] else 4) else 0     # a token with ids: the amount stands after the id
            if core.startswith("transferfrom") and len(rest) >= 3:
                add("pull", x, sure, token, rest[0], rest[1], rest[2 + many], nm)
                if self.N[rest[0]] == ("this",):
                    add("pay", x, sure, token, rest[1], rest[2 + many], nm)
                if not b["far"] or not b["targets"]:
                    return
            elif len(rest) in (2, 3):
                add("pay", x, sure, token, rest[0], rest[-1], nm)
                if not b["far"] or not b["targets"]:
                    return
        if b["targets"]:
            calls.append((b, line(x), sure, when))
        if b["far"]:
            add("ext", x, sure, b["name"], b["id"], self.fn[b["id"]].get("stateMutability") in ("view", "pure"), V(b["base"]) if b.get("base") else self.ZERO, tuple(vals), when)
            if "value" in b["opts"]:
                add("pay", x, sure, None, V(b["base"]), V(b["opts"]["value"]), b["name"])
        elif not b["targets"]:
            add("ext", x, sure, b["name"], b["id"], False, self.un(f"`{b['name']}`, a function whose code is not here", self.source[fid], x), tuple(vals), when)

    def _asm(self, x, fid, sure, add, line):
        """The facts of an assembly block: what it writes, logs or sends, and the values it names."""
        ops, stack = {}, [x.get("AST") or {}]
        if not x.get("AST"):
            add("asm", x, sure, (self.un("an assembly block this compiler does not describe", self.source[fid], x),), ("unread",))
            return
        while stack:
            y = stack.pop()
            if isinstance(y, list):
                stack.extend(y)
            elif isinstance(y, dict):
                if y.get("nodeType") == "YulFunctionCall":
                    ops.setdefault((y.get("functionName") or {}).get("name"), []).append(y)
                stack.extend(v for v in y.values() if isinstance(v, (dict, list)))
        for op in ("sstore", "tstore"):
            for y in ops.get(op, ()):
                a = y.get("arguments") or []
                if len(a) == 2:
                    k = self.yul(a[0], x, fid)
                    t = self.N[k]
                    if op == "tstore":
                        self.kept.setdefault(("tl", k if t[0] == "c" else None), []).append((fid, self.yul(a[1], x, fid)))
                        add("set", x, sure, self.mk("s", ("t", k), (), ()), "=", self.yul(a[1], x, fid))
                        continue
                    ref = next((q for q in x.get("externalReferences") or [] if q.get("src") == a[0].get("src")), {})
                    place = self.mk("s", ref["declaration"], (), ()) if t[0] == "c" and t[1].startswith("the slot of ") and ref.get("declaration") in self.var else \
                        self.mk("s", ("slot", k), (), ())
                    add("set", x, sure, place, "=", self.yul(a[1], x, fid))
        named = tuple(dict.fromkeys(self.variable(d, fid) for d in self._refs(x.get("AST") or {}, x)
                                    if d in self.var and not self.var[d].get("stateVariable") and not self.var[d].get("constant")))
        far = [o for o in ("log0", "log1", "log2", "log3", "log4", "call", "delegatecall", "callcode", "staticcall", "create", "create2", "selfdestruct", "sstore", "tstore", "return") if o in ops]
        for y in ops.get("call", ()):
            a = y.get("arguments") or []
            if len(a) >= 3 and not (a[2].get("nodeType") == "YulLiteral" and str(a[2].get("value")) in ("0", "0x0", "0x00")):
                add("pay", x, sure, None, self.yul(a[1], x, fid), self.yul(a[2], x, fid), "call")
        if far:
            add("asm", x, sure, named, tuple(far))

    def called_back(self, fid):
        """Can a call of this function end in a function that another contract calls back? Which one it is depends on the
        contract the code runs in."""
        got = self._back.get(fid)
        if got is None:
            self._back[fid] = False
            got = self._back[fid] = any(b.get("back") or any(self.called_back(g) for g in b["targets"]) for b, _, _, _ in self.own(fid)[1])
        return got

    def facts(self, fid, runs_in=None):
        """Everything a call of this function does, its callees' facts included, in the terms of its own arguments.
        `runs_in`: the contract whose call it is, which says who is called back."""
        at = (fid, runs_in if runs_in is not None and self.called_back(fid) else None)
        got = self._facts.get(at)
        if got is not None:
            return got
        key = ("facts", at)
        if key in self._open:
            self._hit.add(key)
            return ()
        self._open.add(key)
        self._tried[at] = self._tried.get(at, 0) + 1
        mine, calls = self.own(fid)
        out = dict.fromkeys(mine)
        cut = False
        for b, ln, sure, when in calls:
            for g in b["targets"]:
                inside = runs_in
                if b.get("back"):
                    if runs_in is not None and self.home.get(g) not in ((self.contract.get(runs_in) or {}).get("linearizedBaseContracts") or [runs_in]):
                        continue
                elif b["far"]:
                    inside = self.home.get(g)
                if len(self._open) > DEEP * 2:
                    cut = True
                    continue
                below = self.facts(g, inside)
                if len(out) + len(below) > MOST:
                    cut = True
                    continue
                env = self.env(b, g, fid)
                for t in below:
                    up = self._lift(t, env, sure and len(b["targets"]) == 1, when)
                    if up[0] == "set" and self.N[up[4]][0] != "s":
                        # a write through a pointer the callers fill in several ways: one write for each place it may be,
                        # none of them sure; a place that is no storage (a pointer nobody filled) writes nothing known
                        for q in (self.N[up[4]][2] if self.N[up[4]][0] == "any" else ()):
                            if self.N[q][0] == "s":
                                out[up[:3] + (False, q) + up[5:]] = None
                        continue
                    out[up] = None
        if cut:
            out[("more", fid, self.source[fid].line_of(self.fn[fid]["src"]), False)] = None
        out = tuple(out)
        self._open.discard(key)
        self._hit.discard(key)
        if not (self._hit & self._open) or self._tried[at] > 3:
            if self._hit & self._open:
                out += (("more", fid, self.source[fid].line_of(self.fn[fid]["src"]), False),)
            self._facts[at] = out
        return out

    def _lift(self, t, env, sure, when):
        S = lambda n: self.subst(n, env) if n is not None else None
        k, head = t[0], (t[0], t[1], t[2], t[3] and sure)
        if k == "set":
            return head + (S(t[4]), t[5], S(t[6]))
        if k == "emit":
            return head + (t[4], tuple(S(x) for x in t[5]))
        if k == "cmp":
            return head + (t[4], S(t[5]), S(t[6]), t[7])
        if k == "yes":
            return head + (S(t[4]), t[5])
        if k == "pay":
            return head + (S(t[4]), S(t[5]), S(t[6]), t[7])
        if k == "pull":
            return head + (S(t[4]), S(t[5]), S(t[6]), S(t[7]), t[8])
        if k == "ext":
            return head + (t[4], t[5], t[6], S(t[7]), tuple(S(x) for x in t[8]), when + tuple((S(c), y) for c, y in t[9]))
        if k == "sig":
            return head + (tuple(S(x) for x in t[4]),)
        if k == "asm":
            return head + (tuple(S(x) for x in t[4]), t[5])
        return t

    # ── reading a tree ──
    def given(self, n):
        """The arguments a value rests on: {(argument node, how)}. `how`: "" when the value is the argument itself, else the
        ways it was used on the path: `n` in arithmetic, `h` hashed, `s` recovered from a signature, `l` only its length,
        `k` only as the key of a stored value, `x` handed to another contract, `u` in a step not followed."""
        got = self._params.get(n)
        if got is not None:
            return got
        self._params[n] = frozenset()
        t, out = self.N[n], set()
        k = t[0]
        plus = lambda xs, h: {(p, "".join(sorted(set(q + h)))) for x in xs for p, q in self.given(x)}
        if k == "p":
            out = {(n, "l")} if t[2] and t[2][-1] == "length" else {(n, "")}
        elif k == "s":
            out = plus(t[3], "k")
        elif k == "st":
            out = plus(([t[1]] if t[1] is not None else []) + [x for _, x in t[2]], "")
        elif k == "arr":
            out = plus([x for x in t[1:3] if x is not None], "")
        elif k == "tup":
            out = plus(t[1], "")
        elif k == "enc":
            out = plus(t[1], "e")
        elif k == "hash":
            out = plus(t[1], "h")
        elif k == "sig":
            out = plus(t[1], "s")
        elif k == "op":
            out = plus(t[2], "l" if t[1] == "length" else "u" if t[1] in ("decode", "memory", "bytes") else "n")
        elif k == "any":
            out = plus(t[2], "")
        elif k == "call":
            for g in t[1]:
                by = dict(zip([p.get("id") for p in (self.fn[g].get("parameters") or {}).get("parameters") or []], t[3]))
                for q, how in self.given(self.at(self.answer(g), t[2])):
                    v, path = self.N[q][1], self.N[q][2]
                    if v in by:
                        out |= plus([self.at(by[v], path)], how)
        elif k == "ext":
            out = plus(t[4], "x")
        out = tuple(sorted(out))                                  # in one order: two readings of the same code say the same words
        self._params[n] = out
        return out

    def leaves(self, n):
        """The leaves of a value: everything it is made of (numbers of nodes; a stored place counts with its keys)."""
        got = self._leaves.get(n)
        if got is not None:
            return got
        self._leaves[n] = frozenset()
        t, k = self.N[n], self.N[n][0]
        kids = t[3] if k == "s" else [x for _, x in t[2]] + ([t[1]] if t[1] is not None else []) if k == "st" else [x for x in t[1:3] if x is not None] if k == "arr" else \
            t[1] if k in ("tup", "hash", "enc", "sig") else t[2] if k in ("op", "any") else t[4] if k == "ext" else ()
        out = set() if k in ("st", "arr", "tup", "hash", "enc", "op", "any", "call") else {n}
        for x in kids:
            out |= self.leaves(x)
        if k == "call":
            for g in t[1]:
                ps = [p.get("id") for p in (self.fn[g].get("parameters") or {}).get("parameters") or []]
                env = (tuple(zip(ps, t[3])), t[5])
                for x in self.leaves(self.at(self.answer(g), t[2])):
                    y = self.subst(x, env)
                    out |= {y} if y == x and self.N[x][0] not in ("p",) else self.leaves(y)
        out = frozenset(out)
        self._leaves[n] = out
        return out

    def inside(self, n, depth=0):
        """Every node a value is made of, itself included: the calls opened, the arguments of each counted too."""
        got = self._inside.get(n)
        if got is not None:
            return got
        self._inside[n] = frozenset((n,))
        t, k = self.N[n], self.N[n][0]
        kids = list(t[3]) if k == "s" else [x for _, x in t[2]] + ([t[1]] if t[1] is not None else []) if k == "st" else [x for x in t[1:3] if x is not None] if k == "arr" else \
            list(t[1]) if k in ("tup", "hash", "enc", "sig") else list(t[2]) if k in ("op", "any") else list(t[4]) if k == "ext" else list(t[3]) + ([self.inner(n)] if depth < 8 else []) if k == "call" else []
        out = {n}
        for x in kids:
            out |= self.inside(x, depth + (k == "call"))
        self._inside[n] = out = frozenset(out)
        return out

    def places(self, n):
        """Every stored place that appears in a value, the ones inside keys included."""
        return {x for x in self.leaves(n) if self.N[x][0] == "s"}

    def show(self, n, depth=0):
        """A value in short words, for a message."""
        t = self.N[n]
        k = t[0]
        if depth > 5:
            return "…"
        S = lambda x: self.show(x, depth + 1)
        if k == "c":
            return t[1] or "0"
        if k in ("caller", "this"):
            return {"caller": "msg.sender", "this": "address(this)"}[k]
        if k == "env":
            return t[1]
        if k == "p":
            return ((self.var.get(t[1]) or {}).get("name") or "an argument") + "".join("[]" if m == "[]" else "." + str(m) for m in t[2])
        if k == "s":
            return self.place_name(t)
        if k == "op":
            return f"({S(t[2][0])} {t[1]} {S(t[2][1])})" if len(t[2]) == 2 else f"{t[1]}({', '.join(S(x) for x in t[2])})"
        if k == "call":
            return f"{self.fn[t[1][0]].get('name')}({', '.join(S(x) for x in t[3])})" + "".join("[]" if m == "[]" else f".{m}" for m in t[2])
        if k == "ext":
            return f"{S(t[4][0]) + '.' if t[4] else ''}{t[1]}({', '.join(S(x) for x in t[4][1:])})" + "".join("[]" if m == "[]" else f".{m}" for m in t[6])
        if k == "any":
            return "one of " + ", ".join(S(x) for x in t[2][:4])
        if k in ("hash", "enc", "sig", "tup"):
            return f"{t[2] if k == 'enc' and t[2] else k}({', '.join(S(x) for x in t[1])})"
        if k == "st":
            return "{" + ", ".join(f"{m}: {S(x)}" for m, x in t[2]) + "}"
        return k + (": " + t[1] if k == "un" else "")

    def brief(self, n):
        """A stored place in few words: a key that is no plain name is an ellipsis."""
        t = self.N[n]
        keys = [self.show(k) for k in t[3]]
        short = ("s", t[1], t[2], tuple(k if re.match(r"^[\w.]{1,24}(\([\w.]*\))?$", w) else self.mk("c", "…", None) for k, w in zip(t[3], keys)))
        return self.place_name(short)

    def place_name(self, t):
        root = t[1]
        name = (self.var.get(root) or {}).get("name") if isinstance(root, int) else (self.var.get(root[1]) or {}).get("name", "") if root[0] == "p" else ""
        out, ks = name or "", list(t[3])
        for m in t[2]:
            out += "[" + self.show(ks.pop(0), 3) + "]" if m == "[]" and ks else "[]" if m == "[]" else ("." if out else "") + str(m)
        return out or "a stored word"
