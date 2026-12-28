"""The facts that are in the project's folder and not in its contracts, read so that nobody is asked for them.

Five questions of the CROPS page have their answer, or most of it, in a file:

  O-PARTS   is every part a user needs published?          C-SITE   can people do without a website, an indexer, a server?
  O-PUBLIC  is the source public, and the live code verified against it?
  S-AGE     how long has the deployed code run?            S-AUDIT  did somebody who did not write it audit it?

`run(project)` answers each from what `parts` (the parts outside the contracts), `deploys` (the deploy records) and
`reports` (the audit reports) read, and says with it which file each word comes from. The answers are those of `crops.py`
(`yes`, `partly`, `no`, `unknown`), and this one never says `yes`: a file can show that a report exists, and not that every
finding in it was closed; that a remote is named, and not that anybody can open it. Where a person still has something to
say, `confirm` holds the whole sentence, filled in, and the place in `.forkproof/dependencies.json` it is kept at. They
confirm one line, or correct it, and write nothing from nothing.

"None in this folder" is a statement about the folder. It is never turned into "there is none", and a file that could not
be read is said as that.
"""
import datetime
import json
import os
import re

import deploys
import files
import origin
import parts
import reports

KNOWLEDGE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "knowledge")
FILE = ".forkproof/dependencies.json"
BLANK = re.compile(r"\b(ADDRESS-OF-THE-REPOSITORY|ADDRESS-OF-ITS-SOURCE|ADDRESS-OF-THE-CONTRACT|ADDRESS-OF-THE-REPORT|NAME-OF-THE-CHAIN|NAME-OF-THE-AUDITOR|THE-COMMIT|YYYY-MM-DD)\b")
_SEEN = {}                                                          # root -> the files and folders the last reading looked at, for `stamp`


def _n(n, one, many=None):
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def _join(xs, last=" and "):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + last + xs[-1] if xs else ""


def _some(xs, most=4):
    return _join(xs) if len(xs) <= most else ", ".join(xs[:most]) + f" and {len(xs) - most} more"


def confirm(key, value, says, needs="", other=None):
    """The one line a person confirms: the sentence, where it is kept, what it is kept as, and what they must know to say
    it. `blank`: the words in it that only they can fill in; `merge` refuses a line that still holds one."""
    out = {"key": key, "value": value, "says": says, "blank": sorted(set(BLANK.findall(json.dumps(value)))), "needs": needs}
    if other:
        out["or"] = other
    return out


def answer(kind, text, lines, ask, line=None, broken=None):
    """One answer for the page. `ask`: does a person still have to say something? `broken`: the file that could not be read,
    when the answer hangs on it: nothing is decided then."""
    made = dict(origin.stuck(broken[0], 1, broken[1]), **{"from": "folder"}) if broken else origin.proved(text, lines, "folder")
    return dict(made, answer=kind, text=text, says=text, lines=[x for x in lines if x], ask=ask, confirm=line)


def _limits():
    with open(os.path.join(KNOWLEDGE, "crops.json"), encoding="utf-8") as fh:
        return json.load(fh)["limits"]


# ── the repository's address ──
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


def _published(tree, found):
    """[(address, what says so, a line)] of the places the folder names as the home of its source."""
    out = [(r["url"], f"the git remote `{r['name']}`", origin.line(r["file"], r["line"], f"the remote `{r['name']}` is {r['url']}")) for r in found if r["url"]]
    data, text = tree.json("package.json") if "package.json" in tree.files else (None, None)
    if isinstance(data, dict):
        named = data.get("repository")
        named = named.get("url") if isinstance(named, dict) else named
        url = _address(re.sub(r"^git\+", "", named))[0] if isinstance(named, str) and "://" in named else \
            f"https://github.com/{named}" if isinstance(named, str) and re.match(r"^[\w.\-]+/[\w.\-]+$", named) else ""
        if url and url.lower() not in [x[0].lower() for x in out]:
            out.append((url, "`package.json`", origin.line("package.json", files.line_of(text, '"repository"'), f"`package.json` names the repository {url}")))
    return out


# ── the five answers ──
def _sign(p):
    s = p["signs"][0]
    return f"`{s['file']}` " + (s["says"] if re.match(r"^(names|on a schedule)", s["says"]) else f"({s['says']})")


def _parts(tree, seen, stuck):
    """The answers to O-PARTS and C-SITE."""
    held, homes, aside = seen["parts"], seen["home"], seen["aside"]                 # those of the project's folder come first
    inside, around = [p for p in held if not p["outside"]], [p for p in held if p["outside"]]
    sites = [p for p in held if p["kind"] == parts.WEBSITE]
    # a home page is one of the websites found when a file of that website names its address; otherwise nothing here says so
    far = [h for h in homes if not any(re.sub(r"^https?://(www\.)?", "", h["url"]).split("/")[0] in (tree.text(s["file"]) or "") for p in sites for s in p["signs"])]
    lines = [origin.line(s["file"], s["line"], p["title"] + (" outside the project’s folder, in the same repository" if p["outside"] else "") + f": {s['says']}") for p in held for s in p["signs"][:3]]
    lines += [origin.line(h["file"], h["line"], f"a link to {h['url']}" + (", which it calls a website or an app" if h["sure"] else ", in its opening lines")) for h in homes]
    lines += [origin.line(x["file"], x["line"], x["says"] + ": not counted") for x in aside[:6]]
    lines.append(origin.line("", 0, f"looked through {_n(len(tree.files), 'file')}" + (f" and {len(tree.around):,} more of the repository around the folder" if tree.around else "") + ": libraries, build output, the folders of AI skills and hidden folders other than `.github` and `.circleci` were left out"))
    lines += [origin.line(f, 1, f"not read: {why}") for f, why in stuck[:6]]
    text, more = [], f"the folder holds more than {files.MOST:,} files, and the rest was not looked at"
    if not tree.whole:
        lines.append(origin.line("", 0, more))
    if inside:
        text.append("Found in this folder: " + _some([f"{p['title']}, {_sign(p)}" for p in inside]) + ".")
    elif stuck or not tree.whole:
        text.append("None was found in what could be read of this folder.")
    else:
        text.append(f"None in this folder{', apart from what is named below as not counted' if aside else ''}: no {', no '.join(parts.LOOKED)}.")
    if stuck:
        text.append(f"Not read: {_some([f'`{f}` ({why})' for f, why in stuck], 3)}.")
    if not tree.whole:
        text.append(more[0].upper() + more[1:] + ".")
    if around:
        text.append("Outside this folder, in the same repository: " + _some([f"{p['title']}, {_sign(p)}" for p in around], 3) + ".")
    if homes:
        text.append(f"The folder’s own pages name {_join([h['url'] + ' (`' + h['file'] + '`, line ' + str(h['line']) + ')' for h in homes])}.")
        if far:
            text.append(f"If {'that is' if len(far) == 1 else 'those are'} the app’s, no file here says that its source is in this repository.")
    if aside:
        text.append(f"Not counted: {_some([x['says'] for x in aside], 2)}.")
    text.append("A part can also live in another repository, which this folder cannot show.")
    said = " ".join(text)
    broken = stuck[0] if stuck and not inside else ("", more) if not tree.whole and not inside else None

    # what a person confirms: the list of the parts, as `depend.py` reads it, and whether a user can do without them
    listed = [{"kind": p["kind"], "name": (p["title"][0].upper() + p["title"][1:]) + f" ({p['where'] if p['where'] != '.' else 'at the root'})", "what": _sign(p).replace("`", ""), "used": []} for p in held]
    listed += [{"kind": parts.WEBSITE, "name": f"The website {h['url']}", "what": f"Named in {h['file']}, line {h['line']}. No file here says that its source is in this repository.", "used": []} for h in far]
    if not listed:
        alone = confirm("complete", True, "The app is its contracts alone: it has no website, no indexer, no server and no bot, here or in any other repository.",
                        "that no such part exists anywhere, not only in this folder")
        return answer("unknown", said, lines, True, alone, broken), answer("unknown", said + " This reader found nothing that says that a user needs one.", lines, True, alone, broken)
    names = _join([x["name"][0].lower() + x["name"][1:] for x in listed])
    without = lambda required: {"dependencies": [dict(x, required=required) for x in listed], "complete": True}
    site = confirm("", without(True), f"A user needs {names}. The app has no other part outside its contracts.", "whether a person can do everything with the contracts alone, by calls that are written down",
                   {"says": f"A user can do without {names}: every call a user needs can be made on the contracts directly, and how is written down. The app has no other part outside its contracts.", "value": without(False), "blank": []})
    here = _join(["the contracts"] + [f"{p['title']} ({p['signs'][0]['file']})" for p in held])
    whole = lambda why: {"says": why, "value": {"answer": "yes", "why": why}, "blank": sorted(set(BLANK.findall(why)))}
    if far:
        urls = _join([h["url"] for h in far])
        kept = f"The source of {urls} is in this repository, and so is every other part: {here}." if sites else f"The source of {urls} is published at ADDRESS-OF-ITS-SOURCE. Every other part is in this repository: {here}."
        why = f"The source of {urls}, a part of the app, is not published. In this repository: {here}."
        part = confirm("crops.O-PARTS", {"answer": "partly", "why": why}, why, "whether that is a part of the app, and where its source is published", whole(kept))
    else:
        why = f"The source of every part of the app is in this repository: {here}."
        part = confirm("crops.O-PARTS", {"answer": "yes", "why": why}, why, "that no part lives in another repository, and that this one is public")
    return answer("unknown", said, lines, True, part, broken), answer("unknown", said + " Whether a user can do without them is for a person to say.", lines, True, site, broken)


def _place(r):
    """Where one contract stands, in words: `Vault` at 0x… on Ethereum."""
    return f"`{r['contract'] or 'a contract the record does not name'}` at {r['address']} on {r['network']}"


def _records(rec):
    """The lines of the deploy records: each contract with its first and last day, then what is no live contract and why."""
    lines = []
    for c, net, first, last, n, r in rec.spans():
        days = f", {first}" if first and first == last else f", first {first}, last {last}" if first else f", in block {r['block']:,}; the record holds no day" if r["block"] else "; the record holds no day"
        lines.append(origin.line(r["file"], r["line"], f"{r['how']}: {_place(r)}{days}" + (f" ({n} addresses; this is the newest)" if n > 1 else "") + (f", from commit {r['commit'][:12]}" if r["commit"] else "")))
    for r in [r for r in rec.all if not (r["live"] and r["mine"])][:10]:
        lines.append(origin.line(r["file"], r["line"], f"{r['how']}: {_place(r)}" + (f", {r['day']}" if r["day"] else "") + ". Not counted: " + (r["why"] or "it is no contract of the project’s source")))
    return lines + [origin.line(f, 1, f"could not be read: {why}") for f, why in rec.broken[:6]]


CHECKED = "The code at ADDRESS-OF-THE-CONTRACT on NAME-OF-THE-CHAIN is verified against it on a public explorer."
NONE = "no `broadcast/`, no `deployments/` and no `ignition/deployments/` with a contract in it"


def _public(tree, found, places, rec):
    lines = [x[2] for x in places] + [origin.line(r["file"], r["line"], f"the remote `{r['name']}`: {r['why']}") for r in found if not r["url"]]
    live, url = rec.live(), places[0][0] if places else ""
    where = f"By {places[0][1]}, the source is kept at {url}." if places else \
        f"The git remote names no address to publish: {found[0]['why']}." if found else "This folder does not say where its source is published: it has no git remote and no `package.json` that names a repository."
    where += " Whether anybody can open that address is not in the folder." if places else ""
    source = f"The source is public at {url or 'ADDRESS-OF-THE-REPOSITORY'}."
    if live:
        spans = rec.spans()
        newest = [r for *_, r in spans]
        text = f"{where} By its deploy records, {_some([_place(r) for r in newest], 3)}. Whether the code there is verified against this source cannot be told from these records."
        at = _some([f"{r['contract']} at {r['address']} on {r['network']}" for r in newest], 6)
        line = confirm("crops.O-PUBLIC", {"answer": "yes", "why": f"{source} The deployed code is verified against it on a public explorer: {at}."}, f"{source} The deployed code is verified against it on a public explorer: {at}.",
                       "that the address opens for everybody, and that an explorer or Sourcify shows each contract as verified. `check_deployed.py` of the skill compares the code itself: "
                       f"`check_deployed.py . --rpc URL --address {newest[0]['address']} --contract {newest[0]['contract']}`")
        return answer("unknown", text, lines + _records(rec), True, line)
    told = rec.said
    if rec.broken or told or any(r["live"] for r in rec.all):
        why = "The deploy records could not all be read" if rec.broken else f"The README says: “{told[0]['says']}”" if told else "The deploy records name no contract of the project’s source"
        text = f"{where} {why}, so the address of the live code is not known here."
        line = confirm("crops.O-PUBLIC", {"answer": "yes", "why": f"{source} {CHECKED}"}, f"{source} {CHECKED}", "the address the app runs at, and that an explorer shows it as verified")
        lines += [origin.line(x["file"], x["line"], x["says"]) for x in told[:3]] + _records(rec)
        return answer("unknown", text, lines, True, line, rec.broken[0] if rec.broken else None)
    text = f"{where} No deploy record is in this folder ({NONE}), so it shows no live code to compare with this source." if not rec.all else f"{where} The deploy records put no contract on a main network, so they show no live code to compare with this source."
    lines += _records(rec) or [origin.line("", 0, f"no deploy record: {NONE}")]
    line = confirm("crops.O-PUBLIC", {"answer": "yes", "why": f"{source} The app is not live yet, so there is no deployed code to verify."}, f"{source} The app is not live yet, so there is no deployed code to verify.", "that the address opens for everybody, and that nothing is live",
                   {"says": f"{source} {CHECKED}", "value": {"answer": "yes", "why": f"{source} {CHECKED}"}, "blank": sorted(set(BLANK.findall(f"{source} {CHECKED}")))})
    return answer("unknown", text, lines, True, line)


def _age(rec):
    limits, spans, lines, told = _limits(), rec.spans(), _records(rec), rec.said
    blank = confirm("crops.S-AGE", {"since": "YYYY-MM-DD", "why": "ADDRESS-OF-THE-CONTRACT on NAME-OF-THE-CHAIN, live since that day and unchanged."}, "Live since YYYY-MM-DD: ADDRESS-OF-THE-CONTRACT on NAME-OF-THE-CHAIN, unchanged since.",
                    "the day the code went live, or of its last critical change")
    if spans:
        days = [last for _, _, _, last, _, _ in spans]
        shown = _some([f"`{c}` on {net}" + (f" since {first}" if first and first == last else f", first {first} and last {last}" if first else "") for c, net, first, last, _, _ in spans], 4)
        at = max(spans, key=lambda s: s[3])[5]
        if not all(days):
            text = f"By its deploy records it is live: {shown}. A record names no day" + (f" (it stands in block {at['block']:,})" if at["block"] and not at["day"] else "") + "."
            line = confirm("crops.S-AGE", {"since": "YYYY-MM-DD", "why": f"{at['contract']} at {at['address']} on {at['network']}, live since that day and unchanged."}, f"{at['contract']} at {at['address']} on {at['network']}: live since YYYY-MM-DD and unchanged.",
                           "the day of that block, which an explorer shows, or of the last critical change")
            return answer("unknown", text, lines, True, line)
        newest = max(days)
        age = (datetime.date.today() - datetime.date.fromisoformat(newest)).days
        text = f"By its deploy records: {shown}. That is {_n(max(age, 0), 'day')}" + (", counted from the newest" if len(set(days)) > 1 or len(spans) > 1 or spans[0][4] > 1 else "") + "."
        if age < limits["aged_days"]:
            return answer("no" if age < limits["young_days"] else "partly", f"{text} The question asks for about a year with no critical change.", lines, False)
        line = confirm("crops.S-AGE", {"since": newest, "why": f"{at['contract']} at {at['address']} on {at['network']}, by {at['file']}, with no critical change since."},
                       f"No critical change since {newest}: {at['contract']} at {at['address']} on {at['network']}.", "that nothing critical changed since that day: no other version took its place, and no proxy was pointed at other code")
        return answer("unknown", f"{text} Whether something critical changed since is not in the records.", lines, True, line)
    if rec.broken:
        return answer("unknown", f"A deploy record is in this folder and could not be read: {_some([f'`{f}` ({why})' for f, why in rec.broken], 3)}. Whether the app is live is not known from here.", lines, True, blank, rec.broken[0])
    if any(r["live"] for r in rec.all):
        others = _some([_place(r) for r in rec.all if r["live"]], 3)
        return answer("unknown", f"The deploy records put a contract on a main network, and none of them is a contract of the project’s source by its name: {others}.", lines, True, blank)
    if told:
        lines = [origin.line(x["file"], x["line"], x["says"]) for x in told[:4]] + lines + ([] if rec.all else [origin.line("", 0, f"no deploy record: {NONE}")])
        return answer("unknown", f"The README says: “{told[0]['says']}” (`{told[0]['file']}`, line {told[0]['line']}). No deploy record in this folder says since which day.", lines, True, blank)
    if rec.all:
        why = {}
        for r in rec.all:
            why.setdefault(r["why"], []).append(_place(r))
        held = "; ".join(f"{_some(places, 2)} ({w})" for w, places in list(why.items())[:3]) + (f"; and {len(why) - 3} more reasons" if len(why) > 3 else "")
        return answer("unknown", f"Not live on a main network, as far as this folder’s deploy records show. They hold {held}.", lines, False, blank)
    dry = f" {_n(rec.rehearsals, 'run')} of a deploy script only rehearsed, and sent nothing." if rec.rehearsals else ""
    says = f"and the README says: “{rec.denied[0]['says']}” (`{rec.denied[0]['file']}`, line {rec.denied[0]['line']})" if rec.denied else "and no line that says that it is deployed was found in a README"
    return answer("unknown", f"This folder holds no record of a deployment ({NONE}), {says}. Forkproof counts the app as not deployed yet.{dry} The security rating waits for the code to run on a chain. "
                  "A deployment made from another folder leaves nothing here: write its day if there was one.", [origin.line(x["file"], x["line"], x["says"]) for x in rec.denied[:2]] + [origin.line("", 0, f"no deploy record: {NONE}")], False, blank)


def _report(r):
    who = _join(r["who"]) if r["sure"] else f"“{r['who'][0]}”, a word of its file name that is no firm Forkproof knows"
    at = f", at commit {r['commit'][:12]}" if r["commit"] else ""
    ties = {"links": "It links to this repository", "name": "It carries the project’s name", "elsewhere": f"It links to other repositories: {_some(['`' + files.clean(x, 80) + '`' for x in r['repos']], 3)}", "": "Nothing in it that can be read here ties it to a repository"}[r["here"]]
    return f"{who}, by {r['whoFrom']}" + (f"; {r['when']}, by {r['whenFrom']}" if r["when"] else "; no day found") + f"{at}. {ties}" + (". The file is encrypted: only its name could be read" if r["locked"] else "") + (". Its pages carry the word DRAFT" if r["draft"] else "")


def _audit(tree, got):
    found, lines = got["reports"], [origin.line(r["file"], 1, _report(r)) for r in got["reports"][:20]]
    lines += [origin.line(x["file"], 1, f"not counted: {x['why']}") for x in got["unplaced"][:6]]
    asks = "that every finding is closed, and that nothing critical changed after the commit that was read last"
    if not found:
        text = "No audit report was found in this folder: no document that says that somebody outside the project read the code."
        if got["own"]:
            text += f" The project’s own audit documents ({_n(len(got['own']), 'file')}) are no report." + (f" {_n(len(got['lists']), 'of them holds', 'of them hold')} the public questions of an audit firm: that is no review by the firm." if got["lists"] else "")
        if got["unplaced"]:
            text += f" {_some(['`' + x['file'] + '`' for x in got['unplaced']], 3)} {'was' if len(got['unplaced']) == 1 else 'were'} not counted."
        text += " A report can also be kept elsewhere."
        lines += [origin.line(x, 1, "one of the project’s own documents") for x in got["own"][:4]] or [origin.line("", 0, f"looked at the names of {_n(len(tree.files), 'file')}, and at the documents of every folder called `audits`, `audit`, `security` and the like")]
        line = confirm("crops.S-AUDIT", {"answer": "no", "why": "Nobody outside the project has audited the code yet."}, "Nobody outside the project has audited the code yet.", "whether a report is kept somewhere else",
                       {"says": "NAME-OF-THE-AUDITOR audited it at commit THE-COMMIT, the report is at ADDRESS-OF-THE-REPORT, and every finding is closed.",
                        "value": {"answer": "yes", "why": "NAME-OF-THE-AUDITOR audited it at commit THE-COMMIT, the report is at ADDRESS-OF-THE-REPORT, and every finding is closed."}, "blank": ["ADDRESS-OF-THE-REPORT", "NAME-OF-THE-AUDITOR", "THE-COMMIT"]})
        return answer("unknown", text, lines, True, line)
    count = {}
    for r in found:
        for w in r["who"]:
            count[w if r["sure"] else f"“{w}”"] = count.get(w if r["sure"] else f"“{w}”", 0) + 1
    days = [r["when"] for r in found if r["when"]]
    one = len(found) == 1
    named = _some([w + (f" ({n})" if n > 1 else "") for w, n in sorted(count.items(), key=lambda x: (-x[1], x[0]))], 7)
    when = f", {days[0]}" if one and days else f", from {min(days)} to {max(days)}" if days else ""
    text = [f"{_n(len(found), 'audit report')} {'is' if one else 'are'} in this folder (`{os.path.dirname(found[0]['file']) or '.'}/`), by {'its' if one else 'their'} file {'name' if one else 'names'} and words from {named}{when}."]
    here, name, far, none = ([r for r in found if r["here"] == k] for k in ("links", "name", "elsewhere", ""))
    if here:
        text.append(f"{_n(len(here), 'links', 'link')} to this repository: " + _some([f"`{os.path.basename(r['file'])}`" + (f" at commit {r['commit'][:7]}" if r["commit"] else "") for r in here], 3) + ".")
    if name:
        text.append(f"{_n(len(name), 'carries', 'carry')} the project’s name and {'links' if len(name) == 1 else 'link'} to no repository that can be read here: " + _some([f"`{os.path.basename(r['file'])}`" for r in name], 3) + ".")
    if far:
        text.append(f"{_n(len(far), 'links', 'link')} to other repositories only.")
    if none and len(found) > 1:
        text.append(f"{_n(len(none), 'names', 'name')} no repository that can be read here.")
    text.append("Whether one covers the code of today, and whether every finding in it is closed, is not in the files’ names, links or first pages.")
    tied = [r for r in here + name if r["sure"]]
    best = sorted([r for r in here if r["sure"]] or tied or [r for r in none], key=lambda r: r["when"])[-3:]
    if best:
        by = _join([f"{_join(r['who'])} ({r['file']}" + (f", {r['when']}" if r["when"] else "") + (f", commit {r['commit'][:12]}" if r["commit"] else "") + ")" for r in best])
        says = f"Audited by {by}. Every finding is closed, and nothing critical changed after {'that review' if len(best) == 1 else 'the last of them'}."
        line = confirm("crops.S-AUDIT", {"answer": "yes", "why": says}, says, asks)
    else:
        line = confirm("crops.S-AUDIT", {"answer": "partly", "why": "The reports in the folder are about other repositories: which part of this code they cover is not written down."}, "The reports in the folder are about other repositories: which part of this code they cover is not written down.", asks)
    return answer("partly" if tied else "unknown", " ".join(text), lines, True, line)


def run(project):
    """{"answers": {id: answer}, "facts": {...}}: the five answers, and what they were made from. Nothing is run or asked of a
    network, and nothing is written."""
    tree = files.Tree(project)
    seen = parts.find(tree)
    stuck = list(tree.unread)
    found = remotes(tree)
    places = _published(tree, found)
    rec = deploys.Records(tree)
    got = reports.find(tree, [x[0] for x in places], rec.mine)
    part, site = _parts(tree, seen, stuck)
    _SEEN[project.root] = tree.dirs + rec.dirs + [os.path.join(tree.top, ".git", "config")] + [tree.path(n) for n in _told(seen, rec, got)]
    return {"answers": {"O-PARTS": part, "C-SITE": site, "O-PUBLIC": _public(tree, found, places, rec), "S-AGE": _age(rec), "S-AUDIT": _audit(tree, got)},
            "facts": {"parts": seen["parts"], "aside": seen["aside"], "home": seen["home"], "remotes": found, "source": places[0][0] if places else "",
                      "deploys": rec.all[:80], "records": rec.read, "broken": [{"file": f, "why": w} for f, w in rec.broken], "rehearsals": rec.rehearsals, "said": rec.said,
                      "reports": got["reports"], "own": got["own"], "lists": got["lists"], "unplaced": got["unplaced"], "files": len(tree.files), "whole": tree.whole}}


def _told(seen, rec, got):
    """The files the answers rest on: a change of one of them changes an answer."""
    return sorted({s["file"] for p in seen["parts"] for s in p["signs"]} | {x["file"] for x in seen["aside"] + seen["home"] + rec.said + got["reports"] + got["unplaced"]} | set(rec.read) | {f for f, _ in rec.broken}
                  | {"README.md", "package.json", ".gitmodules"})


def stamp(project):
    """Changes when a file the answers rest on changes, or when a file comes or goes in a folder that was looked at. The
    first call reads the folder once, so that the stamp is the same before a reading of the project and after it."""
    if project.root not in _SEEN:
        run(project)
    return files.stamp_of(_SEEN.get(project.root, []))


def holds_reports(project):
    """Does the folder hold an audit report of somebody outside the project? Its own audit documents and the lists of firms'
    public questions are none."""
    tree = files.Tree(project)
    return bool(reports.find(tree, [x[0] for x in _published(tree, remotes(tree))], deploys.own_names(project))["reports"])


def undeclared(facts, declared):
    """The parts the folder holds that the builder's own list leaves out: [part]. A builder who says that the app has no part
    outside its contracts, beside a folder with a website in it, is told so. `declared`: `depend`'s list of them."""
    kinds = {d.get("kind") for d in declared or []}
    return [p for p in facts["parts"] if not p["outside"] and p["kind"] not in kinds]


def merge(told, line, other=False):
    """What `.forkproof/dependencies.json` holds once a person confirmed a line (`other`: the second wording of it). Nothing
    is written here. A line that still has a blank in it is refused: nobody has said it yet."""
    value = line["or"]["value"] if other else line["value"]
    if BLANK.search(json.dumps(value)):
        raise ValueError(f"fill in {', '.join(sorted(set(BLANK.findall(json.dumps(value)))))} first")
    out = json.loads(json.dumps(told)) if isinstance(told, dict) else {}
    if not line["key"]:                                             # the list of the parts, and that it is whole
        names = {d.get("name") for d in value["dependencies"]}
        out["dependencies"] = [d for d in out.get("dependencies") or [] if not (isinstance(d, dict) and d.get("name") in names)] + value["dependencies"]
        out["complete"] = value["complete"]
    elif line["key"].startswith("crops."):
        out["crops"] = dict(out.get("crops") if isinstance(out.get("crops"), dict) else {}, **{line["key"][6:]: value})
    else:
        out[line["key"]] = value
    return out
