"""What a call only a key can make does that anybody can do as well.

    function accrue(uint256 id) external { require(rows[id].at != 0); _accrue(id); }
    function setRate(uint256 id, uint256 x) external onlyOwner { require(rows[id].at != 0); _accrue(id); rows[id].rate = x; }

`setRate` writes all that `_accrue` writes, and none of it is a power of its owner: anybody brings the same about with `accrue`.
What the owner alone can do is the rest, `rows[id].rate = x`. `run` proves that for a function, in one of two shapes, or says
nothing about it:

  - THE SAME STEPS. Every statement of a call open to everybody stands, the same and in the same order, in the body of the key's
    call, and so does every modifier it has. Between them the key's call gives none of its names another value;
  - THE OPEN CALL ITSELF. The key's call calls a function that is open to everybody, whatever it hands it.

In both, nothing the key's call does before that step can change what the step finds outside this project (another contract told
something, assembly), and no line of the step asks who is calling. What the key's call STORES before it is no reason to say no:
that stored value is a power of its own, and it is followed to every line that reads it. Nothing here knows a project by name.
"""
import json

import flow

LEAVE = {"id", "src", "nameLocation", "nameLocations", "memberLocation", "typeDescriptions", "argumentTypes", "isLValue", "isPure", "isConstant", "lValueRequested",
         "documentation", "scope", "assignments", "overloadedDeclarations", "functionReturnParameters", "tryCall"}
KINDS = ("key", "unknown", "own")


def _all(node):
    stack = [node]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if x.get("nodeType"):
                yield x
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
        elif isinstance(x, list):
            stack.extend(x)


def _type(e):
    return ((e or {}).get("typeDescriptions") or {}).get("typeString") or ""


def _same_words(node, names):
    """One statement as text that is equal for two functions exactly when it does the same: a name of the function itself counts by
    its name, everything else (a stored value, a function, a constant) by what it refers to."""
    def go(x):
        if isinstance(x, list):
            return [go(y) for y in x]
        if not isinstance(x, dict):
            return x
        out = {k: go(v) for k, v in x.items() if k not in LEAVE and k != "referencedDeclaration"}
        r = x.get("referencedDeclaration")
        if r is not None:
            out["refers"] = names.get(r, r)
        return out
    return json.dumps(go(node), sort_keys=True)


def _caller(x):
    return x.get("nodeType") == "MemberAccess" and x.get("memberName") in ("sender", "origin") and (x.get("expression") or {}).get("name") in ("msg", "tx") \
        or x.get("nodeType") == "FunctionCall" and (x.get("expression") or {}).get("name") == "_msgSender"


def _tells_outside(node):
    """Does this code call another contract in a way that can change it, or run assembly?"""
    for x in _all(node):
        if x["nodeType"] == "InlineAssembly":
            return True
        if x["nodeType"] == "FunctionCall" and x.get("kind") == "functionCall":
            t = _type(x.get("expression"))
            if ("external" in t or "payable" in t or t.startswith("function (bytes memory)")) and " view" not in t and " pure" not in t:
                return True
        if x["nodeType"] == "FunctionCall" and (x.get("expression") or {}).get("nodeType") == "NewExpression" and "contract " in _type(x):
            return True
    return False


def _asks_who(node):
    """Does a yes or no of this code depend on who is calling?"""
    for x in _all(node):
        if _type(x) != "bool" and not (x["nodeType"] in ("BinaryOperation", "IndexAccess") and _type(x) == "bool"):
            continue
        if x["nodeType"] == "FunctionCall":
            t = _type(x.get("expression"))
            if "external" in t and " view" not in t and " pure" not in t:
                continue                                # `token.transferFrom(msg.sender, ...)`: what the token answers
        if any(_caller(y) for y in _all(x)):
            return True
    return False


def run(nodes, who, targets, callees):
    """{a call that is not open to everybody: {a function: the open call that does the same}}. `nodes`: {id: (tree, file)};
    `who`: {entry point: who may call it}; `targets(ref)`: the bodies a reference can run; `callees(fid)`: what a body calls."""
    def closure(starts):
        seen, todo = set(), list(starts)
        while todo:
            x = todo.pop()
            if x not in seen and x in nodes:
                seen.add(x)
                todo += callees(x)
        return seen

    def refs(node):
        got = set()
        for x in _all(node):
            for r in (x.get("referencedDeclaration"), x.get("function")):
                if isinstance(r, int):
                    got |= {t for t in targets(r) if t in nodes}
        return got

    read = {}

    def parts(fid):
        got = read.get(fid)
        if got is None:
            n = nodes[fid][0]
            names = {x["id"]: x.get("name") for x in _all(n) if x["nodeType"] == "VariableDeclaration" and x.get("name")}
            ss = (n.get("body") or {}).get("statements") or []
            got = read[fid] = {"ss": ss, "words": [_same_words(s, names) for s in ss], "names": names,
                               "mods": [(_same_words(m, names), m) for m in n.get("modifiers") or []]}
        return got

    asks, out = {}, {}

    def plain(starts):
        """No line of these functions, or of a function they call in the same contract, asks who is calling. A contract they call from
        outside is asked by this contract, whoever began."""
        fns, todo = set(), list(starts)
        while todo:
            x = todo.pop()
            if x in fns or x not in nodes:
                continue
            fns.add(x)
            away = {id(c["expression"]) for c in _all(nodes[x][0]) if c["nodeType"] == "FunctionCall" and " external" in _type(c.get("expression"))}
            todo += [t for y in _all(nodes[x][0]) if id(y) not in away and isinstance(y.get("referencedDeclaration"), int) for t in targets(y["referencedDeclaration"])]
        for x in fns:
            if x not in asks:
                asks[x] = _asks_who(nodes[x][0])
            if asks[x]:
                return False
        return True

    def unread(node):
        """Does this code call a function whose body is not here (a base contract or a library of a dependency) and that can write?"""
        events = {id(x.get("eventCall")) for x in _all(node) if x["nodeType"] == "EmitStatement"}
        return any(x["nodeType"] == "FunctionCall" and x.get("kind") == "functionCall" and id(x) not in events
                   and isinstance((x.get("expression") or {}).get("referencedDeclaration"), int) and not refs(x["expression"])
                   and _type(x["expression"]).startswith("function") and " view" not in _type(x["expression"]) and " pure" not in _type(x["expression"])
                   for x in _all(node))

    def quiet(ss):
        """These statements tell no other contract anything, whatever they call inside the project."""
        bodies = list(ss) + [nodes[x][0] for x in closure(r for s in ss for r in refs(s))]
        return not any(_tells_outside(b) or unread(b) for b in bodies)

    def touched(ss, used):
        """Can these statements give one of these names another value, or hand the thing it names to a function that could?"""
        for s in ss:
            for x in _all(s):
                if x["nodeType"] == "Assignment" or x["nodeType"] == "UnaryOperation" and x.get("operator") in ("++", "--", "delete"):
                    left = x.get("leftHandSide") if x["nodeType"] == "Assignment" else x.get("subExpression")
                    if any(y.get("name") in used and y["nodeType"] == "Identifier" for y in _all(left)):
                        return True
                if x["nodeType"] == "VariableDeclaration" and x.get("name") in used:
                    return True
                if x["nodeType"] == "FunctionCall" and x.get("kind") == "functionCall" and any(
                        flow.bare(a).get("nodeType") == "Identifier" and flow.bare(a).get("name") in used and (" memory" in _type(a) or " storage" in _type(a)) for a in x.get("arguments") or []) \
                        and any("view" != (nodes[t][0].get("stateMutability") or "") and "pure" != (nodes[t][0].get("stateMutability") or "") for t in refs(x.get("expression") or {})):
                    return True
        return False

    open_calls = [e for e, w in who.items() if w == "anyone" and e in nodes and parts(e)["ss"]]
    for e, w in who.items():
        if w not in KINDS or e not in nodes:
            continue
        me = parts(e)
        got = {}                                        # where a statement of this body stands -> the open call it belongs to
        for i, s in enumerate(me["ss"]):
            its = [t for t in refs(s) if who.get(t) == "anyone"]
            if len(its) == 1 and refs(s) <= {its[0]} | {t for t in refs(s) if nodes[t][0].get("stateMutability") in ("view", "pure")} and quiet(me["ss"][:i]) and plain(its):
                got[i] = its[0]
        for o in open_calls:
            it = parts(o)
            if o == e or not {m for m, _ in it["mods"]} <= {m for m, _ in me["mods"]}:
                continue
            at, k = [], 0
            for i, words in enumerate(me["words"]):
                if k < len(it["words"]) and words == it["words"][k]:
                    at.append(i)
                    k += 1
            if k < len(it["words"]):
                continue
            between = [me["ss"][i] for i in range(at[0], at[-1]) if i not in at]
            before = [me["ss"][i] for i in range(at[-1]) if i not in at]
            used = set(it["names"].values())
            if touched(between, used) or not quiet(before) or not plain([o]):
                continue
            for i in at:
                got.setdefault(i, o)
        if not got:
            continue
        theirs = {}
        for i, o in got.items():
            for x in closure(refs(me["ss"][i])):
                theirs.setdefault(x, o)
        said = {r for i in got for r in refs(me["ss"][i])}
        mine = closure([r for i, s in enumerate(me["ss"]) if i not in got for r in refs(s)] + [r for _, m in me["mods"] for r in refs(m)]
                       + [c for c in callees(e) if c not in said])
        theirs = {x: o for x, o in theirs.items() if x not in mine and x != e}
        if theirs:
            out[e] = theirs
    return out
