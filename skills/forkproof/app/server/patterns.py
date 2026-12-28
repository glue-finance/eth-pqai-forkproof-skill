"""Six small patterns the code settles by itself, each read from the tree of one function and of the functions that call it.

  packed bytes        `abi.encodePacked` of several pieces: when at most one piece can change its length, two different inputs
                      never give the same bytes
  a pull that is none `transferFrom(address(this), …)` sends out, and the function names the receiver in no other call: no
                      contract is told an amount that did not arrive
  a loop of calls     every turn takes from the caller what the caller named, or every turn pays the one receiver out of the one contract the caller's
                      own list names: nobody waits behind somebody else who refuses
  the coin            the receiver is an address fixed at creation and the amount is what this very call brought: when the
                      receiver refuses, only the caller's own call reverts, and the coin stays with the caller
  a step on a grid    `(x / u) * u`: the largest multiple of `u` at or under `x`, which loses less than one `u`
  a copy set up once  every copy the project makes is set up in the function that creates it, before other code can run, only
                      once, and recorded there

Each has a twin that looks the same and is not: two pieces of free length, a pull from somebody else, a payee the loop changes,
an amount read from storage, two different units, a copy that is recorded and set up later. Those stay open.
"""
import re

import origin
import ways
from outcomes import only_value, uses, walk
from values import bare, ends, tstr


def unwrapped(e):
    """An expression without parentheses and conversions."""
    e = bare(e)
    while e.get("nodeType") == "FunctionCall" and e.get("kind") == "typeConversion" and e.get("arguments"):
        e = bare(e["arguments"][0])
    return e


def is_this(e):
    e = unwrapped(e)
    return e.get("nodeType") == "Identifier" and e.get("name") == "this" and (e.get("referencedDeclaration") or 0) < 0


def is_sender(e):
    e = unwrapped(e)
    b = bare(e.get("expression")) if e.get("nodeType") == "MemberAccess" else {}
    return e.get("memberName") == "sender" and b.get("name") == "msg" and (b.get("referencedDeclaration") or 0) < 0


class Patterns:
    def __init__(self, world, functions, contracts, after):
        self.w, self.functions, self.contracts, self.after, self.runs = world, functions, contracts, after, {}

    # ── HYG-4 ──
    def packed(self, q, node, n, f, r):
        free, lines, self.f = [], [], f
        for a in node.get("arguments") or []:
            why = self.length(a)
            if why is None:
                free.append(a)
            elif why:
                lines.append(origin.line(f.path, f.line_of(a["src"]), why))
        text = lambda e: " ".join(f.slice(e["src"]).split())[:60]
        if len(free) > 1:
            return origin.stuck(f.path, f.line_of(free[1]["src"]), f"`{text(free[0])}` and `{text(free[1])}` can both change their length: the reader cannot rule out two inputs that give the same bytes")
        if free:
            lines.append(origin.line(f.path, f.line_of(free[0]["src"]), f"`{text(free[0])}` is the only piece whose length can change"))
        return origin.proved("Two different inputs never give the same bytes: " + ("only one piece can change its length, and the others always have theirs." if free else "every piece always has the same length."), lines) if lines else None

    def length(self, e):
        """Why this piece always has the same length ("" for a plain number or address), or None when it can change."""
        x = bare(e)
        t = tstr(x)
        if ends(t) or t.startswith("int_const"):
            return ""
        s = " ".join(self.f.slice(x.get("src", "0:0:0")).split())[:60]
        if t.startswith("literal_string") or x.get("nodeType") == "Literal":
            return f"`{s}` is written in the code"
        d = self.w.vars.get(x.get("referencedDeclaration")) if x.get("nodeType") in ("Identifier", "MemberAccess") else None
        if d is not None and d.get("constant"):
            return f"`{s}` is a constant"
        if x.get("nodeType") == "MemberAccess" and x.get("memberName") in ("creationCode", "runtimeCode") and tstr(x.get("expression")).startswith("type("):
            return f"`{s}` is the code of a contract of this build: the same bytes at every call"
        if x.get("nodeType") == "FunctionCall" and x.get("kind") == "functionCall":
            ex = bare(x.get("expression"))
            b = bare(ex.get("expression")) if ex.get("nodeType") == "MemberAccess" else {}
            if b.get("name") == "abi" and ex.get("memberName") in ("encode", "encodePacked", "encodeWithSelector"):
                if all(self.length(a) is not None and (ends(tstr(a)) or tstr(a).startswith("int_const") or ex["memberName"] == "encodePacked") for a in x.get("arguments") or []):
                    return f"`{s}` encodes only values of a fixed size"
        return None

    # ── TOK-2 ──
    def outward(self, q, node, n, f, r):
        args = self.moved(node) if q.get("fn") in ("transferFrom", "safeTransferFrom") else None
        if not args or not is_this(args[0]):
            return None
        # a receiver that is told what it got could credit it: then the amount asked is booked after all, in another contract.
        # So the receiver is one address that the caller named, and this function does nothing else with it
        to = unwrapped(args[1])
        i = to.get("referencedDeclaration") if to.get("nodeType") == "Identifier" else None
        d = self.w.vars.get(i)
        alone = n.get("visibility") in ("external", "public") and not any(self.w.sites.get(k) for k in self.w.kin.get(n["id"], [n["id"]]))
        if not alone or d is None or d.get("stateVariable") or tstr(d) != "address":
            return origin.stuck(f.path, q["line"], "the tokens leave this contract, and the reader cannot tell whether the receiver is told an amount it did not get")
        for x, up in uses(n, i):
            while up is not None and up.get("nodeType") == "FunctionCall" and up.get("kind") == "typeConversion":
                x, up = up, self.after.up(n, up)
            its = self.moved(up) if up is not None and up.get("nodeType") == "FunctionCall" else None
            above = self.after.up(n, up) if up is not None else None
            if its and is_this(its[0]) and bare(its[1]) is x or up is not None and up.get("nodeType") == "BinaryOperation" and up.get("operator") in ("==", "!=") \
                    or above is not None and above.get("nodeType") in ("EmitStatement", "RevertStatement"):
                continue
            if up is not None and up.get("nodeType") == "Assignment" and bare(up["leftHandSide"]) is x and up.get("operator") == "=":
                continue                                    # another receiver for the next transfer
            return origin.stuck(f.path, f.line_of(x["src"]), f"`{d.get('name')}`, who receives the tokens, is used here for something else: the reader cannot tell whether it is told an amount it did not get")
        return origin.proved("Not a pull: the tokens leave this contract. What a token keeps of the transfer is missing at the receiver, and no amount is written down as arrived here.",
                             [origin.line(f.path, q["line"], "the transfer's `from` is this contract's own address"),
                              origin.line(f.path, f.line_of(n["src"]), f"`{self.after.name(n['id'])}` uses the receiver for nothing else")])

    def moved(self, node):
        """(from, to, amount or id) of a `transferFrom` or `safeTransferFrom` call, in both ways to write it."""
        x = bare(node)
        ex = bare(x.get("expression"))
        if ex.get("nodeType") != "MemberAccess" or ex.get("memberName") not in ("transferFrom", "safeTransferFrom"):
            return None
        args = list(x.get("arguments") or [])
        if x.get("names"):
            return None
        return args[-3:] if len(args) in (3, 4) and (len(args) == 3 or not tstr(ex.get("expression")).startswith("contract ")) else args[:3] if len(args) == 4 else None

    # ── LIVE-2 ──
    def loop(self, q, node, n, f, r):
        if not q.get("inLoop"):
            return None
        outer = self.outer_loop(n, node)
        args = self.moved(node)
        if outer is None or not args or tstr(bare(node.get("expression"))).split(" returns")[0].count("(") > 1:
            return None
        ln = q["line"]
        fx = self.w.effects(outer)["locals"]
        base = bare(bare(node["expression"]).get("expression"))
        if is_sender(args[0]) and is_this(args[1]):
            # the caller pays every turn: nobody else is held up as long as nobody else can put an item on the list
            lines = [origin.line(f.path, ln, "every turn moves from the caller to this contract")]
            for what, e in (("the contract called", base), ("what each turn moves", args[2])):
                if what == "the contract called" and self.same(e, fx):
                    continue
                x = unwrapped(e)
                named = self.listed(x, n["id"], fx) or (self.from_caller(x, n["id"]) if x.get("nodeType") == "Identifier" else None)
                if not named:
                    return origin.stuck(f.path, ln, f"{what} is not read from a list the caller passes in: one item that cannot move can stop a call that did not choose it")
                lines += [origin.line(*x) for x in named if origin.line(*x) not in lines]
            return origin.proved("Nobody is paid in this loop: every turn takes from the caller what the caller named and gives it to this contract. A turn that is refused undoes the caller's own call and nobody else's.", lines)
        if not is_this(args[0]) or bare(node.get("expression")).get("memberName") != "transferFrom":
            return None                                     # `safeTransferFrom` of an NFT also asks the receiver
        for what, e in (("the contract called", base), ("the receiver", args[1])):
            if not self.same(e, fx):
                return origin.stuck(f.path, ln, f"{what} is not one name that stays the same in every turn: one that refuses stops the turns after it")
        named = self.listed(unwrapped(args[2]), n["id"], fx)
        if not named:
            return origin.stuck(f.path, ln, "what each turn moves is not read from a list the caller passes in: one item that cannot move can stop a call that did not choose it")
        return origin.proved("One payee: every turn calls the same contract and pays the same receiver, and the caller names the list. An item that cannot move undoes that caller's own call, which can be made again without it.",
                             [origin.line(f.path, ln, "the contract called and the receiver are the same in every turn")] + [origin.line(*x) for x in named])

    def same(self, e, fx):
        """Is this one name, which no turn of the loop writes and no other call can change in the middle?"""
        x = unwrapped(e)
        d = self.w.vars.get(x.get("referencedDeclaration")) if x.get("nodeType") == "Identifier" else None
        return d is not None and d["id"] not in fx and not (d.get("stateVariable") and not d.get("constant") and d.get("mutability") not in ("immutable", "constant"))

    def listed(self, x, fid, fx):
        """`list[i]`, of a list the outside caller passes in: the lines that show it, or None."""
        lst = bare(x.get("baseExpression")) if x.get("nodeType") == "IndexAccess" else {}
        return self.from_caller(lst, fid) if lst.get("nodeType") == "Identifier" and lst.get("referencedDeclaration") not in fx else None

    def outer_loop(self, n, node):
        """The outermost loop around a node, or None."""
        def go(x, loop):
            if x is node:
                return loop or False
            for v in (x.values() if isinstance(x, dict) else x):
                if isinstance(v, (dict, list)):
                    here = loop or (x if isinstance(x, dict) and x.get("nodeType") in ("ForStatement", "WhileStatement", "DoWhileStatement") else None)
                    got = go(v, here)
                    if got is not None:
                        return got
            return None
        got = go(n, None)
        return got or None

    def from_caller(self, e, fid, seen=()):
        """The lines that show that an expression is an argument the outside caller passes, or None."""
        x = unwrapped(e)
        n, f = self.w.fns[fid], self.w.file_of[fid]
        ps = (n.get("parameters") or {}).get("parameters") or []
        i = next((k for k, p in enumerate(ps) if p["id"] == x.get("referencedDeclaration")), None) if x.get("nodeType") == "Identifier" else None
        if i is None or fid in seen or len(seen) > 6 or ps[i]["id"] in self.w.effects(n.get("body") or {})["locals"]:
            return None
        if n.get("visibility") in ("external", "public"):
            return [(f.path, f.line_of(ps[i]["src"]), f"`{ps[i].get('name')}` is an argument of `{self.after.name(fid)}`, which the caller fills")]
        kin = self.w.kin.get(fid, [fid])
        sites = [s for k in kin for s in self.w.sites.get(k, [])]
        if not sites or any(k in self.w.as_value for k in kin):
            return None
        out = []
        for caller, call in sites:
            args = self.w.args(call)
            got = self.from_caller(args[i], caller, seen + (fid,)) if caller is not None and i < len(args) else None
            if not got:
                return None
            out += [x for x in got if x not in out]
        return out

    # ── LIVE-3 ──
    def coin(self, q, node, n, f, r):
        x = bare(node)
        if q.get("inLoop"):
            return origin.stuck(f.path, q["line"], "the coin that came with a call can be sent once, and this line runs in a loop")
        opts = bare(x.get("expression"))
        if opts.get("nodeType") != "FunctionCallOptions" or "value" not in (opts.get("names") or []):
            return None
        amount = opts["options"][opts["names"].index("value")]
        ex = bare(opts.get("expression"))
        to = unwrapped(ex.get("expression")) if ex.get("nodeType") == "MemberAccess" else {}
        d = self.w.vars.get(to.get("referencedDeclaration")) if to.get("nodeType") in ("Identifier", "MemberAccess") else None
        if d is None or not (d.get("constant") or d.get("mutability") in ("immutable", "constant")):
            return None
        got = self.brought(amount, n["id"])
        if not got:
            return origin.stuck(f.path, f.line_of(amount["src"]), f"the receiver is fixed, and the reader cannot show that `{' '.join(f.slice(amount['src']).split())[:50]}` is the coin this call brought")
        if not self.lone(n["id"]):
            return origin.stuck(f.path, q["line"], "the coin that came with a call can be sent once: the reader cannot show that no other line, turn or call of the same transaction sends it again")
        if any(y.get("nodeType") == "TryStatement" and bare(y.get("externalCall")) is x for y in walk(n)):
            return origin.stuck(f.path, q["line"], "a refusal is caught here, and then the coin stays in this contract")
        # a refusal undoes the call by itself on a function of another contract; on a bare `call` only when the code tests the flag
        flag = []
        if ex.get("memberName") == "call" and tstr(ex.get("expression")).startswith("address"):
            low = self.after.low(q, node, n, f, r)
            if not (low and low["decided"]):
                return origin.stuck(f.path, q["line"], "the reader cannot show that a refusal reverts: the flag of this call may go unread, and then the coin stays here")
            flag = [x for x in low["lines"]]
        g = self.w.file_of[d["id"]]
        return origin.proved("Only the caller's own call can fail: the receiver is an address fixed when the contract was created, and the amount is the coin this call brought. When the receiver refuses, the call reverts and the coin stays with the caller.",
                             [origin.line(g.path, g.line_of(d["src"]), f"`{d.get('name')}` is {'a constant' if d.get('constant') else 'immutable: it is set once, when the contract is created'}")] + [origin.line(*y) for y in got] + flag)

    def lone(self, fid):
        """Is this the one line of every entry point that reaches it to send the coin on, and does it run once in a call?"""
        r = self.functions[fid]
        if any(q["k"] == "delegatecall" or q["k"] == "lowcall" and "delegatecall" in q.get("op", "") for k in self.here(r["contract"]) for q in (self.functions.get(k) or {}).get("facts", ())):
            return False                                    # several calls in one, each with the same `msg.value`
        some = False
        for e, x in self.functions.items():
            if self.w.fns.get(e, {}).get("visibility") not in ("external", "public") or x["contractKind"] in ("library", "interface") or fid not in self.after.reaches(e):
                continue
            them, at, some = self.after.reaches(e), fid, True
            if sum(1 for k in them for q in (self.functions.get(k) or {}).get("facts", ()) if q["k"] in ("valuecall", "stipend")) != 1:
                return False
            while at != e:
                sites = [s for k in self.w.kin.get(at, [at]) for s in self.w.sites.get(k, []) if s[0] in them]
                if len(sites) != 1 or self.outer_loop(self.w.fns[sites[0][0]], sites[0][1]):
                    return False
                at = sites[0][0]
        return some

    def brought(self, e, fid, seen=()):
        """The lines that show that an amount is `msg.value`, or zero, or None."""
        x = unwrapped(e)
        n, f = self.w.fns[fid], self.w.file_of[fid]
        ln = f.line_of(x["src"]) if x.get("src") else 0
        b = bare(x.get("expression")) if x.get("nodeType") == "MemberAccess" else {}
        if x.get("memberName") == "value" and b.get("name") == "msg" and (b.get("referencedDeclaration") or 0) < 0:
            return [(f.path, ln, "`msg.value`: the coin that came with this call")]
        if tstr(x) == "int_const 0":
            return [(f.path, ln, "zero")]
        if x.get("nodeType") == "Conditional":
            a, c = self.brought(x["trueExpression"], fid, seen), self.brought(x["falseExpression"], fid, seen)
            return a + [y for y in c if y not in a] if a and c else None
        if x.get("nodeType") != "Identifier" or len(seen) > 8:
            return None
        i = x.get("referencedDeclaration")
        if i in seen:
            return None
        ps = (n.get("parameters") or {}).get("parameters") or []
        k = next((j for j, p in enumerate(ps) if p["id"] == i), None)
        if k is None:
            v = only_value(n, i)
            return self.brought(v, fid, seen + (i,)) if v is not None else None
        if i in self.w.effects(n.get("body") or {})["locals"] or n.get("visibility") in ("external", "public"):
            return None
        kin = self.w.kin.get(fid, [fid])
        sites = [s for z in kin for s in self.w.sites.get(z, [])]
        if not sites or any(z in self.w.as_value for z in kin):
            return None
        out = [(f.path, f.line_of(ps[k]["src"]), f"`{ps[k].get('name')}` is given the coin of the call by every call of `{self.after.name(fid)}`")]
        for caller, call in sites:
            args = self.w.args(call)
            got = self.brought(args[k], caller, seen + (i,)) if caller is not None and k < len(args) else None
            if not got:
                return None
            out += [y for y in got if y not in out]
        return out

    # ── MATH-2 ──
    def grid(self, q, node, n, f, r):
        x = bare(node)
        if x.get("operator") != "*":
            return None
        l, r_ = bare(x["leftExpression"]), bare(x["rightExpression"])
        for d, u in ((l, r_), (r_, l)):
            if d.get("nodeType") == "BinaryOperation" and d.get("operator") == "/" and d.get("function") is None:
                a, b = self.w.key(d["rightExpression"]), self.w.key(u)
                if a and b and a[0] == b[0]:
                    s = " ".join(f.slice(u["src"]).split())[:40]
                    return origin.proved(f"Divides and multiplies by the same number on purpose: the result is the largest multiple of `{s}` that is not past the value, and what is lost is always less than one `{s}`.",
                                         [origin.line(f.path, q["line"], f"`{' '.join(f.slice(x['src']).split())[:80]}`: divided and multiplied by `{s}`")])
        return None

    # ── ACC-1 ──
    def once(self, fid):
        """An open `initialize`: is every copy the project makes set up in the function that creates it, and only once?"""
        w, r = self.w, self.functions[fid]
        n, f = w.fns.get(fid), w.file_of.get(fid)
        if n is None or not n.get("body"):
            return None
        here = f.line_of(n["src"])
        # once: a stored value that is above zero at every way out, and with which every way reverts
        guard = None
        for i in dict.fromkeys(x.get("decl") for x in r["writes"]):
            d = w.vars.get(i) or {}
            if not d.get("stateVariable") or not ends(tstr(d)):
                continue
            ws = ways.Ways(w, mark=f"s{i}")
            o, back = ws.walk(fid, m=0), ws.walk(fid, m=ways.SOME)
            set_ = o.end is not None and not o.lost and not o.leaves and (o.end.get("M") == ways.SOME or isinstance(o.end.get("M"), int) and o.end["M"] != 0)
            if set_ and back.end is None and not back.leaves and not back.lost:
                others = [k for k, v in self.functions.items() if k != fid and any(x.get("decl") == i or x.get("decl") is None and k in self.here(r["contract"]) for x in v["writes"])]
                if not others:
                    guard = (d, back)
                    break
        if guard is None:
            return origin.stuck(f.path, here, "the reader found no stored value that this function sets and that refuses a second call")
        # every call of it in the project
        kin = set(w.kin.get(fid, [fid]))
        ps = [tstr(p) for p in (n.get("parameters") or {}).get("parameters") or []]
        same = [k for k, m in w.fns.items() if k in kin or m.get("nodeType") == "FunctionDefinition" and m.get("name") == n.get("name") and not m.get("body")
                and [tstr(p) for p in (m.get("parameters") or {}).get("parameters") or []] == ps]
        sites = [s for k in same for s in w.sites.get(k, [])]
        if not sites:
            return origin.stuck(f.path, here, "no function of the project calls it: who sets the contract up, and when, is not in the code")
        lines = [origin.line(f.path, f.line_of(guard[0]["src"]) if w.file_of[guard[0]["id"]].path == f.path else here, f"`{guard[0].get('name')}` is written by this function only, and is above zero at every way out")]
        lines += [origin.line(p, ln, "a second call: " + t) for p, ln, t in guard[1].why[:2]]
        for caller, call in sites:
            got = self.born(caller, call)
            if isinstance(got, tuple):
                return origin.stuck(*got)
            lines += got
        for x in (self.functions[k] for k in sorted(self.here(r["contract"])) if k in self.functions):
            for q in x["facts"]:
                if q["k"] in ("selfdestruct", "delegatecall") or q["k"] == "lowcall" and "delegatecall" in q.get("op", ""):
                    return origin.stuck(x["file"], q["line"], "a copy that a stranger sets up can run other code in its own place here, and the copy the others are made from is one")
        return origin.proved("Nobody can come between: every copy the project makes is set up in the function that creates it, once, and recorded there. A copy a stranger sets up is not one the project recorded.", lines)

    def here(self, c):
        """Every function that can run on the storage of this contract, of one it inherits or of one that inherits it."""
        if c not in self.runs:
            line = lambda x: [x] + ((self.contracts.get(x) or {}).get("linearNames") or [])
            them = {b for x in self.contracts if c in line(x) for b in line(x)} | set(line(c))
            self.runs[c] = {i for k, v in self.functions.items() if v["contract"] in them for i in {k} | set(self.after.reaches(k))}
        return self.runs[c]

    def born(self, caller, call):
        """The lines that show that the contract called was created just before, in the same function; else what is open."""
        w = self.w
        if caller is None:
            return ("", 0, "the call that sets it up is not in a function")
        n, f = w.fns[caller], w.file_of[caller]
        ln = f.line_of(call["src"])
        ex = bare(call.get("expression"))
        who = unwrapped(ex.get("expression")) if ex.get("nodeType") == "MemberAccess" else {}
        i = who.get("referencedDeclaration") if who.get("nodeType") == "Identifier" else None
        d = w.vars.get(i)
        if d is None or d.get("stateVariable"):
            return f.path, ln, "the contract that is set up here was not created in this function: somebody else can set it up first"
        body = (n.get("body") or {}).get("statements") or []
        made = at = None
        for k, s in enumerate(body):
            top = s.get("nodeType") in ("ExpressionStatement", "VariableDeclarationStatement")
            for y in walk(s):
                if y.get("nodeType") == "Assignment" and unwrapped(y.get("leftHandSide")).get("referencedDeclaration") == i and made is None and top:
                    made, value = k, bare(y["rightHandSide"])
                elif y.get("nodeType") == "Assignment" and unwrapped(y.get("leftHandSide")).get("referencedDeclaration") == i:
                    return f.path, f.line_of(y["src"]), f"`{d.get('name')}` takes another value here"
                elif y.get("nodeType") == "VariableDeclarationStatement" and len(y.get("declarations") or []) == 1 and (y["declarations"][0] or {}).get("id") == i and y.get("initialValue"):
                    made, value = k, bare(y["initialValue"])
                elif y is call:
                    at = k
        if made is None or at is None or at < made or not self.creates(value):
            return f.path, ln, "the reader cannot show that the contract that is set up here was created just before, in this function"
        between = [y for s in body[made + 1:at + 1] for y in walk(s) if y.get("nodeType") == "FunctionCall" and y.get("kind") == "functionCall" and y is not call]
        for y in between:
            t = tstr(bare(y.get("expression"))).split(" returns")[0]
            fid = bare(y.get("expression")).get("referencedDeclaration")
            o = self.after.free.walk(fid) if fid in w.fns and w.fns[fid].get("body") else None
            if " external" in t and " view" not in t and " pure" not in t or o and (o.calls or o.lost) or t.startswith("function (bytes"):
                return f.path, f.line_of(y["src"]), "other code runs between the creation and the set-up: it can set the contract up first"
        kept = next((y for s in body[made:] for y in walk(s) if y.get("nodeType") == "Assignment" and unwrapped(y.get("rightHandSide")).get("referencedDeclaration") == i
                     and self.is_stored(y.get("leftHandSide"))), None)
        if kept is None:
            return f.path, ln, "the copy is not recorded in the function that creates it: which copy the project trusts is not in the code read here"
        return [origin.line(f.path, f.line_of(value["src"]), f"`{self.after.name(caller)}` creates the copy here"),
                origin.line(f.path, ln, "and sets it up here, before any other code runs"),
                origin.line(f.path, f.line_of(kept["src"]), "and records it here, in the same call")]

    def is_stored(self, e):
        e = bare(e)
        while e.get("nodeType") in ("IndexAccess", "MemberAccess"):
            e = bare(e.get("baseExpression") or e.get("expression"))
        d = self.w.vars.get(e.get("referencedDeclaration")) if e.get("nodeType") == "Identifier" else None
        return d is not None and bool(d.get("stateVariable") or d.get("storageLocation") == "storage")

    def creates(self, v):
        """`new C(…)`, or a function whose assembly creates a contract and calls nobody."""
        v = unwrapped(v)
        if v.get("nodeType") != "FunctionCall":
            return False
        ex = bare(v.get("expression"))
        if ex.get("nodeType") == "FunctionCallOptions":
            ex = bare(ex.get("expression"))
        if ex.get("nodeType") == "NewExpression":
            return tstr(v).startswith("contract ")
        fid = ex.get("referencedDeclaration")
        if fid not in self.w.fns or not self.w.fns[fid].get("body") or " external" in tstr(ex).split(" returns")[0]:
            return False
        o = self.after.free.walk(fid)
        return bool(o.calls) and not o.lost and all(c[4] == "new" for c in o.calls) and tstr(v) == "address"
