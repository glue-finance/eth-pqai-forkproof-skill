"""What the folder's deploy records say: which contract stands at which address, on which chain, since which day.

Read, and nothing else: Foundry's `broadcast/` (the last run and the dated ones), hardhat-deploy's
`deployments/<network>/`, Hardhat Ignition's `deployed_addresses.json`, and a plain list of addresses in `deployments/`.
A record is a file on somebody's computer. It is no proof of what the chain holds, so every sentence made from it says
"by its record", and four kinds of record are never taken for a live contract:

  a rehearsal              a `dry-run` folder: the script ran and sent nothing
  a transaction that did not land   its receipt says it reverted, or the record holds no receipt
  a test network or a local node    by the chain's number, and a number this list does not know is said as that
  a local copy of a chain  a local node can answer with a real chain's number. It is told by the sender, one of the
                           accounts every local node starts with and whose keys are public, or by a block among the first
                           thousands of a chain

A record that cannot be read is said as that, never as "not deployed".
"""
import datetime
import os
import re

import files

MAIN = {1: "Ethereum", 10: "OP Mainnet", 25: "Cronos", 30: "Rootstock", 40: "Telos", 50: "XDC", 56: "BNB Smart Chain", 88: "Viction", 100: "Gnosis", 122: "Fuse", 130: "Unichain", 137: "Polygon", 143: "Monad",
        146: "Sonic", 196: "X Layer", 204: "opBNB", 250: "Fantom", 252: "Fraxtal", 288: "Boba", 324: "ZKsync Era", 480: "World Chain", 999: "HyperEVM", 1088: "Metis", 1101: "Polygon zkEVM", 1135: "Lisk", 1284: "Moonbeam",
        1285: "Moonriver", 1329: "Sei", 1868: "Soneium", 2020: "Ronin", 2741: "Abstract", 4326: "MegaETH", 5000: "Mantle", 7000: "ZetaChain", 8217: "Kaia", 8453: "Base", 9745: "Plasma", 14: "Flare", 33139: "ApeChain", 34443: "Mode",
        42161: "Arbitrum One", 42170: "Arbitrum Nova", 42220: "Celo", 43114: "Avalanche", 48900: "Zircuit", 57073: "Ink", 59144: "Linea", 60808: "BOB", 80094: "Berachain", 81457: "Blast", 98866: "Plume", 167000: "Taiko",
        534352: "Scroll", 747474: "Katana", 7777777: "Zora", 1313161554: "Aurora"}
TEST = {3: "Ropsten", 4: "Rinkeby", 5: "Goerli", 42: "Kovan", 97: "BNB Smart Chain testnet", 300: "ZKsync Sepolia", 1301: "Unichain Sepolia", 1946: "Soneium Minato", 2522: "Fraxtal testnet", 4002: "Fantom testnet",
        4801: "World Chain Sepolia", 5003: "Mantle Sepolia", 10143: "Monad testnet", 10200: "Gnosis Chiado", 11124: "Abstract testnet", 17000: "Holesky", 43113: "Avalanche Fuji", 44787: "Celo Alfajores", 59141: "Linea Sepolia",
        80001: "Polygon Mumbai", 80002: "Polygon Amoy", 80069: "Berachain Bepolia", 84531: "Base Goerli", 84532: "Base Sepolia", 167009: "Taiko Hekla", 168587773: "Blast Sepolia", 421613: "Arbitrum Goerli",
        421614: "Arbitrum Sepolia", 534351: "Scroll Sepolia", 560048: "Hoodi", 763373: "Ink Sepolia", 11142220: "Celo Sepolia", 11155111: "Sepolia", 11155420: "OP Sepolia", 999999999: "Zora Sepolia"}
LOCAL = {31337: "a local node", 1337: "a local node", 5777: "a local node", 31338: "a local node"}
NAMES = {"mainnet": 1, "ethereum": 1, "homestead": 1, "eth": 1, "optimism": 10, "op": 10, "bsc": 56, "bnb": 56, "gnosis": 100, "xdai": 100, "polygon": 137, "matic": 137, "base": 8453, "arbitrum": 42161, "arbitrumone": 42161,
         "avalanche": 43114, "linea": 59144, "scroll": 534352, "blast": 81457, "unichain": 130, "celo": 42220, "mantle": 5000, "sepolia": 11155111, "holesky": 17000, "hoodi": 560048, "goerli": 5, "basesepolia": 84532,
         "arbitrumsepolia": 421614, "optimismsepolia": 11155420, "opsepolia": 11155420, "polygonamoy": 80002, "amoy": 80002, "mumbai": 80001, "fuji": 43113, "bsctestnet": 97, "chiado": 10200, "localhost": 31337, "hardhat": 31337,
         "anvil": 31337, "local": 31337}
# the accounts a local node starts with (the words `test … junk`), and the sender a forge script has by default: their keys are public
PUBLIC_KEYS = {x.lower() for x in (
    "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266", "0x70997970C51812dc3A010C7d01b50e0d17dc79C8", "0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC", "0x90F79bf6EB2c4f870365E785982E1f101E93b906",
    "0x15d34AAf54267DB7D7c367839AAf71A00a2C6A65", "0x9965507D1a55bcC2695C58ba16FB37d819B0A4dc", "0x976EA74026E726554dB657fA54763abd0C3a0aa9", "0x14dC79964da2C08b23698B3D3cc7Ca32193d9955",
    "0x23618e81E3f5cdF7f54C3d65f7FBc0aBf5B21E8f", "0xa0Ee7A142d267C1f36714E4a8F75612F20a79720", "0x1804c8AB1F12E6bbf3894d4083f33e07309d1f38")}
FIRST_BLOCKS = 10_000                                               # a contract in one of these stands on a chain that had just begun
ADDRESS = re.compile(r"^0x[0-9a-fA-F]{40}$")
NAME = re.compile(r"^[A-Za-z_$][\w$]{0,99}$")
RUNS, RECORD = 200, 40_000_000                                      # runs read of `broadcast/`, newest first; bytes read of one
MENTION = re.compile(r"\b(?:is|are|was|were|been|now)\s+(?:also\s+|already\s+|now\s+)?(?:deployed|live)\s+(?:on|at|to)\b", re.I)
DENIED = re.compile(r"(?<![^\s*_>])(?:The|These|This|It|They|Our|No)\b[^.\n]{0,80}?\b(?:is|are|has been|have been)\s+(?:not|never)\s+(?:yet\s+)?(?:been\s+)?(?:deployed|live)\b(?:\s+(?:yet|anywhere|on any (?:chain|network)))?\.", re.I)
OPEN = re.compile(r"\b(once|when|if|until|unless|after|before|will|would|can|may|must|should|not|never|to be)\b", re.I)
EXPLORER = re.compile(r"https?://([\w.\-]*(?:scan\.(?:io|org|com|xyz|build|dev)|blockscout\.com|explorer[\w.\-]*))/(?:address|token|contract)/(0x[0-9a-fA-F]{40})", re.I)


def network(chain):
    """(what it is called, main | test | local | unknown)."""
    for table, kind in ((MAIN, "main"), (TEST, "test"), (LOCAL, "local")):
        if chain in table:
            return table[chain], kind
    return (f"chain {chain}" if chain else "a chain the record does not name"), "unknown"


def _int(x):
    try:
        return int(x, 0) if isinstance(x, str) else int(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None
    except (ValueError, OverflowError):
        return None


def _day(stamp):
    """The day of a time in seconds or in milliseconds, in UTC; "" when it is no time between 2015 and tomorrow."""
    n = _int(stamp) or 0
    n = n / 1000 if n > 10**11 else n
    if not 1_438_214_400 <= n <= datetime.datetime.now(datetime.timezone.utc).timestamp() + 86400:
        return ""
    return datetime.datetime.fromtimestamp(n, datetime.timezone.utc).date().isoformat()


def own_names(project):
    """The contracts and libraries the project's own source declares, by a look at the text."""
    out = set()
    for p in project.sources(project.src):
        text = project_text(project, p)
        text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
        out |= {m.group(1) for m in re.finditer(r"^\s*(?:abstract\s+)?(?:contract|library)\s+([\w$]+)", text, re.M)}
    return out


def project_text(project, path):
    try:
        with open(os.path.join(project.root, path), encoding="utf-8", errors="replace") as fh:
            return fh.read(1_000_000)
    except OSError:
        return ""


def _dict(x):
    return x if isinstance(x, dict) else {}


def _list(x):
    return [y for y in x if isinstance(y, dict)] if isinstance(x, list) else []


class Records:
    """Every deploy record of a project's folder."""

    def __init__(self, tree):
        self.tree, self.mine = tree, own_names(tree.project)
        self.all, self.read, self.broken, self.rehearsals = [], [], [], 0       # the deployments, the files read, [(file, why)], runs that sent nothing
        self.dirs = []
        self._foundry()
        self._hardhat()
        self._ignition()
        self._lists()
        self.said, self.denied = self._said()

    # ── what one record says ──
    def _add(self, contract, address, chain, file, line, how, day="", block=None, sender="", commit="", landed=True):
        if not isinstance(address, str) or not ADDRESS.match(address) or int(address, 16) == 0:
            return
        contract = contract if isinstance(contract, str) and NAME.match(contract) else ""
        title, kind = network(chain)
        why = ""
        if not landed:
            why = "the record holds no receipt that says the transaction landed"
        elif kind == "local":
            why = "it ran on a local node"
        elif kind == "test":
            why = "it is a test network"
        elif str(sender).lower() in PUBLIC_KEYS:
            why = "it was sent from an account whose key is public, one of those a local node starts with, so the record is taken for one of a local copy of that chain"
        elif block is not None and block < FIRST_BLOCKS:
            why = f"it stands in block {block:,} of its chain: a chain that had just begun, as a local node's does"
        elif kind == "unknown":
            why = "Forkproof does not know whether that chain is a main network or a test network"
        rec = {"contract": contract, "mine": contract in self.mine, "address": address, "chain": chain, "network": title, "net": kind, "day": day, "block": block, "commit": commit,
               "file": file, "line": line, "how": how, "live": not why, "why": why}
        old = next((r for r in self.all if r["address"].lower() == address.lower() and r["chain"] == chain), None)
        if old is None:
            self.all.append(rec)
        elif (rec["live"], bool(rec["day"])) > (old["live"], bool(old["day"])) or (rec["live"] == old["live"] and rec["day"] and rec["day"] < old["day"]):
            old.update({k: v for k, v in rec.items() if v or k not in ("contract", "commit", "mine")})      # one address, told by two runs: since the earlier day

    # ── Foundry ──
    def _foundry(self):
        named = str(self.tree.project.profile.get("broadcast") or "broadcast").strip("/")
        base = os.path.realpath(os.path.join(self.tree.root, named))
        if not base.startswith(self.tree.root + os.sep) or not os.path.isdir(base):
            return
        found = []
        for at, dirs, names in os.walk(base):
            dirs.sort()
            self.dirs.append(at)
            for n in names:
                if n.endswith(".json") and n.startswith("run"):
                    file = self.tree.name(os.path.join(at, n))
                    if "/dry-run/" in "/" + file:
                        self.rehearsals += 1
                    else:
                        found.append((_int((re.findall(r"\d+", n) or ["99999999999999"])[-1]), file))
        found.sort(key=lambda x: (-x[0], x[1]))
        for _, file in found[RUNS:]:
            self.broken.append((file, f"only the newest {RUNS} runs are read"))
        for _, file in found[:RUNS]:
            data, text = self._open(file)
            if data is None:
                continue
            runs = _list(data.get("deployments")) if isinstance(data.get("deployments"), list) else [data]        # `multi`: one entry for each chain
            if not any(isinstance(r.get("transactions"), list) for r in runs):
                self.broken.append((file, "it does not have the shape of a run"))
                continue
            self.read.append(file)
            for run in runs:
                self._run(run, file, text)

    def _run(self, run, file, text):
        landed = {str(r.get("transactionHash")).lower(): _int(r.get("status")) == 1 for r in _list(run.get("receipts"))}
        blocks = {str(r.get("transactionHash")).lower(): _int(r.get("blockNumber")) for r in _list(run.get("receipts"))}
        folder = _int(os.path.basename(os.path.dirname(file)))
        commit = run.get("commit") if isinstance(run.get("commit"), str) and re.match(r"^[0-9a-f]{7,40}$", run.get("commit")) else ""
        for tx in _list(run.get("transactions")):
            key, inner = str(tx.get("hash")).lower(), _dict(tx.get("transaction"))
            chain = _int(run.get("chain")) or _int(inner.get("chainId")) or folder
            made = [(tx.get("contractName"), tx.get("contractAddress"))] if str(tx.get("transactionType")).upper().startswith("CREATE") else []
            made += [(x.get("contractName"), x.get("address")) for x in _list(tx.get("additionalContracts"))]           # made by a contract the script called
            for contract, address in made:
                self._add(contract, address, chain, file, files.line_of(text, str(address)), "Foundry", _day(run.get("timestamp")), blocks.get(key), inner.get("from") or "", commit, landed.get(key, False))

    # ── Hardhat ──
    def _hardhat(self):
        """hardhat-deploy: one file for each contract, in a folder for each network, with the chain's number in `.chainId`."""
        chains = {}
        for name in self.tree.files:
            m = re.match(r"^deployments/([^/]+)/([^/]+)\.json$", name)
            if not m or m.group(2).startswith("."):
                continue
            data, text = self._open(name)
            if data is None:
                continue
            if not (isinstance(data.get("address"), str) and ("abi" in data or "receipt" in data or "transactionHash" in data)):
                self._flat(name, data, text, m.group(1))
                continue
            self.read.append(name)
            place = m.group(1)
            if place not in chains:
                chains[place] = _int((self.tree.text(f"deployments/{place}/.chainId", 40) or "").strip()) if f"deployments/{place}/.chainId" in self.tree.files else None
                chains[place] = chains[place] or NAMES.get(re.sub(r"[^a-z]", "", place.lower()))
            receipt = _dict(data.get("receipt"))
            self._add(re.sub(r"_Implementation$", "", m.group(2)), data["address"], chains[place], name, files.line_of(text, data["address"]), "hardhat-deploy", "", _int(receipt.get("blockNumber")),
                      receipt.get("from") or "", "", bool(receipt) and _int(receipt.get("status", 1)) != 0)

    def _ignition(self):
        """Hardhat Ignition: `{"Module#Contract": "0x…"}` in a folder for each chain. It lists only what landed."""
        for name in self.tree.files:
            m = re.match(r"^((?:.*/)?ignition/deployments/([^/]+))/deployed_addresses\.json$", name)
            if not m:
                continue
            data, text = self._open(name)
            if data is None:
                continue
            self.read.append(name)
            journal = (self.tree.text(m.group(1) + "/journal.jsonl") or "") if m.group(1) + "/journal.jsonl" in self.tree.files else ""
            chain = _int((re.match(r"^chain-(\d+)$", m.group(2)) or [None, None])[1]) or _int((re.search(r'"chainId"\s*:\s*(\d+)', journal) or [None, None])[1])
            sender = next((a for a in re.findall(r'"from"\s*:\s*"(0x[0-9a-fA-F]{40})"', journal) if a.lower() in PUBLIC_KEYS), "")
            for key, address in data.items():
                art = f"{m.group(1)}/artifacts/{key}.json"
                told = _dict(self.tree.json(art)[0]).get("contractName") if art in self.tree.files else None
                self._add(told or str(key).split("#")[-1], address, chain, name, files.line_of(text, str(address)), "Hardhat Ignition", "", None, sender)

    def _lists(self):
        """`deployments/mainnet.json`, `deployments/1.json`: names with addresses, written by hand or by a script."""
        for name in self.tree.files:
            m = re.match(r"^deployments/([^/]+)\.json$", name)
            if m and not m.group(1).startswith("."):
                data, text = self._open(name)
                if data is not None:
                    self._flat(name, data, text, m.group(1))

    def _flat(self, name, data, text, place):
        pairs = [(k, v) for k, v in data.items() if isinstance(v, str) and ADDRESS.match(v)]
        pairs += [(k, v["address"]) for k, v in data.items() if isinstance(v, dict) and isinstance(v.get("address"), str) and ADDRESS.match(v["address"])]
        chain = _int(place) if place.isdigit() else _int(data.get("chainId")) or NAMES.get(re.sub(r"[^a-z]", "", place.lower()))
        if pairs:
            self.read.append(name)
        for k, v in pairs:
            low = {n.lower(): n for n in self.mine}
            self._add(low.get(re.sub(r"[^A-Za-z0-9$_]", "", str(k)).lower(), str(k)), v, chain, name, files.line_of(text, v), "a list of addresses")

    def _open(self, name):
        data, text = self.tree.json(name, RECORD)
        if not isinstance(data, dict):
            why = next((w for n, w in reversed(self.tree.unread) if n == name), "it is no record")
            self.tree.unread = [x for x in self.tree.unread if x[0] != name]
            self.broken.append((name, why))
            return None, None
        return data, text

    # ── what the README says ──
    def _said(self):
        """(the lines of the README that say the app is deployed or give the address of a contract on an explorer, those that say it is not deployed)."""
        name = next((n for n in self.tree.files if re.match(r"^readme(\.(md|markdown|rst|txt|adoc))?$", n, re.I)), "")
        out, no = [], []
        for i, line in enumerate((self.tree.text(name) or "").split("\n") if name else []):
            line = line[:2000]
            m, link = MENTION.search(line), EXPLORER.search(line)
            denied = DENIED.search(line)
            if denied and not m:
                no.append({"file": name, "line": i + 1, "says": files.clean(re.sub(r"[*`]", "", denied.group(0)).strip(), 200), "address": ""})
            if m:
                start = max(line.rfind(". ", 0, m.start()) + 1, 0)
                end = line.find(". ", m.end())
                sentence = re.sub(r"^\W+|\[([^\]]*)\]\([^)]*\)", lambda k: k.group(1) or "", line[start:end if end > 0 else len(line)]).strip()
                if not OPEN.search(line[start:m.start()]):
                    out.append({"file": name, "line": i + 1, "says": files.clean(re.sub(r"[*`]|(?<!\w)_|_(?!\w)", "", sentence), 200), "address": ""})
            elif link:
                out.append({"file": name, "line": i + 1, "says": f"links to the address {link.group(2)} on {link.group(1)}", "address": link.group(2)})
        return out[:6], no[:3]

    # ── what follows ──
    def live(self):
        """The project's own contracts that a record puts on a main network."""
        return [r for r in self.all if r["live"] and r["mine"]]

    def spans(self):
        """[(contract, network, first day, last day, how many addresses, the newest record)] of the live ones."""
        out = {}
        for r in self.live():
            out.setdefault((r["contract"], r["network"]), []).append(r)
        return [(c, n, min((r["day"] for r in rs if r["day"]), default=""), max((r["day"] for r in rs if r["day"]), default=""), len(rs), max(rs, key=lambda r: (r["day"], r["block"] or 0)))
                for (c, n), rs in sorted(out.items())]
