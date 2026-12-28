#!/usr/bin/env python3
"""Does this copy of the skill work on this machine? Run it once after installing, and after changing the skill.

  python3 selftest.py

It checks, without touching any project:

  1. a Solidity compiler can be found (solc on the PATH, one installed by Foundry's svm, or one forge downloads);
  2. every audit check fires on app/selftest/src/Smells.sol, a file that is wrong on purpose, in the function written
     for it (a check that stops firing would report a clean scan of code that has the problem);
  3. the knowledge files parse, and every reference file they name exists; the header of SKILL.md can be read by every
     agent, the strict ones included;
  4. every row of the roadmap registry that a contract can observe belongs to a mechanism the app knows;
  5. the review app's server answers on 127.0.0.1 and refuses a request that names another host; a project takes the
     place of the example at its address, and never the place of another project (skipped, with a line that says so,
     where this program may not open a local port, as in an AI's sandbox);
  6. the CROPS level of two small apps comes out as it must, from 0 to 4: one that has all four, and loses one for each
     thing taken away, and one whose code can be replaced, which no promise of its builder changes and a delay of
     thirty days does;
  7. `website.py` writes the review of a small app as a website: it refuses a source file git ignores and an open
     finding, carries no address of this computer, and is out of date after a change (skipped where git is missing);
  8. the audit documents `init.py` writes hold what the scan read in the project, and nothing invented;
  9. `update.py` says what changed between two versions, renews what nobody changed, and leaves what somebody changed
     (tried on a small repository in a temporary folder, with no internet; skipped where git is missing);
  10. the version is the same in every place that states it, when this copy sits in the repository.

  11. the expiry date: the first upgrade that is not answered, and "ready for ossification" when every one is;
  12. another project's review is read from its GitHub link and never run: a wrong link, a wrong shape and a newer
      standard are refused, and no text of it can become part of the page (tried with no internet);
  13. no two scripts of the app's pages declare the same name;
  14. the scripts that check a project (its test ids, its comments, its documents, dead code, planted bugs, its answers to
      the auditors' lists, the code on a chain) and `init.py` find what is wrong in a small project made for it, and
      nothing else; every row of the lists that ship is whole;
  15. the Gas page shows only figures measured under Glamsterdam's rules, and says so when a ledger is older;
  16. `gas_table.py` measures under Glamsterdam's rules, keeps the lines of the gas tests as they were printed with the
      counts, the created slots and the longest lists, and stops on a row that became dearer with no reason written; the
      test kit is whole and the example has the same one;
  17. what is kept between two runs: the reading of a project is used again only for exactly the same files, settings
      and code of the skill, it is kept in the cache folder and never in the project, and nothing is kept when
      `FORKPROOF_CACHE=off`; the app shows the review of the run before under its date while it reads the project again;
  18. the versions: a project says the version it was written with, one that says none was written with the first, an
      older one is read as it is and told what to do once, the stamp never goes back, and a review published by the
      first version is still read;
  19. whether the code was audited, read from the project's folder (the findings ledger, the audit's own list, the reports of
      others and the repository each one names): each rule on two small folders, one that is right and one that looks the
      same and is not. An open finding is never covered by an answer, and no token of an address is shown.
  20. the Map page writes each function of a call once, says "only reads" for a proof and for nothing else, and says
      when a limit cut something; a long list of any page opens at most 200 rows with one click (skipped where node is
      missing).
  21. what a run of the tests showed: read from a recorded output of forge, with no forge. An error or an event counts only
      from the test's own call of that function, a test that failed or was skipped holds nothing, and a file that changed
      puts the result of its test contracts out of date.
  22. the rows of the auditors' lists that the code answers by itself: a small app without a feature answers the rows
      about it, and the same app with the feature written in a way that is easy to miss leaves every one of them open.
  23. what the code decides by itself, each rule on a case where the answer is right and on one that looks the same and
      is dangerous: a function that only reads; what each key can do, from every place that reads what it writes, with
      the limits as numbers; what the person who opens an entry can do to the people who join it; the audit checks a
      proof settles; the limit of a loss, and what an event publishes. A step the reader could not follow is said as that
      line, and is never "fine".
  24. what a written answer may change: it decides what the scan could not, it counts above a "partly" only with lines that are
      in the project, and it never covers a "no" of the code or a rule the code breaks.
  25. whether the repository is open and holds every source file: open and complete, open with less or other code, closed, and
      a place that gave no answer, on repositories made in a temporary folder; and that a licence which converts into an
      open one is no fault of the code.

The self-test never reads or writes the cache of the person's own account.

Exit 0 when all hold; otherwise one line per failure and exit 1.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request

from _common import SKILL, read
import _documents
import _selftest_folder
import _selftest_forks
import _selftest_gas
import _selftest_belongs
import _selftest_checks
import _selftest_decides
import _selftest_gates
import _selftest_map
import _selftest_public
import _selftest_lists
import _selftest_reader
import _selftest_runs
import _selftest_sides
import _selftest_versions
import compiler
import indexer
import others
import checks
import crops
import depend
import docs
import gas
import roadmap
import serve
import update
import website

APP = os.path.join(SKILL, "app")
# rule -> the function of the fixture it must fire in. DEPLOY-2 reads a build's artifacts and HYG-3 the build's
# configuration, so the fixture exercises HYG-3 by having neither and leaves DEPLOY-2 to check_sizes.py.
EXPECT = {
    "GAS-1": "readsGas", "GAS-2": "capsGas", "GAS-3": "stipend", "GAS-4": "yulGas", "CALL-1": "tolerates",
    "CALL-2": "ignoresResult", "CALL-3": "tolerates", "CALL-4": "defaultRead", "ID-1": "byOrigin", "ID-2": "onlyPeople",
    "SIG-1": "recovers", "SIG-2": "permits", "TIME-1": "inBlocks", "TIME-2": "narrowTime", "TIME-3": "lottery",
    "BAL-1": "ownBalance", "STORE-1": "transientMark", "STORE-2": "storageLock", "DEPLOY-1": "deploys",
    "PRE-1": "precompile", "SD-1": "destroys", "DELEG-1": "delegates", "TOK-1": "pays", "TOK-2": "pulls",
    "TOK-3": "sweeps", "ACC-2": "ownerTakes", "MATH-1": "plainMulDiv", "MATH-2": "divThenMul", "MATH-3": "narrows", "MATH-4": "uncheckedAdd",
    "LIVE-1": "payAll", "LIVE-2": "payAll", "LIVE-3": "payOwner", "RE-1": "writesAfter", "ACC-1": "initialize",
    "HYG-1": "strings", "HYG-2": "initialize", "HYG-3": None, "HYG-4": "packed", "HYG-5": "assemblyBlock",
    "HYG-6": "storageLock", "ACC-3": "setHook", "ACC-4": "handsOver", "ORACLE-1": "feedPrice", "ORACLE-2": "feedPrice",
    "ORACLE-3": "spotPrice", "ORACLE-4": "feedPrice", "TOK-4": "pulls", "ACC-5": "guardianOnly",
    "ACC-6": None, "CALL-5": "dropsAnswer", "RE-2": "paysUnlocked", "MATH-5": "raises", "MATH-6": "leaves",
}
# a function of the fixture that does the same thing right: the check must stay silent there
SILENT = {"CALL-5": "keepsAnswer", "RE-2": "keepsAnswer", "MATH-5": "settles", "MATH-6": "leavesLast"}
# COMP-1 needs the `transient` keyword (solc 0.8.28 or newer) and a build's settings: it has a fixture of its own,
# app/selftest/transient/src/Clears.sol, read below as if the build were solc 0.8.30 with the IR pipeline.
NOT_EXERCISED = {"DEPLOY-2"}
OWN_FIXTURE = {"COMP-1": "unlocks"}


def header_faults(text, folder):
    """What an agent could refuse in the header of SKILL.md. Some read it as strict YAML, where a value without quotes
    may hold no `: ` and no ` #`; the Agent Skills format sets the lengths and wants the name to be the folder's."""
    if not text.startswith("---\n") or "\n---\n" not in text[4:]:
        return ["SKILL.md does not open with a header between two `---` lines"]
    out, fields = [], {}
    for line in text[4:text.index("\n---\n", 4)].split("\n"):
        key, _, value = line.strip().partition(":")
        value = value.strip()
        fields[key] = value.strip("\"'")
        if value[:1] not in "\"'" and (": " in value or " #" in value or value.endswith(":") or value[:1] in "[]{}>|*&!%#`@,?-"):
            out.append(f"the header of SKILL.md: a strict YAML reader refuses the value of `{key}`; reword it, or put it in quotes")
    if fields.get("name") != folder or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", folder) or len(folder) > 64:
        out.append(f"the header of SKILL.md names `{fields.get('name')}` and its folder is `{folder}`: they must be the same")
    if not 1 <= len(fields.get("description", "")) <= 1024:
        out.append(f"the description of SKILL.md has {len(fields.get('description', ''))} characters; the format allows 1 to 1024")
    return out


def example_gives_way(bad):
    """5, the example gives its place up. Two projects in a temporary folder; one says that it is the example."""
    with tempfile.TemporaryDirectory(prefix="fp-selftest-") as tmp:
        def small(name, **cfg):
            os.makedirs(os.path.join(tmp, name, "src"))
            os.makedirs(os.path.join(tmp, name, ".forkproof"))
            with open(os.path.join(tmp, name, ".forkproof", "config.json"), "w", encoding="utf-8") as fh:
                json.dump(dict(cfg, src="src"), fh)
            return compiler.Project(os.path.join(tmp, name))
        opened = []

        def start(pr, at):
            out = serve.serve(pr, at)
            opened.append(out[0])
            t = threading.Thread(target=lambda: (out[0].serve_forever(), out[0].server_close()), daemon=True)
            t.start()
            return out[1], out[3]
        try:
            at, _ = start(small("example", example=True), 4800)
            mine, replaced = start(small("mine"), at)
            other, replaced2 = start(small("other"), at)
            if (mine, replaced) != (at, True):
                bad.append("a project did not take the place of the example at its address")
            if other == at or replaced2:
                bad.append("a second project took the place of the first one")
            if mine == at and other != at:
                print("ok    a project takes the example's place in the app, and never another project's")
        except OSError as e:
            bad.append(f"the example's place could not be tried: {e}")
        finally:
            for s in opened:
                s.shutdown()


CLONE = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;
abstract contract Initializable { bool internal done; }
contract Pot is Initializable { function initialize() external { require(!done); done = true; } receive() external payable {} }
"""


def crops_levels(bad):
    """The CROPS level of the two fixtures, from 0 to 4, and what decides whether an app's code can be replaced."""
    before = len(bad)
    fixed, bank = (os.path.join(APP, "selftest", "crops", x) for x in ("fixed", "upgradeable"))

    def answers(root, whole=False):
        """The level of a fixture. Its audit checks and its coming forks are taken as answered, unless `whole`."""
        project = compiler.Project(root)
        index = indexer.build(project)                              # the whole one: what `build_all` hands to the page is without the working tables
        out = serve.build_all(project, index)
        if not out.get("ok"):
            bad.append(f"the CROPS fixture {os.path.basename(root)} does not compile")
            return None, {}
        s, gates = out["roadmap"]["summary"], out["roadmap"]["horizon"]["gates"]
        waiting = sum(1 for g in gates for x in g["open"] + g["broken"] if out["roadmap"]["rows"][x["row"]]["firm"] in ("live", "scheduled"))
        if s["scheduledOpen"] != waiting or s["scheduledOpen"] + s["scheduledHeld"] != s["scheduledOwed"] + s["scheduledAnswered"]:
            bad.append(f"the fork changes of {os.path.basename(root)}: the count on the first page is not the one of the expiry date")
        c = out["crops"] if whole else crops.run(index, project, out["depend"], dict(out["checks"], hits=[]), out["docs"],
                                                 dict(out["roadmap"], summary=dict(out["roadmap"]["summary"], scheduledOwed=0)))
        return c, {q["id"]: q for p in c["properties"] for q in p["questions"]}

    def expect(name, got, want):
        for key, answer in want.items():
            if got and got[key]["answer"] != answer:
                bad.append(f"CROPS, {name}: {key} is `{got[key]['answer']}` and must be `{answer}` ({got[key]['text']})")

    def rated(name, c, level, ratings):
        got = " ".join(p["rating"] for p in c["properties"]) if c else ""
        if c and (c["level"] != level or got != ratings):
            bad.append(f"CROPS, {name}: it reads {c['level']} ({got}) and must read {level} ({ratings}). {c['line']}")

    def with_answers(source, folder, changes, gone=None):
        """A copy of a fixture with other answers in its file, and with one file or folder taken away."""
        shutil.copytree(source, folder)
        if gone:
            os.rename(os.path.join(folder, gone), folder + "-" + os.path.basename(gone))
        file = os.path.join(folder, ".forkproof", "dependencies.json")
        with open(file, encoding="utf-8") as fh:
            told = json.load(fh)
        for key, value in changes.items():
            told["crops"].pop(key, None)
            if value is not None:
                told["crops"][key] = value
        with open(file, "w", encoding="utf-8") as fh:
            json.dump(told, fh)
        return folder

    c, got = answers(fixed)
    expect("the fixed app", got, dict.fromkeys(("C-UPGRADE", "C-ANYONE", "C-KEY", "C-STOP", "C-OUT", "O-REPO", "O-LICENCE", "O-FILES", "O-BUILD", "P-HIDE", "P-ALL",
                                                "S-FIXED", "S-OUTSIDE", "S-AUDIT", "S-TESTS"), "yes"))
    rated("the fixed app", c, 4, "good good good good")
    whole, got = answers(fixed, whole=True)
    expect("the fixed app with its open checks and forks", got, {"S-CHECKS": "partly", "S-FORKS": "partly"})
    rated("the fixed app with its open checks and forks", whole, 3, "good good good medium")
    if c and (c["upgradeable"] or c["refused"] or [x["id"] for x in c["features"]] != ["shielded"]):
        bad.append("CROPS, the fixed app: nothing is refused, it is not upgradeable, and its one privacy feature is the shielded set")
    said = lambda answer: {"answer": answer, "why": "The self-test gives this answer, to see what it does."}
    private = dict.fromkeys(("P-KEY", "P-DEFAULT", "P-SET"))
    # one thing taken away or answered otherwise, and what the four ratings become
    cases = (("no licence", {}, "LICENSE", 3, "good medium good good"), ("no test", {}, "test", 3, "good good good medium"),
             ("nobody asked whether the repository is open", {}, ".forkproof/public.json", 3, "good unknown good good"),
             ("no privacy claimed", dict(private, **{"P-HIDE": said("no")}), None, 3, "good good transparent good"),
             ("a list that keeps people out", {"C-ANYONE": said("no")}, None, 3, "bad good good good"),
             ("a key that reads everything", {"P-KEY": said("no")}, None, 3, "good good bad good"),
             ("no audit recorded", {"S-AUDIT": None}, None, 3, "good good good unknown"), ("an audit that left something open", {"S-AUDIT": said("partly")}, None, 3, "good good good medium"),
             ("answers of an older file to questions that are gone", dict.fromkeys(("O-PUBLIC", "C-SITE", "O-PARTS", "P-THIRD"), said("no")), None, 4, "good good good good"),
             ("nothing answered", dict(private, **{"S-AUDIT": None}), None, 2, "good good unknown unknown"))
    with tempfile.TemporaryDirectory(prefix="fp-selftest-") as tmp:
        for i, (name, changes, gone, level, ratings) in enumerate(cases):
            c, got = answers(with_answers(fixed, os.path.join(tmp, str(i)), changes, gone))
            rated(name, c, level, ratings)
        c, got = answers(bank)
        expect("the upgradeable app", got, {"C-UPGRADE": "no", "S-FIXED": "no", "C-ANYONE": "partly", "C-KEY": "no", "C-STOP": "no", "O-FILES": "yes", "O-REPO": "unknown", "P-HIDE": "no",
                                            "P-PUBLISH": "yes", "S-OUTSIDE": "no"})
        rated("the upgradeable app", c, 0, "bad medium transparent bad")
        if c and (not c["upgradeable"] or (got["C-UPGRADE"].get("other") or {}).get("answer") != "yes" or "no promise" not in got["C-UPGRADE"]["other"]["why"] or got["C-UPGRADE"].get("said")):
            bad.append("CROPS: a promise does not make an upgradeable app fixed: the answer stays beside the one of the code, with the reason, and the app stays upgradeable")
        # only a delay in front of every change counts, and only from thirty days on
        for days, answer in ((7, "partly"), (29, "partly"), (30, "yes"), ("30", "no"), (True, "no")):
            c, got = answers(with_answers(bank, os.path.join(tmp, f"days-{days}-{type(days).__name__}"), {"C-UPGRADE": {"days": days, "why": "The timelock of the self-test holds the only key.", "lines": ["src/Bank.sol:1"]}}))
            expect(f"an upgrade that waits {days!r} days", got, {"C-UPGRADE": answer, "S-FIXED": answer})
        # and only with the line that shows what enforces it: a number nobody can check is one more promise
        c, got = answers(with_answers(bank, os.path.join(tmp, "days-said"), {"C-UPGRADE": {"days": 45, "why": "The timelock of the self-test holds the only key."}}))
        expect("a wait of 45 days with no line that shows it", got, {"C-UPGRADE": "no", "S-FIXED": "no"})
        if "45 days" not in (got["C-UPGRADE"].get("other") or {}).get("why", ""):
            bad.append("CROPS: a wait nobody can read in the project stays beside the answer of the code, with the reason")
    with tempfile.TemporaryDirectory(prefix="fp-selftest-") as tmp:
        def put(rel, text):
            os.makedirs(os.path.dirname(os.path.join(tmp, rel)), exist_ok=True)
            with open(os.path.join(tmp, rel), "w", encoding="utf-8") as fh:
                fh.write(text)
        put("src/Pot.sol", CLONE)
        c, got = answers(tmp)
        expect("a contract written for a proxy, with no proxy in sight", got, {"C-UPGRADE": "unknown", "O-LICENCE": "no",
                                                                                        "C-OUT": "no"})   # money in, no way out
        # what the scan left open is decided by whoever read the code, and says which lines that was
        for told, answer in (({}, "unknown"), ({"lines": ["src/Pot.sol:900"]}, "unknown"), ({"lines": ["src/Pot.sol:1"]}, "yes")):
            put(".forkproof/dependencies.json", json.dumps({"crops": {"C-UPGRADE": dict(told, answer="yes", why="It is meant for a plain clone, and a clone cannot be pointed elsewhere.")}}))
            expect(f"a yes where the scan decided nothing, with {told or 'no line'}", answers(tmp)[1], {"C-UPGRADE": answer})
        os.remove(os.path.join(tmp, ".forkproof", "dependencies.json"))
        put("script/Deploy.s.sol", "// new TransparentUpgradeableProxy(address(pot), admin, data)\n")
        expect("the same contract, with a proxy named in a comment only", answers(tmp)[1], {"C-UPGRADE": "unknown"})
        put("script/Deploy.s.sol", "contract Deploy { function run() external { new TransparentUpgradeableProxy(pot, admin, data); } }\n")
        put("LICENSE", "Business Source License 1.1\n")
        c, got = answers(tmp)
        expect("the same contract, with a proxy in its deploy script", got, {"C-UPGRADE": "no", "O-LICENCE": "yes", "O-REPO": "unknown"})   # a licence that converts is no fault of the code
        put("LICENSE", "MIT License\n")
        expect("an open licence", answers(tmp)[1], {"O-LICENCE": "yes"})
    for spdx, want in (("MIT", True), ("MIT OR BUSL-1.1", True), ("MIT AND BUSL-1.1", False), ("GPL-2.0-or-later WITH Classpath-exception-2.0", True), ("CC0-1.0", False),
                       ("BUSL-1.1", False), ("AGPL-3.0-only", True), ("", False)):
        if crops.open_licence(spdx) != want:
            bad.append(f"CROPS: `{spdx}` must read as {'open source' if want else 'not open source'}")
    if len(bad) == before:
        print("ok    the CROPS level goes from 0 to 4 as it must: each of the four rated from the code and the answers")


def websites(bad):
    """7. The website of a small app: what is written, what is refused, and what a change does to it."""
    if not shutil.which("git"):
        print("skip  the website was not tried: git is not installed")
        return
    before = len(bad)
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(os.path.realpath(tmp), "shield")
        shutil.copytree(os.path.join(APP, "selftest", "crops", "fixed"), root)
        out, project = os.path.join(root, "forkproof"), None

        def put(rel, text):
            os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
            with open(os.path.join(root, rel), "w", encoding="utf-8") as fh:
                fh.write(text)

        def make(publish_open=False, to=out):
            """(what it wrote, "") or (None, why it refused)."""
            try:
                return website.build(compiler.Project(root), to, argparse.Namespace(publish_open=publish_open, workflow=False)), ""
            except SystemExit as e:
                return None, str(e)

        def must(true, words):
            if not true:
                bad.append("the website: " + words)

        update.git(root, "init", "--quiet")
        update.git(root, "remote", "add", "origin", "https://github.com/Somebody/Shield.git")
        put("README.md", "# Shield\n")
        shutil.copyfile(os.path.join(root, "src", "Shield.sol"), os.path.join(root, "src", "Draft.sol"))
        put(".gitignore", "src/Draft.sol\n")
        done, why = make()
        must(not done and "src/Draft.sol" in why and not os.path.exists(out), f"it must refuse a source file git ignores, and it said `{why}`")
        os.remove(os.path.join(root, "src", "Draft.sol"))
        put("audit/FINDINGS.md", "# Findings\n\n## Open\n\n### F-1. Anybody can take the pool\n\n**Severity:** high\n")
        done, why = make()
        must(not done and "F-1" in why and not os.path.exists(out), f"it must refuse while a finding is open, and it said `{why}`")
        done, why = make(publish_open=True)
        must(done and "F-1" in (read(os.path.join(out, "data", "site.js")) or ""), f"with --publish-open it must be written and name the open finding: `{why}`")
        put("audit/FINDINGS.md", "# Findings\n\n## Open\n\nNothing is open.\n\n## Closed\n\n### F-2. The last note is worth less\n\n**State:** ACCEPTED (low): \"we keep it, the loss is one unit\"\n")
        done, why = make()
        said = json.loads(re.search(r"FORKPROOF\.about=(\{.*\});", read(os.path.join(out, "data", "site.js")) or "FORKPROOF.about={};").group(1))
        must(done and "F-2" in " ".join(said.get("kept") or []) and not said.get("open"), f"a finding the project accepted must be named on the first page, and the page says {said.get('kept')}: `{why}`")
        put("audit/FINDINGS.md", "# Findings\n\n## Open\n\nNothing is open.\n")
        put("forkproof/CNAME", "shield.example\n")                  # a file of the builder's own, kept at every renewal
        done, why = make()
        must(done, f"it was not written: `{why}`")
        if done:
            text = {n: read(os.path.join(out, n)) or "" for n in json.loads(read(os.path.join(out, website.KEPT)))["files"]}
            names = json.loads(re.search(r"FORKPROOF\.map=(\{.*\});", text["data/site.js"]).group(1))
            must(done["url"] == "https://somebody.github.io/Shield/forkproof/", f"its address reads {done['url']}")
            must(all(f"data/{n}.js" in text for n in names.values()) and "file:src/Shield.sol" in names and "doc:README.md" in names, "a page it names has no file")
            must(not any(k.startswith("doc:forkproof") for k in names), "it lists its own files as documents of the project")
            must(not re.search(r'(?:src|href)="(?:/|https?:)', text["index.html"]), "its first page loads something from outside its folder")
            must(not any(root in t or tmp in t for t in text.values()), "it carries the address of a folder of this computer")
            must("F-1" not in text["data/site.js"] and os.path.isfile(os.path.join(out, "CNAME")), "a renewal must take the closed finding off and keep the builder's own file")
            project = compiler.Project(root)
            must(docs.websites(project) == ["forkproof"] and not website.out_of_date(project, out), "it is out of date right after it was made")
            put("src/Shield.sol", read(os.path.join(root, "src", "Shield.sol")) + "\n// changed\n")
            must(any("src/Shield.sol" in line for line in website.out_of_date(project, out)), "a change of the code must make it out of date")
        put("docs/mine.html", "<p>mine</p>\n")
        done, why = make(to=os.path.join(root, "docs"))
        must(not done and "did not write" in why, "it must refuse a folder that holds somebody else's files")
    if len(bad) == before:
        print("ok    the review becomes a website: what git ignores and what is open stay out, and a change makes it out of date")


def updates(bad):
    """9. A small repository with two versions of the skill, a clone of it, two copies and a project."""
    if not shutil.which("git"):
        print("skip  updating was not tried: git is not installed. Without it, update by downloading the folder again")
        return
    before, said = len(bad), []

    def put(root, files):
        for rel, text in files.items():
            p = os.path.join(root, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(text)

    def version(n, sev, level, kit, extra=()):
        at = update.INSIDE + "/"
        return dict({at + "SKILL.md": f'---\nname: x\nmetadata:\n  version: "{n}"\n---\n', at + "assets/project/test/kit/Kit.sol": kit,
                     at + "assets/project/rules/a.md": "a rule\n", at + "assets/project/rules/b.md": "b rule\n",
                     at + "app/knowledge/checks.json": json.dumps({"rules": [{"id": "OLD-1", "title": "An old check", "sev": sev}] + list(extra)}),
                     at + "data/roadmap/eips.json": json.dumps({"rows": [{"fork": "Next", "eip": 9999, "title": "A change", "level": level}]}),
                     ".claude-plugin/marketplace.json": json.dumps({"name": update.MARKET}),
                     "CHANGELOG.md": "# What changed\n\n" + ("## 1.1.0 (day two)\n\n- A line for people.\n\n" if n == "1.1.0" else "") + "## 1.0.0 (day one)\n\n- The first.\n"})

    def commit(root, words):
        update.git(root, "add", "-A")
        update.git(root, "-c", "user.name=self-test", "-c", "user.email=self-test@invalid", "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", words)

    def told(*a, **kw):
        said.clear()
        return update.run(*a, say=lambda x="": said.append(x), **kw), "\n".join(said)

    with tempfile.TemporaryDirectory(prefix="fp-selftest-") as tmp:
        tmp = os.path.realpath(tmp)
        far, near, home, app = (os.path.join(tmp, x) for x in ("far", "near", "home", "app"))
        put(far, version("1.0.0", "look", "candidate", "kit one\n"))
        update.git(None, "init", "--quiet", far)
        commit(far, "one")
        update.git(None, "clone", "--quiet", far, near)
        skill = os.path.join(near, *update.INSIDE.split("/"))
        clean, touched = (os.path.join(home, t, "skills", update.NAME) for t in (".agents", ".claude"))
        shutil.copytree(skill, clean)
        shutil.copytree(skill, touched)
        put(touched, {"SKILL.md": "mine\n"})
        put(app, {"test/kit/Kit.sol": "kit one\n", ".claude/rules/fp-a.md": "a rule\n", ".claude/rules/fp-b.md": "my own b\n"})
        out, text = told(skill, home=home, project=app)
        if out["new"] or "newest version" not in text:
            bad.append("update.py: a copy of the newest version was called old")
        put(far, version("1.1.0", "fail", "scheduled", "kit two\n", [{"id": "NEW-1", "title": "A new check", "sev": "look"}]))
        commit(far, "two")

        def state():
            return {p: read(os.path.join(tmp, p)) for p in ("near/" + update.INSIDE + "/SKILL.md", "home/.agents/skills/forkproof/SKILL.md",
                    "home/.claude/skills/forkproof/SKILL.md", "app/test/kit/Kit.sol", "app/.claude/rules/fp-b.md")}
        first = state()
        out, text = told(skill, home=home, project=app)
        for part in ("A line for people.", "new: `NEW-1`", "(was look, is fail)", "EIP-9999 A change (Next): candidate -> scheduled", "test/kit/Kit.sol"):
            if part not in text:
                bad.append(f"update.py does not say `{part}` of a version that changed it")
        if not out["new"] or out["replaced"] or state() != first:
            bad.append("update.py without --apply must only say what changed, and it replaced something")
        out, text = told(clean, source=far, home=home)               # the same question, asked from an installed copy
        if not out["new"] or "A line for people." not in text or state() != first:
            bad.append("update.py, run from an installed copy, does not say what changed")
        npm = os.path.join(tmp, "npm", "node_modules", update.NAME, "skills", update.NAME)       # the newest one, as npx brings it
        shutil.copytree(os.path.join(far, *update.INSIDE.split("/")), npm)
        out, text = told(npm, source=far, home=home)
        if not out["new"] or "A line for people." not in text or "came from npm" in text or state() != first:
            bad.append("update.py, run by npx, does not say what changed since the copy that is installed")
        out, text = told(skill, home=home, project=app, apply=True)
        now = state()
        renewed = ["1.1.0" in now["near/" + update.INSIDE + "/SKILL.md"], "1.1.0" in now["home/.agents/skills/forkproof/SKILL.md"], now["app/test/kit/Kit.sol"] == "kit two\n"]
        if not all(renewed):
            bad.append(f"update.py --apply left an old version where nobody had changed anything (repository, copy, test kit: {renewed})")
        if now["home/.claude/skills/forkproof/SKILL.md"] != "mine\n" or now["app/.claude/rules/fp-b.md"] != "my own b\n" or len(out["left"]) != 2:
            bad.append("update.py --apply replaced a file somebody had changed, or did not name it")
        for m in re.finditer(r"the old copy is in (\S+)\)", text):          # what this test made, and nothing else
            shutil.rmtree(os.path.dirname(m.group(1)), ignore_errors=True)
        out, text = told(skill, home=home, project=app)
        if out["new"] or out["replaced"]:
            bad.append("update.py finds something new right after an update")
    if len(bad) == before:
        print("ok    an update says what changed, renews what nobody changed, and leaves what somebody changed")


def expiry(bad):
    """11. How far the contracts are shown to hold, on rows made up for it."""
    know = json.loads(read(roadmap.KNOW))
    keys = [f["key"] for f in know["forks"]]
    names = list(dict.fromkeys(f.get("gate", f["key"]) for f in know["forks"]))

    def walk(change=None, weak=(), hits=()):
        rows = [{"i": i, "fork": k, "eip": 9000 + i, "state": "answered", "breaks": False, "note": "", "firm": "scheduled", "mech": ["m"]} for i, k in enumerate(keys)]
        for k, v in (change or {}).items():
            rows[keys.index(k)].update(v)
        points = [{"title": "a weak point", "state": "check", "eips": [9000 + keys.index(k)]} for k in weak]
        h = roadmap.horizon(know, rows, [{"id": "m", "hits": [x["key"] for x in hits]}], {"points": points}, list(hits))
        return h["until"], h["expiry"], h["ready"]

    before, gate = len(bad), {f["key"]: f.get("gate", f["key"]) for f in know["forks"]}
    cases = [("every change answered", {}, (names[-1], None, True)),
             ("nothing of the first one answered", {"change": {keys[0]: {"state": "owed"}}}, (None, names[0], False)),
             ("J* not answered", {"change": {"J*": {"state": "owed", "firm": "candidate"}}}, ("I*", "J*", False)),
             ("a change the scan finds nothing for", {"change": {"J*": {"state": "untouched"}}}, (names[-1], None, True)),
             ("a change that breaks the contract", {"change": {"Hegota": {"breaks": True}}}, (gate["Glamsterdam"], gate["Hegota"], False)),
             ("a point the project still has to check", {"weak": ["K*"]}, ("J*", "K*", False)),
             ("a broken rule with no answer", {"hits": [{"key": "R|f", "rule": "GAS-1", "sev": "fail", "answer": None}]}, (None, names[0], False))]
    for what, kw, want in cases:
        got = walk(**kw)
        if got != want:
            bad.append(f"the expiry date, {what}: {got}, and it must be {want}")
    if len(bad) == before:
        print("ok    the expiry date is the first upgrade that is not answered, and none is left when every one is")


def imports(bad):
    """12. Another project's review: its link, what is refused, and that no text of it can become part of a page."""
    before, real = len(bad), others._get
    links = {"https://github.com/a/b": ("a", "b", "HEAD", ""), "a/b": ("a", "b", "HEAD", ""), "github.com/a/b.git": ("a", "b", "HEAD", ""),
             "https://github.com/a/b/tree/v2/apps/vault": ("a", "b", "v2", "apps/vault"), "https://github.com/a/b/blob/main/forkproof/index.html": ("a", "b", "main", "forkproof"),
             "https://example.com/a/b": None, "https://github.com.example.com/a/b": None, "a/..": None, "a/b/tree/x/../../c": None, "": None}
    for link, want in links.items():
        try:
            got = others.place(link)
        except others.Refused:
            got = None
        if got != want:
            bad.append(f"the link `{link}` is read as {got}, and it must be {want}")
    empty = {k: t() for k, t in others.NEEDS.items()}
    good = {**empty, "ok": True, "version": "1", "index": {"project": {"name": '<img src=x onerror="alert(1)">'}}}
    put = 'FORKPROOF.put("index",%s);'
    files = {"site.json": json.dumps({"standard": others.STANDARD, "files": []}), "data/index.js": put % json.dumps(good),
             "data/site.js": 'FORKPROOF.about={"made":"2026-01-01"};\nFORKPROOF.map={"file:src/A.sol":"file-0"};\n',
             "data/file-0.js": 'FORKPROOF.put("file-0",{"text":"contract A {}"});'}

    def bring(change=None):
        """(the app that read it, its id) or (None, why it was refused)."""
        there = {**files, **(change or {})}
        others._get = lambda path, most: (lambda t: None if t is None else t.encode("utf-8"))(there.get(path.split("/HEAD/forkproof/", 1)[-1]))
        app = others.Others()
        try:
            return app, app.bring("https://github.com/a/b")["id"]
        except others.Refused as e:
            return None, str(e)

    try:
        app, oid = bring()
        if not app:
            bad.append(f"a published review was not read: {oid}")
        else:
            page = app.index(oid).decode("utf-8")
            if "<" in page or 'x onerror=\\"' in page:
                bad.append("a text of an imported review keeps the characters that make a page's markup")
            if app.part(oid, "file", "src/A.sol").get("text") != "contract A {}" or app.part(oid, "file", "../secret").get("ok"):
                bad.append("a source file of an imported review is read wrong, or one it does not name is read")
        for what, change in (("with no folder forkproof/", {"site.json": None}), ("of a newer standard", {"site.json": json.dumps({"standard": others.STANDARD + 1, "files": []})}),
                             ("with a script in place of the data", {"data/index.js": "alert(1);" + files["data/index.js"]}),
                             ("with a script after the data", {"data/index.js": files["data/index.js"] + "alert(1);"}),
                             ("with half of its data", {"data/index.js": put % json.dumps({"ok": True})}), ("with a file missing", {"data/site.js": None})):
            app, why = bring(change)
            if app:
                bad.append(f"a review {what} was accepted")
    finally:
        others._get = real
    if len(bad) == before:
        print("ok    another project's review is read from its link and never run; a wrong link, shape or standard is refused")


def gas_rules(bad):
    """15. Only a figure measured under Glamsterdam's rules is shown, and it is never mixed with an older one."""
    before = len(bad)
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(os.path.realpath(tmp), "shield")
        shutil.copytree(os.path.join(APP, "selftest", "crops", "fixed"), root)
        folder, project = os.path.join(root, "audit", "gas"), compiler.Project(root)
        os.makedirs(folder)
        index = indexer.build(project, with_tests=False)
        name = next(index["functions"][str(i)]["name"] for i in index["entryPoints"] if index["functions"][str(i)]["mutating"] and index["functions"][str(i)]["name"])

        def shown(rules, state):
            """(the figure on the page, whether the page says the ledger is old, whether step 8 of the plan may be done)."""
            for file, text in (("ledger.txt", f"GAS|G1|{name}, first time|50000|{state}|0|{50000 + state}\n"),
                               ("measured.json", json.dumps({"ledger": {rules: {"at": "2026-01-01"}}} if rules else {}))):
                with open(os.path.join(folder, file), "w", encoding="utf-8") as fh:
                    fh.write(text)
            G = gas.run(index, project)
            row = next(f for f in G["functions"] if f["name"] == name)
            return (row["now"].get(gas.RULES) or {}).get("paid"), G["oldRules"], gas.measured_under(project) == gas.RULES

        for what, args, want in (("measured under osaka", ("osaka", 0), (None, True, False)), ("measured under amsterdam", ("amsterdam", 97920), (147920, False, True)),
                                 ("with no note of its rules and no state gas", ("", 0), (None, True, False)), ("with no note of its rules and state gas", ("", 97920), (147920, False, True))):
            got = shown(*args)
            if got != want:
                bad.append(f"a gas ledger {what}: the page shows {got}, and it must be {want}")
    if len(bad) == before:
        print("ok    only gas measured under Glamsterdam's rules is shown; an older ledger is named as old")


def one_name_each(bad):
    """13. The pages' scripts share one space of names: the second declaration of a name stops the whole page."""
    seen, web = {}, os.path.join(APP, "web")
    for name in sorted(os.listdir(web)):
        if name.endswith(".js"):
            for m in re.finditer(r"^(?:async\s+)?(?:function\*?|const|let|class)\s+([A-Za-z_$][\w$]*)", read(os.path.join(web, name)), re.M):
                seen.setdefault(m.group(1), []).append(name)
    twice = {n: at for n, at in seen.items() if len(at) > 1}
    for n, at in twice.items():
        bad.append(f"app/web: `{n}` is declared in {' and in '.join(at)}")
    if not twice:
        print(f"ok    {len(seen)} names of the app's pages, each declared once")


def same_version(bad):
    """10. The version is written in the header of SKILL.md, and the repository repeats it for each place that lists the
    skill. The npm command must name scripts that exist."""
    root = os.path.dirname(os.path.dirname(SKILL))
    plugin, log = read(os.path.join(root, ".claude-plugin", "plugin.json")), read(os.path.join(root, "CHANGELOG.md"))
    if plugin is None or log is None:
        return                                                  # a copy of the skill's folder alone
    first = re.search(r"(?m)^## (\S+)", log)
    have = {"the header of SKILL.md": update.version_of(read(os.path.join(SKILL, "SKILL.md"))),
            ".claude-plugin/plugin.json": json.loads(plugin).get("version"), "the top of CHANGELOG.md": first.group(1) if first else None}
    for name in ("package.json", "plugin.json", "gemini-extension.json"):
        text = read(os.path.join(root, name))
        if text is not None:                                    # the npm package leaves some of them out
            have[name] = json.loads(text).get("version")
    command = read(os.path.join(root, "bin", "forkproof.mjs"))
    for script in re.findall(r'\["(\w+\.py)"', command or ""):
        if not os.path.isfile(os.path.join(SKILL, "scripts", script)):
            bad.append(f"bin/forkproof.mjs runs {script}, which does not exist")
    if len(set(have.values())) != 1:
        bad.append("the version is not the same everywhere: " + ", ".join(f"{k} says {v}" for k, v in have.items()))
    else:
        print(f"ok    version {serve.VERSION} in every place that states it")


def npm_add(bad):
    """10b. `npx forkproof add`: it writes nothing without a yes, changes no contract, and finds contracts in a subfolder."""
    root = os.path.dirname(os.path.dirname(SKILL))
    command, node = os.path.join(root, "bin", "forkproof.mjs"), shutil.which("node")
    if not os.path.isfile(command) or not node:
        return                                                  # a copy of the skill's folder alone, or a machine without Node
    with tempfile.TemporaryDirectory() as tmp:
        app = os.path.join(tmp, "packages", "contracts")
        code = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.20;\ncontract Mine { uint256 public a; }\n"
        for rel, text in (("foundry.toml", "[profile.default]\nsrc = 'src'\n"), ("src/Mine.sol", code)):
            os.makedirs(os.path.dirname(os.path.join(app, rel)), exist_ok=True)
            with open(os.path.join(app, rel), "w", encoding="utf-8") as fh:
                fh.write(text)

        def add(*more):
            p = subprocess.run([node, command, "add", *more, "--no-skill", "--no-audit", "--no-app"], cwd=tmp, stdin=subprocess.DEVNULL,
                               capture_output=True, text=True, timeout=60)
            return p.returncode, p.stdout + p.stderr
        first, asked, said = add(), add("packages/contracts"), None
        untouched = sorted(os.listdir(app)) == ["foundry.toml", "src"]
        said = add("packages/contracts", "--yes")
        if "add packages/contracts" not in first[1].replace(os.sep, "/"):
            bad.append("`forkproof add` at the top of a repository does not name packages/contracts, where the contracts are")
        if asked[0] == 0 or not untouched:
            bad.append("`forkproof add` wrote into a project before anybody said yes")
        if said[0] != 0 or not os.path.isfile(os.path.join(app, "scripts", "check.sh")) or read(os.path.join(app, "src", "Mine.sol")) != code:
            bad.append("`forkproof add --yes` did not set the project up, or it changed a contract: " + said[1][-300:])
    print("ok    `forkproof add` asks first, sets a project up, and leaves its contracts as they are")


def own_documents(bad):
    """16. A project that keeps its own documents, ids and registry is read where it says, and the readers of the files it
    writes by hand keep what they must. Nothing here compiles."""
    import claims_map
    import marks
    import tests_list
    import tour
    scripts = os.path.join(SKILL, "scripts")
    sys.path.insert(0, scripts)
    import review
    before = len(bad)
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(os.path.realpath(tmp), "own")
        os.makedirs(os.path.join(root, ".forkproof"))
        os.makedirs(os.path.join(root, "docs"))
        with open(os.path.join(root, "docs", "eips.json"), "w", encoding="utf-8") as fh:
            fh.write("{}")
        cfg = {"documents": {"security": "docs/REVIEW.md", "findings": "../outside.md", "firms": "docs/firms"},
               "ids": {"finding": "BUG"}, "registry": "docs/eips.json"}
        with open(os.path.join(root, ".forkproof", "config.json"), "w", encoding="utf-8") as fh:
            json.dump(cfg, fh)
        project = compiler.Project(root)
        if project.doc("security") != "docs/REVIEW.md" or project.doc("firms") != "docs/firms":
            bad.append("a document the project names in its settings is not read where it says")
        if project.doc("findings") != "audit/FINDINGS.md":
            bad.append("a document path that leaves the project must not be taken")
        if project.doc("why") != "audit/WHY.md" or project.finding != "BUG":
            bad.append("a document the settings do not name keeps the standard's path, and `ids.finding` gives the findings' prefix")
        if roadmap.registry_path(project) != os.path.join(root, "docs", "eips.json"):
            bad.append("the registry the project names in its settings is not the one that is read")
        os.remove(os.path.join(root, "docs", "eips.json"))
        if roadmap.registry_path(project) != roadmap.REGISTRY:
            bad.append("a registry file that is not there must leave the skill's own registry in place")
        # the reader's marks: written, read again, and removed when they say nothing
        key = "fn:Vault.deposit(uint256,address)"
        got = marks.write(project, {"key": key, "state": "question", "note": "why twice?"})
        if (got.get("mark") or {}).get("state") != "question" or key not in (marks.read(project).get("marks") or {}):
            bad.append("a mark that was written is not read again")
        marks.write(project, {"key": key, "state": "", "note": ""})
        if key in (marks.read(project).get("marks") or {}):
            bad.append("a mark with neither a state nor a note must be removed")
        # the log of the gas tests the project names itself: its word, its columns, the slots under a row
        cols = ["regular", "state", "refund", "paid", "run", "cold", "changed", "created", "cleared"]
        log = ("  MEASURED|G1 deposit, new holder|50000|97920|0|147920|29000|2|1|1|0\n      + Vault 0x01\n"
               "MEASURED|G2|withdraw, a part|40000|0|4800|35200|19000|1|2|0|1\nMEASURED|not a row|12|x\nGAS|G9|other shape|1|2|0|3\n")
        with open(os.path.join(root, "docs", "raw.txt"), "w", encoding="utf-8") as fh:
            fh.write(log)
        for file, want in (("docs/raw.txt", 2), ("../raw.txt", 0)):
            project.config = dict(cfg, gasLedger={"file": file, "line": "MEASURED", "columns": cols})
            rows = (gas.shown(project)[0].get(gas.RULES) or [])
            if len(rows) != want:
                bad.append(f"a gas log the project names ({file}) must give {want} rows and gave {len(rows)}")
            elif rows and (rows[0] != {"id": "G1", "what": "deposit, new holder", "regular": 50000, "state": 97920, "refund": 0, "paid": 147920,
                                       "cold": 2, "changed": 1, "created": 1, "cleared": 0, "slots": [["Vault", "0x01"]]}
                           or (rows[1]["id"], rows[1]["what"], rows[1]["cleared"]) != ("G2", "withdraw, a part", 1) or "docs/raw.txt" not in gas.files(project)):
                bad.append(f"a row of the gas log the project names is read wrongly: {rows}")
        project.config = dict(cfg, gasLedger={"file": "docs/raw.txt", "line": "measured", "columns": cols})
        if gas.own(project) or gas.own(compiler.Project(root)):
            bad.append("a gas log is taken only with a word of capital letters, and only when the settings name one")
    # a sentence ends after a possessive and after a single small letter; an initial and `e.g.` end nothing
    cut = claims_map.sentences("The rest is the team's. Every unit is paid on side a. It is never B. Smith's, e.g. Never his.")
    if cut != ["The rest is the team's.", "Every unit is paid on side a.", "It is never B. Smith's, e.g. Never his."]:
        bad.append(f"the sentences of a comment are cut wrongly: {cut}")
    # the map of a project that generates its entries says so, and names the command
    head = "\n".join(claims_map.render([], [], "python3 scripts/claims.py").split("\n")[:6]) if isinstance(claims_map.render([], [], "x"), str) else "\n".join(claims_map.render([], [], "python3 scripts/claims.py")[:6])
    if "python3 scripts/claims.py" not in head or "Edit neither file" not in head:
        bad.append("a claims map whose entries a project's own command writes must name that command and say that neither file is edited")
    # the part of the tests list a project wrote by hand
    text = "# Tests\n" + tests_list.KEPT_OPEN + "\n\nOur own head.\n\n" + tests_list.KEPT_CLOSE + "\n## generated\n"
    if tests_list.kept_of(text) != "\nOur own head.\n".strip("\n") or tests_list.kept_of("# Tests\n" + tests_list.KEPT_OPEN + "\nno end"):
        bad.append("the part of the tests list written by hand is not kept as it stands, or a part without its end is taken")
    # a place of the audit checks is named by its function, its contract or its key
    hits = [{"rule": "MATH-3", "short": "Bank.pay", "contract": "Bank", "key": "MATH-3|Bank.pay(uint256)"},
            {"rule": "MATH-3", "short": "Bank.payAll", "contract": "Bank", "key": "MATH-3|Bank.payAll()"}]
    if [h["short"] for h in review.places(hits, "MATH-3", "Bank.pay")] != ["Bank.pay"] or len(review.places(hits, "MATH-3", "Bank")) != 2 \
            or len(review.places(hits, "MATH-3", "MATH-3|Bank.payAll()")) != 1 or review.places(hits, "RE-1", "Bank.pay"):
        bad.append("a place of the audit checks is not found by its function, its contract and its key alone")
    # the guided tour of the example names only code that exists, and a wrong name is reported
    ex = compiler.Project(os.path.join(os.path.dirname(os.path.dirname(SKILL)), "examples", "vault"))
    if os.path.isfile(tour.path(ex)):
        steps = tour.parse(tour._read(ex))
        if not steps or not isinstance(steps, (list, dict)):
            bad.append("the example's guided tour has no step")
        rows = gas.table(read(os.path.join(ex.root, "audit", "GAS-COSTS.md")) or "")
        if len(rows) != 26:
            bad.append(f"the gas tables of the example's audit/GAS-COSTS.md must give 26 rows and gave {len(rows)}")
    if len(bad) == before:
        print("ok    a project's own documents, ids and registry are read where it says; marks, the tour, the hand-kept list and the sentences hold")


def main():
    bad = []
    os.environ["FORKPROOF_CACHE"] = "off"                       # nothing of the fixtures is kept; case 17 names a folder of its own
    project = compiler.Project(os.path.join(APP, "selftest"))

    # 1 and 2
    index = indexer.build(project, with_tests=False)
    if not index.get("ok"):
        print("FAIL  no Solidity compiler could read the fixture:")
        for e in index.get("errors", [])[:6]:
            print("      " + str(e).split("\n")[0])
        if shutil.which("forge"):
            print("      Foundry is here and has no compiler yet: it downloads one when it first needs it. Connect to the")
            print("      internet, or put a solc 0.8.24 or newer on the PATH, then run this again")
        else:
            print("      install Foundry (https://getfoundry.sh) or put a solc 0.8.24 or newer on the PATH, then run this again")
        sys.exit(1)
    print(f"ok    the fixture compiles ({index['how']})")
    C = checks.run(index, project)
    rules = [r["id"] for r in C["rules"]]
    fired = {}
    for h in C["hits"]:
        fired.setdefault(h["rule"], set()).add(h["short"].split(".")[-1] if h["short"] else None)
    # a check that must stay silent: `msg.sender == tx.origin` names no role, so the function is open and no key
    by_fn = {r_["short"]: r_ for r_ in index["functions"].values() if r_["where"] == "src"}
    if not by_fn.get("Smells.noContracts", {}).get("guard", {}).get("open", False):
        bad.append("`msg.sender == tx.origin` is read as a role: Smells.noContracts must be open to anyone")
    if not by_fn.get("Smells.namesNobody", {}).get("guard", {}).get("open", False):
        bad.append("a comparison that refuses nobody is read as a role: Smells.namesNobody must be open to anyone")
    if not by_fn.get("Smells.refusesOne", {}).get("guard", {}).get("open", False):
        bad.append("an address that is refused is read as the one that may call: Smells.refusesOne must be open to anyone")
    if [b["to"] for b in by_fn.get("Smells.ownerSaidTwice", {}).get("guard", {}).get("by", [])] != ["owner"]:
        bad.append("Smells.ownerSaidTwice must be closed to everybody but the owner")
    if sorted(by_fn.get("Smells.throughReferences", {}).get("reach", {}).get("writes", [])) != ["slips.amount", "slips.at"]:
        bad.append("a write through a storage reference must name the state variable behind it (Smells.throughReferences)")
    if [b["to"] for b in by_fn.get("Smells.onlyItself", {}).get("guard", {}).get("by", [])] != ["address(this)"]:
        bad.append("Smells.onlyItself must be closed to everybody but the contract itself")
    if "noContracts" not in fired.get("ID-1", set()):
        bad.append("the check ID-1 did not fire on `msg.sender == tx.origin` (Smells.noContracts)")
    # ACC-1 by what a function does, not by its name: `takesRole` hands the owner's place to anyone, `setsOnce` does not
    if "takesRole" not in fired.get("ACC-1", set()):
        bad.append("the check ACC-1 did not fire on an owner anyone can replace (Smells.takesRole)")
    if "setsOnce" in fired.get("ACC-1", set()):
        bad.append("the check ACC-1 fired on a role that is set once (Smells.setsOnce)")
    for rule, name in SILENT.items():
        if name in fired.get(rule, set()):
            bad.append(f"the check {rule} fired on Smells.{name}, which does it right")
    limits = [h["msgs"] for h in C["hits"] if h["rule"] == "ACC-6"]
    if len(limits) != 1 or "MAX_CUT" not in str(limits):
        bad.append(f"the check ACC-6 must name `MAX_CUT` and nothing else, and named {limits}")
    if "paysUnlocked" not in fired.get("RE-1", set()):
        bad.append("the check RE-1 did not follow a call out made in another function (Smells.paysUnlocked)")
    if not by_fn.get("Smells.leaves", {}).get("guard", {}).get("open", False) or not by_fn.get("Smells.leaves", {}).get("guard", {}).get("own"):
        bad.append("the person an entry belongs to is read as a role: Smells.leaves must be open to anyone, for their own entry")
    skipped = []
    p2 = compiler.Project(os.path.join(APP, "selftest", "transient"))
    index2 = indexer.build(p2, with_tests=False)
    if index2.get("ok"):
        p2.solc_version, p2.profile = "0.8.30", {"via_ir": "true"}
        for h in checks.run(index2, p2)["hits"]:
            fired.setdefault(h["rule"], set()).add(h["short"].split(".")[-1] if h["short"] else None)
        p2.solc_version = "0.8.34"
        if any(h["rule"] == "COMP-1" for h in checks.run(index2, p2)["hits"]):
            bad.append("the check COMP-1 fires for solc 0.8.34, which has the fix")
    else:
        skipped = sorted(OWN_FIXTURE)
        print("skip  COMP-1 was not exercised: its fixture needs solc 0.8.28 or newer, and none was found")
    for r in rules:
        if r in NOT_EXERCISED or r in skipped:
            continue
        if r in OWN_FIXTURE:
            if OWN_FIXTURE[r] not in fired.get(r, set()):
                bad.append(f"the check {r} did not fire in `{OWN_FIXTURE[r]}` of its own fixture")
            continue
        if r not in EXPECT:
            bad.append(f"the rule {r} has no function in the fixture: add one to app/selftest/src/Smells.sol and to EXPECT")
        elif r not in fired:
            bad.append(f"the check {r} did not fire on the fixture")
        elif EXPECT[r] is not None and EXPECT[r] not in fired[r]:
            bad.append(f"the check {r} fired in {sorted(str(x) for x in fired[r])}, not in `{EXPECT[r]}`")
    for r in list(EXPECT) + list(OWN_FIXTURE):
        if r not in rules:
            bad.append(f"EXPECT names {r}, which is no rule of knowledge/checks.json")
    if not bad:
        print(f"ok    {len(rules) - len(NOT_EXERCISED) - len(skipped)} of {len(rules)} audit checks fire where the fixtures say "
              f"({', '.join(sorted(NOT_EXERCISED))} reads a build and is covered by check_sizes.py)")

    # a project whose files need two compiler versions: each run numbers its files and nodes from zero, and joining the
    # runs must lose no file and give no two nodes one number (`compiler.Project._merge`)
    runs = [{path: (s["id"], s["ast"]) for path, s in pr.compile_ast()[0]["sources"].items()} for pr in (project, p2, project)]
    joined = compiler.Project._merge([r_ for r_ in runs if r_])
    seen, stack = [], [s["ast"] for s in joined.values()]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if "nodeType" in x and isinstance(x.get("id"), int):
                seen.append(x["id"])
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
        else:
            stack.extend(v for v in x if isinstance(v, (dict, list)))
    if set(joined) != {path for r_ in runs for path in r_} or len(seen) != len(set(seen)):
        bad.append("two compiler runs joined into one project lose a file or share a number")
    # the same, as Foundry leaves it on disk: two runs that both compiled one file, of which the artifacts keep ONE tree.
    # Right: the build record of each run holds every tree of that run, and every reference is joined. Dangerous: records
    # with no tree in them leave the second run's reference pointing at nothing, and that is said, never read over
    def unit(name, own, other=None):
        nodes = [{"nodeType": "ContractDefinition", "id": own, "name": name, "src": "0:1:0", "nodes": []}]
        if other is not None:
            nodes.append({"nodeType": "UserDefinedTypeName", "id": own + 1, "referencedDeclaration": other, "src": "0:1:0"})
        return {"nodeType": "SourceUnit", "id": own + 2, "absolutePath": f"src/{name}.sol", "src": "0:1:0", "nodes": nodes}

    runs_on_disk = {"r1": {"src/A.sol": (0, unit("A", 5)), "src/B.sol": (1, unit("B", 10, 5))},
                    "r2": {"src/A.sol": (0, unit("A", 2)), "src/C.sol": (1, unit("C", 7, 2))}}
    for trees in (True, False):
        with tempfile.TemporaryDirectory(prefix="forkproof-") as d:
            built, cache = os.path.join(d, "out"), os.path.join(d, "cache")
            os.makedirs(os.path.join(built, "build-info"))
            os.makedirs(cache)
            arts = {}
            for run, files_ in runs_on_disk.items():
                with open(os.path.join(built, "build-info", run + ".json"), "w", encoding="utf-8") as fh:
                    json.dump(dict({"id": run, "source_id_to_path": {str(i): path for path, (i, _) in files_.items()}},
                                   **({"output": {"sources": {path: {"id": i, "ast": ast} for path, (i, ast) in files_.items()}}} if trees else {})), fh)
                for path, (i, ast) in files_.items():
                    rel = os.path.join(os.path.basename(path), os.path.basename(path)[:-4] + ".json")
                    if rel in arts:
                        continue                         # the artifact of the shared file is written once
                    arts[rel] = {"path": rel, "build_id": run}
                    os.makedirs(os.path.join(built, os.path.dirname(rel)), exist_ok=True)
                    with open(os.path.join(built, rel), "w", encoding="utf-8") as fh:
                        json.dump({"ast": ast}, fh)
            with open(os.path.join(cache, "solidity-files-cache.json"), "w", encoding="utf-8") as fh:
                json.dump({"files": {rel: {"artifacts": {"x": a}} for rel, a in arts.items()}}, fh)
            units_ = project._units(built, cache)
            holes = compiler.Project._unjoined(compiler.Project._merge(units_))
        if trees and (len(units_) != 2 or any("src/A.sol" not in u for u in units_) or holes):
            bad.append(f"two runs that share a file, read from Foundry's build records, are not joined whole: {holes}")
        if not trees and holes != [("src/C.sol", 1)]:
            bad.append(f"a reference that no run's tree holds is not reported: {holes}, and it must name `src/C.sol` once")

    # 3
    n_refs = 0
    for name in ("checks.json", "crops.json", "dependencies.json", "gas.json", "mechanisms.json"):
        path = os.path.join(APP, "knowledge", name)
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as e:
            bad.append(f"knowledge/{name} does not parse: {e}")
            continue
        stack = [data]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                for k, v in x.items():
                    if k in ("ref", "doc") and isinstance(v, str) and v.endswith(".md"):
                        n_refs += 1
                        if not os.path.isfile(os.path.join(SKILL, v.split("#")[0])):
                            bad.append(f"knowledge/{name} names {v}, which does not exist")
                    else:
                        stack.append(v)
            elif isinstance(x, list):
                stack.extend(x)
    try:
        with open(os.path.join(SKILL, "data", "roadmap", "eips.json"), encoding="utf-8") as fh:
            rows = json.load(fh)
        n_rows = len(rows["rows"] if isinstance(rows, dict) else rows)
    except (OSError, ValueError, KeyError) as e:
        bad.append(f"data/roadmap/eips.json does not parse: {e}")
        n_rows = 0
    print(f"ok    the knowledge files parse; {n_refs} references named, {n_rows} rows in the roadmap registry")

    faults = header_faults(read(os.path.join(SKILL, "SKILL.md")) or "", os.path.basename(SKILL))
    bad += faults
    if not faults:
        print("ok    the header of SKILL.md can be read by every agent")

    # 4
    for line in roadmap.self_check():
        bad.append(f"roadmap: {line}")
    D = depend.run(index, project)
    if not D["items"]:
        bad.append("the dependency scan found nothing in a fixture that calls a token and has an owner")
    if not D.get("exits") or not all("needs" in e and "runs" in e for e in D["exits"]) or not D.get("exitsLine"):
        bad.append("the dependency scan lists no entry point that sends value out, in a fixture that pays its owner")
    for rel in ("assets/landmarks/test/Landmarks.t.sol", "assets/landmarks/README.md", "assets/probe/foundry.toml", "assets/probe/src/Shapes.sol", "assets/probe/test/Probe.t.sol", "assets/probe/test/Prices.t.sol",
                "assets/project/test/kit/Kit.sol", "assets/project/test/kit/HostileFeed.sol"):
        if not os.path.isfile(os.path.join(SKILL, rel)):
            bad.append(f"{rel} is missing from this copy of the skill")

    crops_levels(bad)

    # 5
    state = serve.State(project)
    httpd, sandbox = None, False
    for port in range(4790, 4800):
        try:
            httpd = serve.ThreadingHTTPServer(("127.0.0.1", port), serve.handler_for(state, port))
            break
        except PermissionError:
            sandbox = True
            break
        except OSError:
            continue
    if sandbox:
        print("skip  the review app was not tried: this program is not allowed to open a local port here, which an AI's sandbox "
              "often refuses. Everything else works without it. To open the app, run review.py outside the sandbox")
    elif httpd is None:
        bad.append("no free port between 4790 and 4799 to try the server on")
    else:
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/stamp", timeout=20) as r:
                if r.status != 200:
                    bad.append(f"the server answered {r.status} on its own address")
            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/stamp", headers={"Host": "example.invalid"})
            try:
                urllib.request.urlopen(req, timeout=20)
                bad.append("the server answered a request that named another host")
            except urllib.error.HTTPError:
                pass
            print(f"ok    the review app answers on 127.0.0.1:{port} and refuses another host's name")
        except (OSError, urllib.error.URLError) as e:
            bad.append(f"the server did not answer: {e}")
        finally:
            httpd.shutdown()
            httpd.server_close()

    if not sandbox:
        example_gives_way(bad)

    websites(bad)

    # 8
    data = serve.build_all(project, index)
    slots, names = _documents.fill(data, project), sorted(os.listdir(os.path.join(SKILL, "assets", "project", "audit")))
    for name in names:
        try:
            text = _documents.render(read(os.path.join(SKILL, "assets", "project", "audit", name)), slots)
        except KeyError as e:
            bad.append(f"assets/project/audit/{name} has a slot nobody fills: {e}")
            continue
        if re.search(r"\(example\)|\bEXAMPLE\b|\{\{|\bVault\b", text):
            bad.append(f"assets/project/audit/{name} carries an invented row or an empty slot into a project")
    entries = [index["functions"][str(i)]["short"] for i in index["entryPoints"] if index["functions"][str(i)]["where"] == "src"]
    if not entries or any(f"`{e}(" not in slots["entries"] for e in entries):
        bad.append("audit/SECURITY.md is written without one of the project's own entry points")
    else:
        print(f"ok    the audit documents are filled from the project: {len(names)} files, {len(entries)} entry points, nothing invented")

    # 9 and 10
    try:
        updates(bad)
    except update.Trouble as e:
        bad.append(f"updating could not be tried: {e}")
    same_version(bad)
    npm_add(bad)

    # 11, 12, 13 and 15
    expiry(bad)
    imports(bad)
    one_name_each(bad)
    gas_rules(bad)
    own_documents(bad)

    # 16
    _selftest_gas.run(bad)

    # the page Coming forks, and the reader itself (who may call, what is written, which tests reach what)
    _selftest_forks.run(bad)
    _selftest_reader.run(bad)
    _selftest_runs.run(bad)

    # 23: what the reader decides by itself, each rule on a right case and on a dangerous one
    _selftest_decides.run(bad)
    _selftest_checks.run(bad)
    _selftest_sides.run(bad)
    _selftest_belongs.run(bad)

    # 14
    _selftest_gates.run(bad)

    # 17 and 18
    _selftest_versions.run(bad)

    # 19 to 22, and 24
    _selftest_folder.run(bad)
    _selftest_public.run(bad)
    _selftest_map.run(bad)
    _selftest_lists.run(bad)

    if bad:
        for b in bad:
            print("FAIL  " + b)
        sys.exit(1)
    print("self-test passed")


if __name__ == "__main__":
    main()
