"""The gas ledger's part of selftest.py: gas_table.py on a small project made for it, the two copies of the kit, and what the
page Gas says of a ledger.

No forge is needed: the lines a gas test prints are piped in, and an old forge is played by a script that says its version.
The page's cases come in twos: `wrong_...` is a thing the page once read wrongly, `real_...` is the same thing where the
warning is true, and must still be given.
"""
import filecmp
import json
import os
import stat
import subprocess
import sys
import tempfile

from _common import SKILL, read
import compiler
import gas
import indexer

KIT = ("Absent.sol", "Arguments.sol", "Compiled.sol", "GasMeter.sol", "HandlerBase.sol", "HostileActors.sol", "HostileFeed.sol", "HostileTokens.sol", "Kit.sol", "Reference.sol",
       "StateDiff.sol", "TouchList.sol")
SLOT = "0x" + "0" * 63 + "7"
SHORT = "GAS|G1|coin transfer|21000|0|0|21000\nGAS|G2|deposit, new holder|80000|97920|0|177920\n"
LONG = ("GAS|G1|coin transfer|21000|0|0|21000|0|0|0|0\nGAS|G2|deposit, new holder|80000|97920|0|177920|1|4|1|0\n"
        f"+ vault {SLOT}\nGASCAP|G9|deposits in one batch|600|16770000\n")


def run(bad):
    before = len(bad)
    ledger(bad)
    if len(bad) == before:
        print("ok    the gas ledger is measured under Glamsterdam's rules, keeps the lines it is given, and names what became dearer")
    before = len(bad)
    kits(bad)
    if len(bad) == before:
        print("ok    the test kit is whole, and the example has the same one")
    before = len(bad)
    page(bad)
    if len(bad) == before:
        print(f"ok    the page Gas: {len(CASES)} cases of which row is whose, what is owed, what a grade rests on, and what is not known")


def kits(bad):
    """The kit a project receives, and the worked example's copy of it when this copy sits in the repository."""
    here = os.path.join(SKILL, "assets", "project", "test", "kit")
    bad += [f"assets/project/test/kit/{name} is missing from this copy of the skill" for name in KIT if not os.path.isfile(os.path.join(here, name))]
    example = os.path.join(os.path.dirname(os.path.dirname(SKILL)), "examples", "vault", "test", "kit")
    if os.path.isdir(example):
        names = sorted(set(os.listdir(here)) | set(os.listdir(example)))
        _, differ, missing = filecmp.cmpfiles(here, example, names, shallow=False)
        bad += [f"test/kit/{name} differs between assets/project and examples/vault" for name in differ + missing]


def ledger(bad):
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        at = lambda *p: os.path.join(root, *p)
        os.makedirs(at("src"))
        doc, log, notes = at("audit", "GAS-COSTS.md"), at("audit", "gas", "ledger.txt"), at("audit", "gas", "measured.json")

        def put(path, text):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)

        def table(*args, lines=None, env=None):
            """(exit code, what it said) of gas_table.py on the project."""
            res = subprocess.run([sys.executable, os.path.join(SKILL, "scripts", "gas_table.py"), root] + (["-"] if lines is not None else []) + list(args),
                                 input=lines, capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **(env or {})))
            return res.returncode, res.stdout + res.stderr

        def want(what, ok, said=""):
            if not ok:
                bad.append(f"gas_table.py, {what}" + (f": {said.strip().splitlines()[-1]}" if said.strip() else ""))

        toml = "[profile.default]\nsrc = \"src\"\n"
        put(at("foundry.toml"), toml)
        put(at("src", "A.sol"), "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.24;\n\ncontract A {}\n")

        code, said = table(lines="GAS|G1|coin transfer|21000|0|0|21000\n")
        want("lines of unknown rules with no state gas are refused", code != 0 and "hardfork" in said and not os.path.exists(log), said)

        code, said = table(lines=SHORT)
        noted = json.loads(read(notes) or "{}").get("ledger", {})
        want("the short form of a line is kept as it was printed", code == 0 and read(log) == SHORT, said)
        want("its table has no column for counts nobody took, and no second table", "Cold accounts" not in (read(doc) or "Cold accounts") and "What fits" not in read(doc))
        want("the main ledger is noted under Glamsterdam's rules", list(noted) == ["amsterdam"] and "other" not in noted["amsterdam"], str(noted))
        want("the table names its rules", "Measured under Glamsterdam's rules with:" in (read(doc) or ""))

        code, said = table(lines="noise\n  " + LONG)
        want("the long form, the created slots and the longest list are kept", code == 0 and read(log) == LONG, said)
        text = read(doc) or ""
        want("the counts have columns", "| G2 | deposit, new holder | 80,000 | 97,920 | 0 | 177,920 | 1 | 4 | 1 | 0 |" in text)
        want("the longest list has a table of its own", "## What fits one transaction" in text and "| G9 | deposits in one batch | 600 | 16,770,000 |" in text)
        want("--check holds on what was just written", table("--check")[0] == 0, table("--check")[1])
        put(doc, text.replace("| 600 |", "| 700 |"))
        want("--check sees a list changed by hand", table("--check")[0] == 1)
        put(doc, text)
        every, now = at("audit", "gas", "functions.json"), json.loads(read(notes) or "{}").get("ledger", {}).get("amsterdam", {}).get("code", "")
        put(every, json.dumps({"rules": {"amsterdam": {"measured": {"at": "2026-01-01", "code": now}}}}))
        want("--check holds on a report of every function made on this code", bool(now) and table("--check")[0] == 0, table("--check")[1])
        put(every, json.dumps({"rules": {"amsterdam": {"measured": {"at": "2026-01-01", "code": "0" * 16}}}}))
        code, said = table("--check")
        want("--check sees a report of every function made on older code", code == 1 and "run gas_table.py --functions" in said, said)
        os.remove(every)

        files = {p: read(p) for p in (doc, log, notes)}
        code, said = table("--diff", lines=LONG)
        want("--diff is green when nothing moved", code == 0 and "3 of 3 rows" in said, said)
        worse = LONG.replace("80000|97920|0|177920|1|4|1|0", "82000|97920|0|179920|2|4|1|0").replace("|600|", "|580|")
        code, said = table("--diff", lines=worse)
        want("--diff is red on a dearer row and a shorter list, and says what moved",
             code == 1 and "+2,000 (+1.12%)" in said and "cold 1 -> 2" in said and "Dearer: G2 now 179,920, because" in said and "Dearer: G9 now 580, because" in said, said)
        want("--diff writes nothing", files == {p: read(p) for p in files})
        reasons = "\nDearer: G2 now 179,920, because a deposit reads the cap.\n- Dearer: G9 now 580, because each one reads the cap.\n"
        put(doc, text + reasons)
        want("--diff takes the written reasons", table("--diff", lines=worse)[0] == 0, table("--diff", lines=worse)[1])
        want("a reason holds for its own figure only", table("--diff", lines=worse.replace("179920", "179921"))[0] == 1)
        put(doc, text.replace("<!-- gas-table:end -->", reasons + "<!-- gas-table:end -->"))
        want("a reason inside a generated table does not count", table("--diff", lines=worse)[0] == 1)
        put(doc, text)
        ended = LONG.replace("177920|1|4|1|0", "177920|1|4|1|0|landed").replace("GASCAP", "GAS|G3|deposit, over the cap|30000|0|0|30000|1|0|0|0|refused\nGASCAP")
        code, said = table(lines=ended)
        want("how a call ended is kept as it was printed, and has a column", code == 0 and read(log) == ended and "| 1 | 0 | landed |" in read(doc) and "| 0 | 0 | refused |" in read(doc) and table("--check")[0] == 0, said)
        code, said = table("--diff", lines=ended.replace("|landed", "|refused"))
        want("--diff says that a call which landed is refused now", "landed -> refused" in said, said)
        table(lines=LONG)
        want("--diff is green when a row became cheaper", table("--diff", lines=LONG.replace("177920", "177000"))[0] == 0)

        code, said = table("--rules", "osaka", lines=SHORT.replace("97920", "0"))
        want("--rules keeps a second ledger beside the main one", code == 0 and read(log) == LONG and "## The ledger under `osaka`" in read(doc) and table("--check")[0] == 0, said)

        # a project measured before this rule: the main ledger under the old rules, Glamsterdam's in a table of its own
        os.remove(at("audit", "gas", "ledger-osaka.txt"))
        put(log, SHORT.replace("|97920|", "|0|"))
        put(notes, json.dumps({"ledger": {"osaka": {"at": "2026-01-01"}, "amsterdam": {"at": "2026-01-01", "other": True}}}))
        put(at("audit", "gas", "ledger-amsterdam.txt"), SHORT)
        put(doc, "# Gas costs\n\nMy words.\n\n<!-- gas-table:start -->\n<!-- gas-table:end -->\n\n## The ledger under `amsterdam`\n\n<!-- gas-table:amsterdam:start -->\n"
                 "<!-- gas-table:amsterdam:end -->\n\n## Notes\n\nMore of them.\n")
        code, said = table("--check")
        want("--check names a ledger of the rules before Glamsterdam", code == 1 and "measured under the rules before Glamsterdam: run gas_table.py" in said, said)
        want("--diff does not compare two sets of rules", table("--diff", lines=SHORT)[0] == 1)
        code, said = table(lines=SHORT)
        text, noted = read(doc) or "", json.loads(read(notes) or "{}").get("ledger", {})
        want("one ledger is left, and the words around the tables stay", code == 0 and not os.path.exists(at("audit", "gas", "ledger-amsterdam.txt")) and list(noted) == ["amsterdam"]
             and "ledger under" not in text and "My words." in text and "## Notes\n\nMore of them." in text and table("--check")[0] == 0, said)
        put(notes, "{}")
        put(log, SHORT.replace("|97920|", "|0|"))
        want("a ledger with no note and no state gas is taken for an old one", "before Glamsterdam" in table("--check")[1])

        # an older forge ignores the setting and would measure under older rules
        if os.name == "posix":
            fake = at("bin", "forge")
            put(fake, "#!/bin/sh\nif [ \"$1\" = --version ]; then echo 'forge Version: 1.4.4-stable'; else printf 'GAS|G1|x|1|0|0|1\\n'; fi\n")
            os.chmod(fake, os.stat(fake).st_mode | stat.S_IXUSR)
            kept = read(log)
            code, said = table(env={"PATH": at("bin") + os.pathsep + os.environ.get("PATH", "")})
            want("an older forge is refused in one sentence", code != 0 and "update Foundry to 1.10.1 or newer" in said and read(log) == kept, said)


# ── the page Gas ──

LIBRARY = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;
abstract contract Base {
    mapping(address => uint256) public count;
    function send(address to) external { --count[msg.sender]; ++count[to]; }
}
"""
SHOP = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;
import {Base} from "../lib/base/Base.sol";
error No();
interface IHub { function run(uint256 n) external; }
contract Ticket is Base {
    function print() external { ++count[msg.sender]; }
}
contract Coin {
    mapping(address => uint256) public units;
    function send(address to, uint256 n) external { units[msg.sender] -= n; units[to] += n; }
}
contract Desk {
    IHub public immutable HUB;
    address public owner;
    address public keeper;
    uint256 public total;
    uint256[] public list;
    constructor(IHub hub) { HUB = hub; owner = msg.sender; }
    function put(uint256 n) external { list.push(n); total += n; }
    function take(uint256 n) external { total -= n; }
    function pay() external { for (uint256 i; i < list.length; ++i) total += list[i]; }
    function setKeeper(address who) external { if (msg.sender != owner) revert No(); keeper = who; }
    function tick() external { if (msg.sender != keeper) revert No(); ++total; }
    function onRun(uint256 n) external { if (msg.sender != address(HUB)) revert No(); total += n; }
    function open() external returns (address) { return address(new Coin()); }
    function sumOf(uint256 at) external view returns (uint256) { return list[at]; }
    receive() external payable {}
}
"""
SHOP_TEST = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;
import {Ticket} from "../src/Shop.sol";
contract PassTest {
    function test_G10_aPassIsSent() external { Ticket t = new Ticket(); t.print(); t.send(address(1)); }
}
"""
NEW = 97920
put = lambda id_, what, regular, state=0, refund=0, end="": f"GAS|{id_}|{what}|{regular}|{state}|{refund}|{regular + state - refund}{end}\n"
# one row for every function of the shop somebody calls, so that a case which adds or drops one sees that one alone
FULL = (put("G1", "coin transfer", 21000) + put("G2", "put, new entry", 60000, 2 * NEW) + put("G3", "take, a part", 50000) + put("G4", "pay, 1 entry", 40000) + put("G5", "pay, 50 entries", 90000)
        + put("G6", "setKeeper, first", 45000, NEW) + put("G7", "tick, any", 48000) + put("G8", "open, any", 200000, 1530 * 900 + 183600) + put("G9", "print, first", 45000, NEW) + put("G10", "Coin.send, first", 52000, NEW))


def page(bad):
    with tempfile.TemporaryDirectory(prefix="fp-selftest-") as tmp:
        root = os.path.join(os.path.realpath(tmp), "shop")

        def write(name, text):
            os.makedirs(os.path.dirname(os.path.join(root, name)), exist_ok=True)
            with open(os.path.join(root, name), "w", encoding="utf-8") as fh:
                fh.write(text)

        write("foundry.toml", "[profile.default]\nsrc = \"src\"\nlibs = [\"lib\"]\n")
        write("lib/base/Base.sol", LIBRARY)
        write("src/Shop.sol", SHOP)
        write("test/Shop.t.sol", SHOP_TEST)
        write("docs/meter.md", "How the meter is held to a plain transaction.\n")
        index = indexer.build(compiler.Project(root))
        if not index.get("ok") or not index["tests"]:
            bad.append(f"the page Gas: the shop does not compile: {str(index.get('errors') or index.get('testErrors'))[:200]}")
            return
        shop = Shop(root, index, write)
        for case in CASES:
            try:
                got = case(shop)
            except (KeyError, IndexError, StopIteration, TypeError) as e:
                got = f"{type(e).__name__}: {e}"
            if got is not True:
                bad.append(f"the page Gas, {case.__name__}: {case.__doc__} Got: {got}")


class Shop:
    """The small project of the page's cases, read with the ledger and the settings each case gives."""

    def __init__(self, root, index, write):
        self.root, self.index, self.write = root, index, write

    def id(self, short):
        return next(i for i, f in self.index["functions"].items() if f["short"] == short)

    def read(self, rows, says=None, config=None, roadmap=None, notes=None):
        self.write("audit/gas/ledger.txt", rows)
        self.write("audit/gas/measured.json", json.dumps(notes or {}))
        self.write(".forkproof/gas.json", json.dumps(says or {}))
        self.write(".forkproof/config.json", json.dumps(config or {}))
        self.project = compiler.Project(self.root)
        self.page = g = gas.run(self.index, self.project, roadmap)
        seen = [r for f in g["functions"] for r in f["rows"].get("amsterdam", []) + f.get("inside", {}).get("rows", [])] + [r for x in g["reads"] + g["foreign"] for r in x["rows"]] + [u["row"] for u in g["unsure"]]
        lost = {(r["id"], r["what"]) for r in gas.shown(self.project)[0].get("amsterdam", [])} - {(r["id"], r["what"]) for r in seen + g["others"].get("amsterdam", [])}
        if lost:
            raise KeyError(f"rows of the ledger that have no place on the page: {sorted(lost)}")
        return self

    def fn(self, short):
        return next(f for f in self.page["functions"] if f["short"] == short)

    def now(self, short):
        return self.fn(short)["now"].get("amsterdam") or {}

    def owed(self):
        """The functions that owe a row and have none: by the page, and by the rule the test plan reads."""
        doors = [f for f in self.page["functions"] if f["mutating"] and "inside" not in f]
        mine, rule = sorted(f["short"] for f in doors if not f["now"]), gas.measured(self.project, self.index)
        within = gas.inside(self.project, self.index)
        other = sorted(self.index["functions"][str(i)]["short"] for i in self.index["entryPoints"] if str(i) not in rule and str(i) not in within and self.index["functions"][str(i)]["where"] == "src")
        return mine if mine == other else [f"the page: {mine}", f"the rule of both pages: {other}"]

    def habit(self, begins):
        return next(h for h in self.page["habits"] if h["what"].startswith(begins))


def _is(got, want):
    return True if got == want else f"{got}, not {want}"


# which contract a row is about, when several have the function
def wrong_name_of_two_contracts(shop):
    """A row whose function two contracts have, one of them by inheriting it, counts for neither and is asked about."""
    p = shop.read(FULL.replace("Coin.send, first", "send of a ticket"))
    return _is(([sorted(u["names"]) for u in p.page["unsure"]], p.owed()), ([["Coin.send", "Ticket.send (inherited from Base)"]], ["Coin.send"]))


def real_name_with_its_contract(shop):
    """A row that names its contract counts for that contract alone, and the function nobody measured is still owed."""
    tied = shop.read(FULL.replace("Coin.send, first", "send of a ticket"), {"functions": {"Ticket.send": {"rows": ["G10"]}}})
    if tied.page["unsure"] or [x["name"] for x in tied.page["foreign"]] != ["Ticket.send (inherited from Base)"]:
        return f"with the row tied to one of them: {tied.page['unsure']}, {tied.page['foreign']}"
    p = shop.read(FULL.replace("take, a part", "send, a pass (Coin)").replace("Coin.send, first", "Ticket.send, a pass"))
    return _is((p.now("Coin.send").get("paid"), [x["name"] for x in p.page["foreign"]], p.page["unsure"], p.owed()), (50000, ["Ticket.send (inherited from Base)"], [], ["Desk.take"]))


# what runs inside a call to something else
def wrong_callback_called_unmeasured(shop):
    """A function only a contract fixed for good may call, and `receive`, owe no row; the rows the project ties to one are shown with it."""
    rows = FULL + put("G11", "a run through the hub, one unit", 70000)
    asked = shop.read(rows).fn("Desk.onRun")["inside"]
    if asked["rows"] or [r["id"] for r in asked["maybe"]] != ["G11"]:
        return f"with nothing tied to it: {asked}"
    p = shop.read(rows, {"functions": {"Desk.onRun": {"inside": ["G11"]}}})
    return _is((p.owed(), sorted(f["short"] for f in p.page["functions"] if "inside" in f), [r["paid"] for r in p.fn("Desk.onRun")["inside"]["rows"]], [r["id"] for r in p.page["others"]["amsterdam"]]),
               ([], ["Desk.onRun", "Desk.receive"], [70000], ["G1"]))


def real_function_behind_a_key(shop):
    """A function that a stored address may call, the owner's or a keeper's, still owes a row."""
    return _is(shop.read(FULL.replace("setKeeper", "another one").replace("tick", "something else")).owed(), ["Desk.setKeeper", "Desk.tick"])


# reads
def wrong_read_left_without_a_place(shop):
    """A row that begins with the word read, or with a view's own name, is shown with that view."""
    p = shop.read(FULL + put("G12", "read sumOf, the first", 30000) + put("G13", "read total", 28000))
    return _is(([(r["short"], [x["paid"] for x in r["rows"]]) for r in p.page["reads"]], [r["id"] for r in p.page["others"]["amsterdam"]]), ([("Desk.sumOf", [30000]), ("Desk.total", [28000])], ["G1"]))


def real_read_of_no_known_name(shop):
    """A read of a name the code does not have stays beside the functions, and a read never counts for a function that changes state."""
    p = shop.read(FULL.replace("take, a part", "read take, a part") + put("G12", "read average, the first", 30000))
    return _is(([r["id"] for r in p.page["others"]["amsterdam"]], p.page["reads"], p.owed()), (["G1", "G3", "G12"], [], ["Desk.take"]))


# the grade
MIX = {"scenarios": [{"name": "A day", "items": [["G3", 9], ["G8", 1]]}, {"name": "A week", "items": [["G4", 1], ["G5", 1]]}]}


def wrong_grade_of_steps_done_once(shop):
    """The grade rests on the project's own mixes, and what is done once, a new contract, is left out of it and named."""
    q, plain = shop.read(FULL, MIX).page["quality"], shop.read(FULL, {"functions": {"Desk.put": {"often": "once"}}}).page["quality"]
    kept = shop.read(FULL, {**MIX, "functions": {"Desk.open": {"often": "again"}}}).page["quality"]
    return _is((q["title"], q["basis"], [(p["name"], p["paid"]) for p in q["parts"]], [x["name"] for x in q["left"]], plain["basis"], sorted(x["name"] for x in plain["left"]), kept["parts"][-1]["calls"], kept["left"]),
               ("Light", "mixes", [("A day", 50000), ("A week", 65000)], ["open, any"], "functions", ["open", "put"], 10, []))


def real_app_that_is_dear(shop):
    """An app whose usual calls are dear is still graded heavy, and a mix that names a row the ledger lost is not used and is reported."""
    dear = FULL.replace("|50000|", "|900000|").replace("|50000\n", "|900000\n")
    q = shop.read(dear, {"scenarios": [MIX["scenarios"][0]]}).page["quality"]
    p = shop.read(FULL, {"scenarios": [{"name": "A day", "items": [["G3", 1], ["G99", 5]]}]}).page
    return _is((q["title"], q["share"] > 250, p["quality"]["basis"], [x.split(": ", 1)[1] for x in p["mixes"]["missing"]]), ("Heavy", True, "functions", ["A day: G99: the ledger has no such row"]))


# the usual call
def wrong_middle_row_called_usual(shop):
    """A function with several rows has no single figure, unless the project names the row that is its usual call."""
    rows, name = FULL + put("G4", "pay, 20 entries", 60000), {"functions": {"Desk.pay": {"usual": "G4 pay, 1 entry"}}}
    a, b = shop.read(rows).now("Desk.pay"), shop.read(rows, name).now("Desk.pay")
    return _is((a["pick"], b["pick"], b["paid"], shop.now("Desk.take")["pick"]), ("one of them", "named", 40000, "only"))


def real_usual_row_that_is_gone(shop):
    """A usual row the ledger does not have is reported, and the function keeps its range."""
    p = shop.read(FULL, {"functions": {"Desk.pay": {"usual": "pay, 3 entries"}, "Desk.gone": {"usual": "G4"}}})
    want = [".forkproof/gas.json: functions: Desk.gone: the code has no such function", ".forkproof/gas.json: functions: Desk.pay: usual: pay, 3 entries: the ledger has no such row"]
    return _is((p.now("Desk.pay")["pick"], sorted(p.page["mixes"]["missing"]), sorted(gas.missing(p.project, p.index))), ("one of them", want, want))


# two lengths
def wrong_two_lengths_not_seen(shop):
    """Two rows that differ in one number are two lengths, whatever their ids, and one entry is the singular of fifty entries."""
    p = shop.read(FULL)
    return _is(([[x["n"] for x in s["points"]] for s in p.page["series"]], p.habit("What can grow")["state"]), ([[1, 50]], "good"))


def real_loop_measured_at_one_length(shop):
    """A loop measured at one length is named, and a standard's number, a percentage or an amount of money is no length."""
    rows = "".join(line + "\n" for line in FULL.splitlines() if "|pay" not in line)
    p = shop.read(rows + "".join(put("G4", f"pay, {what}", 40000) for what in ("an ERC-20", "an ERC-721", "at 5% of it", "at 9% of it", "for 10 USDC", "for 30 USDC")))
    h = p.habit("What can grow")
    return _is((p.page["series"], h["state"] != "good", "For pay, no two rows" in h["says"]), ([], True, True))


# what is looked for in one form only
def wrong_control_called_missing(shop):
    """A control of the meter this page did not find is not found, never missing, and the project can name its own."""
    rows, one = FULL.replace("coin transfer", "a plain payment"), "The meter has a control"
    a, b = shop.read(rows).habit(one), shop.read(rows, {"evidence": {"meter": ["docs/meter.md", "PassTest"]}}).habit(one)
    return _is((a["state"], "not found in the form this page reads" in a["says"], b["state"], "docs/meter.md" in b["says"] and "PassTest (1 test, test/Shop.t.sol)" in b["says"]), ("unknown", True, "own", True))


def real_control_that_reads_wrong(shop):
    """A coin transfer that does not read 21,000 is a wrong meter, whatever evidence the project names, and the row is named; evidence that does not exist is reported."""
    p = shop.read(FULL.replace("|21000|", "|23000|"), {"evidence": {"meter": ["docs/meter.md", "docs/gone.md"]}})
    h = p.habit("The meter has a control")
    return _is((h["state"], "G1 coin transfer" in h["says"] and "23,000" in h["says"], p.page["mixes"]["missing"]),
               ("warning", True, [".forkproof/gas.json: evidence: meter: docs/gone.md: the project has no such test, suite or file"]))


# a call that was refused
def wrong_landed_call_taken_for_refused(shop):
    """A call that created state or got a refund landed, whatever its text says, and so did one whose row records it."""
    rows = FULL.replace("take, a part", "take, to a wallet that refuses it").replace("|50000|0|0|50000\n", "|50000|97920|0|147920\n") + put("G14", "tick, a refused token is kept", 47000, end="|landed")
    p = shop.read(rows)
    return _is((p.now("Desk.take").get("paid"), [r.get("outcome") for r in p.fn("Desk.take")["rows"]["amsterdam"]], len(gas.priced(p.fn("Desk.tick")["rows"]["amsterdam"])), p.owed()), (147920, [None], 2, []))


def real_refused_call(shop):
    """A call recorded as refused gives no function its figure, in either shape of a ledger, and one nobody can tell is marked."""
    p = shop.read(FULL.replace("|50000|0|0|50000\n", "|50000|0|0|50000|refused\n").replace("tick, any", "tick, refused as too early"))
    a = (p.now("Desk.take"), p.fn("Desk.take")["rows"]["amsterdam"][0]["outcome"], p.now("Desk.tick")["outcome"], p.owed())
    p.write("docs/raw.txt", "MEASURED|G3 take, a part|50000|0|0|50000|refused\nMEASURED|G2 put, new entry|60000|97920|0|157920|landed\nMEASURED|G7 tick, any|48000|0|0|48000|\n")
    p = shop.read(FULL, config={"gasLedger": {"file": "docs/raw.txt", "line": "MEASURED", "columns": ["regular", "state", "refund", "paid", "outcome"]}})
    return _is((a, sorted(gas.measured(p.project, p.index)) == sorted([p.id("Desk.put"), p.id("Desk.tick")])), (({}, "refused", "unknown", ["Desk.take"]), True))


# one count for both pages
def wrong_two_counts(shop):
    """The page and the test plan's rule count alike, and what a table of a document names in backticks measures nothing."""
    p = shop.read(FULL.replace("take, a part", "others, a part"))
    p.write("audit/GAS-COSTS.md", "The function `take` costs little.\n")
    got = (p.owed(), p.habit("Every function that changes state")["says"])
    os.remove(os.path.join(p.root, "audit", "GAS-COSTS.md"))
    return _is(got, (["Desk.take"], "7 of 8. 2 others run only inside another call, and owe no row"))


def real_proof_of_new_state_and_refunds(shop):
    """What the ledger proves of a function is its largest state gas and refund, and a project with no ledger proves nothing."""
    p = shop.read(FULL + put("G4", "pay, all", 40000, NEW, 9000))
    got, i = gas.proof(p.project, p.index), p.id("Desk.pay")
    none = shop.read("")
    return _is((got[i], p.id("Desk.onRun") in got, gas.proof(none.project, none.index)), ({"state": NEW, "refund": 9000, "rows": 3}, False, {}))


# what can move a price
def _met(shop, *names):
    ids = [str(i) for i in shop.index["entryPoints"]]
    return {"features": {i: {"writes": 1, **({"signature": 1} if shop.index["functions"][i]["short"] in names else {})} for i in ids}}


def wrong_change_of_all_said_of_each(shop):
    """A change that meets every function is said of the project, and singles out none."""
    m = next(x for x in shop.read(FULL, roadmap=_met(shop)).page["moves"] if x["id"] == "tree")
    return _is((m["reach"], m["meets"], m["which"]), ("every", 8, []))


def real_change_of_one_function(shop):
    """A change that meets one function names that function."""
    m = next(x for x in shop.read(FULL, roadmap=_met(shop, "Desk.take")).page["moves"] if x["id"] == "ecrecover")
    return _is((m["reach"], [str(i) for i in m["which"]]), ("some", [shop.id("Desk.take")]))



# what the project writes about its own rows
def wrong_one_name_under_inside_lost_its_row(shop):
    """A row the project ties to a call that runs a function, written as one name and not as a list, is shown with that function."""
    rows = FULL + put("G11", "a run through the hub, one unit", 70000)
    p = shop.read(rows, {"functions": {"Desk.tick": {"inside": "G11"}}})
    return _is(("inside" in p.fn("Desk.tick"), [r["paid"] for r in p.fn("Desk.tick").get("inside", {}).get("rows", [])], "Desk.tick" in p.owed()), (True, [48000, 70000], False))       # its own row, then the one tied to it


def real_usual_row_under_another_name_counts_once(shop):
    """A usual row that does not begin with the function's name is a row of that function for the page and for the test plan alike."""
    rows = FULL.replace("take, a part", "a part taken back")
    p = shop.read(rows, {"functions": {"Desk.take": {"usual": "G3"}}})
    return _is((p.now("Desk.take").get("paid"), p.owed()), (50000, []))


def wrong_star_took_the_next_ids(shop):
    """`G1*` stands for G1 and its parts, not for G10."""
    p = shop.read(FULL, {"functions": {"Desk.tick": {"rows": ["G1*"]}}})
    return _is(sorted(r["id"] for r in p.fn("Desk.tick")["rows"]["amsterdam"]), ["G1", "G7"])


def real_row_without_its_outcome_cell(shop):
    """A row of a project's own log that leaves out its last cell, the outcome, is read, and one with a cell that is no number is not."""
    shape = ("MEASURED", ["regular", "state", "refund", "paid", "outcome"])
    got = [gas._row("MEASURED|G2 put, new|60000|0|0|60000", shape), gas._row("MEASURED|G2 put, new|60000|0|0|60000|landed", shape), gas._row("MEASURED|G2 put, new|60000|0|zero|60000", shape)]
    return _is([(r or {}).get("paid") for r in got] + [(got[1] or {}).get("outcome")], [60000, 60000, None, "landed"])

CASES = [f for name, f in list(globals().items()) if name.startswith(("wrong_", "real_"))]
