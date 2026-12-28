"""Can a person get out with no website: for every way out, the call written in full, and where each argument is read.

A way out is a function that pays the person who calls it, or somebody that person names. For each one the module prints
the `cast send` line that calls it and says, argument by argument, where the value comes from:

    own        the caller's own address: the code compares the argument with whoever calls
    receiver   an address the caller chooses: the contract pays it
    view       a value a public function returns, with the `cast call` line that asks for it
    event      a value an event carries where the entry was made, with the `cast logs` line that finds it
    amount     an amount the caller chooses, with the public function that shows the most it can be, when there is one
    choice     a yes or no, or one name of a list; the values are written out
    time       a time the caller chooses
    empty      bytes the code only uses when there are any, or an argument it never uses

An argument none of these places is NOT decided, and then the way out is not called open: a signature, a proof checked
against a stored hash, bytes handed to another contract, an id that no event and no public function tells. The answer is
yes only when every way out has every argument placed.

What it cannot see: whether a node keeps the old logs, whether a person can read them, and what a token itself refuses.
"""
import re

import origin
import sides

SIGNED = re.compile(r"^(permit|permit2|receiveWithAuthorization|transferWithAuthorization|isValidSignature\w*)$", re.I)
PAYEE = re.compile(r"^_?(to|recipient|receiver|dst|dest|destination|beneficiary|payee)_?$", re.I)
AMOUNT = re.compile(r"^_?(amount|assets|shares|wad|value|liquidity|qty|quantity)", re.I)
LEAVES = re.compile(r"^(withdraw|redeem|claim|unstake|take|transfer|unwrap|burn|exit|release|remove|collect)", re.I)
TOKENS = {"transfer", "transferFrom", "approve", "balanceOf", "allowance", "ownerOf", "isApprovedForAll", "supportsInterface", "mint", "burn"}
MOST_ITEMS = 40


# ── while the index is built ──
def read(s):
    """{"ways": [one row for each function somebody can call that pays the caller or somebody the caller names]}."""
    out = []
    for cid, fid in s.doors:
        kind = s.fn[fid].get("kind")
        if kind in ("constructor", "receive", "fallback"):
            continue
        pays, pulls = s.moves(fid)
        params = {p["id"] for p in s.params(fid)}
        names = lambda n: any(s.N[x][0] == "caller" or s.N[x][0] == "p" and s.N[x][1] in params for x in s.alternatives(n))
        to = [t for t in pays if names(t[5])]
        away = [t for t in s.acts(fid) if t[0] == "ext" and not t[6] and LEAVES.match(t[4] or "") and any(names(x) and _payee(s, t, i) for i, x in enumerate(t[8]))]
        out.append(_way(s, cid, fid, to, away, pays, pulls))
    return {"ways": out}


def _payee(s, t, i):
    """Is the argument `i` of a call of another contract the one it calls a receiver?"""
    ps = s.params(t[5]) if t[5] in s.fn else []
    return i < len(ps) and bool(PAYEE.match(ps[i].get("name") or ""))


def _way(s, cid, fid, to, away, pays, pulls):
    file, line, text = s.spot(fid)
    acts = s.acts(fid)
    sig = s.signature(fid)
    back = [t for t in pulls if t[3] and s.is_caller(t[5])]
    loan = [t for t in to if s.is_caller(t[5]) and any(b[4] == t[4] and b[7] == t[6] for b in back)]
    hook = next((t for t in acts if t[0] == "ext" and t[3] and not t[6] and s.is_caller(t[7]) and not t[9] and t[4] not in ("transfer", "call")), None)
    coin = s.mk("env", "msg.value")
    way = {"fn": fid, "contract": s.contract[cid]["name"], "name": s.nm(fid), "short": s.short(cid, fid), "sig": sig, "file": file, "line": line, "text": text,
           "pays": bool(to or away), "takes": any(s.is_caller(t[5]) for t in pulls), "at": _spots(s, to or away), "role": _role(s, fid), "loan": bool(loan) and len(loan) == len(to), "hook": bool(hook),
           "coin": s.fn[fid].get("stateMutability") == "payable" and any(coin in s.inside(x) for t in acts if t[0] in ("set", "pay", "pull") and not (t[0] == "set" and s.passing(t[4]))
                                                                        for x in ([t[6]] if t[0] != "pull" else [t[7]])),
           "cut": any(t[0] == "more" for t in acts), "args": [], "stuck": None}
    if sig is None:
        way["stuck"] = {"param": "", "why": "its signature could not be written: a parameter has a type the reader does not know", "at": [file, line, text]}
        return way
    c = Call(s, cid, fid, acts, pays, pulls)
    for p in s.params(fid):
        arg = _argument(c, p.get("name") or "", p.get("typeName"), s.mk("p", p["id"], ()))
        way["args"].append(arg)
    way["stuck"] = min((x for a in way["args"] for x in _stucks(a)), key=lambda x: x.pop("soft"), default=None)
    lost = next((t for t in acts if t[0] == "lost"), None)
    if lost:                                                      # what a call does that nobody read can decide about any argument
        way["stuck"] = {"param": "", "why": f"the trees of the compiler do not hold the code of `{lost[4]}`, so what it asks of the arguments is not read", "at": list(s.spot(lost[1], lost[2]))}
    if way["stuck"] and not way["stuck"].get("at"):
        way["stuck"]["at"] = [file, line, text]
    for a in way["args"]:
        _tidy(a)
    return way


def _tidy(a):
    """The row of an argument as it is kept: what is not placed is one word there, the way out itself says why."""
    a["stuck"] = bool(a["stuck"])
    for p in a["parts"]:
        _tidy(p)


def _spots(s, ts):
    return [list(s.spot(t[1], t[2])) for t in ts[:3]]


def _role(s, fid):
    """The line that lets only one stored address, or the holders of a stored yes, call: a key's function, or ""."""
    for t in s.acts(fid):
        if t[0] == "cmp" and t[7] == "alone" and t[4] == "!=":
            for a, b in ((t[5], t[6]), (t[6], t[5])):
                q = s.N[s.through(b)]
                if s.is_caller(a) and (q[0] == "s" and not q[3] or q[0] == "c"):
                    return s.show(b)[:60]
        if t[0] == "yes" and t[5] is False and t[3]:
            q = s.N[s.through(t[4])]
            if q[0] == "s" and q[3] and all(s.is_caller(k) or s.N[k][0] == "c" for k in q[3]):
                return s.brief(s.through(t[4]))
    return ""


class Call:
    """One function somebody can call, and what the reader asks of it: how each argument is used, and whose entry it is."""

    def __init__(self, s, cid, fid, acts, pays, pulls):
        self.s, self.cid, self.fid, self.acts = s, cid, fid, acts
        self.uses = {}                           # {argument node: [(how it is used, the way there, the other side, the fact)]}
        self.told, self.entries = {}, {}         # what `_tells` and `_own_entries` found, kept
        self.kept = {}                           # {slot: [values]}: what the call keeps for the length of the transaction
        for t in acts:
            if t[0] == "set" and isinstance(s.N[t[4]][1], tuple) and s.N[t[4]][1][0] == "t":
                self.kept.setdefault(s.N[t[4]][1][1], []).append(t[6])
        for t in list(acts) + [x for x in pays + pulls if x not in acts]:
            self._read(t)
        # the arguments that must be, or may be, the caller's own address
        self.own, self.owners = {}, {}           # and the stored values, under a key, that must be
        for t in acts:
            if t[0] == "cmp" and (t[4] == "!=" or t[4] == "==" and not t[7]):
                for a, b in ((t[5], t[6]), (t[6], t[5])):
                    if s.is_caller(b) and s.N[a][0] == "p":
                        self.own.setdefault(a, t)
                    p = s.N[s.through(a)]
                    if t[4] == "!=" and t[7] and s.is_caller(b) and p[0] == "s" and p[3]:
                        self.owners[p] = self.owners.get(p, False) or t[3] and t[7] == "alone"

    def _note(self, n, kind, other, t):
        whole = self.s.alternatives(n)                            # `to == 0 ? caller : to` can be the argument itself
        for p, how in self.s.given(n):
            how = "" if p in whole else how
            self.uses.setdefault(p, []).append((kind, how, other, t))

    def _keys(self, n, t):
        """Every key of a stored place inside a value. An argument that only stands in a key of a key belongs to the inner
        place, which is read here on its own."""
        s = self.s
        for x in s.places(n):
            for i, k in enumerate(s.N[x][3]):
                for v in [k] + [v for y in s.leaves(k) if s.N[y][0] == "tl" for v in self.kept.get(s.N[y][1], [])]:
                    whole = s.alternatives(v)
                    for p, how in s.given(v):
                        if "k" not in how:
                            self.uses.setdefault(p, []).append(("key", "" if p in whole else how, (x, i), t))

    def _read(self, t):
        s, k, note = self.s, t[0], self._note
        if k == "pay":
            note(t[5], "to", None, t), note(t[6], "amount", None, t)
            if t[4] is not None:
                note(t[4], "token", None, t)
            nodes = [x for x in t[4:7] if x is not None]
        elif k == "pull":
            note(t[5], "from", None, t), note(t[7], "amount", None, t), note(t[4], "token", None, t)
            nodes = t[4:8]
        elif k == "set":
            if not s.passing(t[4]):
                note(t[6], {"-": "less", "+": "more"}.get(t[5], "stored"), t[4], t)
            nodes = (t[4], t[6])
        elif k == "cmp":
            note(t[5], "cmp", t[6], t), note(t[6], "cmp", t[5], t)
            nodes = t[5:7]
        elif k == "yes":
            note(t[4], "yes", None, t)
            nodes = t[4:5]
        elif k == "ext":
            note(t[7], "target", None, t)
            for i, v in enumerate(t[8]):
                note(v, "ext", i, t)
            nodes = (t[7],) + tuple(t[8])
        elif k in ("emit", "sig", "asm"):
            for v in t[5] if k == "emit" else t[4]:
                note(v, {"emit": "said"}.get(k, k), None, t)
            nodes = () if k == "emit" else t[4]
        else:
            nodes = ()
        for n in nodes:
            self._keys(n, t)

    def under(self, node):
        """Every use of an argument: of itself, and of a whole it is a part of; the last item says which."""
        t, out = self.s.N[node], []
        for i in range(len(t[2]), -1, -1):
            out += [u + (i == len(t[2]),) for u in self.uses.get(self.s.mk("p", t[1], t[2][:i]), [])]
        return out

    def mine(self, n):
        """Is this value the caller's own address, in this call?"""
        return self.s.is_caller(n) or n in self.own


def _argument(c, name, t, node):
    """One argument of a call, a struct opened into its members and a list read by one of its elements."""
    s = c.s
    kind, decl, of = s.kind_of(t)
    typed = s.abi(t)
    row = lambda **k: dict({"name": name, "type": typed, "place": "", "says": "", "parts": [], "stuck": None}, **k)
    if kind == "struct":
        whole = _source(c, node)
        if whole:
            whole["says"] += ", written as `(" + ",".join(m.get("name") or "" for m in s.struct[decl].get("members", [])) + ")`"
            return row(**whole)
        return row(place="struct", parts=[_argument(c, m.get("name") or "", m.get("typeName"), s.member(node, m.get("name"))) for m in s.struct[decl].get("members", [])])
    if kind == "array" and typed not in ("bytes", "string"):
        inner = _argument(c, name, of, s.element(node, s.ZERO))
        if _stucks(inner):
            return dict(inner, name=name, type=typed)
        if inner["place"] == "empty":
            return row(place="empty", says="an empty list: the code does not need one", value="[]")
        return row(place="list", says="a list you write yourself, one value or more", parts=[dict(inner, name="each")])
    return row(**_place(c, name, typed, kind, decl, node))


def _stucks(a, above=""):
    """Every part of an argument the reader could not place, a part of a struct with the name of the struct before it."""
    if a.get("stuck"):
        return [dict(a["stuck"], param=above + a["stuck"]["param"])]
    below = f"{above}{a['name']}." if a["place"] == "struct" and a["name"] else above
    return [x for p in a.get("parts") or [] for x in _stucks(p, below)]


def _stuck(s, name, why, t=None, soft=False):
    """An argument that is not placed. `soft`: another argument of the same call is the better one to name (the amount a
    signature covers, beside the signature)."""
    return {"place": "stuck", "says": why, "stuck": {"param": name, "why": why, "at": list(s.spot(t[1], t[2])) if t else None, "soft": soft}}


def _place(c, name, typed, kind, decl, node):
    """Where the value of one argument is read. What blocks is asked first: nothing below makes up for a signature."""
    s, c.node = c.s, node
    us = c.under(node)
    own = [u[:4] for u in us if u[4]]
    moved = any(u[0] in ("less", "amount", "more") for u in us)
    # ── what no person can read on the chain ──
    for k, how, o, t, _ in us:
        if (k == "sig" or "s" in how) and "h" in how:
            return _stuck(s, name, "part of what a signature covers: the signature is made off the chain, for this value", t, True)
        if k == "sig" or "s" in how:
            return _stuck(s, name, "a signature: it is made off the chain, and nothing on the chain holds it", t)
        if k == "ext" and SIGNED.match(t[4] or ""):
            return _stuck(s, name, f"part of a signature that `{t[4]}` checks: it is made off the chain", t)
    for k, how, o, t, _ in us:
        if k == "cmp" and "h" in how and not set("kx") & set(how) and t[7] and t[4] == "!=" and any(s.N[x][0] in ("s", "ext", "p") or s.N[x][0] == "c" and s.N[x][2] != 0 for x in s.leaves(o)):
            return _stuck(s, name, "it is hashed and must give a value that is already fixed: a proof or a secret worked out off the chain", t, moved)
        if k == "yes" and "h" in how and not set("kx") & set(how) and t[5] is not None:
            return _stuck(s, name, "it is hashed and the call is refused when the answer is wrong: a proof or a secret worked out off the chain", t, moved)
        if typed != "address" and typed != "bool" and k == "yes" and "x" in how and "k" not in how and t[5] is not None:
            by = [b for b in _judges(s, t[4], node) if b not in TOKENS and not (moved and b in ("call", "staticcall", "delegatecall"))]
            if by:
                return _stuck(s, name, f"`{by[0]}`, a function of another contract, decides whether it is right", t, moved)
        if k == "asm" and typed != "address" and set(t[5]) & {"call", "staticcall", "delegatecall", "callcode"} and not moved:
            return _stuck(s, name, "assembly hands it to another contract, or to a check built into the chain", t)
    if typed in ("bytes", "string"):
        for k, how, o, t, _ in us:
            if k == "said" or "l" in how or k == "ext" and (any(y and _asks_length(s, x, node) for x, y in t[9]) or _followed(s, t)):
                continue
            return _stuck(s, name, f"bytes handed to another contract (`{t[4]}`): only that contract says what they must hold" if k == "ext" else
                          "a text or bytes that the code tests, or keeps something under: no line says where a person reads them", t)
        return {"place": "empty", "says": "nothing: the code uses it only when there is something in it" if [u for u in us if u[0] != "said"] else "nothing: the code does not need it",
                "value": "0x" if typed == "bytes" else '""'}
    # ── whose address ──
    if node in c.own:
        t = c.own[node]
        return {"place": "own", "says": "your own address: the code compares it with whoever calls", "value": "$ME", "at": list(s.spot(t[1], t[2]))}
    a_token = any(k == "token" and not how or k == "target" and not how and t[6] for k, how, o, t in own)
    if typed == "address" and not a_token:
        for k, how, o, t in own:
            if not how and (k == "to" or k == "ext" and _payee(s, t, o)):
                return {"place": "receiver", "says": "the address that is paid: your own, or any you choose", "value": "$ME", "at": list(s.spot(t[1], t[2]))}
    if typed == "address":
        for k, how, o, t in own:
            if k == "token" and not how and t[0] == "pull" and s.is_caller(t[5]):
                return dict(_token(s, name, "$ME"), says="a token you hold: each `Transfer` of a token to you names one, as the address of the log", at=list(s.spot(t[1], t[2])))
    # ── a value that is kept: an id, an entry ──
    got = _source(c, node) or _item(c, us)
    if got:
        return got
    keyed = next((u for u in us if u[0] == "key"), None)
    if typed == "address":
        for k, how, o, t in own:                                  # what the contract sends out it was sent before
            if k == "token" and not how and t[0] == "pay" and (t[3] or not keyed):
                return dict(_token(s, name, _var(s.contract[c.cid]["name"])), says="a token the contract holds: each `Transfer` of a token to the contract names one, as the address of the log",
                            at=list(s.spot(t[1], t[2])))
    if keyed:
        why, w = _untold(c, node)
        return _stuck(s, name, f"it says which entry of a list is meant, and the reader found no event and no public function that tells it for every entry" + why, w or keyed[3])
    for k, how, o, t in own:                                      # it must equal a stored value
        if k == "cmp" and not how and t[7] and t[4] == "!=":
            q = s.through(o)
            if s.N[q][0] == "s":
                by = _open_view(c, q)
                if by:
                    return {"place": "view", "says": f"the value `{s.nm(by[0][1])}` returns", "value": _var(name), "cmds": by[1], "at": list(s.spot(t[1], t[2]))}
                return _stuck(s, name, f"it must equal `{s.brief(q)}`, and no public function returns that", t)
    # ── what the person chooses ──
    if typed == "bool":
        return {"place": "choice", "says": "yes or no, as you choose: `true` or `false`", "value": "false"}
    if kind == "enum":
        them = [m.get("name") for m in s.enum[decl].get("members", [])]
        return {"place": "choice", "says": "one of " + ", ".join(f"{i} ({m})" for i, m in enumerate(them[:8])) + (f" and {len(them) - 8} more" if len(them) > 8 else ""), "value": "0"}
    number = bool(re.match(r"^u?int\d*$", typed or ""))
    if number and any(k == "cmp" and not how and any(s.N[x][0] == "env" and s.N[x][1].startswith("block.") for x in s.leaves(o)) and all(s.N[x][0] in ("env", "c") for x in s.leaves(o))
                      for k, how, o, t in own):
        return {"place": "time", "says": "a time you choose, in seconds: here, an hour from now", "value": "$(($(date +%s) + 3600))"}
    for k, how, o, t in own:
        if k == "cmp" and not how and t[3] and t[7] == "alone" and t[4] == "!=" and s.N[s.through(o)][0] == "c":
            return {"place": "constant", "says": f"always {s.show(s.through(o))}: the code refuses anything else", "value": str(s.N[s.through(o)][2]) if s.N[s.through(o)][2] is not None else _var(name),
                    "at": list(s.spot(t[1], t[2]))}
    if number:
        for k, how, o, t, _ in us:
            if k in ("amount", "less", "more", "stored", "yes") or k == "cmp" and (t[4] not in ("==", "!=") or not t[7] or s.N[o][0] in ("env", "c")) or k == "ext" and (_named(s, t, o, AMOUNT) or t[4] in ("transfer", "withdraw", "redeem", "burn")):
                most = _most(c, own)
                exact = most and most[2]
                others, at = _beside(c, node, us)
                return dict({"place": "amount", "says": ("an amount you choose" if most or AMOUNT.match(name) or any(u[0] in ("less", "amount") and not u[1] for u in own) else "a number you choose") +
                             ((f", up to what `{s.nm(most[0][1])}` shows" if exact else f"; from it the code works out how much it takes off what `{s.nm(most[0][1])}` shows") if most else "") +
                             (f"; one line refuses some combinations of it with {' and '.join(f'`{x}`' for x in others)}" if others else ""),
                             "value": _var(name)}, **dict({"cmds": most[1]} if most else {}, **({"at": at} if others else {})))
    if typed == "address" and any(k == "stored" and not how for k, how, o, t in own):
        return {"place": "receiver", "says": "an address you name: the contract keeps it", "value": "$ME"}
    if not [u for u in us if u[0] != "said"]:
        return {"place": "empty", "says": "any value: the code does not use it", "value": "0x0000000000000000000000000000000000000000" if typed == "address" else "0"}
    k, how, o, t, _ = us[0]
    where = f"only `{t[4]}`, a function of another contract, uses it" if k == "ext" else "the reader found no line that says where it is read"
    return _stuck(s, name, where, t)


def _beside(c, node, us):
    """The other numbers of the call that a refusal weighs together with this one (one of the two must be zero, a price
    must not be under a floor): ([their names], the line)."""
    s, best = c.s, ([], None)
    for k, how, o, t, _ in us:
        if k not in ("cmp", "yes") or set(how) & set("kxhs") or not (t[7] if k == "cmp" else t[5] is not None):
            continue
        names = [s.N[p][2][-1] if s.N[p][2] else (s.var.get(s.N[p][1]) or {}).get("name") for p, by in sorted({y for x in (t[5:7] if k == "cmp" else t[4:5]) for y in s.given(x)}, key=lambda y: (s.N[y[0]][1], str(s.N[y[0]][2]), y[1]))
                 if p != node and not set(by) & set("kxhs") and s.number_type(s.type_at(("p", s.N[p][1]), s.N[p][2]) if s.N[p][2] else (s.var.get(s.N[p][1]) or {}).get("typeName"))]
        names = [x for x in dict.fromkeys(names) if x]
        if names and (not best[0] or len(names) < len(best[0])):   # the line that weighs the fewest of them says the most
            best = names, list(s.spot(t[1], t[2]))
    return best[0][:2], best[1]


def _judges(s, n, node):
    """The functions of other contracts whose answer to this argument a value rests on; a call made by its bytes counts as
    the function those bytes name."""
    out = []
    for x in sorted(s.inside(n)):
        q = s.N[x]
        if q[0] == "ext" and any(s.N[p][1] == s.N[node][1] for v in q[4] for p, _ in s.given(v)):
            data = [s.N[y][2] for v in q[4] for y in s.alternatives(v) if s.N[y][0] == "enc" and s.N[y][2]] if q[1] in ("call", "staticcall", "delegatecall") else []
            out.append(data[0] if data else q[1])
    return out


def _named(s, t, i, rx):
    ps = s.params(t[5]) if t[5] in s.fn else []
    return isinstance(i, int) and i < len(ps) and bool(rx.match(ps[i].get("name") or ""))


def _followed(s, t):
    """Is the code of the function this call runs in the project, so that what it does with its arguments was read too?"""
    f = t[5]
    return f in s.fn and any((s.fn.get(i) or {}).get("body") and s.where(s.source[i].path) == "src" and (s.contract.get(s.home.get(i)) or {}).get("contractKind") == "contract"
                             for i in [f] + list(s.impls.get(f, ())))


def _asks_length(s, x, node):
    return any(p == node and "l" in how or s.N[p][2][-1:] == ("length",) and s.N[p][1] == s.N[node][1] for p, how in s.given(x))


def _most(c, us):
    """The public function that shows the stored value an amount is taken from: ((contract, view), its `cast call`, is the
    amount taken as it is, or only something worked out from it)."""
    s = c.s
    places, whole = [], set()
    whose = lambda k: c.mine(k) or s.N[k][0] == "p" and s.abi(s.type_at(("p", s.N[k][1]), s.N[k][2])) in ("uint256", "bytes32")      # an entry of the person's, or under a number
    for k, how, o, t in us:
        taken = k == "less" or k == "stored" and _less(s, t[6], o, c.node)
        if taken and s.N[o][0] == "s" and any(whose(k) for k in s.N[o][3]):
            places += [o] if o not in places else []
            if k == "less" and not how or k == "stored" and _less(s, t[6], o, c.node, True):
                whole.add(o)
    for q in sorted(places, key=lambda q: (sum(c.mine(k) for k in s.N[q][3]) != 1, len(s.N[q][3]))):
        by = _open_view(c, q)
        if by:
            return by + (q in whole,)
    return None


def _open_view(c, place):
    """A public function that hands back a stored value and hides nothing, with the lines that ask for it. The
    keys it needs are the caller's own address, a constant, or arguments of this call, by the names they have in it."""
    s = c.s
    values, before = {}, []
    for i, k in enumerate(s.N[place][3]):
        if not c.mine(k) and s.N[k][0] not in ("p", "c"):         # worked out from the arguments: the event that tells it
            one = _own_entries(c, k) or _cover([_events(c, d, s.N[w[4]][3][i], (), w) for d, w, _ in _makes(c, place, i)])
            if one:
                values[k], before = one["name"], before + one["cmds"]
    for cid, fid in sorted(_returns(s, place), key=lambda v: v[0] != c.cid):
        cmd = _call(s, cid, fid, s.N[place][3], values, c)
        if cmd:
            return (cid, fid), before + [cmd]
    return None


def _returns(s, place):
    """The public functions that hand back a stored value whole and hide nothing: [(contract, view)]."""
    got = [(c, f) for c, f, hidden in s.shown_by(place) if hidden is None]
    kind, decl, _ = s.kind_of(s.type_at(s.N[place][1], s.N[place][2])) if not got else ("", None, None)
    if kind == "struct":                                          # each member of it, by one and the same function
        parts = [{(c, f) for c, f, hidden in s.shown_by(s.member(place, m.get("name"))) if hidden is None} for m in s.struct[decl].get("members", [])]
        got = sorted(set.intersection(*parts)) if parts else []
    return got


# ── where a kept value is told ──
def _source(c, node):
    """An event or a public function that tells the value of a key: every call that makes an entry of the list the argument
    picks from carries the value in an event of its own, or keeps it where a public function returns it.

    Several lists can be read under one argument. A list the call always asks, and refuses when the entry is not there or
    is not the caller's, settles it: every value that goes through was made there. So does a list the call always takes
    from. What the call only asks or takes in some cases may stand for another kind of value, so then all of them count."""
    s = c.s
    gates, taken, others = _lists(c, node)
    tell = lambda o: _cover(_ways(c, o, node))
    best = None
    for group in (gates, taken):
        for o, sure in group:
            best = _better(best, tell(o)) if sure else best
        if best is not None:
            break
    if best is None:
        for group in (gates, taken, others):
            if group:
                them = [tell(o) for o, _ in group]
                best = _together(them) if all(them) else None
                break
    if best is None:
        return None
    path = [m for m in s.N[node][2] if m != "[]"]
    name = str(path[-1]) if path else (s.var.get(s.N[node][1]) or {}).get("name") or "value"
    return {"place": best["place"], "says": best["says"], "cmds": best["cmds"], "at": best["at"], "value": _var(name)}


def _lists(c, node):
    """The stored lists an argument is a key of: the ones the call asks first, the ones it takes from, the others; each with
    whether it does so every time."""
    s, out = c.s, ([], [], [])
    asked = [(s.N[x], sure) for (op, x), sure in s.asks(c.fid).items() if op == "=="] + list(c.owners.items())
    less = {}
    for t in c.acts:
        if t[0] == "set" and (t[5] in ("-", "clear") or t[5] == "=" and (s.N[t[6]][0] == "c" and s.N[t[6]][2] == 0 or _less(s, t[6], t[4]))):
            less[t[4]] = less.get(t[4], False) or t[3]
    for x, i in dict.fromkeys(u[2] for u in c.under(node) if u[0] == "key"):
        q = s.N[x]
        gate = [sure for p, sure in asked if p[1] == q[1] and p[2][:1] == q[2][:1] and p[3][:i + 1] == q[3][:i + 1]]
        out[0 if gate else 1 if x in less else 2].append(((x, i), any(gate) or less.get(x, False)))
    return out


def _less(s, n, place, node=None, whole=False):
    """Is this value what a place held, less something (less this argument, when one is named; less exactly it, with
    `whole`)? A subtraction somewhere inside a larger sum is none: the place itself has to go down."""
    rests = lambda y: node in s.alternatives(y) if whole else any(p == node for p, _ in s.given(y))
    todo, seen = [n], set()
    while todo:
        for x in s.alternatives(todo.pop()):
            t = s.N[x]
            if x in seen or t[0] != "op":
                continue
            seen.add(x)
            if t[1] == "?":
                todo += t[2][1:]
            elif t[1] == "-" and place in s.alternatives(t[2][0]) and (node is None or any(rests(y) for y in t[2][1:])):
                return True
    return False


def _together(them):
    """Several answers as one: the value is told by one or another of them."""
    one = {}
    for x in them:
        one.setdefault(tuple(x["cmds"]), x)
    them = list(one.values())
    if len(them) == 1:
        return them[0]
    return dict(them[0], says="; or ".join(dict.fromkeys(x["says"] for x in them)), cmds=list(dict.fromkeys(y for x in them for y in x["cmds"])),
                wide=list(dict.fromkeys(y for x in them for y in x["wide"])), mine=all(x["mine"] for x in them))


def _ways(c, o, node):
    """For each call that makes an entry of a list: how the chain tells the value it was made under. An empty answer stands
    for a call that tells it nowhere, and is the last one."""
    out = []
    for door, w, got in _makes(c, *o):
        theirs = _follow(c.s, got, node)
        out.append(_tells(c, door, theirs, *_whose(c, o, w), w) if theirs is not None else {})
        if not out[-1]:
            break
    return out


def _token(s, name, holder):
    return {"place": "event", "value": _var(name), "cmds": [f"cast logs \"Transfer(address indexed from, address indexed to, uint256 value)\" \"\" {holder} --from-block $FROM --rpc-url $RPC"]}


def _untold(c, node):
    """The call that makes an entry and tells its key nowhere, for the message: (the words, the write)."""
    s = c.s
    gates, taken, others = _lists(c, node)
    for o, _ in gates or taken or others:
        for door, w, got in _makes(c, *o):
            theirs = _follow(s, got, node)
            if theirs is None or not _tells(c, door, theirs, *_whose(c, o, w), w):
                return f" (`{s.nm(door)}` makes one of `{_plain(s, o[0])}`)", w
    return "", None


def _item(c, us):
    """The number of a token that is one of a kind: the token's own `Transfer` names it."""
    s = c.s
    for k, how, o, t, whole in us:
        if k != "amount" or not whole or how:
            continue
        if any(_one_of_a_kind(s, s.home.get(f)) for f in s.kept.get(("moved by", t[1], t[2]), ())):
            to = "$ME" if t[0] == "pull" and s.is_caller(t[5]) else _var(s.contract[c.cid]["name"])
            token = s.N[s.through(t[4])] if t[4] is not None else ("",)
            by = _open_view(c, s.through(t[4])) if token[0] == "s" else None      # which token it is has to be readable too
            if not by and not (token[0] == "p" and not token[2]):
                continue
            held = s.nm(by[0][1]) if by else s.show(t[4])
            return {"place": "event", "says": f"the number of an item {'you hold' if to == '$ME' else 'the contract holds'}: `tokenId` of the item's own `Transfer`", "value": "$TOKEN_ID",
                    "at": list(s.spot(t[1], t[2])), "cmds": (by[1] if by else []) + [f"cast logs \"Transfer(address indexed from, address indexed to, uint256 indexed tokenId)\" \"\" {to} --address {_var(held)} --from-block $FROM --rpc-url $RPC"]}
    return None


def _one_of_a_kind(s, cid):
    """Is this the interface of a token whose units are items with a number each?"""
    d = s.contract.get(cid) or {}
    return bool(re.search(r"721|NFT", d.get("name") or "")) or any(n.get("name") == "ownerOf" for b in d.get("linearizedBaseContracts") or [cid] for n in (s.contract.get(b) or {}).get("nodes", []))


def _better(a, b):
    """The clearer of two answers: one filtered on the caller's own address, then fewer commands."""
    if a is None or b is None:
        return b if a is None else a
    rank = lambda x: (not x["mine"], len(x["cmds"]))
    return b if rank(b) < rank(a) else a


def _cover(ways):
    """One answer for all the calls that make an entry: a source they all share, else a few that cover them together."""
    if not ways or not all(ways):
        return None
    shared = [k for k in ways[0] if all(k in w for w in ways)]
    if shared:
        got = None
        for k in shared:
            them = [w[k] for w in ways]
            one = them[0]
            if any(x["cmds"] != one["cmds"] for x in them):      # the filter on the own address is not the same everywhere
                one = dict(one, cmds=one["wide"], mine=False)
            got = _better(got, one)
        return got
    left, got = list(ways), []
    while left and len(got) < 4:
        k = max((k for w in left for k in w), key=lambda k: sum(k in w for w in left))
        got.append(next(w[k] for w in left if k in w))
        left = [w for w in left if k not in w]
    if left:
        return None
    return {"place": got[0]["place"], "name": got[0].get("name"), "says": "; or ".join(x["says"] for x in got), "cmds": list(dict.fromkeys(y for x in got for y in x["cmds"])),
            "wide": list(dict.fromkeys(y for x in got for y in x["wide"])), "at": got[0]["at"],
            "mine": all(x["mine"] for x in got)}


def _makes(c, x, i):
    """The writes that make the entry an argument picks: [(the call, the write, what my arguments are in it)]. Where a call
    numbers a new entry itself, or asks first that there is none, those calls are the ones that make it."""
    s = c.s
    q = s.N[x]
    out = []
    for door, w in s.writes_of(q[1], q[2]):
        v = s.N[w[4]]
        if w[5] not in ("=", "+", "push") or i >= len(v[3]) or s.N[w[6]] == ("c", "0", 0) or s.N[w[6]][0] == "c" and s.N[w[6]][2] == 0:
            continue
        out.append((door, w, _match(s, q[3][i], v[3][i], {}) or {}))
    fresh = [r for r in out if s.fresh(s.N[r[1][4]][3][i])]
    if fresh:
        return fresh
    asks = lambda r, op: _asks(s, r[0], q, i, s.N[r[1][4]][3][i], op)
    first = [r for r in out if asks(r, "!=")]
    if first and all(r in first or asks(r, "==") for r in out):
        return first
    return [r for r in out if r[0] != c.fid] or out


def _asks(s, door, place, i, key, op):
    """Does this call refuse when the entry under this key is there already (`!=` zero), or is not there yet (`==`)?"""
    for sign, x in s.asks(door):                                  # asked every time or not: the write stands after it
        p = s.N[x]
        if sign == op and p[1] == place[1] and p[2][:i + 1] == place[2][:i + 1] and p[3][i:i + 1] == (key,):
            return True
    return False


def _whose(c, o, w):
    """In the call that makes an entry: (the key itself, the values there that are the address of whoever calls here)."""
    s = c.s
    x, i = o
    q, v = s.N[x], s.N[w[4]]
    who = [v[3][j] for j, k in enumerate(q[3]) if j != i and j < len(v[3]) and c.mine(k)]
    for p in c.owners:                                            # `positions[id].owner` must be the caller: what was written there
        if p[3][i:i + 1] == q[3][i:i + 1]:
            for door, z in s.writes_of(p[1], p[2]):
                if z[5] == "=" and s.N[z[4]][3][i:i + 1] == v[3][i:i + 1] and len(s.N[z[4]][2]) <= len(p[2]):
                    who.append(s.given_there(z, p[2]))
    return v[3][i], who


def _match(s, mine, theirs, got, depth=0):
    """What each argument of my key is in theirs: {argument node: their node}, or None when the two are not made alike."""
    if depth > 12:
        return None
    a, b = s.N[mine], s.N[theirs]
    if a[0] == "p":
        got.setdefault(mine, theirs)
        return got
    if mine == theirs or a[0] in ("caller", "this", "c", "tl", "env", "rec"):
        for x, _ in s.given(mine) if mine == theirs else ():
            got.setdefault(x, x)
        return got
    if a[0] == "any":
        for x in a[2]:
            r = _match(s, x, theirs, dict(got), depth + 1)
            if r:
                return r
        return None
    if a[0] == "call" and b[0] == "call" and a[1] == b[1] and a[2] == b[2]:
        for x, y in zip(a[3], b[3]):
            if s.given(x) and _match(s, x, y, got, depth + 1) is None:
                return None
        return got
    if a[0] == "call":
        return _match(s, s.inner(mine), theirs, got, depth + 1)
    if b[0] == "call":
        return _match(s, mine, s.inner(theirs), got, depth + 1)
    if a[0] == b[0] and a[0] in ("hash", "enc", "tup") and len(a[1]) == len(b[1]) or a[0] == b[0] == "op" and a[1] == b[1] and len(a[2]) == len(b[2]):
        xs, ys = (a[1], b[1]) if a[0] != "op" else (a[2], b[2])
        for x, y in zip(xs, ys):
            if s.given(x) and _match(s, x, y, got, depth + 1) is None:
                return None
        return got
    if a[0] == b[0] == "st":
        them = dict(b[2])
        for m, x in a[2]:
            if s.given(x) and (m not in them or _match(s, x, them[m], got, depth + 1) is None):
                return None
        return got
    return None


def _follow(s, got, node):
    """The value the other call had where I have `node`, which can be a member of an argument that was matched whole."""
    t = s.N[node]
    for i in range(len(t[2]), -1, -1):
        whole = s.mk("p", t[1], t[2][:i])
        if whole in got:
            return s.at(got[whole], t[2][i:])
    return None


def _tells(c, door, node, key, who, entry):
    """How the chain tells a value a call had: {source: {"place", "says", "cmds", "wide", "at", "mine"}}, by the fields of
    that call's events and by the public functions that return what it stored. `key`: the key of the entry it made, `who`:
    the values that are the address of whoever calls the way out, `entry`: the write that makes it. Only what happens in
    every run that makes the entry counts."""
    at = (door, node, key, tuple(who), entry)
    if at in c.told:
        return c.told[at]
    out = c.told[at] = _events(c, door, node, who, entry)
    s = c.s
    kept = s.carries(door)[1]
    for w in dict.fromkeys(kept.get(node, []) + kept.get(s.through(node), [])):
        if not s.together(door, w, entry):
            continue
        for cid, fid in _returns(s, w[4]):
            keys = s.N[w[4]][3]
            if ("v", fid) in out:
                continue
            before, wide, mine, known, names, asked = [], [], True, True, {}, []
            for k in keys:                                      # what the view is asked with has to be told too
                if s.is_caller(k) or k in who or s.N[k][0] == "c":
                    continue
                if k == node:
                    known = False                               # it would be asked with the very value that is looked for
                    break
                them = _events(c, door, k, who, entry)
                one = _better(_own_entries(c, key) if k == key else None, min(them.values(), key=lambda e: not e["mine"]) if them else None)
                if one is None:
                    known = False
                    break
                before, wide, mine = before + one["cmds"], wide + one["wide"], mine and one["mine"]
                names[k] = one["name"]
                asked.append(one["says"])
            cmd = known and _call(s, cid, fid, keys, {**{k: "$ME" for k in who}, **names}, None)
            if cmd:
                first = ", asked with " + " and ".join(asked) if asked else ""
                out[("v", fid)] = {"place": "view", "says": f"what `{s.nm(fid)}` returns{first}", "cmds": before + [cmd], "wide": wide + [cmd], "at": list(s.spot(w[1], w[2])), "mine": mine}
    return out


def _own_entries(c, key):
    """The event that names the entries of whoever calls: for a list kept under this same key and the caller's address."""
    s = c.s
    if key in c.entries:
        return c.entries[key]
    best = c.entries[key] = None
    for x, i in dict.fromkeys(u[2] for us in c.uses.values() for u in us if u[0] == "key"):
        others = [y for j, y in enumerate(s.N[x][3]) if j != i]
        if not any(c.mine(y) for y in others) or _match(s, s.N[x][3][i], key, {}) is None:
            continue
        ways, makes = [], _makes(c, x, i)
        for d, w, _ in makes if any(m[0] != c.fid for m in makes) else ():
            v = s.N[w[4]][3]
            if all(s.N[s.through(y)][0] == "s" for j, y in enumerate(v) if j != i):
                continue                                          # an entry the contract makes for an address it keeps itself
            ways.append(_events(c, d, v[i], _whose(c, (x, i), w)[1], w))
            if not ways[-1]:
                break
        one = _cover(ways)
        if one and one["mine"]:
            best = _better(best, one)
    c.entries[key] = best
    return best


def _events(c, door, node, who, entry):
    """{source: …}: the fields of the events of a call that carry this value as it is, whenever the entry is made."""
    s, out = c.s, {}
    t = s.N[node]
    said = s.carries(door)[0]
    for x in dict.fromkeys([node, s.through(node)] + ([s.mk("p", t[1], t[2][:i]) for i in range(len(t[2]))] if t[0] == "p" else [])):
        for e, i in said.get(x, ()):
            known = s.fields(e[4])
            if known is None or not s.together(door, e, entry):
                continue
            sig, types, fields = known
            if fields[i].get("indexed") and (types[i] in ("string", "bytes") or types[i][:1] == "(" or types[i][-1:] == "]"):
                continue                                          # a topic holds only the hash of it
            mine = next((j for j, y in enumerate(e[5]) if j != i and fields[j].get("indexed") and y in who), None)
            old = out.get(("e", e[4], i))
            if old and (old["mine"] or mine is None):
                continue
            cid = s.of.get(door)
            also = next((p.get('name') for j, p in enumerate(fields) if j != i and mine is None and not p.get('indexed') and e[5][j] in who and p.get('name')), None)
            line = lambda only: f"cast logs \"{sig}\"{only} --address {_var(s.contract[cid]['name'])} --from-block $FROM --rpc-url $RPC"
            wide = line("")
            name = fields[i].get("name")
            out[("e", e[4], i)] = {"place": "event", "says": f"`{name or 'value ' + str(i + 1)}` of the event `{s.event[e[4]]['name']}`" + (f", where `{also}` names whose it is" if also else ""), "wide": [wide], "name": _var(name or "value"),
                                   "cmds": [line("".join(' ""' for _ in fields[:mine]) + " $ME")] if mine is not None else [wide], "at": list(s.spot(e[1], e[2])), "mine": mine is not None}
    return out


def _call(s, cid, fid, keys, values, c):
    """The `cast call` line of a view, with what stands for each of its arguments; None when one cannot be written."""
    sig = s.signature(fid)
    if not sig:
        return None
    if fid in s.fn:
        ps = [(p.get("name") or "", s.abi(p.get("typeName")), s.mk("p", p["id"], ())) for p in s.params(fid)]
        outs = [s.abi(p.get("typeName")) for p in (s.fn[fid].get("returnParameters") or {}).get("parameters") or []]
    else:
        t, ps = s.var[fid].get("typeName"), []
        while (t or {}).get("nodeType") in ("Mapping", "ArrayTypeName"):
            of = t.get("keyType") if t["nodeType"] == "Mapping" else {"nodeType": "ElementaryTypeName", "name": "uint256"}
            ps.append((t.get("keyName") or "", s.abi(of), s.mk("p", -1 - len(ps), ())))
            t = t.get("valueType") if t["nodeType"] == "Mapping" else t.get("baseType")
        kind, r, _ = s.kind_of(t)
        outs = [s.abi(m.get("typeName")) for m in s.struct[r].get("members", []) if s.kind_of(m.get("typeName"))[0] not in ("array", "mapping")] if kind == "struct" else [s.abi(t)]
    if None in outs:
        return None
    # which key of the entry each argument of the view stands for
    stands = {}
    for row in [e for es in s.shown().values() for e in es if e[1] == fid]:
        for k, m in zip(row[2], keys):
            stands.setdefault(k, m)
    words = []
    for name, ty, node in ps:
        k = stands.get(node)
        if k is not None and k in values:
            words.append(values[k])
        elif k is not None and (c.mine(k) if c else s.is_caller(k)):
            words.append("$ME")
        elif k is not None and s.N[k][0] == "p" and s.N[k][2][-1:] != ("[]",) and c:
            words.append(_var(str(s.N[k][2][-1]) if s.N[k][2] else (s.var.get(s.N[k][1]) or {}).get("name")))
        elif k is not None and s.N[k][0] == "c" and s.N[k][2] is not None:
            words.append(str(s.N[k][2]))
        else:
            return None                                           # the line would hold a word that nothing before it explains
    return f"cast call {_var(s.contract[cid]['name'])} \"{sig}({','.join(outs)})\"{''.join(' ' + w for w in words)} --rpc-url $RPC"


def _var(name):
    """A name as a shell variable: `positionId` is `$POSITION_ID`."""
    return "$" + (re.sub(r"\W", "", re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name or "")).strip("_").upper() or "VALUE")


def _plain(s, x):
    q = s.N[x]
    return s.place_name(("s", q[1], q[2], tuple(s.mk("c", "…", None) for _ in q[3])))


# ── the answer ──
def _value(a):
    """An argument as the command line writes it."""
    if a.get("value") is not None:
        return a["value"]
    if a["place"] == "struct":
        return "(" + ",".join(_value(p) for p in a["parts"]) + ")"
    if a["place"] == "list":
        return "[" + _value(a["parts"][0]) + "]"
    return _var(a["name"])


def _shell(v):
    return f'"{v}"' if v[:1] in "([" else v


def run(index, dep):
    """The answer to "No website needed", from what `read` kept with the index and the exits of the dependency map."""
    ways = ((index.get("sides") or {}).get("direct") or {}).get("ways")
    if ways is None:
        why = sides.stopped(index)
        return {"answer": "unknown", "text": why, "from": "code", "proof": origin.stuck("", 0, why), "items": []}
    fns = index["functions"]
    exits = {x["fn"]: x for x in (dep or {}).get("exits") or []}
    chosen, contracts_only, anybody = [], [], []
    for w in ways:
        x = exits.get(w["fn"])
        f = fns.get(str(w["fn"]))
        if w["role"] or x and x["flow"] == "key" and x["who"] in ("key", "app") or x and x["flow"] == "in":
            continue
        if f is not None and f.get("guard") and not f["guard"].get("open") and not (x and x["who"] == "unknown"):
            continue
        anybody.append(w)
        if not (x and x["flow"] in ("out", "swap")) and not (x and x["who"] == "unknown") and (not w["pays"] or w["takes"]):
            continue                                              # the map does not know it: a function that also takes value in is no way out
        (contracts_only if w["loan"] or w["hook"] else chosen).append(w)
    what = ("way out", "ways out")
    if not chosen and not contracts_only and not any(w["takes"] for w in ways):
        chosen, what = anybody, ("function anybody can call", "functions anybody can call")      # nothing is held here: what people use is every open function
    items = [_row(w) for w in chosen]
    done, stuck = [i for i in items if not i["stuck"]], [i for i in items if i["stuck"]]
    extra = [dict(_row(w), stuck=None, forContract=True) for w in contracts_only]
    if not items:
        why = "No function was found that pays the person who calls it, so there is no way out to write down."
        return {"answer": "unknown", "text": why, "from": "code", "proof": origin.stuck("", 0, why), "items": extra}
    n = len(items)
    some = lambda xs: ", ".join(f"`{i['name']}`" for i in xs[:4]) + (f" and {len(xs) - 4} more" if len(xs) > 4 else "")
    lines = []
    for i in done:
        lines.append(origin.line(i["file"], i["line"], f"`{i['name']}`: " + ("no argument" if not i["args"] else "; ".join(f"`{a['name'] or 'argument'}` is {a['says']}" for a in i["args"][:6])), i["text"]))
    if not stuck:
        text = f"{'Every ' + what[0] if n > 1 else 'The one ' + what[0]} needs no website: {some(done)}. Each argument is read on the chain or chosen by the person."
        return {"answer": "yes", "text": text, "from": "code", "proof": origin.proved("Every argument has a place on the chain where it is read, or is the person's own choice.", lines[:MOST_ITEMS]), "items": items + extra}
    s0 = stuck[0]["stuck"]
    named = f"`{stuck[0]['name']}`, `{s0['param']}`: {s0['why']}" if s0["param"] else f"`{stuck[0]['name']}`: {s0['why']}"
    at = s0.get("at") or [stuck[0]["file"], stuck[0]["line"], stuck[0]["text"]]
    if done:
        text = f"{len(done)} of {n} {what[1]} need no website: {some(done)}. Not decided: {named}" + (f", and {len(stuck) - 1} more." if len(stuck) > 1 else ".")
        return {"answer": "partly", "text": text, "from": "code", "proof": origin.stuck(at[0], at[1], named + ".", at[2]), "items": items + extra}
    text = f"Not decided for {'any ' + what[0] if n > 1 else 'the one ' + what[0]}: {named}" + (f", and {len(stuck) - 1} more." if len(stuck) > 1 else ".")
    return {"answer": "unknown", "text": text, "from": "code", "proof": origin.stuck(at[0], at[1], named + ".", at[2]), "items": items + extra}


def _row(w):
    """One way out as the page shows it: the commands that read its arguments, then the call."""
    args, before = [], []

    def flat(a, prefix=""):
        name = prefix + (a["name"] or "")
        if a["place"] in ("struct",):
            for p in a["parts"]:
                flat(p, name + "." if name else "")
            return
        if a["place"] == "list":
            flat(dict(a["parts"][0], name=a["name"] + "[]"), prefix)
            return
        args.append({"name": name, "type": a["type"], "place": a["place"], "says": a["says"], "cmds": a.get("cmds") or [], "at": a.get("at")})
        before.extend(x for x in a.get("cmds") or [] if x not in before)
    for a in w["args"]:
        flat(a)
    call = None
    if w["sig"] and not w["stuck"]:
        values = " ".join(_shell(_value(a)) for a in w["args"])
        call = f"cast send {_var(w['contract'])} \"{w['sig']}\"{' ' + values if values else ''}{' --value $VALUE' if w['coin'] else ''} --account $ACCOUNT --rpc-url $RPC"
    stuck = w["stuck"] or ({"param": "", "why": "it reaches more code than the reader keeps", "at": [w["file"], w["line"], w["text"]]} if w["cut"] else None)
    return {"fn": w["fn"], "name": w["short"], "contract": w["contract"], "sig": w["sig"], "file": w["file"], "line": w["line"], "text": w["text"], "args": args, "reads": before,
            "call": call if not stuck else None, "stuck": stuck}
