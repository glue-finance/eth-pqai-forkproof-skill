"""Two arguments exchanged, and both ends of every setting: what the build holds of each, and the generated test that tries them.

A function that takes two arguments of one type can be called with the two in the wrong order, and nothing of the language says so. A
number a person writes into a setting has a lowest and a highest value the code accepts, and an error of one there is found by
trying both, and one past each. Every function of either kind is read from the build, so none is forgotten; a call that works cannot
be read from there, and is taken from the project's own tests (assets/project/test/kit/Arguments.sol says how).

What is on the list, and what is not:

    an exchange   each two arguments of the same type, as the ABI writes the types, of a function of the app that changes state. A function that
                  only reads leaves nothing, whatever it is asked. A function of a library is called by its contract and by nobody else
    a number      an argument that follow.py sees stored by a call of a key, of a holder or of a caller it could not tell, as it was given or
                  worked out from it, and not added to what was there. When the argument is a struct, each number in it

The generated file (`render`) pins what was found on the day it was written: which exchanges were refused or left the same, and the
two ends of each number. `scripts/arguments.py` runs it, reads what it prints (`read_run`), and writes it again with that.

Nothing here knows a project by name.
"""
import os
import re

import features
import generated
from absent import passed
from compiled import Build, folders, runs_app

FAMILIES = ("ARG", "ARGS", "ARGUMENT", "INPUT")
SHEET = generated.Sheet("Arguments", "arguments", FAMILIES, ("Compiled.sol", "Arguments.sol"))
EACH = 3                                           # how many tests of the project are looked for, for each function
RUNS = 40                                          # the most tests of the project the generated file runs
SAYS = {1: "equal", 2: "refused", 4: "same", 8: "lands", 16: "gas"}
NUMBER = re.compile(r"u?int\d+$")


def _kind(x):
    """The type of one input of the ABI, a struct written out."""
    t = x.get("type", "")
    return "(" + ",".join(_kind(c) for c in x.get("components") or []) + ")" + t[5:] if t.startswith("tuple") else t


def _grows(kind):
    return kind in ("bytes", "string") or kind.endswith("[]") or (kind.endswith("]") and _grows(kind[:kind.rindex("[")])) or (kind.startswith("(") and any(_grows(k) for k in _inner(kind)))


def _inner(kind):
    """The types of a struct's fields."""
    out, depth, cur = [], 0, ""
    for c in kind[1:-1]:
        if c == "," and not depth:
            out.append(cur)
            cur = ""
            continue
        depth += (c == "(") - (c == ")")
        cur += c
    return out + [cur] if cur else out


def _numbers(x, at, name=""):
    """({the place of each number in one input, `2`, or `2.1` for a field: its name}; whether some stand in a list, whose places cannot be written)."""
    kind, name = _kind(x), name + (x.get("name") or "unnamed")
    if NUMBER.match(kind):
        return {at: name}, False
    if kind.startswith("(") and kind.endswith(")"):
        if _grows(kind):
            return {}, bool(re.search(r"u?int\d", kind))
        got = [_numbers(c, f"{at}.{i + 1}", name + ".") for i, c in enumerate(x["components"])]
        return {p: n for ps, _ in got for p, n in ps.items()}, any(more for _, more in got)
    return {}, bool(re.search(r"u?int\d", kind))


def listed(build, index):
    """[{"contract", "functions": [{"signature", "names", "pairs": [(1, 2)], "ends": {"1": "fee"}, "lists": ["2"], "says": {place: [the limits the code's lines
    say]}, "id"}]}] of every contract of the app, with its functions that change state and take a number or two arguments of one type."""
    fns, written = index.get("functions", {}), {}
    for v in ((index.get("follow") or {}).get("values") or {}).values():
        for w in v["writers"]:
            if w["op"] != "set" or w["raises"] or w["who"] not in ("key", "unknown", "own") or not (w["how"] == "arg" or w["how"] == "worked" and w["who"] != "own"):
                continue
            for a in [w["arg"]] if w["how"] == "arg" else w["args"]:
                written.setdefault(str(w["entry"]), {}).setdefault(a, []).extend(w["bounds"] if w["how"] == "arg" else [])
    byname = {f"{c['file']}:{c.get('short') or k}": c for k, c in index.get("contracts", {}).items()}
    out, libraries = [], []
    for r in build.ships():
        c = byname.get(r["name"]) or {}
        if c.get("kind") == "library" or (not c and _is_library(build, r)):
            libraries.append(r["name"])
            continue
        # the function that answers a call: of the ones with this number in the contract and in those it inherits from, the nearest
        line = [c.get("name"), *(n for n in c.get("linearNames") or [] if n != c.get("name"))]
        mine = {}
        for i, f in fns.items():
            if f.get("selector") and f["contract"] in line and f.get("implemented"):
                best = mine.get(f["selector"])
                if best is None or line.index(f["contract"]) < line.index(fns[best]["contract"]):
                    mine[f["selector"]] = i
        rows = []
        for x in r["abi"]:
            if x.get("type") != "function" or x.get("stateMutability") not in ("nonpayable", "payable"):
                continue
            kinds = [_kind(i) for i in x["inputs"]]
            sig = f"{x['name']}({','.join(kinds)})"
            pairs = [(i + 1, j + 1) for i in range(len(kinds)) for j in range(i + 1, len(kinds)) if kinds[i] == kinds[j]]
            if not pairs and not re.search(r"[,(]u?int", "(" + ",".join(kinds)):
                continue
            fn = mine.get(r["methods"].get(sig))
            row = {"signature": sig, "names": [re.sub(r"[^\w$]", "", i.get("name") or "") or "unnamed" for i in x["inputs"]], "pairs": pairs, "ends": {}, "lists": [], "says": {},
                   "id": fn}
            for a, bounds in sorted(written.get(fn, {}).items()) if fn else ():
                if a >= len(kinds):
                    continue
                places, more = _numbers(x["inputs"][a], str(a + 1))
                row["ends"].update(places)
                row["lists"] += [str(a + 1)] if more else []
                if str(a + 1) in places:
                    row["says"][str(a + 1)] = [b for b in bounds if b[1] is not None and b[0] in ("<=", "<", ">=", ">")]
            rows.append(row)
        if rows:
            out.append({"contract": r["name"], "functions": sorted(rows, key=lambda f: f["signature"])})
    return out, sorted(libraries)


def _is_library(build, r):
    """Whether a contract the index does not have (one of an outside file that the app creates) is a library."""
    text = features.strip(build.project._read(os.path.join(build.project.root, r["source"])) or "")
    return bool(re.search(r"\blibrary\s+" + re.escape(r["short"]) + r"(?![\w$])", text))


def every(contracts):
    """(contract, function) of every function of the list."""
    return [(c["contract"], f) for c in contracts for f in c["functions"]]


def tests_for(build, index, contracts, keep=(), used=(), open_=None, not_=()):
    """The project's tests to run: the ones of `keep`, and for each function of `open_` (all of them when it is None) up to `EACH` more in which a call of
    it lands and that were not used before."""
    rows = runs_app(build, index, not_, {f["id"] for _, f in every(contracts) if f["id"] and index["functions"][f["id"]]["where"] != "src"})
    chosen = [r for r in rows if r["line"] in keep]
    # a function is known by its number in the index, and a test by the ones it calls; the same function stands in every contract that has it
    want = {f["id"]: 0 for _, f in every(contracts) if f["id"] and (f["pairs"] or f["ends"]) and (open_ is None or f["signature"] in open_)}
    pool = [r for r in rows if r["line"] not in keep and r["line"] not in used]
    if not keep or open_:
        while len(chosen) < RUNS:
            pool = [r for r in pool if any(want.get(i, EACH) < EACH for i in r["calls"])]
            if not pool:
                break
            best = max(pool, key=lambda r: (sum(EACH - want[i] for i in r["calls"] if want.get(i, EACH) < EACH), r["saw"], -len(r["calls"]), r["line"]))
            pool.remove(best)
            chosen.append(best)
            for i in best["calls"] & set(want):
                want[i] += 1
    return sorted(r["line"] for r in chosen)


# ── the generated file ───────────────────────────────────────────────────────────────────────────────────────────────
TOP = "// What the function below needs."
HAND = """
    // Why an exchange that lands harms nobody, or why something cannot be tried: the line the test printed, a colon, and the reason.
    // function _explained() internal pure override returns (string memory) {
    //     return
    //         "src/App.sol:App pay(address,address,uint256) 1 2: the caller names both, and pays from what is its own\\n"
    //         "src/App.sol:App setFees(uint256[]) 1: test_FE3_everyFeeAtItsEnds tries each of them\\n";
    // }
"""


def explained(text):
    """The lines a person wrote in `_explained()`: {"path:Name function(types) 1 2": the reason}."""
    m = re.search(r"\n(?!\s*//)[^\n]*function\s+_explained\s*\([^{]*\{(.*?)\n    \}", text, re.S)
    lines = [x[:-2] if x.endswith("\\n") else x for x in re.findall(r"^(?!\s*//).*?\"((?:[^\"\\]|\\.)*)\"", m.group(1), re.M)] if m else []
    return {x.split(": ", 1)[0]: x.split(": ", 1)[1] for x in lines if ": " in x and x.split(": ", 1)[1].strip()}


def plan(project, index, file=None):
    """Everything the generated file is made of. `why`: the reasons for which no file can be written."""
    build = Build(project)
    fam = SHEET.family(project, index)
    P = {"build": build, "index": index, "why": list(build.why), "family": fam, "contracts": [], "libraries": [], "flows": [], "refused": [], "ends": {}}
    if fam is None:
        P["why"].append(f"tests of this project use every one of the ids {', '.join(f + 'n' for f in FAMILIES)}")
    if P["why"]:
        return P
    P["contracts"], P["libraries"] = listed(build, index)
    P["folders"], P["apart"] = folders(project)
    if file:
        there = {f"{c} {f['signature']}" for c, f in every(P["contracts"])}
        P["flows"] = generated.listed(file["text"], "_flows")
        P["refused"] = [x for x in generated.listed(file["text"], "_refused") if x.rsplit(" ", 2)[0] in there]
        P["ends"] = {x.rsplit(" ", 2)[0]: tuple(x.split(" ")[-2:]) for x in generated.listed(file["text"], "_ends")}
    return P


def ends_of(P):
    """["path:Name function(types) 1"] of every number of the list."""
    return [f"{c} {f['signature']} {p}" for c, f in every(P["contracts"]) for p in f["ends"]]


def pairs_of(P):
    return [f"{c} {f['signature']} {i} {j}" for c, f in every(P["contracts"]) for i, j in f["pairs"]]


def render(project, P, path, folder, hand=None):
    """The whole text of the generated file."""
    fam = P["family"]
    L = SHEET.head(path, folder, hand, TOP)
    exchanges, settings = pairs_of(P), ends_of(P) or [f for _, f in every(P["contracts"]) if f["lists"]]
    L += ["/**", f" * @title  ArgumentsTest - Two Arguments Exchanged, and Both Ends of Every Setting, {fam}1" + (f" to {fam}4" if exchanges or settings else ""),
          " * @notice Each two arguments of one type are exchanged in a call that works, and each number a person writes into a",
          " *         setting is written at its two ends and one past them. The calls that work are the ones the project's own",
          " *         tests make (`_flows`). What was not tried is skipped with the reason, and never passes."]
    not_ = [x for x, there in (("two arguments of one type", exchanges), ("a number that is written into a setting", settings)) if not there]
    L += [f" * @dev    Today no function of the app takes {' or '.join(not_)}, so there is no test of that. The first test is red when a",
          " *         function is added that takes a number, or two arguments of one type."] if not_ else []
    L += [" */", generated.rights(project, P["folders"], generated.given(project, P["index"], P["flows"])), "/// forge-config: default.isolate = false", "contract ArgumentsTest is Arguments {"]

    def test(n, name, says, body):
        L.extend([f"    /// @notice {fam}{n}: {says}", f"    function test_{fam}{n}_{name}() public {{", f"        {body}", "    }", ""])
    test(1, "everyFunctionWithSuchArgumentsIsOnTheList", "every function of the app that changes state and takes a number, or two arguments of one type, is on the list of `_contracts`, and no other is.", f'_onlyTheseArguments("{fam}1");')
    if exchanges:
        test(2, "twoArgumentsExchangedAreRefusedOrHarmNobody", "a call that works, made again with two arguments of one type exchanged, is refused, or leaves the same, or `_explained` says why nobody is harmed.", f'_refusedOrHarmless("{fam}2");')
    if settings:
        test(3, "everySettingEndsWhereTheFileSays", "each number a person writes into a setting is accepted at the two ends `_ends` names, and refused one past each.", f'_endsAreTheseOnes("{fam}3");')
    if exchanges or settings:
        test(4, "theTrialsTellWhatLandsFromWhatIsRefused", "the same trials, on a contract whose answers are known, find what is refused, what lands, what leaves the same and where a number ends.", f'_trialsSee("{fam}4");')
    L += ["    // ── the lists, read from the build and from the run that wrote this file ──", ""]
    L += ["    /// @dev The folder of the build.", "    function _out() internal pure override returns (string memory) {", f'        return "{project.out.strip("/")}";', "    }", ""]

    def lists(name, lines, note):
        L.extend(generated.listing(name, lines, note))
    lists("_folders", P["folders"], "The folders of the contracts." if P["folders"] else "The contracts stand at the top of the project.")
    lists("_apart", P["apart"], "What stands there and is not the app.")
    lists("_contracts", [x for c in P["contracts"] for x in [c["contract"], *(f" {f['signature']} {','.join(f['names'])}" for f in c["functions"])]], "Each contract of the app with such a function, and below it the functions and the names of their arguments.")
    lists("_libraries", P["libraries"], "The libraries of the app: their functions are called by its contracts and by nobody else.")
    lists("_ends", [f"{x} {' '.join(P['ends'].get(x, ('?', '?')))}" for x in ends_of(P)], "Each number a person writes into a setting, the lowest that is accepted and the highest. `last`: the end of its type.")
    lists("_notFollowed", [f"{c} {f['signature']} {p}" for c, f in every(P["contracts"]) for p in f["lists"]], "Numbers of settings that stand in a list of the call: they are not tried here.")
    lists("_refused", P["refused"], "The exchanges that were refused, or left the same, when this file was written.")
    lists("_flows", P["flows"], "Tests of the project that make the calls.")
    return SHEET.seal(L + SHEET.foot(hand, HAND))


# ── what a run printed ───────────────────────────────────────────────────────────────────────────────────────────────
def read_run(P, out):
    """What the generated test said when it ran: {"pairs": {"path:Name function(types) 1 2": {what came out}}, "ends": {the same with one place: (state,
    low, high)}, "failed": {test of the project: why it does not run there}, "useful": the tests in which something was tried}."""
    got = {"pairs": {}, "ends": {}, "failed": {}, "useful": set()}
    fns = {f"{c} {f['signature']}": f for c, f in every(P["contracts"])}
    for m in re.finditer(r"^\s*arguments \| (\w+) \| (.*)$", out, re.M):
        part = m.group(2).rstrip().split(" | ")
        if m.group(1) == "flow":
            got["failed"][part[0]] = part[1]
        elif m.group(1) == "pair" and part[0] in fns:
            i, j = fns[part[0]]["pairs"][int(part[1])]
            says = {w for bit, w in SAYS.items() if int(part[2]) & bit}
            got["pairs"].setdefault(f"{part[0]} {i} {j}", {}).setdefault(part[3], set()).update(says)
            got["useful"].add(part[3])
        elif m.group(1) == "end":
            got["ends"][part[0]] = (int(part[1]), part[2], part[3])
    return got


def held(project, index):
    """{"exchange": [test ids], "ends": [test ids]}: which of the two a generated test of this project holds today. Only a kept run says it (`run_tests.py`):
    a test that was skipped, that failed or that is out of date holds nothing. The first id is the test itself; the next ones keep its
    list closed and prove that its trials see. Where the app has no such function at all, the closed list alone says so, and is the one id."""
    file = SHEET.read(project)
    if file is None or not file["own"] or not index.get("ok") or not SHEET.same_kit(project, SHEET.home(project)[1]):
        return {}
    seen, fns = index.get("seen") or {}, index.get("functions", {})
    tests = {t["id"]: t for t in index.get("tests", []) if t["file"] == file["path"] and t.get("id")}
    m = re.search(r"function test_([A-Z]+)1_", file["text"])
    ok = {n for n in range(1, 5) if m and m.group(1) + str(n) in tests and passed(project, seen, tests[m.group(1) + str(n)], fns)}
    there = {n for n in range(1, 5) if m and f"function test_{m.group(1)}{n}_" in file["text"]}
    needs = (("exchange", (2, 1, 4) if 2 in there else (1,)), ("ends", (3, 1, 4) if 3 in there else (1,)))
    return {what: [m.group(1) + str(n) for n in need] for what, need in needs if ok >= set(need)}
