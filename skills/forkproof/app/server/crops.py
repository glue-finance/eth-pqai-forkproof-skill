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

import depend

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


def published(index):
    """What the contracts write for everybody to read about an account: events that name an account beside an amount, and
    public mappings keyed by an account."""
    src = lambda d: d["file"] in index["files"] and index["files"][d["file"]]["where"] == "src"
    fns, used = index["functions"], set()                       # an event only a role can cause says nothing about a user
    for f in list(fns.values()):
        if f["where"] == "src" and f.get("entry") and f.get("mutating") and f.get("guard", {"open": True})["open"]:
            for x in [f["id"]] + list(f.get("reach", {}).get("ids", [])):
                used |= {e["to"] for e in fns.get(str(x), {"emits": []})["emits"]}
    events = sorted({d["name"] for i, d in index["decls"].items() if d["kind"] == "event" and int(i) in used
                     and any(t == "address" for t, _ in d.get("params", [])) and any(re.match(r"^u?int", t) for t, _ in d.get("params", []))})
    maps = sorted({d["name"] for d in index["decls"].values() if d["kind"] == "state" and d.get("visibility") == "public" and src(d)
                   and re.match(r"^mapping\(address", d.get("type", ""))})
    return events, maps


def open_licence(spdx):
    """Is this SPDX expression open source? One open choice of an `OR` is enough; every part of an `AND` must be."""
    parts = lambda s: [x for x in re.findall(r"[\w.\-+]+", re.sub(r"\bWITH\s+\S+", " ", s)) if x.upper() != "AND"]
    return any(parts(s) and all(OPEN.match(x.rstrip("+")) for x in parts(s)) for s in re.split(r"\bOR\b", spdx))


def licence_of(project):
    """The project's own licence file: (its name, what it is called, is it open source). It is looked for in the project's
    folder, then at the root of the repository that holds it."""
    folders, at = [project.root], project.root
    for _ in range(6):
        if os.path.exists(os.path.join(at, ".git")):
            folders.append(at)
            break
        at = os.path.dirname(at)
    for folder in dict.fromkeys(folders):
        for n in sorted(os.listdir(folder)):
            if re.match(r"^((un)?licen[sc]e|copying)", n, re.I) and os.path.isfile(os.path.join(folder, n)):
                text = (project._read(os.path.join(folder, n)) or "")[:4000]
                found = [(rx.search(text).start(), title, free) for title, rx, free in TEXTS if rx.search(text)]
                if not found:
                    return n, "", None
                closed = [x for x in found if not x[2]]
                return (n,) + min(closed or found)[1:]          # the first licence it names; a restricting one wins
    return None, "", None


def run(index, project, dep, checks, docs, roadmap):
    know = load()
    fns = index["functions"]
    changing = [e for e in dep["entries"] if e["mutating"]]
    # the upgrade's own functions are the subject of C-UPGRADE: a base declares them, and the guard sits in the override
    entries = [e for e in changing if not depend.UPGRADE_SURE.match(e["short"].split(".")[-1])]
    opened, gated = [e for e in entries if e["open"]], [e for e in entries if not e["open"]]
    items = {i["kind"]: i for i in dep["items"]}
    said = (project._read_json(os.path.join(project.root, ".forkproof", "dependencies.json")) or {}).get("crops") or {}
    said = {k: v if isinstance(v, dict) else {} for k, v in said.items()} if isinstance(said, dict) else {}
    limits = know["limits"]
    days = said.get("C-UPGRADE", {}).get("days")
    days = days if isinstance(days, int) and not isinstance(days, bool) and days > 0 and _reason(said["C-UPGRADE"]) else 0
    A = {}

    def say(key, answer, text, where=()):
        A[key] = {"answer": answer, "text": text, "fns": [w for w in where if w is not None][:12]}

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
    share = f"{len(opened)} of {_changing(len(entries))} can be called by anybody"
    lists, ids = names_read(LISTS, opened), names_read(IDENTITY, opened)
    if not entries:
        say("C-ANYONE", "yes", "No function changes state: anybody can read it, and there is nothing to ask leave for.")
    elif not opened:
        say("C-ANYONE", "no", f"Every function that changes state is held by a role: {share}.", [e["fn"] for e in gated])
    elif lists or ids:
        kinds = [k for k, x in (("a list", lists), ("an identity", ids)) if x]
        say("C-ANYONE", "partly", f"{share}, and {_list([w for w, _ in lists + ids])} is read on the way, {' or '.join(kinds)} by its name: read whether it keeps people out.",
            [e["fn"] for _, e in lists + ids])
    else:
        say("C-ANYONE", "yes", f"{share}. No list of who may was found, and nothing asks who a person is.")

    up = dep["upgrade"]
    if up["sure"]:
        say("C-UPGRADE", "no", f"Its code can be replaced: {_plain(up['sure'])}. Whoever can do that can change every rule and every balance.",
            [x["fn"] for x in up["sure"]])
    elif up["delegate"]:
        say("C-UPGRADE", "no", f"{_plain(up['delegate'])}: whoever chooses that address chooses the code.", [x["fn"] for x in up["delegate"]])
    elif up["maybe"]:
        say("C-UPGRADE", "unknown", f"{_plain(up['maybe'])}: it is written to sit behind a proxy, and no proxy was found. Say whether that proxy can be "
            "pointed at other code, or is a plain clone that cannot.", [x["fn"] for x in up["maybe"]])
    elif up["parts"]:
        say("C-UPGRADE", "partly", f"Its own code is fixed, and a role can point it at another contract: {_plain(up['parts'])}.", [x["fn"] for x in up["parts"]])
        A["C-UPGRADE"]["raise"] = "Fix that address at the creation, or bound in the code what the new contract can reach and what it can change."
    else:
        say("C-UPGRADE", "yes", "No upgrade function, no proxy and no changeable `delegatecall` was found, in the contracts or in the deploy scripts.")

    takes = [x for x in dep["exits"] if not x["open"]]
    held_by = sorted({r["who"] for r in dep["roles"]})
    if takes:
        say("C-KEY", "no", f"A role can send value out: {_list([x['short'] for x in takes])}. Read whether it can reach what belongs to other people.",
            [x["fn"] for x in takes])
    elif gated or "role" in items:
        say("C-KEY", "partly", f"{_list(held_by) or 'A role'} alone can call {_list([e['short'] for e in gated], 6)}. None of them sends value out. "
            "Write down what each can do at most: a power that is limited, the same for everybody and away from payments and withdrawals counts as yes.",
            [e["fn"] for e in gated])
    else:
        say("C-KEY", "yes", "No role was found: nobody can change its rules.")

    pause = items.get("pause")
    stopped = [e for e in entries if "pause" in e["tags"]]
    held_exits = [e for e in stopped if e["pays"] and e["open"]]
    if held_exits:
        say("C-STOP", "no", f"A switch stops a way out: {_list([e['short'] for e in held_exits])}. While it is set, people's money stays in.", [e["fn"] for e in held_exits])
    elif pause:
        say("C-STOP", "partly", f"A switch stops {_list([e['short'] for e in stopped] or [p['short'] for p in pause['places']])}. It stops no way out.",
            [e["fn"] for e in stopped] or [p["fn"] for p in pause["places"]])
    else:
        say("C-STOP", "yes", "No pause and no emergency switch was found.")

    ways = [x for x in dep["exits"] if x["open"]]
    # the key of an upgrade is no need of a way out: it runs without it, and can be closed by it (said below)
    needs = {x["fn"]: [n for n in x["needs"] if n["kind"] != "upgrade"] for x in ways}
    clear, held = [x for x in ways if not needs[x["fn"]]], [x for x in ways if needs[x["fn"]]]
    tokens = " It still runs the token's own code: an issuer that can freeze the token can stop it." if any(r["kind"] == "token" for x in clear for r in x["runs"]) else ""
    # what comes in: a call that carries the coin, or one that pulls a token from its caller
    pulls = lambda f: any(q["k"] in ("safeerc", "extcall") and re.match(r"^(safeT|t)ransferFrom$", q.get("fn", "")) for q in f["facts"])
    brings = [e for e in opened if e["payable"] or any(pulls(fns[str(x)]) for x in [e["fn"]] + list(fns[str(e["fn"])].get("reach", {}).get("ids", [])) if str(x) in fns)]
    if not dep["exits"] and brings:
        say("C-OUT", "no", f"{_list([e['short'] for e in brings])} takes value in, and no function sends value out: what comes in stays for good.",
            [e["fn"] for e in brings])
    elif not dep["exits"]:
        say("C-OUT", "yes", "The contracts take no value in and send none out: there is nothing to be held.")
    elif not ways:
        say("C-OUT", "no", f"Only a role can send value out ({_list([x['short'] for x in takes])}): a user has no way out of their own.", [x["fn"] for x in takes])
    elif not held:
        closes = up["sure"] and days < limits["notice_days"]
        if closes:
            tokens += " Whoever can replace the code can close it."
        say("C-OUT", "partly" if closes else "yes", f"{_list([x['short'] for x in clear])}: no feed, no server and no key of the app is needed.{tokens}", [x["fn"] for x in clear])
    else:
        wants = list(dict.fromkeys(n["title"].lower() for x in held for n in needs[x["fn"]] if n["kind"] != "pause"))
        shut = any(n["kind"] == "pause" for x in held for n in needs[x["fn"]])
        why = _list([x["short"] for x in held]) + " " + " and ".join(([f"needs {', '.join(wants)}"] if wants else []) + (["can be held by a pause or a freeze"] if shut else [])) + "."
        say("C-OUT", "partly" if clear else "no", why + (f" {_list([x['short'] for x in clear])} needs none." if clear else ""), [x["fn"] for x in held])

    outside = [i for i in dep["items"] if i["class"] == "offchain" and i["kind"] not in NO_MIDDLEMAN]
    # a person's own signature is no middleman: `permit()`, and the contract's own `permit`
    outside = [i for i in outside if i["kind"] != "signature" or any(w != "permit()" for w in i["whats"])
               and any(fns[str(p["fn"])]["name"] != "permit" for p in i["places"])]
    site = dep["ladder"][3]
    say("C-SITE", "unknown" if site["yes"] is None else "yes" if site["yes"] else "no",
        "The parts outside the contracts are not declared yet." if site["yes"] is None else
        "The builder declares no part that a user needs." if site["yes"] else f"A user needs {', '.join(site['because'])}.")

    # ── open source ──
    name, title, free = licence_of(project)
    if not name:
        say("O-LICENCE", "no", "No licence file was found. Without one, nobody else may use, change or share the code.")
    elif free is None:
        say("O-LICENCE", "partly", f"`{name}` is there, and its text is none the scan knows: read whether the Open Source Initiative approved that licence.")
    elif free:
        say("O-LICENCE", "yes", f"`{name}` is {title}, an open source licence.")
    else:
        say("O-LICENCE", "partly", f"`{name}` is {title}: the source can be read, and it is no licence the Open Source Initiative approved. One that converts later counts from the day it converts.")
    files = {p: m for p, m in index["files"].items() if m["where"] == "src"}
    bare = [p for p, m in files.items() if not m["license"]]
    shut = {p: m["license"] for p, m in files.items() if m["license"] and CLOSED.match(m["license"].strip())}
    other = {p: m["license"] for p, m in files.items() if m["license"] and p not in shut and not open_licence(m["license"])}
    shown = lambda d: ", ".join(f"`{p}` ({v})" for p, v in list(d.items())[:4])
    if shut:
        say("O-FILES", "no", f"{len(shut)} of {_n(len(files), 'file')} gives nobody the right to use it: {shown(shut)}.")
    elif other:
        say("O-FILES", "partly", f"{len(other)} of {_n(len(files), 'file')} names a licence that is not open source: {shown(other)}.")
    elif bare:
        say("O-FILES", "partly", f"{len(bare)} of {_n(len(files), 'file')} names no licence: {_list(bare, 4)}.")
    else:
        say("O-FILES", "yes", f"{_n(len(files), 'file')}, all under {', '.join(sorted({m['license'] for m in files.values()}))}.")
    if site["yes"]:
        say("O-PARTS", "yes", "The builder declares no part that a user needs besides the contracts, and their source is here.")
    else:
        say("O-PARTS", "unknown", "The parts outside the contracts are not declared yet." if site["yes"] is None else
            f"A user needs {', '.join(site['because'])}: say whether its source is published, and under which licence.")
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
    events, maps = published(index)
    if events or maps:
        parts = ([f"{_n(len(events), 'event names', 'events name')} an account beside a number ({_list(events, 4)})"] if events else []) \
            + ([f"{_n(len(maps), 'public list answers', 'public lists answer')} for any account ({_list(maps, 4)})"] if maps else [])
        say("P-PUBLISH", "partly", " and ".join(parts) + ". Say why each is needed, or leave it out.")
    else:
        say("P-PUBLISH", "yes", "No event names an account beside a number, and no public list is kept by account. The calls themselves are still public.")

    # ── security ──
    mints = [e for e in gated if re.match(r"^_?(mint|issue)", e["short"].split(".")[-1], re.I)]
    trust = [f"a role that can send value out ({_list([x['short'] for x in takes])})"] * bool(takes) \
        + [f"a role that can mint ({_list([e['short'] for e in mints])})"] * bool(mints)
    if outside:
        need = [e for e in opened if any(i["kind"] in e["tags"] for i in outside)]
        trust.append(f"{', '.join(i['title'].lower() for i in outside)}, in {_list([e['short'] for e in need] or [p['short'] for i in outside for p in i['places']])}")
        if any(i["kind"] == "signature" for i in outside):
            trust[-1] += " (read who signs: the user's own signature is nobody to trust)"
    if trust:
        say("S-OUTSIDE", "no" if takes else "partly", f"It has to trust {'; '.join(trust)}. Read what each could do to people's funds.",
            [x["fn"] for x in takes] + [e["fn"] for e in mints] + ([e["fn"] for e in need] if outside else []))
    else:
        say("S-OUTSIDE", "yes", "No price feed, no bridge, no signer and no role that can mint or move value was found.")
    say("S-AGE", "unknown", "Not live yet, or the day is not written down. A security rating waits for the code to run on the chain.")
    say("S-LOSS", "unknown", "No contract shows what one bug could cost at most.")
    waiting = [h for h in checks["hits"] if h["sev"] in ("fail", "look") and (not h.get("answer") or h["answer"].get("stale") or h["answer"].get("state") == "issue")]
    broken, to_read = [h for h in waiting if h["sev"] == "fail"], [h for h in waiting if h["sev"] == "look"]
    say("S-CHECKS", "no" if broken else "partly" if to_read else "yes",
        f"{_n(len(broken), 'place breaks', 'places break')} a rule and {_n(len(to_read), 'place waits', 'places wait')} to be read." if waiting else
        f"{checks['summary']['rulesRun']} rules ran and none stands open. A scan finds patterns; it does not prove that no bug is there.",
        [h.get("fn") for h in broken + to_read])
    unreached = [e for e in changing if not fns[str(e["fn"])].get("tests")]
    say("S-TESTS", "yes" if not unreached else "no" if len(unreached) == len(changing) else "partly",
        ("No function changes state." if not changing else f"A test reaches the {_changing(len(changing))}." if len(changing) == 1 else f"A test reaches each of the {_changing(len(changing))}.") if not unreached else
        f"No test reaches {len(unreached)} of {_changing(len(changing))}: {_list([e['short'] for e in unreached])}.", [e["fn"] for e in unreached])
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

    # ── the builder's answers, only where a scan cannot decide ──
    known = {q["id"]: q for p in know["properties"] for q in p["questions"]}
    may = lambda key: known[key]["judged"] and not (key == "S-AUDIT" and openf)
    refused = []

    def told_by(key, answer, text):
        A[key].update(scan=A[key]["answer"], scanText=A[key]["text"], answer=answer, text=text, said=True)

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
                        f"{_n(age, 'day')} with no critical change, since {since.isoformat()}. {why}")
        elif key == "C-UPGRADE" and days:
            told_by(key, "yes" if days >= limits["notice_days"] else "partly", f"Every change waits {_n(days, 'day')}. {why}")
        elif key == "C-UPGRADE" and up["sure"]:
            refused.append("`C-UPGRADE`: the code can be replaced, and no promise changes that. Only a delay in front of every change does: write how many `days` it is, and in `why` the contract that enforces it")
        elif answer not in ("yes", "partly", "no") or not _reason(v):
            refused.append(f"`{key}` needs an `answer` of yes, partly or no, and its reason in `why`")
        else:
            told_by(key, answer, why)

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
            qs.append(dict(q, **got, judged=may(q["id"]), counts=q.get("counts", True), makes=made if q.get("counts", True) else ""))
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
            "properties": props, "features": features, "refused": refused, "share": {"open": len(opened), "of": len(entries)}}
