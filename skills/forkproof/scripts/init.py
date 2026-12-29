#!/usr/bin/env python3
"""Set a project up to be built, tested and audited by the rules of the forkproof skill.

  python3 init.py [project]               write what is missing; never overwrite a file that exists
  python3 init.py [project] --dry-run     print what would be written, and write nothing
  python3 init.py [project] --documents docs/audit
                                          the folder for the documents the project does not have yet, instead of audit/
  python3 init.py [project] --kit [HostileTokens,GasMeter] [--kit-to test/mocks]
                                          put the test kit, or these parts of it, into a project that has tests of its own
  python3 init.py [project] --update-kit  bring the parts of the kit the project has to the skill's version
  python3 init.py [project] --ci          also write .github/workflows/forkproof-gate.yml, which runs the gate on GitHub
  python3 init.py [project] --auditors    also write START-HERE.md beside the audit documents, the page for an auditor from outside
  python3 init.py [project] --no-kit | --no-rules | --no-audit | --no-gate    leave one part out

THE REPOSITORY STAYS AS IT IS ORGANISED. Contracts, tests, scripts and documents are read where they are; nothing is moved,
renamed or copied. What is only Forkproof's own goes into one folder, `.forkproof/`. A document is written only when the
project has none for that purpose, and the test kit only when the project has no Solidity test yet.

What it writes:

  .claude/rules/fp-*.md      the working rules an agent loads in this project (tests never fix; one reading per
                             sentence; a decision in its full shape; the contract conventions; documents in step; the
                             hand-off between several AI agents)
  AGENTS.md                  a short block that sends every other AI tool to the same rules (added to the file if it
                             exists, between two markers)
  GEMINI.md                  one line that imports AGENTS.md: Gemini CLI reads no other name unless it is told to
  AGENT-SYNC.md              the log the AI agents of this project hand their work over in; git ignores it
  .forkproof/check.sh        the regression gate: one command that runs the tests and every check of the skill. A project whose own
                             script does both keeps that one
  .forkproof/places.json     the map: where the contracts, each kind of test, the documents and the scripts are in this repository
  .forkproof/ties.json       an empty answer file for Ethereum's coming changes
  .forkproof/                also version.json (the version of the skill these files are written with), config.json and
                             dependencies.json (the parts outside the chain the contracts need and do not show, the
                             projects whose contracts they use, and the CROPS questions the AI answers by reading)
  .forkproof/cache/skill     where this copy of the skill is on this machine, for the gate; git ignores it
  audit/                     the audit documents SECURITY, WHY, FINDINGS, FORK-EXPOSURE, DEPENDENCIES, ARCHITECTURE and
                             ATTACK-MAP, filled with what the scan reads in this project's own code; the rest says
                             `not answered yet`. One the project already has, by its settings or by its name, is not written
  test/kit/                  the test kit, in a Foundry project with no test yet: hostile tokens and callers, the gas meter, the base
                             of an invariant handler, reference arithmetic
  .gitignore                 the lines for local proofs, build folders (forge's own two included), the app's cache and
                             the agents' log

While the project has no contract of its own (only the sample `forge init` writes), or while its contracts do not
compile, the audit documents wait: run it again after the first contract, and it writes them from that contract.

It changes no contract and no existing test, and it sends nothing anywhere.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

from _common import SKILL, open_project, read
import _documents
import gas
import compiler
import indexer
import places
import roadmap
import serve
import tests_list
import update
import versions

ASSETS = os.path.join(SKILL, "assets", "project")
MARK_A, MARK_B = "<!-- forkproof:start -->", "<!-- forkproof:end -->"
IGNORE = ["# forkproof: local bug proofs, their build folders, and caches",
          "audit-poc/", "out-*/", "cache-*/", ".forkproof/firms/.cache/", ".forkproof/cache/", ".forkproof/marks.json"]
AGENTS = """{a}
## Building, testing and auditing these contracts

This project follows the `forkproof` skill (Forkproof: Building on Ethereum post PQAI,
https://github.com/glue-finance/eth-pqai-forkproof-skill). In the commands below `<skill>` is the folder of your copy of
that skill, the one that holds its `SKILL.md` (often `~/.agents/skills/forkproof` or `~/.claude/skills/forkproof`).
Without a copy the rules below still hold. "Update forkproof" means: run `python3 <skill>/scripts/update.py --project .`,
say what changed, and add `--apply` once the person said yes.

Before you write or change a contract, a test or an audit document,
read the rules in `.claude/rules/` whose names start with `fp-`:

- `fp-contract-conventions.md`: how the contracts are written (one body for one job, typed errors, measured
  transfers, nothing that reads gas, rounding against the caller).
- `fp-tests-never-fix.md`: a test task records a finding and stops, a fix starts only when its owner asks for it, and no
  finding is hidden or softened because somebody asks.
- `fp-docs-in-step.md`: which documents change with which code, and the check to run before a change is done.
- `fp-one-reading.md`: every sentence written for a person has one reading.
- `fp-decisions.md`: a choice is put to its owner with its context, each option's cost, and a recommendation.
- `fp-agent-handoff.md`: what an agent reads in `AGENT-SYNC.md` before it starts, and writes there before it ends.

**Where things are:** `.forkproof/places.json` names the folder of the contracts, of each kind of test, of the documents and
of the scripts in this repository. The repository keeps its own order: a new test goes into the file or the folder that
`python3 <skill>/scripts/places.py --new unit <Contract>` prints (`invariant`, `gas`, `live`, `symbolic` likewise), and a document is
corrected where it stands. Never copy a contract, a test or a document into another folder for this skill.

What to run, by what changed:

| You changed | Run |
| --- | --- |
| an entry point, new or changed | finish it before the next one: its `@notice`, its tests, its gas (`python3 <skill>/scripts/gas_table.py`), and an answer to each scheduled change of Ethereum that touches it (`python3 <skill>/scripts/roadmap_ties.py` lists them); then the gate |
| anything else in a contract | `bash {gate}`, the whole gate; `gas_table.py` first when it is on a path users run |
| a test | its suite (`forge test --match-path <the file>`), then `python3 <skill>/scripts/tests_list.py` and the gate |
| a document, or a comment of a contract | `python3 <skill>/scripts/check_docs.py`; `claims_map.py` too when `{claims}` exists |
| a folder or a document moved | `python3 <skill>/scripts/places.py --follow`, then `places.py --write` |
| the build settings, or a library's version | `bash {gate}`, then `gas_table.py`: sizes and gas both move |
| nothing, and a release is next | `bash {gate} --release`; after the deployment `python3 <skill>/scripts/check_deployed.py` |

**One forge at a time in one build folder.** Two AI agents that build at the same moment build in two copies of the
project: in one folder each reads the other's half-written build, and a red or a green then says nothing.

When the folder `forkproof/` exists, it is this review as a website: files made by `<skill>/scripts/website.py`, never
edited by hand, and made again when `check_docs.py` says that it is out of date.

Before a change is done: the tests pass, `python3 <skill>/scripts/check_docs.py` exits 0 (no `OUT OF DATE` line), and
`python3 <skill>/scripts/review.py --check` shows no check that fails without a written answer.
{b}
"""
GEMINI = """{a}
@./AGENTS.md
{b}
"""
DEEP = """
      [profile.deep.fuzz]
      runs = 10_000

      [profile.deep.invariant]
      runs = 1_000
      depth = 500
      fail_on_revert = true"""
CI = """# Runs the project's gate, {gate}, on every push and every pull request. Written once by init.py of the forkproof
# skill; the file is yours from then on.
name: Gate
on:
  push:
  pull_request:
permissions:
  contents: read
jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          submodules: recursive
          persist-credentials: false
{tools}      # the newest version of the skill. To hold it at one version, add a line that checks out a commit of it
      - run: git clone --quiet {skill} "$RUNNER_TEMP/skill"
      - run: bash {check}
{at}        env:
          SKILL: ${{{{ runner.temp }}}}/skill/{inside}
"""
CI_FOUNDRY = """      - uses: foundry-rs/foundry-toolchain@v1
        with:
          version: {forge}
"""
CI_NODE = """      - uses: actions/setup-node@v6
        with:
          node-version: 22
      - run: npm ci
{at}"""


def workflow(project, top):
    """The text of the workflow, for a project at the top of its repository or in a folder of it."""
    inside = os.path.relpath(os.path.realpath(project.root), os.path.realpath(top)).replace(os.sep, "/")
    at = "" if inside == "." else f"        working-directory: {inside}\n"
    forge = ""
    if shutil.which("forge"):
        said = subprocess.run(["forge", "--version"], capture_output=True, text=True).stdout
        forge = next(iter(re.findall(r"\b(\d+\.\d+\.\d+)\b", said)), "")
    tools = CI_FOUNDRY.format(forge="v" + forge if forge else "stable") if project.kind == "foundry" else ""
    if project.kind != "foundry" or os.path.isfile(os.path.join(project.root, "package-lock.json")):
        tools += CI_NODE.format(at=at)
    check = places.gate(project)
    return CI.format(gate=check if not at else inside + "/" + check, check=check, tools=tools, skill=update.REPO, at=at, inside=update.INSIDE)


def kit_files(names):
    """The files of the test kit that were asked for, with the ones they import. Every file when none is named."""
    base = os.path.join(ASSETS, "test", "kit")
    every = sorted(n for n in os.listdir(base) if n.endswith(".sol"))
    want = [n if n.endswith(".sol") else n + ".sol" for n in (x.strip() for x in names.split(",")) if n]
    lost = [n for n in want if n not in every]
    if lost:
        sys.exit(f"the kit has no {', '.join(lost)}. Its parts: " + ", ".join(n[:-4] for n in every))
    out = list(want) or every
    for n in out:                                               # the list grows while it is read
        out += [m for m in re.findall(r'"\./(\w+\.sol)"', read(os.path.join(base, n)) or "") if m not in out]
    return sorted(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--update-kit", action="store_true")
    ap.add_argument("--no-kit", action="store_true")
    ap.add_argument("--no-rules", action="store_true")
    ap.add_argument("--no-audit", action="store_true")
    ap.add_argument("--no-gate", action="store_true")
    ap.add_argument("--ci", action="store_true")
    ap.add_argument("--auditors", action="store_true")
    ap.add_argument("--documents", metavar="FOLDER")
    ap.add_argument("--kit", nargs="?", const="", metavar="PARTS")
    ap.add_argument("--kit-to", metavar="FOLDER")
    a = ap.parse_args()
    project = open_project(a.project)
    root = project.root
    wrote, kept, notes, say_so = [], [], [], {}         # say_so: what the settings have to say of this run
    for flag, value in (("--documents", a.documents), ("--kit-to", a.kit_to)):
        if value is not None and project._within(value) is None:
            sys.exit(f"{flag} takes a folder inside the project, written from its root")
    if a.documents:
        docs_ = dict(project.config.get("documents") if isinstance(project.config.get("documents"), dict) else {}, folder=project._within(a.documents))
        project.config["documents"] = say_so["documents"] = docs_

    def put(rel, text=None, src=None, replace=False):
        dst = os.path.join(root, rel)
        if os.path.exists(dst) and not replace:
            kept.append(rel)
            return
        wrote.append(rel)
        if a.dry_run:
            return
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if src:
            shutil.copyfile(src, dst)
        else:
            with open(dst, "w", encoding="utf-8") as fh:
                fh.write(text)

    # a gate the project has already is the gate; else Forkproof's own, in its own folder
    gate = places.gate(project)

    def copy_tree(sub, dst_rel, replace=False, rename=None):
        base = os.path.join(ASSETS, sub)
        for dirpath, _dirs, names in os.walk(base):
            for n in sorted(names):
                if n.startswith("."):
                    continue
                rel = os.path.relpath(os.path.join(dirpath, n), base)
                out = rename(rel) if rename else rel
                put(os.path.join(dst_rel, out), src=os.path.join(dirpath, n), replace=replace)

    if not a.no_rules:
        copy_tree("rules", os.path.join(".claude", "rules"), rename=lambda r: "fp-" + r)
        for name, text, there in (("AGENTS.md", AGENTS, MARK_A), ("GEMINI.md", GEMINI, "AGENTS.md")):
            now, block = read(os.path.join(root, name)), text.format(a=MARK_A, b=MARK_B, gate=gate, claims=project.doc("claims"))
            if now is None:
                put(name, text="# " + os.path.basename(root) + "\n\n" + block)
            elif there in now:
                kept.append(f"{name} (its forkproof block)")
                if MARK_A in now and MARK_B in now and now[now.index(MARK_A):now.index(MARK_B)] != block[:block.index(MARK_B)]:
                    notes.append(f"the forkproof block of {name} is not the one this version writes. To renew it, delete the lines from `{MARK_A}` to "
                                 f"`{MARK_B}`, both included, and run this again")
            else:
                wrote.append(f"{name} (a block added at the end)")
                if not a.dry_run:
                    with open(os.path.join(root, name), "a", encoding="utf-8") as fh:
                        fh.write(("" if now.endswith("\n") else "\n") + "\n" + block)

        sync = not os.path.exists(os.path.join(root, "AGENT-SYNC.md"))
        put("AGENT-SYNC.md", src=os.path.join(ASSETS, "AGENT-SYNC.md"))

    if not a.no_gate:
        put(gate, src=os.path.join(ASSETS, "check.sh"))
    # where this copy of the skill is, for the gate. The folder is ignored by git: the path is this machine's own
    here = os.path.join(root, ".forkproof", "cache", "skill")
    if not a.dry_run and (read(here) or "").strip() != SKILL:
        os.makedirs(os.path.dirname(here), exist_ok=True)
        with open(here, "w", encoding="utf-8") as fh:
            fh.write(SKILL + "\n")
    if a.ci:
        top = (project.git("rev-parse", "--show-toplevel") or "").strip() or root
        file = os.path.join(top, ".github", "workflows", "forkproof-gate.yml")
        put(os.path.relpath(file, root), text=workflow(project, top))
        if not os.path.isfile(os.path.join(root, gate)) and a.no_gate:
            notes.append(f"the workflow runs {gate}, which this project does not have: run this again without --no-gate")
    rules = str(project.profile.get("hardfork") or "").strip("\"' ").lower() if project.kind == "foundry" else "amsterdam"
    if not rules or rules in gas.OLDER:
        notes.append("foundry.toml " + (f'says `hardfork = "{rules}"`' if rules else "does not say `hardfork`") + ". The gas of this project is measured "
                     "under Glamsterdam's rules, and its tests run on them too once this stands under [profile.default] (forge 1.10.1 or "
                     "newer; the bytecode stays the same):\n\n      hardfork = \"amsterdam\"\n")
    if project.kind == "foundry" and "[profile.deep" not in (read(os.path.join(root, "foundry.toml")) or ""):
        notes.append("foundry.toml has no deep profile, so nothing runs longer before a release than after every change. Add this to it; the "
                     "bytecode stays the same, and `bash " + gate + " --release` runs it:\n" + DEEP)

    if not a.no_audit:
        base = os.path.join(ASSETS, "audit")
        names = sorted(n for n in os.listdir(base) if n.endswith(".md") and (n not in _documents.ON_REQUEST or n == "START-HERE.md" and a.auditors))
        # a project that keeps a document under another name or in another folder says so in its settings (`documents`)
        std = {v: k for k, v in compiler.DOCUMENTS.items()}
        at = {n: project.doc(std["audit/" + n]) if "audit/" + n in std else os.path.join("audit", n) for n in names}
        missing = [n for n in names if not os.path.exists(os.path.join(root, at[n]))]
        kept += [at[n] for n in names if n not in missing]
        # a document of the project whose name says the same thing: no second one is written before somebody read it
        for role, found in places.alike(project).items():
            n = next((n for n in missing if std.get("audit/" + n) == role), None)
            if n:
                missing.remove(n)
                notes.append(f"{at[n]} was not written: {' and '.join(found)} may already be {places.NAMES[role]} of this project. Read it. When it is, "
                             f"`places.py --use {role}={found[0]}` says so and Forkproof reads it there. When it is another thing, `places.py --apart {found[0]}`, and run this again")
        if missing:
            # the contracts are read only when a document is to be written from them, alone, and before the kit is copied:
            # its files import forge-std, which the project may not have yet
            data = serve.build_all(project, indexer.build(project, with_tests=False))
            if not data["ok"]:
                notes.append("the contracts do not compile, so the audit documents were not written: they are filled from the code. "
                             "Run this again when the contracts compile")
            elif data["sample"]:
                notes.append("the only contract is the sample that `forge init` writes, so the audit documents were not written: they are "
                             "filled from your own code. Run this again when your first contract is written and the sample is deleted")
            else:
                slots = _documents.fill(data, project)
                for n in missing:
                    put(at[n], text=_documents.render(read(os.path.join(base, n)), slots))
        if roadmap.registry_path(project) == roadmap.REGISTRY:
            # a project with a registry of its own answers the coming changes there, by the tests each row names
            put(os.path.relpath(roadmap.ties_path(project), root), text=json.dumps({"rows": {}, "mechanisms": {}}, indent=2) + "\n")

    kit, own_tests = places.kit_at(project), places.of(project)["files"]
    if own_tests and project.kind == "foundry" and serve.is_sample_tests(project):
        own_tests = {}                                          # only the test `forge init` writes
    # tests that were here first keep their names: none is asked to be renamed. A project whose tests mostly have the standard's form already
    # (an id in the name, and a notice that opens with it) is asked for the rest
    named = tests_list.scan(project) if own_tests and not project.own_names else []
    if 2 * sum(1 for t in named if t["id"] and t["notice"].startswith(t["id"])) < len(named):
        if versions.of_project(project)["setUp"]:
            notes.append(f"{sum(1 for t in named if not t['id'] or not t['notice'].startswith(t['id']))} of {len(named)} tests carry no id with a sentence that opens with it, and the gate asks "
                         "each for both. When they are to keep the names this project gave them: places.py --names own")
        else:
            say_so["ids"] = {"test": "own"}
            project.config["ids"] = {"test": "own"}
            notes.append("the tests of this project keep their names (`ids.test` in .forkproof/config.json): none is asked for an id, and a new one is named as they are. "
                         "To number them instead, places.py --names ids")
    if a.kit is not None or a.update_kit or not a.no_kit and (kit or not own_tests):
        if a.update_kit and not kit:
            notes.append("this project has no part of the test kit, so there was nothing to renew. `init.py --kit` puts it in")
        elif project.kind == "foundry" or a.kit is not None:
            to = project._within(a.kit_to) if a.kit_to else kit or f"{project.test}/kit"
            for n in kit_files(a.kit or "") if a.kit is not None or not kit else [n for n in kit_files("") if os.path.isfile(os.path.join(root, kit, n))]:
                put(f"{to}/{n}", src=os.path.join(ASSETS, "test", "kit", n), replace=a.update_kit)
            if to != f"{project.test}/kit" and project.config.get("kit") != to:
                say_so["kit"] = to
            if not os.path.isdir(os.path.join(root, "lib", "forge-std")) and not any("forge-std" in r for r in project.remappings):
                notes.append("the kit imports forge-std, which this project does not have: until it is installed, `forge build` fails. In the "
                             "project's folder: forge install foundry-rs/forge-std (outside a git repository, add --no-git). To set the "
                             "project up without the kit: --no-kit")
        else:
            notes.append("the test kit is written for Foundry and was not copied (this is not a Foundry project). "
                         "references/testing/framework.md, step 0, says how to add Foundry beside another toolchain.")

    elif not a.no_kit:
        helpers = places.record(project).get("what the tests are built on") or []
        notes.append(f"this project has tests of its own in {', '.join(d + '/' for d in project.test_folders)}" + (f", built on {', '.join(helpers[:3])}" if helpers else "") + ". They are read where they are, and the test kit was "
                     "not copied beside them. To take a part of it (a hostile token, the gas meter): init.py --kit HostileTokens,GasMeter --kit-to <the folder of your helpers>")

    # the version these files are written with. A project that was set up before keeps the stamp it has, or none:
    # only `version.py --stamp` says that an older project was brought to this version
    seen = versions.run(project)
    if seen["state"] == "none":
        put(versions.STAMP, text=json.dumps(versions.stamp_data(project), indent=2) + "\n")
    elif seen["state"] != "same":
        if seen["project"]["stamped"]:
            kept.append(f"{versions.STAMP.replace(os.sep, '/')} (the project's version: {seen['project']['version']})")
        notes.append(f"this project was written with forkproof {seen['project']['version']}, and this is {seen['app']}. `version.py` says what to do "
                     "once, and `version.py --stamp` writes the new version" if seen["state"] == "behind" else
                     f"this project was written with forkproof {seen['project']['version']}, newer than the {seen['app']} that runs here: update the skill "
                     "(`update.py --apply`) before you go on")
    # the settings hold only what the files do not show: a folder the build tool names, or that holds the Solidity files, is not written down
    settings = os.path.join(".forkproof", "config.json")
    start = {"sizeLimits": "eip-170"}
    put(settings, text=json.dumps({**start, **say_so}, indent=2) + "\n")
    if settings in kept:
        # what places.py, or this script in an earlier run, wrote there stays. It no longer says that the project was not set up
        now = project._read_json(os.path.join(root, settings))
        new = {**(start if "setUp" in now else {}), **{k: v for k, v in now.items() if k != "setUp"}, **say_so} if isinstance(now, dict) else now
        if new != now:
            if not a.dry_run:
                with open(os.path.join(root, settings), "w", encoding="utf-8") as fh:
                    fh.write(json.dumps(new, indent=2, ensure_ascii=False) + "\n")
            kept.remove(settings)
            wrote.append(f"{settings} ({', '.join(k for k in new if new[k] != now.get(k)) or 'the project is set up'})")
    deps = {"about": "What the contracts need and do not show by themselves: somebody who presses a step, a service that sends a message or a "
                     "price, the holders behind a key. One entry each, with its kind. This file is about the contracts of this project and nothing "
                     "else. The AI that runs the forkproof skill fills it in after reading the code; the review app shows it and asks nobody. The "
                     "kinds and the shape of an entry are in references/design/onchain-offchain.md of the skill.",
            "dependencies": [],
            "aboutProjects": "The projects whose contracts this one uses. Forkproof names the ones the folder proves; the others are listed by "
                             "`review.py . --left`. One entry: {\"name\": \"Uniswap v4\", \"source\": \"https://github.com/...\", \"contracts\": [\"IPoolManager\"], "
                             "\"why\": \"what shows that it is this project\", \"by\": \"who found it\"}.",
            "projects": [],
            "aboutCrops": "Answers to the CROPS questions the scan could not decide, by question id. One answer: {\"answer\": \"yes, partly or no\", \"why\": "
                          "\"what the code does\", \"lines\": [\"src/File.sol:12\"], \"by\": \"the name of the AI, or: the builder\"}. An answer that is better "
                          "than what the scan reads counts only with the lines that were read, and never when the code shows a no. "
                          "references/design/crops.md, section 5.",
            "crops": {}}
    put(os.path.join(".forkproof", "dependencies.json"), text=json.dumps(deps, indent=2) + "\n")

    gi_path = os.path.join(root, ".gitignore")
    gi = read(gi_path) or ""
    wanted = [project.doc("firms").rstrip("/") + "/.cache/" if l == ".forkproof/firms/.cache/" else l for l in IGNORE[1:]]
    if project.kind == "foundry":
        # forge writes these two; a project started without `forge init` has no line for them
        wanted += [project.out.rstrip("/") + "/", "cache/"]
    if not a.no_rules and sync:
        wanted.append("AGENT-SYNC.md")                              # only when this run writes it: a team may have taken the line out
    have = {l.strip().lstrip("/") for l in gi.split("\n")}
    missing = [l for l in wanted if l not in have and l.rstrip("/") not in have]
    if missing:
        wrote.append(".gitignore (" + ", ".join(missing) + ")")
        if not a.dry_run:
            with open(gi_path, "a", encoding="utf-8") as fh:
                head = "" if IGNORE[0] in gi else ("\n" if gi else "") + IGNORE[0] + "\n"
                fh.write(("" if gi.endswith("\n") or not gi else "\n") + head + "\n".join(missing) + "\n")

    # the map, last: what this run wrote is on it
    if a.dry_run:
        (kept if places.kept(project) is not None else wrote).append(places.FILE)
    else:
        (wrote if places.write(compiler.Project(root)) else kept).append(places.FILE)

    verb = "would write" if a.dry_run else "wrote"
    for w in wrote:
        print(f"{verb:11}  {w}")
    for k in kept:
        print(f"{'kept':11}  {k}")
    for n in notes:
        print(f"NOTE: {n}")
    where = a.project                           # as it was typed, so that the lines below run from the same folder
    here = os.path.relpath(os.path.join(SKILL, "scripts"))
    if here.count("..") > 2:                    # far from here: the whole path reads better than a climb
        here = os.path.join(SKILL, "scripts")
        home = os.path.expanduser("~")
        if here.startswith(home + os.sep):
            here = "~" + here[len(home):]
    print(f"\n{len(wrote)} {'to write' if a.dry_run else 'written'}, {len(kept)} already there and left as they are.")
    if not a.dry_run:
        print("Next:")
        print(f"  python3 {here}/review.py {where}            the review app: code, map, audit checks, CROPS, forks, tests")
        print(f"  python3 {here}/test_plan.py {where} --next  the next step of the test framework, and the lines still owed")
        print(f"  python3 {here}/places.py {where}            where everything is in this repository, and where a new test goes")
        folder = os.path.dirname(project.doc("security"))
        if any(w.startswith(folder) for w in wrote):
            print(f"  then read the rows of {folder}/ against the code, and answer what says `not answered yet`")


if __name__ == "__main__":
    main()
