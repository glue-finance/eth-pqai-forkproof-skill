"""What is kept of a project between two runs, so that a large one opens at once and a script does not read it twice.

Three things, each in one file:

  the index of the code     the compiler's reading of the contracts and the tests, with the walk of every function. It is
                            used again only for exactly the same files: every file the compiler read has the same bytes,
                            the folders hold the same files, the settings are the same, and the same code of this skill
                            reads them. One byte of difference and the project is read again.
  the last review           what the app showed last. The app shows it while it reads the project again, under a line
                            that says from when it is; it is never shown as the project of now.
  how long a reading took   the seconds of each step, so that the page that waits can say how far it is.

They are kept in the cache folder of the user's account, never in the project: nothing a repository carries can stand in
for them, and no cache is ever committed by accident. `FORKPROOF_CACHE` names another folder; `FORKPROOF_CACHE=off`
keeps nothing. A folder that cannot be written, as in an AI's sandbox, keeps nothing either, and everything works as
without it. Delete the folder at any time.
"""
import gzip
import hashlib
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DAYS = 30                                   # a project nobody opened for this long is forgotten
_OWN = {}


def base():
    """The folder everything is kept in, or None when nothing is kept."""
    named = os.environ.get("FORKPROOF_CACHE")
    if named is not None:
        named = named.strip()
        return None if named.lower() in ("", "0", "off", "no", "false") else os.path.abspath(os.path.expanduser(named))
    if sys.platform == "darwin":
        root = "~/Library/Caches"
    elif os.name == "nt":
        root = os.environ.get("LOCALAPPDATA") or "~/AppData/Local"
    else:
        root = os.environ.get("XDG_CACHE_HOME") or "~/.cache"
    return os.path.join(os.path.expanduser(root), "forkproof")


def folder(project):
    """The folder of one project, by the place of the project on this computer. None when nothing is kept."""
    at = base()
    return os.path.join(at, hashlib.sha256(os.path.realpath(project.root).encode("utf-8")).hexdigest()[:20]) if at else None


def skill():
    """A name for the code that reads a project: the files of this folder and what they know. A change of one of them
    makes everything kept by the code before it unusable."""
    if "skill" not in _OWN:
        h = hashlib.sha256()
        for at in (HERE, os.path.join(os.path.dirname(HERE), "knowledge")):
            for name in sorted(os.listdir(at)) if os.path.isdir(at) else []:
                if name.endswith((".py", ".json")):
                    with open(os.path.join(at, name), "rb") as fh:
                        h.update(name.encode("utf-8") + b"\0" + fh.read() + b"\0")
        _OWN["skill"] = h.hexdigest()[:24]
    return _OWN["skill"]


def _sha(path):
    try:
        with open(path, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()
    except OSError:
        return ""


def _settings(project, with_tests):
    """Everything besides the source files that decides what the index holds."""
    h = hashlib.sha256()
    for name in ("foundry.toml", "remappings.txt", "hardhat.config.js", "hardhat.config.ts", "hardhat.config.cjs", "hardhat.config.mjs",
                 os.path.join(".forkproof", "config.json"), os.path.join(".forkproof", "runtime-edges.json"), os.path.join(".forkproof", "seen-edges.json")):
        h.update(f"{name}={_sha(os.path.join(project.root, name))};".encode("utf-8"))
    h.update(repr((project.solc(), bool(with_tests), project.src_folders, project.test_folders, os.path.realpath(project.root))).encode("utf-8"))
    # which folders of the source folder are test code is decided by files this digest does not list (a deploy script)
    h.update(repr(sorted((k, repr(v)) for k, v in project.helpers().items())).encode("utf-8"))
    h.update(repr(sorted(project.by_hand())).encode("utf-8"))     # and so is who creates a contract
    return h.hexdigest()


def _listed(project, with_tests):
    return project.sources(project.src) + ([p for p in project.sources(project.test)] if with_tests else [])


def _full(project, path):
    return path if os.path.isabs(path) else os.path.join(project.root, path)


def _read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _write(path, data, packed=False):
    """One file, whole or not at all. False when the folder cannot be written."""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = f"{path}.{os.getpid()}.tmp"
        if packed:
            with gzip.open(tmp, "wb", compresslevel=1) as fh:
                fh.write(data)
        else:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(data, fh)
        os.replace(tmp, path)
        return True
    except OSError:
        return False


def _unpack(path):
    try:
        with gzip.open(path, "rb") as fh:
            return fh.read()
    except (OSError, EOFError, ValueError):
        return None


# ── the index of the code ────────────────────────────────────────────────────────────────────────────────────────────
def index_get(project, with_tests):
    """The index that was built from exactly the files the project holds now, or None."""
    at = folder(project)
    if not at:
        return None
    name = os.path.join(at, "index-tests" if with_tests else "index-src")
    meta = _read(name + ".meta.json")
    if not isinstance(meta, dict) or meta.get("skill") != skill() or meta.get("settings") != _settings(project, with_tests):
        return None
    if meta.get("listed") != _listed(project, with_tests) or not isinstance(meta.get("files"), dict) or not meta["files"]:
        return None
    if any(_sha(_full(project, path)) != sha for path, sha in meta["files"].items()):
        return None
    raw = _unpack(name + ".json.gz")
    if raw is None or hashlib.sha256(raw).hexdigest() != meta.get("sha256"):
        return None
    try:
        index = json.loads(raw)
    except ValueError:
        return None
    return index if isinstance(index, dict) and index.get("ok") is True else None


def index_put(project, with_tests, index, read):
    """Keep an index, with the name of every file it was built from. `read` is every file the compiler read."""
    at = folder(project)
    if not at or not index.get("ok") or not read:
        return False
    # also the files of the folders the compiler did not read: tests that do not compile are left out of a reading, and
    # the index is another one once they are mended
    files = {path: _sha(_full(project, path)) for path in dict.fromkeys(list(read) + _listed(project, with_tests))}
    if not all(files.values()):
        return False                                             # a file is gone already: this index is of no state to keep
    raw = json.dumps(index, separators=(",", ":")).encode("utf-8")
    name = os.path.join(at, "index-tests" if with_tests else "index-src")
    meta = {"skill": skill(), "settings": _settings(project, with_tests), "listed": _listed(project, with_tests), "files": files,
            "sha256": hashlib.sha256(raw).hexdigest(), "at": time.time(), "root": project.root}
    try:
        os.remove(name + ".meta.json")                          # never a new index under the name of the one before
    except OSError:
        pass
    done = _write(name + ".json.gz", raw, packed=True) and _write(name + ".meta.json", meta)
    _forget(os.path.dirname(at), at)
    return done


# ── the last review the app showed ───────────────────────────────────────────────────────────────────────────────────
def review_get(project):
    """(the review the app showed last, when) for this code of the skill, or (None, 0)."""
    at = folder(project)
    meta = _read(os.path.join(at, "review.meta.json")) if at else None
    if not isinstance(meta, dict) or meta.get("skill") != skill() or meta.get("root") != project.root:
        return None, 0
    raw = _unpack(os.path.join(at, "review.json.gz"))
    if raw is None or hashlib.sha256(raw).hexdigest() != meta.get("sha256"):
        return None, 0
    try:
        data = json.loads(raw)
    except ValueError:
        return None, 0
    return (data, float(meta.get("at") or 0)) if isinstance(data, dict) and data.get("ok") is True else (None, 0)


def review_put(project, raw):
    """Keep the review that is shown now. `raw` is its JSON, as the page receives it."""
    at = folder(project)
    if not at:
        return False
    meta = {"skill": skill(), "root": project.root, "sha256": hashlib.sha256(raw).hexdigest(), "at": time.time()}
    try:
        os.remove(os.path.join(at, "review.meta.json"))
    except OSError:
        pass
    return _write(os.path.join(at, "review.json.gz"), raw, packed=True) and _write(os.path.join(at, "review.meta.json"), meta)


# ── how long the steps of a reading took ─────────────────────────────────────────────────────────────────────────────
def timing_get(project):
    at = folder(project)
    got = _read(os.path.join(at, "timing.json")) if at else None
    return {k: float(v) for k, v in got.items() if isinstance(v, (int, float))} if isinstance(got, dict) else {}


def timing_put(project, seconds):
    at = folder(project)
    return bool(at) and _write(os.path.join(at, "timing.json"), seconds)


def _forget(top, keep):
    """Take away what was kept of the projects nobody opened for a month. Only folders this module wrote are touched."""
    try:
        names = os.listdir(top)
    except OSError:
        return
    now = time.time()
    for name in names:
        full = os.path.join(top, name)
        if full == keep or len(name) != 20 or not all(c in "0123456789abcdef" for c in name) or not os.path.isdir(full):
            continue
        try:
            newest = max((os.path.getmtime(os.path.join(full, n)) for n in os.listdir(full)), default=0)
        except OSError:
            continue
        if now - newest > DAYS * 86400:
            shutil.rmtree(full, ignore_errors=True)
