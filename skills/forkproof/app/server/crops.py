"""The CROPS level of an app: how many of censorship resistance, open source, privacy and security hold, from 0 to 4.

Each of the four is rated the way ETHBEAT's CROPS guide rates it (https://ethbeat.org/crops): good, medium, bad, not
reviewed, and for privacy also fully transparent, when the app claims no privacy and everything it does is public. The
level is the number of properties rated good. knowledge/crops.json holds the questions, what an answer makes of its
property, and how to raise each one.

Every question is answered from facts the other parts of the app already read: who may call what and what a way out
needs (`depend`), the audit checks, the tests, the documents and the roadmap. The answer is `yes`, `partly`, `no`, or
`unknown` when only a person can say. A property is as good as its worst answer, and a question marked `counts: false`
is shown and changes nothing. A scan reads names and shapes: it can say that a list called `allowlist` is read, not
what the list is for. Those questions are `judged`: the builder may answer them, with the reason, in
`.forkproof/dependencies.json` under `crops`. A question the code decides cannot be answered there: changing the answer
means changing the code. This is the app's own reading, never a review by ETHBEAT, and the page says so.
"""
import datetime
import json
import os
import re

import answered
import depend
import direct
import folder
import loss
import origin
import powers
import publishes

HERE = os.path.dirname(os.path.abspath(__file__))
KNOWLEDGE = os.path.join(os.path.dirname(HERE), "knowledge")

LISTS = re.compile(r"(white|allow|black|block|deny|ban|permit)(ed)?_?list|^_?(is)?(blocked|banned|blacklisted|whitelisted|allowlisted|"
                   r"sanctioned|denied)$|sanction", re.I)
IDENTITY = re.compile(r"kyc|passport|civic|identity|accredited|proofofhumanity|worldid|attestation|isverified|onlyverified", re.I)
# the licences the Open Source Initiative approved, by their SPDX names, among those a contract is likely to carry
OPEN = re.compile(r"^(MIT(-0)?|Apache-2\.0|BSD-[123]-Clause|0BSD|ISC|MPL-2\.0|(A|L)?GPL-[23]\.\d(-only|-or-later)?|Unlicense|"
                  r"EUPL-1\.\d|Zlib|BSL-1\.0)$", re.I)
CLOSED = re.compile(r"^(UNLICENSED|proprietary|all rights reserved|none)$", re.I)       # nobody else may use the file at all
# the opening words of a licence text: (what it is called, is it open source)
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


# who answers a question when nothing says otherwise: the code. These are read from a file of the project
FROM = {"O-LICENCE": "folder", "S-AUDIT": "folder", "S-FORKS": "folder"}


def load():
    with open(os.path.join(KNOWLEDGE, "crops.json"), encoding="utf-8") as fh:
        return json.load(fh)


def _n(n, one, many=None):
    return f"{n} {one if n == 1 else many or one + 's'}"


def _day(text):
    """A past or present day written YYYY-MM-DD, or None."""
    try:
        day = datetime.date.fromisoformat(str(text or "").strip())
    except ValueError:
        return None
    return day if day <= datetime.date.today() else None


def _reason(v):
    return len(str(v.get("why", "")).strip()) >= 12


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
            "decrypt: say who.", True, fhe)
    stealth = named(r"stealth|ERC5564|ERC6538")
    if stealth:
        add("stealth", "Stealth addresses", "A payment goes to a fresh address that only the payee can link to themselves. The payer and the amount "
            "stay public.", True, stealth)
    proofs = [(s, f, n) for to, fn, s, f, n in calls if re.match(r"^verify", fn, re.I) and re.search(r"verifier|groth16|plonk|honk|semaphore|snark|stark", to, re.I)
              and not re.search(r"sign|verifierproxy|merkle", to, re.I)]
    if proofs and not nullifiers:
        add("proof", "A zero-knowledge proof is checked", "It can show that a fact is true without showing the fact. Read what the proof leaves "
            "public: its public inputs are on the chain.", False, proofs)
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


def licence_files(project):
    """Every licence file of the project's folder and of the repository that holds it: its name, what its text is
    called, whether that is open source, and for a licence that converts the day it names and what it becomes then."""
    folders, at = [project.root], project.root
    for _ in range(6):
        if os.path.exists(os.path.join(at, ".git")):
            folders.append(at)
            break
        at = os.path.dirname(at)
    out, seen = [], set()
    for folder in dict.fromkeys(folders):
        for n in sorted(os.listdir(folder)):
            if re.match(r"^((un)?licen[sc]e|copying)", n, re.I) and os.path.isfile(os.path.join(folder, n)) and n not in seen:
                seen.add(n)
                text = (project._read(os.path.join(folder, n)) or "")[:12000]
                found = [(rx.search(text).start(), title, free) for title, rx, free in TEXTS if rx.search(text)]
                closed = [x for x in found if not x[2]]
                _, title, free = min(closed or found) if found else (0, "", None)   # the first licence it names; a restricting one wins
                day = re.search(r"Change Date:\s*([^\n]{4,60})", text)
                then = re.search(r"Change Licen[sc]e:\s*([^\n]{2,80})", text)
                out.append({"name": n, "title": title, "free": free, "change": day.group(1).strip() if day else "",
                            "becomes": then.group(1).strip() if then else ""})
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


def run(index, project, dep, checks, docs, roadmap):
    know = load()
    fns = index["functions"]
    changing = [e for e in dep["entries"] if e["mutating"]]
    # the upgrade's own functions are the subject of C-UPGRADE: a base declares them, and the guard sits in the override
    entries = [e for e in changing if not depend.UPGRADE_SURE.match(e["short"].split(".")[-1])]
    # who may call: anybody; anybody for the entry that is theirs; an address somebody holds; another contract
    anyone, own = [e for e in entries if e["who"] == "anyone"], [e for e in entries if e["who"] == "own"]
    gated = [e for e in entries if e["who"] in ("key", "unknown")]
    machine = [e for e in entries if e["who"] in ("app", "outside", "self")]
    opened = anyone + own
    items = {i["kind"]: i for i in dep["items"]}
    said = (project._read_json(os.path.join(project.root, ".forkproof", "dependencies.json")) or {}).get("crops") or {}
    said = {k: v if isinstance(v, dict) else {} for k, v in said.items()} if isinstance(said, dict) else {}
    limits = know["limits"]
    days = said.get("C-UPGRADE", {}).get("days")
    days = days if isinstance(days, int) and not isinstance(days, bool) and days > 0 and _reason(said["C-UPGRADE"]) else 0
    A = {}

    def say(key, answer, text, where=()):
        A[key] = {"answer": answer, "text": text, "fns": [w for w in where if w is not None][:12]}

    def by_code(key, got):
        """An answer the contracts give by themselves: its sentence, its proof and the rows the page draws."""
        A[key] = {"answer": got["answer"], "text": got["text"], "fns": [], "from": got["from"], "proof": got["proof"], "items": got["items"]}

    def names_read(rx, es):
        """(name, entry point) for every storage word or modifier with such a name that these entry points reach."""
        out = []
        for e in es:
            f = fns[str(e["fn"])]
            for x in [e["fn"]] + list(f.get("reach", {}).get("ids", [])):
                g = fns.get(str(x))
                if g and g["where"] == "src":
                    out += [(w, e) for w in [r["field"] for r in g["reads"]] + g.get("modifiers", []) if rx.search(w)]
        return out

    # ── censorship resistance ──
    split = [f"{len(anyone)} can be called by anybody"] * bool(anyone) \
        + [f"{len(own)} by anybody for the entry that is theirs (a position, a row, a program)"] * bool(own) \
        + [f"{len(gated)} only by an address somebody holds"] * bool(gated) \
        + [f"{len(machine)} only by another contract (a part of the app, or a fixed contract of another protocol calling back)"] * bool(machine)
    split = [x if i == 0 or " can be called " in x else x for i, x in enumerate(split)]
    if split and " can be called " not in split[0]:
        split[0] = split[0].replace(" ", " can be called ", 1)
    share = f"Of the {_changing(len(entries))}, " + ", ".join(split[:-1]) + (" and " if len(split) > 1 else "") + split[-1] if split else ""
    # A list that keeps people out, read from what the code does: an entry point anybody may call refuses on a stored value
    # kept for each account or each entry, and a key can write that value. A name that sounds like a list is only a hint,
    # said as one, for what the reading above did not find.
    shut = [(t, e) for e in opened for t in e["tags"].get("pause", []) if t.get("one")]
    found = {t.get("on") for t, _ in shut}
    lists, ids = [(w, e) for w, e in names_read(LISTS, opened) if w not in found], names_read(IDENTITY, opened)
    # and a stored list read at the caller that a key fills: only the people on it may call, and the key says who they are
    listed = [(b, e) for e in gated for b in e.get("by") or [] if b.get("list")]
    if not entries:
        say("C-ANYONE", "yes", "No function changes state: anybody can read it, and there is nothing to ask leave for.")
    elif not opened and gated:
        say("C-ANYONE", "no", f"No function that changes state can be called by a user: {share}.", [e["fn"] for e in gated])
    elif shut or lists or ids or listed:
        kinds = [k for k, x in (("a list", lists), ("an identity", ids)) if x]
        text = share + "."
        if listed:
            text += " A key says who is on a list the code reads at the caller: " + "; ".join(dict.fromkeys(
                f"`{e['short']}` asks `{b['list']}`" + (f", which {_list(b['filled'], 2)} fills" if b.get("filled") else "") for b, e in listed[:4])) \
                + (f"; and {len(listed) - 4} more" if len(listed) > 4 else "") + "."
        if shut:
            text += " A key can shut single accounts or entries out: " + "; ".join(dict.fromkeys(f"`{e['short']}` {t['what']}" for t, e in shut[:4])) \
                + (f"; and {len(shut) - 4} more" if len(shut) > 4 else "") + "."
        if kinds:
            text += f" {_list(list(dict.fromkeys(w for w, _ in lists + ids)))} is read on the way, {' or '.join(kinds)} by its name: read whether it keeps people out."
        say("C-ANYONE", "partly", text, [e["fn"] for _, e in shut + lists + ids + listed])
    else:
        say("C-ANYONE", "yes", f"{share}. No list of who may was found, and nothing asks who a person is."
            + (f" The {len(gated)} of a key are listed under the limited powers." if gated else ""))

    up = dep["upgrade"]
    once = f" A setup step that works once set an address it calls: {_plain(up['setup'])}." if up.get("setup") else ""
    if up["sure"]:
        say("C-UPGRADE", "no", f"Its code can be replaced: {_plain(up['sure'])}. Whoever can do that can change every rule and every balance.",
            [x["fn"] for x in up["sure"]])
    elif up["delegate"]:
        say("C-UPGRADE", "no", f"{_plain(up['delegate'])}: whoever chooses that address chooses the code.", [x["fn"] for x in up["delegate"]])
    elif up.get("unplaced"):
        say("C-UPGRADE", "unknown", f"{_plain(up['unplaced'])}, and the scan cannot tell where its target comes from: read that line. A target fixed "
            "in the code (a linked library, a constant, an immutable) cannot be replaced; one read from storage or from the call can.", [x["fn"] for x in up["unplaced"]])
    elif up["maybe"]:
        say("C-UPGRADE", "unknown", f"{_plain(up['maybe'])}: it is written to sit behind a proxy, and no proxy was found. Say whether that proxy can be "
            "pointed at other code, or is a plain clone that cannot.", [x["fn"] for x in up["maybe"]])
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
    # the holder of one entry: what moves its own value is its own affair; what only decides about the entry is a power over
    # whoever else put value under that entry (a pool others join), and the scan cannot tell whether anybody did
    decides, groups = [e for e in own if not (e.get("pays") or e.get("takes") or e.get("flow"))], {}
    for e in decides:
        named = [x for x in e.get("own") or [] if re.search(r"[.(\[]", x)] or e.get("own") or ["its holder"]
        groups.setdefault(named[0], []).append(e["short"])
    beside = (f" {len(own)} more answer only the holder of the entry they name (a position, a row, a pool somebody opened)."
              + (f" {len(own) - len(decides)} of them move that holder's own value." if len(own) > len(decides) else "")
              + (f" {len(decides)} only decide about the entry: " + "; ".join(f"`{k}` for {_list(v, 5)}" for k, v in groups.items())
                 + ". Where other people put value under such an entry, its holder has a power over them: the scan cannot tell, so read these." if decides else "")
              if own else "")
    tail = (" Not known: " + "; ".join((f"`{r['who']}`: {r['why']}" if r.get("why") else f"`{r['who']}` is fixed for good and the code does not say who holds it")
                                       + f" ({_list([short(i) for i in r['entries']], 3)})" for r in untold) + "." if untold else "") \
        + (" Setup: " + "; ".join(f"`{r['who']}` can call {_list([short(i) for i in r['entries']], 3)}, which works once" for r in setup) + "." if setup else "")
    beside += tail
    # what each key can really do: every value it can write, followed to every line that reads it
    pw = powers.run(index, dep)
    told = powers.words(pw) if pw.get("ok") and (pw.get("keys") or pw.get("users")) else None
    if takes:
        say("C-KEY", "no", "A key can send value out: " + "; ".join(f"`{x['short']}` ({x['guard']}), line {x['money'][0]['line']} of `{x['money'][0]['in']}`" for x in takes[:4] if x["money"])
            + ". Read whether it can reach what belongs to other people." + (" " + told["text"] + tail if told else beside), [x["fn"] for x in takes])
    elif told and (holders or untold or setup or "role" in items):
        say("C-KEY", told["answer"], told["text"] + tail, [e["fn"] for e in gated])
    elif holders or ("role" in items and not (untold or setup)):
        say("C-KEY", "partly", f"{key_calls or 'A key alone can call ' + _list([e['short'] for e in gated], 6)}. None of them pays anybody. "
            "Write down what each can do at most: a power that is limited, the same for everybody and away from payments and withdrawals counts as yes." + beside,
            [e["fn"] for e in gated])
    elif untold or setup:
        say("C-KEY", "unknown", "No address that somebody is known to hold can change its rules." + beside + " Say who holds it, or whether the step was made.",
            [i for r in untold + setup for i in r["entries"]])
    else:
        say("C-KEY", "yes", "No key was found: nobody can change its rules." + beside)

    pause = items.get("pause")
    stopped = [e for e in entries if "pause" in e["tags"]]
    surely = [e for e in stopped if any(t.get("sure", True) for t in e["tags"]["pause"])]
    held_exits = [e for e in surely if e["flow"] in ("out", "swap")]
    how = lambda es: "; ".join(f"`{e['short']}` {e['tags']['pause'][0]['what']} (line {e['tags']['pause'][0]['line']})" for e in es[:4]) \
        + (f"; and {len(es) - 4} more" if len(es) > 4 else "")
    if held_exits:
        say("C-STOP", "no", f"A key can stop a way out: {how(held_exits)}. While the value says so, people's money stays in.", [e["fn"] for e in held_exits])
    elif surely:
        say("C-STOP", "partly", f"A key can stop an entry point: {how(surely)}. None of them pays a user: no way out is stopped.", [e["fn"] for e in surely])
    elif stopped:
        say("C-STOP", "unknown", f"{how(stopped)}.", [e["fn"] for e in stopped])
    else:
        say("C-STOP", "yes", "No stored value that a key can write was found to make a user's function refuse.")

    ways = [x for x in dep["exits"] if x["flow"] in ("out", "swap")]
    ins = [x for x in dep["exits"] if x["flow"] == "in"]
    # the key of an upgrade is no need of a way out: it runs without it, and can be closed by it (said below)
    needs = {x["fn"]: [n for n in x["needs"] if n["kind"] != "upgrade"] for x in ways}
    clear, held = [x for x in ways if not needs[x["fn"]]], [x for x in ways if needs[x["fn"]]]
    tokens = " It still runs the token's own code: an issuer that can freeze the token can stop it." if any(r["kind"] == "token" for x in clear for r in x["runs"]) else ""
    back = f" {_list([x['short'] for x in ins])} {'takes' if len(ins) == 1 else 'take'} value in and also {'pays' if len(ins) == 1 else 'pay'} something back " \
           f"(change, a reward). Named like a way in, {'it is' if len(ins) == 1 else 'they are'} not counted as a way out: read {'it' if len(ins) == 1 else 'each'} " \
           "if a user leaves through it." if ins else ""
    # what comes in: a call that carries the coin, or one that pulls a token from its caller
    brings = [e for e in opened if e["takes"]]
    unplaced = [(e, m) for e in opened for m in fns[str(e["fn"])].get("money", {}).get("pays", []) if m["dest"] == "unknown"]
    if not ways and unplaced:
        say("C-OUT", "unknown", "No entry point was found that pays the caller, a receiver the caller names or the owner of an entry, and the scan could not "
            "place whom these pay: " + "; ".join(f"`{e['short']}` at line {m['line']} of `{m['in']}`" for e, m in unplaced[:4]) + f". Read them.{back}",
            [e["fn"] for e, _ in unplaced])
    elif not ways and brings:
        say("C-OUT", "no", f"{_list([e['short'] for e in brings])} takes value in, and no function pays the caller, a receiver the caller names or the owner of an "
            f"entry: what comes in stays for good.{back}", [e["fn"] for e in brings])
    elif not ways and not takes:
        say("C-OUT", "yes", "The contracts take no value in and pay nobody: there is nothing to be held.")
    elif not ways:
        say("C-OUT", "no", f"Only a key can send value out ({_list([x['short'] for x in takes])}): a user has no way out of their own.", [x["fn"] for x in takes])
    elif not held:
        closes = up["sure"] and days < limits["notice_days"]
        if closes:
            tokens += " Whoever can replace the code can close it."
        say("C-OUT", "partly" if closes else "yes", f"{_list([x['short'] for x in clear])} {'pays' if len(clear) == 1 else 'pay'} the caller, a receiver the caller names "
            f"or the owner of an entry: no feed, no server and no key of the app is needed.{tokens}{back}", [x["fn"] for x in clear])
    else:
        wants = list(dict.fromkeys(n["title"].lower() for x in held for n in needs[x["fn"]] if n["kind"] != "pause"))
        shut = any(n["kind"] == "pause" for x in held for n in needs[x["fn"]])
        why = _list([x["short"] for x in held]) + " " + " and ".join(([f"needs {', '.join(wants)}"] if wants else []) + (["can be held by a key"] if shut else [])) + "."
        say("C-OUT", "partly" if clear else "no", why + (f" {_list([x['short'] for x in clear])} needs none." if clear else "") + back, [x["fn"] for x in held])

    outside = [i for i in dep["items"] if i["class"] == "offchain" and i["kind"] not in NO_MIDDLEMAN]
    # a person's own signature is no middleman: `permit()`, and the contract's own `permit`
    outside = [i for i in outside if i["kind"] != "signature" or any(w != "permit()" for w in i["whats"])
               and any(fns[str(p["fn"])]["name"] != "permit" for p in i["places"])]
    site = dep["ladder"][3]
    by_code("C-SITE", direct.run(index, dep))
    if A["C-SITE"]["answer"] != "yes" and site["yes"] is not None:      # what the code leaves open, the builder's own list of parts answers
        A["C-SITE"].update({"answer": "yes" if site["yes"] else "no", "from": "builder",
                            "text": ("The builder declares no part that a user needs." if site["yes"] else f"A user needs {', '.join(site['because'])}.") + " The code alone: " + A["C-SITE"]["text"]})

    # ── open source ──
    files = {p: m for p, m in index["files"].items() if m["where"] == "src"}
    texts = licence_files(project)
    carried = {}
    for m in files.values():
        if m["license"]:
            carried[m["license"].strip()] = carried.get(m["license"].strip(), 0) + 1
    name, title, free = licence_of(project, [m["license"] for m in files.values() if m["license"]])
    lic = next((x for x in texts if x["name"] == name), None)
    later = (f" It names a change date ({lic['change']})" + (f" and the licence it becomes then ({lic['becomes']})" if lic["becomes"] else "")
             + ": it counts as open source from that day.") if lic and lic["change"] else ""
    # every licence file, with the source files that carry its name in their SPDX line
    under = lambda x: sum(n for k, n in carried.items() if family(k) == x["title"])
    each = "; ".join(f"`{x['name']}` is {x['title'] or 'a text the scan does not know'}" + (f", carried by {under(x)} of {_n(len(files), 'source file')}" if under(x) else "")
                     for x in texts)
    if not name:
        say("O-LICENCE", "no", "No licence file was found. Without one, nobody else may use, change or share the code.")
    elif len(texts) > 1:
        mixed = any(x["free"] is False for x in texts if under(x) or x["name"] == name)
        say("O-LICENCE", "yes" if free and not mixed else "partly", f"{len(texts)} licence files: {each}. The app is under the one most of its source carries, "
            f"`{name}`" + (", an open source licence." if free and not mixed else
                           ": the source can be read, and it is no licence the Open Source Initiative approved." if free is False else
                           ", and a part of the source is under one that is not open source." if free else ": read whether the Open Source Initiative approved it.") + later)
    elif free is None:
        say("O-LICENCE", "partly", f"`{name}` is there, and its text is none the scan knows: read whether the Open Source Initiative approved that licence.")
    elif free:
        say("O-LICENCE", "yes", f"`{name}` is {title}, an open source licence.")
    else:
        say("O-LICENCE", "partly", f"`{name}` is {title}: the source can be read, and it is no licence the Open Source Initiative approved.{later or ' One that converts later counts from the day it converts.'}")
    bare = [p for p, m in files.items() if not m["license"]]
    shut = {p: m["license"] for p, m in files.items() if m["license"] and CLOSED.match(m["license"].strip())}
    other = {p: m["license"] for p, m in files.items() if m["license"] and p not in shut and not open_licence(m["license"])}
    shown = lambda d: ", ".join(f"`{p}` ({v})" for p, v in list(d.items())[:4])
    turns = next((x for x in texts if x["change"] and any(family(v) == x["title"] for v in other.values())), None)
    after = (f" `{turns['name']}` names a change date ({turns['change']})" + (f" and the licence those files come under then ({turns['becomes']})" if turns["becomes"] else "") + ".") if turns else ""
    if shut:
        say("O-FILES", "no", f"{len(shut)} of {_n(len(files), 'file')} gives nobody the right to use it: {shown(shut)}.")
    elif other:
        say("O-FILES", "partly", f"{len(other)} of {_n(len(files), 'file')} {'names' if len(other) == 1 else 'name'} a licence that is not open source: {shown(other)}.{after}")
    elif bare:
        say("O-FILES", "partly", f"{len(bare)} of {_n(len(files), 'file')} names no licence: {_list(bare, 4)}.")
    else:
        say("O-FILES", "yes", f"{_n(len(files), 'file')}, all under {', '.join(sorted({m['license'] for m in files.values()}))}.")
    if site["yes"]:
        say("O-PARTS", "yes", "The builder declares no part that a user needs besides the contracts, and their source is here.")
    else:
        say("O-PARTS", "unknown", "The parts outside the contracts are not declared yet." if site["yes"] is None else
            f"A user needs {', '.join(site['because'])}: say whether its source is published, and under which licence.")
    if site["yes"] is not None:
        A["O-PARTS"]["from"] = "builder"                               # read from the list of the parts the builder wrote
    say("O-PUBLIC", "unknown", "No contract shows where its source is published, or the address it runs at.")
    say("O-BUILD", "yes", f"The contracts were built here from the files of this folder: {index['how']}.")
    public = [fns[str(i)] for i in index["entryPoints"] if fns[str(i)]["where"] == "src" and fns[str(i)]["contractKind"] != "interface"]
    told = [f for f in public if f["natspec"].get("notice") or "@inheritdoc" in (f.get("doc") or "")]
    mute = [f for f in public if f not in told]
    say("O-SPEC", "yes" if not mute else "partly" if told else "no", f"{len(told)} of {_n(len(public), 'entry point')} {'says what it does in its own comment' if len(public) == 1 else 'say what they do in their own comment'}."
        + (f" Without one: {_list([f['short'] for f in mute])}." if mute else ""), [f["id"] for f in mute])

    # ── privacy ──
    features = privacy_features(index)
    strong, weak = [x for x in features if x["strong"]], [x for x in features if not x["strong"]]
    if strong:
        say("P-HIDE", "yes", f"Found, by the names in the code: {', '.join(x['title'].lower() for x in features)}. Read what each one hides, and from whom.")
    else:
        say("P-HIDE", "no", "No privacy feature was found: everybody can see which address did what, when, and for how much, for good."
            + (f" Also found: {', '.join(x['title'].lower() for x in weak)}, which hides a part, or for a time." if weak else ""))
    alone = site["yes"] is True                                 # the contracts are all there is, so what they show is everything
    if lists or ids:
        say("P-ALL", "partly", f"{_list([w for w, _ in lists + ids])} is read by {_list([e['short'] for _, e in lists + ids])}: read whether it decides who gets the privacy.", [e["fn"] for _, e in lists + ids])
    else:
        say("P-ALL", "yes" if alone else "unknown", "No list and no identity check was found in the contracts" + (", and the builder declares no other part a user needs." if alone else ". Say the same of the website and the relays, or what they screen."))
    keys = [d["name"] for d in index["decls"].values() if d["file"] in files and VIEWKEY.search(d.get("name") or "")] \
        + [f["name"] for f in fns.values() if f["where"] == "src" and VIEWKEY.search(f["name"] or "")]
    if keys:
        say("P-KEY", "partly", f"{_list(keys)}: by its name, a key that reads what is hidden. Say who holds it.")
    elif any(x["id"] == "encrypted" for x in strong):
        say("P-KEY", "partly", "The amounts are encrypted, so somebody holds the keys that can decrypt them. Say who, and how many of them it takes.")
    else:
        say("P-KEY", "unknown", "No key that reads what is hidden was found by its name. A back door in a circuit or in a website is not seen here.")
    say("P-DEFAULT", "unknown", "No contract shows which way a person gets without choosing.")
    say("P-SET", "unknown", "No contract shows what the project publishes about the size of the crowd.")
    say("P-THIRD", "unknown", "No contract shows what a website, a relay or a node provider learns.")
    by_code("P-PUBLISH", publishes.run(index, dep))

    # ── security ──
    mints = [e for e in gated if re.match(r"^_?(mint|issue)", e["short"].split(".")[-1], re.I)]
    trust = [f"a key that can send value out ({_list([x['short'] for x in takes])})"] * bool(takes) \
        + [f"a key that can mint ({_list([e['short'] + ', ' + e['guard'] for e in mints])})"] * bool(mints)
    if outside:
        need = [e for e in opened if any(i["kind"] in e["tags"] for i in outside)]
        trust.append(f"{', '.join(i['title'].lower() for i in outside)}, in {_list([e['short'] for e in need] or [p['short'] for i in outside for p in i['places']])}")
        if any(i["kind"] == "signature" for i in outside):
            trust[-1] += " (read who signs: the user's own signature is nobody to trust)"
    if trust:
        say("S-OUTSIDE", "no" if takes else "partly", f"It has to trust {'; '.join(trust)}. Read what each could do to people's funds.",
            [x["fn"] for x in takes] + [e["fn"] for e in mints] + ([e["fn"] for e in need] if outside else []))
    else:
        say("S-OUTSIDE", "yes", "No price feed, no bridge, no signer and no key that can mint or move value was found."
            + (f" Other contracts call it: {_list([c['who'] for c in dep['callers']], 6)}, each a part of the app or a fixed contract of another protocol, and "
               "no address a person holds." if dep.get("callers") else ""))
    say("S-AGE", "unknown", "Not live yet, or the day is not written down. A security rating waits for the code to run on the chain.")
    by_code("S-LOSS", loss.run(index, dep))
    broken, to_read = answered.waiting(checks["hits"], checks["asks"])
    to_read = to_read + [h for h in checks["hits"] + checks["asks"] if h["sev"] == "look" and answered.valid(h.get("answer"), "issue")]
    say("S-CHECKS", "no" if broken else "partly" if to_read else "yes",
        f"{_n(len(broken), 'place breaks', 'places break')} a rule and {_n(len(to_read), 'question waits', 'questions wait')} to be read." if broken or to_read else
        f"{checks['summary']['rulesRun']} rules ran and none stands open. A scan finds patterns; it does not prove that no bug is there.",
        [h.get("fn") for h in broken + to_read])
    unreached = [e for e in changing if not fns[str(e["fn"])].get("tests")]
    say("S-TESTS", "yes" if not unreached else "no" if len(unreached) == len(changing) else "partly",
        ("No function changes state." if not changing else f"A test reaches the {_changing(len(changing))}." if len(changing) == 1 else f"A test reaches each of the {_changing(len(changing))}.") if not unreached else
        f"No test was found to reach {len(unreached)} of {_changing(len(changing))}: {_list([e['short'] for e in unreached])}."
        + (" A `receive` or a fallback is also reached by a plain transfer, or a raw call, to an address the scan cannot tie to its contract: for "
           + _list([e["short"] for e in unreached if fns[str(e["fn"])]["kind"] in ("receive", "fallback")]) + ", read the tests."
           if any(fns[str(e["fn"])]["kind"] in ("receive", "fallback") for e in unreached) else ""), [e["fn"] for e in unreached])
    fpath = project.doc("findings")
    ledger = next((x for x in docs["expected"] if x["path"] == fpath), None)
    openf = docs["findings"]["open"]
    if openf:
        grave = [f for f in openf if re.search(r"critical|high", str(f.get("severity", "")), re.I)]
        say("S-AUDIT", "no" if grave else "partly", f"{_n(len(openf), 'finding')} open: {', '.join(str(f.get('id', '')) + ' ' + str(f.get('title', '')) for f in openf[:3])}.")
    elif not ledger or not ledger["exists"] or ledger["placeholders"]:
        say("S-AUDIT", "unknown", f"No audit is recorded in `{fpath}`: an empty list says nothing about the code.")
    else:
        say("S-AUDIT", "partly", f"`{fpath}` records an audit and no open finding. Only the builder can say whether somebody who did not write "
            "the code audited it, and at which commit.")
    owed = roadmap["summary"].get("scheduledOwed", 0)
    say("S-FORKS", "partly" if owed else "yes", f"{_n(owed, 'scheduled change touches', 'scheduled changes touch')} the code and {'has' if owed == 1 else 'have'} no answer yet." if owed else
        "No scheduled change of Ethereum that touches the code is without an answer.")

    # ── what the folder shows: five questions whose answer is in a file of the project, never in a contract ──
    # The folder's reading takes the place of "not known" and of nothing else, and it never says yes. Each answer keeps the
    # files it rests on, and the one line a person confirms where a file cannot say the rest.
    fold = folder.run(project)
    left = folder.undeclared(fold["facts"], dep.get("declared"))
    for key, a in fold["answers"].items():
        mine = A[key]["answer"] == "unknown" and not A[key].get("items")
        if mine:
            A[key].update(answer=a["answer"], text=a["text"])
        elif A[key]["answer"] == "unknown":                             # the code said what it could not follow: the folder's reading stands beside it
            A[key]["text"] += " " + a["text"]
        elif left and key in ("C-SITE", "O-PARTS") and A[key]["answer"] == "yes" and A[key].get("from") == "builder":
            # the builder's list says that a user needs nothing else, and the folder holds a part the list leaves out
            mine = True
            A[key].update(answer="unknown", text="The builder's list of the parts outside the contracts leaves out "
                          + _list([f"{x['title']} (`{x['signs'][0]['file']}`)" for x in left], 3) + f", which this folder holds. {a['text']}")
        mine and A[key].update({"from": "folder"})
        # the line to confirm is offered where a person's word can still change the answer, and nowhere else
        asks = mine or (key == "S-AUDIT" and not openf) or (key == "C-SITE" and A[key]["answer"] != "yes" and site["yes"] is None)
        seen = {k: a[k] for k in ("from", "decided", "says", "lines", "stuck") if k in a}
        A[key].update(confirm=a.get("confirm") if asks else None, ask=bool(a.get("ask")) and asks, **({"folder": seen} if A[key].get("proof") and not mine else {"proof": seen}))

    # ── the builder's answers, only where a scan cannot decide ──
    known = {q["id"]: q for p in know["properties"] for q in p["questions"]}
    may = lambda key: known[key]["judged"] and not (key == "S-AUDIT" and openf)
    refused = []

    def told_by(key, answer, text, who="builder"):
        A[key].update(scan=A[key]["answer"], scanText=A[key]["text"], answer=answer, text=text, said=True, confirm=None, ask=False,
                      scanFrom=A[key].get("from") or FROM.get(key, "code"), **{"from": who})

    for key, v in said.items():
        answer, why = str(v.get("answer", "")).lower(), str(v.get("why", "")).strip()
        if not answer and not why and not v.get("since") and not v.get("days"):
            continue                                            # the line `init.py` writes: a question still open
        if key not in known:
            refused.append(f"`{key}` is no question of this page")
        elif not may(key):
            refused.append(f"`{key}` is decided by the code or the documents, not by an answer")
        elif key == "S-AGE":
            since = _day(v.get("since"))
            if not since or not _reason(v):
                refused.append("`S-AGE` needs `since`, a past day written like 2026-03-01, and in `why` the address and the network where it runs")
            else:
                age = (datetime.date.today() - since).days
                told_by(key, "no" if age < limits["young_days"] else "partly" if age < limits["aged_days"] else "yes",
                        f"{_n(age, 'day')} with no critical change, since {since.isoformat()}. {why}", origin.written(v))
        elif key == "C-UPGRADE" and days:
            told_by(key, "yes" if days >= limits["notice_days"] else "partly", f"Every change waits {_n(days, 'day')}. {why}", origin.written(v))
        elif key == "C-UPGRADE" and up["sure"]:
            refused.append("`C-UPGRADE`: the code can be replaced, and no promise changes that. Only a delay in front of every change does: write how many `days` it is, and in `why` the contract that enforces it")
        elif answer not in ("yes", "partly", "no") or not _reason(v):
            refused.append(f"`{key}` needs an `answer` of yes, partly or no, and its reason in `why`")
        else:
            told_by(key, answer, why, origin.written(v))        # `by` in the file names an AI that read the place; without it, the builder

    private = A["P-HIDE"]["answer"] != "no"
    titles = {x["id"]: x["title"] for x in know["ratings"]}
    props = []
    for p in know["properties"]:
        qs = []
        for q in p["questions"]:
            if q.get("ifPrivate") and not private:              # asked only of an app that hides something
                if A[q["id"]].get("said"):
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
            "share": {"open": len(opened), "of": len(entries), "anyone": len(anyone), "own": len(own), "key": len(gated), "contract": len(machine)}}
