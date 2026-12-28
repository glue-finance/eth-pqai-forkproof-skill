"""Is the repository open, and is all the code there? The answer to O-REPO, read from `.forkproof/public.json`.

A licence says what others may do with the code. Whether they can read it at all is another question, and no file of the folder
answers it: somebody has to ask the place where the repository lives, with no account. `scripts/check_public.py` asks once and
writes down what it saw: the address, the day, the branch, the commit, and the fingerprint git keeps of every source file there.
This module asks nobody. It compares those fingerprints with the files of this folder at every run, so a file that is new or
changed since is named at once.

  yes            anybody can read the repository, and every source file of the app is there as it stands here
  partly         anybody can read it, and some source files are missing there, or are not as they stand here
  no             it cannot be read without an account
  not decided    nobody has asked yet
"""
import hashlib
import json
import os
import re

FILE = os.path.join(".forkproof", "public.json")
ID = re.compile(r"^[0-9a-f]{40}$")


def fingerprints(path):
    """The names git gives to this file's content: as it is, and with the line ends of Windows taken out, which git does too."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError:
        return set()
    return {hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest() for b in (raw, raw.replace(b"\r\n", b"\n"))}


def read(root):
    """What `check_public.py` wrote, or None when it is not there or is not what that script writes."""
    try:
        with open(os.path.join(root, FILE), encoding="utf-8") as fh:
            got = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(got, dict) or not isinstance(got.get("open"), bool) or not re.match(r"^https://[^\s`<>\"']{3,200}$", str(got.get("repository") or "")) \
            or not re.match(r"^\d{4}-\d\d-\d\d$", str(got.get("checked") or "")):
        return None
    if got["open"] and (not isinstance(got.get("files"), dict) or not ID.match(str(got.get("commit") or ""))):
        return None
    return got


def _some(names, most=4):
    return ", ".join(f"`{x}`" for x in names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


def compare(root, sources, there):
    """(source files that are not there, source files that are there with another content). `there`: {path: git's name of the content}."""
    missing = [p for p in sources if p not in there]
    return missing, [p for p in sources if p in there and there[p] not in fingerprints(os.path.join(root, p))]


def run(project, sources):
    """{"answer", "text"} for the source files of the app, their paths given from the project's folder."""
    got, sources = read(project.root), sorted(sources)
    if got is None:
        return {"answer": "unknown", "text": "Nobody has asked yet whether the repository can be read without an account, and whether every source file is in it."}
    home, day = re.sub(r"^https://", "", got["repository"]), got["checked"]
    if not got["open"]:
        return {"answer": "no", "text": f"A visitor with no account cannot read the repository `{home}` (asked on {day}): it is private, or it is not there. The code is not open yet, whatever its licence allows."}
    missing, other = compare(project.root, sources, got["files"])
    at = f"asked on {day}, commit `{got['commit'][:10]}`" + (f" of the branch `{got['branch']}`" if re.match(r"^[\w./\-]{1,80}$", str(got.get("branch") or "")) else "")
    n = f"{len(sources)} source file{'s' if len(sources) != 1 else ''}"
    if not missing and not other:
        return {"answer": "yes", "text": f"Anybody can read the repository `{home}`, and the app's {n} {'is' if len(sources) == 1 else 'are all'} there as {'it stands' if len(sources) == 1 else 'they stand'} here ({at})."}
    told = [f"{len(missing)} of the app's {n} {'is' if len(missing) == 1 else 'are'} not there: {_some(missing)}"] * bool(missing) \
        + [f"{len(other)} {'is' if len(other) == 1 else 'are'} there with another content than here: {_some(other)}"] * bool(other)
    return {"answer": "partly", "text": f"Anybody can read the repository `{home}`, and it does not hold all of this code ({at}). " + ". ".join(told) + "."}
