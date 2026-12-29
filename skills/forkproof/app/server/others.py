"""Another project, to look at or to compare with: its own review, read from GitHub.

A project that publishes its review keeps it in a folder `forkproof/` of its repository (scripts/website.py writes it).
That folder is the standard, and `site.json` says what is in it. `data/index.js` holds everything the pages show but the text
of the project's own files:

  - standard 2: the folder has no copy of them. `site.json` names each file the review was made from with its SHA-256, and the
    file is read from its own place in the repository: at the branch, tag or commit of the link, and when it differs there, at the
    commit the review was made from. A file that is not the one the review was made from is shown and said to have changed.
  - standard 1 (Forkproof 1.0.0 to 1.4.0): each source file and document is one more file in `data/`.

This module reads those files and nothing else.

  - It asks one address only, raw.githubusercontent.com, and only when the reader named a project. A redirect to any
    other address is refused. What it sends is the address of the file.
  - What comes back is data. Each file is one JSON value after a fixed beginning: it is parsed, never run, and a file of
    any other shape is refused. The page writes every text of it as text; and before it gets there, each text of the
    index loses the two characters markup needs (`plain`), so no text of somebody else can become part of the page.
  - It is kept in memory, for reading only, until the app stops. Nothing of it is written on this computer.
  - It is that project's own review of itself. Nothing here checks that it is true.
"""
import datetime
import hashlib
import json
import re
import threading
import urllib.error
import urllib.parse
import urllib.request

HOST = "raw.githubusercontent.com"
BASE = f"https://{HOST}/"
STANDARD = 2                                # the shape of the folder this version writes; it reads every one up to it
FOLDER = "forkproof"
MOST = {"site.json": 4 << 20, "data/index.js": 64 << 20, "data/site.js": 4 << 20}
MOST_FILE, MOST_KEPT, SECONDS = 8 << 20, 8, 20
NEEDS = {"index": dict, "checks": dict, "depend": dict, "docs": dict, "roadmap": dict, "plan": dict, "crops": dict}
PART = re.compile(r"^(file|doc)-\d{1,6}$")
COMMIT, HASH = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$"), re.compile(r"^[0-9a-f]{64}$")


class Refused(Exception):
    """Something the reader has to be told, in plain words."""


class _SameHost(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        to = urllib.parse.urlparse(newurl)
        if to.scheme != "https" or to.netloc != HOST:
            raise Refused("GitHub sent the request to another address, so nothing was read")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def place(link):
    """(owner, repository, branch or commit, folder) of a GitHub link or of `owner/repository`."""
    link = str(link or "").strip()
    if len(link) > 500:
        raise Refused("this link is too long")
    m = re.match(r"^(?:(?:https?://)?(?:www\.)?github\.com/|git@github\.com:)?([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/([A-Za-z0-9._-]{1,100}?)(?:\.git)?(?:/(?:tree|blob)/([^/?#]+)((?:/[^?#]*)?))?/?(?:[?#].*)?$", link)
    if not m or m.group(2) in (".", ".."):
        raise Refused("write a GitHub link, such as https://github.com/owner/project, or owner/project")
    folder = urllib.parse.unquote(m.group(4) or "").strip("/")
    folder = re.sub(r"(^|/)(site\.json|index\.html|README\.md)$", "", folder)
    parts = [p for p in folder.split("/") if p]
    if any(p in (".", "..") or not re.match(r"^[\w .@+-]{1,120}$", p) for p in parts):
        raise Refused("the folder in this link has a name this app does not read")
    ref = urllib.parse.unquote(m.group(3) or "HEAD")
    if not re.match(r"^[\w.@+-]{1,120}$", ref):
        raise Refused("the branch in this link has a name this app does not read")
    return m.group(1), m.group(2), ref, "/".join(parts)


def _get(path, most):
    """The bytes at `path` of the one address. None when GitHub has no such file."""
    opener = urllib.request.build_opener(_SameHost)
    req = urllib.request.Request(BASE + urllib.parse.quote(path), headers={"User-Agent": "forkproof-review", "Accept": "*/*"})
    try:
        with opener.open(req, timeout=SECONDS) as r:
            data = r.read(most + 1)
    except urllib.error.HTTPError as e:
        if e.code in (400, 404):
            return None
        raise Refused(f"GitHub answered {e.code}. Try again in a while" if e.code in (403, 429) or e.code >= 500 else f"GitHub answered {e.code}")
    except (urllib.error.URLError, OSError) as e:
        raise Refused(f"GitHub could not be reached: {getattr(e, 'reason', e)}")
    if len(data) > most:
        raise Refused(f"{path.rsplit('/', 1)[-1]} is larger than this app reads ({most >> 20} MB)")
    return data


def _json(text, what):
    try:
        return json.loads(text, parse_constant=lambda _c: 0)
    except (ValueError, RecursionError):
        raise Refused(f"{what} is not in the shape this app reads")


def _put(data, name):
    """The value of a file `FORKPROOF.put("<name>",<JSON>);`, without running it."""
    text = data.decode("utf-8", "replace").strip()
    head = f"FORKPROOF.put({json.dumps(name)},"
    if not text.startswith(head) or not text.endswith(");"):
        raise Refused(f"data/{name}.js is not in the shape this app reads")
    return _json(text[len(head):-2], f"data/{name}.js")


def _about(data):
    text = data.decode("utf-8", "replace")
    m = re.match(r"^\s*FORKPROOF\.about=(\{.*\});\s*\nFORKPROOF\.map=(\{.*\});\s*$", text, re.S)
    if not m:
        raise Refused("data/site.js is not in the shape this app reads")
    about, table = _json(m.group(1), "data/site.js"), _json(m.group(2), "data/site.js")
    return about if isinstance(about, dict) else {}, {str(k): v for k, v in table.items() if isinstance(v, str) and PART.match(v)}


def _inside(path):
    """Is this a plain path inside a folder: no way up, no root, no empty part and no sign that is not written?"""
    return isinstance(path, str) and 0 < len(path) <= 1000 and not re.search(r"[\x00-\x1f\x7f\\]", path) and not any(p in ("", ".", "..") for p in path.split("/"))


def _join(*parts):
    return "/".join(p for p in parts if p)


def _originals(site, at):
    """What `site.json` of standard 2 says about the project's own files, found in the folder `at` of the repository: {path as the
    index writes it: (its place in the project, its SHA-256)}, the project's folder in the repository now, the one it had at the
    review's commit, and that commit. Refused when a word of it is not in the shape website.py writes."""
    made, links = site.get("from"), site.get("links") or {}
    was, folder, commit = site.get("project"), site.get("folder"), site.get("commit") or ""
    if not isinstance(made, dict) or not isinstance(links, dict) or not (was == "" or _inside(was)) or not _inside(folder) or not isinstance(commit, str) or commit and not COMMIT.match(commit):
        raise Refused("site.json is not in the shape this app reads")
    files = {}
    for path, sha in made.items():
        place = links.get(path, path)
        if _inside(path) and _inside(place) and isinstance(sha, str) and HASH.match(sha):       # any other is not asked for, whoever names it
            files[plain(path)] = (place, sha)
    now = at[:-len(folder)].strip("/") if ("/" + at).endswith("/" + folder) else was           # the project's folder may have been moved since
    return files, now, was, commit


def same(data, sha):
    """Is this the file with that SHA-256? Git may change the ends of the lines between two computers: the lines are the same then."""
    unix = data.replace(b"\r\n", b"\n")
    return sha in (hashlib.sha256(x).hexdigest() for x in (data, unix, unix.replace(b"\n", b"\r\n")))


def _day(iso):
    """`2026-03-01` as a person writes it. A text of any other shape comes back as it is."""
    try:
        d = datetime.date.fromisoformat(iso)
        return f"{d.day} {d.strftime('%B %Y')}"
    except (TypeError, ValueError):
        return iso


def plain(x):
    """The same value, with every `<` and every `"` in it replaced by a sign that looks alike and means nothing to a page."""
    if isinstance(x, str):
        return x.replace("<", "\u2039").replace('"', "\u201d")
    if isinstance(x, list):
        return [plain(v) for v in x]
    if isinstance(x, dict):
        return {plain(k): plain(v) for k, v in x.items()}
    return x


def _say(value, most=120):
    return re.sub(r"[\x00-\x1f\x7f]", " ", str(value if value is not None else ""))[:most]


class Others:
    """The projects this app read, by a name of its own. `own` gives what never comes from outside: the addresses the pages
    link to and the skill's reference library."""

    def __init__(self, own=None):
        self.kept, self.lock, self.own = {}, threading.Lock(), own or (lambda: {})

    def bring(self, link):
        owner, repo, ref, folder = place(link)
        tries = [folder] if folder.rsplit("/", 1)[-1] == FOLDER else [f"{folder}/{FOLDER}".strip("/")] + ([folder] if folder else [])
        base = site = None
        for at in tries:
            base = f"{owner}/{repo}/{ref}/" + (at + "/" if at else "")
            site = _get(base + "site.json", MOST["site.json"])
            if site is not None:
                break
        if site is None:
            raise Refused(f"{owner}/{repo} has no folder {tries[0]}/ with a review in it, or it is not public. A project publishes one with Forkproof's website.py")
        site = _json(site.decode("utf-8", "replace"), "site.json")
        if not isinstance(site, dict) or not isinstance(site.get("files"), list):
            raise Refused("site.json is not in the shape this app reads")
        standard = site["standard"] if isinstance(site.get("standard"), int) else 1
        if standard > STANDARD:
            raise Refused(f"this review was made by a newer Forkproof ({_say(site.get('version'), 20)}), which writes the folder in a shape "
                          "this one does not read. Update Forkproof on this computer (npx forkproof@latest update --apply), then import it again")
        source = _originals(site, base.split("/", 3)[3].strip("/")) if standard > 1 else None
        raw, about = _get(base + "data/index.js", MOST["data/index.js"]), b"" if source else _get(base + "data/site.js", MOST["data/site.js"])
        if raw is None or about is None:
            raise Refused("a file of the review is missing from the repository")
        data, (about, table) = _put(raw, "index"), ({"made": _day(site.get("made")), "commit": site.get("commit")}, {}) if source else _about(about)
        if not isinstance(data, dict) or data.get("ok") is not True or any(not isinstance(data.get(k), t) for k, t in NEEDS.items()) or not isinstance(data["index"].get("project"), dict):
            raise Refused(f"this review ({_say(site.get('version'), 20) or 'its version is not said'}) lacks a part every version of Forkproof writes, so it "
                          "cannot be read. That project writes it again with website.py")
        data, ours = plain(data), self.own()
        for part, key in (("crops", "source"), ("crops", "mandate"), ("roadmap", "source"), ("docs", "refs")):      # the skill's own, never theirs
            if key in ours.get(part, {}):
                data[part][key] = ours[part][key]
        who = f"{owner}/{repo}" + (f"/{base.split('/', 3)[3].strip('/')}" if tries[0] != FOLDER else "")
        name = _say(data["index"]["project"].get("name"), 60) or repo
        oid = re.sub(r"[^a-z0-9]+", "-", f"{who}-{ref if ref != 'HEAD' else ''}".lower()).strip("-")[:120]
        of = {"id": oid, "name": name, "who": who, "link": f"https://github.com/{owner}/{repo}" + (f"/tree/{ref}/{folder}" if folder or ref != "HEAD" else ""),
              "made": _say(about.get("made"), 40), "commit": _say(about.get("commit"), 40),
              "version": _say(data.get("version") or site.get("version"), 20), "standard": site.get("standard") if isinstance(site.get("standard"), int) else None}
        data.update(stamp="", token="", projectId="", of=of)
        with self.lock:
            self.kept.pop(oid, None)
            self.kept[oid] = {"of": of, "base": base, "map": table, "source": source, "repo": f"{owner}/{repo}/", "ref": ref, "json": json.dumps(data, separators=(",", ":")).encode("utf-8"), "parts": {}}
            while len(self.kept) > MOST_KEPT:
                self.kept.pop(next(iter(self.kept)))
        return of

    def list(self):
        with self.lock:
            return [k["of"] for k in self.kept.values()]

    def index(self, oid):
        with self.lock:
            got = self.kept.get(oid)
        return got["json"] if got else None

    def part(self, oid, kind, path):
        """One source file or document of a project that was read."""
        with self.lock:
            got = self.kept.get(oid)
        if not got:
            return {"ok": False, "error": "this project is not open in the app any more: import it again"}
        if got["source"]:
            if path not in got["parts"]:
                answer = self._original(got, path)
                if not answer["ok"]:
                    return answer
                got["parts"][path] = answer
            return got["parts"][path]
        name = got["map"].get(f"{kind}:{path}")
        if not name:
            return {"ok": False, "error": "it is not part of that project's review"}
        if name not in got["parts"]:
            data = _get(got["base"] + f"data/{name}.js", MOST_FILE)
            if data is None:
                return {"ok": False, "error": "GitHub does not have this file of the review any more"}
            value = _put(data, name)
            if not isinstance(value, dict) or not isinstance(value.get("text"), str):
                raise Refused(f"data/{name}.js is not in the shape this app reads")
            got["parts"][name] = {"ok": True, "path": path, "text": value["text"], "sha256": _say(value.get("sha256"), 64), "committed": value.get("committed") if isinstance(value.get("committed"), bool) else None}
        return got["parts"][name]

    def _original(self, got, path):
        """One file of a project, read from its own place in the repository. `changed`: it is not the file the review was made from.
        `newer`: it is that file, and the place the reader named has another one now."""
        files, now, was, commit = got["source"]
        if path not in files:
            return {"ok": False, "error": "it is not part of that project's review"}
        (place, sha), ref, shown, gone = files[path], got["ref"], None, ""
        at = "as its repository is now" if ref == "HEAD" else f"at {ref}"
        tries = [(ref, now, at)] + ([(commit, was, f"at commit {commit[:7]}, the one of the review")] if commit and (commit, was) != (ref, now) else [])
        for where, folder, words in tries:
            try:
                data = _get(got["repo"] + _join(where, folder, place), MOST_FILE)
            except Refused:
                if shown is None:                                           # nothing to show: the reader is told why
                    raise
                break
            if data is None:
                gone = f", because {'the repository' if ref == 'HEAD' else ref} does not have it now"
                continue
            as_made = same(data, sha)
            answer = {"ok": True, "path": path, "text": data.decode("utf-8", "replace").replace("\r\n", "\n"), "sha256": sha, "checked": True, "changed": not as_made,
                      "newer": as_made and shown is not None, "from": f"read from GitHub, {words}{gone}"}
            if as_made:
                return answer
            shown = answer                                                  # when no place has the right one, the review's own commit is the nearest to it
        return shown or {"ok": False, "error": f"{_join(was, place)} is not in the repository, neither {at} nor at the commit the review was made from"}
