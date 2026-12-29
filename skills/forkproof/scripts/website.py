#!/usr/bin/env python3
"""The review as a website inside the project: a folder `forkproof/` that anybody can open on GitHub Pages.

  python3 website.py [project]                  write, or renew, <project>/forkproof/
  python3 website.py [project] --look           look at it on this computer before anything is public (see below)
  python3 website.py [project] --check          is the folder in step with the code? exit 1 when it is not
  python3 website.py [project] --out FOLDER     write it into another folder of the project
  python3 website.py [project] --workflow       also write .github/workflows/forkproof-pages.yml, which publishes the
                                                review by itself at every push that changes the folder
  python3 website.py [project] --publish-open   write it although something is open (see below)

The folder is also a standard: anybody who has the app can import the project from its GitHub link, to look at it or to
compare it with their own (references/working/website.md says what is in the folder).

It is the same review app a builder sees at 127.0.0.1, as plain files: the guided tour, the code, the map, the audit
checks with their answers, the reasons, the CROPS level with what the app needs off-chain, the coming forks with the
expiry date, the gas of every function, the tests and the audit documents. The builder's own marks and notes
(.forkproof/marks.json) are never in it: its pages "My review" and "Changes" say so.

The folder holds no copy of the project's code, tests or documents. It names each one and the SHA-256 it had when the
review was made, and the pages read the original: what the workflow put beside the pages when it published them, the
repository's own folder when GitHub Pages shows the whole repository, or the public repository on GitHub. A file that
changed since is shown with a sentence that says so. The pages load nothing else from outside.

`--look` serves the pages on 127.0.0.1 only, with the originals they read, and sends nothing anywhere. A double click on
`forkproof/index.html` opens every page too; a page opened from the disk cannot read the files beside it, so its code page
reads them from GitHub or says what to do.

This script writes files and nothing else: it makes no commit, pushes nothing and switches nothing on. The folder holds
what the review says about the code, its names and its comments among it, so it becomes public together with the code, not
before. GitHub can show the Pages of a private repository to everybody.

It refuses, and names why:
  - when the contracts do not compile;
  - when a file its pages read is one git ignores: what a project keeps out of its repository stays out of its website;
  - when something is open that helps an attacker more than a reader: a finding in audit/FINDINGS.md, a rule that is
    broken with no answer, an answer marked as an issue, a counterexample a run of a proof found. Close it first. `--publish-open` goes on all the same, and the
    site then names what was open on its first page.

What the project decided to keep (an accepted finding, a broken rule with a written reason) stops nothing, and the first
page names it: a reader who trusts the code with money is told what was found and left in it.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shlex
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, unquote, urlparse

from _common import SKILL, open_project, read, write
import answered
import crops
import docs
import indexer
import others
import proofs
import roadmap
import scripted
import serve

HOME = "https://github.com/glue-finance/eth-pqai-forkproof-skill"
WEB = os.path.join(SKILL, "app", "web")
SITE = os.path.join(SKILL, "app", "site")
FOLDER = "forkproof"
KEPT = "site.json"                      # what this script wrote, and the hash of everything the site was made from
POLICY = ("default-src 'none'; script-src 'self' file:; style-src 'self' file: 'unsafe-inline'; img-src 'self' file: data:; "
          "connect-src 'self'{raw}; base-uri 'none'; form-action 'none'")
COPY = re.compile(r"^data/(?:file|doc)-\d+\.js$")       # a source file or a document, as standard 1 copied each one into the folder
PORT = 4700                             # the first port `--look` tries: the app itself starts at 4680
# What GitHub runs. The words in << >> are filled in by `workflow`; the python in it is tried by selftest.py as it is written.
WORKFLOW = """# Publishes the review of this project, the folder <<name>>/, on GitHub Pages.
# Switch it on once: the repository's Settings, Pages, Source: "GitHub Actions".
#
# The folder holds no copy of the code. The step "Put the site together" copies the files its pages show, which are the ones
# site.json lists under `shown`, from this checkout into what is uploaded. It commits nothing.
# It runs when the review changes, and not at every change of the code: the code on the site is then the code the review was
# made from. In the project, `website.py --check` says when the review is older than the code.
name: Forkproof review
on:
  push:
    branches: [<<branch>>]
    paths: [<<paths>>]
  workflow_dispatch:
permissions:
  contents: read
  pages: write
  id-token: write
concurrency:
  group: pages
  cancel-in-progress: false
jobs:
  publish:
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.pages.outputs.page_url }}
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      - name: Put the site together
        run: |
          python3 - <<'END'
          import hashlib, json, os, shutil, sys
          folder, project = <<folder>>, <<project>>
          top, out = os.path.realpath("."), os.path.join(os.environ["RUNNER_TEMP"], "site")

          def inside(path):
              real = os.path.realpath(path)
              first = os.path.relpath(real, top).split(os.sep)[0]
              if os.path.isabs(path) or first in ("..", ".git"):
                  sys.exit(f"refused: {path!r} leads out of the repository")
              return real

          inside(folder)
          for base, dirs, names in os.walk(folder):
              for name in dirs + names:
                  if os.path.islink(os.path.join(base, name)):
                      sys.exit(f"refused: {os.path.join(base, name)!r} is a link, and the review has none")
          with open(os.path.join(folder, "site.json"), encoding="utf-8") as fh:
              site = json.load(fh)
          shutil.rmtree(out, ignore_errors=True)
          shutil.copytree(folder, out)
          at = os.path.join(out, "at")
          shutil.rmtree(at, ignore_errors=True)
          os.makedirs(at)
          gone, changed = [], []
          for n, path in enumerate(site["shown"]):
              real = inside(os.path.join(project, path))
              if not os.path.isfile(real):
                  gone.append(path)
                  continue
              with open(real, "rb") as fh:
                  data = fh.read()
              if hashlib.sha256(data).hexdigest() != site["from"].get(path):
                  changed.append(path)
              with open(os.path.join(at, f"{n}.txt"), "wb") as fh:
                  fh.write(data)
          print(f"{len(site['shown']) - len(gone)} files of the repository put beside the pages")
          if gone:
              print(f"::warning::not in the repository, so the site says where each one was: {gone[:20]}")
          if changed:
              print(f"::warning::changed since the review was made, and the site says so. Run website.py again: {changed[:20]}")
          END
      - uses: actions/configure-pages@v6
      - uses: actions/upload-pages-artifact@v5
        with:
          path: ${{ runner.temp }}/site
      - id: pages
        uses: actions/deploy-pages@v5
"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def documents(project):
    """The Markdown documents the site shows: the ones the app lists, which git does not ignore."""
    return docs._markdown(project)


def inputs(project, files, documents_):
    """{path: SHA-256} of everything the site is made from. The website is out of date when one of them changed."""
    paths = list(files) + list(documents_) + crops.licence_names(project.root) + proofs.paths(project)
    for folder, wanted in ((".forkproof", r"^(?!marks\.json$).*\.json$|^tour\.md$"), (os.path.relpath(os.path.dirname(roadmap.ties_path(project)), project.root), r"\.json$"), (project.doc("gasFolder"), r"\.(json|txt)$"), ("", r"^(foundry\.toml|remappings\.txt|hardhat\.config\.[jt]s)$")):
        base = os.path.join(project.root, folder)
        for name in sorted(os.listdir(base)) if os.path.isdir(base) else []:
            if re.search(wanted, name, re.I) and os.path.isfile(os.path.join(base, name)):
                paths.append(os.path.join(folder, name))
    out = {}
    for path in dict.fromkeys(paths):
        try:
            with open(os.path.join(project.root, path), "rb") as fh:
                out[path.replace(os.sep, "/")] = sha(fh.read())
        except OSError:
            pass
    return out


def ignored(project, paths):
    """The ones among `paths` that git ignores and does not track. None when the project is in no git repository."""
    if project.git("rev-parse", "--is-inside-work-tree") != "true":
        return None
    out = []
    paths = list(paths)
    for i in range(0, len(paths), 200):
        out += [p for p in project.git("-c", "core.quotepath=false", "check-ignore", "--", *paths[i:i + 200]).split("\n") if p.strip()]
    return out


def originals(project, paths):
    """[(path, its place)] of the files the pages show whole. The place is where the file really is, by its path inside the project: the
    path itself, or the file a link names, because GitHub answers a link with the name in it and not with that file. A file that
    is outside the project is left out: no page of this app shows one."""
    top, out = os.path.realpath(project.root), []
    for path in paths:
        full = os.path.realpath(os.path.join(project.root, path))
        if full.startswith(top + os.sep) and os.path.isfile(full):
            out.append((path, os.path.relpath(full, top).replace(os.sep, "/")))
    return out


def uncommitted(project, paths):
    """The ones among `paths` that differ from the last commit, or are in none: nobody can read these in the repository yet. Empty
    without git, where nothing is known."""
    if project.git("rev-parse", "--is-inside-work-tree") != "true":
        return []
    paths = list(dict.fromkeys(paths))
    if not project.git("rev-parse", "--verify", "--quiet", "HEAD"):
        return paths
    out = set()
    for i in range(0, len(paths), 200):
        for ask in (("ls-files", "--others", "-z"), ("diff", "--name-only", "--relative", "-z", "HEAD")):
            out.update(project.git("--literal-pathspecs", *ask, "--", *paths[i:i + 200]).split("\0"))
    return [p for p in paths if p in out]


def still_open(data):
    """What is open and helps an attacker: (what to say on the site, what to say here)."""
    out = [f"finding {f.get('id', '')} ({f.get('title', '') or 'no title'})" for f in data["docs"]["findings"]["open"]]
    for h in data["checks"]["hits"] + data["checks"].get("asks", []):
        a = h.get("answer")
        at = f"{h['rule']} at {h['short'] or h['file']}"
        if a and not a.get("stale") and a.get("state") == "issue":
            out.append(f"{at}, marked as an issue")
        elif h["sev"] == "fail" and not (a and not a.get("stale") and a.get("state") == "ok"):
            out.append(f"{at}, a rule that is broken and has no answer")
    for layer in (data.get("proofs") or {}).get("layers", []):
        out += [f"{layer['name']}: a run found a counterexample to `{s['name']}` ({s['file']})" for s in layer["statements"] if s["state"] == "refuted" and s["result"]["fresh"]]
    return out


def left_in(data):
    """What was found and stays in the code because the project decided so: the accepted findings, and the broken rules with a reason."""
    F = data["docs"]["findings"]
    return [f"finding {f.get('id', '')} ({f.get('title', '') or 'no title'}" + (f"; {f['sev']}" if f.get("sev") else "") + "), accepted" for f in F.get("accepted") or []] \
        + [f"{h['rule']} at {h['short'] or h['contract'] or h['file']}, a broken rule with a written reason" for h in data["checks"]["hits"] if answered.excused(h)]


def scrub(text, project):
    """The project's place on this computer, taken out of what is published."""
    home = os.path.expanduser("~")
    for path, to in ((os.path.realpath(project.root), "."), (project.root, "."), (os.path.realpath(home), "~"), (home, "~")):
        if len(path) > 3:
            text = text.replace(json.dumps(path)[1:-1], to)
    return text


def script(name, value, project=None):
    text = json.dumps(value, separators=(",", ":"), ensure_ascii=True, sort_keys=False)
    return f"FORKPROOF.put({json.dumps(name)},{scrub(text, project) if project else text});\n"


def page(title, raw=""):
    """The app's own index.html, with its files beside it and the stand-in for the server before them. `raw` is the one address
    outside the site its pages may ask: this repository's own files on GitHub, or nothing."""
    html = read(os.path.join(WEB, "index.html"))
    used = re.findall(r'(?:href|src)="/([\w.-]+)"', html)
    missing = [n for n in used if not os.path.isfile(os.path.join(WEB, n))]
    if missing or "app.js" not in used:
        sys.exit(f"the app's index.html names a file that is not there: {', '.join(missing) or 'app.js'}")
    html = re.sub(r'(href|src)="/([\w.-]+)"', r'\1="\2"', html).replace('href="/"', 'href="#/"')
    left = re.findall(r'(?:href|src)="/[^"]*"', html)
    if left:
        sys.exit(f"the app's index.html loads from an address the website does not have: {left[0]}")
    first = re.search(r"<script\b", html).start()
    html = html[:first] + '<script src="site.js"></script>\n<script src="data/site.js"></script>\n' + html[first:]
    html = html.replace("</head>", '<link rel="stylesheet" href="site.css">\n</head>', 1)
    html = html.replace('<meta charset="utf-8">', f'<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" content="{POLICY.format(raw=" " + raw if raw else "")}">', 1)
    html = re.sub(r"<title>.*?</title>", lambda _m: f"<title>{title}</title>", html, count=1)
    if "Content-Security-Policy" not in html or "site.css" not in html:
        sys.exit("the app's index.html has another shape than this script expects")
    return html, used


def top_of(project):
    """The folder of the repository, or the project's own without git."""
    return os.path.realpath(project.git("rev-parse", "--show-toplevel") or project.root)


def within(project, full):
    """The path of a folder inside the repository, "" for the repository's own folder."""
    rel = os.path.relpath(os.path.realpath(full), top_of(project)).replace(os.sep, "/")
    return "" if rel == "." else rel


def github(project):
    """(owner, repository) on GitHub: what .forkproof/config.json names under `repository`, or the git remote. ("", "") for neither."""
    own = project.config.get("repository")
    for url in (own if isinstance(own, str) else "", project.git("remote", "get-url", "origin") or ""):
        m = re.search(r"(?:^|[/@.])github\.com[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", url.strip())
        if m and m.group(2) not in (".", ".."):
            return m.groups()
    return "", ""


def address(project, out, workflow):
    """Where GitHub Pages will show the folder, when the project is on GitHub. A workflow publishes the folder alone, and a branch
    the whole repository."""
    owner, repo = github(project)
    if not owner:
        return ""
    host = f"https://{owner.lower()}.github.io/" + ("" if repo.lower() == f"{owner.lower()}.github.io" else f"{repo}/")
    return host + ("" if workflow else quote(within(project, out)) + "/")


READ_ME = """# The review of {name}

This folder is a website: the review of this project's own code, made with [Forkproof {version}]({home}) on {made}{commit}.

- **See it:** {see}
- **On your computer:** in the project's folder, run `python3 <skill>/scripts/website.py --look`, where `<skill>` is the
  folder of the Forkproof skill, and open the address it prints. `{folder}/index.html` also opens by a double click; its
  pages of the code then read each file from GitHub.

It shows a guided tour of the code, the contracts, who may call what, the audit checks with their answers, the reasons
behind the design, what the app needs besides the chain, its CROPS level from 0 to 4, what Ethereum's coming forks
change for it, the gas of every function, the tests, and the audit documents.

**It holds no copy of the project's files.** `site.json` names each file the review was made from and its SHA-256, and the
pages read the file where the repository keeps it.

**It is the project's own review, not an independent audit.** A scan finds patterns and does not prove that no bug is
there. To check it yourself, run Forkproof on this repository and compare.

Every file here is generated: change the project, then run `website.py` of the forkproof skill again. The files of the
app are Forkproof's, under the MIT licence in [LICENSE](LICENSE); what the pages say about the code is the project's.
"""
LICENCE = "The pages in this folder are the review app of Forkproof, under the licence below. The project has a licence of its own.\n\n"


def build(project, out, a):
    data = serve.build_all(project)
    if not data["ok"]:
        sys.exit("the contracts do not compile, so there is nothing to show:\n  " + "\n  ".join(str(e).split("\n")[0] for e in data["errors"][:6]))
    files, documents_ = sorted(data["index"]["files"]), documents(project)
    told = (data["index"].get("scripted") or {}).get("from", [])       # the files of the tests in other languages
    made_from = inputs(project, files + told, documents_)
    shown = [(p, at) for p, at in originals(project, dict.fromkeys(files + told + documents_)) if p in made_from]
    kept_out = ignored(project, dict.fromkeys(list(made_from) + [at for _p, at in shown]))
    if kept_out:
        sys.exit("git ignores these files, and the website would show what is in them:\n  " + "\n  ".join(kept_out[:20])
                 + "\nMove them out of the source and test folders, or take them out of .gitignore if they may be public.")
    opened = still_open(data)
    if opened and not a.publish_open:
        sys.exit("not written: this is still open, and a public page would show it to whoever wants to use it.\n  " + "\n  ".join(opened[:20])
                 + "\nClose it first. To publish all the same, add --publish-open: the first page then names what is open.")

    ours = json.loads(read(os.path.join(out, KEPT)) or "{}")
    if os.path.isdir(out) and os.listdir(out) and not ours.get("files"):
        sys.exit(f"{out} holds files this script did not write. Choose another folder with --out.")
    today = datetime.date.today()
    ix = data["index"]
    pr = ix["project"]
    pr["root"] = pr["name"]
    ix["builtAt"] = today.isoformat()
    waiting = uncommitted(project, [at for _p, at in shown])
    owner, repo = github(project)
    where = {"commit": project.git("rev-parse", "--verify", "--quiet", "HEAD") or "", "repository": f"https://github.com/{owner}/{repo}" if owner else "",
             "project": within(project, project.root), "folder": os.path.relpath(out, project.root).replace(os.sep, "/")}
    about = {"version": data["version"], "made": f"{today.day} {today.strftime('%B %Y')}", **where, "changed": bool(pr.get("dirty") or waiting),
             "home": HOME, "open": opened, "kept": left_in(data)}

    texts, table = {}, {}
    data.update(stamp="", token="", projectId="")
    texts["data/index.js"] = script("index", data, project)
    for n, path in enumerate(f["path"] for g in data["docs"]["refs"] for f in g["files"]):          # the skill's own library, which is in no project
        text = docs.ref_text(path) or ""
        texts[f"data/ref-{n}.js"] = script(f"ref-{n}", {"ok": True, "path": path, "text": text, "sha256": sha(text.encode("utf-8"))})
        table[f"ref:{path}"] = f"ref-{n}"
    line = lambda value: json.dumps(value, separators=(",", ":"))
    texts["data/site.js"] = f"FORKPROOF.about={line(about)};\nFORKPROOF.map={line(table)};\n" \
                            f"FORKPROOF.files={line([[p, made_from[p]] + ([at] if at != p else []) for p, at in shown])};\n"
    title = re.sub(r"[<>&]", "", f"Review of {pr['name']}")
    texts["index.html"], used = page(title, f"https://{others.HOST}/{owner}/{repo}/" if owner else "")
    for n in used:
        texts[n] = read(os.path.join(WEB, n))
    for n in ("site.js", "site.css"):
        texts[n] = read(os.path.join(SITE, n))
    texts["LICENSE"] = LICENCE + read(os.path.join(SKILL, "LICENSE"))
    texts[".gitattributes"] = "# generated: left out of the language figures and of the text of a diff\n* linguist-generated=true\ndata/** -diff\n"
    folder, url = where["folder"], address(project, out, a.workflow or ours_there(project))
    texts["README.md"] = READ_ME.format(name=pr["name"], version=data["version"], home=HOME, made=about["made"], commit=f", from commit `{pr['commit']}`" if pr.get("commit") else "",
                                        see=f"{url} (once GitHub Pages is on for this repository)" if url else "switch on GitHub Pages for this repository, and open this folder's address there",
                                        folder=folder)
    size = sum(len(t.encode("utf-8")) for t in texts.values())
    texts[KEPT] = json.dumps({"about": "Written by website.py of the forkproof skill. `from` is what the review was made from, each file with its SHA-256; `shown` are the ones "
                                       "its pages show, read where the repository keeps them; `files` is what the script wrote.",
                              "standard": others.STANDARD, "version": data["version"], "made": today.isoformat(), **where, "from": made_from, "shown": [p for p, _at in shown],
                              "links": {p: at for p, at in shown if at != p}, "files": sorted(texts)}, indent=1) + "\n"
    local = [n for n in ("data/index.js", "data/site.js", "README.md", KEPT) for path in {project.root, os.path.realpath(project.root), os.path.expanduser("~")} if len(path) > 3 and path in texts[n]]
    if local:
        sys.exit(f"not written: {local[0]} would carry the address of a folder of this computer")

    for old in ours.get("files", []):                           # only what an earlier run wrote, and only inside the folder
        full = os.path.realpath(os.path.join(out, old))
        if old not in texts and full.startswith(os.path.realpath(out) + os.sep) and os.path.isfile(full):
            os.remove(full)
    for name, text in texts.items():
        write(os.path.join(out, name), text)
    return {"folder": folder, "files": len(texts), "bytes": size, "url": url, "open": opened, "git": kept_out is not None, "waiting": waiting, "removed": sum(1 for f in ours.get("files", []) if COPY.match(str(f)))}


def workflow_at(project):
    return os.path.join(top_of(project), ".github", "workflows", "forkproof-pages.yml")


def ours_there(project):
    """Is the workflow that publishes the folder there, and did this script write it?"""
    return (read(workflow_at(project)) or "").startswith(WORKFLOW[:40])


def workflow(project, out):
    """The text of the workflow. A name goes into its script as a Python text of plain letters, so none can become a command."""
    folder, branch = within(project, out), (project.git("symbolic-ref", "--short", "refs/remotes/origin/HEAD") or "").split("/", 1)[-1] or project.git("branch", "--show-current") or "main"
    python = lambda text: ascii(text).replace("{", "\\x7b")                                  # `{` too: GitHub fills in ${{ }} before the script runs
    text = WORKFLOW
    for word, value in (("name", re.sub(r"[^\w ./-]", "?", folder)), ("branch", json.dumps(branch)), ("paths", json.dumps(re.sub(r"([\\*?+\[\]!])", r"\\\1", folder) + "/**")),
                        ("folder", python(folder)), ("project", python(within(project, project.root) or "."))):
        text = text.replace(f"<<{word}>>", value)
    return text


def out_of_date(project, out, index=None):
    """One line for each reason the website in the folder `out` is not in step with the project. Empty when it is."""
    kept = json.loads(read(os.path.join(out, KEPT)) or "{}")
    if not kept.get("from"):
        return []
    copies = [f for f in kept.get("files", []) if COPY.match(str(f)) and os.path.isfile(os.path.join(out, f))]
    name = os.path.relpath(out, project.root).replace(os.sep, "/") + "/"
    files = sorted((index or {}).get("files") or []) + ((index or {}).get("scripted") or {}).get("from", []) or [p for p in kept["from"] if p.endswith((".sol", *scripted.LANGUAGES))]
    now, then = inputs(project, files, documents(project)), kept["from"]
    changed = sorted(p for p in set(now) | set(then) if now.get(p) != then.get(p))
    lines = [f"OUT OF DATE  {name}: made before {', '.join(changed[:3])}{f' and {len(changed) - 3} more' if len(changed) > 3 else ''} changed. Run website.py"] if changed else []
    if copies:
        lines.append(f"COPIES       {name}: it holds copies of {len(copies)} file{'s' if len(copies) != 1 else ''} of your repository: run website.py, which writes it again without them")
    else:
        old = read(workflow_at(project)) or ""
        if ours_there(project) and json.dumps(within(project, out) + "/**") in old and "Put the site together" not in old:
            lines.append(f"OUT OF DATE  .github/workflows/forkproof-pages.yml: it publishes {name} without the files its pages show. Run website.py --workflow")
    if kept.get("version") != serve.VERSION:
        lines.append(f"OUT OF DATE  {name}: made with forkproof {kept.get('version')}, and this is {serve.VERSION}. Run website.py")
    gone = [f for f in kept.get("files", []) if not os.path.isfile(os.path.join(out, f))]
    if gone:
        lines.append(f"MISSING      {name}{gone[0]}: a file of the website is gone. Run website.py")
    return lines


def looker(project, out, port=PORT, tries=20):
    """A server for one look at the folder `out`, on 127.0.0.1 only: (the server, its port). It answers with the files site.json says
    this script wrote, and under `at/`, as the published site has them, with the originals that site.json lists, as they are on the
    disk now. Any other path is not found, a request that names another host is refused, and the page may ask no other address."""
    site = json.loads(read(os.path.join(out, KEPT)) or "{}")
    top, base = os.path.realpath(project.root), os.path.realpath(out)
    links = site.get("links") if isinstance(site.get("links"), dict) else {}
    shown = [str(p) for p in site.get("shown") or []]
    places = [os.path.realpath(os.path.join(top, str(links.get(p, p)))) for p in shown]
    closed = {os.path.realpath(os.path.join(top, p)) for p in ignored(project, [os.path.relpath(f, top) for f in places if f.startswith(top + os.sep)]) or []}
    serves = {"/" + str(n): os.path.realpath(os.path.join(base, str(n))) for n in site.get("files") or [] if os.path.realpath(os.path.join(base, str(n))).startswith(base + os.sep)}
    serves["/"] = serves.get("/index.html", "")
    serves.update({f"/at/{n}.txt": f for n, f in enumerate(places) if f.startswith(top + os.sep) and f not in closed and not os.path.basename(f).startswith(".env")})
    policy = POLICY.format(raw="").replace(" file:", "") + "; frame-ancestors 'none'"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def _send(self, code, body, ctype="text/plain; charset=utf-8"):
            self.send_response(code)
            for name, value in (("Content-Type", ctype), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                                ("Referrer-Policy", "no-referrer"), ("Content-Security-Policy", policy)):
                self.send_header(name, value)
            try:
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True

        def do_GET(self):
            if self.headers.get("Host", "") not in {f"{h}:{self.server.server_address[1]}" for h in ("127.0.0.1", "localhost")}:
                return self._send(403, b"this server answers its own address only")
            path = unquote(urlparse(self.path).path)
            try:
                with open(serves[path], "rb") as fh:
                    body = fh.read()
            except (KeyError, OSError, ValueError):
                return self._send(404, b"not here")
            return self._send(200, body, serve.TYPES.get(os.path.splitext(serves[path])[1], "text/plain; charset=utf-8") if not path.startswith("/at/") else "text/plain; charset=utf-8")

    last = None
    for p in range(port, port + tries):
        try:
            httpd = ThreadingHTTPServer(("127.0.0.1", p), Handler)
            httpd.daemon_threads = True
            return httpd, p
        except OSError as e:
            last = e
    raise last


def look(project, out, port):
    """Serve the folder until the person stops it."""
    if not os.path.isfile(os.path.join(out, KEPT)):
        sys.exit(f"there is no website in {out} yet: run website.py")
    try:
        httpd, port = looker(project, out, port)
    except PermissionError:
        sys.exit(f"The site cannot be shown here: this program is not allowed to open a local port (127.0.0.1:{port}). The sandbox that an AI runs its commands in often "
                 f"refuses that. Run it in your own terminal:\n  {command(project, out)}")
    except OSError as e:
        sys.exit(f"The site cannot be shown: no free port between {port} and {port + 19} ({e}). Give another with --port.")
    for text in out_of_date(project, out):
        print(text)
    print(f"The published review of {project.name}, as a visitor will see it: http://127.0.0.1:{port}/\nOnly this computer can open it, and nothing is sent anywhere. Stop it with Ctrl+C.", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


def command(project, out):
    """The command that shows the folder on this computer."""
    folder = os.path.relpath(out, project.root)
    return f"python3 {shlex.quote(os.path.abspath(__file__))} {shlex.quote(project.root)}{'' if folder == FOLDER else ' --out ' + shlex.quote(folder)} --look"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--out", default=FOLDER)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--look", action="store_true")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--workflow", action="store_true")
    ap.add_argument("--publish-open", action="store_true")
    a = ap.parse_args()
    project = open_project(a.project)
    out = os.path.normpath(os.path.join(project.root, a.out))
    if not (os.path.realpath(out) + os.sep).startswith(os.path.realpath(project.root) + os.sep) or os.path.realpath(out) == os.path.realpath(project.root):
        sys.exit("the website goes into a folder of its own inside the project")
    if a.look:
        return look(project, out, a.port)
    if a.check:
        if not os.path.isfile(os.path.join(out, KEPT)):
            sys.exit(f"there is no website in {out} yet: run website.py")
        lines = out_of_date(project, out, indexer.build(project))
        print("\n".join(lines) or "the website is in step with the code")
        return 1 if lines else 0

    done = build(project, out, a)
    print(f"wrote        {done['folder']}/  {done['files']} files, {done['bytes'] / 1e6:.1f} MB")
    if done["removed"]:
        print(f"removed      {done['removed']} copies of files of the project, which an earlier version had put there: the pages read the originals")
    if done["waiting"]:
        n = len(done["waiting"])
        print(f"NOTE: {n} file{'s' if n != 1 else ''} the pages show {'are' if n != 1 else 'is'} not in the last commit as {'they are' if n != 1 else 'it is'} on the disk ({', '.join(done['waiting'][:5])}{', ...' if n > 5 else ''}). "
              "A visitor cannot read what is not in the repository: commit them, and run this again for a site that names the commit that holds them.")
    if not done["git"]:
        print("NOTE: the project is in no git repository, so nothing could be checked against .gitignore, and no visitor can read its files yet.")
    if done["open"]:
        print("NOTE: published with something open, which the first page names: " + "; ".join(done["open"][:5]))
    if done["bytes"] > 40e6:
        print("NOTE: GitHub warns about a file over 50 MB and refuses one over 100 MB.")
    have, text, path = read(workflow_at(project)), workflow(project, out), workflow_at(project)
    if a.workflow and (have is None or ours_there(project)):
        write(path, text)
        print("wrote        .github/workflows/forkproof-pages.yml")
    elif a.workflow:
        print("kept         .github/workflows/forkproof-pages.yml: it is there and is not this script's")
    elif ours_there(project) and have != text:
        print("NOTE: .github/workflows/forkproof-pages.yml is not what this version writes. Run this again with --workflow: it puts the files the pages show beside them.")
    by_workflow = a.workflow or ours_there(project)
    print("\nLook at it first: " + command(project, out))
    print("Then it is public once you commit the folder, push, and switch GitHub Pages on, once, in the repository's Settings, Pages:")
    print('  Source: "GitHub Actions"' if by_workflow else '  Source: "Deploy from a branch", the default branch, the folder / (root). Put an empty file .nojekyll at the top\n  of the repository too: without it GitHub turns every Markdown file into another page first, and the review cannot show it.')
    if done["url"]:
        print(f"Its address will be {done['url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
