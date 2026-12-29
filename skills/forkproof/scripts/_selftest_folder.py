"""The part of `selftest.py` that tries whether the code was audited, and what a written answer may change.

The first is read from the project's own folder: the findings ledger, the audit's own list, and the reports of others with the
repository each one names. Each rule has two small folders, made here with invented names: one where the answer is right, and
one that looks the same and is not. A ledger that says "no finding" while half of the list has no answer, a report about
another repository, a grave finding somebody accepted, a list of a firm's questions taken for its audit, a token that comes
out with an address: each of these is a wrong "fine", and stops the self-test.

The second is the rule that no answer covers what the code shows: an answer decides what the scan could not, it counts above a
"partly" only with lines that are in the project, and it never counts above a "no", nor does it make a broken rule disappear.

A Solidity compiler is needed. No forge and no internet are.
"""
import contextlib
import http.server
import io
import json
import os
import shutil
import subprocess
import tempfile
import threading
import zlib

from _common import SKILL, read as text_of
import answered
import check_deployed
import compiler
import crops
import docs
import files
import firmlists
import folder
import indexer
import reports
import review
import serve

SOL = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.24;\n"
SRC = {"src/Jar.sol": SOL + "contract Jar { uint256 public sum; }\n", "src/Lid.sol": SOL + "/* contract Ghost {} */\ncontract Lid { uint256 public held; }\n"}
A, B, C, D = ("0x" + x * 20 for x in ("a1", "b2", "c3", "5e"))
HASH = "4f" * 20
KEY = "ghp_" + "Ab3dE5gH7jK9mN1pQ3sT5vX7zA9cE1gH3jK5"                         # the shape of a token; it opens nothing
FIRM = reports.FIRMS[0][0]                                          # one of the firms the reader knows
OPEN, NONE = "# Findings\n\n## Open\n\n", "None. Everything of the last reading is answered.\n\n"
CLOSED = "## Closed\n\n| Id | State | What holds today |\n| --- | --- | --- |\n"

# a small app with one question the scan reads as "partly" (a price feed), and one place that breaks a rule (tx.origin)
CUP = SOL + """interface IFeed { function latestRoundData() external view returns (uint80, int256, uint256, uint256, uint80); }

contract Cup {
    IFeed public immutable feed;
    address public immutable maker = msg.sender;
    uint256 public seen;
    mapping(address => uint256) public put;

    constructor(IFeed feed_) { feed = feed_; }

    function add() external payable {
        (, int256 price,,,) = feed.latestRoundData();
        require(price > 0);
        put[msg.sender] += msg.value;
    }

    function take(uint256 amount) external {
        put[msg.sender] -= amount;
        (bool ok,) = msg.sender.call{value: amount}("");
        require(ok);
    }

    function look() external { require(tx.origin != maker); seen += 1; }
}
"""


def paper(*links, words="", locked=False):
    """A PDF with these links and these words, the words in a packed stream as most tools write them."""
    said = b"BT " + b" ".join(b"(" + w.encode() + b") Tj" for w in words.split("\n")) + b" ET"
    return (b"%PDF-1.5\n1 0 obj\n<< " + b" ".join(b"/A << /S /URI /URI (" + x.encode() + b") >>" for x in links) + b" >>\nendobj\n2 0 obj\n<< /Filter /FlateDecode >>\nstream\n"
            + zlib.compress(said) + b"\nendstream\nendobj\ntrailer\n<< " + (b"/Encrypt 9 0 R " if locked else b"") + b">>\n%%EOF\n")


def remote(url):
    return f'[core]\n\tbare = false\n[remote "origin"]\n\turl = {url}\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n'


def sweep(part=1.0, finding=""):
    """An answered list of the audit's own bug classes: the first `part` of its topics, each with one answer for the whole topic.
    `finding`: the last answered row says instead that this finding is open."""
    lst = firmlists.sweep()
    topics = firmlists.ordered(lst)
    topics = topics[:max(1, int(len(topics) * part))]
    out = ["# Sweep", ""]
    for x in topics:
        row = [r for r in lst["rows"] if r["topic"] == x][0]
        out += [f"## {firmlists.title_of(lst, x)}", "", "| Id | Verdict | Tests | Why |", "| --- | --- | --- | --- |", "| all | N/A | | This small contract has nothing it is about. |"]
        out += [f"| {row['id']} | OPEN FINDING | | {finding} |"] if finding and x == topics[-1] else []
        out.append("")
    return "\n".join(out)


def run(bad):
    before = len(bad)

    def must(true, words):
        if not true:
            bad.append("the folder: " + words)

    with tempfile.TemporaryDirectory(prefix="fp-selftest-") as tmp:
        count = [0]

        def made(more, source=SRC):
            """A small project with these files beside its contracts."""
            count[0] += 1
            top = os.path.join(os.path.realpath(tmp), str(count[0]), "jar")
            for rel, text in {**source, **more}.items():
                path = os.path.join(top, rel)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "wb") as fh:
                    fh.write(text if isinstance(text, bytes) else text.encode())
            return compiler.Project(top)

        index = {"functions": {}, "contracts": {}, "entryPoints": [], "tests": [], "files": {}, "decls": {}}

        def of(project):
            """What the folder says about the audit: (the answer, what it was made from)."""
            got = folder.run(project, docs.run(index, project), firmlists.run(index, project))
            whole, a = json.dumps(got, ensure_ascii=False), got["audit"]
            must(a["from"] == "folder" and a["text"].strip() and a["lines"], "the answer about the audit has no words, or not what it rests on")
            must(os.path.realpath(tmp) not in whole and KEY not in whole, "an answer carries a folder of this computer, or a token")
            return a, got["facts"]

        read = lambda more: of(made(more))
        _reports(read, made, must)
        _audited(read, made, of, must)

        # ── the address of the source, and the files nobody opens ──
        for url, shown in {f"https://builder:{KEY}@git.invalid/o/jar.git": "https://git.invalid/o/jar", f"https://{KEY}@git.invalid/o/jar": "https://git.invalid/o/jar", "git@git.invalid:o/jar.git": "https://git.invalid/o/jar",
                           "ssh://git@git.invalid:2222/o/jar.git": "https://git.invalid/o/jar", f"https://git.invalid/o/jar?token={KEY}": "https://git.invalid/o/jar", "/home/builder/jar": "", f"https://builder:{KEY}/x@git.invalid/o/jar": ""}.items():
            a, f = read({".git/config": remote(url)})
            must(f["source"] == shown and "builder:" not in json.dumps(a), f"the remote {url.replace(KEY, 'TOKEN')} comes out as `{f['source'].replace(KEY, 'TOKEN')}`")
        tree = files.Tree(made({".env": KEY, "web/.env.local": KEY, "deployer.key": KEY, "keystore/one.json": "{}", "web/secrets.json": json.dumps({"a": KEY})}))
        must(all(tree.text(n) is None for n in (".env", "web/.env.local", "deployer.key", "web/secrets.json")), "a file that by its name holds a secret is opened")

        # ── a file that comes, changes or goes makes the page read the folder again ──
        project = made({f"audits/2026-03-01-jar-{FIRM.lower()}.pdf": paper("https://github.com/o/jar"), ".git/config": remote("https://github.com/o/jar.git")})
        must(len(of(project)[1]["reports"]) == 1, "a report is not found")
        old, path = folder.stamp(project), os.path.join(project.root, "audits", f"2026-03-01-jar-{FIRM.lower()}.pdf")
        os.utime(path, (old + 50, old + 50))
        must(old and folder.stamp(project) > old, "a changed file does not make the page read the folder again")
        shutil.rmtree(os.path.dirname(path))
        must(not of(project)[1]["reports"], "a report that was removed is still named")

        _written(made, must)
        _stops(made, must)

        # ── the one question to a service, asked of a server made here ──
        asked, answers = [], {A: {"match": "exact_match", "runtimeMatch": "exact_match"}, B: {"match": "match", "runtimeMatch": "match"}, C: {"match": None}}

        class Service(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                asked.append(self.path)
                said = answers.get(self.path.rsplit("/", 1)[-1])
                self.send_response(404 if said is None or not said["match"] else 200)
                self.end_headers()
                self.wfile.write(b"no page" if said is None else json.dumps(said).encode())

            def log_message(self, *_):
                pass
        try:
            server = http.server.HTTPServer(("127.0.0.1", 0), Service)
        except OSError:
            server = None                                           # an AI's sandbox may not open a local port
        if server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            kept, check_deployed.SOURCIFY = check_deployed.SOURCIFY, f"http://127.0.0.1:{server.server_address[1]}/contract"
            try:
                heard = {}
                for at in (A, B, C, D):
                    say = io.StringIO()
                    with contextlib.redirect_stdout(say):
                        code = check_deployed.sourcify(1, at)
                    heard[at] = (code, say.getvalue())
            finally:
                check_deployed.SOURCIFY = kept
                server.shutdown()
                server.server_close()
            must(asked == [f"/contract/1/{x}" for x in (A, B, C, D)] and all(x in heard[x][1].split("\n")[0] and "chain 1" in heard[x][1].split("\n")[0] for x in heard), "check_deployed.py --sourcify sends something else than it says first")
            must([heard[x][0] for x in (A, B, C, D)] == [True, True, False, None], f"check_deployed.py --sourcify reads the answers wrongly: {[heard[x][0] for x in heard]}")
    if len(bad) == before:
        print("ok    whether the code was audited: yes only when the audit's own list is answered to its end or a report names this repository, and never beside an open finding; a list of a firm's questions is no audit; "
              "no token comes out")
        print("ok    a written answer decides what the scan could not, counts above a \"partly\" only with lines of the project, and covers neither a \"no\" of the code nor a broken rule")


def _reports(read, made, must):
    """Which file is a report of somebody else, who wrote it, when, and about which repository."""
    ours, theirs = f"https://github.com/o/jar/tree/{HASH}", f"https://github.com/other/thing/tree/{HASH}"
    git = {".git/config": remote("https://github.com/o/jar.git")}
    day = "2026-03-01"
    a, f = read({**git, f"audits/{day}-jar-{FIRM.lower()}.pdf": paper(ours, words="Security Review")})
    r = (f["reports"] or [{}])[0]
    must((r.get("who"), r.get("when"), r.get("here"), r.get("commit")) == ([FIRM], day, "links", HASH) and FIRM in a["text"] and day in a["text"], "a report named after a firm and a day is not found with who, when and at which commit")
    must(a["answer"] == "unknown" and "No audit is recorded" in a["text"], "a report counts although the project keeps no ledger of findings")
    a, f = read({**git, f"audits/{day}-larkspur-reviews.pdf": paper(ours)})
    must([r["who"] for r in f["reports"]] == [["larkspur"]] and not f["reports"][0]["sure"] and "no firm Forkproof knows" in json.dumps(a["lines"], ensure_ascii=False), "a firm this reader does not know is not found by its file name, or is said to be known")
    _, f = read({**git, "audits/jar.md": f"# Security review of Jar\n\nPrepared by: Larkspur Reviews\n\n1 March 2026, commit {HASH}\n"})
    must([(r["who"], r["when"], r["commit"]) for r in f["reports"]] == [(["Larkspur Reviews"], day, HASH)], "a report written as a text is not read")
    a, f = read({**git, f"audits/{day}-{FIRM.lower()}.pdf": paper(theirs)})
    must(f["reports"][0]["here"] == "elsewhere" and "about other repositories" in a["text"], "a report about another repository is taken for one about this one")
    _, f = read({**git, f"audits/{day}-{FIRM.lower()}.pdf": paper(theirs.replace("other/thing", "other/jar"))})
    must(f["reports"][0]["here"] == "name", "a report about a repository of the same name under another owner is taken for one about this one")
    a, f = read({**git, f"audits/{day}-jar-{FIRM.lower()}.pdf": paper(ours, locked=True)})
    must(f["reports"][0]["locked"] and not f["reports"][0]["commit"] and "encrypted" in json.dumps(a["lines"]), "a report that is encrypted is said to be read")
    none = {"the lists of firms' questions": {".forkproof/firms/one.md": f"# {FIRM}\n\nThis is not an audit by {FIRM}.\n", ".forkproof/firms/README.md": "# Lists\n", ".forkproof/SWEEP.md": "# Sweep\n"},
            "the same lists, where an older version wrote them": {"audit/external/one.md": f"# {FIRM}\n\nThis is not an audit by {FIRM}.\n", "audit/external/README.md": "# Lists\n", "audit/SECURITY.md": "# Security\n", "audit/FINDINGS.md": f"# Findings\n\nAudit of 2026-03-01 by {FIRM}\n",
                                                                 "audit/SWEEP.md": "# Sweep\n"},
            "a firm's questions in another folder": {f"audits/{FIRM.lower()}-{day}.md": f"# Security review checklist of {FIRM}\n\nThese are its public questions.\n"},
            "a review by the team": {f"audits/{day}-review.md": "# Security review of Jar\n\nReviewed by: the team\n"}, "a review by an AI": {f"audits/{day}-review.md": "# Security review of Jar\n\nReviewed by: an AI agent\n"},
            "an offer": {f"audits/{day}-{FIRM.lower()}-proposal.pdf": paper(ours)}, "the project's own paper": {"docs/jar-whitepaper.pdf": paper(words="Jar")}}
    for what, more in none.items():
        a, f = read({**git, **more})
        must(not f["reports"] and a["answer"] == "unknown" and "No audit report by somebody outside the project was found" in a["text"], f"{what}: taken for an audit report")
    must(read({**git, **none["the lists of firms' questions"]})[1]["own"] == [], "a file of Forkproof's own folder is read where the reports are looked for")
    must(read({**git, **none["the same lists, where an older version wrote them"]})[1]["lists"] == ["audit/external/one.md"], "the lists of firms' questions are not told from the other documents where an older version wrote them")


def _audited(read, made, of, must):
    """Whether the code was audited with no finding left open: what gives a yes, and what looks the same and gives none."""
    ledger = lambda text: {"audit/FINDINGS.md": text}
    git, day = {".git/config": remote("https://github.com/o/jar.git")}, "2026-03-01"
    report = lambda link="https://github.com/o/jar", **k: {f"audits/{day}-jar-{FIRM.lower()}.pdf": paper(link, **k)}
    clean, full = ledger(OPEN + NONE + CLOSED), {".forkproof/SWEEP.md": sweep()}
    entry = lambda title, severity, state="OPEN": f"### {title}\n\n**Severity.** {severity}\n\n**State.** {state}\n\n**What happens.** Somebody loses a coin.\n\n"

    def want(what, more, answer, *words, without=()):
        a, _ = read({**git, **more})
        gone = [w for w in words if w not in a["text"]] + [w for w in without if w in a["text"]]
        must(a["answer"] == answer and not gone, f"{what}: the answer is `{a['answer']}` and must be `{answer}`" + (f", and its words are wrong about {gone}" if gone else "") + f" ({a['text']})")
        return a

    # nobody audited it: no ledger, the ledger as `init.py` writes it, a ledger with nothing in it
    want("no ledger", {}, "unknown", "No audit is recorded", "does not exist")
    want("no ledger beside a finished list", full, "unknown", "does not exist")
    want("the ledger's own template", {**ledger(text_of(os.path.join(SKILL, "assets", "project", "audit", "FINDINGS.md"))), **full}, "unknown", "No audit is recorded")
    want("a ledger with nothing in it", {**ledger(OPEN + CLOSED), **full}, "unknown", "no sentence that says that none is open")
    # right: the ledger is clean and the audit's own list is answered to its end. It is said whose audit that is
    a = want("a finished audit of the project's own", {**clean, **full}, "yes", "The project’s own audit", "No finding is open", "No audit report by somebody outside")
    must({x["file"] for x in a["lines"]} >= {"audit/FINDINGS.md", ".forkproof/SWEEP.md"}, "a finished audit does not name the files it rests on")
    want("a finished audit whose list an older version wrote into audit/", {**clean, "audit/SWEEP.md": sweep()}, "yes", "The project’s own audit")
    # dangerous: the ledger says the same, and half of the list has no answer, or there is no list
    want("a clean ledger with half of the list empty", {**clean, ".forkproof/SWEEP.md": sweep(0.5)}, "partly", "is not finished", "no answer yet")
    want("a clean ledger and no list", clean, "partly", "is not finished")
    # right: a report that names this repository. Dangerous: another repository, another owner, a draft, a firm nobody knows, a firm's questions
    want("a report about this code", {**clean, **report()}, "yes", FIRM, "is not finished")
    want("a report about another repository", {**clean, **report("https://github.com/other/thing")}, "partly", "about other repositories")
    want("a report about a repository of the same name under another owner", {**clean, **report("https://github.com/other/jar")}, "partly", "nothing in it that can be read here says that the code of this repository was read")
    want("a draft", {**clean, **report(words="DRAFT\nSecurity Review of the Jar contracts")}, "partly", "(a draft)")
    want("a report by a word that is no known firm", {**clean, f"audits/{day}-larkspur-reviews.pdf": paper("https://github.com/o/jar")}, "partly", "no firm Forkproof knows")
    want("a firm's questions", {**clean, ".forkproof/firms/one.md": f"# {FIRM}\n\nThis is not an audit by {FIRM}.\n"}, "partly", "No audit report by somebody outside", without=(FIRM,))
    # an open finding, whatever else is true
    for severity, answer in (("High", "no"), ("Critical", "no"), ("Medium", "partly"), ("Low", "partly")):
        a = want(f"an open finding of severity {severity}", {**ledger(OPEN + entry("F-3. A holder loses a coin", severity) + CLOSED), **full, **report()}, answer, "F-3", "A holder loses a coin")
        must(a["fixed"], "a written answer could raise the audit although a finding is open")
    a = want("a row of the list that says that a finding is open", {**ledger(OPEN + NONE + CLOSED + "| F-4 | FIXED | A coin is counted once. |\n"), ".forkproof/SWEEP.md": sweep(finding="F-4")}, "partly", "OPEN FINDING", ".forkproof/SWEEP.md")
    must(a["fixed"], "a written answer could raise the audit although a row says that a finding is open")
    # a finding that was accepted is in the code still: named always, and a grave one never gives a yes
    for severity, answer in (("Critical", "partly"), ("High", "partly"), ("Low", "yes"), ("", "partly"), ("To be decided", "partly")):
        for where, more in {"under Open": ledger(OPEN + entry("F-5. The owner can stop it", severity, "ACCEPTED") + CLOSED), "under Closed": ledger(OPEN + NONE + CLOSED + f"| F-5 | ACCEPTED{' (' + severity.lower() + ')' if severity else ''} | The owner can stop it. |\n")}.items():
            a = want(f"a finding of severity `{severity}` that was accepted, {where}", {**more, **full, **report()}, answer, "F-5", "The owner can stop it", "accepted")
            must(bool(a["fixed"]) == (answer != "yes"), f"a written answer could raise the audit although a finding of severity `{severity}` was accepted, {where}")
    want("a finding that was fixed", {**ledger(OPEN + NONE + CLOSED + "| F-6 | FIXED | A coin is counted once. |\n"), **full}, "yes", without=("F-6",))
    # an entry nobody can read is said, not passed over
    a = want("an entry under Open with no id", {**ledger(OPEN + "### The rounding of a claim\n\nIt pays one unit too much.\n\n" + CLOSED), **full}, "unknown", "The rounding of a claim", "without an id")
    must(a["fixed"], "a written answer could raise the audit although an entry of the ledger cannot be read")

    # the code that changed after a report was written: the folder's own git history says it
    if shutil.which("git"):
        project = made({**clean})
        run = lambda *a: subprocess.run(["git", "-C", project.root, "-c", "user.name=t", "-c", "user.email=t@t.invalid", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *a], capture_output=True, text=True).stdout.strip()
        run("init", "-q")
        run("remote", "add", "origin", "https://github.com/o/jar.git")
        run("add", "src")
        run("commit", "-qm", "one")
        path = os.path.join(project.root, "audits", f"{day}-jar-{FIRM.lower()}.pdf")
        os.makedirs(os.path.dirname(path))
        with open(path, "wb") as fh:
            fh.write(paper(f"https://github.com/o/jar/tree/{run('rev-parse', 'HEAD')}"))
        a = of(project)[0]
        must(a["answer"] == "yes" and "no source file changed since that commit" in a["text"], f"a report about the code as it stands: {a['answer']} ({a['text']})")
        with open(os.path.join(project.root, "src", "Jar.sol"), "a", encoding="utf-8") as fh:
            fh.write("contract Later {}\n")
        a = of(project)[0]
        must(a["answer"] == "partly" and "1 source file is not as it was at that commit" in a["text"], f"a report about code that changed since: {a['answer']} ({a['text']})")


# A key's fee is in an amount people take out: whether it can make `take` refuse is for a reader to say. `GATE` stands in the way in.
TILL = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;
interface ICoin { function transfer(address, uint256) external returns (bool); function transferFrom(address, address, uint256) external returns (bool); }
contract Till {
    ICoin public immutable coin;
    address public boss = msg.sender;
    uint256 public fee;
    bool public shut;
    mapping(address => uint256) public held;
    constructor(ICoin c) { coin = c; }
    function hand(address to) external { require(msg.sender == boss); boss = to; }
    function set(uint256 f, bool s) external { require(msg.sender == boss); require(f <= 500); fee = f; shut = s; }
    function put(uint256 a) external { _open(); coin.transferFrom(msg.sender, address(this), a); held[msg.sender] += a; }
    function take(uint256 a) external { _pay(msg.sender, a); }
    function takeTo(address to, uint256 a) external { _pay(to, a); }
    function putFor(address who, uint256 a) external { _open(); coin.transferFrom(msg.sender, address(this), a); held[who] += a; }
    function _open() internal view { GATE }
    function _pay(address to, uint256 a) internal { held[msg.sender] -= a; uint256 out = a - a * fee / 10_000; require(out > 0); coin.transfer(to, out); }
}
"""


def _stops(made, must):
    """Whether something can be stopped, where the scan did not follow a line to its end: a reader answers it, with the lines, and no
    answer makes a stop go away that the scan did follow."""
    said = lambda answer, *lines: {"answer": answer, "why": "The code was read, and it holds this.", "by": "an AI", "lines": list(lines)}
    for gate, cases in (("", (("yes", ["src/Till.sol:14"], True, "yes", ""), ("yes", [], False, "unknown", "which lines"), ("partly", [], True, "partly", ""), ("no", [], True, "no", ""))),
                        ("require(!shut);", (("yes", ["src/Till.sol:14"], False, "unknown", "a key can stop `Till.put`"), ("partly", ["src/Till.sol:14"], True, "partly", "")))):
        project = made({}, {"src/Till.sol": TILL.replace("GATE", gate)})
        index = indexer.build(project)
        out = serve.build_all(project, index)
        os.makedirs(os.path.join(project.root, ".forkproof"), exist_ok=True)
        for answer, lines, taken, reads, words in cases:
            with open(os.path.join(project.root, ".forkproof", "dependencies.json"), "w", encoding="utf-8") as fh:
                json.dump({"crops": {"C-STOP": said(answer, *lines)}}, fh)
            got = crops.run(index, project, out["depend"], out["checks"], out["docs"], out["roadmap"], out["auditors"])
            q = next(q for p in got["properties"] for q in p["questions"] if q["id"] == "C-STOP")
            if answer == "yes" and lines:
                # the calls one line stops are named together, and what stops them is said once
                text = q.get("scanText") or q["text"]
                must(text.count("not followed to the end") == 1 and "`Till.take` and `Till.takeTo` wait for `fee`" in text and "can make them refuse" in text,
                     f"the calls that wait for one value at one line are not said once: {text}")
                must(not gate or "`Till.put` and `Till.putFor` refuse on `shut`" in text, f"the calls one line stops are not said once: {text}")
            must((q.get("scan") or q["answer"], bool(q.get("said")), q["answer"]) == ("unknown", taken, reads) and words in (q.get("other") or {}).get("why", "") and not got["refused"],
                 f"a written `{answer}` about a stop{' beside one that was followed' if gate else ''} reads `{q['answer']}`, taken: {bool(q.get('said'))} ({(q.get('other') or {}).get('why')}, {got['refused']})")


def _written(made, must):
    """What an answer written in `.forkproof/` may change: never what the code shows."""
    why = "The code was read, and it holds this."
    project = made({}, {"src/Cup.sol": CUP})
    index = indexer.build(project)
    out = serve.build_all(project, index)
    if not out.get("ok"):
        must(False, "the fixture of the written answers does not compile: " + str(out.get("errors", [])[:2]))
        return
    line = lambda text: next(n for n, x in enumerate(CUP.split("\n"), 1) if text in x)
    file = os.path.join(project.root, ".forkproof", "dependencies.json")
    os.makedirs(os.path.dirname(file), exist_ok=True)

    def with_(**told):
        """Every question, with these answers written in the project's file."""
        with open(file, "w", encoding="utf-8") as fh:
            json.dump({"crops": told}, fh)
        got = crops.run(index, project, out["depend"], out["checks"], out["docs"], out["roadmap"], out["auditors"])
        return {q["id"]: q for p in got["properties"] for q in p["questions"]}, got

    def stands(what, key, value, taken, answer, *words):
        q, got = with_(**{key: value})
        q = q.get(key) or {}
        said = json.dumps(q.get("other") or {}, ensure_ascii=False) + json.dumps(got["refused"], ensure_ascii=False)
        must((bool(q.get("said")), bool(q.get("other")), q.get("answer")) == (taken, not taken, answer) and all(w in said for w in words), f"{what}: `{key}` reads `{q.get('answer')}`, taken: {bool(q.get('said'))} ({said})")
        return q

    plain = with_()[0]
    must([plain[k]["answer"] for k in ("S-OUTSIDE", "C-UPGRADE", "P-HIDE", "S-AUDIT")] == ["partly", "yes", "no", "unknown"], f"the fixture of the written answers reads otherwise than it must: {[plain[k]['answer'] for k in ('S-OUTSIDE', 'C-UPGRADE', 'P-HIDE', 'S-AUDIT')]}")
    yes, at = {"answer": "yes", "why": why, "by": "an AI"}, f"src/Cup.sol:{line('latestRoundData();')}"
    # above a "partly": with lines that are in the project, and not without them
    q = stands("a better answer with the lines that were read", "S-OUTSIDE", dict(yes, lines=[at, {"file": "src/Cup.sol", "line": line("require(price"), "says": "a price of zero is refused"}]), True, "yes")
    must((q.get("scan"), q.get("from"), [x["line"] for x in q.get("lines", [])], bool(q.get("scanText"))) == ("partly", "ai", [line("latestRoundData();"), line("require(price")], True) and "latestRoundData" in q["lines"][0]["text"]
         and q["lines"][1]["says"] == "a price of zero is refused", "a written answer that counts does not show what the scan read, who wrote it, and its lines")
    stands("a better answer with no line", "S-OUTSIDE", yes, False, "partly", "does not say which lines")
    for what, wrong in {"a line past the end of the file": "src/Cup.sol:9000", "an empty line": f"src/Cup.sol:{line('contract Cup') - 1}", "a file that is not there": "src/Saucer.sol:3", "a file outside the project": "../jar/../../x.sol:1",
                        "a file with no line": "src/Cup.sol", "a line zero": {"file": "src/Cup.sol", "line": 0}, "a line that is no number": {"file": "src/Cup.sol", "line": "twelve"}}.items():
        stands(f"a better answer that names {what}", "S-OUTSIDE", dict(yes, lines=[at, wrong]), False, "partly", "not in the project")
    with open(os.path.join(project.root, ".env"), "w", encoding="utf-8") as fh:
        fh.write(f"TOKEN={KEY}\n")
    must(KEY not in json.dumps(stands("a better answer that names a file with a secret", "S-OUTSIDE", dict(yes, lines=[at, ".env:1"]), False, "partly", "not in the project")), "a line of a file that holds a secret is shown")
    # lower than the scan, the same, and where the scan decided nothing
    stands("a lower answer", "S-OUTSIDE", dict(yes, answer="no"), True, "no")
    stands("a lower answer than a yes", "C-UPGRADE", dict(yes, answer="partly"), True, "partly")
    stands("an answer where the scan decided nothing", "S-AUDIT", {"answer": "partly", "why": why}, True, "partly")
    # an audit nobody can look at is none: a yes names the report, by its file or its address, and never a document of the project itself
    stands("an audit with no report to look at", "S-AUDIT", yes, False, "unknown", "names no report")
    stands("an audit that rests on the code itself", "S-AUDIT", dict(yes, lines=[at]), False, "unknown", "names no report")
    stands("an audit whose report is not there", "S-AUDIT", dict(yes, lines=["audits/one.pdf:1"]), False, "unknown", "not in the project")
    with open(os.path.join(project.root, "seen-by-a-firm.pdf"), "wb") as fh:
        fh.write(paper(words="A reading"))
    stands("an audit with the file of its report", "S-AUDIT", dict(yes, lines=["seen-by-a-firm.pdf:1"]), True, "yes")
    stands("an audit with the address of its report", "S-AUDIT", dict(yes, why="A firm read this code and left nothing open: https://firm.invalid/reports/cup.pdf"), True, "yes")
    # above a "no" of the code: never, except where the "no" says only that nothing was found, and then with its lines
    q = with_(**{"C-UPGRADE": dict(yes, answer="no")})[0]["C-UPGRADE"]
    must(q["said"] and q["scan"] == "yes", "a lower answer is not kept beside the scan's")
    stands("a feature the scan did not find, with no line", "S-LOSS", yes, False, "no", "does not say which lines")
    stands("a feature the scan did not find, with its line", "S-LOSS", dict(yes, lines=at), True, "yes")
    _, got = with_(**{"O-BUILD": yes, "O-NOTHING": yes, "C-OUT": {"answer": "yes", "why": "fine"}, "S-AGE": {"since": "2024-03-01", "why": why}, "O-PUBLIC": yes, "C-SITE": yes})
    must(len(got["refused"]) == 3 and not [x for x in got["refused"] if "S-AGE" in x or "O-PUBLIC" in x or "C-SITE" in x], f"what an answer cannot be about, or a question that is gone: {got['refused']}")
    with_()

    # ── a place that breaks a rule, with a written reason: it stays a broken rule ──
    h = next((x for x in out["checks"]["hits"] if x["rule"] == "ID-1"), None)
    if h is None or h["sev"] != "fail":
        must(False, "the fixture of the written answers breaks no rule")
        return
    others = [x for x in out["checks"]["hits"] if x["sev"] == "fail" and x["key"] != h["key"]]
    must(not others, f"the fixture of the written answers breaks more than one rule: {[x['rule'] for x in others]}")

    def gate(state, note):
        serve.write_answer(project, {"key": h["key"], "state": state, "note": note, "hash": h["hash"], "by": "an AI"})
        now = serve.build_all(project)
        say = io.StringIO()
        with contextlib.redirect_stdout(say):
            code = review.check(now)
        one = next(x for x in now["checks"]["hits"] if x["key"] == h["key"])
        return code, say.getvalue(), one, {q["id"]: q for p in now["crops"]["properties"] for q in p["questions"]}["S-CHECKS"], now["checks"]["summary"]

    code, words, one, q, s = gate("", "")
    must(code == 1 and "ID-1" in words and not one.get("excused") and q["answer"] == "no", "a broken rule with no answer does not stop the gate")
    code, words, one, q, s = gate("ok", "Only the maker is refused here, and nobody is let in by it.")
    must(code == 0 and one["sev"] == "fail" and one.get("excused") and s["fail"] == 1 and s["excused"] == 1, "a broken rule with a written reason is no longer counted as a broken rule")
    must([x for x in words.split("\n") if x.startswith("KEPT") and "ID-1" in x and "Only the maker" in x], "the gate does not name a broken rule with a written reason on a line of its own")
    must(q["answer"] == "partly" and "ID-1 Cup.look" in q["text"] and "have a written reason" in q["text"].replace("has a", "have a"), f"a broken rule with a written reason: Audit checks reads `{q['answer']}` ({q['text']})")
    code, words, one, q, s = gate("issue", "It is a bug, and it is F-1.")
    must(code == 1 and q["answer"] == "no" and not one.get("excused"), "a broken rule recorded as an issue lets the gate pass")
    for note, whole in {"fine": False, "it is right here": False, "false positive": False, "The caller is read here only to refuse the maker.": True, "この行は作成者だけを拒否する。": True}.items():
        must(answered.sentence(note) == whole, f"the reason `{note}` is {'refused' if whole else 'taken'}")
        must(bool(review.short_of("ok", note)) != whole, f"`review.py --answer --ok` {'refuses' if whole else 'takes'} the reason `{note}`")
