#!/usr/bin/env python3
"""The review as a website inside the project: a folder `forkproof/` that anybody can open on GitHub Pages.

  python3 website.py [project]                  write, or renew, <project>/forkproof/
  python3 website.py [project] --check          is the folder in step with the code? exit 1 when it is not
  python3 website.py [project] --out FOLDER     write it into another folder of the project
  python3 website.py [project] --workflow       also write .github/workflows/forkproof-pages.yml, which publishes the
                                                folder by itself at every push to the default branch
  python3 website.py [project] --publish-open   write it although something is open (see below)

The folder is also a standard: anybody who has the app can import the project from its GitHub link, to look at it or to
compare it with their own (references/working/website.md says what is in the folder).

It is the same review app a builder sees at 127.0.0.1, as plain files: the guided tour, the code, the map, the audit
checks with their answers, the reasons, the CROPS level with what the app needs off-chain, the coming forks with the
expiry date, the gas of every function, the tests and the audit documents. The builder's own marks and notes
(.forkproof/marks.json) are never in it: its pages "My review" and "Changes" say so. It needs no server and loads nothing from outside; `forkproof/index.html` also opens by a double click. This script writes
files and nothing else: it makes no commit, pushes nothing and switches nothing on.

The folder holds the project's source code and its audit documents, so it becomes public together with the code, not
before. GitHub can show the Pages of a private repository to everybody.

It refuses, and names why:
  - when the contracts do not compile;
  - when a file it would copy is one git ignores: what a project keeps out of its repository stays out of its website;
  - when something is open that helps an attacker more than a reader: a finding in audit/FINDINGS.md, a rule that is
    broken with no answer, an answer marked as an issue. Close it first. `--publish-open` goes on all the same, and the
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
import shutil
import sys

from _common import SKILL, open_project, read, write
import answered
import crops
import docs
import indexer
import others
import serve

HOME = "https://github.com/glue-finance/eth-pqai-forkproof-skill"
WEB = os.path.join(SKILL, "app", "web")
SITE = os.path.join(SKILL, "app", "site")
FOLDER = "forkproof"
KEPT = "site.json"                      # what this script wrote, and the hash of everything the site was made from
POLICY = ("default-src 'none'; script-src 'self' file:; style-src 'self' file: 'unsafe-inline'; img-src 'self' file: data:; "
          "base-uri 'none'; form-action 'none'")
WORKFLOW = """# Publishes the review of this project, the folder {folder}/, on GitHub Pages.
# Switch it on once: the repository's Settings, Pages, Source: "GitHub Actions".
name: Forkproof review
on:
  push:
    branches: [{branch}]
    paths: ["{folder}/**"]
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
      url: ${{{{ steps.pages.outputs.page_url }}}}
    steps:
      - uses: actions/checkout@v7
      - uses: actions/configure-pages@v6
      - uses: actions/upload-pages-artifact@v5
        with:
          path: {folder}
      - id: pages
        uses: actions/deploy-pages@v5
"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def documents(project):
    """The Markdown documents the site copies: the ones the app lists, which git does not ignore."""
    return docs._markdown(project)


def inputs(project, files, documents_):
    """{path: SHA-256} of everything the site is made from. The website is out of date when one of them changed."""
    paths = list(files) + list(documents_) + crops.licence_names(project.root)
    for folder, wanted in ((".forkproof", r"^(?!marks\.json$).*\.json$|^tour\.md$"), (os.path.join("test", "roadmap"), r"\.json$"), (os.path.join("audit", "gas"), r"\.(json|txt)$"), ("", r"^(foundry\.toml|remappings\.txt|hardhat\.config\.[jt]s)$")):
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


def page(title):
    """The app's own index.html, with its files beside it and the stand-in for the server before them."""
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
    html = html.replace('<meta charset="utf-8">', f'<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" content="{POLICY}">', 1)
    html = re.sub(r"<title>.*?</title>", lambda _m: f"<title>{title}</title>", html, count=1)
    if "Content-Security-Policy" not in html or "site.css" not in html:
        sys.exit("the app's index.html has another shape than this script expects")
    return html, used


def address(project, out, workflow):
    """(where GitHub Pages will show the folder, the repository's address) when the project has a GitHub remote."""
    m = re.search(r"github\.com[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", project.git("remote", "get-url", "origin") or "")
    if not m:
        return "", ""
    owner, repo = m.groups()
    top = project.git("rev-parse", "--show-toplevel") or project.root
    rel = os.path.relpath(os.path.realpath(out), os.path.realpath(top)).replace(os.sep, "/")
    host = f"https://{owner.lower()}.github.io/" + ("" if repo.lower() == f"{owner.lower()}.github.io" else f"{repo}/")
    return host + ("" if workflow else rel + "/"), f"https://github.com/{owner}/{repo}"


READ_ME = """# The review of {name}

This folder is a website: the review of this project's own code, made with [Forkproof {version}]({home}) on {made}{commit}.

- **See it:** {see}
- **On your computer:** download the repository and open `{folder}/index.html`.

It shows a guided tour of the code, the contracts, who may call what, the audit checks with their answers, the reasons
behind the design, what the app needs besides the chain, its CROPS level from 0 to 4, what Ethereum's coming forks
change for it, the gas of every function, the tests, and the audit documents.

**It is the project's own review, not an independent audit.** A scan finds patterns and does not prove that no bug is
there. To check it yourself, run Forkproof on this repository and compare.

Every file here is generated: change the project, then run `website.py` of the forkproof skill again. The files of the
app are Forkproof's, under the MIT licence in [LICENSE](LICENSE); the code and the documents they show are the project's.
"""


def build(project, out, a):
    data = serve.build_all(project)
    if not data["ok"]:
        sys.exit("the contracts do not compile, so there is nothing to show:\n  " + "\n  ".join(str(e).split("\n")[0] for e in data["errors"][:6]))
    files, documents_ = sorted(data["index"]["files"]), documents(project)
    made_from = inputs(project, files, documents_)
    kept_out = ignored(project, made_from)
    if kept_out:
        sys.exit("git ignores these files, and the website would publish what is in them:\n  " + "\n  ".join(kept_out[:20])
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
    about = {"version": data["version"], "made": f"{today.day} {today.strftime('%B %Y')}", "commit": pr.get("commit") or "", "changed": bool(pr.get("dirty")),
             "home": HOME, "open": opened, "kept": left_in(data)}

    texts, table = {}, {}
    data.update(stamp="", token="", projectId="")
    texts["data/index.js"] = script("index", data, project)
    for kind, paths in (("file", files), ("doc", documents_), ("ref", [f["path"] for g in data["docs"]["refs"] for f in g["files"]])):
        for n, path in enumerate(paths):
            name = f"{kind}-{n}"
            if kind == "file":
                value = indexer.file_payload(project, path)
            else:
                text = docs.doc_text(project, path) if kind == "doc" else docs.ref_text(path)
                value = {"ok": True, "path": path, "text": text or "", "sha256": sha((text or "").encode("utf-8"))}
            texts[f"data/{name}.js"] = script(name, value)
            table[f"{kind}:{path}"] = name
    texts["data/site.js"] = f"FORKPROOF.about={json.dumps(about)};\nFORKPROOF.map={json.dumps(table, separators=(',', ':'))};\n"
    title = re.sub(r"[<>&]", "", f"Review of {pr['name']}")
    texts["index.html"], used = page(title)
    for n in used:
        texts[n] = read(os.path.join(WEB, n))
    for n in ("site.js", "site.css"):
        texts[n] = read(os.path.join(SITE, n))
    texts["LICENSE"] = read(os.path.join(SKILL, "LICENSE"))
    texts[".gitattributes"] = "# generated: left out of the language figures and of the text of a diff\n* linguist-generated=true\ndata/** -diff\n"
    folder = os.path.relpath(out, project.root).replace(os.sep, "/")
    url, _repo = address(project, out, a.workflow)
    texts["README.md"] = READ_ME.format(name=pr["name"], version=data["version"], home=HOME, made=about["made"], commit=f", from commit `{pr['commit']}`" if pr.get("commit") else "",
                                        see=f"{url} (once GitHub Pages is on for this repository)" if url else "switch on GitHub Pages for this repository, and open this folder's address there",
                                        folder=folder)
    size = sum(len(t.encode("utf-8")) for t in texts.values())
    texts[KEPT] = json.dumps({"about": "Written by website.py of the forkproof skill. `from` is what the site was made from, to tell when it is out of date.",
                              "standard": others.STANDARD,
                              "version": data["version"], "made": today.isoformat(), "commit": pr.get("commit") or "", "from": made_from, "files": sorted(texts)}, indent=1) + "\n"
    local = [n for n in ("data/index.js", "data/site.js", "README.md", KEPT) for path in {project.root, os.path.realpath(project.root), os.path.expanduser("~")} if len(path) > 3 and path in texts[n]]
    if local:
        sys.exit(f"not written: {local[0]} would carry the address of a folder of this computer")

    for old in ours.get("files", []):                           # only what an earlier run wrote, and only inside the folder
        full = os.path.realpath(os.path.join(out, old))
        if old not in texts and full.startswith(os.path.realpath(out) + os.sep) and os.path.isfile(full):
            os.remove(full)
    for name, text in texts.items():
        write(os.path.join(out, name), text)
    return {"folder": folder, "files": len(texts), "bytes": size, "url": url, "open": opened, "git": kept_out is not None, "changed": about["changed"]}


def out_of_date(project, out, index=None):
    """One line for each reason the website in the folder `out` is not in step with the project. Empty when it is."""
    kept = json.loads(read(os.path.join(out, KEPT)) or "{}")
    if not kept.get("from"):
        return []
    name = os.path.relpath(out, project.root).replace(os.sep, "/") + "/"
    files = sorted((index or {}).get("files") or []) or [p for p in kept["from"] if p.endswith(".sol")]
    now, then = inputs(project, files, documents(project)), kept["from"]
    changed = sorted(p for p in set(now) | set(then) if now.get(p) != then.get(p))
    lines = [f"OUT OF DATE  {name}: made before {', '.join(changed[:3])}{f' and {len(changed) - 3} more' if len(changed) > 3 else ''} changed. Run website.py"] if changed else []
    if kept.get("version") != serve.VERSION:
        lines.append(f"OUT OF DATE  {name}: made with forkproof {kept.get('version')}, and this is {serve.VERSION}. Run website.py")
    gone = [f for f in kept.get("files", []) if not os.path.isfile(os.path.join(out, f))]
    if gone:
        lines.append(f"MISSING      {name}{gone[0]}: a file of the website is gone. Run website.py")
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--out", default=FOLDER)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--workflow", action="store_true")
    ap.add_argument("--publish-open", action="store_true")
    a = ap.parse_args()
    project = open_project(a.project)
    out = os.path.normpath(os.path.join(project.root, a.out))
    if not (os.path.realpath(out) + os.sep).startswith(os.path.realpath(project.root) + os.sep) or os.path.realpath(out) == os.path.realpath(project.root):
        sys.exit("the website goes into a folder of its own inside the project")
    if a.check:
        if not os.path.isfile(os.path.join(out, KEPT)):
            sys.exit(f"there is no website in {out} yet: run website.py")
        lines = out_of_date(project, out, indexer.build(project))
        print("\n".join(lines) or "the website is in step with the code")
        return 1 if lines else 0

    done = build(project, out, a)
    print(f"wrote        {done['folder']}/  {done['files']} files, {done['bytes'] / 1e6:.1f} MB")
    if done["changed"]:
        print("NOTE: some source files are in no commit yet, and the site says so. Commit them and run this again for a site that names one commit.")
    if not done["git"]:
        print("NOTE: the project is in no git repository, so nothing could be checked against .gitignore. Read what is in the folder before you publish it.")
    if done["open"]:
        print("NOTE: published with something open, which the first page names: " + "; ".join(done["open"][:5]))
    if done["bytes"] > 40e6:
        print("NOTE: GitHub warns about a file over 50 MB and refuses one over 100 MB.")
    if a.workflow:
        top = project.git("rev-parse", "--show-toplevel") or project.root
        path = os.path.join(top, ".github", "workflows", "forkproof-pages.yml")
        branch = (project.git("symbolic-ref", "--short", "refs/remotes/origin/HEAD") or "").split("/", 1)[-1] or project.git("branch", "--show-current") or "main"
        text = WORKFLOW.format(folder=os.path.relpath(os.path.realpath(out), os.path.realpath(top)).replace(os.sep, "/"), branch=json.dumps(branch))
        have = read(path)
        if have is None or have.startswith(WORKFLOW[:40]):
            write(path, text)
            print("wrote        .github/workflows/forkproof-pages.yml")
        else:
            print("kept         .github/workflows/forkproof-pages.yml: it is there and is not this script's")
    print("\nLook at it first: open " + os.path.join(done["folder"], "index.html"))
    print("Then it is public once you commit the folder, push, and switch GitHub Pages on, once, in the repository's Settings, Pages:")
    print('  Source: "GitHub Actions"' if a.workflow else '  Source: "Deploy from a branch", the default branch, the folder / (root). Put an empty file .nojekyll at the top\n  of the repository too: without it GitHub rewrites every Markdown file of the repository first, and may fail on one.')
    if done["url"]:
        print(f"Its address will be {done['url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
