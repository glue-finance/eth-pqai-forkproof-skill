"""The on-chain / off-chain map: what an app needs, besides its own code, in order to run.

Read from the same facts as the checks. For every entry point and for the app as a whole it answers, in plain words:
does this run from its own state alone, does it call other contracts, does something outside the chain have to bring
a fact in or press a step, and does a key held outside the chain decide anything.

What a scan of the contracts cannot see (a website, an indexer, a server, a bot) is written by the builder in
`.forkproof/dependencies.json` and shown beside what was found.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
KNOWLEDGE = os.path.join(os.path.dirname(HERE), "knowledge")

ORACLE_FNS = {"latestRoundData", "latestAnswer", "getRoundData", "latestTimestamp", "getPrice", "getPriceUnsafe",
              "getPriceNoOlderThan", "getEmaPrice", "getEmaPriceNoOlderThan", "peek", "getAssetPrice",
              "getUnderlyingPrice", "priceOf", "readDataFeed", "getValue", "consult", "getQuote"}
ORACLE_NAMES = re.compile(r"aggregator|pricefeed|oracle|pyth|chronicle|redstone|api3|uma\b|datafeed|sequenceruptime", re.I)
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
# signs that the code of the app can be replaced. The first two are certain; the last only says that the contract is
# written to sit behind a proxy, which may be one that can be replaced or a plain clone that cannot
UPGRADE_SURE = re.compile(r"^(upgradeTo|upgradeToAndCall|_authorizeUpgrade|diamondCut)$")
UPGRADE_BASE = re.compile(r"^(UUPS\w*|UpgradeableBeacon|I?DiamondCut\w*|I?DiamondWritable\w*|SolidStateDiamond|ERC1967\w*|\w*Proxy)$")
UPGRADE_NEW = re.compile(r"\b(ERC1967\w*Proxy|Transparent\w*Proxy|UUPS\w*Proxy|\w*Beacon\w*Proxy|Upgradeable\w*Proxy|UpgradeableBeacon|ProxyAdmin|Diamond)\b")
UPGRADE_SCRIPT = re.compile(r"\bnew\s+" + UPGRADE_NEW.pattern[2:] + r"|\b(deployProxy|deployBeacon(?:Proxy)?|upgradeProxy|upgradeBeacon|deployUUPSProxy|"
                            r"deployTransparentProxy|Upgrades\.\w+)\s*\(|\bproxyContract\s*:")
BEHIND_PROXY = re.compile(r"^(Initializable|\w+Upgradeable)$")
PAUSE = re.compile(r"paus|frozen|freez|shutdown|halt|emergenc|killswitch|circuit", re.I)
CORE_TOKEN_FNS = {"transfer", "transferFrom", "balanceOf", "approve", "totalSupply", "decimals", "permit", "allowance"}
VRF = re.compile(r"vrf|randomness|randomwords|fulfillrandom|requestrandom", re.I)


def load():
    with open(os.path.join(KNOWLEDGE, "dependencies.json"), encoding="utf-8") as fh:
        return json.load(fh)


def run(index, project):
    know = load()
    kinds = {k["id"]: k for k in know["kinds"]}
    fns = index["functions"]
    contracts = index["contracts"]
    src_fns = {i: f for i, f in fns.items() if f["where"] == "src" and f["contractKind"] != "interface"}
    own_contracts = {c["name"] for c in contracts.values() if c["where"] == "src" and c["kind"] == "contract"}

    # evidence per function: kind -> [ {line, what} ]
    ev = {}

    def mark(fid, kind, line, what):
        what = re.sub(r"(\w)@[^\s()]+\.sol\b", r"\1", what)   # a name two files share carries its file after an @
        ev.setdefault(fid, {}).setdefault(kind, [])
        if not any(e["line"] == line and e["what"] == what for e in ev[fid][kind]):
            ev[fid][kind].append({"line": line, "what": what})

    def classify(fid, line, to, fn, label):
        if fn in ORACLE_FNS or ORACLE_NAMES.search(to):
            mark(fid, "oracle", line, f"{to}.{fn}()")
        elif fn in AMM_FNS:
            mark(fid, "ammprice", line, f"{to}.{fn}()")
        elif VRF.search(to) or VRF.search(fn):
            mark(fid, "random", line, f"{to}.{fn}()")
        elif BRIDGE.search(to) or BRIDGE.search(fn):
            mark(fid, "bridge", line, f"{to}.{fn}()")
        elif fn in TOKEN_FNS and (TOKEN_NAMES.search(to) or fn in CORE_TOKEN_FNS):
            mark(fid, "token", line, label)
        elif to not in own_contracts:
            mark(fid, "protocol", line, f"{to}.{fn}()")

    for fid, f in src_fns.items():
        for ft in f["facts"]:
            k = ft["k"]
            if k == "extcall" and not ft.get("self"):
                to, fn = ft.get("to", ""), ft.get("fn", "")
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
            elif k == "delegatecall" and not ft.get("fixed"):
                mark(fid, "upgrade", ft["line"], "delegatecall to an address that can change")
            elif k == "lowcall" and "delegatecall" not in ft.get("op", ""):
                # a call whose data another function built is named where the data is built (`encodes`, below);
                # a call that forwards bytes it was given is a wrapper and says nothing by itself
                wrapper = any(p and p[0].startswith("bytes") for p in f.get("params", [])) and not f.get("encodes")
                to = ft.get("to", "")
                if not wrapper and not f.get("encodes") and "msg.sender" not in to:
                    mark(fid, "token" if TOKEN_NAMES.search(to) else "protocol", ft["line"], f"a low-level {ft.get('op')} to {to or 'an address'}")
        # a call built by hand (abi.encodeCall / encodeWithSelector) names the function it calls
        for en in f.get("encodes", []):
            target = fns.get(str(en["to"]))
            if target and target.get("contract") not in own_contracts:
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

    upgrade = upgrade_signs(index, project, src_fns)
    for sign in upgrade["sure"]:
        if sign["fn"] is not None:
            mark(str(sign["fn"]), "upgrade", sign["line"], sign["what"])

    # entry points: union over what each can reach in its own compiled code
    entries = []
    roles = {}
    for fid, f in src_fns.items():
        if not f.get("entry"):
            continue
        reach = [fid] + [str(x) for x in f.get("reach", {}).get("ids", [])]
        tags = {}
        for x in reach:
            for kind, items in ev.get(x, {}).items():
                tags.setdefault(kind, [])
                for it in items:
                    tags[kind].append({"fn": int(x), "line": it["line"], "what": it["what"]})
        g = f.get("guard", {"open": True, "by": [], "modifiers": []})
        if f.get("mutating"):
            for by in g.get("by", []):
                who = by["to"]
                if who.replace(" ", "") in ("address(this)",):
                    continue
                roles.setdefault(who, []).append(int(fid))
            for m in g.get("modifiers", []):
                roles.setdefault(m, []).append(int(fid))
            keys = [b["to"] for b in g.get("by", []) if b["to"].replace(" ", "") != "address(this)"] + g.get("modifiers", [])
            if keys:                       # a function only the contract itself may call waits for no key
                tags.setdefault("role", []).append({"fn": int(fid), "line": f["line"], "what": ", ".join(keys)})
            paused = []
            for x in reach:
                fx = fns.get(x)
                if fx:
                    paused += [m for m in fx.get("modifiers", []) if PAUSE.search(m)] + [r["field"] for r in fx["reads"] if PAUSE.search(r["field"])]
            if paused:
                tags.setdefault("pause", []).append({"fn": int(fid), "line": f["line"], "what": "stops while `" + paused[0] + "` says so"})
            if g["open"] and (PRESS.match(f["name"]) or AUTOMATION.match(f["name"])) and "automation" not in tags:
                tags.setdefault("press", []).append({"fn": int(fid), "line": f["line"], "what": f"{f['name']}() can be called by anyone"})
        classes = {kinds[k]["class"] for k in tags if k in kinds}
        top = "key" if "key" in classes else "offchain" if "offchain" in classes else "chain" if "chain" in classes else "self"
        pays = bool(f.get("mutating")) and any(_sends(fns.get(x), fns) for x in reach)
        entries.append({"fn": int(fid), "short": f["short"], "mutating": bool(f.get("mutating")), "open": g["open"],
                        "guard": ", ".join([b["to"] for b in g.get("by", [])] + g.get("modifiers", [])),
                        "payable": f["mutability"] == "payable", "tags": {k: v[:12] for k, v in tags.items()}, "top": top,
                        "pays": pays})

    # the app's items, one per kind, with every place
    items = []
    for kid in [k["id"] for k in know["kinds"]]:
        places = []
        for fid, kinds_ev in ev.items():
            for it in kinds_ev.get(kid, []):
                f = fns[fid]
                places.append({"fn": int(fid), "short": f["short"], "file": f["file"], "line": it["line"], "what": it["what"]})
        if kid == "role":
            for who, ids in sorted(roles.items()):
                for i in ids:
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
    declared_file = os.path.join(project.root, ".forkproof", "dependencies.json")
    decl = project._read_json(declared_file) or {}
    declared, missing = [], []
    # the file `init.py` writes says `"complete": false`: until the builder sets it, an empty list is no answer
    answered = bool(decl) and (decl.get("complete", True) is not False or bool(decl.get("dependencies")))
    short_names = {f["short"] for f in src_fns.values()}
    unknown = []
    for d in decl.get("dependencies", []):
        k = d.get("kind", "server")
        # `"required": false` says no user needs the part in order to use the app (a bot anyone can replace, a
        # dashboard): it is shown, and it does not turn the fourth question to "no"
        rec = {"kind": k, "class": kinds.get(k, {}).get("class", "declared"), "title": d.get("name", kinds.get(k, {}).get("title", k)),
               "what": d.get("what", ""), "stops": d.get("stops", ""), "power": d.get("power", ""), "harden": d.get("harden", ""),
               "operator": d.get("operator", ""), "used": d.get("used", []), "required": d.get("required", True) is not False}
        if k not in kinds:
            unknown.append(f"{rec['title']}: `{k}`")
        for u in rec["used"]:
            if u not in short_names:
                missing.append(f"{rec['title']}: `{u}`")
        declared.append(rec)

    # the entry points that send value out, and what each needs before it can run. `needs`: the off-chain parts and
    # the keys, found in the code or declared for this entry point: whoever controls one of them can hold this way
    # out. `runs`: the other contracts whose code runs in it (a token, a pool); their own rules apply too. A step
    # anyone presses is not a need of the step itself.
    order = [x["id"] for x in know["kinds"]]
    exits = []
    for e in entries:
        if not e["pays"]:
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
        exits.append({"fn": e["fn"], "short": e["short"], "open": e["open"], "guard": e["guard"], "needs": needs, "runs": runs})
    held = [x for x in exits if [n for n in x["needs"] if not (n["kind"] == "role" and not x["open"])] or not x["open"]]
    clear = [x for x in exits if x not in held]
    names = lambda xs: ", ".join("`" + x["short"] + "`" for x in xs[:8]) + (f" and {len(xs) - 8} more" if len(xs) > 8 else "")
    if not exits:
        exits_line = "No entry point of these contracts sends tokens or the coin out."
    elif not held:
        exits_line = (f"The one entry point that sends value out needs no off-chain part and no key of this app before it can "
                      f"run: {names(clear)}." if len(exits) == 1 else
                      f"None of the {len(exits)} entry points that send value out needs an off-chain part or a key of this app "
                      f"before it can run: {names(clear)}.")
    elif not clear:
        exits_line = (f"{'The one' if len(exits) == 1 else 'Every'} entry point that sends value out{'' if len(exits) == 1 else f' ({len(exits)})'} needs an off-chain part or a key before it can "
                      f"run: {names(held)}.")
    else:
        exits_line = (f"Of the {len(exits)} entry points that send value out, these need an off-chain part or a key before "
                      f"they can run: {names(held)}. These need none: {names(clear)}.")

    present = {i["class"] for i in items} | {d["class"] for d in declared} | ({"key"} if upgrade["sure"] else set())
    present.discard("self")
    ladder = [
        {"q": "Does it run without any other contract?", "yes": "chain" not in present,
         "because": _because(items, "chain")},
        {"q": "Does it run without anything off-chain bringing data in or pressing a step?", "yes": "offchain" not in present,
         "because": _because(items, "offchain") + [d["title"] for d in declared if d["class"] == "offchain"]},
        {"q": "Is it free of keys that can change its rules, stop it or change its code?", "yes": "key" not in present,
         "because": _because(items, "key") + [d["title"] for d in declared if d["class"] == "key"]
                    + [f"{x['what']} in {x['file']}" for x in upgrade["sure"] if not any(i["kind"] == "upgrade" for i in items)][:3]},
        {"q": "Can people use it without a website, an indexer or a server of the project?",
         "yes": None if not answered else not [d for d in declared if d["class"] == "declared" and d["required"]],
         "because": [d["title"] for d in declared if d["class"] == "declared" and d["required"]]
                    or [d["title"] + " (declared as not needed by a user)" for d in declared if d["class"] == "declared"]},
    ]
    if "key" in present or "offchain" in present:
        parts = []
        if "offchain" in present:
            parts.append("needs off-chain parts to run")
        if "key" in present:
            parts.append("is governed by off-chain keys")
        headline = "The logic is on-chain, and the app " + " and ".join(parts) + "."
    elif "chain" in present:
        headline = "Fully on-chain. It depends on other contracts' code, and on nothing outside the chain that the contracts show."
    else:
        headline = "Fully on-chain and self-contained, as far as the contracts show."
    return {"classes": know["classes"], "kinds": know["kinds"], "items": items, "entries": entries, "declared": declared,
            "declaredFile": answered, "missing": missing, "unknownKinds": unknown, "ladder": ladder, "headline": headline,
            "exits": exits, "exitsLine": exits_line, "upgrade": upgrade,
            "roles": [{"who": w, "entries": sorted(set(ids))} for w, ids in sorted(roles.items())]}


def upgrade_signs(index, project, src_fns):
    """What shows that the app's code can be replaced. `sure`: an upgrade function, an upgradeable base, a proxy the
    contracts or a deploy script create. `delegate`: a delegatecall to an address that can change. `maybe`: a contract
    written to sit behind a proxy, with no proxy in sight. `parts`: a role can point the app at another contract, which
    replaces a part of what it runs and leaves its own code as it is."""
    sure, delegate, maybe, parts = [], [], [], []

    def add(to, f, line, what):
        rec = {"fn": int(f["id"]) if f else None, "short": f["short"] if f else "", "file": f["file"] if f else "", "line": line, "what": what}
        if not any(x["what"] == what and x["file"] == rec["file"] for x in to):
            to.append(rec)
        return rec

    runs_other = {f["contract"] for f in src_fns.values() for q in f["facts"]
                  if (q["k"] == "delegatecall" and not q.get("fixed")) or q.get("op") == "assembly delegatecall"}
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
            elif q["k"] == "delegatecall" and not q.get("fixed"):
                add(delegate, f, q["line"], f"{f['short']} runs the code of an address that can change")
            elif q.get("op") == "assembly delegatecall":
                add(delegate, f, q["line"], f"{f['short']} runs another contract's code by an assembly `delegatecall`, whose target the scan cannot read")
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
    called = [(q.get("toText") or q.get("to", "")) for f in src_fns.values() for q in f["facts"] if q["k"] in ("extcall", "lowcall")]
    for f in src_fns.values():
        if f.get("entry") and f.get("mutating") and not f.get("guard", {"open": True})["open"]:
            for x in [f["id"]] + list(f.get("reach", {}).get("ids", [])):
                for w in src_fns.get(str(x), {"writes": []})["writes"]:
                    if re.match(r"^\w+$", w["field"]) and any(re.search(r"\b" + re.escape(w["field"]) + r"\b", t) for t in called):
                        add(parts, f, w["line"], f"`{f['short']}` writes `{w['field']}`")
    return {"sure": sure, "delegate": delegate, "maybe": maybe, "parts": parts}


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
            out.append(f"{tick(aged)} reads the time of the answer: read there what it does with an old one.")
        if cast:
            out.append(f"{tick(cast)} casts the answer to an unsigned number without comparing it with zero: read what a zero and "
                       "a negative answer do.")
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


def _sends(fx, fns):
    """Does this function send tokens or the coin out of the contract?"""
    if not fx or fx.get("where") != "src":
        return False
    for q in fx["facts"]:
        if q["k"] in ("valuecall", "stipend") or (q["k"] == "extcall" and q.get("fn") == "transfer") \
                or (q["k"] == "safeerc" and q.get("fn") == "safeTransfer"):
            return True
    return any(fns.get(str(e["to"]), {}).get("name") == "transfer" for e in fx.get("encodes", []))


def _because(items, cls):
    return [i["title"] for i in items if i["class"] == cls]
