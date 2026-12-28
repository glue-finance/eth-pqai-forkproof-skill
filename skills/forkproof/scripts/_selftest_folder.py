"""The part of `selftest.py` that tries the reader of the project's folder: the parts outside the contracts, the deploy
records, the audit reports and the address of the source.

Each rule has two small folders, made here with invented names: one where the answer is right, and one that looks the same
and is not. A part that is there and is not named, a rehearsal taken for a live contract, a list of questions taken for an
audit, a token that comes out with an address: each of these is a wrong "fine", and stops the self-test. No forge and no
internet are needed.
"""
import contextlib
import datetime
import http.server
import io
import json
import os
import shutil
import tempfile
import threading
import zlib

import check_deployed
import compiler
import crops
import files
import folder
import reports

SOL = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.24;\n"
SRC = {"src/Jar.sol": SOL + "contract Jar { uint256 public sum; }\n", "src/Lid.sol": SOL + "/* contract Ghost {} */\ncontract Lid { uint256 public held; }\n"}
A, B, C = "0x" + "a1" * 20, "0x" + "b2" * 20, "0x" + "c3" * 20
SENDER, PUBLIC = "0x" + "5e" * 20, "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"     # somebody's account, and the first one of every local node
HASH = "4f" * 20
KEY = "ghp_" + "Ab3dE5gH7jK9mN1pQ3sT5vX7zA9cE1gH3jK5"                         # the shape of a token; it opens nothing
FIRM = reports.FIRMS[0][0]                                          # one of the firms the reader knows


def _ago(days):
    return datetime.date.today() - datetime.timedelta(days=days)


def record(chain, days, *made, sender=SENDER, block=19_000_000, status="0x1", receipts=True, commit=None):
    """A Foundry run of `days` ago: `made` is [(contract, address)]. Its time is in milliseconds, as forge writes it."""
    noon = datetime.datetime.combine(_ago(days), datetime.time(12), datetime.timezone.utc).timestamp()
    txs = [{"hash": "0x" + f"{i + 1:064x}", "transactionType": "CREATE", "contractName": n, "contractAddress": a, "transaction": {"from": sender, "chainId": hex(chain)}, "additionalContracts": []} for i, (n, a) in enumerate(made)]
    return json.dumps({"transactions": txs, "receipts": [{"status": status, "transactionHash": t["hash"], "blockNumber": hex(block)} for t in txs] if receipts else [],
                       "timestamp": int(noon * 1000), "chain": chain, "commit": commit}, indent=1)


def paper(*links, words="", locked=False):
    """A PDF with these links and these words, the words in a packed stream as most tools write them."""
    said = b"BT " + b" ".join(b"(" + w.encode() + b") Tj" for w in words.split("\n")) + b" ET"
    return (b"%PDF-1.5\n1 0 obj\n<< " + b" ".join(b"/A << /S /URI /URI (" + x.encode() + b") >>" for x in links) + b" >>\nendobj\n2 0 obj\n<< /Filter /FlateDecode >>\nstream\n"
            + zlib.compress(said) + b"\nendstream\nendobj\ntrailer\n<< " + (b"/Encrypt 9 0 R " if locked else b"") + b">>\n%%EOF\n")


def remote(url):
    return f'[core]\n\tbare = false\n[remote "origin"]\n\turl = {url}\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n'


def run(bad):
    before = len(bad)

    def must(true, words):
        if not true:
            bad.append("the folder: " + words)

    with tempfile.TemporaryDirectory(prefix="fp-selftest-") as tmp:
        count = [0]

        def made(more, inside=""):
            """A small project with these files beside its two contracts; `inside`: the folder of the repository it sits in."""
            count[0] += 1
            top = os.path.join(os.path.realpath(tmp), str(count[0]), "jar")
            for rel, text in list((os.path.join(inside, k), v) for k, v in SRC.items()) + list(more.items()):
                path = os.path.join(top, rel)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "wb") as fh:
                    fh.write(text if isinstance(text, bytes) else text.encode())
            return compiler.Project(os.path.join(top, inside) if inside else top)

        def read(more, inside=""):
            got = folder.run(made(more, inside))
            whole = json.dumps(got, ensure_ascii=False)
            for key, a in got["answers"].items():
                must(a["answer"] != "yes", f"{key} says yes by itself: a file cannot show that")
                must(a["from"] == "folder" and a["text"].strip() and (a["lines"] or not a["decided"]), f"{key} is an answer without what it rests on")
                must(a["confirm"] or not a["ask"], f"{key} asks a person and gives no line to confirm")
            must(os.path.realpath(tmp) not in whole and KEY not in whole, "an answer carries a folder of this computer, or a token")
            return got["answers"], got["facts"]

        # ── the parts outside the contracts ──
        a, f = read({})
        must(not f["parts"] and "None in this folder" in a["O-PARTS"]["text"] and "another repository" in a["O-PARTS"]["text"] and a["C-SITE"]["confirm"]["key"] == "complete",
             "a folder with no outside part is not said to have none in this folder, or this is taken for the app having none")
        hidden = {
            "a website told by one dependency": ({"package.json": '{"name": "jar",\n "devDependencies": {"prettier": "3"},\n "dependencies": {"next": "15"}}'}, "frontend", "package.json", 3),
            "an indexer two folders down": ({"tools/graph/subgraph.yaml": "specVersion: 1.0.0\n"}, "indexer", "tools/graph/subgraph.yaml", 1),
            "a script that runs on a schedule": ({".github/workflows/nightly.yml": "on:\n  schedule:\n    - cron: '0 3 * * *'\njobs:\n  go:\n    steps:\n      - uses: actions/checkout@v4\n      - run: node scripts/push-price.js\n"},
                                                 "server", ".github/workflows/nightly.yml", 8),
            "a server in Python": ({"api/requirements.txt": "# flask\nfastapi==0.1\n"}, "server", "api/requirements.txt", 2),
            "a page beside the documentation tool": ({"docs/package.json": '{"dependencies": {"vitepress": "1", "wagmi": "2"}}'}, "frontend", "docs/package.json", 1),
            "an app in one page of another name": ({"tools/mint.html": "<button>go</button>\n<script>window.ethereum.request({method: 'eth_requestAccounts'})</script>\n"}, "frontend", "tools/mint.html", 1),
            "a schedule that calls an address": ({".github/workflows/ping.yml": "on:\n  schedule:\n    - cron: '*/5 * * * *'\njobs:\n  go:\n    steps:\n      - run: |\n          forge build\n          curl -X POST https://jar.invalid/poke?key=" + KEY + "\n"},
                                                 "server", ".github/workflows/ping.yml", 9)}
        for what, (more, kind, file, line) in hidden.items():
            a, f = read(more)
            signs = [(p["kind"], s["file"], s["line"]) for p in f["parts"] for s in p["signs"]]
            must((kind, file, line) in signs and file in a["O-PARTS"]["text"] and file in a["C-SITE"]["text"], f"{what} is not named, or not with its file and line: {signs}")
            must("None in this folder" not in a["O-PARTS"]["text"] and a["C-SITE"]["confirm"]["key"] == "", f"{what} is found, and the page still says none")
        tame = {"a nightly run of the tests": {".github/workflows/nightly.yml": "on:\n  schedule:\n    - cron: '0 3 * * *'\njobs:\n  go:\n    steps:\n      - uses: actions/checkout@v4\n      - run: forge test -vvv\n"},
                "a documentation site": {"docs/package.json": '{"dependencies": {"vitepress": "1", "vue": "3"}}'},
                "a workflow whose schedule is a comment": {".github/workflows/t.yml": "on: push\n# schedule:\n#   - cron: '0 3 * * *'\njobs:\n  go:\n    steps:\n      - run: node scripts/push-price.js\n"},
                "a page that only shows figures": {"docs/figures.html": "<table><tr><td>1</td></tr></table>\n"},
                "the review Forkproof wrote as a website": {"site/site.json": '{"by": "website.py"}', "site/index.html": "<p>review</p>"},
                "a website inside a library": {"lib/dep/package.json": '{"dependencies": {"next": "15"}}', "node_modules/x/package.json": '{"dependencies": {"next": "15"}}'}}
        for what, more in tame.items():
            f = read(more)[1]
            must(not f["parts"] and bool(f["aside"]) == what.startswith(("a nightly", "a documentation", "the review")), f"{what} is taken for a part of the app, or is not named apart")
        for what, more in {"a package.json with a mistake in it": {"web/package.json": '{"dependencies": {"next": "15",}}'}, "a submodule whose files are not here": {".gitmodules": '[submodule "web"]\n\tpath = web\n\turl = ../web\n'}}.items():
            a, _ = read(more)
            must(not a["O-PARTS"]["decided"] and a["O-PARTS"]["stuck"]["file"].startswith("web") and "None in this folder" not in a["O-PARTS"]["text"], f"{what} is passed over, and none is said to be there")
        a, f = read({".git/config": remote("https://git.invalid/o/jar"), "web/package.json": '{"dependencies": {"vue": "3"}}'}, "contracts")
        must([p["outside"] for p in f["parts"]] == [True] and "Outside this folder" in a["C-SITE"]["text"], "a website beside the project, in the same repository, is not named")
        a, f = read({"README.md": "# Jar\n\nUse it at the [web app](https://jar.invalid/app?ref=1).\n\n## Links\n\n[docs](https://other.invalid)\n", "web/index.html": "<p>hello</p>"})
        must([h["url"] for h in f["home"]] == ["https://jar.invalid/app"] and "jar.invalid" in a["O-PARTS"]["confirm"]["says"] and a["O-PARTS"]["confirm"]["value"]["answer"] == "partly",
             "the website a README names is forgotten when another page is in the folder: its source is then said to be here")

        # ── the deploy records ──
        run_ = lambda chain, days, *m, **k: {f"broadcast/Go.s.sol/{chain}/run-latest.json": record(chain, days, *m, **k)}
        a, f = read(run_(1, 100, ("Jar", A), ("Ghost", C), commit="abcdef1"))
        must([(r["contract"], r["day"], r["live"]) for r in f["deploys"] if r["mine"]] == [("Jar", _ago(100).isoformat(), True)] and a["S-AGE"]["answer"] == "partly" and _ago(100).isoformat() in a["S-AGE"]["text"]
             and "100 days" in a["S-AGE"]["text"], "a record of a main network is not read as deployed on its day")
        must("Ghost" not in a["S-AGE"]["text"] and A in a["O-PUBLIC"]["confirm"]["says"] and "abcdef1" in json.dumps(a["S-AGE"]["lines"]), "a contract that is not of the source is counted, or the address and the commit are left out")
        must(read(run_(1, 10, ("Jar", A)))[0]["S-AGE"]["answer"] == "no", "code of ten days is not said to be too young")
        a, _ = read(run_(1, 500, ("Jar", A)))
        must(a["S-AGE"]["answer"] == "unknown" and a["S-AGE"]["ask"] and a["S-AGE"]["confirm"]["value"]["since"] == _ago(500).isoformat(), "500 days are taken for 500 days without a change, or the day is not filled in")
        a, f = read({**run_(1, 400, ("Jar", A)), "broadcast/Go.s.sol/1/run-1700000000000.json": record(1, 700, ("Jar", B)), "broadcast/Go.s.sol/8453/run-latest.json": record(8453, 60, ("Jar", A), ("Lid", B)),
                     "broadcast/Go.s.sol/11155111/run-latest.json": record(11155111, 5, ("Jar", A))})
        must(f"first {_ago(700).isoformat()} and last {_ago(400).isoformat()}" in a["S-AGE"]["text"] and "Base" in a["S-AGE"]["text"] and "60 days, counted from the newest" in a["S-AGE"]["text"] and "Sepolia" not in a["S-AGE"]["text"],
             "several chains and runs: the first and the last day of a contract are wrong, or a test network counts")
        dead = {"a local node": run_(31337, 100, ("Jar", A)), "another local node": run_(1337, 100, ("Jar", A)), "a test network": run_(84532, 100, ("Jar", A)), "a chain nobody named": run_(99999123, 100, ("Jar", A)),
                "a local copy of a main network, by its sender": run_(1, 100, ("Jar", A), sender=PUBLIC), "a local copy, by its block": run_(1, 100, ("Jar", A), block=7), "a transaction that reverted": run_(1, 100, ("Jar", A), status="0x0"),
                "a transaction with no receipt": run_(1, 100, ("Jar", A), receipts=False), "a rehearsal": {"broadcast/Go.s.sol/1/dry-run/run-latest.json": record(1, 100, ("Jar", A), receipts=False)}}
        for what, more in dead.items():
            a, f = read(more)
            must(not any(r["live"] for r in f["deploys"]) and a["S-AGE"]["answer"] == "unknown" and "By its deploy records" not in a["S-AGE"]["text"], f"{what} is taken for a live contract")
        must("rehearsed" in a["S-AGE"]["text"], "a rehearsal is not named")
        for what, text in {"a record cut in half": record(1, 100, ("Jar", A))[:200], "a record of another shape": '{"transactions": 7}', "a record that is a list": "[]"}.items():
            a, f = read({"broadcast/Go.s.sol/1/run-latest.json": text})
            must(f["broken"] and "could not be read" in a["S-AGE"]["text"] and "not deployed" not in a["S-AGE"]["text"] and not a["S-AGE"]["decided"] and a["S-AGE"]["ask"], f"{what} is not said to be unreadable")
        a, f = read({"deployments/mainnet/Jar.json": json.dumps({"address": A, "abi": [], "receipt": {"from": SENDER, "blockNumber": 19000000, "status": 1}}), "deployments/mainnet/.chainId": "1"})
        must([(r["contract"], r["network"], r["live"], r["day"]) for r in f["deploys"]] == [("Jar", "Ethereum", True, "")] and a["S-AGE"]["answer"] == "unknown" and a["S-AGE"]["confirm"]["blank"] == ["YYYY-MM-DD"] and "19,000,000" in a["S-AGE"]["text"],
             "a record of hardhat-deploy, which holds a block and no day, is read wrongly")
        _, f = read({"ignition/deployments/chain-8453/deployed_addresses.json": json.dumps({"JarModule#Jar": A}), "ignition/deployments/chain-31337/deployed_addresses.json": json.dumps({"JarModule#Jar": B}),
                     "ignition/deployments/chain-1/deployed_addresses.json": json.dumps({"JarModule#Jar": C}), "ignition/deployments/chain-1/journal.jsonl": json.dumps({"from": PUBLIC}) + "\n"})
        must({(r["network"], r["live"]) for r in f["deploys"]} == {("Base", True), ("a local node", False), ("Ethereum", False)}, f"Hardhat Ignition is read wrongly: {[(r['network'], r['live']) for r in f['deploys']]}")
        _, f = read({"deployments/base.json": json.dumps({"jar": A, "owner": C})})
        must([(r["contract"], r["live"], r["mine"]) for r in f["deploys"]][:1] == [("Jar", True, True)] and not f["deploys"][1]["mine"], "a plain list of addresses is read wrongly")
        a, f = read({"README.md": "# Jar\n\nOnce the Jar is deployed on Ethereum, it opens.\n\nThe Jar is deployed on Base since spring.\n"})
        must([x["line"] for x in f["said"]] == [5] and a["S-AGE"]["ask"] and "is deployed on Base" in a["S-AGE"]["text"] and "Forkproof counts" not in a["S-AGE"]["text"], "a README that says the app is deployed is passed over, or a plan is taken for it")
        a, _ = read({"README.md": "# Jar\n\nThe contracts are not deployed yet.\n"})
        must("The contracts are not deployed yet" in a["S-AGE"]["text"] and not a["S-AGE"]["ask"], "a README that says the app is not deployed is not quoted")

        # ── the address of the source ──
        for url, shown in {f"https://builder:{KEY}@git.invalid/o/jar.git": "https://git.invalid/o/jar", f"https://{KEY}@git.invalid/o/jar": "https://git.invalid/o/jar", "git@git.invalid:o/jar.git": "https://git.invalid/o/jar",
                           "ssh://git@git.invalid:2222/o/jar.git": "https://git.invalid/o/jar", f"https://git.invalid/o/jar?token={KEY}": "https://git.invalid/o/jar", "/home/builder/jar": "", f"https://builder:{KEY}/x@git.invalid/o/jar": ""}.items():
            a, f = read({".git/config": remote(url)})
            must(f["source"] == shown and "builder" not in json.dumps(a), f"the remote {url.replace(KEY, 'TOKEN')} comes out as `{f['source'].replace(KEY, 'TOKEN')}`")
            must(bool(shown) == ("ADDRESS-OF-THE-REPOSITORY" not in a["O-PUBLIC"]["confirm"]["says"]) == ("Whether anybody can open" in a["O-PUBLIC"]["text"]) and a["O-PUBLIC"]["ask"], "a remote is taken for a public repository")
        tree = files.Tree(made({".env": KEY, "web/.env.local": KEY, "deployer.key": KEY, "keystore/one.json": "{}", "web/secrets.json": json.dumps({"a": KEY})}))
        must(all(tree.text(n) is None for n in (".env", "web/.env.local", "deployer.key", "web/secrets.json")), "a file that by its name holds a secret is opened")

        # ── the audit reports ──
        ours, theirs = f"https://git.invalid/o/jar/tree/{HASH}", f"https://github.com/other/thing/tree/{HASH}"
        ours = ours.replace("git.invalid", "github.com")
        git = {".git/config": remote("https://github.com/o/jar.git")}
        day = "2026-03-01"
        a, f = read({**git, f"audits/{day}-jar-{FIRM.lower()}.pdf": paper(ours, words="Security Review")})
        r = (f["reports"] or [{}])[0]
        must((r.get("who"), r.get("when"), r.get("here"), r.get("commit")) == ([FIRM], day, "links", HASH) and a["S-AUDIT"]["answer"] == "partly" and FIRM in a["S-AUDIT"]["text"] and day in a["S-AUDIT"]["text"],
             "a report named after a firm and a day is not found with who, when and at which commit")
        a, f = read({**git, f"audits/{day}-larkspur-reviews.pdf": paper(ours)})
        must([r["who"] for r in f["reports"]] == [["larkspur"]] and not f["reports"][0]["sure"] and a["S-AUDIT"]["answer"] == "unknown" and "no firm Forkproof knows" in json.dumps(a["S-AUDIT"]["lines"], ensure_ascii=False), "a firm this reader does not know is not found by its file name, or is said to be known")
        _, f = read({**git, "audits/jar.md": f"# Security review of Jar\n\nPrepared by: Larkspur Reviews\n\n1 March 2026, commit {HASH}\n"})
        must([(r["who"], r["when"], r["commit"]) for r in f["reports"]] == [(["Larkspur Reviews"], day, HASH)], "a report written as a text is not read")
        a, f = read({**git, f"audits/{day}-{FIRM.lower()}.pdf": paper(theirs)})
        must(f["reports"][0]["here"] == "elsewhere" and a["S-AUDIT"]["answer"] == "unknown" and "other repositories" in a["S-AUDIT"]["confirm"]["says"], "a report about another repository is taken for one about this one")
        a, f = read({**git, f"audits/{day}-jar-{FIRM.lower()}.pdf": paper(ours, locked=True)})
        must(f["reports"][0]["locked"] and not f["reports"][0]["commit"] and "encrypted" in json.dumps(a["S-AUDIT"]["lines"]), "a report that is encrypted is said to be read")
        none = {"the lists of firms' questions": {"audit/external/one.md": f"# {FIRM}\n\nThis is not an audit by {FIRM}.\n", "audit/external/README.md": "# Lists\n", "audit/SECURITY.md": "# Security\n", "audit/FINDINGS.md": f"# Findings\n\nAudit of 2026-03-01 by {FIRM}\n",
                                                  "audit/SWEEP.md": "# Sweep\n"},
                "a firm's questions in another folder": {f"audits/{FIRM.lower()}-{day}.md": f"# Security review checklist of {FIRM}\n\nThese are its public questions.\n"},
                "a review by the team": {f"audits/{day}-review.md": "# Security review of Jar\n\nReviewed by: the team\n"}, "a review by an AI": {f"audits/{day}-review.md": "# Security review of Jar\n\nReviewed by: an AI agent\n"},
                "an offer": {f"audits/{day}-{FIRM.lower()}-proposal.pdf": paper(ours)}, "the project's own paper": {"docs/jar-whitepaper.pdf": paper(words="Jar")}}
        for what, more in none.items():
            a, f = read({**git, **more})
            must(not f["reports"] and a["S-AUDIT"]["answer"] == "unknown" and a["S-AUDIT"]["text"].startswith("No audit report was found"), f"{what}: taken for an audit report")
            must(not folder.holds_reports(made({**git, **more})), f"{what}: holds_reports says that a report is there")
        must(folder.run(made({**git, **none["the lists of firms' questions"]}))["facts"]["lists"] == ["audit/external/one.md"], "the lists of firms' questions are not told from the other documents")

        # ── what a person confirms ──
        project = made(run_(1, 500, ("Jar", A)))
        a, told = folder.run(project)["answers"], {"kept": 1, "crops": {"C-OUT": {"answer": "yes"}}}
        blanks = [k for k, x in a.items() if x["confirm"]["blank"]]
        for k in a:
            try:
                told = folder.merge(told, a[k]["confirm"])
                must(k not in blanks, f"the line of {k} is kept with a blank in it")
            except ValueError:
                must(k in blanks, f"the line of {k} has no blank, and is refused")
        must(told["kept"] == 1 and told["crops"]["C-OUT"] == {"answer": "yes"} and told["complete"] is True and told["crops"]["S-AGE"]["since"] == _ago(500).isoformat(), "a confirmed line changes what was written before, or is not kept")
        must(crops._reason(told["crops"]["S-AGE"]) and crops._day(told["crops"]["S-AGE"]["since"]) and crops._reason(told["crops"]["S-AUDIT"]), "the CROPS page would refuse a line this reader filled in")
        project = made({"web/package.json": '{"dependencies": {"next": "15"}}'})
        got = folder.run(project)
        line = got["answers"]["C-SITE"]["confirm"]
        twice = folder.merge(folder.merge({}, line), line, other=True)
        must([(d["kind"], d["required"]) for d in twice["dependencies"]] == [("frontend", False)] and twice["complete"], "a part confirmed twice is kept twice, or the second answer does not count")
        must([p["where"] for p in folder.undeclared(got["facts"], [])] == ["web"] and not folder.undeclared(got["facts"], twice["dependencies"]), "a website the builder's list leaves out is not named")
        old = folder.stamp(project)
        path = os.path.join(project.root, "web", "package.json")
        os.utime(path, (old + 50, old + 50))
        must(old and folder.stamp(project) > old, "a changed file does not make the page read the folder again")
        shutil.rmtree(os.path.join(project.root, "web"))
        must(not folder.run(project)["facts"]["parts"], "a part that was removed is still named")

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
                for at in (A, B, C, SENDER):
                    say = io.StringIO()
                    with contextlib.redirect_stdout(say):
                        code = check_deployed.sourcify(1, at)
                    heard[at] = (code, say.getvalue())
            finally:
                check_deployed.SOURCIFY = kept
                server.shutdown()
                server.server_close()
            must(asked == [f"/contract/1/{x}" for x in (A, B, C, SENDER)] and all(x in heard[x][1].split("\n")[0] and "chain 1" in heard[x][1].split("\n")[0] for x in heard), "check_deployed.py --sourcify sends something else than it says first")
            must([heard[x][0] for x in (A, B, C, SENDER)] == [True, True, False, None], f"check_deployed.py --sourcify reads the answers wrongly: {[heard[x][0] for x in heard]}")
    if len(bad) == before:
        print("ok    the project's folder: a hidden website, indexer, server or scheduled job is named, and none is said of the folder alone; a rehearsal, a test network, a local copy and an unreadable record are never live; "
              "a list of a firm's questions is no audit; no token comes out")
