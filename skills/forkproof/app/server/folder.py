"""Was the code audited, with no finding left open? The answer to S-AUDIT, read from the project's own files.

Three things in the folder speak about it, and each says something else:

  the ledger         `audit/FINDINGS.md`: which findings are open, and which the builder accepted and left in the code
  the audit's list   the sweep `.forkproof/SWEEP.md` and every list of an audit firm's public questions that was started: is every row
                     answered? This is the project's own audit. No firm read the code for it
  the reports        documents that say that somebody outside the project read the code (`reports.py`), and which repository and
                     commit each one names

`run` puts them together. The answer is `yes` in two cases: the audit's own list is answered to its end, or a report names this
repository and no source file changed since the commit it names. In both the ledger is filled in and holds no open finding. The
sentence always says whose audit it is. A finding that is open or accepted is named, whatever else is true, and `fixed` then
holds the reason why no written answer can raise this one.

"None in this folder" is a statement about the folder. It is never turned into "there is none".
"""
import os
import re

import files
import firmlists
import origin
import reports

_SEEN = {}                                                          # root -> the files and folders the last reading looked at, for `stamp`
GRAVE = re.compile(r"\b(critical|high|severe|major)\b", re.I)
GRADED = re.compile(r"\b(critical|high|severe|major|medium|moderate|low|minor|informational|info|gas|note)\b", re.I)


def _n(n, one, many=None):
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def _join(xs, last=" and "):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + last + xs[-1] if xs else ""


def _some(xs, most=4):
    return _join(xs) if len(xs) <= most else ", ".join(xs[:most]) + f" and {len(xs) - most} more"


# ── the repository's address: it tells a report about this code from one about another ──
def remotes(tree):
    """[{name, url, file, line, why}] of the git remotes, read from git's own settings file: git is not run. `url` is "" with
    the reason in `why` when the address is no web address, or cannot be shown without what is secret in it."""
    if not os.path.exists(os.path.join(tree.top, ".git")):
        return []
    at = os.path.join(tree.top, ".git")
    if os.path.isfile(at):                                          # a submodule, or a second working copy: the settings are elsewhere
        m = re.match(r"^gitdir:\s*(.+?)\s*$", _plain(at), re.S)
        at = os.path.normpath(os.path.join(tree.top, m.group(1))) if m else at
        shared = _plain(os.path.join(at, "commondir")).strip()
        at = os.path.normpath(os.path.join(at, shared)) if shared else at
    text = _plain(os.path.join(at, "config"))
    out, name = [], None
    for i, line in enumerate(text.split("\n")):
        head = re.match(r"^\s*\[(.*?)\]", line)
        if head:
            m = re.match(r'^remote\s+"(.*)"$', head.group(1).strip())
            name = m.group(1) if m else None
        m = re.match(r"^\s*url\s*=\s*(.*?)\s*$", line)
        if m and name is not None:
            url, why = _address(m.group(1).strip('"'))
            out.append({"name": files.clean(name, 40), "url": url, "why": why, "file": ".git/config", "line": i + 1})
    return sorted(out, key=lambda r: ({"origin": 0, "upstream": 1}.get(r["name"], 2), r["name"]))[:4]


def _plain(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read(200_000)
    except OSError:
        return ""


def _address(url):
    """(the web address of a remote, "") or ("", why there is none to show)."""
    m = re.match(r"^(https?|ssh|git|git\+ssh)://(.*)$", url, re.I)
    if m:
        authority, slash, path = m.group(2).partition("/")
        if "@" in path:
            return "", "its address holds a password or a token that cannot be told from the rest: it is not shown"
        host = authority.rpartition("@")[2]
        host = host if m.group(1).lower().startswith("http") else host.split(":")[0]        # a port of ssh serves no page
        address = files.web(f"https://{host}/{path}")
    else:
        m = re.match(r"^(?:[^\s/]*@)?([\w.\-]+\.[a-z]{2,}):(?!//)([^\s@]+)$", url, re.I)     # git@host:owner/name.git
        address = files.web(f"https://{m.group(1)}/{m.group(2).lstrip('/')}") if m else ""
        if not m and re.match(r"^(/|\.|~|file:|[A-Za-z]:\\)", url):
            return "", "it is a folder on a computer, which nobody else can open"
    return (re.sub(r"(\.git)?/*$", "", address), "") if address else ("", "its address is none a browser can open")


def published(tree, found):
    """[(address, what says so)] of the places the folder names as the home of its source."""
    out = [(r["url"], f"the git remote `{r['name']}`") for r in found if r["url"]]
    data, _ = tree.json("package.json") if "package.json" in tree.files else (None, None)
    if isinstance(data, dict):
        named = data.get("repository")
        named = named.get("url") if isinstance(named, dict) else named
        url = _address(re.sub(r"^git\+", "", named))[0] if isinstance(named, str) and "://" in named else \
            f"https://github.com/{named}" if isinstance(named, str) and re.match(r"^[\w.\-]+/[\w.\-]+$", named) else ""
        if url and url.lower() not in [x[0].lower() for x in out]:
            out.append((url, "`package.json`"))
    return out


# ── the reports of somebody outside the project ──
def since(project, commit):
    """How many source files are not as they stood at `commit`: changed, removed or new. None when that commit is not in the
    folder's git history, so that nobody can tell from here."""
    if not re.match(r"^[0-9a-f]{7,40}$", commit or "") or project.git("cat-file", "-t", commit).strip() != "commit":
        return None
    names = project.git("diff", "--name-only", "--no-renames", commit, "--", *project.src_folders).split("\n") + project.git("ls-files", "--others", "--exclude-standard", "--", *project.src_folders).split("\n")
    return len({n for n in names if n.strip().endswith((".sol", ".vy"))})


def _who(r):
    return _join(r["who"]) if r["sure"] else f"“{r['who'][0]}”, a word of its file name that is no firm Forkproof knows"


def _report(r):
    """What one report says of itself, for its line in the proof."""
    at = f", at commit {r['commit'][:12]}" if r["commit"] else ""
    others = _some(["`" + files.clean(x, 80) + "`" for x in r["repos"]], 3)
    ties = {"links": "It links to this repository", "name": f"It links to a repository of the same name under another owner: {others}" if r["repos"] else "It carries the project’s name",
            "elsewhere": f"It links to other repositories: {others}", "": "Nothing in it that can be read here ties it to a repository"}[r["here"]]
    return f"{_who(r)}, by {r['whoFrom']}" + (f"; {r['when']}, by {r['whenFrom']}" if r["when"] else "; no day found") + f"{at}. {ties}" + (". The file is encrypted: only its name could be read" if r["locked"] else "") \
        + (". Its pages carry the word DRAFT" if r["draft"] else "") + (f". {r['aged']}" if r.get("aged") else "")


def _aged(r):
    """What the folder's git history says about the code since a report's commit, as a sentence with no full stop."""
    if not r["commit"]:
        return "It names no commit that can be read here, so which version of the code it read is not known"
    if r["since"] is None:
        return "That commit is not in this folder’s git history, so whether the code changed since is not known here"
    return f"{_n(r['since'], 'source file is', 'source files are')} not as {'it was' if r['since'] == 1 else 'they were'} at that commit" if r["since"] else "No source file changed since that commit"


def _outside(got, project):
    """(the sentences about the reports, the reports that speak for the code of today, the lines). A report speaks for it when it
    names this repository, who wrote it is known, it is no draft, and the code is not seen to have changed since its commit."""
    found, lines = got["reports"], []
    for r in found:
        r["since"] = since(project, r["commit"]) if r["here"] == "links" else None
        r["aged"] = _aged(r) if r["here"] == "links" else ""
        lines.append(origin.line(r["file"], 1, _report(r)))
    lines = lines[:20] + [origin.line(x["file"], 1, f"not counted: {x['why']}") for x in got["unplaced"][:6]]
    if not found:
        text = "No audit report by somebody outside the project was found in this folder."
        if got["unplaced"]:
            text += f" {_some(['`' + x['file'] + '`' for x in got['unplaced']], 3)} {'was' if len(got['unplaced']) == 1 else 'were'} not counted: {got['unplaced'][0]['why']}."
        return text, [], lines
    here, name, far, none = ([r for r in found if r["here"] == k] for k in ("links", "name", "elsewhere", ""))
    good = [r for r in here if r["sure"] and not r["draft"] and not r["since"]]
    of = lambda r: f"`{r['file']}` by {_who(r)}" + (f", {r['when']}" if r["when"] else "")
    text = []
    if here:
        text.append(f"{_n(len(here), 'report')} in this folder {'links' if len(here) == 1 else 'link'} to this repository: " + "; ".join(
            of(r) + (f", at commit {r['commit'][:7]}" if r["commit"] else "") + (" (a draft)" if r["draft"] else "") + f" ({r['aged'][0].lower() + r['aged'][1:]})" for r in sorted(here, key=lambda r: r["when"])[-3:]) + ".")
    if name:
        text.append(f"{_some([of(r) for r in name], 3)} {'carries' if len(name) == 1 else 'carry'} the project’s name, and nothing in {'it' if len(name) == 1 else 'them'} that can be read here says that the code of this repository was read.")
    if far:
        text.append(f"{_some([of(r) for r in far], 3)} {'is' if len(far) == 1 else 'are'} about other repositories.")
    if none:
        text.append(f"{_some([of(r) for r in none], 3)} {'names' if len(none) == 1 else 'name'} no repository that can be read here.")
    return " ".join(text), good, lines


# ── the project's own audit ──
def _own(au):
    """(is every row answered, the sentence, the lines, how many rows have no answer) of the sweep and the lists that were started. A row
    that only the day of the deployment or a person can answer is no gap of an audit of the code: it is said, and not counted."""
    sweep, lists, s = au["lists"][0], [x for x in au["lists"][1:] if x["started"]], au["summary"]
    asked, left_, after = sum(x["total"] for x in lists), firmlists.waits(s), sum(s["later"].values())
    firms = f"{_n(asked, 'public question')} of {_n(len(lists), 'audit firm')}" if lists else ""
    lines = [origin.line(x["file"], 1, f"{x['total'] - x['count']['open']:,} of {x['total']:,} " + ("classes of bugs answered" if x is sweep else f"public questions of {x['firm']} answered by the project"))
             for x in [sweep] * sweep["started"] + lists]
    if not sweep["started"]:
        return False, f"The project’s own audit is not finished: the {sweep['total']:,} classes of bugs of this skill are not answered (`{sweep['file']}` does not exist)" \
            + (f", and {left_:,} of the {firms} have no answer." if left_ else "."), lines, sweep["total"] + left_
    if left_:
        left = [f"{firmlists.waits(x):,} of {x['total']:,} rows in `{x['file']}`" for x in [sweep] + lists if firmlists.waits(x)]
        return False, f"The project’s own audit is not finished: {_n(left_, 'row has', 'rows have')} no answer yet ({_some(left, 3)}).", lines, left_
    return True, "The project’s own audit, done by the AI that runs this skill with the skill’s method, is answered to its end: " \
        f"{sweep['total']:,} classes of bugs" + (f" and {firms}. The firms published those questions and did not read this code." if lists else ". No list of an audit firm’s public questions was started.") \
        + (f" {_n(after, 'more question is', 'more questions are')} about the deployment or the people behind it, and {'waits' if after == 1 else 'wait'} for that day." if after else ""), lines, 0


def _named(f):
    grade = f.get("sev") or ""
    return f"{f['id']} {files.clean(f['title'], 140)}".strip() + f" ({grade or 'no severity written'})"


def _grave(f):
    """Is a finding critical or high, by the first words of its severity? What comes after a comma or a bracket is a reason, not the grade."""
    return bool(GRAVE.search(re.split(r"[.,;:(]", str(f.get("severity") or ""), maxsplit=1)[0]))


def ungraded(f):
    """Does the line of a finding leave out how severe it is, in a word this reader knows? "To be decided" is no such word."""
    return not GRADED.search(str(f.get("severity") or ""))


def audit(project, docs, au, got):
    """The answer to S-AUDIT: {answer, text, from, says, lines, fixed}."""
    path, F = project.doc("findings"), docs["findings"]
    ledger = next((x for x in docs["expected"] if x["path"] == path), None)
    rows = [(x, r) for x in au["lists"] if x["started"] for r in x["rows"] if r["state"] == "finding"]
    open_, taken = F["open"], F.get("accepted") or []
    grave, dim = [f for f in taken if _grave(f)], [f for f in taken if ungraded(f)]
    outside, good, reported = _outside(got, project)
    done, own, answered, missing = _own(au)
    book = lambda f, what: origin.line(path, f["line"], f"{f['id']}: {what}")
    lines = [book(f, "open") for f in open_[:12]] + [origin.line(x["file"], 1, f"{r['id']}: the verdict is OPEN FINDING") for x, r in rows[:12]] + [book(f, "accepted, and in the code") for f in taken[:12]]
    # what the ledger keeps is said with every answer: a finding that stays in the code is never passed over
    kept = "" if not taken else f" {_n(len(taken), 'finding is', 'findings are')} accepted and still in the code: {_some([_named(f) for f in taken], 6)}."

    def answer(kind, text, more=(), fixed=""):
        proof = origin.proved(text, [x for x in lines + list(more) if x] or [origin.line(path, 0, "it does not exist")], "folder")
        return dict(proof, answer=kind, text=text, fixed=fixed)

    if open_ or rows:
        said = [f"{_n(len(open_), 'finding is', 'findings are')} open in `{path}`: {_some([_named(f) for f in open_], 4)}."] if open_ else []
        if rows:
            said.append(f"{_n(len(rows), 'row', 'rows')} of the project’s own audit {'says' if len(rows) == 1 else 'say'} `OPEN FINDING`: " + _some([f"{r['id']} in `{x['file']}`" for x, r in rows], 4) + ".")
        return answer("no" if any(_grave(f) for f in open_) else "partly", " ".join(said) + kept, reported,
                      "a finding is open. The code is changed until the finding is gone, and then its line in the ledger says so")
    if F.get("unread"):
        x = F["unread"][0]
        return answer("unknown", f"`{path}` holds {_n(len(F['unread']), 'entry', 'entries')} under “Open” without an id of a finding (“{files.clean(x['title'], 100)}”, line {x['line']}), so whether a finding is open is not decided.{kept}",
                      [origin.line(path, y["line"], f"an entry without an id: {files.clean(y['title'], 100)}") for y in F["unread"][:6]] + reported, "the ledger holds an entry whose state cannot be read. Its heading gets an id and a state first")
    if grave or dim:
        why = f"{'A finding' if len(grave or dim) == 1 else 'Findings'} {'of critical or high severity' if grave else 'whose line does not say how severe it is' if len(dim) == 1 else 'whose lines do not say how severe they are'} " \
              f"{'was' if len(grave or dim) == 1 else 'were'} accepted and not fixed: {_some([_named(f) for f in grave or dim], 4)}."
        rest = [f for f in taken if f not in (grave or dim)]
        return answer("partly", f"No finding is open in `{path}`. {why}" + (f" Also accepted: {_some([_named(f) for f in rest], 4)}." if rest else "") + f" {own} {outside}", answered + reported,
                      "a finding of critical or high severity was accepted, and it is still in the code" if grave else "an accepted finding does not say how severe it is. Its severity is written in its line of the ledger first")
    if not ledger or not ledger["exists"] or ledger["placeholders"] or not (F.get("said") or F["closed"] or taken):
        what = "does not exist" if not ledger or not ledger["exists"] else "still holds the blanks of its template" if ledger["placeholders"] else "holds no finding, and no sentence that says that none is open"
        return answer("unknown", f"No audit is recorded: `{path}` {what}. An empty list says nothing about the code.{kept} {outside}", [origin.line(path, 1 if ledger and ledger["exists"] else 0, what)] + answered + reported)
    lines.insert(0, origin.line(path, 1, f"no finding is open; {_n(len(F['closed']), 'is', 'are')} closed"))
    text = f"No finding is open in `{path}`.{kept}"
    if done or good:
        return answer("yes", f"{text} {own} {outside}" if done else f"{text} {outside} {own}", answered + reported if done else reported + answered)
    return answer("partly", f"{text} {own} {outside}", answered + reported)


def run(project, docs, au):
    """{"audit": the answer to S-AUDIT, "facts": what it was made from}. Nothing is asked of a network, and nothing is written."""
    tree = files.Tree(project)
    places = published(tree, remotes(tree))
    got = reports.find(tree, [x[0] for x in places], reports.own_names(project))
    _seen(tree, got)
    return {"audit": audit(project, docs, au, got), "facts": {"source": places[0][0] if places else "", "reports": got["reports"], "own": got["own"], "lists": got["lists"], "unplaced": got["unplaced"]}}


def _seen(tree, got):
    """What the answer rests on besides the project's Markdown (`docs.stamp`): a report that comes or goes, and the repository's address."""
    _SEEN[tree.project.root] = tree.dirs + [os.path.join(tree.top, ".git", "config")] + [tree.path(n) for n in sorted({x["file"] for x in got["reports"] + got["unplaced"]} | {"package.json"})]


def stamp(project):
    """Changes when a file the answer rests on changes, or when a file comes or goes in a folder that was looked at. The
    first call reads the folder once, so that the stamp is the same before a reading of the project and after it."""
    if project.root not in _SEEN:
        tree = files.Tree(project)
        _seen(tree, reports.find(tree, [x[0] for x in published(tree, remotes(tree))], reports.own_names(project)))
    return files.stamp_of(_SEEN.get(project.root, []))
