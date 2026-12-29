"""The review app's server. It listens on 127.0.0.1 only and reads the project. Nothing of the project leaves this
computer. It asks one address outside, GitHub's, and only when the reader names another project to look at.

  GET  /                 the app (web/index.html and the files beside it)
  GET  /api/about        which project this is, and whether it is the skill's example
  GET  /api/stamp        the name of the review that is served, which changes when a new reading is ready, and the steps
                         of the reading that runs
  GET  /api/progress     the steps of the reading that runs, with their seconds (server/progress.py)
  GET  /api/index        everything the pages show: the index, the checks, the dependency map, the forks, the plan
  GET  /api/file?path=   one Solidity file of the project, with the SHA-256 of its bytes on disk
  GET  /api/doc?path=    one Markdown document of the project
  GET  /api/ref?path=    one reference file of the skill
  GET  /api/others       the other projects this app has read, for looking and comparing
  POST /api/import       read another project's published review from GitHub (server/others.py). `of=<its id>` on the
                         addresses above then answers for that project, for reading only
  GET  /api/marks        the reader's own marks and the code they started from (.forkproof/marks.json, server/marks.py)
  GET  /api/run          how far the run of the tests is that a click started (server/runner.py)
  GET  /api/find?q=      the lines of the contracts, the tests and the documents that hold these words (server/find.py)
  POST /api/mark         one mark of the reader (checked, a question, wrong) with its note: written to .forkproof/marks.json
  POST /api/baseline     the code as it is now becomes the one the Changes page compares with: written to the same file
  POST /api/run          start a run of the project's own tests, or stop the one that runs
  POST /api/leave        the example closes, because a real project takes its address; any other project refuses

No page asks for an answer, and no address here takes one. The AI that runs the skill reads what the code leaves open and
writes what it found with `review.py --answer` (`write_answer`), or into the project's own files.

The project is read in the background, never inside a request. A page that opens before the first reading ends waits for
it and draws its steps. When the app starts on a project it has shown before, it serves the review of that time at once,
under a line that says from when it is, and reads the project again meanwhile (server/kept.py). A change of a file starts
a new reading; the page keeps the review it has until the new one is ready. A file that changes while a reading runs stops
that reading with everything it started, and the next one begins when the files are quiet. When what was saved does not
compile, the page keeps the last review that was read whole and says what the compiler said, and where.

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
import find
import firmlists
import folder
import gas
import indexer
import kept
import marks
import origin
import others
import passages
import places
import plan
import progress
import proofs
import public
import reading
import roadmap
import runner
import scripted
import tour
import versions

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
WEB = os.path.join(APP, "web")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}
STATIC = {"/" + n: (n, TYPES[os.path.splitext(n)[1]]) for n in sorted(os.listdir(WEB)) if os.path.splitext(n)[1] in TYPES}
STATIC["/"] = STATIC["/index.html"]
VERSION = versions.RUNNING                                                  # written once, in the header of SKILL.md
APP_ID = "forkproof-review"
NOT_READ = "The app could not read the project"


def build_all(project, index=None, say=None):
    """Everything the pages and the report show, for one state of the project. `say` hears the steps (progress.py)."""
    say = say or progress.QUIET
    index = index or indexer.build(project, say=say)
    if not index.get("ok"):
        return {"ok": False, "version": VERSION, "errors": index.get("errors", []), "how": index.get("how", ""),
                "project": {"root": project.root, "name": project.name, "kind": project.kind, "src": project.src, "test": project.test}}
    say.step("review", "the audit checks")
    c = checks.run(index, project)
    say.say("what the app needs besides the chain")
    d = depend.run(index, project)
    say.say("the audit documents")
    dc = docs.run(index, project)
    say.say("Ethereum's coming changes")
    r = roadmap.run(index, project, dc, c["hits"])
    say.say("the proofs")
    pf = proofs.run(index, project)
    say.say("the test plan")
    p = plan.run(index, project, d, r, dc, pf)
    say.say("the auditors' lists")
    au = firmlists.run(index, project, c, d)
    firmlists.settle(dc, au, project)
    say.say("the CROPS level")
    cr = crops.run(index, project, d, c, dc, r, au)             # the lists say whether the project's own audit is answered to its end
    say.say("gas")
    g = gas.run(index, project, r, c)
    say.say("the reasons and the tour")
    # the pages read the answers, with their lines: the working tables behind them (every value followed) stay here
    shown = {k: v for k, v in index.items() if k not in ("follow", "powers")}
    return {"ok": True, "version": VERSION, "example": is_example(project), "sample": is_sample(index), "index": shown,
            "checks": c, "depend": d, "docs": dc, "roadmap": r, "plan": p, "proofs": pf, "crops": cr, "gas": g, "auditors": au,
            "passages": passages.run(index, project, dc), "tour": tour.run(index, project), "versions": versions.run(project),
            "places": places.run(index, project, dc),
            "origins": origin.KINDS}


def is_example(project):
    """Is this the example that ships with the skill? It says so itself, in its .forkproof/config.json."""
    cfg = project._read_json(os.path.join(project.root, ".forkproof", "config.json")) or {}
    return cfg.get("example") is True


def is_sample(index):
    """Is the only contract the `Counter` that `forge init` writes? Then the project has no contract of its own yet."""
    own = [c for c in index["contracts"].values() if c["where"] == "src"]
    names = {f["name"] for f in index["functions"].values() if f["where"] == "src" and f["name"]}
    return [c["name"] for c in own] == ["Counter"] and {"setNumber", "increment"} <= names <= {"setNumber", "increment", "number"}


def is_sample_tests(project):
    """Is the only test the one `forge init` writes for its sample?"""
    files = list(places.of(project)["files"])
    return len(files) == 1 and files[0].endswith("Counter.t.sol") and "contract CounterTest" in (project._read(os.path.join(project.root, files[0])) or "")


class State:
    """One project in the app: the review that is served, and the reading that runs in the background."""

    def __init__(self, project):
        self.project = project
        self.lock = threading.Lock()                # what is served, and the files the page writes
        self.token = secrets.token_hex(16)
        self.id = hashlib.sha256(project.root.encode("utf-8")).hexdigest()[:16]     # tells the page that the project changed
        self.progress = progress.Progress(kept.timing_get(project))
        self._index = None
        self._index_stamp = None                    # the sources the index was read from
        self._all = None
        self._json = b""
        self._read_stamp = None                     # the files the last reading began from
        self._behind = None                         # why the review that is served is not the one of the files as they are now, or None
        self._served = ""                           # the name of the review that is served: the page compares with it
        self._thread = None
        self._some = threading.Event()              # there is a review to serve
        self._begin = threading.Lock()
        self._begun = False
        self.others = others.Others(lambda: self._all or {})
        self.run = runner.Run(project)              # the project's own tests, when a click asks for them: never by itself

    def code_stamp(self):
        """Changes when a contract, a test or the build's configuration is written, moved or taken away."""
        p, h = self.project, hashlib.sha256()

        def add(rel):
            try:
                s = os.stat(os.path.join(p.root, rel))
                h.update(f"{rel}:{s.st_size}:{s.st_mtime_ns};".encode("utf-8", "replace"))
            except OSError:
                pass
        for folder in dict.fromkeys([*p.src_folders, *p.test_folders]):
            for root, dirs, names in os.walk(os.path.join(p.root, folder)):
                dirs[:] = sorted(d for d in dirs if d not in ("node_modules", "out", "cache"))
                for name in sorted(names):
                    if name.endswith(".sol"):
                        add(os.path.relpath(os.path.join(root, name), p.root))
        for extra in ("foundry.toml", "remappings.txt", "hardhat.config.js", "hardhat.config.ts",
                      os.path.join(".forkproof", "config.json"), os.path.join(".forkproof", "runtime-edges.json")):
            add(extra)
        return h.hexdigest()[:16]

    def source_stamp(self):
        """Changes with the code, and with what the tests were seen doing: the compiler runs again, also when a run ends."""
        return f"{self.code_stamp()}:{self.run.mtime():.3f}"

    def stamp(self):
        p = self.project
        t = max(docs.stamp(p), roadmap.stamp(p), gas.stamp(p), tour.stamp(p), folder.stamp(p), proofs.stamp(p))    # and the files the folder's answers rest on
        for extra in (os.path.join(p.root, ".forkproof", "review.json"), os.path.join(p.root, ".forkproof", "dependencies.json"),
                      os.path.join(p.root, versions.STAMP), os.path.join(p.root, public.FILE), os.path.join(p.root, places.FILE),
                      os.path.join(p.root, ".gitignore"), os.path.join(APP, "knowledge", "checks.json"), os.path.join(APP, "knowledge", "dependencies.json"),
                      os.path.join(APP, "knowledge", "crops.json"), os.path.join(p.root, "script"), os.path.join(p.root, "scripts"),
                      *(os.path.join(p.root, n) for n in crops.licence_names(p.root))):
            try:
                t = max(t, os.path.getmtime(extra))
            except OSError:
                pass
        return f"{self.source_stamp()}:{t:.3f}:{scripted.stamp(p)}"

    def begin(self):
        """Once: show the review of the last run, if one was kept, and start reading the project."""
        with self._begin:
            if self._begun:
                return
            data, at = kept.review_get(self.project)
            if data is not None:
                # the review as the app showed it last, under the day it is from. It is never served as the project of now
                data.update(stamp=f"kept:{at:.0f}", token=self.token, projectId=self.id, asOf={"at": at})
                with self.lock:
                    self._all, self._index, self._served = data, data.get("index"), data["stamp"]
                    self._json = json.dumps(data, separators=(",", ":")).encode("utf-8")
                self._some.set()
            self._begun = True
        self.ensure()

    def ensure(self):
        """Start a reading when the files are not the ones the last reading began from. One reading at a time."""
        with self.lock:
            if self._thread and self._thread.is_alive():
                return
            if self.stamp() == self._read_stamp:
                return
            self.progress.start("first" if not self._json else "again" if (self._all or {}).get("asOf") else "change")
            self._thread = threading.Thread(target=self._read, daemon=True)
            self._thread.start()

    def _watch(self, hold, began, over):
        """Beside a reading: stop it when a source file is not the one it began with. What it would say is of no state of the project."""
        while not over.wait(1):
            if self.code_stamp() != began:
                return hold.stop()

    def _quiet(self):
        """Wait until nothing is written for a second: a save of many files is one change, and no compiler starts in its middle."""
        was = None
        while was != self.code_stamp():
            was = self.code_stamp()
            time.sleep(1)

    def _contracts(self):
        """One name for the text of the contracts as they are on disk now, whatever the tests are."""
        h = hashlib.sha256()
        for path in self.project.sources(self.project.src):
            h.update(f"{path}:".encode("utf-8", "replace") + hashlib.sha256((self.project._read(os.path.join(self.project.root, path)) or "").encode("utf-8", "replace")).digest())
        return h.hexdigest()[:24]

    def _keep_shown(self, data, contracts):
        """Why the review that is on the page stays there instead of the one just read, or None. A half-typed line takes no page away:
        the last review that was read whole stays, with what the compiler said. When only the tests do not compile and the
        contracts are the ones it shows, it stays too; when the contracts changed, they are shown alone, as they are now."""
        shown = self._all
        if not shown or not shown.get("ok"):
            return None
        if not data.get("ok"):
            what, errors = "code" if data.get("how") or not str((data.get("errors") or [""])[0]).startswith(NOT_READ) else "app", data.get("errors") or []
        elif not data["index"].get("testsOk") and shown["index"].get("testsOk") and shown.get("contracts") == contracts:
            what, errors = "tests", data["index"].get("testErrors") or []
        else:
            return None
        text = str(errors[0]) if errors else ""
        place = re.search(r"-->\s*([^\s:]+:\d+)", text)
        return {"what": what, "at": time.time(), "place": place.group(1) if place else "", "more": max(0, len(errors) - 1),
                "said": next((x.strip() for x in text.split("\n") if x.strip()), "")[:300]}

    def _read(self):
        """One reading of the project, followed from a thread and made in a process of its own (reading.py), so that its
        memory goes back to the computer. What is served changes at its end, in one step. A source file that changes meanwhile
        stops it, and the reading begins again."""
        say, ss, st, raw, contracts = self.progress, "", "", b"", ""
        while True:
            hold, over = reading.Hold(), threading.Event()
            try:
                self.project.__init__(self.project.root)                # the configuration may have changed
                began = self.code_stamp()
                ss, st, contracts = self.source_stamp(), self.stamp(), self._contracts()
                threading.Thread(target=self._watch, args=(hold, began, over), daemon=True).start()
                raw = reading.apart(self.project.root, say, hold)
                data = json.loads(raw)
            except reading.Stopped:
                over.set()
                self._quiet()
                say.start("change")
                continue
            except Exception as e:  # the page shows the sentence; the next change of a file starts a new reading
                p, why = self.project, str(e) if isinstance(e, reading.Ended) else f"{type(e).__name__}: {e}"
                data = {"ok": False, "version": VERSION, "errors": [f"{NOT_READ}: {why}"], "how": "",
                        "project": {"root": p.root, "name": p.name, "kind": p.kind, "src": p.src, "test": p.test}}
                raw = json.dumps(data).encode("utf-8")
            over.set()
            break
        behind = self._keep_shown(data, contracts)
        if behind:
            with self.lock:
                self._behind, self._read_stamp = behind, st
            if say.echo:
                say.echo(f"  the review on the page stays as it was: {behind['said']}" + (f" ({behind['place']})" if behind["place"] else ""))
            say.end()
            return
        mine = {"stamp": st, "token": self.token, "projectId": self.id, "contracts": contracts, "readAt": time.time()}
        data.update(mine)
        raw = raw.rstrip()[:-1] + b"," + json.dumps(mine).encode("utf-8")[1:]       # the same five, without packing everything again
        with self.lock:
            self._all, self._json, self._read_stamp, self._served, self._behind = data, raw, st, st, None
            if data.get("ok"):
                self._index, self._index_stamp = data["index"], ss
        self._some.set()
        took = say.end()
        if data.get("ok"):
            kept.review_put(self.project, raw)
            if all(name in took for name, _ in progress.STEPS):
                kept.timing_put(self.project, took)

    def payload(self):
        """The review that is served. Only the first reading of a project that was never shown makes a page wait."""
        self.begin()
        self.ensure()
        self._some.wait()
        return self._json

    def status(self):
        """What a page asks every two seconds: is the review it holds still the one that is served, and what is being read?"""
        self.begin()
        self.ensure()
        now = self.progress.snapshot()
        return {"stamp": self._served, "projectId": self.id, "marks": marks.stamp(self.project), "reading": now if now["reading"] else None,
                "behind": self._behind}

    def mark(self, body):
        with self.lock:
            return marks.write(self.project, body)

    def baseline(self, body):
        with self.lock:
            if self._behind and self._behind["what"] != "tests":
                return {"ok": False, "error": "the code as it is now was not read: try again when it compiles"}
            if not self._index or not self._index.get("ok") or self._index_stamp is None:
                return {"ok": False, "error": "the code is still being read: try again when the reading has ended"}
            return marks.baseline(self.project, self._index, clear=body.get("clear") is True)


def run_tests(state, body):
    """Start the run of the tests, or stop it. What cannot start says why, in a sentence for the page."""
    if body.get("do") == "stop":
        state.run.stop()
        return {"ok": True}
    with state.lock:
        index = state._index if state._index_stamp is not None and state._index_stamp == state.source_stamp() else None
    if state._behind and not state.progress.snapshot()["reading"]:
        return {"ok": False, "error": "The code as it is now does not compile, so no test can run. Try again when it does."}
    if not index or not index.get("ok"):
        return {"ok": False, "error": "The code is still being read. Try again when the reading has ended."}
    try:
        state.run.start(index)
    except runner.Refused as e:
        return {"ok": False, "error": str(e)}
    return {"ok": True}


def write_answer(project, body):
    """Write one answer to a check into .forkproof/review.json: the one writer, for `review.py --answer` and `--answers`. `by`
    says who wrote it."""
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
            try:
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):      # the page was closed or drawn again while it loaded
                self.close_connection = True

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
                    return self._send(200, state.status())
                if url.path == "/api/progress":
                    return self._send(200, state.progress.snapshot())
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
                if url.path == "/api/find":
                    return self._send(200, find.run(state.project, state._index, q.get("q", [""])[0]))
                if url.path == "/api/run":
                    return self._send(200, {"ok": True, "run": state.run.snapshot()})
                if url.path == "/api/marks":
                    return self._send(200, marks.read(state.project))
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
            writers = {"/api/mark": state.mark, "/api/baseline": state.baseline,
                       "/api/run": lambda body: run_tests(state, body)}
            if path not in writers and path != "/api/import":
                return self._send(404, {"ok": False, "error": "not found"})
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if n > 65536:
                    return self._send(413, {"ok": False, "error": "too large"})
                body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
                if path == "/api/import":
                    return self._send(200, {"ok": True, "of": state.others.bring(body.get("link"))})
                return self._send(200, writers[path](body))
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


def serve(project, port=4680, tries=20, echo=None):
    """Start the server on the first free port from `port`, or in the example's place when the example is met first.
    Returns (server, port, state, whether the example was replaced). Raises the last OSError when no port opened: a
    PermissionError when this program may not open one at all, which is what an AI's sandbox usually answers.
    `echo` prints one line for each step of a reading."""
    state = State(project)
    state.progress.echo = echo                                  # one line for each step of a reading, for a terminal
    last = None
    for p in range(port, port + tries):
        try:
            return _started(state, p), p, state, False
        except OSError as e:
            last = e
        if isinstance(last, PermissionError):                   # a sandbox: there is nobody at this port to ask
            continue
        if is_example(project) or not _close_example(p):
            continue
        for _ in range(50):                                     # the example lets go of the port within a moment
            try:
                return _started(state, p), p, state, True
            except OSError as e:
                last = e
                time.sleep(0.1)
    raise last


def _started(state, port):
    """The server at a port, with the reading of the project begun: it does not wait for a page to ask."""
    httpd = _listen(state, port)
    threading.Thread(target=state.begin, daemon=True).start()
    return httpd


def _listen(state, port):
    httpd = ThreadingHTTPServer(("127.0.0.1", port), handler_for(state, port))
    httpd.daemon_threads = True
    return httpd
