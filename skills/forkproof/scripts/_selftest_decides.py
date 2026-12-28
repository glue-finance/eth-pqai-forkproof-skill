"""The part of `selftest.py` that tries what the reader decides by itself, on the small project of `app/selftest/decides`.

Every rule is tried on two cases: one where the automatic answer is right, and one that looks the same and is dangerous.
The second must still be reported: an automatic "fine" that is wrong costs more than a hundred questions saved.
"""
import os

from _common import SKILL
import compiler
import indexer
import serve

ROOT = os.path.join(SKILL, "app", "selftest", "decides")


class Read:
    def __init__(self):
        self.project = compiler.Project(ROOT)
        self.index = indexer.build(self.project)
        if not self.index.get("ok"):
            return
        self.fns = self.index["functions"]
        self.by = {r["short"]: r for r in self.fns.values() if r["where"] == "src"}
        self.all = serve.build_all(self.project, self.index)
        self.dep, self.checks, self.crops = self.all["depend"], self.all["checks"], self.all["crops"]
        self.entry = {e["short"]: e for e in self.dep["entries"]}
        self.answer = {q["id"]: q for p in self.crops["properties"] for q in p["questions"]}


def run(bad):
    before, was = len(bad), os.environ.get("FORKPROOF_CACHE")
    os.environ["FORKPROOF_CACHE"] = "off"
    try:
        r = Read()
        if not r.index.get("ok"):
            bad.append("the fixture of what the reader decides does not compile: " + str(r.index.get("errors", [])[:2]))
            return

        def want(what, got, must):
            if got != must:
                bad.append(f"decided by the code, {what}: {got!r}, and it must be {must!r}")

        only_reads(r, want)
        key_powers(r, want)
        between_users(r, want)
        who_may(r, want)
        placed_limits(r, want)
        helper_folders(r, want)
    finally:
        if was is None:
            os.environ.pop("FORKPROOF_CACHE", None)
        else:
            os.environ["FORKPROOF_CACHE"] = was
    if len(bad) == before:
        print("ok    decided by the code: each automatic answer on a case where it is right and on one that looks the same and "
              "is dangerous; a step the reader cannot follow is said as that line, never as fine")


def only_reads(r, want):
    """An entry point that is not declared `view` and only reads."""
    def said(short):
        o = r.by[short].get("onlyReads")
        return "proved" if o and o["decided"] else "not decided" if o else "changes state"

    # proved: a fallback that hands the call to a library whose every external function is `view`
    want("a fallback that hands its calls to a read library", said("Board.fallback"), "proved")
    lines = (r.by["Board.fallback"].get("onlyReads") or {}).get("lines") or []
    want("the proof names the line of the hand-over and the library", [("Answers" in x["says"], x["line"] > 0) for x in lines[1:3]], [(True, True), (True, True)])
    want("the code itself shows where a fallback's calls go", sorted(r.fns[str(c["to"])]["short"] for c in r.by["Board.fallback"]["calls"] if c.get("route")),
         ["Answers.count", "Answers.held"])
    # dangerous: the same fallback, and one function of the library writes through assembly
    want("the same fallback over a library with one function that writes", said("BoardMixed.fallback"), "changes state")
    # not decided: the same fallback, and the address is read from storage
    want("the same fallback over an address read from storage", said("BoardMoved.fallback"), "not decided")
    want("it names the one line it could not follow", "delegatecall" in ((r.by["BoardMoved.fallback"].get("onlyReads") or {}).get("stuck") or {}).get("says", ""), True)
    # proved: a call of a `view` function of another contract cannot write
    want("a function that asks another contract through a `view` function", said("Reader.look"), "proved")
    # dangerous: the same shape, and the function it calls is not `view`; assembly that writes; a function that takes the coin
    want("the same shape, calling a function that is not `view`", said("Reader.leaf"), "changes state")
    want("a write made in assembly", said("Reader.mark"), "changes state")
    want("a function that can take the coin in", said("Reader.tip"), "changes state")
    # a step a contract that inherits replaces: proved when every replacement reads, never when one writes
    want("an inherited entry point whose replaced step reads", said("Counted.peek"), "proved")
    want("an inherited entry point whose replaced step writes", said("Tallied.peek"), "changes state")
    # not decided: which function runs is decided where a variable is set
    want("a call through a variable that holds a function", said("Chooser.run"), "not decided")


def _values(r):
    """The stored values a key can write, by the entry point that writes them."""
    pw = r.crops.get("powers") or {}
    by = {}
    for v in pw.get("values") or []:
        for w in v["writers"]:
            by.setdefault(w["short"], v)
    return pw, by


def key_powers(r, want):
    """What a key can really do: every value it writes, followed to the lines that read it."""
    pw, by = _values(r)
    want("the values of the fixture were followed", bool(pw.get("ok")), True)

    def said(setter):
        v = by.get(setter)
        return (v["cls"], v["answer"]) if v else ("no value", "")

    def text(setter):
        return (by.get(setter) or {}).get("says", "")

    # display: read only by a view that hands back text. Dangerous: a number a view hands back, which others may pay on
    want("a text a view hands back", said("Gallery.setLabel"), ("display", "none"))
    want("a contract asked only inside a view that hands back text", said("Gallery.setPainter"), ("display", "none"))
    want("a number a view hands back is no display", said("Quoted.setRate"), ("figure", "partly"))
    # a split of the app's own income, with its limits and the size of what is split. Dangerous: the user's part changes too
    want("a share of the app's own fee", said("Shared.setTeamShare"), ("split", "none"))
    want("the split prints its limits", "between 50% and 100%" in text("Shared.setTeamShare"), True)
    want("the split says the amount split is in no key's hands", "holds no value a key writes" in text("Shared.setTeamShare"), True)
    want("the same share, taken out of what the user is given", said("SharedWrong.setTeamShare"), ("bounded", "partly"))
    # the same pair, with the caller and the token handed on in one group of values built in memory
    want("a share of the fee put on a pile picked by the token, through a group of values", said("Grouped.setTeamShare"), ("split", "none"))
    want("the same, put on a place picked by the caller", said("GroupedWrong.setTeamShare"), ("bounded", "partly"))
    # what a user pays: a limit the setter keeps, no limit, a limit the same key can move
    want("a charge the setter keeps under a limit", said("Charged.setBps"), ("bounded", "partly"))
    want("the limit is printed as a number", "at most 5%" in text("Charged.setBps"), True)
    want("a charge with no limit", said("Charged.setLoose"), ("free", "no"))
    want("a charge whose limit the same key can move", said("Charged.setCapped"), ("free", "no"))
    want("it says the limit is a stored value a key can move", "a stored value" in text("Charged.setCapped"), True)
    # a value read through a pointer, a copy, a packed word, and by another contract of the project
    want("a charge read through a storage pointer and a copy", said("Books.setCut"), ("bounded", "partly"))
    want("its limit is read from the refusal before the write", "at most 10%" in text("Books.setCut"), True)
    want("a charge kept in one contract and read by another", said("Books2.setCut"), ("free", "no"))
    # a switch that stops a way out; a switch that only closes a call of the key
    want("a switch that makes a way out refuse", said("Frozen.halt"), ("stop-out", "no"))
    want("a switch that closes a call of the key for good", said("Frozen.seal"), ("gives-up", "none"))
    # code a key chooses: a failure caught, a failure that stops the user's call
    want("a contract the key names, whose failure is caught", said("Hooked.setCaught"), ("runs", "partly"))
    want("the caught failure is said", "caught" in text("Hooked.setCaught"), True)
    want("a contract the key names, whose failure stops the call", said("Hooked.setBare"), ("runs", "partly"))
    want("the refusal is said", "stops the call" in text("Hooked.setBare"), True)
    # an address that receives the app's own fee. Dangerous: an address handed to another contract
    want("an address that receives a transfer of the app's fee", said("Handed.setPayee"), ("receives", "none"))
    want("an address handed to another contract is not decided", said("Handed.setSink"), ("open", "unknown"))
    want("it names the line it could not follow", [l["line"] > 0 and "settle" in l.get("text", "") for l in (by.get("Handed.setSink") or {}).get("stuck", [])][:1], [True])
    # a limit that is proved and one line that is not followed: nothing milder than "no" is concluded
    want("a charge under a limit, also handed to another contract", said("HandedOn.setBps"), ("bounded", "unknown"))
    want("what was followed is still told", "at most 5%" in text("HandedOn.setBps") and text("HandedOn.setBps").startswith("Not decided"), True)
    # a value that goes into code inherited from a folder of dependencies, of which the reader holds no body. Right: a function
    # that cannot write hands back what it was given, and the payment after it is followed. Dangerous: a function that can
    # write, and a modifier, are steps nobody followed
    want("a charge worked out by an inherited function that cannot write", said("Figured.setBps"), ("bounded", "partly"))
    want("the same number handed to an inherited function that can write", said("Granted.setBps"), ("open", "unknown"))
    want("it names the line of that call", [l["line"] > 0 and "_grant" in l.get("text", "") for l in (by.get("Granted.setBps") or {}).get("stuck", [])][:1], [True])
    want("a number handed to an inherited modifier", said("Gated.setMost"), ("open", "unknown"))
    want("it names the modifier", "the modifier `under`" in text("Gated.setMost"), True)
    # a key that names the next key has that key's powers too; a key-only call that moves value; assembly not followed
    keys = {k["who"]: k for k in pw.get("keys") or []}
    want("a key that only names the next key is given that key's powers", (keys.get("pending") or {}).get("answer"), "no")
    acts = [(a["cls"], a["line"]["text"]) for a in (keys.get("owner") or {}).get("acts") or []]
    want("a call only the key can make that sends value where it names", any(c == "moves" and "transfer" in t for c, t in acts), True)
    want("a write in assembly at a slot no declaration names is a line not followed", any(c == "open" and "sstore" in t for c, t in acts), True)
    want("a call only the key can make that sends value to an address the key keeps in storage", any(c == "moves" and "vault" in t for c, t in acts), True)
    seeds = [(a["cls"], a["line"]["text"]) for a in (keys.get("steward") or {}).get("acts") or []]
    want("a call only the key can make whose whole effect is in an inherited body is not decided", any(c == "open" and "_grant(to" in t for c, t in seeds), True)
    # the answer of the question: the worst of the keys, in words
    q = r.answer.get("C-KEY") or {}
    want("the question about the keys is answered from the values", (q.get("answer"), "was followed to the lines that read it" in q.get("text", "")), ("no", True))


def between_users(r, want):
    """What the person who opens something can do to the people who join it: no power of the project."""
    pw, by = _values(r)
    fam = {u["family"]: u for u in pw.get("users") or []}

    def of(label):
        return fam.get(label) or {}

    pools, shut, lockers, desks = of("Pools: pools.holder"), of("PoolsShut: pools.holder"), of("Lockers: lockers.holder"), of("Desks: desks.holder")
    # an entry anybody opens, which other people join: the holder's setting is told between users, with its limit
    want("an entry anybody opens and others join", (pools.get("joined"), bool(pools.get("project"))), (True, False))
    want("the deposit is out of the holder's reach", pools.get("deposit", "").startswith("No amount worked out from a person's own deposit"), True)
    want("what people earned is in reach, within the limit read", "at most 20%" in pools.get("earned", ""), True)
    want("the way out is out of reach", pools.get("wayOut", "").startswith("No refusal on a way out"), True)
    want("the holder can give the power up, with the line", pools.get("giveUp", "").startswith("Yes") and "line" in pools.get("giveUp", ""), True)
    want("a holder's setting is no power of the project", "Pools.setCut" in by, False)
    # dangerous: the holder's switch makes the way out refuse
    want("the same, and the holder can shut the way out", "can be held shut" in shut.get("wayOut", ""), True)
    want("no call gives that power up", shut.get("giveUp", "").startswith("No call"), True)
    # an entry only its holder fills: it concerns nobody else
    want("an entry only its holder fills", lockers.get("joined"), False)
    # dangerous: only a key of the project makes the holders, so the holder's power is the project's
    want("an entry only the project's key opens", (bool(desks.get("project")), desks.get("answer")), (True, "no"))


def who_may(r, want):
    """Who may call, when the caller is not compared with one stored address: a role a key hands out through a list, the
    caller's own account or the thing it opened, or a modifier that looks at nobody."""
    pw, by = _values(r)
    keys = {k["who"]: k for k in pw.get("keys") or []}
    fam = {u["family"]: u for u in pw.get("users") or []}

    def who(short):
        return (r.entry.get(short) or {}).get("who")

    def guard(short):
        return r.by[short].get("guard") or {}

    def why(short):
        return " ".join(b.get("why", "") for b in guard(short).get("by") or [])

    # a modifier named like a role that only looks at the state names nobody, and the line of its body is the proof
    want("a modifier named like a role that looks at nobody who calls", who("OpenDoor.bump"), "anyone")
    want("the proof names the modifier and its line", [(m["name"], m["line"] > 0) for m in guard("OpenDoor.bump").get("unnamed") or []], [("onlyWhenOpen", True)])
    # dangerous: the same name, and the body asks another contract about the caller; and a modifier of a dependency
    want("the same, asking another contract about the caller", (who("VettedDoor.bump"), guard("VettedDoor.bump").get("modifiers")), ("key", ["onlyVetted"]))
    want("a modifier of a dependency named like a role", who("ChairDoor.bump"), "key")

    # a list anybody puts itself on names nobody
    want("a list anybody puts itself on", who("Joiners.bump"), "anyone")
    # dangerous: a key fills the list: a role, named by the list, with who fills it; and its call that pays out is a key's
    want("a list a key fills is a role", (who("Keepers.sweep"), [(b["to"], b.get("filled")) for b in guard("Keepers.sweep").get("by") or []]),
         ("key", [("isKeeper", ["Keepers.setKeeper"])]))
    want("what the people on the list can do is said as a key's power", ((keys.get("isKeeper") or {}).get("cls"), (keys.get("isKeeper") or {}).get("answer")), ("moves", "no"))
    want("the same list, kept as a rank and written through a pointer", who("Ranked.bump"), "key")
    # dangerous: not decided, with the line: filled at deployment; written by anybody for any address
    want("a list filled at deployment is not decided", (who("Seated.bump"), "is filled when the contract is deployed (line" in why("Seated.bump")), ("unknown", True))
    want("a list anybody writes for any address is not decided", (who("Sponsored.bump"), "writes a row of `sponsored` for an address that is not the caller" in why("Sponsored.bump")),
         ("unknown", True))

    # the caller names its own account, or is somebody that account let in itself: no role, and no key
    want("the caller's own account, or somebody it let in", (who("Accounts.withdraw"), guard("Accounts.withdraw").get("own")), ("own", ["onBehalf", "isAuthorized[onBehalf]"]))
    want("the caller's own account, compared in the entry point itself", who("Accounts.leave"), "own")
    want("a person's own account is no key", [k for k in keys if "Accounts.withdraw" in keys[k]["entries"] or "Accounts.leave" in keys[k]["entries"]], [])
    # dangerous: a key writes the list for any account; another way through that is not followed; the name must be one
    # stored address as well, in the same body, in a body the name is handed to, or after it was written again
    want("the same, and a key writes the list for any account", (who("AccountsKeyed.withdraw"), (keys.get("isAuthorized") or {}).get("cls")), ("key", "moves"))
    want("the same, with another way through that is not followed", (who("AccountsVetted.withdraw"), "another way through that this reader does not follow: `vetting.ok(msg.sender)`"
                                                                      in why("AccountsVetted.withdraw")), ("unknown", True))
    want("the name must be one stored address too", (who("AccountsOne.here"), "admin" in [b["to"] for b in guard("AccountsOne.here").get("by") or []]), ("key", True))
    want("the same, checked in a body the name is handed to", (who("AccountsOne.there"), "admin" in [b["to"] for b in guard("AccountsOne.there").get("by") or []]), ("key", True))
    want("a name that is written again before it is compared", who("AccountsOne.rewritten"), "unknown")

    # the caller names the thing it opened itself: its setting is told between users, never as a power of the project
    m = fam.get("Markets2: address(key.hooks)") or {}
    want("the contract a market names sets that market's fee", who("Markets2.setFee"), "own")
    want("that setting is told between users, with its limit", (m.get("joined"), bool(m.get("project")), "at most 10%" in m.get("earned", "")), (True, False, True))
    want("and it is no value of a key", "Markets2.setFee" in by, False)
    # dangerous: the contract the caller names must be one stored address too
    want("the same, and the named contract must be one stored address", (who("Markets2One.setFee"), "compares `key.hooks` with something else as well" in why("Markets2One.setFee")),
         ("unknown", True))

    # a stored number that amounts are only ever taken out of decides a refusal: the compiler refuses to take more
    def said(setter):
        v = by.get(setter)
        return (v["cls"], v["answer"]) if v else ("no value", "")

    want("a number a key writes that nothing reads", said("AllowancesUnread.note"), ("unused", "none"))
    want("the same number, taken from with `-=` on a way out", said("Allowances.grant"), ("stop-out", "no"))
    want("the same, written as `kept = kept - amount`", said("Allowances.grant2"), ("stop-out", "no"))
    want("the line says what refuses", "the compiler refuses the call when more is taken than it holds" in (by.get("Allowances.grant") or {}).get("says", ""), True)
    # a setter that can only add to that number cannot make a taking fail: what it adds is what somebody can take more of
    want("the same number, and the key can only add an amount it chooses", said("AllowancesAdded.grant3"), ("moves", "no"))
    want("the line says who can take more", "whoever holds the entry it adds to can take that much more out" in (by.get("AllowancesAdded.grant3") or {}).get("says", ""), True)
    want("the same, and the amount is worked out by the code", said("AllowancesWorked.settle"), ("open", "unknown"))

    # a limit the setter keeps through a check this reader cannot read as a number is neither "within a limit" nor "no limit"
    want("a charge whose limit is a check written in assembly", said("Packed.setSized"), ("open", "unknown"))
    want("it says which check was not read", "the setter refuses some values through `next.fits()`, a check this reader could not read as a number"
         in (by.get("Packed.setSized") or {}).get("says", ""), True)
    # dangerous: the same check, asked of another argument, limits nothing
    want("the same check asked of another argument", said("Packed.setUnsized"), ("free", "no"))
    # the same for a value packed into a word with what was there: a check on the argument is said, never "no limit"
    want("a packed word whose new part the setter checks", said("Packed.setWord"), ("open", "unknown"))
    want("it says that the check was not carried to the stored word", "what the check leaves of the stored value was not followed" in (by.get("Packed.setWord") or {}).get("says", ""), True)
    want("the same packed word, checked only to be off zero", said("Packed.setWordLoose"), ("free", "no"))

    # a way out that is refused only while a stored time is zero: a key's call that stamps the clock there holds nobody in
    held_by = lambda short: [t["on"] for t in ((r.entry.get(short) or {}).get("tags") or {}).get("pause", [])]
    want("a key's call that only stamps the clock cannot close the way out", held_by("Stamped.leave"), [])
    # dangerous: the key's call stores the time it is given, and zero closes the way out
    want("the same, and the key's call stores what it is given", held_by("StampedAt.leave"), ["openedAt2"])

    # a refusal written as a call of a helper that is proved never to return is a refusal, whatever the helper is called
    want("a guard through a helper that never returns", (who("Bailed.setFee"), [b["to"] for b in guard("Bailed.setFee").get("by") or []]), ("key", ["keeper"]))
    want("the stored address it compares names who holds the key", said("Bailed.setKeeper"), ("holder", "none"))
    want("a limit through that helper", (said("Bailed.setFee"), "at most 5%" in (by.get("Bailed.setFee") or {}).get("says", "")), (("bounded", "partly"), True))
    want("a stop through that helper", said("Bailed.setShut"), ("stop-out", "no"))
    # dangerous: the helper can return, so the limit refuses no value and the comparison refuses no caller
    want("the same limit through a helper that can return", said("Bailed.setFeeSoft"), ("free", "no"))
    want("the same guard through a helper that can return", who("BailedSoft.setShutSoft"), "anyone")


def placed_limits(r, want):
    """A limit counts on the very value it was checked on, and on no other. A limit a helper proves holds after the call;
    a check that was not read is said as that line; a stored value that does not stand in a refusal itself is never said
    to stop it."""
    pw = r.crops.get("powers") or {}
    at = {}
    for v in pw.get("values") or []:
        for w in v["writers"]:
            at[(w["short"], v["name"])] = v

    def said(setter, name="fee"):
        v = at.get((setter, name))
        return (v["cls"], v["answer"]) if v else ("no value", "")

    def text(setter, name="fee"):
        return (at.get((setter, name)) or {}).get("says", "")

    # right: checked in one helper, written in another, on one field of the struct the call gives
    want("a limit checked in a helper, on a field of a struct", (said("FeeSplit.set"), "at most 5%" in text("FeeSplit.set")), (("bounded", "partly"), True))
    # dangerous: the field beside it, which no line checks; and two fields handed on apart, the limit on the other one
    want("the field beside it, which no line checks", said("FeeSplit.set", "other"), ("free", "no"))
    want("two fields handed on apart, the limit checked on the other one", said("FeeCrossed.set"), ("free", "no"))
    # right: zero or inside a band, checked by the function that hands the value back
    want("zero or inside a band, checked where the value is handed back", (said("FeeBanded.set"), "at most 5%" in text("FeeBanded.set")), (("bounded", "partly"), True))
    # dangerous: the first half of the condition is a flag, and without it nothing is refused: said as the line, never a limit
    want("the same shape, behind a flag the caller gives", (said("FeeBandedLoose.set"), "`strict && f > 500`" in text("FeeBandedLoose.set")), (("open", "unknown"), True))
    # dangerous: a helper that hands back early, one asked inside a condition, one whose modifier can skip its body
    want("a helper that hands back early proves nothing", said("FeeEarly.set"), ("free", "no"))
    want("a helper asked inside a condition did not always run", said("FeeAsked.set"), ("free", "no"))
    want("a helper whose modifier can skip its body", said("FeeSkipped.set"), ("free", "no"))
    # dangerous: a limit on what is added at each call is no limit on the sum
    want("a limit on what is added at each call", said("FeeAdded.raise"), ("free", "no"))
    # not decided: a struct in memory changed after the check
    want("a struct in memory, changed after the check", (said("FeeMemo.set"), "can be given another value after the check" in text("FeeMemo.set")), (("open", "unknown"), True))
    # right: a sum kept under a number keeps each part under it. Dangerous: a field outside the sum; a part cut to a smaller type
    want("a part of a sum kept under a number", (said("FeeSums.set", "FeeRules.tax"), said("FeeSums.set", "FeeRules.share")), (("bounded", "partly"), ("bounded", "partly")))
    want("a field that is no part of the sum", said("FeeSums.set", "FeeRules.extra"), ("free", "no"))
    want("a part of the sum that is cut to a smaller type first", said("FeeSumsCut.set"), ("open", "unknown"))
    # dangerous: only a lowest value. Not decided: a check that is no limit this reader can read (a product, a loop over a list)
    want("only a lowest value is kept", said("FeeLow.set"), ("free", "no"))
    want("a product kept under a number", (said("FeeLow.setRate", "rate"), "`r * k <= 1e6`" in text("FeeLow.setRate", "rate")), (("open", "unknown"), True))
    want("a list of fees checked inside a loop", said("FeeListed.set", "fees"), ("open", "unknown"))
    # an amount worked out from the value and compared with the caller's own floor: its limit is said, a stop is not
    want("an amount worked out from it, compared with the caller's floor", (said("FeeFloored.set"), "an amount worked out from it is compared in a refusal" in text("FeeFloored.set"),
                                                                              "at most 5%" in text("FeeFloored.set")), (("bounded", "unknown"), True, True))
    # dangerous: the stored value stands in the refusal itself: read there, copied to a local, read by a small view
    want("the stored wait stands in the refusal", said("FeeWaited.set", "wait"), ("stop-out", "no"))
    want("the same, copied to a local first", said("FeeWaited.set2", "wait2"), ("stop-out", "no"))
    want("the same, read by a small view", said("FeeWaited.set3", "wait3"), ("stop-out", "no"))
    want("the same, handed to a modifier that refuses on what it was handed", said("FeeTimed.set", "validAt"), ("stop-out", "no"))
    # a place that holds an amount worked out from the value stands in a refusal: not decided, with the line. Dangerous: the
    # value itself is copied to that place; the value itself is the amount taken out of what a person keeps
    taken = lambda setter, name: any(l.get("cls") == "stop-out" and "is the amount taken out of a stored number" in l.get("says", "")
                                     for l in (at.get((setter, name)) or {}).get("lines") or [])
    want("an amount worked out from it is kept in a place people's calls take from",
         (said("FeePiled.set"), "what `pile` holds is worked out from it" in text("FeePiled.set")), (("open", "unknown"), True))
    want("the value itself is copied to the place people's calls take from", said("FeePiledSet.set", "room"), ("stop-out", "no"))
    want("the value itself is copied to the mark people's calls are held under", said("FeePiledSet.set2", "room2"), ("stop-out", "no"))
    want("the value itself is the amount taken out of what a person keeps", (said("FeeFlat.set", "flat"), taken("FeeFlat.set", "flat")), (("free", "no"), True))
    want("the same, handed to a helper that takes it out, under a limit", (said("FeeFlat.set2", "flat2"), taken("FeeFlat.set2", "flat2")), (("stop-out", "no"), True))


def helper_folders(r, want):
    """A folder of the source folder whose name says tests or mocks is test code only when no file of the app imports
    it and no deploy script names it. On the fixture, and on small trees written here (nothing of them is compiled)."""
    import tempfile
    aside = r.index.get("aside") or {}
    keys = {k["who"]: k for k in (_values(r)[0].get("keys") or [])}
    # right: nobody uses the folder. Its contract is no entry point of the app, and its key is no key of the app
    want("a folder of mocks nobody uses is read as test code", [(a["folder"], a["files"]) for a in aside.get("aside") or []], [("src/mocks", 1)])
    want("what was read to say so is kept", [(a["read"] > 0, a["scripts"]) for a in aside.get("aside") or []], [(True, 1)])
    want("its contract is no entry point of the app", ("LooseOracle.setPrice" in r.entry, "LooseOracle.setPrice" in r.by), (False, False))
    want("and its key is no key of the app", "boss" in keys, False)
    # dangerous: a contract of the app imports the folder; a deploy script names a contract of the folder
    kept = {k["folder"]: k for k in aside.get("kept") or []}
    want("a folder named like tests that the app imports stays the app",
         (kept.get("src/testing") or {}).get("why"), "a file of the app imports it")
    want("with the line of the import", ((kept.get("src/testing") or {}).get("by"), (kept.get("src/testing") or {}).get("line")), ("src/Wires.sol", 4))
    want("its entry point is one of the app's, behind the address the app's own contract hands it",
         ("WiredOracle.setPrice" in r.entry, [b["to"] for b in ((r.by.get("WiredOracle.setPrice") or {}).get("guard") or {}).get("by") or []], "feeder" in keys), (True, ["feeder"], True))
    want("a folder named like a harness that a deploy script names stays the app",
         ((kept.get("src/harness") or {}).get("why"), (kept.get("src/harness") or {}).get("by")), ("a deploy script names it", "deploy/01_faucet.js"))
    want("its key is a key of the app, and it sends value out", ((r.entry.get("ShippedFaucet.pour") or {}).get("who"), (keys.get("keeper") or {}).get("cls")), ("key", "moves"))

    def tree(files, toml=None):
        top = tempfile.mkdtemp(prefix="fp-helpers-")
        for rel, text in dict(files, **({"foundry.toml": toml} if toml else {})).items():
            full = os.path.join(top, rel)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as fh:
                fh.write(text)
        h = compiler.Project(top).helpers()
        return [a["folder"] for a in h["aside"]], {k["folder"]: k["why"] for k in h["kept"]}

    app, mock = "contract App {}\n", "contract Mock {}\n"
    want("an import written in a comment keeps nothing",
         tree({"src/App.sol": '// import "./mocks/Mock.sol";\n/* import "./mocks/Mock.sol"; */\n' + app, "src/mocks/Mock.sol": mock}), (["src/mocks"], {}))
    want("an import through a path from the project's root",
         tree({"src/App.sol": 'import "src/mocks/Mock.sol";\n' + app, "src/mocks/Mock.sol": mock}), ([], {"src/mocks": "a file of the app imports it"}))
    want("an import this reader cannot place, with the name of a file of the folder, keeps the folder",
         tree({"src/App.sol": 'import {Mock} from "@somewhere/Mock.sol";\n' + app, "src/mocks/Mock.sol": mock}),
         ([], {"src/mocks": "an import this reader could not place carries the name of one of its files"}))
    want("a deploy script written in Solidity that imports the folder",
         tree({"src/App.sol": app, "src/test/Mock.sol": mock, "script/Deploy.s.sol": 'import {Mock} from "../src/test/Mock.sol";\ncontract Deploy {}\n'}),
         ([], {"src/test": "a deploy script imports it"}))
    want("a deploy script that names a file of the folder",
         tree({"src/App.sol": app, "src/test/Mock.sol": "interface IMock {}\n", "scripts/deploy.sh": "forge create src/test/Mock.sol:IMock\n"}),
         ([], {"src/test": "a deploy script names it"}))
    want("a line about deploying, in a file at the project's root, that names a contract of the folder",
         tree({"src/App.sol": app, "src/mocks/Mock.sol": mock, "Makefile": "ship:\n\tforge create \\\n\t  --rpc-url $(RPC) \\\n\t  Mock\n"}),
         ([], {"src/mocks": "a line about deploying names it"}))
    want("a line that runs the tests of the folder keeps nothing",
         tree({"src/App.sol": app, "src/mocks/Mock.sol": mock, "Makefile": "check:\n\tforge test --match-contract Mock\n",
               ".github/workflows/ci.yml": "steps:\n  - run: forge test --match-path src/mocks/Mock.sol\n"}), (["src/mocks"], {}))
    want("a helper folder that a kept helper folder imports is kept too",
         tree({"src/App.sol": 'import "./mocks/Mock.sol";\n' + app, "src/mocks/Mock.sol": 'import "../fuzz/Deep.sol";\n' + mock, "src/fuzz/Deep.sol": "contract Deep {}\n",
               "src/echidna/Alone.sol": "contract Alone {}\n"}),
         (["src/echidna"], {"src/fuzz": "a folder that is read as the app imports it", "src/mocks": "a file of the app imports it"}))
    want("the test folder the project's own settings name inside the source folder",
         tree({"src/App.sol": app, "src/specs/App.t.sol": 'import "../App.sol";\ncontract AppTest {}\n'}, '[profile.default]\nsrc = "src"\ntest = "src/specs"\n'),
         (["src/specs"], {}))
    want("a name that only holds the word is no helper folder",
         tree({"src/App.sol": app, "src/attestations/Mock.sol": mock, "src/contest/Mock2.sol": "contract Mock2 {}\n"}), ([], {}))
    want("a test that imports the folder keeps nothing",
         tree({"src/App.sol": app, "src/mocks/Mock.sol": mock, "test/App.t.sol": 'import "../src/mocks/Mock.sol";\ncontract T {}\n'}), (["src/mocks"], {}))
