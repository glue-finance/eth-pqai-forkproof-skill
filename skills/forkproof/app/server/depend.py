"""The on-chain / off-chain map: what an app needs, besides its own code, in order to run.

Read from the same facts as the checks. For every entry point and for the app as a whole it answers, in plain words:
does this run from its own state alone, does it call other contracts, does something outside the chain have to bring
a fact in or press a step, and does a key held outside the chain decide anything.

Who may call an entry point is said by what the caller is compared with, never by a name: `anyone`; `own`, anybody for
the entry that is theirs; `key`, an address somebody holds (it can be written again, it is read from a call such as
`owner()`, it is an access-control role); `unknown`, an address fixed for good whose holder the code does not say; `app`,
another contract of the project; `outside`, a fixed contract of another protocol that calls back; `self`. Only `key` and
`unknown` are powers of a person. A pause is a stored value that makes an entry point refuse and that a key can write. A
way out pays the caller, a receiver the caller names or the owner of an entry; a payment into a fixed contract is none.

The app is every contract of the project. A token people bring and a contract of another protocol are what it works with:
they are named, and nothing here is counted against the app for them. What runs outside the chain besides the contracts (an
interface, a database, a node) is no subject of this map. What the contracts themselves wait for, and do not name (the
operator of a feed, a bot that presses a step), the builder can write in `.forkproof/dependencies.json`; it is shown beside
what was found.
"""
import json
import os
import re

import belongs
import powers
import samekey
import whole

HERE = os.path.dirname(os.path.abspath(__file__))
KNOWLEDGE = os.path.join(os.path.dirname(HERE), "knowledge")

ORACLE_FNS = {"latestRoundData", "latestAnswer", "getRoundData", "latestTimestamp", "getPrice", "getPriceUnsafe",
              "getPriceNoOlderThan", "getEmaPrice", "getEmaPriceNoOlderThan", "peek", "getAssetPrice",
              "getUnderlyingPrice", "priceOf", "readDataFeed", "getValue", "consult", "getQuote"}
ORACLE_NAMES = re.compile(r"aggregator|pricefeed|oracle|pyth|chronicle|redstone|api3|uma\b|datafeed|sequenceruptime", re.I)
# a contract called a feed or a source of prices or rates, and a question with the word price in it (`price()`, `oraclePrice()`). The
# price of a vault's own share is worked out by that vault from what it holds, and is no report by anybody
FEED_NAMES = re.compile(r"(?:^I?|[a-z\d_])(?:Feed|PriceSource|PriceProvider|RateSource|RateProvider)(?:s|V?\d+)?(?:$|[A-Z_])")
PRICE_FNS = re.compile(r"^(?!.*(?:share|sqrt|virtual|spot))(?!_?(?:set|update|push|report|submit|post))_?[a-z]*price(?:$|Of$|For$|In[A-Z]|Of[A-Z]|USD|Usd|E\d|X\d|WAD|Wad|Data$|s$)", re.I)
AMM_FNS = {"slot0", "getSlot0", "getReserves", "observe", "getAmountsOut", "getAmountsIn", "getAmountOut", "getAmountIn",
           "get_virtual_price", "get_dy", "getPoolTokens", "getSqrtPriceX96", "quoteExactInputSingle", "quoteExactInput",
           "getPoolState", "currentTick", "price0CumulativeLast", "price1CumulativeLast", "getSpotPrice", "calc_withdraw_one_coin"}
TOKEN_FNS = {"transfer", "transferFrom", "approve", "balanceOf", "totalSupply", "decimals", "allowance", "mint", "burn",
             "burnFrom", "safeTransferFrom", "ownerOf", "setApprovalForAll", "permit", "deposit", "withdraw"}
TOKEN_NAMES = re.compile(r"erc20|erc721|erc1155|erc4626|token|weth|\bcoin\b|nft", re.I)
PRESS = re.compile(r"^_?(harvest|poke|sync|update|rebalance|compound|checkpoint|accrue|settle|distribute|rotate|"
                   r"liquidat|process|finali[sz]e|rebase|trigger|crank|advance|roll|skim|sweep|drip|notify|collect|"
                   r"execute|performUpkeep|keep|tend|report|flush|kick|push|distribut|release|unlock|tick)", re.I)
AUTOMATION = re.compile(r"^(checkUpkeep|performUpkeep|checker|exec)$")
BRIDGE = re.compile(r"bridge|layerzero|lzreceive|lzcompose|ccip|wormhole|axelar|hyperlane|crosschain|cross_chain|"
                    r"messenger|relaymessage|onoftreceived|sgreceive|xreceive|receivemessage|l1message|l2message|"
                    r"interchain|outbox|inbox", re.I)
MERKLE = re.compile(r"merkle|proof", re.I)
UPGRADE = re.compile(r"upgradeable|uups|proxy|beacon|initializable|diamond|erc1967", re.I)
UPGRADE_FN = re.compile(r"^(upgradeTo|upgradeToAndCall|_authorizeUpgrade|diamondCut|setImplementation|upgrade)$")
# the kinds an older `.forkproof/dependencies.json` can name for a part outside the contracts: read over, and said nowhere
RETIRED = {"frontend", "indexer", "server", "rpc", "sequencer", "storage"}
# signs that the code of the app can be replaced. The first two are certain; the last only says that the contract is
# written to sit behind a proxy, which may be one that can be replaced or a plain clone that cannot
UPGRADE_SURE = re.compile(r"^(upgradeTo|upgradeToAndCall|_authorizeUpgrade|diamondCut)$")
UPGRADE_BASE = re.compile(r"^(UUPS\w*|UpgradeableBeacon|I?DiamondCut\w*|I?DiamondWritable\w*|SolidStateDiamond|ERC1967\w*|\w*Proxy)$")
UPGRADE_NEW = re.compile(r"\b(ERC1967\w*Proxy|Transparent\w*Proxy|UUPS\w*Proxy|\w*Beacon\w*Proxy|Upgradeable\w*Proxy|UpgradeableBeacon|ProxyAdmin|Diamond)\b")
UPGRADE_SCRIPT = re.compile(r"\bnew\s+" + UPGRADE_NEW.pattern[2:] + r"|\b(deployProxy|deployBeacon(?:Proxy)?|upgradeProxy|upgradeBeacon|deployUUPSProxy|"
                            r"deployTransparentProxy|Upgrades\.\w+)\s*\(|\bproxyContract\s*:")
BEHIND_PROXY = re.compile(r"^(Initializable|\w+Upgradeable)$")
# a modifier with such a name is said to look like a pause only where the scan could not read what it checks
PAUSE = re.compile(r"paus|frozen|freez|shutdown|halt|killswitch|circuit", re.I)
RAW_PRICE = re.compile(r"slot0|price|sqrt|tick|reserve|spot|liquidity|rate", re.I)
# an entry point that takes value in under such a name is read as a way in, whatever it pays back (change, a reward)
ENTERS = re.compile(r"^(stake|deposit|donate|lock|add|supply|mint|wrap|buy|fund|provide|join|bond|create|open|launch|feed|"
                    r"contribute|subscribe|register|enter|top)", re.I)
LEAVES = re.compile(r"^(withdraw|redeem|exit|claim|leave|remove|sell|burn|release|refund|un[a-z]{3,})", re.I)
USER = ("caller", "named", "owner")
AUDIENCE = {"anyone": "anybody", "own": "anybody, each for the entry that is theirs", "key": "an address somebody holds",
            "unknown": "an address fixed for good, whose holder the code does not say", "app": "another contract of the app",
            "outside": "a fixed contract of another protocol, calling back", "self": "the contract itself"}
VRF = re.compile(r"vrf|randomness|randomwords|fulfillrandom|requestrandom", re.I)


def load():
    with open(os.path.join(KNOWLEDGE, "dependencies.json"), encoding="utf-8") as fh:
        return json.load(fh)


def written(project):
    """What `.forkproof/dependencies.json` holds, or nothing when it is no object: the file may be anybody's."""
    got = project._read_json(os.path.join(project.root, ".forkproof", "dependencies.json"))
    return got if isinstance(got, dict) else {}


def audience_of(g):
    """Who may call, from the guard the index read: see the head of this file."""
    kinds = [b.get("kind", "key") for b in g.get("by", [])]
    if g.get("modifiers") or "key" in kinds:
        return "key"
    return next((k for k in ("unknown", "outside", "app", "self") if k in kinds), "own" if g.get("own") else "anyone")


def run(index, project):
    know = load()
    kinds = {k["id"]: k for k in know["kinds"]}
    theirs, index = index, whole.of(index)            # what a contract inherits from a library is a part of it
    fns = index["functions"]
    contracts = index["contracts"]
    src_fns = {i: f for i, f in fns.items() if f["where"] == "src" and f["contractKind"] != "interface"}
    own_types = set(index.get("ownTypes") or ()) | {c["name"] for c in contracts.values() if c["where"] == "src" and c["kind"] == "contract"}
    standard = lambda t: bool(contracts.get(t, {}).get("standard"))

    # evidence per function: kind -> [ {line, what} ]
    ev = {}

    def mark(fid, kind, line, what):
        what = re.sub(r"(\w)@[^\s()]+\.sol\b", r"\1", what)   # a name two files share carries its file after an @
        ev.setdefault(fid, {}).setdefault(kind, [])
        if not any(e["line"] == line and e["what"] == what for e in ev[fid][kind]):
            ev[fid][kind].append({"line": line, "what": what})

    def classify(fid, line, to, fn, label):
        """What a call to another contract is, by the type of the contract that receives it. The name of the function
        alone says nothing: a pool has a `transfer` and a `balanceOf` of its own."""
        if fn in ORACLE_FNS or ORACLE_NAMES.search(to) or to not in own_types and fn not in AMM_FNS and (FEED_NAMES.search(to) or PRICE_FNS.match(fn)):
            mark(fid, "oracle", line, f"{to}.{fn}()")
        elif fn in AMM_FNS:
            mark(fid, "ammprice", line, f"{to}.{fn}()")
        elif VRF.search(to) or VRF.search(fn):
            mark(fid, "random", line, f"{to}.{fn}()")
        elif BRIDGE.search(to) or BRIDGE.search(fn):
            mark(fid, "bridge", line, f"{to}.{fn}()")
        elif standard(to) or (fn in TOKEN_FNS and TOKEN_NAMES.search(to)):
            mark(fid, "token", line, label)
        elif to not in own_types:
            mark(fid, "protocol", line, f"{to}.{fn}()")

    for fid, f in src_fns.items():
        for ft in f["facts"]:
            k = ft["k"]
            if k == "extcall" and not ft.get("self") and not ft.get("ours"):
                to, fn = ft.get("to", ""), ft.get("fn", "")
                if ft.get("raw"):
                    # a word of another contract's storage, read raw: what it holds can move inside one transaction
                    sure = RAW_PRICE.search(f["name"] or "")
                    mark(fid, "ammprice", ft["line"], f"{ft.get('toText') or to}.{fn}(), a raw read of that contract's storage"
                         + ("" if sure else ": whether it is a price, a reserve or a balance is not decided"))
                else:
                    classify(fid, ft["line"], to, fn, f"{ft.get('toText') or to}.{fn}()")
            elif k == "safeerc":
                mark(fid, "token", ft["line"], f"{ft.get('fn')}()")
            elif k in ("ecrecover", "sig1271"):
                mark(fid, "signature", ft["line"], "a signature is checked")
            elif k == "permit":
                mark(fid, "signature", ft["line"], "permit()")
            elif k in ("prevrandao", "blockhash"):
                mark(fid, "random", ft["line"], "a value of the block itself (" + ("the beacon randomness" if k == "prevrandao" else "a block hash") + ")")
            elif k == "timestamp":
                mark(fid, "clock", ft["line"], "block.timestamp")
            elif _runs(ft) == "changeable":
                mark(fid, "upgrade", ft["line"], f"delegatecall to an address that can change ({ft.get('why') or 'not fixed in the code'})")
            elif k == "lowcall" and "delegatecall" not in ft.get("op", "") and ft.get("why") != "the contract itself" and not ft.get("ours"):
                # a call whose data another function built is named where the data is built (`encodes`, below);
                # a call that forwards bytes it was given is a wrapper and says nothing by itself
                wrapper = any(p and p[0].startswith("bytes") for p in f.get("params", [])) and not f.get("encodes")
                to = ft.get("to", "")
                if not wrapper and not f.get("encodes") and "msg.sender" not in to:
                    mark(fid, "token" if TOKEN_NAMES.search(to) else "protocol", ft["line"], f"a low-level {ft.get('op')} to {to or 'an address'}")
        # a call built by hand (abi.encodeCall / encodeWithSelector) names the function it calls
        for en in f.get("encodes", []):
            target = fns.get(str(en["to"]))
            if target and target.get("contract") not in own_types:
                classify(fid, en["line"], target["contract"], target["name"], f"{target['contract']}.{target['name']}()")
        name = f["name"]
        if MERKLE.search(name) or any(MERKLE.search(fns.get(str(c["to"]), {}).get("contract", "")) for c in f["calls"]):
            mark(fid, "merkle", f["line"], "a proof is checked against a stored root")
        if BRIDGE.search(name):
            mark(fid, "bridge", f["line"], f"{name}()")
        if VRF.search(name):
            mark(fid, "random", f["line"], f"{name}()")
        if UPGRADE_FN.match(name):
            mark(fid, "upgrade", f["line"], f"{name}()")
        if f.get("entry") and AUTOMATION.match(name):
            mark(fid, "automation", f["line"], f"{name}()")

    # contract-level: upgradeable bases, bridge receivers
    for c in contracts.values():
        if c["where"] != "src":
            continue
        bases = " ".join(c.get("linearNames", []) + c.get("bases", []))
        for fid in c["functions"]:
            f = fns.get(str(fid))
            if not f or not f.get("entry"):
                continue
            if UPGRADE.search(bases):
                hit = UPGRADE.search(bases).group(0)
                mark(str(fid), "upgrade", c["line"], f"{c['name']} inherits {hit}-style code")

    ids_of = lambda f: [str(f["id"])] + [str(x) for x in f.get("reach", {}).get("ids", [])]
    pk = lambda q, name: q.get("part") or q.get("decl") or q.get(name)
    doors = [f for f in src_fns.values() if f.get("entry")]
    who_of = {f["id"]: audience_of(f.get("guard", {"open": True})) for f in doors}
    of_key = lambda f: who_of[f["id"]] in ("key", "unknown")

    def holders(f):
        g = f.get("guard", {})
        return [b["to"] for b in g.get("by", []) if b.get("kind", "key") in ("key", "unknown")] + g.get("modifiers", [])

    # ── a pause, by what it does: a stored value that makes an entry point refuse, and that a key can write ──
    # A key's entry point that checks a value, sets it and clears it holds a lock for the length of one call: no switch.
    switch = {}                                                 # place -> [{fn, short, who, sets}]
    for f in doors:
        if not f.get("mutating") or not of_key(f):
            continue
        wrote, cleared, gated, never0 = {}, {}, set(), {}
        for x in ids_of(f):
            fx = fns.get(x) or {"writes": [], "facts": []}
            for w in fx["writes"]:
                wrote[pk(w, "field")] = wrote.get(pk(w, "field"), 0) + w.get("n", 1)
                never0[pk(w, "field")] = never0.get(pk(w, "field"), 0) + w.get("never0", 0)
            for q in fx["facts"]:
                if q["k"] == "clear":
                    cleared[pk(q, "what")] = cleared.get(pk(q, "what"), 0) + 1
                elif q["k"] == "gate":
                    gated.add(pk(q, "what"))
        for at, n in wrote.items():
            sets = n > cleared.get(at, 0)
            if not (at in gated and sets and cleared.get(at)):
                # `can0`: can one of this call's writes store zero there? Not when each is a plain `=` of a value that is never zero
                switch.setdefault(at, []).append({"fn": int(f["id"]), "short": f["short"], "who": ", ".join(holders(f)), "sets": sets,
                                                  "can0": never0.get(at, 0) < n})

    # the app is all of its contracts: what a call runs in another contract of the project is part of the call
    across = lambda f: [str(x) for x in (f.get("reach", {}).get("across") or {}).get("ids", [])]

    def stops(f):
        """The switches that can hold this entry point, in its own contract or in another one of the app that it calls:
        [(the gate, the key's entry points that write the value)]."""
        out, seen = [], set()
        for x in ids_of(f) + across(f):
            for q in (fns.get(x) or {"facts": []})["facts"]:
                if q["k"] != "gate" or q.get("how") == "limit" or pk(q, "what") in seen:
                    continue
                # a gate that refuses only while the value is zero is held by a key's call that can store zero there, by no other
                # and one that refuses while a mark is set is brought about by no call that writes the mark only where it stands
                by = [w for w in switch.get(pk(q, "what"), []) if w["fn"] != int(f["id"])
                      and samekey.brings(q, pk(q, "what"), w, fns[str(w["fn"])].get("keeps", ()))]
                if by:
                    seen.add(pk(q, "what"))
                    out.append((int(x), q, by))
        return out

    def at_caller(f, x, q):
        """Is this a list another contract of the app reads at ITS caller? Its caller is then the contract that was called
        first, so the list holds that whole contract and no single person."""
        return str(x) in across(f) and any(c["k"] == "cmpList" and c["to"] == q["what"] and any(a["k"] == "c" for a in c["at"]) for c in fns[str(x)]["facts"])

    def named_pause(f):
        """A modifier named like a pause in which the scan read no check of a stored value."""
        for x in ids_of(f):
            for c in (fns.get(x) or {"calls": []})["calls"]:
                m = fns.get(str(c["to"])) if c.get("kind") == "modifier" else None
                if m and PAUSE.search(m["name"] or "") and not any(q["k"] == "gate" for y in ids_of(m) for q in (fns.get(y) or {"facts": []})["facts"]):
                    return m, c
        return None

    upgrade = upgrade_signs(index, project, src_fns, who_of)
    for sign in upgrade["sure"]:
        if sign["fn"] is not None:
            mark(str(sign["fn"]), "upgrade", sign["line"], sign["what"])

    # ── a step somebody presses: named like one, and another person's entry point reads what only it writes ──
    # A value is a step's own when only entry points named like a step compute it: one that a user's own call also
    # writes is settled in that call, and one that is handed in is a setting. Somebody waits for the step when their
    # entry point, which changes state itself, reads that value.
    wrote_by, read_by, handed_in, writes_state = {}, {}, set(), set()
    is_step = lambda f: bool(PRESS.match(f["name"] or "") or AUTOMATION.match(f["name"] or ""))
    for f in doors:
        if f.get("mutating"):
            for x in ids_of(f):
                fx = fns.get(x) or {"writes": [], "reads": []}
                for w in fx["writes"]:
                    wrote_by.setdefault(pk(w, "field"), {})[int(f["id"])] = w["field"]
                    writes_state.add(int(f["id"]))
                    if w.get("arg"):
                        handed_in.add(pk(w, "field"))
                for r_ in fx["reads"]:
                    read_by.setdefault(r_.get("decl") or r_["field"], set()).add(int(f["id"]))
    steps = {}
    for f in doors:
        if not f.get("mutating") or who_of[f["id"]] not in ("anyone", "key", "unknown") or not is_step(f):
            continue
        waits = {}
        for at, by in wrote_by.items():
            if int(f["id"]) in by and at not in handed_in and all(is_step(fns[str(o)]) for o in by):
                for other in read_by.get(at, ()):
                    g = fns[str(other)]
                    if other not in by and other in writes_state and who_of.get(g["id"]) in ("anyone", "own"):
                        waits.setdefault(other, by[int(f["id"])])
        every = (f.get("money") or {}).get("pays", [])
        pays = [m for m in every if m["dest"] == "caller" and m.get("sure", True)]
        # a payment whose receiver the scan could not name may be the presser's: said as that, never as "no payment"
        unsure = [m for m in every if m["dest"] == "unknown" or (m["dest"] == "caller" and not m.get("sure", True))]
        steps[int(f["id"])] = {"fn": int(f["id"]), "short": f["short"], "who": who_of[f["id"]], "holders": holders(f),
                               "paid": True if pays else "unknown" if unsure else False,
                               "waits": [{"fn": o, "short": fns[str(o)]["short"], "reads": w} for o, w in sorted(waits.items())][:8]}

    # the functions of one contract of the app that a person's call of another one runs: said there, not a second time here
    # nor is one that only a key's call runs: a key that stops its own call stops nobody else
    inside = {x for f in doors if f.get("mutating") for x in across(f)}

    # entry points: union over what each can reach in its own compiled code
    entries = []
    roles, callers = {}, {}
    for f in doors:
        fid = str(f["id"])
        reach = ids_of(f)
        tags = {}
        for x in reach:
            for kind, items in ev.get(x, {}).items():
                tags.setdefault(kind, [])
                for it in items:
                    tags[kind].append({"fn": int(x), "line": it["line"], "what": it["what"]})
        g = f.get("guard", {"open": True, "by": [], "modifiers": []})
        who = who_of[f["id"]]
        once = g.get("once", [])
        money = f.get("money", {}) if f.get("mutating") else {}
        out = [m for m in money.get("pays", []) if m["dest"] in USER]
        sent = [m for m in money.get("pays", []) if m["dest"] in USER + ("stored", "unknown")]
        takes = f["mutability"] == "payable" or bool(money.get("takes"))
        if f.get("mutating"):
            for by in g.get("by", []):
                kind = by.get("kind", "key")
                if kind in ("key", "unknown"):
                    roles.setdefault(by["to"], {"kind": kind, "fns": [], "once": []})
                    for k_ in ("why", "list", "filled"):                 # a list read at the caller: who fills it, or the line not followed
                        if by.get(k_):
                            roles[by["to"]].setdefault(k_, by[k_])
                    roles[by["to"]]["kind"] = "key" if "key" in (kind, roles[by["to"]]["kind"]) else "unknown"
                    roles[by["to"]]["fns"].append(int(fid))
                    roles[by["to"]]["once"] += [int(fid)] * bool(once)
                elif kind in ("app", "outside"):
                    callers.setdefault(by["to"], {"kind": kind, "fns": []})["fns"].append(int(fid))
            for m in g.get("modifiers", []):
                roles.setdefault(m, {"kind": "key", "fns": [], "once": []})
                roles[m]["fns"].append(int(fid))
                roles[m]["once"] += [int(fid)] * bool(once)
            if of_key(f):                    # a function another contract or the contract itself calls waits for no key
                tags.setdefault("role", []).append({"fn": int(fid), "line": f["line"], "what": ", ".join(holders(f)) + (" (works once)" if once else "")})
            # a key that stops its own entry point stops nobody else. A call back of another protocol runs inside a call a
            # person made there, and stops it
            if who in ("anyone", "own", "outside") or (who in ("app", "self") and fid not in inside):
                for x, q, by in stops(f):
                    lone = bool(q.get("keyed")) and not at_caller(f, x, q)
                    one = " for one entry among many (an account, an id)" if lone else ""
                    tags.setdefault("pause", []).append({"fn": x, "line": q["line"], "on": q["what"], "one": lone,
                                                         "what": f"refuses on `{q['what']}`{one}, which "
                                                         + " and ".join(f"`{w['short']}` ({w['who'] or 'a key'})" for w in by[:2]) + " can write"})
                if "pause" not in tags and named_pause(f):
                    m, c = named_pause(f)
                    tags["pause"] = [{"fn": int(fid), "line": c.get("line") or f["line"], "sure": False,
                                      "what": f"its modifier `{m['name']}` is named like a pause, and no check of a stored value was found in it: whether it can stop the call is not decided"}]
            step = steps.get(int(fid))
            if step and step["waits"] and "automation" not in tags:
                w = step["waits"][0]
                tags.setdefault("press", []).append({"fn": int(fid), "line": f["line"], "what": f"`{w['short']}` reads `{w['reads']}`, which it does not write and "
                                                     f"`{f['name']}()` does; " + ("anyone can press it" if step["who"] == "anyone" else f"only {', '.join(step['holders']) or 'a key'} can press it")
                                                     + {True: ", and it pays whoever does", "unknown": ", and it pays somebody the scan could not name: whether that is its caller is not decided"}.get(
                                                         step["paid"], ", and no payment to its caller was found")})
        classes = {kinds[k]["class"] for k in tags if k in kinds}
        top = "key" if "key" in classes else "offchain" if "offchain" in classes else "chain" if "chain" in classes else "self"
        # what a call of it moves: `out` pays a user and takes nothing, `swap` takes value in and pays a user, `in` does the
        # same under the name of a way in, `key` is a payment a key's entry point makes; "" moves nothing to anybody
        words = re.findall(r"[A-Za-z][a-z0-9]*", f["name"] or "")
        way_in = bool(words) and bool(ENTERS.match(words[0])) and not any(LEAVES.match(w) for w in words)
        flow = "" if not f.get("mutating") else ("key" if sent else "") if of_key(f) else "" if who not in ("anyone", "own") or not out else \
            "out" if not takes else "in" if way_in else "swap"
        entries.append({"fn": int(fid), "short": f["short"], "mutating": bool(f.get("mutating")), "open": g["open"], "who": who,
                        "guard": ", ".join([b["to"] for b in g.get("by", [])] + g.get("modifiers", [])),
                        "by": [dict({"to": b["to"], "kind": b.get("kind", "key"), "in": b.get("in", ""), "line": b.get("line")},
                                    **{k_: b[k_] for k_ in ("why", "list", "filled") if b.get(k_)}) for b in g.get("by", [])]
                              + [{"to": m, "kind": "key", "in": "", "line": None} for m in g.get("modifiers", [])],
                        "own": g.get("own", []), "once": once,
                        "payable": f["mutability"] == "payable", "tags": {k: v[:12] for k, v in tags.items()}, "top": top,
                        "pays": flow in ("out", "swap", "key"), "takes": takes, "flow": flow,
                        "money": [dict(m, sure=m.get("sure", True)) for m in (sent if of_key(f) else out)][:6]})

    # the app's items, one per kind, with every place
    items = []
    for kid in [k["id"] for k in know["kinds"]]:
        places = []
        for fid, kinds_ev in ev.items():
            for it in kinds_ev.get(kid, []):
                f = fns[fid]
                places.append({"fn": int(fid), "short": f["short"], "file": f["file"], "line": it["line"], "what": it["what"]})
        if kid == "role":
            for who, rec in sorted(roles.items()):
                for i in rec["fns"]:
                    f = fns[str(i)]
                    places.append({"fn": i, "short": f["short"], "file": f["file"], "line": f["line"], "what": who})
        if kid in ("press", "pause"):
            for e in entries:
                for it in e["tags"].get(kid, []):
                    f = fns[str(it["fn"])]
                    places.append({"fn": it["fn"], "short": f["short"], "file": f["file"], "line": it["line"], "what": it["what"]})
        if not places:
            continue
        places.sort(key=lambda p: (p["file"], p["line"]))
        seen, uniq = set(), []
        for p in places:
            k = (p["fn"], p["line"], p["what"])
            if k not in seen:
                seen.add(k)
                uniq.append(p)
        whats = []
        for p in uniq:
            if p["what"] not in whats:
                whats.append(p["what"])
        items.append({"kind": kid, "class": kinds[kid]["class"], "title": kinds[kid]["title"], "places": uniq, "whats": whats[:24],
                      "entries": sorted({e["fn"] for e in entries if kid in e["tags"]}), "here": _here(kid, entries, src_fns)})

    # what the builder declared
    decl = written(project)
    declared, missing = [], []
    short_names = {f["short"] for f in src_fns.values()}
    unknown = []
    for d in decl.get("dependencies") if isinstance(decl.get("dependencies"), list) else []:
        d = d if isinstance(d, dict) else {}
        k = d.get("kind") if isinstance(d.get("kind"), str) else ""
        if k in RETIRED:                                        # an older file: a part outside the contracts, no subject of this map
            continue
        if k not in kinds:
            unknown.append(f"{d.get('name') or 'an entry'}: `{k}`")
            continue
        # `"required": false` says no user needs the part in order to use the app (a bot anyone can replace)
        rec = {"kind": k, "class": kinds[k]["class"], "title": d.get("name", kinds[k]["title"]),
               "what": d.get("what", ""), "stops": d.get("stops", ""), "power": d.get("power", ""), "harden": d.get("harden", ""),
               "operator": d.get("operator", ""), "used": [str(u) for u in d.get("used") if u] if isinstance(d.get("used"), list) else [], "required": d.get("required", True) is not False}
        for u in rec["used"]:
            if u not in short_names:
                missing.append(f"{rec['title']}: `{u}`")
        declared.append(rec)

    # The entry points that pay somebody, and what each needs before it can run. `needs`: the off-chain parts and the
    # keys, found in the code or declared for this entry point: whoever controls one of them can hold this way out.
    # `runs`: the other contracts whose code runs in it (a token, a pool); their own rules apply too. `flow` says what
    # the entry point is: a way out, an exchange, a way in that pays something back, a payment a key makes.
    order = [x["id"] for x in know["kinds"]]
    exits = []
    for e in entries:
        if not e["flow"]:
            continue
        needs = [{"kind": k, "title": kinds[k]["title"], "class": kinds[k]["class"],
                  "what": (e["tags"][k][0]["what"] if e["tags"][k] else "")}
                 for k in order if k in e["tags"] and kinds[k]["class"] in ("offchain", "key") and k != "press"]
        for d in declared:
            # a part declared as not needed by a user (`"required": false`) is no need of the way out
            if e["short"] in d["used"] and d["required"]:
                needs.append({"kind": d["kind"], "title": d["title"], "class": d["class"], "what": "declared by the builder",
                              "declared": True})
        runs = [{"kind": k, "title": kinds[k]["title"], "whats": sorted({t["what"] for t in e["tags"][k]})[:4]}
                for k in order if k in e["tags"] and kinds[k]["class"] == "chain"]
        exits.append({"fn": e["fn"], "short": e["short"], "open": e["flow"] != "key", "guard": e["guard"], "needs": needs, "runs": runs,
                      "flow": e["flow"], "who": e["who"], "takes": e["takes"], "money": e["money"],
                      "sure": any(m["sure"] for m in e["money"])})
    ways = [x for x in exits if x["flow"] in ("out", "swap")]
    held = [x for x in ways if x["needs"]]
    clear = [x for x in ways if x not in held]
    names = lambda xs: ", ".join("`" + x["short"] + "`" for x in xs[:8]) + (f" and {len(xs) - 8} more" if len(xs) > 8 else "")
    also = [x for x in exits if x["flow"] == "in"]
    keyed = [x for x in exits if x["flow"] == "key"]
    tail = (f" {names(also)} {'takes' if len(also) == 1 else 'take'} value in and also {'pays' if len(also) == 1 else 'pay'} something back (change, a "
            f"reward). Named like a way in, {'it is' if len(also) == 1 else 'they are'} not counted as a way out: read {'it' if len(also) == 1 else 'each'} if a "
            "user leaves through it." if also else "") \
        + (f" A key's own entry {'point pays' if len(keyed) == 1 else 'points pay'}: {names(keyed)}." if keyed else "")
    if not ways:
        exits_line = "No entry point of these contracts pays the caller, a receiver the caller names or the owner of an entry." + tail
    elif not held:
        exits_line = (f"The one entry point that pays a user needs no off-chain part and no key of this app before it can "
                      f"run: {names(clear)}." if len(ways) == 1 else
                      f"None of the {len(ways)} entry points that pay a user needs an off-chain part or a key of this app "
                      f"before it can run: {names(clear)}.") + tail
    elif not clear:
        exits_line = (f"{'The one' if len(ways) == 1 else 'Every'} entry point that pays a user{'' if len(ways) == 1 else f' ({len(ways)})'} needs an off-chain part or a key before it can "
                      f"run: {names(held)}.") + tail
    else:
        exits_line = (f"Of the {len(ways)} entry points that pay a user, these need an off-chain part or a key before "
                      f"they can run: {names(held)}. These need none: {names(clear)}.") + tail

    # the keys, one by one: an address somebody holds, one whose holder the code does not say, one used up by its one step
    role_list = [dict({"who": w, "kind": "setup" if rec["fns"] and set(rec["fns"]) <= set(rec["once"]) else rec["kind"],
                       "entries": sorted(set(rec["fns"])), "once": sorted(set(rec["once"]))},
                      **{k_: rec[k_] for k_ in ("why", "list", "filled") if rec.get(k_)}) for w, rec in sorted(roles.items())]
    sure_key = any(r["kind"] == "key" for r in role_list) or bool(upgrade["sure"] or upgrade["delegate"]) \
        or any(i["kind"] in ("upgrade", "pause") for i in items) or any(d["class"] == "key" for d in declared)
    untold = [f"`{r['who']}`: " + (r["why"] if r["kind"] == "unknown" and r.get("why") else "fixed for good, and the code does not say who holds it" if r["kind"] == "unknown" else
                                  "a setup key, which " + ", ".join("`" + fns[str(i)]["short"] + "`" for i in r["entries"][:3]) + " uses once")
              for r in role_list if r["kind"] != "key"] \
        + [x["what"] + ": the scan cannot place the code it runs" for x in upgrade["unplaced"][:2]]
    present = {i["class"] for i in items} | {d["class"] for d in declared} | ({"key"} if upgrade["sure"] else set())
    present.discard("self")
    out = {"classes": know["classes"], "kinds": know["kinds"], "items": items, "entries": entries, "declared": declared, "switch": switch,
            "missing": missing, "unknownKinds": unknown,
            "exits": exits, "exitsLine": exits_line, "upgrade": upgrade, "audiences": AUDIENCE,
            "roles": role_list,
            "callers": [{"who": w, "kind": rec["kind"], "entries": sorted(set(rec["fns"]))} for w, rec in sorted(callers.items())],
            "steps": sorted(steps.values(), key=lambda x: x["short"])}
    # two questions about the app itself. The tokens people bring and the protocols it works with are named beside them and
    # are no question here: their code is reviewed by whoever wrote it. A key counts by what it can do, never by being there
    pw = powers.run(index, out) if sure_key or untold else {}
    swaps = bool(upgrade["sure"] or upgrade["delegate"]) or any(i["kind"] in ("upgrade", "pause") for i in items) or any(d["class"] == "key" for d in declared)
    can = "no" if swaps else (pw.get("answer") if pw.get("ok") else "unknown") if sure_key or untold else "none"
    free = {"none": True, "unknown": None}.get(can, False)
    named = [f"`{v['name']}`: {v['title'][0].lower() + v['title'][1:]}" for v in pw.get("values") or [] if v["answer"] in ("no", "partly")][:3] \
        + [a["line"]["says"] for k in pw.get("keys") or [] for a in k["acts"] if a["cls"] == "moves"][:1]
    lost = list(dict.fromkeys([f"what a key can do with `{v['name']}`" for v in pw.get("values") or [] if v["answer"] == "unknown"]
                              + [f"whose money `{fns[str(a['entry'])]['short']}` sends out" if str(a["entry"]) in pw.get("purse", {}) else f"what `{fns[str(a['entry'])]['short']}` changes"
                                 for k in pw.get("keys") or [] for a in k["acts"] if a["cls"] == "open"]))[:3] or untold[:3]
    out["ladder"] = [
        {"q": "Does it run without anything off-chain bringing data in or pressing a step?", "yes": "offchain" not in present,
         "because": _because(items, "offchain") + [d["title"] for d in declared if d["class"] == "offchain"]},
        {"q": "Is it free of keys that can change its rules, stop it or change its code?", "yes": free,
         "because": ([i["title"] for i in items if i["kind"] in ("upgrade", "pause")] + [d["title"] for d in declared if d["class"] == "key"]
                     + [f"{x['what']} in {x['file']}" for x in upgrade["sure"] if not any(i["kind"] == "upgrade" for i in items)][:3] + named) if free is False else
         lost if free is None else []},
    ]
    off = "offchain" in present
    if off or free is False:
        parts = ["needs off-chain parts to run"] * off + ["is governed by off-chain keys"] * (free is False)
        out["headline"] = "The logic is on-chain, and the app " + " and ".join(parts) + "."
    elif "chain" in present:
        out["headline"] = "Fully on-chain. It works with contracts of other projects, and with nothing outside the chain that the contracts show."
    else:
        out["headline"] = "Fully on-chain and self-contained, as far as the contracts show."
    if free and (sure_key or untold):
        out["headline"] += " The keys that are left change no rule, stop nothing and replace no code."
    elif free is None:
        out["headline"] += " Not decided: " + "; ".join(lost) + "."
    out["projects"] = belongs.run(theirs, project, out)                  # whose contracts it calls, each with where its code is
    return out


def _runs(q):
    """Whose code a `delegatecall` runs, where this fact is one: `fixed`, `changeable`, `unknown`; "" for any other fact."""
    if q["k"] == "delegatecall":
        return q.get("target") or ("fixed" if q.get("fixed") else "changeable")
    return (q.get("target") or "unknown") if q.get("op") == "assembly delegatecall" else ""


def upgrade_signs(index, project, src_fns, who_of=None):
    """What shows that the app's code can be replaced. `sure`: an upgrade function, an upgradeable base, a proxy the
    contracts or a deploy script create. `delegate`: a delegatecall to an address that can change (read from storage,
    from a parameter, from the call's own data). `unplaced`: a delegatecall whose target the scan cannot place: read
    that line. `maybe`: a contract written to sit behind a proxy, with no proxy in sight. `parts`: a key can write an
    address the app calls, which replaces a part of what it runs and leaves its own code as it is. `setup`: the same
    write by an entry point that works once. A delegatecall to a linked library, a constant, an immutable or the
    contract itself is no sign: that code is fixed."""
    sure, delegate, unplaced, maybe, parts, setup = [], [], [], [], [], []
    fns = index["functions"]
    if who_of is None:
        who_of = {f["id"]: audience_of(f.get("guard", {"open": True})) for f in src_fns.values() if f.get("entry")}

    def add(to, f, line, what):
        rec = {"fn": int(f["id"]) if f else None, "short": f["short"] if f else "", "file": f["file"] if f else "", "line": line, "what": what}
        if not any(x["what"] == what and x["file"] == rec["file"] for x in to):
            to.append(rec)
        return rec

    runs_other = {f["contract"] for f in src_fns.values() for q in f["facts"] if _runs(q) == "changeable"}
    for c in index["contracts"].values():
        if c["where"] != "src" or c["kind"] != "contract":
            continue
        bases = [b for b in dict.fromkeys(c.get("linearNames", []) + c.get("bases", [])) if b != c["name"]]
        base = next((b for b in bases if UPGRADE_BASE.match(b)), None)
        soft = next((b for b in bases if BEHIND_PROXY.match(b)), None)
        if base:
            add(sure, None, c["line"], f"{c['name']} inherits {base}")["file"] = c["file"]
        elif soft:
            add(maybe, None, c["line"], f"{c['name']} inherits {soft}")["file"] = c["file"]
    for f in src_fns.values():
        # `upgrade` and `setImplementation` are also the names of harmless functions: they count beside a delegatecall
        if UPGRADE_SURE.match(f["name"]) or (UPGRADE_FN.match(f["name"]) and f["contract"] in runs_other):
            add(sure, f, f["line"], f"{f['short']}()")
        for q in f["facts"]:
            if q["k"] == "create" and UPGRADE_NEW.search(q.get("what", "")):
                add(sure, f, q["line"], f"{f['short']} creates `{UPGRADE_NEW.search(q['what']).group(0)}`")
            elif _runs(q) == "changeable":
                add(delegate, f, q["line"], f"{f['short']} runs the code of an address that can change ({q.get('why') or 'not fixed in the code'}, line {q['line']})")
            elif _runs(q) == "unknown":
                add(unplaced, f, q["line"], f"{f['short']} runs another contract's code by a `delegatecall` (line {q['line']})")
    # a proxy is often seen only where the app is deployed
    for folder in ("script", "scripts", "deploy", "ignition"):
        for at, dirs, names in os.walk(os.path.join(project.root, folder)):
            dirs[:] = [d for d in dirs if d not in ("node_modules", "lib", "out", "cache", ".git")]
            for n in sorted(names):
                if n.endswith((".sol", ".ts", ".js", ".mjs", ".cjs", ".py", ".sh")):
                    # comments out, lines kept: a script that says "no proxy here" creates none
                    text = re.sub(r"/\*.*?\*/|//[^\n]*", lambda c: "\n" * c.group(0).count("\n"), project._read(os.path.join(at, n)) or "", flags=re.S)
                    m = UPGRADE_SCRIPT.search(text)
                    if m:
                        rec = add(sure, None, text.count("\n", 0, m.start()) + 1, f"`{m.group(0).strip().rstrip('(:').strip()}`")
                        rec["file"] = os.path.relpath(os.path.join(at, n), project.root)
    # an address the app calls, by its declaration: the place in storage a call is made on
    called = {}
    for f in src_fns.values():
        for q in f["facts"]:
            if q.get("at") is not None and q["k"] in ("extcall", "lowcall") and not q.get("view"):
                called.setdefault(q["at"], f["short"])
    for f in src_fns.values():
        if f.get("entry") and f.get("mutating") and who_of.get(f["id"]) in ("key", "unknown"):
            for x in [f["id"]] + list(f.get("reach", {}).get("ids", [])):
                for w in (fns.get(str(x)) or {"writes": []})["writes"]:
                    at = w.get("part") or w.get("decl") or w["field"]
                    if at in called:
                        add(setup if f.get("guard", {}).get("once") else parts, f, w["line"],
                            f"`{f['short']}` writes `{w['field']}`, which `{called[at]}` calls" + (", and works once" if f.get("guard", {}).get("once") else ""))
    return {"sure": sure, "delegate": delegate, "unplaced": unplaced, "maybe": maybe, "parts": parts, "setup": setup}


def _here(kind, entries, src_fns):
    """What the scan can say about this kind in this app, where the kind's own text can only say "if"."""
    out = []
    paying = [e for e in entries if e["pays"] and kind in e["tags"]]
    tick = lambda xs: ", ".join("`" + x + "`" for x in xs[:8]) + (f" and {len(xs) - 8} more" if len(xs) > 8 else "")
    if kind == "oracle":
        reads = [(f["short"], q) for f in src_fns.values() for q in f["facts"] if q["k"] == "feedread"]
        blind = sorted({s for s, q in reads if not q.get("age")})
        aged = sorted({s for s, q in reads if q.get("age")})
        cast = sorted({s for s, q in reads if q.get("cast") and not q.get("signChecked")})
        if blind:
            out.append(f"{tick(blind)} never reads the time of the feed's answer: while the feed stops updating, the app goes on at "
                       "its last price.")
        if aged:
            out.append(f"{tick(aged)} reads the time of the answer. What it does with an old one was not followed.")
        if cast:
            out.append(f"{tick(cast)} casts the answer to an unsigned number without comparing it with zero: no line was found that refuses "
                       "a zero or a negative answer.")
        if paying:
            out.append(f"While the feed's call reverts, these entry points that send value out revert too: "
                       f"{tick([e['short'] for e in paying])}.")
    elif kind == "pause":
        if paying:
            out.append(f"The pause covers these entry points that send value out: {tick([e['short'] for e in paying])}. The key holder "
                       "can hold whatever leaves through them, for as long as it decides.")
        else:
            out.append("No entry point that sends value out is behind the pause.")
    elif kind in ("signature", "bridge", "merkle", "random", "automation") and paying:
        out.append(f"These entry points that send value out need it: {tick([e['short'] for e in paying])}.")
    return out


def _because(items, cls):
    return [i["title"] for i in items if i["class"] == cls]
