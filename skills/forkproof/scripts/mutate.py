#!/usr/bin/env python3
"""Can the tests fail? Plants one bug at a time in a private copy of the project and says which test turned red.

  python3 mutate.py [project]                    run every bug of audit/mutants.json that has no result on today's code
  python3 mutate.py [project] --only M1,M4       run these, also when they have a result
  python3 mutate.py [project] --all              run every one again
  python3 mutate.py [project] --check            run nothing; exit 1 when a bug has no result on today's code, or survived
  python3 mutate.py [project] --propose [N]      read the contracts and add up to N bugs to the list (default 60): a check gone, half of
                                                 it gone, the asked amount where the arrived one counts, another payee, a write or
                                                 a step left out, a rounding, a boundary, a wrong event. Nothing runs yet
  python3 mutate.py [project] -- --match-path 'test/core/*'     everything after `--` is passed on to `forge test`

  One bug costs about one build and one run of the test suite. Several copies work side by side, so sixty bugs take about as
  long as sixty divided by the number of copies.

  --jobs N       copies that work side by side (default: a quarter of the processor's cores, at most 6)
  --threads N    threads of forge in each copy (default 2)      --timeout S   seconds a run may take (default: five times the clean run)
  --fail-fast    stop each run at its first red test: quicker, and the record then names one test of each bug
  --copy DIR     the folder of the copy (default: a temporary one, deleted at the end; --keep leaves it)

audit/mutants.json begins with `--propose` and grows by hand: the bugs that need to know what the app is for (a season paid
twice, a price read a block late) are written by a person, or by an AI a person asked. Each entry is one small change of one file:

  {"mutants": [{"id": "M1", "file": "src/Vault.sol", "find": "text that stands once in the file", "replace": "the bug",
                "what": "the shares are rounded up"}]}

`"equivalent": "the reason"` says that nobody can observe the change, and `"notReached": "the reason"` that no known input
reaches the line: such an entry is listed with its reason and not run. references/testing/invariants.md, section 12, says
which bugs pay and how to read a result.

What it does. The project is copied without its build folders, and the copy is built and tested once with no bug: a test
that is red there never counts as a kill. Then each bug is planted alone, the tests run with one fixed fuzz seed, and the
file is put back. When only fuzz tests or invariants turned red, their counterexample is run on the unchanged code: one
that is red there too shows a fault of the code or of the test, and is no kill. Your project's own files are never changed.

What it writes. audit/mutation.json after every bug, so a run that was stopped goes on where it was; a result is measured
again when its file changed, when a survivor meets a changed test, or when a test that killed it is gone. audit/MUTATION.md:
the tables between its two markers, the list "Where no bug is planted" included. A record without the markers is yours and
is left alone.

Foundry only. Exit 0 when every bug was killed or carries its reason, 1 when one survived, never ended or could not be
planted, 2 when nothing could run (no list, no forge, or the unchanged copy does not build).
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

from _common import SKILL, open_project, read, write
import _bugs
import indexer
import tests_list

START, END = "<!-- mutate.py:start -->", "<!-- mutate.py:end -->"
MARK = ".forkproof-mutate"
SEED = "0x1"
STAYS = {".git", "node_modules", "broadcast", "audit-poc", "coverage", ".forkproof"}


def digest(*texts):
    return hashlib.sha256("\0".join(t or "" for t in texts).encode("utf-8")).hexdigest()[:16]


def code_of(project, m):
    """The hash of what a result was measured on: the file the bug is planted in, and the bug."""
    return digest(read(os.path.join(project.root, m["file"])), m["find"], m["replace"])


def tests_of(project):
    return digest(*(read(p if os.path.isabs(p) else os.path.join(project.root, p)) for p in project.sources(project.test)))


def load(project):
    """(the bugs, what is wrong with the list)."""
    LIST = project.doc("mutants")
    text = read(os.path.join(project.root, LIST))
    if text is None:
        return None, [f"there is no {LIST}. Start one with mutate.py --propose, then add your own: mutate.py --help shows an entry, and references/testing/invariants.md, "
                      "section 12, says which bugs pay"]
    try:
        data = json.loads(text)
        rows = data["mutants"] if isinstance(data, dict) else data
        assert isinstance(rows, list) and all(isinstance(m, dict) for m in rows)
    except (ValueError, KeyError, AssertionError) as e:
        return None, [f"{LIST} is not JSON with a list `mutants`: {e or 'wrong shape'}"]
    bad, seen = [], set()
    for n, m in enumerate(rows):
        lacks = [k for k in ("id", "file", "find", "what") if not str(m.get(k) or "").strip()] + ([] if isinstance(m.get("replace"), str) else ["replace"])
        name = m.get("id") or f"entry {n + 1}"
        if lacks:
            bad.append(f"{LIST}: {name} has no {', '.join(f'`{k}`' for k in lacks)}")
        elif name in seen:
            bad.append(f"{LIST}: the id {name} stands twice")
        elif not project.in_src(m["file"]) or ".." in m["file"].split("/"):
            bad.append(f"{LIST}: {name} plants in {m['file']}, which is no file of {' or '.join(f'{d}/' for d in project.src_folders)}")
        seen.add(name)
    return rows, bad


def place(project, m):
    """(the file's text, "") or (None, why the bug cannot be planted)."""
    text = read(os.path.join(project.root, m["file"]))
    if text is None:
        return None, f"{m['file']} does not exist"
    n = text.count(m["find"])
    if n != 1:
        return None, f"`find` stands {n} times in {m['file']}: it must stand there exactly once" + (". The code changed: write it again" if not n else ". Take in more of the line")
    return (text, "") if m["replace"] != m["find"] else (None, "`replace` is the same as `find`")


class Copy:
    """The private copy, its own build folders, and one way to run its tests."""

    def __init__(self, project, folder, threads, extra):
        self.project, self.extra, self.threads = project, extra, threads
        self.own = not folder
        self.at = os.path.realpath(folder or tempfile.mkdtemp(prefix="forkproof-mutate-"))
        root = os.path.realpath(project.root)
        if (self.at + os.sep).startswith(root + os.sep) or (root + os.sep).startswith(self.at + os.sep):
            sys.exit(f"the copy must stand outside the project: {self.at}")
        if folder and os.path.isdir(self.at) and os.listdir(self.at) and read(os.path.join(self.at, MARK)) != root:
            sys.exit(f"{self.at} holds something this script did not write for this project: name an empty folder")
        os.makedirs(self.at, exist_ok=True)
        skip = STAYS | {project.out.split("/")[0], "cache"} | {n for n in os.listdir(root) if n.startswith(("out-", "cache-", "cache_"))}
        for name in sorted(os.listdir(root)):
            src, dst = os.path.join(root, name), os.path.join(self.at, name)
            if name in skip and name != "node_modules":
                continue
            if os.path.islink(dst) or os.path.isfile(dst):
                os.remove(dst)
            elif os.path.isdir(dst):
                shutil.rmtree(dst)
            if name in ("lib", "node_modules", "dependencies"):         # read only: nothing here writes to a library
                os.symlink(os.path.realpath(src), dst)
            elif os.path.isdir(src):
                shutil.copytree(src, dst, symlinks=True)
            else:
                shutil.copy2(src, dst)
        write(os.path.join(self.at, MARK), root)
        self.running = None

    def twin(self):
        """A second copy with the build of this one, so that nothing is compiled twice."""
        other = object.__new__(Copy)
        other.project, other.extra, other.threads, other.own, other.running = self.project, self.extra, self.threads, True, None
        other.at = os.path.realpath(tempfile.mkdtemp(prefix="forkproof-mutate-"))
        shutil.copytree(self.at, other.at, symlinks=True, dirs_exist_ok=True)
        return other

    def stop(self):
        """Forge and the compiler it started, when one still runs; nothing else."""
        p = self.running
        if p and p.poll() is None:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except (AttributeError, OSError):
                p.kill()

    def forget(self):
        """Forge replays a stored counterexample first: one of an earlier bug would pass for a kill of this one."""
        for sub in ("fuzz", "invariant"):
            shutil.rmtree(os.path.join(self.at, "cache", sub), ignore_errors=True)

    def run(self, timeout, *flags):
        """({test: kind and suite} that are red, {every test}, "") or (None, None, why there is no result)."""
        cmd = ["forge", "test", "--json", "--threads", str(self.threads), *flags, *self.extra]
        env = dict(os.environ, FOUNDRY_FUZZ_SEED=SEED, FOUNDRY_CACHE_PATH="cache", FORGE_SNAPSHOT_CHECK="false", NO_COLOR="1")
        p = subprocess.Popen(cmd, cwd=self.at, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        self.running = p
        try:
            out, err = p.communicate(timeout=timeout)
        except BaseException as e:
            self.stop()
            p.communicate()
            if isinstance(e, subprocess.TimeoutExpired):
                return None, None, "time"
            raise
        return outcome(out, err)


def outcome(out, err):
    """What a run of `forge test --json` says; the same from its plain text when a version prints no JSON."""
    start = next((i for i in (out.find("{\""), out.find("{}")) if i >= 0), -1)
    red, ran = {}, set()
    if start >= 0:
        try:
            data = json.JSONDecoder().raw_decode(out[start:])[0]
            for suite, s in data.items():
                for sig, r in (s.get("test_results") or {}).items():
                    name = sig.split("(")[0]
                    if r.get("status") == "Failure":
                        red[name if name != "setUp" else f"setUp of {suite.split(':')[-1]}"] = suite
                    if r.get("status") != "Skipped":
                        ran.add(name)
            return red, ran, ""
        except (ValueError, AttributeError):
            pass
    for m in re.finditer(r"(?m)^\s*\[(PASS|FAIL)[^\n]*?\]\s+(\w+)\(", out):
        ran.add(m.group(2))
        if m.group(1) == "FAIL":
            red[m.group(2)] = ""
    if ran:
        return red, ran, ""
    lines = [l.strip() for l in (err + "\n" + out).split("\n") if re.search(r"Error|error", l)]
    lines = [l for l in lines if re.match(r"Error \(\d+\)", l)] or lines          # the compiler's own line says the most
    return None, None, (lines[0] if lines else (err or out).strip()[-300:] or "forge printed nothing")


def drawn(names):
    return bool(names) and all(re.match(r"testFuzz|invariant|statefulFuzz", n) for n in names)


def one(copy, m, text, known, timeout, fast):
    """The result of one planted bug: {"verdict", "by", "why"}."""
    file = os.path.join(copy.at, *m["file"].split("/"))
    copy.forget()
    try:
        write(file, text.replace(m["find"], m["replace"]))
        red, _ran, why = copy.run(timeout, *(["--fail-fast"] if fast else []))
    finally:
        write(file, text)
    if red is None:
        return {"verdict": "HANG", "by": [], "why": f"the tests did not end in {timeout} seconds"} if why == "time" \
            else {"verdict": "DROPPED", "by": [], "why": "the copy does not build with it: " + why}
    by = [n for n in red if n not in known]
    if drawn(by):
        again, _ran, why = copy.run(timeout, "--match-test", "^(" + "|".join(by) + r")(\(|$)")
        both = [n for n in by if n in (again or {})]
        if len(both) == len(by):
            return {"verdict": "DROPPED", "by": [], "why": f"{', '.join(both)} is red on the unchanged code too, with the input this run found: "
                                                             "that is a fault of the code or of the test. Read it before anything else"}
        by = [n for n in by if n not in both]
    return {"verdict": "KILLED", "by": sorted(by, key=lambda n: (drawn([n]), n)), "why": ""} if by else {"verdict": "SURVIVED", "by": [], "why": "no test turned red" + (f" among those that `{' '.join(copy.extra)}` names" if copy.extra else "")}


def answered(m):
    """The entry of a bug that is not run, for the reason its writer gave."""
    for field, verdict in (("equivalent", "EQUIVALENT"), ("notReached", "NOT REACHED")):
        if str(m.get(field) or "").strip():
            return {"verdict": verdict, "by": [], "why": str(m[field]).strip()}
    return None


def current(project, m, results, tests, names):
    """The kept result of a bug, when it still says something about today's code and today's tests."""
    r = results.get(m["id"])
    if not r or r.get("code") != code_of(project, m) or r["verdict"] in ("DROPPED", "HANG"):
        return None
    if r["verdict"] == "KILLED":              # by a test that is still there, with the body it had
        body = r.get("bodies") or {}
        return r if any(n.startswith("setUp of ") or (n in names and body.get(n, names[n]) == names[n]) for n in r["by"]) else None
    return r if r.get("tests") == tests and "among those" not in r["why"] else None       # only the whole suite can say that nothing notices


def table(project, rows, results, log):
    """The text between the two markers of audit/MUTATION.md."""
    index = indexer.build(project, with_tests=False)
    fns = [f for f in index.get("functions", {}).values() if f["where"] == "src" and f["contractKind"] != "interface" and f.get("implemented", True)] if index.get("ok") else []
    ids = {t["name"]: t["id"] for t in tests_list.scan(project) if t["id"]}
    says = lambda n: f"`{ids[n]}`" if ids.get(n) else f"`{n}`"

    def turned(by):
        """Each id once: a fuzz test and its control share one."""
        by = list(dict.fromkeys(says(n) for n in by))
        return ", ".join(by[:4]) + (f" and {len(by) - 4} more" if len(by) > 4 else "")
    cell, planted, lines = tests_list.cell, set(), {}
    for m in rows:
        text = read(os.path.join(project.root, m["file"])) or ""
        at = text.find(m["find"])
        first = text[:at].count("\n") + 1 + (len(m["find"]) - len(m["find"].lstrip("\n"))) if at >= 0 else 0
        f = next((f for f in fns if f["file"] == m["file"] and f["line"] <= first <= f["endLine"]), None)
        if f and results.get(m["id"], {}).get("verdict") in ("KILLED", "SURVIVED"):
            planted.add(f["id"])
        lines[m["id"]] = f"`{f['short']}`" if f else f"`{m['file']}`"
    have = [(m, results[m["id"]]) for m in rows if m["id"] in results]
    count = {}
    for _, r in have:
        count[r["verdict"]] = count.get(r["verdict"], 0) + 1
    L = [f"Measured by `scripts/mutate.py` of the `forkproof` skill on {log.get('at', '?')}, with {log.get('forge', 'forge')} and the fuzz seed {SEED}, on a copy "
         f"where {log.get('ran', '?')} tests ran and {'none was red' if not log.get('red') else str(len(log['red'])) + ' were red before any bug was planted'}. A kill is a fact about the code of that day: "
         "the script runs a bug again when its file changed.", "",
         f"{len(rows)} bug{'' if len(rows) == 1 else 's'} in the list: " + (", ".join(f"{n} {v.lower()}" for v, n in sorted(count.items())) or "none has a result yet")
         + (f"; {len(rows) - len(have)} without a result" if have and len(have) < len(rows) else "") + "."]
    if log.get("red"):
        L += ["", "Red before any bug was planted, and counted as no kill: " + ", ".join(says(n) for n in log["red"]) + "."]
    rest = [(m, r) for m, r in have if r["verdict"] != "KILLED"]
    L += ["", "### Not killed", ""]
    if rest:
        L += ["| Bug | Where | What is planted | Result | Why |", "| --- | --- | --- | --- | --- |"]
        L += [f"| {cell(m['id'])} | {lines[m['id']]} | {cell(m['what'])} | {r['verdict']} | {cell(r['why'])} |" for m, r in rest]
    else:
        L.append("None: every bug that ran turned a test red." if have else "No bug has run yet.")
    killed = [(m, r) for m, r in have if r["verdict"] == "KILLED"]
    if killed:
        L += ["", "### Killed", "", "| Bug | Where | What is planted | Turned red |", "| --- | --- | --- | --- |"]
        L += [f"| {cell(m['id'])} | {lines[m['id']]} | {cell(m['what'])} | {turned(r['by'])} |" for m, r in killed]
    L += ["", "### Where no bug is planted", ""]
    if not index.get("ok"):
        L.append("The contracts do not compile, so the functions could not be listed.")
        return "\n".join(L)
    free = {}
    for f in sorted(fns, key=lambda f: (f["file"], f["line"])):
        if f["id"] not in planted:
            free.setdefault(f["file"], []).append(f["short"])
    L.append("Nothing here says whether a test would notice a mistake in these functions. A reviewer begins with them." if free else "Every function of the contracts holds at least one bug that ran.")
    if free:
        L += [""] + [f"- `{file}`: " + ", ".join(f"`{n}`" for n in names) + "." for file, names in free.items()]
    return "\n".join(L)


def record(project, block):
    """Put the tables into audit/MUTATION.md. A record without the markers belongs to its writer."""
    DOC = project.doc("mutation")
    path = os.path.join(project.root, DOC)
    text = read(path)
    if text is None:
        text = read(os.path.join(SKILL, "assets", "project", "audit", "MUTATION.md"))
    if START not in text or END not in text:
        print(f"kept        {DOC}: it has no line `{START}` and no line `{END}`, so it was left as it is. Put both where the tables belong, and run this again")
        return
    head, _, tail = text.partition(START)
    write(path, head + START + "\n" + block + "\n" + END + tail.partition(END)[2])
    print(f"wrote       {DOC}")


def propose(project, limit):
    """Add bugs read off the contracts to the list. What a person wrote there stays."""
    LIST = project.doc("mutants")
    path = os.path.join(project.root, LIST)
    rows, bad = load(project) if os.path.exists(path) else ([], [])
    if bad:
        print("\n".join(bad))
        sys.exit(2)
    index = indexer.build(project, with_tests=False)
    if not index.get("ok"):
        sys.exit("the contracts do not compile, so no bug can be read off them")
    new, could = _bugs.propose(project, index, rows, limit)
    data = project._read_json(path) or {}
    data = {"mutants": data} if isinstance(data, list) else data
    data["mutants"] = rows + new
    write(path, json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    by = {}
    for m in new:
        by.setdefault(m["kind"], []).append(m["id"])
    for kind, what in _bugs.KINDS:
        if kind in by:
            print(f"{len(by[kind]):4}  {what}")
    print(f"added {len(new)} of the {could} bugs that can be read off this code to {LIST}" + (f"; --propose {could} adds the rest" if could > len(new) else "")
          + ".\nRun them with mutate.py. For each survivor: write the missing test, or say in `equivalent` why nobody can observe it. Then add the bugs only you can think of.")


def main():
    args, extra = sys.argv[1:], []
    if "--" in args:
        args, extra = args[:args.index("--")], args[args.index("--") + 1:]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--only", default="")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--propose", nargs="?", const="60", metavar="N")
    ap.add_argument("--jobs", type=int, default=0)
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--timeout", type=int, default=0)
    ap.add_argument("--fail-fast", action="store_true")
    ap.add_argument("--copy", default="")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args(args)
    project = open_project(a.project)
    if a.propose is not None:
        return propose(project, int(a.propose) if a.propose.isdigit() else 60)
    rows, bad = load(project)
    if rows is None or bad:
        print("\n".join(bad))
        sys.exit(2)
    LIST, LOG = project.doc("mutants"), project.doc("mutationLog")
    log = project._read_json(os.path.join(project.root, LOG)) or {}
    results = log.get("results") if isinstance(log.get("results"), dict) else {}
    tests, names = tests_of(project), {t["name"]: t["body"] for t in tests_list.scan(project)}
    only = [x.strip() for x in a.only.split(",") if x.strip()]
    lost = [x for x in only if x not in {m["id"] for m in rows}]
    if lost:
        sys.exit(f"{LIST} has no bug {', '.join(lost)}")

    results = {k: v for k, v in results.items() if k in {m["id"] for m in rows}}
    todo = []
    for m in rows:
        said = answered(m)
        if said:
            results[m["id"]] = dict(said, code=code_of(project, m))
        elif (m["id"] in only) if only else (a.all or current(project, m, results, tests, names) is None):
            todo.append(m)
    open_ = lambda: [m["id"] for m in rows if results.get(m["id"], {}).get("verdict") not in ("KILLED", "EQUIVALENT", "NOT REACHED")]
    if a.check:
        old = {m["id"] for m in todo}
        for m in rows:
            r = results.get(m["id"])
            if m["id"] in old:
                print(f"NOT MEASURED  {m['id']} ({m['what']}): " + ("it has no result" if not r else "its last run gave no result" if r["verdict"] in ("DROPPED", "HANG") else "the code or the tests changed since its result") + ": run mutate.py")
            elif r["verdict"] == "SURVIVED":
                print(f"SURVIVED      {m['id']} ({m['what']}): write the missing test, or its reason as `equivalent` in {LIST}")
        if not old and not open_():
            print(f"{len(rows)} bugs, each killed or explained, on today's code")
        sys.exit(1 if old or open_() else 0)

    def save():
        write(os.path.join(project.root, LOG), json.dumps(dict(log, about=f"Written by mutate.py: the result of each bug of {LIST}, and the code it was measured on.",
                                                              results=results), indent=1, ensure_ascii=False) + "\n")

    if todo:
        if project.kind != "foundry" or not shutil.which("forge"):
            print("this script runs the tests with forge, and " + ("this is not a Foundry project" if project.kind != "foundry" else "forge is not installed or not on the PATH"))
            sys.exit(2)
        copy = Copy(project, a.copy, a.threads, extra)
        copies = [copy]
        try:
            print(f"the copy: {copy.at}\nthe clean run, with no bug planted", flush=True)
            began = time.time()
            red, ran, why = copy.run(a.timeout or 7200)
            took = time.time() - began
            if red is None or not ran:
                print("the unchanged copy gives no result, so no bug was planted: " + ("it did not end in time" if why == "time" else why or "no test ran"))
                sys.exit(2)
            timeout = a.timeout or max(120, int(took * 5))
            version = subprocess.run(["forge", "--version"], capture_output=True, text=True).stdout.split("\n")[0].replace("Version:", "").strip()
            version = " ".join(version.split("-")[0].split()) if version else "forge"
            log.update(at=datetime.date.today().isoformat(), forge=version if version.startswith("forge") else "forge " + version, ran=len(ran), red=sorted(red), flags=extra)
            print(f"{len(ran)} tests in {took:.0f} seconds" + (f"; red already, and no kill: {', '.join(sorted(red))}" if red else ", all green"), flush=True)
            fast = a.fail_fast and not red
            if a.fail_fast and red:
                print("--fail-fast is left out: a run could stop at a test that is red already")
            jobs = max(1, min(a.jobs or min(6, (os.cpu_count() or 4) // 4), len(todo)))
            copies += [copy.twin() for _ in range(jobs - 1)]
            if jobs > 1:
                print(f"{jobs} copies work side by side", flush=True)
            waiting, one_at_a_time, broke, done = list(todo), threading.Lock(), [], []

            def work(at):
                while True:
                    with one_at_a_time:
                        if not waiting or broke:
                            return
                        m = waiting.pop(0)
                    try:
                        text, why = place(project, m)
                        r = {"verdict": "DROPPED", "by": [], "why": why} if text is None else one(at, m, text, set(red), timeout, fast)
                    except BaseException as e:
                        broke.append(e)
                        return
                    with one_at_a_time:
                        results[m["id"]] = dict(r, code=code_of(project, m), tests=tests, at=datetime.date.today().isoformat(),
                                                bodies={n: names[n] for n in r["by"] if n in names})
                        save()
                        done.append(m["id"])
                        print(f"{len(done)}/{len(todo)}  {r['verdict']:9} {m['id']}: {m['what']}" + (f" [{', '.join(r['by'][:3])}{' and ' + str(len(r['by']) - 3) + ' more' if len(r['by']) > 3 else ''}]" if r["by"] else f" ({r['why']})"), flush=True)
            crew = [threading.Thread(target=work, args=(c,), daemon=True) for c in copies]
            for t in crew:
                t.start()
            for t in crew:
                while t.is_alive():
                    t.join(0.5)                                  # in steps, so that Ctrl-C is heard
            if broke:
                raise broke[0]
        finally:
            for c in copies:
                c.stop()
                if c.own and not a.keep:
                    shutil.rmtree(c.at, ignore_errors=True)
                else:
                    print(f"the copy stays in {c.at}")
    else:
        print("every bug of the list has a result on today's code; --all runs them again")
    # a proposed bug that does not build says nothing about the tests: it leaves the list by itself
    gone = [m["id"] for m in rows if m.get("kind") and results.get(m["id"], {}).get("why", "").startswith("the copy does not build")]
    if gone:
        rows = [m for m in rows if m["id"] not in gone]
        results = {k: v for k, v in results.items() if k not in gone}
        write(os.path.join(project.root, LIST), json.dumps({**(project._read_json(os.path.join(project.root, LIST)) or {}), "mutants": rows}, indent=1, ensure_ascii=False) + "\n")
        print(f"taken out   {', '.join(gone)}: proposed, and the code does not build with {'it' if len(gone) == 1 else 'them'}")
    save()
    record(project, table(project, rows, results, log))
    left = open_()
    if left:
        print(f"{len(left)} to answer: {', '.join(left)}. A survivor needs the missing test, or its reason as `equivalent` in {LIST}")
    sys.exit(1 if left else 0)


if __name__ == "__main__":
    main()
