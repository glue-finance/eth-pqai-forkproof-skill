"""The gas ledger's part of selftest.py: gas_table.py on a small project made for it, and the two copies of the kit.

No forge is needed: the lines a gas test prints are piped in, and an old forge is played by a script that says its version.
"""
import filecmp
import json
import os
import stat
import subprocess
import sys
import tempfile

from _common import SKILL, read

KIT = ("GasMeter.sol", "HandlerBase.sol", "HostileActors.sol", "HostileFeed.sol", "HostileTokens.sol", "Kit.sol", "Reference.sol",
       "StateDiff.sol", "TouchList.sol")
SLOT = "0x" + "0" * 63 + "7"
SHORT = "GAS|G1|coin transfer|21000|0|0|21000\nGAS|G2|deposit, new holder|80000|97920|0|177920\n"
LONG = ("GAS|G1|coin transfer|21000|0|0|21000|0|0|0|0\nGAS|G2|deposit, new holder|80000|97920|0|177920|1|4|1|0\n"
        f"+ vault {SLOT}\nGASCAP|G9|deposits in one batch|600|16770000\n")


def run(bad):
    before = len(bad)
    ledger(bad)
    if len(bad) == before:
        print("ok    the gas ledger is measured under Glamsterdam's rules, keeps the lines it is given, and names what became dearer")
    before = len(bad)
    kits(bad)
    if len(bad) == before:
        print("ok    the test kit is whole, and the example has the same one")


def kits(bad):
    """The kit a project receives, and the worked example's copy of it when this copy sits in the repository."""
    here = os.path.join(SKILL, "assets", "project", "test", "kit")
    bad += [f"assets/project/test/kit/{name} is missing from this copy of the skill" for name in KIT if not os.path.isfile(os.path.join(here, name))]
    example = os.path.join(os.path.dirname(os.path.dirname(SKILL)), "examples", "vault", "test", "kit")
    if os.path.isdir(example):
        names = sorted(set(os.listdir(here)) | set(os.listdir(example)))
        _, differ, missing = filecmp.cmpfiles(here, example, names, shallow=False)
        bad += [f"test/kit/{name} differs between assets/project and examples/vault" for name in differ + missing]


def ledger(bad):
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        at = lambda *p: os.path.join(root, *p)
        os.makedirs(at("src"))
        doc, log, notes = at("audit", "GAS-COSTS.md"), at("audit", "gas", "ledger.txt"), at("audit", "gas", "measured.json")

        def put(path, text):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)

        def table(*args, lines=None, env=None):
            """(exit code, what it said) of gas_table.py on the project."""
            res = subprocess.run([sys.executable, os.path.join(SKILL, "scripts", "gas_table.py"), root] + (["-"] if lines is not None else []) + list(args),
                                 input=lines, capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **(env or {})))
            return res.returncode, res.stdout + res.stderr

        def want(what, ok, said=""):
            if not ok:
                bad.append(f"gas_table.py, {what}" + (f": {said.strip().splitlines()[-1]}" if said.strip() else ""))

        toml = "[profile.default]\nsrc = \"src\"\n"
        put(at("foundry.toml"), toml)
        put(at("src", "A.sol"), "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.24;\n\ncontract A {}\n")

        code, said = table(lines="GAS|G1|coin transfer|21000|0|0|21000\n")
        want("lines of unknown rules with no state gas are refused", code != 0 and "hardfork" in said and not os.path.exists(log), said)

        code, said = table(lines=SHORT)
        noted = json.loads(read(notes) or "{}").get("ledger", {})
        want("the short form of a line is kept as it was printed", code == 0 and read(log) == SHORT, said)
        want("its table has no column for counts nobody took, and no second table", "Cold accounts" not in (read(doc) or "Cold accounts") and "What fits" not in read(doc))
        want("the main ledger is noted under Glamsterdam's rules", list(noted) == ["amsterdam"] and "other" not in noted["amsterdam"], str(noted))
        want("the table names its rules", "Measured under Glamsterdam's rules with:" in (read(doc) or ""))

        code, said = table(lines="noise\n  " + LONG)
        want("the long form, the created slots and the longest list are kept", code == 0 and read(log) == LONG, said)
        text = read(doc) or ""
        want("the counts have columns", "| G2 | deposit, new holder | 80,000 | 97,920 | 0 | 177,920 | 1 | 4 | 1 | 0 |" in text)
        want("the longest list has a table of its own", "## What fits one transaction" in text and "| G9 | deposits in one batch | 600 | 16,770,000 |" in text)
        want("--check holds on what was just written", table("--check")[0] == 0, table("--check")[1])
        put(doc, text.replace("| 600 |", "| 700 |"))
        want("--check sees a list changed by hand", table("--check")[0] == 1)
        put(doc, text)
        every, now = at("audit", "gas", "functions.json"), json.loads(read(notes) or "{}").get("ledger", {}).get("amsterdam", {}).get("code", "")
        put(every, json.dumps({"rules": {"amsterdam": {"measured": {"at": "2026-01-01", "code": now}}}}))
        want("--check holds on a report of every function made on this code", bool(now) and table("--check")[0] == 0, table("--check")[1])
        put(every, json.dumps({"rules": {"amsterdam": {"measured": {"at": "2026-01-01", "code": "0" * 16}}}}))
        code, said = table("--check")
        want("--check sees a report of every function made on older code", code == 1 and "run gas_table.py --functions" in said, said)
        os.remove(every)

        files = {p: read(p) for p in (doc, log, notes)}
        code, said = table("--diff", lines=LONG)
        want("--diff is green when nothing moved", code == 0 and "3 of 3 rows" in said, said)
        worse = LONG.replace("80000|97920|0|177920|1|4|1|0", "82000|97920|0|179920|2|4|1|0").replace("|600|", "|580|")
        code, said = table("--diff", lines=worse)
        want("--diff is red on a dearer row and a shorter list, and says what moved",
             code == 1 and "+2,000 (+1.12%)" in said and "cold 1 -> 2" in said and "Dearer: G2 now 179,920, because" in said and "Dearer: G9 now 580, because" in said, said)
        want("--diff writes nothing", files == {p: read(p) for p in files})
        reasons = "\nDearer: G2 now 179,920, because a deposit reads the cap.\n- Dearer: G9 now 580, because each one reads the cap.\n"
        put(doc, text + reasons)
        want("--diff takes the written reasons", table("--diff", lines=worse)[0] == 0, table("--diff", lines=worse)[1])
        want("a reason holds for its own figure only", table("--diff", lines=worse.replace("179920", "179921"))[0] == 1)
        put(doc, text.replace("<!-- gas-table:end -->", reasons + "<!-- gas-table:end -->"))
        want("a reason inside a generated table does not count", table("--diff", lines=worse)[0] == 1)
        put(doc, text)
        want("--diff is green when a row became cheaper", table("--diff", lines=LONG.replace("177920", "177000"))[0] == 0)

        code, said = table("--rules", "osaka", lines=SHORT.replace("97920", "0"))
        want("--rules keeps a second ledger beside the main one", code == 0 and read(log) == LONG and "## The ledger under `osaka`" in read(doc) and table("--check")[0] == 0, said)

        # a project measured before this rule: the main ledger under the old rules, Glamsterdam's in a table of its own
        os.remove(at("audit", "gas", "ledger-osaka.txt"))
        put(log, SHORT.replace("|97920|", "|0|"))
        put(notes, json.dumps({"ledger": {"osaka": {"at": "2026-01-01"}, "amsterdam": {"at": "2026-01-01", "other": True}}}))
        put(at("audit", "gas", "ledger-amsterdam.txt"), SHORT)
        put(doc, "# Gas costs\n\nMy words.\n\n<!-- gas-table:start -->\n<!-- gas-table:end -->\n\n## The ledger under `amsterdam`\n\n<!-- gas-table:amsterdam:start -->\n"
                 "<!-- gas-table:amsterdam:end -->\n\n## Notes\n\nMore of them.\n")
        code, said = table("--check")
        want("--check names a ledger of the rules before Glamsterdam", code == 1 and "measured under the rules before Glamsterdam: run gas_table.py" in said, said)
        want("--diff does not compare two sets of rules", table("--diff", lines=SHORT)[0] == 1)
        code, said = table(lines=SHORT)
        text, noted = read(doc) or "", json.loads(read(notes) or "{}").get("ledger", {})
        want("one ledger is left, and the words around the tables stay", code == 0 and not os.path.exists(at("audit", "gas", "ledger-amsterdam.txt")) and list(noted) == ["amsterdam"]
             and "ledger under" not in text and "My words." in text and "## Notes\n\nMore of them." in text and table("--check")[0] == 0, said)
        put(notes, "{}")
        put(log, SHORT.replace("|97920|", "|0|"))
        want("a ledger with no note and no state gas is taken for an old one", "before Glamsterdam" in table("--check")[1])

        # an older forge ignores the setting and would measure under older rules
        if os.name == "posix":
            fake = at("bin", "forge")
            put(fake, "#!/bin/sh\nif [ \"$1\" = --version ]; then echo 'forge Version: 1.4.4-stable'; else printf 'GAS|G1|x|1|0|0|1\\n'; fi\n")
            os.chmod(fake, os.stat(fake).st_mode | stat.S_IXUSR)
            kept = read(log)
            code, said = table(env={"PATH": at("bin") + os.pathsep + os.environ.get("PATH", "")})
            want("an older forge is refused in one sentence", code != 0 and "update Foundry to 1.10.1 or newer" in said and read(log) == kept, said)
