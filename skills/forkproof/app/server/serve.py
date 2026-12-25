"""The review app's server. It listens on 127.0.0.1 only and reads the project. Nothing of the project leaves this
computer. It asks one address outside, GitHub's, and only when the reader names another project to look at.

  GET  /                 the app (web/index.html and the files beside it)
  GET  /api/about        which project this is, and whether it is the skill's example
  GET  /api/stamp        a number that changes when a source, a test, a document or an answer changes
  GET  /api/index        everything the pages show: the index, the checks, the dependency map, the forks, the plan
  GET  /api/file?path=   one Solidity file of the project, with the SHA-256 of its bytes on disk
  GET  /api/doc?path=    one Markdown document of the project
  GET  /api/ref?path=    one reference file of the skill
  GET  /api/others       the other projects this app has read, for looking and comparing
  POST /api/import       read another project's published review from GitHub (server/others.py). `of=<its id>` on the
                         addresses above then answers for that project, for reading only
  POST /api/answer       the reader's answer to a check: written to .forkproof/review.json in the project
  POST /api/leave        the example closes, because a real project takes its address; any other project refuses

The example is there to be looked at before a person has a project. When the app starts on a real project and finds
the example at its address, the example closes and the project is shown there: a page left open on the example turns to
the project by itself. An app that shows somebody's project is never closed: the new one takes the next free port.

A request whose Host is not this server's own address is refused, so that a web page open in the same browser cannot
reach the app through a name it controls. A write also needs the token the app's own page received.
"""
import hashlib
import http.client
import json
import os
import re
import secrets
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import checks
import crops
import depend
import docs
import firmlists
import gas
import indexer
import others
import plan
import roadmap

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
WEB = os.path.join(APP, "web")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}
STATIC = {"/" + n: (n, TYPES[os.path.splitext(n)[1]]) for n in sorted(os.listdir(WEB)) if os.path.splitext(n)[1] in TYPES}
STATIC["/"] = STATIC["/index.html"]
with open(os.path.join(os.path.dirname(APP), "SKILL.md"), encoding="utf-8") as _fh:
    VERSION = re.search(r'version: "?([^"\s]+)', _fh.read()).group(1)      # written once, in the header of SKILL.md
APP_ID = "forkproof-review"


def build_all(project, index=None):
    """Everything the pages and the report show, for one state of the project."""
    index = index or indexer.build(project)
    if not index.get("ok"):
        return {"ok": False, "errors": index.get("errors", []), "how": index.get("how", ""),
                "project": {"root": project.root, "name": project.name, "kind": project.kind, "src": project.src, "test": project.test}}
    c = checks.run(index, project)
    d = depend.run(index, project)
    dc = docs.run(index, project)
    r = roadmap.run(index, project, dc, c["hits"])
    p = plan.run(index, project, d, r, dc)
    cr = crops.run(index, project, d, c, dc, r)
    g = gas.run(index, project, r, c)
    return {"ok": True, "version": VERSION, "example": is_example(project), "sample": is_sample(index), "index": index,
            "checks": c, "depend": d, "docs": dc, "roadmap": r, "plan": p, "crops": cr, "gas": g, "auditors": firmlists.run(index, project)}


def is_example(project):
    """Is this the example that ships with the skill? It says so itself, in its .forkproof/config.json."""
    cfg = project._read_json(os.path.join(project.root, ".forkproof", "config.json")) or {}
    return cfg.get("example") is True


def is_sample(index):
    """Is the only contract the `Counter` that `forge init` writes? Then the project has no contract of its own yet."""
    own = [c for c in index["contracts"].values() if c["where"] == "src"]
    names = {f["name"] for f in index["functions"].values() if f["where"] == "src" and f["name"]}
    return [c["name"] for c in own] == ["Counter"] and {"setNumber", "increment"} <= names <= {"setNumber", "increment", "number"}


class State:
    def __init__(self, project):
        self.project = project
        self.lock = threading.Lock()
        self.token = secrets.token_hex(16)
        self.id = hashlib.sha256(project.root.encode("utf-8")).hexdigest()[:16]     # tells the page that the project changed
        self._index = None
        self._index_stamp = None
        self._all = None
        self._all_stamp = None
        self._json = b""
        self.others = others.Others(lambda: self._all or {})

    def source_stamp(self):
        """Changes when a contract, a test or the build's configuration changes: the compiler runs again."""
        p = self.project
        t, n = 0.0, 0
        for folder in (p.src, p.test):
            base = os.path.join(p.root, folder)
            for root, dirs, names in os.walk(base):
                dirs[:] = [d for d in dirs if d not in ("node_modules", "out", "cache")]
                for name in names:
                    if name.endswith(".sol"):
                        n += 1
                        try:
                            t = max(t, os.path.getmtime(os.path.join(root, name)))
                        except OSError:
                            pass
        for extra in ("foundry.toml", "remappings.txt", "hardhat.config.js", "hardhat.config.ts",
                      os.path.join(".forkproof", "config.json"), os.path.join(".forkproof", "runtime-edges.json")):
            try:
                t = max(t, os.path.getmtime(os.path.join(p.root, extra)))
            except OSError:
                pass
        return f"{t:.3f}:{n}"

    def stamp(self):
        p = self.project
        t = max(docs.stamp(p), roadmap.stamp(p), gas.stamp(p))
        for extra in (os.path.join(p.root, ".forkproof", "review.json"), os.path.join(p.root, ".forkproof", "dependencies.json"),
                      os.path.join(p.root, ".gitignore"), os.path.join(APP, "knowledge", "checks.json"), os.path.join(APP, "knowledge", "dependencies.json"),
                      os.path.join(APP, "knowledge", "crops.json"), os.path.join(p.root, "LICENSE"), os.path.join(p.root, "script"), os.path.join(p.root, "scripts")):
            try:
                t = max(t, os.path.getmtime(extra))
            except OSError:
                pass
        return f"{self.source_stamp()}:{t:.3f}"

    def payload(self):
        with self.lock:
            ss, st = self.source_stamp(), self.stamp()
            if self._index is None or ss != self._index_stamp:
                self.project.__init__(self.project.root)  # the configuration may have changed
                self._index = indexer.build(self.project)
                self._index_stamp = ss
                self._all_stamp = None
            if self._all_stamp != st:
                self._all = build_all(self.project, self._index)
                self._all["stamp"] = st
                self._all["token"] = self.token
                self._all["projectId"] = self.id
                self._json = json.dumps(self._all, separators=(",", ":")).encode("utf-8")
                self._all_stamp = st
            return self._json

    def answer(self, body):
        with self.lock:
            return write_answer(self.project, body)


def write_answer(project, body):
    """Write one answer to a check into .forkproof/review.json: the one writer, for the page and for
    `review.py --answer`. `by` says who wrote it when it was not written in the page."""
    key = str(body.get("key", ""))[:400]
    state = body.get("state", "")
    if not key or state not in ("ok", "issue", ""):
        return {"ok": False, "error": "an answer needs a key and a state of ok, issue or empty"}
    folder = os.path.join(project.root, ".forkproof")
    path = os.path.join(folder, "review.json")
    data = project._read_json(path) or {}
    answers = data.setdefault("answers", {})
    if state == "" and not body.get("note"):
        answers.pop(key, None)
    else:
        answers[key] = {"state": state, "note": str(body.get("note", ""))[:4000], "hash": str(body.get("hash", ""))[:64],
                        "at": time.strftime("%Y-%m-%d")}
        if body.get("by"):
            answers[key]["by"] = str(body["by"])[:80]
    os.makedirs(folder, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, path)
    return {"ok": True}


def handler_for(state, port):
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        server_version = "ForkproofReview/" + VERSION

        def log_message(self, fmt, *args):
            pass

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            if isinstance(body, (dict, list)):
                body = json.dumps(body).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(body)

        def _host_ok(self):
            if self.headers.get("Host", "") not in allowed_hosts:
                self._send(403, {"ok": False, "error": "this server answers its own address only"})
                return False
            return True

        def do_GET(self):
            if not self._host_ok():
                return
            url = urlparse(self.path)
            q = parse_qs(url.query)
            try:
                if url.path in STATIC:
                    name, ctype = STATIC[url.path]
                    with open(os.path.join(WEB, name), "rb") as fh:
                        return self._send(200, fh.read(), ctype)
                if url.path == "/api/stamp":
                    return self._send(200, {"stamp": state.stamp(), "projectId": state.id})
                if url.path == "/api/about":
                    return self._send(200, {"app": APP_ID, "version": VERSION, "name": state.project.name,
                                            "example": is_example(state.project), "token": state.token})
                if url.path == "/api/others":
                    return self._send(200, {"ok": True, "others": state.others.list()})
                of = q.get("of", [""])[0]
                if of:
                    if url.path == "/api/index":
                        got = state.others.index(of)
                        return self._send(200 if got else 404, got or {"ok": False, "gone": True, "error": "this project is not open in the app any more: import it again"})
                    if url.path in ("/api/file", "/api/doc"):
                        return self._send(200, state.others.part(of, url.path.rsplit("/", 1)[1], q.get("path", [""])[0]))
                    return self._send(404, {"ok": False, "error": "not found"})
                if url.path == "/api/index":
                    return self._send(200, state.payload())
                if url.path == "/api/file":
                    return self._send(200, indexer.file_payload(state.project, q.get("path", [""])[0]))
                if url.path in ("/api/doc", "/api/ref"):
                    rel = q.get("path", [""])[0]
                    text = docs.doc_text(state.project, rel) if url.path == "/api/doc" else docs.ref_text(rel)
                    if text is None:
                        return self._send(404, {"ok": False, "error": "no such document"})
                    return self._send(200, {"ok": True, "path": rel, "text": text, "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()})
                return self._send(404, {"ok": False, "error": "not found"})
            except others.Refused as e:
                return self._send(200, {"ok": False, "error": str(e)})
            except OSError as e:
                return self._send(404, {"ok": False, "error": str(e)})
            except Exception as e:  # the page shows the message; the server keeps running
                return self._send(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})

        def do_POST(self):
            if not self._host_ok():
                return
            origin = self.headers.get("Origin")
            if origin and urlparse(origin).netloc not in allowed_hosts:
                return self._send(403, {"ok": False, "error": "a write comes from the app's own page only"})
            if self.headers.get("X-Review-Token", "") != state.token or "application/json" not in self.headers.get("Content-Type", ""):
                return self._send(403, {"ok": False, "error": "a write needs the app's token"})
            path = urlparse(self.path).path
            if path == "/api/leave":
                if not is_example(state.project):
                    return self._send(403, {"ok": False, "error": "this app shows a project, not the example: it stays open"})
                self._send(200, {"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return None
            if path not in ("/api/answer", "/api/import"):
                return self._send(404, {"ok": False, "error": "not found"})
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if n > 65536:
                    return self._send(413, {"ok": False, "error": "too large"})
                body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
                if path == "/api/import":
                    return self._send(200, {"ok": True, "of": state.others.bring(body.get("link"))})
                return self._send(200, state.answer(body))
            except others.Refused as e:
                return self._send(200, {"ok": False, "error": str(e)})
            except (ValueError, OSError, AttributeError) as e:
                return self._send(400, {"ok": False, "error": str(e)})

    return Handler


def _close_example(port):
    """Ask the app at `port` to close, if it is this app and shows the example. True when it agreed."""
    base = f"http://127.0.0.1:{port}/api/"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))       # never through a proxy: it is this machine
    try:
        with opener.open(base + "about", timeout=2) as r:
            about = json.loads(r.read(65536).decode("utf-8"))
        if not isinstance(about, dict) or about.get("app") != APP_ID or about.get("example") is not True:
            return False
        req = urllib.request.Request(base + "leave", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json", "X-Review-Token": str(about.get("token", ""))})
        with opener.open(req, timeout=5) as r:
            return r.status == 200
    except (OSError, ValueError, http.client.HTTPException):    # another program, or one that does not answer: it is left alone
        return False


def serve(project, port=4680, tries=20):
    """Start the server on the first free port from `port`, or in the example's place when the example is met first.
    Returns (server, port, state, whether the example was replaced). Raises the last OSError when no port opened: a
    PermissionError when this program may not open one at all, which is what an AI's sandbox usually answers."""
    state = State(project)
    last = None
    for p in range(port, port + tries):
        try:
            return _listen(state, p), p, state, False
        except OSError as e:
            last = e
        if isinstance(last, PermissionError):                   # a sandbox: there is nobody at this port to ask
            continue
        if is_example(project) or not _close_example(p):
            continue
        for _ in range(50):                                     # the example lets go of the port within a moment
            try:
                return _listen(state, p), p, state, True
            except OSError as e:
                last = e
                time.sleep(0.1)
    raise last


def _listen(state, port):
    httpd = ThreadingHTTPServer(("127.0.0.1", port), handler_for(state, port))
    httpd.daemon_threads = True
    return httpd
