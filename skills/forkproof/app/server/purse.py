"""A payment only a key can make that comes out of one counter.

    function collect(address to) external onlyOwner { uint256 owed = fees; fees = 0; coin.transfer(to, owed); }
    function collect(address to, uint256 amount) external onlyOwner { fees -= amount; coin.transfer(to, amount); }

"A key can send value out" is true of both, and says nothing about whose value it is: neither can send more than `fees`
counts. `run` proves that shape for one entry point, or says nothing about it. What the counter holds is another question,
answered in `powers.py` from where it grows. The shape:

  - one function takes the amount off a stored counter, in a statement of its own body that always runs: `counter -= amount`
    outside an `unchecked` block, in a file of Solidity 0.8 or later (the compiler refuses more than it holds), or `amount = counter` and then `counter = 0`;
  - `amount` is a local name or a parameter that is given no other value after that;
  - every call of that function that can send value is handed `amount` and no other number, in no loop, and only one of them is
    made on any way through; a function of the project that it calls is read in the same way;
  - the entry point sends value in that function only.

A counter kept for each token or each account is the counter of the index the function used. Nothing here knows a project by
name.
"""
import re

import flow

NUMBER = re.compile(r"^(u?int\d*|int_const.*)$")
SENDS = re.compile(r"transfer|send|pay|mint|call|withdraw|redeem", re.I)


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


def _place(e, variables, decls):
    """(the stored value an expression reads, how the code writes the way to it), or None."""
    e = flow.bare(e) if isinstance(e, dict) else {}
    way, x, field = [], e, None
    for _ in range(8):
        nt, d = x.get("nodeType"), x.get("referencedDeclaration")
        if nt == "IndexAccess":
            i = flow.bare(x.get("indexExpression") or {})
            if i.get("nodeType") not in ("Identifier", "Literal") and not flow.is_msg_sender(i):
                return None
            way.append(str(i.get("referencedDeclaration") or i.get("value") or "caller"))
            x = flow.bare(x.get("baseExpression") or {})
        elif nt == "MemberAccess" and (decls.get(d) or {}).get("kind") == "field":
            field = field or d
            way.append("." + str(d))
            x = flow.bare(x.get("expression") or {})
        elif nt == "Identifier":
            v = variables.get(d) or {}
            if not v or not (v.get("state") or v.get("loc") == "storage") or v.get("const") or v.get("loc") == "transient" or (field is None and not v.get("state")):
                return None
            return (field or d, tuple(way) + (d,))
        else:
            return None
    return None


def _name(e):
    e = flow.bare(e) if isinstance(e, dict) else {}
    return e.get("referencedDeclaration") if e.get("nodeType") == "Identifier" else None


def _is_zero(e):
    e = flow.bare(e) if isinstance(e, dict) else {}
    return e.get("nodeType") == "Literal" and e.get("value") == "0"


def _numbers(call):
    """The numbers a call is handed: its arguments, the value sent with it, and what it is called on when that is a number."""
    got, ex = list(call.get("arguments") or []), call.get("expression") or {}
    if ex.get("nodeType") == "FunctionCallOptions":
        got += ex.get("options") or []
        ex = ex.get("expression") or {}
    if ex.get("nodeType") == "MemberAccess" and NUMBER.match(_type(ex.get("expression"))):
        got.append(ex.get("expression"))
    return [a for a in got if NUMBER.match(_type(a)) and flow.bare(a).get("nodeType") != "Literal"]


def run(nodes, functions, decls, variables, sending, checked):
    """{an entry point: {"key", "name", "fn", "line", "how"}}. `sending`: the functions whose own body sends value, by what
    follow.py saw, for each entry point: {entry: {function}}. `checked(file)`: does the compiler check the arithmetic of it?"""
    out = {}

    def drawn(fid):
        """[(the counter, the name of the amount, the statement that takes it, how, where in the body)] of one function."""
        ss, got = ((nodes.get(fid) or {}).get("body") or {}).get("statements") or [], []
        held = {}                                                   # a local name -> the place it was read from, whole
        for i, st in enumerate(ss):
            ds = st.get("declarations") or []
            if st.get("nodeType") == "VariableDeclarationStatement" and len(ds) == 1 and ds[0] and st.get("initialValue"):
                p = _place(st["initialValue"], variables, decls)
                if p:
                    held[ds[0]["id"]] = p
            e = st.get("expression") or {}
            if st.get("nodeType") != "ExpressionStatement":
                continue
            if e.get("nodeType") == "Assignment":
                p, op, rhs = _place(e.get("leftHandSide"), variables, decls), e.get("operator"), flow.bare(e.get("rightHandSide") or {})
                if p is None:
                    v = _name(e.get("leftHandSide"))
                    q = _place(rhs, variables, decls) if op == "=" else None
                    if v and q:
                        held[v] = q
                    elif v:
                        held.pop(v, None)
                    continue
                if op == "-=" and _name(rhs):
                    got.append((p, _name(rhs), st, "less", i))
                elif op == "=" and rhs.get("nodeType") == "BinaryOperation" and rhs.get("operator") == "-" \
                        and _place(rhs.get("leftExpression"), variables, decls) == p and _name(rhs.get("rightExpression")):
                    got.append((p, _name(rhs["rightExpression"]), st, "less", i))
                elif op == "=" and _is_zero(rhs):
                    got += [(p, v, st, "all", i) for v, q in held.items() if q == p]
            elif e.get("nodeType") == "UnaryOperation" and e.get("operator") == "delete":
                p = _place(e.get("subExpression"), variables, decls)
                got += [(p, v, st, "all", i) for v, q in held.items() if p and q == p]
        return got

    def given_later(fid, v, at, asked=True):
        """Is this name given another value in or after the statement that takes the amount, or (`asked`) named by assembly?"""
        n = nodes[fid]
        ss = (n.get("body") or {}).get("statements") or []
        asm = {r.get("declaration") for a in _all(n, ("InlineAssembly",)) for r in a.get("externalReferences") or []} if asked else set()
        after = [t for s in ss[at:] for x in _all(s, ("Assignment", "UnaryOperation"))
                 if x["nodeType"] == "Assignment" or x.get("operator") in ("++", "--", "delete")
                 for y in [flow.bare(x.get("leftHandSide") if x["nodeType"] == "Assignment" else x.get("subExpression"))]
                 for t in ([_name(c) for c in y.get("components") or [] if c] if y.get("nodeType") == "TupleExpression" else [_name(y)])]
        return v in asm or v in after

    def reaches(x):
        return {x} | {int(y) for y in (functions[x].get("reach") or {}).get("ids", [])} if x in functions else set()

    def calls_in(node, path=(), loop=False):
        """Every call of a body: (the call, the branches it stands in, whether a loop can make it again)."""
        got, nt = [], node.get("nodeType") if isinstance(node, dict) else None
        if isinstance(node, list):
            return [c for x in node for c in calls_in(x, path, loop)]
        if not isinstance(node, dict):
            return got
        if nt == "FunctionCall" and node.get("kind") != "typeConversion":
            got.append((node, path, loop))
        loop = loop or nt in ("ForStatement", "WhileStatement", "DoWhileStatement")
        for k, x in node.items():
            if isinstance(x, (dict, list)):
                got += calls_in(x, path + ((node["id"], k),) if nt in ("IfStatement", "Conditional") and k in ("trueBody", "falseBody", "trueExpression", "falseExpression") else path, loop)
        return got

    def sends_only(fid, v, senders, depth=0):
        """(does this function send `v` and nothing else, once on every way through it; where, in the body, it does). The first is
        "exact" when every send was read, "handed" when one of them is written in assembly and is only seen to be given `v`, or ""."""
        n = nodes[fid]
        body = n.get("body") or {}
        if depth > 4 or any(reaches(m) & senders for x in n.get("modifiers") or [] for m in [(x.get("modifierName") or {}).get("referencedDeclaration")]):
            return ""
        mine, level = [], "exact"
        for c, path, loop in calls_in(body):
            ex = c.get("expression") or {}
            ex = ex.get("expression") or {} if ex.get("nodeType") == "FunctionCallOptions" else ex
            to, name = ex.get("referencedDeclaration"), ex.get("memberName") or ex.get("name") or ""
            inner = to in nodes and "external" not in _type(ex) and bool(reaches(to) & senders)
            if not inner and not (fid in senders and SENDS.search(name) and (to not in nodes or "external" in _type(ex) or functions[to]["where"] != "src")):
                continue
            nums = _numbers(c)
            if not nums or loop or any(_name(a) != v for a in nums):
                return ""
            if inner:
                ps = [p["id"] for p in (nodes[to].get("parameters") or {}).get("parameters") or [] if NUMBER.match(_type(p))]
                got = sends_only(to, ps[0], senders, depth + 1) if len(ps) == 1 and not given_later(to, ps[0], 0, False) else ""
                if not got:
                    return ""
                level = "handed" if got == "handed" else level
            mine.append(path)
        asm = _all(body, ("InlineAssembly",))
        if fid in senders and any((x.get("functionName") or {}).get("name") in ("call", "callcode", "delegatecall") for a in asm for x in _all(a, ("YulFunctionCall",))):
            if mine or _all(asm, ("YulForLoop",)) or not any(r.get("declaration") == v for a in asm for r in a.get("externalReferences") or []):
                return ""
            return "handed"
        for i, a in enumerate(mine):                                # two sends on one way through would pay the amount twice
            for b in mine[i + 1:]:
                if not any(x[0] == y[0] and x[1] != y[1] for x in a for y in b):
                    return ""
        return level if mine else ""

    for e, senders in sending.items():
        e = int(e)
        if e not in nodes or e not in functions or not senders:
            continue
        senders = {int(x) for x in senders}
        # the function that sends: the entry point itself, or the one function it calls that can
        home = [e]
        ways = [c for c, _, loop in calls_in(nodes[e].get("body") or {}) if not loop
                and (c.get("expression") or {}).get("referencedDeclaration") in nodes and reaches((c.get("expression") or {}).get("referencedDeclaration")) & senders]
        if e not in senders and len(ways) == 1:
            home.append(ways[0]["expression"]["referencedDeclaration"])
        for g in home:
            for p, v, st, how, at in drawn(g):
                if how == "less" and not checked(functions[g]["file"]):
                    continue                                        # taking off more than there is would wrap round, and stop nothing
                level = "" if given_later(g, v, at) else sends_only(g, v, senders)
                early = any(_name(a) == v for s in ((nodes[g].get("body") or {}).get("statements") or [])[:at] for c in _all(s, ("FunctionCall",)) for a in _numbers(c))
                if level and not (early and given_later(g, v, 0)):
                    out[e] = {"key": p[0], "fn": g, "file": functions[g]["file"], "src": st.get("src", ""), "how": how, "exact": level == "exact"}
                    break
            if e in out:
                break
    return out
