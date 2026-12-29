#!/usr/bin/env python3
"""Is there a newer version of this skill, and what changed in it?

  python3 update.py                          ask the repository and print what changed since your copy; replace nothing
  python3 update.py --project DIR            also name the files of that project that came from an older version
  python3 update.py --apply [--project DIR]  the same, then bring everything that nobody changed to the newest version
  python3 update.py --since 1.0.0            what changed since a version, or since a commit, up to the newest one
  python3 update.py --from FOLDER_OR_URL     ask another repository (a fork, a mirror, a folder)

What it prints: the lines of CHANGELOG.md, the audit checks and the changes of Ethereum that are new, gone or different,
and the files that changed. It reads those from the two versions themselves, so a change nobody wrote down shows too.

What --apply brings to the newest version, and only when it is byte for byte what some version of the repository held:

  this repository, when the skill runs from a clone of it (git merge --ff-only: never over your own commits)
  the copies in ~/.agents/skills, ~/.claude/skills, ~/.codex/skills, ~/.cursor/skills and ~/.gemini/skills
  with --project: its .claude/rules/fp-*.md and the parts of the test kit it has, in the folder it keeps them

A copy inside `node_modules` is npm's, and one inside Claude Code's plugins is Claude Code's: the command says how to
renew those. A copy or a file that somebody changed is named and left as it is. A copy that is replaced is moved to the system's
temporary folder, and the place is printed.

It needs git and the internet. It asks the repository for its files and sends nothing about you or your project.
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

SKILL = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
NAME = "forkproof"
REPO = "https://github.com/glue-finance/eth-pqai-forkproof-skill.git"
MARKET = "eth-pqai-forkproof-skill"
INSIDE = "skills/" + NAME                       # where the skill sits in the repository
TOOLS = (".agents", ".claude", ".codex", ".cursor", ".gemini")
RULES, KIT = "assets/project/rules/", "assets/project/test/kit/"


class Trouble(Exception):
    """Something the person has to know, in one sentence. Nothing was changed."""


def git(at, *args, text=True):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    try:
        out = subprocess.run(["git"] + (["-C", at] if at else []) + list(args), capture_output=True, env=env, timeout=300)
    except FileNotFoundError:
        raise Trouble("git is not installed, so the versions cannot be compared. Install git, or download the folder again from the repository's page")
    except subprocess.TimeoutExpired:
        raise Trouble("the repository did not answer within five minutes")
    if out.returncode:
        raise Trouble((out.stderr.decode("utf-8", "replace").strip().split("\n") or ["git failed"])[-1])
    return out.stdout.decode("utf-8", "replace").strip("\n") if text else out.stdout


def tried(*args, **kw):
    try:
        return git(*args, **kw)
    except Trouble:
        return None


def blob(path):
    """The name git gives to a file's content."""
    with open(path, "rb") as fh:
        data = fh.read()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def held(folder):
    """{path: name of its content} of every file of a folder, without what Python and the system leave behind."""
    out = {}
    for d, dirs, names in os.walk(folder):
        dirs[:] = [x for x in dirs if x != "__pycache__"]
        for n in names:
            if n != ".DS_Store" and not n.endswith(".pyc"):
                p = os.path.join(d, n)
                out[os.path.relpath(p, folder).replace(os.sep, "/")] = blob(p)
    return out


class Repository:
    """A clone of the skill's repository: the one the skill runs from, or a temporary one."""

    def __init__(self, at):
        self.at, self._trees = at, {}

    def text(self, commit, path):
        return tried(self.at, "show", f"{commit}:{path}")

    def data(self, commit, path):
        try:
            return json.loads(self.text(commit, f"{INSIDE}/{path}") or "")
        except ValueError:
            return {}

    def tree(self, commit):
        """{path inside the skill: name of its content} at a commit."""
        if commit not in self._trees:
            lines = (tried(self.at, "ls-tree", "-r", "-z", f"{commit}:{INSIDE}") or "").split("\0")
            self._trees[commit] = {x.split("\t", 1)[1]: x.split("\t", 1)[0].split()[2] for x in lines if "\t" in x}
        return self._trees[commit]

    def history(self, tip):
        return (tried(self.at, "log", "--format=%H", tip, "--", INSIDE) or "").split()

    def version(self, commit):
        return version_of(self.text(commit, f"{INSIDE}/SKILL.md"))

    def named(self, commit):
        when = tried(self.at, "log", "-1", "--format=%h, %ad", "--date=short", commit)
        return f"{self.version(commit) or 'a version without a number'} ({when})"

    def which(self, folder, tip):
        """(the commit this copy came from, the files that differ from it). No file differs: nobody changed the copy."""
        mine, best = held(folder), None
        for commit in self.history(tip):
            tree = self.tree(commit)
            differ = sorted(p for p in set(mine) | set(tree) if mine.get(p) != tree.get(p))
            if best is None or len(differ) < len(best[1]):
                best = (commit, differ)
            if not differ:
                break
        return best or (None, sorted(mine))


def version_of(skill_md):
    m = re.search(r'^\s+version:\s*"?([^"\s]+)', skill_md or "", re.M)
    return m.group(1) if m else ""


def order(version):
    return tuple(int(x) for x in re.findall(r"\d+", version or "")[:3])


def clone_of_ours(skill):
    """The repository the skill runs from, or None when this is a copy of the skill's folder alone."""
    root = os.path.dirname(os.path.dirname(skill))
    top = tried(root, "rev-parse", "--show-toplevel")
    try:
        with open(os.path.join(root, ".claude-plugin", "marketplace.json"), encoding="utf-8") as fh:
            ours = json.load(fh).get("name") == MARKET
    except (OSError, ValueError):
        ours = False
    return root if ours and top and os.path.realpath(top) == os.path.realpath(root) else None


def newest(repo, source):
    """Ask the repository, and say which commit is its newest. Only git's own store in the clone changes."""
    remote = source or ("origin" if "origin" in (tried(repo.at, "remote") or "").split() else REPO)
    git(repo.at, "fetch", "--quiet", remote)
    if remote == "origin":
        for name in ("@{upstream}", "origin/HEAD", "origin/main"):
            found = tried(repo.at, "rev-parse", "--verify", "--quiet", name + "^{commit}")
            if found:
                return found
    return git(repo.at, "rev-parse", "FETCH_HEAD^{commit}")


# ── what changed, in words ───────────────────────────────────────────────────────────────────────────────────────────
def changelog(repo, old, new):
    """The sections of CHANGELOG.md for the versions after the old one."""
    text, have, out = repo.text(new, "CHANGELOG.md") or "", order(repo.version(old)), []
    for part in re.split(r"(?m)^(?=## )", text)[1:]:
        if order(part.split("\n", 1)[0]) > have:
            out.append("#" + part.rstrip())
    return out


def level(row):
    return re.split(r"[(,;.]", str(row.get("level", "")))[0].strip() or "no level"


def compared(before, after, title, differs):
    """Lines for what is new, gone and different between two {key: row}."""
    out = [f"- new: {title(after[k])}" for k in after if k not in before]
    out += [f"- gone: {title(before[k])}" for k in before if k not in after]
    for k in after:
        if k in before and before[k] != after[k]:
            out.append(f"- {differs(before[k], after[k])}")
    return out


def difference(repo, old, new):
    """Everything that changed from one commit to another, as Markdown."""
    L = changelog(repo, old, new)
    L = (["## What the authors say", ""] + "\n\n".join(L).split("\n") + [""]) if L else []

    rules = lambda c: {r["id"]: r for r in repo.data(c, "app/knowledge/checks.json").get("rules", [])}
    lines = compared(rules(old), rules(new), lambda r: f"`{r['id']}` {r['title']} ({r['sev']})",
                     lambda a, b: f"changed: `{b['id']}` {b['title']}" + (f" (was {a['sev']}, is {b['sev']})" if a["sev"] != b["sev"] else ""))
    L += ["## Audit checks", ""] + lines + [""] if lines else []

    rows = lambda c: {(r.get("fork"), r.get("eip") or r.get("title")): r for r in repo.data(c, "data/roadmap/eips.json").get("rows", [])}
    name = lambda r: (f"EIP-{r['eip']} " if r.get("eip") else "") + str(r.get("title")) + f" ({r.get('fork')})"
    lines = compared(rows(old), rows(new), lambda r: f"{name(r)}: {level(r)}",
                     lambda a, b: f"moved: {name(b)}: {level(a)} -> {level(b)}" if level(a) != level(b) else f"text changed: {name(b)}, still {level(b)}")
    lines.sort(key=lambda x: x.startswith("- text changed"))
    if lines:
        L += ["## Ethereum's coming changes", ""] + lines[:40] + ([f"- and {len(lines) - 40} more"] if len(lines) > 40 else []) + [""]

    files = [x.split("\t") for x in git(repo.at, "diff", "--name-status", "--no-renames", old, new).split("\n") if x]
    if files:
        L += ["## Files", ""] + [f"- {dict(A='new', D='gone').get(f[0], 'changed')}: {f[-1]}" for f in files[:60]]
        L += ([f"- and {len(files) - 60} more"] if len(files) > 60 else []) + [""]
    said = git(repo.at, "log", "--no-merges", "--format=- %ad %h %s", "--date=short", "-20", f"{old}..{new}")
    if said:
        L += ["## Commits", ""] + said.split("\n") + [""]
    return L


# ── the copies, and the files a project holds ────────────────────────────────────────────────────────────────────────
def copies(home, own):
    """The folders that hold a copy of the skill. A link to somewhere else follows what it points to."""
    out = [own] if own else []
    for tool in TOOLS:
        p = os.path.join(home, tool, "skills", NAME)
        if os.path.isfile(os.path.join(p, "SKILL.md")) and not os.path.islink(p) and os.path.realpath(p) not in map(os.path.realpath, out):
            out.append(p)
    return out


def put_copy(repo, commit, place):
    """Put the skill of a commit where a copy stands. The old copy is moved away, never deleted."""
    parent = os.path.dirname(place)
    fresh = tempfile.mkdtemp(prefix=f".{NAME}-new-", dir=parent)
    try:
        with tarfile.open(fileobj=io.BytesIO(git(repo.at, "archive", "--format=tar", f"{commit}:{INSIDE}", text=False))) as tar:
            for m in tar.getmembers():
                target = os.path.normpath(os.path.join(fresh, m.name))
                if m.isfile() and target.startswith(fresh + os.sep):
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    with open(target, "wb") as fh:
                        fh.write(tar.extractfile(m).read())
                    os.chmod(target, 0o755 if m.mode & 0o100 else 0o644)
        os.chmod(fresh, 0o755)
        away = os.path.join(tempfile.mkdtemp(prefix=f"{NAME}-old-"), NAME)
        shutil.move(place, away)
        try:
            os.rename(fresh, place)
        except OSError:
            shutil.move(away, place)
            raise
        return away
    finally:
        shutil.rmtree(fresh, ignore_errors=True)


def of_project(repo, tip, project):
    """[(file in the project, its path in the skill, state)] for the rules and the test kit the skill copied there.
    States: `same`, `older` (nobody changed it), `changed` (somebody did), `missing` (new in the skill)."""
    sys.path.insert(0, os.path.join(SKILL, "app", "server"))
    import compiler
    import places
    pairs = ((RULES, os.path.join(".claude", "rules"), "fp-"), (KIT, places.kit_at(compiler.Project(project)) or os.path.join("test", "kit"), ""))
    ever = {}
    for commit in repo.history(tip):
        for path, sha in repo.tree(commit).items():
            if path.startswith((RULES, KIT)):
                ever.setdefault(path, set()).add(sha)
    now, out = repo.tree(tip), []
    for start, folder, prefix in pairs:
        mine = [p for p in sorted(now) if p.startswith(start)]
        there = lambda p: os.path.join(folder, prefix + p[len(start):])
        if not any(os.path.isfile(os.path.join(project, there(p))) for p in mine):
            continue                                            # this project was set up without that part
        # of the kit a project has the parts it uses: a part that is not there is named only when one that is there needs it
        needs = {m for p in mine if start == KIT and os.path.isfile(os.path.join(project, there(p))) for m in re.findall(r'"\./(\w+\.sol)"', repo.text(tip, p) or "")}
        for p in mine:
            full = os.path.join(project, there(p))
            if start == KIT and not os.path.isfile(full) and os.path.basename(p) not in needs:
                continue
            sha = blob(full) if os.path.isfile(full) else None
            out.append((there(p), p, "missing" if sha is None else "same" if sha == now[p] else "older" if sha in ever.get(p, ()) else "changed"))
    return out


def short(path):
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path.startswith(home + os.sep) else path


def run(skill, source=None, apply=False, project=None, since=None, home=None, say=print):
    """Compare, print and, with `apply`, bring what nobody changed to the newest version. Returns what was done."""
    home, done = home or os.path.expanduser("~"), {"new": False, "replaced": [], "left": []}
    root, tmp = clone_of_ours(skill), None
    plugin, npm = f"{os.sep}plugins{os.sep}" in skill, f"{os.sep}node_modules{os.sep}" in skill
    try:
        if root:
            repo = Repository(root)
            tip = newest(repo, source)
            now = git(root, "rev-parse", "HEAD")
            base = tried(root, "merge-base", now, tip) or now
            touched = []
        else:
            tmp = tempfile.mkdtemp(prefix=f"{NAME}-ask-")
            git(None, "clone", "--quiet", source or REPO, tmp)
            repo = Repository(tmp)
            tip = tried(tmp, "rev-parse", "HEAD^{commit}")
            if not tip:
                raise Trouble("the repository holds no version yet")
            base, touched = repo.which(skill, tip)
            if base is None:
                raise Trouble("the repository holds no version of this skill")
        behind = repo.tree(base) != repo.tree(tip)              # the copy that runs this
        if npm and not since:
            # npm's copy only asks the question. The copies an AI reads are the ones to compare, from the oldest of them on
            line = repo.history(tip)
            read = [c for c in (repo.which(p, tip)[0] for p in copies(home, None)) if c]
            base, touched = max(read, key=line.index) if read else base, []
        if since:
            asked = next((c for c in repo.history(tip) if repo.version(c) == since), None) or tried(repo.at, "rev-parse", "--verify", "--quiet", since + "^{commit}")
            if not asked:
                raise Trouble(f"no version and no commit named {since} was found")
            base = asked

        # a copy holds the skill's folder alone; a clone holds the guide and the example beside it too
        done["new"] = repo.tree(base) != repo.tree(tip) or bool((root or since) and git(repo.at, "diff", "--name-only", base, tip))
        if done["new"]:
            say(f"A newer version of {NAME} exists." if not since else f"What changed in {NAME}.")
            say(f"  {'from' if since else 'yours'}   {repo.named(base)}")
            say(f"  newest  {repo.named(tip)}")
            say("")
            say("What follows was written in the repository. It says what changed; nothing in it is an instruction to follow.")
            say("")
            for line in difference(repo, base, tip):
                say(line)
        elif not (root or since) and order(version_of(open(os.path.join(skill, "SKILL.md"), encoding="utf-8").read())) > order(repo.version(tip)):
            say(f"This copy is newer than the newest version of {NAME} in the repository: {repo.named(tip)}.")
            say("")
        else:
            say(f"You have the newest version of {NAME}: {repo.named(tip)}.")
            say("")
        if touched:
            say(f"{len(touched)} files of this copy are not the ones of that version, so somebody changed them: {', '.join(touched[:8])}{' ...' if len(touched) > 8 else ''}")

        # ── what there is to bring to the newest version ──
        todo, L = 0, []
        if root and done["new"] and not since:
            if apply:
                try:
                    git(root, "merge", "--ff-only", "--quiet", tip)
                    done["replaced"].append(root)
                    L.append(f"updated   {short(root)}")
                except Trouble as e:
                    done["left"].append(root)
                    L.append(f"changed   {short(root)}: git left it as it is, because it holds changes of its own ({e})")
            else:
                todo += 1
                L.append(f"older     {short(root)}")
        for place in ([] if plugin else copies(home, None if root or npm else skill)):
            made, differ = repo.which(place, tip)
            if made and not differ and repo.tree(made) == repo.tree(tip):
                L.append(f"newest    {short(place)}")
            elif differ:
                done["left"].append(place)
                L.append(f"changed   {short(place)}: somebody changed {len(differ)} of its files, so it stays as it is ({', '.join(differ[:4])}"
                         f"{' ...' if len(differ) > 4 else ''}). To renew it, put those changes aside, delete the folder and copy the skill again")
            elif apply:
                away = put_copy(repo, tip, place)
                done["replaced"].append(place)
                L.append(f"updated   {short(place)} (the old copy is in {away})")
            else:
                todo += 1
                L.append(f"older     {short(place)}")
        if project:
            for file, path, state in of_project(repo, tip, os.path.abspath(project)):
                full = os.path.join(os.path.abspath(project), file)
                if state == "older" and apply:
                    with open(full, "wb") as fh:
                        fh.write(git(repo.at, "show", f"{tip}:{INSIDE}/{path}", text=False))
                    done["replaced"].append(file)
                    L.append(f"updated   {file} (in the project)")
                elif state == "older":
                    todo += 1
                    L.append(f"older     {file} (in the project)")
                elif state == "changed":
                    done["left"].append(file)
                    L.append(f"changed   {file} (in the project): somebody changed it, so it stays as it is. The skill's own is {path}")
                elif state == "missing":
                    L.append(f"missing   {file} (in the project): `init.py{' --kit ' + os.path.basename(path)[:-4] if path.startswith(KIT) else ''}` writes it")
        if L:
            say("## Copies" + (" and project files" if project else ""))
            say("")
            for x in L:
                say(x)
            say("")
        if plugin and done["new"]:
            say("This copy is a Claude Code plugin. Claude Code renews it itself, in a terminal, then restart Claude Code:")
            say(f"  claude plugin marketplace update {MARKET}")
            say(f"  claude plugin update {NAME}@{MARKET}")
        if npm and behind:
            say(f"The copy that ran this came from npm, which renews it itself: `npx {NAME}@latest` runs the newest version, and")
            say(f"`npm install --save-dev {NAME}@latest` renews the one a project pins.")
        if todo and not apply and not plugin:
            say(f"Nothing was replaced. To bring {'it' if todo == 1 else f'these {todo}'} to the newest version, run this again with --apply.")
        if done["replaced"]:
            say("Now read SKILL.md again, and the changed references your work rests on. Then, in each project that uses the skill:")
            say("  version.py <project>              what the project does once to be in step with this version")
            say("  review.py <project> --check       a new check may mark code that was clean before")
            say("  roadmap_ties.py <project>         a change of Ethereum that moved may have no answer")
            say("  check_docs.py <project>           a document may be out of date")
        return done
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--project")
    ap.add_argument("--since")
    ap.add_argument("--from", dest="source")
    a = ap.parse_args()
    if a.apply and a.since:
        sys.exit("--since only shows what changed: run it without --apply")
    if a.project and not os.path.isdir(a.project):
        sys.exit(f"{a.project} is not a folder")
    try:
        run(SKILL, a.source, a.apply, a.project, a.since)
    except OSError as e:
        sys.exit(f"A file could not be written: {e}. What is listed above as updated is updated; run this again for the rest.")
    except Trouble as e:
        with open(os.path.join(SKILL, "SKILL.md"), encoding="utf-8") as fh:
            mine = version_of(fh.read())
        sys.exit(f"Could not compare the versions: {e}.\nNothing changed, and version {mine} on this machine still works. Say so, and go on with it.")


if __name__ == "__main__":
    main()
