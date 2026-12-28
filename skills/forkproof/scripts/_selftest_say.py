"""The part of `selftest.py` that tries what only a person can say: the lines of the box "Only you can say this", their
one writer, and how the folder's answers and the builder's stand together on the CROPS page.

Each rule has two cases, in small folders made here with invented names: one where the line is kept, and one that looks
the same and must be refused. A sentence with a blank kept as somebody's statement, a written answer replaced, a broken
file overwritten, a builder's "no other part" kept beside a folder that holds one: each of these is a wrong "fine", and
stops the self-test. No forge and no internet are needed.
"""
import datetime
import json
import os
import shutil
import tempfile

import compiler
import folder
import saying
import serve

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
SOL = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.24;\ncontract Jar { uint256 public sum; }\n"
HOME = "https://example.org/somebody/jar"
REMOTE = f'[core]\n\tbare = false\n[remote "origin"]\n\turl = {HOME}\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n'
FILE = os.path.join(".forkproof", "dependencies.json")


def run(bad):
    before = len(bad)

    def must(true, words):
        if not true:
            bad.append("only you can say: " + words)

    with tempfile.TemporaryDirectory(prefix="fp-selftest-") as tmp:
        count = [0]

        def made(more=None):
            """A small project: one contract, a git remote, and these files."""
            count[0] += 1
            top = os.path.join(os.path.realpath(tmp), str(count[0]), "jar")
            for rel, text in dict({"src/Jar.sol": SOL, ".git/config": REMOTE}, **(more or {})).items():
                path = os.path.join(top, rel)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(text)
            return compiler.Project(top)

        def told(project):
            path = os.path.join(project.root, FILE)
            if not os.path.exists(path):
                return None
            with open(path, encoding="utf-8") as fh:
                return fh.read()

        # ── a line with nothing left to fill in is kept as it stands; the page chooses neither the place nor the shape ──
        p = made()
        line = folder.run(p)["answers"]["O-PUBLIC"]["confirm"]
        must(line and not line["blank"] and HOME in line["says"], f"the line of a folder with a remote and no deploy record is not whole: {line}")
        got = saying.write(p, {"id": "O-PUBLIC", "key": "crops.S-AUDIT", "value": {"answer": "yes", "why": "x" * 40}})
        kept = json.loads(told(p) or "{}")
        must(got == {"ok": True} and kept.get("crops", {}).get("O-PUBLIC") == line["value"] and list(kept["crops"]) == ["O-PUBLIC"],
             f"a confirmed line is not kept as the folder wrote it, or the page chose where it is kept: {got} {kept}")
        # the same question again: the file holds an answer with its reason, and it is never replaced
        again = saying.write(p, {"id": "O-PUBLIC", "why": "Another sentence that is long enough to be a reason.", "answer": "no"})
        must(not again["ok"] and "already holds" in again["error"] and json.loads(told(p)) == kept, f"a written answer is replaced: {again}")

        # ── a sentence that still has a blank is nobody's statement ──
        p = made()
        age = folder.run(p)["answers"]["S-AGE"]["confirm"]
        must(age and "YYYY-MM-DD" in age["blank"], f"the line of the day has no blank to fill in: {age}")
        got = saying.write(p, {"id": "S-AGE"})
        must(not got["ok"] and "YYYY-MM-DD" in got["error"] and told(p) is None, f"a line with a blank in it is kept: {got} {told(p)}")
        # the person's own words, with a day that has come and a whole sentence, are kept
        day = (datetime.date.today() - datetime.timedelta(days=30)).isoformat()
        for body, why in (({"since": "tomorrow"}, "a day that is no day"), ({"since": (datetime.date.today() + datetime.timedelta(days=2)).isoformat()}, "a day that has not come"),
                          ({"since": day, "why": "live"}, "a reason of one word"), ({"since": day}, "a reason that still has a blank")):
            got = saying.write(p, dict({"id": "S-AGE", "why": "Jar at 0x00000000000000000000000000000000000000a1 on Ethereum, live since that day and unchanged."} if "why" not in body and why != "a reason that still has a blank" else {"id": "S-AGE"}, **body))
            must(not got["ok"] and told(p) is None, f"{why} is kept: {got}")
        got = saying.write(p, {"id": "S-AGE", "since": day, "why": "Jar at 0x00000000000000000000000000000000000000a1 on Ethereum,  live since that day\nand unchanged."})
        kept = json.loads(told(p) or "{}").get("crops", {}).get("S-AGE", {})
        must(got == {"ok": True} and kept == {"since": day, "why": "Jar at 0x00000000000000000000000000000000000000a1 on Ethereum, live since that day and unchanged."},
             f"a person's own words are not kept, or not as one line: {got} {kept}")

        # ── the second wording, and a line that has none ──
        p = made()
        audit = folder.run(p)["answers"]["S-AUDIT"]["confirm"]
        must(audit and audit.get("or") and audit["or"]["blank"] and not audit["blank"], f"the line of the audit has no second wording with blanks: {audit}")
        got = saying.write(p, {"id": "S-AUDIT", "other": True})
        must(not got["ok"] and told(p) is None, f"the second wording is kept with its blanks: {got}")
        got = saying.write(p, {"id": "S-AUDIT"})
        must(got == {"ok": True} and json.loads(told(p))["crops"]["S-AUDIT"] == audit["value"], f"the first wording of two is not kept: {got}")
        must(not saying.write(p, {"id": "O-PUBLIC", "other": True})["ok"] or bool(folder.run(p)["answers"]["O-PUBLIC"]["confirm"].get("or")), "a second wording is kept where the line has none")
        must(not saying.write(p, {"id": "C-KEY"})["ok"] and not saying.write(p, {"id": ""})["ok"], "a question with no line is written")

        # ── the list of the parts: confirmed as it stands, never in other words; and what the file held stays ──
        p = made({FILE: json.dumps({"about": "kept", "complete": False, "dependencies": [], "crops": {"P-KEY": {"answer": "yes", "why": "No viewing key exists."}}})})
        got = saying.write(p, {"id": "C-SITE", "why": "The app has a website, and nobody needs it."})
        must(not got["ok"] and json.loads(told(p))["complete"] is False, f"the list of the parts is written in other words: {got}")
        got = saying.write(p, {"id": "C-SITE"})
        kept = json.loads(told(p))
        must(got == {"ok": True} and kept["complete"] is True and kept["about"] == "kept" and kept["crops"]["P-KEY"]["why"] == "No viewing key exists.",
             f"confirming that the app is its contracts alone loses what the file held: {got} {kept}")
        must(not saying.write(p, {"id": "O-PARTS"})["ok"], "the list of the parts is written a second time")

        # ── a file that cannot be read is left alone ──
        p = made({FILE: '{"complete": false, "crops": {'})
        got = saying.write(p, {"id": "O-PUBLIC"})
        must(not got["ok"] and "could not be read" in got["error"] and told(p) == '{"complete": false, "crops": {', f"a broken file is overwritten: {got}")

        # ── the rows of the box: two questions that wait for one sentence are one row, and an answered question is none ──
        p = made()
        answers = folder.run(p)["answers"]
        qs = [{"id": k, "title": k, "confirm": answers[k]["confirm"]} for k in ("O-PARTS", "C-SITE", "O-PUBLIC", "S-AGE")]
        rows = saying.lines(p, qs + [{"id": "S-AUDIT", "title": "S-AUDIT", "confirm": answers["S-AUDIT"]["confirm"], "said": True}, {"id": "C-KEY", "title": "C-KEY"}])
        must([r["ids"] for r in rows] == [["O-PARTS", "C-SITE"], ["O-PUBLIC"], ["S-AGE"]], f"the rows of the box are not one for each sentence: {[r['ids'] for r in rows]}")
        must(rows[0]["own"] is False and rows[1]["own"] and rows[1]["answer"] == "yes" and rows[2]["since"] == "YYYY-MM-DD" and "YYYY-MM-DD" in rows[2]["blank"],
             f"a row does not say what it keeps: {rows}")

        # ── on the page: the folder answers where nothing was known, the builder's word stands over it, and never beside a
        #    part that the builder's list leaves out ──
        fixed = os.path.join(APP, "selftest", "crops", "fixed")

        def page(name, change=None, more=None):
            root = os.path.join(os.path.realpath(tmp), name)
            shutil.copytree(fixed, root)
            file = os.path.join(root, FILE)
            with open(file, encoding="utf-8") as fh:
                said = json.load(fh)
            if change:
                change(said)
            with open(file, "w", encoding="utf-8") as fh:
                json.dump(said, fh)
            for rel, text in (more or {}).items():
                os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
                with open(os.path.join(root, rel), "w", encoding="utf-8") as fh:
                    fh.write(text)
            out = serve.build_all(compiler.Project(root))
            if not out.get("ok"):
                bad.append(f"only you can say: the fixture {name} does not compile")
                return {}, []
            return {q["id"]: q for x in out["crops"]["properties"] for q in x["questions"]}, out["say"]

        got, rows = page("said")
        must(got and got["O-PARTS"]["answer"] == "yes" and got["O-PARTS"]["from"] == "builder" and got["O-PUBLIC"]["from"] == "builder" and got["S-AGE"]["said"]
             and not any(got[k].get("confirm") for k in ("O-PARTS", "O-PUBLIC", "S-AGE", "S-AUDIT")) and rows == [],
             f"a builder's written answer is asked again, or is not said to be the builder's: {[(k, got[k]['answer'], got[k].get('from')) for k in ('O-PARTS', 'O-PUBLIC', 'S-AGE')] if got else got} {rows}")
        must(got and got["O-PUBLIC"].get("proof", {}).get("from") == "folder" and got["O-PUBLIC"]["scanFrom"] == "folder", "the folder's own reading is not kept beside the builder's word")

        def open_again(said):
            said["complete"] = False
            for k in ("O-PUBLIC", "S-AGE", "S-AUDIT"):
                said["crops"].pop(k, None)
        got, rows = page("asked", open_again)
        must(got and all(got[k]["answer"] != "yes" and got[k]["from"] == "folder" and got[k].get("proof", {}).get("lines") for k in ("O-PARTS", "O-PUBLIC", "S-AGE", "S-AUDIT")),
             f"a question nobody answered is not answered from the folder, with its lines, or it says yes: {[(k, got[k]['answer'], got[k].get('from')) for k in ('O-PARTS', 'O-PUBLIC', 'S-AGE', 'S-AUDIT')] if got else got}")
        ids = sorted(i for r in rows for i in r["ids"])
        must(got and {"O-PARTS", "O-PUBLIC", "S-AGE", "S-AUDIT"} <= set(ids) and len(ids) == len(set(ids)), f"the box does not hold each open line once: {ids}")
        must(got and all(q.get("from") in ("code", "run", "folder", "ai", "builder") for q in got.values()), "a question of the page does not say who answered it")

        site = {"app/package.json": '{"name": "jar-site",\n "dependencies": {"next": "15"}}'}
        got, rows = page("left-out", None, site)
        must(got and got["O-PARTS"]["answer"] == "unknown" and "leaves out" in got["O-PARTS"]["text"] and "app/package.json" in got["O-PARTS"]["text"] and got["O-PARTS"]["from"] == "folder"
             and got["O-PARTS"].get("confirm"), f"the builder says that the app has no other part, the folder holds a website, and the page still says yes: {got.get('O-PARTS') if got else got}")

    return len(bad) == before
