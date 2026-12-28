"""Reading a project's other files: what is in the folder beside the contracts, with nothing in it taken on trust.

A project can be a repository nobody here wrote. So this reads plain files only, up to a size, follows no link out of the
repository, runs nothing (git included), and opens no file that by its name holds a secret (`.env`, a key, a keystore).
What it hands on to a page goes through `clean` or `web` first: a user name, a password or a token inside an address, a
private key inside a command, never come out.

A folder that could not be read whole is not an empty one: `Tree.whole` and `Tree.unread` say what was left out, and
whoever says "none was found" has to say that too.
"""
import json
import os
import re
import urllib.parse

import compiler

# other people's code and what a build writes: never read
SKIP = compiler.SKIP_DIRS | {"dist", "build", "vendor", "target", "venv", "site-packages", "__pycache__", "bower_components", "lcov-report"}
HIDDEN = {".github", ".circleci"}                                   # the hidden folders that say what runs on a schedule
SECRET = re.compile(r"^\.env|^\.?(npm|pypi|net)rc$|\.(pem|key|p12|pfx|jks|keystore)$|keystore|^id_(rsa|dsa|ecdsa|ed25519)|secret|credential|mnemonic|private.?key", re.I)
MOST, TEXT = 30000, 400_000                                         # files looked at in one folder; bytes read of a text
UP = 6                                                              # how many folders up the repository may start

USER = re.compile(r"([a-z][a-z0-9+.\-]*://)[^\s/'\"]*@", re.I)
QUERY = re.compile(r"([a-z][a-z0-9+.\-]*://[^\s?#'\"]*)[?#][^\s'\")]*", re.I)
TOKEN = re.compile(r"\b(gh[opusr]_|github_pat_|glpat-|xox[abposr]-|sk-|npm_|AKIA|ASIA|AIza)[A-Za-z0-9_\-]{8,}|\beyJ[\w\-]{10,}\.[\w\-.]+")
NAMED = re.compile(r"([\w\-]*(?:api_?-?key|token|secret|passw(?:or)?d|mnemonic|private_?-?key|\bauth)[\w\-]*)(\s*[=:]\s*|\s+)(?=\S*\d)[^\s,;]{8,}", re.I)
WORD64 = re.compile(r"\b(0x)?[0-9a-fA-F]{64,}\b")                   # a private key has this shape, and so has a transaction's hash
MIXED = re.compile(r"(?<![\w/.-])(?!0x[0-9a-fA-F]{40}\b)(?=(?:[A-Za-z_]*\d){4})(?=\w*[a-z])(?=\w*[A-Z])\w{32,}")


def clean(text, most=160):
    """A text of the project as it may be shown: one line, nothing that looks like a secret, and not longer than `most`."""
    s = re.sub(r"[\x00-\x1f\x7f`]+", " ", str(text or "")[:4000])
    s = QUERY.sub(r"\1", USER.sub(r"\1", s))
    for rx in (TOKEN, WORD64, MIXED):
        s = rx.sub("…", s)
    s = re.sub(r"\s+", " ", NAMED.sub(r"\1\2…", s)).strip()
    return s if len(s) <= most else s[:most].rsplit(" ", 1)[0] + " …"


def web(address):
    """A web address with its host and its path alone: no user, no password, no query. "" when it is none, or when it
    cannot be told where the secret in it ends."""
    try:
        at = urllib.parse.urlsplit(str(address or "").strip())
        host, port = at.hostname or "", at.port
    except ValueError:
        return ""
    if at.scheme not in ("http", "https") or not re.match(r"^[a-z0-9.\-]+$", host) or "@" in at.path:
        return ""
    path = re.sub(r"[^\w./~%+:,\-]", "", at.path)
    return clean(f"{at.scheme}://{host}" + (f":{port}" if port else "") + ("" if path == "/" else path), 200)


def loads(text):
    """The JSON of a text, or None: a file with a mistake in it, or one nested so deep that it is no honest file."""
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        return None


def line_of(text, words):
    """The number of the first line that holds these words, or 1."""
    at = text.find(words)
    return text.count("\n", 0, at) + 1 if at >= 0 else 1


def repository(root):
    """The folder the git repository that holds the project starts at, or "". Never the person's home folder: a
    repository there holds everything else they own."""
    at, home = os.path.realpath(root), os.path.realpath(os.path.expanduser("~"))
    for _ in range(UP + 1):
        if at == home or at == os.path.dirname(at):
            return ""
        if os.path.exists(os.path.join(at, ".git")):
            return at
        at = os.path.dirname(at)
    return ""


class Tree:
    """The files of a project's folder, and of the repository around it when the project is one folder of it. A file is
    named from the project's root, so one outside of it begins with `../`."""

    def __init__(self, project):
        self.project = project
        self.root = os.path.realpath(project.root)
        self.top = repository(self.root) or self.root
        self.files, self.around = [], []
        self.dirs = []                                              # where a new file would show: read again by `stamp`
        self.whole, self.unread = True, []                          # [(file, why)]
        own = {os.path.normpath(os.path.join(self.root, x)) for x in [project.out, *project.libs] if x}
        self._walk(self.root, self.files, own)
        if self.top != self.root:
            self._walk(self.top, self.around, own | {self.root})

    def _walk(self, start, out, leave):
        stack, seen = [start], 0
        while stack:
            at = stack.pop()
            try:
                with os.scandir(at) as it:
                    found = sorted(it, key=lambda e: e.name)
            except OSError:
                self.unread.append((self.name(at), "the folder could not be opened"))
                continue
            if at != start and any(e.name == "SKILL.md" for e in found):
                continue                                            # a skill for an AI: no part of the app
            self.dirs.append(at)
            for e in found:
                try:
                    folder, file = e.is_dir(follow_symlinks=False), e.is_file(follow_symlinks=True)
                except OSError:
                    continue
                if folder:
                    if e.name not in SKIP and (not e.name.startswith(".") or e.name in HIDDEN) and e.path not in leave:
                        stack.append(e.path)
                elif file:
                    seen += 1
                    if seen > MOST:
                        self.whole = False
                        return
                    out.append(self.name(e.path))

    def name(self, path):
        return os.path.relpath(path, self.root).replace(os.sep, "/")

    def path(self, name):
        return os.path.normpath(os.path.join(self.root, name))

    def raw(self, name, most=TEXT, tail=True):
        """The bytes of a file, or None with the reason in `unread`. `tail`: a longer file is read up to `most`; without
        it a longer file is not read at all (half a JSON file is no JSON file)."""
        path = os.path.realpath(self.path(name))
        base = os.path.basename(name)
        if SECRET.search(base):
            return None
        if path != self.top and not path.startswith(self.top + os.sep):
            self.unread.append((name, "it is a link to a file outside the repository"))
            return None
        try:
            if not os.path.isfile(path):
                raise OSError("no plain file")
            if not tail and os.path.getsize(path) > most:
                self.unread.append((name, f"it is larger than the {most // 1_000_000} MB that are read"))
                return None
            with open(path, "rb") as fh:
                return fh.read(most)
        except OSError:
            self.unread.append((name, "it could not be opened"))
            return None

    def text(self, name, most=TEXT):
        raw = self.raw(name, most)
        return None if raw is None else raw.decode("utf-8", "replace")

    def json(self, name, most=4_000_000):
        """(the JSON of a file, its text), or (None, None) with the reason in `unread`."""
        raw = self.raw(name, most, tail=False)
        if raw is None:
            return None, None
        text = raw.decode("utf-8-sig", "replace")
        data = loads(text)
        if data is None:
            self.unread.append((name, "it is no valid JSON"))
        return data, text


def stamp_of(paths):
    """The newest change of these files and folders, for the page that asks whether anything changed."""
    t = 0.0
    for p in paths:
        try:
            t = max(t, os.path.getmtime(p))
        except OSError:
            t = max(t, 0.0)
    return t
