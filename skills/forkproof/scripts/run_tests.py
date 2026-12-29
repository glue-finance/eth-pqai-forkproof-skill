#!/usr/bin/env python3
"""Runs the project's own tests with forge, and keeps what they really did: which function each test called, which error came
back, which events were logged. The test plan then says of a line "Seen in a run", and names the test.

  python3 run_tests.py [project]               run the test contracts that have no up-to-date result
  python3 run_tests.py [project] --plan        run no test: say which test contracts would run, why, and in how many parts
  python3 run_tests.py [project] --all         run every test contract again
  python3 run_tests.py [project] --only A,B    run these test contracts, if they have no up-to-date result
  python3 run_tests.py [project] --check       run no test; say why results are out of date, and exit 1 when one is or is missing

  --threads N    threads of forge (default 2)        --part N    tests in one call of forge (default 100)

THIS RUNS THE PROJECT'S CODE. Its tests run as `forge test` runs them, under the default profile, except that no test can
call another program (`ffi` is off) or write a file: one that gives itself leave to write, in a comment forge reads, is not run
and is named. Do not run it on a project you downloaded and did not read.

It writes .forkproof/seen.json and, when the tests showed calls no source line shows, .forkproof/seen-edges.json: commit
both, the published copy of the app shows them. forge writes its build folders as always. No file of the contracts or of
the tests changes. It refuses while another forge works in the same folder, and says which process that is.

A second run with nothing changed runs no test. A result is up to date while the code of the test contract, of every file it
imports and of every contract it loads by name is the same, and the files it reads, `foundry.toml` and `remappings.txt` are.
A comment changes no result, unless a test can see it (app/server/rests.py says when). A test that loads something by a name
the script cannot read from the source rests on everything a test can load: --plan names the line. Results kept by an
earlier version of this script stay good while the files are as they were, and a run writes them down again without running their tests.
What a run cannot see is written at the top of app/server/seen.py: of a fuzz test the traces hold one case, of an invariant
campaign one sequence of calls.

Foundry only. Ctrl-C stops the run and keeps the test contracts that were done. Exit 0 when every test contract has a
result, 1 when one has none or a test failed, 2 when the run could not start or broke off.
"""
import argparse
import sys
import time

from _common import open_project
import indexer
import runner
import seen


def s_(n):
    return "s" * (n != 1)


def head(kept, todo, parts, a, asked):
    """The first line: what is up to date in the whole folder, and what would run."""
    n, ok, tests = kept["all"], kept["current"], sum(p["tests"] for p in parts)
    runs = f"({tests} test{s_(tests)}, in {len(parts)} part{s_(len(parts))})"
    if asked:
        return f"{n} test contract{s_(n)}, {ok} with an up-to-date result. Of what --only names, {len(todo)} to run {runs}"
    return f"{n} test contract{s_(n)}: {ok} with an up-to-date result, {len(todo)} to run {runs}" + (". --all runs those with an up-to-date result again" if a.all and ok else "")


def why(kept, most=12):
    """Why the results to be made are out of date: one line for each reason, the one of the most test contracts first."""
    groups = {}
    for k, said in sorted(kept["why"].items()):
        if said:
            groups.setdefault(said, []).append(k.rsplit(":", 1)[1])
    rows = sorted(groups.items(), key=lambda g: (-len(g[1]), g[0]))
    return [f"  {len(names):5}  {said}: {', '.join(names[:3])}" + (f" and {len(names) - 3} more" if len(names) > 3 else "") for said, names in rows[:most]] \
        + ([f"         and {len(rows) - most} other reason{s_(len(rows) - most)}"] if len(rows) > most else [])


def cut(parts):
    """What each call of forge would run."""
    names = lambda p: [k.rsplit(":", 1)[1] for k in p["contracts"]]
    return [f"  {p['tests']:5} test{s_(p['tests'])}  {', '.join(names(p)[:6])}" + (f" and {len(names(p)) - 6} more" if len(names(p)) > 6 else "") for p in parts]


def older(kept):
    n = kept["older"]
    return [f"{n} of the up-to-date results {'was' if n == 1 else 'were'} kept by an earlier version. Run this once without --plan and --check: "
            f"it writes {'it' if n == 1 else 'them'} down as this version counts, and runs no test for {'it' if n == 1 else 'them'}."] if n else []


def apart(kept):
    """The test contracts that are not run, because they let themselves write files."""
    groups = {}
    for k, p in kept["apart"].items():
        groups.setdefault(p, []).append(k.rsplit(":", 1)[1])
    return [f"not run here, and not counted: {', '.join(sorted(names)[:6])}" + (f" and {len(names) - 6} more" if len(names) > 6 else "")
            + f". A line of {p} (`forge-config: ... fs_permissions`) lets {'it' if len(names) == 1 else 'them'} write files, or could not be read. With `access = \"read\"` there, they run" for p, names in sorted(groups.items())]


def unsure(kept, most=8):
    """The lines that make a test rest on everything, because the name of what they load could not be read."""
    lines = {}
    for file, at in kept["unsure"].items():
        for x in at:
            lines.setdefault(x, set()).add(file)
    if not lines:
        return []
    n, rows = len(kept["unsure"]), sorted(lines.items(), key=lambda r: (-len(r[1]), r[0]))
    return [f"{n} test file{s_(n)} load{'s' * (n == 1)} something by a name that could not be read from the source, so {'its results rest' if n == 1 else 'their results rest'} on everything a test can load:"] \
        + [f"         {x}" + (f" (in {len(files)} test files)" if len(files) > 1 else "") for x, files in rows[:most]] + ([f"         and {len(rows) - most} more"] if len(rows) > most else [])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--part", type=int, default=runner.PART)
    a = ap.parse_args()
    project = open_project(a.project)
    index = indexer.build(project)
    if not index.get("ok"):
        print("the contracts do not compile, so no test can run:\n" + "\n".join(str(e) for e in index.get("errors", [])[:10]))
        sys.exit(2)
    run = runner.Run(project, echo=lambda line: print(line, flush=True))
    how = {"every": a.all, "only": [x.strip() for x in a.only.split(",") if x.strip()], "size": max(1, a.part)}
    try:
        kept, todo, parts = run.plan(index, **how)
        print(head(kept, todo, parts, a, how["only"]))
        for line in apart(kept):
            print(line)
        if a.plan or a.check:
            for line in why(kept) + (cut(parts) + unsure(kept) if a.plan else []) + older(kept):
                print(line)
            sys.exit(1 if a.check and todo else 0)
        if not todo:
            n = run.renew(index)
            if n:
                print(f"{n} result{s_(n)} of an earlier version, still up to date, written down as this version counts, in {seen.FILE}. No test ran.")
            return
        run.start(index, threads=max(1, a.threads), **how)
        try:
            while run.running():
                time.sleep(0.2)
        except KeyboardInterrupt:
            print("stopping: what is done is kept")
            run.stop()
            run.thread.join()
    except runner.Refused as e:
        print(e)
        sys.exit(2)
    end = run.snapshot()
    for f in end.get("failed", []):
        print(f"no result for {', '.join(f['contracts'][:4])}" + (f" and {len(f['contracts']) - 4} more" if len(f["contracts"]) > 4 else "") + f": {f['said'].splitlines()[-1][:300]}")
    if end["state"] == "failed":
        print(end["error"])
        sys.exit(2)
    c = end["count"]
    print(f"{c['pass']} tests passed, {c['fail']} failed, {c['skip']} skipped, in {end['took']:.0f} s. Kept in {seen.FILE}"
          + (f"; {end['edges']} call{'s' * (end['edges'] != 1)} no source line shows in {seen.EDGES}" if end.get("edges") else "") + ".")
    if c["fail"]:
        print("A test that failed shows nothing. Run `forge test` to read why it failed: here no test can call another program or write a file.")
    sys.exit(1 if end["state"] == "stopped" or end.get("failed") or c["fail"] else 0)


if __name__ == "__main__":
    main()
