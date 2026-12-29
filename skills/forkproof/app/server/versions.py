"""Which version of the skill a project was written with, which one runs, and what lies between the two.

A project says its version in `.forkproof/version.json`, the stamp: `version.py --stamp` writes it, and `init.py` writes
it when it sets a project up. A project that was set up before stamps existed has none: it was written with the first
version, the only one that wrote no stamp. The record of every version is `data/versions.json`: what each one added to a
review, what it still reads of an older project, and what such a project does once.

Nothing here changes how a project is read: every version reads the files of the versions before it. The stamp is what
lets the app and the tool say which pages a review cannot have yet, and what is left to do once.
"""
import json
import os
import re
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(os.path.dirname(HERE))
STAMP = os.path.join(".forkproof", "version.json")
ABOUT = ("The version of the forkproof skill this project's files are in step with. `version.py --stamp` writes it; the review app and the "
         "published review show it. `history` is every version the project was stamped with, the oldest first.")

with open(os.path.join(SKILL, "SKILL.md"), encoding="utf-8") as _fh:
    RUNNING = re.search(r'version: "?([^"\s]+)', _fh.read()).group(1)       # written once, in the header of SKILL.md
with open(os.path.join(SKILL, "data", "versions.json"), encoding="utf-8") as _fh:
    RECORD = json.load(_fh)["versions"]
FIRST = RECORD[0]["version"]


def order(version):
    """A version as numbers, to compare two."""
    return tuple(int(x) for x in re.findall(r"\d+", str(version or ""))[:3]) or (0,)


def entry(version):
    return next((v for v in RECORD if v["version"] == version), None)


def between(old, new):
    """The versions after `old`, up to `new`, the oldest first."""
    return [v for v in RECORD if order(old) < order(v["version"]) <= order(new)]


def since(part):
    """The version that put a part into the review, or the first one."""
    return next((v["version"] for v in RECORD for a in v["adds"] if a["part"] == part), FIRST)


def stands(x):
    """A part or a step that no later version took out again. One that is gone is told in the history of the versions, and nowhere else."""
    return not x.get("gone")


def of_project(project):
    """{"version", "stamped", "at", "history", "setUp"}: the version a project's files are in step with.

    `setUp` is False for a folder the skill never set up: it has no version at all. There `.forkproof/config.json` is missing, or
    says so itself, because `places.py` wrote it first (`"setUp": false`)."""
    data = project._read_json(os.path.join(project.root, STAMP))
    version = data.get("forkproof") if isinstance(data, dict) else None
    if isinstance(version, str) and re.fullmatch(r"\d+\.\d+\.\d+", version):
        history = [h for h in data.get("history", []) if isinstance(h, dict) and isinstance(h.get("forkproof"), str)] if isinstance(data.get("history"), list) else []
        return {"version": version, "stamped": True, "at": str(data.get("at", ""))[:10], "history": history[-20:], "setUp": True}
    config = os.path.join(project.root, ".forkproof", "config.json")
    said = project._read_json(config)
    set_up = os.path.isfile(config) and not (isinstance(said, dict) and said.get("setUp") is False)
    return {"version": FIRST if set_up else None, "stamped": False, "at": "", "history": [], "setUp": set_up}


def run(project):
    """What the app, the published review and the tool show about versions."""
    mine = of_project(project)
    version = mine["version"]
    state = "none" if version is None else "same" if order(version) == order(RUNNING) else "behind" if order(version) < order(RUNNING) else "ahead"
    later = between(version, RUNNING) if state == "behind" else []
    return {
        "app": RUNNING, "released": (entry(RUNNING) or {}).get("date", ""), "file": STAMP.replace(os.sep, "/"),
        "project": mine, "state": state,
        "once": [dict(o, version=v["version"]) for v in later for o in v["once"] if stands(o)],
        "keeps": [k for v in later for k in v["keeps"]],
        "gains": [dict(a, version=v["version"]) for v in later for a in v["adds"] if stands(a)],
        "record": [{"version": v["version"], "date": v["date"], "standard": v["standard"], "adds": v["adds"], "keeps": v["keeps"], "once": v["once"]} for v in RECORD],
    }


def stamp_data(project, version=None):
    """The stamp that says the project's files are in step with `version` (the running one, unless another is named)."""
    version = version or RUNNING
    now, today = of_project(project), time.strftime("%Y-%m-%d")
    history = [h for h in now["history"] if h.get("forkproof") != version]
    if not now["stamped"] and now["setUp"] and now["version"] != version:
        history.insert(0, {"forkproof": now["version"], "at": "", "note": "set up before stamps were written"})
    history.append({"forkproof": version, "at": today})
    return {"about": ABOUT, "forkproof": version, "at": today, "history": history[-20:]}


def stamp(project, version=None):
    """Write the stamp. Returns it as it was written."""
    data = stamp_data(project, version)
    path = os.path.join(project.root, STAMP)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
        fh.write("\n")
    os.replace(tmp, path)
    return data
