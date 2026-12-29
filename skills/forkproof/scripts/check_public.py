#!/usr/bin/env python3
"""Is the project's repository open, and is all the code there? A licence lets others use the code; this asks whether they can
read it. Run it once the code is pushed, and again after a later push.

  python3 check_public.py [project] [--repo https://github.com/owner/name] [--branch main]

  --repo URL       the repository's web address. Without it: "repository" in .forkproof/config.json, then the git remote
                   `origin`, then package.json
  --branch NAME    the branch to compare with (default: the one the repository opens with)

It asks the place where the repository lives the two things any visitor could ask, as a visitor with no account: can this
address be read, and which files are there. It says so before it asks, and sends nothing of the project but that address. It
uses git with an empty home folder and no saved password, so what only you can open counts as not open. It reads the list of
files with git's fingerprint of each, not their content, in a folder it removes again.

What it saw goes into .forkproof/public.json: the address, the day, the branch, the commit and the fingerprints of the
contracts. The review app compares them with your files each time it runs, and asks nobody.

Exit 0 when the repository is open and holds every source file as it stands here, 1 when it is not open or not complete, 2 when
nothing could be asked (no address, no git, no answer), and then nothing is written.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from _common import open_project, write
import files
import folder
import public

WEB = re.compile(r"^https://[A-Za-z0-9][\w\-]*(\.[\w\-]+)+/[\w.~/\-]+$")
SHUT = re.compile(r"could not read (Username|Password)|terminal prompts disabled|Authentication failed|not found|access denied|(error|returned error): 40[14]|does not exist|HTTP Basic", re.I)


class NoAnswer(Exception):
    pass


def visitor(home):
    """The surroundings of somebody with no account: no saved password, no settings, no question on the screen."""
    keep = {k: v for k, v in os.environ.items() if k.upper() in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "HTTPS_PROXY", "NO_PROXY", "SSL_CERT_FILE", "SSL_CERT_DIR")}
    return dict(keep, HOME=home, USERPROFILE=home, XDG_CONFIG_HOME=home, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0",
                GIT_ASKPASS="", SSH_ASKPASS="", GCM_INTERACTIVE="never", LC_ALL="C")


def git(home, *args, allow="https"):
    try:
        r = subprocess.run(["git", "-c", "credential.helper=", "-c", "core.askPass=", "-c", "protocol.allow=never", "-c", f"protocol.{allow}.allow=always", *args],
                           capture_output=True, text=True, errors="replace", env=visitor(home), cwd=home, timeout=180, stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        raise NoAnswer("git is not installed here")
    except subprocess.TimeoutExpired:
        raise NoAnswer("no answer within three minutes")
    return r.returncode, r.stdout, r.stderr


def look(url, branch="", allow="https"):
    """What a visitor sees at this address: {"open": False}, or {"open": True, "branch", "commit", "tree": {path: git's name of the
    content}}. NoAnswer when the place could not be reached: that says nothing about the repository."""
    home = tempfile.mkdtemp(prefix="check-public-")
    try:
        code, out, err = git(home, "ls-remote", "--symref", "--", url, "HEAD", *([f"refs/heads/{branch}"] if branch else []), allow=allow)
        if code:
            if SHUT.search(err):
                return {"open": False}
            raise NoAnswer((err.strip().split("\n") or [""])[-1][:200] or "git gave no reason")
        named = re.search(r"^ref: refs/heads/(\S+)\s+HEAD$", out, re.M)
        if branch and not re.search(r"\srefs/heads/" + re.escape(branch) + r"$", out, re.M):
            raise NoAnswer(f"the repository can be read, and it has no branch `{branch}`")
        if not out.strip():
            return {"open": True, "branch": "", "commit": "", "tree": {}}                      # open, and empty
        branch = branch or (named.group(1) if named else "")
        code, _, err = git(home, "clone", "--quiet", "--bare", "--depth", "1", "--filter=blob:none", "--single-branch", *(["--branch", branch] if branch else []), "--", url, "there", allow=allow)
        if code:
            raise NoAnswer((err.strip().split("\n") or [""])[-1][:200])
        at = os.path.join(home, "there")
        commit = git(home, "-C", at, "rev-parse", "HEAD", allow=allow)[1].strip()
        code, out, err = git(home, "-C", at, "ls-tree", "-r", "-z", "HEAD", allow=allow)
        if code or not public.ID.match(commit):
            raise NoAnswer("the list of its files could not be read")
        tree = {}
        for row in out.split("\0"):
            m = re.match(r"^\d+ blob ([0-9a-f]{40})\t(.+)$", row, re.S)
            if m:
                tree[m.group(2)] = m.group(1)
        return {"open": True, "branch": branch, "commit": commit, "tree": tree}
    finally:
        shutil.rmtree(home, ignore_errors=True)


def within(tree, sources, here):
    """The folder of the repository this project stands in: the one git names here, or the one that holds the most of its source files."""
    count = lambda at: sum(1 for p in sources if at + p in tree)
    at = {here, ""} | {k[:-len(p)] for p in sources[:20] for k in tree if k.endswith("/" + p)}
    return max(sorted(at), key=lambda x: (count(x), x == here, -len(x)))


def address(project, given):
    """(the repository's web address, what names it), or ("", why there is none)."""
    if given:
        url, why = folder._address(given.strip())
        return (url, "you gave it") if url else ("", why)
    own = project.config.get("repository")
    if isinstance(own, str) and own.strip():
        url, why = folder._address(own.strip())
        return (url, "`.forkproof/config.json` names it") if url else ("", why)
    tree = files.Tree(project)
    named = folder.published(tree, folder.remotes(tree))
    return (named[0][0], f"{named[0][1]} names it") if named else ("", "neither the git remote nor package.json names one")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--repo", default="")
    ap.add_argument("--branch", default="")
    a = ap.parse_args()
    project = open_project(a.project)
    url, why = address(project, a.repo)
    if not url or not WEB.match(url):
        print(f"NO ADDRESS  {why if not url else 'the address is no plain https one'}. Give it with --repo https://github.com/owner/name")
        return 2
    if a.branch and not re.match(r"^\w[\w./\-]{0,100}$", a.branch):
        print("NO ANSWER   that is no name of a branch")
        return 2
    print(f"asking {url.split('/')[2]} about {url} ({why}), as a visitor with no account. Nothing else of the project is sent", flush=True)
    try:
        got = look(url, a.branch)
    except NoAnswer as e:
        print(f"NO ANSWER   {e}. Nothing was written: this says nothing about the repository")
        return 2
    out = {"about": "Written by check_public.py: what a visitor with no account saw at the project's repository. The review app compares it with the files here. Run the script again after a push.",
           "repository": url, "checked": datetime.date.today().isoformat(), "open": got["open"]}
    sources = sorted(project.sources(project.src))
    if got["open"]:
        here = within(got["tree"], sources, folder_here(project))
        there = {k[len(here):]: v for k, v in got["tree"].items() if k.startswith(here)}
        at = tuple("" if d in ("", ".") else d + "/" for d in project.src_folders)
        mine = set(sources)
        keep = {k: v for k, v in sorted(there.items()) if k in mine or k.startswith(at) and k.endswith((".sol", ".vy"))}
        out.update(branch=got["branch"], commit=got["commit"] or "0" * 40, folder=here.rstrip("/"), files=keep)
    write(os.path.join(project.root, public.FILE), json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    said = public.run(project, sources)
    print({"yes": "OPEN        ", "partly": "NOT ALL     ", "no": "NOT OPEN    "}[said["answer"]] + said["text"].replace("`", ""))
    print(f"written to {public.FILE.replace(os.sep, '/')}")
    return 0 if said["answer"] == "yes" else 1


def folder_here(project):
    """Where the project stands inside its own git repository: "" at the top, else "path/"."""
    return project.git("rev-parse", "--show-prefix").strip()


if __name__ == "__main__":
    sys.exit(main())
