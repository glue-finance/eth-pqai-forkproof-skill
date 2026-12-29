"""The test plan of an app, generated from its own entry points, and the ladder of the framework's steps.

For every entry point that changes state the plan lists the tests it owes, each derived from something the code does:
one for the call that lands, one for every refusal it can raise, one for every event, the hostile counterparts of
every contract it calls, the boundary of every clock it reads, a fuzz test where it takes amounts, a row of the gas
ledger. Beside each line stands what the test tree already shows:

  held   a test calls the entry point itself and expects this error or this event from that call (the call written after an
         `expectRevert` or an expected `emit`, the call written before a comparison or an assertion), or a test of the
         kind the line asks for calls the entry point. For the call that lands, a test counts only when it may land in it: one
         that expects a refusal of every call it makes shows the refusal and nothing else
  read   tests reach the entry point; whether one of them covers this line cannot be seen without reading them. A test
         that names the error somewhere else than next to its call of the entry point is "read", and the line says so
  owed   no test reaches the entry point, or none names the error or the event

The tests a project wrote in JavaScript, TypeScript or Python are read as text (scripted.py), so they hold no line: where such a
test calls the entry point, or expects the error or the event from that call, a line no other test was found for is "read"
instead of "owed", and it names the test to open. They never weaken what a Solidity test holds.

That much is read from the source of the tests. Where a run of the tests is kept (seen.py), a line is held when a test that
passed made the call and got that error or that event, and the line says so and names the test: `by` is "run". A run only
adds: a line it does not show stays what the source says, `by` "source". What only a reader can judge (what a hostile
token did to the books, whether a clock was met at its boundary, who a guard lets in) stays with the source, whatever ran.

"Held" is what a reader of code can see, or what a run showed. It is never a proof that the assertion is the right one.

A plan line is a question the builder answers with a test. It is never a generated test: a test body nobody thought
about asserts nothing.
"""
import fnmatch
import os
import re

import gas
import places
import proofs
import scripted

HOSTILE = re.compile(r"hostile|evil|malicious|reentr|feeontransfer|rebas|attacker|refus|blocklist|noreturn|falsereturn|weird", re.I)
REFERENCE = re.compile(r"reference|model|oracle|differential|ghost|mirror", re.I)

FRAMEWORK = "references/testing/framework.md"
STEPS = [
    (0, "The build that ships", "The tests run the same compiler settings the deployment uses."),
    (1, "The world", "One base contract deploys the app as it will be deployed, with named actors."),
    (2, "The first guarantee tests", "One test per promise of every entry point, from the entry-point map."),
    (3, "Ids, names, notices and the tests list", "Every test can be cited: by an id and one sentence, or by the name the project gave it. The list is generated."),
    (4, "The hostile counterparts", "Tokens and callers that misbehave are aimed at every entry point that moves value."),
    (5, "Fuzz tests, each with its control", "Amounts are fuzzed, and a control shows the test can fail."),
    (6, "Independent oracles and differential tests", "Results are checked against arithmetic the contract did not write."),
    (7, "Invariant campaigns", "What must hold after every call, with a coverage walk that shows the campaign got there."),
    (8, "The gas ledger and the size gate", "Every user flow measured by the engine under Glamsterdam's rules; every runtime under the limit."),
    (9, "The fork layer", "Each coming change of Ethereum that touches the app has a test or a written answer."),
    (10, "Tests against a live chain", "The app meets the real tokens and protocols it will call."),
    (11, "Mutation testing", "Changing the code makes a test fail: the tests assert what they claim."),
    (12, "Findings: two tests each", "Each finding has a proof that it exists and a guarantee that it is gone."),
    (13, "The regression gate and the depth runs", "One command says whether everything still holds."),
    (14, "Optional: proofs", "What must hold for every number and every caller is proved, and each proof says what it rests on."),
]


def run(index, project, depend=None, roadmap=None, docs=None, proved=None):
    fns, decls = index["functions"], index["decls"]
    tests = {t["fn"]: t for t in index.get("tests", [])}
    tag_of = {e["fn"]: e for e in (depend or {}).get("entries", [])}
    gas_rows, gas_within = gas.measured(project, index), gas.inside(project, index)       # the Gas page's own rule: one count for both pages
    entry_ids = {int(x) for x in index.get("entryPoints", [])}
    # how many entry points each test reaches, counted once: on a large project a test stands under many of them
    width = {fn: len(entry_ids.intersection(t.get("reaches", []))) or 1 for fn, t in tests.items()}
    named_anywhere = set()
    for t in tests.values():
        named_anywhere.update(t.get("names", []))
    ran = index.get("seen") or {}
    ran_tests = set(ran.get("ran", []))
    others = scripted.about(index)                              # the tests in JavaScript, TypeScript and Python
    none = {"calling": [], "looking": [], "reaching": [], "sure": [], "maybe": []}

    def name_of(did):
        d = decls.get(str(did)) or {}
        return d.get("name", "?")

    entries = []
    for fid in index.get("entryPoints", []):
        f = fns.get(str(fid))
        if not f or f["where"] != "src" or not f.get("mutating"):
            continue
        every = [tests[t] for t in f.get("tests", []) if t in tests]
        only_ran = set(f.get("testsSeen", ()))                  # the tests a run showed here, which the source does not
        mine = [t for t in every if t["fn"] not in only_ran]
        saw = (ran.get("fns") or {}).get(str(fid)) or {}
        named = set()
        for t in mine:
            named.update(t.get("names", []))
        kinds = {t["kind"] for t in mine}
        # the tests whose own code calls this entry point, what they expect from that call, and what they name anywhere
        calling = [t for t in mine if int(fid) in t.get("calls", ())]
        expected, beside = set(), set()
        for t in calling:
            expected.update(t.get("expects", {}).get(str(fid), ()))
            beside.update(t.get("names", []))
        own_kinds = {t["kind"] for t in calling}
        other = others.get(str(fid), none)
        looks = other["calling"] + other["looking"]

        def shown(did):
            """(state, what to add to the line) for an error or an event of this entry point."""
            if did in expected:
                return "held", ""
            if did in beside:
                return "read", f": a test that calls it names `{name_of(did)}`, but not next to that call: it may expect it from another call"
            if did in named:
                return "read", f": a test that reaches it through another call names `{name_of(did)}`. No test calls this entry point and expects it"
            return "owed", ""

        def written(did):
            """(the tests in another language that speak for an error or an event of this entry point, what the line says of them)."""
            name = name_of(did)
            asks = [t for t in looks if name in t["expects"].get(str(fid), ())]
            if asks:
                return asks, f": {scripted.some(asks, 'expects it from this call', 'do')}. {OPEN}"
            loose = [t for t in other["calling"] if name in t["loose"]]
            if loose:
                return loose, f": {scripted.some(loose, 'calls it and names `' + name + '`', 'do')}, and it could not be seen which call it expects it from. {OPEN}"
            return [], ""

        reach_ids = [str(fid)] + [str(x) for x in (f.get("reach") or {}).get("ids", [])]
        tags = (tag_of.get(int(fid)) or {}).get("tags", {})
        some = "read" if every or other["reaching"] else "owed"
        items = []

        def add(kind, text, state, why="", more="", run=None, shows=True, by=((), "")):
            """One line. `state` and `more` are what the source of the tests says of it. `by` are the tests in another language that
            speak for it, and their sentence: they lift an owed line to "read", and never touch a held one. `run` is what the kept runs show:
            under "asked" the tests that hold it, under "helper" the ones in which a contract of the tests got it, under
            "loose" the ones in which it happened and that do not ask for it.
            `shows`: a run could show this line, so a held line it did not show says so."""
            tests_, says = by
            if tests_ and state != "held":
                state, more = "read", says
            elif state == "read" and not every:
                tests_, more = other["reaching"], more or f": {scripted.some(other['reaching'], 'reaches it', 'do')}"
            item = {"kind": kind, "text": text + more, "state": state, "why": why, "by": "source"}
            if tests_ and state == "read":
                item.update(scripts=[t["i"] for t in tests_[:5]], scriptsAll=len(tests_))
            asked, helper, loose = ((run or {}).get(k) for k in ("asked", "helper", "loose"))
            if asked:
                item.update(text=text, state="held", by="run", test=asked["tests"][0], more=asked["n"] - 1, was=state)
            elif helper or loose:
                item["note"] = "helper" if helper else "loose"
                item["test"] = (helper or loose)["tests"][0]
            elif shows and run is not None and state == "held" and calling and all(t["fn"] in ran_tests for t in calling if t["kind"] != "symbolic"):
                item["note"] = "unseen"
            items.append(item)

        def landed(*kinds_):
            """The tests seen making this call themselves and landing it, by the kind of the test."""
            rows = [v for k, v in (saw.get("lands") or {}).items() if not kinds_ or k in kinds_]
            return {"asked": {"n": sum(r["n"] for r in rows), "tests": [t for r in rows for t in r["tests"]]}} if rows else {}

        # nothing this entry point runs can change anything: it books nothing, and a token, another protocol or a payee has
        # nothing to break
        quiet = _only_reads(fns, f, reach_ids)
        if quiet:
            add("reads", "it changes nothing: every function it can run is a read. One test shows that a call through it answers, and leaves every stored value as it was",
                "held" if own_kinds else some, "every path from it only reads", run=landed())
        else:
            text = "the call lands: every number it books and every balance it moves is the one promised"
            run_ = landed("unit", "fuzz", "coverage walk")
            by = _landing(fid, other)
            if {t["kind"] for t in calling if int(fid) not in t.get("refused", ())} & {"unit", "fuzz"}:
                add("lands", text, "held", "always owed", run=run_)
            elif own_kinds & {"unit", "fuzz"}:
                add("lands", text, "read", "always owed", more=". Every test that calls it expects a refusal: none was found in which the call lands", run=run_, by=by if by[0] and other["calling"] else ((), ""))
            elif kinds & {"unit", "fuzz"} or any(t["kind"] in ("unit", "fuzz") for t in every):
                add("lands", text, "read", "always owed", more=": tests reach it only through another call, and none calls it itself", run=run_, by=by if by[0] and other["calling"] else ((), ""))
            else:
                add("lands", text, "owed", "always owed", more="" if by[0] else by[1], run=run_, by=by)
        # every refusal it can raise, own sites first
        seen_err = set()
        for x in reach_ids:
            fx = fns.get(x)
            if not fx or fx["where"] != "src":
                continue
            for rv in fx["reverts"]:
                if rv["to"] in seen_err:
                    continue
                seen_err.add(rv["to"])
                where = "" if x == str(fid) else f" (raised in `{fx['short']}`)"
                state, more = shown(rv["to"])
                text = f"refuses with `{name_of(rv['to'])}`{where}"
                if state == "owed" and fx["contract"] != f["contract"] and rv["to"] in named_anywhere:
                    # an error of a library, tested on the library itself: the open question is whether this entry
                    # point can reach it at all
                    state = "read"
                    more = ": a test names it, but not through this entry point. Reach it from here, or write why it cannot be reached"
                sel = (decls.get(str(rv["to"])) or {}).get("sel")
                add("refuses", text, state, f"{fx['file']}:{rv['line']}", more, (saw.get("errs") or {}).get(sel[:8], {}) if sel else None, by=written(rv["to"]))
        g = f.get("guard") or {}
        if not g.get("open", True):
            who = ", ".join([b["to"] for b in g.get("by", [])] + g.get("modifiers", []))
            add("guard", f"a caller that is not `{who}` is refused, and `{who}` is not", some, "the entry point is guarded")
        for who in g.get("own", []):
            add("guard", f"a caller that is not `{who}` is refused: nobody touches the entry of somebody else", some, "the entry belongs to somebody")
        seen_ev = set()
        for x in reach_ids:
            fx = fns.get(x)
            for ev in (fx or {}).get("emits", []):
                if ev["to"] not in seen_ev:
                    seen_ev.add(ev["to"])
                    state, more = shown(ev["to"])
                    sel = (decls.get(str(ev["to"])) or {}).get("sel")
                    add("emits", f"emits `{name_of(ev['to'])}` with the values that were booked", state, "", more, (saw.get("logs") or {}).get(sel[:16], {}) if sel else None, by=written(ev["to"]))
        facts = set((f.get("reach") or {}).get("facts", [])) | {ft["k"] for ft in f["facts"]}
        if quiet:
            tags = {k: v for k, v in tags.items() if k not in ("token", "protocol")}
            facts -= {"valuecall", "stipend", "try"}
        if "token" in tags:
            for text in ("a token that keeps a part of every transfer: the books follow what arrived",
                         "a token that answers false, or nothing, to a transfer",
                         "a token that calls back into the app from inside its transfer",
                         "a token that refuses the transfer: only this caller's call fails"):
                add("hostile", text, some, "it moves a token")
        if "oracle" in tags:
            for text in ("the feed's answer is old: the call is refused, never priced on the old answer",
                         "the feed answers zero or a negative number", "the feed reverts"):
                add("hostile", text, some, "it reads a price feed")
        if "ammprice" in tags:
            add("hostile", "the pool's price is moved inside the same transaction, the app is called, the price is moved back", some, "it reads a price from a pool")
        if "protocol" in tags:
            for text in ("the other contract reverts", "the other contract calls back into the app",
                         "the other contract returns less than it said"):
                add("hostile", text, some, "it calls another protocol")
        if "signature" in tags:
            for text in ("a signature used a second time", "a signature past its deadline",
                         "somebody else submits the signature first: the call still lands or fails cleanly",
                         "a signer that is a contract"):
                add("hostile", text, some, "it checks a signature or calls permit")
        if facts & {"valuecall", "stipend"}:
            add("hostile", "a payee whose wallet refuses the native coin", some, "it sends the native coin")
        if "try" in facts:
            # two calls tolerated under one name cannot be told apart in a run, and one with no name is not seen in it
            tried = [(x, q["line"], q.get("fn")) for x in reach_ids for q in (fns.get(x) or {}).get("facts", []) if q["k"] == "try"]
            tried = {n for _, _, n in tried} if len({n for _, _, n in tried}) == len(tried) and all(n and n != "new" for _, _, n in tried) else set()
            both = {k: _every(fns, saw.get(k) or {}, tried) for k in ("soft", "went")}
            add("tolerated", "the tolerated call fails: the entry point lands, and what it then does is the promised outcome", some, "it goes on after a failed call", run=both["soft"])
            add("tolerated", "the tolerated call succeeds: the same entry point, the other branch", some, "", run=both["went"])
        if facts & {"tstore", "tload"}:
            add("frames", "a second top-level call in the same transaction, after the first returned, lands", some, "it keeps a lock or a mark in transient storage",
                run={"asked": saw["again"]} if saw.get("again") else {})
        if facts & {"timestamp"}:
            add("clock", "the second before a time boundary, the boundary itself and the second after", some, "it reads the block's time")
        if facts & {"muldiv", "divmul"} or any("Math" in fns.get(str(c["to"]), {}).get("contract", "") for x in reach_ids for c in fns.get(x, {}).get("calls", [])):
            add("rounding", "every division rounds against the caller, compared with arithmetic the contract did not write", "held" if "fuzz" in kinds else some, "it multiplies and divides",
                run=_as_run([t["fn"] for t in every if t["kind"] == "fuzz" and t["fn"] in only_ran]), shows=False)
        numbers = [i for i, p in enumerate(f.get("params", [])) if re.match(r"u?int", p[0])]
        uses = {i: _use(fns, fid, i, set()) for i in numbers}
        if numbers and not all(u == {"key"} for u in uses.values()):
            # a number that is only a key (an id) is no amount: the line is owed when one number is added, compared by size,
            # sent, stored, or used in a way this reader cannot place
            fuzzed = [t for t in other["calling"] if t["fuzz"]]
            which = [f["params"][i][1] or f"the {i + 1}. argument" for i in numbers if uses[i] != {"key"}]
            add("fuzz", f"a fuzz test over {_listed(which)}, with a control that shows the test can fail",
                "held" if "fuzz" in own_kinds else "read" if "fuzz" in kinds else "owed", "it takes a number that is not only an id", run=landed("fuzz"), shows=False,
                by=(fuzzed, f": {scripted.some(fuzzed, 'gives it numbers a tool makes up', 'do')}. {OPEN}" if fuzzed else ""))
        if str(fid) not in gas_within:                      # what runs only inside another call is measured in that call
            row = gas_rows.get(str(fid))
            add("gas", "a row of the gas ledger: the heaviest shape a user can reach", "held" if row else "owed",
                f"the ledger's row \"{max(row, key=lambda r: r['paid'])['what']}\"" if row else "")

        fam = _family(calling, mine or every, width, f["name"])
        held = sum(1 for i in items if i["state"] == "held")
        owed = sum(1 for i in items if i["state"] == "owed")
        entries.append({"fn": int(fid), "short": f["short"], "family": fam, "tests": len(every) + len(other["reaching"]), "scripted": len(other["reaching"]), "items": items,
                        "held": held, "owed": owed, "read": len(items) - held - owed})

    # invariants the state suggests
    writers = {}
    for fid, f in fns.items():
        if f["where"] == "src" and f["contractKind"] != "interface" and f["kind"] != "constructor":
            for w in f["writes"]:
                writers.setdefault(w["field"], set()).add(f["short"])         # the place by its own name: a state variable, or `Struct.member`
    inv_tests = [t for t in index.get("tests", []) if t["kind"] == "invariant"]
    walks = [t for t in index.get("tests", []) if t["kind"] == "coverage walk"]
    invariants = [
        {"text": "What the contract holds of each asset is at least what its books say it owes.", "why": "the solvency statement of every contract that holds value"},
        {"text": "The sum of every holder's balance equals the stored total.", "why": "every total kept beside the balances it sums"},
        {"text": "No sequence of calls gives a caller more than it put in plus what the rules pay it.", "why": "the no-free-value statement, checked with a ghost ledger the handler keeps"},
        {"text": "Every user can always leave: an exit never depends on another user, a role, a feed or a paused switch.", "why": "liveness of the way out"},
    ]
    for var, who in sorted(writers.items(), key=lambda kv: -len(kv[1])):
        if len(who) >= 2:
            invariants.append({"text": f"`{var}` moves only by what {', '.join('`' + w + '`' for w in sorted(who)[:6])} book, and by exactly that.",
                               "why": f"{len(who)} functions write it"})
    invariants = invariants[:12]

    ladder = _ladder(index, project, entries, roadmap, docs, inv_tests, walks, proved or proofs.run(index, project))
    runs = profiles(project, index.get("tests", []))
    tot_h = sum(e["held"] for e in entries)
    tot_o = sum(e["owed"] for e in entries)
    tot_r = sum(e["read"] for e in entries)
    lines = [i for e in entries for i in e["items"]]
    by_run = [i for i in lines if i["by"] == "run"]
    kept = dict({k: v for k, v in ran.items() if k not in ("fns", "ran")}, held=len(by_run), was={k: sum(1 for i in by_run if i["was"] == k) for k in ("read", "owed")},
                **{k: sum(1 for i in lines if i.get("note") == k) for k in ("loose", "helper", "unseen")})
    return {"entries": entries, "invariants": invariants, "invariantTests": len(inv_tests), "coverageWalks": len(walks),
            "ladder": ladder, "profiles": runs, "run": kept, "summary": {"entries": len(entries), "untested": sum(1 for e in entries if not e["tests"]),
                                          "held": tot_h, "owed": tot_o, "read": tot_r, "items": tot_h + tot_o + tot_r,
                                          "tests": scripted.total(index), "told": scripted.sentence(index),
                                          "next": next((s["n"] for s in ladder if s["state"] in ("todo", "partly")), None)}}


OPEN = "It is read as text: open it to see whether it covers this line"


def _landing(fid, other):
    """(the tests in another language in which this call can land, the sentence of the line). With no such test the sentence says what
    was seen instead: a call every test expects to be refused, or one that can be this one."""
    lands = [t for t in other["calling"] if t["calls"][str(fid)][1] == "lands"]
    if not lands and other["looking"]:
        return other["looking"], f": {scripted.some(other['looking'], 'looks at the call its set-up makes', 'do')}. {OPEN}"
    if lands:
        bare = all(t["calls"][str(fid)][0] == "name" for t in lands)
        return lands, f": {scripted.some(lands, 'calls it', 'do')}{', which is known by the name of the function alone' if bare else ''}. {OPEN}"
    data = [t for t in other["calling"] if t["calls"][str(fid)][1] == "data"]
    if data:
        return data, f": {scripted.some(data, 'writes the call as data, or tries it without changing anything', 'do')}. {OPEN}"
    through = [t for t in other["reaching"] if str(fid) not in t["calls"]]
    if through:
        return through, f": {scripted.some(through, 'reaches it through another call', 'do')}, and none calls it itself. {OPEN}"
    if other["calling"]:
        return [], f": {scripted.some(other['calling'], 'calls it and expects a refusal', 'do')}. No test was found in which the call lands"
    if other["maybe"]:
        t, said, line = other["maybe"][0]
        what = f"`{said}`" if said else "a function whose name is made while the test runs"
        return [], f": a test in {t['lang']} calls {what} on a contract this reader could not decide, {scripted.place({**t, 'line': line})}, and it can be this one"
    return [], ""


def _as_run(tests):
    return {"asked": {"n": len(tests), "tests": tests[:3]}} if tests else {}


def _every(fns, seen_, names):
    """The tests that show every tolerated call of an entry point, each by its name, in one branch: failing, or landing. One
    that no test showed leaves the line as it was: the others say nothing about it."""
    by = {}
    for sel, row in seen_.items():
        for n in {f["name"] for f in fns.values() if f.get("selector") == sel}:
            by[n] = row
    if not names or not names <= set(by):
        return {}
    rows = [by[n] for n in sorted(names)]
    return {"asked": {"n": max(r["n"] for r in rows), "tests": rows[0]["tests"]}}


def _globs(body, key):
    """The list or the one text a key of a profile holds, or None when the profile does not write the key."""
    m = re.search(r"(?ms)^\s*%s\s*=\s*(\[.*?\]|\"[^\"]*\"|'[^']*')" % re.escape(key), body)
    return None if not m else re.findall(r"[\"']([^\"']*)[\"']", m.group(1))


def _matches(path, globs):
    path = path.replace(os.sep, "/").lstrip("./")
    for g in globs:
        g = g.lstrip("./").replace("**/", "*").replace("**", "*")
        if g and (fnmatch.fnmatch(path, g) or fnmatch.fnmatch(path, "*/" + g) or fnmatch.fnmatch(path, g.rstrip("/") + "/*")):
            return True
    return False


def profiles(project, tests):
    """Which profile of the build configuration runs which tests. A profile can leave files out of the build (`skip`) or
    out of a run (`no_match_path`, `match_path`): a count of the tests that compile is not the count a plain run of
    the default profile shows. Every profile reads a key it does not write from the default one. Returns the count the
    default profile runs, and for each group of tests it leaves out the profiles that run them; {} when the project
    has no such configuration or the default profile leaves nothing out."""
    toml = re.sub(r"(?m)#.*$", "", _read(os.path.join(project.root, "foundry.toml")))
    parts = re.split(r"(?m)^\s*\[\s*profile\.([A-Za-z0-9_-]+)\s*\]\s*$", toml)
    found = {}
    for name, body in zip(parts[1::2], parts[2::2]):
        body = re.split(r"(?m)^\s*\[", body)[0]                       # the next table of the file is not this profile's
        found[name] = {k: _globs(body, k) for k in ("skip", "no_match_path", "match_path")}
    if "default" not in found or not tests:
        return {}
    base = found["default"]

    def left_out(name, path):
        """The key and the pattern of the profile that leave a file out, or None."""
        prof = {k: (found[name][k] if found[name][k] is not None else base[k]) for k in base}
        for k in ("skip", "no_match_path"):
            for g in prof[k] or []:
                if _matches(path, [g]):
                    return k, g
        if prof["match_path"] and not _matches(path, prof["match_path"]):
            return "match_path", prof["match_path"][0]
        return None

    groups, runs = {}, 0
    for t in tests:
        why = left_out("default", t["file"])
        if why is None:
            runs += 1
        else:
            g = groups.setdefault(why, {"key": why[0], "pattern": why[1], "tests": 0, "under": set()})
            g["tests"] += 1
            g["under"].update(n for n in found if n != "default" and left_out(n, t["file"]) is None)
    if not groups:
        return {}
    return {"default": runs, "all": len(tests),
            "leftOut": [dict(g, under=sorted(g["under"])) for g in sorted(groups.values(), key=lambda g: -g["tests"])]}


def _family(calling, mine, width, name=""):
    """The id family of the tests aimed at an entry point, or "" when the tests do not show one. The tests whose own code
    calls the entry point speak first, then the tests that reach it through another call. A suite named after the entry
    point weighs most; then a test that reaches few entry points weighs more than one that walks through many of them.
    A family is the answer only when it carries more than half of that weight: an entry point the tests of many
    subjects pass through has no family of its own, and none is made up for it."""
    low = name.lower()
    for group in (calling, mine):
        count = {}
        for t in group:
            m = re.match(r"([A-Z][A-Za-z0-9]*?)\d+[a-z]?$", t.get("id") or "")
            if m:
                n = width.get(t["fn"], 1)
                named = low and (low in t.get("suite", "").lower() or low in os.path.basename(t.get("file", "")).lower())
                count[m.group(1)] = count.get(m.group(1), 0) + (20.0 if named else 1.0) / (n * n)
        if count:
            best = max(sorted(count), key=count.get)
            return best if count[best] * 2 > sum(count.values()) else ""
    return ""


def _listed(names):
    names = [f"`{n}`" if not n.startswith("the ") else n for n in names]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _use(fns, fid, i, seen):
    """How a function uses its parameter number `i`, followed into the functions it hands it to: "key" (an index of a mapping
    or an array), "size" (added, multiplied, compared by size, sent as value, stored as it is) or "unknown" (handed to
    code this reader did not read). A number that is only ever a key is an id."""
    f = fns.get(str(fid))
    if not f or (str(fid), i) in seen:
        return set()
    seen.add((str(fid), i))
    if "sized" not in f:
        return {"unknown"}
    out = ({"size"} if i in f["sized"] else set()) | ({"key"} if i in f.get("keyed", ()) else set())
    for c in f["calls"]:
        for theirs, ours in c.get("pass", []):
            if ours == i:
                out |= _use(fns, c["to"], theirs, seen)
    return out


WRITES = {"sstore", "tstore", "call", "callcode", "create", "create2", "selfdestruct", "log0", "log1", "log2", "log3", "log4"}


def _only_reads(fns, f, reach_ids):
    """True when nothing an entry point runs can change anything: no write of storage or of transient storage, no log, no
    coin sent, no contract created, and every call is a read (a `view` function, a `staticcall`, or a `delegatecall`
    into code fixed when the contract is built, every function of which this entry point routes to is a read). False
    whenever one of these cannot be told."""
    reach = f.get("reach") or {}
    if reach.get("writes") or (reach.get("across") or {}).get("writes") or reach.get("events") or f.get("mutability") == "payable":
        return False
    for x in reach_ids:
        fx = fns.get(x)
        if not fx:
            return False
        if "sized" not in fx:                   # a dependency's code: declared, not walked. The compiler holds a `view` or a `pure`
            if fx.get("mutability") in ("view", "pure"):    # function to changing nothing; of any other, nothing is known
                continue
            return False
        if fx["writes"] or fx["emits"] or WRITES.intersection(fx.get("asm", ())):
            return False
        routes = [fns.get(str(c["to"])) for c in fx["calls"] if c.get("route")]
        for q in fx["facts"]:
            k, op = q["k"], q.get("op", "")
            if k in ("tstore", "valuecall", "stipend", "create", "selfdestruct", "safeerc") or k == "extcall" and not q.get("view"):
                return False
            if k == "lowcall" and "staticcall" not in op:
                if "delegatecall" not in op or q.get("target") != "fixed" or not routes:
                    return False
        if any(t is None or t.get("mutability") not in ("view", "pure") for t in routes):
            return False
    return True


def _read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def gate(project, languages=("Solidity",)):
    """(state, evidence) of step 13: which file of the project runs the tests, and which one compares the documents with
    the code. A workflow that does neither, such as one that publishes a page, is no gate. `languages` are the ones the project
    has tests in: a file that runs the tests of one of them only is said to, and the others are named."""
    does, languages = places.ran(project), list(languages) or ["Solidity"]
    shown = lambda n: "package.json" if n.startswith("package.json (") else n
    first = lambda *want: next((shown(n) for n, d in does.items() if d >= set(want)), None)
    whole, tests, docs = first(*languages, "docs"), first(*languages), first("docs")
    if not tests and any(d & set(languages) for d in does.values()):
        lone = {k: first(k) for k in languages}
        return "partly", ["; ".join(f"{n} runs the tests in {scripted.spoken(k for k in lone if lone[k] == n)}" for n in dict.fromkeys(filter(None, lone.values())))
                          + (f", and no script or workflow was found that runs the ones in {scripted.spoken(k for k in lone if not lone[k])}" if not all(lone.values()) else ", and no one command runs them all")]
    if whole:
        return "done", [f"{whole} runs the tests and compares the documents with the code"]
    if tests:
        return "partly", [f"{tests} runs the tests", f"{docs} compares the documents with the code, and no one command runs both" if docs
                          else f"no script or workflow runs check_docs.py: `init.py` writes {places.GATE}, which runs the whole gate"]
    idle = [n for n in does if not n.startswith("package.json (")]
    return "todo", ["no script or workflow runs the tests" + (f" ({', '.join(idle[:4])} {'is' if len(idle) == 1 else 'are'} there and run{'s' if len(idle) == 1 else ''} none)" if idle else "")
                    + f": `init.py` writes {places.GATE}, one command for the whole gate"]


def _ladder(index, project, entries, roadmap, docs, inv_tests, walks, proved):
    root = project.root
    tests = index.get("tests", [])
    test_contracts = [c for c in index["contracts"].values() if c["where"] == "test"]
    more, how_many = index.get("scripted") or scripted.EMPTY, scripted.counts(index)
    told = scripted.spoken(more["counts"])                      # `TypeScript`, or "" when every test is in Solidity

    def exists(*parts):
        return os.path.exists(os.path.join(root, *parts))

    def state(done, partly=False):
        return "done" if done else "partly" if partly else "todo"

    out = []

    def step(n, st, evidence):
        title, what = next((t, w) for k, t, w in STEPS if k == n)
        out.append({"n": n, "title": title, "what": what, "state": st, "evidence": evidence, "ref": FRAMEWORK})

    toml = _read(os.path.join(root, "foundry.toml"))
    pinned = bool(project.solc_version)
    opt = bool(re.search(r"optimizer\s*=", toml)) or project.kind != "foundry"
    step(0, state(pinned and opt, pinned or opt),
         [f"compiler pinned: {project.solc_version}" if pinned else "no compiler version is pinned in the build configuration",
          "the optimizer setting is written" if opt else "the optimizer setting is not written: the default is used"])
    base = [c["name"] for c in test_contracts if c["abstract"] or "/base/" in c["file"] or c["name"].endswith(("Base", "World", "Setup", "Fixture"))]
    sets = [x for x in more["sets"] if x["name"]] or more["sets"]
    step(1, state(bool(base) and bool(tests) or bool(sets), bool(tests) or bool(told)),
         ([f"base contracts: {', '.join(base[:4])}" if base else "no base contract in the test tree"] if tests or base or not told else [])
         + ([f"{len(tests)} {'test compiles' if len(tests) == 1 else 'tests compile'}" if tests else "no test compiles yet"] if tests or not told else [])
         + ([f"{_n(sum(more['counts'].values()), 'test')} in {told} {'is' if sum(more['counts'].values()) == 1 else 'are'} there"
             + (f", and a set-up deploys or loads {', '.join('`' + k + '`' for k in sets[0]['loads'][:3])}: {sets[0]['file']}:{sets[0]['line']}" + (f", and {len(sets) - 1} more set-ups" if len(sets) > 1 else "") if sets
                else ", and no set-up that several tests share was found")] if told else []))
    n_e = len(entries)
    reached = sum(1 for e in entries if e["tests"])
    seen_by = {e["fn"]: e["tests"] - e["scripted"] for e in entries}
    lone = [e for e in entries if e["scripted"] and not seen_by[e["fn"]]]
    about = scripted.about(index) if lone else {}
    bare = [e["short"] for e in lone if not about[str(e["fn"])]["sure"]]
    step(2, state(n_e > 0 and reached == n_e and not bare, reached > 0), [f"{reached} of {n_e} entry points that change state are reached by a test"
         + (f", {'all' if len(lone) == reached else len(lone)} of them only by tests in {scripted.spoken(t['lang'] for e in lone for t in about[str(e['fn'])]['reaching'])}, which are read as text" if lone else "")]
         + ([f"for {', '.join('`' + b + '`' for b in bare[:4])}{f' and {len(bare) - 4} more' if len(bare) > 4 else ''} this is not certain: a test names the function on a contract that could not be read, or only writes the call down as data"] if bare else []))
    with_id = sum(1 for t in tests if t["id"])
    with_notice = sum(1 for t in tests if t["notice"])
    has = lambda key: exists(*project.doc(key).split("/"))
    listed, list_at = has("testsList"), project.doc("testsList")
    own = project.own_names and bool(tests)            # the tests keep the names the project gave them, and owe no id
    step(3, state(bool(tests or told) and (own or with_id == len(tests) and with_notice == len(tests)) and listed, with_id > 0 or bool(told) or own),
         ([f"the {'tests in Solidity' if told else 'tests'} keep the names this project gave them" if own else f"{with_id} of {len(tests)} tests{' in Solidity' if told else ''} carry an id",
           f"{with_notice} of {len(tests)} carry a one-sentence notice"] if tests or not told else [])
         + ([f"the tests in {told} are named by their titles and owe no id"] if told else []) + [f"{list_at} exists" if listed else f"{list_at} is not generated yet"])
    # A hostile contract or a reference counts when a test file of the project USES it. The installed kit holds both
    # from the first day, and a file that only declares one shows nothing about the app.
    words = {}                                      # each test file as the set of its words, read once
    for path in project.sources(project.test or "test"):
        home = path.replace(os.sep, "/")
        if "/kit/" not in "/" + home:
            words[home] = set(re.findall(r"[\w$]+", _read(path if os.path.isabs(path) else os.path.join(root, path))))

    loaded = {k.split(":")[-1] for k in more["deploys"]}       # what a test in another language deploys, it uses

    def used(c):
        name, home = c.get("short") or c["name"], c["file"].replace(os.sep, "/")
        return any(name in w for f, w in words.items() if f != home) or name in loaded

    hostile_all = [c for c in test_contracts if c["kind"] != "file" and HOSTILE.search(c["name"])]
    hostile = [c.get("short") or c["name"] for c in hostile_all if used(c)]
    step(4, state(len(hostile) >= 3, bool(hostile)),
         [f"hostile contracts the tests use: {', '.join(hostile[:6])}" if hostile else
          (f"{len(hostile_all)} hostile contracts stand in the test tree and no test uses one yet" if hostile_all else "no hostile token or caller in the test tree")])
    fuzz = [t for t in tests if t["kind"] == "fuzz"]
    drawn = [t for t in more["tests"] if t["fuzz"] and not t["skip"]]
    step(5, state(len(fuzz) + len(drawn) >= 3, bool(fuzz or drawn)), [f"{len(fuzz)} fuzz tests{' in Solidity' if told else ''}"]
         + ([f"{len(drawn)} in {scripted.spoken(t['lang'] for t in drawn)} whose numbers a tool makes up"] if drawn else []))
    ref_all = [c for c in test_contracts if c["kind"] != "file" and REFERENCE.search(c["name"])]
    ref = [c.get("short") or c["name"] for c in ref_all if used(c)]
    step(6, state(bool(ref)),
         [f"reference arithmetic the tests use: {', '.join(ref[:4])}" if ref else
          ("a reference stands in the test tree and no test compares a result with it yet" if ref_all else "no reference or model contract in the test tree")])
    step(7, state(bool(inv_tests) and bool(walks), bool(inv_tests)),
         [f"{len(inv_tests)} invariant{'s' * (len(inv_tests) != 1)}", f"{len(walks)} coverage walk{'s' * (len(walks) != 1)}" if walks else "no coverage walk: an invariant can hold only because nothing happened"])
    gas_at = places.of(project)["kinds"].get("gas")            # wherever the project keeps them: its own folder, or files beside the others
    gas_doc = has("gasCosts")
    under = gas.measured_under(project)
    right = bool(under) and under not in gas.OLDER | {"older"}
    step(8, state(bool(gas_at) and gas_doc and right, bool(gas_at) or gas_doc),
         [f"the gas tests are in {places.few(gas_at)}" if gas_at else "no gas suite", f"{project.doc('gasCosts')} " + ("exists" if gas_doc else "is not generated yet")]
         + (["measured under Glamsterdam's rules" if right else "measured under the rules before Glamsterdam: run gas_table.py again"] if under else []))
    rs = (roadmap or {}).get("summary", {})
    ties = (roadmap or {}).get("ties", {})
    owed = rs.get("scheduledOwed", 0)
    reg = (roadmap or {}).get("registry", "")            # the project's own registry: a row that names its tests is answered by them
    answered = sum((rs.get("states") or {}).get(k, 0) for k in ("tied", "answered"))
    has_answers = ties.get("exists", False) or bool(reg and answered)
    step(9, state(has_answers and owed == 0, has_answers),
         [f"{answered} rows of the project's own registry, {reg}, name their tests" if reg and answered and not ties.get("exists") else
          f"{ties.get('count', 0)} rows answered in {ties.get('file', 'test/roadmap/ties.json')}" if ties.get("exists") else "no ties file: no change of the roadmap is answered",
          f"{owed} scheduled changes that touch the code have no answer yet"])
    forked = [t for t in tests if t["name"].startswith("testFork")] or places.of(project)["kinds"].get("live")
    step(10, "done" if forked else "optional", ["tests against a live chain exist" if forked else f"{more['forks']} speaks of a copy of a live chain: read whether the tests run against it" if more.get("forks") else "none; owed when the app calls a token or a protocol that is already deployed"])
    step(11, "done" if has("mutation") else "optional", [f"{project.doc('mutation')} exists" if has("mutation") else "no mutation run is recorded"])
    # what git ignores here: the project's file, and the list a checkout keeps for itself
    gi = _read(os.path.join(root, ".gitignore")) + "\n" + _read(os.path.join(root, ".git", "info", "exclude"))
    fd = (docs or {}).get("findings", {})
    fpath = project.doc("findings")
    has_f = exists(*fpath.split("/"))
    f_template = any(e["path"] == fpath and e.get("placeholders") for e in (docs or {}).get("expected", []))
    step(12, state(has_f and not f_template and "audit-poc" in gi, has_f),
         [(f"{fpath} says that nobody has audited the code yet" if f_template else f"{fpath} exists") if has_f else "no findings ledger",
          "audit-poc/ is ignored by git" if "audit-poc" in gi else "audit-poc/ is not ignored by git",
          f"{len(fd.get('open', []))} findings open"])
    step(13, *gate(project, how_many or ("Solidity",)))
    step(14, *proofs.step(proved))
    return out


def _n(n, one):
    return f"{n} {one}{'' if n == 1 else 's'}"


def markdown(plan, index):
    """The plan as a Markdown document, for `test/PLAN.md` or for the agent to read."""
    fns = index["functions"]
    L = ["# Test plan", "",
         "Generated from the entry points of the code. Each line is a test the app owes, with what the test tree shows",
         "today: `held` (a test calls the entry point itself and expects this error or this event from that call), `read`",
         "(tests reach the entry point, or one names the error away from its call: whether one covers the line is not decided) and",
         "`owed` (nothing covers it). `held, seen in a run` names the test that made the call and got that error or that event",
         "when the tests were last run by scripts/run_tests.py. A test of a refusal also shows that nothing changed and that the same call can be",
         "made again once the cause is gone. Generate the plan again after every change of the contracts.", ""]
    s = plan["summary"]
    if (index.get("scripted") or {}).get("tests"):
        L += [f"The project has {s['told']}. The tests that are not in Solidity are read as text: they turn an owed line into one to read, with",
              "the place of the test, and never into a held one.", ""]
    L += [f"- Entry points that change state: {s['entries']} (no test was found to reach {s['untested']})",
          f"- Lines: {s['items']} ({s['held']} held, {s['read']} to read, {s['owed']} owed)", ""]
    L += ["## The ladder", "", "| Step | State | What the project shows |", "| --- | --- | --- |"]
    for st in plan["ladder"]:
        L.append(f"| {st['n']}. {st['title']} | {st['state']} | {'; '.join(st['evidence'])} |")
    L += ["", "## Entry points", ""]
    for e in plan["entries"]:
        f = fns[str(e["fn"])]
        ids = f"ids `{e['family']}n`, " if e["family"] else ""
        L += [f"### `{e['short']}` ({ids}{f['file']}:{f['line']})", ""]
        for it in e["items"]:
            box = "x" if it["state"] == "held" else " "
            seen_ = f", seen in a run (`{fns[str(it['test'])]['name']}`)" if it["by"] == "run" and str(it.get("test")) in fns else ""
            L.append(f"- [{box}] {it['state']}{seen_}: {it['text']}")
        L.append("")
    L += ["## Invariants the state suggests", ""]
    for i in plan["invariants"]:
        L.append(f"- {i['text']} ({i['why']})")
    return "\n".join(L) + "\n"
