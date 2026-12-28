"""The part of `selftest.py` that tries what is kept between two runs, the reading in the background, and the versions.

Everything runs on a small project made here, in a temporary folder, and what is kept goes to a temporary folder too:
the cache of the person's own account is never read and never written by the self-test.
"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile

from _common import SCRIPTS, SKILL, read
import check_docs
import checks
import compiler
import indexer
import init
import kept
import others
import progress
import serve
import version
import versions

HEAD = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.24;\n"
BOX = HEAD + """
/// @title  Box - One Number
/// @notice Anyone writes the number, and reads it.
contract Box {
    uint256 public number;

    /// @notice Write the number.
    function set(uint256 to) external { number = to; }
}
"""
TEST = HEAD + 'import {Box} from "../src/Box.sol";\n' \
              "contract BoxTest { /// @notice BX1: the number is the one written.\n" \
              "    function test_BX1_keepsTheNumber() public { Box b = new Box(); b.set(3); require(b.number() == 3); } }\n"
FILES = {"foundry.toml": '[profile.default]\nsrc = "src"\ntest = "test"\n', "src/Box.sol": BOX, "test/Box.t.sol": TEST}


def _put(root, rel, text):
    os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
    with open(os.path.join(root, rel), "w", encoding="utf-8") as fh:
        fh.write(text)


def _made(tmp, name, config=None):
    """A small project. `config` is its `.forkproof/config.json`, or None for a project the skill never set up."""
    root = os.path.join(tmp, name)
    for rel, text in FILES.items():
        _put(root, rel, text)
    if config is not None:
        _put(root, ".forkproof/config.json", json.dumps(config))
    return root


def _called(main, *argv):
    """(the exit code, what was printed) of a script's `main`, with these arguments."""
    say, args, code = io.StringIO(), sys.argv, 0
    sys.argv = list(argv)
    try:
        with contextlib.redirect_stdout(say), contextlib.redirect_stderr(say):
            code = main() or 0
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1 if e.code else 0
        if isinstance(e.code, str):
            say.write(e.code)
    finally:
        sys.argv = args
    return code, say.getvalue()


def kept_between_runs(bad):
    """17. The index is used again only for exactly the same files, settings and code; the app shows the review of the
    run before under its date while it reads; nothing is kept when the person said so."""
    before, was = len(bad), os.environ.get("FORKPROOF_CACHE")

    def must(true, words):
        if not true:
            bad.append(words)

    with tempfile.TemporaryDirectory(prefix="fp-selftest-") as tmp:
        tmp = os.path.realpath(tmp)
        root, cache = _made(tmp, "box", {"src": "src", "test": "test"}), os.path.join(tmp, "cache")
        project = compiler.Project(root)
        try:
            os.environ["FORKPROOF_CACHE"] = "off"
            must(kept.folder(project) is None and not indexer.build(project, with_tests=False).get("kept") and kept.index_get(project, False) is None
                 and not os.path.exists(cache), "FORKPROOF_CACHE=off must keep nothing")
            os.environ["FORKPROOF_CACHE"] = cache
            first = indexer.build(project, with_tests=False)
            again = indexer.build(project, with_tests=False)
            must(first.get("ok") and not first.get("kept") and again.get("kept"), "an index is not used again for a project of which no file changed")
            same = {k: v for k, v in again.items() if k != "kept"} == json.loads(json.dumps(first))
            must(same, "the index that was kept is not the index that was built")
            must(not os.path.exists(os.path.join(root, ".forkproof", "cache")) and kept.folder(project).startswith(cache + os.sep),
                 "what is kept must be in the cache folder, never in the project")

            def stands():
                return kept.index_get(compiler.Project(root), False) is not None
            _put(root, "src/Box.sol", BOX.replace("number = to;", "number = to + 1;"))
            must(not stands(), "an index is used again after a contract changed")
            _put(root, "src/Box.sol", BOX)
            must(stands(), "an index is not used again once every file holds the same bytes again")
            _put(root, "src/Other.sol", HEAD + "contract Other {}\n")
            must(not stands(), "an index is used again after a new contract was added")
            os.remove(os.path.join(root, "src", "Other.sol"))
            for rel, text in ((".forkproof/runtime-edges.json", '{"edges": []}'), ("remappings.txt", "x/=lib/x/\n")):
                _put(root, rel, text)
                must(not stands(), f"an index is used again after {rel} changed")
                os.remove(os.path.join(root, rel))
            must(stands(), "an index is not used again after the settings came back to what they were")
            mine = kept.skill()
            kept._OWN["skill"] = "another"
            must(not stands() and kept.review_get(project) == (None, 0), "what another code of the skill kept is used")
            kept._OWN["skill"] = mine
            packed = os.path.join(kept.folder(project), "index-src.json.gz")
            with open(packed, "rb") as fh:
                whole = fh.read()
            with open(packed, "wb") as fh:
                fh.write(whole[:-9])
            must(not stands() and indexer.build(compiler.Project(root), with_tests=False).get("ok"), "a kept file that is not whole is read, or stops the reading")

            # the app: the first reading waits; the next start shows the review of before under its date, then the new one
            one = serve.State(compiler.Project(root))
            shown = json.loads(one.payload())
            one._thread.join(60)
            must(shown.get("ok") and "asOf" not in shown and shown["versions"]["app"] == versions.RUNNING and one.status()["reading"] is None
                 and one.status()["stamp"] == one.stamp(), "the first reading of a project is not served whole, as the project of now")
            two = serve.State(compiler.Project(root))
            two.ensure = lambda: None                                   # hold the reading, to see what is shown before it
            two.begin()
            early = json.loads(two._json or b"{}")
            must(early.get("ok") and isinstance(early.get("asOf"), dict) and two._served.startswith("kept:") and early["token"] == two.token,
                 "the review of the run before is not shown at once, or it is shown without the day it is from")
            del two.ensure
            two.ensure()
            two._thread.join(60)
            late, steps = json.loads(two.payload()), {s["id"]: s["state"] for s in two.progress.snapshot()["steps"]}
            must("asOf" not in late and two.status()["stamp"] == two.stamp() and [steps[k] for k in ("compile", "walk", "tests")] == ["skipped"] * 3,
                 "after its reading the app still serves the review of before, or it read again a project of which no source changed")
            # tests that do not compile are left out of a reading: once they are mended, that reading is not used again
            left_out = {"ok": True, "testsOk": False}
            kept.index_put(project, True, left_out, ["src/Box.sol"])
            must(kept.index_get(compiler.Project(root), True) == left_out, "a reading that left the tests out is not kept at all")
            _put(root, "test/Box.t.sol", TEST + "\n")
            must(kept.index_get(compiler.Project(root), True) is None, "the reading of a project whose tests did not compile is used again after they were mended")

            os.environ["FORKPROOF_CACHE"] = "off"
            none = serve.State(compiler.Project(root))
            none.ensure = lambda: None
            none.begin()
            must(none._json == b"", "a review of a run before is shown although nothing is to be kept")
        finally:
            if was is None:
                os.environ.pop("FORKPROOF_CACHE", None)
            else:
                os.environ["FORKPROOF_CACHE"] = was

    # the steps of a reading, as the page that waits draws them
    p = progress.Progress({"compile": 2.0, "walk": 1.0, "tests": 1.0, "review": 1.0, "pack": 1.0})
    must(p.snapshot()["reading"] is False and p.snapshot()["last"] == 6.0, "a reading that has not begun is said to run")
    p.start("first")
    p.step("compile", "one file")
    p.say(None, 1, 4)
    s = p.snapshot()
    must(s["reading"] and s["why"] == "first" and (s["steps"][0]["state"], s["steps"][0]["done"], s["steps"][0]["of"]) == ("now", 1, 4) and 0 < s["share"] < 1
         and [x["state"] for x in s["steps"][1:]] == ["next"] * 4, "the step that runs is not drawn with its count, or the others are not still to come")
    p.skip("walk", "kept")
    p.step("review")
    took = p.end()
    must(set(took) == {"compile", "review"} and p.expected["compile"] == 2.0 and p.snapshot()["reading"] is False,
         "a reading of some steps only must not become the measure of a whole one")
    if len(bad) == before:
        print("ok    a reading is kept for exactly the same files, settings and code, in the cache folder and never in the project; "
              "the app shows the review of before under its date while it reads")


def version_layer(bad):
    """18. The version a project was written with, what an older one does once, and what is still read of it."""
    before = len(bad)

    def must(true, words):
        if not true:
            bad.append(words)

    # the record: one entry a version, the oldest first, the last one the version that runs; every step names a script
    record, running = versions.RECORD, versions.RUNNING
    must([versions.order(v["version"]) for v in record] == sorted({versions.order(v["version"]) for v in record}) and record[-1]["version"] == running,
         f"data/versions.json must list every version once, the oldest first, and end with the one that runs ({running})")
    command = read(os.path.join(os.path.dirname(os.path.dirname(SKILL)), "bin", "forkproof.mjs"))
    words = set(re.findall(r"(?m)^\s*\"?([\w-]+)\"?: \[\"\w+\.py\"", command or ""))
    for v in record:
        must(all(isinstance(v.get(k), list) for k in ("adds", "keeps", "once")) and isinstance(v.get("standard"), int) and re.fullmatch(r"\d{4}-\d\d-\d\d", v.get("date", "")),
             f"data/versions.json: the entry of {v.get('version')} is not whole")
        for a in v.get("adds", []):
            must(a.get("part") and a.get("what"), f"data/versions.json, {v['version']}: something it added has no part or no words")
        for o in v.get("once", []):
            must(o.get("id") and o.get("do"), f"data/versions.json, {v['version']}: a step to do once has no id or no words")
            must(not o.get("gone") or versions.order(v["version"]) < versions.order(o["gone"]) <= versions.order(running), f"data/versions.json, {v['version']}: the step `{o['id']}` is gone since a version that is not there")
            if o.get("run"):
                must(os.path.isfile(os.path.join(SCRIPTS, o["run"].split(" ")[0])), f"data/versions.json, {v['version']}: `{o['run']}` names a script that does not exist")
            if o.get("npx") and command:
                must(o["npx"].split(" ")[2:3] and o["npx"].split(" ")[2] in words, f"data/versions.json, {v['version']}: `{o['npx']}` is no command of bin/forkproof.mjs")
    must(max(others.STANDARD, 0) == record[-1]["standard"], "the standard of the published folder is not the one the record says for this version")

    was = os.environ.get("FORKPROOF_CACHE")
    with tempfile.TemporaryDirectory(prefix="fp-selftest-") as tmp:
        tmp = os.path.realpath(tmp)
        os.environ["FORKPROOF_CACHE"] = os.path.join(tmp, "cache")
        try:
            cfg = {"src": "src", "test": "test"}
            never, old = compiler.Project(_made(tmp, "never")), compiler.Project(_made(tmp, "old", cfg))
            V = versions.run(never)
            must(V["state"] == "none" and V["project"]["version"] is None and not V["once"], "a folder the skill never set up must have no version")
            V = versions.run(old)
            older = versions.order(versions.FIRST) < versions.order(running)
            must(V["project"] == {"version": versions.FIRST, "stamped": False, "at": "", "history": [], "setUp": True} and V["state"] == ("behind" if older else "same")
                 and V["once"] == [dict(o, version=v["version"]) for v in record[1:] for o in v["once"] if not o.get("gone")] and V["app"] == running,
                 "a project that was set up and carries no stamp was written with the first version, and is told every step since")
            told = json.dumps([V["once"], V["gains"]])
            must(any(x.get("gone") for v in record for x in v["adds"] + v["once"]) and not any(x.get("gone") for x in V["once"] + V["gains"]) and "Only you can say" not in told,
                 "a part or a step that a later version took out is still offered to an older project")
            for text in ('{"forkproof": "newest"}', '{"forkproof": 2}', "[]", "{"):
                _put(old.root, ".forkproof/version.json", text)
                must(not versions.of_project(old)["stamped"], f"a stamp that says `{text}` is no version")
            os.remove(os.path.join(old.root, ".forkproof", "version.json"))

            # the tool: it says, it checks, it stamps; it never stamps a project that is ahead or was never set up
            code, said = _called(version.main, "version.py", old.root)
            must(code == 0 and running in said and versions.FIRST in said and "--stamp" in said and not os.path.exists(os.path.join(old.root, versions.STAMP)),
                 "version.py does not say the two versions and how to stamp, or it writes without being asked")
            must(_called(version.main, "version.py", old.root, "--check")[0] == (1 if older else 0), "version.py --check takes a project of an older version as in step")
            code, said = _called(version.main, "version.py", never.root, "--stamp")
            must(code and "not written" in said and not os.path.exists(os.path.join(never.root, ".forkproof")), "version.py --stamp stamps a folder the skill never set up")
            code, said = _called(version.main, "version.py", old.root, "--stamp")
            data = json.loads(read(os.path.join(old.root, versions.STAMP)) or "{}")
            must(code == 0 and data.get("forkproof") == running and [h["forkproof"] for h in data.get("history", [])] == ([versions.FIRST, running] if older else [running]),
                 "version.py --stamp does not write the version that runs, after the version the project had")
            _called(version.main, "version.py", old.root, "--stamp")
            must(json.loads(read(os.path.join(old.root, versions.STAMP)))["history"] == data["history"] and _called(version.main, "version.py", old.root, "--check")[0] == 0
                 and versions.run(old)["state"] == "same" and not versions.run(old)["once"], "a second stamp changes the history, or a stamped project is not in step")
            code, said = _called(check_docs.main, "check_docs.py", old.root)
            must("TO DO ONCE" not in said and "OLDER SKILL" not in said, "check_docs.py names a version for a project that is in step")
            _put(old.root, ".forkproof/version.json", json.dumps({"forkproof": "99.0.0", "at": "2099-01-01", "history": []}))
            code, said = _called(version.main, "version.py", old.root, "--stamp")
            must(versions.run(old)["state"] == "ahead" and code and "never goes back" in said and json.loads(read(os.path.join(old.root, versions.STAMP)))["forkproof"] == "99.0.0",
                 "version.py --stamp puts a project back to an older version")
            code, said = _called(check_docs.main, "check_docs.py", old.root)
            must(code and "OLDER SKILL" in said, "check_docs.py passes a project that was written with a newer version than the one that checks it")
            os.remove(os.path.join(old.root, ".forkproof", "version.json"))
            if older:
                code, said = _called(check_docs.main, "check_docs.py", old.root)
                strict = _called(check_docs.main, "check_docs.py", old.root, "--strict")
                must("TO DO ONCE" in said and "TO DO ONCE" in strict[1] and strict[0], "check_docs.py does not say that a project of an older version has steps to do once")

            # setting a project up writes the stamp; setting up again a project of an older version does not
            _called(init.main, "init.py", never.root)
            must((json.loads(read(os.path.join(never.root, versions.STAMP)) or "{}")).get("forkproof") == running and versions.run(compiler.Project(never.root))["state"] == "same",
                 "init.py does not stamp the project it sets up")
            code, said = _called(init.main, "init.py", old.root)
            must(not os.path.exists(os.path.join(old.root, versions.STAMP)) and (not older or f"written with forkproof {versions.FIRST}" in said),
                 "init.py stamps a project that was set up with an older version, which only `version.py --stamp` may say")

            # an answer to the size check written with the first version stands under a sentence: it is read for its contract
            _put(old.root, "out/Box.sol/Box.json", json.dumps({"contractName": "Box", "sourceName": "src/Box.sol", "deployedBytecode": {"object": "0x" + "00" * 30000},
                                                               "bytecode": {"object": "0x" + "00" * 30100}}))
            sentence = "DEPLOY-2|Box: 29,000 bytes of runtime, over 24,576 (EIP-170, today's limit); it fits only chains that run EIP-7954"
            index = indexer.build(compiler.Project(old.root), with_tests=False)

            def size(answers):
                _put(old.root, ".forkproof/review.json", json.dumps({"answers": answers}))
                hit = next((h for h in checks.run(index, compiler.Project(old.root))["hits"] if h["rule"] == "DEPLOY-2"), {})
                return hit.get("key"), (hit.get("answer") or {}).get("note")
            must(size({}) == ("DEPLOY-2|Box", None), "the size check is not kept under the name of its contract")
            must(size({sentence: {"state": "ok", "note": "first", "at": "2026-01-01"}, "DEPLOY-2|Boxer: 1 bytes": {"state": "ok", "note": "another", "at": "2027-01-01"}})[1] == "first",
                 "an answer to the size check written with the first version is not read for its contract")
            must(size({sentence: {"state": "ok", "note": "first", "at": "2026-01-01"}, "DEPLOY-2|Box": {"state": "ok", "note": "now", "at": "2026-01-02"}})[1] == "now",
                 "an answer to the size check under the contract's name must come before an older one")
        finally:
            if was is None:
                os.environ.pop("FORKPROOF_CACHE", None)
            else:
                os.environ["FORKPROOF_CACHE"] = was

    # a review published by the first version holds no part a later version added: it is read, and its version is kept
    real = others._get
    later = {a["part"] for v in record[1:] for a in v["adds"] if "." not in a["part"]}       # the whole parts a later version added
    first = {**{k: t() for k, t in others.NEEDS.items()}, "ok": True, "version": versions.FIRST, "index": {"project": {"name": "theirs"}}}
    files = {"site.json": json.dumps({"standard": record[0]["standard"], "version": versions.FIRST, "files": []}), "data/index.js": 'FORKPROOF.put("index",%s);' % json.dumps(first),
             "data/site.js": 'FORKPROOF.about={"made":"2026-01-01"};\nFORKPROOF.map={};\n'}
    try:
        others._get = lambda path, most: (lambda t: None if t is None else t.encode("utf-8"))(files.get(path.split("/HEAD/forkproof/", 1)[-1]))
        app = others.Others()
        got = app.bring("https://github.com/a/b")
        data = json.loads(app.index(got["id"]).decode("utf-8"))
        must(data["of"]["version"] == versions.FIRST and data["of"]["standard"] == record[0]["standard"] and not later & set(data),
             "a review published by the first version is not read as it is, with its version")
        must(not set(others.NEEDS) & later, "a part a later version added is asked of every review, so the reviews of the versions before are refused")
    except others.Refused as e:
        bad.append(f"a review published by the first version is refused: {e}")
    finally:
        others._get = real
    if len(bad) == before:
        print(f"ok    versions: {len(record)} in the record; a project says its own, an older one is read as it is and told what to do once; "
              "the stamp never goes back")


def run(bad):
    kept_between_runs(bad)
    version_layer(bad)
