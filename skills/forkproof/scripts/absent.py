#!/usr/bin/env python3
"""The parts an app does not have, each held by a test: no price feed, no loan, no vote, no proxy, and so on.

  python3 absent.py [project]             say, for each part, whether the app has it, and which test holds that it has not
  python3 absent.py [project] --write     write the test, or write it again when the code changed
  python3 absent.py [project] --check     exit 1 when the test that is there is not the one this script would write now

Many questions of an audit are about a part the app may not have. A sentence that says "there is none" is true on the day it is
written. The test this script writes is red on the day somebody adds the part. It reads the project's own build (Foundry), and for
each part in question it asserts that no contract of the app answers a function of that part, that none holds one of its numbers in
its code, in any of the forms the compiler writes, and that none uses an instruction only that part needs. The parts and what says
each one are in data/parts.json.

The file goes where the project keeps its unit tests, and its kit (Absent.sol) into the folder of the test kit. A file that this
script did not write is never written over. When a person changed the generated part of its own file, the script refuses and says so;
the lines between the two marks "yours" are the person's, and they are kept.

After writing, the script runs that one test contract and prints what is not green. A test of the project that does not pass when the
generated file runs it is replaced by another one. `--no-run` leaves that to you.

A part is not called absent when the sources and the build do not agree, and the line that shows it is printed. When no build is
there, or a source changed since, `forge build` is run first (not with --no-build). Exit 2 when nothing can be said, with the reason.
"""
import argparse
import os
import re

import _generated
from _common import write
import absent
import generated

WORDS = {"absent": "can be held by a test", "undecided": "NOT DECIDED", "there": "the app has it, or may", "cannot": "no test can say it"}


def main():
    a = _generated.options(argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)).parse_args()
    project, index = _generated.opened(a)
    sheet = absent.SHEET
    file = sheet.read(project)
    P = absent.plan(project, index, file=file, more=a.write)
    if P["why"]:
        _generated.refused(P["why"])
    path, folder, where = sheet.home(project)
    hand = file["hand"] if file else None
    text = absent.render(project, P, path, folder, hand)
    if a.check:
        _generated.check(sheet, project, file, P, text, folder, "absent", "says which parts it does not have")
        print(f"{file['path']} is in step: {sum(1 for r in P['parts'] if r['state'] == 'absent')} parts held")
        return
    if a.write:
        _generated.put(sheet, project, file, text, path, folder, where)
        if not index.get("testsOk", True):                      # a kit file that was not the skill's can be the reason: it is now
            project, index = _generated.again(project)
            P = absent.plan(project, index, file=sheet.read(project), more=True)
            write(os.path.join(project.root, path), absent.render(project, P, path, folder, hand))

    if a.write and not a.no_run:
        out, not_ = _generated.run(project, "AbsentTest", a.threads), set()
        for _ in range(4):
            bad = {m.group(1) for m in re.finditer(r"((?:[^\s:;]+/)*[^\s:;/]+\.sol:\w+ \w+\(\)) (?:does not pass|runs no contract)", out)} | {m.group(1) or m.group(2) for m in re.finditer(r"`setUp\(\)` of (\S+) does not pass|(?<!\S)(\S+\.sol:\w+) could not be created here", out)}
            if not bad - not_:
                break
            not_ |= bad
            P = absent.plan(project, index, file=sheet.read(project), more=True, not_=not_)
            write(os.path.join(project.root, path), absent.render(project, P, path, folder, hand))
            print("other tests were chosen to run the app, because these do not pass in another test: " + ", ".join(sorted(bad)))
            out = _generated.run(project, "AbsentTest", a.threads)
        _generated.told(out)

    if a.write:
        project, index = _generated.again(project)
    held, why = absent.state(project, index)
    names = max(len(r["title"]) for r in P["parts"])
    print()
    for state in ("absent", "undecided", "there", "cannot"):
        for r in (r for r in P["parts"] if r["state"] == state):
            by = ", ".join(held.get(r["key"], ())[:1])
            print(f"{(by or ('-' if state == 'absent' else '')).ljust(7)} {r['title'].ljust(names)}  " + (("held by a test" if by else WORDS[state]) + (": " + r["why"] if r["why"] else "")))
    n = sum(1 for r in P["parts"] if r["state"] == "absent")
    print(f"\n{n} parts the app does not have, {len(held)} held by a test" + (f". Why none: {why}" if why else ""))
    if P["hands"]:
        print("These contracts hand a call they do not know to another contract, so one that runs has to be asked: " + ", ".join(P["hands"]) + ". The test "
              f"{P['family']}5 looks for one that a test of the project creates in its `setUp`, or places at an address and calls there; when it finds none it is skipped and says so: give its address in `_live()`.")
    if not P["flows"]:
        print("What the app calls while it runs is not watched: no test of the project runs the app in a way the generated file can follow.")
    elif P["notRun"]:
        print("What the app calls is watched in tests of the project. No test there runs: " + generated.some(P["notRun"]) + ".")
    if a.write:
        print("\nThen the list of the tests, when the project keeps one: tests_list.py .")


if __name__ == "__main__":
    main()
