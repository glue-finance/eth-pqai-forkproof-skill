"""The CROPS level of an app: how many of censorship resistance, open source, privacy and security hold, from 0 to 4.

Each of the four is rated the way ETHBEAT's CROPS guide rates it (https://ethbeat.org/crops): good, medium, bad, not
reviewed, and for privacy also fully transparent, when the app claims no privacy and everything it does is public. The
level is the number of properties rated good. knowledge/crops.json holds the questions, what an answer makes of its
property, and how to raise each one.

Every question is about the source code of the project's own contracts, and is answered from facts the other parts of the app
already read: who may call what and what a way out needs (`depend`), the audit checks, the tests, the documents and the
roadmap. The answer is `yes`, `partly`, `no`, or `unknown` when the scan could not decide. A property is as good as its
worst answer, and a question marked `counts: false` is shown and changes nothing.

A scan reads names and shapes: it can say that a list called `allowlist` is read, not what the list is for. Those questions
are `judged`: the AI that runs the skill reads the code and writes the answer, with its reason and the lines it read, in
`.forkproof/dependencies.json` under `crops`. The page asks nobody. Such an answer never covers what the code shows:

  the scan says `unknown`      the written answer is taken; a `yes` about the code names the lines that were read, as below
  it is the same, or lower     it is taken
  the scan says `partly`       a `yes` is taken when it names the lines that were read, and each is in the project
  the scan says `no`           a better answer never counts: the answer changes when the code does. The one exception is a
                               delay in front of every upgrade (`days`), with the lines of the project that show what enforces it
  `S-AUDIT`                    the ledger and the reports of the folder answer it. A written `yes` counts for one thing only, a report by
                               somebody outside the project that the reader does not see: it names the file or the web address

Open source is first of all whether people can read the code: `O-REPO`, from what `scripts/check_public.py` saw at the
repository (`public.py`). A licence that converts into an open source one on a date it names is taken as fine for a repository
that is open and complete; ETHBEAT's guide counts it only from that day, and the answer says so.

One that is not taken stays beside the scan's as `other`, with the reason, and the page shows both. This is the app's own
reading, never a review by ETHBEAT, and the page says so.
"""
import json
import os
import re

import answered
import compiler
import depend
import files
import firmlists
import folder
import loss
import open_to
import origin
import powers
import public
import publishes
import scripted
import whole

HERE = os.path.dirname(os.path.abspath(__file__))
KNOWLEDGE = os.path.join(os.path.dirname(HERE), "knowledge")

# the licences the Open Source Initiative approved, by their SPDX names, among those a contract is likely to carry
OPEN = re.compile(r"^(MIT(-0)?|Apache-2\.0|BSD-[123]-Clause|0BSD|ISC|MPL-2\.0|(A|L)?GPL-[23]\.\d(-only|-or-later)?|Unlicense|"
                  r"EUPL-1\.\d|Zlib|BSL-1\.0)$", re.I)
CLOSED = re.compile(r"^(UNLICENSED|proprietary|all rights reserved|none)$", re.I)       # nobody else may use the file at all
# the opening words of a licence text: (what it is called, is it open source)
CONVERTS = "Business Source License"                     # it names the day it turns into an open source licence, four years at the most
TEXTS = [("Business Source License", re.compile(r"business source licen[sc]e", re.I), False),
         ("a licence with the Commons Clause", re.compile(r"commons clause", re.I), False),
         ("a PolyForm licence", re.compile(r"polyform", re.I), False), ("SSPL", re.compile(r"server side public licen[sc]e", re.I), False),
         ("Elastic License", re.compile(r"elastic licen[sc]e", re.I), False),
         ("AGPL", re.compile(r"gnu affero general public licen[sc]e", re.I), True), ("LGPL", re.compile(r"gnu lesser general public licen[sc]e", re.I), True),
         ("GPL", re.compile(r"gnu general public licen[sc]e", re.I), True), ("Apache-2.0", re.compile(r"apache licen[sc]e", re.I), True),
         ("MPL-2.0", re.compile(r"mozilla public licen[sc]e", re.I), True), ("MIT", re.compile(r"mit licen[sc]e|permission is hereby granted, free of charge", re.I), True),
         ("BSD", re.compile(r"redistribution and use in source and binary forms", re.I), True), ("ISC", re.compile(r"isc licen[sc]e", re.I), True),
         ("Unlicense", re.compile(r"free and unencumbered software", re.I), True), ("CC0", re.compile(r"cc0 1\.0|creative commons zero", re.I), False)]
VIEWKEY = re.compile(r"view(ing)?_?key|audit(or)?_?key|(un)?mask_?key|deanon|decrypt(or|ion)_?key|compliance_?key", re.I)
NO_MIDDLEMAN = {"press"}
# the questions an older file can hold an answer for, about parts outside the contracts or about code that is deployed. The
# page asks them no more: the answer is read over, and nothing is said about it
RETIRED = {"C-SITE", "O-PARTS", "P-THIRD", "O-PUBLIC", "S-AGE"}
# the questions whose `no` says only that nothing was found: the scan looks for the names of a privacy feature, and for a limit
# in the code. A thing it did not see can be there, so a better answer counts when it names the lines that were read
NOT_SEEN = {"P-HIDE", "S-LOSS"}
# the questions no line of a contract can answer: what a person gets who chooses nothing, what the project publishes about its
# users, and an audit, which has a rule of its own
NO_LINE = {"P-DEFAULT", "P-SET", "S-AUDIT"}
RANK = {"no": 0, "partly": 1, "yes": 2}


# who answers a question when nothing says otherwise: the code. These are read from a file of the project
FROM = {"O-LICENCE": "folder", "O-REPO": "folder", "S-AUDIT": "folder", "S-FORKS": "folder"}


def load():
    with open(os.path.join(KNOWLEDGE, "crops.json"), encoding="utf-8") as fh:
        return json.load(fh)


def _n(n, one, many=None):
    return f"{n} {one if n == 1 else many or one + 's'}"


def _reason(v):
    return len(str(v.get("why", "")).strip()) >= 12


def read_lines(project, told):
    """(the lines a written answer names, those that are not in the project), from `"src/Vault.sol:36"` or `{"file", "line",
    "says"}`, one or a list of them. Each line is {file, line, text, says}: `text` is what stands on it, `says` the writer's
    words about it. A line is in the project when its file is a plain file of the folder and something stands on that line."""
    out, wrong = [], []
    for x in told if isinstance(told, list) else [told] if told else []:
        says = ""
        if isinstance(x, dict):
            file, line, says = str(x.get("file") or ""), x.get("line"), files.clean(str(x.get("says") or ""), 300)
        else:
            m = re.match(r"^\s*`?(.+?):(\d+)(?:\s*[-–]\s*\d+)?`?\s*$", str(x))
            file, line = (m.group(1), int(m.group(2))) if m else (str(x), None)
        file = file.strip().replace("\\", "/")
        name = files.clean(f"{file}:{line}" if line is not None else file, 160)
        root = os.path.realpath(project.root)
        path = os.path.realpath(os.path.join(root, file))
        try:
            line = int(line) if not isinstance(line, bool) else 0
            hidden = files.SECRET.search(os.path.basename(path)) and not path.endswith(".sol")
            if not file or line < 1 or hidden or not path.startswith(root + os.sep) or not os.path.isfile(path):
                raise ValueError
            with open(path, "rb") as fh:
                raw = fh.read(8_000_000)
            if b"\0" in raw[:4000] or raw[:5] == b"%PDF-":              # a PDF has no lines: the document itself is named
                text = "" if line == 1 else None
            else:
                rows = raw.decode("utf-8", "replace").split("\n")
                text = rows[line - 1].strip()[:240] if line <= len(rows) and rows[line - 1].strip() else None
            if text is None:
                raise ValueError
        except (ValueError, TypeError, OSError):
            wrong.append(name)
            continue
        got = {"file": os.path.relpath(path, root).replace(os.sep, "/"), "line": line, "text": text}
        out.append(dict(got, says=says) if says else got)
    return out[:40], wrong[:12]


def _changing(n):
    return "1 function that changes state" if n == 1 else f"{n} functions that change state"


def _plain(signs, limit=3):
    out = [x["what"] + (f" ({x['file']}:{x['line']})" if x["fn"] is None else "") for x in signs]
    return "; ".join(out[:limit]) + (f"; and {len(out) - limit} more" if len(out) > limit else "")


def _list(names, limit=5):
    names = list(dict.fromkeys(names))
    return ", ".join(f"`{x}`" for x in names[:limit]) + (f" and {len(names) - limit} more" if len(names) > limit else "")


def privacy_features(index):
    """The privacy features the code shows, by the names and types they are built from. `strong`: it hides who or how
    much for good. The others hide a part, or for a time."""
    fns = [f for f in index["functions"].values() if f["where"] == "src"]
    decls = [d for d in index["decls"].values() if d["file"] in index["files"] and index["files"][d["file"]]["where"] == "src"]
    words = [(f["name"], f["short"], f["file"], f["line"]) for f in fns if f["name"]] \
        + [(d["name"], (d["contract"] + "." if d.get("contract") and d["contract"] != d["name"] else "") + d["name"], d["file"], d["line"]) for d in decls if d.get("name")]
    calls = [(q.get("to", ""), q.get("fn", ""), f["short"], f["file"], q["line"]) for f in fns for q in f["facts"] if q["k"] == "extcall"]
    named = lambda rx: [w[1:] for w in words if re.search(rx, w[0], re.I)]
    out = []

    def add(key, title, text, strong, places):
        seen, uniq = set(), []
        for short, file, line in places:
            if short not in seen:
                seen.add(short)
                uniq.append({"short": short, "file": file, "line": line})
        out.append({"id": key, "title": title, "text": text, "strong": strong, "places": uniq[:12]})

    nullifiers, notes = named(r"nullifier"), named(r"commitment|merkle|notes?root|shield")
    if nullifiers and notes:
        add("shielded", "A shielded set", "A withdrawal proves that it belongs to one of many deposits without naming which. It hides as well as the "
            "set is large: a set of three hides little.", True, nullifiers + notes)
    fhe = [(d["name"], d["file"], d["line"]) for d in decls if re.search(r"\b(e(xternalE|inE)?uint\d+|ebool|eaddress|externalEuint\d+|inEuint\d+)\b", d.get("type", ""))]
    fhe += [(s, f, n) for to, fn, s, f, n in calls if re.match(r"^(T?FHE)$", to)] + named(r"confidential(transfer|balance)|ERC7984")
    if fhe:
        add("encrypted", "Encrypted amounts", "The amounts are kept encrypted on the chain. Who acts stays public, and somebody holds the keys that can "
            "decrypt.", True, fhe)
    stealth = named(r"stealth|ERC5564|ERC6538")
    if stealth:
        add("stealth", "Stealth addresses", "A payment goes to a fresh address that only the payee can link to themselves. The payer and the amount "
            "stay public.", True, stealth)
    proofs = [(s, f, n) for to, fn, s, f, n in calls if re.match(r"^verify", fn, re.I) and re.search(r"verifier|groth16|plonk|honk|semaphore|snark|stark", to, re.I)
              and not re.search(r"sign|verifierproxy|merkle", to, re.I)]
    if proofs and not nullifiers:
        add("proof", "A zero-knowledge proof is checked", "It can show that a fact is true without showing the fact. Its public inputs "
            "are on the chain, and everybody can read them.", False, proofs)
    commits, reveals = named(r"^_?commit"), named(r"^_?reveal")
    if commits and reveals:
        add("commit", "Commit and reveal", "A choice stays hidden until the person reveals it. After the reveal everything is public.", False, commits + reveals)
    relayed = named(r"trustedForwarder|ERC2771|paymaster")
    if relayed:
        add("relayed", "Somebody else can send the transaction", "The person's own address needs no coin, so no payment for gas links it to another "
            "address of theirs. What they do stays public.", False, relayed)
    return out


STANDARD_EVENTS = {"Transfer", "Approval", "ApprovalForAll", "TransferSingle", "TransferBatch", "Deposit", "Withdraw", "OperatorSet"}
STANDARD_MAPS = {"balanceOf", "allowance", "ownerOf", "nonces", "isApprovedForAll", "getApproved", "isOperator"}


def published(index):
    """What the contracts write for everybody to read about an account: (events that name an account beside an amount,
    public lists kept by account, and those among the two that a token standard requires of a token: no builder can
    leave them out). An address the code treats as a contract (it calls it, or hands it on as a token) is no account:
    an event that carries only such addresses is not counted, nor is a list whose every key is one."""
    src = lambda d: d["file"] in index["files"] and index["files"][d["file"]]["where"] == "src"
    fns, contracts = index["functions"], index["contracts"]
    used = set()                                                # an event only a key can cause says nothing about a user
    for f in list(fns.values()):
        if f["where"] == "src" and f.get("entry") and f.get("mutating") and f.get("guard", {"open": True})["open"]:
            for x in [f["id"]] + list(f.get("reach", {}).get("ids", [])):
                used |= {e["to"] for e in fns.get(str(x), {"emits": []})["emits"] if e.get("account", True)}

    def token(cname):
        """Does this contract answer for a token: it moves one and counts one?"""
        chain = [cname] + contracts.get(cname, {}).get("linearNames", [])
        names = {fns[str(i)]["name"] for k in chain for i in contracts.get(k, {}).get("functions", []) if str(i) in fns}
        names |= {d["name"] for d in index["decls"].values() if d["kind"] == "state" and d.get("visibility") == "public" and d.get("contract") in chain}
        return bool(names & {"transfer", "transferFrom", "safeTransferFrom"}) and bool(names & {"balanceOf", "ownerOf"})

    events, maps, required = [], [], []
    for i, d in index["decls"].items():
        if d["kind"] == "event" and int(i) in used and any(t == "address" for t, _ in d.get("params", [])) \
                and any(re.match(r"^u?int", t) for t, _ in d.get("params", [])):
            (required if d["name"] in STANDARD_EVENTS and (not src(d) or token(d.get("contract", ""))) else events).append(d["name"])
        elif d["kind"] == "state" and d.get("visibility") == "public" and src(d) and re.match(r"^mapping\(address", d.get("type", "")) and not d.get("keyThing"):
            (required if d["name"] in STANDARD_MAPS and token(d.get("contract", "")) else maps).append(d["name"])
    return sorted(set(events)), sorted(set(maps)), sorted(set(required))


def open_licence(spdx):
    """Is this SPDX expression open source? One open choice of an `OR` is enough; every part of an `AND` must be."""
    parts = lambda s: [x for x in re.findall(r"[\w.\-+]+", re.sub(r"\bWITH\s+\S+", " ", s)) if x.upper() != "AND"]
    return any(parts(s) and all(OPEN.match(x.rstrip("+")) for x in parts(s)) for s in re.split(r"\bOR\b", spdx))


# an SPDX name -> the licence text it belongs to, by the titles of TEXTS
FAMILIES = [("Business Source License", r"^BUSL"), ("AGPL", r"^AGPL"), ("LGPL", r"^LGPL"), ("GPL", r"^GPL"), ("Apache-2.0", r"^Apache"),
            ("MPL-2.0", r"^MPL"), ("MIT", r"^MIT"), ("BSD", r"^(0BSD|BSD)"), ("ISC", r"^ISC"), ("Unlicense", r"^Unlicense"), ("SSPL", r"^SSPL"),
            ("Elastic License", r"^Elastic"), ("a PolyForm licence", r"^PolyForm"), ("CC0", r"^CC0")]


def family(spdx):
    return next((title for title, rx in FAMILIES if re.match(rx, (spdx or "").strip(), re.I)), "")


def _field(text, name):
    """What a licence writes behind one of its own names (`Change Date: …`), its further lines included: they stand under the
    first one, further to the right than the name, until an empty line."""
    m = re.search(r"^([ \t]*)" + name + r":[ \t]*(\S[^\n]*)((?:\n[ \t]+\S[^\n]*)*)", text, re.M | re.I)
    if not m:
        return ""
    more = []
    for row in m.group(3).split("\n")[1:]:
        if len(row) - len(row.lstrip()) <= len(m.group(1)) or re.match(r"^\s*[A-Z][\w ]{2,30}:", row):
            break
        more.append(row.strip())
    return files.clean(" ".join([m.group(2).strip()] + more), 220).rstrip(".")


LICENCE = re.compile(r"^((un)?licen[sc]e|copying)|^(?!.*third)[\w.\-]+[_\-]licen[sc]e(\.(txt|md))?$", re.I)      # LICENSE, LICENSE-MIT, MIT_LICENSE
SHELF = re.compile(r"^licen[sc]es$", re.I)                                                                         # a folder that holds nothing else


def licence_names(folder):
    """The licence files of one folder, by name: beside the code, or inside a folder `licenses`."""
    try:
        there = sorted(os.listdir(folder))
        names = [n for n in there if LICENCE.search(n)]
        for d in there:
            if SHELF.match(d) and os.path.isdir(os.path.join(folder, d)):
                names += [f"{d}/{n}" for n in sorted(os.listdir(os.path.join(folder, d)))[:40] if LICENCE.search(n) or re.search(r"\.(txt|md)$", n, re.I)]
    except OSError:
        return []
    return [n for n in names if os.path.isfile(os.path.join(folder, n))]


def licence_files(project):
    """Every licence file of the project's folder and of the repository that holds it, one inside a folder `licenses` included:
    its name, what its text is called, whether that is open source, and for a licence that converts the day it names and what it
    becomes then."""
    folders, at = [project.root], project.root
    for _ in range(6):
        if os.path.exists(os.path.join(at, ".git")):
            folders.append(at)
            break
        at = os.path.dirname(at)
    out, seen = [], set()
    for folder in dict.fromkeys(folders):
        for n in licence_names(folder):
            if n not in seen:
                seen.add(n)
                text = (project._read(os.path.join(folder, n)) or "")[:12000]
                found = [(rx.search(text).start(), title, free) for title, rx, free in TEXTS if rx.search(text)]
                closed = [x for x in found if not x[2]]
                _, title, free = min(closed or found) if found else (0, "", None)   # the first licence it names; a restricting one wins
                out.append({"name": n, "title": title, "free": free, "change": _field(text, "Change Date"), "becomes": _field(text, "Change Licen[sc]e")})
    return out


def licence_of(project, spdx=()):
    """The licence the app is under: (the file's name, what it is called, is it open source), for the licence most of the
    source files carry by their SPDX lines. Without those lines, the file that restricts most."""
    found = licence_files(project)
    if not found:
        return None, "", None
    counts = {}
    for x in spdx:
        counts[family(x)] = counts.get(family(x), 0) + 1
    counts.pop("", None)
    for title, _ in sorted(counts.items(), key=lambda kv: -kv[1]):
        hit = next((x for x in found if x["title"] == title), None)
        if hit:
            return hit["name"], hit["title"], hit["free"]
    hit = next((x for x in found if x["free"] is False), found[0])
    return hit["name"], hit["title"], hit["free"]


def run(index, project, dep, checks, docs, roadmap, lists_=None):
    """The whole page. `lists_`: what firmlists.py read of the sweep and the auditors' lists; without it they are read here."""
    know = load()
    lists_ = lists_ if lists_ is not None else firmlists.run(index, project, checks, dep)
    theirs, index = index, whole.of(index)            # what the contracts do is asked with the code they inherit; the files and the comments are the project's
    fns = index["functions"]
    changing = [e for e in dep["entries"] if e["mutating"]]
    # the upgrade's own functions are the subject of C-UPGRADE: a base declares them, and the guard sits in the override
    # and who calls what is told by `open_to`: a person, a key, the app itself, or another protocol calling back
    crowd = open_to.run(index, dep)
    entries, opened, own, gated = (crowd["by"][k] for k in ("all", "people", "own", "key"))
    items = {i["kind"]: i for i in dep["items"]}
    said = depend.written(project).get("crops")
    said = said if isinstance(said, dict) else {}
    said = {k: v if isinstance(v, dict) else {} for k, v in said.items()} if isinstance(said, dict) else {}
    limits = know["limits"]
    days = said.get("C-UPGRADE", {}).get("days")
    days = days if isinstance(days, int) and not isinstance(days, bool) and days > 0 and _reason(said["C-UPGRADE"]) else 0
    waits_for, days = days, days if days and read_lines(project, said["C-UPGRADE"].get("lines"))[0] else 0      # a wait nobody can read is a promise
    A = {}

    def say(key, answer, text, where=()):
        A[key] = {"answer": answer, "text": text, "fns": [w for w in where if w is not None][:12]}

    def by_code(key, got):
        """An answer the contracts give by themselves: its sentence, its proof and the rows the page draws."""
        A[key] = {"answer": got["answer"], "text": got["text"], "fns": [], "from": got["from"], "proof": got["proof"], "items": got["items"]}

    # ── censorship resistance ──
    say("C-ANYONE", crowd["answer"], crowd["text"], crowd["fns"])
    lists = crowd["lists"]

    up = dep["upgrade"]
    once = f" A setup step that works once set an address it calls: {_plain(up['setup'])}." if up.get("setup") else ""
    if up["sure"]:
        say("C-UPGRADE", "no", f"Its code can be replaced: {_plain(up['sure'])}. Whoever can do that can change every rule and every balance.",
            [x["fn"] for x in up["sure"]])
    elif up["delegate"]:
        say("C-UPGRADE", "no", f"{_plain(up['delegate'])}: whoever chooses that address chooses the code.", [x["fn"] for x in up["delegate"]])
    elif up.get("unplaced"):
        say("C-UPGRADE", "unknown", f"{_plain(up['unplaced'])}, and the scan cannot tell where its target comes from. A target fixed "
            "in the code (a linked library, a constant, an immutable) cannot be replaced; one read from storage or from the call can.", [x["fn"] for x in up["unplaced"]])
    elif up["maybe"]:
        say("C-UPGRADE", "unknown", f"{_plain(up['maybe'])}: it is written to sit behind a proxy, and no proxy was found in this folder. An upgradeable proxy can "
            "be pointed at other code, and a plain clone cannot: which of the two it is meant for is not decided.", [x["fn"] for x in up["maybe"]])
    elif up["parts"]:
        say("C-UPGRADE", "partly", f"Its own code is fixed, and a key can point it at another contract: {_plain(up['parts'])}.{once}", [x["fn"] for x in up["parts"]])
        A["C-UPGRADE"]["raise"] = "Fix that address at the creation, or bound in the code what the new contract can reach and what it can change."
    else:
        say("C-UPGRADE", "yes", "No upgrade function, no proxy and no `delegatecall` to an address that can change was found, in the contracts or in the deploy scripts."
            + once, [x["fn"] for x in up.get("setup", [])])

    by_fn = {e["fn"]: e for e in dep["entries"]}
    short = lambda i: by_fn[i]["short"] if i in by_fn else fns[str(i)]["short"]
    holders = [r for r in dep["roles"] if r["kind"] == "key"]
    untold = [r for r in dep["roles"] if r["kind"] == "unknown"]
    setup = [r for r in dep["roles"] if r["kind"] == "setup"]
    takes = [x for x in dep["exits"] if x["flow"] == "key"]
    key_calls = "; ".join((f"the addresses on the list `{r['who']}`, which {_list(r.get('filled') or [], 3) or 'a key'} fills, alone" if r.get("list") else f"`{r['who']}` alone")
                          + f" can call {_list([short(i) for i in r['entries']], 6)}" for r in holders)
    # the holder of one entry, among the many anybody opens: their terms are between them and whoever chooses that entry
    beside = f" {_n(len(own), 'more answers', 'more answer')} only the holder of the entry they name, who is a user and no key of the app." if own else ""
    tail = (" Not known: " + "; ".join((f"`{r['who']}`: {r['why']}" if r.get("why") else f"`{r['who']}` is fixed for good and the code does not say who holds it")
                                       + f" ({_list([short(i) for i in r['entries']], 3)})" for r in untold) + "." if untold else "") \
        + (" Setup: " + "; ".join(f"`{r['who']}` can call {_list([short(i) for i in r['entries']], 3)}, which works once" for r in setup) + "." if setup else "")
    beside += tail
    # what each key can really do: every value it can write, followed to every line that reads it
    pw = powers.run(index, dep)
    told = powers.words(pw) if pw.get("ok") and (pw.get("keys") or pw.get("users") or pw.get("values")) else None
    # a payment only a key can make that one counter holds (`powers` followed what the counter counts): "own" is what the app
    # itself earned, and "open" was not followed to its end. Every other one can reach what people put in
    held_by = {str(k): v for k, v in (pw.get("purse") or {}).items()} if told else {}
    reach = [x for x in takes if str(x["fn"]) not in held_by]
    unsure = [x for x in takes if (held_by.get(str(x["fn"])) or {}).get("is") == "open"]
    # of those, the ones an address fixed for good can call, and the code does not say who is there: a contract of the app or a person
    unheld = [x for x in unsure if not held_by[str(x["fn"])]["name"]]
    counted = [x for x in unsure if x not in unheld]
    opens = lambda: " ".join(([f"{_list([x['short'] for x in counted])}, which only a key can call, {'sends' if len(counted) == 1 else 'send'} out no more than one counter holds, and whether "
                               "that is only what the app itself earned was not followed to the end."] if counted else [])
                             + [f"What `{x['short']}` sends out is not decided: {held_by[str(x['fn'])]['says']}." for x in unheld[:3]])
    if reach:
        say("C-KEY", "no", "A key can send value out: " + "; ".join(f"`{x['short']}` ({x['guard']})" + (f", line {x['money'][0]['line']} of `{x['money'][0]['in']}`" if x["money"] else "") for x in reach[:4])
            + ". Nothing in the code shows that what it sends is only what the app itself earned." + (" " + told["text"] + tail if told else beside), [x["fn"] for x in reach])
    elif told and (holders or untold or setup or "role" in items):
        say("C-KEY", told["answer"], told["text"] + tail, [e["fn"] for e in gated])
    elif holders or ("role" in items and not (untold or setup)):
        say("C-KEY", "unknown", f"{key_calls or 'A key alone can call ' + _list([e['short'] for e in gated], 6)}. None of them pays anybody. What each can do at most is not decided"
            f"{': ' + pw['why'] if pw.get('why') else ''}. A power that is limited, the same for everybody and away from payments and withdrawals counts as yes." + beside,
            [e["fn"] for e in gated])
    elif untold or setup:
        say("C-KEY", "unknown", "No address that somebody is known to hold can change its rules." + beside + " Who holds that address is not in the code.",
            [i for r in untold + setup for i in r["entries"]])
    else:
        say("C-KEY", "yes", "No key was found: nobody can change its rules." + beside)

    pause = items.get("pause")
    # a stop is read twice: by `depend`, from a refusal on a value a key switches, and by `powers`, from every other value a key
    # writes that a refusal waits for (a limit, a time, a turn, an allowance). One question, one answer: both are said here
    more = {}
    for h in powers.halts(pw, entries):
        more.setdefault(h["fn"], []).append(h)
    marked = lambda e: next((t for t in e["tags"].get("pause", []) if t.get("sure", True)), None)
    also = lambda e: next((h for h in more.get(e["fn"], []) if h["sure"]), None)
    stopped = [e for e in entries if "pause" in e["tags"] or e["fn"] in more]
    surely = [e for e in stopped if marked(e) or also(e)]
    held_exits = [e for e in surely if e["flow"] in ("out", "swap") and (marked(e) or also(e)["out"])]

    def why_(e):
        """What stops this call, in two parts: the verb, and what it is about (`{}` stands for the call)."""
        t = marked(e) or (None if also(e) else (e["tags"].get("pause") or [None])[0])
        if t:
            verb = "refuses" if t["what"].startswith("refuses ") else ""
            return (verb, f"{t['what'][len(verb):].strip()} (line {t['line']})")
        h = also(e) or more[e["fn"]][0]
        by, at = " and ".join(f"`{w}`" for w in h["by"]), f"(line {h['line']} of `{h['file']}`)"
        if h["sure"] and h.get("picks"):
            return ("runs", f"a path of its own for the one address `{h['name']}` names, which {by} can write: when that address refuses it, the calls about that address stop, and no other {at}")
        if h["sure"] and h.get("runs"):
            return ("runs", f"the code at `{h['name']}`, an address {by} can choose, and a refusal there stops {{}} {at}")
        return ("refuses", f"on `{h['name']}`, which {by} can write {at}") if h["sure"] else \
            ("waits", f"for `{h['name']}`, which {by} can write: whether that can make {{}} refuse was not followed to the end {at}")

    def how(es):
        """The calls that wait for one value at one line are named together, and what stops them is said once."""
        same = {}
        for e in es:
            same.setdefault(why_(e), []).append(e["short"])
        told = []
        for (verb, what), names in list(same.items())[:4]:
            one = len(names) == 1
            who = _list(names, 4) if len(names) > 4 else " and ".join(x for x in (_list(names[:-1]), f"`{names[-1]}`") if x)
            told.append(f"{who}{' ' + (verb if one else verb[:-1]) if verb else ':'} {what.replace('{}', 'it' if one else 'them')}")
        left = sum(len(n) for n in list(same.values())[4:])
        return "; ".join(told) + (f"; and {left} more" if left else "")

    # a way out that may be held, on a line nobody followed to its end, is worse than any stop that holds no way out
    maybe = [e for e in stopped if e not in surely and e["flow"] in ("out", "swap") and ("pause" in e["tags"] or any(h["out"] for h in more[e["fn"]]))]
    if held_exits:
        say("C-STOP", "no", f"A key can stop a way out: {how(held_exits)}. While the value says so, people's money stays in.", [e["fn"] for e in held_exits])
    elif maybe:
        rest = [e for e in stopped if e not in maybe]
        say("C-STOP", "unknown", f"Whether a key can hold a way out is not decided: {how(maybe)}." + (f" It also reads: {how(rest)}." if rest else ""), [e["fn"] for e in maybe + rest])
    elif surely:
        back = [e for e in surely if e["who"] == "outside"]
        say("C-STOP", "partly", f"A key can stop {'an entry point' if len(surely) == 1 else 'entry points'}: {how(surely)}. " + ("None of them pays a user: no way out is stopped." if not back else
            f"{_list([e['short'] for e in back])} {'is' if len(back) == 1 else 'are'} called back by another protocol, and a call back that refuses makes the call a person made there refuse: "
            "whether people leave through it is not decided here."), [e["fn"] for e in surely])
    elif stopped:
        say("C-STOP", "unknown", f"{how(stopped)}.", [e["fn"] for e in stopped])
    else:
        say("C-STOP", "yes", "No stored value that a key can write was found to make a user's function refuse.")
    if surely:
        A["C-STOP"]["proved"] = _list([e["short"] for e in surely], 4)       # a stop that was followed to its line: no reading of the code makes it go away

    outside = [i for i in dep["items"] if i["class"] == "offchain" and i["kind"] not in NO_MIDDLEMAN]
    # a person's own signature is no middleman: `permit()`, and the contract's own `permit`
    outside = [i for i in outside if i["kind"] != "signature" or any(w != "permit()" for w in i["whats"])
               and any(fns[str(p["fn"])]["name"] != "permit" for p in i["places"])]
    ways = [x for x in dep["exits"] if x["flow"] in ("out", "swap")]
    ins = [x for x in dep["exits"] if x["flow"] == "in"]
    # a way out that waits for a step only a key can press: the step writes a value nobody else computes, and that value is
    # in the condition of a refusal of the way out (`powers` followed it there). Nobody presses, nobody leaves
    # (where the values could not be followed, a way out that reads what the step writes counts as waiting for it)
    pressed = {}
    for st in dep["steps"]:
        for w in st["waits"] if st["who"] in ("key", "unknown") else ():
            its = [v for v in pw.get("values") or [] if any(str(x["entry"]) == str(st["fn"]) for x in v["writers"])]
            for v in its if pw.get("ok") else [{"name": w["reads"], "outs": [w["fn"]], "cls": ""}]:
                if int(w["fn"]) in {int(o) for o in v["outs"]} or (v["cls"] == "open" and v["name"].split(".")[-1] == str(w["reads"]).split(".")[-1]):
                    pressed.setdefault(int(w["fn"]), []).append((st["short"], v["name"]))
    # the key of an upgrade is no need of a way out: it runs without it, and can be closed by it (said below)
    needs = {x["fn"]: [n for n in x["needs"] if n["kind"] != "upgrade"] for x in ways}
    clear = [x for x in ways if not needs[x["fn"]] and int(x["fn"]) not in pressed]
    held = [x for x in ways if x not in clear]
    back = f" {_list([x['short'] for x in ins])} {'takes' if len(ins) == 1 else 'take'} value in and also {'pays' if len(ins) == 1 else 'pay'} something back " \
           f"(change, a reward). Named like a way in, {'it is' if len(ins) == 1 else 'they are'} not counted as a way out: whether a user leaves through " \
           f"{'it' if len(ins) == 1 else 'one of them'} is not decided here." if ins else ""
    # does the rest go on too? Said only when no call of a person waits for a key's step, a feed, a message or a proof
    lean = [e for e in opened if any(i["kind"] in e["tags"] for i in outside)]
    waits = {int(w["fn"]) for st in dep["steps"] if st["who"] in ("key", "unknown") for w in st["waits"]}
    alone = "" if lean or waits or up["sure"] or up["delegate"] or not opened else \
        " Nothing a person calls waits for a key, a feed or a message: with nobody left to run it, it goes on as it is."
    # what comes in: a call that carries the coin, or one that pulls a token from its caller
    brings = [e for e in opened if e["takes"]]
    unplaced = [(e, m) for e in opened for m in fns[str(e["fn"])].get("money", {}).get("pays", []) if m["dest"] == "unknown"]
    if not ways and unplaced:
        say("C-OUT", "unknown", "No entry point was found that pays the caller, a receiver the caller names or the owner of an entry, and the scan could not "
            "place whom these pay: " + "; ".join(f"`{e['short']}` at line {m['line']} of `{m['in']}`" for e, m in unplaced[:4]) + f".{back}",
            [e["fn"] for e, _ in unplaced])
    elif not ways and brings:
        into = f"{_list([e['short'] for e in brings])} {'takes' if len(brings) == 1 else 'take'} value in, and no function pays the caller, a receiver the caller names or the owner of an entry"
        by_key = [x for x in takes if x not in unheld]
        say("C-OUT", "no" if by_key or not takes else "unknown", f"{into}: " + (f"what comes in leaves only through {_list([x['short'] for x in by_key])}, which only a key can call." if by_key
            else f"whether people get it back is not decided. {opens()}" if takes else "what comes in stays for good.") + back, [e["fn"] for e in brings + takes])
    elif not ways and not takes:
        say("C-OUT", "yes", f"The contracts take no value in and pay nobody: there is nothing to be held.{alone}")
    elif not ways and not reach:
        say("C-OUT", "unknown" if unsure else "yes", "No call of a person brings value in. " + (f"{opens()} Whether a user's value is in it is not decided." if unsure else
            f"What only a key can send out ({_list([x['short'] for x in takes])}) is what the app itself earned: nothing of a user is held.{alone}"), [x["fn"] for x in unsure or takes])
    elif not ways:
        say("C-OUT", "no", f"Only a key can send value out ({_list([x['short'] for x in takes if x not in unheld])}): a user has no way out of their own.", [x["fn"] for x in takes])
    elif not held:
        closes = up["sure"] and days < limits["notice_days"]
        say("C-OUT", "partly" if closes else "yes", f"{_list([x['short'] for x in clear])} {'pays' if len(clear) == 1 else 'pay'} the caller, a receiver the caller names "
            f"or the owner of an entry, and {'needs' if len(clear) == 1 else 'need'} no feed, no message and no key of the app."
            f"{' Whoever can replace the code can close ' + ('it.' if len(clear) == 1 else 'them.') if closes else ''}{alone}{back}", [x["fn"] for x in clear])
    else:
        wants = list(dict.fromkeys(n["title"].lower() for x in held for n in needs[x["fn"]] if n["kind"] != "pause"))
        shut = any(n["kind"] == "pause" for x in held for n in needs[x["fn"]])
        steps = list(dict.fromkeys(f"waits for `{a}`, which only a key can press (`{b}` decides whether it refuses)" for x in held for a, b in pressed.get(int(x["fn"]), [])))
        why = _list([x["short"] for x in held]) + " " + " and ".join(([f"needs {', '.join(wants)}"] if wants else []) + (["can be held by a key"] if shut else []) + steps) + "."
        say("C-OUT", "partly" if clear else "no", why + (f" {_list([x['short'] for x in clear])} needs none." if clear else "") + back, [x["fn"] for x in held])


    # ── open source ──
    files = {p: m for p, m in theirs["files"].items() if m["where"] == "src"}
    texts = licence_files(project)
    carried = {}
    for m in files.values():
        if m["license"]:
            carried[m["license"].strip()] = carried.get(m["license"].strip(), 0) + 1
    name, title, free = licence_of(project, [m["license"] for m in files.values() if m["license"]])
    lic = next((x for x in texts if x["name"] == name), None)
    # a licence that turns into an open one by its own terms lets everybody read and check the code now, and use it freely later
    turns = lambda x: x is not None and x["title"] == CONVERTS
    when = lambda x: f"it becomes {x['becomes'] or 'an open source licence'} by its own terms" + (f" (change date: {x['change']})" if x["change"] else ", four years after a version is first published at the latest")
    guide = " ETHBEAT's own guide counts a licence of that kind only from the day it converts."
    # every licence file, with the source files that carry its name in their SPDX line
    under = lambda x: sum(n for k, n in carried.items() if family(k) == x["title"])
    each = "; ".join(f"`{x['name']}` is {x['title'] or 'a text the scan does not know'}" + (f", carried by {under(x)} of {_n(len(files), 'source file')}" if under(x) else "")
                     for x in texts)
    inside = f" {_n(sum(carried.values()), 'source file names', 'source files name')} one in {'its' if sum(carried.values()) == 1 else 'their'} first line ({', '.join(sorted(carried))})." if carried else ""
    if not name:
        say("O-LICENCE", "no", "No licence file was found. Without one, what others may do with the code is not written down." + inside)
    elif len(texts) > 1:
        used = [x for x in texts if under(x) or x["name"] == name]
        shut_ = [x for x in used if x["free"] is False and not turns(x)]
        good_ = (free or turns(lic)) and not shut_
        say("O-LICENCE", "yes" if good_ else "partly", f"{len(texts)} licence files: {each}." + ("".join(f" `{x['name']}`: anybody can read and check the code, and {when(x)}." for x in used if turns(x)) + (guide if any(turns(x) for x in used) else "")
            if good_ else f" The app is under the one most of its source carries, `{name}`" + (". The scan does not know its text." if free is None else ".") + (f" {_list([x['name'] for x in shut_])} {'does' if len(shut_) == 1 else 'do'} not let everybody use the code, now or later." if shut_ else "")))
    elif free is None:
        say("O-LICENCE", "partly", f"`{name}` is there, and the scan does not know its text: what it lets others do was not decided.")
    elif free:
        say("O-LICENCE", "yes", f"`{name}` is {title}, an open source licence.")
    elif turns(lic):
        say("O-LICENCE", "yes", f"`{name}` is {title}: anybody can read and check the code, and {when(lic)}.{guide}")
    else:
        say("O-LICENCE", "partly", f"`{name}` is {title}: the source can be read, and not everybody may use it, now or later.")
    bare = [p for p, m in files.items() if not m["license"]]
    shut = {p: m["license"] for p, m in files.items() if m["license"] and CLOSED.match(m["license"].strip())}
    other = {p: m["license"] for p, m in files.items() if m["license"] and p not in shut and not open_licence(m["license"]) and family(m["license"]) != CONVERTS}
    shown = lambda d: ", ".join(f"`{p}` ({v})" for p, v in list(d.items())[:4])
    if shut:
        say("O-FILES", "no", f"{len(shut)} of {_n(len(files), 'file')} gives nobody the right to use it: {shown(shut)}.")
    elif other:
        say("O-FILES", "partly", f"{len(other)} of {_n(len(files), 'file')} {'names' if len(other) == 1 else 'name'} a licence that does not let everybody use the code, now or later: {shown(other)}.")
    elif bare:
        say("O-FILES", "partly", f"{len(bare)} of {_n(len(files), 'file')} names no licence: {_list(bare, 4)}.")
    elif len(carried) > 1:
        say("O-FILES", "yes", f"{_n(len(files), 'file')}: {', '.join(f'{n} under {k}' for k, n in sorted(carried.items(), key=lambda x: (-x[1], x[0])))}.")
    else:
        say("O-FILES", "yes", f"{_n(len(files), 'file')}, all under {', '.join(sorted({m['license'] for m in files.values()}))}.")
    open_ = public.run(project, list(files))                 # what a visitor with no account saw, against the files as they are now
    say("O-REPO", open_["answer"], open_["text"])
    say("O-BUILD", "yes", f"The contracts were built here from the files of this folder: {index['how']}.")
    doors = [fns[str(i)] for i in theirs["entryPoints"] if fns[str(i)]["where"] == "src" and fns[str(i)]["contractKind"] != "interface"]
    told = [f for f in doors if f["natspec"].get("notice") or "@inheritdoc" in (f.get("doc") or "")]
    mute = [f for f in doors if f not in told]
    say("O-SPEC", "yes" if not mute else "partly" if told else "no", f"{len(told)} of {_n(len(doors), 'entry point')} {'says what it does in its own comment' if len(doors) == 1 else 'say what they do in their own comment'}."
        + (f" Without one: {_list([f['short'] for f in mute])}." if mute else ""), [f["id"] for f in mute])

    # ── privacy ──
    features = privacy_features(index)
    strong, weak = [x for x in features if x["strong"]], [x for x in features if not x["strong"]]
    if strong:
        say("P-HIDE", "yes", f"Found, by the names in the code: {', '.join(x['title'].lower() for x in features)}. A name says that the feature is there, and not how much it hides.")
    else:
        say("P-HIDE", "no", "No privacy feature was found: everybody can see which address did what, when, and for how much, for good."
            + (f" Also found: {', '.join(x['title'].lower() for x in weak)}, which hides a part, or for a time." if weak else ""))
    if lists:
        say("P-ALL", "partly", f"{_list([w for w, _ in lists])} is read by {_list([e['short'] for _, e in lists])}. Whether it decides who gets the privacy is not decided by the scan.", [e["fn"] for _, e in lists])
    elif crowd["answer"] != "yes":
        say("P-ALL", "unknown", 'The contracts do not treat everybody the same (see "Permissionless"). Whether that decides who gets the privacy is not decided by the scan.', crowd["fns"])
    else:
        say("P-ALL", "yes", "No list and no identity check was found in the contracts.")
    keys = [d["name"] for d in index["decls"].values() if d["file"] in files and VIEWKEY.search(d.get("name") or "")] \
        + [f["name"] for f in fns.values() if f["where"] == "src" and VIEWKEY.search(f["name"] or "")]
    if keys:
        say("P-KEY", "partly", f"{_list(keys)}: by its name, a key that reads what is hidden. Who holds it is not in the code.")
    elif any(x["id"] == "encrypted" for x in strong):
        say("P-KEY", "partly", "The amounts are encrypted, so somebody holds the keys that can decrypt them. Who that is, and how many of them it takes, is not in the code.")
    else:
        say("P-KEY", "unknown", "No key that reads what is hidden was found by its name. A back door in a circuit is not seen here.")
    say("P-DEFAULT", "unknown", "No contract shows which way a person gets without choosing.")
    say("P-SET", "unknown", "No contract shows what the project publishes about the size of the crowd.")
    by_code("P-PUBLISH", publishes.run(index, dep))

    # ── security ──
    # who makes or takes away what people hold is read from what the call writes; a name adds the calls that mint in another contract
    hands = {(int(h["entry"]), h["is"]): h for h in pw.get("hands") or []}
    does = lambda what: [e for e in gated if (e["fn"], what) in hands and not hands[(e["fn"], what)]["nobody"]]
    unnamed_ = [(e, h) for e in gated for h in (hands.get((e["fn"], "makes")), hands.get((e["fn"], "takes"))) if h and h["nobody"]]
    mints = [e for e in gated if re.match(r"^_?(mint|issue)", e["short"].split(".")[-1], re.I) and (e["fn"], "makes") not in hands] + does("makes")
    burns = does("takes")
    robs = burns or [e for e in mints if (hands.get((e["fn"], "makes")) or {}).get("out")]
    named = lambda es: _list([e["short"] + ", " + e["guard"] for e in es])
    trust = [f"a key that can send value out ({_list([x['short'] for x in reach])})"] * bool(reach) \
        + [f"a key that can mint ({named(mints)})"] * bool(mints) + [f"a key that can take away what an address holds ({named(burns)})"] * bool(burns)
    need = [e for e in opened if any(i["kind"] in e["tags"] for i in outside)]
    if outside:
        trust.append(f"{', '.join(i['title'].lower() for i in outside)}, in {_list([e['short'] for e in need] or [p['short'] for i in outside for p in i['places']])}")
        if any(i["kind"] == "signature" for i in outside):
            trust[-1] += " (whose signature it is was not read: a user's own signature is nobody to trust)"
    if trust or unsure or unnamed_:
        say("S-OUTSIDE", "no" if reach or robs else "unknown" if unsure or unnamed_ else "partly", " ".join(([f"It has to trust {'; '.join(trust)}. What {'it' if len(trust) == 1 else 'each'} could do to people's funds at most is not decided by the scan."] if trust else [])
                + [opens()] * bool(unsure) + [f"Whether `{e['short']}`, which {'adds to' if h['is'] == 'makes' else 'takes from'} what an address holds, is in anybody's hands is not decided: {h['nobody']}." for e, h in unnamed_[:3]]),
            [x["fn"] for x in reach + unsure] + [e["fn"] for e in mints + burns + need] + [e["fn"] for e, _ in unnamed_])
    else:
        say("S-OUTSIDE", "yes", "No price feed, no bridge, no signer and no key that can mint or move people's value was found."
            + (f" Other contracts call it: {_list([c['who'] for c in dep['callers']], 6)}, each a part of the app or a fixed contract of another protocol, and "
               "no address a person holds." if dep.get("callers") else ""))
    by_code("S-LOSS", loss.run(index, dep))
    broken, to_read = answered.waiting(checks["hits"], checks["asks"])
    to_read = to_read + [h for h in checks["hits"] + checks["asks"] if h["sev"] == "look" and answered.valid(h.get("answer"), "issue")]
    # a broken rule with a written reason is still a broken rule: it is named here for as long as the code breaks it
    kept = [h for h in checks["hits"] if answered.excused(h)]
    told_kept = f" {_n(len(kept), 'place breaks', 'places break')} a rule and {'has' if len(kept) == 1 else 'have'} a written reason: " + _list([f"{h['rule']} {h['short'] or h['contract'] or h['file']}" for h in kept], 6) + "." if kept else ""
    say("S-CHECKS", "no" if broken else "partly" if to_read or kept else "yes",
        ((f"{_n(len(broken), 'place breaks', 'places break')} a rule and {_n(len(to_read), 'question waits', 'questions wait')} to be read." if broken or to_read else
          f"{checks['summary']['rulesRun']} rules ran, and nothing waits to be read.") + told_kept) if broken or to_read or kept else
        f"{checks['summary']['rulesRun']} rules ran and none stands open. A scan finds patterns; it does not prove that no bug is there.",
        [h.get("fn") for h in broken + to_read + kept])
    # an entry point only a test in JavaScript, TypeScript or Python reaches is reached; where that rests on the bare name of the
    # function, or on a call a test only writes down as data, it is still to be read
    others = scripted.about(index)
    by_text = [e for e in changing if not fns[str(e["fn"])].get("tests") and others.get(str(e["fn"]), {}).get("reaching")]
    bare = [e for e in by_text if not others[str(e["fn"])]["sure"]]
    unreached = [e for e in changing if not fns[str(e["fn"])].get("tests") and e not in by_text]
    told = (f" {len(by_text)} {'others' if unreached and len(by_text) > 1 else 'other' if unreached else 'of them'} {'is' if len(by_text) == 1 else 'are'} reached only by tests in {scripted.spoken(t['lang'] for e in by_text for t in others[str(e['fn'])]['reaching'])}, which are read as text."
            if by_text else "") + (f" For {_list([e['short'] for e in bare])} this is not certain: a test names the function on a contract that could not be read, or only writes the call down as data. Open that test." if bare else "")
    say("S-TESTS", ("partly" if bare else "yes") if not unreached else "no" if len(unreached) == len(changing) else "partly",
        ("No function changes state." if not changing else f"A test reaches the {_changing(len(changing))}." if len(changing) == 1 else f"A test reaches each of the {_changing(len(changing))}.") + told if not unreached else
        f"No test was found to reach {len(unreached)} of {_changing(len(changing))}: {_list([e['short'] for e in unreached])}."
        + (" A `receive` or a fallback is also reached by a plain transfer, or a raw call, to an address the scan cannot tie to its contract, so a test "
           "can reach " + _list([e["short"] for e in unreached if fns[str(e["fn"])]["kind"] in ("receive", "fallback")]) + " without being seen here."
           if any(fns[str(e["fn"])]["kind"] in ("receive", "fallback") for e in unreached) else "") + told, [e["fn"] for e in unreached + bare])
    ledger = folder.run(project, docs, lists_)["audit"]         # from the ledger, the audit's own lists and the reports in the folder
    A["S-AUDIT"] = {"answer": ledger["answer"], "text": ledger["text"], "fns": [], "from": "folder", "proof": {k: ledger[k] for k in ("from", "decided", "says", "lines")}}
    owed = roadmap["summary"].get("scheduledOwed", 0)
    say("S-FORKS", "partly" if owed else "yes", f"{_n(owed, 'scheduled change touches', 'scheduled changes touch')} the code and {'has' if owed == 1 else 'have'} no answer yet." if owed else
        "No scheduled change of Ethereum that touches the code is without an answer.")

    # ── the written answers: they decide what the scan could not, and never cover what it shows ──
    known = {q["id"]: q for p in know["properties"] for q in p["questions"]}
    may = lambda key: known[key]["judged"]
    refused = []

    def taken(key, answer, text, who, lines):
        """The written answer becomes the answer of the page. What the scan says stays beside it."""
        A[key].update(scan=A[key]["answer"], scanText=A[key]["text"], scanFrom=A[key].get("from") or FROM.get(key, "code"), answer=answer, text=text, said=True, lines=lines, **{"from": who})

    own, lists = {project.doc(k) for k in compiler.DOCUMENTS}, (project.doc("firms").rstrip("/") + "/", ".forkproof/")
    ours = lambda file: file in own or file.startswith(lists) or file.endswith((".sol", ".vy"))

    def covers(key, answer, lines, wrong, why):
        """Why a written answer may not take the place of the scan's: one sentence, or "" when it may."""
        scan, shows = A[key]["answer"], "folder" if key == "S-AUDIT" else "code"
        gone = f"It is better than what the {shows} shows, and it names {'a line that is' if len(wrong) == 1 else 'lines that are'} not in the project: {', '.join(f'`{x}`' for x in wrong)}." if wrong else ""
        if key == "S-AUDIT" and answer != "no" and RANK[answer] > RANK.get(scan, 0):
            if ledger["fixed"]:
                return f"It is better than what the folder shows: {ledger['fixed']}."
            if answer == "yes":
                named = any(not ours(x["file"]) for x in lines) or re.search(r"https://[\w\-]+(\.[\w\-]+)+/\S+", why)
                return gone or ("" if named else "It is better than what the folder shows, and it names no report by somebody outside the project: neither a file of this folder nor a web address.")
        if answer == "yes" and A[key].get("proved"):
            return f"It is better than what the code shows: a key can stop {A[key]['proved']}. A written answer changes nothing in the code: this answer changes when the code does."
        if scan == "unknown" and answer == "yes" and key not in NO_LINE and not lines:
            return gone or f"The {shows} decides nothing here, and it does not say which lines of the project were read to decide it."
        if scan == "unknown" or RANK[answer] <= RANK[scan]:
            return ""
        if scan == "no" and key not in NOT_SEEN:
            return "The code can be replaced, and no promise changes that. Only a delay in front of every change does, when a contract enforces it." if key == "C-UPGRADE" else \
                "It is better than what the code shows. A written answer changes nothing in the code: this answer changes when the code does."
        return gone or ("" if lines else f"It is better than what the {shows} shows, and it does not say which lines of the project were read.")

    for key, v in said.items():
        answer, why = str(v.get("answer", "")).lower(), str(v.get("why", "")).strip()
        if key in RETIRED or not answer and not why and not v.get("days"):
            continue                                            # a question that is gone, or the empty line a file is made with
        if key not in known:
            refused.append(f"`{key}` is no question of this page")
            continue
        if not may(key):
            refused.append(f"`{key}` is decided by the code or the documents, not by an answer")
            continue
        lines, wrong = read_lines(project, v.get("lines"))
        if key == "C-UPGRADE" and days:
            taken(key, "yes" if days >= limits["notice_days"] else "partly", f"Every change waits {_n(days, 'day')}. {why}", origin.written(v), lines)
        elif key == "C-UPGRADE" and waits_for and RANK.get(A[key]["answer"], 0) < 2:
            A[key]["other"] = {"answer": answer if answer in RANK else "yes" if waits_for >= limits["notice_days"] else "partly", "text": why, "from": origin.written(v), "lines": lines,
                               "why": f"It says that every change waits {_n(waits_for, 'day')}, and it names no line of the project that shows what enforces the wait (the timelock, or the script that hands it the key)."}
        elif answer not in RANK or not _reason(v):
            refused.append(f"`{key}` needs an `answer` of yes, partly or no, and its reason in `why`")
        else:
            cover = covers(key, answer, lines, wrong, why)
            if cover:
                A[key]["other"] = {"answer": answer, "text": why, "from": origin.written(v), "lines": lines, "why": cover}
            else:
                taken(key, answer, why, origin.written(v), lines)   # `by` in the file names an AI that read the place; without it, the builder
                refused += [f"`{key}` names lines that are not in the project: {', '.join(f'`{x}`' for x in wrong)}"] if wrong else []

    private = A["P-HIDE"]["answer"] != "no"
    titles = {x["id"]: x["title"] for x in know["ratings"]}
    props = []
    for p in know["properties"]:
        qs = []
        for q in p["questions"]:
            if q.get("ifPrivate") and not private:              # asked only of an app that hides something
                if A[q["id"]].get("said") or A[q["id"]].get("other"):
                    refused.append(f"`{q['id']}` is asked only of an app that hides something, and `P-HIDE` is answered no")
                continue
            got = A[q["as"]] if q.get("as") else A[q["id"]]     # one fact, asked of two properties
            made = {"yes": "good", "unknown": "unknown"}.get(got["answer"]) or q.get(got["answer"], "")
            one = dict(q, **got, judged=may(q["id"]), counts=q.get("counts", True), makes=made if q.get("counts", True) else "")
            one["from"] = got.get("from") or FROM.get(q.get("as") or q["id"], "code")       # who answered it
            qs.append(one)
        made = [q["makes"] for q in qs if q["counts"]]
        rating = next((x for x in ("bad", "medium", "transparent", "unknown") if x in made), "good")
        props.append({"id": p["id"], "title": p["title"], "letters": p["letters"], "says": p["says"], "plain": p["plain"], "rating": rating, "ratingTitle": titles[rating],
                      "why": [q["title"] for q in qs if q["makes"] == rating] if rating in ("bad", "medium", "unknown") else [], "questions": qs})
    good = [p for p in props if p["rating"] == "good"]
    level = len(good)
    rest = []
    for p in props:
        named = ", ".join(f'"{x}"' for x in p["why"])
        if p["rating"] == "transparent":
            rest.append(f"{p['title']} is fully transparent: the app claims no privacy, and everything it does is public.")
        elif p["rating"] == "unknown":
            rest.append(f"{p['title']} is not reviewed yet: no answer to {named}.")
        elif p["rating"] != "good":
            rest.append(f"{p['title']} is {p['ratingTitle'].lower()}: {'it fails' if p['rating'] == 'bad' else 'still missing'} {named}.")
    names = [p["title"] if i == 0 else p["title"].lower() for i, p in enumerate(good)]
    line = ("None of the four holds yet." if not good else f"{' and '.join([', '.join(names[:-1])] * (len(names) > 1) + names[-1:])} {'holds' if level == 1 else 'hold'}.") + ("" if level == 4 else " " + " ".join(rest))
    return {"level": level, "of": len(props), "levelTitle": f"{level} of {len(props)}", "line": line, "bad": [p["title"] for p in props if p["rating"] == "bad"],
            "upgradeable": A["C-UPGRADE"]["answer"] == "no", "source": know["source"], "mandate": know["mandate"], "ratings": know["ratings"], "upgradeSays": know["upgrade"]["says"],
            "properties": props, "features": features, "refused": refused, "powers": pw,
            "share": {"open": len(opened), "of": len(entries), "anyone": len(opened) - len(own), "own": len(own), "key": len(gated), "contract": len(entries) - len(opened) - len(gated)}}
