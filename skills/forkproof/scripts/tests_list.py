#!/usr/bin/env python3
"""Write audit/TESTS-LIST.md from the test tree: the map of the tree, then one line per test with its promise.

  python3 tests_list.py [project]            write the list
  python3 tests_list.py [project] --check    write nothing; exit 1 when the list is out of date or a test breaks a rule
                                             (a list that does not exist yet is printed as TO WRITE and does not fail,
                                             as in check_docs.py, whose --strict fails on it)

The list is what the next writer searches before writing a test, so it is generated and never edited by hand. The
script reads the test files as text (no compiler is needed). The file holds three parts:

  Families   every id prefix in use, its subject (from the `@title` of its suite), its files and its number of tests. A
             prefix whose suites name two subjects is marked `TO CHECK`: read whether it is one subject or two families
  Helpers    every contract and library of the test tree that holds no test (bases, kits, references, handlers, mocks,
             hostile counterparts), with the first sentence of its notice: look here before you write a second one
  one section for each file with tests: its purpose, its families, and each test's name with the first line of its notice

It reports the tests that break the naming rules (references/testing/rules.md): a test without an id, a test without a
one-sentence notice, a notice that does not open with the test's id, and an id two promises share. One promise may stand
on several tests, and then they carry one id:

  - a fuzz test, a symbolic check and the control worked by hand beside them, in one file;
  - an invariant and the coverage walk of its campaign;
  - one invariant in several campaigns, under one name.
"""
import argparse
import hashlib
import os
import re
import sys

from _common import open_project, read, write

# forge runs every function whose name starts with test, invariant or statefulFuzz; a prover runs `check_...` and
# `prove_...`, so a helper's `check()` or `checkpoint()` is no test
FN = re.compile(r"^\s*function\s+((?:test|invariant|statefulFuzz|check_|prove_)\w*)\s*\(([^)]*)(\)?)")
ID = re.compile(r"^(?:test|testFuzz|testFork|invariant|statefulFuzz|check|prove)_(?:coverage_)?([A-Z][A-Za-z0-9]*\d[a-z]?)(?:_|$)")
FAMILY = re.compile(r"^([A-Z][A-Za-z0-9]*?)\d+[a-z]?$")        # `V4D18` is number 18 of the family `V4D`
OUT = os.path.join("audit", "TESTS-LIST.md")
# what a project writes by hand in the list (how to run the suites, what a profile is for, a table of its harness) stands
# between these two lines; the generator writes everything else and leaves that part as it is
KEPT_OPEN = "<!-- written by hand: tests_list.py keeps what stands between this line and the next one like it -->"
KEPT_CLOSE = "<!-- end of the part written by hand -->"


def kept_of(text):
    """The part of an existing list its project wrote by hand ("" when there is none)."""
    if not text or KEPT_OPEN not in text or KEPT_CLOSE not in text.split(KEPT_OPEN, 1)[1]:
        return ""
    return text.split(KEPT_OPEN, 1)[1].split(KEPT_CLOSE, 1)[0].strip("\n")


def kind_of(name, params):
    if name.startswith("test_coverage"):
        return "coverage walk"
    if name.startswith(("invariant", "statefulFuzz")):
        return "invariant"
    if name.startswith(("check_", "prove_")):          # a prover's check takes its symbolic inputs as parameters
        return "symbolic"
    if name.startswith("testFuzz") or params.strip():
        return "fuzz"
    return "unit"


def family(test_id):
    m = FAMILY.match(test_id)
    return m.group(1) if m else ""


def code_only(text):
    """The text with every comment blanked and every line in its place, so that a word of a comment is never code."""
    out, i, n, quote = [], 0, len(text), ""
    while i < n:
        c = text[i]
        if quote:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 1
            elif c == quote or c == "\n":
                quote = ""
            i += 1
        elif text.startswith("//", i) or text.startswith("/*", i):
            end = text.find("\n", i) if text[i + 1] == "/" else text.find("*/", i + 2)
            end = n if end < 0 else end if text[i + 1] == "/" else end + 2
            out.append(re.sub(r"[^\n]", " ", text[i:end]))
            i = end
        else:
            if c in "\"'":
                quote = c
            out.append(c)
            i += 1
    return "".join(out)


def doc_above(lines, i):
    """The lines of the doc comment that ends right above line i, without their comment marks ([] when there is none).
    The inline settings of forge (`/// forge-config: ...`) are no documentation: the comment above them is the one."""
    j = i - 1
    while j >= 0 and re.match(r"\s*///\s*forge-config:", lines[j]):
        j -= 1
    block = []
    if j >= 0 and lines[j].strip().endswith("*/"):
        while j >= 0:
            t = lines[j].strip()
            block.insert(0, re.sub(r"^/\*\*?\s?|\s?\*/$|^\*\s?", "", t).strip())
            if t.startswith("/*"):
                break
            j -= 1
    else:
        while j >= 0 and lines[j].strip().startswith("///"):
            block.insert(0, lines[j].strip()[3:].strip())
            j -= 1
    return block


def whole(block, k, first_words):
    """The text of a tag of a doc comment, read across the lines it runs over."""
    words = [first_words.strip()]
    for more in block[k + 1:]:
        if more.startswith("@") or not more:
            break
        words.append(more)
    return " ".join(words)


def title_of(block):
    return next((whole(block, k, m.group(1)) for k, m in ((k, re.match(r"@title\s+(.*)", b)) for k, b in enumerate(block)) if m), "")


def sentence_of(block, k, first_words):
    """The first sentence of a tag of a doc comment."""
    parts = re.split(r"(?<=[a-z0-9`)\]])\.\s", whole(block, k, first_words) + " ")
    first = parts[0].strip()
    if len(first) < 60 and len(parts) > 1 and parts[1].strip():      # "Two kinds of test." says nothing alone
        first += ". " + parts[1].strip()
    return first


def notice_above(lines, i, sentence=False):
    """The first line of the @notice of the doc comment that ends right above line i ("" when there is none).
    With `sentence`, the notice's first sentence, read across the lines it runs over (a suite's purpose)."""
    block = doc_above(lines, i)
    for k, b in enumerate(block):
        m = re.match(r"@notice\s+(.*)", b)
        if m:
            return sentence_of(block, k, m.group(1)) if sentence else m.group(1).strip()
    return ""


def helper_says(lines, i):
    """What the helper declared on line i is: its notice, else its title after the name, else its first @dev sentence."""
    said = notice_above(lines, i, sentence=True)
    block = doc_above(lines, i)
    for tag in ("title", "dev"):
        for k, b in enumerate(block):
            m = re.match("@" + tag + r"\s+(.*)", b)
            if m and not said:
                said = whole(block, k, m.group(1)).split(" - ", 1)[-1] if tag == "title" else sentence_of(block, k, m.group(1))
    return said


TITLE = re.compile(r"^(.*?)\s-\s(.*?\d[a-z]?):\s+(.+)$")        # `Withdrawals - VWD1 to VWD9: what a withdrawal pays`


def titles(lines):
    """[(the words of a title that name ids, its subject, its notice's first sentence)] for every titled comment of a file."""
    out = []
    for i, line in enumerate(lines):
        if not re.match(r"\s*(?:/\*\*|\*|///)\s*@title\s", line):
            continue
        end = i + 1
        while end < len(lines) and re.match(r"\s*(\*|///)", lines[end]) and "*/" not in lines[end - 1]:
            end += 1
        t = TITLE.match(title_of(doc_above(lines, end)))
        if t:
            out.append((t.group(2), t.group(3).rstrip(". "), notice_above(lines, end, sentence=True)))
    return out


SUITE = re.compile(r"^\s*(abstract\s+)?(contract|library)\s+(\w+)(?:\s+is\s+([^{]*))?")
PURPOSE, SUBJECT, HELPERS = {}, {}, []
# what a helper is, by the first rule that fits its name, its bases or its file
KINDS = (("handler", re.compile(r"Handler")), ("mock", re.compile(r"Mock|Fake|Stub|(?:^|/)mocks?/")),
         ("hostile", re.compile(r"Hostile|Evil|Malicious|Attacker|Reentr|Refus")),
         ("reference", re.compile(r"Reference|Oracle|Model|Ghost")))


def helper_kind(name, bases, rel, abstract):
    if re.match(r"Plain|Honest", name):
        return "control"
    for kind, words in KINDS:
        if words.search(f"{rel} {name} {bases}"):
            return kind
    return "base" if abstract else "kit" if "/kit/" in "/" + rel else "helper"


def scan(project):
    """[{file, line, name, id, kind, notice, suite}] for every test function of the test tree, in file and line
    order. What a file is for (the first sentence of the notice of its first suite) is kept in PURPOSE[file], the subject of
    each family in SUBJECT[file, prefix], and every contract and library that holds no test in HELPERS."""
    tests = []
    PURPOSE.clear()
    SUBJECT.clear()
    del HELPERS[:]
    for path in project.sources(project.test):
        rel = os.path.relpath(path, project.root) if os.path.isabs(path) else path
        text = read(os.path.join(project.root, rel))
        if text is None:
            continue
        rel = rel.replace(os.sep, "/")
        lines, code = text.split("\n"), code_only(text).split("\n")
        suite, named = None, titles(lines)
        for i, line in enumerate(code):
            c = SUITE.match(line)
            if c:
                suite = {"name": c.group(3), "file": rel, "line": i + 1, "says": helper_says(lines, i), "tests": 0,
                         "title": title_of(doc_above(lines, i)).rstrip(". "),
                         "notice": notice_above(lines, i, sentence=True),
                         "kind": helper_kind(c.group(3), " ".join(code[i:i + 3]).split("{")[0].partition(" is ")[2], rel, bool(c.group(1)))}
                HELPERS.append(suite)
            m = FN.match(line)
            if not m:
                continue
            name, params, k = m.group(1), m.group(2), i
            while not m.group(3) and ")" not in params and k + 1 < len(code) and k < i + 40:
                k += 1                                    # the parameters run over several lines
                params += " " + code[k]
            params = params.split(")")[0]
            head = " ".join(code[i:k + 4])
            if not re.search(r"\b(public|external)\b", head.split("{")[0]):
                continue
            if suite:
                suite["tests"] += 1
            idm = ID.match(name)
            prefix = family(idm.group(1)) if idm else ""
            if prefix and (rel, prefix) not in SUBJECT:
                # the title that names the family's ids, wherever it stands in the file, else the title of this suite
                mine = next((t for t in named if re.search(r"\b" + prefix + r"\d", t[0])), None)
                SUBJECT[rel, prefix] = mine[1] if mine else suite["title"] if suite else ""
                PURPOSE.setdefault(rel, (mine[2] if mine else "") or (suite["notice"] if suite else ""))
            end = next((k for k in range(i, len(code)) if code[k].startswith("    }") or code[k].rstrip() == "}"), len(code) - 1)
            tests.append({"body": hashlib.sha1("\n".join(code[i:end + 1]).encode()).hexdigest()[:12], "file": rel, "line": i + 1, "name": name, "id": idm.group(1) if idm else "",
                          "kind": kind_of(name, params), "notice": notice_above(lines, i),
                          "suite": suite["name"] if suite else ""})
    HELPERS[:] = sorted((h for h in HELPERS if not h["tests"]), key=lambda h: (h["file"], h["line"]))
    tests.sort(key=lambda t: (t["file"], t["line"]))
    return tests


def one_promise(a, b):
    """May these two tests carry one id? They may when they hold one promise, in one of the three ways the rules name."""
    campaign = ("invariant", "coverage walk")
    if a["kind"] in campaign and b["kind"] in campaign:
        if a["kind"] != b["kind"]:
            return True
        same_place = (a["file"], a["suite"]) == (b["file"], b["suite"])
        return not same_place and (a["kind"] == "coverage walk" or a["name"] == b["name"])
    if a["kind"] in campaign or b["kind"] in campaign:
        return False
    return a["file"] == b["file"] and a["kind"] != b["kind"]


def problems(tests):
    out = []
    seen = {}
    for t in tests:
        at = f"{t['file']}:{t['line']} {t['name']}"
        if not t["id"]:
            out.append(f"NO ID      {at}: name it test_<ID>_<whatItPromises>")
        else:
            other = next((o for o in seen.get(t["id"], []) if not one_promise(o, t)), None)
            if other:
                out.append(f"SAME ID    {at}: {t['id']} is also {other['file']}:{other['line']} {other['name']}. Give one of the two the "
                           f"next free number of its family (tests that hold one promise may share an id: `tests_list.py --help`)")
            seen.setdefault(t["id"], []).append(t)
        if not t["notice"]:
            out.append(f"NO NOTICE  {at}: write `/// @notice {t['id'] or '<ID>'}: <the promise, in one sentence>.` above it")
        elif t["id"] and not t["notice"].startswith(t["id"]):
            out.append(f"NOTICE     {at}: the notice opens with the test's id, `{t['id']}: ...`")
    return out


def families(tests):
    """[{prefix, subjects, files: {file: tests}, tests}], by prefix."""
    out = {}
    for t in tests:
        prefix = family(t["id"])
        if not prefix:
            continue
        f = out.setdefault(prefix, {"prefix": prefix, "subjects": [], "files": {}, "tests": 0})
        f["tests"] += 1
        f["files"][t["file"]] = f["files"].get(t["file"], 0) + 1
        subject = SUBJECT.get((t["file"], prefix), "")
        if subject and subject not in f["subjects"]:
            f["subjects"].append(subject)
    return [out[k] for k in sorted(out)]


def two_subjects(tests):
    return [f"TO CHECK   the family `{f['prefix']}` stands under {len(f['subjects'])} subjects: {'; '.join(f['subjects'])}. When they are not one "
            "subject, the next test of the smaller one opens a family of its own" for f in families(tests) if len(f["subjects"]) > 1]


def cell(text):
    return re.sub(r"(?<!\\)\|", r"\\|", " ".join(text.split()))


def render(tests, kept=""):
    count = {}
    for t in tests:
        count[t["kind"]] = count.get(t["kind"], 0) + 1
    order = ["unit", "fuzz", "invariant", "coverage walk", "symbolic"]
    parts = [f"{count[k]} {k}" + ("" if k in ("unit", "fuzz", "symbolic") or count[k] == 1 else "s") for k in order if k in count]
    L = ["# Tests list", "",
         "Generated from the test tree by `scripts/tests_list.py` of the `forkproof` skill. Do not edit it: change the",
         "test's name or its notice, then run the script again. Search this file before you write a test." + (
             " The part between the two" if kept else ""),
         *(["comment lines below is written by hand, and the script keeps it.", ""] if kept else [""]),
         f"{len(tests)} test{'' if len(tests) == 1 else 's'}" + (": " + ", ".join(parts) + "." if parts else "."), ""]
    if count.get("invariant", 0) > 1:
        L += ["This file counts test functions. `forge test` can print a smaller total: some versions of forge count the",
              "invariants of one contract as one test.", ""]
    if kept:
        L += [KEPT_OPEN, "", kept, "", KEPT_CLOSE, ""]
    fams = families(tests)
    if fams:
        L += ["## Families", "",
              "The prefix of a test's id names a subject. A new test takes the next number of its subject's family; a new prefix is",
              "for a subject that stands in no row here.", "",
              "| Prefix | Subject | Tests | Where |", "| --- | --- | ---: | --- |"]
        for f in fams:
            says = "; ".join(f["subjects"]) or "(its suite has no `@title`)"
            L.append(f"| `{f['prefix']}` | {'TO CHECK, ' + str(len(f['subjects'])) + ' subjects: ' if len(f['subjects']) > 1 else ''}{cell(says)} | {f['tests']} | "
                     + ", ".join(f"`{p}`" + (f" ({n})" if len(f["files"]) > 1 else "") for p, n in f["files"].items()) + " |")
        L.append("")
    if HELPERS:
        L += ["## Helpers", "",
              "What the tests are built on. Use one of these before you write another.", "",
              "| Helper | Kind | What it is | Where |", "| --- | --- | --- | --- |"]
        L += [f"| `{h['name']}` | {h['kind']} | {cell(h['says'].rstrip('.') + '.') if h['says'] else '(no notice)'} | `{h['file']}` |" for h in HELPERS]
        L.append("")
    by_file = {}
    for t in tests:
        by_file.setdefault(t["file"], []).append(t)
    for path, mine in by_file.items():
        fams = {}
        for t in mine:
            if family(t["id"]):
                fams[family(t["id"])] = fams.get(family(t["id"]), 0) + 1
        L += [f"## {path}", ""]
        head = []
        if PURPOSE.get(path):
            head.append(PURPOSE[path].rstrip(".") + ".")
        if fams:
            head.append("Ids: " + ", ".join(f"`{k}` ({n})" for k, n in sorted(fams.items())) + ".")
        if head:
            L += [" ".join(head), ""]
        L += [f"- `{t['name']}`: {t['notice'] or '(no notice)'}" for t in mine]
        L.append("")
    return "\n".join(L).rstrip("\n") + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    project = open_project(a.project)
    tests = scan(project)
    path = os.path.join(project.root, OUT)
    have = read(path)
    text = render(tests, kept_of(have))
    bad = problems(tests)
    if a.check:
        stale = have is not None and have != text
        for b in bad + two_subjects(tests):
            print(b)
        if stale:
            print(f"OUT OF DATE  {OUT}: run tests_list.py")
        if have is None:
            # the same word and the same outcome as check_docs.py: a list nobody generated yet is still to write,
            # not out of date, and fails only under `check_docs.py --strict`
            print(f"TO WRITE     {OUT} does not exist yet: run tests_list.py ({len(tests)} tests)")
        elif not bad and not stale:
            print(f"{OUT} is in step: {len(tests)} tests")
        sys.exit(1 if (bad or stale) else 0)
    write(path, text)
    for b in bad + two_subjects(tests):
        print(b)
    print(f"wrote {OUT}: {len(tests)} tests" + (f", {len(bad)} to correct" if bad else ""))


if __name__ == "__main__":
    main()
