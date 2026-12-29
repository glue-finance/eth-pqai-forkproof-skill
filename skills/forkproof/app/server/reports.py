"""The audit reports in the folder: who read the code, when, and at which commit, as far as the files say it.

A report is a document somebody who did not write the code made about it: a PDF, or a text that names its auditor. It is
not one of these, which live in the same folders and carry the same words:

  the project's own audit documents    `audit/SECURITY.md`, `audit/FINDINGS.md`, `audit/WHY.md` and the others Forkproof keeps
  the lists of public questions        `.forkproof/firms/`, which is never read here, or `audit/external/` before 1.5.0: a firm's name stands on each, and no
                                       firm saw the project
  a review the team or an AI wrote     it names the team, or an AI, as its reader
  a proposal, a scope, an invoice      a firm's name and a date, and no review

What is said of a report is what its name, its words and its links say. A PDF is read without a library: its links, which
name the repository and the commit that was read, and its words where the file stores them as letters. Many files do not,
and one that is encrypted gives nothing: then only its name speaks, and the answer says so. No file here can say that every
finding was closed, or that nothing changed after the commit.
"""
import os
import re
import zlib

import compiler
import files

# who reads code for others: (the name to show, how it is written in a file's name or on a page)
FIRMS = [(t, re.compile(r"(?<![a-z0-9])(" + rx + r")(?![a-z0-9])", re.I)) for t, rx in (
    ("ABDK", r"abdk([\s_-]*consulting)?"), ("Ackee Blockchain", r"ackee([\s_-]*blockchain)?"), ("Asymmetric Research", r"asymmetric[\s_-]*research"), ("Auditmos", "auditmos"), ("BailSec", "bailsec"),
    ("Blackthorn", "blackthorn"), ("BlockSec", "blocksec"), ("Burra Security", r"burra([\s_-]*sec(urity)?)?"), ("Cantina", "cantina"), ("CD Security", r"cd[\s_-]*security"), ("Certora", "certora"), ("CertiK", "certik"),
    ("ChainLight", "chainlight"), ("ChainSecurity", r"chain[\s_-]*security"), ("Code4rena", r"code4rena|c4rena|code[\s_-]?423n4"), ("CodeHawks", "codehawks"), ("Coinspect", "coinspect"), ("ConsenSys Diligence", r"consensys([\s_-]*diligence)?|diligence"),
    ("Cyfrin", "cyfrin"), ("Decurity", "decurity"), ("Dedaub", "dedaub"), ("Electisec", "electisec"), ("Enigma Dark", r"enigma[\s_-]*dark"), ("Guardian Audits", r"guardian[\s_-]*audits?"), ("Hacken", "hacken"), ("Halborn", "halborn"),
    ("Hashlock", "hashlock"), ("Hats Finance", r"hats[\s_-]*finance"), ("Hexens", "hexens"), ("Immunefi", "immunefi"), ("Kudelski Security", r"kudelski([\s_-]*security)?"), ("Least Authority", r"least[\s_-]*authority"),
    ("Macro", r"0x[\s_-]*macro"), ("MixBytes", "mixbytes"), ("Nethermind", "nethermind"), ("NCC Group", r"ncc([\s_-]*group)?"), ("Oak Security", r"oak[\s_-]*security"), ("Octane", r"octane([\s_-]*security)?"), ("Omniscia", "omniscia"),
    ("OpenZeppelin", r"open[\s_-]*zeppelin"), ("OtterSec", r"ottersec|otter[\s_-]*sec"), ("Pashov Audit Group", r"pashov([\s_-]*audit[\s_-]*group)?"), ("PeckShield", "peckshield"), ("Quantstamp", "quantstamp"), ("QuillAudits", r"quill[\s_-]*audits?"),
    ("Recon", r"recon([\s_-]*fuzz)?"), ("Runtime Verification", r"runtime[\s_-]*verification"), ("Sherlock", "sherlock"), ("Shieldify", "shieldify"), ("Sigma Prime", r"sigma[\s_-]*prime"), ("SlowMist", "slowmist"), ("Solidified", "solidified"),
    ("Spearbit", "spearbit"), ("Statemind", "statemind"), ("Three Sigma", r"three[\s_-]*sigma"), ("Trail of Bits", r"trail[\s_-]*of[\s_-]*bits|tob"), ("Trust Security", r"trust[\s_-]*security"), ("Veridise", "veridise"), ("Verilog Solutions", "verilog"),
    ("yAudit", r"y[\s_-]?audit"), ("yAcademy", "yacademy"), ("Zellic", "zellic"), ("Zenith", "zenith"), ("Zokyo", "zokyo"))]
FOLDER = re.compile(r"^(audits?|security|(audit|security)[\s_-]?(audits?|reports?|reviews?)|(external|third[\s_-]?party)[\s_-]?audits?|audit[\s_-]?reports?)$", re.I)
WORDS = re.compile(r"(?<![a-z])(audits?|audited|(security|code)[\s_-]*(review|assessment|audit|analysis)|review|assessment|formal[\s_-]*verification|pen[\s_-]?test|contest|competition)(?![a-z])", re.I)
OTHER = re.compile(r"(?<![a-z])(proposal|quote|quotation|invoice|engagement|contract[\s_-]*for|sow|statement[\s_-]*of[\s_-]*work|scope|scoping|whitepaper|white[\s_-]?paper|litepaper|checklist|template|questionnaire|rfp|readiness|preparation|prep|brief|kickoff|agreement|nda|plan|deck|slides|architecture|overview|design|specs?|specification|notes|minutes|meeting|response|roadmap|diagram|tokenomics|economics|gas|benchmarks?|coverage|presentation|guide|manual|threat[\s_-]*model|known[\s_-]*issues)(?![a-z])", re.I)
OURS = re.compile(r"(?<![a-z])(internal|self|ourselves|our own|the (team|authors?|builders?|developers?|project)|in-?house|claude|codex|gpt[\w-]*|chatgpt|gemini|copilot|cursor|an? ai|llm|ai agents?|forkproof|not answered yet|nobody|none|tbd|n/a|pending)(?![a-z])", re.I)
DENIES = re.compile(r"\bnot an? (?:\w+ ){0,2}audit\b|none of (?:these|the) firms|did not (?:review|audit|see)|\bchecklist\b|\bpublic (?:list|questions)\b|\bpublished questions\b|\bbest practices\b", re.I)
REPORT = re.compile(r"^\s*#?\s*[^\n]*\b((audit|security|code|verification)\s+(report|review|assessment|audit)|(audit|review|assessment)\s+(of|report|by))\b", re.I)
BY = re.compile(r"^[ \t*_#>|\-]{0,12}(?P<how>(?:report )?prepared by|audited by|reviewed by|(?:security )?(?:review|audit|assessment)(?: conducted| performed)? by|conducted by|performed by|(?:lead )?auditors?|audit(?:ing)? firm|(?:lead )?security researchers?)[ \t*_]{0,6}[:|][ \t*_|]{0,8}(?P<who>[^\n|]{2,120})", re.I | re.M)
GENERIC = re.compile(r"^(audits?|audited|auditing|reports?|security|reviews?|reviewed|assessment|analysis|final|draft|public|published|version|v?\d+(\.\d+)*|the|of|by|for|and|on|to|smart|contracts?|protocol|protocols|managed|competition|contest|diff|fix|fixes|"
                     r"mitigation|libs?|core|code|codebase|pdf|full|summary|formal|verification|consulting|labs?|group|part|phase|round|january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec|q[1-4])$", re.I)
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
MONTH = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
REPO = re.compile(r"https?://(?:www\.)?(?:github|gitlab)\.com/([\w.\-]+)/([\w.\-]+?)(?:\.git)?(?:/(?:-/)?(tree|commit|blob)/([0-9a-f]{7,40})(?![0-9a-z])[^\s)\"'>\]]*|/?(?=$|[\s)\"'>\]#?]))", re.I)
PDF, INFLATED, MOST = 30_000_000, 40_000_000, 60                    # bytes read of a PDF; bytes its streams may become; files read
_KEPT = {}


# ── a PDF, without a library ──
def pdf(raw):
    """{"links", "words", "locked"}: the web addresses a PDF links to, and the words of its pages where the file stores them
    as letters. `locked`: the file is encrypted, and nothing in it can be read here."""
    if re.search(rb"/Encrypt\s+\d+\s+\d+\s+R|/Encrypt\s*<<", raw):
        return {"links": [], "words": "", "locked": True}
    links, pages, left, at = [], [], INFLATED, 0
    uri, opens = re.compile(rb"/URI\s*\(((?:\\.|[^\\()])*)\)"), re.compile(rb"stream\r?\n")
    links += uri.findall(raw)
    while left > 0:
        m = opens.search(raw, at)
        if not m:
            break
        end = raw.find(b"endstream", m.end())
        end = len(raw) if end < 0 else end
        at = end + len(b"endstream")
        try:
            body = zlib.decompressobj().decompress(raw[m.end():end], min(left, 4_000_000))
        except zlib.error:
            continue
        left -= len(body)
        links += uri.findall(body)
        if len(pages) < 8 and (b"TJ" in body or b"Tj" in body):
            said = _words(body)
            if sum(c.isalpha() for c in said) > 20:
                pages.append(said)
    return {"links": [x.decode("latin-1").replace("\\", "") for x in links], "words": "\n".join(pages), "locked": False}


def _words(body):
    out = []
    # neither bracket may open again inside its own: a file made to be slow would otherwise be read again from each of them
    for m in re.finditer(rb"\[((?:\((?:\\.|[^\\()])*\)|[^\[\]\\(])*)\]\s*TJ|\(((?:\\.|[^\\()])*)\)\s*Tj", body[:600_000]):
        if m.group(2) is not None:
            out.append(m.group(2))
            continue
        said = b""
        for word, gap in re.findall(rb"\(((?:\\.|[^\\()])*)\)|(-?\d+(?:\.\d+)?)", m.group(1)):
            said += (b" " if float(gap) < -180 else b"") if gap else word           # a wide gap between two pieces is a space
        out.append(said)
    text = b" ".join(out).decode("latin-1")
    return re.sub(r"[^\x20-\x7e]", " ", re.sub(r"\\[0-7]{3}|\\(.)", lambda k: k.group(1) or " ", text))


# ── when ──
def when(text):
    """The first day or month a text names, as 2026-03-01 or 2026-03. "" when it names none."""
    found = []
    for rx, turn in ((r"(?<!\d)(20[12]\d)[-_. ]?(0[1-9]|1[0-2])[-_. ]?(0[1-9]|[12]\d|3[01])(?!\d)", lambda m: "-".join(m.groups())),
                     (r"(?<!\d)(0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?[-_. ]+" + MONTH + r"[-_., ]+(20[12]\d)(?!\d)", lambda m: f"{m.group(3)}-{_month(m.group(2))}-{int(m.group(1)):02d}"),
                     (r"(?<![a-z])" + MONTH + r"[-_. ]+([12]\d|3[01]|0?[1-9])(?:st|nd|rd|th)?[-_., ]+(20[12]\d)(?!\d)", lambda m: f"{m.group(3)}-{_month(m.group(1))}-{int(m.group(2)):02d}"),
                     (r"(?<!\d)(20[12]\d)[-_. ](0[1-9]|1[0-2])(?!\d)", lambda m: "-".join(m.groups())),
                     (r"(?<![a-z])" + MONTH + r"[-_., ]*(20[12]\d)(?!\d)", lambda m: f"{m.group(2)}-{_month(m.group(1))}"),
                     (r"(?<!\d)(20[12]\d)[-_. ]*" + MONTH + r"(?![a-z])", lambda m: f"{m.group(1)}-{_month(m.group(2))}")):
        m = re.search(rx, text, re.I)
        if m:
            found.append((m.start(), -len(turn(m)), turn(m)))
    return min(found)[2] if found else ""


def _month(word):
    return f"{MONTHS.index(word[:3].lower()) + 1:02d}"


# ── who, and what was read ──
def firms(text):
    return list(dict.fromkeys(t for t, rx in FIRMS if rx.search(text)))


def _left(stem, known):
    """What is left of a file's name without its date, the project's own words and the words every report has: the name of
    whoever wrote it, when it is one or two words. "" otherwise."""
    stem = re.sub(r"(?<!\d)20[12]\d([-_. ]?\d{2}){0,2}(?!\d)", " ", stem)
    words = [w for w in re.split(r"[\s_\-.,()]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", stem)) if w]
    left = [w for w in words if not GENERIC.match(w) and w.lower() not in known and not re.match(r"^[0-9a-f]{7,40}$", w) and re.search(r"[a-z]", w, re.I)]
    return " ".join(left) if 1 <= len(left) <= 2 and sum(map(len, left)) > 2 else ""


def _repos(links):
    """The repositories a report says it read: those it links to at a commit; else those it links to at all."""
    seen = {}
    for x in links:
        for m in REPO.finditer(x):
            seen.setdefault(f"{m.group(1)}/{m.group(2)}", {}).setdefault(m.group(3) or "", []).append((m.group(4) or "").lower())
    for kind in ("tree", "commit", "blob", ""):
        hit = {r: next((c for c in kinds[kind] if c), "") for r, kinds in seen.items() if kind in kinds}
        if hit:
            return hit
    return {}


def _cited(text):
    """The commit a text names beside the word."""
    m = re.search(r"\bcommit(?:\s*(?:hash|id))?[\s:|*_`(\[]{0,8}(?:https?://\S{0,200}/)?([0-9a-f]{40}|(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,39})(?![0-9a-z])", text, re.I)
    return m.group(1).lower() if m else ""


def own_names(project):
    """The contracts and libraries the project's own source declares, by a look at the text."""
    out = set()
    for p in project.sources(project.src):
        try:
            with open(os.path.join(project.root, p), encoding="utf-8", errors="replace") as fh:
                text = fh.read(1_000_000)
        except OSError:
            continue
        text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
        out |= {m.group(1) for m in re.finditer(r"^\s*(?:abstract\s+)?(?:contract|library)\s+([\w$]+)", text, re.M)}
    return out


def _known(tree, remotes, contracts):
    """The project's own words, in small letters: its folder's name, its repository's, its contracts'."""
    out = set()
    for n in [os.path.basename(tree.root), *[p for r in remotes for p in r.split("/")[-2:]], *contracts]:
        out |= {w.lower() for w in re.split(r"[\s_\-.]+", re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", n)) if len(w) > 2} | {n.lower()}
    return out


def find(tree, remotes=(), contracts=()):
    """{"reports": [...], "own": [paths], "lists": [paths], "unplaced": [{file, why}]}.

    `remotes`: the addresses of the project's repository, to tell a report about this repository from one about another.
    Each report: {file, who: [names], sure, whoFrom, when, whenFrom, commit, repos: {owner/name: commit}, here, draft, locked}.
    `sure`: the name is one of the firms above, or the document itself says who wrote it; otherwise it is a word of the file's
    name. `here`: "links" when the report links to this repository, by its owner and its name; "name" when it links to none and is
    named after it or a contract of it, or links to a repository of the same name under another owner (a repository can move, and
    many are called `contracts`: nobody can tell which it was); "elsewhere" when it links to other repositories only; "" when
    nothing ties it to any. `own`: documents of the audit folders that are no report; `lists`: the lists of firms' public
    questions among them."""
    project, out = tree.project, {"reports": [], "own": [], "lists": [], "unplaced": []}
    kept = {project.doc(k) for k in compiler.DOCUMENTS} | set(compiler.DOCUMENTS.values()) | set(compiler.OLDER.values())
    lists = {project.doc("firms").rstrip("/") + "/", compiler.DOCUMENTS["firms"] + "/", compiler.OLDER["firms"] + "/"}
    here = {re.sub(r"\.git$", "", "/".join(r.split("/")[-2:])).lower() for r in remotes}
    titles = {h.split("/")[-1] for h in here} | {os.path.basename(tree.root).lower()} | {c.lower() for c in contracts if len(c) > 5}
    known, tried = _known(tree, remotes, contracts), 0
    for name in tree.files:
        folders, base = name.split("/")[:-1], os.path.basename(name)
        stem, ext = os.path.splitext(base)
        paged, listed = ext.lower() == ".pdf", any(name.startswith(x) for x in lists)
        if ext.lower() not in (".pdf", ".md", ".markdown", ".txt", ".html"):
            continue
        if listed or name in kept:
            out["own"].append(name)
            if listed and not re.match(r"^(readme|index)$", stem, re.I):
                out["lists"].append(name)
            continue
        held = any(FOLDER.match(p) for p in folders)
        if re.match(r"^(readme|index)$", stem, re.I) or not held and not (WORDS.search(stem) and (paged or firms(stem))):
            continue
        tried += 1
        if tried > MOST:
            out["unplaced"].append({"file": name, "why": f"only {MOST} documents are read"})
            continue
        got = _pdf(tree, name) if paged else {"links": [], "words": tree.text(name) or "", "locked": False}
        words, by, who, how, sure = got["words"], BY.search(got["words"][:20000]), firms(stem), "its file name", True
        if by and OURS.search(by.group("who")):
            out["own"].append(name)                                 # the team's own reading, or an AI's
            continue
        if not paged:
            # a text is a report when it says who read the code; the project's own documents, and its answers to a firm's questions, do not
            if DENIES.search(words[:3000]) or not (by or (who and REPORT.search(words[:400]))):
                out["own"].append(name)
                continue
            got["links"] = re.findall(r"https?://[^\s)\"'>\]]+", words)
        if not who and by:
            who, how = firms(by.group("who")) or [files.clean(re.sub(r"\[([^\]]*)\]\([^)]*\)|[*_]", r"\1", by.group("who")), 60)], "its own words"
        if not who and paged and firms(words[:3000]):
            who, how = firms(words[:3000])[:2], "its first pages"
        day, dayFrom = when(stem), "its file name"
        if not day:
            day, dayFrom = when(words[:6000]), "its own words"
        if not who and (when(stem) or WORDS.search(stem)) and _left(stem, known):
            who, how, sure = [files.clean(_left(stem, known), 40)], "its file name", False
        repos = _repos(got["links"])
        commit = next((c for r, c in repos.items() if r.lower() in here and c), "") or next((c for c in repos.values() if c), "") or _cited(words)
        if OTHER.search(stem) or not who or not (day or commit or (paged and (repos or WORDS.search(stem)))):
            out["unplaced"].append({"file": name, "why": "its name says that it is something else than a report" if OTHER.search(stem) else
                                    ("it does not say when the code was read, or at which commit" if who else "it does not say who read the code") + (" (the file is encrypted)" if got["locked"] else "")})
            continue
        mine = [r for r in repos if r.lower() in here]
        moved = [r for r in repos if r.split("/")[1].lower() in {h.split("/")[-1] for h in here}]
        tied = any(re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])", stem.lower()) for t in titles if len(t) > 2)
        out["reports"].append({"file": name, "who": who, "sure": sure, "whoFrom": how, "when": day, "whenFrom": dayFrom if day else "", "commit": commit, "repos": repos,
                               "here": "links" if mine else "name" if moved else "elsewhere" if repos and here else "name" if tied and not repos else "", "draft": bool(re.search(r"\bDRAFT\b", words[:3000])), "locked": got["locked"]})
    out["reports"].sort(key=lambda r: (r["when"], r["file"]))
    return out


def _pdf(tree, name):
    path = tree.path(name)
    try:
        key = (path, os.path.getmtime(path), os.path.getsize(path))
    except OSError:
        key = (path, 0, 0)
    if key not in _KEPT:
        raw = tree.raw(name, PDF)
        if len(_KEPT) > 200:
            _KEPT.clear()
        _KEPT[key] = pdf(raw) if raw and raw[:1024].find(b"%PDF") >= 0 else {"links": [], "words": "", "locked": False}
    return dict(_KEPT[key])
