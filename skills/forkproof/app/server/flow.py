"""Who the caller is, as a value.

`msg.sender` is the caller where it is written. A contract also carries the caller on: a helper hands it back
(`_msgSender()`, a getter of "the actor"), a local variable holds it, it is kept in transient storage for the length of
the call and read back, or it is sent to another contract and handed back in that contract's callback. A comparison of
that value that ends in a revert is a guard, exactly as a comparison of `msg.sender` is.

This module reads, once for the whole project, which functions hand the caller back and which variables hold it. The
indexer then asks `is_caller(expression)`. A parameter is another matter: whether it is the caller depends on who calls
the function, so the indexer follows it call by call (the `pass` of a call, the fact `cmpArg`).

What is NOT the caller: a stored address that was written from `msg.sender` (an owner set in a constructor is a role,
not whoever calls now), an argument an entry point's caller chose, and a value that is the caller on one path only
(`who == address(0) ? msg.sender : who`): a guard must hold on every path, so "sometimes the caller" is not the caller.
"""
ADDRESS = ("address", "address payable")
NAMED = ("_msgSender", "msgSender")          # the caller's getter of the common libraries, whose bodies are not read


def _type(node):
    return (node.get("typeDescriptions") or {}).get("typeString", "") if isinstance(node, dict) else ""


def _unwrap(e):
    while isinstance(e, dict) and e.get("nodeType") == "TupleExpression" and len(e.get("components") or []) == 1 \
            and not e.get("isInlineArray") and e["components"][0]:
        e = e["components"][0]
    return e if isinstance(e, dict) else {}


def _holds(node, kinds):
    if isinstance(node, dict):
        return node.get("nodeType") in kinds or any(_holds(v, kinds) for k, v in node.items() if isinstance(v, (dict, list)) and k != "documentation")
    return isinstance(node, list) and any(_holds(v, kinds) for v in node)


def _yul_ends_refusing(block):
    """An assembly block that ends every path in a refusal: its last statement is `revert(…)` or `invalid()`, and nothing
    in it returns, stops, leaves or destroys (so a path that reaches the end has refused)."""
    ast = (block or {}).get("AST") or {}
    ss = ast.get("statements") or []
    last = ss[-1] if ss else {}
    call = last.get("expression") if last.get("nodeType") == "YulExpressionStatement" else {}
    if (call or {}).get("nodeType") != "YulFunctionCall" or ((call.get("functionName") or {}).get("name")) not in ("revert", "invalid"):
        return False

    def leaves(x):
        if isinstance(x, dict):
            if x.get("nodeType") == "YulLeave":
                return True
            if x.get("nodeType") == "YulFunctionCall" and (x.get("functionName") or {}).get("name") in ("return", "stop", "selfdestruct"):
                return True
            return any(leaves(v) for v in x.values() if isinstance(v, (dict, list)))
        return isinstance(x, list) and any(leaves(v) for v in x)
    return not leaves(ast)


def never_returns(nodes, did, memo, depth=0):
    """Does every call of this function end in a refusal? `nodes` holds each function's declaration by its id, `memo` what
    was proved so far. Proved from the body alone: the function has no modifier and cannot be replaced by an override, its
    body holds no `return`, and its last statement refuses: a `revert`, an assembly block that ends in `revert(…)` with
    nothing in it that returns, or a call of another such function. So `if (bad) Fail.with(X.selector);` is the refusal
    `if (bad) revert X();`, whatever the helper is called. A function this cannot prove it of is read as one that returns."""
    if did in memo:
        return memo[did]
    memo[did] = False                               # a function that reaches itself proves nothing
    node = nodes.get(did) or {}
    ss = (node.get("body") or {}).get("statements") or []
    memo[did] = bool(ss) and node.get("nodeType") == "FunctionDefinition" and not node.get("modifiers") and not node.get("virtual") \
        and not _holds(node.get("body"), ("Return",)) and depth < 4 and ends_refusing(nodes, ss[-1], memo, depth)
    return memo[did]


def ends_refusing(nodes, st, memo, depth=0):
    """Is this statement, reached, always a refusal?"""
    k = st.get("nodeType") if isinstance(st, dict) else None
    if k == "RevertStatement":
        return True
    if k in ("Block", "UncheckedBlock"):
        ss = st.get("statements") or []
        return bool(ss) and ends_refusing(nodes, ss[-1], memo, depth)
    if k == "InlineAssembly":
        return _yul_ends_refusing(st)
    if k == "ExpressionStatement":
        e = _unwrap(st.get("expression"))
        if e.get("nodeType") == "FunctionCall":
            x = _unwrap(e.get("expression") or {})
            if x.get("nodeType") == "Identifier" and x.get("name") == "revert" and x.get("referencedDeclaration", -1) < 0:
                return True
            if e.get("kind") == "functionCall" and x.get("referencedDeclaration") is not None:
                return never_returns(nodes, x["referencedDeclaration"], memo, depth + 1)
    return False


def bare(e):
    """An expression without its parentheses and its conversions (`address(x)`, `payable(x)`, `uint160(x)`)."""
    for _ in range(8):
        e = _unwrap(e)
        if e.get("nodeType") == "FunctionCall" and e.get("kind") == "typeConversion" and e.get("arguments"):
            e = e["arguments"][0]
        else:
            break
    return e


def is_msg_sender(e):
    e = _unwrap(e)
    b = e.get("expression") or {}
    return e.get("nodeType") == "MemberAccess" and e.get("memberName") == "sender" and b.get("nodeType") == "Identifier" and b.get("name") == "msg"


def contract_type(e):
    """The name of the contract or interface an expression is an instance of (`host`, `address(host)`), or ""."""
    for x in (_unwrap(e), bare(e)):
        t = _type(x)
        if t.startswith("contract "):
            return t[len("contract "):].split(" ")[0]
    return ""


class Flow:
    def __init__(self, variables):
        self.variables = variables
        self.fns, self.vars, self.slots = set(), set(), set()
        self.given = {}         # variable -> the expressions it was given (a declaration's value, an assignment)
        self.args = {}          # parameter -> the expressions passed for it, at every call the compiler shows
        self._returns = {}      # function -> (its named return variable, the expressions it returns)
        self._plain = {}        # function with one answer of any type -> the expressions it returns
        self._loads = {}        # variable -> the transient slots it is loaded from, in assembly
        self._stores = []       # (transient slot, the variable stored there | "caller")
        self._decodes = []      # (function, the variables an `abi.decode` of a bytes value fills, in order)
        self._relays = []       # (the type of the contract called, the values of an `abi.encode` passed to it)
        self._hosts = {}        # function -> the contract types it compares `msg.sender` with
        self._callers = {}      # function -> the functions and modifiers whose bodies call it
        self._mods = {}         # function -> its modifiers
        self._params = {}       # function -> its parameters, in order
        self._calls = []        # (callee, the arguments, the value the call is bound to or None, the function that asks `super` or None)
        self._over = {}         # function or modifier -> what overrides it
        self._is_param = set()
        self.door_params = set()   # the parameters of the functions that can be called from outside

    # ── reading one function ──
    def slot(self, decl, depth=0):
        """A name for the slot a variable stands for: the constant behind it, when the code shows one."""
        v = self.variables.get(decl) or {}
        if v.get("const") or depth > 4:
            return ("c", decl)
        for e in self.given.get(decl, [])[:1]:
            e = bare(e)
            if e.get("nodeType") == "Identifier" and e.get("referencedDeclaration") is not None:
                return self.slot(e["referencedDeclaration"], depth + 1)
            if e.get("nodeType") == "Literal":
                return ("l", e.get("value") or e.get("hexValue") or "")
        return ("v", decl)

    def declare(self, node, own=True):
        """A function or a modifier, declared: its parameters are known before any call of it is read. `own`: it is the project's."""
        self._params[node["id"]] = [p.get("id") for p in (node.get("parameters") or {}).get("parameters", [])]
        for b in (node.get("baseFunctions") or node.get("baseModifiers") or []) if own else []:
            self._over.setdefault(b, []).append(node["id"])
        self._is_param.update(i for i in self._params[node["id"]] if i is not None)
        if node.get("visibility") in ("external", "public"):
            self.door_params.update(i for i in self._params[node["id"]] if i is not None)

    def read(self, node):
        """One function or modifier of the project's own code."""
        fid = node["id"]
        self._mods[fid] = [m.get("modifierName", {}).get("referencedDeclaration") for m in node.get("modifiers", [])]
        self._calls += [(m["modifierName"].get("referencedDeclaration"), m.get("arguments") or [], None, None) for m in node.get("modifiers") or [] if m.get("modifierName")]
        outs = (node.get("returnParameters") or {}).get("parameters") or []
        one = outs[0] if len(outs) == 1 and _type(outs[0]) in ADDRESS else None
        returned, plain = [], []
        stack = [node.get("body") or {}]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack.extend(x)
                continue
            if not isinstance(x, dict):
                continue
            nt = x.get("nodeType")
            if nt == "VariableDeclarationStatement" and x.get("initialValue"):
                ids = [(d or {}).get("id") for d in x.get("declarations") or []]
                self._bind(fid, ids, x["initialValue"])
            elif nt == "Assignment" and x.get("operator") == "=":
                lhs = _unwrap(x.get("leftHandSide") or {})
                if lhs.get("nodeType") == "TupleExpression":
                    ids = [(_unwrap(c).get("referencedDeclaration") if c and _unwrap(c).get("nodeType") == "Identifier" else None)
                           for c in lhs.get("components") or []]
                elif lhs.get("nodeType") == "Identifier":
                    ids = [lhs.get("referencedDeclaration")]
                else:
                    ids = []
                if ids:
                    self._bind(fid, ids, x.get("rightHandSide") or {})
            elif nt == "Return" and x.get("expression"):
                if one is not None:
                    returned.append(x["expression"])
                if len(outs) == 1:
                    plain.append(x["expression"])
            elif nt == "FunctionCall" and x.get("kind") == "functionCall":
                e = x.get("expression") or {}
                if e.get("nodeType") == "FunctionCallOptions":
                    e = e.get("expression") or {}
                callee = e.get("referencedDeclaration")
                if callee is not None:
                    self._callers.setdefault(callee, set()).add(fid)
                    if not x.get("names"):
                        bound = None
                        # `hook.afterSwap(key)`: a function of a library attached to the contract type is given `hook` first. A real
                        # call of that contract passes as many values as it has parameters, and takes nothing from here
                        if e.get("nodeType") == "MemberAccess" and not _type(e.get("expression")).startswith("type(") \
                                and (e.get("expression") or {}).get("name") not in ("this", "super"):
                            bound = e.get("expression")
                        up = e.get("nodeType") == "MemberAccess" and (e.get("expression") or {}).get("name") == "super"
                        self._calls.append((callee, x.get("arguments") or [], bound, fid if up else None))
                called = contract_type(e.get("expression")) if e.get("nodeType") == "MemberAccess" else ""
                if called:
                    for a in x.get("arguments") or []:
                        a = _unwrap(a)
                        ax = a.get("expression") or {}
                        if a.get("nodeType") == "FunctionCall" and ax.get("memberName") == "encode" and (ax.get("expression") or {}).get("name") == "abi":
                            self._relays.append((called, a.get("arguments") or []))
            elif nt == "BinaryOperation" and x.get("operator") in ("==", "!="):
                l, r = x.get("leftExpression") or {}, x.get("rightExpression") or {}
                for a, b in ((l, r), (r, l)):
                    if is_msg_sender(a) and contract_type(b):
                        self._hosts.setdefault(fid, set()).add(contract_type(b))
            elif nt == "InlineAssembly":
                self._assembly(x)
                continue
            stack.extend(v for k, v in x.items() if k != "documentation" and isinstance(v, (dict, list)))
        if one is not None:
            self._returns[fid] = (one.get("id") if one.get("name") else None, returned)
        if len(outs) == 1 and not outs[0].get("name") and plain:
            self._plain[fid] = plain

    def _bind(self, fid, ids, value):
        value = _unwrap(value)
        if len(ids) == 1:
            if ids[0] is not None:
                self.given.setdefault(ids[0], []).append(value)
            return
        vx = value.get("expression") or {}
        if value.get("nodeType") == "FunctionCall" and vx.get("memberName") == "decode" and (vx.get("expression") or {}).get("name") == "abi":
            self._decodes.append((fid, ids))
        elif value.get("nodeType") == "TupleExpression" and len(value.get("components") or []) == len(ids):
            for i, c in zip(ids, value["components"]):
                if i is not None and c:
                    self.given.setdefault(i, []).append(c)

    def _assembly(self, node):
        ext = {r.get("src"): r.get("declaration") for r in node.get("externalReferences") or []}

        def decl(y):
            return ext.get(y.get("src")) if isinstance(y, dict) and y.get("nodeType") == "YulIdentifier" else None

        def has_caller(y):
            stack = [y]
            while stack:
                z = stack.pop()
                if isinstance(z, dict):
                    if z.get("nodeType") == "YulFunctionCall" and (z.get("functionName") or {}).get("name") == "caller":
                        return True
                    stack.extend(v for v in z.values() if isinstance(v, (dict, list)))
                elif isinstance(z, list):
                    stack.extend(z)
            return False

        def key(y):
            if isinstance(y, dict) and y.get("nodeType") == "YulLiteral":
                return ("l", y.get("value") or y.get("hexValue") or "")
            d = decl(y)
            return ("d", d) if d is not None else None

        stack = [node.get("AST") or {}]
        while stack:
            y = stack.pop()
            if isinstance(y, list):
                stack.extend(y)
                continue
            if not isinstance(y, dict):
                continue
            nt = y.get("nodeType")
            if nt == "YulFunctionCall" and (y.get("functionName") or {}).get("name") == "tstore" and len(y.get("arguments") or []) == 2:
                k, v = key(y["arguments"][0]), y["arguments"][1]
                if k is not None:
                    zero = isinstance(v, dict) and v.get("nodeType") == "YulLiteral" and str(v.get("value")).strip("0x") == ""
                    self._stores.append((k, "caller" if has_caller(v) else "zero" if zero else decl(v)))
            elif nt == "YulAssignment":
                v = y.get("value") or {}
                into = [decl(n) for n in y.get("variableNames") or []]
                if v.get("nodeType") == "YulFunctionCall" and (v.get("functionName") or {}).get("name") == "tload" and v.get("arguments"):
                    k = key(v["arguments"][0])
                    for d in into:
                        if d is not None and k is not None:
                            self._loads.setdefault(d, []).append(k)
                elif has_caller(v) and v.get("nodeType") == "YulFunctionCall" and (v.get("functionName") or {}).get("name") == "caller":
                    for d in into:
                        if d is not None:
                            self.given.setdefault(d, []).append({"nodeType": "MemberAccess", "memberName": "sender",
                                                                 "expression": {"nodeType": "Identifier", "name": "msg"}})
            stack.extend(v for v in y.values() if isinstance(v, (dict, list)))

    # ── the answer ──
    def is_caller(self, e):
        e = bare(e)
        nt = e.get("nodeType")
        if is_msg_sender(e):
            return True
        if nt == "FunctionCall" and e.get("kind") == "functionCall":
            x = e.get("expression") or {}
            return x.get("referencedDeclaration") in self.fns or (x.get("name") or x.get("memberName")) in NAMED
        if nt == "Identifier":
            return e.get("referencedDeclaration") in self.vars
        if nt == "Conditional":
            return self.is_caller(e.get("trueExpression")) and self.is_caller(e.get("falseExpression"))
        return False

    def returned(self, callee):
        """The values a function that hands back one address returns: its `return` expressions, and what its named
        return variable is given."""
        named, values = self._returns.get(callee, (None, []))
        return list(values) + (self.given.get(named, []) if named is not None else [])

    def handed(self, callee):
        """The expressions a function with one unnamed answer returns, whatever the answer's type."""
        return list(self._plain.get(callee, []))

    @staticmethod
    def _nobody(e):
        e = bare(e)
        return e.get("nodeType") == "Literal" and str(e.get("value")).strip("0x") == ""

    def _holds(self, vid):
        """May this variable hold the caller? A local variable, or a transient one. A stored address is a role, and a
        parameter is whatever each caller of the function passes (followed call by call, not here)."""
        v = self.variables.get(vid)
        return bool(v) and vid not in self._is_param and (not v["state"] or v["loc"] == "transient") and v["type"] in ADDRESS

    def instead(self, fid):
        """The function itself and everything that overrides it."""
        got, todo = set(), [fid]
        while todo:
            x = todo.pop()
            if x not in got:
                got.add(x)
                todo += self._over.get(x, [])
        return got

    def _key(self, k):
        return self.slot(k[1]) if k[0] == "d" else k

    def solve(self):
        """Close the sets: every round finds what the round before made visible."""
        for callee, args, bound, up in self._calls:
            # the call may run any function that overrides the one it names; `super.f()` never runs the function that says it, nor
            # one that overrides that function
            for f in self.instead(callee) - (self.instead(up) if up is not None else set()):
                params = self._params.get(f)
                if not params or f != callee and self.door_params.intersection(params):
                    continue                        # a function people call is given what they choose, whatever one contract of the app hands it
                given = ([bound] if bound is not None and len(params) == len(args) + 1 else []) + list(args)
                if len(given) == len(params):
                    for p, a in zip(params, given):
                        if p is not None:
                            self.args.setdefault(p, []).append(a)
        for _ in range(10):
            before = (len(self.fns), len(self.vars), len(self.slots))
            for vid, values in self.given.items():
                # every value the variable is given is the caller (or nobody: it is cleared), and one of them is the caller
                if vid not in self.vars and self._holds(vid) and any(self.is_caller(v) for v in values) \
                        and all(self.is_caller(v) or self._nobody(v) for v in values):
                    self.vars.add(vid)
            by_slot = {}
            for k, what in self._stores:
                by_slot.setdefault(self._key(k), []).append(what)
            for k, whats in by_slot.items():
                if any(w == "caller" or w in self.vars for w in whats) and all(w in ("caller", "zero") or w in self.vars for w in whats):
                    self.slots.add(k)
            for vid, keys in self._loads.items():
                if vid not in self.vars and any(self._key(k) in self.slots for k in keys):
                    self.vars.add(vid)
            for fid, (named, values) in self._returns.items():
                if fid not in self.fns and (named in self.vars or any(self.is_caller(v) for v in values)):
                    self.fns.add(fid)
            for called, values in self._relays:
                at = [i for i, v in enumerate(values) if self.is_caller(v)]
                for fid, ids in self._decodes if at else ():
                    near = {fid} | self._callers.get(fid, set())
                    near |= {m for f in list(near) for m in self._mods.get(f, []) if m is not None}
                    if len(ids) == len(values) and any(called in self._hosts.get(f, ()) for f in near):
                        self.vars.update(ids[i] for i in at if ids[i] is not None)
            if before == (len(self.fns), len(self.vars), len(self.slots)):
                break
        return self
