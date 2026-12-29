#!/usr/bin/env python3
"""The project's proofs: what is there, what was run, what ties a model to the contract. Any tool, in whatever folder the
project keeps it. No file of a proof is ever moved, copied or changed.

  python3 proofs.py [project]                         what is proved, about what, and what is not. Nothing runs
  python3 proofs.py [project] --check                 exit 1 when a pin is out of date, a hole has no document that names it, or a
                                                      recorded run is older than the files it rests on
  python3 proofs.py [project] --run [LAYER]           run one layer, or every layer whose tool is on this computer, and record
                                                      what came out
      --only NAME,NAME   these checks of Halmos only        --limit SECONDS   the most time for one layer (default 600)
      --show             print the command and run nothing  --yes             run a command that is written in the project's settings
  python3 proofs.py [project] --record LAYER --outcome proved|refuted|undecided --by NAME
                                                      write down what a run said that Forkproof did not see (Certora)
      --statement NAME (more than once)   --command TEXT   --tool TEXT   --link URL   --note TEXT   --at YYYY-MM-DD
  python3 proofs.py [project] --pin WHAT CONTRACT.FUNCTION --by NAME
                                                      somebody compared this function with the model today, and they say the same.
                                                      WHAT is a layer, a file of the model, or `file:statement`
  python3 proofs.py [project] --vectors LAYER FILE TEST [--print COMMAND]
                                                      the test TEST runs the model's own answers, kept in FILE, through the contract;
                                                      COMMAND prints them from the model, and --run compares the two
  python3 proofs.py [project] --forget                take out what is recorded about things that are not there any more

LAYER is a name the list shows: `halmos`, `certora`, `lean:formal`. A result or a pin is kept in .forkproof/proofs.json: commit it.

--run STARTS PROGRAMS THAT READ AND RUN THE PROJECT'S CODE, its Lean files included. Do not run it on a project you downloaded and
did not read. A command written in the project's settings is shown first, and runs only with --yes. Nothing is installed or
downloaded, and a tool that sends the code to a service is never started. The build folders of Halmos and of the SMTChecker
are made outside the project; every other tool writes where it always writes.

A proof covers the statement it proves and nothing else. When it is worth writing one, and how: references/testing/proofs.md.
Exit 0 when all is well, 1 when something is not proved or not in step, 2 when it could not start.
"""
import argparse
import datetime
import os
import re
import sys

from _common import open_project
import indexer
import proofs
import prover

SIGN = {"proved": "proved      ", "stale": "BEFORE      ", "refuted": "REFUTED     ", "undecided": "not decided ", "hole": "HOLE        ", "written": "never run   "}


def show(P):
    """The list, as text."""
    if not P["layers"]:
        print("no proof was found in this project. That is no fault: references/testing/proofs.md says when one is worth writing")
    for L in P["layers"]:
        print(f"\n{L['id']}  ({L['name']}{', ' + L['folder'] + '/' if L['folder'] else ''}): it speaks of {'the contract that ships' if L['speaks'] == 'code' else 'a model somebody wrote'}")
        for st, name, text in L["checks"]:
            print(f"  {'yes ' if st == 'yes' else 'NO  ' if st == 'no' else 'open'}  {name}: {text}")
        for s in L["statements"][:400]:
            note = (s.get("result") or {}).get("note", "")
            print(f"    {SIGN[s['state']]}{s['file']}:{s['line']}  {s['name']}" + (f"  {note}" if note else ""))
            for b in s["bounds"] if s["state"] in ("proved", "stale") else []:
                print(f"                {b}")
        if len(L["statements"]) > 400:
            print(f"    and {len(L['statements']) - 400} more: the page Proofs lists them all")
        for h in L["holes"][:60]:
            print(f"    hole        {h['file']}:{h['line']}  `{h['what']}`" + (f" in {h['in']}" if h["in"] else "") + f": {h['why']}" + (f" (named in {h['named']})" if h["named"] else ""))
        for n in L["notes"]:
            print(f"  note  {n}")
        if L["ties"]["loose"]:
            print(f"  note  a pinned function calls these, and no pin holds them: {', '.join(L['ties']['loose'][:12])}")


def layer_of(P, said):
    found = [L for L in P["layers"] if L["id"] == said] or [L for L in P["layers"] if L["tool"] == said]
    if len(found) != 1:
        there = ", ".join(L["id"] for L in P["layers"]) or "none"
        sys.exit(f"{'no layer' if not found else 'more than one layer'} is called `{said}`. There is: {there}")
    return found[0]


def keep(project, index, P, layer, got, by="", link="", at=""):
    """Record what one run said. A statement the run did not speak of keeps what an earlier run said of it."""
    data, rests = proofs.load(project), proofs.Rests(project, index, proofs.Files(project))
    was = data["runs"].get(layer["id"]) or {"runs": [], "statements": {}}
    there = {s["key"]: s for s in layer["statements"]}
    entry = {"command": got["command"], "tool": got["tool"], "at": at or datetime.date.today().isoformat(), "outcome": got["outcome"]}
    entry.update({k: v for k, v in (("own", got.get("own")), ("by", by), ("link", link)) if v})
    runs, sts = [entry], {}
    for k, s in was["statements"].items():
        if k in there and k not in got["statements"]:
            old = was["runs"][s["run"]]
            if old not in runs:
                runs.append(old)
            sts[k] = dict(s, run=runs.index(old))
    for k, s in got["statements"].items():
        sts[k] = dict(s, rests=rests.of(layer, there[k]), run=0)
    data["runs"][layer["id"]] = {"runs": runs, "statements": {k: sts[k] for k in sorted(sts)}}
    proofs.save(project, data)


def run(project, index, P, a):
    chosen = [layer_of(P, a.run)] if a.run else P["layers"]
    if not chosen:
        print("there is no proof to run")
        return 0
    bad = 0
    for L in chosen:
        text, frm = proofs.command(project, L)
        where = "the project folder" if frm == "settings" or not L["home"] else L["home"] + "/"
        print(f"{L['id']}: {text or 'no command is known'}   (in {where})")
        if a.show:
            continue
        if frm == "settings" and not a.yes:
            print("  This command is written in the project's own settings (.forkproof/config.json). Read what it does, then run this again with --yes.")
            bad = 2
            continue
        rests = proofs.Rests(project, index, proofs.Files(project))
        before = {s["key"]: rests.of(L, s) for s in L["statements"]}
        try:
            got = prover.run(project, index, L, tuple(x for x in a.only.split(",") if x), a.limit)
        except prover.Refused as e:
            print("  " + str(e).replace("\n", "\n  "))
            bad = max(bad, 2 if a.run else 0)
            continue
        after = proofs.Rests(project, index, proofs.Files(project))
        moved = [s for s in L["statements"] if s["key"] in got["statements"] and before[s["key"]] != after.of(L, s)]
        if moved:                                    # a result of files that changed while it ran is nobody's
            print("  not recorded: a file changed while it ran. Run it again")
            bad = 1
            continue
        keep(project, index, P, L, got)
        print("  " + got["outcome"])
        for s in L["statements"]:
            r = got["statements"].get(s["key"])
            if r and (r["is"] != "proved" or len(got["statements"]) <= 40):
                print(f"    {SIGN[r['is']]}{s['name']}  {r['note']}")
        bad = bad if got["ok"] else max(bad, 1)
        bad = max(bad, vectors(project, index, L, a.limit, a.yes))
    return bad


def vectors(project, index, L, limit, yes):
    """After a model ran: does the file of its answers hold what the model prints?"""
    data, bad = proofs.load(project), 0
    for v in data["vectors"]:
        if v["layer"] != L["id"] or not isinstance(v.get("print"), str) or not v["print"].strip():
            continue
        if not yes:
            print(f"  not compared: `{v['print']}` prints the model's answers, and it is written in .forkproof/proofs.json. Read what it does, then run this again with --yes.")
            bad = max(bad, 2)
            continue
        print(f"  {v['print']}")
        try:
            same, said = prover.compare(project, L, v, limit)
        except prover.Refused as e:
            same, said = None, str(e)
        print("  " + said)
        if same is None:
            bad = max(bad, 1)
            continue
        v["compared"] = {"at": datetime.date.today().isoformat(), "same": same, "sha": proofs.sha_of(project, v["file"]), "model": proofs.Rests(project, index, proofs.Files(project)).of(L, None)}
        proofs.save(project, data)
        bad = bad if same else max(bad, 1)
    return bad


def who(a):
    if not (a.by or "").strip():
        sys.exit("say who did it: --by NAME. An AI writes its own name")
    return proofs._short(a.by, 60)


def record(project, index, P, a):
    L = layer_of(P, a.record)
    if a.outcome not in ("proved", "refuted", "undecided"):
        sys.exit("say what the run answered: --outcome proved, refuted or undecided")
    if a.link and not re.match(r"^https://[^\s<>\"'`]{3,300}$", a.link):
        sys.exit("--link takes an address that starts with https://")
    at = a.at or datetime.date.today().isoformat()
    try:
        datetime.date.fromisoformat(at)
    except ValueError:
        sys.exit("--at takes a day as YYYY-MM-DD")
    sts = [s for s in L["statements"] if not a.statement or s["name"] in a.statement or s["key"] in a.statement]
    left = [x for x in a.statement if not any(x in (s["name"], s["key"]) for s in sts)]
    if left or not sts:
        sys.exit(f"the layer `{L['id']}` has no statement called {', '.join(f'`{x}`' for x in left) or 'so'}")
    text, _frm = proofs.command(project, L)
    note = proofs._short(a.note or "", 300)
    got = {"command": proofs._short(a.command or text or "not said", 400), "tool": proofs._short(a.tool or L["name"], 80), "outcome": f"{len(sts)} {a.outcome}.", "statements": {s["key"]: {"is": a.outcome, "note": note} for s in sts}}
    keep(project, index, P, L, got, by=who(a), link=a.link, at=at)
    print(f"recorded for {len(sts)} statement{'s' * (len(sts) != 1)} of {L['id']}: {a.outcome}, for the files as they are now. The page says that {who(a)} recorded it and that Forkproof did not see the run")
    return 0


def pin(project, index, P, a):
    what, to = a.pin
    at = proofs.key_of(what, P["layers"])
    if not at:
        sys.exit(f"`{what}` is no layer, no file of a model and no statement of one. The list: proofs.py")
    if at[0]["speaks"] == "code":
        sys.exit(f"{at[0]['name']} reads the project's own code, so there is no model to tie to it")
    found = proofs.find_function(index, to)
    if len(found) != 1:
        sys.exit(f"the contracts have no function `{to}`" if not found else f"`{to}` names {len(found)} functions. Give its types: {', '.join(f['key'] for f in found)}")
    data, f = proofs.load(project), found[0]
    same = [x for x in index["functions"].values() if x["short"] == f["short"] and x["where"] == "src"]
    row = {"what": what, "to": f["short"] if len(same) == 1 else f["key"], "digest": proofs.digest(index, project, f), "by": who(a), "at": datetime.date.today().isoformat()}
    data["pins"] = sorted([x for x in data["pins"] if (x["what"], x["to"]) != (row["what"], row["to"])] + [row], key=lambda x: (x["what"], x["to"]))
    proofs.save(project, data)
    print(f"pinned: {row['by']} says that `{what}` and {row['to']} ({f['file']}:{f['line']}) say the same today")
    return 0


def pair(project, index, P, a):
    lid, file, test = a.vectors
    L = layer_of(P, lid)
    if not proofs.sha_of(project, file):
        sys.exit(f"{file} is not a file of the project")
    if test not in {t["name"] for t in index["tests"]} | {t["id"] for t in index["tests"]}:
        sys.exit(f"the tests have no `{test}`")
    data = proofs.load(project)
    row = {"layer": L["id"], "file": os.path.normpath(file).replace(os.sep, "/"), "test": test}
    if a.print:
        row["print"] = proofs._short(a.print, 400)
    data["vectors"] = [x for x in data["vectors"] if (x["layer"], x["file"]) != (row["layer"], row["file"])] + [row]
    proofs.save(project, data)
    print(f"recorded: {test} runs the answers of {L['id']}, kept in {row['file']}, through the contract")
    return 0


def forget(project, P):
    data = proofs.load(project)
    for g in P["gone"]:
        print(f"taken out: the {g['kind']} of `{g['what']}`")
        if g["kind"] == "result":
            data["runs"][g["layer"]]["statements"].pop(g["what"], None)
            if not data["runs"][g["layer"]]["statements"]:
                data["runs"].pop(g["layer"])
        elif g["kind"] == "pin":
            data["pins"] = [p for p in data["pins"] if p["what"] != g["what"]]
        else:
            data["vectors"] = [v for v in data["vectors"] if (v["layer"], v["file"]) != (g["layer"], g["what"])]
    if P["gone"]:
        proofs.save(project, data)
    else:
        print("nothing recorded is about something that is gone")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--run", nargs="?", const="", default=None, metavar="LAYER")
    ap.add_argument("--only", default="")
    ap.add_argument("--limit", type=int, default=prover.LIMIT)
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--record", metavar="LAYER")
    ap.add_argument("--outcome", default="")
    ap.add_argument("--statement", action="append", default=[])
    ap.add_argument("--command", default="")
    ap.add_argument("--tool", default="")
    ap.add_argument("--link", default="")
    ap.add_argument("--note", default="")
    ap.add_argument("--at", default="")
    ap.add_argument("--by", default="")
    ap.add_argument("--pin", nargs=2, metavar=("WHAT", "FUNCTION"))
    ap.add_argument("--vectors", nargs=3, metavar=("LAYER", "FILE", "TEST"))
    ap.add_argument("--print", default="", metavar="COMMAND")
    ap.add_argument("--forget", action="store_true")
    a = ap.parse_args()
    project = open_project(a.project)
    index = indexer.build(project)
    if not index.get("ok"):
        print("the contracts do not compile, so nothing can be said about their proofs:\n" + "\n".join(str(e) for e in index.get("errors", [])[:6]))
        return 2
    P = proofs.run(index, project)
    if a.run is not None:
        return run(project, index, P, a)
    if a.record:
        return record(project, index, P, a)
    if a.pin:
        return pin(project, index, P, a)
    if a.vectors:
        return pair(project, index, P, a)
    if a.forget:
        return forget(project, P)
    out, todo = proofs.gate(project, index, P)
    if a.check:
        print("\n".join(out + todo) or ("every recorded proof is in step" if P["layers"] else "no proof was found, and none is needed for the gate"))
        return 1 if out or todo else 0
    show(P)
    if out or todo:
        print("\nto put right:\n  " + "\n  ".join(out + todo))
    return 0


if __name__ == "__main__":
    sys.exit(main())
