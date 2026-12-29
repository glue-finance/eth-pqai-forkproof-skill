#!/usr/bin/env python3
"""The review of a smart contract project: as a local app in the browser, or as a report in the terminal.

  python3 review.py [project]              start the app on http://127.0.0.1:4680 and open it
  python3 review.py                        the same for the folder you are in; with no contract there, it opens the
                                           skill's example with the window that explains how to start
  python3 review.py [project] --no-open    start it without opening a browser
  python3 review.py [project] --report     print the review as Markdown and stop (what an agent reads first)
  python3 review.py [project] --report --only crops
                                           one section of the report: entries, checks, auditors, crops, forks,
                                           gas, tests, proofs or docs
  python3 review.py [project] --json       print everything the pages show, as JSON
  python3 review.py [project] --check      print one line per open point and exit 1 when a check fails
  python3 review.py [project] --left [N]   print what is left for the AI that runs the skill: every place to read with its
                                           code and the command that writes the answer (with N, the first N places), the
                                           contracts whose project is not named yet, the questions that are not decided
  python3 review.py [project] --answer RULE FUNCTION --ok --note "a whole sentence: what was read, and why it is right here"
  python3 review.py [project] --answer RULE FUNCTION --issue --note "what is wrong (F-2)"
  python3 review.py [project] --answer RULE FUNCTION --clear
                                           write, or remove, the answer to one place a check marked: RULE and FUNCTION as
                                           `--check` prints them (`ID-1 Bank.sweep`). The answer is kept with a hash of
                                           the function and is asked again when the function changes. A place that BREAKS a
                                           rule stays a broken rule with an --ok: it is named with its reason until the
                                           code changes.
                                           A question that settles several places is answered the same way, once: its rule
                                           is LOCK or HELPER, as `--check` prints it (`LOCK Bank.enter`).
  python3 review.py [project] --answers FILE
                                           write many answers after one reading of the code. FILE is a JSON list of
                                           {"rule": "ID-1", "place": "Bank.sweep", "state": "ok" or "issue", "note": "why"}:
                                           `place` is the function as `--check` prints it, or the place's key. Nothing is
                                           written when one entry names no place, or two, or gives no reason.

`project` is the folder that holds foundry.toml, hardhat.config.* or a `src/` or `contracts/` folder; default: here.
When the skill's example is open at the address, the example closes and the project takes its place, in the same page.
Nothing leaves the machine: the server listens on 127.0.0.1, and the page loads no outside file.
"""
import argparse
import json
import os
import re
import shlex
import sys
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "app", "server"))

import answered  # noqa: E402
import checks  # noqa: E402
import compiler  # noqa: E402
import gas  # noqa: E402
import left  # noqa: E402
import proofs  # noqa: E402
import roadmap  # noqa: E402
import serve  # noqa: E402
from _common import open_project  # noqa: E402

SECTIONS = ("entries", "checks", "auditors", "crops", "forks", "gas", "tests", "proofs", "docs")


def _n(count, word):
    """`1 contract`, `2 contracts`."""
    return f"{count:,} {word}" + ("" if count == 1 else "s")


# The bug classes to read first, by what the code does. (file under references/audit/bug-classes/, why, the names of
# functions that show it, the kinds of the on-chain / off-chain map that show it, the facts that show it)
FIRST_READS = [
    ("10-lending.md", "it lends against collateral", r"borrow|liquidat|repay|collateral|health|debt", (), ()),
    ("06-share-vault-economics.md", "it issues shares of pooled assets", r"redeem|totalAssets|convertTo|sharesOf|preview(Deposit|Withdraw|Mint|Redeem)", (), ()),
    ("11-staking-and-rewards.md", "it pays rewards over time", r"^_?(stake|unstake|earned|getReward|claimReward|notifyReward|harvest)|reward", (), ()),
    ("08-oracles-flash-loans-amm.md", "it reads a price", r"flash", ("oracle", "ammprice"), ()),
    ("13-signatures-and-replay.md", "it checks a signature", "", ("signature",), ()),
    ("14-cross-chain.md", "it acts on messages from another chain", "", ("bridge",), ()),
    ("12-clones-proxies-storage.md", "its code can change, or it deploys contracts", r"^(initialize|initialise|init)$", ("upgrade",), ("create", "delegatecall")),
    ("15-centralisation-and-settings.md", "a key can change or stop something", "", ("role", "pause"), ()),
    ("19-integrating-another-protocol.md", "it calls another protocol's contracts", "", ("protocol",), ()),
    ("03-measured-deltas-and-token-weirdness.md", "it moves tokens", "", ("token",), ()),
    ("16-external-calls-and-payments.md", "it pays the coin or makes low-level calls", "", (), ("valuecall", "stipend", "lowcall")),
    ("04-reentrancy.md", "it writes state after calling out", "", (), ("writeAfterCall",)),
    ("09-plugins-and-posted-price-markets.md", "it runs as a hook or a plug-in of a host", r"^(before|after)(Swap|Initialize|AddLiquidity|RemoveLiquidity|Donate)|^unlockCallback$|Callback$", (), ()),
    ("17-low-level-assembly-casts.md", "it uses assembly or narrowing casts", "", (), ("asm", "downcast")),
    ("07-dos-and-griefing.md", "it loops over a list that can grow, or pays inside a loop", "", (), ("loop",)),
    ("05-rounding-precision-units.md", "it multiplies and divides amounts", "", (), ("muldiv", "divmul")),
]


def first_reads(d):
    """[(file, why, where)] for the classes this code shows, most specific first."""
    fns = [f for f in d["index"]["functions"].values() if f["where"] == "src" and f["contractKind"] != "interface"]
    kinds = {i["kind"]: i for i in d["depend"]["items"]}
    out = []
    for name, why, pat, by_kind, by_fact in FIRST_READS:
        where = []
        if pat:
            where += [f["short"] for f in fns if re.search(pat, f["name"])]
        for k in by_kind:
            where += [p_["short"] for p_ in kinds.get(k, {}).get("places", [])]
        for f in fns:
            if any(q["k"] in by_fact and (q["k"] != "loop" or q.get("over")) for q in f["facts"]):
                where.append(f["short"])
        seen = []
        for w in where:
            if w not in seen:
                seen.append(w)
        if seen:
            out.append((name, why, seen))
    return out


def whole(text, limit):
    """The first sentences of `text` that fit in `limit` characters. A first sentence longer than that stays whole:
    a report never stops in the middle of a sentence or of an address."""
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z`(\"'])", text)
    out = parts[0]
    for part in parts[1:]:
        if len(out) + 1 + len(part) > limit:
            break
        out += " " + part
    return out


def clip(text, limit):
    """`text` cut at a word's end, with a mark that says it was cut."""
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0] + " …"


def has_contracts(path):
    p = compiler.Project(os.path.abspath(path))
    return bool(p.sources(p.src))


def the_example():
    """What the app opens for a person who has no contract yet: the example, whose first window says how to start."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "examples", "vault")
    if not os.path.isdir(path):
        return open_project(".")  # the skill was copied without its example: say what is missing here
    print("There is no contract in this folder yet, so this opens the example. Its first window says how to start yours.\n"
          "Once you have a contract, run the same command from your project's folder: your project takes its place.")
    return open_project(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=None)
    ap.add_argument("--port", type=int, default=4680)
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--only", choices=SECTIONS, help="with --report: print this section alone")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--left", nargs="?", type=int, const=0, default=None, metavar="N",
                    help="print what is left for the AI that runs the skill, with its code. With N: the first N places of the audit checks")
    ap.add_argument("--answer", nargs=2, metavar=("RULE", "FUNCTION"))
    ap.add_argument("--answers", metavar="FILE")
    ap.add_argument("--ok", action="store_true")
    ap.add_argument("--issue", action="store_true")
    ap.add_argument("--clear", action="store_true")
    ap.add_argument("--note", default="")
    ap.add_argument("--by", default="the command line", help="who writes the answer (shown beside it in the page)")
    a = ap.parse_args()

    app = not (a.answer or a.answers or a.report or a.json or a.check or a.left is not None)
    project = the_example() if app and a.project is None and not has_contracts(".") else open_project(a.project or ".")

    if a.answer:
        return answer(project, a)
    if a.answers:
        return answer_many(project, a)

    if a.report or a.json or a.check or a.left is not None:
        data = serve.build_all(project)
        if a.json:
            print(json.dumps(data, indent=1))
            return 0
        if not data["ok"]:
            print("The contracts do not compile, so nothing was read:\n")
            for e in data["errors"][:10]:
                print("  " + str(e).strip().replace("\n", "\n  "))
            return 2
        if a.check:
            return check(data)
        if a.left is not None:
            print(left.run(data, project, a.by if a.by != "the command line" else "NAME-OF-THE-AI", a.left), flush=True)
            return 0
        print(report(data, a.only), flush=True)
        if not a.only and not data["example"]:
            # on the error stream, so that a report saved to a file or pasted into a chat holds no path of this machine
            print(f"For the person: the same review as a page. Open it, or give them this command:\n"
                  f"  python3 {shlex.quote(os.path.abspath(__file__))} {shlex.quote(project.root)}", file=sys.stderr)
        return 0

    try:
        httpd, port, state, replaced = serve.serve(project, a.port, echo=lambda line: print(line, file=sys.stderr, flush=True))
    except PermissionError:
        sys.exit(f"The review app cannot open here: this program is not allowed to open a local port (127.0.0.1:{a.port}). "
                 "The sandbox that an AI runs its commands in often refuses that; nothing is wrong with the project.\n"
                 "Either the AI asks the person to let this one command run outside the sandbox, or the person runs it in "
                 "their own terminal:\n"
                 f"  python3 {shlex.quote(os.path.abspath(__file__))} {shlex.quote(project.root)}\n"
                 "The same review as text needs no port: add --report.")
    except OSError as e:
        sys.exit(f"The review app cannot open: no free port between {a.port} and {a.port + 19} ({e}). Give another with --port.")
    url = f"http://127.0.0.1:{port}/"
    print(f"Review of {project.name}: {url}")
    if replaced:
        print("The example was open at this address. It is closed, and a page left open on it now shows this project.")
    print("It reads the project again whenever a file changes. Stop it with Ctrl-C.", flush=True)
    if not a.no_open:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        httpd.serve_forever()
        print("The example is closed: the app was started on a project and took this address.")
    except KeyboardInterrupt:
        print()
    finally:
        httpd.server_close()
    return 0


def places(hits, rule, fn):
    """The places a check marked that `rule` and `fn` name: the function as --check prints it, its contract, or the key. A
    question several places wait for (answered.py) can name two functions: either one names it."""
    return [h for h in hits if h["rule"] == rule and
            (fn in (h.get("short"), h.get("contract"), h["key"], *(h.get("short") or "").split(" + ")) or h["key"].split("|", 1)[-1].startswith(fn + "("))]


def questions(d):
    """Everything that can be answered: each place a check marked, and each question several places wait for."""
    return d["checks"]["hits"] + d["checks"]["asks"]


def answer_many(project, a):
    """Write the answers of a file after one reading of the code. All of them stand, or nothing is written."""
    try:
        with open(a.answers, encoding="utf-8") as fh:
            wanted = json.load(fh)
        assert isinstance(wanted, list) and all(isinstance(w, dict) for w in wanted)
    except (OSError, ValueError, AssertionError):
        sys.exit(f"{a.answers} is not a JSON list of answers: [{{\"rule\": \"ID-1\", \"place\": \"Bank.sweep\", \"state\": \"ok\", \"note\": \"why\"}}]")
    data = serve.build_all(project)
    if not data["ok"]:
        sys.exit("the contracts do not compile, so no place can be answered")
    todo, wrong = [], []
    for n, w in enumerate(wanted, 1):
        rule, fn, state, note = str(w.get("rule", "")).upper(), str(w.get("place", "")), w.get("state"), str(w.get("note", "")).strip()
        hits = places(questions(data), rule, fn)
        if state not in ("ok", "issue"):
            wrong.append(f"entry {n} ({rule} {fn}): `state` is ok or issue")
        elif short_of(state, note):
            wrong.append(f"entry {n} ({rule} {fn}): {short_of(state, note)}")
        elif len(hits) != 1:
            wrong.append(f"entry {n}: {'no place' if not hits else str(len(hits)) + ' places'} of {rule} in `{fn}`"
                         + ("" if not hits else ": name one by its key, " + ", ".join(h["key"] for h in hits)))
        else:
            todo.append((hits[0], state, note))
    if wrong:
        sys.exit("\n".join(wrong) + f"\nNothing was written: correct {a.answers} and run it again")
    stays = [h for h, state, _ in todo if state == "ok" and h["sev"] == "fail"]
    for h, state, note in todo:
        res = serve.write_answer(project, {"key": h["key"], "state": state, "note": note, "hash": h.get("hash", ""), "by": a.by})
        if not res.get("ok"):
            sys.exit(res.get("error", "an answer was not written"))
    print(f"wrote {len(todo)} answers into .forkproof/review.json")
    if stays:
        print(f"{len(stays)} of these places break{'s' if len(stays) == 1 else ''} a rule: a written reason does not change the code, so each stays named as a broken rule ("
              + ", ".join(f"{h['rule']} {h.get('short') or h.get('contract')}" for h in stays[:8]) + (", ..." if len(stays) > 8 else "") + ")")
    return 0


def short_of(state, note):
    """What a written answer lacks, or "": a reason somebody else can check later. "It is right here" needs a whole sentence."""
    if state == "ok" and not answered.sentence(note):
        return "`ok` needs its reason in a whole sentence (five words or more): what was read, and what it showed"
    return "" if len(note.strip()) >= 12 else "an answer needs its reason, in 12 characters or more"


def answer(project, a):
    """Write one answer from the command line. It needs a reason: an answer nobody can read back is no answer."""
    if sum([a.ok, a.issue, a.clear]) != 1:
        sys.exit("say one of --ok (it is right, for the reason in --note), --issue (it is wrong) or --clear")
    lacks = "" if a.clear else short_of("ok" if a.ok else "issue", a.note)
    if lacks:
        sys.exit(f"{lacks}: --note \"one sentence that says what you read and why it is right here, or what is wrong\"")
    data = serve.build_all(project)
    if not data["ok"]:
        sys.exit("the contracts do not compile, so no place can be answered")
    rule, fn = a.answer[0].upper(), a.answer[1]
    hits = places(questions(data), rule, fn)
    if len(hits) != 1:
        near = [h for h in questions(data) if h["rule"] == rule] or questions(data)
        lines = "\n".join(f"  {h['rule']} {h.get('short') or h.get('contract')}   (key: {h['key']})" for h in near[:20])
        sys.exit(f"{'no place' if not hits else str(len(hits)) + ' places'} of {rule} in `{fn}`. "
                 f"Name one of these (the key in place of the function when two share a name):\n{lines}")
    h = hits[0]
    state = "" if a.clear else ("ok" if a.ok else "issue")
    res = serve.write_answer(project, {"key": h["key"], "state": state, "note": "" if a.clear else a.note.strip(),
                                       "hash": h.get("hash", ""), "by": a.by})
    if not res.get("ok"):
        sys.exit(res.get("error", "the answer was not written"))
    place = f"{h['rule']} {h.get('short') or h.get('contract')} {h['file']}:{h['line']}"
    print(f"removed the answer to {place} from .forkproof/review.json" if a.clear else
          f"answered ({state}) {place}; kept in .forkproof/review.json")
    if state == "ok" and h["sev"] == "fail":
        print("This place breaks a rule. A written reason does not change the code, so it stays named as a broken rule, with this reason, until the code changes.")
    return 0


def check(d):
    c, r, dc, p = d["checks"], d["roadmap"], d["docs"], d["plan"]
    fails, looks = checks.waiting(c["hits"], c["asks"])
    s = c["summary"]
    for h in fails:
        said = h.get("answer") or {}
        print(f"FAIL  {h['rule']}  {h['short'] or h['contract']}  {h['file']}:{h['line']}"
              + ("  (recorded as an issue: " + clip(said["note"], 80) + ")" if said.get("state") == "issue" and not said.get("stale") else ""))
    for h in looks:
        print(f"LOOK  {h['rule']}  {h['short'] or h['contract']}  {h['file']}:{h['line']}"
              + (f"  (one answer for {_n(len(h['places']), 'place')} of {' and '.join(h['rules'])}: {h['asks']})" if h.get("places") else "")
              + (f"  (asked again: the code changed after the answer of {h['answer'].get('at') or 'an unknown day'})" if (h.get("answer") or {}).get("stale") else ""))
    issues = [h for h in questions(d) if (h.get("answer") or {}).get("state") == "issue" and not h["answer"]["stale"]]
    for h in issues:
        if h not in fails:
            print(f"ISSUE {h['rule']}  {h['short'] or h['contract']}  {h['file']}:{h['line']}  ({clip(h['answer']['note'], 80)})")
    for m in dc["outOfStep"]:
        print(f"DOCS  {m}")
    for m in r["ties"]["unknownKeys"]:
        print(f"TIES  `{m}` is no row of the registry")
    for m in r["ties"]["missingTests"]:
        print(f"TIES  {m} is no test of the test tree")
    for m in d["depend"]["missing"]:
        print(f"DEPS  {m} is no function of the code")
    # what never fails the gate and is never passed over: a broken rule with a reason, and an answer the code does not bear out
    kept = [h for h in c["hits"] if answered.excused(h)]
    for h in kept:
        print(f"KEPT  {h['rule']}  {h['short'] or h['contract']}  {h['file']}:{h['line']}  (breaks a rule, with a written reason: {clip(h['answer']['note'], 120)})")
    other = [q for x in d["crops"]["properties"] for q in x["questions"] if q.get("other") and not q.get("as")]
    for q in other:
        print(f"CROPS {q['id']}  {q['title']}: `{q['other']['answer']}` is written in .forkproof/dependencies.json and does not count; the scan reads `{q['answer']}`. {q['other']['why']}")
    for m in d["crops"]["refused"]:
        print(f"CROPS {m}")
    for m in d["depend"]["unknownKinds"]:
        print(f"DEPS  {m} is no kind the map knows (the kinds are listed in references/design/onchain-offchain.md, section 3); "
              "it is shown under \"Outside the contracts\"")
    for m in settings_notes(d["index"]["project"]):
        print(f"CONF  {m}")
    print(f"── {len(fails)} failing, " + (f"{_n(len(kept), 'more broken rule')} with a written reason, " if kept else "") + f"{len(looks)} to read and answer, {len(issues)} recorded as an issue, {len(dc['outOfStep'])} names out of step, "
          f"{p['summary']['owed']} plan lines owed, {r['summary']['scheduledOwed']} scheduled fork changes unanswered")
    print(f"   of the {_n(s['fail'] + s['look'], 'place')} the audit checks ask about: {s['answered']} have a written answer, {s['provedAlone']} more are settled by the code itself"
          + (f", {s['grouped']} more by one answer for several places" if s["grouped"] else "") + f", {s['waiting']} wait. {_n(s['note'], 'note')} beside them")
    return 1 if fails or dc["outOfStep"] or r["ties"]["unknownKeys"] or r["ties"]["missingTests"] else 0


def settings_notes(pr):
    """What the build's configuration leaves to a default that differs between releases of the tools."""
    notes = []
    if pr.get("kind") == "foundry" and "isolate" not in pr.get("profile", {}):
        notes.append("foundry.toml does not say `isolate`: forge's own default differs between releases (forge 1.10.1 runs each call "
                     "of a test as a transaction of its own, earlier releases ran a test as one), so a test of two calls in one "
                     "transaction passes or fails by the forge that runs it. Write `isolate = false` "
                     "(references/testing/compiler-pitfalls.md, section 3)")
    rules = str(pr.get("profile", {}).get("hardfork") or "").strip('" ').lower()
    if pr.get("kind") == "foundry" and (not rules or rules in gas.OLDER):
        notes.append(f"foundry.toml {'says `hardfork = ' + chr(34) + rules + chr(34) + '`' if rules else 'does not say `hardfork`'}, so the tests run "
                     "on the rules before Glamsterdam. Write `hardfork = \"amsterdam\"` (forge 1.10.1 or newer; it changes the engine that runs "
                     "the tests, not the bytecode), or the rules of the chain you deploy on when that chain has not adopted them "
                     "(references/testing/framework.md, step 0)")
    return notes


def gas_lines(g):
    """The gas of every measured function beside a token transfer, a Uniswap swap and an OpenSea sale."""
    marks = g["landmarks"]["list"]
    L = ["## Gas", ""]
    measured = [f for f in g["functions"] if f["now"].get("amsterdam")]
    if g["oldRules"]:
        L += ["THE GAS WAS MEASURED UNDER THE RULES BEFORE GLAMSTERDAM, so it is not shown. Run `gas_table.py` again: it measures "
              "under Glamsterdam's.", ""]
    if not measured:
        return L + ["No gas test measured a function yet. `gas_table.py` runs the project's gas tests and writes the table "
                    "(`references/testing/gas-and-size.md`).", ""]
    q = g["quality"]
    if q:
        L += [f"**{q['title']}:** " + (f"{q['low']}%" if q["low"] == q["high"] else f"from {q['low']}% to {q['high']}%") + f" of a Uniswap swap, under Glamsterdam's rules. {q['rests']}", ""]
    L += ["What a function costs under Glamsterdam's rules, and that figure as a share of three calls measured under the same rules on "
          "Ethereum's own contracts: " + ", ".join(f"{m['one']} ({m['amsterdam']['paid']:,})" for m in marks) + ".", "",
          "A function measured in several situations shows the cheapest and the dearest, unless the project names its usual call.", "",
          "| Function | Who may call | Gas | of it, new state | " + " | ".join(f"of {m['one']}" for m in marks) + " |",
          "| --- | --- | --- | --- |" + " --- |" * len(marks)]
    for f in measured:
        x, rows = f["now"]["amsterdam"], gas.priced(f["rows"].get("amsterdam", []))
        ends = sorted(rows, key=lambda r: r["paid"])[::len(rows) - 1] if x["pick"] == "one of them" and x["from"] == "ledger" and len(rows) > 1 else [x]
        both = lambda say: " to ".join(dict.fromkeys(say(r) for r in ends))
        L.append(f"| `{f['short']}` | {'anyone' if f['open'] else 'a role'} | {both(lambda r: format(r['paid'], ','))} | {both(lambda r: format(r['state'], ',')) if 'state' in x else 'not split'} | "
                 + " | ".join(both(lambda r: f"{round(100 * r['paid'] / m['amsterdam']['paid'])}%") for m in marks) + " |")
    missing = [f["short"] for f in g["functions"] if f["mutating"] and "inside" not in f and f not in measured]
    if missing:
        L += ["", "No gas test measured: " + ", ".join(f"`{n}`" for n in missing) + "."]
    return L + ["", "What can move a price later, and the reads, are on the app's page \"Gas\".", ""]


def auditors_lines(a):
    """The sweep and the firms' public lists: how many rows have an answer."""
    s, L = a["summary"], ["## The sweep and the auditors' public lists", ""]
    if not s["total"]:
        code = f" The code answers {s['byCodeAll']} of them by itself." if s["byCodeAll"] else ""
        return L + [f"None was started. The sweep and the lists of {s['lists']} firms hold {s['all']:,} questions.{code} `auditors.py --start` writes {'the others' if code else 'them'} into `.forkproof/`. No firm audited this project.", ""]
    code = f", {s['code']} of them by the code alone" if s["code"] else ""
    L += [f"{s['answered']:,} of {s['total']:,} rows answered{code}: {s['test']:,} held by a test, {s['reading']:,} by reading. The questions are the firms' public ones; no firm audited this project.", "", "| List | Rows | Held by a test | Answered by reading | By the code alone | False today | No answer yet | Of these, on the day you deploy or by a person |",
          "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    L += [f"| {x['firm']} | {x['total']} | {x['held']['test']} | {x['held']['reading']} | {x['held']['code']} | {x['count']['finding']} | {x['count']['open']} | {sum(x['later'].values()) or ''} |" for x in a["lists"] if x["started"]]
    later = [x["key"] for x in a["lists"] if not x["started"]]
    return L + ["", *([f"Not started: {', '.join(later)}.", ""] if later else []), *[f"- Does not stand: {p}" for p in a["problems"][:20]], *([""] if a["problems"] else [])]


def report(d, only=None):
    ix, c, dep, r, dc, p = d["index"], d["checks"], d["depend"], d["roadmap"], d["docs"], d["plan"]
    fns = ix["functions"]
    pr = ix["project"]
    head = [f"# Review of {pr['name']}", ""]
    if d["example"]:
        head += ["THIS IS THE EXAMPLE THAT SHIPS WITH THE SKILL, not the person's project. Run the report on the folder of their own app.", ""]
    if d["sample"]:
        head += ["THE PROJECT HAS NO CONTRACT OF ITS OWN YET: `Counter` is the sample that `forge init` writes. Nothing below is about "
                 "the person's app.", ""]
    S = {k: [] for k in SECTIONS}
    L = S["entries"]
    src_contracts = [x for x in ix["contracts"].values() if x["where"] == "src" and x["kind"] == "contract"]
    head += [f"- Read by {ix['how']} in {ix['buildSeconds']} s; {pr['kind']} project, sources in `{pr['src']}/`, tests in `{pr['test']}/`"
          + (f", commit {pr['commit']}" if pr.get("commit") else "") + ("" if not pr.get("dirty") else f", {len(pr['dirty'])} source files changed since"),
          f"- {_n(len(src_contracts), 'contract')}, {_n(len([f for f in fns.values() if f['where'] == 'src']), 'function')}, "
          f"{_n(len(ix['entryPoints']), 'entry point')}, {p['summary']['told']}"
          + ("" if ix.get("testsOk", True) else " (THE TESTS DO NOT COMPILE: the contracts were read alone)"),
          "- " + roadmap.expiry_line(r)]
    # a folder of the source folder that is test code, or only named like it: said, never dropped in silence
    head += ["- " + x["says"] for x in (ix.get("aside") or {}).get("aside", []) + (ix.get("aside") or {}).get("kept", [])] + [""]
    reads = first_reads(d)
    if reads:
        head += ["Bug classes to read first, by what this code does (each file is under `references/audit/bug-classes/`; the sweep "
                 "of an audit still walks all of them):", ""]
        head += [f"- `{name}`: {why} ({', '.join('`' + w + '`' for w in where[:4])}{', ...' if len(where) > 4 else ''})"
                 for name, why, where in reads]
        head.append("")

    L += ["## Entry points", "", "| Entry point | Changes state | Who may call | Needs | Tests |", "| --- | --- | --- | --- | --- |"]
    tag = {e["fn"]: e for e in dep["entries"]}
    for fid in ix["entryPoints"]:
        f = fns[str(fid)]
        if f["where"] != "src":
            continue
        e = tag.get(fid, {})
        g = f.get("guard", {})
        who = ("anyone, for what is their own" if g.get("own") else "anyone") if g.get("open", True) else ", ".join([b["to"] for b in g.get("by", [])] + g.get("modifiers", []))
        L.append(f"| `{f['short']}` ({f['file']}:{f['line']}) | {'yes' if f.get('mutating') else 'no'} | {who} | "
                 f"{', '.join(sorted(e.get('tags', {}))) or 'its own state only'} | {len(f.get('tests', []))} |")
    L.append("")

    s = c["summary"]
    L = S["checks"]
    L += ["## Audit checks", "",
          f"{s['rulesRun']} rules ran; {s['rulesClean']} found nothing. Places that break a rule: {s['fail']}"
          + (f" ({s['excused']} with a written reason, and still a broken rule)" if s["excused"] else "") + ". Places to read: "
          f"{s['look']}. {s['answered']} places have a written answer, {s['provedAlone']} more are settled by the code itself"
          + (f", {s['grouped']} more by one answer for several places" if s["grouped"] else "") + f". {_n(s['open'], 'question')} left. Notes: {s['note']}. "
          "A check finds a pattern; it does not prove a bug, and a clean scan does not prove there is none.", ""]
    rules = {x["id"]: x for x in c["rules"]}
    left = {x["key"] for part in checks.waiting(c["hits"], c["asks"]) for x in part}
    tag = lambda ans: "" if not ans else f" [answered {ans['state']}{', but the code changed since' if ans['stale'] else ''}]"
    kept = lambda h: f" [it breaks the rule, with a written reason: {clip(h['answer']['note'], 300)}]" if answered.excused(h) else tag(h.get("answer"))
    groups = [q for q in c["asks"] if q["key"] in left or q.get("answer")]
    if groups:
        L += ["### One question for several places", ""]
        for q in groups:
            some = ", ".join("`" + k.replace("|", " ", 1).split("(")[0] + "`" for k in q["places"][:12]) + (f" and {len(q['places']) - 12} more" if len(q["places"]) > 12 else "")
            L.append(f"- **{q['rule']}** `{q['short']}` ({q['file']}:{q['line']}){tag(q.get('answer'))}: {q['asks']} {q['why']} The places: {some}.")
        L.append("")
    for sev, label in (("fail", "Breaks a rule"), ("look", "To read and answer")):
        hits = [h for h in c["hits"] if h["sev"] == sev and h["from"] != "code"]
        hits.sort(key=lambda h: h["key"] not in left)           # what waits comes first
        if not hits:
            continue
        L += [f"### {label}", ""]
        for h in hits[:60]:
            rule = rules[h["rule"]]
            stuck = (h.get("stuck") or {}).get("stuck")
            L.append(f"- **{h['rule']} {rule['title']}** at `{h['short'] or h['contract']}` ({h['file']}:{h['line']}){kept(h)}: "
                     f"`{clip(h['text'], 110)}`. {rule['rule']} Reference: `{rule['ref']}`."
                     + (f" The reader stopped at {stuck['file']}:{stuck['line']}: {stuck['says']}." if stuck and h["key"] in left else "")
                     + (" The question above settles it." if h.get("wait") in left else ""))
        if len(hits) > 60:
            L.append(f"- ... and {len(hits) - 60} more (`--json` lists all).")
        L.append("")
    proved = [h for h in c["hits"] if h["from"] == "code"]
    if proved:
        L += ["### Settled by the code itself", "", "Each one rests on lines of the code, which the page shows and `--json` lists.", ""]
        L += [f"- {h['rule']} `{h['short'] or h['contract']}` ({h['file']}:{h['line']}){tag(h.get('answer'))}: {h['proof']['says']}" for h in proved[:60]]
        L += [f"- ... and {len(proved) - 60} more (`--json` lists all)."] if len(proved) > 60 else []
        L.append("")

    S["auditors"] += auditors_lines(d["auditors"])

    L = S["crops"]
    L += ["## On-chain and off-chain", "", f"**{dep['headline']}**", ""]
    for q in dep["ladder"]:
        ans = "not decided" if q["yes"] is None else ("yes" if q["yes"] else "no")
        L.append(f"- {q['q']} **{ans}**" + (f": {', '.join(q['because'])}" if q["because"] else ""))
    L.append("")
    cr = d["crops"]
    words = {"yes": "yes", "partly": "partly", "no": "**no**", "unknown": "not decided yet"}
    who = lambda x: "an AI that read the code" if x["from"] == "ai" else "the builder"
    at = lambda x: ", from " + ", ".join(f"`{y['file']}:{y['line']}`" for y in x["lines"][:8]) if x.get("lines") else ""
    L += [f"### CROPS level: {cr['levelTitle']}", "", cr["line"], "",
          f"The level is how many of the four hold, rated by the criteria of ETHBEAT's CROPS guide ({cr['source']['url']}). It is this app's own "
          "reading, not a review by ETHBEAT (`references/design/crops.md`).", ""]
    for prop in cr["properties"]:
        L += [f"- **{prop['title']}: {prop['ratingTitle']}**"]
        for q in prop["questions"]:
            o = q.get("other")
            L.append(f"  - {q['title']}: {words[q['answer']]}. {q['text']}"
                     + (f" (answered by {who(q)}{at(q)}. The scan reads: {words[q['scan']].strip('*')}. {q['scanText']})" if q.get("said") else "")
                     + (f" ({who(o)[0].upper() + who(o)[1:]} wrote another answer, `{o['answer']}`, which does not count. {o['why']} What was written: {o['text']})" if o else ""))
    L += [f"- Not counted: {x}." for x in cr["refused"]] + [""]
    # the ways out first: an entry point that pays a user from what the app holds, and what it needs before it can run
    if dep["exits"]:
        L += ["### The ways out, and what each needs", "", dep["exitsLine"], "",
              "A way out pays the caller, a receiver the caller names or the owner of an entry, from what the app holds. A way "
              "out that needs a feed, a signature, a message or a key can be held by whoever controls that part: that is the first "
              "design question of the app, before any other finding (`references/design/onchain-offchain.md`, section 4). \"It "
              "runs\" names the other contracts whose code runs in the call: a token whose issuer can pause it or block an address "
              "stops the call too. A payment the reader could not place for sure says so.", ""]
        label = {"out": "a way out", "swap": "an exchange (it takes value in and pays value out)", "in": "a way in that can pay something back",
                 "key": "a payment only a key can make"}
        for e in dep["exits"]:
            needs = "; ".join(n["title"] + (f" ({n['what']})" if n["what"] and n["kind"] not in ("role",) else "") for n in e["needs"]
                              if not (n["kind"] == "role" and not e["open"]))
            runs = "; ".join(f"{x['title']} ({', '.join(x['whats'])})" for x in e["runs"])
            if e["open"]:
                who = "anyone may call it, for the entry that is theirs; " if e.get("who") == "own" else "anyone may call it; "
                text = who + (f"it needs: {needs}" if needs else "it needs no off-chain part and no key of this app")
            else:
                text = f"only {e['guard']} may call it, so it needs that key" + (f"; it also needs: {needs}" if needs else "")
            unsure = "" if e.get("sure", True) else " The reader could not place whom it pays for sure."
            L.append(f"- `{e['short']}`, {label.get(e.get('flow'), 'it sends value out')}: {text}" + (f". It runs: {runs}" if runs else "") + "." + unsure)
        L.append("")
    else:
        L += [dep["exitsLine"], ""]
    if dep.get("roles") or dep.get("callers"):
        L += ["### Who may call what only some may call", ""]
        kind = {"key": "a key somebody holds", "unknown": "an address fixed for good; the code does not say who holds it",
                "setup": "a setup key: its entry point works once"}
        for x in dep.get("roles", []):
            L.append(f"- `{x['who']}` ({kind.get(x['kind'], x['kind'])}): " + ", ".join(f"`{fns[str(i)]['short']}`" for i in x["entries"][:12])
                     + (f" and {len(x['entries']) - 12} more" if len(x["entries"]) > 12 else "") + ".")
        for x in dep.get("callers", []):
            L.append(f"- `{x['who']}` ({'another contract of the app' if x['kind'] == 'app' else 'a fixed contract of another protocol, calling back'}; no key): "
                     + ", ".join(f"`{fns[str(i)]['short']}`" for i in x["entries"][:12]) + (f" and {len(x['entries']) - 12} more" if len(x["entries"]) > 12 else "") + ".")
        L.append("")
    L += ["### What the app depends on", ""]
    kinds = {k["id"]: k for k in dep["kinds"]}
    for it in dep["items"]:
        k = kinds[it["kind"]]
        if k["class"] == "self":
            continue
        where = ", ".join(sorted({p_['short'] for p_ in it["places"]})[:6])
        here = f" **In this app:** {' '.join(it['here'])}" if it.get("here") else ""
        L.append(f"- **{it['title']}** ({', '.join(it['whats'][:4])}; in {where}).{here} If it stops: {k['stops']} What it can do: "
                 f"{k['power']} Harden: {k['harden']}")
    if dep["declared"]:
        L += ["", "Declared in `.forkproof/dependencies.json` (what no contract shows):", ""]
        for x in dep["declared"]:
            L.append(f"- **{x['title']}** (kind `{x['kind']}`" + ("" if x["required"] else ", declared as not needed by a user")
                     + (f"; run by {x['operator']}" if x["operator"] else "") + (f"; used by {', '.join(x['used'])}" if x["used"] else "") + "). "
                     + " ".join(f"{label}: {x[key]}" for label, key in (("What it does", "what"), ("If it stops", "stops"),
                                                                        ("What it can do", "power"), ("Hardened by", "harden")) if x[key]))
    for kind, title, says in (("calls", "The projects it depends on", "The contracts of these projects run while the app runs. They are outside this review, and nothing about them counts against the app."),
                              ("code", "Built into its code", "The source of these projects is compiled into the contracts.")):
        rows = [x for x in dep.get("projects") or [] if x.get("kind") == kind]
        if not rows:
            continue
        L += ["", f"### {title}", "", says, ""]
        for x in rows:
            uses = ", ".join(f"`{n}`" for n in x.get("contracts") or [])
            entries = ", ".join(f"`{n}`" for n in (x.get("usedNames") or [])[:8]) + (f" and {len(x['usedNames']) - 8} more" if len(x.get("usedNames") or []) > 8 else "")
            L.append(f"- **{x['name']}**" + (" (not named yet)" if x.get("wait") else "") + (f": {uses}" if uses else "") + (f", used by {entries}" if entries else "")
                     + (f". Source: {x['url']}" if x.get("url") else "") + "." + (f" {x['says']}" if x.get("says") else ""))
    free = [e for e in dep["entries"] if e["mutating"] and e["top"] in ("self", "chain") and e["open"]]
    L += ["", "### Entry points that need no off-chain part and no key of this app", "",
          (", ".join(f"`{e['short']}`" for e in free) or "None") + ". "
          + ("Anyone may call them, and no feed, signature, bot or key of this app can stop them. They still run the code of the tokens "
             "and contracts they call: a token whose issuer can pause it or block an address can stop the ones that move it. If every "
             "way out of the app is in this list, nobody can hold a user's funds by stopping a feed, a bot or a server, or with a key "
             "of this app." if free else
             "Every entry point needs an off-chain part or a key of this app: what each way out needs is told above."), ""]

    rs = r["summary"]
    L = S["forks"]
    L += ["## Ethereum's coming changes", "",
          f"The registry holds {rs['rows']} rows, checked {r['checked']}. {rs['states']['nothing']} cannot be observed by a contract or were declined. "
          f"Of the {rs['scheduled']} scheduled or live rows a contract can observe: {rs['scheduledOwed']} touch this code and have no answer, "
          f"{rs['scheduledAnswered']} are answered by a test or a note, {rs['scheduledUntouched']} touch nothing the scan sees.", "",
          f"**{roadmap.expiry_line(r)}.** It counts the answers this project gives to Ethereum's changes; it does not say that "
          "the code has no bug.", ""]
    L += ["| Mechanism | Functions that have it | Entry points that reach it | Rows of the registry | Fork-proof rules |", "| --- | --- | --- | --- | --- |"]
    for m in r["mechanisms"]:
        if m["entries"] or m["fns"]:
            L.append(f"| {m['title']} | {len(m['fns'])} | {len(m['entries'])} | {len(m['rows'])} | {', '.join(str(n) for n in m.get('rules', []))} |")
    L += ["", "Scheduled or live changes that touch this code and have no answer in `" + r["ties"]["file"] + "`:", ""]
    open_rows = [row for row in r["rows"] if row["firm"] in ("scheduled", "live") and row["state"] in ("owed", "read")]
    shown = open_rows if only == "forks" else open_rows[:8]
    for row in shown:
        eip = f"EIP-{row['eip']}" if row.get("eip") else "no EIP"
        L.append(f"- `{row['key']}` ({eip}, {row['level']}; read {row['read']}): {whole(row['sees'], 300)}")
    if len(open_rows) > len(shown):
        L.append(f"- ... and {len(open_rows) - len(shown)} more: `--report --only forks` prints all, and `roadmap_ties.py` ranks them "
                 "and says which feature of the code each one meets.")
    if not open_rows:
        L.append("- none")
    L.append("")

    S["gas"] += gas_lines(d["gas"])

    ps = p["summary"]
    L = S["tests"]
    L += ["## Tests", "", f"{ps['told']}. The plan generated from the entry points has {ps['items']} lines: {ps['held']} held, "
          f"{ps['read']} to read, {ps['owed']} owed; no test was found to reach {ps['untested']} of {ps['entries']} entry points that change state.", "",
          "| Step of the framework | State | What the project shows |", "| --- | --- | --- |"]
    for st in p["ladder"]:
        L.append(f"| {st['n']}. {st['title']} | {st['state']} | {'; '.join(st['evidence'])} |")
    L += ["", "The whole plan: `python3 <skill>/scripts/test_plan.py`.", ""]
    for m in settings_notes(pr):
        L += [f"Configuration: {m}.", ""]

    S["proofs"] += ["## Proofs", ""] + proofs.lines(d["proofs"], 200 if only == "proofs" else 8)

    L = S["docs"]
    L += ["## Documents", ""]
    for e in dc["expected"]:
        note = "missing" if not e["exists"] else (f"exists, {e['placeholders']} parts not answered yet" if e["placeholders"] else "exists")
        L.append(f"- `{e['path']}`: {note}. {e['what']}.")
    for m in dc["outOfStep"]:
        L.append(f"- OUT OF STEP: {m}")
    if dc["unlisted"]:
        L.append(f"- `{(dc.get('names') or {}).get('security', 'audit/SECURITY.md')}` has no row in section 3 for {', '.join('`' + n + '`' for n in dc['unlisted'])}.")
    for title, rows in (("Open findings", dc["findings"]["open"]), ("Accepted, and still in the code", dc["findings"]["accepted"])):
        if rows:
            L += ["", f"{title}: " + "; ".join(f"{f_['id']} ({f_['sev'] or 'no severity written'}) {f_['title']}" for f_ in rows)]
    if only:
        return "\n".join(S[only]) + "\n"
    return "\n".join(head + [line for k in SECTIONS for line in S[k]]) + "\n"


if __name__ == "__main__":
    sys.exit(main())
