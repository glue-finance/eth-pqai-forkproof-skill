"""What each key can do, said from where its values go.

`follow.py` follows every stored value a key can write to the lines that read it. This module turns that into an answer a
person can read: for each value the strongest thing it can do to other people, the limits the code puts on it, and the
lines the answer rests on.

The classes, strongest first:

  moves      sends, mints or lets somebody take value                                         no
  free       changes what a user pays or gets, and no limit was read                          no
  runs-money chooses code that users' money goes through                                      no
  stop-out   can make a way out refuse                                                        no
  stop       can make another call of a user refuse                                           partly
  bounded    changes what a user pays or gets, within a limit the code checks                 partly
  runs       chooses code that runs inside a user's call                                      partly
  switch     picks between the code's own paths inside a user's call                          partly
  more       adds to what somebody holds, by an amount the key picks                          partly
  figure     is not read by the code, and a view publishes it as a number                     partly
  open       one step could not be followed: the line is given, and nothing is concluded      not decided
  split      divides what the app itself earns                                                none
  earned     takes out what one counter holds, which grows by a share of an amount alone      none
  receives   names who receives what the code sends there                                     none
  route      names which of the app's own piles an amount goes to                             none
  gives-up   can only close one of the key's own rights                                       none
  wired      puts the app together: works once, and only that address may make a call         none
  holder     names who holds a key: its powers are that key's                                 none by itself
  display    is read only by views that hand back text or an image                            none
  stands     is written by a key where a refusal reads it, and stops nobody                   none
  index      is read only to pick which entry a call writes or reads                           none
  unused     is read by nobody                                                                none

An answer "none" is given only when EVERY line that reads the value was followed and falls in a class of the last
group. One line that was not followed makes the answer "not decided", with that line.

A value the holder of one entry among many can write (a pool somebody opened, a lock, a position) is no power of the
project: it is told apart (`users`), with who can open such an entry and what other people's calls do with what its holder sets. Where
only a key or the deployment names the holders, it counts as a power of the project.

Nothing here knows a project by name.
"""
import re

import samekey

USERS = ("anyone", "own", "app", "outside", "self")
NO, PARTLY, OPEN, NONE = "no", "partly", "unknown", "none"
ORDER = ["moves", "free", "runs-money", "stop-out", "stop", "bounded", "runs", "switch", "more", "figure", "open",
         "split", "earned", "receives", "route", "gives-up", "wired", "holder", "display", "stands", "index", "unused"]
ANSWER = {"moves": NO, "free": NO, "runs-money": NO, "stop-out": NO, "stop": PARTLY, "bounded": PARTLY, "switch": PARTLY, "runs": PARTLY,
          "more": PARTLY, "figure": PARTLY, "open": OPEN, "split": NONE, "earned": NONE, "receives": NONE, "route": NONE, "gives-up": NONE, "wired": NONE, "holder": NONE,
          "display": NONE, "stands": NONE, "index": NONE, "unused": NONE}
TITLE = {"moves": "Moves or mints value", "free": "Changes what a user pays or gets, with no limit", "runs-money": "Chooses code that users' money goes through",
         "stop-out": "Can stop a way out", "stop": "Can stop a user's call", "bounded": "Changes what a user pays or gets, within a limit",
         "switch": "Picks between the code's own paths in a user's call", "runs": "Chooses code that runs in a user's call",
         "more": "Adds to what somebody holds", "figure": "A number the contract publishes", "open": "Not decided", "split": "Splits what the app itself earns", "earned": "Takes out what the app itself earned",
         "receives": "Names who receives", "route": "Names where the app's own part goes", "gives-up": "Gives up a right",
         "holder": "Names who holds a key", "wired": "Set by a step of the setup", "display": "Display only", "stands": "Written by a key, and stops nobody", "index": "Only picks a place", "unused": "Read by nobody"}
# the same class, said of what the holder of one entry can do: whose way out it is, the code of the call says, not this title
OWN_TITLE = {"stop-out": "Read in a refusal of a call that pays people", "stop": "Read in a refusal of another person's call"}
HOLDER_TYPE = re.compile(r"\b(address|contract [\w$.]+)( payable)?\)*$")
TEXT_TYPES = re.compile(r"^(string|bytes)( (memory|calldata|storage))?( ref| pointer)?$")
PLAIN = {"transfer", "transferFrom", "balanceOf", "totalSupply", "allowance", "approve", "ownerOf", "safeTransferFrom"}     # what every token answers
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


def _and(parts):
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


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
        self.index = index
        self.fo = fo = index.get("follow") or {}
        self.fns = index.get("functions") or {}
        self.values, self.sinks, self.names = _s(fo.get("values")), _s(fo.get("sinks")), _s(fo.get("names"))
        self.bases, self.who, self.direct = _s(fo.get("bases")), _s(fo.get("who")), _s(fo.get("direct"))
        self.owners = _s(fo.get("owners"))
        self.written = _s(fo.get("writtenBy"))          # a stored value -> every entry point that writes it
        self.books = {str(k) for k in fo.get("books") or []}
        self.entries = {str(e["fn"]): e for e in (dep or {}).get("entries", [])}
        self.roles = (dep or {}).get("roles", [])
        self.switch = _s((dep or {}).get("switch"))             # what a key's call writes, as depend.py read it: which can set it, which can store zero
        # where people keep their own deposit: credited by the caller to itself, in a call that takes value from it
        self.deposits = {k for k, es in _s(fo.get("credits")).items()
                         if any((self.entries.get(str(e)) or {}).get("takes") or (self.entries.get(str(e)) or {}).get("flow") == "in" for e in es)}
        self.keyed = {k for k, v in self.values.items() if any(w["who"] in ("key", "unknown") for w in v["writers"])}
        self._cmp = {}
        for i, s in self.sinks.items():
            if s["k"] == "cmp":
                self._cmp.setdefault((s["fn"], s["line"]), []).append(s)

        self.things = {n for k, c in (index.get("contracts") or {}).items() if c.get("kind") in ("contract", "interface") for n in (k, c.get("name"), c.get("short"))}

    # ── small readers ──
    def address(self, v):
        """Is this value one address, written as `address` or as a contract of the code (`IFeed public feed`)?"""
        t = v.get("type") or ""
        return bool(re.match(r"^(address|contract )", t)) or t in self.things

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

        def hit(cls, s, says, refuses=(), **more):
            # code at an address a key chooses, run with nothing that catches its refusal, can stop the calls it runs in
            if refuses:
                outs = [e for e in refuses if self.is_exit(e)]
                more.update(stops=list(refuses), outs=outs, runs=True)
                cls = "stop-out" if outs and cls == "runs" else cls
            out.append(dict({"cls": cls, "line": self.line(s, says), "sink": s}, **more))

        def code(s, theirs, names, where):
            """What a refusal by the code at this address does to the call: the words, and the calls it stops."""
            then = "on" if s.get("try") else s.get("then", "stops")
            if then == "":
                hit("open", s, f"names an address whose code runs inside {names}{where}: whether a refusal by it stops the call was not followed", stops=theirs, outs=[e for e in theirs if self.is_exit(e)])
            return {"on": "; a refusal by that code does not stop the call", "stops": "; a refusal by that code stops the call",
                    "back": "; whether it was refused is handed to the lines that called it", "": ""}[then], theirs if then == "stops" else []

        def stop(s, says, theirs, outs):
            if self.keeps_books(v, lowers=bool(s.get("sub")) or int(key) in (s.get("low") or ())):
                hit("open", s, says + "; the key's call stores there only what the code itself works out, by a line that calls open to everybody run too: whether that "
                                      "can make this line refuse was not followed", stops=theirs, outs=outs)
            else:
                hit("stop-out" if outs else "stop", s, says, stops=theirs, outs=outs)

        seen = set()
        is_address = self.address(v)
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
                if role in ("a", "b") and form == "=" and other.get(("caller",)) == "=" and via is None and s.get("fires") != "eq":
                    hit("holder", s, "is compared with the caller: it names who may make this call", guards=ents)
                continue
            if k == "lost":
                hit("open", s, f"{s.get('why', 'a step this reader does not follow')}{where}", **({"stops": theirs, "outs": [e for e in theirs if self.is_exit(e)]} if s.get("told") else {}))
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
            if role == "picks":
                # `if (asset == feeToken) feeToken.burn(x);`: the code that runs is the address the call is about already, so its setter
                # brings no code of its own in. It picks for which address that path runs, and an address that refuses the path
                # stops the calls about itself. A plain transfer, or a balance, is what every token answers: one that refuses it
                # stops its own calls with or without a setter
                outs = [e for e in theirs if self.is_exit(e)]
                if k == "gate":
                    pairs = self._cmp.get((s["fn"], s["line"]), [])
                    if s.get("eq") and pairs and all(c.get("az") or c.get("bz") or ("this",) in self.role(c, "a") or ("this",) in self.role(c, "b") for c in pairs):
                        continue
                    says = f"picks the one address for which {names} runs a path that can refuse (`{s.get('cond') or s.get('text') or ''}`){where}: the calls about that address can be stopped, and no other"
                elif s.get("try") or s.get("then") in ("on", "back") or k in ("pay", "pull") and s.get("how") == "token" or s.get("name") in PLAIN:
                    continue
                elif s.get("then") == "":
                    hit("open", s, f"picks the one address whose own code runs inside {names}{where}: whether a refusal by it stops the calls about it was not followed", stops=theirs, outs=outs)
                    continue
                else:
                    says = (f"picks the one address whose own `{s.get('name') or 'code'}` runs inside {names}{where}: a refusal there stops the calls about that address, and no other")
                hit("stop-out" if outs else "stop", s, says, stops=theirs, outs=outs, picks=True)
                continue
            if role == "refused":
                hit("runs", s, f"whether the contract at this address refused a call is asked in a refusal inside {names}{where} (`{s.get('cond') or s.get('text') or ''}`): a refusal by it stops the call", refuses=theirs)
                continue
            if k == "gate":
                if role == "taken" and form == "=" and not u.get("made") and theirs:
                    outs = [e for e in theirs if self.is_exit(e)]
                    stop(s, f"is the amount taken out of a stored number inside {names}{where} (`{s.get('cond') or ''}`), and the "
                            "compiler refuses the call when it is more than that number holds", theirs, outs)
                    continue
                if role not in ("cond", "ctrl"):
                    continue
                cond = self.role(s, "cond")
                mine = [c for c in self._cmp.get((s["fn"], s["line"]), []) if self.role(c, "a").get(me) == "=" or self.role(c, "b").get(me) == "="]
                if role == "cond" and via is None and any(self.role(c, "b" if self.role(c, "a").get(me) == "=" else "a").get(("caller",)) == "=" and c.get("fires") != "eq" for c in mine):
                    continue                           # the comparison with the caller: said as who holds the key (one that refuses that caller names nobody, and stops one)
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
                    asks = [b for w in v["writers"] if w["how"] != "const" for b in w.get("bounds") or [] if b[0] == "?"] if plain else []
                    if asks and all(any(b[0] == "?" or b[0] == "!=" for b in w.get("bounds") or []) for w in v["writers"] if w["how"] != "const"):
                        hit("open", s, f"refuses only the {'zero address' if zero else 'contract itself'} inside {names}, and the setter checks what it is given (`{asks[0][3]}`, line {asks[0][5]}): "
                                       "whether that check keeps this one out was not followed", stops=theirs, outs=[e for e in theirs if self.is_exit(e)])
                        continue
                outs = [e for e in theirs if self.is_exit(e)]
                if role == "cond" and form != "c" and is_address and not mine and via is not None and u.get("made"):
                    # what the contract answered was worked into a stored amount, and that amount stands here: whether any answer makes
                    # this line refuse was not followed
                    hit("open", s, f"what `{self.name(via)}` holds is worked out from what the contract at this address answers, and `{self.name(via)}` is in the condition of "
                                   f"a refusal (`{s.get('cond') or s.get('text') or ''}`) inside {names}: whether an answer can make that line refuse was not followed", stops=theirs, outs=outs)
                elif role == "cond" and form != "c" and is_address and not mine:
                    hit("runs", s, f"what the contract at this address answers is in the condition of a refusal inside {names}{where}: a failure or a wrong answer "
                                   "by that contract stops the call, and nothing catches it", refuses=theirs)
                elif role == "ctrl" or form == "c":
                    hit("switch", s, f"decides whether a path that holds a refusal runs, inside {names}{where}")
                elif via is not None and u.get("made"):
                    # neither the value nor a copy of it stands here: a place that holds an amount worked out from it does. Whether
                    # any value its setter can store makes this line refuse was not followed, and nobody says it can
                    what = "what an amount is taken out of" if s.get("sub") else f"in the condition of a refusal (`{s.get('cond') or s.get('text') or ''}`)"
                    hit("open", s, f"what `{self.name(via)}` holds is worked out from it, and `{self.name(via)}` is {what} inside {names}: whether a value "
                                   "its setter can store makes that line refuse was not followed", stops=theirs, outs=outs,
                        size=bool(s.get("sub")) or int(via) in (s.get("low") or ()))
                elif s.get("sub") or role == "cond" and form != "c" and (int(key) if via is None else int(via)) in (s.get("low") or ()):
                    # a taking fails when the number was lowered, and so does a call that refuses when it is under an amount. A
                    # setter that can only ADD to it cannot make one fail: what it adds is what the holder of that row can take more of
                    ws = [w for w in v["writers"] if w["who"] not in ("anyone", "deploy", "self")]
                    what = "is what an amount is taken out of" if s.get("sub") else "is what an amount must not be above"
                    if not ws or not all(w.get("raises") for w in ws):
                        stop(s, f"{what} inside {names}{where}, and the compiler refuses the call when more is taken than it holds" if s.get("sub") else
                             f"is in the condition of a refusal inside {names}{where}", theirs, outs)
                    elif not any(w["how"] == "arg" or w.get("args") for w in ws):
                        hit("open", s, f"{what} inside {names}{where}; its setter can only add to it, by an amount the code works "
                                       "out, and whoever holds the entry it adds to can take that much more: where that amount comes from was not followed")
                    elif outs:
                        hit("moves", s, f"{what} inside {names}{where}; its setter can only add to it, by an amount it chooses, and "
                                        "whoever holds the entry it adds to can take that much more out")
                    else:
                        hit("more", s, f"{what} inside {names}{where}; its setter can only add to it, by an amount it chooses, and "
                                       "whoever holds the entry it adds to has that much more")
                elif role == "cond" and via is None and self.stands(v, key, s):
                    hit("stands", s, f"makes {names} refuse{where} only " + ("where this mark is set, and the key's call writes it only where it is set already"
                                     if self.stands(v, key, s) == "set" else "while it is zero, and the key's call never stores zero there"))
                elif s.get("direct") is None or (int(key) if via is None else int(via)) in s["direct"]:
                    stop(s, f"is in the condition of a refusal inside {names}{where}", theirs, outs)
                else:
                    # the value itself does not stand in the condition: an amount worked out from it, by other lines, does. Whether
                    # any value its setter can store makes that line refuse was not followed, and nobody says it can
                    hit("open", s, f"{'an amount worked out from it' if is_number else 'a value handed on from it'} is compared in a refusal inside {names}{where} "
                                   f"(`{s.get('cond') or s.get('text') or ''}`): "
                                   "whether a value its setter can store makes that line refuse was not followed", stops=theirs, outs=outs)
                continue
            if k in ("pay", "pull", "extcall") and role == "target" and form == "~" and not is_address:
                # an id, and another contract says which contract stands behind it (`market(id).token`)
                caught = bool(s.get("try")) or s.get("then") in ("on", "back")
                hit("open", s, f"the contract whose code runs inside {names} is worked out from it{where}: which contract its setter can bring there was not followed",
                    **({} if caught else {"stops": theirs, "outs": [e for e in theirs if self.is_exit(e)]}))
                continue
            if k in ("pay", "pull"):
                to = self.role(s, "to" if k == "pay" else "from")
                amount = self.role(s, "amount")
                somebody = self.person(to)
                if role in ("to", "from") and form == "=":
                    if k == "pull":
                        hit("runs", s, f"names the address value is taken from inside {names}: if that address refuses, the call fails{where}", refuses=theirs)
                    elif s.get("how") == "coin" and not s.get("try") and s.get("then", "stops") not in ("on", "back"):
                        said, who = code(s, theirs, names, where)
                        hit("runs", s, f"receives the native coin inside {names}{where}: its own code runs there{said}", refuses=who)
                    else:
                        hit("receives", s, f"receives what this line sends inside {names}{where}" + ("; a failure of the send is caught" if s.get("try") else "; a refusal of the send does not stop the call" if s.get("then") in ("on", "back") else ""),
                            amount=amount)
                elif role == "target" and form in ("=", "~"):
                    hit("runs-money" if somebody else "runs", s, f"names the token contract whose code moves value inside {names}{where}"
                        + ("; users are paid or charged through it" if somebody else "") + ("; a failure is caught" if s.get("try") else ""), refuses=[] if s.get("try") else theirs)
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
                        said, who = code(s, theirs, names, where)
                        hit("runs", s, f"names a contract whose answer the code uses inside {names}{where}: what is done with that answer is not followed past this line"
                            + ("; a failure of the call is caught" if s.get("try") else said if not who else ""), refuses=who)
                    else:
                        gives = bool(self.role(s, "value"))
                        said, who = code(s, theirs, names, where)
                        hit("runs-money" if gives and not s.get("try") else "runs", s, f"names a contract whose code runs inside {names}{where}"
                            + ("; a failure of that code is caught, so it cannot stop the call" if s.get("try") else said)
                            + ("; the native coin is sent with the call" if gives else ""), caught=bool(s.get("try")), refuses=who)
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
        if self.address(v):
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
        elif self.no_input(v):
            # the key's call hands in no number: it runs a step whose amounts the code works out (an accrual before a setting changes)
            hit("open", s, f"{what} is worked out from it, and the key's call stores there only what the code itself works out: how far that can go was not followed{where}")
        else:
            why = "its limit is a stored value the same kind of key can move" if moved else "the setter keeps no upper limit on it"
            hit("free", s, f"{what} is worked out from it, and {why}{where}", proof=lines)

    def keeps_books(self, v, lowers=False):
        """Is everything a key's call stores here worked out by the code, with no number handed in, by lines that calls open to
        everybody run as well (an accrual before a setting changes)? A line only the key's call runs is another matter: with
        `shutUntil += 365 days` the key needs to hand nothing in. `lowers`: the line asked about refuses when the value is too
        small, so a write that can only add to it does not count against that."""
        ws = [w for w in v["writers"] if w["who"] not in ("anyone", "deploy", "self")]
        kept = [w for w in ws if w["how"] == "worked" and not w.get("number") and w.get("shared")]
        return bool(kept) and all(w in kept or lowers and w.get("raises") for w in ws)

    def no_input(self, v):
        """Is everything a key's call stores here worked out by the code, with nothing the caller of that call hands in?"""
        ws = [w for w in v["writers"] if w["who"] not in ("anyone", "deploy", "self")]
        return bool(ws) and all(w["how"] == "worked" and not w.get("args") for w in ws)

    def packed(self, v, key):
        """Is this one word that holds several values, which every call of a key writes again from itself, one part changed? Only a
        type that is no number shows it (`type Slot0 is bytes32`): a number worked out from itself is a number that moves."""
        last = re.sub(r"^(mapping\(.*?=> )+", "", v.get("type") or "").rstrip(")").strip()
        ws = [w for w in v["writers"] if w["who"] not in ("deploy", "self")]
        return bool(ws) and not re.match(r"^(u?int\d*|address|bool|string|bytes|contract |struct |enum )( |$)|^(contract|struct|enum) ", last) \
            and all(w["how"] == "worked" and w["op"] == "set" and int(key) in [int(x) for x in w.get("from") or []] for w in ws)

    def stands(self, v, key, s):
        """Does this line refuse only while a mark is set, or only while the value is zero, and can no call of a key bring that
        about? "set", "zero", or "". It is the rule by which depend.py says what a key can stop, asked of the same calls."""
        ws = {int(w["entry"]) for w in v["writers"] if w["who"] not in ("anyone", "deploy", "self")}
        its = [q for q in (self.fns.get(str(s["fn"])) or {}).get("facts") or [] if q["k"] == "gate" and q.get("line") == s["line"]
               and (q.get("part") or q.get("decl")) == int(key)]
        calls = [w for w in self.switch.get(str(key), []) if int(w["fn"]) in ws]
        if not ws or not its or ws != {int(w["fn"]) for w in calls} or not all(q.get("set") or q.get("zero") for q in its):
            return ""
        if any(samekey.brings(q, int(key), w, (self.fns.get(str(w["fn"])) or {}).get("keeps") or ()) for q in its for w in calls):
            return ""
        return "set" if its[0].get("set") else "zero"

    # ── one value: its answer ──
    def unnamed(self, entries):
        """The words for "only an address fixed for good can call these, and the code does not say who holds it", or "" when a
        known key can call one of them. Such an address may be another contract of the app or a person: which one is not known here."""
        es = {str(e) for e in entries}
        if not es or any(self.aud(e) != "unknown" for e in es):
            return ""
        who = [r for r in self.roles if r.get("kind") == "unknown" and not r.get("why") and es & {str(e) for e in r.get("entries") or []}]
        if es - {str(e) for r in who for e in r.get("entries") or []}:
            return ""
        return f"only {self.listed([r['who'] for r in who])} can call {self.listed(sorted(self.short(e) for e in es), 3)}, an address fixed for good, and the code does not say whether a contract or a person is there"

    def judge(self, key, scope, by):
        v = self.values[key]
        hits, own_calls, one_way = self.hits(key, scope)
        if self.packed(v, key):
            # several values in one word, and the key's call writes the word again with one of them changed: a line that reads the
            # word may read another one. Nobody says that the key can move what that line reads, and nobody says it cannot
            w = next(w for w in v["writers"] if w["who"] in ("key", "unknown", "own"))
            for h in hits:
                if ANSWER[h["cls"]] in (NO, PARTLY):
                    h.update(cls="open", line=dict(h["line"], says=f"the key's call changes a part of this packed word (`{w['text']}`), and this line works with the word: "
                                                                   "whether it reads the part that call changes was not followed"))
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
        wired = by == "key" and ANSWER[cls] != NONE and self.wired(key, v)
        if wired:
            cls, stuck, hits = "wired", [], [{"cls": "wired", "line": l} for l in wired]
        best = [h for h in hits + stuck if h["cls"] == cls]
        lines, seen = [], set()
        for h in best + [h for h in hits + stuck if h["cls"] != cls]:
            for l in [h["line"]] + list(h.get("proof") or []):
                k = (l["file"], l["line"], l["says"])
                if k not in seen and len(lines) < 14:
                    seen.add(k)
                    lines.append(dict(l, cls=h["cls"]))
        once = bool(v["writers"]) and all((self.entries.get(str(w["entry"])) or {}).get("once") for w in v["writers"]) and not self.also_writes(key, v)
        says = self.sentence(v, cls, best, hits, once, one_way, by)
        answer = ANSWER[cls]
        if stuck and answer != NO:
            # a line that was not followed may be worse than everything that was: nothing milder than "no" is concluded
            answer = OPEN
            if cls != "open":
                l = stuck[0]["line"]
                says = f"Not decided for `{v['name']}`: {l['says']} (line {l['line']} of `{l['file']}`). What was followed: {says}"
        nobody = self.unnamed(w["entry"] for w in v["writers"] if w["who"] in ("key", "unknown")) if by == "key" else ""
        if answer in (NO, PARTLY):
            if nobody:
                answer = OPEN
                says = f"Not decided for `{v['name']}`: {nobody}. If somebody holds it: {says}"
        return {"id": key, "name": v["name"], "type": v.get("type", ""), "by": by, "cls": cls, "answer": answer, "title": (OWN_TITLE if by == "own" else TITLE).get(cls, TITLE[cls]),
                "stuck": [h["line"] for h in stuck][:6],
                "says": says, "once": once, "lines": lines,
                "also": sorted({h["cls"] for h in hits if h["cls"] != cls and not h.get("quiet")}, key=_rank),
                "shown": [h["line"] for h in shown],
                "guards": sorted({e for h in hits if h["cls"] == "holder" for e in h.get("guards") or []}),
                "stops": sorted({e for h in hits for e in h.get("stops") or []}), "outs": sorted({e for h in hits for e in h.get("outs") or []}),
                "halts": [{"fn": e, "out": e in (h.get("outs") or []), "sure": not nobody, "runs": bool(h.get("runs")), "picks": bool(h.get("picks")), "file": h["line"]["file"], "line": h["line"]["line"]}
                          for h in hits if h["cls"] in ("stop", "stop-out", "runs", "runs-money") for e in h.get("stops") or []],
                "waits": [{"fn": e, "out": e in (h.get("outs") or []), "file": h["line"]["file"], "line": h["line"]["line"]} for h in hits if h["cls"] == "open" and not h.get("size") for e in h.get("stops") or []],
                "writers": [{"entry": w["entry"], "short": self.short(w["entry"]), "file": w["file"], "line": w["line"], "text": w["text"], "who": w["who"],
                             "how": w["how"], "const": w.get("const", "")} for w in v["writers"]],
                "bound": next((h.get("bound") for h in best if h.get("bound")), ""), "reads": len(v["uses"]),
                "touches": self.touched(hits)}

    def also_writes(self, key, v):
        """The other calls that write this value and that a key does not hold: a call anybody may press after a wait (`accept`) changes
        what a step of the setup wrote. `writers` names the calls of keys and holders alone."""
        mine = {str(w["entry"]) for w in v["writers"]}
        return [e for e in self.written.get(str(key)) or [] if str(e) not in mine and self.aud(e) != "deploy"]

    def wired(self, key, v):
        """The lines that say this address is a part of putting the app together, and no power that stays; None when it is not. All of
        these hold: calls that work once write it and nobody else's call does (`setVault(v)`, called by whoever deployed the token); it is one address,
        given by that call; code of the app waits for it (it is the only one that may make a call, so nobody passes there while
        it is empty); and no line of a call people make asks whether it is empty. Where the app works without it, a step that sets
        it later is a power until it is used (`if (hook != address(0)) hook.run()`)."""
        ws = [w for w in v["writers"] if w["who"] in ("key", "unknown")]
        if not self.address(v) or v.get("cut") or v.get("soft") or not ws or self.also_writes(key, v) or len(ws) != len([w for w in v["writers"] if w["who"] != "deploy"]) \
                or any(w["how"] != "arg" or w["op"] != "set" or not (self.entries.get(str(w["entry"])) or {}).get("once") for w in ws):
            return None
        own, me, waits = {str(w["entry"]) for w in ws}, ("s", int(key)), []
        for s in self.sinks.values():
            if s["k"] != "cmp" or {str(e) for e in s.get("entries") or []} <= own:
                continue
            a, b = self.role(s, "a"), self.role(s, "b")
            if a.get(me) == "=" and b.get(("caller",)) == "=" or b.get(me) == "=" and a.get(("caller",)) == "=":
                if s.get("fires") == "ne":
                    waits.append(self.line(s, "nobody else passes here, and nobody at all while it is empty"))
        # a view that only shows whether it is set changes nothing for the app, and a call only a key can make is no call of a user
        if any(str(e) not in own and self.aud(e) != "key" and (self.fns.get(str(e)) or {}).get("mutability") not in ("view", "pure") for q in v.get("asked") or [] for e in q["entries"]):
            return None
        return [self.line(ws[0], "this step works once")] + waits[:4] if waits else None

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

    def sentence(self, v, cls, best, hits, once, one_way, by="key"):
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
        if cls == "wired":
            g = self.listed(sorted({self.short(w["entry"]) for w in v["writers"] if w["who"] != "deploy"}))
            return f"{n} is set by {g}, a step of putting the app together that works once: the calls that wait for it let nobody pass before, and nothing can change it after."
        if cls == "stands":
            return f"{pre}{n} is written by a key's call that can stop nobody with it: {first}."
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
            if by == "own":
                return f"{pre}{n} is read where {self.listed(g)} can refuse; " + (f"{self.listed(o)} pay{'s' if len(o) == 1 else ''} people out" if o else "none of them pays a user out") + f": {first}."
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
        if cls in ("moves", "more"):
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

    # ── a key-only payment that comes out of one counter (`purse.py`): whose money does that counter hold? ──
    def purse(self, fid):
        """{"is": "own" (the counter grows by shares of amounts and by nothing else), "open" (where it grows was not followed to
        the end) or "" (people's money, or nothing is known), "says", "lines"}; None when the payment is held by no counter."""
        p = (self.fns.get(str(fid)) or {}).get("purse")
        if not p:
            return None
        paid = f"it takes out no more than `{p['name']}` counts ({'the counter is set to zero' if p['how'] == 'all' else 'the amount is taken off it, and the compiler refuses more'}, line {p['line']})"
        grows, twice, kind = [], [], "own" if p.get("exact") else "open"
        for w in p.get("writes") or []:
            es = [e for e in w["entries"] if self.aud(e) != "deploy"]
            users = [e for e in es if self.aud(e) in USERS]
            form = [f[0] if isinstance(f, (list, tuple)) else f for a, f in w["value"] if f not in ("c", "z")]
            if w["op"] == "sub" or w["op"] == "set" and w.get("const") == "0":
                if any(self.is_exit(e) for e in users):
                    return {"is": "", "says": "", "lines": []}      # people are paid out of the same counter
                continue
            if not es:
                kind = "open"                                       # written when it was deployed: what it began with is not read
                continue
            if not users or len(users) < len(es):
                return {"is": "", "says": "", "lines": []}          # a key can raise the counter by itself
            grows.append((w, users))
            if form and all(f == "Part" for f in form) and w["op"] == "add":
                if w.get("twice"):
                    kind = "open"
                    twice.append(f"line {w['line']} of `{w['file']}` puts a share of an amount there, and the same call books the whole of it on `{self.name(w['twice'][0])}`")
                continue
            whole = any(f in ("=", "~", "Rest") for f in form)
            books = {str(e) for k in self.deposits for e in _s(self.fo.get("credits")).get(k, [])}
            if whole and any(str(e) in books for e in users) and any(f == "=" for f in form):
                return {"is": "", "says": "", "lines": []}          # the whole of what a person put in and is owed
            kind = "open"
        if not grows:
            return {"is": "", "says": "", "lines": []}
        at = "; ".join(f"line {w['line']} of `{w['file']}`, inside " + ", ".join(f"`{self.short(e)}`" for e in us[:3]) for w, us in grows[:3])
        says = paid + (f"; the counter grows only by a share of an amount ({at}), so it holds the app's own part" if kind == "own" else
                       f"; {twice[0]}: whose money the share is was not followed" if twice else
                       f"; what is counted there grows at {at}: whether that is only the app's own part was not followed")
        return {"is": kind, "says": says, "name": p["name"], "lines": [{"file": w["file"], "line": w["line"], "text": w["text"]} for w, _ in grows]}

    # ── what a key-only call does by itself ──
    def does(self, fid):
        out, purse = [], self.purse(fid)
        for i in self.direct.get(str(fid), []):
            s = self.sinks.get(str(i))
            if not s:
                continue
            if s["k"] == "lost":
                out.append({"cls": "open", "line": self.line(s, f"this key-only call {s.get('why', 'does a step this reader does not follow')}: what it changes is not known")})
            elif s["k"] == "write":
                out.append({"cls": "moves", "line": self.line(s, f"books an amount the caller of this key-only call names, for an address it names, on `{s.get('name')}`"), "adds": str(s.get("key"))})
            elif s["k"] == "pay":
                to = self.role(s, "to")
                if purse and purse["is"]:
                    out.append({"cls": "earned" if purse["is"] == "own" else "open", "line": self.line(s, "sends value out in a call only the key can make: " + purse["says"])})
                elif s.get("how") == "mint" and not (("this",) in to and len(to) == 1):
                    out.append({"cls": "moves", "line": self.line(s, "creates new units of a token, for an address the caller of this key-only call decides or for itself"), "adds": ""})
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

    # ── what people hold, and the keys that make it or take it away ──
    def balances(self):
        """{a stored value: True when a way out is measured against it, False when only the token's own calls are}. What people hold:
        a number kept per address that a call of theirs takes from, or must not be above, and that an exit pays by or `balanceOf` answers."""
        out = {}
        for s in self.sinks.values():
            theirs = [e for e in s.get("entries") or [] if self.aud(e) in USERS]
            if s["k"] == "gate":
                keys = [str(k) for k in s.get("low") or []] + [str(a[1]) for a in self.role(s, "cond") if a[0] == "s" and s.get("sub")]
                exits = any(self.is_exit(e) for e in theirs)
                keys = keys if exits else []
            elif s["k"] == "answer" and theirs and (self.fns.get(str(s["fn"])) or {}).get("name") == "balanceOf":
                keys, exits = [str(a[1]) for a, f in self.role(s, "value").items() if a[0] == "s" and f == "="], False
            else:
                continue
            for k in keys:
                if "address =>" in ((self.values.get(k) or {}).get("type") or ""):
                    out[k] = out.get(k, False) or exits
        return out

    def hands(self, acts, key_entries):
        """The calls only a key can make that add to what an address holds, or take from it: [{"entry", "is": "makes" or "takes",
        "out": a way out pays by that number, "nobody": why it is not known that anybody holds it}]. Read from what the call writes, whatever the call is named. A call that takes from
        what an address holds and pays that same address settles what it is owed, and takes nothing away."""
        held, out = self.balances(), {}
        for a in acts:
            if a.get("adds") == "" or a.get("adds") in held:
                out[(str(a["entry"]), "makes")] = bool(held.get(a["adds"]))
        for s in self.sinks.values():
            k = str(s.get("key"))
            if s["k"] != "write" or k not in held or s.get("how") == "add":
                continue
            whose = {a for a, f in self.role(s, "keys").items() if a[0] == "arg" and f == "="}
            for e in s.get("entries") or []:
                if whose and str(e) in key_entries and not any(o["k"] == "pay" and e in (o.get("entries") or []) and whose & set(self.role(o, "to")) for o in self.sinks.values()):
                    out[(str(e), "takes")] = held[k]
        return [{"entry": int(e), "is": what, "out": o, "nobody": self.unnamed([e])} for (e, what), o in sorted(out.items())]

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

        keys, every = [], []
        for r in self.roles:
            if r.get("kind") not in ("key", "unknown"):
                continue
            vals, acts = of_entries(r.get("entries") or [], set())
            once = {}
            every += acts
            for a in acts if r["kind"] == "unknown" else ():
                nobody = self.unnamed([a["entry"]]) if ANSWER[a["cls"]] in (NO, PARTLY) else ""
                if nobody:
                    a.update(cls="open", line=dict(a["line"], says=f"{nobody}. If somebody holds it, this call {a['line']['says']}"))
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
                         "acts": acts})
        users = self.users(judged)
        rated = [k["cls"] for k in keys] + [u["cls"] for u in users if u.get("project")]
        worst = min(rated, key=_rank) if rated else "unused"
        # a payment only a key can make that one counter holds: "own" is the app's own part, "open" was not followed to the end
        held = {str(e): u for e in key_entries for u in [self.purse(e)] if u and u["is"]} if ok else {}
        for e in key_entries if ok else ():            # a payment only an address nobody is known to hold can make
            nobody = self.unnamed([e]) if str(e) not in held else ""
            if nobody:
                held[str(e)] = {"is": "open", "says": nobody, "name": "", "lines": []}
        return {"ok": ok, "purse": held, "hands": self.hands(every, key_entries) if ok else [], "why": "" if ok else (fo.get("why") or "this project is larger than this reader follows: nothing is concluded"),
                "values": sorted(judged.values(), key=lambda j: (_rank(j["cls"]), j["name"])), "keys": keys, "users": users,
                "worst": worst, "answer": _worst([k["answer"] for k in keys] + [u["answer"] for u in users if u.get("project")]) if ok else OPEN, "lost": (fo.get("lost") or [])[:60], "count": fo.get("count") or {}}

    # ── between users ──
    def users(self, judged):
        """What the holder of one entry among many can set (a pool somebody opened, a lock, a position). Where anybody can open such
        an entry its holder is a user, and this is no power of the project: it is told as a fact about that entry, and only what a
        line shows is said. Where the project alone names the holders, it counts as a power of the project."""
        fam = {}
        for fid, e in self.entries.items():
            if e.get("who") == "own" and e.get("mutating"):
                fam.setdefault((e.get("short") or "").split(".")[0] + ": " + (e.get("own") or ["its holder"])[0], set()).add(fid)
        out = []
        for label, mine in sorted(fam.items()):
            settings, passes, steps = [], set(), []
            near = {}                                  # an entry point -> is it one of this contract's storage, and not a sibling's
            def others(e, mine=mine, near=near):
                if self.aud(e) not in USERS or str(e) in mine:
                    return False
                if e not in near:
                    near[e] = not self.apart(e, mine)
                return near[e]
            made, makers, unread = self.made_by(mine)
            for key, v in self.values.items():
                if key in self.keyed:
                    continue
                plain = []
                for w in v["writers"]:
                    e = self.entries.get(str(w["entry"])) or {}
                    if w["who"] == "own" and str(w["entry"]) in mine and not (e.get("pays") or e.get("takes") or e.get("flow")) \
                            and (w["how"] in ("arg", "const") or (w["how"] == "worked" and w.get("args"))):
                        plain.append(w)                # what the holder sets in a call that moves no value: a setting
                if plain and self.holds(key, v):
                    passes |= {self.short(w["entry"]) for w in plain if w["how"] != "const"}    # who holds the entry is no setting of it: it is handed over
                elif plain and all(w["how"] == "worked" and self.shared_step(key, w, others, makers) for w in plain):
                    steps.append(v["name"])            # a step every caller runs (an accrual) and the holder's call runs too: nothing the holder picks
                elif plain:
                    settings.append(key)
            if not settings:
                continue
            items = [self.judge(key, others, "own") for key in settings]
            setters = sorted({w["short"] for j in items for w in j["writers"] if str(w["entry"]) in mine})
            if made in ("key", "open"):
                # only the project opens such an entry: whoever holds one was named by it, and what they can do is a power of the project
                again = [self.judge(key, lambda e: self.aud(e) in USERS, "named") for key in settings]
                for j in again:
                    j["family"] = label
                    if made == "open" and j["answer"] in (NO, PARTLY):
                        j.update(answer=OPEN, says=f"Not decided for `{j['name']}`: {unread}. If only the project names its holder: {j['says']}")
                out.append({"family": label, "reaches": True, "by": [], "setters": setters, "project": True, "makers": makers, "passes": sorted(passes), "shared": "",
                            "items": sorted(again, key=lambda j: (_rank(j["cls"]), j["name"])), "names": [],
                            "cls": min([j["cls"] for j in again], key=_rank), "answer": _worst([j["answer"] for j in again]),
                            "says": f"Only the project makes somebody the holder of an entry `{label}` guards ({self.listed(makers)}): "
                                    f"what such a holder can do counts as a power of the project." if made == "key" else
                                    f"Whether anybody can become the holder of an entry `{label}` guards is not decided: {unread}."})
                continue
            read, by = [sorted({self.short(e) for key in settings for e in self.moved_by(key, others, far)}) for far in (False, True)]
            # one value for the whole contract, written by the holder of any entry, is not kept to the entry it holds
            shared = [j for j in items if self.whole(j["id"])]
            told = {"family": label, "reaches": bool(by), "by": by, "setters": setters, "makers": makers, "passes": sorted(passes), "steps": sorted(steps),
                    "shared": "" if not shared else f"{self.listed([j['name'] for j in shared])} {'is one value' if len(shared) == 1 else 'are values'} for the whole contract, not for one entry: "
                              f"whoever holds any entry writes {'it' if len(shared) == 1 else 'them'} for everybody (line {shared[0]['writers'][0]['line']} of `{shared[0]['writers'][0]['file']}`)."}
            if not by:
                out.append({**told, "items": [], "names": sorted(j["name"] for j in items),
                            "says": f"What {self.listed(setters)} set{'s' if len(setters) == 1 else ''} only concerns the holder: no call that another person makes "
                                    f"and that moves value reads it."})
                continue
            real = [j for j in items if j["answer"] != NONE]
            paid = [j for j in real if j["cls"] in ("free", "bounded", "switch", "moves", "runs-money")]
            kept = sorted({self.name(k) for k in self.deposits})
            touched = [t for j in paid for t in j["touches"] if t["from"]]
            loose = [j["name"] for j in real if j["answer"] == OPEN]     # one line of these was not followed: nothing they could do is ruled out
            out.append({**told, "items": sorted(real, key=lambda j: (_rank(j["cls"]), j["name"])),
                        "names": sorted(j["name"] for j in items if j["answer"] == NONE),
                        "deposit": ("An amount worked out from a person's own deposit is also worked out from these settings: "
                                    + "; ".join(dict.fromkeys(f"line {t['line']} of `{t['file']}` (from {self.listed([self.name(k) for k in t['from']])})" for t in touched[:3]))
                                    + ".") if touched
                        else (f"Not decided: at least one line that reads {self.listed(loose, 3)} was not followed to its end. No amount worked out from a person's own deposit "
                              f"(kept in {self.listed(kept, 3)}) was found to be worked out from these settings." if kept and loose
                              else f"No amount worked out from a person's own deposit (kept in {self.listed(kept)}) is worked out from these settings." if kept
                              else "No place where a person keeps a deposit of their own was recognised, so this is not decided here."),
                        "earned": self.reach(paid, [j["name"] for j in real if j["answer"] == OPEN and j not in paid]), "refuses": self.refusals(real, loose), "giveUp": self.gives_up(mine),
                        "says": f"What {self.listed(setters)} set{'s' if len(setters) == 1 else ''} is read by calls other people make that move value: {self.listed(read)}." if read else
                                f"Calls other people make that move value read no value {self.listed(setters)} set{'s' if len(setters) == 1 else ''}, but an amount worked out from one: {self.listed(by)}."})
        return out

    def holds(self, key, v):
        """Is this value the address that says who holds an entry: one the calls of a holder compare with the caller?"""
        return bool(HOLDER_TYPE.search(v.get("type") or "") or self.address(v)) and any(self.aud(e) == "own" for e in (self.owners.get(str(key)) or {}).get("guards") or [])

    def whole(self, key):
        """One plain value of the contract (`uint256 public fee`), kept in no list, no array and no struct."""
        d = (self.index.get("decls") or {}).get(str(key)) or {}
        return d.get("kind") == "state" and bool(re.match(r"^(u?int\d*|bool|address|bytes\d+|enum .*|contract .*)$", d.get("type") or ""))

    def shared_step(self, key, w, others, makers):
        """Is this write a step everybody runs (an accrual, a clock)? A call of other people that moves value, and opens no such entry,
        writes the same value, and the holder's call hands in nothing but the names of what it works on (an id, a token). A number
        the holder hands in is a setting."""
        picks = {a[1] for s in self.sinks.values() if w["entry"] in (s.get("entries") or []) for a in self.role(s, "keys") if a[0] == "arg"}
        moving = lambda en: en.get("takes") or en.get("pays") or en.get("flow")
        return not set(w.get("args") or []) - picks and any(others(e) and moving(self.entries.get(str(e)) or {}) and self.short(e) not in makers
                                                            for e in self.written.get(str(key)) or [])

    def moved_by(self, key, others, far):
        """The calls of other people that move value and read this value; `far`: or something worked out from it that is stored."""
        for u in self.values[key]["uses"]:
            s = self.sinks.get(str(u["sink"]))
            if s and (far or u.get("via") is None) and u["form"] != "z" and s["k"] not in ("answer", "cmp"):
                for e in s.get("entries") or []:
                    en = self.entries.get(str(e)) or {}
                    if others(e) and (en.get("takes") or en.get("pays") or en.get("flow")):
                        yield e

    def reach(self, paid, loose):
        """What these settings do to what other people pay or get: each with the limit that was read, in one sentence. `loose`: the
        settings of which one line was not followed, and which no line that was followed ties to an amount."""
        rest = f"Whether {self.listed(loose, 3)} change{'s' if len(loose) == 1 else ''} what other people pay or get is not decided: at least one line was not followed to its end." if loose else ""
        if not paid:
            return rest or "No amount other people pay or get is worked out from these settings."
        kinds, open_ = {}, len([j for j in paid if j["answer"] == OPEN])
        for j in paid:
            b = j.get("bound")
            kinds.setdefault(f"the setter keeps {{}} {b}" if b else {"free": "no limit was read", "switch": "{} picks between the code's own paths"}.get(j["cls"], j["title"].lower()), []).append(j["name"])
        told = [f"{self.listed(ns, 3)} ({k.format('it' if len(ns) == 1 else 'each')})" for k, ns in kinds.items()]
        return (f"What other people pay or get depends on {_and(told)}."
                + (f" For {open_ if open_ < len(paid) else 'each' if open_ > 1 else 'it'}{' of them' if len(paid) > 1 else ''} at least one more line was not followed to its end." if open_ else "") + (" " + rest if rest else ""))

    def refusals(self, real, loose):
        """The calls of other people these settings can make refuse: only what a line shows; the rest is said to be not followed."""
        sure, maybe = {}, {}
        for j in real:
            for h in j["halts"]:
                sure.setdefault(self.short(h["fn"]), (h["out"], j["name"], h["line"], h["file"]))
            for h in j["waits"]:
                maybe.setdefault(self.short(h["fn"]), j["name"])
        for f in sure:
            maybe.pop(f, None)
        outs, stops = sorted(f for f in sure if sure[f][0]), sorted(f for f in sure if not sure[f][0])
        out = []
        for names, tail in ((outs, "pay{s} people out"), (stops, "pay{s} nobody out")):
            if names:
                _, value, line, file = sure[names[0]]
                out.append(f"A refusal in {self.listed(names, 4)}, which {tail.format(s='s' if len(names) == 1 else '')}, reads what the holder sets (`{value}`, line {line} of `{file}`).")
        if maybe:
            out.append(f"Whether these settings can make {self.listed(sorted(maybe), 3)} refuse was not followed to the end.")
        if not out and loose:
            return f"Not decided: at least one line that reads {self.listed(loose, 3)} was not followed to its end."
        return " ".join(out) or "No refusal in a call other people make reads these settings."

    def held_by(self, mine):
        """The stored addresses the calls of this family compare with the caller: where its holder is kept."""
        return {k: o for k, o in self.owners.items() if any(str(e) in mine for e in o.get("guards") or [])}

    def apart(self, entry, mine):
        """Is this the call of a sibling contract: both inherit the code that keeps the holder, and each keeps its own in its own storage?"""
        cs = self.index.get("contracts") or {}
        def line(e):
            c = cs.get((self.fns.get(str(e)) or {}).get("contract")) or {}
            return c.get("id"), set(c.get("linear") or [])
        a, up = line(entry)
        homes = [line(e) for e in mine]
        return a is not None and all(b is not None and a not in ups and b not in up and up & ups for b, ups in homes)

    def made_by(self, mine):
        """Who can make somebody the holder of such an entry: ("anyone", the calls, ""), then its holder is a user; ("key", ...), then
        its holder was named by the project (by a key, or when the contract is deployed); ("open", the calls, why) when that was not
        followed; ("", [], "") when no stored address says who holds it (the caller names what it opened)."""
        kept = self.held_by(mine)
        made = [w for o in kept.values() for w in o.get("writes") or [] if str(w["entry"]) not in mine and not self.apart(w["entry"], mine)]
        makes = [w for w in made if w["how"] != "const"]             # a call that only clears the holder makes nobody one
        names = lambda ws: sorted({self.short(w["entry"]) for w in ws})
        people = [w for w in makes if w["who"] in ("anyone", "outside")]
        if people:
            return "anyone", names(people), ""
        named = [w for w in makes if w["who"] in ("key", "unknown", "deploy")]
        rest = [w for w in makes if w["who"] not in ("key", "unknown", "deploy")]
        if named and not rest:
            return "key", names(named), ""
        if rest:
            w = rest[0]
            return "open", names(makes), f"`{self.short(w['entry'])}` writes who the holder is (line {w['line']} of `{w['file']}`), and who can open an entry through it was not followed"
        if not kept:
            return "", [], ""
        o = next(iter(kept.values()))
        return "open", [], f"no call that writes `{o['name']}` for a new holder was found"

    def gives_up(self, mine):
        """Can the holder close its own right for good: a call of the holder that stores a fixed value where the holder
        is read? A call that moves value closes the entry with it."""
        kept, leaves = self.held_by(mine), ""
        for o in kept.values():
            for w in o.get("writes") or []:
                if str(w["entry"]) in mine and w["how"] == "const":
                    e, at = self.entries.get(str(w["entry"])) or {}, f"stores a fixed value where the holder is read (line {w['line']} of `{w['file']}`)."
                    if not (e.get("pays") or e.get("takes") or e.get("flow")):
                        return f"Yes: `{self.short(w['entry'])}` {at}"
                    leaves = leaves or f"By leaving the entry: `{self.short(w['entry'])}` {at}"
        if leaves:
            return leaves
        packed = [o["name"] for k, o in kept.items() if not self.address(self.values.get(k) or {}) and not HOLDER_TYPE.search((self.values.get(k) or {}).get("type") or "address")]
        if packed:
            return f"Not decided: the holder is kept in {self.listed(packed)} together with other values, and what each call leaves there was not followed."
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


def halts(pw, entries):
    """The calls of a user, or of another contract for one, that a value a key writes can make refuse: [{"fn", "short", "name",
    "out": it pays a user, "sure", "by", "file", "line"}]. It adds to what depend.py marks from the refusals it reads as a switch:
    a limit, a time to wait, a turn and an allowance a key moves stop a call as well as a pause does, and so does a contract a key
    chooses whose code runs in the call with nothing that catches its refusal (`runs`)."""
    can, out = {int(e["fn"]): e for e in entries if e["mutating"] and e["who"] not in ("key", "unknown")}, {}
    # two contracts can each keep a value of one name (two versions of one vault): the entry's own contract is named first
    home = lambda f, by: any(b.split(".")[0] == can[f]["short"].split(".")[0] for b in by)
    for v in pw.get("values") or []:
        by = list(dict.fromkeys(w["short"] for w in v["writers"]))[:2]
        # a refusal nobody followed to its end is no "nothing stops it". One that fires because an account holds less than what is
        # taken out of it is no switch: how much a key can take off what somebody holds is said by the values themselves
        for w in v.get("waits") or []:
            f = int(w["fn"])
            was = out.get((f, v["name"]))
            if f in can and v["by"] == "key" and (not was or not was["sure"] and not home(f, was["by"]) and home(f, by)):
                out[(f, v["name"])] = {"fn": f, "short": can[f]["short"], "name": v["name"], "out": w["out"], "sure": False, "by": by, "file": w["file"], "line": w["line"]}
        for h in v.get("halts") or []:
            f, was = int(h["fn"]), out.get((int(h["fn"]), v["name"])) or {}
            if f in can and v["by"] == "key" and (not was.get("sure") or was.get("runs") and not h["runs"]):
                out[(f, v["name"])] = {"fn": f, "short": can[f]["short"], "name": v["name"], "out": h["out"], "sure": h["sure"], "by": by, "file": h["file"], "line": h["line"], "runs": h["runs"], "picks": h.get("picks")}
    return sorted(out.values(), key=lambda x: (not x["out"], not x["sure"], x["short"]))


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
    stuck = by.get(OPEN, []) + [{"says": a["line"]["says"][:1].upper() + a["line"]["says"][1:] + f" (line {a['line']['line']} of `{a['line']['file']}`)."} for a in acts if a["cls"] == "open"]
    if stuck:
        out.append(" ".join(v["says"] for v in stuck[:2]) + (f" And {len(stuck) - 2} more not decided." if len(stuck) > 2 else ""))
    quiet = by.get(NONE, [])
    if quiet:
        count = {}
        for v in quiet:
            count[v["title"].lower()] = count.get(v["title"].lower(), 0) + 1
        tail = ", ".join(f"{t} ({c})" for t, c in sorted(count.items(), key=lambda x: -x[1]))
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
