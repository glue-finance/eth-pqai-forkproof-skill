#!/usr/bin/env python3
"""Write the gas ledger of audit/GAS-COSTS.md from the lines the gas tests print, under Glamsterdam's rules.

  python3 gas_table.py [project]             run the gas tests, keep their lines, write the table
  forge test --match-path 'test/gas/*' -vv | python3 gas_table.py [project] -
                                             the same from lines piped in (nothing is run)
  python3 gas_table.py [project] --diff      run the gas tests and compare them with the kept ledger. Nothing is written.
                                             Exit 1 when a row is dearer and no reason is written for it (below)
  python3 gas_table.py [project] --functions
                                             what every function costs in the calls the WHOLE test suite makes, kept in
                                             audit/gas/functions.json: a figure for each function before it has a row of
                                             its own in the ledger
  python3 gas_table.py [project] --check     run nothing; exit 1 when a table is not the one its kept lines give, when the
                                             ledger is of the rules before Glamsterdam, or when the contracts changed
                                             since the gas was measured
  python3 gas_table.py [project] --rules osaka
                                             only for a chain that has not adopted Glamsterdam: one more table, measured
                                             under that chain's rules and kept in audit/gas/ledger-osaka.txt

WHICH RULES. The ledger is measured under Glamsterdam's rules, whatever `foundry.toml` says: forge runs with
FOUNDRY_HARDFORK=amsterdam, which forge 1.10.1 and newer know. When `foundry.toml` names a later hardfork, that one is used.

THE LINES a gas test prints (test/kit/GasMeter.sol writes them):
  GAS|<id>|<what>|<regular>|<state>|<refund>|<paid>                                         one measured call
  GAS|<id>|<what>|<regular>|<state>|<refund>|<paid>|<cold>|<changed>|<created>|<cleared>    the same, with why it is dear:
                                             accounts met cold, slots changed, slots created, slots cleared
  GAS|...|refused   or   GAS|...|landed      either form with one more cell: whether the measured call landed. Write it when the
                                             call reverts. A row whose text only speaks of a refusal cannot say whose it was
  + <contract> <slot>                        after it, one for each slot the call created
  GASCAP|<id>|<what>|<most>|<regular>        the longest list one transaction carries, and what it uses
They are kept in audit/gas/ledger.txt, so that a figure can be traced to the run it came from. The tables are written between
markers of audit/GAS-COSTS.md: the text you write around the markers is kept. A second table, "What fits one transaction", is
there when a test printed a GASCAP line.

THE REASON FOR A DEARER ROW is one line of audit/GAS-COSTS.md, outside the tables, with the row's id and its new figure:
  Dearer: VG6 now 194,500, because a deposit checks the cap.
For a list that became shorter the figure is its new length. The figure ties the reason to this change: the next one needs a
line of its own. Once the ledger is written again the line has done its work and can go.

audit/gas/measured.json says when each ledger was measured, under which rules and on which code, so that an old figure can be
seen as old. A figure is the engine's, never an estimate. A row that could not be measured again is marked by hand in the text
beside the table; it is never corrected by arithmetic.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

from _common import open_project, read, write
import check_sizes
import gas

START, END = "<!-- gas-table:start -->", "<!-- gas-table:end -->"
S_START, S_END = "<!-- sizes:start -->", "<!-- sizes:end -->"
LINE = re.compile(r"GAS\|([^|\n]+)\|([^|\n]*)\|(\d+)\|(\d+)\|(\d+)\|(\d+)(?:\|(\d+)\|(\d+)\|(\d+)\|(\d+))?(?:\|(landed|refused)\b)?")
SLOT = re.compile(r"^\s*\+ (.+?) (0x[0-9a-fA-F]{64})\s*$")
FIT = re.compile(r"GASCAP\|([^|\n]+)\|([^|\n]*)\|(\d+)\|(\d+)")
REASON = re.compile(r"^\W*Dearer:\s*`?([\w.-]+)`?\s+now\s+([\d,]+)\b.*?\bbecause\s+\S", re.M)
CAP = 1 << 24                           # EIP-7825: the most regular gas one transaction may use
SURE = CAP // 4 * 3                     # under it a call lands whatever its inner calls keep back (GasMeter.SURE_FIT)
WHY = ("cold", "changed", "created", "cleared")
OLD_LEDGER = "measured under the rules before Glamsterdam: run gas_table.py"
OLD_FORGE = "forge does not know Glamsterdam's rules (`amsterdam`): update Foundry to 1.10.1 or newer (`foundryup`). No table is written."


def doc_of(project):
    """The document of the tables: audit/GAS-COSTS.md, or the one the project keeps."""
    return project.doc("gasCosts")


def held(project, name):
    """A file of the folder of the kept lines: audit/gas/, or the one the project keeps."""
    return project.doc("gasFolder") + "/" + name


def places(project, rules=None):
    """(the kept lines' path, the start marker, the end marker) of the main table, or of the table of other rules."""
    if not rules:
        return held(project, "ledger.txt"), START, END
    return (held(project, f"ledger-{rules}.txt"), f"<!-- gas-table:{rules}:start -->",
            f"<!-- gas-table:{rules}:end -->")


def fit_marks(rules=None):
    """The markers of the table "What fits one transaction"."""
    return tuple(f"<!-- gas-fits:{rules + ':' if rules else ''}{x} -->" for x in ("start", "end"))


def written_rules(project):
    """The hardfork `foundry.toml` names, in lower case, or ""."""
    m = re.search(r"^\s*hardfork\s*=\s*[\"']?(?:ethereum:)?([\w-]+)", read(os.path.join(project.root, "foundry.toml")) or "", re.M)
    return m.group(1).lower() if m else ""


def main_rules(project):
    """The rules of the main ledger: Glamsterdam's, or those of a later fork that `foundry.toml` names."""
    name = written_rules(project)
    return name if name and name not in gas.OLDER else gas.RULES


def named(rules):
    return "Glamsterdam's rules" if rules == gas.RULES else f"the rules of `{rules}`"


def stamps(project):
    try:
        got = json.loads(read(os.path.join(project.root, held(project, "measured.json"))) or "{}")
        return got if isinstance(got, dict) else {}
    except ValueError:
        return {}


def kept(project):
    """The rules of every kept ledger: None for the main one, then each audit/gas/ledger-<rules>.txt."""
    found = [None] if os.path.exists(os.path.join(project.root, held(project, "ledger.txt"))) else []
    folder = os.path.join(project.root, project.doc("gasFolder"))
    if os.path.isdir(folder):
        for f in sorted(os.listdir(folder)):
            m = re.match(r"ledger-([a-z0-9_]+)\.txt$", f)
            if m:
                found.append(m.group(1))
    return found


def is_old(project, rows):
    """Whether the main ledger is of the rules before Glamsterdam: measured.json says so, or nothing says which rules they
    were and no row has state gas."""
    return bool(rows) and gas.rules_of(project, rows) in gas.OLDER | {"older"}


def stale(project):
    """One line for each table of audit/GAS-COSTS.md that is not the one its kept lines give."""
    name = doc_of(project)
    doc, out = read(os.path.join(project.root, name)), []
    for rules in kept(project):
        log_rel, start, end = places(project, rules)
        if doc is None:
            out.append(f"OUT OF DATE  {name} is missing and {log_rel} exists: run gas_table.py")
            continue
        text, again = read(os.path.join(project.root, log_rel)) or "", "gas_table.py" + (f" --rules {rules}" if rules else "")
        if not rules and is_old(project, parse(text)):
            out.append(f"OUT OF DATE  {log_rel} was {OLD_LEDGER}")
            continue
        if cells(between(doc, start, end)) != table(parse(text), ""):
            out.append(f"OUT OF DATE  the table of {name} is not the one {log_rel} gives: run {again}")
        have, fits = between(doc, *fit_marks(rules)), parse_fits(text)
        if (have is not None or fits) and cells(have) != cells(fits_table(fits)):
            out.append(f"OUT OF DATE  the table \"What fits one transaction\" of {name} is not the one {log_rel} gives: run {again}")
    code = gas.code_hash(project)
    for rules, note in (stamps(project).get("ledger") or {}).items():
        if note.get("code") and note["code"] != code:
            out.append(f"OUT OF DATE  the contracts changed since the gas was measured ({note.get('rules', rules)}, {note.get('at', '')}): "
                       f"run gas_table.py{' --rules ' + rules if note.get('other') else ''}")
    try:
        report = json.loads(read(os.path.join(project.root, held(project, "functions.json"))) or "{}").get("rules") or {}
    except ValueError:
        report = {}
    for rules, note in report.items():
        was = (note.get("measured") or {}) if isinstance(note, dict) else {}
        if was.get("code") and was["code"] != code:
            out.append(f"OUT OF DATE  the contracts changed since what every function costs was measured ({rules}, {was.get('at', '')}): run gas_table.py --functions")
    return out


def note_down(project, rules, env):
    """Keep when a ledger was measured, under which rules and on which code. `rules` is None for the main ledger, which
    has one note: the one of the rules it was measured under before goes."""
    data = stamps(project)
    data["about"] = "Written by gas_table.py: when each gas ledger was measured, with what, and a hash of the contracts' code (comments left out)."
    notes = data.setdefault("ledger", {})
    if not rules:
        data["ledger"] = notes = {k: v for k, v in notes.items() if v.get("other") and k != main_rules(project)}
    notes[rules or main_rules(project)] = {"at": datetime.date.today().isoformat(), "code": gas.code_hash(project), "with": env, **({"other": True} if rules else {})}
    write(os.path.join(project.root, held(project, "measured.json")), json.dumps(data, indent=1) + "\n")


def forge(project, rules, *flags):
    """`forge test` under the rules. An older forge ignores the setting and would measure under older rules, so it stops here."""
    try:
        said = subprocess.run(["forge", "--version"], cwd=project.root, capture_output=True, text=True).stdout
        v = re.search(r"(\d+)\.(\d+)\.(\d+)", said)
        if rules not in gas.OLDER and v and tuple(int(x) for x in v.groups()) < (1, 10, 1):
            sys.exit(OLD_FORGE)
        res = subprocess.run(["forge", "test", *flags], cwd=project.root, capture_output=True, text=True, env=dict(os.environ, FOUNDRY_HARDFORK=rules))
    except OSError:
        sys.exit("forge is not installed or not on the PATH. Pipe the lines in instead: <your test command> | python3 gas_table.py -")
    if re.search(r"unknown (ethereum )?hardfork", res.stderr + res.stdout):
        sys.exit(OLD_FORGE if rules == gas.RULES else f"forge does not know the hardfork `{rules}`. No table is written.")
    return res


def by_function(project):
    """What the whole suite's calls cost, by function, under the main ledger's rules: forge's own report, each call a
    transaction of its own. The campaigns of the invariants are left out: they are long, and their calls are random."""
    rules, found = main_rules(project), {}
    print(f"running: FOUNDRY_HARDFORK={rules} forge test --isolate --gas-report")
    res = forge(project, rules, "--isolate", "--gas-report", "--json", "--allow-failure", "--no-match-test", "^(invariant|statefulFuzz)")
    at = res.stdout.find("[{")
    try:
        report = json.loads(res.stdout[at:]) if at >= 0 else None
    except ValueError:
        report = None
    if report is None:
        sys.exit("forge gave no report:\n" + "\n".join((res.stderr or res.stdout).strip().split("\n")[-12:]))
    for c in report:
        file, _, name = c["contract"].rpartition(":")
        if not project.in_src(file):
            continue
        ids = (json.loads(read(os.path.join(project.root, project.out, os.path.basename(file), name + ".json")) or "{}")).get("methodIdentifiers") or {}
        for sig, n in c["functions"].items():
            figures = [n["calls"], n["min"], n["median"], n["max"]]
            found[f"{name}.{sig}"] = figures
            if ids.get(sig):
                found[f"{name}|{ids[sig]}"] = figures
    out = {rules: {"measured": {"at": datetime.date.today().isoformat(), "code": gas.code_hash(project), "with": environment(project, rules)}, "functions": dict(sorted(found.items()))}}
    write(os.path.join(project.root, held(project, "functions.json")), json.dumps({"about": "Written by gas_table.py --functions. For each function: how many calls the tests make, then the least, the middle and the most gas of one, "
                                                        "refused calls included, before any refund. A function is written by its signature and by its selector.", "rules": out}, indent=1) + "\n")
    return {rules: len({k for k in found if "|" not in k})}


HEADER = """# Gas costs

What each flow of the app costs, measured by the engine under Glamsterdam's rules, and the size of each contract. The tables
are generated (`scripts/gas_table.py` of the `forkproof` skill): write around them, never inside them.

## The ledger

Regular gas is what EIP-7825 caps at 16,777,216 a transaction. State gas is what EIP-8037 charges for the state a call
creates. Paid is what the sender pays after the refund.

{start}
{end}

## Sizes

{s_start}
{s_end}
"""


def natural(i):
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", i)]


def parse(text):
    """The rows of the ledger. A row has the four counts, and the slots it created, only when its line had them."""
    seen, row = {}, None
    for line in text.splitlines():
        m, slot = LINE.search(line), SLOT.match(line)
        if m:
            row = {"id": m.group(1).strip(), "what": m.group(2).strip(), "regular": int(m.group(3)), "state": int(m.group(4)),
                   "refund": int(m.group(5)), "paid": int(m.group(6))}
            if m.group(7):
                row.update({k: int(m.group(7 + i)) for i, k in enumerate(WHY)}, fresh=[])
            if m.group(11):
                row["outcome"] = m.group(11)
            seen[(row["id"], row["what"])] = row   # a test may measure several calls: one row for each (id, what)
        elif slot and row is not None and "fresh" in row:
            row["fresh"].append((slot.group(1), slot.group(2)))
        else:
            row = None                             # the slots of a row follow it at once
    return sorted(seen.values(), key=lambda r: natural(r["id"]))    # stable: lines of one id keep their order


def parse_fits(text):
    """The longest lists: what one transaction carries."""
    seen = {}
    for m in FIT.finditer(text):
        seen[(m.group(1).strip(), m.group(2).strip())] = {"id": m.group(1).strip(), "what": m.group(2).strip(), "most": int(m.group(3)), "regular": int(m.group(4))}
    return sorted(seen.values(), key=lambda r: natural(r["id"]))


def raw(rows, fits=()):
    """The lines a ledger keeps, in the form they were printed in."""
    out = []
    for r in rows:
        out.append("|".join(["GAS", r["id"], r["what"]] + [str(r[k]) for k in ("regular", "state", "refund", "paid") + (WHY if "cold" in r else ())] + ([r["outcome"]] if "outcome" in r else [])))
        out += [f"+ {name} {slot}" for name, slot in r.get("fresh", ())]
    out += [f"GASCAP|{r['id']}|{r['what']}|{r['most']}|{r['regular']}" for r in fits]
    return "".join(line + "\n" for line in out)


def environment(project, rules):
    def run(*cmd):
        try:
            return subprocess.run(list(cmd), cwd=project.root, capture_output=True, text=True, timeout=30).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""
    toml = read(os.path.join(project.root, "foundry.toml")) or ""
    get = lambda k: (re.search(r"^\s*" + k + r"\s*=\s*\"?([^\"\n#]+)\"?", toml, re.M) or [None, ""])[1].strip()
    bits = []
    version = run("forge", "--version").split("\n")[0]
    if version:
        bits.append(version.replace("forge Version: ", "forge "))
    bits.append("hardfork `" + rules + "`")
    if get("evm_version"):
        bits.append("evm_version `" + get("evm_version") + "`")
    if project.solc_version:
        bits.append("solc " + str(project.solc_version))
    if get("optimizer"):
        bits.append("optimizer " + get("optimizer") + (", " + get("optimizer_runs") + " runs" if get("optimizer_runs") else ""))
    if get("via_ir"):
        bits.append("via_ir " + get("via_ir"))
    commit = project.git("rev-parse", "--short", "HEAD")
    if commit:
        dirty = project.git("status", "--porcelain", "--", *project.src_folders)
        bits.append("commit " + commit + (" with uncommitted changes of the source" if dirty else ""))
    return "; ".join(bits)


def table(rows, env, rules=None):
    """The ledger's table. The four counts, and whether the call landed, have columns when a row has them."""
    L, why, said = [], any("cold" in r for r in rows), any("outcome" in r for r in rows)
    if env:
        L += [f"Measured under {named(rules or gas.RULES)} with: {env}.", ""]
    L += ["| Id | What | Regular gas | State gas | Refund | Paid |" + (" Cold accounts | Slots changed | Slots created | Slots cleared |" if why else "") + (" Outcome |" if said else ""),
          "| --- | --- | ---: | ---: | ---: | ---: |" + (" ---: | ---: | ---: | ---: |" if why else "") + (" --- |" if said else "")]
    for r in rows:
        over = " (over 2^24)" if r["regular"] > CAP else ""
        L.append(f"| {r['id']} | {r['what']} | {r['regular']:,}{over} | {r['state']:,} | {r['refund']:,} | {r['paid']:,} |" +
                 ("".join(f" {r[k]} |" if k in r else " |" for k in WHY) if why else "") + ((f" {r['outcome']} |" if "outcome" in r else " |") if said else ""))
    if not rows:
        L.append("| | no measured row yet | | | | |")
    return "\n".join(L)


def fits_table(fits):
    L = ["The longest list that lands when its transaction carries all the regular gas one may use (EIP-7825: 16,777,216), with",
         "the state gas it needs beside it. With one item more it does not land.", "",
         "| Id | What | Longest list | Regular gas at that length |", "| --- | --- | ---: | ---: |"]
    L += [f"| {r['id']} | {r['what']} | {r['most']:,} | {r['regular']:,} |" for r in fits] or ["| | no list is measured | | |"]
    return "\n".join(L)


def cells(block):
    """The lines of a generated block that are a table's."""
    return None if block is None else "\n".join(x for x in block.split("\n") if x.startswith("|"))


def put(doc, start, end, body, heading=None):
    if start in doc and end in doc:
        a, b = doc.index(start) + len(start), doc.index(end)
        return doc[:a] + "\n" + body + "\n" + doc[b:]
    block = (heading + "\n\n" if heading else "") + start + "\n" + body + "\n" + end + "\n"
    if heading and "\n## Sizes" in doc:             # a further table stands with the first, above the sizes
        at = doc.index("\n## Sizes") + 1
        return doc[:at] + block + "\n" + doc[at:]
    return doc.rstrip("\n") + "\n\n" + block


def drop(doc, start, end, heading):
    """The document without a generated block, and without its heading when nothing else stands under it."""
    if start not in doc or end not in doc:
        return doc
    before, after = doc[:doc.index(start)].rstrip("\n"), doc[doc.index(end) + len(end):].lstrip("\n")
    if before.endswith(heading):
        before = before[:-len(heading)].rstrip("\n")
    return before + "\n\n" + after


def between(doc, start, end):
    if start in doc and end in doc:
        return doc[doc.index(start) + len(start):doc.index(end)].strip("\n")
    return None


def reasons(doc):
    """{(a row's id, its new figure)}: the reasons written in the document, outside the generated tables."""
    text = re.sub(r"<!-- ([\w:-]+):start -->.*?<!-- \1:end -->", "", doc or "", flags=re.S)
    return {(m.group(1), int(m.group(2).replace(",", ""))) for m in REASON.finditer(text)}


def compare(old, new, old_fits, new_fits, why):
    """(the lines to print, the lines of reason still to write): a fresh run against the kept ledger. What changed is
    printed row by row; a row is told from another by its id and its text."""
    out, owed, same = [], [], 0
    key = lambda r: (r["id"], r["what"])
    wide = max([len(r["what"]) for r in old + new + old_fits + new_fits] or [0])

    def row(r, text):
        out.append(f"{r['id']:<6}{r['what']:<{wide}}  {text}")

    def owe(r, figure):
        if (r["id"], figure) not in why:
            owed.append(f"Dearer: {r['id']} now {figure:,}, because ...")

    for field, before, after in (("paid", old, new), ("most", old_fits, new_fits)):
        then, now = {key(r): r for r in before}, {key(r): r for r in after}
        for r in after:
            o = then.get(key(r))
            if o is None:
                row(r, f"{r[field]:>12,}  new")
                continue
            by = r[field] - o[field]
            turned = [f"{o['outcome']} -> {r['outcome']}"] if "outcome" in o and "outcome" in r and o["outcome"] != r["outcome"] else []
            if not by and not turned:
                same += 1
                continue
            moved = turned + [f"{k} {o[k]} -> {r[k]}" for k in WHY if k in o and k in r and o[k] != r[k]]
            row(r, f"{o[field]:>12,} -> {r[field]:>12,}  {by:+,} ({100 * by / o[field]:+.2f}%)" if o[field] else f"0 -> {r[field]:,}")
            if field == "most":
                out[-1] += "  items in one transaction"
            if moved:
                out[-1] += "  " + ", ".join(moved)
            if by and (by > 0) == (field == "paid"):   # more gas, or fewer items
                owe(r, r[field])
        for r in before:
            if key(r) not in now:
                row(r, f"{r[field]:>12,}  gone")
    out.append(f"{same} of {len(new) + len(new_fits)} rows cost what they did")
    return out, owed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("stdin", nargs="?", help="`-` to read the lines from the pipe")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--diff", action="store_true", help="compare a fresh run with the kept ledger and write nothing")
    ap.add_argument("--match-path", default=None, help="the gas tests' path pattern (default: <test folder>/gas/*)")
    ap.add_argument("--rules", default=None, help="a chain's older hardfork: one more table beside the main one. With `-`, the rules the lines were measured under")
    ap.add_argument("--functions", action="store_true", help="every function, from the calls of the whole suite")
    a = ap.parse_args()
    if a.project == "-":
        a.project, a.stdin = ".", "-"
    if a.rules and not re.match(r"[a-z0-9_]+$", a.rules):
        sys.exit("--rules takes a hardfork's name in lower case, as forge writes it: osaka, amsterdam")
    project = open_project(a.project)
    said, main_ = a.rules, main_rules(project)
    if a.rules == main_:
        a.rules = None                              # the main ledger is the one of these rules
    under = a.rules or main_
    log_rel, start, end = places(project, a.rules)
    name = doc_of(project)
    doc_path, log_path = os.path.join(project.root, name), os.path.join(project.root, log_rel)

    if a.check:
        if not kept(project):
            if read(doc_path) is None:
                print("no gas ledger yet (step 8 of the test framework)")
                sys.exit(0)
            print(f"OUT OF DATE  {held(project, 'ledger.txt')} is missing: run gas_table.py")
            sys.exit(1)
        lines = stale(project)
        print("\n".join(lines) if lines else f"{name} holds the table of every kept ledger ({len(kept(project))})")
        sys.exit(1 if lines else 0)

    if a.functions:
        got = by_function(project)
        print(f"wrote {held(project, 'functions.json')}: " + ", ".join(f"{n} functions under `{r}`" for r, n in got.items()))
        return

    before = read(log_path) or ""
    if a.diff:
        if not parse(before):
            sys.exit(f"{log_rel} holds no row, so there is nothing to compare with: run gas_table.py{' --rules ' + a.rules if a.rules else ''} first")
        if not a.rules and is_old(project, parse(before)):
            sys.exit(f"{log_rel} was {OLD_LEDGER} first. Figures of two sets of rules are not compared")

    if a.stdin == "-":
        text = sys.stdin.read()
    else:
        pattern = a.match_path or (project.test + "/gas/*")
        print(f"running: FOUNDRY_HARDFORK={under} forge test --match-path '{pattern}' -vv")
        res = forge(project, under, "--match-path", pattern, "-vv")
        text = res.stdout + res.stderr
        if res.returncode != 0:
            tail = "\n".join(text.strip().split("\n")[-15:])
            sys.exit(f"the gas tests did not pass, so {'nothing is compared' if a.diff else 'no table is written'}:\n{tail}")
    rows, fits = parse(text), parse_fits(text)
    if not rows:
        sys.exit("no `GAS|...` line in the output. A gas test prints one per measured call with "
                 "`emit log_string(GasMeter.line(id, what, gauge))` or console.log, and forge shows them from -vv.")
    if a.stdin == "-" and not said and written_rules(project) != main_ and not any(r["state"] for r in rows):
        sys.exit(f"nothing says which rules these lines were measured under, and none has state gas. Run the tests under {named(main_)}: "
                 f"write `hardfork = \"{main_}\"` in foundry.toml, or say it with `--rules {main_}` when they already ran so. No table is written.")
    env, doc = environment(project, under), read(doc_path)

    if a.diff:
        out, owed = compare(parse(before), rows, parse_fits(before), fits, reasons(doc))
        print("\n".join(out))
        then = ((stamps(project).get("ledger") or {}).get(under) or {}).get("with")
        if then and re.sub(r"; commit .*", "", then) != re.sub(r"; commit .*", "", env):
            print(f"\nnot measured with the same tools, so a part of a change may be theirs.\n  kept: {then}\n  now:  {env}")
        if owed:
            print(f"\nDEARER with no reason written. Make it cheaper, or write in {name}, outside the tables:\n  " + "\n  ".join(dict.fromkeys(owed)))
            sys.exit(1)
        return

    write(log_path, raw(rows, fits))
    note_down(project, a.rules, env)
    if doc is None:
        doc = HEADER.format(start=START, end=END, s_start=S_START, s_end=S_END)
    doc = put(doc, start, end, table(rows, env, under), f"## The ledger under `{a.rules}`" if a.rules else None)
    f_start, f_end = fit_marks(a.rules)
    if fits or f_start in doc:
        doc = put(doc, f_start, f_end, fits_table(fits), "## What fits one transaction" + (f" under `{a.rules}`" if a.rules else ""))
    same = os.path.join(project.root, places(project, main_)[0])
    if not a.rules and os.path.exists(same):        # kept from when these rules had a table beside the main one
        os.remove(same)
        doc = drop(doc, *places(project, main_)[1:], f"## The ledger under `{main_}`")
        doc = drop(doc, *fit_marks(main_), f"## What fits one transaction under `{main_}`")
        print(f"removed {places(project, main_)[0]} and its table: the main ledger is measured under the same rules")
    sizes = check_sizes.collect(project)
    if sizes:
        key, lim = check_sizes.limits_of(project)
        doc = put(doc, S_START, S_END, check_sizes.markdown(sizes, key, lim))
    write(doc_path, doc)
    print(f"wrote {name}: {len(rows)} measured rows under `{under}`" + (f", {len(fits)} longest list{'s' if len(fits) > 1 else ''}" if fits else "") +
          (f", sizes of {len(sizes)} contracts" if sizes else ", no sizes (build first)"))
    near = [f"{r['id']} ({r['what']})" for r in rows if SURE < r["regular"] <= CAP]
    if near:
        print(f"NEAR 2^24 regular gas: {', '.join(near)}: inner calls keep a part of the gas, so such a call may not land in one "
              "transaction. Send it with a gas limit, or find its longest list (GasMeter.measure with `gasLimit`, GasMeter.longest)")
    over = [r["id"] for r in rows if r["regular"] > CAP]
    if over:
        print(f"OVER 2^24 regular gas (EIP-7825): {', '.join(over)}: such a call cannot be sent as one transaction")
        sys.exit(1)


if __name__ == "__main__":
    main()
