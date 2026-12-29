#!/usr/bin/env python3
"""Two arguments of one type exchanged, and both ends of every setting, each tried by a test in calls that work.

  python3 arguments.py [project]             say which functions and settings there are, and what the test that is there holds
  python3 arguments.py [project] --write     write the test, run it, and write into it what the run found
  python3 arguments.py [project] --check     exit 1 when a function or a setting of the build is not in the test that is there

A caller who hands two arguments of the same type in the wrong order is refused, or is not harmed, or loses something: a test should say
which. And a number a person writes into a setting should be accepted at the two ends its code names and refused one past them. This
script reads the functions and the settings from the project's own build (Foundry). It finds calls that work in the project's own tests:
the test it writes runs some of them again, stands in front of each contract of the app, and tries every such call in other forms, each
one undone, before the call goes on as the project's test made it.

What the script writes by itself: the list of functions, the tests that call them, the exchanges that are refused or leave the same,
and the two ends of each number as the code has them today. What stays for a person: an exchange that lands and leaves something else.
Refuse it in the contract, or write one line into `_explained()` that says why nobody is harmed. And a function no test calls: write an
ordinary test that calls it, with two different values, and run this again.

The generated test has three answers. Passed: all was tried, and holds. Failed: an exchange that was refused lands now, or an end is
another one. Skipped, with the reason: something was not tried yet, or waits for a person. What was not tried never passes.

The file goes where the project keeps its unit tests, and its kit (Compiled.sol, Arguments.sol) into the folder of the test kit. A file that
this script did not write is never written over; the lines between the two marks "yours" are the person's, and they are kept.
Exit 2 when nothing can be said, with the reason.
"""
import argparse
import os

import _generated
from _common import write
import arguments


def main():
    a = _generated.options(argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)).parse_args()
    project, index = _generated.opened(a)
    sheet = arguments.SHEET
    file = sheet.read(project)
    P = arguments.plan(project, index, file)
    if P["why"]:
        _generated.refused(P["why"])
    if not P["contracts"] and not file:
        print("no function of the app that changes state takes a number or two arguments of one type, so there is nothing to try")
        return
    path, folder, where = sheet.home(project)
    hand = file["hand"] if file else None
    if a.check:
        _generated.check(sheet, project, file, P, arguments.render(project, P, path, folder, hand), folder, "arguments", "exchanges two arguments of a call, or tries both ends of a setting")
        print(f"{file['path']} is in step: {len(arguments.pairs_of(P))} exchanges and {len(arguments.ends_of(P))} numbers on its lists")
        return
    if not a.write:
        ran = file and not a.no_run
        told(P, arguments.read_run(P, tries(project, a.threads) if ran else ""), hand, {})
        if ran:
            _generated.told(_generated.run(project, "ArgumentsTest", a.threads))
        else:
            print("\nNothing was run" + ("" if file else ": no test of this project tries them yet. Write it: arguments.py . --write"))
        return

    old = dict(P["ends"])
    P["flows"] = arguments.tests_for(P["build"], index, P["contracts"], P["flows"])
    _generated.put(sheet, project, file, arguments.render(project, P, path, folder, hand), path, folder, where)
    if not index.get("testsOk", True):                          # a kit file that was not the skill's can be the reason: it is now
        project, index = _generated.again(project)
        P = arguments.plan(project, index, file)
        P["flows"] = arguments.tests_for(P["build"], index, P["contracts"], P["flows"])
        write(os.path.join(project.root, path), arguments.render(project, P, path, folder, hand))
    if a.no_run:
        print("It was not run, so what is new in it was not tried yet: run this again without --no-run")
        return

    P["ends"] = {}                                              # measured again, and what moved is said
    used, failed, got = set(P["flows"]), {}, None
    for turn in range(4):
        write(os.path.join(project.root, path), arguments.render(project, P, path, folder, hand))
        out = tries(project, a.threads)
        got = arguments.read_run(P, out)
        failed.update(got["failed"])
        if "Suite result" not in out:
            _generated.told(out)
            raise SystemExit(1)
        # what no call that lands has tried yet is looked for in other tests of the project
        open_ = {x.split(" ")[1] for x in arguments.pairs_of(P) if not best(got, x) - {"equal"}} | {x.split(" ")[1] for x in arguments.ends_of(P) if not got["ends"].get(x, (0,))[0]}
        good = [x for x in P["flows"] if x not in got["failed"]]
        more = arguments.tests_for(P["build"], index, P["contracts"], good, used, open_, failed) if open_ and turn < 3 else good
        if set(more) <= set(good) and len(good) == len(P["flows"]):
            break
        P["flows"] = more
        used |= set(more)
        if not more:
            break

    P["refused"] = sorted(set(P["refused"]) | {x for x in arguments.pairs_of(P) if best(got, x) & {"refused", "same"} and not best(got, x) & {"lands", "gas"}}, key=arguments.pairs_of(P).index)
    P["ends"] = {x: e[1:] for x, e in got["ends"].items() if e[0] in (1, 2)}
    text = arguments.render(project, P, path, folder, hand)
    write(os.path.join(project.root, path), text)
    if file and text == file["text"]:
        print("what the run found is what the file said before")
    out = tries(project, a.threads)
    got = arguments.read_run(P, out)
    told(P, got, hand, {x: old[x] for x in old if x in P["ends"] and old[x] != ("?", "?") and old[x] != P["ends"][x]})
    _generated.told(_generated.run(project, "ArgumentsTest", a.threads))
    if failed:
        print(f"{len(failed)} tests of the project do not pass when another test runs them, so they are not used")
    print("\nThen the list of the tests, when the project keeps one: tests_list.py .")


def tries(project, threads):
    """What the generated test prints when it is asked for every trial. What is not decided fails then, because forge prints no line of a
    test that is skipped."""
    return _generated.run(project, "ArgumentsTest", threads, ("-vv",), {"FORKPROOF_READS": "true"})


def best(got, pair):
    """All that came out for one exchange, in every test."""
    return {w for says in got["pairs"].get(pair, {}).values() for w in says}


def fits(bound, low, high):
    """Whether a limit that a line of the code says is the end that was found. Another rule may stand before it, and end the numbers earlier."""
    op, n = bound[0], bound[1]
    return (high if op[0] == "<" else low) == str(n + {"<": -1, ">": 1}.get(op, 0)) or (op, n) == (">=", 0)


def told(P, got, hand, moved):
    """Print what each function and each number shows."""
    names = {f"{c} {f['signature']}": f for c, f in arguments.every(P["contracts"])}
    why = arguments.explained("\n".join(hand)) if hand else {}
    waits, never, count = [], [], {"refused": 0, "same": 0, "explained": 0}
    for x in arguments.pairs_of(P):
        says, (fn, i, j) = best(got, x), x.rsplit(" ", 2)
        n = names[fn]["names"]
        label = f"{x}   ({n[int(i) - 1]}, {n[int(j) - 1]})"
        if x in why:
            count["explained"] += 1
        elif "lands" in says:
            waits.append(label + ("   IT WAS REFUSED WHEN THE FILE WAS WRITTEN" if x in P["refused"] else ""))
        elif says & {"refused", "same"}:
            count["refused" if "refused" in says else "same"] += 1
        else:
            never.append(label + ("   the two were equal in every call" if says == {"equal"} else "   it took all its gas" if "gas" in says else ""))
    print(f"\n{len(arguments.pairs_of(P))} exchanges of two arguments of one type: {count['refused']} refused, {count['same']} leave the same, {count['explained']} explained by a person, {len(waits)} land, {len(never)} not tried")
    if waits:
        print("\nThese land with the two exchanged, and leave something else. Refuse it in the contract, or write into `_explained()` why nobody is harmed:")
        print("\n".join("  " + x for x in waits))
    if never:
        print("\nThese were not tried in a call that lands. Write an ordinary test that calls the function with two different values, and run this again:")
        print("\n".join("  " + x for x in never))
    ends = arguments.ends_of(P)
    if ends:
        print(f"\n{len(ends)} numbers a person writes into a setting:")
    for x in ends:
        fn, place = x.rsplit(" ", 1)
        state, low, high = got["ends"].get(x, (0, "?", "?"))
        name = names[fn]["ends"][place]
        if state in (1, 2):
            said = f"accepted from {low} to {high}" if high != "last" else (f"accepted from {low} to the end of its type: the code sets no highest value")
        else:
            said = {0: "NOT TRIED: no call that lands", 4: "NOT DECIDED: accepted here and there, so its ends were not found", 16: "NOT DECIDED: some number takes all the gas"}[state] + (" (a person says why)" if x in why else "")
        said += "".join(f"; {b[4]}:{b[5]} says {b[0]} {b[3]}" + ("" if state not in (1, 2) or fits(b, low, high) else ", WHICH IS NOT THE END THAT WAS FOUND") for b in names[fn]["says"].get(place, [])[:2])
        if x in moved:
            said += f". IT MOVED: the file said {moved[x][0]} to {moved[x][1]}"
        print(f"  {x}   ({name})   {said}")
    for c, f in arguments.every(P["contracts"]):
        for p in f["lists"]:
            print(f"  {c} {f['signature']} {p}   ({f['names'][int(p) - 1]})   its numbers stand in a list, which the test does not take apart" + (" (a person says why)" if f"{c} {f['signature']} {p}" in why else ""))


if __name__ == "__main__":
    main()
