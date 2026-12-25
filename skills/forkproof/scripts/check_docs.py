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
    section 3 of audit/SECURITY.md;
  - every WHY-n, G-n and F-n that a document or a comment of the code cites with the document that defines it;
  - audit/ATTACK-MAP.md, audit/ARCHITECTURE.md and audit/CLAIMS-MAP.md, each when the project has it: the tests, the
    functions and the outcomes they name, and the comments of the contracts with the claims that have an answer;
  - audit/SWEEP.md and the audit firms' lists in audit/external/: every answer names a test, a finding or a reason that
    exists, and every row of a list that was started has one;
  - test/roadmap/ties.json with the registry of Ethereum's changes and with the tests it names;
  - .forkproof/dependencies.json and runtime-edges.json with the functions they name, and the CROPS answers in
    the first one with the questions a person may answer;
  - each gas table of audit/GAS-COSTS.md with the lines kept for it in audit/gas/;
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
import indexer
import checks
import crops
import depend
import docs
import firmlists
import roadmap
import tests_list
import claims_map
import gas_table
import website


OUTCOMES = ("holds", "by design", "out of scope", "not testable", "open")


def attack_map(project, tests):
    """What audit/ATTACK-MAP.md says that is not so: a test that does not exist, a sixth outcome, an outcome without its proof."""
    rel, out = "audit/ATTACK-MAP.md", []
    ids = {t["id"] for t in tests if t["id"]} | {t["name"] for t in tests}
    head = []
    for n, line in enumerate((read(os.path.join(project.root, rel)) or "").split("\n"), 1):
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))] if line.startswith("|") else []
        if not cells or re.match(r"^\|\s*:?-{3,}", line):
            head = head if cells else []
            continue
        if not head:
            head = [c.lower() for c in cells]
            continue
        if not {"attack", "tests", "outcome"} <= set(head) or len(cells) < len(head):
            continue
        row = dict(zip(head, cells))
        named, outcome, whole = re.findall(r"`([^`]+)`", row["tests"]), row["outcome"].strip("`* ").lower(), " ".join(cells)
        for t in named:
            if ids and t not in ids:
                out.append(f"MISSING      {rel}:{n}: `{t}` is no test id of the test tree")
        if outcome not in OUTCOMES:
            out.append(f"NOT READ     {rel}:{n}: the outcome is `{row['outcome']}`. Write one of: {', '.join(OUTCOMES)}")
        elif outcome == "holds" and not named:
            out.append(f"NO TEST      {rel}:{n}: the attack `holds` and the row names no test. Name one, or say `not testable` and what was read instead")
        elif outcome == "open" and not re.search(r"\bF-\d+", whole):
            out.append(f"NO FINDING   {rel}:{n}: the attack is `open` and the row names no finding: write its entry F-n in audit/FINDINGS.md")
        elif outcome == "by design" and not re.search(r"\bWHY-\d+|section 7", whole):
            out.append(f"NO REASON    {rel}:{n}: the attack is `by design` and the row names no entry of audit/WHY.md and no point of section 7 of audit/SECURITY.md")
    return out


def architecture(project, index):
    """(names audit/ARCHITECTURE.md gives that the code does not have, contracts of the code its first section leaves out)."""
    rel = "audit/ARCHITECTURE.md"
    text = read(os.path.join(project.root, rel))
    if text is None:
        return [], []
    have = {}
    for f in index["functions"].values():
        have.setdefault(f["contract"], set()).add(f["name"])
    for d in index["decls"].values():
        have.setdefault(d.get("contract"), set()).add(d.get("name"))
    gone, seen = [], set()
    for n, line in enumerate(text.split("\n"), 1):
        for name in re.findall(r"`([A-Za-z_]\w*\.[A-Za-z_]\w*)(?:\([^`]*\))?`", line):
            c = index["contracts"].get(name.split(".")[0])
            if c and name not in seen and not any(name.split(".")[1] in have.get(x, ()) for x in [c["name"]] + list(c.get("linearNames") or []) + list(c.get("bases") or [])):
                seen.add(name)
                gone.append(f"MISSING      {rel}:{n}: `{name}` is no function and no variable of the code")
    first = re.search(r"(?ms)^## 1\..*?(?=^## |\Z)", text)
    listed = set(re.findall(r"(?m)^\|\s*`([^`]+)`", first.group(0))) if first else set()
    mine = {c["short"] for c in index["contracts"].values() if c["where"] == "src" and c["kind"] != "file"}
    gone += [f"MISSING      {rel}, section 1: `{x}` is no contract of the code" for x in sorted(listed - mine)] if first else []
    return gone, [f"TO WRITE     {rel}: the contract `{x}` has no row in section 1" for x in sorted(mine - listed)] if first else []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    project = open_project(a.project)
    out, todo = [], []

    # the tests list and the tests' own rules
    tests = tests_list.scan(project)
    if tests:
        for b in tests_list.problems(tests):
            out.append(b)
        have = read(os.path.join(project.root, tests_list.OUT))
        if have is not None and have != tests_list.render(tests):
            out.append(f"OUT OF DATE  {tests_list.OUT}: run tests_list.py")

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
        if not e["ok"]:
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
        todo.append(f"TO ANSWER    audit/claims.json: {n} sentence{'s' if n != 1 else ''} of the contracts' comments {'have' if n != 1 else 'has'} no test and no reason yet (claims_map.py --check lists them)")

    # the sweep and the audit firms' lists: an answer that does not stand, and what has none
    lists = firmlists.run(index, project)
    out += [f"WRONG ANSWER {p}" for p in lists["problems"]]
    stale = firmlists.index_problem(project, lists)
    out += [f"OUT OF DATE  {stale}"] if stale else []
    for x in lists["lists"]:
        n = x["count"]["open"]
        if x["started"] and n:
            todo.append(f"TO ANSWER    {x['file']}: {n} of {x['total']} rows have no answer yet (auditors.py --next)")
        elif not x["started"] and x["key"] == "sweep":
            todo.append(f"TO WRITE     {x['file']}: the skill's {x['total']} classes of bugs, answered one by one (auditors.py --start)")

    # the website of the review, when the project has one
    for folder in docs.websites(project):
        out += website.out_of_date(project, os.path.join(project.root, folder), index)

    # each gas table against its kept lines
    out += gas_table.stale(project)

    # answers written about code that changed since
    for h in C["hits"]:
        ans = h.get("answer")
        if ans and ans.get("stale"):
            out.append(f"ASK AGAIN    {h['rule']} in {h['short'] or h['file']}: the function changed after its answer of {ans.get('at', '?')}")

    # what is still to write
    for e in D["expected"]:
        if not e["exists"]:
            todo.append(f"TO WRITE     {e['path']}: {e['what']}")
        elif e.get("placeholders") and e["path"] != firmlists.SWEEP:   # its open rows are counted with the firms' lists above
            todo.append(f"TO WRITE     {e['path']}: {e['placeholders']} part{'s' if e['placeholders'] != 1 else ''} not answered yet")
    for n in D["unlisted"]:
        todo.append(f"TO WRITE     audit/SECURITY.md: the entry point `{n}` has no row in section 3")
    if C["summary"]["fail"]:
        todo.append(f"TO ANSWER    {C['summary']['fail']} place{'s' if C['summary']['fail'] != 1 else ''} where an audit check says a rule is broken (review.py --check lists them)")
    if C["summary"]["open"] - C["summary"]["fail"] > 0:
        n = C["summary"]["open"] - C["summary"]["fail"]
        todo.append(f"TO ANSWER    {n} place{'s' if n != 1 else ''} an audit check asks somebody to read")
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
