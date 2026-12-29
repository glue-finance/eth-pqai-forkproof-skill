"""The audit documents `init.py` writes: the templates of assets/project/audit/, filled from the project's own code.

Every row comes from the same reading of the code as the review app's pages. What a scan cannot know (a promise, a
reason, who holds a key) is left as `not answered yet`, which the app counts as open work. Nothing invented is
written: the filled examples stay in the skill, in references/working/filled-documents.md.
"""
import os
import re

import places
from indexer import strip_comments

OPEN = "not answered yet"
# templates of assets/project/audit/ that a project gets only when it asks for them, and how it asks
ON_REQUEST = {"MUTATION.md": "mutate.py writes it with its first result", "START-HERE.md": "init.py --auditors"}
# the fork-proof rules a scan can point at a function for, by the features the roadmap page reads (roadmap.features).
# The other rules (3, 4, 11 and 12) concern every contract or need a reader, and get no pointer.
RULE_FEATURES = {1: ("gasread",), 2: ("tolerated",), 5: ("clears",), 6: ("tstore",), 7: ("timestamp", "blocknumber"),
                 8: ("origin", "codecheck"), 9: ("signature",), 10: ("ownbalance",), 13: ("precompile", "selfdestruct"),
                 14: ("blockvalue",), 15: ("create",)}


def _cell(text):
    """`text` as one cell of a Markdown table."""
    return re.sub(r"(?<!\\)\|", r"\\|", " ".join(str(text).split()))


def _table(head, rows):
    lines = ["| " + " | ".join(head) + " |", "| " + " | ".join("---" for _ in head) + " |"]
    return "\n".join(lines + ["| " + " | ".join(_cell(c) for c in r) + " |" for r in rows])


def _code(names, limit=None):
    """`a`, `b` and 3 more"""
    names = list(dict.fromkeys(names))
    shown = names if limit is None else names[:limit]
    return ", ".join("`" + n.replace("`", "") + "`" for n in shown) + (f" and {len(names) - len(shown)} more" if len(shown) < len(names) else "")


def _reach(f, fns):
    return [f] + [fns[str(i)] for i in f.get("reach", {}).get("ids", [])]


def _comes_in(f, fns):
    """Does it pull tokens with `transferFrom`, or take the coin?"""
    what = []
    for x in _reach(f, fns):
        for q in x["facts"]:
            if (q["k"] == "extcall" and q.get("fn") == "transferFrom") or (q["k"] == "safeerc" and q.get("fn") == "safeTransferFrom"):
                what.append("tokens, pulled with `transferFrom`")
        if any(fns.get(str(e["to"]), {}).get("name") == "transferFrom" for e in x.get("encodes", [])):
            what.append("tokens, pulled with `transferFrom`")
    if f["mutability"] == "payable":
        what.append("the coin sent with the call")
    return list(dict.fromkeys(what))


def _body(f, project):
    """The text of a function, without its comments."""
    text = project._read(os.path.join(project.root, f["file"])) or ""
    return strip_comments("\n".join(text.split("\n")[f["line"] - 1:f["endLine"]]))


def _goes_out(f, fns):
    """What the map's own reading (`pays`) saw leave: the coin, tokens, or both."""
    coin = any(q["k"] in ("valuecall", "stipend") for x in _reach(f, fns) for q in x["facts"])
    tokens = any((q["k"] == "extcall" and q.get("fn") == "transfer") or (q["k"] == "safeerc" and q.get("fn") == "safeTransfer")
                 for x in _reach(f, fns) for q in x["facts"]) \
        or any(fns.get(str(e["to"]), {}).get("name") == "transfer" for x in _reach(f, fns) for e in x.get("encodes", []))
    return " and ".join((["tokens"] if tokens else []) + (["the coin"] if coin else []))


def _who(guard):
    """`owner` (read from `tx.origin`)"""
    return _code([guard.replace(" (read from tx.origin)", "")]) + (" (read from `tx.origin`)" if "(read from tx.origin)" in guard else "")


def _may(e, f):
    """Who may call an entry point, in the words of the table: anybody, the holder of the entry, a key, or a contract."""
    who, guard = e.get("who"), e.get("guard") or "a role"
    if (f.get("guard") or {}).get("own") and e.get("open", True):
        return "anyone, for what is their own"
    if e.get("open", True):
        return "anyone"
    if who in ("app", "outside"):
        return f"the contract {_who(guard)} ({'a part of the app' if who == 'app' else 'another protocol, calling back'})"
    if who == "self":
        return "the contract itself"
    if who == "unknown":
        return f"{_who(guard)} (fixed for good; the code does not say who holds it)"
    return _who(guard) + (" (it works once)" if e.get("once") else "")


def fill(data, project):
    """{slot: Markdown} for every `{{slot}}` of the templates."""
    ix, dep, road, hits = data["index"], data["depend"], data["roadmap"], data["checks"]["hits"]
    fns = ix["functions"]
    kinds = {k["id"]: k for k in dep["kinds"]}
    entries = [fns[str(i)] for i in ix["entryPoints"] if fns[str(i)]["where"] == "src"]
    by_fn = {e["fn"]: e for e in dep["entries"]}
    items = [i for i in dep["items"] if kinds[i["kind"]]["class"] != "self"]
    out = {}

    # SECURITY.md
    files = sorted({c["file"] for c in ix["contracts"].values() if c["where"] == "src"})
    pr = project.profile
    written = [f"`{k} = {pr[k]}`" for k in ("optimizer", "optimizer_runs", "via_ir", "evm_version") if k in pr]
    if project.solc_version:
        compiler = f"solc {project.solc_version}" + (("; `foundry.toml` also sets " + ", ".join(written)) if written else "") \
            + ("; what it does not set is forge's default" if project.kind == "foundry" else "")
    else:
        compiler = f"{OPEN}: the project pins no compiler version. Pin one, and write its optimizer settings here"
    calls = [w for i in items if i["class"] == "chain" for w in i["whats"]]
    # whose contracts the app uses: the projects the folder or a written entry names, and the ones nobody named yet
    projects = dep.get("projects") or []
    known, waits = [x for x in projects if not x.get("wait")], [x["name"] for x in projects if x.get("wait")]
    named = "; ".join(_cell(x["name"]) + (f" ({x['url']})" if x.get("url") else "") for x in known)
    out["scope"] = _table(["Item", "Value"], [
        ["Commit", f"{OPEN}: " + ("the full hash that `git rev-parse HEAD` prints on the day an audit or a review starts" if ix["project"].get("commit")
                                  else "the project has no commit yet. An audit names one, so commit the code before it starts and write the hash here")],
        ["Code in scope", _code(files)],
        ["Compiler", compiler],
        ["Chains", OPEN],
        ["Dependencies, trusted at a version", (named + "; " if named else "")
         + (f"{OPEN}: the project behind {_code(waits, 6)}" if waits else f"{OPEN}: the version of each" if named else
            f"{OPEN}: the contracts and the versions behind {_code(calls, 6)}" if calls else "the scan found no call to another contract")],
        ["Out of scope", OPEN]])

    who_of = lambda f: by_fn.get(f["id"], {}).get("who") or ("anyone" if by_fn.get(f["id"], {}).get("open", True) else "key")
    everyone = [f["short"] for f in entries if who_of(f) == "anyone"]
    theirs = [f["short"] for f in entries if who_of(f) == "own"]
    actors = [["Anyone", ("call " + _code(everyone)) if everyone else "call no entry point that changes state", OPEN]]
    if theirs:
        actors.append(["Anyone, for the entry that is theirs", "call " + _code(theirs), OPEN])
    for r in dep["roles"]:
        label = {"unknown": f"Whoever holds {_who(r['who'])} (fixed for good; the code does not say who)",
                 "setup": f"The setup key {_who(r['who'])} (its entry point works once)"}.get(r.get("kind"), f"The key behind {_who(r['who'])}")
        actors.append([label, "call " + _code(fns[str(i)]["short"] for i in r["entries"]), OPEN])
    for r in dep.get("callers", []):
        # a contract that may call is no key: another part of the app, or a fixed contract of another protocol calling back
        actors.append([f"The contract {_who(r['who'])} ({'a part of the app' if r['kind'] == 'app' else 'another protocol, calling back'})",
                       "call " + _code(fns[str(i)]["short"] for i in r["entries"]), OPEN])
    out["actors"] = _table(["Actor", "Can", "Cannot"], actors)

    rows = []
    for f in entries:
        e = by_fn.get(f["id"], {})
        name = f"`{f['short']}({', '.join(p[1] or p[0] for p in f['params'])})`"
        errors = [d["name"] for d in (ix["decls"].get(str(x)) for x in f.get("reach", {}).get("errors", [])) if d and d.get("name")]
        asks = any(re.search(r"\brequire\s*\(", _body(x, project)) for x in _reach(f, fns) if x["where"] == "src")
        moved = [("in: " + " and ".join(_comes_in(f, fns))) if _comes_in(f, fns) else "", ("out: " + _goes_out(f, fns)) if e.get("pays") else ""]
        writes = set(f.get("reach", {}).get("writes", []))
        same = [g["short"] for g in entries if g["id"] != f["id"] and writes & set(g.get("reach", {}).get("writes", []))]
        rows.append([name, _may(e, f),
                     "; ".join((["it can refuse with " + _code(errors)] if errors else [])
                               + ([f"it has a `require`, and what that refuses is {OPEN}"] if asks else [])) or "the scan found no refusal of its own",
                     "; ".join(m for m in moved if m) or "none found", _code(same) if same else "none"])
    out["entries"] = _table(["Entry point", "Who may call", "Guard", "Value moved", "Siblings"], rows) if rows \
        else "The scan found no entry point that changes state."

    # DEPENDENCIES.md
    out["headline"] = dep["headline"]
    out["ladder"] = _table(["Question", "Answer", "Because of"], [
        [q["q"], OPEN if q["yes"] is None else "yes" if q["yes"] else "no", ", ".join(q["because"]) or ("nothing found" if q["yes"] else OPEN)]
        for q in dep["ladder"]])
    how = {"folder": "the folder shows it", "ai": "an AI looked it up", "builder": "the builder named it"}
    out["projects"] = _table(["Depends on", "Its source", "What the app uses of it", "How it was found"], [
        [x["name"], x.get("url") or OPEN, (_code(x.get("contracts") or [], 6) or "its source") + (", built into the contracts" if x.get("kind") == "code" else ""),
         f"{OPEN}: nobody named the project yet" if x.get("wait") else how.get(x.get("how"), OPEN)] for x in projects]) if projects \
        else "The scan found no contract of another project."
    free = [e for e in dep["entries"] if e["mutating"] and e["open"] and e["top"] in ("self", "chain")]
    needs = lambda e: ", ".join(kinds[k]["title"].lower() for k in e["tags"] if kinds[k]["class"] == "chain") or "its own state only"
    out["free"] = _table(["Entry point", "Needs", "Proved by"], [[f"`{e['short']}`", needs(e), OPEN] for e in free]) if free \
        else "The scan found none: every entry point that changes state needs an off-chain part or a key."
    held = [x for x in dep["exits"] if x["short"] not in {e["short"] for e in free}]
    if not dep["exits"]:
        out["held"] = "The scan found no entry point that sends tokens or the coin out."
    elif not held:
        out["held"] = "Entry points that send value out and are not in the list: none."
    else:
        out["held"] = "Entry points that send value out and are not in the list, with what each needs:\n\n" + "\n".join(
            f"- `{x['short']}`: " + (", ".join(n["title"].lower() for n in x["needs"]) or "a role") + "." for x in held)
    out["sections"] = "\n\n".join(
        f"### {i['title']}\n\n"
        f"- **What it is here:** {', '.join(_who(w) for w in i['whats'][:6])}, in {_code((p['short'] for p in i['places']), 6)}. Who or what stands behind it, and who can change that: *{OPEN}*.\n"
        f"- **What stops when it stops:** {kinds[i['kind']]['stops']}\n"
        f"- **What its holder can do:** {kinds[i['kind']]['power']}\n"
        + (f"- **What the scan saw here:** {' '.join(i['here'])}\n" if i.get("here") else "")
        + f"- **What was done:** *{OPEN}*\n- **The test:** *{OPEN}*" for i in items) or "The scan found nothing the contracts depend on."
    out["trusted"] = _table(["Trusted", "For", "Not for"], [[i["title"], OPEN, OPEN] for i in items]) if items \
        else "Nobody, as far as the scan of the contracts shows."

    # FORK-EXPOSURE.md
    met = {n: [fns[i]["short"] for i, has in road["features"].items() if any(has.get(x) == "own" for x in want)]
           for n, want in RULE_FEATURES.items()}
    out["rules"] = _table(["Rule", "Where this project stands", "The test that pins it"], [
        [f"{r['n']}. {r['title']}", OPEN + ("" if r["n"] not in met else f"; the scan points at {_code(met[r['n']], 6)}" if met[r["n"]]
                                           else "; the scan points at no function"), OPEN]
        for r in sorted(road["rules"].values(), key=lambda r: r["n"])])
    goes_on = [h for h in hits if h["rule"] in ("CALL-1", "CALL-2")]
    head = ["Site", "What is called", "What the contract does on failure", "Can the caller force it?", "What is left, and who can act later", "Class"]
    out["tolerated"] = _table(head, [[f"`{h['file']}:{h['line']}`, `{h.get('short') or h.get('contract')}`", "`" + h["text"].replace("`", "") + "`"] + [OPEN] * 4
                                     for h in goes_on]) if goes_on \
        else f"The scan found none. *{OPEN}: confirm it by reading every call that leaves the contracts.*"

    out.update(_architecture(ix, entries, by_fn, fns))
    out["setup"] = _setup(project)
    return out


def _first_sentence(text):
    text = " ".join(re.sub(r"@\w+\s", " ", text or "").split())
    return re.split(r"(?<=[a-z0-9`)\]])\.\s", text + " ")[0].strip().rstrip(".")


def _architecture(ix, entries, by_fn, fns):
    """The slots of ARCHITECTURE.md, from the compiler's index: what each contract is, who calls whom, who writes what."""
    out, decls = {}, ix["decls"]
    mine = [c for c in ix["contracts"].values() if c["where"] == "src" and c["kind"] != "file"]
    mine.sort(key=lambda c: (c["file"], c["line"]))
    own = [f for f in fns.values() if f["where"] == "src"]
    out["contracts"] = _table(["Contract", "File", "Kind", "Built on", "What it is for"], [
        [f"`{c['short']}`", f"`{c['file']}`", ("abstract " if c["abstract"] else "") + c["kind"], _code(c["bases"]) or "nothing",
         _first_sentence(c["natspec"]["notice"]) or OPEN] for c in mine])

    pairs = {}
    for f in own:
        for call in f.get("calls", []):
            to = fns.get(str(call["to"]))
            if to and to["contract"] != f["contract"] and call["kind"] not in ("internal", "modifier", "super"):
                how = "a library, compiled in" if call["kind"] == "library" and to["visibility"] in ("internal", "private") else \
                    "a linked library" if call["kind"] == "library" else "a call to another contract"
                pairs.setdefault((f["contract"], to["contract"], how), {}).setdefault(to["name"], []).append(f["name"])
        for e in f.get("encodes", []):
            to = fns.get(str(e["to"]))
            if to and to["contract"] != f["contract"]:
                pairs.setdefault((f["contract"], to["contract"], "a call to another contract"), {}).setdefault(to["name"], []).append(f["name"])
    out["calls"] = _table(["From", "To", "How", "Which functions, and where they are called"], [
        [f"`{a}`", f"`{b}`", how, "; ".join(f"`{name}` in {_code(places)}" for name, places in sorted(called.items()))]
        for (a, b, how), called in sorted(pairs.items())]) if pairs else "No contract of the source folder calls another one."

    writers, rows, fixed = {}, [], []
    for f in own:
        for w in f.get("writes", []):
            writers.setdefault(w.get("decl"), []).append(f["short"])
    for c in mine:
        for i in c["stateVars"]:
            d = decls.get(str(i)) or {}
            if d.get("kind") in ("constant", "immutable"):
                fixed.append((d["kind"], f"{c['short']}.{d['name']}"))
            elif d:
                rows.append([f"`{c['short']}.{d['name']}`", f"`{d.get('type', '?')}`" + (", transient" if d.get("transient") else ""), _code(writers.get(i, [])) or "no function"])
    lines = [_table(["Variable", "Type", "Written by"], rows) if rows else "The contracts store nothing."]
    for kind, words in (("immutable", "Written once, by the constructor, into the code"), ("constant", "Constants")):
        names = [n for k, n in fixed if k == kind]
        if names:
            lines.append(f"{words}: {_code(names)}.")
    out["storage"] = "\n\n".join(lines)

    def booked(f):
        return [w["decl"] for x in _reach(f, fns) if x["where"] == "src" for w in x.get("writes", []) if w.get("decl")]
    moves = [(f, _comes_in(f, fns), _goes_out(f, fns) if by_fn.get(f["id"], {}).get("pays") else "") for f in entries]
    moves = [m for m in moves if m[1] or m[2]]
    where = {}
    for f, comes, goes in moves:
        for d in dict.fromkeys(booked(f)):
            name = f"{decls[str(d)]['contract']}.{decls[str(d)]['name']}" if str(d) in decls else ""
            if name and decls[str(d)].get("type", "").startswith(("uint", "int", "mapping")):
                row = where.setdefault(name, ([], []))
                for k, on in ((0, comes), (1, goes)):
                    if on:
                        row[k].append(f["short"])
    out["value"] = _table(["Written in", "When value comes in", "When value goes out", "What it books"], [
        [f"`{n}`", _code(a) or "no", _code(b) or "no", OPEN] for n, (a, b) in sorted(where.items())]) if where \
        else f"*{OPEN}: the scan saw no entry point that takes or sends value. Confirm it, or say where value rests.*"

    parts = []
    for f, comes, goes in moves:
        reach = _reach(f, fns)
        named = lambda key: list(dict.fromkeys(decls[str(i)]["name"] for i in f.get("reach", {}).get(key, []) if str(i) in decls))
        outside = [q["short"] for x in reach for q in [fns.get(str(c["to"])) for c in x.get("calls", []) + x.get("encodes", [])]
                   if q and x["where"] == "src" and q["contract"] != x["contract"] and q["contractKind"] == "interface"]
        outside += [f"{q['to']}.{q['fn']}" for x in reach if x["where"] == "src" for q in x.get("facts", []) if q["k"] == "safeerc" and q.get("to")]
        outside = list(dict.fromkeys(outside))
        parts.append(f"### `{f['short']}`\n\n"
                     + "- **Moves:** " + "; ".join((["in: " + " and ".join(comes)] if comes else []) + (["out: " + goes] if goes else [])) + ".\n"
                     + (f"- **Can refuse with:** {_code(named('errors'))}.\n" if named("errors") else "")
                     + (f"- **Writes:** {_code(f['reach'].get('writes', []))}.\n" if f.get("reach", {}).get("writes") else "")
                     + (f"- **Calls outside:** {_code(outside)}.\n" if outside else "")
                     + (f"- **Announces:** {_code(named('events'))}.\n" if named("events") else "")
                     + f"- **In which order:** *{OPEN}*")
    out["flows"] = "\n\n".join(parts) or f"*{OPEN}: the scan saw no entry point that takes or sends value.*"
    return out


def _setup(project):
    """The commands that build and test the project from nothing, for somebody who has only its address."""
    inside = lambda *p: os.path.exists(os.path.join(project.root, *p))
    lines = ["git clone <the address of the repository> && cd <its folder>", "git checkout <the commit in scope>"]
    if project.kind == "foundry":
        lines += (["git submodule update --init --recursive"] if inside(".gitmodules") else []) + (["npm ci"] if inside("package-lock.json") else [])
        lines += ["forge build", "forge test"]
        tool = "Foundry (https://getfoundry.sh)"
    else:
        lines += ["npm ci", "npx hardhat compile", "npx hardhat test"]
        tool = "Node.js"
    if inside(places.gate(project)):
        lines.append(f"bash {places.gate(project)}      # the whole gate; it needs a copy of the forkproof skill")
    return f"You need {tool}" + (f" and solc {project.solc_version}, which it downloads by itself" if project.solc_version else "") + ".\n\n```bash\n" + "\n".join(lines) + "\n```"


def render(text, slots):
    """The template with its slots filled. A slot nobody fills is an error of the skill, not something to write."""
    def put(m):
        return slots[m.group(1)]
    return re.sub(r"\{\{(\w+)\}\}", put, text)
