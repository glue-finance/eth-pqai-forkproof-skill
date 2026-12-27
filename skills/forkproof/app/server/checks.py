"""The audit checks: patterns found in the facts the indexer read from the compiler's program tree.

A check finds a PATTERN. It does not prove that a bug is absent, and a place it marks `look` may be perfectly right:
the point is that somebody reads that place and writes the answer down. The rules' words are in
`knowledge/checks.json`; this file only decides where each one fires.
"""
import json
import os
import re

from depend import AMM_FNS

HERE = os.path.dirname(os.path.abspath(__file__))
KNOWLEDGE = os.path.join(os.path.dirname(HERE), "knowledge")

LOCK_MOD = re.compile(r"nonreentr|noreentr|\block\b|^lock|guard|mutex", re.I)
LOCK_VAR = re.compile(r"(^|_)(locked|lock|entered|reentr\w*|_status|mutex|unlocked)$", re.I)
INIT_FN = re.compile(r"^(init|initialize|initialise|setup|__\w*init)\w*$", re.I)
INIT_GUARD = re.compile(r"initializ|initialis|onlyInit|reinit", re.I)
READ_FNS = {"balanceOf", "totalSupply", "decimals"}
# a stated limit, by its name: MAX_FEE, FEE_CAP, maxPenalty, dailyLimit
LIMIT = re.compile(r"(^|_)(MAX|MIN|CAP|LIMIT|CEILING|FLOOR|MAXIMUM|MINIMUM)(_|$)|^(max|min)(imum)?[A-Z]|[a-z](Cap|Limit|Max|Min|Ceiling)$")
MOVES = {"extcall", "lowcall", "valuecall", "stipend", "safeerc"}

# fact kind -> rule id, for the checks that are one fact, one hit
SIMPLE = {
    "gasleft": "GAS-1", "gasopt": "GAS-2", "stipend": "GAS-3", "yulgas": "GAS-4", "writeInCatch": "CALL-3",
    "origin": "ID-1", "originAuth": "ID-1", "originIsSender": "ID-1", "codecheck": "ID-2", "ecrecover": "SIG-1", "sig1271": "SIG-1",
    "permit": "SIG-2", "blocknumber": "TIME-1", "tscast": "TIME-2", "blockhash": "TIME-3", "blobhash": "TIME-3",
    "prevrandao": "TIME-3", "ownbalance": "BAL-1", "tstore": "STORE-1", "create": "DEPLOY-1", "precompile": "PRE-1",
    "selfdestruct": "SD-1", "ercNoRet": "TOK-1", "ercBool": "TOK-4", "muldiv": "MATH-1", "divmul": "MATH-2", "downcast": "MATH-3",
    "unchecked": "MATH-4", "encodePacked": "HYG-4", "asm": "HYG-5", "requireStr": "HYG-1", "revertStr": "HYG-1",
}
DETECTORS = set(SIMPLE.values()) | {"CALL-1", "CALL-2", "CALL-4", "STORE-2", "DEPLOY-2", "DELEG-1", "TOK-2", "TOK-3",
                                    "LIVE-1", "LIVE-2", "LIVE-3", "RE-1", "ACC-1", "ACC-2", "ACC-3", "ACC-4", "ACC-5", "ORACLE-4", "HYG-2",
                                    "HYG-3", "HYG-6", "ORACLE-1", "ORACLE-2", "ORACLE-3", "COMP-1", "ACC-6", "CALL-5", "MATH-5", "MATH-6", "RE-2"}
# solc 0.8.28 to 0.8.33 with the IR pipeline: `delete` of a transient variable and of a storage variable of the same
# type share one helper, so one of the two clears the wrong kind of storage (fixed in 0.8.34)
BAD_DELETE = {(0, 8, m) for m in range(28, 34)}

def _name(text):
    """`feed` out of `feed`, `IFeed(feed)` or `IERC20(address(token))`; an empty string for anything longer."""
    t = (text or "").replace(" ", "")
    while True:
        m = re.match(r"^\w+\((.*)\)$", t)
        if not m:
            break
        t = m.group(1)
    return t if re.match(r"^\w+$", t) else ""


def _key(b):
    """The name a guard's address goes by: the place it is stored at when the reader found one (`Seats.chair`), else the
    bare name in the comparison's own text."""
    return b["to"] if b.get("place") else _name(b["to"])


def load_rules():
    with open(os.path.join(KNOWLEDGE, "checks.json"), encoding="utf-8") as fh:
        return json.load(fh)


def run(index, project):
    """{"groups", "rules", "hits", "summary", "sizes"} for an index."""
    know = load_rules()
    rules = {r["id"]: r for r in know["rules"]}
    fns = index["functions"]
    hits = {}

    def text_at(path, line):
        return _line(project, path, line)

    def add(rule, fn, line, msg="", sev=None, at=None):
        """`at` names a place that is no function (a contract), so that its answer stays when the sentence about it changes."""
        if rule not in rules:
            return
        r = rules[rule]
        key = f"{rule}|{fn['key'] if fn else at or msg}"
        h = hits.get(key)
        if h is None:
            h = hits[key] = {
                "key": key, "rule": rule, "sev": sev or r["sev"], "group": r["group"],
                "fn": fn["id"] if fn else None, "short": fn["short"] if fn else "", "contract": fn["contract"] if fn else "",
                "file": fn["file"] if fn else "", "line": line, "lines": [], "msgs": [], "hash": fn["hash"] if fn else "",
            }
        if line and line not in h["lines"]:
            h["lines"].append(line)
        if msg and msg not in h["msgs"]:
            h["msgs"].append(msg)
        if sev and _rank(sev) > _rank(h["sev"]):
            h["sev"] = sev

    # every stored address the contracts call, and one function that calls it
    callees = {}
    for fn in fns.values():
        if fn["where"] != "src" or fn["contractKind"] == "interface":
            continue
        for f in fn["facts"]:
            nm = _name(f.get("toText", "")) if f["k"] == "extcall" else _name(f.get("to", "")) if f["k"] in ("lowcall", "valuecall", "stipend") else ""
            # a call made on a local copy of a stored address (`address to = implementation; … delegatecall(…, to, …)`) is a
            # call of the stored address
            for nm in {nm, f.get("atName", "") if f["k"] in ("extcall", "lowcall") else ""}:
                if nm and nm not in ("this", "msg"):
                    callees.setdefault(nm, fn["short"])

    # the stored addresses that say who may call: contract -> {variable: one function it guards}. A contract shares them
    # with the contracts it inherits from and with those that inherit from it
    own_roles, role_of = {}, {}
    for fn in fns.values():
        if fn["where"] == "src" and fn.get("entry"):
            for b in fn["guard"]["by"]:
                if (b.get("state") or b.get("place")) and _key(b):
                    own_roles.setdefault(fn["contract"], {}).setdefault(_key(b), fn["short"])
    for cname, c in index["contracts"].items():
        role_of.setdefault(cname, {}).update(own_roles.get(cname, {}))
        for base in c.get("linearNames", []):
            for nm, short in own_roles.get(cname, {}).items():
                role_of.setdefault(base, {}).setdefault(nm, short)
            for nm, short in own_roles.get(base, {}).items():
                role_of[cname].setdefault(nm, short)

    # what a function can replace after creation, the contracts that ask a token or a feed for its decimals, and the
    # roles no function replaces
    rewritten, asks_decimals, fixed_roles = set(), set(), {}
    for fn in fns.values():
        if fn["kind"] != "constructor":
            rewritten.update(w["field"] for w in fn["writes"])
        if any(f["k"] == "extcall" and f.get("fn") == "decimals" for f in fn["facts"]):
            asks_decimals.add(fn["contract"])

    ours = [fn for fn in fns.values() if fn["where"] == "src" and fn["contractKind"] != "interface"]
    inside = lambda fn: [fn] + [x for x in (fns.get(str(i)) for i in (fn.get("reach") or {}).get("ids", [])) if x]
    entries = [fn for fn in ours if fn.get("entry") and fn.get("mutating") and fn["kind"] == "function"]
    locked = lambda fn: next((m for m in fn.get("modifiers", []) if LOCK_MOD.search(m)), None)
    # the lock an internal function runs under, when every entry point that reaches it carries one
    doors = {}
    for e in entries:
        for i in (e.get("reach") or {}).get("ids", []):
            doors.setdefault(i, []).append(locked(e))
    # whose answer is used somewhere: the functions of the project called for what they return
    asked = {c["to"] for fn in ours for c in fn["calls"] if not c.get("dropped")}
    # the sums `share * (total - mark)`: what a share earned since the mark (a reward, a fee, an interest)
    earns = {}
    for fn in ours:
        for q in fn.get("earns", []):
            earns.setdefault((q["share"], q["mark"]), dict(q, fn=fn["short"]))

    for fn in fns.values():
        if fn["where"] != "src" or fn["contractKind"] == "interface":
            continue
        facts = fn["facts"]
        kinds = [f["k"] for f in facts]
        view = fn["mutability"] in ("view", "pure")
        mods = fn.get("modifiers", [])
        for f in facts:
            k = f["k"]
            if k in SIMPLE:
                msg = ""
                if k == "downcast":
                    if f.get("fits"):
                        continue                    # the code shows that the value fits: shifted, masked, or compared with the width's largest value
                    msg = f"{f.get('frm', '?')} to {f.get('to', '?')}"
                    if f.get("near"):
                        msg += f"; the value is compared with `{f['near'][1]}` on line {f['near'][0]}: read whether that bound fits the narrower type"
                elif k in ("muldiv", "divmul"):
                    msg = f.get("text", "")
                elif k == "create":
                    msg = f"{f.get('how', '')} {f.get('what', '')}".strip()
                elif k == "precompile":
                    msg = f"precompile {f.get('what', '')}"
                elif k == "codecheck":
                    msg = "." + f.get("what", "code") if f.get("what") in ("code", "codehash") else f.get("what", "")
                elif k == "stipend":
                    msg = f".{f.get('op')} to {f.get('to')}"
                elif k == "asm":
                    msg = ", ".join(f.get("ops", [])[:8])
                elif k == "tstore":
                    msg = "tstore"
                elif k == "permit":
                    msg = "permit()"
                elif k in ("ecrecover", "sig1271"):
                    msg = "ecrecover" if k == "ecrecover" else "isValidSignature"
                elif k in ("gasleft", "blocknumber", "blockhash", "blobhash", "prevrandao", "ownbalance", "selfdestruct", "origin",
                           "originAuth", "originIsSender"):
                    msg = {"gasleft": "gasleft()", "blocknumber": "block.number", "blockhash": "blockhash()", "blobhash": "blobhash()",
                           "prevrandao": "block.prevrandao", "ownbalance": "address(this).balance", "selfdestruct": "selfdestruct",
                           "origin": "tx.origin", "originAuth": "tx.origin decides who may act",
                           "originIsSender": "msg.sender is compared with tx.origin: a test for a caller without code"}[k]
                elif k in ("ercNoRet", "ercBool"):
                    msg = f"{f.get('to')}.{f.get('fn')}"
                add(SIMPLE[k], fn, f["line"], msg)
            elif k == "try":
                if f.get("fn") in READ_FNS and not view:
                    add("CALL-4", fn, f["line"], f"try {f.get('fn')}")
                else:
                    add("CALL-1", fn, f["line"], f"try ... {f.get('fn')}")
            elif k == "lowcall":
                if f.get("checked") is not True:
                    what = "result not tested" if f.get("checked") is False else "in assembly: read how the result is used"
                    add("CALL-2", fn, f["line"], f"{f.get('op')} {f.get('to', '')}: {what}".strip())
                if f.get("inLoop") and "staticcall" not in f.get("op", ""):
                    add("LIVE-2", fn, f["line"], f"{f.get('op')} in a loop")
            elif k == "delegatecall" and not f.get("fixed"):
                add("DELEG-1", fn, f["line"])
            elif k == "loop" and f.get("over"):
                add("LIVE-1", fn, f["line"], f"bounded by `{f['over']}`", sev="note" if view else None)
            elif k == "extcall":
                if f.get("inLoop") and not f.get("view"):
                    add("LIVE-2", fn, f["line"], f"{f.get('to')}.{f.get('fn')} in a loop")
                if f.get("fn") in AMM_FNS and not f.get("self"):
                    add("ORACLE-3", fn, f["line"], f"{f.get('to')}.{f.get('fn')}()")
            elif k == "feedread":
                if not f.get("age"):
                    add("ORACLE-1", fn, f["line"], f"{f.get('to')}.{f.get('fn')}(): " + (
                        "this read carries no time at all" if f.get("fn") == "latestAnswer" else
                        "the time of the answer is kept and never read" if f.get("kept") else "the time of the answer is thrown away"))
                if f.get("cast") and not f.get("signChecked"):
                    add("ORACLE-2", fn, f["line"], f"the answer of {f.get('to')}.{f.get('fn')}() is cast to an unsigned number and never compared with zero")
            elif k == "safeerc" and f.get("inLoop"):
                add("LIVE-2", fn, f["line"], f"{f.get('fn')} in a loop")
            elif k == "valuecall":
                if "msg.sender" not in f.get("to", "") and "_msgSender" not in f.get("to", ""):
                    add("LIVE-3", fn, f["line"], f"to {f.get('to') or 'an address'}")
                if f.get("inLoop"):
                    add("LIVE-2", fn, f["line"], "a payment in a loop")
            elif k == "writeAfterCall":
                through = doors.get(fn["id"], [])
                lock = locked(fn) or (through[0] if through and all(through) and not fn.get("entry") else None)
                add("RE-1", fn, f["line"], f"writes `{f.get('what')}` after a call out" + (f", made in `{f['via']}`" if f.get("via") else "")
                    + (f"; runs under the modifier `{lock}`" if lock else ""), sev="note" if lock else None)
            elif k == "divAfterCut":
                add("MATH-6", fn, f["line"], f"divides by `{f.get('what')}`, which this call has just lowered, and never compares it with zero")

        # a feed's answer scaled by a fixed power of ten, in a contract that asks nobody for decimals
        sc = next((f for f in facts if f["k"] == "scale"), None)
        if sc and fn["contract"] not in asks_decimals:
            near = [fn] + [fns.get(str(c["to"])) for c in fn["calls"]]
            if any(q["k"] == "feedread" for x in near if x for q in x["facts"]):
                add("ORACLE-4", fn, sc["line"], f"`{sc.get('text', '')}`: a fixed scale of 10^{sc.get('by')}")
        # an answer thrown away that another caller needs: what a function that takes value in, or measures it, found
        for c in fn["calls"]:
            to = fns.get(str(c["to"]))
            if c.get("dropped") and to and to["where"] == "src" and c["to"] in asked and to["mutability"] not in ("view", "pure") \
                    and any(q.get("fn") in ("balanceOf", "transferFrom", "safeTransferFrom") for x in inside(to) for q in x["facts"]):
                add("CALL-5", fn, c["line"], f"the answer of `{to['short']}` is thrown away here, and used elsewhere")
        # an entry point without the lock its siblings carry
        if fn in entries and not locked(fn) and MOVES & {q["k"] for x in inside(fn) for q in x["facts"] if not q.get("view") and "staticcall" not in q.get("op", "")} \
                and not any(LOCK_VAR.search(w["field"].split(".")[-1]) for x in inside(fn) for w in x["writes"]) \
                and not any(LOCK_MOD.search(x["name"]) for x in inside(fn)[1:]):
            peers = sorted({e["short"].split(".")[-1] for e in entries if e["contract"] == fn["contract"] and locked(e)})
            if peers:
                add("RE-2", fn, fn["line"], f"calls out without the lock that {', '.join('`' + x + '`' for x in peers[:4])}" + (f" and {len(peers) - 4} more" if len(peers) > 4 else "") + (" carry" if len(peers) > 1 else " carries"),
                    sev=None if fn["guard"]["open"] else "note")
        # a share changed, and what it earned so far not settled first
        if fn in entries and earns:
            wrote = [(w, x) for x in inside(fn) for w in x["writes"]]
            parts = {w.get("part") or w.get("decl") for w, _ in wrote}
            whole = " ".join(index["decls"].get(str(w.get("decl")), {}).get("type", "") for w, _ in wrote if not w.get("part"))
            for (share, mark), q in earns.items():
                owner = q["shareName"].split(".")[0]
                if share in parts and mark not in parts and not ("." in q["shareName"] and re.search(r"\b" + re.escape(owner) + r"\b", whole)):
                    w, x = next((w, x) for w, x in wrote if (w.get("part") or w.get("decl")) == share)
                    add("MATH-5", fn, w["line"] if x is fn else fn["line"],
                        f"changes `{q['shareName']}` and leaves `{q['markName']}`: `{q['fn']}` then counts the past at the new share")
        # pulls without a measurement, and a lone read of the contract's own token balance
        pulls = [f for f in facts if (f["k"] == "extcall" and f.get("fn") == "transferFrom") or (f["k"] == "safeerc" and f.get("fn") == "safeTransferFrom")]
        pulls += [{"line": e["line"]} for e in fn.get("encodes", []) if fns.get(str(e["to"]), {}).get("name") == "transferFrom"]
        own_bal = [f for f in facts if f["k"] == "extcall" and f.get("fn") == "balanceOf" and f.get("thisArg")]
        if pulls and not own_bal and not view:
            add("TOK-2", fn, pulls[0]["line"])
        if len(own_bal) == 1:
            add("TOK-3", fn, own_bal[0]["line"])
        # a lock kept in ordinary storage
        for w in fn["writes"]:
            if LOCK_VAR.search(w["field"].split(".")[-1]):
                add("STORE-2", fn, w["line"], f"`{w['field']}`")
        # an initialiser anyone can call
        if fn.get("entry") and fn.get("mutating") and INIT_FN.match(fn["name"]) and fn["guard"]["open"]:
            guarded = any(INIT_GUARD.search(m) for m in mods) or any(INIT_GUARD.search(r["field"]) for r in fn["reads"] + fn["writes"])
            if not guarded and fn["writes"]:
                add("ACC-1", fn, fn["line"])
        # a role anyone can take: open to all, and it writes the variable that says who may call another function. One
        # that reads the variable too is left alone: it may allow the first call only, or check the holder's signature
        elif fn.get("entry") and fn.get("mutating") and fn["guard"]["open"] and fn["kind"] == "function":
            runs = [fn] + [x for x in (fns.get(str(i)) for i in (fn.get("reach") or {}).get("ids", [])) if x]
            read = {q["field"] for x in runs for q in x["reads"]}
            for x in runs:
                for w in x["writes"]:
                    gated = role_of.get(fn["contract"], {}).get(w["field"])
                    if gated and w["field"] not in read:
                        add("ACC-1", fn, w["line"] if x is fn else fn["line"],
                            f"anyone may call it, and it writes `{w['field']}`, which says who may call `{gated}`")
        # A key that can send value out: only an address somebody holds may call the entry point (a stored address that can
        # be written again, `owner()`, a role, or an address fixed for good whose holder the code does not say), and it or
        # a function it runs moves tokens or coin. Another contract of the project, a fixed outside contract calling
        # back and the contract itself are no key. An entry point that works once is a step of the setup, no power.
        if fn.get("entry") and fn.get("mutating") and not fn["guard"]["open"] and fn["kind"] == "function":
            keys = [g for g in fn["guard"]["by"] if g.get("kind", "key") in ("key", "unknown")]
            people = [g["to"] for g in keys] + fn["guard"]["modifiers"]
            once = bool(fn["guard"].get("once"))
            sent = None
            for x in ([fn] + [fns.get(str(i)) for i in (fn.get("reach") or {}).get("ids", [])]) if people and not once else []:
                if not x or x["where"] != "src":
                    continue
                f2 = next((q for q in x["facts"] if (q["k"] == "extcall" and q.get("fn") == "transfer") or q["k"] == "valuecall"
                           or (q["k"] == "safeerc" and q.get("fn") == "safeTransfer")), None)
                if f2 is None and any(fns.get(str(e["to"]), {}).get("name") == "transfer" for e in x.get("encodes", [])):
                    f2 = {"line": x["line"]}
                if f2:
                    sent = (x, f2["line"])
                    break
            if sent:
                who = ", ".join(people)
                add("ACC-2", fn, sent[1] if sent[0] is fn else fn["line"],
                    f"only {who} may call it" + ("" if sent[0] is fn else f"; the send is in `{sent[0]['short']}`"))
            # what the key can replace: an address this contract calls (ACC-3), or the key itself in one step (ACC-4)
            held = {_key(g): g.get("kind", "key") for g in keys}
            moved = {_key(g) for g in keys if g.get("moved")}
            for nm in sorted(held):
                # a key whose every entry point works once is used up by the setup: nothing is left to hand over; a key an
                # entry point that can be used again writes can be handed over, whatever name that function reaches it by
                if nm and nm not in rewritten and nm not in moved and not once:
                    first = fixed_roles.get((fn["contract"], nm))
                    if first is None or fn["line"] < first[0]["line"]:
                        fixed_roles[(fn["contract"], nm)] = (fn, held[nm])
            for x in ([fn] + [fns.get(str(i)) for i in (fn.get("reach") or {}).get("ids", [])]) if people and not once else []:
                for q in (x or {}).get("facts", []):
                    if q["k"] != "assignParam":
                        continue
                    if q["what"] in held:
                        # written in a function this one runs: an entry point that takes no argument of that type passes
                        # a value of its own (`_seat(address(0))` gives the key up), and replaces it by no argument
                        if x is not fn and not any(p_[0] == q.get("type") for p_ in fn.get("params", [])):
                            continue
                        add("ACC-4", fn, q["line"], f"`{q['what']}` is replaced by an argument, in one call")
                    elif q["what"] in callees:
                        add("ACC-3", fn, q["line"], f"`{q['what']}` is set here and called in `{callees[q['what']]}`")
        # a state change nobody can see from outside
        if fn.get("entry") and fn.get("mutating") and fn["kind"] == "function" and fn["reach"].get("writes") and not fn["reach"].get("events"):
            add("HYG-6", fn, fn["line"])
        # an entry point without a stated promise
        if fn.get("entry") and not fn["natspec"]["notice"] and "@inheritdoc" not in fn["doc"] and fn["kind"] == "function":
            add("HYG-2", fn, fn["line"])

    # a limit that is stated and that no line of the contracts reads
    used = {r[3] for p, refs in index["refs"].items() if index["files"].get(p, {}).get("where") == "src" for r in refs}
    read = {q.get("decl") for fn in ours for q in fn["reads"]}
    for i, d in sorted(index["decls"].items(), key=lambda kv: (kv[1].get("file", ""), kv[1].get("line", 0))):
        if d["kind"] in ("constant", "immutable", "state") and index["files"].get(d["file"], {}).get("where") == "src" and LIMIT.search(d["name"]) \
                and (int(i) not in used or (d["kind"] == "state" and int(i) not in read)):
            msg = f"`{d['contract']}.{d['name']}` is a limit by its name, and no function reads it"
            add("ACC-6", None, 0, msg)
            hits[f"ACC-6|{msg}"].update(file=d["file"], line=d["line"], lines=[d["line"]], contract=d["contract"])

    # a role that is set at creation and that no function replaces or gives up
    for (cname, nm), (fn, kind) in sorted(fixed_roles.items()):
        add("ACC-5", fn, fn["line"], f"`{nm}` is set when {cname} is created, and no function replaces it or gives it up" if kind == "key" else
            f"`{nm}` is fixed when {cname} is created and no function replaces it. The code does not say whether a person or a contract holds it")

    # a floating pragma, when the build pins no compiler either
    if not project.solc_version:
        floating = sorted(p for p, m in index["files"].items() if m["where"] == "src" and re.search(r"[\^><]", m.get("pragma", ""))
                          and any(c["file"] == p and c["kind"] == "contract" and not c["abstract"] for c in index["contracts"].values()))
        if floating:
            add("HYG-3", None, 0, "no compiler is pinned in the build configuration, and these files float: " + ", ".join(floating[:6]))
            hits[f"HYG-3|no compiler is pinned in the build configuration, and these files float: " + ", ".join(floating[:6])]["file"] = floating[0]

    # a compiler that clears the wrong kind of storage
    if _version(project.solc_version) in BAD_DELETE and str(project.profile.get("via_ir", "")).lower() == "true":
        per = {}
        for fn in fns.values():
            if fn["where"] == "src" and fn["contractKind"] != "interface":
                for f in fn["facts"]:
                    if f["k"] == "clear" or (f["k"] == "tstore" and f.get("clear")):
                        per.setdefault(fn["contract"], {}).setdefault(f["k"], (fn, f["line"]))
        for cname, got in sorted(per.items()):
            if "clear" in got and "tstore" in got:
                fn, line = got["tstore"]
                add("COMP-1", fn, line, f"{cname} deletes a transient variable here and a storage variable in `{got['clear'][0]['short']}`; "
                                        f"solc {project.solc_version} with via_ir")

    # sizes, when a build exists
    sizes = project.runtime_sizes()
    # a project that wrote `"sizeLimits": "eip-7954"` in its settings chose the chains that run it, and its size gate
    # (check_sizes.py) holds that limit: a runtime between the two limits is then a fact to know, not a question
    chosen = str(project.config.get("sizeLimits") or "").lower() == "eip-7954"
    for name, s in sorted(sizes.items()):
        c = index["contracts"].get(name)
        s["stateGas"] = (s["runtime"] + 120) * 1530
        s["file"] = c["file"] if c else ""
        if s["runtime"] > 24576:
            sev = "fail" if s["runtime"] > 65536 else "note" if chosen else "look"
            msg = (f"{name}: {s['runtime']:,} bytes of runtime, over 65,536 (EIP-7954, scheduled): it cannot be deployed on any chain"
                   if sev == "fail" else
                   f"{name}: {s['runtime']:,} bytes of runtime, over 24,576 (EIP-170, today's limit); it fits only chains that run EIP-7954"
                   + (", which this project's settings name as its limit (`sizeLimits`)" if chosen else ""))
            add("DEPLOY-2", None, 0, msg, sev=sev, at=name)
            hits[f"DEPLOY-2|{name}"]["file"] = s["file"]
            hits[f"DEPLOY-2|{name}"]["contract"] = name

    # the reader's answers
    answers = (project._read_json(os.path.join(project.root, ".forkproof", "review.json")) or {}).get("answers", {})
    out = []
    for h in hits.values():
        h["lines"].sort()
        h["line"] = h["lines"][0] if h["lines"] else h["line"]
        h["text"] = text_at(h["file"], h["line"]) if h["file"] and h["line"] else ""
        a = answers.get(h["key"])
        if a is None and h["rule"] == "DEPLOY-2" and h.get("contract"):
            # an answer written with version 1.0.0 stands under the sentence that held the size in bytes: it is read for
            # its contract, the newest one when the contract was answered at more than one size
            a = max((v for k, v in answers.items() if k.startswith(f"DEPLOY-2|{h['contract']}: ") and isinstance(v, dict)),
                    key=lambda v: str(v.get("at", "")), default=None)
        if a:
            h["answer"] = {"state": a.get("state", ""), "note": a.get("note", ""), "at": a.get("at", ""), "by": a.get("by", ""),
                           "stale": bool(h["hash"]) and a.get("hash", "") != h["hash"]}
        out.append(h)
    order = {r["id"]: i for i, r in enumerate(know["rules"])}
    out.sort(key=lambda h: (-_rank(h["sev"]), order.get(h["rule"], 999), h["file"], h["line"]))

    by_sev = {"fail": 0, "look": 0, "note": 0}
    open_looks = answered = 0
    for h in out:
        by_sev[h["sev"]] += 1
        if h["sev"] in ("fail", "look"):
            a = h.get("answer")
            if a and a["state"] in ("ok", "issue") and not a["stale"]:
                answered += 1
            else:
                open_looks += 1
    per_rule = {}
    for h in out:
        per_rule[h["rule"]] = per_rule.get(h["rule"], 0) + 1
    return {"severities": know["severities"], "groups": know["groups"], "rules": know["rules"], "hits": out,
            "summary": {"fail": by_sev["fail"], "look": by_sev["look"], "note": by_sev["note"], "open": open_looks,
                        "answered": answered, "rulesRun": len(know["rules"]),
                        "rulesClean": len([r for r in know["rules"] if r["id"] not in per_rule])},
            "perRule": per_rule, "sizes": sizes}


def waiting(hits):
    """The places that still wait for a person, as two lists: the places that break a rule, and the places to read.

    A place that breaks a rule waits until somebody wrote why it is right there: one recorded as an issue still breaks
    the rule. A place to read waits until it has an answer, "right" or "an issue". An answer written about a function
    that changed since is no answer. `review.py --check` and `check_docs.py` both count with this body, so the two say
    the same numbers."""
    def said(h, *states):
        a = h.get("answer")
        return bool(a) and a.get("state") in states and not a.get("stale")
    return ([h for h in hits if h["sev"] == "fail" and not said(h, "ok")],
            [h for h in hits if h["sev"] == "look" and not said(h, "ok", "issue")])


def _version(text):
    m = re.match(r"^\D*(\d+)\.(\d+)\.(\d+)", text or "")
    return tuple(int(x) for x in m.groups()) if m else None


def _rank(sev):
    return {"note": 0, "look": 1, "fail": 2}.get(sev, 0)


_cache = {}


def _line(project, path, line):
    full = os.path.join(project.root, path)
    try:
        mt = os.path.getmtime(full)
        ent = _cache.get(full)
        if not ent or ent[0] != mt:
            with open(full, encoding="utf-8") as fh:
                ent = _cache[full] = (mt, fh.read().split("\n"))
        return ent[1][line - 1].strip()[:200] if 0 < line <= len(ent[1]) else ""
    except OSError:
        return ""
