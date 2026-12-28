"""Who an app is open to: the answer to "Permissionless", from who can call what, and for whom.

The app is every contract of the project, and nothing else. Four kinds of function change its state, and only the first is
asked about here:

    a person calls it          anybody (`anyone`), or whoever holds the entry it names (`own`: a position, a pool, an account)
    a key calls it             an address somebody holds. What it can do is the question "Limited powers"
    the app calls it           one contract of the project calling another. A person never does, so nobody is kept out by it
    another protocol calls it  a call back. A person reaches it by using that protocol

A function of the last three is not "closed to people", and is never counted as that. A token people bring and the protocols
the app works with are no part of it, so nothing they do is counted either.

What does keep people out, each with the line that shows it:

  - a list a key fills stands in front of something a person does FOR THEMSELVES: the call writes an entry under the
    caller's own address, or takes the caller's value and books it for an account. The same list in front of the project's
    own settings (who may set a logo, a banner, a queue) names the staff of a key: a power, and no closed door;
  - a key can make the call refuse for one account or one entry, in the contract that is called, in another contract of the
    app that the call runs, or in a call back;
  - the holder of an entry is asked for, and only a key opens such an entry. An entry anybody can open is open to anybody:
    who owns a pool, a lock or a program they opened themselves has no leave of the project, and needs none.

A name that sounds like a list or an identity check is only a hint, and is said as one.
"""
import re

LISTS = re.compile(r"(white|allow|black|block|deny|ban|permit)(ed)?_?list|^_?(is)?(blocked|banned|blacklisted|whitelisted|allowlisted|"
                   r"sanctioned|denied)$|sanction", re.I)
IDENTITY = re.compile(r"kyc|passport|civic|identity|accredited|proofofhumanity|worldid|attestation|isverified|onlyverified", re.I)
# a check of the caller whose body this reader does not hold, and whose name says that several addresses can pass it
SEVERAL = re.compile(r"role|auth|list|member|allowed|permission", re.I)
UPGRADE = re.compile(r"^(upgradeTo|upgradeToAndCall|_authorizeUpgrade|diamondCut)$")


def _names(xs, limit=4):
    xs = list(dict.fromkeys(xs))
    return ", ".join(f"`{x}`" for x in xs[:limit]) + (f" and {len(xs) - limit} more" if len(xs) > limit else "")


def _n(n, one, many=None):
    return f"{n} {one if n == 1 else many or one + 's'}"


def names_read(index, rx, entries):
    """(name, entry point) for every storage word or modifier with such a name that these entry points reach."""
    fns, out = index["functions"], []
    for e in entries:
        f = fns[str(e["fn"])]
        for x in [e["fn"]] + list(f.get("reach", {}).get("ids", [])) + list((f.get("reach", {}).get("across") or {}).get("ids", [])):
            g = fns.get(str(x))
            if g and g["where"] == "src":
                out += [(w, e) for w in [r["field"] for r in g["reads"]] + g.get("modifiers", []) if rx.search(w)]
    return out


def openers(index, entries):
    """Who can open the entry each of these calls asks the holder of: {function: (word, the calls that open one)}. `anyone`:
    a call anybody can make stores a holder; `key`: only a key's calls do; "": no such call was found (the caller's own
    account, or an address the caller hands in, which nobody has to open)."""
    fo = index.get("follow") or {}
    short = lambda i: (index["functions"].get(str(i)) or {}).get("short") or str(i)
    mine, out = {int(e["fn"]) for e in entries}, {}
    for e in entries:
        made = [w for o in (fo.get("owners") or {}).values() if int(e["fn"]) in {int(g) for g in o.get("guards") or []}
                for w in o.get("writes") or [] if int(w["entry"]) not in mine and w["who"] != "deploy"]
        free = [w for w in made if w["who"] in ("anyone", "own")]
        out[e["fn"]] = ("anyone", sorted({short(w["entry"]) for w in free})) if free else ("key", sorted({short(w["entry"]) for w in made})) if made else ("", [])
    return out


def split(dep):
    """The functions that change state, by who calls them: a person (`people`), a key, the app itself, another protocol.
    An upgrade's own functions are the subject of another question, and are left out."""
    es = [e for e in dep["entries"] if e["mutating"] and not UPGRADE.match(e["short"].split(".")[-1])]
    by = lambda *who: [e for e in es if e["who"] in who]
    return {"all": es, "people": by("anyone", "own"), "own": by("own"), "key": by("key", "unknown"), "app": by("app", "self"), "outside": by("outside")}


def barred(index, keyed):
    """The calls only the people on a list can make that do something for whoever makes them: [(entry, the list, the line)]."""
    given, out = (index.get("follow") or {}).get("given") or {}, []
    for e in keyed:
        lists = [b for b in e.get("by") or [] if b.get("list") or (not b.get("in") and b["kind"] == "key" and SEVERAL.search(b["to"]))]
        if not lists:
            continue
        # a call that only takes the caller off the list it is on is no use of the app
        does = [g for g in given.get(int(e["fn"]), given.get(str(e["fn"]), [])) if g["name"] not in {b.get("list") for b in lists}]
        if does:
            out.append((e, lists[0], next((g for g in does if g["mine"]), does[0])))
    return out


def run(index, dep):
    """{"answer", "text", "fns", "lists"}: the answer of the page, and what else asks for a list by its name."""
    by = split(dep)
    people, own, back = by["people"], by["own"], by["outside"]
    reached = people + back                                         # what a person's own call runs, here or through another protocol
    shut = [(t, e) for e in reached + by["app"] for t in e["tags"].get("pause", []) if t.get("one")]
    found = {t.get("on") for t, _ in shut}
    closed = barred(index, by["key"])
    lists = [(w, e) for w, e in names_read(index, LISTS, reached) if w not in found]
    ids = names_read(index, IDENTITY, reached)
    opens = openers(index, own)
    named = [e for e in own if opens[e["fn"]][0] == "key"]
    out = lambda answer, text, es=(): {"answer": answer, "text": text, "fns": [e["fn"] for e in es], "lists": lists + ids, "by": by}
    if not by["all"]:
        return out("yes", "No function changes state: anybody can read it, and there is nothing to ask leave for.")

    # what no person calls, said once so that a number is never read as a closed door
    apart = []
    if by["app"] or (back and people):
        n = len(by["app"]) + (len(back) if people else 0)
        whose = [w for w, x in (("another contract of the app", by["app"]), ("a contract of another protocol, calling back", back if people else [])) if x]
        apart.append(f"{_n(n, 'function is', 'functions are')} called by {' or by '.join(whose)}, never by a person")
    if by["key"]:
        apart.append(f"{_n(len(by['key']) - len(closed), 'function belongs', 'functions belong')} to a key, and what {'it' if len(by['key']) - len(closed) == 1 else 'they'} can do is told under \"Limited powers\"")
        if len(by["key"]) == len(closed):
            apart.pop()
    tail = f" Not counted here: {'; '.join(apart)}." if apart else ""

    why = []
    if closed:
        why.append("Only the people on a list that a key fills can " + "; ".join(
            f"call `{e['short']}`, which " + ("writes an entry of the caller's own" if g["mine"] else "takes the caller's value and books it for an account")
            + f" (line {g['line']} of `{g['file']}`)" + (f": the list is `{b['list']}`" if b.get("list") else f": `{b['to']}` decides")
            + (f", filled by {_names(b['filled'], 2)}" if b.get("filled") else "") for e, b, g in closed[:4]) + (f"; and {len(closed) - 4} more" if len(closed) > 4 else "") + ".")
    if shut:
        why.append("A key can shut single accounts or entries out: " + "; ".join(dict.fromkeys(f"`{e['short']}` {t['what']}" for t, e in shut[:4]))
                   + (f"; and {len(shut) - 4} more" if len(shut) > 4 else "") + ".")
    if named:
        makers = sorted({m for e in named for m in opens[e["fn"]][1]})
        why.append(f"{_names([e['short'] for e in named])} {'answers' if len(named) == 1 else 'answer'} the holder of an entry, and only a key opens one, with {_names(makers, 3)}.")
    if lists or ids:
        kinds = [k for k, x in (("a list", lists), ("an identity", ids)) if x]
        why.append(f"{_names([w for w, _ in lists + ids], 5)} is read on the way, {' or '.join(kinds)} by its name: whether it keeps people out is not decided.")

    if not people and not back:
        if by["key"]:
            return out("no", f"No function that changes state can be called by a person: {_n(len(by['key']), 'function answers', 'functions answer')} only an address somebody holds.", by["key"])
        return out("yes", "No person calls a function that changes state: one contract of the app calls another, and nothing in them chooses among people.")
    if not people and why:
        return out("partly", f"People reach it through another protocol, which calls it back. {' '.join(why)}{tail}", [e for _, e in shut] + [e for e, _, _ in closed] + [e for _, e in lists + ids])
    if not people:
        who = sorted({b["to"] for e in back for b in e.get("by") or [] if b["kind"] == "outside"})
        return out("yes", f"Anybody can use it. People reach it through another protocol, which calls it back ({_names(who, 3)}), and nothing in these contracts chooses among them.{tail}")

    n, kept = len(people), {e["fn"] for _, e in shut + lists + ids} | {e["fn"] for e in named}
    if why:
        free = [e for e in people if e["fn"] not in kept]
        rest = f" {_n(len(free), 'other function a person calls is', 'other functions a person calls are')} open to everybody." if free else ""
        return out("partly", f"{' '.join(why)}{rest}{tail}", [e for _, e in shut] + [e for e, _, _ in closed] + named + [e for _, e in lists + ids])
    text = f"Anybody can use it. {'The one function a person calls is' if n == 1 else 'Both functions a person calls are' if n == 2 else f'All {n} functions a person calls are'} open to everybody: no list of people, no identity check, nobody's leave."
    held = [e for e in own if opens[e["fn"]][0] == "anyone"]
    if held:
        makers = sorted({m for e in held for m in opens[e["fn"]][1]})
        text += f" {len(held)} of them {'answers' if len(held) == 1 else 'answer'} whoever holds the entry {'it names' if len(held) == 1 else 'they name'} (a position, a pool, a lock), and anybody can open one, with " \
                f"{_names(makers, 4)}: whoever holds an entry is a user, and nobody of the project chooses them."
    account = [e for e in own if not opens[e["fn"]][0]]
    if account:
        text += f" {_names([e['short'] for e in account])} {'answers' if len(account) == 1 else 'answer'} the person whose account or address the call names."
    return out("yes", text + tail)
