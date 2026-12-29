#!/usr/bin/env python3
"""Write the tests that answer the questions about the repository itself: one file, for what this project has.

  python3 repository_tests.py [project]             write the file, run it, and say what is red
  python3 repository_tests.py [project] --dry-run   write nothing: print each question, and whether a test would answer it here
  python3 repository_tests.py [project] --print     write nothing: print the text of the file
  python3 repository_tests.py [project] --only licence,compiler
                                                    write these questions and no other
  python3 repository_tests.py [project] --name RepositoryPages
                                                    another name for the contract and its file, when the first one is taken
  python3 repository_tests.py [project] --no-run    write the file and do not run it; --threads N is handed to forge

Audit firms ask about the project as well as about its code: is every contract built by one compiler, does every file state its licence,
which version of each library is inside, does the security page name every function that can change state, is a test switched off. The tests
this script writes read those documents and settings beside the build and compare the two. They deploy nothing.

The script finds each document where this project keeps it (`places.py` shows the map), and the file goes where the project keeps its tests.
It writes that one file and nothing else, and never over a file that exists. A question whose document or setting the project does not have
is left out, and named with the reason. A question a test of the project already answers is not written again: such a test carries the line
`/// @custom:repository <question>`, and a test you wrote yourself may carry it too.

A test of forge reads a file only when a list allows it. The file brings its own, in the line above the contract: one entry for each file or folder
the tests read, to read and not to write, for these tests and no other. `foundry.toml` stays as it is. The list never has the whole project, a
file git ignores, an environment file, a key or a keystore, the ledger of the findings, or a folder that holds one of them. The folder of the
build is the one exception git ignores: the compiler made it from the sources.

It works for a project that forge builds. In a Hardhat project without a `foundry.toml` it says so and writes nothing: the tests read the build in the
form forge writes it. A test proves what its sentence says about the files, and no more: data/repository-questions.json says for each row of the
lists what is left to read.
"""
import argparse
import collections
import os
import re
import sys

import _generated
from _common import SKILL, open_project, read, write
import generated
import indexer
import places
import repository

TEMPLATE = os.path.join(SKILL, "assets", "project", "test", "Repository.t.sol")
BUILT = {"compiler", "helpers", "alone", "libraries", "architecture", "entry-points", "outside-parts"}
# the parts of the template that more than one question needs, by the word that opens them
SHARED = {
    "built": BUILT, "src": BUILT | {"licence", "leftovers"}, "tests": {"rules", "switched-off", "live-block"},
    "files": BUILT | {"licence", "leftovers", "rules", "switched-off", "live-block", "deploy-keys"},
    "pages": {"libraries", "architecture", "entry-points", "outside-parts", "rules", "roles"},
    "read": {"libraries", "architecture", "entry-points", "outside-parts", "rules", "roles", "licence", "leftovers"},
}


def fill(text, chosen, slots, name, licence, letters):
    """The template with the parts of the chosen questions, in the order they have in it. `letters` is "" in a project that gives its tests no id."""
    on, lines, keep = set(chosen), [], True
    for line in text.split("\n"):
        mark = re.match(r"^\s*//\?(.*)$", line)
        if mark:
            words = mark.group(1).split()
            keep = not words or any(w in on or SHARED.get(w, set()) & on for w in words)
        elif keep:
            lines.append(line)
    text = "\n".join(lines)
    order = list(dict.fromkeys(re.findall(r"function test_ID\(([\w-]+)\)", text)))
    if letters:
        text = re.sub(r"ID\(([\w-]+)\)", lambda m: f"{letters}{order.index(m.group(1)) + 1}", text)
        ids = f"{letters}1" + (f" to {letters}{len(order)}" if len(order) > 1 else "")
    else:
        text = re.sub(r"(@notice )ID\([\w-]+\): (\w)", lambda m: m.group(1) + m.group(2).upper(), text)
        text = re.sub(r"function test_ID\([\w-]+\)_", "function test_", text)
        text = re.sub(r"ID\(([\w-]+)\)", r"\1", text)
        ids = ""

    def listed(m):
        what, _, to = m.group(2).partition(":")
        to, values = to or "at", slots.get(what) or []
        rows = [f"{to} = new string[]({len(values)});"] + [f'{to}[{i}] = "{_quoted(v)}";' for i, v in enumerate(values)]
        return "\n".join(m.group(1) + r for r in rows)
    text = re.sub(r"(?m)^( *)\{\{LIST:([A-Z_]+(?::\w+)?)\}\}$", listed, text)
    text = text.replace(" - {{IDS}}:", f" - {ids}:" if ids else ":")
    for slot, value in {"NAME": name, "LICENCE": licence, "OUT": _quoted(slots.get("OUT") or ""), "COMPILER": slots.get("COMPILER") or "", "RIGHTS": generated.may_read(slots.get("READS") or [])}.items():
        text = text.replace("{{" + slot + "}}", value)
    return text, order


def _quoted(value):
    return str(value).replace("\\", "\\\\").replace('"', '\\"')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--dry-run", action="store_true", help="write nothing, print what each question would get")
    ap.add_argument("--print", action="store_true", dest="show", help="write nothing, print the text of the file")
    ap.add_argument("--only", default="", metavar="QUESTIONS", help="these questions and no other, with a comma between them")
    ap.add_argument("--name", default="Repository", help="the name of the contract and of its file")
    ap.add_argument("--no-run", action="store_true", help="write the file and do not run it")
    ap.add_argument("--threads", metavar="N", help="handed to forge")
    a = ap.parse_args()
    project = open_project(a.project)
    if not os.path.isfile(os.path.join(project.root, "foundry.toml")):
        sys.exit("this project has no foundry.toml. The tests this script writes run in forge and read the build in the form forge writes it, so nothing was written")
    if not re.match(r"^[A-Za-z_$][\w$]*$", a.name):
        sys.exit(f"{a.name} is no name for a contract")
    solc = str(project.profile.get("solc") or project.profile.get("solc_version") or "")
    if repository.VERSION.match(solc) and tuple(map(int, solc.split("."))) < (0, 8, 13):
        sys.exit(f"foundry.toml pins the compiler {solc} for every file, and the tests need 0.8.13 or newer. Nothing was written")
    index = indexer.build(project)
    rows = repository.plan(project, index)
    known = [r["key"] for r in rows]
    only = [k.strip() for k in a.only.split(",") if k.strip()]
    if set(only) - set(known):
        sys.exit(f"no question is called {', '.join(sorted(set(only) - set(known)))}. The questions here: {', '.join(known)}")
    if only:
        rows = [r for r in rows if r["key"] in only]
    chosen = [r for r in rows if r["state"] == "write"]
    out = sys.stderr if a.show else sys.stdout
    say = lambda *x: print(*x, file=out)

    for state, title in (("write", "A test here can answer"), ("held", "Answered by a test the project has"), ("left", "Left out")):
        got = [r for r in rows if r["state"] == state]
        if got:
            say(f"{title}:")
            for r in got:
                say(f"  {r['key']:<14} {r['asks']}" + (f"\n  {'':<14}   {'why' if state == 'left' else 'by'}: {r['why']}" if state != "write" else ""))
    say("Better answered by a script of the skill, so no test is written for it:")
    for asks, by in repository.gates(project):
        say(f"  {by:<22} {asks}")
    if not project.git("rev-parse", "--is-inside-work-tree"):
        say("NOTE: git does not answer in this folder, so nobody could say which files are private to this machine. Read the list of what the tests may read, below")
    if not chosen:
        say("nothing to write")
        return
    path, why = places.new(project, "unit", a.name)
    if not path.endswith(".sol"):                                  # the project's own tests are in another language: this one can only be in Solidity
        path, why = f"{(project.test_folders or ['test'])[0]}/{a.name}.t.sol", "forge reads the tests there"
    slots = {}
    for r in chosen:
        slots.update(r["slots"])
    needs = sorted({p for r in chosen for p in r["reads"]})
    slots["READS"] = needs = [p for p in needs if not any(p.startswith(q + "/") for q in needs)]
    mine = collections.Counter(m for p in project.sources(project.test) or project.sources(project.src) for m in re.findall(r"(?m)^\s*//\s*SPDX-License-Identifier:\s*([\w.+-]+)", read(os.path.join(project.root, p)) or ""))
    name = _contract(project, path, a.name)
    text, order = fill(read(TEMPLATE), [r["key"] for r in chosen], slots, name, mine.most_common(1)[0][0] if mine else "MIT", "" if project.own_names else repository.prefix(index))
    if a.show:
        print(text, end="")
    if a.dry_run:
        say(f"It would be written to {path}: {why}")
    elif not a.show:
        full = os.path.join(project.root, path)
        if os.path.exists(full):
            sys.exit(f"{path} exists, and this script never writes over a file. `--name RepositoryPages` writes the new tests beside it, and `--print` prints them")
        write(full, text)
        say(f"\nwrote {path} with {len(order)} test{'' if len(order) == 1 else 's'}: {why}")

    say(f"The tests may read this and no more, to read and not to write: {', '.join(needs)}. The line above the contract says so, for these tests alone, and foundry.toml stays as it is")
    given, clear = repository.granted(project)
    wide = [p for p, access in given if access != "none" and re.sub(r"[./]", "", p) == ""]
    if wide:
        say(f"NOTE: foundry.toml allows every other test to reach the whole project (`{wide[0]}`): an environment file, a key and an unpublished finding too, for each library a test calls. "
            "One entry for each file or folder a test reads is better in its place")
    if not clear:
        say("NOTE: the `fs_permissions` of foundry.toml stand in a form this script does not read. When they keep a file from every test, take that file out of the line above the contract")
    if a.dry_run or a.show:
        return
    if a.no_run:
        say(f"It was not run. Run it after the build, which it reads: forge build && forge test --match-path {path}")
    else:
        _generated.told(_generated.run(project, name, a.threads))
        say("A test that is red names what is missing in the page. The page is what is corrected, unless the test asks for something this project does not want: then take that test out")
    say("Then the list of the tests and the map name the new file: tests_list.py . and places.py . --write")


def _contract(project, path, name):
    """The name of the contract, as the project names the contracts of its tests: `RepositoryTest`, or the name of its file."""
    ends = collections.Counter("Test" if n.endswith("Test") else "Tests" if n.endswith("Tests") else "" for p in places.of(project)["files"] for n in re.findall(r"(?m)^\s*contract\s+(\w+)", read(os.path.join(project.root, p)) or ""))
    end = ends.most_common(1)[0][0] if ends else "Test"
    return name if name.endswith(end) and end else name + (end or ("Test" if not name.endswith("Test") else ""))


if __name__ == "__main__":
    main()
