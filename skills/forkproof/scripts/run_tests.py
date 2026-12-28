#!/usr/bin/env python3
"""Runs the project's own tests with forge, and keeps what they really did: which function each test called, which error came
back, which events were logged. The test plan then says of a line "Seen in a run", and names the test.

  python3 run_tests.py [project]               run the test contracts that have no up-to-date result
  python3 run_tests.py [project] --plan        run no test: say which test contracts would run, and in how many parts
  python3 run_tests.py [project] --all         run every test contract again
  python3 run_tests.py [project] --only A,B    run these test contracts, if they have no up-to-date result
  python3 run_tests.py [project] --check       run no test; exit 1 when a test contract has no up-to-date result

  --threads N    threads of forge (default 2)        --part N    tests in one call of forge (default 100)

THIS RUNS THE PROJECT'S CODE. Its tests run as `forge test` runs them, under the default profile, except that no test can
call another program (`ffi` is off) or write a file. Do not run it on a project you downloaded and did not read.

It writes .forkproof/seen.json and, when the tests showed calls no source line shows, .forkproof/seen-edges.json: commit
both, the published copy of the app shows them. forge writes its build folders as always. No file of the contracts or of
the tests changes. It refuses while another forge works in the same folder, and says which process that is.

A second run with nothing changed runs no test. A result is up to date while the test contract, every file it imports,
`foundry.toml` and `remappings.txt` have the same bytes. What it cannot see is written at the top of app/server/seen.py: of
a fuzz test the traces hold one case, of an invariant campaign one sequence of calls.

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
        _kept, todo, parts = run.plan(index, **how)
        n, tests = len(seen.suites(index)), sum(p["tests"] for p in parts)
        print(f"{n} test contract{'s' * (n != 1)}: {n - len(todo)} with an up-to-date result, {len(todo)} to run ({tests} tests, in {len(parts)} part{'s' * (len(parts) != 1)})")
        if a.plan or a.check:
            for p in parts if a.plan else []:
                names = [k.rsplit(":", 1)[1] for k in p["contracts"]]
                print(f"  {p['tests']:5} tests  {', '.join(names[:6])}" + (f" and {len(names) - 6} more" if len(names) > 6 else ""))
            sys.exit(1 if a.check and todo else 0)
        if not todo:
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
