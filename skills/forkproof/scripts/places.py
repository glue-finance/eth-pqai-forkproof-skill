#!/usr/bin/env python3
"""Where each kind of thing is in a repository, and where a new one goes. It moves nothing and copies nothing.

  python3 places.py [project]                    print the map
  python3 places.py [project] --write            write it to .forkproof/places.json, for the next AI or person that opens the project
  python3 places.py [project] --check            exit 1 when the kept map, or a path the settings name, is not true any more
  python3 places.py [project] --follow           write the new path of a document that was moved into .forkproof/config.json
  python3 places.py [project] --new KIND [Contract]
                                                 print the file a new test goes into. KIND: unit, invariant, gas, live, symbolic.
                                                 `model` prints the folder a model for a proof assistant goes into
  python3 places.py [project] --use KEY=PATH     say where something is that the files do not show: a document of the standard
                                                 (security=docs/THREAT-MODEL.md), or src, test, kit, ties. `test=a,b` names two folders
  python3 places.py [project] --names own|ids    say how the tests are named: `own`, as the project names them, or `ids`, test_<ID>_<whatItPromises>
  python3 places.py [project] --apart PATH       say that a document only has a name like one of the standard's, and is another thing
  python3 places.py [project] --path KEY         print where one document is, for a script (gasCosts, mutants, findings ...)
  python3 places.py [project] --has KIND         exit 0 when the project has tests of that kind, 1 when it has none. `any` is any test in
                                                 Solidity, `scripted` one in JavaScript, TypeScript or Python

A repository is organised by the people who build it. The contracts, the tests and the documents stay where they are, and a new
test or document goes beside the ones that exist. Forkproof keeps its own files in one folder, `.forkproof/`. How the
places are found, and what to do in a repository with its own order: references/working/your-repository.md.

`--use`, `--names` and `--apart` write one key into .forkproof/config.json. Nothing else of the project is written by this script.
"""
import argparse
import json
import os
import sys

from _common import open_project, read, write
import compiler
import places
import scripted

SETTINGS = {"src", "test", "kit", "ties", "registry"}


def config(project, change):
    """Change .forkproof/config.json by one function, and keep everything else that stands in it. Written before the project was set
    up, it says so (`"setUp": false`), so that init.py begins the project and does not take it for one of an older version."""
    path = os.path.join(project.root, ".forkproof", "config.json")
    text = read(path)
    try:
        data = json.loads(text) if text and text.strip() else {}
        assert isinstance(data, dict)
    except (ValueError, AssertionError):
        sys.exit(".forkproof/config.json is not JSON with settings in it. Correct it by hand: this script never writes over it")
    if text is None:
        data["setUp"] = False
    change(data)
    write(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def inside(project, value):
    """A path given on the command line, from the project's root. It must exist there."""
    rel = project._within(value)
    if rel is None:
        sys.exit(f"{value} is no path inside the project")
    if not os.path.exists(os.path.join(project.root, rel)):
        sys.exit(f"{rel} does not exist in the project. A path is written from the project's root")
    return rel


def use(project, said):
    key, eq, value = said.partition("=")
    key = key.strip()
    if not eq or key not in SETTINGS | set(compiler.DOCUMENTS) | {"folder"}:
        sys.exit("--use takes KEY=PATH. The keys: " + ", ".join(sorted(SETTINGS)) + ", folder (of every document), and the documents " + ", ".join(compiler.DOCUMENTS))
    if key in ("src", "test"):
        paths = [inside(project, v) for v in value.split(",") if v.strip()]
        if not paths:
            sys.exit("--use takes KEY=PATH")
        config(project, lambda d: d.update({key: paths[0] if len(paths) == 1 else paths}))
        print(f"{key} is {', '.join(paths)}")
        return
    path = inside(project, value)
    if key in SETTINGS:
        config(project, lambda d: d.update({key: path}))
    else:
        def change(d):
            docs = d.get("documents") if isinstance(d.get("documents"), dict) else {}
            d["documents"] = dict(docs, **{key: path})
        config(project, change)
    print(f"{key} is read at {path}. The file stays where it is")


def names(project, how):
    def change(d):
        ids = {k: v for k, v in (d.get("ids") if isinstance(d.get("ids"), dict) else {}).items() if k != "test"}
        d["ids"] = dict(ids, test="own") if how == "own" else ids
        if not d["ids"]:
            del d["ids"]
    config(project, change)
    print("the tests keep the names this project gives them, and none owes an id" if how == "own" else
          "each test carries an id, test_<ID>_<whatItPromises>, and a sentence that opens with it: tests_list.py --check says which do not")


def aside(project, value):
    path = inside(project, value)

    def change(d):
        docs = d.get("documents") if isinstance(d.get("documents"), dict) else {}
        d["documents"] = dict(docs, apart=sorted({*(docs.get("apart") or []), path}))
    config(project, change)
    print(f"{path} is another thing than its name suggests, and is not asked about again")


def follow(project):
    docs, moved = project.config.get("documents"), {}
    for key, value in (docs or {}).items() if isinstance(docs, dict) else []:
        path = project._within(value) if isinstance(value, str) else None
        now = project.moved(path) if path and key in compiler.DOCUMENTS else None
        if now:
            moved[key] = (path, now)
    if not moved:
        print("every path the settings name exists")
        return
    config(project, lambda d: d.update(documents=dict(d["documents"], **{k: now for k, (_, now) in moved.items()})))
    for k, (was, now) in moved.items():
        print(f"{k}: {was} is now {now}")


def show(project):
    r = places.record(project)
    pad = max(len(k) + 2 * (k not in r) for k in [*r, *places.KIND.values(), *(b for v in r.values() if isinstance(v, dict) for b in v if v is not r["tests"])]) + 2
    line = lambda k, v: print(f"{k:<{pad}}{v}")
    list_ = lambda v: ", ".join(v) if v else "none"
    line("contracts", f"{list_(r['contracts']['at'])}  ({r['contracts']['known']})")
    line("tests", f"{list_(r['tests']['at'])}  ({r['tests']['known']})")
    for k, name, _ in places.KINDS:
        t = r["tests"][name]
        line("  " + name, (t["at"] if t.get("at") else "none yet") + f"   a new one: {t['new']}")
    for name, t in r["tests"].items():
        if name.startswith("tests in "):
            line("  " + name, t["at"])
    for k, v in r.items():
        if k in ("about", "contracts", "tests"):
            continue
        if isinstance(v, dict):
            print(k)
            for a, b in v.items():
                line("  " + a, b)
        else:
            line(k, list_(v) if isinstance(v, list) else v)
    for role, found in places.alike(project).items():
        if not os.path.isfile(os.path.join(project.root, project.doc(role))):
            print(f"NOTE: {', '.join(found)} may be {places.NAMES[role]} of this project, by the name. When it is: places.py --use {role}={found[0]}. When it is not: places.py --apart {found[0]}")
    for t in places.check(project)[1]:
        print(t)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    for flag in ("--write", "--check", "--follow"):
        ap.add_argument(flag, action="store_true")
    ap.add_argument("--new", nargs="+", metavar=("KIND", "CONTRACT"))
    ap.add_argument("--use", metavar="KEY=PATH")
    ap.add_argument("--names", choices=("own", "ids"))
    ap.add_argument("--apart", metavar="PATH")
    ap.add_argument("--path", metavar="KEY")
    ap.add_argument("--has", metavar="KIND")
    a = ap.parse_args()
    project = open_project(a.project)
    if a.path:
        if a.path not in compiler.DOCUMENTS:
            sys.exit("--path takes one of " + ", ".join(compiler.DOCUMENTS))
        print(project.doc(a.path))
        return
    if a.has:
        kinds = places.of(project)["kinds"]
        if a.has not in places.KIND and a.has not in ("any", "scripted"):
            sys.exit("--has takes one of any, scripted, " + ", ".join(places.KIND))
        if a.has == "scripted":
            langs = places.of(project)["scripted"]
            if langs:
                print(scripted.spoken(langs))
            sys.exit(0 if langs else 1)
        found = [x for k, v in kinds.items() if a.has in (k, "any") for x in v]
        if found:
            print(places.few(found))
        sys.exit(0 if found else 1)
    if a.new:
        if a.new[0] == "model":
            print("{}\n  because {}".format(*places.model(project)))
            return
        if a.new[0] not in places.KIND:
            sys.exit("--new takes one of model, " + ", ".join(places.KIND))
        name = a.new[1] if len(a.new) > 1 else ""
        file = next((p for p in project.sources(project.src) if os.path.basename(p) == name.split(".")[0] + ".sol"), "")
        path, why = places.new(project, a.new[0], name, file)
        print(f"{path}" + (" exists: add it there" if os.path.isfile(os.path.join(project.root, path)) else "") + f"\n  because {why}")
        return
    if a.use:
        use(project, a.use)
    if a.names:
        names(project, a.names)
    if a.apart:
        aside(project, a.apart)
    if a.follow:
        follow(project)
    if a.use or a.names or a.apart or a.follow:
        project = compiler.Project(project.root)
        if places.kept(project) is not None and places.write(project):
            print(f"wrote {places.FILE}")
        return
    if a.write:
        print(f"wrote {places.FILE}" if places.write(project) else f"{places.FILE} is as the repository is")
        return
    if a.check:
        wrong, todo = places.check(project)
        if places.kept(project) is None:
            print(f"no {places.FILE} yet: places.py --write writes it")
        print("\n".join(wrong + todo) if wrong or todo else "every place the map and the settings name is true")
        sys.exit(1 if wrong else 0)
    show(project)


if __name__ == "__main__":
    main()
