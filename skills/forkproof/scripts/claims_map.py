#!/usr/bin/env python3
"""Every promise the comments of the contracts make, and the test that holds it: audit/CLAIMS-MAP.md.

  python3 claims_map.py [project]            write audit/CLAIMS-MAP.md. The first run also writes audit/claims.json, with
                                             one entry per claim, all of them `unpinned`
  python3 claims_map.py [project] --add      add an entry for each claim that has none (`unpinned`); no entry is changed
  python3 claims_map.py [project] --prune    take out the entries whose sentence is in no comment any more
  python3 claims_map.py [project] --check    write nothing; exit 1 when the map is out of date, a claim has no entry, an
                                             entry has no claim, or an entry names a test that does not exist
  python3 claims_map.py [project] --strict   as --check, and exit 1 also while a claim is `unpinned` or `reword`

A claim is a sentence of the contracts' NatSpec (`///` and `/** ... */` in the source folder) that holds one of the words
never, always, only, exactly, cannot, at most, at least, every. An auditor and a caller rely on such a sentence, so a test
holds it, or somebody wrote why no test can.

audit/claims.json is the file a person fills. One entry per claim:

  {"where": "Vault.withdraw", "claim": "the sentence, as the comment has it", "verdict": "pinned", "tests": ["VW3"], "note": ""}

  pinned      the tests in `tests` fail when the sentence stops being true
  describes   the sentence uses the word and promises nothing (it says what a value is); `note` says why
  reword      the sentence is wrong or says more than the code does; `note` holds the right sentence, for the contract's owner
  unpinned    nobody has answered yet: a test is owed, or one of the other three verdicts

A project that keeps its verdicts elsewhere (a table of rules a script of its own turns into audit/claims.json) writes that
command in the file, beside `claims`: `"generator": "python3 scripts/claims-map.py --out audit/CLAIMS-MAP.md"`. The map then
says so in its first lines, and --add and --prune write nothing: the project's own command does.

When a comment changes, its entry no longer matches: the script names both. Read the new sentence against its tests, then
correct `claim` in the entry. An entry is tied by its words, never by a line number, so moving code costs nothing.

It reads text and compiles nothing. Exit 0 or 1, as said above; 2 when audit/claims.json cannot be read.
"""
import argparse
import difflib
import json
import os
import re
import sys

from _common import open_project, read, write
import tests_list

VERDICTS = ("pinned", "describes", "reword", "unpinned")
WORDS = re.compile(r"\b(never|always|only|exactly|cannot|can not|at most|at least|every)\b", re.I)
ART = re.compile(r"[█╔╗╚╝═║▄▀▐▌▓▒░]")
BOX = re.compile(r"[│┃┌┐└┘├┤┬┴┼─━▼▲►◄]+")
ITEM = re.compile(r"^(?:[-*•]|\d+[.)])\s+")
TAG = re.compile(r"^@(\w+(?::\S+)?)\s*(.*)")
# an abbreviation in either case, or one capital letter that stands alone (an initial). A possessive (`the team's.`) and a
# small letter (`side a.`) end their sentence
SHORT = re.compile(r"(?:\b(?i:e\.g|i\.e|etc|vs|cf|approx|no|incl|resp)|(?<![\w'’`])[A-Z])\.$")
ABOUT = ("One entry per sentence of the contracts' comments that says never, always, only, exactly, cannot, at most, at least or every. "
         "`verdict` is pinned, describes, reword or unpinned; claims_map.py --help says what each one means.")


def sentences(text):
    """The sentences of one paragraph. A full stop after `e.g.` or a single letter ends nothing."""
    out, start = [], 0
    for m in re.finditer(r"[.!?][`)\"'*_\]]*\s+(?=[A-Z0-9`{(\[\"'*_])", text):
        if not SHORT.search(text[start:m.start() + 1]):
            out.append(text[start:m.end()].strip())
            start = m.end()
    return [s for s in out + [text[start:].strip()] if s]


def paragraphs(block):
    """[(first line, text)] of a comment: a tag, a list item, a blank line and a line of a drawing each start a new one."""
    out, now = [], None
    for n, line in block:
        s = line.strip()
        if ART.search(s) or not BOX.sub("", s).strip():
            now = None
            continue
        tag = TAG.match(s)
        if tag:
            s = tag.group(2)
            if tag.group(1) in ("param", "return"):             # the name in front of the text is no part of the sentence
                s = re.sub(r"^[A-Za-z_]\w*\s+(?=\S)", "", s) if tag.group(1) == "param" else s
            now = [n, ITEM.sub("", s)]
            out.append(now)
        elif BOX.search(s):
            out.append([n, " ".join(BOX.sub(" ", s).split())])
            now = None
        elif ITEM.match(s) or now is None:
            now = [n, ITEM.sub("", s)]
            out.append(now)
        else:
            now[1] += " " + s
    return [(n, " ".join(t.split())) for n, t in out if t.strip()]


HEAD = re.compile(r"\s*(?:abstract\s+)?(contract|interface|library|function|modifier|event|error|struct|enum|type)\s+(\w+)")


def declared(code, i):
    """The name of what is declared from line i on: `deposit`, `constructor`, `fee`."""
    text = " ".join(code[i:i + 12]).strip()
    m = HEAD.match(text)
    if m:
        return m.group(2), m.group(1)
    m = re.match(r"(constructor|receive|fallback)\b", text)
    if m:
        return m.group(1), "function"
    head = re.split(r"[;=]", text)[0]
    names = re.findall(r"[A-Za-z_]\w*", re.sub(r"\([^()]*\)", " ", head))
    return (names[-1] if names else ""), "variable"


def claims(project):
    """[{where, claim, file, line}] of every claim in the comments of the contracts, in file and line order."""
    out, seen = [], set()
    for path in project.sources(project.src):
        rel = (os.path.relpath(path, project.root) if os.path.isabs(path) else path).replace(os.sep, "/")
        text = read(os.path.join(project.root, rel))
        if text is None:
            continue
        lines, code = text.split("\n"), tests_list.code_only(text).split("\n")
        contract, depth, i = "", 0, 0

        def flush(block, at):
            """The comment ended above line `at`: every claim in it belongs to what is declared there."""
            while at < len(code) and not code[at].strip():
                at += 1
            name, kind = declared(code, at) if at < len(code) else ("", "")
            where = name if kind in ("contract", "interface", "library") else ".".join(x for x in (contract, name) if x)
            for n, para in paragraphs(block):
                for s in sentences(para):
                    key = (where or rel, s)
                    if WORDS.search(s) and key not in seen:
                        seen.add(key)
                        out.append({"where": key[0], "claim": s, "file": rel, "line": n})

        while i < len(lines):
            s = lines[i].strip()
            block = []
            if s.startswith("///") and not s.startswith("////"):
                while i < len(lines) and lines[i].strip().startswith("///"):
                    block.append((i + 1, lines[i].strip()[3:]))
                    i += 1
            elif s.startswith("/**"):
                while i < len(lines):
                    raw = lines[i].strip()
                    body, _, end = raw.partition("*/")
                    block.append((i + 1, re.sub(r"^(?:/\*\*+|\*(?!\*))\s?", "", body)))
                    i += 1
                    if end or "*/" in raw:
                        break
            if block:
                flush(block, i)
                continue
            m = HEAD.match(code[i])
            if m and depth == 0:
                contract = m.group(2) if m.group(1) in ("contract", "interface", "library") else ""
            depth += code[i].count("{") - code[i].count("}")
            if depth == 0 and "}" in code[i]:
                contract = ""
            i += 1
    return out


def load(project):
    """The entries of audit/claims.json, or None when there is no such file."""
    text = read(os.path.join(project.root, project.doc("claims")))
    if text is None:
        return None
    try:
        data = json.loads(text)
        entries = data["claims"] if isinstance(data, dict) else data
        assert isinstance(entries, list) and all(isinstance(e, dict) for e in entries)
        return entries
    except (ValueError, KeyError, AssertionError):
        return "broken"


def generator(project):
    """The command that writes audit/claims.json, for a project that keeps its verdicts elsewhere; '' for a file filled by hand."""
    try:
        data = json.loads(read(os.path.join(project.root, project.doc("claims"))) or "")
        return " ".join(str(data.get("generator") or "").split()) if isinstance(data, dict) else ""
    except ValueError:
        return ""


def save(project, entries, made_by=""):
    head = {"about": ABOUT, "generator": made_by} if made_by else {"about": ABOUT}
    write(os.path.join(project.root, project.doc("claims")), json.dumps(dict(head, claims=entries), indent=2, ensure_ascii=False) + "\n")


def key(e):
    return (e.get("where", ""), " ".join(str(e.get("claim", "")).split()))


def near(e, others):
    """The entry of the same place whose sentence is close to this one: the same promise, worded otherwise."""
    best = max(((difflib.SequenceMatcher(None, key(e)[1], key(o)[1]).ratio(), n) for n, o in enumerate(others) if key(o)[0] == key(e)[0]), default=(0, 0))
    return others[best[1]] if best[0] > 0.6 else None


def judge(found, entries, tests, FILE="audit/claims.json"):
    """(what is wrong, what is still to answer), one line each."""
    wrong, todo = [], []
    have, now = {key(e): e for e in entries}, {key(c) for c in found}
    ids = {t["id"] for t in tests if t["id"]} | {t["name"] for t in tests}
    gone = [e for e in entries if key(e) not in now]
    for c in found:
        if key(c) not in have:
            old = near(c, gone)
            wrong.append(f"UNTIED       {c['file']}:{c['line']} {c['where']}: \"{c['claim']}\" has no entry in {FILE}: " + (
                f"the entry of the same place that reads \"{key(old)[1]}\" looks like an earlier wording. Read the new one against its tests, "
                "then correct `claim`" if old else "claims_map.py --add writes one, for you to answer"))
    for e in gone:
        wrong.append(f"GONE         {FILE}: {key(e)[0]}: \"{key(e)[1]}\" stands in no comment of the contracts: correct `claim`, or take the entry out (--prune)")
    for e in entries:
        at, verdict = f"{FILE}: {key(e)[0]}: \"{key(e)[1][:80]}{'...' if len(key(e)[1]) > 80 else ''}\"", e.get("verdict")
        named = e.get("tests") if isinstance(e.get("tests"), list) else []
        if verdict not in VERDICTS:
            wrong.append(f"NOT READ     {at}: the verdict is `{verdict}`. Write one of {', '.join(VERDICTS)}")
        elif verdict == "pinned" and not named:
            wrong.append(f"NO TEST      {at} is `pinned` and names no test")
        elif verdict in ("describes", "reword") and len(str(e.get("note") or "").strip()) < 8:
            wrong.append(f"NO REASON    {at} is `{verdict}` and its `note` is empty: " + ("say why it promises nothing" if verdict == "describes" else "write the right sentence there"))
        for t in named:
            if ids and t not in ids:
                wrong.append(f"MISSING      {at}: `{t}` is no test of the test tree")
        if key(e) in now and verdict in ("unpinned", "reword"):
            todo.append((verdict, at))
    return wrong, todo


def render(found, entries, made_by="", file="audit/claims.json"):
    have = {key(e): e for e in entries}
    count = dict.fromkeys(VERDICTS, 0)
    for c in found:
        v = have.get(key(c), {}).get("verdict", "unpinned")
        count[v if v in VERDICTS else "unpinned"] += 1
    L = ["# Claims map", "",
         "Generated by `scripts/claims_map.py` of the `forkproof` skill from the comments of the contracts and from",
         (f"`{file}`, which this project writes with `{made_by}`. Edit neither file: correct what that command reads, then run it."
          if made_by else f"`{file}`. Do not edit it: correct `{file}`, then run the script again."), "",
         "A claim is a sentence of the contracts' NatSpec that says never, always, only, exactly, cannot, at most, at least or",
         "every. `pinned` names the tests that fail when the sentence stops being true. `describes` is a sentence that promises",
         "nothing. `reword` is a sentence that says more than the code does. `unpinned` has no answer yet.", "",
         f"{len(found)} claim{'' if len(found) == 1 else 's'}: " + ", ".join(f"{count[v]} {v}" for v in VERDICTS) + ".", ""]
    by_file = {}
    for c in found:
        by_file.setdefault(c["file"], []).append(c)
    for path, mine in by_file.items():
        L += [f"## {path}", "", "| Where | The sentence | Verdict | Held by |", "| --- | --- | --- | --- |"]
        for c in mine:
            e = have.get(key(c), {})
            held = ", ".join(f"`{t}`" for t in e.get("tests") or [])
            note = str(e.get("note") or "").strip()
            L.append(f"| `{c['where']}` | {tests_list.cell(c['claim'])} | {e.get('verdict', 'unpinned')} | {tests_list.cell('. '.join(x for x in (held, note) if x) or 'nothing yet')} |")
        L.append("")
    return "\n".join(L)


def stale(project, tests=None):
    """For check_docs.py: (what is out of step, what is still to answer). Two empty lists while the project has no map."""
    FILE, OUT = project.doc("claims"), project.doc("claimsMap")
    text, entries = read(os.path.join(project.root, OUT)), load(project)
    if text is None and entries is None:
        return [], []
    if entries == "broken":
        return [f"NOT READ     {FILE} is not JSON with a list `claims`: correct it, then run claims_map.py"], []
    found = claims(project)
    wrong, todo = judge(found, entries or [], tests if tests is not None else tests_list.every(project), FILE)
    made_by = generator(project)
    if text != render(found, entries or [], made_by, FILE):
        wrong.append(f"OUT OF DATE  {OUT}: run " + (f"`{made_by}`" if made_by else "claims_map.py"))
    return wrong, todo


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    for flag in ("--add", "--prune", "--check", "--strict"):
        ap.add_argument(flag, action="store_true")
    a = ap.parse_args()
    project = open_project(a.project)
    FILE, OUT = project.doc("claims"), project.doc("claimsMap")
    entries, found = load(project), claims(project)
    if entries == "broken":
        print(f"{FILE} is not JSON with a list `claims`. Correct it by hand: this script never writes over it")
        sys.exit(2)
    tests = tests_list.every(project)
    if a.check or a.strict:
        if entries is None and read(os.path.join(project.root, OUT)) is None:
            print(f"TO WRITE     {OUT} does not exist yet: run claims_map.py ({len(found)} claims)")
            sys.exit(1 if a.strict else 0)
        wrong, todo = stale(project, tests)
        for w in wrong + [f"TO ANSWER    {at} is `{v}`" for v, at in todo]:
            print(w)
        if not wrong:
            print(f"{OUT} is in step: {len(found)} claims, {len(todo)} still to answer")
        sys.exit(1 if wrong or (a.strict and todo) else 0)
    fresh = entries is None
    entries = entries or []
    made_by = generator(project)
    if made_by and (a.add or a.prune):
        print(f"{FILE} is written by `{made_by}`: change what that command reads and run it. Nothing was written")
        sys.exit(1)
    if fresh or a.add:
        have, now = {key(e) for e in entries}, {key(c) for c in found}
        gone, added = [e for e in entries if key(e) not in now], 0
        for c in found:
            if key(c) not in have:
                old = near(c, gone)
                entries.append({"where": c["where"], "claim": c["claim"], "verdict": "unpinned", "tests": [],
                                "note": f"an earlier wording named {', '.join(old['tests'])}: read whether they hold this one" if old and old.get("tests") else ""})
                added += 1
        print(f"{'wrote' if fresh else 'added to'} {FILE}: {added} entr{'y' if added == 1 else 'ies'} to answer")
    if a.prune:
        now, before = {key(c) for c in found}, len(entries)
        entries = [e for e in entries if key(e) in now]
        print(f"took {before - len(entries)} entries out of {FILE}")
    if fresh or a.add or a.prune:
        save(project, entries, made_by)
    write(os.path.join(project.root, OUT), render(found, entries, made_by, FILE))
    wrong, todo = judge(found, entries, tests, FILE)
    for w in wrong:
        print(w)
    print(f"wrote {OUT}: {len(found)} claims, {len(todo)} still to answer" + (f", {len(wrong)} to correct" if wrong else ""))


if __name__ == "__main__":
    main()
