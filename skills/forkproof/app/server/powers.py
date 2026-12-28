"""What each key can do, said from where its values go.

`follow.py` follows every stored value a key can write to the lines that read it. This module turns that into an answer a
person can read: for each value the strongest thing it can do to other people, the limits the code puts on it, and the
lines the answer rests on.

The classes, strongest first:

  moves      sends, mints or lets somebody take value                                         no
  free       changes what a user pays or gets, and no limit was read                          no
  runs-money chooses code that users' money goes through                                      no
  stop       can make a user's call refuse (a way out counts more than any other call)        no / partly
  bounded    changes what a user pays or gets, within a limit the code checks                 partly
  switch     picks between the code's own paths inside a user's call                          partly
  runs       chooses code that runs inside a user's call                                      partly
  figure     is not read by the code, and a view publishes it as a number                     partly
  open       one step could not be followed: the line is given, and nothing is concluded      not decided
  split      divides what the app itself earns                                                none
  receives   names who receives what the code sends there                                     none
  route      names which of the app's own piles an amount goes to                             none
  gives-up   can only close one of the key's own rights                                       none
  holder     names who holds a key: its powers are that key's                                 none by itself
  display    is read only by views that hand back text or an image                            none
  index      is read only to pick which entry a call writes or reads                           none
  unused     is read by nobody                                                                none

An answer "none" is given only when EVERY line that reads the value was followed and falls in a class of the last
group. One line that was not followed makes the answer "not decided", with that line.

A value the holder of one entry among many can write (a pool somebody opened, a lock, a position) is no power of the
project: it is told apart (`users`), with what it can do to the people who put value under that entry.

Nothing here knows a project by name.
"""
import re

USERS = ("anyone", "own", "app", "outside", "self")
NO, PARTLY, OPEN, NONE = "no", "partly", "unknown", "none"
ORDER = ["moves", "free", "runs-money", "stop-out", "stop", "bounded", "runs", "switch", "figure", "open",
         "split", "receives", "route", "gives-up", "holder", "display", "index", "unused"]
ANSWER = {"moves": NO, "free": NO, "runs-money": NO, "stop-out": NO, "stop": PARTLY, "bounded": PARTLY, "switch": PARTLY, "runs": PARTLY,
          "figure": PARTLY, "open": OPEN, "split": NONE, "receives": NONE, "route": NONE, "gives-up": NONE, "holder": NONE,
          "display": NONE, "index": NONE, "unused": NONE}
TITLE = {"moves": "Moves or mints value", "free": "Changes what a user pays or gets, with no limit", "runs-money": "Chooses code that users' money goes through",
         "stop-out": "Can stop a way out", "stop": "Can stop a user's call", "bounded": "Changes what a user pays or gets, within a limit",
         "switch": "Picks between the code's own paths in a user's call", "runs": "Chooses code that runs in a user's call",
         "figure": "A number the contract publishes", "open": "Not decided", "split": "Splits what the app itself earns",
         "receives": "Names who receives", "route": "Names where the app's own part goes", "gives-up": "Gives up a right",
         "holder": "Names who holds a key", "display": "Display only", "index": "Only picks a place", "unused": "Read by nobody"}
TEXT_TYPES = re.compile(r"^(string|bytes)( (memory|calldata|storage))?( ref| pointer)?$")
GRANTS = {"approve", "safeApprove", "forceApprove", "increaseAllowance", "safeIncreaseAllowance", "setApprovalForAll", "setOperator"}


def _rank(c):
    return ORDER.index(c)


def _worst(answers):
    """The answer of several together. "Not decided" stands above "partly": a line nobody followed may be a "no"."""
    for a in (NO, OPEN, PARTLY):
        if a in answers:
            return a
    return NONE


def _s(d):
    """A table read back from a file has words for keys: one way to ask."""
    return {str(k): v for k, v in (d or {}).items()}


def _pct(n, scale):
    x = n * 100.0 / scale
    return ("%.4f" % x).rstrip("0").rstrip(".") + "%"


def _num(n):
    if n is None:
        return "?"
    if abs(n) >= 10 ** 15 and n % 10 ** 12 == 0:
        e = len(str(abs(n))) - 1
        m = n / 10 ** e
        return (("%g" % m) + "e" + str(e)) if m != 1 else "1e" + str(e)
    return f"{n:,}"


class Powers:
    def __init__(self, index, dep):
        self.fo = fo = index.get("follow") or {}
        self.fns = index.get("functions") or {}
        self.values, self.sinks, self.names = _s(fo.get("values")), _s(fo.get("sinks")), _s(fo.get("names"))
        self.bases, self.who, self.direct = _s(fo.get("bases")), _s(fo.get("who")), _s(fo.get("direct"))
        self.owners = _s(fo.get("owners"))
        self.books = {str(k) for k in fo.get("books") or []}
        self.entries = {str(e["fn"]): e for e in (dep or {}).get("entries", [])}
        self.roles = (dep or {}).get("roles", [])
        # where people keep their own deposit: credited by the caller to itself, in a call that takes value from it
        self.deposits = {k for k, es in _s(fo.get("credits")).items()
                         if any((self.entries.get(str(e)) or {}).get("takes") or (self.entries.get(str(e)) or {}).get("flow") == "in" for e in es)}
        self.keyed = {k for k, v in self.values.items() if any(w["who"] in ("key", "unknown") for w in v["writers"])}
        self._cmp = {}
        for i, s in self.sinks.items():
            if s["k"] == "cmp":
                self._cmp.setdefault((s["fn"], s["line"]), []).append(s)

    # ── small readers ──
    def short(self, fid):
        f = self.fns.get(str(fid)) or {}
        return f.get("short") or f.get("name") or str(fid)

    def aud(self, fid):
        return self.who.get(str(fid), "anyone")

    def name(self, key):
        return self.names.get(str(key)) or (self.values.get(str(key)) or {}).get("name") or "a stored value"

    def role(self, s, r):
        return {tuple(a): (tuple(f) if isinstance(f, list) else f) for a, f in (s.get("roles") or {}).get(r, [])}

    def line(self, s, says=""):
        return {"file": s["file"], "line": s["line"], "text": s.get("text", ""), "says": says, "fn": s.get("fn")}

    def text_view(self, fid):
        f = self.fns.get(str(fid)) or {}
        rs = [r[0] if isinstance(r, (list, tuple)) else str(r) for r in f.get("returns") or []]
        return f.get("mutability") in ("view", "pure") and bool(rs) and all(TEXT_TYPES.match(t or "") for t in rs)

    def is_exit(self, fid):
        return (self.entries.get(str(fid)) or {}).get("flow") in ("out", "swap")

    def person(self, t, index=False):
        """Does this hold somebody who is not the app: the caller, an address the caller gives, the holder of an entry?
        An index is always read as what picks the place, so its form says nothing."""
        return any(a[0] in ("caller", "arg", "own") for a, f in t.items() if index or (f != "z" and f != "c"))

    # ── the limits a setter keeps ──
    def limits(self, v, scale=None):
        """(lowest, highest, the words, the lines, whether every writer keeps an upper limit that no key can move)."""
        los, his, lines, firm, moved = [], [], [], True, []
        ws = [w for w in v["writers"] if w["how"] != "const"]
        for w in ws:
            lo = hi = None
            for op, n, other, text, file, line in w.get("checked") or []:
                lines.append({"file": file, "line": line, "text": text, "unread": True,
                              "says": f"the setter checks what it is given (`{text}`), and the stored value is worked out from that and from other "
                                      "values: what the check leaves of the stored value was not followed"})
            for op, n, other, text, file, line in w.get("bounds") or []:
                if op == "?":
                    lines.append({"file": file, "line": line, "text": text, "unread": True,
                                  "says": f"the setter refuses some values through `{text}`, a check this reader could not read as a number"})
                    continue
                if op == "@":
                    lines.append({"file": file, "line": line, "text": text, "unread": True,
                                  "says": f"the setter checks a field of a struct kept in memory (`{text}`), which can be given another value after "
                                          "the check: whether the value stored is the value checked was not followed"})
                    continue
                if op == "~":
                    lines.append({"file": file, "line": line, "text": text, "unread": True,
                                  "says": f"the setter checks a part of what it is given (`{text}`), and whether that part is the value stored "
                                          "here was not followed"})
                    continue
                if other is not None and n is None:
                    o = tuple(other)
                    if op in ("<=", "<") and o[0] == "s":
                        if str(o[1]) in self.keyed:
                            moved.append({"file": file, "line": line, "text": text, "says": f"the limit is `{self.name(o[1])}`, a stored value a key can move"})
                        else:
                            lines.append({"file": file, "line": line, "text": text, "says": f"kept at most `{self.name(o[1])}`, a stored value no key writes"})
                    continue
                if n is None:
                    continue
                if op in (">=", ">"):
                    lo = n + (op == ">") if lo is None else max(lo, n + (op == ">"))
                    lines.append({"file": file, "line": line, "text": text, "says": "the lowest value the setter takes"})
                elif op in ("<=", "<"):
                    hi = n - (op == "<") if hi is None else min(hi, n - (op == "<"))
                    lines.append({"file": file, "line": line, "text": text, "says": "the highest value the setter takes"})
            if w["how"] != "arg" or hi is None or not w.get("exact", True):
                firm = False                           # a limit on what is ADDED at each call is no limit on the sum
            los.append(lo)
            his.append(hi)
        lo = None if not los or any(x is None for x in los) else min(los)
        hi = None if not his or any(x is None for x in his) else max(his)
        firm = firm and bool(ws) and hi is not None
        show = (lambda n: _pct(n, scale)) if scale else _num
        if lo is not None and hi is not None:
            words = f"between {show(lo)} and {show(hi)}" if lo != hi else f"always {show(lo)}"
        elif hi is not None:
            words = f"at most {show(hi)}"
        elif lo is not None:
            words = f"at least {show(lo)}, with no upper limit"
        else:
            words = ""
        seen, uniq = set(), []
        for l in lines + moved:
            k = (l["file"], l["line"], l["says"])
            if k not in seen:
                seen.add(k)
                uniq.append(l)
        return lo, hi, words, uniq, firm, bool(moved)

    def excluded(self, v, zero, this):
        """Do all the writers refuse these values (the zero address, the contract itself)? The lines that say so."""
        lines = []
        for w in v["writers"]:
            if w["how"] == "const":
                return None
            got_zero = got_this = False
            for op, n, other, text, file, line in w.get("bounds") or []:
                if op == "!=" and n == 0:
                    got_zero = True
                    lines.append({"file": file, "line": line, "text": text, "says": "the setter refuses the zero address"})
                if op == "!=" and other is not None and tuple(other) == ("this",):
                    got_this = True
                    lines.append({"file": file, "line": line, "text": text, "says": "the setter refuses the contract itself"})
            if (zero and not got_zero) or (this and not got_this) or w["how"] != "arg":
                return None
        return lines

    # ── one value: every line that reads it, as what it does there ──
    def hits(self, key, scope):
        """`scope(fid)`: is this entry point one of the calls we ask about (other people's calls)?"""
        v = self.values[key]
        me = ("s", int(key))
        out, own_calls = [], []
        one_way = bool(v["writers"]) and all(w["how"] == "const" for w in v["writers"])

        def hit(cls, s, says, **more):
            out.append(dict({"cls": cls, "line": self.line(s, says), "sink": s}, **more))

        seen = set()
        is_address = bool(re.match(r"^(address|contract )", v.get("type") or ""))
        last = re.sub(r"^(mapping\(.*?=> )+", "", v.get("type") or "").rstrip(")").strip()
        is_number = bool(re.match(r"^u?int\d*$", last))
        for u in v["uses"]:
            s = self.sinks.get(str(u["sink"]))
            if not s:
                continue
            via, through = u.get("via"), bool(u.get("switch"))
            form = u["form"] if not isinstance(u["form"], list) else tuple(u["form"])
            if form == "z":
                continue
            if through:
                form = "c"
            elif via is not None and isinstance(form, tuple):
                form = "~"
            role, k = u["role"], s["k"]
            sig = (u["sink"], role, form if not isinstance(form, tuple) else form[0], via is not None, bool(u.get("made")))
            if sig in seen:
                continue
            seen.add(sig)
            ents = [e for e in s.get("entries") or []]
            theirs = [e for e in ents if scope(e)]
            where = "" if via is None else f", through `{self.name(via)}`" + (" which it switches" if through else "")
            names = ", ".join(f"`{self.short(e)}`" for e in theirs[:3]) + (f" and {len(theirs) - 3} more" if len(theirs) > 3 else "")
            if k == "cmp":
                other = self.role(s, "b" if role == "a" else "a")
                if role in ("a", "b") and form == "=" and other.get(("caller",)) == "=" and via is None:
                    hit("holder", s, "is compared with the caller: it names who may make this call", guards=ents)
                continue
            if k == "lost":
                hit("open", s, f"{s.get('why', 'a step this reader does not follow')}{where}")
                continue
            if not theirs:
                if k == "gate" and role == "cond":
                    cond = self.role(s, "cond")
                    if ("caller",) in cond and via is None:
                        hit("holder", s, "is read for the caller: it names who may make this call", guards=ents)
                    else:
                        own_calls.append(s)
                continue
            if k == "answer":
                ty = (s.get("type") or "").strip()
                if all(self.text_view(e) for e in theirs) or TEXT_TYPES.match(ty):
                    hit("display", s, f"a view hands it back as text or bytes{where}")
                elif re.match(r"^u?int\d*(\[\d*\])*( memory| calldata)?$", ty) and is_number:
                    hit("figure", s, f"the view `{self.short(s['fn'])}` hands it back as a number{where}", plain=(form == "=" and via is None))
                else:
                    hit("display", s, f"the view `{self.short(s['fn'])}` hands it back to whoever asks (an address, a flag, a record){where}", shown=True)
                continue
            if all(self.text_view(e) for e in theirs):
                hit("display", s, f"read inside a view that hands back text{where}")
                continue
            if k == "gate":
                if role == "taken" and form == "=" and not u.get("made") and theirs:
                    outs = [e for e in theirs if self.is_exit(e)]
                    hit("stop-out" if outs else "stop", s, f"is the amount taken out of a stored number inside {names}{where} (`{s.get('cond') or ''}`), and the "
                                                           "compiler refuses the call when it is more than that number holds", stops=theirs, outs=outs)
                    continue
                if role not in ("cond", "ctrl"):
                    continue
                cond = self.role(s, "cond")
                mine = [c for c in self._cmp.get((s["fn"], s["line"]), []) if self.role(c, "a").get(me) == "=" or self.role(c, "b").get(me) == "="]
                if role == "cond" and via is None and any(self.role(c, "b" if self.role(c, "a").get(me) == "=" else "a").get(("caller",)) == "=" for c in mine):
                    continue                           # the comparison with the caller: said as who holds the key
                if role == "cond" and s.get("eq") and via is None:
                    pairs = [c for c in self._cmp.get((s["fn"], s["line"]), []) if self.role(c, "a").get(me) == "=" or self.role(c, "b").get(me) == "="]
                    zero = any(c.get("bz") if self.role(c, "a").get(me) == "=" else c.get("az") for c in pairs)
                    this = any(("this",) in (self.role(c, "b") if self.role(c, "a").get(me) == "=" else self.role(c, "a")) for c in pairs)
                    plain = pairs and all(c.get("fires") == "eq" and not [a for a in (self.role(c, "b") if self.role(c, "a").get(me) == "=" else self.role(c, "a")) if a != ("this",)]
                                          for c in pairs)
                    ex = self.excluded(v, zero, this) if plain else None
                    if ex is not None:
                        hit("receives", s, "refuses only the " + " and ".join(["zero address"] * zero + ["contract itself"] * this) + ", which the setter never stores",
                            proof=ex, quiet=True)
                        continue
                outs = [e for e in theirs if self.is_exit(e)]
                if role == "cond" and form != "c" and is_address and not mine:
                    hit("runs", s, f"what the contract at this address answers is in the condition of a refusal inside {names}{where}: a failure or a wrong answer "
                                   "by that contract stops the call, and nothing catches it")
                elif role == "ctrl" or form == "c":
                    hit("switch", s, f"decides whether a path that holds a refusal runs, inside {names}{where}")
                elif via is not None and u.get("made"):
                    # neither the value nor a copy of it stands here: a place that holds an amount worked out from it does. Whether
                    # any value its setter can store makes this line refuse was not followed, and nobody says it can
                    what = "what an amount is taken out of" if s.get("sub") else f"in the condition of a refusal (`{s.get('cond') or s.get('text') or ''}`)"
                    hit("open", s, f"what `{self.name(via)}` holds is worked out from it, and `{self.name(via)}` is {what} inside {names}: whether a value "
                                   "its setter can store makes that line refuse was not followed", stops=theirs, outs=outs)
                elif s.get("sub"):
                    # a taking fails when the number was lowered. A setter that can only ADD to it cannot make one fail: what it
                    # adds is what the holder of that row can take more of
                    ws = [w for w in v["writers"] if w["who"] not in ("anyone", "deploy", "self")]
                    if not ws or any(w.get("op") != "add" for w in ws):
                        hit("stop-out" if outs else "stop", s, f"is what an amount is taken out of inside {names}{where}, and the compiler refuses the call when "
                                                               "more is taken than it holds", stops=theirs, outs=outs)
                    elif outs and any(w["how"] == "arg" or w.get("args") for w in ws):
                        hit("moves", s, f"is what an amount is taken out of inside {names}{where}; its setter can only add to it, by an amount it chooses, and "
                                        "whoever holds the entry it adds to can take that much more out")
                    else:
                        hit("open", s, f"is what an amount is taken out of inside {names}{where}; its setter can only add to it, by an amount the code works "
                                       "out, and whoever holds the entry it adds to can take that much more: where that amount comes from was not followed")
                elif s.get("direct") is None or (int(key) if via is None else int(via)) in s["direct"]:
                    hit("stop-out" if outs else "stop", s, f"is in the condition of a refusal inside {names}{where}", stops=theirs, outs=outs)
                else:
                    # the value itself does not stand in the condition: an amount worked out from it, by other lines, does. Whether
                    # any value its setter can store makes that line refuse was not followed, and nobody says it can
                    hit("open", s, f"{'an amount worked out from it' if is_number else 'a value handed on from it'} is compared in a refusal inside {names}{where} "
                                   f"(`{s.get('cond') or s.get('text') or ''}`): "
                                   "whether a value its setter can store makes that line refuse was not followed", stops=theirs, outs=outs)
                continue
            if k in ("pay", "pull"):
                to = self.role(s, "to" if k == "pay" else "from")
                amount = self.role(s, "amount")
                somebody = self.person(to)
                if role in ("to", "from") and form == "=":
                    if k == "pull":
                        hit("runs", s, f"names the address value is taken from inside {names}: if that address refuses, the call fails{where}")
                    elif s.get("how") == "coin" and not s.get("try"):
                        hit("runs", s, f"receives the native coin inside {names}: its own code runs there, and a refusal by it stops the call{where}")
                    else:
                        hit("receives", s, f"receives what this line sends inside {names}{where}" + ("; a failure of the send is caught" if s.get("try") else ""),
                            amount=amount)
                elif role == "target" and form in ("=", "~"):
                    hit("runs-money" if somebody else "runs", s, f"names the token contract whose code moves value inside {names}{where}"
                        + ("; users are paid or charged through it" if somebody else "") + ("; a failure is caught" if s.get("try") else ""))
                elif role in ("amount", "value"):
                    self.amount(v, key, s, form, somebody, names, where, hit, via)
                elif role == "ctrl" and somebody:
                    hit("switch", s, f"decides whether this payment of a user is made, inside {names}{where}")
                continue
            if k == "write":
                keys = self.role(s, "keys")
                somebody = keys.get(("caller",)) == "=" or str(s.get("key")) in self.books
                pile = s.get("how") in ("add", "sub")
                if role == "keys":
                    if pile:
                        hit("route", s, f"names which entry of `{s.get('name')}` an amount is put on or taken off{where}")
                    continue
                val = self.role(s, "value")
                if role == "value" and isinstance(form, tuple):
                    if somebody:
                        self.amount(v, key, s, form, True, names, where, hit, via, booked=True)
                    else:
                        hit("split", s, f"a part worked out with it is put on `{s.get('name')}`{where}", form=form)
                elif form == "c" or role == "ctrl":
                    if somebody:
                        hit("switch", s, f"decides which value is booked for a user in `{s.get('name')}`, inside {names}{where}")
                    elif pile and (keys.get(me) or any(isinstance(f, tuple) for f in val.values())):
                        hit("route", s, f"decides whether a part of the app's own goes on `{s.get('name')}`{where}")
                    elif pile:
                        hit("switch", s, f"decides whether an amount goes on `{s.get('name')}`, which the code reads again, inside {names}{where}")
                elif role == "value" and somebody and pile:
                    self.amount(v, key, s, form, True, names, where, hit, via, booked=True)
                continue
            if k in ("delegate", "create"):
                if role == "target" and form != "c":
                    hit("moves", s, f"names code that runs with the contract's own storage and balance inside {names}{where}")
                continue
            if k == "extcall":
                if role == "target" and form in ("=", "~"):
                    if all((self.fns.get(str(e)) or {}).get("mutability") in ("view", "pure") for e in theirs):
                        hit("display", s, f"the contract at this address is called only inside views ({names}), which change nothing{where}", shown=True)
                    elif s.get("view"):
                        hit("runs", s, f"names a contract whose answer the code uses inside {names}{where}: what is done with that answer is not followed past this line"
                            + ("; a failure of the call is caught" if s.get("try") else ""))
                    else:
                        gives = bool(self.role(s, "value"))
                        hit("runs-money" if gives and not s.get("try") else "runs", s, f"names a contract whose code runs inside {names}{where}"
                            + ("; a failure of that code is caught, so it cannot stop the call" if s.get("try") else "; a refusal by that code stops the call")
                            + ("; the native coin is sent with the call" if gives else ""), caught=bool(s.get("try")))
                elif role in ("addr", "args", "num") and form not in ("c",):
                    at = ("s", int(via if via is not None else key))
                    if role == "args" and (at in self.role(s, "num") or at in self.role(s, "addr")):
                        continue                       # said once, as the number or the address it is handed as
                    if self.role(s, "target").get(at) in ("=", "~"):
                        continue                       # handed to the contract this same value names: said as the code that runs
                    if s.get("name") in GRANTS and role in ("addr", "args"):
                        hit("moves", s, f"is given leave to take tokens of the contract (`{s.get('name')}`) inside {names}{where}")
                    elif not s.get("ours") and not s.get("view") and not self.covered(s) and role == "num" and isinstance(form, tuple) \
                            and not self.person(self.role(s, "addr")):
                        hit("split", s, f"a part worked out with it is handed to `{s.get('name')}` of another contract, for an address of the app{where}", form=form)
                    elif not s.get("ours") and not s.get("view") and not self.covered(s) and role == "num" and self.person(self.role(s, "addr")):
                        self.amount(v, key, s, form, True, names, where, hit, via)
                    elif not s.get("ours") and not s.get("view") and not self.covered(s):
                        hit("open", s, f"it is handed to `{s.get('name') or 'a call'}` of another contract inside {names}{where}: what that contract does with it is outside this code"
                            + ("; a failure of that call is caught, so it cannot stop the user's call" if s.get("try") else "; nothing catches a failure of that call"))
                continue
        return out, own_calls, one_way

    def covered(self, s):
        """Is this call to another contract a movement of value this reader already placed (a transfer, a mint)?"""
        return (s["fn"], s["line"]) in self._moves

    def amount(self, v, key, s, form, somebody, names, where, hit, via, booked=False):
        what = f"what is booked for a user in `{s.get('name')}`" if booked else ("what a user is paid" if s["k"] == "pay" else "what a user is charged")
        if not somebody:
            if isinstance(form, tuple):
                hit("split", s, f"a part worked out with it goes to an address or a pile of the app{where}", form=form)
            return
        if form == "c":
            hit("switch", s, f"decides which amount applies to {what}, inside {names}{where}")
            return
        if re.match(r"^(address|contract )", v.get("type") or ""):
            hit("runs", s, f"{what} is worked out from what the contract at this address answers, inside {names}{where}")
            return
        scale = None
        if isinstance(form, tuple):
            scale = (self.bases.get(str(form[1])) or {}).get("scale")
        lo, hi, words, lines, firm, moved = self.limits(v, scale)
        if isinstance(form, tuple) and scale and firm and hi <= scale:
            b = self.bases.get(str(form[1])) or {}
            share = "that share" if form[0] == "Part" else "what is left after that share"
            hit("bounded", s, f"{what} is {share} of `{b.get('text', 'an amount')}`, a share the setter keeps {words}{where}", proof=lines, bound=words, scale=scale)
        elif firm:
            hit("bounded", s, f"{what} is worked out from it; the setter keeps it {words}{where}", proof=lines, bound=words)
        elif not moved and any(l.get("unread") for l in lines):
            # a limit that was not read is neither "within a limit" nor "no limit": not decided, at the line of that check
            u = next(l for l in lines if l.get("unread"))
            hit("open", dict(s, file=u["file"], line=u["line"], text=u["text"]), f"{what} is worked out from it; {u['says']}", proof=lines)
        else:
            why = "its limit is a stored value the same kind of key can move" if moved else "the setter keeps no upper limit on it"
            hit("free", s, f"{what} is worked out from it, and {why}{where}", proof=lines)

    # ── one value: its answer ──
    def judge(self, key, scope, by):
        v = self.values[key]
        hits, own_calls, one_way = self.hits(key, scope)
        stuck = [h for h in hits if h["cls"] == "open"]
        if v.get("cut"):
            stuck.append({"cls": "open", "line": {"file": v["writers"][0]["file"], "line": v["writers"][0]["line"], "text": v["writers"][0]["text"],
                                                  "says": "this value is read in more places than this reader lists: the rest was not classed"}})
        for x in v.get("left") or []:
            s = self.sinks.get(str(x["sink"]))
            if s:
                stuck.append({"cls": "open", "line": self.line(s, f"a value it switches decides this write to `{self.name(x['to'])}` in turn: a second switch is not followed")})
        if v.get("soft"):
            stuck.append({"cls": "open", "line": {"file": v["writers"][0]["file"], "line": v["writers"][0]["line"], "text": v["writers"][0]["text"],
                                                  "says": "this value is kept at a place the code works out by itself: every place that reads it may not have been found"}})
        figures = [h for h in hits if h["cls"] == "figure"]
        others = [h for h in hits if h["cls"] not in ("figure", "display") and not h.get("quiet")] + own_calls
        if figures and others:
            hits = [h for h in hits if h["cls"] != "figure"]          # the code reads it: the view only shows what the code uses
            shown = figures[:2]
        else:
            shown = []
        splits = [h for h in hits if h["cls"] == "split"]
        if splits and not [h for h in hits if _rank(h["cls"]) < _rank("open")]:
            self.split_words(v, splits)
        if not stuck and all(h["cls"] == "display" for h in hits):
            if own_calls and one_way:
                s = own_calls[0]
                hits = [{"cls": "gives-up", "line": self.line(s, "once it is set, this call of the key refuses for good"), "sink": s,
                         "stops": sorted({e for o in own_calls for e in o.get("entries") or []})}] + hits
            elif own_calls:
                hits = [{"cls": "gives-up", "line": self.line(own_calls[0], "it is read only as a condition on the key's own calls"), "sink": own_calls[0], "weak": True}] + hits
        cls = min([h["cls"] for h in hits] + [h["cls"] for h in stuck], key=_rank) if hits or stuck else "unused"
        named = any(w["how"] == "arg" or (w["how"] == "worked" and w.get("args")) for w in v["writers"])
        last = re.sub(r"^(mapping\(.*?=> )+", "", v.get("type") or "").rstrip(")").strip()
        number = bool(re.match(r"^u?int\d*$", last))
        if cls == "unused" and v["uses"] and not (v.get("public") and named and number):
            cls = "index"
        elif cls == "unused" and v.get("public") and named:
            w = v["writers"][0]
            cls = "figure" if number else "display"
            hits = [{"cls": cls, "line": {"file": w["file"], "line": w["line"], "text": w["text"], "fn": w["fn"],
                                          "says": "no line of the code reads it, and its own public reader hands it out"
                                                  + (" as a number" if number else " as text" if TEXT_TYPES.match(last) else " to whoever asks (an address, a flag, a record)")}}]
        if stuck and _rank(cls) >= _rank("open"):
            cls = "open"
        best = [h for h in hits + stuck if h["cls"] == cls]
        lines, seen = [], set()
        for h in best + [h for h in hits + stuck if h["cls"] != cls]:
            for l in [h["line"]] + list(h.get("proof") or []):
                k = (l["file"], l["line"], l["says"])
                if k not in seen and len(lines) < 14:
                    seen.add(k)
                    lines.append(dict(l, cls=h["cls"]))
        once = bool(v["writers"]) and all((self.entries.get(str(w["entry"])) or {}).get("once") for w in v["writers"])
        says = self.sentence(v, cls, best, hits, once, one_way)
        answer = ANSWER[cls]
        if stuck and answer != NO:
            # a line that was not followed may be worse than everything that was: nothing milder than "no" is concluded
            answer = OPEN
            if cls != "open":
                l = stuck[0]["line"]
                says = f"Not decided for `{v['name']}`: {l['says']} (line {l['line']} of `{l['file']}`). What was followed: {says}"
        return {"id": key, "name": v["name"], "type": v.get("type", ""), "by": by, "cls": cls, "answer": answer, "title": TITLE[cls],
                "stuck": [h["line"] for h in stuck][:6],
                "says": says, "once": once, "lines": lines,
                "also": sorted({h["cls"] for h in hits if h["cls"] != cls and not h.get("quiet")}, key=_rank),
                "shown": [h["line"] for h in shown],
                "guards": sorted({e for h in hits if h["cls"] == "holder" for e in h.get("guards") or []}),
                "stops": sorted({e for h in hits for e in h.get("stops") or []}), "outs": sorted({e for h in hits for e in h.get("outs") or []}),
                "writers": [{"entry": w["entry"], "short": self.short(w["entry"]), "file": w["file"], "line": w["line"], "text": w["text"], "who": w["who"],
                             "how": w["how"], "const": w.get("const", "")} for w in v["writers"]],
                "bound": next((h.get("bound") for h in best if h.get("bound")), ""), "reads": len(v["uses"]),
                "touches": self.touched(hits)}

    def touched(self, hits):
        """The lines where this value is in an amount of a user, with the stored places that amount is worked out from."""
        out = []
        for h in hits:
            s = h.get("sink")
            if not s or h["cls"] not in ("free", "bounded", "switch", "moves", "runs-money"):
                continue
            held = set()
            for r in ("amount", "value"):
                held |= {str(a[1]) for a, f in self.role(s, r).items() if a[0] == "s" and f not in ("z", "c")}
            out.append({"file": s["file"], "line": s["line"], "from": sorted(held & self.deposits)})
        return out

    def split_words(self, v, splits):
        """The split of an amount between two places of the app: the limits, and whether the amount itself is in a key's hands."""
        for h in splits:
            form = h.get("form")
            b = self.bases.get(str(form[1])) if form else None
            if not b:
                continue
            lo, hi, words, lines, firm, moved = self.limits(v, b.get("scale"))
            held = sorted({self.name(a[1]) for a, f in [(tuple(a), f) for a, f in b.get("taint") or []] if a[0] == "s" and str(a[1]) in self.keyed and f not in ("z", "c")})
            size = f"the amount split, `{b.get('text')}`, holds no value a key writes: its size is not in a key's hands" if not held \
                else f"the amount split, `{b.get('text')}`, holds {', '.join('`' + x + '`' for x in held)}, which a key writes too"
            h["line"]["says"] += f"; {('the setter keeps the share ' + words) if words else 'no limit on the share was read'}; {size}"
            h["proof"] = lines
            h["bound"] = words

    def sentence(self, v, cls, best, hits, once, one_way):
        n = f"`{v['name']}`"
        first = best[0]["line"]["says"] if best else ""
        pre = "Set once, then fixed: " if once else ""
        if cls == "unused":
            return f"{pre}{n} is written and no line of the code reads it: it changes nothing for anybody."
        if cls == "index":
            return f"{pre}{n} is read only to pick which entry a call writes or reads, or inside the key's own calls: no payment, no refusal and no call of a user is worked out from it."
        if cls == "display" and "no line of the code reads it" in first:
            return f"{pre}{n}: {first}. It changes nothing the code does."
        if cls == "display":
            return f"{pre}{n} is read only by views that hand back text or bytes (a name, a picture, a description): it changes what is shown and nothing else."
        if cls == "holder":
            g = sorted({self.short(e) for h in best for e in h.get("guards") or []})
            many = (v.get("type") or "").startswith("mapping")
            return f"{pre}{n} names who holds a key: the {'addresses' if many else 'address'} stored there alone can call {self.listed(g)}. What that key can do is the sum of what those calls can do."
        if cls == "gives-up":
            g = sorted({self.short(e) for h in best for e in h.get("stops") or []})
            if best and best[0].get("weak"):
                return f"{pre}{n} is read only inside calls of the key itself, as a condition on them: by itself it changes nothing for anybody else. What those calls set is judged at the values they write."
            return f"{pre}{n} can only be switched one way, and it then closes {self.listed(g) or 'a call of the key'} for good: the key gives a right up."
        if cls == "split":
            return f"{pre}{n} divides an amount between places of the app itself, and no payment of a user holds it: {first}."
        if cls == "receives":
            a = [h for h in best if not h.get("quiet")] or best
            return f"{pre}{n} names an address that receives what the code sends there; no amount is worked out from it and its code is not called: {a[0]['line']['says']}."
        if cls == "route":
            return f"{pre}{n} names which of the app's own piles an amount goes to: {first}."
        if cls == "open":
            return f"{pre}Not decided for {n}: {first} (line {best[0]['line']['line']} of `{best[0]['line']['file']}`)." if best else f"Not decided for {n}."
        if cls == "figure":
            return f"{pre}{n} is not read by the code itself; {first}. Whatever pays on that figure outside this code follows the key."
        if cls in ("stop", "stop-out"):
            g = sorted({self.short(e) for h in best for e in h.get("stops") or []})
            o = sorted({self.short(e) for h in best for e in h.get("outs") or []})
            return f"{pre}{n} can make {self.listed(g)} refuse" + (f"; {self.listed(o)} pay{'s' if len(o) == 1 else ''} people out, so value can be held in" if o else "; none of them pays a user out") + f": {first}."
        if cls == "bounded":
            return f"{pre}{n} changes what a user pays or gets, within a limit the code checks: {first}."
        if cls == "free":
            return f"{pre}{n} changes what a user pays or gets, and nothing in the code limits it: {first}."
        if cls == "switch":
            return f"{pre}{n} picks between paths the code itself defines, inside calls users make: {first}."
        if cls == "runs":
            return f"{pre}{n} chooses code that runs inside calls users make: {first}."
        if cls == "runs-money":
            return f"{pre}{n} chooses code that users' money goes through: {first}."
        if cls == "moves":
            return f"{pre}{n}: {first}."
        return first

    @staticmethod
    def listed(names, limit=5):
        names = [f"`{x}`" for x in names]
        if not names:
            return ""
        more = len(names) - limit
        names = names[:limit]
        return (", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else names[0]) + (f" and {more} more" if more > 0 else "")

    # ── what a key-only call does by itself ──
    def does(self, fid):
        out = []
        for i in self.direct.get(str(fid), []):
            s = self.sinks.get(str(i))
            if not s:
                continue
            if s["k"] == "lost":
                out.append({"cls": "open", "line": self.line(s, f"this key-only call {s.get('why', 'does a step this reader does not follow')}: what it changes is not known")})
            elif s["k"] == "write":
                out.append({"cls": "moves", "line": self.line(s, f"books an amount the caller of this key-only call names, for an address it names, on `{s.get('name')}`")})
            elif s["k"] == "pay":
                to = self.role(s, "to")
                if s.get("how") == "mint" and not (("this",) in to and len(to) == 1):
                    out.append({"cls": "moves", "line": self.line(s, "creates new units of a token, for an address the caller of this key-only call decides or for itself")})
                elif any(a[0] in ("caller", "arg") for a in to):
                    out.append({"cls": "moves", "line": self.line(s, "sends value to the caller of this key-only call, or to an address it names")})
                elif not (("this",) in to and len(to) == 1):
                    out.append({"cls": "moves", "line": self.line(s, "sends value out of the contract in a call only the key can make, to an address kept in storage or fixed "
                                                                     "in the code: nothing shows that the amount is the app's own")})
            elif s["k"] == "pull":
                frm = self.role(s, "from")
                if any(a[0] == "arg" for a in frm):
                    out.append({"cls": "moves", "line": self.line(s, "takes value from an address the caller of this key-only call names")})
            elif s["k"] == "delegate":
                if any(a[0] in ("arg", "caller") for a in self.role(s, "target")):
                    out.append({"cls": "moves", "line": self.line(s, "runs code the caller names with the contract's own storage and balance")})
            elif s["k"] == "extcall":
                if any(a[0] == "arg" and f == "=" for a, f in self.role(s, "target").items()):
                    out.append({"cls": "moves", "line": self.line(s, "calls a contract the caller of this key-only call names, in the contract's own name")})
        return out

    # ── everything ──
    def run(self):
        fo = self.fo
        if not fo or not self.values and not fo.get("who"):
            return {"ok": False, "why": "the values of this project were not followed", "values": [], "keys": [], "users": [], "lost": []}
        self._moves = {(o["fn"], o["line"]) for o in self.sinks.values() if o["k"] in ("pay", "pull")}
        ok = bool(fo.get("ok", True))
        key_entries = {f for f, w in self.who.items() if w in ("key", "unknown")}
        theirs = lambda e: self.aud(e) in USERS
        judged = {}
        for key, v in self.values.items():
            if key in self.keyed:
                judged[key] = self.judge(key, theirs, "key")
        # the keys: what each can do is what the values its calls write can do, and what those calls do by themselves
        writes = {}
        for key, j in judged.items():
            for w in j["writers"]:
                if w["who"] in ("key", "unknown"):
                    writes.setdefault(str(w["entry"]), set()).add(key)
        guards = {}                                    # an entry point -> the values that name who may call it
        for key, j in judged.items():
            for e in j["guards"]:
                guards.setdefault(str(e), set()).add(key)

        def of_entries(es, seen):
            vals, acts = set(), []
            for e in es:
                e = str(e)
                acts += [dict(a, entry=e) for a in self.does(e)]
                for k in writes.get(e, ()):
                    if k in seen:
                        continue
                    seen.add(k)
                    vals.add(k)
                    if judged[k]["cls"] == "holder":         # a key that names another key has that key's powers too
                        v2, a2 = of_entries(judged[k]["guards"], seen)
                        vals |= v2
                        acts += a2
            return vals, acts

        keys = []
        for r in self.roles:
            if r.get("kind") not in ("key", "unknown"):
                continue
            vals, acts = of_entries(r.get("entries") or [], set())
            once = {}
            for a in acts:                             # one line, said once
                once.setdefault((a["line"]["file"], a["line"]["line"], a["line"]["says"]), a)
            acts = sorted(once.values(), key=lambda a: (_rank(a["cls"]), a["line"]["file"], a["line"]["line"]))
            classes = [judged[k]["cls"] for k in vals] + [a["cls"] for a in acts]
            real = [c for c in classes if c != "holder"]
            cls = min(real, key=_rank) if real else ("holder" if classes else "unused")
            answers = [judged[k]["answer"] for k in vals if judged[k]["cls"] != "holder"] + [ANSWER[a["cls"]] for a in acts]
            keys.append({**{k_: r[k_] for k_ in ("why", "list", "filled") if r.get(k_)},
                         "who": r.get("who"), "kind": r.get("kind"), "entries": [self.short(e) for e in r.get("entries") or []],
                         "cls": cls, "answer": _worst(answers), "title": TITLE[cls], "values": sorted(vals, key=lambda k: (_rank(judged[k]["cls"]), judged[k]["name"])),
                         "acts": acts[:8]})
        users = self.users(judged)
        rated = [k["cls"] for k in keys] + [u["cls"] for u in users if u.get("project")]
        worst = min(rated, key=_rank) if rated else "unused"
        return {"ok": ok, "why": "" if ok else (fo.get("why") or "this project is larger than this reader follows: nothing is concluded"),
                "values": sorted(judged.values(), key=lambda j: (_rank(j["cls"]), j["name"])), "keys": keys, "users": users,
                "worst": worst, "answer": _worst([k["answer"] for k in keys] + [u["answer"] for u in users if u.get("project")]) if ok else OPEN, "lost": (fo.get("lost") or [])[:60], "count": fo.get("count") or {}}

    # ── between users ──
    def users(self, judged):
        """The values the holder of one entry among many can set: no power of the project. For each family of entries
        (a pool somebody opened, a lock, a position): can other people put value under it, and if they can, what the
        holder's settings can do to them."""
        fam = {}
        for fid, e in self.entries.items():
            if e.get("who") == "own" and e.get("mutating"):
                fam.setdefault((e.get("short") or "").split(".")[0] + ": " + (e.get("own") or ["its holder"])[0], set()).add(fid)
        if not fam:
            return []
        of = {f: n for n, fs in fam.items() for f in fs}
        out = []
        for label, mine in sorted(fam.items()):
            settings = []
            for key, v in self.values.items():
                if key in self.keyed:
                    continue
                ws = [w for w in v["writers"] if w["who"] == "own" and str(w["entry"]) in mine]
                if not ws:
                    continue
                plain = []
                for w in ws:
                    e = self.entries.get(str(w["entry"])) or {}
                    moves = e.get("pays") or e.get("takes") or e.get("flow")
                    if not moves and (w["how"] in ("arg", "const") or (w["how"] == "worked" and w.get("args"))):
                        plain.append(w)                # what the holder sets in a call that moves no value: a setting
                if plain:
                    settings.append(key)
            if not settings:
                continue
            others = lambda e, mine=mine: self.aud(e) in USERS and str(e) not in mine
            items, joined = [], set()
            for key in settings:
                j = self.judge(key, others, "own")
                v = self.values[key]
                for u in v["uses"]:
                    s = self.sinks.get(str(u["sink"]))
                    if not s or u["form"] == "z" or s["k"] in ("answer", "cmp"):
                        continue
                    for e in s.get("entries") or []:
                        en = self.entries.get(str(e)) or {}
                        if others(e) and (en.get("takes") or en.get("pays") or en.get("flow")):
                            joined.add(self.short(e))
                items.append(j)
            setters = sorted({w["short"] for j in items for w in j["writers"] if str(w["entry"]) in mine})
            made, makers = self.made_by(mine)
            if made == "key":
                # only a key of the project opens such an entry: whoever holds one was named by the project
                theirs = lambda e: self.aud(e) in USERS
                again = [self.judge(key, theirs, "named") for key in settings]
                for j in again:
                    j["family"] = label
                worst = min([j["cls"] for j in again], key=_rank)
                out.append({"family": label, "joined": bool(joined), "by": sorted(joined), "setters": setters, "project": True, "makers": makers,
                            "items": sorted(again, key=lambda j: (_rank(j["cls"]), j["name"])), "names": [], "cls": worst, "answer": _worst([j["answer"] for j in again]),
                            "says": f"Only a key of the project can make somebody the holder of an entry `{label}` guards ({self.listed(makers)}): "
                                    f"what such a holder can do counts as a power of the project."})
                continue
            if not joined:
                out.append({"family": label, "joined": False, "by": [], "setters": setters, "items": [], "makers": makers,
                            "names": sorted(j["name"] for j in items),
                            "says": f"What {self.listed(setters)} set{'s' if len(setters) == 1 else ''} only concerns the holder: no call that another person makes "
                                    f"and that moves value reads it."})
                continue
            real = [j for j in items if j["answer"] != NONE]
            quiet = [j for j in items if j["answer"] == NONE]
            outs = sorted({self.short(e) for j in real for e in j["outs"]})
            stops = sorted({self.short(e) for j in real for e in j["stops"]})
            paid = [j for j in real if j["cls"] in ("free", "bounded", "switch", "moves", "runs-money")]
            exit_pay = [t for j in paid for t in j["touches"] if t["from"]]
            kept = sorted({self.name(k) for k in self.deposits})
            give = self.gives_up(mine)
            out.append({"family": label, "joined": True, "by": sorted(joined), "setters": setters, "makers": makers,
                        "items": sorted(real, key=lambda j: (_rank(j["cls"]), j["name"])),
                        "names": sorted(j["name"] for j in quiet),
                        "deposit": ("An amount worked out from a person's own deposit is also worked out from these settings: "
                                    + "; ".join(dict.fromkeys(f"line {t['line']} of `{t['file']}` (from {self.listed([self.name(k) for k in t['from']])})" for t in exit_pay[:3]))
                                    + ".") if exit_pay
                        else (f"No amount worked out from a person's own deposit (kept in {self.listed(kept)}) is worked out from these settings." if kept
                              else "No place where a person keeps a deposit of their own was recognised, so this is not decided here."),
                        "earned": ("; ".join(j["says"] for j in paid[:4])) if paid else "No payment to the people who joined is worked out from these settings.",
                        "wayOut": (f"The holder can make {self.listed(outs)} refuse: a way out can be held shut.") if outs
                        else ("No refusal on a way out reads these settings" + (f"; {self.listed(stops)} can be made to refuse, and none of them pays people out." if stops else ".")),
                        "giveUp": give,
                        "says": f"Other people's value depends on what the holder sets: {self.listed(sorted(joined))}, which other people call and which move value, "
                                f"read what {self.listed(setters)} set{'s' if len(setters) == 1 else ''}."})
        return out

    def held_by(self, mine):
        """The stored addresses the calls of this family compare with the caller: where its holder is kept."""
        return {k: o for k, o in self.owners.items() if any(str(e) in mine for e in o.get("guards") or [])}

    def made_by(self, mine):
        """Who can make somebody the holder of such an entry: anybody (then its holder is a user), or only a key of the
        project (then its holder was named by the project). (the word, the calls)"""
        made = [w for o in self.held_by(mine).values() for w in o.get("writes") or [] if str(w["entry"]) not in mine and w["who"] != "deploy"]
        if not made:
            return "", []
        names = sorted({self.short(w["entry"]) for w in made})
        if all(w["who"] in ("key", "unknown") for w in made):
            return "key", names
        return "anyone", names

    def gives_up(self, mine):
        """Can the holder close its own right for good: a call of the holder that stores a fixed value where the holder
        is read?"""
        for o in self.held_by(mine).values():
            for w in o.get("writes") or []:
                if str(w["entry"]) in mine and w["how"] == "const":
                    return f"Yes: `{self.short(w['entry'])}` stores a fixed value where the holder is read (line {w['line']} of `{w['file']}`)."
        return "No call was found by which the holder closes this right for good."


def run(index, dep):
    """The powers of every key of the project, and what users can do to each other. Kept in the index once worked out."""
    got = index.get("powers")
    if isinstance(got, dict) and got.get("values") is not None:
        return got
    try:
        out = Powers(index, dep).run()
    except RecursionError:
        out = {"ok": False, "why": "the calls of this project nest too deep for this reader", "values": [], "keys": [], "users": [], "lost": []}
    index["powers"] = out
    return out


def words(pw):
    """The answer to "what can a key do at most", in one paragraph: the strongest class among the keys of the project,
    what lowers it, and what was set aside as no power of the project."""
    vals = list(pw.get("values") or []) + [j for u in pw.get("users") or [] if u.get("project") for j in u.get("items") or []]
    acts = [a for k in pw.get("keys") or [] for a in k.get("acts") or []]
    classes = [v["cls"] for v in vals] + [a["cls"] for a in acts]
    real = [c for c in classes if c != "holder"]
    worst = min(real, key=_rank) if real else "holder"
    answer = {NO: "no", PARTLY: "partly", OPEN: "unknown", NONE: "yes"}[_worst([v["answer"] for v in vals if v["cls"] != "holder"] + [ANSWER[a["cls"]] for a in acts])]
    n = len(vals)
    head = f"Every stored value a key of the project can write was followed to the lines that read it ({n} value{'s' if n != 1 else ''})."
    by = {}
    for v in vals:
        by.setdefault(v["answer"], []).append(v)
    out = [head]
    moves = [a for a in acts if a["cls"] == "moves"]
    if moves:
        out.append("A call only a key can make " + "; ".join(dict.fromkeys(f"{a['line']['says']} (line {a['line']['line']} of `{a['line']['file']}`)" for a in moves[:3])) + ".")
    if by.get(NO):
        out.append(" ".join(v["says"] for v in by[NO][:3]) + (f" And {len(by[NO]) - 3} more." if len(by[NO]) > 3 else ""))
    if by.get(PARTLY):
        out.append(" ".join(v["says"] for v in by[PARTLY][:3]) + (f" And {len(by[PARTLY]) - 3} more." if len(by[PARTLY]) > 3 else ""))
    stuck = by.get(OPEN, []) + [{"says": a["line"]["says"].capitalize() + f" (line {a['line']['line']} of `{a['line']['file']}`)."} for a in acts if a["cls"] == "open"]
    if stuck:
        out.append(" ".join(v["says"] for v in stuck[:2]) + (f" And {len(stuck) - 2} more not decided." if len(stuck) > 2 else ""))
    quiet = by.get(NONE, [])
    if quiet:
        count = {}
        for v in quiet:
            count[v["title"].lower()] = count.get(v["title"].lower(), 0) + 1
        tail = ", ".join(f"{c} {t}" for t, c in sorted(count.items(), key=lambda x: -x[1]))
        if answer == "yes":
            out.append(f"None of them changes what a user pays or gets, makes a user's call refuse, or chooses code that runs in one: {tail}.")
        else:
            out.append(f"The other {len(quiet)} lower nothing: {tail}.")
    mine = [u for u in pw.get("users") or [] if not u.get("project")]
    if mine:
        k = sum(len(u.get("items") or []) + len(u.get("names") or []) for u in mine)
        out.append(f"{k} more setting{'s' if k != 1 else ''} can be written only by the holder of one entry among many (an entry anybody can open): "
                   "no power of the project, told under \"Between users\".")
    return {"answer": answer, "text": " ".join(out), "worst": worst}
