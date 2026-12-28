#!/usr/bin/env python3
"""The test plan of a project, generated from its entry points: one line for each promise a test owes.

  python3 test_plan.py [project]            print the plan as Markdown
  python3 test_plan.py [project] --write    write it to audit/TEST-PLAN.md
  python3 test_plan.py [project] --next     print only the next step of the framework and the lines still owed

The plan is read from the code: every function somebody outside can call, each refusal it can raise, each event, each
token it moves, each failure it tolerates, each clock it reads. Beside each line stands what the test tree shows today:
held (a test calls the entry point itself and expects the error or the event from that call, or is of the kind asked
for), to read (tests reach it, or name the error somewhere else than next to their call: read whether one covers the
line), owed (no test that reaches it names the error or the event). After `run_tests.py`, a line a test really showed is
"held, seen in a run", with the test's name; this script itself runs no test. A generated plan is where the work starts: it
knows the shape of the code and nothing of what the app promises its users, so add the promises only you know.
"""
import argparse
import os
import sys

from _common import open_project, write
import indexer
import checks
import depend
import docs
import plan
import roadmap


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--next", action="store_true")
    a = ap.parse_args()
    project = open_project(a.project)
    index = indexer.build(project)
    if not index.get("ok"):
        sys.exit("the contracts do not compile, so there is nothing to plan from:\n" + "\n".join(str(e) for e in index.get("errors", [])[:10]))
    dep = depend.run(index, project)
    dcs = docs.run(index, project)
    rm = roadmap.run(index, project, docs=dcs, hits=checks.run(index, project)["hits"])
    P = plan.run(index, project, dep, rm, dcs)
    if a.next:
        s = P["summary"]
        step = next((x for x in P["ladder"] if x["n"] == s["next"]), None)
        print(f"{s['tests']} tests; plan: {s['held']} held, {s['read']} to read, {s['owed']} owed, of {s['items']} lines")
        if step:
            print(f"next step of the framework: {step['n']}. {step['title']}: {step['what']}")
            for e in step["evidence"]:
                print(f"    {e}")
            print(f"    read {step['ref']}")
        for e in P["entries"]:
            owed = [i for i in e["items"] if i["state"] == "owed"]
            if owed:
                print(f"\n{e['short']} (ids {e['family']}n): {len(owed)} owed")
                for i in owed:
                    print(f"    [{i['kind']}] {i['text']}")
        return
    text = plan.markdown(P, index)
    if a.write:
        path = os.path.join(project.root, "audit", "TEST-PLAN.md")
        write(path, text)
        print(f"wrote audit/TEST-PLAN.md: {P['summary']['items']} lines for {P['summary']['entries']} entry points")
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
