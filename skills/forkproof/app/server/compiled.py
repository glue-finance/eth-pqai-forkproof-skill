"""The app as forge built it: its contracts, the numbers and the instructions their code holds, and the project's own tests that run it.

A generated test (absent.py, arguments.py) is written from the build and reads it again on every run. This file is the reading: `Build` is what forge
built last, as far as the app goes, with the reasons for which nothing can be said from it; `numbers` and `instructions` walk compiled
code; `runs_app` says which tests of the project a generated test can run inside itself. The same reading in Solidity is
assets/project/test/kit/Compiled.sol, and the search for a number is in Absent.sol beside it.

Nothing here knows a project by name.
"""
import os
import re

import compiler
import features
import generated
import livechain
import places
import seen
from keccak import keccak256

# a suite that uses one of these cannot be run inside another test: it needs a chain, a program or a recording of its own
NOT_HERE = re.compile(r"\b(?:expectCall|expectCallMinGas|expectSafeMemoryCall|mockCall\w*|mockFunction|startStateDiffRecording|stopAndReturnStateDiff|startMappingRecording|recordLogs|createSelectFork|createFork|rollFork|"
                      r"ffi|envString|envUint|envAddress|envOr|broadcast|startBroadcast|skip|assumeNoRevert|txGasPrice|TouchList|GasMeter|StateDiff)\b")
ALONE = re.compile(r"forge-config:.*\bisolate\s*=\s*true")        # its tests count on every call being a transaction of its own


# ── compiled code ────────────────────────────────────────────────────────────────────────────────────────────────────
def _metadata(code, at):
    """The length of the hash of the sources that begins at this byte, its two last bytes included, or 0. It is a small table
    (CBOR) of names and values, and its last two bytes say how long the table is."""
    if not (at < len(code) and 0xa1 <= code[at] <= 0xa4) or not re.match(rb"\x64ipfs|\x64solc|\x65bzzr|\x6cexpe", code[at + 1:at + 6]):
        return 0
    i = at + 1
    for _ in range(2 * (code[at] - 0xa0)):
        kind = code[i] if i < len(code) else 0
        if kind in (0x58, 0x78):
            i += 2 + (code[i + 1] if i + 1 < len(code) else 0)
        elif 0x3f < kind < 0x78:
            i += 1 + (kind & 0x1f)
        elif kind in (0xf4, 0xf5):
            i += 1
        else:
            return 0
    return i + 2 - at if i + 2 <= len(code) and int.from_bytes(code[i:i + 2], "big") == i - at else 0


def _hash_at(code, at):
    """The byte after the hash that begins here, behind the instruction that stops the call or without it, or 0."""
    op = code[at]
    if op == 0xfe or 0xa0 < op < 0xa5:
        start = at + 1 if op == 0xfe else at
        size = _metadata(code, start)
        return start + size if size else 0
    return 0


def numbers(code):
    """{a number of four bytes: the byte of the instruction that carries it}, for every number the code holds in one of three forms: a number
    of its own, four bytes inside a longer number, and a number without its low zero bits that the next two instructions shift back. The code
    is walked instruction by instruction. What the compiler attaches after the last one (the contracts this one creates, its long constants)
    is read at every byte, so nothing in it is missed; the hash of the sources is left out."""
    out, at, attached = {}, 0, False
    while at < len(code):
        op, after = code[at], _hash_at(code, at)
        if after:
            at, attached = after, True
            continue
        if op == 0xfe and code[at + 1:at + 2] != b"\x5b":
            attached = True                                     # it stops the call, and no jump lands behind it
        size = op - 0x5f if 0x5f < op < 0x80 else 0
        if size:
            raw = code[at + 1:at + 1 + size].ljust(size, b"\0")
            for i in range(size - 3) if size > 4 else ():
                out.setdefault(int.from_bytes(raw[i:i + 4], "big"), at)
            if size < 5:
                out.setdefault(int.from_bytes(raw, "big"), at)
            behind = code[at + 1 + size:at + 4 + size]
            if len(behind) == 3 and behind[0] == 0x60 and behind[2] == 0x1b:
                whole = ((int.from_bytes(raw, "big") << behind[1]) & ((1 << 256) - 1)).to_bytes(32, "big")
                for i in range(29):
                    out.setdefault(int.from_bytes(whole[i:i + 4], "big"), at)
        if attached:
            if len(code) - at > 3:
                out.setdefault(int.from_bytes(code[at:at + 4], "big"), at)
            at += 1
        else:
            at += size + 1
    return out


def instructions(code):
    """{an instruction the code uses: the byte where it first stands}. The bytes of a number are no instruction."""
    out, at = {}, 0
    while at < len(code):
        after = _hash_at(code, at)
        if after:
            at = after
            continue
        op = code[at]
        out.setdefault(op, at)
        at += op - 0x5e if 0x5f < op < 0x80 else 1
    return out


# ── the build ────────────────────────────────────────────────────────────────────────────────────────────────────────
class Build:
    """What forge built last, as far as the app goes. `why`: the reasons for which nothing can be said from it."""

    def __init__(self, project):
        self.project, self.contracts, self.why = project, {}, []
        self.known, self.made = {}, []
        if project.kind != "foundry":
            self.why.append("this needs Foundry: the test reads the build with forge's own cheatcodes, and this project has no foundry.toml")
            return
        self.root = any(d in ("", ".") for d in project.src_folders)
        rows = self._read()
        if not rows:
            self.why.append(f"no build of a contract of {' or '.join(d + '/' for d in project.src_folders)} under {project.out}/: run `forge build`")
            return
        for r in rows:
            if r["name"] in self.contracts:
                self.why.append(f"{r['name']} was built more than once (with two compilers, or with two sets of settings), so its code is not one thing. Run `forge clean && forge build`; when it is still said, this is not decided for the project")
            self.contracts[r["name"]] = r
        self._fresh()
        self._created()

    def _artifacts(self, names):
        """(file, artifact) of every build file of a source with one of these names; of every one when `names` is None."""
        top = os.path.join(self.project.root, self.project.out)
        for folder, dirs, files in os.walk(top):
            dirs[:] = sorted(d for d in dirs if d != "build-info")
            here = os.path.basename(folder)
            if folder != top and here.endswith(".sol") and (names is None or here in names):
                for f in sorted(files):
                    if f.endswith(".json"):
                        data = self.project._read_json(os.path.join(folder, f))
                        if isinstance(data, dict):
                            yield os.path.join(folder, f), data

    @staticmethod
    def _row(path, art):
        target = (((art.get("metadata") or {}).get("settings") or {}).get("compilationTarget") or {}) if isinstance(art.get("metadata"), dict) else {}
        if not target:
            return None
        source, name = next(iter(target.items()))
        code, making = (_bytes(art.get(k)) for k in ("deployedBytecode", "bytecode"))
        if code is None or making is None:
            return None
        at = making.find(code) if code else -1
        return {"name": f"{source}:{name}", "source": source, "short": name, "code": code, "making": making if at < 0 else making[:at] + making[at + len(code):], "links": sorted({n for k in ("deployedBytecode", "bytecode") if isinstance(art.get(k), dict) for x in (art[k].get("linkReferences") or {}).values() for n in x}), "abi": art.get("abi") or [], "methods": art.get("methodIdentifiers") or {},
                "sources": art["metadata"].get("sources") or {}, "path": path}

    def _read(self):
        project = self.project
        names = None if self.root else {os.path.basename(p) for p in project.sources(project.src)}
        mine = {}
        rows, outside = [], set()
        for path, art in self._artifacts(names):
            r = self._row(path, art)
            if r is None:
                if art.get("abi") is not None and "metadata" not in art:
                    self._say(f"{os.path.relpath(path, project.root)} does not say which source it is of. Forge writes that unless `extra_output` or `no_metadata` takes it out")
                continue
            if not project.in_src(r["source"]):
                continue
            if r["source"] not in mine:
                mine[r["source"]] = project._read(os.path.join(project.root, r["source"])) or ""
            if not re.search(r"\b(?:contract|library|interface)\s+" + re.escape(r["short"]) + r"(?![\w$])", features.strip(mine[r["source"]])):
                continue                                        # forge leaves the file of a contract that was taken out
            self.known.update({s: f for f, s in r["methods"].items()})
            if r["code"]:
                r["files"] = sorted(f for f in r["sources"] if not project.in_src(f))
                r["changes"] = self._changes(r)
                rows.append(r)
                outside |= set(r["files"])
        self.outside = sorted(outside)
        self.lib = []
        for path, art in self._artifacts({os.path.basename(f) for f in outside}) if outside else ():
            r = self._row(path, art)
            if r and r["source"] in outside:
                self.known.update({s: f for f, s in r["methods"].items()})
                if r["code"]:
                    self.lib.append(r)
        return rows

    def _say(self, why):
        if why not in self.why:
            self.why.append(why)

    @staticmethod
    def _changes(r):
        """The functions of a contract that change state, as the generated test reads them: by the names the ABI gives them. Two functions
        with one name, of which one changes state, are both on the list."""
        names = {x.get("name") for x in r["abi"] if x.get("type") == "function" and x.get("stateMutability") in ("nonpayable", "payable")}
        out = sorted(f for f in r["methods"] if f.split("(")[0] in names)
        return out + [k + "()" for k in ("fallback", "receive") if any(x.get("type") == k for x in r["abi"])]

    def _fresh(self):
        """Say which source is not the one that was built."""
        seen, now = {}, {p for p in self.project.sources(self.project.src)}
        for r in self.contracts.values():
            for f, says in r["sources"].items():
                if not self.project.in_src(f) or f in seen:
                    continue
                full = os.path.join(self.project.root, f)
                try:
                    if os.path.getmtime(full) <= os.path.getmtime(r["path"]):
                        seen[f] = True
                        continue
                    with open(full, "rb") as fh:
                        seen[f] = "0x" + keccak256(fh.read()).hex() == str(says.get("keccak256"))
                except OSError:
                    seen[f] = False
        old = sorted(f for f, same in seen.items() if not same)
        if old:
            self._say(f"the build is older than {', '.join(old[:3])}{' and others' if len(old) > 3 else ''}: run `forge build`")
        # a file with a contract in it that the build does not know
        for f in sorted(now - set(seen)):
            text = bare(self.project, f)
            if re.search(r"(?<!abstract )\b(?:contract|library)\s+[\w$]+[^{;]*\{", re.sub(r"\babstract\s+contract\b", "interface", text)):
                self._say(f"{f} declares a contract that the build does not hold: run `forge build`")

    def _created(self):
        """The outside contracts whose code stands inside a contract of the app: one the app creates."""
        for r in self.lib:
            sign = r["code"][:64]
            if len(sign) == 64 and not _empty_word(sign) and any(sign in c["code"] or sign in c["making"] for c in self.contracts.values()):
                self.made.append(r)

    # ── what is asked of it ──
    def ships(self):
        return [*[self.contracts[n] for n in sorted(self.contracts)], *sorted(self.made, key=lambda r: r["name"])]

    def holds(self, r):
        """({a number: the words that say where it stands}, {an instruction: the same}) of a contract, its constructor included."""
        if "numbers" not in r:
            r["numbers"], r["instructions"] = ({**{k: f"in its constructor, at byte {at}" for k, at in read(r["making"]).items()}, **{k: f"at byte {at}" for k, at in read(r["code"]).items()}}
                                               for read in (numbers, instructions))
        return r["numbers"], r["instructions"]


def _bytes(code):
    """The bytes of one code of an artifact, with zeros where the address of a library is filled in later. None when it is no code."""
    text = (code.get("object") if isinstance(code, dict) else code) or ""
    try:
        return bytes.fromhex(re.sub(r"__\$[0-9a-fA-F]{34}\$__|__[\w$./: -]{38}", "0" * 40, text[2:] if text.startswith("0x") else text))
    except (ValueError, AttributeError):
        return None


def _empty_word(sign):
    """Whether these bytes hold a word the constructor or the linking fills in: such a piece is not found again elsewhere."""
    return b"\0" * 20 in sign


def bare(project, path):
    """The text of a source, with its comments blanked."""
    return features.strip(project._read(os.path.join(project.root, path)) or "")


def folders(project):
    """(the folders of the contracts, what in them is not the app), as the generated file reads them."""
    if any(d in ("", ".") for d in project.src_folders):
        apart = sorted({d + "/" for d in [*compiler.SKIP_DIRS, *compiler.DEPLOY_DIRS, *project.libs, project.test] if d and d not in ("", ".")})
        return [], apart + sorted(project._aside())
    return [d.strip("/") for d in project.src_folders], sorted(project._aside())


# ── the project's own tests that run the app ─────────────────────────────────────────────────────────────────────────
def runs_app(build, index, not_=(), also=()):
    """[{"line": "path:Suite test_name()", "at": "path:Suite", "calls": {the functions that change state and that it runs}, "saw": whether a kept run
    saw them}] of every test of the project that a generated test can run inside itself. One that needs a chain, a program or a recording of
    its own is left out, and so is one that `not_` names: a run showed that it does not pass there. Which function a test runs is what the
    kept runs saw, and without one what its source calls and does not expect to be refused. `also`: functions the app has from an outside file (the
    transfer of a token). The kept runs name only the app's own, so for these the source is asked."""
    project, fns = build.project, index.get("functions", {})
    want = changing(index)
    ids = {}
    for i, f in fns.items():
        ids.setdefault(f["key"], str(i))
    kinds = places.of(project)["files"]
    texts = {}
    live = set(livechain.found(list(project.sources(project.test)), lambda p: texts.setdefault(p, bare(project, p))))
    suites = {(c["file"], c.get("short") or k) for k, c in index.get("contracts", {}).items() if c["where"] == "test" and c["kind"] == "contract" and not c.get("abstract")}
    ran = {k: {sig.split("(")[0]: t for sig, t in c["tests"].items()} for k, c in (seen.load(project).get("contracts") or {}).items()}
    rows = []
    for t in index.get("tests", []):
        file, at = t["file"], f"{t['file']}:{t['suite']}"
        if t["kind"] != "unit" or t["params"] or file in live or "unit" not in kinds.get(file, {"unit"}) or (file, t["suite"]) not in suites:
            continue
        if NOT_HERE.search(texts.setdefault(file, bare(project, file))) or generated.ours(project, file) or ALONE.search(project._read(os.path.join(project.root, file)) or "") or f"{at} {t['name']}()" in not_ or at in not_:
            continue
        saw = ran.get(at, {}).get(t["name"])
        if saw and saw["is"] != "pass":
            continue
        says = {str(x) for x in t["calls"]} - {str(x) for x in t.get("refused") or []}
        calls = {ids.get(x["f"]) for x in saw.get("calls", []) if "err" not in x} if saw else says
        rows.append({"calls": calls & set(want) | says & set(also), "line": f"{at} {t['name']}()", "at": at, "saw": bool(saw)})
    return rows


def changing(index):
    """{id: function} of the app's functions that change state and that somebody outside can call."""
    return {str(i): f for i, f in index.get("functions", {}).items() if f["where"] == "src" and f.get("entry") and f["mutability"] in ("nonpayable", "payable")}
