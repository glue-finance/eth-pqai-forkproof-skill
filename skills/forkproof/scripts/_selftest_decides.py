"""The part of `selftest.py` that tries what the reader decides by itself, on the small project of `app/selftest/decides`.

Every rule is tried on two cases: one where the automatic answer is right, and one that looks the same and is dangerous.
The second must still be reported: an automatic "fine" that is wrong costs more than a hundred questions saved.
"""
import os

from _common import SKILL
import compiler
import indexer
import left
import open_to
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
        same_address(r, want)
        between_users(r, want)
        who_may(r, want)
        placed_limits(r, want)
        helper_folders(r, want)
        open_to_all(r, want)
        own_takings(r, want)
        one_word(r, want)
        one_stop(want)
        anybody_too(want)
        left_of_the_holders(want)
        whose_vault(want)
        one_seat(want)
        nobody_named(want)
        somebodys_price(want)
        from_a_library(want)
        handed_back(want)
        put_in_its_place(want)
        put_together(want)
        code_it_picks(want)
        odd_file(want)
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
    want("a contract the key names, whose failure stops a way out", said("Hooked.setBare"), ("stop-out", "no"))
    want("the refusal is said", "stops the call" in text("Hooked.setBare"), True)
    # an address that receives the app's own fee. Dangerous: an address handed to another contract
    want("an address that receives a transfer of the app's fee", said("Handed.setPayee"), ("receives", "none"))
    want("an address handed to another contract is not decided", said("Handed.setSink"), ("open", "unknown"))
    want("it names the line it could not follow", [l["line"] > 0 and "settle" in l.get("text", "") for l in (by.get("Handed.setSink") or {}).get("stuck", [])][:1], [True])
    # a limit that is proved and one line that is not followed: nothing milder than "no" is concluded
    want("a charge under a limit, also handed to another contract", said("HandedOn.setBps"), ("bounded", "unknown"))
    want("what was followed is still told", "at most 5%" in text("HandedOn.setBps") and text("HandedOn.setBps").startswith("Not decided"), True)
    # a value that goes into code inherited from a folder of libraries, which runs as the contract's own. Right: a number that
    # comes back out of it into a payment, and one that only sizes what the app keeps for itself. Dangerous: one that a check of
    # the library compares, before a payment
    want("a charge worked out by an inherited function that cannot write", said("Figured.setBps"), ("bounded", "partly"))
    want("the same number handed to an inherited function that writes", said("Granted.setBps"), ("split", "none"))
    want("it names the lines of the library", sorted({l["file"] for l in (by.get("Granted.setBps") or {}).get("lines", []) if "a part worked out with it" in l.get("says", "")}), ["lib/bases/Bases.sol"])
    want("a number handed to an inherited modifier, which refuses above it", said("Gated.setMost"), ("stop-out", "no"))
    want("it names the call it can hold", "`Gated.leave` pays people out" in text("Gated.setMost"), True)
    # a key that names the next key has that key's powers too; a key-only call that moves value; assembly not followed
    keys = {k["who"]: k for k in pw.get("keys") or []}
    want("a key that only names the next key is given that key's powers", (keys.get("pending") or {}).get("answer"), "no")
    acts = [(a["cls"], a["line"]["text"]) for a in (keys.get("owner") or {}).get("acts") or []]
    want("a call only the key can make that sends value where it names", any(c == "moves" and "transfer" in t for c, t in acts), True)
    want("a write in assembly at a slot no declaration names is a line not followed", any(c == "open" and "sstore" in t for c, t in acts), True)
    want("a call only the key can make that sends value to an address the key keeps in storage", any(c == "moves" and "vault" in t for c, t in acts), True)
    seeds = [(a["cls"], a["line"]["text"]) for a in (keys.get("steward") or {}).get("acts") or []]
    want("a call only the key can make whose whole effect is in an inherited body", any(c == "moves" and "units[to] += amount" in t for c, t in seeds), True)
    # the answer of the question: the worst of the keys, in words
    q = r.answer.get("C-KEY") or {}
    want("the question about the keys is answered from the values", (q.get("answer"), "was followed to the lines that read it" in q.get("text", "")), ("no", True))


def same_address(r, want):
    """`if (asset == feeToken) feeToken.burn(x);`: in that branch the stored address is the token the call is about already."""
    pw, by = _values(r)
    hits = lambda setter: [ln["cls"] for ln in by[setter]["lines"]]
    halts = lambda setter: sorted({(h["runs"], h["picks"]) for h in by[setter]["halts"]})
    # right: a token that breaks there breaks its own calls, and the refusal of its own code is caught
    for name, how in (("SameToken", "a branch"), ("SameInside", "a function that reads it again"), ("SameEarly", "the other case leaves first"),
                      ("SameCopied", "a copy in a local, asked together with something else")):
        want(f"the token of the call compared with a stored one, {how}: it brings no code in", "runs" in hits(name + ".setFeeToken"), False)
        want(f"the token of the call compared with a stored one, {how}: it stops nothing", halts(name + ".setFeeToken"), [])
    # half: no foreign code, and the key names the token whose own `burn` runs with nothing that catches a refusal
    want("the same, and a refusal by the token named is not caught", halts("SameNamed.setFeeToken"), [(False, True)])
    want("it says that only the calls about that token stop", "stops the calls about that address, and no other" in by["SameNamed.setFeeToken"]["says"], True)
    # dangerous: the comparison does not hold where the address is used
    for name, how in (("SameAlways", "used after the branch"), ("SameOther", "used in the branch of every other token"), ("SameEither", "one of two conditions is enough"),
                      ("SameCalled", "used after a call to code outside"), ("SameMoved", "another address is stored first"), ("SameBoth", "both sides are written by a key")):
        want(f"a stored address compared with the token of the call, {how}", (hits(name + ".setFeeToken")[0], halts(name + ".setFeeToken")), ("runs", [(True, False)]))
    want("the address stored first, in the function the branch runs", hits("SameMoved.setNext")[0], "runs")
    want("two records of one kind, one compared and the other used", hits("SameTwins.setSides")[0], "runs")
    want("two copies of one contract, the token of one compared and the token of the other used", hits("SameCopy.setFeeToken")[0], "runs")
    # and a bad token that stops the calls about every other token stays a finding
    want("one bad token of a list stops everybody's claim", (by["SameList.add"]["cls"], by["SameList.add"]["answer"]), ("stop-out", "no"))
    # an outside call that names the token beside whoever is paid: the token is nobody who is paid
    want("a share of the fee taken in through `take(token, to, amount)`", by["SameTake.setShare"]["cls"], "split")
    want("the same share, taken for the caller", by["SameTakeUser.setShare"]["cls"], "bounded")
    # assembly that hands the yes or no of a call to a name stops nothing by itself; a line that refuses on that name does
    want("a balance asked in assembly, with no answer read as zero", halts("AskedSoft.setFeed"), [])
    want("the same, and the function refuses without an answer", halts("AskedHard.setFeed"), [(True, False)])
    # the yes or no of a call given back by one function is followed to the line that refuses on it
    want("a refusal that is read, and stops nothing", (halts("ToldSoft.setHook"), by["ToldSoft.setHook"]["waits"]), ([], []))
    want("the same call, and the function that asked for it refuses", halts("ToldHard.setHook"), [(True, False)])
    want("the same, two functions further, in a branch that does something first", halts("ToldFar.setHook"), [(True, False)])
    want("the yes or no handed to a contract of somebody else", (by["ToldAway.setHook"]["answer"], len(by["ToldAway.setHook"]["waits"])), ("unknown", 1))
    want("the token of the call compared with a stored one, a refusal that nobody reads", (halts("SameTold.setFeeToken"), by["SameTold.setFeeToken"]["waits"]), ([], []))
    want("the same, and the function refuses when it was refused", halts("SameToldHard.setFeeToken"), [(False, True)])
    want("the same, and the block itself can end the call", [w["fn"] > 0 for w in by["AskedOwn.setFeed"]["waits"]][:1], [True])


def between_users(r, want):
    """What the holder of one entry among many can set. Where anybody opens such an entry it is a fact about that entry; where
    only the project names the holders it is a power of the project. Only what a line shows is said."""
    pw, by = _values(r)
    fam = {u["family"]: u for u in pw.get("users") or []}

    def of(label):
        return fam.get(label) or {}

    pools, shut, lockers, desks = of("Pools: pools.holder"), of("PoolsShut: pools.holder"), of("Lockers: lockers.holder"), of("Desks: desks.holder")
    # an entry anybody opens, whose settings other people's calls read: told between users, with its limit
    want("an entry anybody opens, read by other people's calls", (pools.get("reaches"), pools.get("makers"), bool(pools.get("project"))), (True, ["Pools.open"], False))
    want("the deposit is out of the holder's reach", pools.get("deposit", "").startswith("No amount worked out from a person's own deposit"), True)
    want("what people earned is in reach, within the limit read", "at most 20%" in pools.get("earned", ""), True)
    want("no refusal of theirs reads it", pools.get("refuses", "").startswith("No refusal in a call other people make"), True)
    want("the holder can give the power up, with the line", pools.get("giveUp", "").startswith("Yes") and "line" in pools.get("giveUp", ""), True)
    want("a holder's setting is no power of the project", "Pools.setCut" in by, False)
    # dangerous: the holder's switch stands in the refusal of a call that pays people out
    want("the same, and the holder's switch stands in a refusal of a way out", ("`PoolsShut.leave`, which pays people out" in shut.get("refuses", ""), "`Pool.shut`, line" in shut.get("refuses", "")), (True, True))
    want("no such call can be refused is not said then", "No refusal" in shut.get("refuses", ""), False)
    want("no call gives that power up", shut.get("giveUp", "").startswith("No call"), True)
    # an entry only its holder fills: it concerns nobody else
    want("an entry only its holder fills", lockers.get("reaches"), False)
    # dangerous: only a key of the project makes the holders, so the holder's power is the project's
    want("an entry only the project's key opens", (bool(desks.get("project")), desks.get("answer")), (True, "no"))
    # dangerous: a call open to everybody that only clears a holder opens nothing; the deployment names the only holder; a
    # contract that shares the code lets anybody open, and this one does not; a struct of the same name in another contract
    for label, makers in (("DesksCleared: desks.holder", ["DesksCleared.open"]), ("HallsBorn: halls.holder", ["HallsBorn.constructor"]), ("Rooms: rooms.holder", ["Rooms.open"])):
        u = of(label)
        want(f"only the project names the holders of `{label}`", (bool(u.get("project")), u.get("makers"), u.get("answer")), (True, makers, "no"))
    halls = of("HallsOpen: halls.holder")
    want("the contract beside it, where anybody opens one", (bool(halls.get("project")), halls.get("makers"), halls.get("by")), (False, ["HallsOpen.open"], ["HallsOpen.harvest"]))
    want("a struct of the same name says nothing about this contract", shut.get("makers"), ["PoolsShut.open"])

    # not decided: another contract of the app opens them, and who may ask that contract is not followed from here
    kiosk = of("Kiosks: kiosks.holder")
    want("entries another contract of the app opens", (bool(kiosk.get("project")), kiosk.get("answer"), "was not followed" in kiosk.get("says", "")), (True, "unknown", True))
    # not decided: the holder and the cut share one word, so no sentence about them says "no"
    booth = of("Booths: holderOf(id)")
    want("a holder kept in one word with other values", [booth.get(k, "")[:len(t)] == t for k, t in (("giveUp", "Not decided: the holder is kept in `heads`"),
         ("earned", "Whether `heads` changes"), ("refuses", "Not decided"), ("deposit", "Not decided"))], [True] * 4)

    # a person's own stake: who holds it is no setting, a step everybody runs is no setting, and nothing more is said than
    # the lines show: a keeper's call for that stake reads its terms
    stake = of("Stakes: stakes.holder")
    want("the settings of a person's own stake", (stake.get("setters"), sorted(j["name"] for j in stake.get("items") or [])), (["Stakes.setTerms"], ["Stake.fee", "Stake.wait"]))
    want("who holds it is handed over, not set", stake.get("passes"), ["Stakes.hand"])
    want("a step every caller runs is no setting", stake.get("steps"), ["Stake.turn"])
    want("its terms are read in the refusal of the keeper's call", "`Stake.wait`, line" in stake.get("refuses", ""), True)
    # dangerous: the holder hands the number in on the line other people run too: a setting
    want("the same line, and the holder hands the number in", (of("Prices: shelves.holder").get("steps"), [j["name"] for j in of("Prices: shelves.holder").get("items") or []]), ([], ["Shelf.price"]))
    # dangerous: what the holder of any entry writes is shared by every entry
    stalls = of("Stalls: stalls[id]")
    want("one value for every entry, written by any holder", "`cutOfAll` is one value for the whole contract" in stalls.get("shared", ""), True)
    want("a value kept for each entry is not said to be shared", [u["family"] for u in fam.values() if u.get("shared")], ["Stalls: stalls[id]"])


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
    want("the same list, in rows of a struct whose name another contract uses too", who("Seats.sweep"), "key")
    want("anybody writes a row through a pointer that is not traced", (who("SeatsAsked.sweep"), "`SeatsAsked.ask` writes" in why("SeatsAsked.sweep")), ("unknown", True))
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
    want("that setting is told between users, with its limit", (m.get("reaches"), bool(m.get("project")), "at most 10%" in m.get("earned", "")), (True, False, True))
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
    want("what was read to say so is kept", [(a["read"] > 0, a["scripts"]) for a in aside.get("aside") or []], [(True, 2)])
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


def open_to_all(r, want):
    """Who may use the contracts, asked of one contract of `Bounds.sol` at a time. Other protocols, the app's own inner calls
    and whoever holds an entry anybody can open close nothing. A list a key fills does."""
    def said(*names):
        d = dict(r.dep, entries=[e for e in r.dep["entries"] if e["short"].split(".")[0] in names])
        return open_to.run(r.index, d)

    def pair(what, right, wrong, answer="partly"):
        want(what, said(*right)["answer"], "yes")
        want(what + ": the case that looks the same", said(*wrong)["answer"], answer)

    # a list a key fills decides who helps with the pictures, or who may be paid extra. Dangerous: it decides who may write or put in
    pair("a list that closes nothing a person calls", ["Wall"], ["WallClosed"])
    pair("a list that only adds something", ["Rewarded"], ["Club"])
    want("the list and the call that fills it are named", all(x in said("Club")["text"] for x in ("`member`", "`Club.setMember`")), True)
    # another protocol calls the app back: people come through it. Dangerous: the call back asks a list
    pair("a call back of another protocol", ["Counter"], ["CounterClosed"])
    want("a switch for everybody is no choice among people", said("CounterHeld")["answer"], "yes")
    # one contract of the app calls another one, fixed in code or found in the deploy script. Dangerous: a list on the way
    pair("a call inside the app", ["Front", "Back"], ["FrontClosed", "BackClosed"])
    want("the same, with the address given by hand after the deployment", said("FrontByHand", "BackByHand")["answer"], "yes")
    want("a call inside the app is said as that", "called by another contract of the app, never by a person" in said("Front", "Back")["text"], True)
    # whoever holds an entry. Dangerous: only a key opens one
    pair("an entry anybody can open", ["Pools"], ["Desks"])
    want("the call that opens one is named", "`Pools.open`" in said("Pools")["text"], True)
    want("the call only a key opens one with is named", "`Desks.open`" in said("Desks")["text"], True)
    pair("an account of one's own", ["Accounts"], ["Desks"])
    want("a turn everybody waits for", said("Turns")["answer"], "yes")
    # a refusal on an entry that is taken already. Dangerous: a key can write what it reads, for one entry among many
    pair("a refusal on what is taken already", ["Opened"], ["OpenedOther"])
    want("the same, with the key's write after the reading", said("OpenedLate")["answer"], "partly")
    # an early end that lets everybody else go on. Dangerous: the next line refuses everybody else, or the call refuses on the answer
    want("the hook of an entry, named by whoever calls", (said("Swapped")["answer"], r.entry["Swapped.move"]["who"]), ("yes", "anyone"))
    pair("an early end for one address", ["Skipped"], ["SkippedClosed"], "no")
    want("an early end that hands back what the call refuses on", said("SkippedAsked")["answer"], "no")


def own_takings(r, want):
    """What a key takes out of a counter: the app's own part only when the counter grows by shares and pays nobody else."""
    pw, _ = _values(r)
    held = {r.fns[str(f)]["short"]: x["is"] for f, x in (pw.get("purse") or {}).items()}
    acts = {}
    for k in pw.get("keys") or []:
        for a in k["acts"]:
            acts.setdefault(r.fns[str(a["entry"])]["short"], set()).add(a["cls"])
    want("a counter that grows by a share", (held.get("DrawerShare.collect"), acts.get("DrawerShare.collect")), ("own", {"earned"}))
    want("a counter of the whole of what was paid", (held.get("DrawerPaid.collect"), acts.get("DrawerPaid.collect")), ("open", {"open"}))
    want("a share counted beside the whole amount", (held.get("DrawerTwice.collect"), acts.get("DrawerTwice.collect")), ("open", {"open"}))
    for name, why in (("Whole", "the counter of what people put in"), ("Shared", "a counter people are paid out of"), ("Other", "another amount than the one taken off"),
                      ("Loose", "an unchecked counter"), ("Many", "one taking sent to many")):
        want(why, (held.get(f"Drawer{name}.collect") or "", acts.get(f"Drawer{name}.collect")), ("", {"moves"}))
    # before Solidity 0.8 nothing checks `counter -= amount`: only a counter that is set to zero still holds the payment
    was, indexer._checks_arithmetic = indexer._checks_arithmetic, lambda *a: False
    try:
        old = {f["short"]: bool(f.get("purse")) for f in indexer.build(r.project)["functions"].values()}
    finally:
        indexer._checks_arithmetic = was
    want("the same payments in a file whose arithmetic nobody checks", (old.get("DrawerPaid.collect"), old.get("DrawerShare.collect")), (False, True))


def one_word(r, want):
    """Several values in one stored word: a call that changes a part of it is no proof about the other parts."""
    _, by = _values(r)
    said = lambda short: (by[short]["cls"], by[short]["answer"]) if short in by else ("no value", "")
    want("a key's call that changes one part of a word", said("WordPart.setFee"), ("open", "unknown"))
    want("a key's call that writes the whole word", said("WordWhole.setWord")[1] in ("no", "partly"), True)
    # a mark a key's call writes: whether it can stop anybody is one answer, wherever it is asked
    want("a mark the key writes only where it stands", said("Opened.setDayFee"), ("figure", "partly"))
    marks = {v["writers"][0]["short"]: (v["cls"], v["answer"]) for v in (r.crops.get("powers") or {}).get("values") or [] if v["name"] == "Day.seen"}
    want("the mark itself", marks.get("Opened.setDayFee"), ("stands", "none"))
    want("the same mark, written for any entry the key names", (marks.get("OpenedOther.setDayFee"), marks.get("OpenedLate.setDayFee")), (("stop", "partly"),) * 2)
    stops = {v["writers"][0]["short"]: ([r.fns[str(e)]["short"] for e in v["outs"]], v["answer"]) for v in (r.crops.get("powers") or {}).get("values") or []
             if v["name"] in ("openedAt", "openedAt2")}
    want("a clock the key's call stamps holds no way out", stops.get("Stamped.setFee"), ([], "partly"))
    want("the same clock, set to what the key gives", stops.get("StampedAt.setOpened"), (["StampedAt.leave"], "no"))


STOPS = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;
interface ICoin { function transfer(address to, uint256 amount) external returns (bool); function transferFrom(address from, address to, uint256 amount) external returns (bool); }
contract Box {
    ICoin public immutable coin;
    address public immutable boss = msg.sender;
    uint256 public most = type(uint256).max;
    uint256 public wait = 1 days;
    uint256 public total;
    mapping(address => uint256) public held;
    mapping(address => uint256) public since;
    constructor(ICoin coin_) { coin = coin_; }
    function put(uint256 amount) external {
        total += amount;
        require(PUT);
        held[msg.sender] += amount;
        since[msg.sender] = block.timestamp;
        coin.transferFrom(msg.sender, address(this), amount);
    }
    function take(uint256 amount) external {
        require(TAKE);
        held[msg.sender] -= amount;
        total -= amount;
        coin.transfer(msg.sender, amount);
    }
    SETTER
}
"""


SHARED = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
interface IFeed { function rate(uint256 id) external view returns (uint256); function push(uint256 id, uint256 to) external; }
contract Loans {
    struct Row { uint128 at; uint256 owed; uint256 extra; }
    mapping(uint256 => Row) public rows;
    mapping(address => uint256) public put;
    address public immutable boss = msg.sender;
    IFeed public immutable feed;
    constructor(IFeed f) { feed = f; }
    function open(uint256 id) external { require(rows[id].at == 0); rows[id].at = uint128(block.timestamp); }
    function deposit() external payable { put[msg.sender] += msg.value; }
    function leave(uint256 id) external {
        uint256 got = put[msg.sender] * (1e18 + rows[id].owed + rows[id].extra) / 1e18;
        put[msg.sender] = 0;
        payable(msg.sender).transfer(got);
    }
    function _grow(uint256 id, uint256 more) internal { STEP }
    OPEN
    KEYS
}
"""

VAULTS = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
interface IOwned { function owner() external view returns (address); }
contract Desk {
    mapping(address => uint256) public price;
    mapping(address => uint256) public earned;
    address public main;
    address public immutable boss = msg.sender;
    modifier onlyIts(address vault) { require(msg.sender == IOwned(WHOSE).owner(), "its owner"); _; }
    function setMain(address to) external { require(msg.sender == boss); main = to; }
    function setPrice(address vault, uint256 to) external onlyIts(vault) { price[vault] = to; }
    function serve(address vault) external payable { require(msg.value == price[vault]); earned[vault] += msg.value; }
    function collect(address vault, address payable to) external onlyIts(vault) { uint256 got = earned[vault]; earned[vault] = 0; to.transfer(got); }
}
"""


def _built(source, written=None, library=None):
    """A project of one file, read as a person's project is. `written`: the text of its `.forkproof/dependencies.json`. `library`: a
    file of a library it can import, `lib/bases/Base.sol`."""
    import tempfile
    with tempfile.TemporaryDirectory(prefix="fp-one-") as top:
        os.makedirs(os.path.join(top, "src"))
        with open(os.path.join(top, "src", "One.sol"), "w", encoding="utf-8") as fh:
            fh.write(source)
        if library is not None:
            os.makedirs(os.path.join(top, "lib", "bases"))
            with open(os.path.join(top, "lib", "bases", "Base.sol"), "w", encoding="utf-8") as fh:
                fh.write(library)
        if written is not None:
            os.makedirs(os.path.join(top, ".forkproof"))
            with open(os.path.join(top, ".forkproof", "dependencies.json"), "w", encoding="utf-8") as fh:
                fh.write(written)
        project = compiler.Project(top)
        index = indexer.build(project)
        return index, serve.build_all(project, index)


def anybody_too(want):
    """What a key's call does that anybody can do as well is no power of the key. One line more in the open call, one number the key
    picks, one step before it that another contract sees, or one question about who is calling, and it is one."""
    grow = "rows[id].owed += feed.rate(id) * (block.timestamp - rows[id].at); rows[id].at = uint128(block.timestamp); more;"
    boss, some = 'require(msg.sender == boss, "boss"); ', 'require(rows[id].at != 0, "none"); '
    opened = "function grow(uint256 id) external { " + some + "_grow(id, 0); }"
    key = lambda body: "function set(uint256 id, uint256 to) external { " + boss + body + " }"
    for what, step, call, keys, must in (
            ("the same step, open to everybody", grow, opened, key(some + "_grow(id, 0); rows[id].extra = to > 9 ? 9 : to;"), False),
            ("the open call itself, called by the key's call", grow, opened.replace("external", "public"), key("grow(id); rows[id].extra = to;"), False),
            ("a number the key picks", grow.replace("more;", "rows[id].owed += more;"), opened, key(some + "_grow(id, to);"), True),
            ("a wait the key's call does not have", grow, opened.replace(some, some + 'require(block.timestamp > rows[id].at + 1 days, "wait"); '), key(some + "_grow(id, 0);"), True),
            ("a refusal after the step the key's call does not have", grow, opened.replace("_grow(id, 0);", '_grow(id, 0); require(rows[id].owed < 1e18, "most");'), key(some + "_grow(id, 0);"), True),
            ("the same refusal, which the key's call makes before the step", grow, opened.replace("_grow(id, 0);", '_grow(id, 0); require(rows[id].owed < 1e18, "most");'),
             key(some + 'require(rows[id].owed < 1e18, "most"); _grow(id, 0);'), True),
            ("another entry than the one that was checked", grow, opened, key(some + "id = to; _grow(id, 0);"), True),
            ("a feed the key's call moves first", grow, opened, key(some + "feed.push(id, to); _grow(id, 0);"), True),
            ("a step that asks who is calling", grow.replace("more;", "if (msg.sender == boss) rows[id].owed += 1e18;"), opened, key(some + "_grow(id, 0);"), True),
            ("the same lines in another order", grow, opened.replace("_grow(id, 0);", "rows[id].extra = 7; _grow(id, 0);"), key(some + "_grow(id, 0); rows[id].extra = 7;"), True),
            ("the same step, taken a second time with a number the key picks", grow.replace("more;", "rows[id].owed += more;"), opened, key(some + "_grow(id, 0); _grow(id, to);"), True),
            ("a step nobody else can take", grow, "", key(some + "_grow(id, 0);"), True)):
        index, built = _built(SHARED.replace("STEP", step).replace("OPEN", call).replace("KEYS", keys))
        got = {v["name"] for v in ((built.get("crops") or {}).get("powers") or {}).get("values", [])} if index.get("ok") else index.get("errors")
        want(f"{what}: is `Row.owed` a value the key can write", "Row.owed" in got, must)


STALL = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract Stall {
    address public immutable boss = msg.sender; uint256 public count; uint256 public cut; mapping(uint256 => address) public stalls; mapping(uint256 => uint256) public cutOf; mapping(address => uint256) public earned;
    function open(address who) external { CHECK stalls[++count] = who; }
    function setCut(uint256 id, uint256 to) external { require(msg.sender == stalls[id], "holder"); SET = to; }
    function give(address who) external payable { earned[who] += msg.value; }
    function take(uint256 id) external { uint256 due = earned[msg.sender]; earned[msg.sender] = 0; payable(msg.sender).transfer(due - due * SET / 10_000); }
}
"""


def left_of_the_holders(want):
    """What `review.py --left` gives the AI about them: a value every entry shares and any holder writes; not one kept for each entry,
    and no value of an entry anybody opens."""
    for what, check, place, says in (
            ("a value every entry shares", "", "cut", True),
            ("the same, kept for each entry", "", "cutOf[id]", False),
            ("the same, and a key hands the entries out", 'require(msg.sender == boss, "boss");', "cutOf[id]", False)):
        index, built = _built(STALL.replace("CHECK", check).replace("SET", place))
        text = left.run(built, type("Nowhere", (), {"root": os.path.join(os.sep, "no-such-folder")})())
        want(f"what is left for the AI: {what}", ("every entry shares" in text, "`cut` is one value for the whole contract" in text), (says, says))


def whose_vault(want):
    """The owner of a contract that whoever calls names is the holder of one entry among many. The owner of a contract the app
    keeps is a key, whatever else the caller names."""
    for what, whose, must in (("the owner of the vault the caller names", "vault", ("own", "own")), ("the owner of the one vault the app keeps", "main", ("key", "key"))):
        index, built = _built(VAULTS.replace("WHOSE", whose))
        who = {e["short"]: e["who"] for e in (built.get("depend") or {}).get("entries", [])}
        kept = lambda w: "key" if w == "unknown" else w         # a key whose holder the code does not say is a key as well
        want(what, tuple(kept(who.get(f"Desk.{f}")) for f in ("setPrice", "collect")), must)


SEATS = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract Seats {
    bytes32 constant ADMIN = keccak256("admin");
    uint256 public term;
    uint256 public fee;
    mapping(bytes32 => address) public holder;
    mapping(uint256 => address) public chair;
    mapping(uint256 => address) public tenant;
    mapping(uint256 => uint256) public rent;
    modifier onlyRole(bytes32 role) { require(holder[role] == msg.sender); _; }
    modifier onlyChair(uint256 at) { require(chair[at] == msg.sender); _; }
    modifier onlyTenant(uint256 id) { require(tenant[id] == msg.sender); _; }
    function next() external { term += 1; }
    function byRole(uint256 to) external onlyRole(ADMIN) { fee = to; }
    function byTerm(uint256 to) external { require(chair[term] == msg.sender); fee = to; }
    function byCheck(uint256 to) external { _seated(term); fee = to; }
    function _seated(uint256 at) internal view { require(holder[bytes32(at)] == msg.sender); }
    function byHash(uint256 to) external { require(holder[keccak256(abi.encode(term, "chair"))] == msg.sender); fee = to; }
    function now_(uint256 to) external onlyChair(term) { fee = to; }
    function then_(uint256 at, uint256 to) external onlyChair(at) { rent[at] = to; }
    function byTenant(uint256 id, uint256 to) external onlyTenant(id) { rent[id] = to; }
    function byOwn(uint256 id, uint256 to) external { uint256 at = id + 1; require(tenant[at] == msg.sender); rent[at] = to; }
}
"""


def one_seat(want):
    """An entry the caller picks belongs to one person among many. An entry the app picks (a role by its fixed name, the term that
    runs now) is one address, whoever calls: a key, also when the pick is handed to a modifier or an inner check."""
    index, built = _built(SEATS)
    who = {e["short"].split(".")[1]: e["who"] for e in (built.get("depend") or {}).get("entries", [])}
    for f, must in (("byRole", "key"), ("byTerm", "key"), ("byCheck", "key"), ("byHash", "key"), ("byTenant", "own"), ("byOwn", "own"),
                    ("now_", "key"), ("then_", "own")):             # one check for both: each path says which entry it picks
        want(f"who may call `{f}`", who.get(f), must)


PLAN = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
interface ICoin { function transfer(address to, uint256 amount) external returns (bool); function transferFrom(address from, address to, uint256 amount) external returns (bool); }
contract Plan {
    ICoin public immutable coin;
    address public immutable vault;
    uint256 public rate;
    mapping(address => uint256) public held;
    constructor(ICoin coin_, address vault_) { coin = coin_; vault = VAULT; }
    modifier onlyVault() { require(msg.sender == vault, "vault"); _; }
    function put(uint256 amount) external { coin.transferFrom(msg.sender, address(this), amount); held[msg.sender] += amount; }
    function setRate(uint256 to) external onlyVault { rate = to; }
    function pull(address to, uint256 amount) external onlyVault { coin.transfer(to, amount); }
    function owed(address who) external view returns (uint256) { return held[who] * rate / 1e18; }
    LEAVE
}
"""


def nobody_named(want):
    """An address fixed at the creation can be another contract of the app or a person, and the code does not say which. What it can do
    is not decided: it is not called a key, and it is not called fine. The one who deploys is a person: a key."""
    leave = "function leave() external { uint256 got = held[msg.sender] * rate / 1e18; held[msg.sender] = 0; coin.transfer(msg.sender, got); }"
    for what, vault, out, must in (
            ("an address given at the creation, or whoever deploys", "vault_; } address public immutable boss = msg.sender; function none() internal {", leave, ("no", "yes", "no")),
            ("an address given at the creation", "vault_", leave, ("unknown", "yes", "unknown")),
            ("the same, and people have no way out of their own", "vault_", "", ("unknown", "unknown", "unknown")),
            ("whoever deploys", "msg.sender", leave, ("no", "yes", "no")),
            ("whoever deploys, and people have no way out of their own", "msg.sender", "", ("no", "no", "no"))):
        source = PLAN.replace("VAULT;", vault if "none()" in vault else vault + ";").replace("LEAVE", out)
        index, built = _built(source.replace("msg.sender == vault", "msg.sender == vault || msg.sender == boss") if "boss" in vault else source)
        q = {q["id"]: q for p in (built.get("crops") or {}).get("properties", []) for q in p["questions"]}
        want(what, tuple((q.get(i) or {}).get("answer") for i in ("C-KEY", "C-OUT", "S-OUTSIDE")), must)
        want(what + ", in words", ("the code does not say whether a contract or a person is there" in (q.get("C-KEY") or {}).get("text", ""),
                                   "stays for good" in (q.get("C-OUT") or {}).get("text", "")), (vault == "vault_", False))


DESK = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
interface IFrom { function ASK() external view returns (uint256); }
contract Answers IS { function ASK() external view returns (uint256) { return address(this).balance; } }
contract Desk {
    IFrom public immutable from;
    mapping(address => uint256) public held;
    constructor(IFrom from_) { from = from_; }
    function put() external payable { held[msg.sender] += msg.value; }
    function leave() external { uint256 got = held[msg.sender] * from.ASK() / 1e18; held[msg.sender] = 0; payable(msg.sender).transfer(got); }
    MORE
}
"""


def somebodys_price(want):
    """A price another contract is asked for is a feed, whatever its interface is called. One the app's own contract answers is none,
    and a function of the asking contract that has the same name by accident does not make the feed the app's own."""
    alone = DESK.replace("contract Answers IS { function ASK() external view returns (uint256) { return address(this).balance; } }\n", "")
    for what, source, must in (
            ("a price of a contract nobody here answers", alone.replace("ASK", "price").replace("MORE", ""), ("no", "partly")),
            ("a contract that is called a feed", alone.replace("ASK", "current").replace("IFrom", "IRateFeed").replace("MORE", ""), ("no", "partly")),
            ("the same, and the asking contract has a function of that name", alone.replace("ASK", "price").replace("MORE", "function price() external view returns (uint256) { return from.price(); }"), ("no", "partly")),
            ("a price a contract of the app works out", DESK.replace("IS", "is IFrom").replace("ASK", "price").replace("MORE", ""), ("yes", "yes")),
            ("the same, by its function and not by inheritance", DESK.replace("IS", "").replace("ASK", "price").replace("MORE", ""), ("yes", "yes")),
            ("the price of a share, worked out by the vault itself", alone.replace("ASK", "sharePrice").replace("MORE", ""), ("yes", "yes"))):
        index, built = _built(source)
        q = {q["id"]: q for p in (built.get("crops") or {}).get("properties", []) for q in p["questions"]}
        want(what, tuple((q.get(i) or {}).get("answer") for i in ("C-OUT", "S-OUTSIDE")), must)


LIBRARY = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
interface ICoinB { function transfer(address, uint256) external returns (bool); function transferFrom(address, address, uint256) external returns (bool); }
abstract contract Pool {
    ICoinB public immutable coin; mapping(address => uint256) internal kept; uint256 internal total; uint256 internal round;
    constructor(ICoinB c) { coin = c; }
    function balanceOf(address who) public view returns (uint256) { return kept[who]; }
    function put(uint256 amount) public virtual { require(amount <= room()); coin.transferFrom(msg.sender, address(this), amount); _enter(msg.sender, amount); }
    function leave(uint256 amount) public virtual { _exit(msg.sender, amount); }
    function hand(address to, uint256 amount) public virtual { require(to != address(0)); _move(msg.sender, to, amount); }
    function fine(uint256 n) internal pure virtual returns (bool) { return n <= 500; }
    function room() public view virtual returns (uint256) { return type(uint256).max; }
    function _enter(address who, uint256 amount) internal virtual { _make(who, amount); }
    function _exit(address who, uint256 amount) internal virtual { _unmake(who, amount); coin.transfer(who, amount); }
    function _make(address who, uint256 amount) internal { require(who != address(0)); _move(address(0), who, amount); }
    function _unmake(address who, uint256 amount) internal { require(who != address(0)); _move(who, address(0), amount); }
    function _move(address from, address to, uint256 amount) internal virtual {
        if (from == address(0)) { TOTAL } else { uint256 had = kept[from]; if (had < amount) revert(); unchecked { kept[from] = had - amount; } }
        if (to == address(0)) { unchecked { total -= amount; } } else { unchecked { kept[to] += amount; } }
    }
}
"""


def from_a_library(want):
    """`contract Vault is Pool`, where `Pool` stands in a folder of libraries: people call `put` and `leave` of the vault, so what a
    key can do to them is asked of the whole contract, the inherited part included."""
    head = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
import {Pool, ICoinB} from "../lib/bases/Base.sol";
"""
    boss, none = 'require(msg.sender == boss, "boss"); ', ""
    vault = lambda body, name="Vault", kind="contract", args="(ICoinB c) Pool(c)": \
        f"{kind} {name} is Pool {{ address public immutable boss = msg.sender; uint256 public set; bool public shut; constructor{args} {{}} {body} }}\n"
    shuts = f"function flip(bool on) external {{ {boss}shut = on; }}"
    sets = f"function to(uint256 n) external {{ {boss}set = n; }}"
    capped = f"function to(uint256 n) external {{ {boss}require(n <= 500); set = n; }}"
    checked = "total += amount;"
    asked = f"function to(uint256 n) external {{ {boss}require(fine(n)); set = n; }}"
    charged = " function _enter(address who, uint256 n) internal override { super._enter(who, n - n * set / 10_000); }"
    for what, total, source, must in (
            ("no key at all", checked, vault(none), ("yes", "yes", "yes", "yes", "yes")),
            # what the vault writes in place of a step of the library runs inside the library's own calls
            ("a step of the way out that a key can shut", checked, vault(shuts + " function _exit(address who, uint256 n) internal override { require(!shut); super._exit(who, n); }"), ("yes", "no", "no", "no", "yes")),
            ("the same switch on the way in", checked, vault(shuts + " function _enter(address who, uint256 n) internal override { require(!shut); super._enter(who, n); }"), ("yes", "partly", "yes", "partly", "yes")),
            ("a limit the library asks of the vault", checked, vault(sets + " function room() public view override returns (uint256) { return set; }"), ("yes", "partly", "yes", "partly", "yes")),
            # a key that only adds to what somebody holds stops nobody, and is a key that mints, whatever its name
            ("a key that makes shares", checked, vault(f"function give(address to, uint256 n) external {{ {boss}_make(to, n); }}"), ("yes", "yes", "yes", "no", "no")),
            ("a key that takes shares away", checked, vault(f"function take(address who, uint256 n) external {{ {boss}_unmake(who, n); }}"), ("yes", "no", "yes", "no", "no")),
            ("a share of what comes in, at most 5%", checked, vault(capped + " function _enter(address who, uint256 n) internal override { super._enter(who, n); _make(boss, n * set / 10_000); }"),
             ("yes", "yes", "yes", "partly", "yes")),
            # the same addition where nothing keeps it from wrapping: it can leave somebody with less than they had
            ("a key that makes shares, and no counter refuses first", "", vault(f"function give(address to, uint256 n) external {{ {boss}_make(to, n); }}"), ("yes", "no", "yes", "no", "no")),
            ("a counter that is not checked either", "unchecked { total += amount; }", vault(f"function give(address to, uint256 n) external {{ {boss}_make(to, n); }}"), ("yes", "no", "yes", "no", "no")),
            ("a counter that starts again", checked, vault(f"function give(address to, uint256 n) external {{ {boss}_make(to, n); }} function anew() external {{ total = 0; }}"), ("yes", "no", "yes", "no", "no")),
            # which calls are the vault's
            ("a way out the vault closes for good", checked, vault("function leave(uint256) public pure override { revert(); }"), ("yes", "yes", "no", "yes", "yes")),
            ("a sister contract with the switch", checked, vault(shuts + " function leave(uint256 n) public override { require(!shut); super.leave(n); }", "Shut") + vault(none, "Free"),
             ("yes", "no", "partly", "no", "yes")),
            # a step of the library the vault answers in its own way: what it asks there is asked by the library's own calls
            ("a feed asked in a step of the way out", checked, "interface IPriceFeed { function latestAnswer() external view returns (int256); }\n"
             + vault("IPriceFeed public feed; function _exit(address who, uint256 n) internal override { require(feed.latestAnswer() > 0); super._exit(who, n); }"), ("yes", "yes", "no", "yes", "partly")),
            ("a limit the library checks", checked, vault(asked + charged), ("yes", "yes", "yes", "partly", "yes")),
            ("the same check, answered by the vault in another way", checked, vault(asked + charged + " function fine(uint256 n) internal pure override returns (bool) { return n < type(uint256).max; }"),
             ("yes", "yes", "yes", "unknown", "yes")),
            ("a base nobody creates", checked, vault(none, "Base", "abstract contract"), ("yes", "yes", "yes", "yes", "yes"))):
        index, built = _built(head + source, None, LIBRARY.replace("TOTAL", total))
        got = {q["id"]: q for p in built["crops"]["properties"] for q in p["questions"]}
        want(f"a vault built on a library: {what}", tuple(got[k]["answer"] for k in ("C-ANYONE", "C-STOP", "C-OUT", "C-KEY", "S-OUTSIDE")), must)
        if what.startswith("a sister"):
            want("it names the vault that can be shut and not its sister", ("`Shut.leave`" in got["C-STOP"]["text"], "Free" in got["C-STOP"]["text"], "`Pool.leave`" in got["C-STOP"]["text"]), (True, False, False))
        if what.startswith("a base"):
            want("a base nobody creates has no calls", got["C-OUT"]["text"].startswith("The contracts take no value in"), True)
        if what.startswith("no key"):
            want("what the vault inherits is told as code of the library", sorted({(f["where"], f.get("base")) for f in index["functions"].values() if f["short"] in ("Pool.leave", "Pool._move")}),
                 [("lib", "code"), ("lib", "entry")])


TITLES = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract Titles {
    mapping(uint256 => address) internal _owners; mapping(uint256 => address) internal _lent; mapping(address => mapping(address => bool)) internal _all;
    address public chair = msg.sender; uint256 public next = 1; uint256 public note; uint256 internal constant FIRST = 0;
    function _ownerOf(uint256 id) internal view virtual returns (address) { return _owners[id]; }
    function _required(uint256 id) internal view returns (address) { address who = _ownerOf(id); require(who != address(0), "none"); return who; }
    function _may(address owner, address who, uint256 id) internal view returns (bool) { return who != address(0) && (owner == who || _all[owner][who] || _lent[id] == who); }
    function _move(address to, uint256 id, address by) internal { address from = _ownerOf(id); if (by != address(0)) require(_may(from, by, id), "not yours"); _owners[id] = to; }
    function make(address to) external { _move(to, next++, address(0)); }
    function move(address to, uint256 id) external { _move(to, id, msg.sender); }
    function letAll(address who, bool yes) external { _all[msg.sender][who] = yes; }
    function lend(address who, uint256 id) external { require(msg.sender == _required(id), "not yours"); _lent[id] = who; }
    function first(uint256 to) external { require(msg.sender == _required(FIRST), "first"); note = to; }
    function firstMoves(address to) external { _move(to, FIRST, msg.sender); }
}
MORE"""


def handed_back(want):
    """The holder of an entry can be handed back by a function (`_ownerOf(id)`), kept in a name, and passed on: whoever holds it is a
    user. The same function asked for one fixed entry names one address, and so does one that answers the chair for every id."""
    plain = {"make": "anyone", "move": "own", "letAll": "anyone", "lend": "own", "first": "key", "firstMoves": "key"}
    chaired = "contract Chaired is Titles { function _ownerOf(uint256) internal view override returns (address) { return chair; } }"
    for what, more, must in (("handed back by a function", "", plain), ("and a contract that answers the chair for every id", chaired, None)):
        index, built = _built(TITLES.replace("MORE", more))
        who = {e["short"].split(".")[1]: e["who"] for e in (built.get("depend") or {}).get("entries", []) if e["mutating"]}
        if must:
            want(f"who may call it, {what}", {f: who.get(f) for f in must}, must)
        else:
            want(f"who may call it, {what}: nobody says that a user holds it", [f for f in ("move", "lend") if who.get(f) in ("own", "anyone")], [])


PASSES = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
interface IPasses { function leave(address who, uint256 n) external; }
abstract contract Base {
    mapping(address => uint256) public held; mapping(address => mapping(address => bool)) internal _all; address public chair = msg.sender;
    function lets(address who, bool yes) external { _lets(msg.sender, who, yes); }
    function _lets(address owner, address who, bool yes) internal virtual { _all[owner][who] = yes; }
    function _may(address owner) internal view returns (bool) { return msg.sender == owner || _all[owner][msg.sender]; }
}
contract Passes is Base, IPasses {
    function put(address who) external payable { held[who] += msg.value; }
    function leave(address who, uint256 n) external { require(_may(who), "not yours"); held[who] -= n; payable(msg.sender).transfer(n); }
    function _lets(address owner, address who, bool yes) internal override { require(who != address(this)); super._lets(OWNER, who, yes); }
}
contract Desk {
    IPasses public immutable passes; constructor(IPasses p) { passes = p; }
    function out(uint256 n) external { passes.leave(address(this), n); }
    receive() external payable {}
}
"""


def put_in_its_place(want):
    """A call of a step that a contract answers in its own way hands what it is given to that contract's step as well: whoever a person
    let in themselves stays their own business. And a function people call takes any name, whatever one contract of the app hands it."""
    for what, owner, must in (("the step hands the caller on", "owner", "own"), ("the step writes it under another name", "chair", "unknown")):
        index, built = _built(PASSES.replace("OWNER", owner))
        who = {e["short"]: e["who"] for e in (built.get("depend") or {}).get("entries", []) if e["mutating"]}
        want(f"who may take a person's part out: {what}", who.get("Passes.leave"), must)


HOUSE = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
interface IHook { function run() external; }
contract Share {
    address public immutable maker = msg.sender; House public vault; mapping(address => uint256) public held; address public hook; bool public dead; uint256 public fee;
    function setVault(House to) external { require(msg.sender == maker, "maker"); require(address(vault) == address(0), "set"); vault = to; }
    function make(address to, uint256 n) external { require(msg.sender == address(vault), "vault"); held[to] += n; }
    function unmake(address who, uint256 n) external { require(msg.sender == address(vault), "vault"); LINE held[who] -= n; }
    function give(address to, uint256 n) external { require(to != address(vault), "vault"); held[msg.sender] -= n; held[to] += n; }
    MORE
}
contract House {
    Share public immutable share; constructor(Share s) { share = s; }
    function put() external payable { share.make(msg.sender, msg.value); }
    function leave(uint256 n) external { share.unmake(msg.sender, n); payable(msg.sender).transfer(n); }
    function open() external view returns (bool) { return address(share) != address(0); }
}
"""


def put_together(want):
    """A step that works once and gives two contracts of the app each other's address is a part of putting them on the chain: nothing
    works before it and nothing can change it after. A step that works once and sets what the app does without until then (a stop,
    a hook, an address it shuts out) is a power until it is used, and what it sets can hold people's value."""
    key = 'require(msg.sender == maker, "maker"); '
    hook = "function setHook(address to) external { " + key + 'require(hook == address(0), "set"); hook = to; }'
    both = hook + ' function note() external { require(msg.sender == hook, "hook"); fee += 1; } function _on(address x) internal pure returns (bool) { return x != address(0); }'
    for what, line, more, must in (
            ("the step alone", "", "", ("yes", "yes")),
            ("the same, by somebody who can do something else as well", "", "function setFee(uint256 to) external { " + key + "fee = to; }", ("yes", "partly")),
            ("a stop that works once", 'require(!dead, "dead");', "function stop() external { " + key + 'require(!dead, "set"); dead = true; }', ("no", "no")),
            ("the same, and what the other contract answers is asked", "if (vault.open()) fee += 1;", "", ("yes", "yes")),
            ("a hook that is set later", "if (hook != address(0)) IHook(hook).run();", hook, ("no", "no")),
            ("the same, and the hook may make a call of its own", "if (hook != address(0)) IHook(hook).run();", both, ("no", "no")),
            ("the same, asked in a function", "if (_on(hook)) IHook(hook).run();", both, ("no", "no")),
            ("the same, asked of its code", "if (hook.code.length != 0) IHook(hook).run();", both, ("no", "no")),
            ("the same, asked in assembly", "address h = hook; bool on; assembly { on := gt(h, 0) } if (on) IHook(hook).run();", both, ("no", "no")),
            ("the same, asked before the call", "if (hook == address(0)) { held[who] -= n; return; } IHook(hook).run();", both, ("no", "no")),
            ("one address that is shut out later", 'require(who != hook, "out");', hook, ("no", "no"))):
        index, built = _built(HOUSE.replace("LINE", line).replace("MORE", more))
        q = {q["id"]: q for p in (built.get("crops") or {}).get("properties", []) for q in p["questions"]}
        want(what, tuple((q.get(i) or {}).get("answer") for i in ("C-STOP", "C-KEY")), must)
        if what == "the step alone":
            want("the address that step sets", [v["cls"] for v in built["crops"]["powers"]["values"] if v["name"] == "vault"], ["wired"])
    # dangerous: the step works once, and a call anybody may press later writes the address again: it is not fixed after the step
    later = "House public next; function offer(House to) external { " + key + "next = to; } function accept() external { require(address(next) != address(0)); vault = next; }"
    index, built = _built(HOUSE.replace("LINE", "").replace("MORE", later))
    v = next((v for v in built["crops"]["powers"]["values"] if v["name"] == "vault"), {})
    want("the same step, and a call open to everybody writes it again", (v.get("cls") == "wired", v.get("once"), "nothing can change it" in v.get("says", "")), (False, False, False))


TILL = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
interface IRate { function rate() external returns (uint256); }
interface IBook { function token(uint256 id) external view returns (address); }
contract Till {
    IBook public immutable book; constructor(IBook b) { book = b; } uint256 public market;
    address public immutable boss = msg.sender; mapping(address => uint256) public held; uint256 public total; uint256 public at; uint256 public rate = 1; uint256 public fee; address public desk; uint256 public lost;
    modifier onlyBoss() { require(msg.sender == boss, "boss"); _; }
    function _grow() internal { uint256 more = total * rate / 1e18; if (total < lost) lost = total; total += more; lost = more / 2; at = block.timestamp; }
    function _pay(address to) internal { require(to != address(0)); held[to] += 1; }
    function _send(address to, bool strict) internal { (bool ok, ) = to.call{value: 1}(""); if (strict) require(ok); }
    function put() external payable { _grow(); held[msg.sender] += msg.value; total += msg.value; }
    function leave(uint256 n) external { _grow(); held[msg.sender] -= n; LINE payable(msg.sender).transfer(n); }
    MORE
}
"""


def code_it_picks(want):
    """A key that chooses an address whose code runs while people leave can make them stay, unless the code goes on when it refuses.
    One address a key can shut out is held in too. What the key's call only keeps in step, by a line everybody's calls run, is not
    said to stop anybody: whether it can was not followed."""
    desk = "function setDesk(address to) external onlyBoss { CHECK desk = to; }"
    free, some = desk.replace("CHECK ", ""), 'if (to == address(0) && fee != 0) revert();'
    call = '(bool ok, ) = desk.call{value: 1}(""); '
    for what, line, more, must in (
            ("coin sent to an address a key names", "payable(desk).transfer(1);", free, "no"),
            ("the same, with a call whose refusal is refused", call + "if (!ok) revert();", free, "no"),
            ("the same, with a call whose refusal is ignored", call, free, "yes"),
            ("the same, and nothing keeps the answer", 'desk.call{value: 1}("");', free, "yes"),
            ("the same, with a call whose refusal is booked", call + "if (!ok) { held[desk] += 1; }", free, "yes"),
            ("the same, refused only by a step that is told to be strict", "_send(desk, fee == 0);", free, "unknown"),
            ("a payee, where zero is refused and the setter refuses zero", "_pay(desk);", desk.replace("CHECK", "require(to != address(0));"), "yes"),
            ("the same, and the setter refuses zero only while there is a fee", "if (fee != 0) _pay(desk);", desk.replace("CHECK", some), "unknown"),
            ("the same, and the setter takes zero", "_pay(desk);", free, "no"),
            ("one caller a key can shut out", "require(msg.sender != desk);", free, "no"),
            ("books kept before a setting changes", "require(total - lost >= n);", "function setFee(uint256 to) external onlyBoss { _grow(); fee = to > 9 ? 9 : to; }", "unknown"),
            ("what a contract a key names answers, asked while people leave", "require(IRate(desk).rate() < 5);", free, "no"),
            ("the same, added up by another call, and the sum is compared", "require(rate < 5);", free + " function ask() external { rate += IRate(desk).rate(); }", "unknown"),
            ("a contract that another one names for an id a key picks", "IRate(book.token(market)).rate();", "function setMarket(uint256 id) external onlyBoss { market = id; }", "unknown"),
            ("the same, and its refusal is caught", "try IRate(book.token(market)).rate() {} catch {}", "function setMarket(uint256 id) external onlyBoss { market = id; }", "yes"),
            ("books kept in step by a line everybody's calls run, with a number the key hands in", "require(at < 5);", "function _keep(uint256 x) internal { at = x + 1; } function ask() external { _keep(total); } "
             "function shut(uint256 x) external onlyBoss { _keep(x); }", "no"),
            ("a wait the key sets by what the code holds, on a line only its call runs", "require(block.timestamp >= at);", "function shut() external onlyBoss { at = block.timestamp + total; }", ("no", "no")),
            ("a wait the key makes longer and hands nothing in for", "require(block.timestamp >= at);", "function shut() external onlyBoss { at += 365 days; }", "no")):
        index, built = _built(TILL.replace("LINE", line).replace("MORE", more))
        q = {q["id"]: q for p in (built.get("crops") or {}).get("properties", []) for q in p["questions"]}
        got = tuple((q.get(i) or {}).get("answer") for i in ("C-STOP", "C-KEY"))
        want(what, got if isinstance(must, tuple) else got[0], must)


def odd_file(want):
    """`.forkproof/dependencies.json` of a project somebody imports can hold anything: the page is read all the same, and nothing in it counts."""
    source = PLAN.replace("VAULT", "msg.sender").replace("LEAVE", "")
    plain = None
    for text in (None, '"x"', "[]", "{", '{"dependencies": "a", "crops": [1], "projects": 3}',
                 '{"dependencies": [1, {"kind": ["a"]}, {"kind": 7, "used": "a"}], "crops": {"C-OUT": 5, "C-KEY": {"answer": ["yes"], "why": 3, "lines": "x"}}, "projects": [1, {"name": 3}]}',
                 '{"crops": {"C-KEY": {"answer": "yes", "why": "a reason that is long enough", "lines": [1, {"file": 3, "line": "x"}]}}}'):
        try:
            _, built = _built(source, text)
            got = [(q["id"], q["answer"]) for p in built["crops"]["properties"] for q in p["questions"]]
        except Exception as e:
            got = repr(e)
        plain = got if plain is None else plain
        want(f"a file that holds {text!r}"[:90], got, plain)


def one_stop(want):
    """Can a key stop it? A limit and a wait a key moves stop a call as a pause does, and the page says the same of all three."""
    import tempfile
    free, cap, late = "amount > 0", "total <= most", "block.timestamp >= since[msg.sender] + wait"
    boss = 'require(msg.sender == boss, "boss"); '
    for what, put, take, setter, answer, names in (
            ("a limit and a wait nobody can move", cap, late, "", "yes", ""),
            ("a limit on what comes in, which a key moves", cap, late, f"function setMost(uint256 to) external {{ {boss}most = to; }}", "partly", "`most`"),
            ("a wait before the way out, which a key moves", cap, late, f"function setWait(uint256 to) external {{ {boss}wait = to; }}", "no", "`wait`"),
            ("a wait a key can move that no way out waits for", cap, free, f"function setWait(uint256 to) external {{ {boss}wait = to; }}", "yes", "")):
        with tempfile.TemporaryDirectory(prefix="fp-stops-") as top:
            os.makedirs(os.path.join(top, "src"))
            with open(os.path.join(top, "src", "Box.sol"), "w", encoding="utf-8") as fh:
                fh.write(STOPS.replace("PUT", put).replace("TAKE", take).replace("SETTER", setter))
            project = compiler.Project(top)
            built = serve.build_all(project, indexer.build(project))
            q = next((q for p in (built.get("crops") or {}).get("properties", []) for q in p["questions"] if q["id"] == "C-STOP"), {})
            want(what, (q.get("answer"), names in q.get("text", "")), (answer, True))
