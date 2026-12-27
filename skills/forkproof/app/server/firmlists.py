"""The audit firms' public lists and the skill's own sweep, with this project's answer to each row.

A list is one file of `data/auditors/`: every check a firm published, in this skill's own words, with the file of the firm it
comes from. The sweep is the list of the skill's own bug classes, read from `references/audit/bug-classes/`. A project answers
them in Markdown, which scripts/auditors.py starts and any editor can write:

  audit/SWEEP.md             one table per file of bug classes
  audit/external/<key>.md    one table per topic of a firm's list

Each row gets one verdict:

  ALREADY SAFE    a test of the project already holds it: the row names the test
  NEW COVERAGE    it holds, and the test that says so was written for this row: the row names it
  READ            no test can say it: the row says what was read, and what it showed
  BY DESIGN       it does not hold, on purpose: the row names the entry of audit/WHY.md
  N/A             its subject does not exist in this app: the row says why
  OPEN FINDING    it is false today: the row names the finding of audit/FINDINGS.md

One row `all` answers a whole topic, when the app has nothing the topic is about. This file reads and compares; it writes nothing.
"""
import glob
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(os.path.dirname(HERE))
LISTS = os.path.join(SKILL, "data", "auditors")
CLASSES = os.path.join(SKILL, "references", "audit", "bug-classes")
SWEEP, FOLDER = "audit/SWEEP.md", "audit/external"

VERDICTS = {"ALREADY SAFE": "safe", "NEW COVERAGE": "new", "READ": "read", "BY DESIGN": "design", "N/A": "na", "OPEN FINDING": "finding"}
# topic: (title, the words that show its subject in the code, what the scan then did not find). No words: every app has the subject
TOPICS = {
    "flow": ("Logic and state", "", ""),
    "access": ("Who may call", "", ""),
    "calls": ("Calls to other contracts", "", ""),
    "token": ("Tokens", r"\bI?ERC20\w*\b|\btransfer(From)?\s*\(|\bsafeTransfer", "no token that is held or moved"),
    "native": ("The native coin", r"\bmsg\.value\b|\bpayable\b|\breceive\s*\(\s*\)|\{\s*value\s*:", "no place that takes or sends the coin"),
    "nft": ("NFTs", r"ERC721|ERC1155|\bownerOf\b|\btokenURI\b", "no NFT"),
    "math": ("Math, units and casts", "", ""),
    "shares": ("Shares and vaults", r"ERC4626|shares|convertTo(Shares|Assets)", "no shares minted against assets"),
    "rewards": ("Staking and rewards", r"reward|\bstak(e|ed|ing)\b|emission|vest|per_?(share|weight|token|unit|stake|liquidity|point)|\baccru|accumul|dividend|distribut|weight",
                "no stake, no reward and nothing shared out by weight"),
    "price": ("Prices and oracles", r"latestRoundData|oracle|aggregator|getPrice|slot0|getReserves|\bobserve\s*\(|\bprice\b|twap", "no price read from outside"),
    "amm": ("Trades, pools and liquidity", r"swap|liquidity|\bpool\b|slippage|minAmount|amountOutMin|sqrtPrice|\btick", "no trade and no pool"),
    "lending": ("Lending and liquidation", r"borrow|liquidat|collateral|\bloan|\bdebt\b|flashLoan", "no loan"),
    "signature": ("Signatures", r"ecrecover|ECDSA|isValidSignature|\bpermit\s*\(|EIP712|\bnonces?\b", "no signature"),
    "account": ("Smart accounts", r"validateUserOp|UserOperation|EntryPoint|isValidSignature|paymaster|0xaa\b", "no smart account code"),
    "crosschain": ("Several chains", r"bridge|lzReceive|ccip|wormhole|axelar|hyperlane|\bchainid\b|messenger|crosschain", "nothing that crosses chains"),
    "governance": ("Votes and proposals", r"propos(e|al)|quorum|castVote|getVotes|delegat(e|ee)\b|timelock", "no vote and no proposal"),
    "settings": ("What an owner can set or stop", r"onlyOwner|\bowner\b|onlyRole|AccessControl|\bpaus|\bset[A-Z]\w*\s*\(", "no owner and no setting"),
    "proxy": ("Proxies, clones and upgrades", r"delegatecall|proxy|upgradeTo|initializ|\bclone|create2|\bBeacon\b", "no proxy, clone or delegatecall"),
    "init": ("Deployment and wiring", "", ""),
    "dos": ("Stopping somebody else", "", ""),
    "time": ("Time, order and randomness", "", ""),
    "assembly": ("Assembly and low-level code", r"\bassembly\b|\bunchecked\b|\.call\s*\(|\.staticcall\s*\(|abi\.encodePacked", "no assembly, unchecked block or low-level call"),
    "tests": ("The tests", "", ""),
    "docs": ("Documents, comments and events", "", ""),
}
ALL = re.compile(r"(?i)^(all|the whole (topic|file)|whole (topic|file))$")


def _read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return None


def firms():
    """Every firm's list that ships with the skill, in the order the pages show them."""
    out = []
    for path in glob.glob(os.path.join(LISTS, "*.json")):
        with open(path, encoding="utf-8") as fh:
            out.append(json.load(fh))
    return sorted(out, key=lambda d: (d.get("order", 99), d["firm"]))


def sweep():
    """The skill's own bug classes as a list of the same shape: a topic is one file, a row is one class."""
    rows, topics = [], {}
    for path in sorted(glob.glob(os.path.join(CLASSES, "[0-9][0-9]-*.md"))):
        name, text = os.path.basename(path), _read(path) or ""
        if "-method-" in name:                     # ways to look, not things that must hold
            continue
        key, parts = name[:2], re.split(r"(?m)^(#{2,3} .+)$", text)
        applies = re.search(r"(?s)\*\*Applies when:?\*\*:?\s*(.*?)(?:\n\s*\n|\Z)", text)
        topics[key] = {"title": f"{key} {text.split(chr(10), 1)[0].lstrip('# ').strip()}", "file": "references/audit/bug-classes/" + name,
                       "applies": re.sub(r"\s+", " ", applies.group(1)).strip() if applies else ""}
        for i in range(1, len(parts), 2):
            body = parts[i + 1]
            what = re.search(r"(?s)\*\*The property\.\*\*\s*(.*?)(?:\n\s*\n|\Z)", body)
            if parts[i].startswith("### ") and what:
                how = re.search(r"(?s)\*\*How to test it\.\*\*\s*(.*?)(?=\n\s*\n|\Z)", body)
                first = what.group(1)
                clean = lambda s: re.sub(r"\s+", " ", re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s or "")).strip()
                rows.append({"id": f"C{key}-{sum(r['topic'] == key for r in rows) + 1}", "topic": key, "check": parts[i].lstrip("# ").strip(), "says": clean(first),
                             "try": clean(how.group(1)) if how else "", "from": "references/audit/bug-classes/" + name, "class": key})
    return {"key": "sweep", "firm": "Forkproof's own sweep", "sources": [], "rows": rows, "topics": topics}


def every():
    return [sweep()] + firms()


def folder_of(project=None):
    """The folder of the firms' lists: the standard one, or the one the project names (`documents.firms`)."""
    return project.doc("firms").rstrip("/") if project is not None else FOLDER


def path_of(lst, project=None):
    if lst["key"] == "sweep":
        return project.doc("sweep") if project is not None else SWEEP
    return f"{folder_of(project)}/{lst['key']}.md"


def title_of(lst, topic):
    return lst["topics"][topic]["title"] if lst["key"] == "sweep" else TOPICS[topic][0]


def ordered(lst):
    """The topics of a list, in the order its document shows them."""
    have = {r["topic"] for r in lst["rows"]}
    return [t for t in (lst["topics"] if lst["key"] == "sweep" else TOPICS) if t in have]


def cells(line):
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def answers(lst, text):
    """What a document answers: {row id or "all:<topic>": (verdict, tests, why, line)}, and the rows it holds that the list does not."""
    ids, by_title = {r["id"]: r for r in lst["rows"]}, {r["check"].lower(): r for r in lst["rows"]}
    names = {title_of(lst, t).lower(): t for t in ordered(lst)}
    out, unknown, topic, head = {}, [], None, []
    for n, line in enumerate(text.split("\n"), 1):
        if line.startswith("## "):
            topic, head = names.get(line[3:].strip().lower()), []
        elif not line.startswith("|"):
            head = []
        elif not head:
            head = ["why" if c.lower().startswith("why") else c.lower() for c in cells(line)]
        elif re.match(r"^\|\s*:?-{3,}", line) or not {"id", "verdict", "tests"} <= set(head):
            continue
        else:
            row = dict(zip(head, cells(line)))
            name, value = row.get("id", ""), (row.get("verdict", "").strip("`* ").upper(), row.get("tests", ""), row.get("why", ""), n)
            if ALL.match(name):
                if topic and value[0]:
                    out["all:" + topic] = value
                continue
            # an id of the sweep moves when a class is added before it: the title says which class a row is about
            r = by_title.get(row.get("what must hold", "").lower()) or ids.get(name)
            if r is None:
                unknown.append((name, n))
            elif value[0] or r["id"] not in out:
                out[r["id"]] = value
    return out, unknown


def unanswered(text):
    """How many classes the sweep's document leaves without a verdict."""
    lst = sweep()
    got = answers(lst, text)[0]
    return sum(1 for r in lst["rows"] if not got.get(r["id"], ("",))[0] and "all:" + r["topic"] not in got)


def _names(text):
    return re.findall(r"[A-Za-z_]\w*", re.sub(r"[`*]", "", text))


NAMED_IDS = re.compile(r"^(?:test|testFuzz|testFork|invariant|statefulFuzz|check|prove)_(?:coverage_)?((?:[A-Z][A-Za-z0-9]*\d[a-z]?_)+)")


def known_tests(tests):
    """Every word that names a test: its id, its function's name, each further id its name carries (`test_G53_G54_...`
    measures the two rows `G53` and `G54` in one transaction), and an id without its letter (`VW7` names its parts `VW7a`
    and `VW7b`)."""
    out = set()
    for t in tests:
        out.update(x for x in (t.get("id"), t.get("name")) if x)
        m = NAMED_IDS.match(t.get("name") or "")
        if m:
            out.update(x for x in m.group(1).split("_") if x)
    return out | {re.sub(r"[a-z]$", "", x) for x in out if re.match(r"^[A-Z][A-Za-z0-9]*\d[a-z]$", x)}


def judge(value, tests, findings, why, prefix="F", names=None):
    """What an answer lacks, or nothing. `tests` are the ids and names of the test tree, `None` when it was not read.
    `prefix` is the letters of the project's finding ids, `names` the project's own names of the three documents an answer
    can point to."""
    verdict, named, reason, _ = value
    names = names or {"findings": "audit/FINDINGS.md", "why": "audit/WHY.md", "security": "audit/SECURITY.md"}
    bare = re.sub(r"[-–—`\s.]", "", reason)
    if verdict not in VERDICTS:
        return f"the verdict is `{verdict}`. Write one of: {', '.join(VERDICTS)}"
    if verdict in ("ALREADY SAFE", "NEW COVERAGE"):
        ids = _names(named)
        if not ids:
            return f"`{verdict}` names no test"
        gone = [x for x in ids if tests is not None and x not in tests]
        return f"{', '.join(f'`{x}`' for x in gone)} {'is' if len(gone) == 1 else 'are'} in no test" if gone else ""
    if verdict in ("N/A", "READ") and len(bare) < 8:
        what = "reason" if verdict == "N/A" else "account of what was read"
        return f"`{verdict}` says `{reason.strip()}`, too short to be checked: write the {what} in a sentence" if bare else f"`{verdict}` gives no {what}"
    if verdict == "OPEN FINDING":
        ids = re.findall(r"\b" + re.escape(prefix) + r"-\d+", named + " " + reason)
        return "" if ids and all(x in findings for x in ids) else f"`OPEN FINDING` names no finding of {names['findings']}"
    if verdict == "BY DESIGN":
        ids = re.findall(r"\bWHY-\d+", named + " " + reason)
        if (not ids and "section 7" not in reason) or any(x not in why for x in ids):
            return f"`BY DESIGN` names no entry of {names['why']} and no point of section 7 of {names['security']}"
    return ""


def run(index, project):
    """Every list with this project's answers. `problems` are answers that do not stand; `open` counts rows with no answer."""
    tests = known_tests(index.get("tests", [])) if index.get("testsOk", True) else None
    prefix = project.finding
    names = {"findings": project.doc("findings"), "why": project.doc("why"), "security": project.doc("security")}
    # a finding is known by its entry in the ledger or by its row in the security document's own table of findings
    findings = set(re.findall(r"\b" + re.escape(prefix) + r"-\d+", (_read(os.path.join(project.root, names["findings"])) or "")
                              + (_read(os.path.join(project.root, names["security"])) or "")))
    why = set(re.findall(r"\bWHY-\d+", _read(os.path.join(project.root, names["why"])) or ""))
    code = "\n".join(re.sub(r"(?s)/\*.*?\*/|//[^\n]*", "", _read(p if os.path.isabs(p) else os.path.join(project.root, p)) or "") for p in project.sources(project.src))
    out = {"lists": [], "problems": []}
    for lst in every():
        rel = path_of(lst, project)
        text = _read(os.path.join(project.root, rel))
        got, unknown = answers(lst, text) if text is not None else ({}, [])
        bad, rows, count = [], [], {v: 0 for v in list(VERDICTS.values()) + ["open"]}
        faults = {k: judge(v, tests, findings, why, prefix, names) for k, v in got.items() if v[0]}
        for k in got:
            if k.startswith("all:") and not faults.get(k):
                if got[k][0] != "N/A":
                    faults[k] = "one row for a whole topic can only say `N/A`"
                elif lst["key"] != "sweep" and not TOPICS[k[4:]][1]:
                    faults[k] = "every app has the subject of this topic, so its rows are answered one by one"
        for k, wrong in faults.items():
            if wrong:
                bad.append(f"{rel}:{got[k][3]}: {title_of(lst, k[4:]) + ', the whole topic' if k.startswith('all:') else k}: {wrong}")
        bad += [f"{rel}:{n}: `{name}` is no row of this list" for name, n in unknown]
        for r in lst["rows"]:
            v = got.get(r["id"])
            k = r["id"] if v and v[0] else "all:" + r["topic"]
            v = got.get(k)
            state = VERDICTS.get(v[0]) if v and v[0] and not faults.get(k) else "open"
            count[state] += 1
            if text is not None:
                rows.append({**{x: r[x] for x in ("id", "topic", "check", "from", "class")}, "try": r["try"] or r.get("says", ""), "state": state,
                             "tests": _names(v[1]) if v and state in ("safe", "new") else [], "why": v[2] if v and state != "open" else ""})
        hints = {} if lst["key"] == "sweep" else {t: TOPICS[t][2] for t in ordered(lst) if TOPICS[t][1] and not re.search(TOPICS[t][1], code, re.I)}
        out["problems"] += bad
        out["lists"].append({"key": lst["key"], "firm": lst["firm"], "file": rel, "started": text is not None, "count": count, "total": len(lst["rows"]),
                             "sources": lst["sources"], "topics": [{"key": t, "title": title_of(lst, t), "none": hints.get(t, "")} for t in ordered(lst)], "rows": rows,
                             "problems": bad})
    began = [x for x in out["lists"] if x["started"] and x["key"] != "sweep"]
    out["summary"] = {"lists": len(out["lists"]) - 1, "started": len(began), "answered": sum(x["total"] - x["count"]["open"] for x in out["lists"] if x["started"]),
                      "total": sum(x["total"] for x in out["lists"] if x["started"]), "open": sum(x["count"]["open"] for x in out["lists"] if x["started"]),
                      "sweep": out["lists"][0]["started"], "all": sum(x["total"] for x in out["lists"])}
    return out


def link(src, path=""):
    return f"https://github.com/{src['repo']}/{'blob' if path else 'tree'}/{src['commit']}{'/' + path if path else ''}"


def index_text(state, project=None):
    sweep_from_here = os.path.relpath(project.doc("sweep"), folder_of(project)).replace(os.sep, "/") if project is not None else "../SWEEP.md"
    out = ["# The audit firms' public lists, answered", "",
           "**None of these firms audited this project.** Each file answers, row by row, the questions a firm published. Written by",
           "`npx forkproof auditors --index`; do not edit it by hand.", "",
           "| List | Rows | Already safe | New coverage | Read | By design | N/A | Open finding | No answer yet | Source |",
           "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
    total = [0] * 8
    for x in state["lists"]:
        if x["started"]:
            row_ = [x["total"]] + [x["count"][k] for k in ("safe", "new", "read", "design", "na", "finding", "open")]
            total = [a + b for a, b in zip(total, row_)]
            file = sweep_from_here if x["key"] == "sweep" else x["key"] + ".md"
            src = "<br>".join(f"[{s['repo']}]({link(s)}) `{s['commit'][:7]}`, {s['licence']}" for s in x["sources"]) or "the skill's bug classes"
            out.append(f"| [{x['firm']}]({file}) | " + " | ".join(map(str, row_)) + f" | {src} |")
    out.append("| **All** | " + " | ".join(f"**{n}**" for n in total) + " |  |")
    return "\n".join(out) + "\n"


def index_problem(project, state):
    folder = folder_of(project)
    have = _read(os.path.join(project.root, folder, "README.md"))
    return have is not None and have != index_text(state, project) and f"{folder}/README.md: its counts are not the counts of the lists: run `auditors.py --index`"
