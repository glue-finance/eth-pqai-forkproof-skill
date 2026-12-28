#!/usr/bin/env python3
"""Which version of the skill a project was written with, which one runs here, and what to do once to bring the project
to it.

  python3 version.py [project]            say the two versions, and what lies between them; write nothing
  python3 version.py [project] --stamp    write the version that runs here into .forkproof/version.json
  python3 version.py [project] --check    exit 1 when the project is not on the version that runs here
  python3 version.py [project] --json     the same as data
  python3 version.py --list               every version: what it added, what it still reads, what a project does once

A project says its version in `.forkproof/version.json`, the stamp. `init.py` writes it when it sets a project up, and
`--stamp` writes it after an update. A project that was set up before stamps existed has none: it was written with the
first version, the only one that wrote no stamp.

Every version reads the files of the versions before it, where they are and as they are, so nothing is lost by waiting.
The stamp is a statement by whoever writes it: it says the project was brought in step, and proves nothing. What a
script can check, it checks in the gate (`check_docs.py`, `review.py --check`, `claims_map.py --check`).

`update.py` is the other half: it asks the repository whether a newer version of the skill exists and renews the copies
on this computer. Run it first, then this, in each project that uses the skill.
"""
import argparse
import json
import os
import sys
import textwrap

from _common import SCRIPTS, open_project
import versions


def here():
    """How the scripts of this copy are called from where the person stands."""
    at = os.path.relpath(SCRIPTS)
    if at.count("..") > 2:
        at, home = SCRIPTS, os.path.expanduser("~")
        if at.startswith(home + os.sep):
            at = "~" + at[len(home):]
    return at


def gone(x):
    return f" (taken out in {x['gone']})" if x.get("gone") else ""


def listed():
    out = []
    for v in versions.RECORD:
        out.append(f"{v['version']}  ({v['date']})" + ("   <- runs here" if v["version"] == versions.RUNNING else ""))
        if not v["adds"]:
            out.append("  the first version")
        for word, texts in (("added", [a["what"] + gone(a) for a in v["adds"]]), ("reads", v["keeps"]), ("once", [o["do"] + gone(o) for o in v["once"]])):
            for text in texts:
                out += textwrap.wrap(text, 104, initial_indent=f"  {word:7} ", subsequent_indent=" " * 10)
        out.append("")
    return out


def said(v, where, scripts):
    """The lines for a person: the two versions, then what there is to do."""
    p, app, out = v["project"], v["app"], []
    out.append(f"forkproof on this computer   {app}")
    if v["state"] == "none":
        out.append("this project                 no version: it has no .forkproof/config.json, so the skill never set it up")
        out.append("")
        out.append(f"The scripts and the app read its code all the same. To set it up, with the stamp of {app}:")
        out.append(f"  python3 {scripts}/init.py {where} --dry-run      shows every file first; without --dry-run it writes them, over none")
        return out
    how = f"stamped on {p['at']}" if p["stamped"] and p["at"] else "stamped" if p["stamped"] else "no stamp: set up before stamps were written"
    out.append(f"this project                 {p['version']}   ({how})")
    out.append("")
    if v["state"] == "same":
        out.append(f"The project is in step with {app}. Nothing to do.")
    elif v["state"] == "ahead":
        out.append(f"The project was written with a newer version than the one on this computer. The scripts and the app read what {app}")
        out.append(f"knows; what {p['version']} added is not read. Update the skill, then run this again:")
        out.append(f"  python3 {scripts}/update.py --apply")
    else:
        out.append(f"Every script and the app read the project as it is: nothing is lost by waiting. To bring it to {app}, once:")
        out.append("")
        n = 0
        for o in v["once"]:
            n += 1
            out += textwrap.wrap(o["do"], 104, initial_indent=f"  {n}. ", subsequent_indent="     ")
            if o.get("run"):
                script, _, rest = o["run"].partition(" ")
                rest = rest.replace(".", where, 1) if rest.startswith(".") else rest
                out.append(f"       python3 {scripts}/{script} {rest}".rstrip() + (f"      ({o['says']})" if o.get("says") else ""))
        out.append(f"  {n + 1}. Write the stamp, so that the project says it is on {app}:")
        out.append(f"       python3 {scripts}/version.py {where} --stamp")
        if v["keeps"]:
            out += ["", "What stays as it is:"] + [l for k in v["keeps"] for l in textwrap.wrap(k, 104, initial_indent="  - ", subsequent_indent="    ")]
        if v["gains"]:
            out += ["", "What the project gains:"] + [f"  - {a['what']}" for a in v["gains"]]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--stamp", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        print("\n".join(listed()).rstrip())
        return 0
    project = open_project(a.project)
    v = versions.run(project)
    if a.stamp:
        if v["state"] == "ahead":
            sys.exit(f"not written: the project is on {v['project']['version']}, newer than the {v['app']} on this computer. A stamp never goes back. "
                     "Update the skill first: update.py --apply")
        if v["state"] == "none":
            sys.exit("not written: this project has no .forkproof/config.json, so the skill never set it up. `init.py` sets it up and writes "
                     "the stamp itself")
        was = v["project"]
        versions.stamp(project)
        print(f"wrote        {versions.STAMP.replace(os.sep, '/')}: forkproof {v['app']}"
              + ("" if was["stamped"] and was["version"] == v["app"] else f"  (was {was['version']}{'' if was['stamped'] else ', with no stamp'})"))
        if v["once"]:
            print(f"The stamp says that the {len(v['once'])} thing{'s' if len(v['once']) != 1 else ''} to do once "
                  f"{'are' if len(v['once']) != 1 else 'is'} done. It proves nothing: the gate checks what a script can check.")
        return 0
    if a.json:
        print(json.dumps(v, indent=1))
        return 1 if a.check and v["state"] != "same" else 0
    if a.check:
        p = v["project"]
        if v["state"] == "same":
            print(f"the project is on forkproof {v['app']}")
            return 0
        print({"none": "NOT SET UP   the project has no .forkproof/config.json: init.py sets it up",
               "behind": f"BEHIND       the project was written with forkproof {p['version']}, and this is {v['app']}: version.py says what to do once",
               "ahead": f"AHEAD        the project was written with forkproof {p['version']}, newer than the {v['app']} on this computer: update.py --apply"}[v["state"]])
        return 1
    print("\n".join(said(v, a.project, here())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
