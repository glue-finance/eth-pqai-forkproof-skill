"""The reader's own marks: "I checked this", "I have a question", "this is wrong", each with a note.

  <project>/.forkproof/marks.json    {"marks": {"fn:Vault.deposit(uint256,address)": {"state", "note", "hash", "at", ...}},
                                      "baseline": {"at", "functions": {"Vault.deposit(uint256,address)": "<hash>"}}}

A mark is on one function of the contracts, one test, one reason of the document of reasons (`why:WHY-3`) or one guarantee
(`guarantee:G-2`). It keeps the fingerprint of what was marked, so that a mark on code that changed afterwards says so. The
fingerprint of a function leaves its comments out (server/indexer.py makes it), so a comment that changes changes no mark.

The baseline is the code as it was on the day the reader pressed "Start from today's code": one fingerprint for each
function of the contracts. The Changes page compares the code of now with it.

These marks are the reader's work, not the project's answers: the answers to the audit checks stay in review.json, which
this module never opens, and the published website carries neither the marks nor the baseline.
"""
import json
import os
import re
import time

FILE = os.path.join(".forkproof", "marks.json")
STATES = ("ok", "question", "issue")
KEY = re.compile(r"^(fn|why|guarantee):\S.{0,380}$")


def path(project):
    return os.path.join(project.root, FILE)


def stamp(project):
    try:
        return os.path.getmtime(path(project))
    except OSError:
        return 0.0


def _load(project):
    """What the file holds. A file that exists and cannot be read raises ValueError: it is never written over."""
    full = path(project)
    if not os.path.exists(full):
        return {}
    with open(full, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{FILE} is not in the shape this app writes")
    return data


def read(project):
    try:
        data = _load(project)
    except (OSError, ValueError) as e:
        return {"ok": False, "error": f"{FILE} could not be read: {e}. Nothing is written to it until it can be"}
    marks, base = data.get("marks"), data.get("baseline")
    return {"ok": True, "file": FILE.replace(os.sep, "/"), "stamp": stamp(project),
            "marks": {k: v for k, v in marks.items() if isinstance(v, dict)} if isinstance(marks, dict) else {},
            "baseline": base if isinstance(base, dict) and isinstance(base.get("functions"), dict) else None}


def _write(project, data):
    full = path(project)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    tmp = full + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, full)


def write(project, body):
    """Write one mark, or remove it when it has neither a state nor a note."""
    key, state = str(body.get("key", "")), str(body.get("state", ""))
    if not KEY.match(key) or "\n" in key or state not in STATES + ("",):
        return {"ok": False, "error": "a mark needs what it is on and a state of ok, question, issue or empty"}
    try:
        data = _load(project)
    except (OSError, ValueError) as e:
        return {"ok": False, "error": f"{FILE} could not be read, so nothing was written: {e}"}
    if not isinstance(data.get("marks"), dict):
        data["marks"] = {}
    note = str(body.get("note", ""))[:8000].strip()
    if not state and not note:
        data["marks"].pop(key, None)
    else:
        data["marks"][key] = {"state": state, "note": note, "hash": str(body.get("hash", ""))[:64], "at": time.strftime("%Y-%m-%d"),
                              "name": str(body.get("name", ""))[:300], "file": str(body.get("file", ""))[:300]}
    _write(project, data)
    return {**read(project), "mark": data["marks"].get(key)}


def functions(index):
    """{key: fingerprint} of every function of the contracts that has code. Two contracts of one name keep their files in
    the key, as the page writes it."""
    src = [f for f in index["functions"].values() if f["where"] == "src" and f.get("implemented", True) and f.get("hash")]
    count = {}
    for f in src:
        count[f["key"]] = count.get(f["key"], 0) + 1
    return {f["key"] if count[f["key"]] == 1 else f"{f['key']} @ {f['file']}": f["hash"] for f in src}


def baseline(project, index, clear=False):
    """Keep the code of now as the one the Changes page compares with, or forget the one that was kept."""
    try:
        data = _load(project)
    except (OSError, ValueError) as e:
        return {"ok": False, "error": f"{FILE} could not be read, so nothing was written: {e}"}
    if clear:
        data.pop("baseline", None)
    else:
        data["baseline"] = {"at": time.strftime("%Y-%m-%d %H:%M"), "functions": functions(index)}
    _write(project, data)
    return read(project)
