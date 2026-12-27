"""Another project, to look at or to compare with: its own review, read from GitHub.

A project that publishes its review keeps it in a folder `forkproof/` of its repository (scripts/website.py writes it).
That folder is the standard: `site.json` names what is in it, `data/index.js` holds everything the pages show, and each
source file and document is one more file in `data/`. This module reads those files and nothing else.

  - It asks one address only, raw.githubusercontent.com, and only when the reader named a project. A redirect to any
    other address is refused. What it sends is the address of the file.
  - What comes back is data. Each file is one JSON value after a fixed beginning: it is parsed, never run, and a file of
    any other shape is refused. The page writes every text of it as text; and before it gets there, each text of the
    index loses the two characters markup needs (`plain`), so no text of somebody else can become part of the page.
  - It is kept in memory, for reading only, until the app stops. Nothing of it is written on this computer.
  - It is that project's own review of itself. Nothing here checks that it is true.
"""
import json
import re
import threading
import urllib.error
import urllib.parse
import urllib.request

HOST = "raw.githubusercontent.com"
BASE = f"https://{HOST}/"
STANDARD = 1                                # the shape of the folder this version writes and reads
FOLDER = "forkproof"
MOST = {"site.json": 4 << 20, "data/index.js": 64 << 20, "data/site.js": 4 << 20}
MOST_FILE, MOST_KEPT, SECONDS = 8 << 20, 8, 20
NEEDS = {"index": dict, "checks": dict, "depend": dict, "docs": dict, "roadmap": dict, "plan": dict, "crops": dict}
PART = re.compile(r"^(file|doc)-\d{1,6}$")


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
        if isinstance(site.get("standard"), int) and site["standard"] > STANDARD:
            raise Refused(f"this review was made by a newer Forkproof ({_say(site.get('version'), 20)}), which writes the folder in a shape "
                          "this one does not read. Update Forkproof on this computer (npx forkproof@latest update --apply), then import it again")
        raw, about = _get(base + "data/index.js", MOST["data/index.js"]), _get(base + "data/site.js", MOST["data/site.js"])
        if raw is None or about is None:
            raise Refused("a file of the review is missing from the repository")
        data, (about, table) = _put(raw, "index"), _about(about)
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
            self.kept[oid] = {"of": of, "base": base, "map": table, "json": json.dumps(data, separators=(",", ":")).encode("utf-8"), "parts": {}}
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
