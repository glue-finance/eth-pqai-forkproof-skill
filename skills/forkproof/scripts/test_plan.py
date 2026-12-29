#!/usr/bin/env python3
"""The test plan of a project, generated from its entry points: one line for each promise a test owes.

  python3 test_plan.py [project]            print the plan as Markdown
  python3 test_plan.py [project] --write    write it to audit/TEST-PLAN.md, or where the settings say (`documents.testPlan`)
  python3 test_plan.py [project] --next     print only the next step of the framework and the lines still owed, each with the file its test goes into

The plan is read from the code: every function somebody outside can call, each refusal it can raise, each event, each
token it moves, each failure it tolerates, each clock it reads. Beside each line stands what the test tree shows today:
held (a test calls the entry point itself and expects the error or the event from that call, or is of the kind asked
for), to read (tests reach it, or name the error somewhere else than next to their call: read whether one covers the
line), owed (no test that reaches it names the error or the event). A test in JavaScript, TypeScript or Python is read as text: it
turns an owed line into one to read, with its title and its place. After `run_tests.py`, a line a test really showed is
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
import places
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
        print(f"{s['told']}; plan: {s['held']} held, {s['read']} to read, {s['owed']} owed, of {s['items']} lines")
        if step:
            print(f"next step of the framework: {step['n']}. {step['title']}: {step['what']}")
            for e in step["evidence"]:
                print(f"    {e}")
            print(f"    read {step['ref']}")
        homes = places.homes(index, project)
        for e in P["entries"]:
            owed = [i for i in e["items"] if i["state"] == "owed"]
            if owed:
                print(f"\n{e['short']}{' (ids ' + e['family'] + 'n)' if e['family'] else ''}: {len(owed)} owed")
                home = homes.get(str(e["fn"]))
                if home:
                    print(f"    goes into {home['file']}{', a new file' if home['new'] else ''}: {home['why']}")
                for i in owed:
                    at = places.new(project, "gas", index["functions"][str(e["fn"])]["contract"])[0] if i["kind"] == "gas" else ""
                    print(f"    [{i['kind']}] {i['text']}" + (f" (in {at})" if at else ""))
        return
    text = plan.markdown(P, index)
    if a.write:
        path = project.doc("testPlan")
        write(os.path.join(project.root, path), text)
        print(f"wrote {path}: {P['summary']['items']} lines for {P['summary']['entries']} entry points")
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
