"""The part of `selftest.py` that tries the reader itself: who may call a function, what it writes, where its calls go,
which test expects what from which call, and what the pages say from that.

Every rule is tried on two cases, in the small project of `app/selftest/reader`: one that was once read wrong, and one
where the danger is real and must still be reported. A rule that only stops a false alarm is half a rule.
"""
import os
import tempfile

from _common import SKILL
import checks
import compiler
import crops
import depend
import gas
import indexer
import plan
import serve

ROOT = os.path.join(SKILL, "app", "selftest", "reader")


class Read:
    """The fixture, read once: its index, what it needs besides the chain, its plan, its checks and its CROPS answers."""

    def __init__(self):
        self.project = compiler.Project(ROOT)
        self.index = indexer.build(self.project)
        if not self.index.get("ok"):
            return
        self.fns = self.index["functions"]
        self.by = {r["short"]: r for r in self.fns.values() if r["where"] == "src"}
        self.all = serve.build_all(self.project, self.index)
        self.dep, self.plan, self.checks, self.crops = self.all["depend"], self.all["plan"], self.all["checks"], self.all["crops"]
        self.entry = {e["short"]: e for e in self.dep["entries"]}
        self.lines = {e["short"]: e for e in self.plan["entries"]}
        self.answer = {q["id"]: q for p in self.crops["properties"] for q in p["questions"]}
        self.tests = {t["name"].split("_")[1]: t for t in self.index["tests"]}

    def short(self, i):
        return self.fns[str(i)]["short"] if str(i) in self.fns else str(i)

    def name(self, d):
        return self.index["decls"][str(d)]["name"]

    def guard(self, short):
        """(who may call, the addresses it is compared with)."""
        g = self.by[short].get("guard") or {}
        return self.entry[short]["who"], sorted(b["to"] for b in g.get("by", [])) + sorted(g.get("own", []))

    def line(self, short, kind, word=""):
        """The states of the plan's lines of one kind that hold a word."""
        return [i["state"] for i in self.lines[short]["items"] if i["kind"] == kind and word in i["text"]]

    def hits(self, rule):
        return {h["short"]: " ".join(h.get("msgs") or []) for h in self.checks["hits"] if h["rule"] == rule}


def run(bad):
    before, was = len(bad), os.environ.get("FORKPROOF_CACHE")
    os.environ["FORKPROOF_CACHE"] = "off"
    try:
        r = Read()
        if not r.index.get("ok"):
            bad.append("the reader's fixture does not compile: " + str(r.index.get("errors", [])[:2]))
            return
        if not r.index.get("testsOk"):
            bad.append("the tests of the reader's fixture do not compile: " + str(r.index.get("testErrors", [])[:2]))
            return

        def want(what, got, must):
            if got != must:
                bad.append(f"the reader, {what}: {got!r}, and it must be {must!r}")

        callers(r, want)
        places(r, want)
        calls(r, want)
        needs(r, want)
        pages(r, want)
        tests_page(r, want)
        audit_checks(r, want)
        gas_count(r, want)
        licences(want)
        profiles(want)
        refusals(want)
    finally:
        if was is None:
            os.environ.pop("FORKPROOF_CACHE", None)
        else:
            os.environ["FORKPROOF_CACHE"] = was
    if len(bad) == before:
        print("ok    the reader: who may call, what is written, where a call goes, what a test expects from which call, "
              "and what the pages say from it; each rule on a case once read wrong and on one where the danger is real")


def callers(r, want):
    # the caller, followed as a value: through transient storage and a library's parameter; through a helper
    # a key is named by the place it is stored at, never by the words one function reaches it with
    want("the owner compared inside a library is a key", r.guard("Desk.setFee"), ("key", ["Settings.owner"]))
    want("a key read into a local variable is named by its place", r.guard("Pointed.pass"), ("key", ["Chairs.chair"]))
    want("a second key under the same local name is a second key", r.guard("Pointed.file"), ("key", ["Chairs.clerk"]))
    want("a helper that hands the caller back", r.guard("Desk.setMode"), ("key", ["guardian"]))
    # the danger that is real: the address compared with the owner is an argument the caller chose
    want("an argument compared with the owner guards nothing", r.guard("Desk.setFeeFor"), ("anyone", []))
    # the kind of the address the caller is compared with
    want("the host calling back is no key", r.guard("Desk.unlockCallback")[0], "outside")
    want("a second contract's own callback", r.guard("Router.unlockCallback")[0], "outside")
    want("the app's own contract is no key", r.guard("Cards.mint"), ("app", ["desk"]))
    want("an address fixed for good, holder not said", r.guard("Desk.tend"), ("unknown", ["KEEPER"]))
    want("a setup key that works once", r.by["Cards.bind"]["guard"].get("once"), ["desk"])
    want("one flag a box is no step that works once", r.by["Shelf.seal"]["guard"].get("once"), None)
    # an entry among many belongs to whoever holds it, whatever the list is called; one picked by a constant is a key
    want("an address kept for each id", r.guard("Shelf.drop"), ("own", ["keeper[id]"]))
    want("the same list, picked by the caller's id", r.guard("Seats.give"), ("own", ["seat[id]"]))
    want("the same list, picked by a constant", r.guard("Seats.setAgenda"), ("key", ["seat[CHAIR]"]))
    # the list of keys names people's keys only
    roles = {x["who"]: x["kind"] for x in r.dep["roles"]}
    want("the keys, one by one", roles, {"DEPLOYER": "setup", "KEEPER": "unknown", "admin": "key", "guardian": "key",
                                         "Settings.owner": "key", "owner": "key", "seat[CHAIR]": "key",
                                         "Chairs.chair": "key", "Chairs.clerk": "key"})
    want("the contracts that call it are no keys", sorted((x["kind"], x["who"]) for x in r.dep["callers"]),
         [("app", "desk"), ("outside", "address(HOST)"), ("outside", "address(host)")])
    # a comparison that keeps one account out names nobody who may call
    want("a list of banned accounts guards nothing", r.guard("Shelf.put"), ("anyone", []))


def places(r, want):
    # storage reached through a pointer or a storage function is named by the place, never by a local name
    want("a write through a library and a storage function", r.by["Desk.setTeam"]["reach"]["writes"], ["Settings.team"])
    want("a write through storage pointers", r.by["Desk.open"]["reach"]["writes"], ["Main.count", "Main.terms", "Slip.amount", "slips.amount", "slips.at"])
    want("a struct in memory is no storage", r.by["Desk.inMemory"]["reach"]["writes"], [])
    named = {w["field"] for f in r.by.values() for w in f["writes"]}
    want("no write is named by a local variable", sorted(n for n in named if len(n.split(".")[0]) < 3 or n.split(".")[0] in ("$", "self")), [])
    want("no invariant is named by a local variable", [i["text"] for i in r.plan["invariants"] if any(f"`{x}`" in i["text"] for x in ("P", "s", "$", "r"))], [])


def calls(r, want):
    reaches = lambda t: {r.short(x) for x in r.tests[t]["reaches"]}
    called = lambda t: {r.short(x) for x in r.tests[t]["calls"]}
    # a contract that calls itself again returns into the function that was called, and into no other
    want("a test of one entry point does not reach its siblings", sorted(reaches("RD1") & {"Desk.setTeam", "Desk.open", "Desk.leave"}), [])
    want("it does reach what the entry point runs", sorted(reaches("RD1") & {"Desk.setFee", "Rules.setFee", "Desk.unlockCallback"}),
         ["Desk.setFee", "Desk.unlockCallback", "Rules.setFee"])
    want("an entry point no test calls has no test", r.by["Desk.setTeam"]["tests"], [])
    # a call the contract does not declare passes through its fallback; a plain payment through `receive`
    want("a read through the fallback", sorted(called("RD4")), ["Desk.fallback", "Reads.feeOf"])
    want("a plain payment", sorted(called("RD5")), ["Launcher.receive"])
    # the host calls back the contract that unlocked it, and nobody else
    across = lambda s: sorted(r.short(i) for i in (r.by[s]["reach"].get("across") or {}).get("ids", []))
    want("a callback of the caller only", [x for x in across("Router.go") if "unlockCallback" in x], ["Router.unlockCallback"])
    want("and of the other caller only", [x for x in across("Desk.setFee") if "unlockCallback" in x], ["Desk.unlockCallback"])
    # the app's own contract behind an interface nothing inherits is no other protocol; a token standard stays a token
    ours = lambda s: sorted((q["fn"], bool(q.get("ours"))) for q in r.by[s]["facts"] if q["k"] == "extcall")
    want("the app's own contract, by its selectors", ours("Launcher.launch"), [("open", True), ("transfer", False)])
    want("a token, though the app declares one of its own", ours("Shelf.put"), [("transferFrom", False)])
    want("the host is another protocol", ours("Desk.leave"), [("take", False)])
    # where an assembly call goes
    low = lambda s: [(q["target"], q["why"]) for q in r.by[s]["facts"] if q["k"] == "lowcall"]
    want("a linked library is fixed", low("Desk.fallback"), [("fixed", "a linked library")])
    want("an address read from storage can change", low("Swappable.fallback"), [("changeable", "read from storage")])
    want("an address read from the call can change", low("Forwards.fallback"), [("changeable", "read from the call's own data")])


def needs(r, want):
    d = r.dep
    flow = lambda s: r.entry[s]["flow"]
    # a way out pays the caller, or whom the caller names, from what the app holds
    # (`Shelf.settle` pays a bounty to whoever presses it. The reader does not tell a bounty from a balance, so it lists it
    # too: a limit it has, which this line neither asks for nor forbids.)
    want("ways out", sorted(x["short"] for x in d["exits"] if x["flow"] == "out" and x["short"] != "Shelf.settle"),
         ["Cards.unwrap", "Desk.leave", "Launcher.launch", "Shelf.drop"])
    want("coin paid INTO the host is no way out", flow("Desk.donate"), "")
    want("an NFT taken in is no way out", flow("Cards.wrap"), "")
    want("a fee sent to the owner's address is no way out", flow("Shelf.sweep"), "")
    want("a key that sends value out is said apart", flow("Shelf.rescue"), "key")
    # a pause is a stored value a key can write and that makes a call refuse, whatever it is called
    paused = {s: [t["on"] for t in e["tags"].get("pause", [])] for s, e in r.entry.items() if e["tags"].get("pause")}
    want("what a key can stop", paused, {"Desk.leave": ["mode"], "Shelf.drop": ["closed"], "Shelf.put": ["banned"]})
    # a step is needed only when somebody else's call waits for it
    steps = {x["short"]: [w["short"] for w in x["waits"]] for x in d["steps"]}
    want("steps, and who waits for each", steps, {"Desk.tend": ["Desk.leave"], "Shelf.poke": [], "Shelf.sweep": [], "Shelf.settle": [], "Shelf.rotate": []})
    want("a step says whether it pays whoever presses it, and says so when it cannot name the receiver", {x["short"]: x["paid"] for x in d["steps"]},
         {"Desk.tend": False, "Shelf.poke": False, "Shelf.sweep": False, "Shelf.settle": True, "Shelf.rotate": "unknown"})
    want("a step nobody waits for is no off-chain part", sorted(s for s, e in r.entry.items() if e["tags"].get("press")), ["Desk.tend"])
    # code that can be replaced
    up = d["upgrade"]
    want("code that can be replaced", sorted(r.short(x["fn"]) for x in up["delegate"]), ["Forwards.fallback", "Swappable.fallback"])
    want("a setup step is no upgrade", [k for k in ("sure", "unplaced", "maybe", "parts") if up.get(k)], [])
    # a raw read of another contract's storage is a price read from a pool
    kinds = {i["kind"] for i in d["items"]}
    want("the kinds of thing it needs", sorted(kinds & {"ammprice", "token", "protocol", "pause", "role", "upgrade", "press"}),
         ["ammprice", "pause", "press", "protocol", "role", "token", "upgrade"])


def pages(r, want):
    a = r.answer
    want("Permissionless", a["C-ANYONE"]["answer"], "partly")
    want("Permissionless says who", all(x in a["C-ANYONE"]["text"] for x in ("belong to a key", "called by another contract of the app", "`banned`")), True)
    want("Not upgradeable", (a["C-UPGRADE"]["answer"], "Desk.fallback" in a["C-UPGRADE"]["text"], "Swappable.fallback" in a["C-UPGRADE"]["text"]), ("no", False, True))
    want("Unstoppable", (a["C-STOP"]["answer"], "`mode`" in a["C-STOP"]["text"], "emergency" in a["C-STOP"]["text"], "locked" in a["C-STOP"]["text"]),
         ("no", True, False, False))
    key = a["C-KEY"]["text"]
    want("Limited powers", (a["C-KEY"]["answer"], "Shelf.rescue" in key, "KEEPER" in key, "Cards.bind" in key, "HOST" in key, "unlockCallback" in key),
         ("no", True, True, True, False, False))
    want("No trusted outsider names the key, and no contract", ("Shelf.rescue" in a["S-OUTSIDE"]["text"], "HOST" in a["S-OUTSIDE"]["text"]), (True, False))
    events, maps, required = crops.published(r.index)
    want("an event that carries a token's address names no account", (events, "Listed" in events), (["Left", "Paid"], False))
    want("what a token standard requires is said apart", (maps, required), (["banned", "slips", "tips"], ["balanceOf"]))


def tests_page(r, want):
    # held: a test calls this entry point and expects this error or this event from that call
    exp = lambda t: {r.short(k): sorted(set(r.name(n) for n in v)) for k, v in r.tests[t]["expects"].items()}
    want("an expectation in a helper, the call in another", exp("SH2"), {"Shelf.put": ["Empty"]})
    want("an error expected from the call after it", exp("SH3"), {"Shelf.move": ["Missing"]})
    want("a log compared with a topic, after the call", exp("SH4"), {"Shelf.drop": ["Dropped"]})
    want("an event declared again in the test", exp("SH5"), {"Shelf.drop": ["Dropped"]})
    want("an error caught and compared", exp("SH7"), {"Shelf.seal": ["Busy"]})
    want("a refusal a test expects from its call", r.line("Shelf.put", "refuses", "`Empty`"), ["held"])
    want("a refusal a test names beside another call", r.line("Shelf.drop", "refuses", "`Missing`"), ["read"])
    want("and the line says so", [("not next to that call" in i["text"]) for i in r.lines["Shelf.drop"]["items"] if "`Missing`" in i["text"]], [True])
    want("the same refusal where it is expected", r.line("Shelf.move", "refuses", "`Missing`"), ["held"])
    want("an event by its topic", r.line("Shelf.drop", "emits", "`Dropped`"), ["held"])
    want("an event by a constant of the test that holds its topic", r.line("Shelf.list", "emits", "`Listed`"), ["held"])
    want("an event no test names stays owed", r.line("Shelf.put", "emits", "`Put`"), ["owed"])
    # the danger that is real: nobody expects these
    want("an event no test names is owed", r.line("Shelf.put", "emits", "`Put`"), ["owed"])
    want("a refusal no test names is owed", r.line("Shelf.put", "refuses", "`Refused`"), ["owed"])
    want("a function tests reach only through another call", r.line("Coupon.transferFrom", "lands"), ["read"])
    want("a function a test calls", r.line("Shelf.put", "lands"), ["held"])
    # an id is no amount
    want("an id handed to a helper that reads a list", r.line("Shelf.drop", "fuzz"), [])
    want("two ids", r.line("Shelf.move", "fuzz"), [])
    want("an amount beside an id", [i["text"].split(",")[0] for i in r.lines["Shelf.put"]["items"] if i["kind"] == "fuzz"], ["a fuzz test over `amount`"])
    want("a number that is stored", r.line("Desk.setFee", "fuzz"), ["owed"])
    # a path that only reads owes no money test; one that pays does
    want("a fallback that only reads, also through a dependency's `pure` function", sorted({i["kind"] for i in r.lines["Desk.fallback"]["items"]}), ["reads"])
    want("a function that runs a dependency's code that is no `view` is not called a read", "reads" in {i["kind"] for i in r.lines["Shelf.note"]["items"]}, False)
    want("the fallback does reach a read of another contract", "protocol" in r.entry["Desk.fallback"]["tags"], True)
    want("an entry point that pays through another protocol", r.line("Desk.leave", "hostile", "the other contract reverts"), ["read"])
    want("a raw price owes the test of a price moved inside one transaction", r.line("Router.mark", "hostile", "moved inside the same transaction"), ["owed"])
    # no family of ids is made up
    want("the family of the tests that call it", (r.lines["Shelf.put"]["family"], r.lines["Desk.setFee"]["family"]), ("SH", "RD"))
    want("no family for an entry point without a test", r.lines["Shelf.sweep"]["family"], "")


def audit_checks(r, want):
    want("a key that sends value out", sorted(r.hits("ACC-2")), ["Shelf.rescue"])
    want("an address a key can replace", sorted(r.hits("ACC-3")), ["Swappable.point"])
    fixed = r.hits("ACC-5")
    # the host (a contract), the deployer of `bind` (used up) and a seat its holder can give away are none
    # also a key kept in a struct and reached through a pointer: the one no function writes again is reported, and the one
    # its holder replaces in one call is that other check's, not this one's
    want("a key nobody can hand over", sorted(fixed), ["Desk.setFee", "Desk.tend", "Pointed.file", "Shelf.list", "Swappable.point"])
    # `Pointed.leave` runs the same body with a value of its own: it takes no argument, so it replaces the key by none
    want("a key replaced in one call, also through a pointer", sorted(r.hits("ACC-4")), ["Desk.setGuardian", "Pointed.pass"])
    want("the same key, given up, is the same key", r.guard("Pointed.leave"), ("key", ["Chairs.chair"]))
    want("a holder the code does not say is said as that", "does not say whether a person or a contract holds it" in fixed.get("Desk.tend", ""), True)
    proved = {h["short"] for h in r.checks["hits"] if h["rule"] == "MATH-3" and h.get("proof")}
    want("a narrowing the code itself bounds is settled, with its lines", sorted(k for k in proved if k.startswith("Narrow.")), ["Narrow.bounded", "Narrow.high", "Narrow.roundTrip"])
    narrow = {k: v for k, v in r.hits("MATH-3").items() if k not in proved}
    want("a narrowing with no bound, a wider bound, or a value written again", sorted(k for k in narrow if k.startswith("Narrow.")),
         ["Narrow.cut", "Narrow.moved", "Narrow.wide"])
    want("a wider bound is shown to the reader", "type(uint128).max" in narrow.get("Narrow.wide", ""), True)


def gas_count(r, want):
    """Which functions owe a gas row of their own: the ones somebody sends a transaction to."""
    within = {r.short(i) for i in gas.inside(r.project, r.index)}
    for short, what in (("Desk.unlockCallback", "a callback of a fixed outside contract"), ("Cards.mint", "a function only another part of the app may call"),
                        ("Desk.receive", "a `receive` that writes nothing"), ("Desk.fallback", "a fallback that only reads")):
        want(f"{what} runs inside another call and owes no gas row", short in within, True)
    for short, what in (("Shelf.receive", "a `receive` that books a deposit"), ("Shelf.rescue", "a function a key calls"),
                        ("Desk.tend", "a function whose caller the code does not tell"), ("Shelf.drop", "a function anyone calls for their own entry")):
        want(f"{what} is a call somebody sends and owes a gas row", short in within, False)


class _Folder:
    """A folder with licence files, read the way a project is."""

    def __init__(self, root, files):
        self.root = root
        for name, text in files.items():
            with open(os.path.join(root, name), "w", encoding="utf-8") as fh:
                fh.write(text)

    def _read(self, path):
        try:
            with open(path, encoding="utf-8") as fh:
                return fh.read()
        except OSError:
            return None


BUSL = "Business Source License 1.1\n\nParameters\n\nLicensor: Somebody\nChange Date: 2030-01-01\nChange License: GNU General Public License v2.0 or later\n"
MIT = "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy of this software\n"


def licences(want):
    with tempfile.TemporaryDirectory() as tmp:
        # two licence files: the one most sources carry is the app's, whatever the alphabet says
        both = _Folder(os.path.realpath(tmp), {"LICENCE-MIT.txt": MIT, "LICENCE.txt": BUSL, ".git": ""})
        name, title, free = crops.licence_of(both, ["BUSL-1.1"] * 3 + ["MIT"])
        want("the licence most sources carry", (name, title, free), ("LICENCE.txt", "Business Source License", False))
        change = next(x for x in crops.licence_files(both) if x["name"] == "LICENCE.txt")
        want("the day a licence converts, and into what", (change["change"], change["becomes"]), ("2030-01-01", "GNU General Public License v2.0 or later"))
        name, title, free = crops.licence_of(both, ["MIT"] * 3 + ["BUSL-1.1"])
        want("the other way round", (name, title, free), ("LICENCE-MIT.txt", "MIT", True))
    with tempfile.TemporaryDirectory() as tmp:
        only = _Folder(os.path.realpath(tmp), {"LICENSE": MIT, ".git": ""})
        want("one open licence", crops.licence_of(only, ["MIT"] * 2), ("LICENSE", "MIT", True))


def profiles(want):
    tests = [{"file": "test/A.t.sol"}, {"file": "test/B.t.sol"}, {"file": "test/slow/C.t.sol"}]
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        folder = _Folder(root, {"foundry.toml": '[profile.default]\nsrc = "src"\nskip = ["test/slow/**"]  # too slow for every run\n\n'
                                                '[profile.default.fuzz]\nruns = 64\n\n[profile.slow]\nskip = []\n\n[profile.ci]\nfuzz = { runs = 10 }\n'})
        got = plan.profiles(folder, tests)
        want("the tests the default profile runs", (got.get("default"), got.get("all")), (2, 3))
        want("the tests it leaves out, and the profile that runs them", [(g["key"], g["pattern"], g["tests"], g["under"]) for g in got.get("leftOut", [])],
             [("skip", "test/slow/**", 1, ["slow"])])
    with tempfile.TemporaryDirectory() as tmp:
        folder = _Folder(os.path.realpath(tmp), {"foundry.toml": '[profile.default]\nsrc = "src"\n'})
        want("a profile that leaves nothing out says nothing", plan.profiles(folder, tests), {})


# what one test does with one function of the contract, and what the line "the call lands" then is: `held` where the call may land in it, `read`
# where a refusal is expected of every call of it
REFUSALS = {
    "shut": ("vm.expectRevert(); g.shut();", "read"),
    "next": ("vm.expectRevert(); g.shut(); g.next();", "held"),
    "part": ("vm.expectPartialRevert(0x01020304); g.part();", "read"),
    "never": ("vm.expectRevert(bytes4(0x01020304), 0); g.never();", "held"),
    "bare": ('vm.expectRevert(""); g.bare();', "read"),
    "posed": ("vm.expectRevert(); vm.prank(address(7)); g.posed();", "read"),
    "again": ("vm.expectRevert(); g.again(); g.again();", "held"),
    "after_": ("g.after_(); vm.expectRevert(); g.after_();", "held"),
    "maybe": ("if (n > 5) vm.expectRevert(); g.maybe();", "held"),
    "either": ("if (n > 5) { vm.expectRevert(); g.either(); } else { g.either(); }", "held"),
    "inside": ("if (n > 5) { vm.expectRevert(); g.inside(); }", "read"),
    "helped": ("_expectNo(); g.helped();", "read"),
    "pressed": ("vm.expectRevert(); _press(); _look();", "read"),
    "passed": ("_pass();", "held"),
    "low": ("vm.expectRevert(); address(g).call(abi.encodeCall(g.low, ()));", "read"),
    "tried": ("(bool ok, ) = address(g).call(abi.encodeCall(g.tried, ())); assert(ok);", "held"),
    "sent": ("vm.expectRevert(); g.shut(); actor.send();", "held"),
    "word": ('vm.expectRevert(); address(g).call(abi.encodeWithSignature("word()"));', "read"),
    "behind": ("vm.expectRevert(); g.behind(); IActor(address(actor)).press();", "held"),        # the helper behind an interface lands it
    "twice": ('address(g).call(abi.encodeWithSignature("told()")); vm.expectRevert(); address(g).call(abi.encodeWithSignature("told()")); g.twice();', "held"),
    "told": ("", "held"),                                                # the test above lands it
    "over": ("vm.expectRevert(); g.over(); _act();", "held"),                                    # what `_act` does is written where it is overridden
    "back": ("vm.expectRevert(); g.back(); g.tell(actor);", "held"),                            # `tell` calls the helper back, and the helper lands it
    "split": ("vm.expectRevert(); g.split();", "held"),                   # another test lands it
}


def refusals(want):
    """A test that only expects a refusal does not show that the call lands."""
    names = list(REFUSALS)                                  # with a campaign beside them, whose handlers are walked too
    gate = "interface IHook { function hook() external; }\ncontract Gate {\n    uint256 public count;\n" + "".join(f"    function {n}() external {{ if (count > 9) revert(); count += 1; }}\n" for n in names) + "    function tell(IHook hook) external { hook.hook(); count += 1; }\n}\n"
    test = ('import {Gate, IHook} from "../src/Gate.sol";\ninterface Vm { function expectRevert() external; function expectRevert(bytes calldata what) external; function expectRevert(bytes4 what, uint64 count) external; '
            "function expectPartialRevert(bytes4 what) external; function prank(address who) external; }\n"
            "interface IActor { function press() external; }\ncontract Actor is IActor, IHook { Gate g; function hook() external { g.back(); } constructor(Gate g_) { g = g_; } function send() external { g.sent(); } function press() external { g.behind(); } }\n"
            "abstract contract Acts { function _act() internal virtual {} }\ncontract GateTest is Acts {\n    Vm internal constant vm = Vm(address(uint160(uint256(keccak256(\"hevm cheat code\")))));\n    Gate g = new Gate();\n    Actor actor = new Actor(g);\n"
            "    function _act() internal override { g.over(); }\n    function _expectNo() internal { vm.expectRevert(); }\n    function _press() internal { g.pressed(); }\n    function _pass() internal { g.passed(); }\n    function _look() internal view { assert(g.count() < 9); }\n"
            + "".join(f"    function testFuzz_GA{i}_{n}(uint256 n) external {{ {body} }}\n" for i, (n, (body, _)) in enumerate(REFUSALS.items(), 1)) + "    function test_GA99_split() external { g.split(); }\n    function invariant_GA100() external { assert(g.count() < 11); }\n}\n")
    with tempfile.TemporaryDirectory() as tmp:
        for path, text in (("foundry.toml", ""), ("src/Gate.sol", gate), ("test/Gate.t.sol", test)):
            os.makedirs(os.path.join(tmp, os.path.dirname(path)), exist_ok=True)
            with open(os.path.join(tmp, path), "w", encoding="utf-8") as fh:
                fh.write(("// SPDX-License-Identifier: MIT\npragma solidity ^0.8.24;\n" if path.endswith(".sol") else "") + text)
        project = compiler.Project(tmp)
        index = indexer.build(project)
        want("the project of the refusals compiles", (index.get("ok"), index.get("testsOk"), index.get("testErrors")), (True, True, []))
        lines = {e["short"]: next(i for i in e["items"] if i["kind"] == "lands") for e in serve.build_all(project, index)["plan"]["entries"]}
        want("does a test show that the call lands", {n: lines[f"Gate.{n}"]["state"] for n in names}, {n: state for n, (_, state) in REFUSALS.items()})
        want("and the line says why not", {n for n in names if "expects a refusal" in lines[f"Gate.{n}"]["text"]}, {n for n, (_, state) in REFUSALS.items() if state == "read"})
