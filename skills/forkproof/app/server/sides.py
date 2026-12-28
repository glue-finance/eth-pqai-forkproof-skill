"""What `direct.py`, `loss.py` and `publishes.py` read of the whole code, once, while the index is built.

The indexer calls `read` one time, at the end of its walk, because each of the three questions needs the values of every
file together: an argument is followed into the function that uses it, a total into the call that adds to it. What comes
back is plain data that is kept with the index; the three modules then answer from it with their own `run(index, dep)`.

`Sides` holds what the three share: the functions anybody can call on a contract of the project, inherited ones included
(`doors`), the ones that only read (`views`), what a call pays out and takes in, and which stored values anybody can read
back, through which function.
"""
import re

import keccak
import terms

HIDING = re.compile(r"show|hid|visib|priva|publi|reveal|share|secret|seal", re.I)


class Sides(terms.Values):
    def __init__(self, *a):
        super().__init__(*a)
        self.doors, self.views = [], []          # [(contract, function)], [(contract, function | public variable)]
        for cid in sorted(self.contract, key=lambda i: (self.source[i].path, i)):
            c = self.contract[cid]
            if self.where(self.source[cid].path) != "src" or c.get("contractKind") != "contract" or c.get("abstract"):
                continue
            seen = set()
            for b in c.get("linearizedBaseContracts") or []:
                for n in (self.contract.get(b) or {}).get("nodes", []):
                    k = n.get("nodeType")
                    if k == "VariableDeclaration" and n.get("visibility") == "public" and n.get("functionSelector") not in seen:
                        seen.add(n.get("functionSelector"))
                        self.views.append((cid, n["id"]))
                    if k != "FunctionDefinition" or n.get("kind") == "constructor" and b != cid:
                        continue
                    key = n.get("functionSelector") or (n.get("kind") if n.get("kind") != "function" else None)
                    if key is None or key in seen or n.get("visibility") not in ("public", "external") and n.get("kind") != "constructor" or not n.get("body"):
                        continue
                    seen.add(key)
                    reads = n.get("stateMutability") in ("view", "pure")
                    (self.views if reads else self.doors).append((cid, n["id"]))
                    if n.get("kind") == "fallback":              # a read library behind the fallback: its functions answer here
                        for t in self.edges.get(n["id"], []):
                            if t in self.fn and self.fn[t].get("stateMutability") in ("view", "pure") and self.fn[t].get("functionSelector") not in seen:
                                self.views.append((cid, t))
        self._moves, self._shown, self._exposed, self._by, self._written = {}, None, {}, {}, None
        self._told, self._things, self._fresh, self._asks, self._rows, self.of = {}, None, {}, {}, {}, {}
        self._carries, self._fields, self._sure, self._routes = {}, {}, {}, {}
        for cid, fid in self.doors + self.views:
            self.of.setdefault(fid, cid)

    # ── naming ──
    def short(self, cid, fid):
        return f"{self.contract[cid]['name']}.{self.nm(fid)}"

    def nm(self, fid):
        n = self.fn.get(fid) or self.var.get(fid) or {}
        return n.get("name") or n.get("kind") or ""

    def spot(self, fid, line=None):
        """(file, line, the line's own text) of a function's line."""
        f = self.source[fid]
        ln = line or f.line_of((self.fn.get(fid) or self.var.get(fid) or self.event.get(fid))["src"])
        return f.path, ln, self.text(f, ln)

    def text(self, f, ln):
        rows = self._rows.get(f.path)
        if rows is None:
            rows = self._rows[f.path] = f.text.split("\n")
        return rows[ln - 1].strip()[:240] if 0 < ln <= len(rows) else ""

    def params(self, fid):
        return (self.fn[fid].get("parameters") or {}).get("parameters") or []

    def signature(self, fid):
        """The signature a call of this function needs, checked against the selector the compiler gave it; None when the
        two do not agree (a library's function that takes a storage pointer, a type the reader does not know)."""
        n = self.fn.get(fid)
        if n is None:                                           # the getter of a public variable
            v, types = self.var[fid], []
            t = v.get("typeName")
            while (t or {}).get("nodeType") in ("Mapping", "ArrayTypeName"):
                types.append(self.abi(t.get("keyType")) if t["nodeType"] == "Mapping" else "uint256")
                t = t.get("valueType") if t["nodeType"] == "Mapping" else t.get("baseType")
            name, want = v.get("name"), v.get("functionSelector")
        else:
            types, name, want = [self.abi(p.get("typeName")) for p in self.params(fid)], n.get("name"), n.get("functionSelector")
        if None in types:
            return None
        sig = f"{name}({','.join(types)})"
        return sig if not want or keccak.selector(sig) == want else None

    # ── what a call does ──
    def acts(self, fid):
        """The facts of a function somebody can call, as a call of its own contract."""
        return self.facts(fid, self.of.get(fid))

    # ── money ──
    def moves(self, fid):
        """What a call of this function pays out and takes in: ([pay facts], [pull facts]), the low-level calls that carry
        a token's own `transfer` or `transferFrom` included."""
        got = self._moves.get(fid)
        if got is None:
            pays, pulls = {}, {}
            for t in self.acts(fid):
                if t[0] == "pay":
                    pays[t] = None
                elif t[0] == "pull":
                    pulls[t] = None
                    if self.is_this(t[6]):
                        pass
                elif t[0] == "ext" and t[4] in ("call",) and t[8]:
                    for x in self.alternatives(t[8][0]):
                        e = self.N[x]
                        if e[0] == "enc" and e[2] == "transfer" and len(e[1]) == 2:
                            pays[("pay",) + t[1:4] + (t[7], e[1][0], e[1][1], "transfer")] = None
                        elif e[0] == "enc" and e[2] == "transferFrom" and len(e[1]) == 3:
                            (pays if self.is_this(e[1][0]) else pulls)[("pay",) + t[1:4] + (t[7], e[1][1], e[1][2], "transferFrom") if self.is_this(e[1][0]) else
                                                                      ("pull",) + t[1:4] + (t[7], e[1][0], e[1][1], e[1][2], "transferFrom")] = None
            got = self._moves[fid] = (list(pays), list(pulls))
        return got

    def passing(self, place):
        """Is this place kept for the length of the transaction only?"""
        root = self.N[place][1]
        return isinstance(root, tuple) and root[0] == "t" or (self.var.get(root) or {}).get("storageLocation") == "transient"

    def alternatives(self, n, depth=0):
        """Everything a value can be, one by one: the calls opened, the several values of a variable apart."""
        t = self.N[n]
        if depth > 12:
            return [n]
        if t[0] == "call":
            return self.alternatives(self.inner(n), depth + 1)
        if t[0] == "any":
            return [y for x in t[2] for y in self.alternatives(x, depth + 1)]
        if t[0] == "op" and t[1] == "?":
            return [y for x in t[2][1:] for y in self.alternatives(x, depth + 1)]
        return [n]

    def is_this(self, n):
        return self.N[self.through(n)][0] == "this"

    def is_caller(self, n):
        return self.N[self.through(n)][0] == "caller"


    # ── what anybody can read back ──
    def shown(self):
        """{(root, path): [(contract, view, keys, [conditions it stands under])]}: every stored value a public function or
        a public variable hands back unaltered. A path that ends before a value's own stands for everything under it."""
        if self._shown is not None:
            return self._shown
        out = self._shown = {}
        for cid, fid in self.views:
            if fid not in self.fn:
                t, path = self.var[fid].get("typeName"), ()
                if self.var[fid].get("constant") or self.var[fid].get("mutability") == "immutable":
                    continue
                while (t or {}).get("nodeType") in ("Mapping", "ArrayTypeName"):
                    t, path = t.get("valueType") if t["nodeType"] == "Mapping" else t.get("baseType"), path + ("[]",)
                kind, r, _ = self.kind_of(t)
                keys = tuple(self.mk("p", -1 - i, ()) for i in range(len(path)))
                ends = [(m.get("name"),) for m in self.struct[r].get("members", []) if self.kind_of(m.get("typeName"))[0] not in ("array", "mapping")] if kind == "struct" else [()]
                for e in ends:
                    out.setdefault((fid, path + e), []).append((cid, fid, keys, ()))
                continue
            for n, conds in self.exposed(fid).items():
                t = self.N[n]
                out.setdefault((t[1], t[2]), []).append((cid, fid, t[3], conds))
        return out

    def parts(self, n, depth=0):
        """The stored values a value hands on as they are, not the ones it only computes with: {place: conditions}."""
        t = self.N[n]
        k = t[0]
        if k == "s":
            return {n: ()}
        if depth > 14:
            return {}
        out = {}

        def add(got, more=()):
            for x, conds in got.items():
                conds = conds + more
                if x not in out or len(conds) < len(out[x]):
                    out[x] = conds
        if k == "call":
            for g in t[1]:
                env = (tuple(zip([p.get("id") for p in self.params(g)], t[3])), t[5])
                below = {self.subst(x, env): tuple(self.subst(c, env) for c in conds) for x, conds in self.exposed(g).items()}
                for x in self.parts(self.subst(self.at(self.answer(g), t[2]), env), depth + 1):
                    near = [c for y, c in below.items() if y == x or self.N[y][0] == "s" and self.N[y][1] == self.N[x][1] and self.N[x][2][:len(self.N[y][2])] == self.N[y][2]]
                    add({x: min(near, key=len) if near else tuple(c for cs in below.values() for c in cs)})
        elif k == "op" and t[1] == "?":
            for x in t[2][1:]:
                add(self.parts(x, depth + 1), (t[2][0],))
        else:
            for x in t[2] if k == "any" else t[1] if k == "tup" else [x for x in t[1:3] if x is not None] if k == "arr" else \
                    [x for _, x in t[2]] + ([t[1]] if t[1] is not None else []) if k == "st" else ():
                add(self.parts(x, depth + 1))
        return out

    def exposed(self, g):
        """What a function hands back as it is stored, and under which conditions: {place: (condition, …)}. A condition
        counts when the answer, or the variable that carries it, is given inside its branch or after a way out of it."""
        got = self._exposed.get(g)
        if got is not None:
            return got
        self._exposed[g] = {}
        n, given, answers = self.fn[g], {}, []
        V = lambda x: self.value(x, g)

        def refusals(fid):
            """The conditions a call of this function must meet to go on."""
            return tuple(y for t in self.facts(fid) for y in ((self.mk("op", t[4], (t[5], t[6]), 0),) if t[0] == "cmp" and t[7] else (t[4],) if t[0] == "yes" and t[5] is not None else ()))

        def ways_out(x):
            stack = [x]
            while stack:
                y = stack.pop()
                if isinstance(y, list):
                    stack.extend(y)
                elif isinstance(y, dict):
                    if y.get("nodeType") in ("Return", "RevertStatement") or y.get("nodeType") == "FunctionCall" and (y.get("expression") or {}).get("name") in ("revert", "require"):
                        return True
                    stack.extend(v for v in y.values() if isinstance(v, (dict, list)))
            return False

        def walk(x, conds):
            """Reads one statement; answers with the conditions that hold after it."""
            nt = (x or {}).get("nodeType")
            if nt in ("Block", "UncheckedBlock"):
                for s in x.get("statements") or []:
                    conds = walk(s, conds)
            elif nt == "IfStatement":
                c = V(x.get("condition"))
                walk(x.get("trueBody"), conds + (c,))
                walk(x.get("falseBody"), conds + (c,))
                if ways_out(x.get("trueBody")) or ways_out(x.get("falseBody")):
                    conds += (c,)
            elif nt in ("ForStatement", "WhileStatement", "DoWhileStatement"):
                walk(x.get("initializationExpression"), conds)
                walk(x.get("body"), conds)
                if ways_out(x.get("body")):
                    conds += (V(x["condition"]),) if x.get("condition") else ()
            elif nt == "Return":
                if x.get("expression"):
                    answers.append((V(x["expression"]), conds))
            elif nt in ("ExpressionStatement", "VariableDeclarationStatement"):
                e = x.get("initialValue") if nt == "VariableDeclarationStatement" else x.get("expression")
                if (e or {}).get("nodeType") == "Assignment":
                    e = e.get("rightHandSide")
                elif (e or {}).get("nodeType") == "FunctionCall" and nt == "ExpressionStatement":
                    name = (e.get("expression") or {}).get("name")
                    b = self.bind(e, g)
                    if name in ("require", "assert") and e.get("arguments"):
                        return conds + (V(e["arguments"][0]),)
                    for t in (b or {}).get("targets") or []:
                        env = self.env(b, t, g)
                        conds += tuple(self.subst(c, env) for c in refusals(t))
                    return conds
                if e:
                    for p, more in self.parts(V(e)).items():
                        if p not in given or len(conds + more) < len(given[p]):
                            given[p] = conds + more
            return conds

        start = ()
        for m in n.get("modifiers") or []:
            t = (m.get("modifierName") or {}).get("referencedDeclaration")
            if t in self.fn:
                start += refusals(t)
        end = walk(n.get("body"), start)
        for p in (n.get("returnParameters") or {}).get("parameters") or []:
            if p.get("name") and self.defs(g).get(p["id"]):
                answers.append((self.variable(p["id"], g), end))
        out = {}
        for v, conds in answers:
            for p, more in self.parts(v).items():
                conds2 = tuple(dict.fromkeys(conds + more + given.get(p, ())))
                if p not in out or len(conds2) < len(out[p]):
                    out[p] = conds2
        self._exposed[g] = out
        return out

    def shown_by(self, n):
        """The views that hand back this stored value: [(contract, view, the condition that may hide it or None)], the
        ones that hide nothing first."""
        got = self._by.get(n)
        if got is not None:
            return got
        t, got = self.N[n], []
        ways = [(t[2][:i], t[3]) for i in range(len(t[2]), -1, -1)]
        for path, keys in ways:
            for cid, fid, ks, conds in self.shown().get((t[1], path), ()):
                if self._same_entry(ks, keys):
                    got.append((cid, fid, next((c for c in conds if self.hides(c, n)), None)))
        if not got:                                             # a whole list, whose elements are handed back one by one
            for (root, path), them in self.shown().items():
                if root == t[1] and path[:len(t[2]) + 1] == t[2] + ("[]",) and self.kind_of(self.type_at(root, t[2]))[0] == "array":
                    got += [(cid, fid, next((c for c in conds if self.hides(c, n)), None)) for cid, fid, ks, conds in them
                            if self._same_entry(ks, t[3])]
        got = self._by[n] = sorted(got, key=lambda x: (x[2] is not None, x[0], x[1]))
        return got

    def things(self):
        """The places of a stored list whose key is a contract, not a person: the code calls the address it is kept under,
        moves it as a token, or declares it as a contract. {(root, path up to that key)}."""
        if self._things is None:
            self._things = set()
            for _, fid in self.doors:
                fs = self.acts(fid)
                called = {x for t in fs if t[0] in ("pay", "pull") and t[4] is not None for x in (t[4],)} | {t[7] for t in fs if t[0] == "ext"}
                for t in fs:
                    if t[0] != "set":
                        continue
                    _, root, path, keys = self.N[t[4]]
                    at = [i for i, m in enumerate(path) if m == "[]"]
                    for i, k in zip(at, keys):
                        q = self.N[k]
                        if k in called or q[0] == "this" or q[0] == "p" and not q[2] and self.kind_of((self.var.get(q[1]) or {}).get("typeName"))[0] == "contract":
                            self._things.add((root, path[:i + 1]))
        return self._things

    def _same_entry(self, ks, keys):
        """Does a view that reads under the keys `ks` reach the entry under `keys`? Each of its keys must be one that whoever
        calls the view chooses, or the very same key, or worked out from another key it reads with, which stands for the
        entry (`books[groupOf[id]].notes[id]`)."""
        free = [self._any_key(k) for k in ks]
        chosen = {p for k, f in zip(ks, free) if f for p, _ in self.given(k)}
        return all(f or k == m or any(p in chosen for p, _ in self.given(k)) for k, m, f in zip(ks, list(keys) + [None] * len(ks), free))

    def _any_key(self, k):
        """Can whoever calls the view choose this key: is it an argument, or whoever calls?"""
        return any(self.N[x][0] in ("p", "caller") for x in self.alternatives(k))

    def written(self):
        """{(root, path): [(the door, the fact)]}: every write of a stored value, by every call anybody can make."""
        if self._written is None:
            self._written = {}
            for cid, fid in self.doors:
                for t in self.acts(fid):
                    if t[0] == "set":
                        q = self.N[t[4]]
                        self._written.setdefault((q[1], q[2]), []).append((fid, t))
        return self._written

    def writes_of(self, root, path):
        """Every write that changes the value at a path: of the value, of what holds it, of a part of it."""
        return [w for (r, p), ws in self.written().items() if r == root and (p[:len(path)] == path or path[:len(p)] == p) for w in ws]

    def given_there(self, w, path):
        """What a write gives to the value at `path`: the part of what it writes that stands there."""
        val = w[6]
        for m in path[len(self.N[w[4]][2]):]:
            val = self.element(val, self.ZERO) if m == "[]" else self.member(val, m)
        return val

    def hides(self, cond, place):
        """May this condition keep back a value that is stored? No, when it names no stored value; and no, when it only
        asks whether the entry exists: what it tests is written once, where the entry is made. Everything else may: the
        answer of another contract, whoever calls, a yes or no or a number that somebody hands in."""
        me = self.N[place]
        for x in self.leaves(cond):
            t = self.N[x]
            if t[0] in ("p", "c", "this", "env", "rec") or t[0] == "s" and t[1] == me[1] and t[2] == me[2]:
                continue
            if t[0] != "s":
                return True
            choice = self.number_type(self.type_at(t[1], t[2]))
            name = str(t[2][-1] if t[2] and t[2][-1] != "[]" else (self.var.get(t[1]) or {}).get("name", "") if isinstance(t[1], int) else "")
            for door, w in self.writes_of(t[1], t[2]):
                if w[5] == "clear":
                    continue
                keys, val = self.N[w[4]][3], self.given_there(w, t[2])
                if any(self.fresh(k) for k in keys):            # an entry made in this call, under a number of its own
                    if choice and self.handed(val):
                        return True
                    continue
                if choice and self.handed(val) and (HIDING.search(name) or self.abi(self.type_at(t[1], t[2])) == "bool" or not self.first(door, t)):
                    return True
                if not any(v[0] == "set" and v[5] != "clear" and v is not w and self.N[v[4]][1] == me[1] and set(self.N[v[4]][3]) & set(keys)
                           and self.N[v[4]][2][:len(me[2])] == me[2][:len(self.N[v[4]][2])] for v in self.acts(door)):
                    return True
        return False

    def handed(self, n):
        """Is this value one that somebody hands in: does it rest on an argument, on who calls or on the call itself? An
        argument that only says which stored value is read does not count."""
        return any("k" not in how for _, how in self.given(n)) or any(self.N[y][0] in ("caller", "env") for y in self.leaves(n))

    def fresh(self, n, depth=0):
        """Is this key a number made in the call itself (`++last`)?"""
        got = self._fresh.get(n)
        if got is None:
            self._fresh[n] = False
            t = self.N[n]
            k = t[0]
            got = k == "op" and t[1] in ("++", "+") and self.N[t[2][0]][0] == "s" and (t[1] == "++" or t[3] != 0) \
                or k in ("op", "any", "tup") and any(self.fresh(x, depth) for x in t[1 if k == "tup" else 2]) or k == "call" and depth < 8 and self.fresh(self.inner(n), depth + 1)
            self._fresh[n] = got
        return got

    def carries(self, door):
        """Where a call says or keeps a value as it is: ({value: [(emit, number of the field)]}, {value: [write]}), each
        value found by its own number and by the one it has once the calls around it are opened."""
        got = self._carries.get(door)
        if got is None:
            said, kept = {}, {}
            for t in self.acts(door):
                if t[0] == "emit" and t[4] in self.event:
                    for i, v in enumerate(t[5]):
                        for x in {v, self.through(v)}:
                            said.setdefault(x, []).append((t, i))
                elif t[0] == "set" and t[5] in ("=", "push"):
                    for x in {t[6], self.through(t[6])}:
                        kept.setdefault(x, []).append(t)
            got = self._carries[door] = (said, kept)
        return got

    def fields(self, event):
        """An event as `cast logs` wants it: (its declaration, the types, the fields), or None when a type is not known or
        the event has no topic of its own."""
        if event not in self._fields:
            ev = self.event[event]
            ps = (ev.get("parameters") or {}).get("parameters") or []
            types = [self.abi(p.get("typeName")) for p in ps]
            self._fields[event] = None if None in types or ev.get("anonymous") else (
                f"{ev['name']}({', '.join(y + (' indexed' if p.get('indexed') else '') + (' ' + p['name'] if p.get('name') else '') for y, p in zip(types, ps))})", types, ps)
        return self._fields[event]

    def asks(self, door):
        """What a call asks of a stored value before it goes on: {(`!=` or `==`, the place): is it asked every time}, `!=`
        when it refuses a value that is there already, `==` when it refuses one that is still zero."""
        got = self._asks.get(door)
        if got is None:
            got = self._asks[door] = {}
            for t in self.acts(door):
                if t[0] == "cmp" and t[4] in ("==", "!=") and t[7] == "alone":
                    for a, b in ((t[5], t[6]), (t[6], t[5])):
                        a = self.through(a)
                        if self.N[a][0] == "s" and self.N[b][0] == "c" and self.N[b][2] == 0:
                            got[t[4], a] = got.get((t[4], a), False) or t[3]
        return got

    def together(self, door, a, b):
        """Does the fact `a` happen in every run of this call in which the fact `b` does? Yes when it always happens. Yes too
        when some function of the call always leads to `a` and is on every way to the function of `b`."""
        if a[3] or a is b:
            return True
        key = (a[0], a[1], a[2])
        if key not in self._sure:
            self._sure[key] = any(t[0] == a[0] and t[2] == a[2] and t[3] for t in self.own(a[1])[0])
        return self._sure[key] and any(f == b[1] or b[1] not in self._around(door, f) for f in self._lead(door, a[1]))

    def _lead(self, door, to):
        """The functions of a call whose every run ends in this one: itself, whoever calls it every time, and so on up."""
        got = self._routes.get((door, "lead", to))
        if got is None:
            all_, got = self._around(door, None), {to}
            while True:
                more = {f for f in all_ if f not in got and any(sure and len(b["targets"]) == 1 and b["targets"][0] in got for b, _, sure, _ in self.own(f)[1])}
                if not more:
                    break
                got |= more
            self._routes[door, "lead", to] = got
        return got

    def _around(self, door, without):
        """The functions a call can reach without going through this one."""
        got = self._routes.get((door, without))
        if got is None:
            got, stack = set(), [door]
            while stack:
                f = stack.pop()
                if f not in got and f != without:
                    got.add(f)
                    stack.extend(g for b, _, _, _ in self.own(f)[1] for g in b["targets"])
            self._routes[door, without] = got
        return got

    def first(self, door, place):
        """Does this call ask whether the stored value is still zero before it writes it?"""
        for t in self.acts(door):
            if t[0] == "cmp" and t[4] in ("==", "!="):
                for a, b in ((t[5], t[6]), (t[6], t[5])):
                    q = self.N[self.through(a)]
                    if q[0] == "s" and q[1:3] == place[1:3] and self.N[b][0] == "c" and self.N[b][2] == 0:
                        return True
        return False

    def told(self, n):
        """The event that already carried this stored value when it was written, or None: in every call that writes it,
        an event of the same call carries exactly what is written."""
        t = self.N[n]
        key = (t[1], t[2])
        if key in self._told:
            return self._told[key]
        self._told[key] = None
        found = None
        ws = [w for w in self.writes_of(*key) if w[1][5] != "clear"]
        for door, w in ws:
            q = self.N[w[4]]
            if len(q[2]) > len(t[2]):                           # only a part of it is written here
                return None
            val = self.given_there(w, t[2])
            v = next((e for e in self.acts(door) if e[0] == "emit" and self.together(door, e, w) and any(val == x or self.through(x) == self.through(val) for x in e[5])), None)
            if v is None:
                return None
            found = v
        self._told[key] = found
        return found


def read(asts, files, decls, functions, contracts, impls, who, where, conditions, runtime, entry):
    import direct
    import loss
    import publishes
    try:
        s = Sides(asts, files, decls, functions, impls, who, where, conditions, runtime)
        return {"direct": direct.read(s), "loss": loss.read(s), "publishes": publishes.read(s)}
    except RecursionError:                                        # each of the three then says that it was not decided
        return {"stopped": "the calls of this code go deeper than it follows"}
    except (AttributeError, IndexError, KeyError, TypeError, ValueError) as e:      # and the rest of the review stands
        return {"stopped": f"the code has a shape it does not know ({type(e).__name__}: {e})"[:200]}


def stopped(index):
    """Why nothing was kept: the sentence each of the three answers gives then."""
    return f"The reader stopped before the end: {(index.get('sides') or {}).get('stopped') or 'the index holds nothing for this question'}."
