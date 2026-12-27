"""The part of `selftest.py` that tries the page "Coming forks": what it says about a project, and what it must not say.

Every rule is tried on two cases: one that was once read wrong, and one where the danger is real and must still be shown.
The project is a small one, made here in a temporary folder, with a registry of its own, so that no refresh of the
skill's registry changes a result.
"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile

from _common import SKILL, read
import compiler
import docs
import gas
import indexer
import roadmap
import roadmap_ties

HEAD = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.24;\n"

# assembly, a call that runs other code, and the length of an address's code: a new instruction changes none of them
PLAIN = HEAD + """
contract Plain {
    function shift(uint256 a) external pure returns (uint256 r) { assembly { r := shl(8, a) } }
    function filled(address a) external view returns (bool) { return a.code.length != 0; }
    function sized(address a) external view returns (uint256 n) { assembly { n := extcodesize(a) } }
    function run(address a, bytes calldata d) external { (bool ok,) = a.delegatecall(d); require(ok); }
}
"""
# code that reads or deploys bytecode, or uses an old instruction that may stop working
COPIER = HEAD + """
contract Child { uint256 public x = 1; }
contract Copier {
    function bytesOf(address a) external view returns (bytes memory) { return a.code; }
    function hashOf(address a) external view returns (bytes32) { return a.codehash; }
    function wordOf(address a) external view returns (uint256 w) { assembly { extcodecopy(a, 0, 0, 32) w := mload(0) } }
    function deploy() external { new Child(); }
    function end() external { selfdestruct(payable(address(1))); }
}
"""
# the caller and the order of calls: `note`, `far` and `grow` do the same for everybody at any time, and `mine` only reads
DESK = HEAD + """
interface IPair { function slot0() external view returns (uint160); function swap(uint256 amount) external; }
contract Desk {
    mapping(uint256 => uint256) public notes;
    mapping(address => uint256) public share;
    uint256 public total;
    uint256 public price;
    address public owner;
    IPair public immutable pair;
    event Noted(address who, uint256 id);
    modifier only() { if (msg.sender != owner) revert(); _; }
    constructor(IPair p) { pair = p; }
    function note(uint256 id, uint256 v) external { notes[id] = v; emit Noted(msg.sender, id); }
    function mine() external view returns (uint256) { return share[msg.sender]; }
    function far(address to, bytes calldata d) external { (bool ok,) = to.call(d); require(ok); }
    function wipe(uint256 id) external { delete notes[id]; }
    function put(uint256 v) external { share[msg.sender] = v; }
    function hand(address to) external only { owner = to; }
    function person(uint256 id) external { require(tx.origin == address(uint160(id))); notes[id] = 1; }
    function grow(uint256 v) external { total += v; }
    function join(uint256 id, uint256 v) external { notes[id] = v * total; }
    function pay(uint256 v) external { pair.swap(v); }
    function mark() external { price = pair.slot0(); }
}
"""
ROWS = [("Glamsterdam", 8037, "New state costs more", "scheduled"), ("Glamsterdam", 7805, "Who must be included", "scheduled"),
        ("Hegota", 8141, "Several calls in one transaction", "scheduled"), ("Hegota", 8450, "Another signature", "scheduled"),
        ("K*", 8037, "New state costs more again", "candidate")]
SHOWS = "The engine applies the change: a new slot costs 97,920 there. It does not show what a block of a live chain holds."
WHO = "(the author, 2026-12-24)"


def run(bad):
    before = len(bad)
    with tempfile.TemporaryDirectory() as tmp:
        shop = Shop(os.path.realpath(tmp))
        if not shop.index.get("ok"):
            bad.append("the project made for the page of the coming forks does not compile: " + str(shop.index.get("errors", [])[:2]))
            return

        def want(what, got, must):
            if got != must:
                bad.append(f"the coming forks, {what}: {got}, and it must be {must}")
        touched(shop, want)
        measured(shop, want)
        deploy_day(shop, want)
        one_point(shop, want)
        no_state(shop, want)
        limits(shop, want)
        script(shop, want)
    if len(bad) == before:
        print("ok    the coming forks: a point counts once, one for the day of the deploy sets no date, and a function is named where a change can meet it")


class Shop:
    """The small project: its three contracts, its registry, and what a test writes into its documents."""

    def __init__(self, root):
        self.root = root
        self.put("foundry.toml", '[profile.default]\nsrc = "src"\ntest = "test"\n')
        for name, text in (("Plain", PLAIN), ("Copier", COPIER), ("Desk", DESK)):
            self.put(f"src/{name}.sol", text)
        self.put(".forkproof/config.json", json.dumps({"registry": "docs/eips.json"}))
        self.rows()
        self.project = compiler.Project(root)
        self.index = indexer.build(self.project, with_tests=False)
        self.id = {f["short"]: fid for fid, f in self.index.get("functions", {}).items()}

    def put(self, rel, text):
        path = os.path.join(self.root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def rows(self, **more):
        """The registry; `more` is written into its first row."""
        out = [{"fork": f, "eip": e, "title": t, "level": lv, "read": "2026-12-22", "kind": "BEHAVIOUR", "sees": "A figure.", "test": "Measure it."} for f, e, t, lv in ROWS]
        out[0].update(more)
        self.put("docs/eips.json", json.dumps({"refreshed": "2026-12-22", "rows": out}))

    def page(self, *points, owed=(), breaks=(), log=None):
        """The page's data: every row answered but `owed`, with these points in the document that says where it stands."""
        ties = {f"{f}|{e}": dict({"note": "read"}, **({"breaks": True} if f"{f}|{e}" in breaks else {})) for f, e, _, _ in ROWS if f"{f}|{e}" not in owed}
        self.put("test/roadmap/ties.json", json.dumps({"rows": ties}))
        self.put("audit/FORK-EXPOSURE.md", "# Fork exposure\n\n## 5. The exposures\n\n" + "\n".join("- " + p for p in points) + "\n")
        return roadmap.run(self.index, self.project, docs.run(self.index, self.project), [], measured={self.id[k]: v for k, v in (log or {}).items()})

    def reach(self, page, mechanism, key="entries"):
        """The entry points a mechanism names, without the getters the compiler writes."""
        m = next(m for m in page["mechanisms"] if m["id"] == mechanism)
        return sorted(self.index["functions"][str(i)]["short"] for i in m[key])


def touched(shop, want):
    """New instructions, the caller, the order: only the functions where one of them decides something."""
    page = shop.page()
    want("a new instruction meets only code that reads or deploys bytecode, or uses SELFDESTRUCT", shop.reach(page, "opcodes"),
         ["Copier.bytesOf", "Copier.deploy", "Copier.end", "Copier.hashOf", "Copier.wordOf"])
    want("the caller decides something only where one is refused, or is stored or paid", shop.reach(page, "identity"), ["Desk.hand", "Desk.person", "Desk.put"])
    want("the order decides something only at a price, in a pool, or at a number everybody shares", shop.reach(page, "ordering"), ["Desk.join", "Desk.mark", "Desk.pay"])
    said = {m["id"]: m.get("general", "") for m in page["mechanisms"]}
    want("what is true of every contract is said once", [bool(said[k]) for k in ("identity", "ordering")], [True, True])
    # CALLCODE cannot be written in today's Solidity: its fact is given by hand
    want("CALLCODE is an old instruction that may stop working", "callcode" in roadmap.itself({"facts": [{"k": "asm", "ops": ["callcode"]}], "file": ""}, lambda f: ""), True)


def measured(shop, want):
    """The project's own gas log proves what the scan cannot see; a figure of zero proves nothing."""
    # `far` runs code the scan cannot open, and writes nothing itself
    page = shop.page(log={"Desk.far": {"state": 97920, "refund": 4800, "rows": 1}, "Desk.pay": {"state": 0, "refund": 0, "rows": 1}})
    want("a measured refund shows cleared storage, and `delete` still does without one", shop.reach(page, "refunds"), ["Desk.far", "Desk.wipe"])
    want("the entry points only the gas log shows as clearing storage", shop.reach(page, "refunds", "logged"), ["Desk.far"])
    made, plain = shop.reach(page, "state-gas"), shop.reach(shop.page(), "state-gas")
    want("measured state gas shows created state", ["Desk.far" in made, "Desk.far" in plain], [True, False])
    want("a write in the code still shows created state without a figure", "Desk.note" in plain, True)
    want("a measured figure of zero shows nothing", "Desk.pay" in made, False)
    want("the figure is kept beside its function", next(m for m in page["mechanisms"] if m["id"] == "state-gas")["figures"], {shop.id["Desk.far"]: 97920})
    # the ledger's own reader gives the figures by function; a project with no gas log has none, and nothing breaks
    kept = getattr(gas, "proof", None)
    try:
        gas.proof = lambda project, index: {7: {"state": 1, "refund": 0, "rows": 1}}
        want("the figures are read from the gas ledger", roadmap.proof(shop.project, shop.index), {"7": {"state": 1, "refund": 0, "rows": 1}})
        gas.proof = lambda project, index: {}[0]
        want("a gas log that cannot be read proves nothing", roadmap.proof(shop.project, shop.index), {})
    finally:
        if kept:
            gas.proof = kept
        else:
            del gas.proof


def deploy_day(shop, want):
    """A point for the day of the deploy sets no expiry date; a change that can break a deployed contract does."""
    for words in ("BEFORE THE DEPLOY", "ON THE DAY OF THE DEPLOY", "AT DEPLOYMENT"):
        page = shop.page(f"**The size of a block.** STATE: TO CHECK {words} {WHO}: read the limit of EIP-8037's block.")
        h = page["horizon"]
        want(f"TO CHECK {words} sets no date", [h["expiry"], h["ready"], h["open"], h["deploy"], page["points"][0]["state"]], [None, True, 0, [0], "deploy"])
    want("the point is still named beside the date", "Before the deploy, 1 point is still to check: The size of a block" in roadmap.expiry_line(page), True)
    for what, point in (("a point that only mentions a deploy", f"STATE: TO CHECK {WHO}: decide before the deploy what a full block of EIP-8037 does."),
                        ("a point about the deploy and what comes after it", f"STATE: TO CHECK BEFORE THE DEPLOY AND AFTER THE FORK {WHO}: EIP-8037."),
                        ("the same with a comma", f"STATE: TO CHECK BEFORE THE DEPLOY, AND AGAIN LATER {WHO}: EIP-8037.")):
        page = shop.page("**A dearer slot.** " + point)
        want(what + " still sets the date", [page["horizon"]["expiry"], page["horizon"]["open"], page["points"][0]["state"]], ["Glamsterdam", 1, "check"])
    page = shop.page(f"**The size of a block.** STATE: TO CHECK BEFORE THE DEPLOY {WHO}: EIP-8037.", breaks=["Hegota|8141"])
    want("a change that breaks the deployed contract still sets the date", [page["horizon"]["until"], page["horizon"]["expiry"], page["horizon"]["gates"][2]["state"]], ["Glamsterdam", "Hegotá", "breaks"])


def one_point(shop, want):
    """One point is one thing left to do, whatever it names; two points are two, and a change with no answer is another."""
    wide = f"**The largest call.** STATE: TO CHECK {WHO}: EIP-8037, EIP-7805 and EIP-8141 all make it dearer."
    page = shop.page(wide)
    h, gates = page["horizon"], {g["key"]: g for g in page["horizon"]["gates"]}
    want("one point that names three changes counts once", [h["open"], h["openPoints"], page["summary"]["scheduledOpen"], page["summary"]["scheduledPoints"]], [1, 1, 1, 1])
    want("the point lists every change it names", sorted(page["rows"][i]["key"] for i in page["points"][0]["rows"]), ["Glamsterdam|7805", "Glamsterdam|8037", "Hegota|8141", "K*|8037"])
    want("a later upgrade it names is not called safe, and does not count it again", [gates[k]["state"] for k in ("Glamsterdam", "Hegotá", "K*")] + [len(gates["Hegotá"]["open"]), len(gates["Hegotá"]["also"])],
         ["open", "open", "open", 0, 1])
    want("an answered change the point names is shown as still open", bool(page["rows"][0]["unheld"]), True)
    page = shop.page(wide, f"**A shared caller.** STATE: TO CHECK {WHO}: EIP-8141.", owed=["Glamsterdam|8037"])
    want("two points and a change without an answer are three things left to do", [page["horizon"]["open"], page["horizon"]["openPoints"], page["summary"]["scheduledOpen"]], [3, 2, 3])
    want("the sentence names both kinds", "1 change without an answer that holds and 1 point the project itself still has to check" in roadmap.expiry_line(page), True)


def no_state(shop, want):
    """A point with no state is shown as that; one that says TO CHECK stays open, however it is written."""
    page = shop.page("**An old word.** Every word stays readable (EIP-8037).")
    h = page["horizon"]
    want("a point with no state is neither open nor answered", [page["points"][0]["state"], h["open"], h["expiry"], h["unstated"], page["summary"]["points"]["check"]], ["none", 0, None, [0], 0])
    want("the sentence says that no state is written", "1 point of the fork-exposure document has no state written, " in roadmap.expiry_line(page), True)
    page = shop.page("**An old word.** STATE: PROBABLY, says EIP-8037.")
    want("a state in other words is said to be unreadable", [page["points"][0]["state"], page["points"][0]["unread"], "no state written that can be read" in roadmap.expiry_line(page)], ["none", True, True])
    for what, point, gate in (("written without its reason", "STATE: TO CHECK. EIP-8141.", "Hegotá"), ("with a comma", "STATE: TO CHECK, EIP-8141.", "Hegotá"), ("in bold letters", f"**STATE: TO CHECK** {WHO}: EIP-8141.", "Hegotá"),
                              ("about a change the scan found nothing for", f"STATE: TO CHECK {WHO}: EIP-8450.", "Hegotá"),
                              ("that names no change", f"STATE: TO CHECK {WHO}: ask the auditor.", "Ossification")):
        page = shop.page("**A dearer word.** " + point, owed=["Hegota|8450"])
        want(f"a point to check, {what}, stays open", [page["points"][0]["state"], page["horizon"]["open"], page["horizon"]["expiry"]], ["check", 1, gate])


def limits(shop, want):
    """What a registry's own test shows and where it ends stands under a heading that is true of both halves."""
    shop.rows(limit=SHOWS)
    page = shop.page()
    want("what the test shows, and its limit, is kept whole and apart", [page["rows"][0]["limit"], page["rows"][0]["test"]], [SHOWS, "Measure it."])
    shop.rows(limit="-")
    want("a dash is no limit", shop.page()["rows"][0]["limit"], "")
    shop.rows()
    page = read(os.path.join(SKILL, "app", "web", "forks.js"))
    want("the heading over it is neutral", [bool(re.search(r"r\.limit \? `<dt>What the test shows, and its limit</dt>", page)), "cannot show" in page + read(roadmap.__file__)], [True, False])


def script(shop, want):
    """`roadmap_ties.py` says the same: a point once, by its line, and what sets no date after the date."""
    # written once to the disk of the project: the script reads the registry, the ties and the document itself
    shop.page(f"**The largest call.** STATE: TO CHECK {WHO}: EIP-8037 and EIP-7805.", f"**The size of a block.** STATE: TO CHECK BEFORE THE DEPLOY {WHO}: EIP-8037.")
    out, argv = io.StringIO(), sys.argv
    try:
        sys.argv = ["roadmap_ties.py", shop.root]
        with contextlib.redirect_stdout(out):
            roadmap_ties.main()
    except SystemExit as e:
        want("roadmap_ties.py ends without an error", e.code, 0)
    finally:
        sys.argv = argv
    said = out.getvalue()
    want("roadmap_ties.py names the point once, with its line and its changes",
         [said.count("audit/FORK-EXPOSURE.md:5  still to check: The largest call (it names "), said.count("still to check: The largest call")], [1, 1])
    want("roadmap_ties.py gives the date and what sets none", "Expiry date: Glamsterdam" in said and "Before the deploy, 1 point is still to check: The size of a block" in said, True)
