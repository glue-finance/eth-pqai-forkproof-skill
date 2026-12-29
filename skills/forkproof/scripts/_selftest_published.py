"""The part of `selftest.py` that tries the published review: the folder `website.py` writes, what its pages read and where, the
workflow that puts it on GitHub Pages, one look at it on this computer, and the import of somebody else's.

No file of the project may be copied into the folder. Each way to read an original is tried on two cases that look alike: the
file the review was made from, and one that changed or lies somewhere else. The workflow's own script is taken out of the file
`website.py` writes and run on a small checkout. There is no network: GitHub is a table of files made here.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import urllib.error
import urllib.request

from _common import SKILL, read
import compiler
import docs
import others
import update
import website

SMALL = os.path.join(SKILL, "app", "selftest", "crops", "fixed")
CONTRACT = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.24;\n"
sha = lambda text: hashlib.sha256(text.encode("utf-8")).hexdigest()


def _put(root, rel, text):
    os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
    with open(os.path.join(root, rel), "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def _commit(root, words):
    update.git(root, "add", "-A")
    update.git(root, "-c", "user.name=selftest", "-c", "user.email=selftest@example.invalid", "-c", "commit.gpgsign=false", "commit", "--quiet", "--allow-empty", "-m", words)
    return update.git(root, "rev-parse", "HEAD")


def _made(root, out, publish_open=False, workflow=False):
    """(what it wrote, "") or (None, why it refused)."""
    try:
        return website.build(compiler.Project(root), out, argparse.Namespace(publish_open=publish_open, workflow=workflow)), ""
    except SystemExit as e:
        return None, str(e)


def _counterexample(must):
    """A counterexample a run found is open like a finding, as long as nothing it rests on changed since."""
    one = lambda state, fresh: {"name": "check_" + state + str(fresh), "file": "test/A.t.sol", "state": state, "result": {"fresh": fresh} if state != "written" else None}
    data = {"docs": {"findings": {"open": []}}, "checks": {"hits": []},
            "proofs": {"layers": [{"name": "Halmos", "statements": [one("proved", True), one("refuted", True), one("refuted", False), one("undecided", True), one("written", False)]}]}}
    said = website.still_open(data)
    must(len(said) == 1 and "check_refutedTrue" in said[0], f"a counterexample is not kept off a public page, or something else is: {said}")
    del data["proofs"]
    must(website.still_open(data) == [], "a review with no proof is refused")


def _site(out):
    return json.loads(read(os.path.join(out, website.KEPT)) or "{}")


def _said(out):
    """(what data/site.js says about the site, the files its pages show)."""
    text = read(os.path.join(out, "data", "site.js")) or ""
    about, files = re.search(r"FORKPROOF\.about=(\{.*\});", text), re.search(r"FORKPROOF\.files=(\[.*\]);", text)
    return json.loads(about.group(1)) if about else {}, json.loads(files.group(1)) if files else []


def _copies(root, out):
    """The files of the folder that hold the whole text of a file of the project, as it is or as a text inside other data."""
    texts = {n: read(os.path.join(base, n)) or "" for base, _d, names in os.walk(out) for n in names}
    whole = {p: (read(os.path.join(root, p)) or "").strip() for p in _site(out)["from"]}
    return sorted((n, p) for p, t in whole.items() if len(t) > 40 for n, text in texts.items() if t in text or json.dumps(t)[1:-1] in text)


def websites(bad):
    """7. The website of a small app: what is written, what is refused, what a change does to it, and that it holds no copy."""
    if not shutil.which("git"):
        print("skip  the website was not tried: git is not installed")
        return
    before = len(bad)

    def must(true, words):
        if not true:
            bad.append("the website: " + words)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = os.path.realpath(tmp)
        root = os.path.join(tmp, "shield")
        shutil.copytree(SMALL, root)
        out = os.path.join(root, "forkproof")
        put = lambda rel, text: _put(root, rel, text)

        update.git(root, "init", "--quiet")
        update.git(root, "remote", "add", "origin", "https://github.com/Somebody/Shield.git")
        put("README.md", "# Shield\n\nWhat this small app is for, in one sentence that is long enough to be found again.\n")
        shutil.copyfile(os.path.join(root, "src", "Shield.sol"), os.path.join(root, "src", "Draft.sol"))
        put(".gitignore", "src/Draft.sol\nprivate/\n")
        done, why = _made(root, out)
        must(not done and "src/Draft.sol" in why and not os.path.exists(out), f"it must refuse a source file git ignores, and it said `{why}`")
        os.remove(os.path.join(root, "src", "Draft.sol"))
        put("private/plan.md", "# What nobody may read\n")
        os.symlink(os.path.join("private", "plan.md"), os.path.join(root, "PLAN.md"))
        done, why = _made(root, out)
        must(not done and "private/plan.md" in why and not os.path.exists(out), f"it must refuse a link to a file git ignores, and it said `{why}`")
        os.remove(os.path.join(root, "PLAN.md"))
        put("audit/FINDINGS.md", "# Findings\n\n## Open\n\n### F-1. Anybody can take the pool\n\n**Severity:** high\n")
        done, why = _made(root, out)
        must(not done and "F-1" in why and not os.path.exists(out), f"it must refuse while a finding is open, and it said `{why}`")
        done, why = _made(root, out, publish_open=True)
        must(done and "F-1" in (read(os.path.join(out, "data", "site.js")) or ""), f"with --publish-open it must be written and name the open finding: `{why}`")
        put("audit/FINDINGS.md", "# Findings\n\n## Open\n\nNothing is open.\n\n## Closed\n\n### F-2. The last note is worth less\n\n**State:** ACCEPTED (low): \"we keep it, the loss is one unit\"\n")
        done, why = _made(root, out)
        said = _said(out)[0]
        must(done and "F-2" in " ".join(said.get("kept") or []) and not said.get("open"), f"a finding the project accepted must be named on the first page, and the page says {said.get('kept')}: `{why}`")
        put("audit/FINDINGS.md", "# Findings\n\n## Open\n\nNothing is open.\n")
        put("forkproof/CNAME", "shield.example\n")                  # a file of the builder's own, kept at every renewal
        done, why = _made(root, out)
        must(done, f"it was not written: `{why}`")
        if done:
            shown = ["src/Shield.sol", "test/Shield.t.sol", "README.md", "audit/FINDINGS.md"]
            must(sorted(done["waiting"]) == sorted(shown), f"with no commit yet, every file the pages show must be named as one no visitor can read, and it names {done['waiting']}")
            first = _commit(root, "the app")
            done, why = _made(root, out)
            must(done and done["waiting"] == [], f"after a commit of every file, it still names {done and done['waiting']} as in no commit")
            text, (about, files), site = {n: read(os.path.join(out, n)) or "" for n in _site(out)["files"]}, _said(out), _site(out)
            names = json.loads(re.search(r"FORKPROOF\.map=(\{.*\});", text["data/site.js"]).group(1))
            must(done["url"] == "https://somebody.github.io/Shield/forkproof/", f"its address reads {done['url']}")
            must(names and all(k.startswith("ref:") and f"data/{n}.js" in text for k, n in names.items()), "a page of the skill's library that it names has no file, or it keeps a file of the project under data/")
            must(not any(root in t or tmp in t for t in text.values()), "it carries the address of a folder of this computer")
            must("F-1" not in text["data/site.js"] and os.path.isfile(os.path.join(out, "CNAME")), "a renewal must take the closed finding off and keep the builder's own file")

            # no copy: the folder names each original, with the hash it had
            must(_copies(root, out) == [], f"the folder holds a copy of a file of the project: {_copies(root, out)[:3]}")
            must(not [n for n in text if website.COPY.match(n)], "the folder holds the files of standard 1")
            must(sorted(site["shown"]) == sorted(shown) and [f[0] for f in files] == site["shown"] and site["links"] == {}, f"the files its pages show must be the code, the tests and the documents, in one order for the pages and for a program: {site['shown']} and {[f[0] for f in files]}")
            must(all(f[1] == site["from"][f[0]] == hashlib.sha256(open(os.path.join(root, f[0]), "rb").read()).hexdigest() for f in files), "a file is named with a SHA-256 that is not the one it has")
            must((site["standard"], site["commit"], site["repository"], site["project"], site["folder"]) == (2, first, "https://github.com/Somebody/Shield", "", "forkproof")
                 and all(about[k] == site[k] for k in ("commit", "repository", "project", "folder")), f"site.json does not say where the originals are: {({k: v for k, v in site.items() if k not in ('from', 'files')})}")
            policy = re.search(r'http-equiv="Content-Security-Policy" content="([^"]*)"', text["index.html"]).group(1)
            must(re.findall(r"https?:[^ ;]*", policy) == ["https://raw.githubusercontent.com/Somebody/Shield/"] and "connect-src 'self' https://raw" in policy, f"its pages may ask another address than this repository's files on GitHub: {policy}")
            must(not re.search(r'(?:src|href)="(?:/|https?:)', text["index.html"]), "its first page loads something from outside its folder")
            must("no copy" in text["README.md"] and "--look" in text["README.md"], "its README does not say that it holds no copy, or how to look at it")

            project = compiler.Project(root)
            must(docs.websites(project) == ["forkproof"] and not website.out_of_date(project, out), "it is out of date right after it was made")
            put("src/Shield.sol", read(os.path.join(root, "src", "Shield.sol")) + "\n// changed\n")
            must(any("src/Shield.sol" in line for line in website.out_of_date(project, out)), "a change of the code must make it out of date")
            must(website.uncommitted(project, site["shown"]) == ["src/Shield.sol"], "a file that changed since the last commit is not named as one a visitor cannot read")
            update.git(root, "add", "src/Shield.sol")
            must(website.uncommitted(project, site["shown"]) == ["src/Shield.sol"], "a change that was added and not committed is taken for one that is in the repository")

            _older(must, root, out)
            _look(must, root, out)
        put("docs/mine.html", "<p>mine</p>\n")
        done, why = _made(root, os.path.join(root, "docs"))
        must(not done and "did not write" in why, "it must refuse a folder that holds somebody else's files")
        _several(must, tmp)
        _workflow(must, tmp)
    _pages(bad)
    if len(bad) == before:
        print("ok    the review becomes a website with no copy of a file of the project: what git ignores and what is open stay out, a change makes it out of date, "
              "and each page reads the original or says that it changed")


def _older(must, root, out):
    """A folder of standard 1 is named by the checks, and written again without its copies. A file the script did not write stays."""
    project, now = compiler.Project(root), _site(out)
    for name in ("data/file-0.js", "data/file-1.js", "data/doc-0.js"):
        _put(out, name, 'FORKPROOF.put("x",{});\n')
    _put(out, "data/file-9.js", "// somebody's own file, which looks like one of the script's\n")
    must(not [x for x in website.out_of_date(project, out) if "copies" in x], "a file with the name of a copy, which the script never wrote, is counted as one")
    _put(out, website.KEPT, json.dumps({"about": now["about"], "standard": 1, "version": "1.4.0", "from": now["from"], "files": now["files"] + ["data/file-0.js", "data/file-1.js", "data/doc-0.js"]}))
    lines = website.out_of_date(project, out)
    must(any("it holds copies of 3 files of your repository: run website.py, which writes it again without them" in x for x in lines), f"a folder with copies of the project's files is not named: {lines}")
    done, why = _made(root, out)
    must(done and done["removed"] == 3 and not any(os.path.exists(os.path.join(out, "data", n)) for n in ("file-0.js", "file-1.js", "doc-0.js")), f"the copies of the older folder are still there after a renewal: `{why}`")
    must(os.path.isfile(os.path.join(out, "data", "file-9.js")) and os.path.isfile(os.path.join(out, "CNAME")), "a renewal removed a file it did not write")
    os.remove(os.path.join(out, "data", "file-9.js"))
    must(not website.out_of_date(project, out), "a folder that was written again is still out of date")

    # a workflow of the older version publishes the folder alone: the pages would have no code
    old = website.WORKFLOW.split("#\n")[0].replace("<<name>>", "forkproof") + 'on:\n  push:\n    paths: ["forkproof/**"]\n'
    _put(root, ".github/workflows/forkproof-pages.yml", old)
    must(any("forkproof-pages.yml" in x and "--workflow" in x for x in website.out_of_date(project, out)), "a workflow that publishes the folder without the files its pages show is not named")
    _put(root, ".github/workflows/forkproof-pages.yml", old.replace("forkproof/**", "another/**"))
    must(not website.out_of_date(project, out), "the workflow of another folder is named as this folder's")
    _put(root, ".github/workflows/forkproof-pages.yml", website.workflow(project, out))
    must(not website.out_of_date(project, out), "the workflow this version writes is named as an older one")
    must(_made(root, out)[0]["url"] == "https://somebody.github.io/Shield/", "with its workflow there, the address of the site is not the one the workflow publishes to")
    os.remove(os.path.join(root, ".github", "workflows", "forkproof-pages.yml"))


def _ask(port, path, host=None):
    """(the status, the body, the headers) of one request to this computer."""
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", headers={"Host": host} if host else {})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=20) as r:
            return r.status, r.read(), r.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read(), e.headers


def _look(must, root, out):
    """`--look`: the site's own files and the originals it lists, on this computer only."""
    _put(root, ".env.md", "# KEY=1\n")
    site = _site(out)
    n, more = len(site["shown"]), ["../outside.md", ".env.md", "private/plan.md", "src/none.sol"]       # as a folder somebody else wrote could list them
    _put(os.path.dirname(root), "outside.md", "# outside\n")
    kept = read(os.path.join(out, website.KEPT))
    _put(out, website.KEPT, json.dumps(dict(site, shown=site["shown"] + more, files=site["files"] + ["../README.md"])))
    try:
        httpd, port = website.looker(compiler.Project(root), out, 4770)
    except PermissionError:
        print("skip  the site was not looked at on 127.0.0.1: this program may not open a local port")
        return
    finally:
        _put(out, website.KEPT, kept)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        must(httpd.server_address[0] == "127.0.0.1", f"--look listens on {httpd.server_address[0]}")
        code, body, head = _ask(port, "/")
        must(code == 200 and b"site.js" in body and "connect-src 'self';" in head["Content-Security-Policy"] and "http" not in head["Content-Security-Policy"], "--look does not show the first page, or it lets a page ask another address")
        for i, path in enumerate(site["shown"]):
            code, body, head = _ask(port, f"/at/{i}.txt")
            must(code == 200 and body == open(os.path.join(root, path), "rb").read() and head["Content-Type"].startswith("text/plain"), f"--look does not give {path} as it is on the disk")
        for path in [f"/at/{n + i}.txt" for i in range(len(more) + 1)] + ["/src/Shield.sol", "/../README.md", "/%2e%2e/README.md", "/.git/config", "/at/", "/nothing"]:
            code, body, _head = _ask(port, path)
            must(code == 404, f"--look answers {code} for {path}, which is no file of the site and none that it lists")
        must(_ask(port, "/", host="example.invalid")[0] == 403 and _ask(port, "/at/0.txt", host=f"example.invalid:{port}")[0] == 403, "--look answers a request that names another host")
    finally:
        httpd.shutdown()
        httpd.server_close()
        os.remove(os.path.join(root, ".env.md"))


def _several(must, tmp):
    """A repository that holds two projects, a folder with another name, a link inside the project and one that leaves it."""
    repo = os.path.join(tmp, "several")
    root, out = os.path.join(repo, "apps", "the vault"), os.path.join(repo, "apps", "the vault", "public", "review")
    shutil.copytree(SMALL, root)
    update.git(repo, "init", "--quiet")
    update.git(repo, "remote", "add", "origin", "git@github.com:somebody/several.git")
    _put(root, "AGENTS.md", "# For an agent\n\nThe one text two tools read, long enough to be found again in a file.\n")
    os.symlink("AGENTS.md", os.path.join(root, "CLAUDE.md"))
    _put(repo, "NOTICE.md", "# Of the whole repository\n")
    os.symlink(os.path.join("..", "..", "NOTICE.md"), os.path.join(root, "NOTICE.md"))
    commit = _commit(repo, "two projects")
    _put(root, "AGENTS.md", "# For an agent\n\nThe one text two tools read, changed after the commit and long enough to be found.\n")
    _put(root, "it's \"new\".md", "# A name that needs care\n\nIt holds a space, and both kinds of quotes.\n")
    done, why = _made(root, out)
    site = _site(out)
    must(done and (site.get("project"), site.get("folder"), site.get("commit")) == ("apps/the vault", "public/review", commit), f"the place of a project inside its repository is read wrong: {site.get('project')}, {site.get('folder')}: `{why}`")
    if not done:
        return
    must(site["links"] == {"CLAUDE.md": "AGENTS.md"} and "CLAUDE.md" in site["shown"], f"a link to another file of the project must name that file, because GitHub answers a link with a name: {site['links']}")
    must("NOTICE.md" not in site["shown"], "a file outside the project is listed as one the pages show")
    must(sorted(done["waiting"]) == ["AGENTS.md", "it's \"new\".md"], f"in a project that is one folder of its repository, the files in no commit are read as {done['waiting']}")
    must(done["url"] == "https://somebody.github.io/several/apps/the%20vault/public/review/", f"the address of a project inside a repository reads {done['url']}")
    must(_copies(root, out) == [], "a folder with another name holds a copy of a file of the project")


def _step(text):
    """The script of the step that puts the site together, as GitHub reads it out of the workflow."""
    lines = text.split("\n")
    at = lines.index("        run: |")
    body = []
    for line in lines[at + 1:]:
        if line.strip() and not line.startswith(" " * 10):
            break
        body.append(line[10:])
    return "\n".join(body)


def _workflow(must, tmp):
    """The workflow's own script, run on a checkout: exactly the listed files, and nothing from outside the repository."""
    if not shutil.which("bash") or not shutil.which("python3"):
        print("skip  the script of the workflow was not run: bash or python3 is missing")
        return
    repo = os.path.join(tmp, "several")
    root, out = os.path.join(repo, "apps", "the vault"), os.path.join(repo, "apps", "the vault", "public", "review")
    text = website.workflow(compiler.Project(root), out)
    must("<<" not in text.replace("<<'END'", "") and re.findall(r"\$\{\{.*?\}\}", _step(text)) == [] and "uses: actions/" in text, "the workflow has a word nobody filled in, or GitHub fills in something inside its script")
    must('paths: ["apps/the vault/public/review/**"]' in text, "the workflow does not start when the folder of the review changes")
    odd = website.workflow(argparse.Namespace(root=repo, git=lambda *a: repo if "--show-toplevel" in a else ""), os.path.join(repo, "a${{x}}'\n[b]"))
    must("${{x" not in odd.split("- uses: actions/configure-pages")[0].split("steps:")[1] and "\n[b]" not in odd and "\\\\[b\\\\]" in odd, "the name of a folder goes into the workflow as something GitHub or the shell reads")
    temp = os.path.join(tmp, "runner")
    os.makedirs(temp)

    def run(change=None):
        """(the exit code, what it said, {number: the bytes} it put beside the pages) for the checkout, with one change of site.json."""
        kept = read(os.path.join(out, website.KEPT))
        if change:
            site = json.loads(kept)
            change(site)
            _put(out, website.KEPT, json.dumps(site))
        try:
            p = subprocess.run(["bash", "-e", "-c", _step(text)], cwd=repo, env=dict(os.environ, RUNNER_TEMP=temp), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, encoding="utf-8")
        finally:
            _put(out, website.KEPT, kept)
        at = os.path.join(temp, "site", "at")
        return p.returncode, p.stdout, {n: open(os.path.join(at, n), "rb").read() for n in sorted(os.listdir(at))} if os.path.isdir(at) else {}

    site, was = _site(out), update.git(repo, "status", "--porcelain")
    whole = {f"{n}.txt": open(os.path.join(root, p), "rb").read() for n, p in enumerate(site["shown"])}
    code, said, at = run()
    must(code == 0 and at == whole and "::warning::" not in said, f"the workflow must put exactly the files the pages show beside them, and it answers {code}: {said[:300]}")
    must(os.path.isfile(os.path.join(temp, "site", "index.html")) and update.git(repo, "status", "--porcelain") == was and not os.path.exists(os.path.join(out, "at")), "the workflow leaves something in the checkout, or the pages are not in what it uploads")
    for name in ("at/0.txt", "at/99.txt"):
        _put(out, name, "somebody put this file here\n")
    must(run()[2] == whole, "a folder at/ that somebody committed is published in the place of the repository's own files")
    shutil.rmtree(os.path.join(out, "at"))
    _put(root, "src/Shield.sol", (read(os.path.join(root, "src", "Shield.sol")) or "") + "// later\n")
    code, said, at = run()
    must(code == 0 and "::warning::changed" in said and "src/Shield.sol" in said and at[f"{site['shown'].index('src/Shield.sol')}.txt"].endswith(b"// later\n"), "a file that changed since the review was made is published in silence")
    code, said, at = run(lambda s: s["shown"].append("src/Gone.sol"))
    must(code == 0 and "src/Gone.sol" in said and len(at) == len(whole), "a listed file that is not in the repository is not named, or it stops the site")
    for path in ("../../../outside.md", os.path.join(tmp, "outside.md"), "../../.git/config", "src/../../../../outside.md"):
        code, said, at = run(lambda s, path=path: s["shown"].insert(0, path))
        must(code != 0 and "refused" in said and not at, f"the workflow publishes {path}, which is outside the repository or git's own")
    _put(tmp, "outside.md", "# outside\n")
    os.symlink(os.path.join("..", "..", "..", "outside.md"), os.path.join(root, "leaves.md"))
    code, said, at = run(lambda s: s["shown"].insert(0, "leaves.md"))
    must(code != 0 and "refused" in said and not at, "the workflow follows a link that leaves the repository")
    os.remove(os.path.join(root, "leaves.md"))
    os.symlink(os.path.join(tmp, "outside.md"), os.path.join(out, "more.txt"))
    code, said, at = run()
    must(code != 0 and "refused" in said and not at, "the workflow publishes what a link in the folder of the review leads to")
    os.remove(os.path.join(out, "more.txt"))


# site.js without a page: what it asks, in which order, and what it answers. WORLD is a table {address: text}, and any other
# address is not found; `null` in its place is one that cannot be reached
PAGES = r"""
const fs = require("fs"), vm = require("vm"), { webcrypto } = require("crypto");
const code = fs.readFileSync(process.argv[2], "utf8"), cases = JSON.parse(process.argv[3]), out = {};
(async () => {
  for (const [name, c] of Object.entries(cases)) {
    const asked = [], options = [], location = new URL(c.at);
    const world = { fetch: async (url, o) => {
      const full = new URL(url, c.at).href; asked.push(full); options.push(o);
      if (c.world[full] === null || location.protocol === "file:" && !full.startsWith("https:")) throw new TypeError("Failed to fetch");
      const has = c.world[full], text = has && has.length === undefined && typeof has === "object" ? "x".repeat(has.bytes) : has, status = typeof text === "number" ? text : text === undefined ? 404 : 200;
      return { ok: status === 200, status, arrayBuffer: async () => new TextEncoder().encode(String(text)).buffer };
    } };
    const box = vm.createContext({ window: world, document: { addEventListener() {}, createElement: () => ({}), head: { append() {} } }, location: { protocol: location.protocol, pathname: location.pathname }, URL, TextDecoder, TextEncoder, Uint8Array, Promise, console, crypto: webcrypto });
    if (!c.blind) world.crypto = webcrypto;
    vm.runInContext(code, box);
    Object.assign(world.FORKPROOF, { about: c.about, files: c.files });
    const got = [];
    for (const path of c.paths) got.push(await (await world.fetch(`/api/${/\.md$/.test(path) ? "doc" : "file"}?path=${encodeURIComponent(path)}`)).json());
    out[name] = { got, asked, sent: [...new Set(options.map(o => JSON.stringify(o)))] };
  }
  process.stdout.write(JSON.stringify(out));
})();
"""


def _pages(bad):
    """The stand-in for the server, in `node`: where it looks for an original, and what it says of the one it found."""
    node = shutil.which("node")
    if not node:
        print("skip  where the pages of a published review read a file was not tried: node is not installed. The app does not need it")
        return
    a, b, c = "contract A {}\n", "contract A { uint256 x; }\n", "contract A { uint256 later; }\n"
    commit, raw = "c" * 40, "https://raw.githubusercontent.com/o/r/"
    about = {"commit": commit, "repository": "https://github.com/o/r", "project": "", "folder": "forkproof", "made": "today", "version": "2"}
    files = [["README.md", sha("# Read\n")], ["src/A.sol", sha(a)], ["docs/a b #1.md", sha("# One\n")], ["CLAUDE.md", sha("# Agents\n"), "AGENTS.md"]]
    pages, whole = "https://o.github.io/r/", "https://o.github.io/r/forkproof/"
    case = lambda at, world, paths=("src/A.sol",), blind=False, **more: {"at": at, "world": world, "paths": list(paths), "about": dict(about, **more), "files": files, "blind": blind}
    cases = {
        "beside": case(pages + "index.html", {pages + "at/1.txt": a, raw + commit + "/src/A.sol": b}),
        "beside, changed": case(pages, {pages + "at/1.txt": b}),
        "beside, changed, and the commit has it": case(pages, {pages + "at/1.txt": b, raw + commit + "/src/A.sol": a}),
        "every one changed": case(pages, {pages + "at/1.txt": b, raw + commit + "/src/A.sol": c, raw + "HEAD/src/A.sol": b}),
        "the ends of the lines": case(pages, {pages + "at/1.txt": a.replace("\n", "\r\n")}),
        "around": case(whole, {"https://o.github.io/r/src/A.sol": a, "https://o.github.io/r/docs/a%20b%20%231.md": "# One\n"}, ("src/A.sol", "docs/a b #1.md")),
        "around, and the site has a folder of its own": case(pages, {"https://o.github.io/src/A.sol": b}),
        "deeper": case("https://o.github.io/r/apps/v/public/review/", {"https://o.github.io/r/apps/v/src/A.sol": a}, project="apps/v", folder="public/review"),
        "disk": case("file:///home/somebody/r/forkproof/index.html", {raw + commit + "/src/A.sol": a}),
        "disk, a later commit": case("file:///home/somebody/r/forkproof/index.html", {raw + commit + "/apps/v/src/A.sol": b, raw + "HEAD/apps/v/src/A.sol": a}, project="apps/v"),
        "disk, no network": case("file:///home/somebody/r/forkproof/index.html", {raw + commit + "/src/A.sol": None, raw + "HEAD/src/A.sol": None}),
        "disk, no address": case("file:///home/somebody/r/forkproof/index.html", {}, repository=""),
        "private": case(pages, {}), "busy": case(pages, {raw + commit + "/src/A.sol": 429, raw + "HEAD/src/A.sol": 429}),
        "link": case(whole, {"https://o.github.io/r/CLAUDE.md": "AGENTS.md", "https://o.github.io/r/AGENTS.md": "# Agents\n"}, ("CLAUDE.md",)),
        "not listed": case(whole, {"https://o.github.io/r/.env": "KEY=1", "https://o.github.io/.env": "KEY=1"}, (".env", "../.env", "toString")),
        "blind": case(pages, {pages + "at/1.txt": b}, blind=True),
        "large": case(pages, {pages + "at/1.txt": {"bytes": (8 << 20) + 1}}),
    }
    with tempfile.TemporaryDirectory() as tmp:
        _put(tmp, "try.js", PAGES)
        p = subprocess.run([node, os.path.join(tmp, "try.js"), os.path.join(website.SITE, "site.js"), json.dumps(cases)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, encoding="utf-8")
    if p.returncode or not p.stdout:
        bad.append(f"the website: site.js could not be tried in node: {p.stderr.strip()[:400]}")
        return
    said = json.loads(p.stdout)

    def must(true, name, words):
        if not true:
            bad.append(f"the website, a page that reads a file ({name}): {words}. It answered {json.dumps(said[name])[:500]}")

    def one(name):
        return said[name]["got"][0]
    for name, text, changed, newer, start in (("beside", a, False, False, "published"), ("beside, changed", b, True, False, "published"), ("beside, changed, and the commit has it", a, False, True, "read from GitHub, at commit ccccccc"),
                                              ("every one changed", c, True, False, "read from GitHub, at commit"), ("the ends of the lines", a, False, False, "published"), ("around", a, False, False, "read from the repository around"),
                                              ("deeper", a, False, False, "read from the repository around"), ("disk", a, False, False, "read from GitHub, at commit"), ("disk, a later commit", a, False, False, "read from GitHub, as")):
        g = one(name)
        must(g.get("ok") and g["text"] == text and g["changed"] is changed and g["newer"] is newer and g["checked"] and g["from"].startswith(start) and g["sha256"] == sha(a), name, "it is another text, or the page says something else of it than what it is")
    must(said["beside"]["asked"] == [pages + "at/1.txt"], "beside", "GitHub is asked for a file that is beside the page")
    must(said["around"]["got"][1].get("text") == "# One\n" and said["around"]["asked"][2:] == ["https://o.github.io/r/docs/a%20b%20%231.md"], "around", "a name with a space and a sign is not asked for as it is written, or a place that has nothing is asked again")
    must(not any(u.startswith("https://o.github.io/src") for u in said["around, and the site has a folder of its own"]["asked"]) and not one("around, and the site has a folder of its own")["ok"], "around, and the site has a folder of its own", "a page that is no folder of its repository reads files of another site")
    must(all(u.startswith(raw) for n in ("disk", "disk, a later commit", "disk, no network") for u in said[n]["asked"]) and said["disk, no address"]["asked"] == [], "disk", "a page on the disk asks for a file that is no file of this repository on GitHub")
    for name, words in (("disk, no network", ["opened from the disk", "GitHub could not be asked", "src/A.sol", "--look"]), ("disk, no address", ["opened from the disk", "src/A.sol", "--look"]),
                        ("private", ["not published beside this page", "private", "https://github.com/o/r/blob/" + commit + "/src/A.sol"]), ("busy", ["GitHub answered 429"])):
        must(not one(name)["ok"] and all(w in one(name)["error"] for w in words), name, f"it must say where the file is and what to do, with {words}")
    must("private" not in one("busy")["error"] and "GitHub" not in one("disk, no address")["error"], "busy", "it gives a reason that nobody knows")
    must(one("link")["text"] == "# Agents\n" and not one("link")["changed"], "link", "a link is read as the name in it")
    must(all(not g["ok"] for g in said["not listed"]["got"]) and said["not listed"]["asked"] == [], "not listed", "a file the review does not list is asked for")
    must(one("blind")["ok"] and one("blind")["checked"] is False and one("blind")["changed"] is False, "blind", "a browser that cannot compare must say that nothing was compared")
    must(not one("large")["ok"], "large", "a file over the limit is shown")
    must(all(s == ['{"cache":"no-cache","credentials":"omit","referrerPolicy":"no-referrer"}'] or not s for s in (x["sent"] for x in said.values())), "beside", "a request carries more than the address of the file")


def imports(bad):
    """12. Another project's review: its link, what is refused, that no text of it can become part of a page, and where each file
    of the project is read."""
    before, real = len(bad), others._get
    links = {"https://github.com/a/b": ("a", "b", "HEAD", ""), "a/b": ("a", "b", "HEAD", ""), "github.com/a/b.git": ("a", "b", "HEAD", ""),
             "https://github.com/a/b/tree/v2/apps/vault": ("a", "b", "v2", "apps/vault"), "https://github.com/a/b/blob/main/forkproof/index.html": ("a", "b", "main", "forkproof"),
             "https://example.com/a/b": None, "https://github.com.example.com/a/b": None, "a/..": None, "a/b/tree/x/../../c": None, "": None}
    for link, want in links.items():
        try:
            got = others.place(link)
        except others.Refused:
            got = None
        if got != want:
            bad.append(f"the link `{link}` is read as {got}, and it must be {want}")
    empty = {k: t() for k, t in others.NEEDS.items()}
    good = {**empty, "ok": True, "version": "1", "index": {"project": {"name": '<img src=x onerror="alert(1)">'}}}
    put, asked = 'FORKPROOF.put("index",%s);', []
    first = {"site.json": json.dumps({"standard": 1, "files": []}), "data/index.js": put % json.dumps(good),
             "data/site.js": 'FORKPROOF.about={"made":"2026-01-01"};\nFORKPROOF.map={"file:src/A.sol":"file-0"};\n',
             "data/file-0.js": 'FORKPROOF.put("file-0",{"text":"contract A {}"});'}
    commit, a, b, c = "c" * 40, "contract A {}\n", "contract A { uint256 x; }\n", "contract A { uint256 later; }\n"
    site = {"standard": 2, "version": "9.9.9", "made": "2026-03-01", "commit": commit, "project": "", "folder": "forkproof", "files": [], "links": {"CLAUDE.md": "AGENTS.md"},
            "from": {"src/A.sol": sha(a), 'docs/"a<b".md': sha("# One\n"), "CLAUDE.md": sha("# Agents\n"), "../secret": sha("x"), "/etc/x": sha("x"), "a\\b": sha("x"), "a//b": sha("x"), "src/B.sol": "no hash"}}
    second = {"site.json": json.dumps(site), "data/index.js": put % json.dumps(good)}

    def bring(there, link="https://github.com/a/b", at="a/b/HEAD/forkproof/", repo=None):
        """(the app that read it, its id) or (None, why it was refused). `repo` are the files of the repository outside the folder."""
        world = {**{at + k: v for k, v in there.items()}, **(repo or {})}
        del asked[:]

        def get(path, most):
            asked.append(path)
            if isinstance(world.get(path), Exception):
                raise world[path]
            return None if world.get(path) is None else world[path].encode("utf-8")
        others._get = get
        app = others.Others()
        try:
            return app, app.bring(link)["id"]
        except others.Refused as e:
            return None, str(e)

    def must(true, words):
        if not true:
            bad.append("an imported review: " + words)

    try:
        for shape, there, repo in (("1", first, None), ("2", second, {"a/b/HEAD/src/A.sol": "contract A {}\n"})):
            app, oid = bring(there, repo=repo)
            if not app:
                bad.append(f"a published review of standard {shape} was not read: {oid}")
                continue
            page = app.index(oid).decode("utf-8")
            if "<" in page or 'x onerror=\\"' in page:
                bad.append("a text of an imported review keeps the characters that make a page's markup")
            if app.part(oid, "file", "src/A.sol").get("text", "").strip() != "contract A {}" or app.part(oid, "file", "../secret").get("ok"):
                bad.append(f"a source file of an imported review of standard {shape} is read wrong, or one it does not name is read")
        for shape, files, more in (("1", first, [("with a file missing", {"data/site.js": None})]),
                                   ("2", second, [(f"whose site.json says {k} is {v!r}", {"site.json": json.dumps(dict(site, **{k: v}))}) for k, v in
                                                  (("project", "../.."), ("project", None), ("project", "/etc"), ("folder", ""), ("folder", "../forkproof"), ("commit", "HEAD"), ("commit", "../../c/d"), ("commit", 7), ("from", ["src/A.sol"]), ("links", ["x"]))])):
            for what, change in [("with no folder forkproof/", {"site.json": None}), ("of a newer standard", {"site.json": json.dumps({"standard": others.STANDARD + 1, "files": []})}),
                                 ("with a script in place of the data", {"data/index.js": "alert(1);" + files["data/index.js"]}),
                                 ("with a script after the data", {"data/index.js": files["data/index.js"] + "alert(1);"}),
                                 ("with half of its data", {"data/index.js": put % json.dumps({"ok": True})}), ("with no data", {"data/index.js": None})] + more:
                app, why = bring({**files, **change})
                if app:
                    bad.append(f"a review of standard {shape} {what} was accepted")

        # standard 1 is read as it was written: each file from data/, none from its place in the repository
        app, oid = bring(first, repo={"a/b/HEAD/src/A.sol": b})
        got = app.part(oid, "file", "src/A.sol")
        must(got["text"] == "contract A {}" and "changed" not in got and asked == ["a/b/HEAD/forkproof/" + n for n in ("site.json", "data/index.js", "data/site.js", "data/file-0.js")], f"a folder of standard 1 is read in another way than before: {asked}")

        # standard 2: the branch of the link first, then the review's own commit
        def read_one(repo, path="src/A.sol", kind="file", link="https://github.com/a/b", at="a/b/HEAD/forkproof/", **more):
            app, oid = bring({**second, "site.json": json.dumps(dict(site, **more))}, link, at, repo)
            if not app:
                return {"ok": False, "error": oid}
            del asked[:]
            try:
                return app.part(oid, kind, path)
            except others.Refused as e:
                return {"ok": False, "error": f"refused: {e}"}
        now, then = "a/b/HEAD/src/A.sol", f"a/b/{commit}/src/A.sol"
        for name, repo, text, changed, newer, words in (("the same", {now: a, then: a}, a, False, False, "as its repository is now"), ("changed since", {now: b, then: a}, a, False, True, "at commit ccccccc"),
                                                        ("changed, and its commit is not there", {now: b}, b, True, False, "as its repository is now"), ("made from files in no commit", {now: b, then: c}, c, True, False, "at commit ccccccc"),
                                                        ("removed since", {then: a}, a, False, False, "does not have it now"), ("removed since, and its commit has another", {then: b}, b, True, False, "does not have it now"),
                                                        ("with other ends of its lines", {now: a.replace("\n", "\r\n")}, a, False, False, "as its repository is now"),
                                                        ("changed, and GitHub stops answering", {now: b, then: others.Refused("GitHub answered 429")}, b, True, False, "as its repository is now")):
            got = read_one(repo)
            must(got.get("ok") and (got["text"], got["changed"], got["newer"], got["checked"], got["sha256"]) == (text, changed, newer, True, sha(a)) and words in got["from"], f"a file that is {name} is read as {got}")
        read_one({now: a, then: a})
        must(asked == [now], f"the review's commit is asked for a file that did not change: {asked}")
        got = read_one({})
        must(not got["ok"] and "src/A.sol is not in the repository" in got["error"], f"a file that is nowhere: {got}")
        got = read_one({now: others.Refused("GitHub answered 429")})
        must(not got["ok"] and "429" in got["error"], f"a place that gives no answer is taken for one that has no such file: {got}")
        must(read_one({"a/b/HEAD/docs/\"a<b\".md": "# One\n"}, "docs/\u201da\u2039b\u201d.md", "doc").get("text") == "# One\n", "a file whose name holds a sign the index replaces is not found")
        must(read_one({"a/b/HEAD/CLAUDE.md": "AGENTS.md", "a/b/HEAD/AGENTS.md": "# Agents\n"}, "CLAUDE.md", "doc").get("text") == "# Agents\n", "a link is read as the name in it, and not as the file it names")
        for path in ("../secret", "/etc/x", "a\\b", "a//b", "src/B.sol", "src/C.sol", "site.json", ".env", ""):
            got = read_one({f"a/b/HEAD/{path}": "x", "a/b/secret": "x", "a/secret": "x"}, path)
            must(not got["ok"] and asked == [], f"`{path}` is no file the review may name, and it is asked for: {asked}")

        # a project in a folder of its repository, moved since, on a branch, and a folder of the review with another name
        at = "a/b/v2/packages/vault/public/review/"
        got = read_one({"a/b/v2/packages/vault/src/A.sol": b, f"a/b/{commit}/apps/vault/src/A.sol": a}, link="https://github.com/a/b/tree/v2/packages/vault/public/review", at=at, project="apps/vault", folder="public/review")
        must(got.get("ok") and got["text"] == a and got["newer"] and asked == ["a/b/v2/packages/vault/src/A.sol", f"a/b/{commit}/apps/vault/src/A.sol"], f"the files of a project inside a repository are asked for at {asked}: {got}")
        got = read_one({f"a/b/{commit}/src/A.sol": a}, link="https://github.com/a/b/tree/v2", at="a/b/v2/forkproof/")
        must(got.get("ok") and "because v2 does not have it now" in got["from"], f"a file that the branch of the link does not have is read as {got}")
        app, oid = bring({**second, "site.json": json.dumps(dict(site, project="apps/vault", folder="public/review"))}, "https://github.com/a/b/tree/v2/packages/vault/public/review", at)
        of = app.list()[0] if app else {}
        must((of.get("made"), of.get("commit"), of.get("standard"), of.get("who")) == ("1 March 2026", commit, 2, "a/b/packages/vault/public/review") and not any("data/site.js" in p for p in asked), f"what the app says of an imported review is {of}")
        for link, tree in (("https://github.com/a/b/tree/" + commit, commit),):
            read_one({}, link=link, at=f"a/b/{tree}/forkproof/")
            must(asked == [f"a/b/{tree}/src/A.sol"], f"a link to the review's own commit asks for the same file twice: {asked}")
    finally:
        others._get = real
    must(others.same(b"a\nb\n", hashlib.sha256(b"a\r\nb\r\n").hexdigest()) and not others.same(b"a\nb", hashlib.sha256(b"a\nb\n").hexdigest()), "two texts that differ in more than the ends of their lines are taken for the same")
    if len(bad) == before:
        print("ok    another project's review is read from its link and never run; a wrong link, shape or standard is refused; each file of that project is read where its repository "
              "keeps it, and one that changed says so")


def run(bad):
    _counterexample(lambda ok, what: ok or bad.append(f"published: {what}"))
    websites(bad)
    imports(bad)
