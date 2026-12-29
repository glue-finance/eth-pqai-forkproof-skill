"""The parts an app does not have, read from its build, and the generated test that holds each of them.

An audit question is often about a part: a price feed, a loan, a vote, a proxy. features.py says from the sources that a part is absent.
This file asks the same of the compiled code, and writes a test that is red on the day somebody adds the part.

What says a part is in `data/parts.json`: the functions its standards and best-known contracts use, a few other numbers, and the
instructions only it needs. For a part to be called absent here, three things hold together:

    1. features.py calls it absent: no name, no fact and no shape of the sources shows it
    2. no contract that ships holds one of the part's numbers, in any of the three forms the compiler writes (`numbers`)
    3. no contract that ships uses one of its instructions

When the sources say absent and the code holds a number, nothing is decided: the answer is the contract, the number and the byte.

The generated test (`render`) repeats the second and the third on every run, asks every contract for every function of the part, and
keeps three lists closed: the contracts and their functions, the outside files, and what the app calls while the project's own tests
run. `held` says which parts such a test holds today, and says nothing when the file, the build or the code does not agree any more.

What is not seen here: a number the code puts together while it runs, and a part written under names and with functions nobody
else uses. The first is met by the test that watches what the app calls, the second by the closed list of functions: both turn red.
"""
import json
import os
import re

import features
import generated
import seen as runs
from compiled import Build, bare, changing, folders, runs_app
from keccak import selector

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(os.path.dirname(HERE))
PARTS = os.path.join(SKILL, "data", "parts.json")
FAMILIES = ("ABS", "ABSENT", "NOPART", "GONE")     # the first one no other test of the project uses
SHEET = generated.Sheet("Absent", "absent", FAMILIES, ("Compiled.sol", "Absent.sol"))
RUNS = 12                                          # the most tests of the project one generated file runs
SUITES = 6                                         # and the most test contracts it creates for them
# what a fallback does when it hands a call on
HANDS = {"lowcall", "delegatecall", "extcall", "asm", "valuecall", "create", "precompile", "stipend"}
_PARTS = {}


def table():
    """What `data/parts.json` holds."""
    if not _PARTS:
        with open(PARTS, encoding="utf-8") as fh:
            _PARTS.update(json.load(fh))
    return _PARTS


# ── what the sources and the build say of each part ──────────────────────────────────────────────────────────────────
def decide(build, feats):
    """[{"key", "n", "title", "state", "why"}] for every part, in the order of its number. `state`: "absent" (a test can hold it), "there" (the
    sources show it, or may), "undecided" (the sources show nothing and the code does), "cannot" (nothing from outside shows it)."""
    out = []
    for p in table()["parts"]:
        f = feats["features"][p["key"]]
        row = {"key": p["key"], "n": p["n"], "title": p["title"], "part": p}
        if f["state"] != "absent":
            t = (f["traces"] or [{"file": "", "line": 0, "what": "the reader cannot tell"}])[0]
            where = f"{t['file']}:{t['line']}: " if t["file"] else ""
            out.append(dict(row, state="there", why=("" if f["state"] == "present" else "not sure: ") + where + t["what"]))
            continue
        why = _held_by_code(build, p)
        out.append(dict(row, state="undecided" if why else "absent", why=why))
    said = {k: why for k, why in table()["none"]}
    out += [{"key": k, "n": 0, "title": feats["features"][k]["title"], "state": "cannot", "why": said[k], "part": None} for k in said if feats["features"][k]["state"] == "absent"]
    return out


def _held_by_code(build, p):
    """The first place of the build that shows this part, or ""."""
    wanted = [(int(selector(f), 16), f"`{f}`, a function of {whose}") for f, whose in p["functions"]] + [(int(w, 16), what) for w, what in p["words"]]
    for r in build.ships():
        held, ops = build.holds(r)
        for number, what in wanted:
            if number in held:
                return f"{r['name']} holds 0x{number:08x} {held[number]}, which is {what}, and no name in the sources says so"
        for op, name in p["opcodes"]:
            if int(op, 16) in ops:
                return f"{r['name']} uses the instruction {name} {ops[int(op, 16)]}, and no name in the sources says so" + (
                    f" (it is linked with {generated.many(r['links'])}, and every call of a linked library is such an instruction)" if r["links"] and name == "DELEGATECALL" else "")
        if p.get("coin") and any(x.get("stateMutability") == "payable" for x in r["abi"]):
            return f"{r['name']} has a function that takes the coin"
    return ""


def hands_on(build, index):
    """The contracts whose `fallback` may hand a call it does not know to another contract. One whose `fallback` could not be read is among them."""
    out, fns, short = [], index.get("functions", {}), {}
    for key, c in index.get("contracts", {}).items():
        short[f"{c['file']}:{c.get('short') or key}"] = (key, c)
    for r in build.ships():
        if not any(x.get("type") == "fallback" for x in r["abi"]):
            continue
        key, c = short.get(r["name"], (None, None))
        found = None
        for k in [key, *(c.get("linearNames") or [])] if c else ():
            ids = [str(i) for i in (index["contracts"].get(k) or {}).get("functions", [])]
            found = found or next((fns[i] for i in ids if i in fns and fns[i]["kind"] == "fallback"), None)
        if found is None or HANDS & (set(found["reach"].get("facts", [])) | {x.get("k") for x in found.get("facts", [])}) or found["reach"].get("cut"):
            out.append(r["name"])
    return out


def asks(build, index):
    """The functions the app may call on another contract: those another contract or interface of the build declares, or a text of the sources
    spells, and whose number stands in the app's code. A function the contract itself answers counts only when another one declares it too, or
    when a line of the sources calls it. And the lists every app needs: a plain payment, and Ethereum's own functions the code names."""
    known, out = dict(build.known), set()
    for path in build.project.sources(build.project.src):
        for m in re.finditer(r"[\"']([A-Za-z_$][\w$]*\([\w$,()\[\]]*\))[\"']", bare(build.project, path)):
            known.setdefault(selector(m.group(1)), m.group(1))
    called, facts = set(), set()
    for f in index.get("functions", {}).values():
        if f["where"] == "test":
            continue
        facts |= {x.get("k") for x in f.get("facts", [])}
        for c in f.get("calls", []):
            if c.get("kind") == "external" and str(c.get("to")) in index["functions"]:
                called.add(index["functions"][str(c["to"])].get("selector"))
    other = {s for r in build.lib for s in r["methods"].values()} | _interfaces(build)
    for r in build.ships():
        held, own = build.holds(r)[0], set(r["methods"].values())
        out |= {f for s, f in known.items() if int(s, 16) in held and (s not in own or s in called or s in other)}
    out = sorted(out)
    if facts & {"valuecall", "stipend"}:
        out.append("(no data)")
    return out + (["precompile 1"] if "ecrecover" in facts else [])


def _interfaces(build):
    """The numbers of the functions that an interface or an abstract contract of the build declares."""
    out = set()
    for path, art in build._artifacts({os.path.basename(f) for f in [*build.outside, *build.project.sources(build.project.src)]}):
        r = build._row(path, art)
        if r and not r["code"]:
            out |= set(r["methods"].values())
    return out


# ── the project's own tests that run the app ─────────────────────────────────────────────────────────────────────────
def flows(build, index, keep=(), more=True, not_=(), hands=()):
    """(["path:Suite test_name()"], the functions that change state and that none of them runs). As few tests as run as many of the app's
    functions as they can. `keep`: the ones a file that is there names, which stay while they are there; with `more` false nothing is added
    to them. `not_`: the ones a run showed not to pass here. `hands`: contracts that hand calls on, for each of which a suite that names it is
    wanted too, because one that runs has to be asked."""
    want, rows = changing(index), runs_app(build, index, not_)
    chosen = [r for r in rows if r["line"] in keep]
    left, there = set(want) - {c for r in chosen for c in r["calls"]}, list(dict.fromkeys(r["at"] for r in chosen))
    while left and len(chosen) < RUNS and (more or not chosen):
        rows = [r for r in rows if r["calls"] & left and (r["at"] in there or len(there) < SUITES)]
        if not rows:
            break
        best = max(rows, key=lambda r: (len(r["calls"] & left), r["saw"], r["at"] in there, -len(r["calls"]), r["line"]))
        chosen.append(best)
        left -= best["calls"]
        there += [best["at"]] if best["at"] not in there else []
    named = lambda r, c: re.search(r"(?<![\w$])" + re.escape(c.rsplit(":", 1)[1]) + r"(?![\w$])", bare(build.project, r["at"].rsplit(":", 1)[0]))
    for c in hands if more else ():
        if not any(named(r, c) for r in chosen):
            chosen += [r for r in runs_app(build, index, not_) if named(r, c)][:1]
    return sorted(r["line"] for r in chosen), sorted(want[i]["short"] for i in left)


# ── the generated file ───────────────────────────────────────────────────────────────────────────────────────────────
def _camel(key):
    return {"feed": "NoPriceFeed", "price": "NoPrice", "ammprice": "NoPriceOfAPool", "lending": "NoLoan", "leverage": "NoLeverage", "flashloan": "NoFlashLoan", "trade": "NoTrade", "auction": "NoAuction",
            "reveal": "NoHiddenChoice", "signature": "NoSignature", "merkle": "NoProof", "bridge": "NoBridge", "vote": "NoVote", "timelock": "NoTimelock", "upgrade": "NoUpgrade", "proxy": "NoProxy",
            "clone": "NoClone", "initializer": "NoInitialize", "wallet": "NoSmartAccount", "forwarder": "NoForwarder", "nft": "NoNft", "shares": "NoShares", "random": "NoRandomDraw", "validator": "NoValidator",
            "rewards": "NoReward", "native": "NoCoin", "pause": "NoPause", "transient": "NoTransientStorage", "multicall": "NoMulticall"}[key]


TOP = "// What the functions below need: imports, a contract of your own."
HAND = """
    // Contracts of the app as they run, when no test of the project creates them in its `setUp`: deploy them here and give their addresses.
    // function _live() internal override returns (address[] memory who) {
    //     who = new address[](1);
    //     who[0] = address(new Proxy(address(new App())));
    // }

    // What else the app is meant to call. The test names what it saw: one function on each line, `(no data)` or `precompile 1`.
    // function _alsoAsks() internal pure override returns (string memory) {
    //     return "approve(address,uint256)\\n";
    // }
"""


def plan(project, index, feats=None, file=None, more=False, not_=()):
    """Everything the generated file is made of, and what is not covered. `why`: the reasons for which no file can be written. `file`: the one
    that is there (`read`), whose choice of tests is kept, so that a test added elsewhere does not change it; `more` adds to it the tests
    that run what no chosen one runs, and `not_` takes the ones out that a run showed not to pass there."""
    build = Build(project)
    feats = feats or features.run(index, project)
    fam = SHEET.family(project, index)
    P = {"build": build, "index": index, "why": list(build.why), "family": fam, "parts": [], "flows": [], "notRun": [], "hands": [], "asks": []}
    for x in feats["blind"]:
        P["why"].append(f"{x['file']}:{x['line']}: {x['what']}. So nothing is called absent in this project")
    if fam is None:
        P["why"].append(f"tests of this project use every one of the ids {', '.join(f + 'n' for f in FAMILIES)}")
    if P["why"]:
        return P
    P["parts"] = decide(build, feats)
    P["hands"] = hands_on(build, index)
    P["asks"] = asks(build, index)
    P["flows"], P["notRun"] = flows(build, index, generated.listed(file["text"], "_flows") if file else (), more or not file, not_, P["hands"])
    P["folders"], P["apart"] = folders(project)
    return P


def render(project, P, path, folder, hand=None):
    """The whole text of the generated file."""
    build, fam = P["build"], P["family"]
    parts = [r for r in P["parts"] if r["state"] == "absent"]
    ships = build.ships()
    contracts = [x for r in ships for x in [r["name"], *(" " + f for f in r.get("changes", []))]]
    out = project.out.strip("/")
    last = max([r["n"] for r in parts], default=7)
    L = SHEET.head(path, folder, hand, TOP)
    L += ["/**", f" * @title  AbsentTest - The Parts This App Does Not Have, {fam}1 to {fam}{last}",
          " * @notice Each test from " + f"{fam}11 on says that the app has no part of one kind: a price feed, a loan, a vote. It is red on the day",
          " *         somebody adds one. The tests before them keep the lists closed that those tests read, and prove that their search",
          " *         finds what is there."]
    said = []
    said.append("What the app calls is watched while the tests of `_flows` run, and only there." if P["flows"] else
                "No test of the project runs the app in a way this file can follow, so what the app calls is not watched here.")
    if P["hands"]:
        said.append("These contracts hand a call they do not know to another contract, so their own code does not say all they answer: " + ", ".join(P["hands"]) + f". {fam}5 asks one that runs.")
    said.append("A contract that only a deploy script creates, from a file outside the folders of the contracts, is not read.")
    L += [" *"] + [" * @dev    " + x if i == 0 else " *         " + x for i, x in enumerate(generated.fold(said))]
    L += [" */", generated.rights(project, P["folders"], generated.given(project, P["index"], P["flows"])), "/// forge-config: default.isolate = false", "contract AbsentTest is Absent {"]

    def test(n, name, says, body):
        L.extend([f"    /// @notice {fam}{n}: {says}", f"    function test_{fam}{n}_{name}() public {{", f"        {body}", "    }", ""])
    test(1, "everyContractOfTheAppIsOnTheList", "the app is made of the contracts of `_contracts`, and of no other.", f'_onlyTheseContracts("{fam}1");')
    test(2, "everyFunctionThatChangesStateIsOnTheList", "every function of the app that changes state is on the list of `_contracts`, and the list names no other.", f'_onlyTheseFunctions("{fam}2");')
    test(3, "everyOutsideFileIsOnTheList", "the app is compiled with the outside files of `_outside`, and with no other.", f'_onlyTheseOutsideFiles("{fam}3");')
    test(4, "theAppCallsOnlyWhatIsOnTheList", "while the project's own tests run, the app calls nothing on another contract but what `_asks` names.", f'_asksOnlyThese("{fam}4");')
    test(5, "noContractThatRunsAnswersForAnAbsentPart", "no contract of the app that the project's own tests deploy answers a function of an absent part.", f'_nobodyAnswers("{fam}5");')
    test(6, "theSearchFindsEachPlantedFunction", "the search finds each function of each absent part in planted code, in every form the compiler writes, and nowhere it is not.", f'_findsWhatIsPlanted("{fam}6");')
    test(7, "theSearchFindsWhatTheAppHolds", "the search finds in the app's code the functions the app answers and the ones it calls.", f'_findsWhatIsThere("{fam}7");')
    for r in parts:
        p = r["part"]
        body = [f'        _absent("{fam}{r["n"]}", "{r["title"]}", {_said(r)});'] + ([f'        _takesNoCoin("{fam}{r["n"]}");'] if p.get("coin") else [])
        says = "no contract of the app answers a function of this part, and none holds one of its numbers" + (" or uses one of its instructions" if p["opcodes"] else "")
        if not p["functions"]:
            says = "no contract of the app uses one of its instructions"
        L.extend([f"    /// @notice {fam}{r['n']}: the app has no part of this kind: {r['title']}. {says[0].upper() + says[1:]}.", f"    function test_{fam}{r['n']}_theAppHas{_camel(r['key'])}() public {{", *body, "    }", ""])
    L += ["    // ── the lists, read from the build ──", ""]

    def lists(name, lines, note):
        L.extend(generated.listing(name, lines, note))
    L += ["    /// @dev The folder of the build.", "    function _out() internal pure override returns (string memory) {", f'        return "{out}";', "    }", ""]
    lists("_folders", P["folders"], "The folders of the contracts." if P["folders"] else "The contracts stand at the top of the project.")
    lists("_apart", P["apart"], "What stands there and is not the app.")
    lists("_contracts", contracts, "Each contract of the app, and below it the functions that change state.")
    lists("_outside", build.outside, "The outside files the app is compiled with.")
    lists("_asks", P["asks"], "What the app may call on another contract: the functions whose number stands in its code.")
    lists("_flows", P["flows"], "Tests of the project that run the app.")
    lists("_handsOn", P["hands"], "The contracts whose `fallback` hands a call it does not know to another contract.")
    asked = [r for r in parts if r["part"]["functions"]]
    L += ["    /// @dev The functions of every absent part.", "    function _parts() internal pure override returns (string[] memory all) {", f"        all = new string[]({len(asked)});",
          *[f"        all[{i}] = _{r['key']}();" for i, r in enumerate(asked)], "    }", ""]
    L += ["    // ── what says each part (data/parts.json of the skill) ──", ""]
    for r in parts:
        L += [f"    function _{r['key']}() private pure returns (string memory) {{", *generated.solid([f for f, _ in r["part"]["functions"]]), "    }", ""]
    return SHEET.seal(L + SHEET.foot(hand, HAND))


def _said(r):
    """What says a part, as the generated test hands it to `_absent`: its functions, its other numbers and its instructions."""
    def text(rows):
        return "".join(f'\n            "{a} {b}\\n"' for a, b in rows) or ' ""'
    return f"_{r['key']}()," + text(r["part"]["words"]) + "," + text(r["part"]["opcodes"])


def held(project, index, feats=None):
    """{feature: [test ids]}: the parts a generated test of this project holds today, each with the tests that hold it together. The first id is the
    test of the part; the next ones keep closed the lists of contracts and functions that test reads, so that a part added under a name nobody
    knows is seen too. An empty answer is given for a reason: `state` says it."""
    return state(project, index, feats)[0]


def state(project, index, feats=None):
    """(what `held` answers, the reason for which it answers nothing or "")."""
    file = SHEET.read(project)
    if file is None:
        return {}, "no test of this project says which parts it does not have: `absent.py . --write` writes it"
    if not file["own"]:
        return {}, f"{file['path']} was changed by hand outside the lines that are a person's, so what it holds is not known"
    if not index.get("ok"):
        return {}, "the project does not compile"
    folder = SHEET.home(project)[1]
    if not SHEET.same_kit(project, folder):
        return {}, f"a kit file in {folder} is not the one this version of the skill has: `absent.py . --write` renews it"
    P = plan(project, index, feats, file)
    if P["why"]:
        return {}, P["why"][0]
    text = features.strip(file["text"])
    listed = generated.listed(file["text"], "_contracts")
    if listed != [x for r in P["build"].ships() for x in [r["name"], *(" " + f for f in r.get("changes", []))]]:
        return {}, f"the lists of {file['path']} are not the ones of the build any more: `absent.py . --write` writes them again"
    seen, fns = index.get("seen") or {}, index.get("functions", {})
    tests = {t["id"]: t for t in index.get("tests", []) if t["file"] == file["path"] and t.get("id")}
    out, late = {}, ""
    for r in P["parts"]:
        m = re.search(r"\bfunction\s+(test_([A-Z]+)" + str(r["n"]) + r"_\w+)\s*\(\s*\)\s+public\s*\{\s*_absent\(", text) if r["state"] == "absent" else None
        if not m or generated.listed(file["text"], "_" + r["key"]) != [f for f, _ in r["part"]["functions"]] or _said(r) + ")" not in file["text"]:
            continue
        need = [m.group(2) + str(n) for n in (r["n"], 1, 2)] + ([m.group(2) + "5"] if P["hands"] else [])
        if any(i not in tests or tests[i]["fn"] in (seen.get("failing") or []) for i in need):
            continue
        # a contract that hands calls on is asked while it runs: only a run shows that one was found
        if P["hands"] and tests[need[-1]]["fn"] not in passed(project, seen, tests[need[-1]], fns):
            late = f"{generated.many(P['hands'])} hands on what it does not know, and no kept run shows that {need[-1]} found one that runs and passed: `run_tests.py .` keeps one"
            continue
        out[r["key"]] = need
    return out, "" if out else late or f"{file['path']} holds no part that the code of today does not have"


def passed(project, seen, test, fns):
    """The tests the kept runs saw pass, of those that are not out of date."""
    name = fns[str(test["fn"])]["name"]
    if test["fn"] not in (seen.get("ran") or []):
        return ()
    for key, c in (runs.load(project).get("contracts") or {}).items():
        if key.rsplit(":", 1)[0] == test["file"] and any(sig.split("(")[0] == name and t.get("is") == "pass" for sig, t in c["tests"].items()):
            return (test["fn"],)
    return ()


