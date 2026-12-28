"""The part of `selftest.py` that tries whether a repository is open and complete: `check_public.py`, and `app/server/public.py`,
which compares what that script wrote with the files here. No network: the repositories are folders this test makes.

Each case has its look-alike: a repository that is open and holds other code, one that holds less, one that only you can read, and
a place that gave no answer, which says nothing about the repository.
"""
import http.server
import json
import os
import shutil
import subprocess
import tempfile
import threading
from types import SimpleNamespace

from _common import SKILL
import check_public
import compiler
import crops
import public

DAY = "2026-01-02"


def _git(at, *args):
    who = ["-c", "user.name=Selftest", "-c", "user.email=selftest@example.invalid", "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main", "-c", "core.autocrlf=false"]
    return subprocess.run(["git", "-C", at, *who, *args], capture_output=True, text=True, check=True, env=dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")).stdout.strip()


def _put(root, rel, text):
    at = os.path.join(root, rel)
    os.makedirs(os.path.dirname(at), exist_ok=True)
    with open(at, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def run(bad):
    before = len(bad)

    def must(ok, what):
        if not ok:
            bad.append("the open repository: " + what)
    with tempfile.TemporaryDirectory(prefix="fp-public-") as tmp:
        _visitor(tmp, must)
        _compared(tmp, must)
        _address(must)
    _licences(must)
    _shelf(must)
    if len(bad) == before:
        print("ok    the repository: open and complete, open with less or other code, closed, and no answer are told apart; a licence that "
              "converts is no fault of the code")


def _visitor(tmp, must):
    """What `look` sees, on repositories made here."""
    work, bare = os.path.join(tmp, "work"), os.path.join(tmp, "there.git")
    os.makedirs(work)
    _git(work, "init", "-q")
    _put(work, "app/src/Pot.sol", "contract Pot {}\n")
    _put(work, "app/src/deep/Lid.sol", "contract Lid {}\n")
    _put(work, "app/foundry.toml", "[profile.default]\n")
    _put(work, "README.md", "a pot\n")
    _git(work, "add", "."), _git(work, "commit", "-qm", "first")
    _git(work, "checkout", "-qb", "next")
    _put(work, "app/src/Pot.sol", "contract Pot { uint256 x; }\n")
    _git(work, "commit", "-qam", "second")
    _git(work, "checkout", "-q", "main")
    _git(tmp, "clone", "-q", "--bare", work, bare)
    url = "file://" + bare
    got = check_public.look(url, allow="file")
    must(got["open"] and got["branch"] == "main" and got["commit"] == _git(work, "rev-parse", "HEAD"), f"the branch and the commit it opens with: {got.get('branch')}, {got.get('commit')}")
    must(sorted(got["tree"]) == ["README.md", "app/foundry.toml", "app/src/Pot.sol", "app/src/deep/Lid.sol"], f"the files of the repository: {sorted(got['tree'])}")
    must(got["tree"]["app/src/Pot.sol"] in public.fingerprints(os.path.join(work, "app/src/Pot.sol")), "git's name of a file's content is not worked out as git does")
    must(check_public.look(url, "next", allow="file")["tree"]["app/src/Pot.sol"] != got["tree"]["app/src/Pot.sol"], "another branch is read as the first one")
    must(check_public.within(got["tree"], ["src/Pot.sol", "src/deep/Lid.sol"], "") == "app/" and check_public.within(got["tree"], ["app/src/Pot.sol"], "") == "", "the folder of the repository the project stands in")
    # no answer is never "not open"; and only https is asked by the script itself
    for what, ask in (("a branch that is not there", lambda: check_public.look(url, "gone", allow="file")), ("a way of asking that is not allowed", lambda: check_public.look(url))):
        try:
            ask()
            must(False, f"{what} was taken as an answer")
        except check_public.NoAnswer:
            pass
    _closed(must)
    says = check_public.SHUT.search
    must(all(says(x) for x in ("fatal: could not read Username for 'https://example.org': terminal prompts disabled", "remote: Repository not found.", "fatal: Authentication failed for 'https://example.org/a/b'",
                               "fatal: unable to access 'https://example.org/a/b/': The requested URL returned error: 404")), "a repository a visitor cannot read is not seen as closed")
    must(not any(says(x) for x in ("fatal: unable to access 'https://example.org/a/b/': Could not resolve host: example.org", "fatal: unable to access 'https://example.org/a/b/': Failed to connect to example.org port 443",
                                   "fatal: unable to access 'https://example.org/a/b/': The requested URL returned error: 503", "fatal: unable to access 'https://example.org/a/b/': The requested URL returned error: 403", "SSL certificate problem: unable to get local issuer certificate")), "a place that cannot be reached is taken for a closed repository")
    kept = os.environ.get("GIT_ASKPASS"), os.environ.get("GH_TOKEN")
    os.environ.update(GIT_ASKPASS="/bin/echo", GH_TOKEN="secret")
    try:
        env = check_public.visitor("/nowhere")
        must(env["GIT_ASKPASS"] == "" and "GH_TOKEN" not in env and env["HOME"] == "/nowhere" and env["GIT_CONFIG_NOSYSTEM"] == "1", "a visitor with no account carries a password of yours")
    finally:
        for k, v in zip(("GIT_ASKPASS", "GH_TOKEN"), kept):
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


def _closed(must):
    """A place of this computer that answers as a host does for a repository that is private (it asks who you are, or says there is
    none), and for one it cannot serve now."""
    class Host(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            code = int(self.path.split("/")[1])
            self.send_response(code)
            if code == 401:
                self.send_header("WWW-Authenticate", 'Basic realm="host"')
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *a):
            pass
    try:
        host = http.server.HTTPServer(("127.0.0.1", 0), Host)
    except OSError as e:
        print(f"skip  a closed repository was not tried: this program may not open a local port ({e})")
        return
    threading.Thread(target=host.serve_forever, daemon=True).start()
    try:
        for code, want in ((401, "closed"), (404, "closed"), (503, "no answer"), (403, "no answer")):
            try:
                got = check_public.look(f"http://127.0.0.1:{host.server_address[1]}/{code}/pot", allow="http")
                got = "open" if got["open"] else "closed"
            except check_public.NoAnswer:
                got = "no answer"
            must(got == want, f"a host that answers {code} is read as {got}, and must be read as {want}")
    finally:
        host.shutdown()
        host.server_close()


def _compared(tmp, must):
    """What the app says of it, for the files as they are now."""
    root = os.path.join(tmp, "app")
    _put(root, "src/Pot.sol", "contract Pot {}\n")
    _put(root, "src/Lid.sol", "contract Lid {}\n")
    here, sources = SimpleNamespace(root=root), ["src/Pot.sol", "src/Lid.sol"]
    name = lambda p: sorted(public.fingerprints(os.path.join(root, p)))[0]

    def told(**more):
        _put(root, ".forkproof/public.json", json.dumps(dict({"repository": "https://example.org/me/pot", "checked": DAY, "open": True, "branch": "main", "commit": "a" * 40,
                                                              "files": {p: name(p) for p in sources}}, **more)))
        return public.run(here, sources)
    must(public.run(here, sources)["answer"] == "unknown", "nobody asked, and it is answered")
    got = told()
    must(got["answer"] == "yes" and "example.org/me/pot" in got["text"] and DAY in got["text"], f"an open repository with every file: {got}")
    must(told(files={"src/Pot.sol": name("src/Pot.sol")})["answer"] == "partly", "a file that is missing there")
    must("src/Lid.sol" in told(files={"src/Pot.sol": name("src/Pot.sol")})["text"], "the file that is missing is not named")
    must(told(files={"src/Pot.sol": name("src/Pot.sol"), "src/Lid.sol": "b" * 40})["answer"] == "partly", "a file with another content there")
    must(told(open=False)["answer"] == "no" and "private" in public.run(here, sources)["text"], "a repository only its owner can read")
    for what, more in (("no commit", {"commit": ""}), ("no list of files", {"files": None}), ("no day", {"checked": "today"}), ("an address of another kind", {"repository": "file:///tmp/pot"}), ("a word for yes", {"open": "yes"})):
        must(told(**more)["answer"] == "unknown", f"{what} in the file, and it is answered")
    told()
    _put(root, "src/Pot.sol", "contract Pot { uint256 later; }\n")
    got = public.run(here, sources)
    must(got["answer"] == "partly" and "src/Pot.sol" in got["text"], f"a file changed here since: {got}")
    _put(root, "src/Pot.sol", "contract Pot {}\r\n")
    must(public.run(here, sources)["answer"] == "yes", "the line ends of Windows are taken for another content")


def _address(must):
    """The address that is asked: never with what is secret in it."""
    project = SimpleNamespace(config={}, root="/nowhere")
    for given, want in (("https://me:pass@example.org/me/pot.git", "https://example.org/me/pot"), ("git@example.org:me/pot.git", "https://example.org/me/pot"), ("ssh://git@example.org:22/me/pot", "https://example.org/me/pot"),
                        ("/home/me/pot", ""), ("ext::sh -c x", "")):
        got = check_public.address(project, given)[0]
        must(got == want and (not want or check_public.WEB.match(got)), f"the address of `{given.split('@')[-1]}` is read as `{got}`")
    must(check_public.address(SimpleNamespace(config={"repository": "https://example.org/me/pot"}, root="/nowhere"), "")[0] == "https://example.org/me/pot", "the address in the settings is not read")
    must(not check_public.WEB.match("http://example.org/a/b") and not check_public.WEB.match("https://example.org/a/b --upload-pack=x") and not check_public.WEB.match("https://localhost/a"), "an address that is no plain https one is asked")


BUSL = """Business Source License 1.1

Parameters

Licensor:             Pot Makers
Change Date:          The earlier of 2030-01-01 or the date in a record
                      that the makers keep in public,
                      where one exists.

Change License:       GNU General Public License v2.0 or later
%s
"""


def _licences(must):
    """MIT and a licence that converts are both fine. One that never lets everybody use the code is not, and none at all is not."""
    source = os.path.join(SKILL, "app", "selftest", "crops", "fixed")
    with tempfile.TemporaryDirectory(prefix="fp-licence-") as tmp:
        for i, (what, text, spdx, licence, files_) in enumerate((
                ("an open source licence", "MIT License\n", "MIT", "yes", "yes"),
                ("a licence that converts", BUSL % "", "BUSL-1.1", "yes", "yes"),
                ("one that never converts", "PolyForm Noncommercial License 1.0.0\n", "PolyForm-Noncommercial-1.0.0", "partly", "partly"),
                ("files nobody may use", "MIT License\n", "UNLICENSED", "yes", "no"),
                ("no licence", "", "MIT", "no", "yes"))):
            root = os.path.join(tmp, str(i))
            shutil.copytree(source, root)
            for at, _, names in os.walk(os.path.join(root, "src")):
                for n in names:
                    with open(os.path.join(at, n), encoding="utf-8") as fh:
                        code = fh.read()
                    _put(at, n, code.replace("SPDX-License-Identifier: MIT", "SPDX-License-Identifier: " + spdx))
            os.remove(os.path.join(root, "LICENSE"))
            if text:
                _put(root, "LICENSE", text)
            got = _asked(root)
            must((got["O-LICENCE"]["answer"], got["O-FILES"]["answer"]) == (licence, files_), f"{what}: {got['O-LICENCE']['answer']}, {got['O-FILES']['answer']} ({got['O-LICENCE']['text']} {got['O-FILES']['text']})")
            if spdx == "BUSL-1.1":
                must("a record that the makers keep in public, where one exists" in got["O-LICENCE"]["text"].replace("  ", " ") and "GNU General Public License v2.0 or later" in got["O-LICENCE"]["text"], f"the change date over several lines: {got['O-LICENCE']['text']}")
                must("ETHBEAT" in got["O-LICENCE"]["text"], "it does not say that ETHBEAT's guide counts such a licence later")


def _shelf(must):
    """Licences kept in a folder of their own, as large projects do, and a list of other people's licences, which is none of the app's."""
    source = os.path.join(SKILL, "app", "selftest", "crops", "fixed")
    for what, names, want in (("two licences in the folder `licenses`", {"licenses/BUSL_LICENSE": BUSL % "", "licenses/MIT_LICENSE": "MIT License\n"}, "yes"),
                              ("a licence with its name in front", {"MIT-LICENSE": "MIT License\n"}, "yes"), ("the folder of the REUSE standard", {"LICENSES/MIT.txt": "MIT License\n"}, "yes"),
                              ("the licences of other people's code only", {"third-party-license.txt": "MIT License\n"}, "no"), ("an empty folder `licenses`", {"licenses/.keep": ""}, "no")):
        with tempfile.TemporaryDirectory(prefix="fp-shelf-") as tmp:
            root = os.path.join(tmp, "app")
            shutil.copytree(source, root)
            os.remove(os.path.join(root, "LICENSE"))
            for n, text in names.items():
                _put(root, n, text)
            found = crops.licence_files(SimpleNamespace(root=root, _read=lambda p: open(p, encoding="utf-8").read()))
            must(bool(found) == (want == "yes") and len(found) == (len(names) if want == "yes" else 0), f"{what}: {[x['name'] for x in found]}")


def _asked(root):
    import indexer
    import serve
    project = compiler.Project(root)
    out = serve.build_all(project, indexer.build(project))
    return {q["id"]: q for p in out["crops"]["properties"] for q in p["questions"]}
