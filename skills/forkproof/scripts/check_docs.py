#!/usr/bin/env python3
"""Are the project's documents in step with its code? One line per thing that is not, and per thing still to write.

  python3 check_docs.py [project]            exit 1 when something is OUT OF DATE; what is still to write or answer
                                             is listed and does not fail
  python3 check_docs.py [project] --strict   also exit 1 for what is still to write or answer (a missing document, a
                                             part of one not answered yet, a check without an answer)

The last line is `every file in step` only when nothing is out of date AND nothing is left to write or answer. With
open work it is `nothing is out of date; N still to write or answer`.

What it compares:

  - audit/TESTS-LIST.md with the test tree (tests_list.py --check), and the tests' ids and notices with the rules;
  - the functions, tests and findings the audit documents name with what exists, and the entry points with the rows of
    section 3 of audit/SECURITY.md (a project that keeps a document under a name of its own, or numbers its findings
    under letters of its own, says so in .forkproof/config.json: `documents`, `ids`);
  - every WHY-n, G-n and F-n that a document or a comment of the code cites with the document that defines it;
  - audit/ATTACK-MAP.md, audit/ARCHITECTURE.md and audit/CLAIMS-MAP.md, each when the project has it: the tests, the
    functions and the outcomes they name, and the comments of the contracts with the claims that have an answer;
  - .forkproof/SWEEP.md and the audit firms' lists in .forkproof/firms/: every answer names a test, a finding or a reason that
    exists, and every row of a list that was started has one;
  - .forkproof/ties.json with the registry of Ethereum's changes and with the tests it names;
  - .forkproof/dependencies.json and runtime-edges.json with the functions they name, and the CROPS answers in
    the first one with the questions a person may answer;
  - each gas table of audit/GAS-COSTS.md with the lines kept for it in audit/gas/;
  - the record of planted bugs, the list with its totals or a page kept by hand: every entry whose file, function or line is gone,
    and every total that still counts it (mutate.py --fix corrects what mutate.py wrote; a number a person wrote is named with
    the one it should be);
  - the project's proofs, when it has some: what is pinned to a function that changed since, what is taken as true and
    named in no document, and what was proved before a change of the files it rests on;
  - the website of the review (forkproof/), when the project has one, with the files it was made from;
  - the answers written in the review app with the code they were written about (an answer whose function changed is
    asked again).

A document that says something the code no longer does is worse than no document: a reader trusts it. Run this after
every change, before you call the change done.
"""
import argparse
import os
import re
import sys

from _common import open_project, read
import answered
import indexer
import checks
import crops
import depend
import docs
import firmlists
import roadmap
import scripted
import tests_list
import claims_map
import gas_table
import website
import gas
import places
import planted
import proofs
import tour
import versions


OUTCOMES = ("holds", "by design", "out of scope", "not testable", "open")
ID_SHAPED = re.compile(r"(?<![\w`/.-])([A-Z][A-Za-z0-9]{0,7}?\d+[a-z]?)(?![\w/-])")
TEST_SHAPED = re.compile(r"^(?:test|testFuzz|testFork|invariant|statefulFuzz|check|prove)_\w+$")


def outcome_of(cell):
    """The outcome a cell opens with, in small letters ("" when it opens with none of the five). What follows the word is the
    project's own: a limit of the claim (`HOLDS FOR THE PRINCIPAL: ...`) and the reason."""
    said = cell.strip("`* ").lower()
    return next((o for o in sorted(OUTCOMES, key=len, reverse=True) if re.match(re.escape(o) + r"(?![a-z])", said)), "")


def tests_named(cell, ids, suites, names=()):
    """(the tests a cell names, the names that are meant as tests and are none). A test is named between backticks or bare
    (`VW7`, VW7); a range names its two ends (`VW3 to VW9`, VW3–VW9); a name between backticks that is no test may be a
    suite, a file or a proof, and is left alone unless it is written like a test."""
    named, gone = [], []
    ticked = re.findall(r"`([^`]+)`", cell)
    bare = ID_SHAPED.findall(re.sub(r"`[^`]*`", " ", cell))
    for t in ticked + bare:
        t = t.strip()
        if t in ids or re.sub(r"[a-z]$", "", t) in ids or t in suites:
            named.append(t)
        elif TEST_SHAPED.match(t) and any(re.match(re.escape(t) + r"[a-z]?_", n) for n in names):
            named.append(t)                      # `check_VW7`: every test whose name opens so, the parts of one promise
        elif TEST_SHAPED.match(t) or ID_SHAPED.fullmatch(t):
            gone.append(t)
    return named, gone


def attack_map(project, tests):
    """What the attack map says that is not so: a test that does not exist, a sixth outcome, an outcome without its proof."""
    rel, out = project.doc("attackMap"), []
    ids = firmlists.known_tests(tests)        # ids, names, the further ids a name carries, an id without its letter
    names = [t["name"] for t in tests]
    suites = {t["suite"] for t in tests if t.get("suite")}
    F = re.escape(project.finding)
    head = []
    for n, line in enumerate((read(os.path.join(project.root, rel)) or "").split("\n"), 1):
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))] if line.startswith("|") else []
        if not cells or re.match(r"^\|\s*:?-{3,}", line):
            head = head if cells else []
            continue
        if not head:
            head = [c.lower() for c in cells]
            continue
        if not {"tests", "outcome"} <= set(head) or len(cells) < len(head):
            continue
        row = dict(zip(head, cells))
        outcome, whole = outcome_of(row["outcome"]), " ".join(cells)
        named, gone = tests_named(row["tests"], ids, suites, names) if ids else ([], [])
        for t in gone:
            out.append(f"MISSING      {rel}:{n}: `{t}` is no test of the test tree")
        if not outcome:
            out.append(f"NOT READ     {rel}:{n}: the outcome is `{row['outcome'][:60]}`. Open it with one of: {', '.join(OUTCOMES)}")
        elif outcome == "holds" and not named and not gone and not re.search(r"`[^`]+`", row["tests"]):
            out.append(f"NO TEST      {rel}:{n}: the attack `holds` and the row names no test. Name one, or say `not testable` and what was read instead")
        elif outcome == "open" and not re.search(r"\b" + F + r"-\d+", whole):
            out.append(f"NO FINDING   {rel}:{n}: the attack is `open` and the row names no finding: write its entry {project.finding}-n in {project.doc('findings')}")
        elif outcome == "by design" and not re.search(r"\bWHY-\d+|section 7|§\s*[78]", whole):
            out.append(f"NO REASON    {rel}:{n}: the attack is `by design` and the row names no entry of {project.doc('why')} and no point of section 7 of {project.doc('security')}")
    return out


def architecture(project, index):
    """(names the architecture document gives that the code does not have, contracts of the code its first section leaves out)."""
    rel = project.doc("architecture")
    text = read(os.path.join(project.root, rel))
    if text is None:
        return [], []
    have = {}
    for f in index["functions"].values():
        have.setdefault(f["contract"], set()).add(f["name"])
    for d in index["decls"].values():
        have.setdefault(d.get("contract"), set()).add(d.get("name"))
    # a contract with a fallback answers names it does not declare: the functions of the code it passes the call to
    passes = {}
    for e in index.get("runtime", []):
        frm = (e.get("fromRef") or "").split(".")
        if e.get("ok") and len(frm) == 2 and frm[1] == "fallback" and str(e["to"]) in index["functions"]:
            passes.setdefault(frm[0], set()).add(index["functions"][str(e["to"])]["name"])
    gone, seen = [], set()
    for n, line in enumerate(text.split("\n"), 1):
        for name in re.findall(r"`([A-Za-z_]\w*\.[A-Za-z_]\w*)(?:\([^`]*\))?`", line):
            c = index["contracts"].get(name.split(".")[0])
            last = name.split(".")[1]
            if c and name not in seen and not any(last in have.get(x, ()) for x in [c["name"]] + list(c.get("linearNames") or []) + list(c.get("bases") or [])):
                if last in passes.get(c["name"], ()):
                    continue
                seen.add(name)
                gone.append(f"MISSING      {rel}:{n}: `{name}` is no function and no variable of the code")
    first = re.search(r"(?ms)^## 1\..*?(?=^## |\Z)", text)
    # a contract is listed by its name or by the file that declares it (`Vault`, `src/Vault.sol`)
    listed = set(re.findall(r"(?m)^\|\s*`([^`]+)`", first.group(0))) if first else set()
    mine = {c["short"]: c for c in index["contracts"].values() if c["where"] == "src" and c["kind"] != "file"}
    files = {c["file"] for c in index["contracts"].values() if c["where"] == "src"}
    by_file = {}
    for c in mine.values():
        by_file.setdefault(c["file"], set()).add(c["short"])
    said = set()
    for x in listed:
        if x in mine:
            said.add(x)
        elif x in by_file:
            said |= by_file[x]
        elif x.rstrip("/") and os.path.isdir(os.path.join(project.root, x)):
            said |= {c["short"] for c in mine.values() if c["file"].startswith(x.rstrip("/") + "/")}
    unknown = sorted(x for x in listed if x not in mine and x not in files and not os.path.exists(os.path.join(project.root, x)))
    gone += [f"MISSING      {rel}, section 1: `{x}` is no contract and no file of the code" for x in unknown] if first else []
    # a tree with many files may keep a contract's row in the README.md of the folder that holds its file, or of a folder
    # above it that indexes its sub-folders (`hooks/Transport` in the README.md of `src/libs/`)
    readme = {}

    def named(folder):
        if folder not in readme:
            readme[folder] = set(re.findall(r"`(?:[\w.-]+/)*([A-Za-z_]\w*)(?:\.sol)?`", read(os.path.join(project.root, folder, "README.md")) or ""))
        return readme[folder]

    for c in mine.values():
        folder = os.path.dirname(c["file"])
        while folder:
            if c["short"] in named(folder) or os.path.basename(c["file"])[:-4] in named(folder):
                said.add(c["short"])
                break
            folder = os.path.dirname(folder)
    todo = [f"TO WRITE     {rel}: the contract `{x}` has no row in section 1, and none in the README.md of its folder, `{os.path.dirname(mine[x]['file'])}/`, "
            "or of a folder above it" for x in sorted(set(mine) - said)]
    return gone, todo if first else []


def open_checks(hits, asks=()):
    """The lines for the places of the audit checks that still wait for a person, counted as `review.py --check` counts
    them (`checks.waiting`): a place that breaks a rule and has a written answer that it is right there waits no more,
    and is not taken off the places to read. Places that wait for one answer together count once."""
    fails, looks = checks.waiting(hits, asks)
    out = []
    if fails:
        out.append(f"TO ANSWER    {len(fails)} place{'s' if len(fails) != 1 else ''} where an audit check says a rule is broken (review.py --check lists them)")
    if looks:
        many = sum(1 for h in looks if h.get("places"))
        out.append(f"TO ANSWER    {len(looks)} place{'s' if len(looks) != 1 else ''} an audit check asks somebody to read"
                   + (f" ({many} of them {'is' if many == 1 else 'are'} one question for several places)" if many else ""))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    project = open_project(a.project)
    out, todo = [], []

    # the tests list and the tests' own rules
    tests, more = tests_list.scan(project), scripted.read(project)
    if tests or more["tests"]:
        for b in tests_list.problems(tests, project.own_names):
            out.append(b)
        have = read(os.path.join(project.root, project.doc("testsList")))
        if have is not None and have != tests_list.render(tests, tests_list.kept_of(have), more):
            out.append(f"OUT OF DATE  {project.doc('testsList')}: run tests_list.py")
    tests = tests + scripted.names({"scripted": more})                            # the names a document can give a test

    index = indexer.build(project)
    if not index.get("ok"):
        print("DOES NOT COMPILE  the contracts do not compile, so the documents cannot be compared with them:")
        for e in index.get("errors", [])[:8]:
            print("    " + str(e).split("\n")[0])
        sys.exit(1)
    if not index.get("testsOk", True):
        out.append("DOES NOT COMPILE  the test tree does not compile: the names a document gives to tests cannot be looked up")

    C = checks.run(index, project)
    D = docs.run(index, project)
    dep = depend.run(index, project)
    R = roadmap.run(index, project, docs=D, hits=C["hits"])

    for o in D["outOfStep"]:
        out.append(f"MISSING      {o}")
    for k in R["ties"]["unknownKeys"]:
        out.append(f"UNKNOWN KEY  {R['ties']['file']}: `{k}` is no row and no mechanism of the registry")
    for m in R["ties"]["missingTests"]:
        out.append(f"MISSING      {R['ties']['file']}: {m}")
    for m in dep["missing"]:
        out.append(f"MISSING      .forkproof/dependencies.json: {m} is not a function of the contracts")
    for m in crops.run(index, project, dep, C, D, R)["refused"]:
        out.append(f"NOT COUNTED  .forkproof/dependencies.json, `crops`: {m}")
    for e in index.get("runtime", []):
        if not e["ok"] and e.get("origin") != "run":
            out.append(f"MISSING      .forkproof/runtime-edges.json: `{e['fromRef']}` to `{e['toRef']}` names a function that does not exist")

    # the documents a project has when it wants them
    out += attack_map(project, tests)
    gone, unwritten = architecture(project, index)
    out += gone
    todo += unwritten
    wrong, unanswered = claims_map.stale(project, tests)
    out += wrong
    if unanswered:
        n = len(unanswered)
        todo.append(f"TO ANSWER    {project.doc('claims')}: {n} sentence{'s' if n != 1 else ''} of the contracts' comments {'have' if n != 1 else 'has'} no test and no reason yet (claims_map.py --check lists them)")

    # the sweep and the audit firms' lists: an answer that does not stand, and what has none
    lists = firmlists.run(index, project, C, dep)
    out += [f"WRONG ANSWER {p}" for p in lists["problems"]]
    stale = firmlists.index_problem(project, lists)
    out += [f"OUT OF DATE  {stale}"] if stale else []
    for x in lists["lists"]:
        n = firmlists.waits(x)                     # without the rows that only the day of the deployment or a person can answer
        if x["started"] and n:
            todo.append(f"TO ANSWER    {x['file']}: {n} of {x['total']} rows have no answer yet (auditors.py --next)")
        elif not x["started"] and x["key"] == "sweep":
            todo.append(f"TO WRITE     {x['file']}: the skill's {x['total']} classes of bugs, answered one by one (auditors.py --start)")

    # the website of the review, when the project has one
    for folder in docs.websites(project):
        out += website.out_of_date(project, os.path.join(project.root, folder), index)

    # each gas table against its kept lines
    out += gas_table.stale(project)

    # the bugs planted to try the tests: what the record says of code that is gone
    old, unsaid = planted.gate(project, index)
    out, todo = out + old, todo + unsaid

    # the proofs, when the project has some: a pin whose function changed, a hole no document names, a run older than its files
    old, unsaid = proofs.gate(project, index)
    out, todo = out + old, todo + unsaid
    # the guided tour and the ready-made gas mixes: a name the code or the ledger no longer has
    out += [f"OUT OF DATE  {x}" for x in tour.missing(index, project)]
    out += [f"OUT OF DATE  {x}" for x in gas.missing(project, index)]

    # answers written about code that changed since
    for h in C["hits"] + C["asks"]:
        ans = h.get("answer")
        # an old answer about a place that waits for nobody now is kept beside the proof, and is not asked again
        if ans and ans.get("stale") and (h.get("places") or not answered.settled(h)):
            out.append(f"ASK AGAIN    {h['rule']} in {h['short'] or h['file']}: the function changed after its answer of {ans.get('at', '?')}")

    # where things are: the kept map, the paths the settings name, two files for one thing
    wrong, unread = places.check(project)
    out += wrong
    todo += unread

    # the version the project was written with, beside the one that runs here
    V = versions.run(project)
    if V["state"] == "behind":
        todo.append(f"TO DO ONCE   the project was written with forkproof {V['project']['version']}, and this is {V['app']}: version.py says what to do once")
    elif V["state"] == "ahead":
        out.append(f"OLDER SKILL  the project was written with forkproof {V['project']['version']}, newer than the {V['app']} that checks it here: update.py --apply")

    # what is still to write
    for e in D["expected"]:
        if not e["exists"]:
            todo.append(f"TO WRITE     {e['path']}: {e['what']}")
        elif e.get("placeholders") and e["path"] != project.doc("sweep"):   # its open rows are counted with the firms' lists above
            todo.append(f"TO WRITE     {e['path']}: {e['placeholders']} part{'s' if e['placeholders'] != 1 else ''} not answered yet")
    for n in D["unlisted"]:
        todo.append(f"TO WRITE     {project.doc('security')}: the entry point `{n}` has no row in section 3")
    todo += open_checks(C["hits"], C["asks"])
    if R["summary"]["scheduledOwed"]:
        todo.append(f"TO ANSWER    {R['summary']['scheduledOwed']} scheduled or live changes of Ethereum touch this code without an answer (roadmap_ties.py lists them)")

    for line in out + todo:
        print(line)
    if out or (a.strict and todo):
        print(f"{len(out)} out of date, {len(todo)} still to write or answer")
        sys.exit(1)
    print("every file in step" if not todo else
          f"nothing is out of date; {len(todo)} still to write or answer (check_docs.py --strict fails on them)")


if __name__ == "__main__":
    main()
