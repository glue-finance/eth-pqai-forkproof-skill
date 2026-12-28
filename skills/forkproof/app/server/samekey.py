"""A mark that a key's call can only write where it already stands.

    function open(id) external        { require(day[id] == 0); day[id] = block.timestamp; ... }
    function setFee(id, fee) onlyOwner { require(day[id] != 0); ...; day[id] = block.timestamp; }

`setFee` writes the value that makes `open` refuse, and it can shut `open` for nobody: it first refuses every id that was
never opened, and an id that was opened is refused by `open` in any case. Read as "a key can shut an entry out", that is a
false statement about the project. `run` proves the shape for one function and one stored value, or says nothing:

  - the value belongs to one entry of a mapping, and the index is a name that is given its value once;
  - the function refuses while the value is zero, in a statement that always runs, before it writes the value or calls code
    that writes it;
  - every write of the value the function can reach is a write at that same entry, followed through the arguments;
  - nothing in the project ever takes the mark away: every write of the value stores something that is never zero, and no
    line stores or deletes the whole entry, and no assembly of the contract stores anything.
"""
import flow


def brings(gate, place, writer, keeps):
    """Can this call of a key bring this refusal about? One that fires only while the value is zero needs a write of zero, one
    that fires while a mark is set needs a write that sets it, and a call that writes the mark only where it stands already
    (`keeps`) brings neither. `writer`: {"sets", "can0"}, as depend.py read the call."""
    return (writer["sets"] or not gate.get("set")) and (writer["can0"] or not gate.get("zero")) and not (gate.get("set") and place in keeps)


def _all(node, kinds):
    stack, out = [node], []
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if x.get("nodeType") in kinds:
                out.append(x)
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
        elif isinstance(x, list):
            stack.extend(x)
    return out


def _type(e):
    return ((e or {}).get("typeDescriptions") or {}).get("typeString") or ""


def _targets(node):
    """Every expression this code stores something in: the left side of an assignment, `x++`, `delete x`."""
    out = []
    for x in _all(node, ("Assignment", "UnaryOperation")):
        if x["nodeType"] == "UnaryOperation" and x.get("operator") not in ("++", "--", "delete"):
            continue
        t = flow.bare(x.get("leftHandSide") if x["nodeType"] == "Assignment" else x.get("subExpression"))
        out += [flow.bare(c) for c in t.get("components") or [] if c] if t.get("nodeType") == "TupleExpression" else [t]
    return out


class Reader:
    def __init__(self, nodes, functions, decls, variables):
        self.nodes, self.functions, self.decls, self.variables = nodes, functions, decls, variables
        self.moved, self.first = {}, {}

    def once(self, fid):
        """(the names of this function that are given another value later, the first value of each local name)."""
        if fid not in self.moved:
            n = self.nodes[fid]
            self.moved[fid] = {t.get("referencedDeclaration") for t in _targets(n) if t.get("nodeType") == "Identifier"} \
                | {r.get("declaration") for a in _all(n, ("InlineAssembly",)) for r in a.get("externalReferences") or []}
            self.first[fid] = {ds[0]["id"]: x["initialValue"] for x in _all(n.get("body") or {}, ("VariableDeclarationStatement",))
                               for ds in [x.get("declarations") or []] if len(ds) == 1 and ds[0] and x.get("initialValue")}
        return self.moved[fid], self.first[fid]

    def path(self, e, fid, env, depth=0):
        """What an expression names, written so that two names of one place are equal; None when it cannot be told."""
        e = flow.bare(e) if isinstance(e, dict) else {}
        nt, d = e.get("nodeType"), e.get("referencedDeclaration")
        if depth > 12:
            return None
        if flow.is_msg_sender(e):
            return ("caller",)
        if nt == "Identifier":
            if (self.variables.get(d) or {}).get("state"):
                return ("state", d)
            if d in env:
                return env[d]
            moved, first = self.once(fid)
            if d in moved or d not in self.variables:
                return None
            if d in first and "storage" in _type(e) or d in first and flow.bare(first[d]).get("nodeType") == "Identifier":
                return self.path(first[d], fid, env, depth + 1)
            return ("name", d)
        if nt == "MemberAccess" and d in self.decls:
            base = self.path(e.get("expression"), fid, env, depth + 1)
            return base and base + (".", d)
        if nt == "IndexAccess":
            base, at = self.path(e.get("baseExpression"), fid, env, depth + 1), self.path(e.get("indexExpression"), fid, env, depth + 1)
            # an index that is stored, or a member of a struct in memory, can be another one by the time it is read again
            return base + ("[", at) if base and at and at[0] in ("name", "caller") and len(at) <= 2 else None
        return None

    def handed(self, call, fid, env):
        """(the function an internal call runs, what each of its parameters names), or (None, None)."""
        ex = flow.bare(call.get("expression") or call.get("modifierName") or {})
        to = ex.get("referencedDeclaration")
        if to not in self.nodes or call.get("kind") == "typeConversion":
            return None, None
        ps = [p["id"] for p in (self.nodes[to].get("parameters") or {}).get("parameters") or []]
        given = list(call.get("arguments") or [])
        if len(given) + 1 == len(ps) and ex.get("nodeType") == "MemberAccess":
            given.insert(0, ex.get("expression"))
        if len(given) != len(ps) or call.get("names"):
            return to, {}
        moved, _ = self.once(to)
        return to, {p: at for p, a in zip(ps, given) for at in [self.path(a, fid, env)] if at and p not in moved}

    def refuses(self, stmt, fid, env):
        """The places this statement refuses on while they are zero."""
        nt, conds = stmt.get("nodeType"), []
        if nt == "ExpressionStatement":
            c = stmt.get("expression") or {}
            if c.get("nodeType") == "FunctionCall" and (c.get("expression") or {}).get("name") in ("require", "assert") and c.get("arguments"):
                conds = [(c["arguments"][0], True)]
        elif nt == "IfStatement" and not stmt.get("falseBody"):
            t = stmt.get("trueBody") or {}
            t = (t.get("statements") or [{}])[0] if t.get("nodeType") == "Block" and len(t.get("statements") or []) == 1 else t
            c = t.get("expression") or {}
            if t.get("nodeType") == "RevertStatement" or (t.get("nodeType") == "ExpressionStatement" and (c.get("expression") or {}).get("name") == "revert"):
                conds = [(stmt.get("condition"), False)]
        out = []
        while conds:
            e, goes_on = conds.pop()                            # `goes_on`: the answer of `e` with which the call goes on
            e = flow.bare(e or {})
            op = e.get("operator")
            if e.get("nodeType") == "UnaryOperation" and op == "!":
                conds.append((e.get("subExpression"), not goes_on))
            elif e.get("nodeType") == "BinaryOperation" and op == ("&&" if goes_on else "||"):
                conds += [(e.get("leftExpression"), goes_on), (e.get("rightExpression"), goes_on)]
            elif e.get("nodeType") == "BinaryOperation" and op == ("!=" if goes_on else "=="):
                for a, b in ((e["leftExpression"], e["rightExpression"]), (e["rightExpression"], e["leftExpression"])):
                    if flow.bare(b).get("nodeType") == "Literal" and flow.bare(b).get("value") == "0":
                        out.append(self.path(a, fid, env))
            elif goes_on and _type(e) == "bool" and e.get("nodeType") in ("MemberAccess", "IndexAccess"):
                out.append(self.path(e, fid, env))
        return [p for p in out if p]

    def ends(self, p, part):
        return bool(p) and (p[-1] == part and p[-2:-1] == (".",) or p[:2] == ("state", part) and p[2:3] == ("[",))

    def gates(self, fid, env, part, writers, depth=0):
        """The places of this value the function has refused on, by the time it writes the value or calls what writes it."""
        n, out = self.nodes[fid], []
        body = (n.get("body") or {}).get("statements") or []
        if depth > 4:
            return out
        for m in n.get("modifiers") or []:
            to, given = self.handed(m, fid, env)
            if to in self.nodes and to not in writers:
                out += self.gates(to, given or {}, part, writers, depth + 1)
        for s in body:
            if s.get("nodeType") == "PlaceholderStatement":
                break
            calls = [self.handed(c, fid, env) for c in _all(s, ("FunctionCall",))]
            if any(to in writers for to, _ in calls) or any(self.ends(self.path(t, fid, env), part) or self.path(t, fid, env) is None and "storage" in _type(t) for t in _targets(s)):
                break
            out += [p for p in self.refuses(s, fid, env) if self.ends(p, part)]
            c = s.get("expression") or {}
            if s.get("nodeType") == "ExpressionStatement" and c.get("nodeType") == "FunctionCall":
                to, given = self.handed(c, fid, env)
                if to is not None:
                    out += self.gates(to, given, part, writers, depth + 1)
            if s.get("nodeType") == "Return":
                break
        return out

    def same(self, fid, env, part, at, writers, stores, seen, depth=0):
        """Is every write of the value this function reaches a write at `at`? `stores`: the functions that write it in their
        own body; each one met is put in `seen`."""
        if depth > 8:
            return False
        n = self.nodes[fid]
        if fid in stores:
            seen.add(fid)
            member = self.decls.get(part) or {}
            for t in _targets(n):
                p = self.path(t, fid, env)
                if self.ends(p, part) or t.get("referencedDeclaration") == part:
                    if p != at:
                        return False
                elif p is None and t.get("nodeType") == "MemberAccess" and t.get("memberName") == member.get("name"):
                    return False
        for c in _all(n, ("FunctionCall",)):
            to, given = self.handed(c, fid, env)
            if to in writers and not self.same(to, given, part, at, writers, stores, seen, depth + 1):
                return False
        return True


def run(nodes, functions, contracts, decls, variables):
    """{an entry point: [the stored values it can only write where they already stand]}."""
    out, by_part, whole, all_of = {}, {}, {}, {}
    pk = lambda q, name: q.get("part") or q.get("decl") or q.get(name)
    own = {i: f for i, f in functions.items() if f["where"] == "src"}
    for i, f in own.items():
        for w in f["writes"]:
            by_part.setdefault(pk(w, "field"), []).append((i, w))
    rd = Reader(nodes, functions, decls, variables)

    def stored_whole():
        """The structs a line of the project stores or deletes as a whole."""
        if "names" not in all_of:
            all_of["names"] = {x.split(" ")[0].split(".")[-1].rstrip(")[]") for i in own for n in [nodes.get(i) or {}]
                               for t in _targets(n) + [flow.bare((c.get("expression") or {}).get("expression")) for c in _all(n, ("FunctionCall",))
                                                       if (c.get("expression") or {}).get("memberName") in ("push", "pop")]
                               if t.get("nodeType") != "Identifier" or (variables.get(t.get("referencedDeclaration")) or {}).get("state")
                               for x in _type(t).split("struct ")[1:]}
        return all_of["names"]

    def by_assembly(home):
        """Does assembly store something in a contract that keeps this value? `home`: the contract that declares it."""
        if home not in all_of:
            kept = {c["name"] for c in contracts.values() if home in [c["name"]] + list(c.get("linearNames") or [])}
            code = {i for i, f in own.items() if not home or f["contract"] in kept or any(f["contract"] in (c.get("linearNames") or []) for c in contracts.values() if c["name"] in kept)}
            code |= {int(x) for i in code for x in (own[i].get("reach") or {}).get("ids", [])}
            all_of[home] = any((x.get("functionName") or {}).get("name") == "sstore" for i in code for x in _all(nodes.get(i) or {}, ("YulFunctionCall",)))
        return all_of[home]

    def keeps_mark(part):
        """Does the project never take this mark away?"""
        if part not in whole:
            d = decls.get(part) or {}
            homes = {(decls.get(w.get("decl")) or {}).get("contract", "") for _, w in by_part.get(part, ())}
            whole[part] = isinstance(part, int) and bool(homes) and all(w["n"] == w.get("never0", 0) for _, w in by_part[part]) \
                and not (d.get("kind") == "field" and (d.get("struct") or "?") in stored_whole()) and not any(by_assembly(h) for h in homes)
        return whole[part]

    for i, f in own.items():
        if not f.get("entry") or not f.get("mutating") or i not in nodes:
            continue
        ids = [i] + [int(x) for x in (f.get("reach") or {}).get("ids", [])]
        written = {pk(w, "field") for x in ids if x in functions for w in functions[x]["writes"]}
        for part in {pk(q, "what") for x in ids if x in functions for q in functions[x]["facts"] if q["k"] == "gate" and q.get("zero") and q.get("keyed")} & written:
            if not keeps_mark(part):
                continue
            stores = {x for x, _ in by_part[part]}
            writers = {x for x in functions if x in stores or stores & {int(y) for y in (functions[x].get("reach") or {}).get("ids", [])}}
            for at in rd.gates(i, {}, part, writers):
                seen = set()
                if rd.same(i, {}, part, at, writers, stores, seen) and stores & set(ids) <= seen:
                    out.setdefault(i, []).append(part)
                    break
    return out
