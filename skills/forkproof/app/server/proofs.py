"""The project's proofs: what is proved, about what, what it rests on, what is not proved, and what was run when.

A proof is found by what is written in the files, never by the name of a folder, and it stays where the project keeps it.
Nothing is copied, moved or run here: this module reads. `scripts/proofs.py` runs a layer when a person asks for it, and
writes what came out in `.forkproof/proofs.json`, which this module reads back.

A LAYER is one tool in one place: the project's Halmos checks, a Lean folder, the Certora rules. It speaks of one of two things:

  the contract that ships    Halmos, Kontrol, hevm, Certora, Solidity's own SMTChecker and Act read the code of the project
  a model somebody wrote     Lean, Rocq (Coq), Isabelle, Dafny, Why3, TLA+ and most specifications for K prove something about a
                             text a person wrote by hand. What ties that text to the contract is a PIN: the digest of the function
                             the model was written from, on the day somebody last compared the two. When the function changes, the
                             pin says so, and says it until somebody read the model again.

A STATEMENT has one of six states:

  proved       a run said so, and nothing it rests on changed since
  stale        a run said so, and a file it rests on changed since, or the function the model was written from did
  refuted      a run found values for which it is false
  undecided    a run gave no answer: the time ran out, a path was not followed, the tool did not name it
  hole         a part of it is taken as true without a proof
  written      it is written, and nobody recorded a run of it here

What this reader cannot see, so that nobody trusts it for more: whether a statement says what its author wanted; whether a
model is the contract (a pin says that somebody compared them, not that they are equal); a hole that a macro of the project's
own hides (a run of Lean prints the axioms of every statement, and finds that one). A file whose tool is not clear from its
text is left out and named, never guessed.
"""
import bisect
import hashlib
import json
import os
import re

import compiler
from indexer import strip_comments

FILE = os.path.join(".forkproof", "proofs.json")
MOST_FILES, MOST_BYTES, MOST_STATEMENTS = 20000, 2000000, 3000
SKIP = compiler.SKIP_DIRS | {"lake-packages", "build", "_build", "target", "venv", "site-packages", "__pycache__", "dist"}

STATES = {
    "proved": "proved, and nothing it rests on changed since",
    "stale": "proved before a change",
    "refuted": "not proved: a counterexample",
    "undecided": "not decided",
    "hole": "has a hole",
    "written": "written, never run here",
}
# the same after a number of statements
COUNTED = {"proved": "proved, and nothing {they} on changed since", "stale": "proved before a change", "refuted": "with a counterexample", "undecided": "not decided", "hole": "with a hole", "written": "written and never run here"}

# tool -> its name, what it speaks about, how it works in one sentence, and what it leaves out whatever the project writes
TOOLS = {
    "halmos": ("Halmos", "code", "Runs the compiled code with inputs that stand for every value at once.",
               "It follows a loop, an array and a sequence of calls only up to a bound. A path that ends in a revert is not looked at further: a check that wants the call to land has to say so."),
    "kontrol": ("Kontrol", "code", "Runs the compiled code with inputs that stand for every value at once, on the K model of the EVM.",
                "It follows a loop only up to a bound, unless an invariant of the loop is written."),
    "hevm": ("hevm", "code", "Runs the compiled code with inputs that stand for every value at once.",
             "It follows a loop only up to a bound."),
    "symbolic": ("Halmos or Kontrol", "code", "Runs the compiled code with inputs that stand for every value at once. The project has the settings of both tools, and nothing in this file says which one reads it.",
                 "It follows a loop only up to a bound."),
    "certora": ("Certora Prover", "code", "Compares the compiled code with rules written beside it. It runs on a service: the project's code is sent there.",
                "A call that reverts is left out of a rule, unless the rule says `@withrevert`. A loop is followed up to a bound."),
    "smtchecker": ("SMTChecker", "code", "Solidity's own checker: while the contracts compile, it looks for values that break an `assert`.",
                   "It simplifies assembly, hashes and calls to other contracts. What it cannot decide, it says as a warning."),
    "act": ("Act", "code", "A specification of each function, compared with the bytecode by `act hevm`.",
            "Its other backends export the specification as a model, and then nothing compares it with the bytecode."),
    "lean": ("Lean", "model", "A person wrote a model and its proofs; a small program, the kernel, checks each step.",
             "It proves the model. What ties the model to the contract is said below."),
    "coq": ("Rocq (Coq)", "model", "A person wrote a model and its proofs; a small program, the kernel, checks each step.",
            "It proves the model. What ties the model to the contract is said below."),
    "isabelle": ("Isabelle", "model", "A person wrote a model and its proofs; a small program, the kernel, checks each step.",
                 "It proves the model. What ties the model to the contract is said below."),
    "dafny": ("Dafny", "model", "A person wrote a program with its promises, and a solver checks them.",
              "It proves the program written in Dafny. What ties it to the contract is said below."),
    "why3": ("Why3", "model", "A person wrote a program with its promises, and solvers check them.",
             "It proves the program written in Why3. What ties it to the contract is said below."),
    "k": ("K", "model", "Claims about a program, proved on a definition of its language.",
          "It proves the claims for the definition the files import."),
    "tla": ("TLA+", "model", "A person wrote a design as steps, and a program walks through every state of a small case of it.",
            "It covers the sizes named in its settings file, not every size. What ties the design to the contract is said below."),
}
NEEDS_TIE = {k for k, v in TOOLS.items() if v[1] == "model"}


# ── words without comments and strings ───────────────────────────────────────────────────────────────────────────────
# line comments, (open, close, nested), strings: a quote that closes with itself, whether a backslash escapes, extra spans
_C = {"line": ("//",), "block": (("/*", "*/", False),), "quotes": '"\'', "extra": None}
LANGS = {
    "sol": _C, "k": dict(_C, quotes='"'), "act": dict(_C, quotes='"'), "cvl": dict(_C, quotes='"'),
    "dafny": {"line": ("//",), "block": (("/*", "*/", True),), "quotes": '"', "extra": r'@"(?:[^"]|"")*"'},
    "lean": {"line": ("--",), "block": (("/-", "-/", True),), "quotes": '"',
             "extra": r"""(?<![\w!?'])r(#*)"(?s:.)*?"\1|(?<![\w!?'])'(?:\\(?:'|[^'\n]{1,10})|[^\\'\n])'"""},
    "coq": {"line": (), "block": (("(*", "*)", True),), "quotes": '"', "extra": None, "inner": True, "plain": True},
    "why3": {"line": (), "block": (("(*", "*)", True),), "quotes": '"', "extra": r"\(\*\)"},
    "isabelle": {"line": (), "block": (("(*", "*)", True),), "quotes": '"', "extra": None, "boxes": (("\u2039", "\u203a"), ("\\<open>", "\\<close>"))},
    "tla": {"line": ("\\*",), "block": (("(*", "*)", True),), "quotes": '"', "extra": None},
}
_FIND = {}


def _opens(lang):
    if lang not in _FIND:
        L = LANGS[lang]
        parts = ([L["extra"]] if L["extra"] else []) + [re.escape(x) for x in L["line"]] + [re.escape(b[0]) for b in L["block"]] \
            + [re.escape(b[0]) for b in L.get("boxes", ())] + ["[" + L["quotes"] + "]"]
        _FIND[lang] = re.compile("|".join(f"(?:{p})" for p in parts))
    return _FIND[lang]


def _closed(text, at, opens, closes, nested, quoted=False):
    """The place after the end of a block that opens at `at`. An end that is not there is the end of the file."""
    find = re.compile("|".join(([re.escape(opens)] if nested else []) + [re.escape(closes)] + (['"'] if quoted else [])))
    depth, i = 1, at + len(opens)
    while True:
        m = find.search(text, i)
        if not m:
            return len(text)
        i = m.end()
        if m.group(0) == '"':
            j = text.find('"', i)
            i = len(text) if j < 0 else j + 1
        elif m.group(0) == closes:
            depth -= 1
            if not depth:
                return i
        else:
            depth += 1


class Text:
    """One file: its text, the same text with comments and strings blanked (every place keeps its number), its comments."""

    def __init__(self, text, lang):
        self.raw, self.comments = text, []
        L, out, i = LANGS[lang], [], 0
        find, blocks, boxes = _opens(lang), {b[0]: b for b in L["block"]}, dict(L.get("boxes", ()))
        while True:
            m = find.search(text, i)
            if not m:
                out.append(text[i:])
                break
            tok, a, comment = m.group(0), m.start(), False
            if tok in L["line"]:
                e, comment = text.find("\n", a), True
                e = len(text) if e < 0 else e
            elif tok in blocks:
                e, comment = _closed(text, a, tok, blocks[tok][1], blocks[tok][2], L.get("inner", False)), True
            elif tok in boxes:
                e = _closed(text, a, tok, boxes[tok], True)
            elif len(tok) == 1 and tok in L["quotes"]:
                e = a + 1
                while e < len(text) and text[e] != tok and not (tok == "'" and text[e] == "\n"):
                    e += 2 if text[e] == "\\" and not L.get("plain") else 1
                e = min(len(text), e + 1)
            else:
                e = m.end()
            out.append(text[i:a])
            out.append(re.sub(r"[^\n]", " ", text[a:e]))
            if comment:
                self.comments.append((a, e))
            i = e
        self.code = "".join(out)
        self.breaks = [k for k, c in enumerate(text) if c == "\n"]
        self.ends = [c[1] for c in self.comments]

    def line(self, at):
        return bisect.bisect_left(self.breaks, at) + 1

    def above(self, at):
        """The comment right above a place, with no empty line between them: its first sentence, as plain words."""
        k, last, got, doc = bisect.bisect_right(self.ends, at) - 1, at, [], None
        while k >= 0:
            a, e = self.comments[k]
            between = self.raw[e:last]
            if between.strip() or between.count("\n") > 1:
                break
            before = self.raw[self.raw.rfind("\n", 0, a) + 1:a]
            if before.strip():                       # the comment stands behind code of the line above: it speaks of that line
                break
            if doc not in (None, self.raw.startswith("///", a)):
                break                                # `//` above `///` is another comment: often a line of code somebody switched off
            doc = self.raw.startswith("///", a)
            got.append(self.raw[a:e])
            if not self.raw.startswith(("//", "--", "\\*"), a):
                break                                # a block is the whole comment; single lines go on upwards
            k, last = k - 1, a
        return first_sentence("\n".join(reversed(got)))


def first_sentence(comment):
    out = []
    for line in comment.split("\n"):
        line = re.sub(r"^\s*(?:/\*\*?!?|//[/!]*|/--?!?|--+\|?|\(\*+|\\\*+|\*(?!\)|/))\s?", "", line)
        line = re.sub(r"\s*(?:\*+/|-/|\*+\))\s*$", "", line).strip(" \t-=")
        if re.match(r"@(?:custom|param|return|inheritdoc|author)\b", line) or (not line and out):
            break
        line = re.sub(r"^@(?:notice|title|dev|rule|invariant)\s+", "", line)
        if line:
            out.append(line)
    said = " ".join(out)
    m = re.match(r"(.+?[.!?])(?=\s+[A-Z`(\"“]|\s*$)", said)
    return _short(m.group(1) if m else said, 300)


def _short(s, most=140):
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= most else s[:most - 1].rstrip() + "…"


def _between(code, at, most=20000):
    """The text between the bracket that opens at `at` and the one that closes it."""
    pair, depth = {"(": ")", "{": "}", "[": "]"}[code[at]], 0
    for i in range(at, min(len(code), at + most)):
        if code[i] == code[at]:
            depth += 1
        elif code[i] == pair:
            depth -= 1
            if not depth:
                return code[at + 1:i]
    return code[at + 1:at + 400]


def _toml(text):
    """{section: {key: the value as written}}. No TOML library: Python 3.9 has none. A list over several lines is joined."""
    out, at, key = {"": {}}, "", None
    for line in (text or "").split("\n"):
        s = re.sub(r"\s+#.*$", "", line).strip()
        if not s or s.startswith("#"):
            continue
        if key is not None:
            out[at][key] += " " + s
        elif s.startswith("["):
            at = s.strip("[] ").replace(" ", "")
            out.setdefault(at, {})
            continue
        elif "=" in s:
            key, _, v = s.partition("=")
            key = key.strip().strip('"')
            out[at][key] = v.strip()
        if key is not None and out[at][key].count("[") <= out[at][key].count("]") and out[at][key].count("{") <= out[at][key].count("}"):
            key = None
    return out


def _json(text):
    """A settings file of Certora is JSON with comments and with a comma after the last item. None when it is not one."""
    out, last = [], 0
    for m in re.finditer(r'"(?:\\.|[^"\\\n])*"|//[^\n]*|/\*(?s:.*?)\*/', text):
        out.append(text[last:m.start()])
        out.append(m.group(0) if m.group(0)[0] == '"' else " ")
        last = m.end()
    out.append(text[last:])
    bare = re.sub(r'("(?:\\.|[^"\\\n])*")|,(\s*[}\]])', lambda m: m.group(1) or m.group(2), "".join(out))
    try:
        got = json.loads(bare)
    except ValueError:
        return None
    return got if isinstance(got, dict) else None


# ── the files ────────────────────────────────────────────────────────────────────────────────────────────────────────
ENDS = (".sol", ".lean", ".v", ".thy", ".dfy", ".mlw", ".why", ".k", ".tla", ".cfg", ".act", ".conf", ".spec")
NAMES = {"halmos.toml", "kontrol.toml", "foundry.toml", "lakefile.toml", "lakefile.lean", "leanpkg.toml", "lean-toolchain", "lake-manifest.json", "_CoqProject", "_RocqProject",
         "ROOT", "Makefile", "dune-project", "hardhat.config.js", "hardhat.config.ts", "hardhat.config.cjs", "hardhat.config.mjs", "remappings.txt"}


class Files:
    """The project's own files that a proof can be written in, or that say how one is run. No library, no build folder, nothing
    git ignores. A file over the size limit is named and not read."""

    def __init__(self, project):
        self.project, self.root, self.large, self.over = project, project.root, [], False
        listed = project.git("-c", "core.quotepath=false", "ls-files", "-z", "--cached", "--others", "--exclude-standard") if project.git("rev-parse", "--is-inside-work-tree") == "true" else None
        mine = set(listed.split("\0")) if listed else None
        libs = {os.path.normpath(x).replace(os.sep, "/") for x in list(project.libs) + [project.out]}
        self.paths = []
        for folder, dirs, names in os.walk(self.root):
            rel = os.path.relpath(folder, self.root).replace(os.sep, "/")
            rel = "" if rel == "." else rel + "/"
            dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.startswith((".", "out-", "cache-")) and rel + d not in libs)
            for n in sorted(names):
                if (n.endswith(ENDS) or n in NAMES) and (mine is None or rel + n in mine):
                    if len(self.paths) >= MOST_FILES:
                        self.over = True
                    else:
                        self.paths.append(rel + n)
        self.have, self._raw, self._text = set(self.paths), {}, {}

    def raw(self, rel):
        if rel not in self._raw:
            full, self._raw[rel] = os.path.join(self.root, rel), ""
            try:
                if os.path.getsize(full) > MOST_BYTES:
                    self.large.append(rel)
                else:
                    with open(full, encoding="utf-8", errors="replace") as fh:
                        self._raw[rel] = fh.read()
            except OSError:
                pass
        return self._raw[rel]

    def text(self, rel, lang):
        if (rel, lang) not in self._text:
            self._text[rel, lang] = Text(self.raw(rel), lang)
        return self._text[rel, lang]

    def ending(self, *ends):
        return [p for p in self.paths if p.endswith(ends)]

    def named(self, *names):
        return [p for p in self.paths if os.path.basename(p) in names]

    def home(self, rel, names):
        """The nearest folder above a file that holds one of these settings files: (folder, settings file), or (its own folder, "")."""
        folder = os.path.dirname(rel)
        at = folder
        while True:
            for n in names:
                p = f"{at}/{n}" if at else n
                if p in self.have:
                    return at, p
            if not at:
                return folder, ""
            at = os.path.dirname(at)


# ── a layer, being read ──────────────────────────────────────────────────────────────────────────────────────────────
class Layer:
    def __init__(self, tool, folder=""):
        name, about, how, leaves = TOOLS[tool]
        self.d = {"id": tool + (f":{folder}" if folder and tool in NEEDS_TIE else ""), "tool": tool, "name": name, "speaks": about, "how": how, "leaves": leaves,
                  "folder": folder, "settings": [], "files": [], "statements": [], "holes": [], "assumes": [], "bounds": [], "notes": []}
        self._names, self.scenes = {}, {}

    def add(self, name, kind, file, line, says="", **more):
        """One statement. Two with one name in one file are told apart by a number, so that a result never lands on the other."""
        key = f"{file}:{more.get('in') or ''}{'.' if more.get('in') else ''}{name}"
        n = self._names[key] = self._names.get(key, 0) + 1
        st = {"key": key + (f"#{n}" if n > 1 else ""), "name": name, "kind": kind, "file": file, "line": line, "says": says, "holes": [], "assumes": [], "bounds": [], "about": []}
        st.update({k: v for k, v in more.items() if v})
        self.d["statements"].append(st)
        return st

    def hole(self, what, why, file, line, inside="", st=None):
        """A place where something is taken as true with no proof."""
        self.d["holes"].append({"what": what, "why": why, "file": file, "line": line, "in": inside})
        if st is not None:
            st["holes"].append(what)

    def assume(self, text, file, line, st=None, inside=""):
        """What a statement supposes. It is part of what the statement says, and a reader has to know it."""
        row = {"text": _short(text, 200), "file": file, "line": line}
        if st is not None:
            st["assumes"].append(row)
        elif len(self.d["assumes"]) < 200:
            self.d["assumes"].append(dict(row, **{"in": inside}))

    def note(self, text):
        if text not in self.d["notes"]:
            self.d["notes"].append(text)

    def file(self, rel, settings=False):
        at = self.d["settings" if settings else "files"]
        if rel and rel not in at:
            at.append(rel)


def _pieces(text, decl):
    """A file cut at its declarations: (the match, where it starts, where the next one starts), in order."""
    found = list(decl.finditer(text.code))
    return [(m, m.start(), found[i + 1].start() if i + 1 < len(found) else len(text.code)) for i, m in enumerate(found)]


def _nth(line):
    return f"with no name, line {line}"


# ── Solidity: Halmos, Kontrol, hevm, the SMTChecker ──────────────────────────────────────────────────────────────────
SOL_DECL = re.compile(r"\b(abstract\s+contract|contract|library|interface)\s+(\w+)[^{;]*\{|\bfunction\s+(\w+)\s*\(|\b(constructor|modifier\s+\w+|fallback|receive)\b\s*[({]")
SYMBOLIC = re.compile(r"\bfunction\s+(?:check_|prove_|proveFail|invariant_)")
HALMOS_FILE = re.compile(r"halmos-cheatcodes|\bSymTest\b|\bsvm\s*\.|@custom:halmos")
KONTROL_FILE = re.compile(r"kontrol-cheatcodes|\bKontrolCheats\b|\bkevm\s*\.")
OPTION = re.compile(r"--([a-z][a-z-]+)(?:[ =]+([^\s]+))?")


def _halmos_says(files):
    """(what `halmos.toml` sets, the file)."""
    at = next((p for p in files.named("halmos.toml")), "")
    got = {}
    for keys in _toml(files.raw(at)).values() if at else ():
        got.update({k: v.strip("\"'") for k, v in keys.items()})
    return got, at


def _solidity(files, index, layers):
    project = files.project
    settings, halmos_at = _halmos_says(files)
    kontrol_at = next((p for p in files.named("kontrol.toml")), "")
    kontrol = _toml(files.raw(kontrol_at)) if kontrol_at else {}
    listed = set()
    for keys in kontrol.values():
        listed |= {x.split("(")[0] for x in re.findall(r"""["']([\w.*]+(?:\([^"']*\))?)["']""", keys.get("match-test", ""))}
    known = {(t["file"], t["suite"].split("@")[0], t["name"]): t for t in index.get("tests", [])}
    any_halmos = bool(halmos_at)
    found = []
    for rel in files.ending(".sol"):
        raw = files.raw(rel)
        if not SYMBOLIC.search(raw) and not (listed and re.search(r"\bfunction\s+test", raw)):
            continue
        hal, kon = bool(HALMOS_FILE.search(raw)), bool(KONTROL_FILE.search(raw))
        any_halmos = any_halmos or hal
        found.append((rel, files.text(rel, "sol"), hal, kon))

    def tool_of(name, contract, hal, kon):
        if name.startswith(("prove_", "proveFail")):
            return "kontrol" if kon or kontrol_at and not hal else "hevm"
        if name.startswith("check_"):
            return "halmos" if hal or not (kon or kontrol_at) else "kontrol" if kon or not any_halmos else "symbolic"
        if kontrol_at and not name.startswith("check_") and {f"{contract}.{name}", f"{contract}.*"} & listed:
            return "kontrol"
        return "halmos" if name.startswith("invariant_") and hal else ""

    for rel, text, hal, kon in found:
        contract, kind, notes, others = "", "", "", []
        contracts = {}
        for m, a, e in _pieces(text, SOL_DECL):
            if m.group(2):
                contract, kind = m.group(2), m.group(1).split()[-1]
                contracts[contract] = OPTION.findall(" ".join(re.findall(r"@custom:halmos([^\n]*)", _doc(text, a))))
                continue
            name = m.group(3) or ""
            params = _between(text.code, text.code.index("(", m.start())) if m.group(3) else ""
            head = re.split(r"[{;]", text.code[m.end() + len(params):e], maxsplit=1)
            tool = tool_of(name, contract, hal, kon) if name else ""
            body = text.code[a:e]
            if not tool or kind == "interface" or not re.search(r"\b(?:public|external)\b", head[0]) or (project.in_src(rel) and not (hal or kon)) or "{" not in body:
                if name in ("", "setUp") or name.startswith("_"):
                    others.append((name or "constructor", a, body))
                continue
            layer = layers.setdefault((tool, ""), Layer(tool))
            layer.file(rel)
            over = [_short(p, 80) for p in params.split(",") if p.strip()]
            st = layer.add(name, "check", rel, text.line(a), text.above(a), **{"in": contract, "over": over[:20]})
            t = known.get((rel, contract, name))
            _supposes(layer, st, rel, text, a, body)
            _sol_bounds(st, tool, over, name, settings, contracts.get(contract, []) + OPTION.findall(" ".join(re.findall(r"@custom:halmos([^\n]*)", _doc(text, a)))), kontrol)
            if t:
                st["about"] = [i for i in t["calls"] if _fn(index, i).get("where") == "src"] or [i for i in t["reaches"] if _fn(index, i).get("where") == "src"][:12]
            else:
                layer.note(f"The compiler did not read `{rel}` with the tests, so what its statements call is not known.")
        for tool in {k[0] for k, v in layers.items() if rel in v.d["files"]}:
            for name, a, body in others:
                _supposes(layers[tool, ""], None, rel, text, a, body, name)
    for tool, at in (("halmos", halmos_at), ("kontrol", kontrol_at)):
        if at:
            layers.setdefault((tool, ""), Layer(tool)).file(at, True)
    H = layers.get(("halmos", ""))
    if H:
        if not any_halmos:
            H.d["guess"] = ("No settings file and no import of the project names Halmos. These functions are listed because their names start with `check_`, which is what Halmos looks for.")
        plain = [t["name"] for t in index.get("tests", []) if t["name"].startswith("invariant_") and f"{t['file']}:{t['suite']}.{t['name']}" not in {s["key"] for s in H.d["statements"]}]
        if plain and halmos_at:
            H.note(f"The project has {len(plain)} more function{'s' * (len(plain) != 1)} whose name starts with `invariant_`. Forge runs them with random calls. Whether the project also runs them with Halmos is not decided, so they are not counted here.")


def _doc(text, at):
    """The whole comment above a place, for the options a tool reads there."""
    k = bisect.bisect_right(text.ends, at) - 1
    out, last = [], at
    while k >= 0 and not text.raw[text.comments[k][1]:last].strip():
        out.append(text.raw[text.comments[k][0]:text.comments[k][1]])
        last, k = text.comments[k][0], k - 1
    return "\n".join(reversed(out))


def _supposes(layer, st, rel, text, a, body, inside=""):
    """The conditions a check puts on its inputs, and the cases it returns from without a word."""
    for m in re.finditer(r"\b(?:vm|hevm|cheats)\s*\.\s*(assume|mockCall)\s*\(|(?<![\w.])_?(?:bound|between)\s*\(|\bif\s*\(", body):
        at = body.index("(", m.start())
        said = _short(text.raw[a + at + 1:a + at + 1 + len(_between(body, at))], 120)
        line = text.line(a + m.start())
        if m.group(0).startswith("if"):
            if st is not None and re.match(r"\s*(?:\{\s*)?return\s*;", body[at + len(_between(body, at)) + 2:]):
                layer.assume(f"The case `{said}` is left out.", rel, line, st, inside)
        elif m.group(1) == "mockCall":
            layer.assume(f"A call is answered by the test and not by a contract: `{said}`.", rel, line, st, inside)
        elif m.group(1):
            layer.assume(f"Only for inputs where `{said}`.", rel, line, st, inside)
        else:
            layer.assume(f"An input is kept inside limits: `{said}`.", rel, line, st, inside)


def _sol_bounds(st, tool, over, name, settings, options, kontrol):
    if tool == "kontrol":
        depth = next((v.get("bmc-depth") for v in kontrol.values() if v.get("bmc-depth")), "")
        st["bounds"].append(f"A loop is followed for at most {depth} turns." if depth else "A loop is followed as far as the tool gets: no bound is written in its settings.")
        return
    if tool == "hevm":
        st["bounds"].append("A loop is followed as far as the options of the run say. They are written where the run is started, not here.")
        return
    own = dict(settings)
    own.update({k: v for k, v in options})
    st["loop"] = own.get("loop") or "2"
    st["bounds"].append(f"A loop is followed for at most {st['loop']} turns.")
    if any(re.search(r"\[\s*\]", p) for p in over):
        st["bounds"].append(f"An array holds {_commas(own.get('default-array-lengths') or '0,1,2')} entries" + (f", or what `{own['array-lengths']}` says" if own.get("array-lengths") else "") + ".")
    if any(re.match(r"(?:bytes|string)\b", p) for p in over):
        st["bounds"].append(f"A text or a list of bytes is {_commas(own.get('default-bytes-lengths') or '0,65,1024')} bytes long.")
    if name.startswith("invariant_"):
        st["bounds"].append(f"At most {own.get('invariant-depth') or '2'} calls, one after the other.")


def _commas(listed):
    xs = [x.strip() for x in str(listed).strip("[]{}").split(",") if x.strip()]
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " or " + xs[-1] if xs else "?"


def _fn(index, fid):
    fns = index["functions"]
    return fns.get(str(fid)) or fns.get(fid) or {}


def _smtchecker(files, index, layers):
    on, at = {}, ""
    for rel in files.named("foundry.toml"):
        if os.path.dirname(rel):
            continue
        for section, keys in _toml(files.raw(rel)).items():
            if section.endswith(".model_checker"):
                on, at = dict(on, **keys), rel
            elif "model_checker" in keys:
                on, at = dict(on, **{k: v for k, v in re.findall(r"(\w+)\s*=\s*(\{[^}]*\}|\[[^\]]*\]|[^,}\]]+)", keys["model_checker"].strip("{} "))}), rel
    for rel in files.named("hardhat.config.js", "hardhat.config.ts", "hardhat.config.cjs", "hardhat.config.mjs"):
        text = files.text(rel, "sol")
        m = re.search(r"\bmodelChecker\s*:\s*\{", text.code)
        if m:
            a = m.end() - 1
            inside = files.raw(rel)[a:a + len(_between(text.code, a)) + 2]
            on, at = {k: v for k, v in re.findall(r"(\w+)\s*:\s*(\{[^}]*\}|\[[^\]]*\]|[^,}\]]+)", inside[1:])}, rel
    if not at or on.get("engine", "").strip(" \"'") == "none":
        return
    L = layers.setdefault(("smtchecker", ""), Layer("smtchecker"))
    L.file(at, True)
    only = set(re.findall(r"""["'](\w+)["']""", on.get("contracts", "")))
    targets = re.findall(r"""["'](\w+)["']""", on.get("targets", ""))
    engine = on.get("engine", "").strip(" \"'") or "chc and bmc"
    L.d["bounds"].append(f"The engine is {engine}." + (" It looks at one function at a time and follows a loop up to a bound: it finds errors, and what it passes is not proved for every number of calls." if engine == "bmc" else ""))
    if targets:
        L.d["bounds"].append(f"It looks for: {', '.join(targets[:12])}.")
    if targets and "assert" not in targets:
        L.note("Its settings do not ask it to look at `assert`, so no statement is listed.")
        return
    spans = {}
    for f in index["functions"].values():
        if f["where"] == "src":
            spans.setdefault(f["file"], []).append(f)
    for rel in sorted(spans):
        text = files.text(rel, "sol") if rel in files.have else None
        count = {}
        for m in re.finditer(r"\bassert\s*\(", text.code) if text else ():
            line = text.line(m.start())
            f = next((f for f in spans[rel] if f["line"] <= line <= f["endLine"]), None)
            if not f or (only and f["contract"].split("@")[0] not in only):
                continue
            n = count[f["key"]] = count.get(f["key"], 0) + 1
            L.file(rel)
            st = L.add(f"assert {n} in {f['name'] or f['kind']}", "assert", rel, line, f"`{_short(_between(text.raw, m.end() - 1), 160)}` is true whenever this line runs.", **{"in": f["contract"].split("@")[0]})
            st["about"] = [f["id"]]
    if only and not L.d["statements"]:
        L.note("The contracts its settings name hold no `assert`.")


# ── Certora ──────────────────────────────────────────────────────────────────────────────────────────────────────────
CVL_DECL = re.compile(r"^[ \t]*(use\s+(?:builtin\s+)?rule|use\s+invariant|(?:strong\s+|weak\s+)?invariant|rule|definition|(?:persistent\s+)?ghost|hook|methods|using|import|override|function|sort)\b[ \t]*([A-Za-z_$][\w$]*)?", re.M)
CVL = re.compile(r"^[ \t]*(?:(?:strong\s+|weak\s+)?invariant\s+\w+\s*\(|rule\s+\w+\s*[({]|rule\s+\w+\s*$|methods\s*\{|use\s+(?:builtin\s+)?(?:rule|invariant)\s+\w+)", re.M)
PACKAGE = re.compile(r"^%(?:prep|build|install|files|description|changelog)\b|^Name:\s|\bAnalysis\s*\(", re.M)
SUMMARY = re.compile(r"=>\s*(NONDET|DISPATCH\b\s*(?:\([^)]*\)\s*)?\[[^\]]*\](?:\s*default\s+\w+)?|HAVOC_ALL|HAVOC_ECF|CONSTANT|PER_CALLEE_CONSTANT|ALWAYS\s*\([^)]*\)|DISPATCHER(?:\s*\([^)]*\))?|AUTO|[A-Za-z_]\w*\s*\([^;]*\)(?:\s*expect[^;]*)?)")
SUMMARY_SAYS = {"NONDET": "may answer anything, and changes nothing", "HAVOC_ALL": "may answer anything and change everything", "HAVOC_ECF": "may answer anything and change every contract but this one",
                "CONSTANT": "always gives one same answer, and changes nothing", "PER_CALLEE_CONSTANT": "always gives one same answer for each contract that is asked, and changes nothing",
                "DISPATCHER": "is one of the contracts the settings name", "DISPATCH": "is one of the functions listed there", "AUTO": "is replaced as the tool chooses", "ALWAYS": "always gives the answer written there"}


def _certora(files, index, layers):
    specs = {}
    for rel in files.ending(".spec"):
        raw = files.raw(rel)
        if raw and CVL.search(files.text(rel, "cvl").code) and not PACKAGE.search(raw):
            specs[rel] = files.text(rel, "cvl")
    confs = {}
    for rel in files.ending(".conf"):
        if '"verify"' in files.raw(rel):
            got = _json(files.raw(rel))
            if got and isinstance(got.get("verify"), str) and ":" in got["verify"]:
                confs[rel] = got
    if not specs and not confs:
        return
    L = layers.setdefault(("certora", ""), Layer("certora"))

    def place(said, near):
        """The file a path in a settings file or an import names: from the project's root, from that file, else the one spec with this name."""
        for base in ("", os.path.dirname(near)):
            p = os.path.normpath(os.path.join(base, said)).replace(os.sep, "/")
            if p in specs:
                return p
        same = [p for p in specs if os.path.basename(p) == os.path.basename(said)]
        return same[0] if len(same) == 1 else ""

    pulls = {}
    for rel, text in specs.items():
        pulls[rel] = [p for p in (place(x, rel) for x in re.findall(r'^[ \t]*import\s+"([^"\n]+)"', text.raw, re.M)) if p]
    reads = {}                                       # spec -> the contracts whose settings reach it
    for rel, c in sorted(confs.items()):
        L.file(rel, True)
        contract, said = (x.strip() for x in c["verify"].split(":", 1))
        first = place(said, rel)
        if not first:
            L.note(f"`{rel}` names the file `{_short(said, 80)}`, and it is not there or holds no rule.")
        stack, seen = [first] if first else [], set()
        while stack:
            x = stack.pop()
            if x not in seen:
                seen.add(x)
                reads.setdefault(x, {}).setdefault(contract, []).append(rel)
                stack += pulls[x]
        turns = c.get("loop_iter", 1)
        L.d["bounds"].append(f"`{rel}`: a loop is followed for at most {_short(str(turns), 12)} turn{'s' * (str(turns) != '1')}.")
        for key, says in (("optimistic_loop", "a loop is taken to end within that bound"), ("optimistic_hashing", "what is hashed is taken to be no longer than the bound of the settings"),
                          ("optimistic_fallback", "a call to an unknown contract is taken to change nothing here"), ("optimistic_summary_recursion", "a recursion is taken to end within its bound"),
                          ("optimistic_contract_recursion", "calls between the contracts are taken to end within their bound")):
            if str(c.get(key, "")).lower() == "true":
                L.assume(f"`{key}`: {says}.", rel, _line_of(files.raw(rel), f'"{key}"'))
        for key in ("rule", "exclude_rule"):
            if c.get(key):
                L.note(f"`{rel}` runs a part of its rules only (`{key}`).")
        if str(c.get("rule_sanity", "none")).lower() == "none":
            L.note(f"`{rel}` does not ask the tool whether a rule is empty (`rule_sanity`). A rule that supposes too much passes with nothing checked.")
    scenes = {name: _scene(files, index, name) for name in {c for by in reads.values() for c in by}}
    L.scenes = {name: sorted({i for ids in fns.values() for i in ids if _fn(index, i).get("entry") and _fn(index, i).get("mutating")}) for name, fns in scenes.items()}
    for rel, text in specs.items():
        L.file(rel)
        by = reads.get(rel, {})
        if not by:
            L.note(f"No settings file names `{rel}`, so nothing says which contract its rules speak of.")
        for m, a, e in _pieces(text, CVL_DECL):
            kind, name = re.sub(r"\s+", " ", m.group(1)), m.group(2) or ""
            body, line = text.code[a:e], text.line(a + len(m.group(0)) - len(m.group(0).lstrip()))
            st = None
            if name and (kind.startswith("use ") or kind.endswith("invariant") or kind == "rule"):
                st = L.add(name, "invariant" if "invariant" in kind else "rule", rel, line, text.above(a), **{"in": ", ".join(sorted(by)), "over": [_short(p, 80) for p in _params(body)]})
                if kind.startswith("use builtin"):
                    st["says"] = st["says"] or f"The rule `{name}` that ships with the tool."
                fids, every = _rule_calls(body, by, scenes)
                st["about"], st["every"] = fids, every
                if not every:
                    st.pop("every")
                if re.search(r"\bsatisfy\b", body) and not re.search(r"\bassert\b", body) and kind == "rule":
                    st["shows"] = "It shows that a case can happen. It does not say that something always holds."
            elif kind == "methods" and "{" in body:
                off = a + body.index("{") + 1        # the block goes on past this piece: each of its lines starts with `function`
                block = _between(text.code, off - 1, 400000)
                for s in SUMMARY.finditer(block):
                    start = max(block.rfind(";", 0, s.start()), block.rfind("}", 0, s.start())) + 1
                    who = _short(re.sub(r"^\s*function\s+", "", block[start:s.start()]), 90)
                    word = re.match(r"\w+", s.group(1)).group(0)
                    L.assume(f"`{who}` is not read: it {SUMMARY_SAYS.get(word) or f'is replaced by `{_short(s.group(1), 60)}`'}.", rel, text.line(off + s.start()))
            for r in re.finditer(r"(?<![\w.])(require|requireInvariant|assume)\b\s*([^;]*);", body):
                said = _short(text.raw[a + r.start(2):a + r.end(2)], 140)
                L.assume(f"It rests on the invariant `{said}`, which has to be proved too." if r.group(1) == "requireInvariant" else f"Only where `{said}`.", rel, text.line(a + r.start()), st, name)
            for r in re.finditer(r"(?<![\w.])axiom\b\s*([^;]*);", body):
                L.assume(f"Taken as true of a helper value: `{_short(text.raw[a + r.start(1):a + r.end(1)], 140)}`.", rel, text.line(a + r.start()), st, name)


def _line_of(raw, needle):
    at = raw.find(needle)
    return raw.count("\n", 0, at) + 1 if at >= 0 else 1


def _params(body):
    m = re.match(r"[ \t]*(?:(?:strong|weak)\s+)?(?:rule|invariant)\s+\w+\s*\(", body)
    return [p for p in _between(body, m.end() - 1).split(",") if p.strip()][:20] if m else []


def _scene(files, index, name):
    """{function name: [ids]} of the contract a settings file names, with what it inherits. A harness is read for its bases."""
    contracts, out, stack, seen = index["contracts"], {}, [name], set()
    by_id = {c["id"]: c for c in contracts.values()}
    while stack and len(seen) < 60:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        c = contracts.get(n)
        if c:
            for cid in c.get("linear") or [c["id"]]:
                for fid in (by_id.get(cid) or {}).get("functions", []):
                    f = _fn(index, fid)
                    if f.get("where") == "src" and f.get("name") and f.get("implemented", True):
                        out.setdefault(f["name"], []).append(f["id"])
            if any(f for f in out.values()) or c["where"] == "src":
                continue
        for rel in files.ending(".sol"):
            m = re.search(r"\bcontract\s+" + re.escape(n) + r"\s+is\s+([^{]+)\{", files.raw(rel)) if n in files.raw(rel) else None
            if m:
                stack += re.findall(r"(?:^|,)\s*(?:\w+\.)?(\w+)", re.sub(r"\([^)]*\)", "", m.group(1)))
                break
    return out


def _rule_calls(body, by, scenes):
    fids, every = [], bool(re.search(r"\bmethod\s+\w+", body) or re.match(r"[ \t]*(?:(?:strong|weak)\s+)?invariant\b", body))
    called = {m.group(1) for m in re.finditer(r"(?<![\w$])([A-Za-z_$][\w$]*)\s*(?:@\w+\s*)?\(", body)} | {m.group(1) for m in re.finditer(r"\bsig:\s*(?:\w+\.)?(\w+)", body)}
    for contract in by:
        for n in sorted(called & set(scenes.get(contract, {}))):
            fids += [i for i in scenes[contract][n] if i not in fids]
    return fids[:40], every


# ── models ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def _model(files, layers, tool, rel, homes):
    folder, at = files.home(rel, homes)
    L = layers.setdefault((tool, folder), Layer(tool, folder))
    L.file(rel)
    if at:
        L.file(at, True)
    return L


LEAN_WORDS = "theorem|lemma|def|abbrev|instance|example|structure|inductive|class|axiom|opaque|macro_rules|macro|syntax|elab_rules|elab|notation|infixl?|infixr|namespace|section|end|mutual|initialize|proof_wanted"
LEAN_DECL = re.compile(r"^[ \t]*(?:(?:open|set_option|omit|include|variable)\b[^\n]*?\bin\s+)?((?:@\[[^\]]*\]\s*)*)((?:(?:private|protected|noncomputable|unsafe|partial|nonrec|public|meta|local|scoped)\s+)*)"
                       r"(" + LEAN_WORDS + r")\b(?:[ \t]+(«[^»]*»[\w.']*|[^\s:({\[⦃«,|]+))?", re.M)
LEAN_HOLE = re.compile(r"(?<![\w.'«])(sorry|admit|native_decide|bv_decide|implemented_by|extern|debug\.skipKernelTC\s+true)(?![\w'»])|\bdecide\s+(?:[+-]\w+\s+)*\+native\b|^[ \t]*stop[ \t]*$", re.M)
LEAN_WHY = {"sorry": "the proof is left open here", "admit": "the proof is left open here", "stop": "the rest of the proof is not read", "native_decide": "decided by running compiled code, which the kernel does not check",
            "bv_decide": "decided by a solver whose answer is checked by compiled code, not by the kernel", "implemented_by": "runs other code than the one the proofs speak of", "extern": "runs other code than the one the proofs speak of",
            "debug.skipKernelTC": "tells the kernel to check nothing"}


def _lean(files, layers):
    for rel in files.ending(".lean"):
        if os.path.basename(rel) == "lakefile.lean":
            continue
        text = files.text(rel, "lean")
        L = _model(files, layers, "lean", rel, ("lakefile.toml", "lakefile.lean", "leanpkg.toml"))
        scopes = []
        for m, a, e in _pieces(text, LEAN_DECL):
            word, name = m.group(3), (m.group(4) or "").rstrip(".")
            line = text.line(m.start(3))
            if word in ("namespace", "section", "mutual"):
                scopes.append(name if word == "namespace" else "")
            elif word == "end" and scopes:
                scopes.pop()
            full = name[7:] if name.startswith("_root_.") else ".".join([s for s in scopes if s] + [name]) if name else ""
            st = None
            if word in ("theorem", "lemma") and name:
                st = L.add(full, "theorem", rel, line, text.above(a), private="private" in m.group(2).split())
            elif word == "proof_wanted" and name:
                st = L.add(full, "theorem", rel, line, text.above(a))
                L.hole("proof_wanted", "stated, and no proof is written", rel, line, full, st)
            elif word == "axiom":
                L.hole("axiom", "taken as true with no proof", rel, line, full)
            if "unsafe" in m.group(2).split():
                L.hole("unsafe", "the kernel does not check it", rel, line, full)
            for h in LEAN_HOLE.finditer(text.code, a, e):
                what = (h.group(1) or ("stop" if "stop" in h.group(0) else "native_decide")).split()[0]
                L.hole(what, LEAN_WHY[what], rel, text.line(h.start() + len(h.group(0)) - len(h.group(0).lstrip())), full or f"{word}, line {line}", st)
        if re.search(r"#print\s+axioms\b", text.code):
            L.note(f"`{rel}` prints the axioms that {len(re.findall(r'#print +axioms', text.code))} statements rest on.")


COQ_WORDS = "Theorem|Lemma|Corollary|Proposition|Fact|Remark|Property|Example|Goal|Definition|Fixpoint|CoFixpoint|Inductive|CoInductive|Record|Structure|Axioms?|Parameters?|Conjecture|Hypothes[ie]s|Variables?|Context|Section|Module\\s+Type|Module|End|Instance|Class|Ltac2?|Function|Notation|Let|Program|Equations"
COQ_DECL = re.compile(r"(?:^|(?<=\.))[ \t]*(?:(?:Local|Global|Program|Polymorphic|Monomorphic|#\[[^\]]*\])\s+)*(" + COQ_WORDS + r")\b(?:[ \t]+([A-Za-z_][\w']*))?", re.M)
COQ = re.compile(r"^[ \t]*(?:From\s+[\w.]+\s+)?Require\s+(?:Import|Export)?|\b(?:Qed|Defined|Admitted)\s*\.|^[ \t]*(?:Theorem|Lemma|Fixpoint|Inductive)\s+\w+", re.M)
COQ_HOLE = re.compile(r"\b(Admitted|Abort|admit|give_up)\b(?=\s*[.;|\])])|\b(Unset\s+(?:Guard|Positivity|Universe)\s+Checking|bypass_check)\b")
COQ_WHY = {"Admitted": "the proof is left open and the statement is taken as true", "Abort": "the proof was given up, and the statement is not kept", "admit": "a part of the proof is left open", "give_up": "a part of the proof is left open"}


def _coq(files, layers):
    for rel in files.ending(".v"):
        text = files.text(rel, "coq")
        if not COQ.search(text.code) or re.search(r"\bendmodule\b", files.raw(rel)):
            continue                                 # Verilog and other languages use the same ending
        L = _model(files, layers, "coq", rel, ("_CoqProject", "_RocqProject", "dune-project"))
        scopes = []
        for m, a, e in _pieces(text, COQ_DECL):
            word, name = re.sub(r"\s+", " ", m.group(1)), m.group(2) or ""
            line, st = text.line(m.start(1)), None
            if word in ("Section", "Module", "Module Type"):
                if word == "Section" or not re.match(r"[^.]*:=", text.code[m.end():e]):
                    scopes.append(word)
            elif word == "End" and scopes:
                scopes.pop()
            elif word in ("Theorem", "Lemma", "Corollary", "Proposition", "Fact", "Remark", "Property") and name:
                st = L.add(name, word.lower(), rel, line, text.above(a))
            elif re.match(r"Axiom|Parameter|Conjecture", word) and "Module Type" not in scopes:
                L.hole(word.rstrip("s"), "taken as true with no proof", rel, line, name)
            elif word.startswith("Hypothes") or (word.startswith("Variable") and "Section" not in scopes):
                L.assume(f"`{name}` is supposed in this section, and is a condition of each statement after it." if "Section" in scopes else f"`{name}` is taken as given, outside any section.", rel, line, None, name)
            for h in COQ_HOLE.finditer(text.code, a, e):
                what = re.sub(r"\s+", " ", h.group(1) or h.group(2))
                L.hole(what, COQ_WHY.get(what, "a check of the kernel is switched off"), rel, text.line(h.start()), name, st)


ISA_WORDS = "theorem|lemma|corollary|proposition|schematic_goal|definition|fun|function|primrec|primcorec|abbreviation|datatype|codatatype|record|locale|axiomatization|oracle|inductive|coinductive|inductive_set|termination|interpretation|instantiation|instance|context|section|subsection|subsubsection|paragraph|text|end|theory|consts|type_synonym|value|ML|declare|lemmas|class|typedef|sublocale|global_interpretation|partial_function|method|notepad|chapter"
ISA_DECL = re.compile(r"^[ \t]*(?:private\s+|qualified\s+)?(" + ISA_WORDS + r")\b(?:[ \t]*\(\s*in\s+[\w.]+\s*\))?(?:[ \t]+([A-Za-z][\w.']*))?", re.M)
ISA_HOLE = re.compile(r"(?<![\w.'])(sorry|oops|quick_and_dirty|skip_proofs)(?![\w'])")
ISA_WHY = {"sorry": "the proof is left open here", "oops": "the proof was given up, and the statement is not kept"}


def _isabelle(files, layers):
    for rel in files.ending(".thy"):
        text = files.text(rel, "isabelle")
        if not re.search(r"^\s*theory\s+\S+", text.code, re.M) or not re.search(r"\bbegin\b", text.code):
            continue
        L = _model(files, layers, "isabelle", rel, ("ROOT",))
        for m, a, e in _pieces(text, ISA_DECL):
            word, name = m.group(1), m.group(2) or ""
            line, st = text.line(m.start(1)), None
            if name in ("assumes", "shows", "fixes", "includes", "obtains", "defines", "notes", "if", "for"):
                name = ""
            if word in ("theorem", "lemma", "corollary", "proposition", "schematic_goal"):
                st = L.add(name or _nth(line), word, rel, line, text.above(a))
            elif word in ("axiomatization", "oracle"):
                L.hole(word, "taken as true with no proof", rel, line, name)
            elif word in ("locale", "class"):
                for s in re.finditer(r"\bassumes\b", text.code[a:e]):
                    L.assume(f"`{name}` supposes a condition. Each statement written inside it holds only where somebody proved that condition.", rel, text.line(a + s.start()), None, name)
            for h in ISA_HOLE.finditer(text.code, a, e):
                L.hole(h.group(1), ISA_WHY.get(h.group(1), "the proofs are not checked"), rel, text.line(h.start()), name or _nth(line), st)


DFY_DECL = re.compile(r"^[ \t]*((?:(?:ghost|static|opaque|hidden|twostate|least|greatest|abstract|private|public|replaceable)\s+)*)(lemma|function\s+method|predicate\s+method|method|function|predicate|constructor|iterator|class|module|trait|datatype|codatatype|newtype|type|const|import|include|export)\b((?:\s*\{:[^}]*\})*)(?:\s+([A-Za-z_][\w'?]*))?", re.M)


def _dafny(files, layers):
    for rel in files.ending(".dfy"):
        text = files.text(rel, "dafny")
        L = _model(files, layers, "dafny", rel, ("dfyconfig.toml",))
        open_ended = False                           # inside a trait or an abstract module: a promise there is for others to keep
        for m, a, e in _pieces(text, DFY_DECL):
            word, name = m.group(2).split()[0], m.group(4) or ""
            line, st = text.line(m.start(2)), None
            if word in ("module", "trait", "class"):
                open_ended = word == "trait" or "abstract" in m.group(1).split()
                continue
            own = text.code[a:e]
            starts = _body(own)
            head = own if starts is None else own[:starts]
            if word == "lemma" or (word in ("method", "function", "predicate", "constructor", "iterator") and re.search(r"\bensures\b", head)):
                st = L.add(name or _nth(line), word, rel, line, text.above(a))
                if starts is None and not open_ended and not re.search(r"\{:axiom\b", own):
                    L.hole("no body", "it is stated with no proof, and the solver takes it as true", rel, line, name, st)
            for h in re.finditer(r"\{:(axiom|extern|verify\s+false|only)\b[^}]*\}|(?<![\w'])(assume|expect)\b", own):
                what = re.sub(r"\s+", " ", h.group(1) or h.group(2))
                if what == "axiom" and re.search(r"\bassume\s*$", own[:h.start()]):
                    continue                         # `assume {:axiom} x` is one hole, counted at `assume`
                if what == "expect":
                    L.assume("A condition is tested when the program runs, and is not proved.", rel, text.line(a + h.start()), st, name)
                    continue
                L.hole(what, DFY_WHY[what], rel, text.line(a + h.start()), name, st)


DFY_WHY = {"assume": "taken as true with no proof", "axiom": "taken as true with no proof", "extern": "its promise is taken as true: the code is written elsewhere",
           "verify false": "the solver does not look at it", "only": "the solver looks at this one only, and at no other of the file"}


def _body(own):
    """Where the body of a Dafny declaration opens, or None when it has none. A brace after an operator, a comma or a word such as
    `ensures` opens a set, and a lemma that ends in one has no body: it is taken as true."""
    at = 0
    while True:
        m = re.compile(r"\{(?!:)").search(own, at)
        if not m:
            return None
        before = own[:m.start()].rstrip()
        if not (before.endswith(tuple("=(<>+-*,|&![:")) or re.search(r"\b(?:in|then|else|set|iset|multiset|map|imap|ensures|requires|reads|modifies|decreases|invariant|forall|exists)$", before)):
            return m.start()
        at = m.end() + len(_between(own, m.start())) + 1


WHY_DECL = re.compile(r"^[ \t]*(lemma|goal|axiom|let|val|function|predicate|type|module|theory|end|constant|inductive|exception|clone|use|scope)\b((?:\s+(?:rec|ghost|lemma|function|predicate|partial|constant))*)(?:\s+([A-Za-z_][\w']*))?", re.M)


def _why3(files, layers):
    for rel in files.ending(".mlw", ".why"):
        text = files.text(rel, "why3")
        if not re.search(r"^\s*(?:module|theory)\s+\w+|^\s*(?:goal|lemma|axiom)\s+\w+", text.code, re.M):
            continue
        L = _model(files, layers, "why3", rel, ())
        for m, a, e in _pieces(text, WHY_DECL):
            word, name = m.group(1), m.group(3) or ""
            line, own, st = text.line(m.start(1)), text.code[a:e], None
            if word in ("lemma", "goal") or word == "let" and ("lemma" in m.group(2) or re.search(r"\bensures\b", own)):
                st = L.add(name or _nth(line), "lemma" if word == "let" else word, rel, line, text.above(a))
            elif word == "axiom":
                L.hole("axiom", "taken as true with no proof", rel, line, name)
            elif word == "val" and re.search(r"\bensures\b", own):
                L.assume(f"`{name}` has a promise and no code: the promise is taken as true.", rel, line, None, name)
            for h in re.finditer(r"(?<![\w'])assume\b", own):
                L.hole("assume", "taken as true with no proof", rel, text.line(a + h.start()), name, st)


def _k(files, layers):
    for rel in files.ending(".k"):
        text = files.text(rel, "k")
        if not re.search(r"^\s*module\s+[A-Z][\w-]*", text.code, re.M) or "endmodule" not in text.code or not re.search(r"^\s*(?:claim|rule|syntax|imports)\b", text.code, re.M):
            continue
        claims = bool(re.search(r"^\s*claim\b", text.code, re.M))
        if not claims and not rel.endswith("-spec.k"):
            continue                                 # a definition of a language, with nothing to prove in it
        L = _model(files, layers, "k", rel, ())
        if re.search(r"\b(?:EDSL|EVM|KEVM|FOUNDRY)\b|<kevm>|#parseByteStack", text.code):
            L.d["speaks"], L.d["leaves"] = "code", "It proves the claims for the bytecode written in them. Whether that is the bytecode of today's build is for the project's own command to say."
        for m, a, e in _pieces(text, re.compile(r"^[ \t]*(claim|rule|syntax|configuration|endmodule|module|imports|context)\b(?:\s*\[\s*([\w.-]+)\s*\]\s*:)?", re.M)):
            own, line, st = text.code[a:e], text.line(m.start(1)), None
            marks = re.findall(r"\[([^\]]*)\]\s*$", own.rstrip() + "\n")
            marked = " ".join(marks)
            if m.group(1) == "claim" or (m.group(1) == "rule" and not claims and "simplification" not in marked):
                st = L.add(m.group(2) or _nth(line), "claim", rel, line, text.above(a))
                if re.search(r"\btrusted\b", marked):
                    L.hole("trusted", "taken as true with no proof", rel, line, st["name"], st)
            elif m.group(1) == "rule" and "simplification" in marked:
                L.assume(f"The prover uses a rule of the project's own as true: `{_short(text.raw[a:e], 120)}`.", rel, line)


def _tla(files, layers):
    for rel in files.ending(".tla"):
        text = files.text(rel, "tla")
        if not re.search(r"^-{4,}\s*MODULE\s+\w+\s*-{4,}", text.raw, re.M):
            continue
        base = rel[:-4]
        L = None
        defs = {m.group(1): m.start() for m in re.finditer(r"^[ \t]*(\w+)(?:\([^)\n]*\))?\s*==", text.code, re.M)}
        cfg = files.text(base + ".cfg", "tla") if base + ".cfg" in files.have else None
        if cfg and re.search(r"^\s*(?:SPECIFICATION|INIT|INVARIANTS?|PROPERT(?:Y|IES))\b", cfg.code, re.M):
            L = _model(files, layers, "tla", rel, ())
            L.file(base + ".cfg", True)
            words = re.split(r"\b(SPECIFICATION|INIT|NEXT|INVARIANTS?|PROPERT(?:Y|IES)|CONSTANTS?|CONSTRAINTS?|ACTION_CONSTRAINTS?|SYMMETRY|VIEW|CHECK_DEADLOCK|ALIAS|POSTCONDITION)\b", cfg.code)
            for word, said in zip(words[1::2], words[2::2]):
                if re.match(r"INVARIANT|PROPERT", word):
                    for name in re.findall(r"\w+", said):
                        at = defs.get(name)
                        where = (rel, text) if at is not None else next(((p, files.text(p, "tla")) for p in files.ending(".tla") if os.path.dirname(p) == os.path.dirname(rel) and re.search(r"^\s*" + name + r"\s*==", files.text(p, "tla").code, re.M)), (rel, text))
                        if at is None and where[0] != rel:
                            at = re.search(r"^[ \t]*" + name + r"\s*==", where[1].code, re.M).start()
                        st = L.add(name, "invariant" if word.startswith("INV") else "property", where[0], where[1].line(at) if at is not None else 1, where[1].above(at) if at is not None else "")
                        st["bounds"].append(f"For the sizes of `{base}.cfg` only.")
                elif word.startswith("CONSTANT") and said.strip():
                    L.d["bounds"].append(f"`{base}.cfg`: {_short('; '.join(x.strip() for x in said.strip().splitlines() if x.strip()), 160)}.")
                elif "CONSTRAINT" in word and said.strip():
                    L.d["bounds"].append(f"`{base}.cfg`: states outside `{_short(said, 60)}` are not walked.")
        for m, a, e in _pieces(text, re.compile(r"^[ \t]*(THEOREM|LEMMA|COROLLARY|PROPOSITION|ASSUME|ASSUMPTION|AXIOM)\b(?:\s+(\w+)\s*==)?|^[ \t]*\w+(?:\([^)\n]*\))?\s*==|^={4,}", re.M)):
            word, own = m.group(1), text.code[a:e]
            if not word:
                continue
            line, proof = text.line(m.start(1)), re.search(r"\b(?:PROOF|BY|OBVIOUS|OMITTED)\b|<\d+>", own)
            L = L or (_model(files, layers, "tla", rel, ()) if proof or word in ("ASSUME", "ASSUMPTION", "AXIOM") and L else None)
            if L is None:
                continue
            if word in ("ASSUME", "ASSUMPTION", "AXIOM"):
                L.assume(f"Taken as given: `{_short(text.raw[m.end():e], 120)}`.", rel, line)
            elif proof:
                st = L.add(m.group(2) or _nth(line), "theorem", rel, line, text.above(a))
                for h in re.finditer(r"\bOMITTED\b", own):
                    L.hole("OMITTED", "the proof is left out", rel, text.line(a + h.start()), st["name"], st)
            else:
                L.note(f"`{rel}:{line}` states a theorem with no proof. It counts only as far as an invariant above says the same.")


def _act(files, index, layers):
    for rel in files.ending(".act"):
        text = files.text(rel, "act")
        found = list(re.finditer(r"^[ \t]*(constructor|behaviou?r)\s*(?:([A-Za-z_]\w*)\s+)?of\s+([A-Za-z_]\w*)", text.code, re.M))
        if not found:
            continue
        L = layers.setdefault(("act", ""), Layer("act"))
        L.file(rel)
        for m in found:
            name = m.group(2) or "constructor"
            st = L.add(name, "specification", rel, text.line(m.start(1)), text.above(m.start()), **{"in": m.group(3)})
            st["about"] = [f["id"] for f in index["functions"].values() if f["where"] == "src" and f["contract"].split("@")[0] == m.group(3) and f["name"] == m.group(2)] if m.group(2) else []


# ── what is recorded: pins and runs ──────────────────────────────────────────────────────────────────────────────────
ABOUT = ("Written by `proofs.py` of the forkproof skill. `pins` ties a model to the functions it was written from: the digest is of the function as it was when somebody last compared the two. "
         "`vectors` names the ordinary test that runs the model's own answers through the contract. `runs` says what a prover answered, on which day, for which files. Change it with the script, and commit it.")
DAY = re.compile(r"^\d{4}-\d\d-\d\d$")


def load(project):
    """What is recorded: {"pins": [...], "vectors": [...], "runs": {layer: {"runs": [...], "statements": {key: {...}}}}}. A
    part with another shape is left out: this file can be written by hand, and nothing in it is trusted."""
    data = project._read_json(os.path.join(project.root, FILE))
    data = data if isinstance(data, dict) else {}
    text = lambda x, *keys: isinstance(x, dict) and all(isinstance(x.get(k), str) and len(x[k]) < 600 for k in keys)
    out = {"pins": [x for x in data.get("pins") or [] if text(x, "what", "to", "digest", "by", "at") and DAY.match(x["at"])] if isinstance(data.get("pins"), list) else [],
           "vectors": [x for x in data.get("vectors") or [] if text(x, "layer", "file", "test")] if isinstance(data.get("vectors"), list) else [], "runs": {}}
    for lid, r in (data.get("runs") if isinstance(data.get("runs"), dict) else {}).items():
        if not isinstance(r, dict) or not isinstance(r.get("runs"), list) or not isinstance(r.get("statements"), dict):
            continue
        runs = [dict(x, **{k: "" for k in ("by", "link") if not text(x, k)}) if text(x, "command", "tool", "at", "outcome") and DAY.match(x["at"]) else None for x in r["runs"]]
        sts = {k: s for k, s in r["statements"].items() if text(s, "is", "rests") and s["is"] in ("proved", "refuted", "undecided", "hole") and isinstance(s.get("run"), int)
               and 0 <= s["run"] < len(runs) and runs[s["run"]]}
        for s in sts.values():
            s.update(note=s["note"] if text(s, "note") else "", axioms=[_short(str(a), 80) for a in s["axioms"][:20]] if isinstance(s.get("axioms"), list) else [])
        out["runs"][lid] = {"runs": runs, "statements": sts}
    return out


def save(project, data):
    """Writes the record. A run or a statement holds no empty part, so that a second write of the same record changes no byte."""
    full = lambda x: {k: v for k, v in x.items() if v not in ("", [])} if x else x
    data = dict(data, runs={lid: {"runs": [full(x) for x in r["runs"]], "statements": {k: full(s) for k, s in r["statements"].items()}} for lid, r in data["runs"].items()})
    path = os.path.join(project.root, FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(dict({"about": ABOUT}, **data), fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def find_function(index, said):
    """The functions of the source folder a person names: `Vault.deposit`, or with its types where two share the name."""
    said = said.strip().replace(" ", "")
    fns = [f for f in index["functions"].values() if f["where"] == "src" and f["name"]]
    return [f for f in fns if f["key"] == said] or [f for f in fns if f["short"] == said]


def named_in(index, said):
    """The functions a document of the project names, and the names that fit more than one of them: ([function], [name]).
    Two ways of writing are read: `Vault.deposit`, with its types where two share the name, and a line or a row of a table that
    holds the path of a source file and, between backticks or in a cell of its own, the name of a function of that file."""
    out, unclear, src = {}, [], [f for f in index["functions"].values() if f["where"] == "src" and f["name"]]
    names = {}
    for f in src:
        names.setdefault(f["name"], []).append(f)

    def add(name, fits, types=""):
        fits = [f for f in fits if f["key"].endswith("(" + types.replace(" ", "") + ")")] if types and len(fits) > 1 else fits
        if len(fits) == 1:
            out[fits[0]["id"]] = fits[0]
        elif name not in unclear:
            unclear.append(name)
    for line in said.split("\n"):
        for m in re.finditer(r"(?<![\w./-])([A-Z]\w*\.[A-Za-z_]\w*)(?:\(([^()`]*)\))?(?![\w.])", line):
            fits = [f for f in src if f["short"] == m.group(1)]
            if fits:
                add(m.group(1), fits, m.group(2) or "")
        files = set(re.findall(r"(?<![\w./-])[\w./-]+\.sol\b", line))
        if len(files) != 1:                          # a line about no file, or about two: which one a name belongs to is not said
            continue
        rel = files.pop()
        rel = rel[2:] if rel.startswith("./") else rel
        for m in re.finditer(r"`([A-Za-z_]\w*)(?:\(([^()`]*)\))?`|(?<=\|)\s*([A-Za-z_]\w*)\s*(?=\|)", line):
            fits = [f for f in names.get(m.group(1) or m.group(3), []) if f["file"] == rel or f["file"].endswith("/" + rel)]
            if fits:
                add(f"{rel}: {m.group(1) or m.group(3)}", fits, m.group(2) or "")
    return [f for f in out.values()], unclear


def digest(index, project, f):
    """The digest of a function for a pin: its code without the comments, and the value of every constant it names, and of the
    constants those are made from. A constant that changes changes what the function does, though no line of the function moved."""
    decls, parts, seen = index["decls"], [], set()
    named = {}
    for d in decls.values():
        if d.get("kind") in ("constant", "immutable") or d.get("kind") == "state" and d.get("mutability") in ("constant", "immutable"):
            named.setdefault(d["name"], []).append(d)
    stack = [decls.get(c["to"]) or decls.get(str(c["to"])) for c in f.get("consts", [])]
    while stack and len(seen) < 200:
        d = stack.pop()
        if not d or d.get("kind") not in ("constant", "immutable") or (d["file"], d["line"]) in seen:
            continue
        seen.add((d["file"], d["line"]))
        code = _declaration(project, d["file"], d["line"])
        parts.append(f"{d['name']}:{code}")
        for w in set(re.findall(r"[A-Za-z_$][\w$]*", code)) - {d["name"]}:
            stack += [x for x in named.get(w, []) if x["contract"] == d["contract"] or len(named[w]) == 1]
    return hashlib.sha1("\n".join([f["hash"]] + sorted(parts)).encode()).hexdigest()[:12]


_LINES = {}


def _declaration(project, rel, line):
    full = os.path.join(project.root, rel)
    try:
        key = (full, os.path.getmtime(full), os.path.getsize(full))
        if key not in _LINES:
            if len(_LINES) > 400:
                _LINES.clear()
            with open(full, encoding="utf-8", errors="replace") as fh:
                _LINES[key] = fh.read().split("\n")
        return strip_comments("\n".join(_LINES[key][line - 1:line + 60])).split(";", 1)[0]
    except OSError:
        return ""


class Rests:
    """The digest of everything a statement's result rests on, for the files as they are.

    For a check written in Solidity: the file, every file it imports, and the settings of the build and of the tool. A comment
    does not count, except one that gives the tool an option. For a tool that reads the whole app (Certora, the SMTChecker, Act):
    every source file. For a model: every file of its folder that belongs to it, byte for byte."""

    def __init__(self, project, index, files):
        self.project, self.index, self.files, self.shas, self.done = project, index, files, {}, {}

    def _sha(self, rel):
        if rel not in self.shas:
            raw = self.files.raw(rel) if rel in self.files.have else self.project._read(os.path.join(self.project.root, rel)) or ""
            if rel.endswith(".sol"):
                raw = strip_comments(raw) + "\n" + "\n".join(re.findall(r"@custom:halmos[^\n]*", raw))
            self.shas[rel] = hashlib.sha256(raw.encode("utf-8", "replace")).hexdigest()
        return self.shas[rel]

    def _of(self, paths):
        return hashlib.sha256("\n".join(f"{p}={self._sha(p)}" for p in sorted(set(paths))).encode()).hexdigest()[:16]

    def of(self, layer, st):
        tool, imports = layer["tool"], self.index.get("imports") or {}
        whole = tool in ("certora", "smtchecker", "act", "k") or (layer["speaks"] == "code" and st["file"] not in imports)       # a model is one whole: `st` is not read
        key = (layer["id"], "" if whole or layer["speaks"] == "model" else st["file"])
        if key not in self.done:
            paths = list(layer["settings"]) + [p for p in ("foundry.toml", "remappings.txt", *(x for x in self.files.paths if x.startswith("hardhat.config."))) if p in self.files.have and layer["speaks"] == "code"]
            if whole:
                paths += layer["files"] + self.project.sources(self.project.src) + [p for p in self.files.ending(".sol") if tool == "certora" and not self.project.in_test(p)]
            elif layer["speaks"] == "model":
                paths += layer["files"] + [p for p in self.files.named("lean-toolchain", "lake-manifest.json") if os.path.dirname(p) == layer["home"]]
            else:
                seen, stack = set(), [st["file"]]
                while stack:
                    x = stack.pop()
                    if x not in seen:
                        seen.add(x)
                        stack.extend(imports.get(x, []))
                paths += list(seen)
            self.done[key] = self._of(paths)
        return self.done[key]


def key_of(said, layers):
    """What a pin names: a layer by its id, a model's file, or one statement `file:name`. (the layer, the statement or None), or None."""
    for L in layers:
        if said == L["id"] or said in L["files"]:
            return L, None
        for s in L["statements"]:
            if said == s["key"]:
                return L, s
    return None


# ── everything together ──────────────────────────────────────────────────────────────────────────────────────────────
def find(project, index, files=None):
    """The layers of a project, as they are written: nothing of what was run or pinned."""
    files = files or Files(project)
    layers = {}
    _solidity(files, index, layers)
    _smtchecker(files, index, layers)
    _certora(files, index, layers)
    _act(files, index, layers)
    for read in (_lean, _coq, _isabelle, _dafny, _why3, _k, _tla):
        read(files, layers)
    out = []
    order = list(TOOLS)
    for (tool, folder), L in sorted(layers.items(), key=lambda x: (order.index(x[0][0]), x[0][1])):
        d = L.d
        d["home"] = d["folder"]                      # where its command runs; `folder` is what a reader is told
        if not d["statements"] and not d["settings"] and not d["holes"]:
            continue                                 # a file of definitions alone, with nothing stated and no settings: no layer
        if not d["folder"]:
            d["folder"] = _common(d["files"] or d["settings"])
        d["scenes"] = {k: v[:400] for k, v in L.scenes.items()}
        d["more"] = max(0, len(d["statements"]) - MOST_STATEMENTS)
        d["statements"] = d["statements"][:MOST_STATEMENTS]
        for s in d["statements"]:
            if s["kind"] != "check":                 # what it says in its own language, with every condition it names
                s["text"] = _short(re.split(r":=|\{|\bProof\b|\bproof\b", " ".join(files.raw(s["file"]).split("\n")[s["line"] - 1:s["line"] + 7]), maxsplit=1)[0], 320)
        out.append(d)
    return out


def _common(paths):
    tops = [os.path.dirname(p).split("/") for p in paths]
    same = []
    for parts in zip(*tops):
        if len(set(parts)) != 1:
            break
        same.append(parts[0])
    return "/".join(same)


def settings(project):
    """What `.forkproof/config.json` says under `formal`: the project's own command, its documents, a command for each layer."""
    got = project.config.get("formal")
    got = got if isinstance(got, dict) else {}
    line = lambda v: v.strip() if isinstance(v, str) and v.strip() and "\n" not in v and len(v) < 400 else ""
    inside = lambda v: "" if not line(v) or os.path.isabs(line(v)) or os.path.normpath(line(v)).startswith("..") else os.path.normpath(line(v)).replace(os.sep, "/")
    commands = got.get("commands") if isinstance(got.get("commands"), dict) else {}
    return {"check": line(got.get("check")), "assumptions": inside(got.get("assumptions")), "pins": inside(got.get("pins")), "commands": {str(k): line(v) for k, v in commands.items() if line(v)}}


def command(project, layer):
    """(the command as text, where it comes from). Nothing is run here."""
    own = settings(project)
    if own["commands"].get(layer["id"]) or own["commands"].get(layer["tool"]):
        return own["commands"].get(layer["id"]) or own["commands"][layer["tool"]], "settings"
    if own["check"] and layer["tool"] in NEEDS_TIE:
        return own["check"], "settings"
    folder, files = layer["home"], [os.path.relpath(p, layer["home"] or ".").replace(os.sep, "/") for p in layer["files"]]
    names = {os.path.basename(p) for p in layer["settings"]}
    if layer["tool"] == "halmos":
        suites = sorted({s["in"] for s in layer["statements"] if s.get("in")})
        return f"halmos --match-contract '^({'|'.join(suites)})$'" if suites else "", "usual"
    if layer["tool"] == "hevm":
        return "hevm test", "usual"
    if layer["tool"] == "smtchecker":
        return "forge build --force" if project.kind == "foundry" else "", "usual"
    if layer["tool"] == "certora":
        return " && ".join(f"certoraRun {p}" for p in layer["settings"][:12]), "never"
    if layer["tool"] == "lean":
        return "lake build" if names & {"lakefile.toml", "lakefile.lean"} else "", "usual"
    if layer["tool"] == "coq":
        have = {n for n in ("Makefile",) if os.path.isfile(os.path.join(project.root, folder, n))}
        return "make" if have else "dune build" if "dune-project" in names else f"coqc -q {files[0]}" if len(files) == 1 else "", "usual"
    if layer["tool"] == "isabelle":
        return "isabelle build -D ." if "ROOT" in names else "", "usual"
    if layer["tool"] == "dafny":
        return "dafny verify " + " ".join(files) if len(files) <= 60 else "", "usual"
    if layer["tool"] == "tla":
        return " && ".join(f"tlc -config {os.path.basename(p)} {os.path.basename(p)[:-4]}.tla" for p in layer["settings"][:12]), "usual"
    return "", "usual"


def _texts(project, layers, own, files):
    """The documents in which a hole counts as named: the one the settings name, those in a layer's folder, and the project's own
    security and reasons documents. {path: text}."""
    paths = [own["assumptions"], project.doc("security"), project.doc("why")]
    for L in layers:
        at = os.path.join(project.root, L["folder"])
        if L["folder"] and os.path.isdir(at):
            paths += [f"{L['folder']}/{n}" for n in sorted(os.listdir(at)) if n.lower().endswith((".md", ".txt", ".rst", ".adoc"))][:40]
    out = {}
    for p in dict.fromkeys(x for x in paths if x):
        try:
            if os.path.getsize(os.path.join(project.root, p)) <= MOST_BYTES:
                out[p] = project._read(os.path.join(project.root, p)) or ""
        except OSError:
            pass
    return out


def _named(texts, hole):
    """The document that names a hole. The name of what holds it has to stand between backticks: a lemma called `add` is not named
    by a sentence that says "add". A hole in something with no name is named by its file and by what it is."""
    last = hole["in"].split(".")[-1] if not re.search(r"\bline \d+$", hole["in"]) else ""
    for p, t in texts.items():
        ticked = [x for x in re.findall(r"`([^`\n]+)`", t)]
        if last and any(re.search(r"(?<![\w'])" + re.escape(last) + r"(?![\w'])", x) for x in ticked) \
                or not last and any(os.path.basename(hole["file"]) in x for x in ticked) and any(hole["what"] in x for x in ticked):
            return p
    return ""


def run(index, project, files=None):
    """Everything the page, the report and the gate say about the project's proofs."""
    files = files or Files(project)
    layers = find(project, index, files)
    own, kept, rests = settings(project), load(project), Rests(project, index, files)
    texts = _texts(project, layers, own, files)
    by = {}
    for n, L in enumerate(layers):
        text, frm = command(project, L)
        L["command"] = {"text": text, "from": frm}
        for h in L["holes"]:
            h["named"] = _named(texts, h)
        _results(L, kept["runs"].get(L["id"]) or {"runs": [], "statements": {}}, rests)
        guess = L.pop("guess", "")
        if guess and not L["runs"]:                  # a run of Halmos that named them settles it
            L["notes"].insert(0, guess)
        L["ties"] = _ties(L, own, kept, index, project, rests)
        L["checks"] = _five(L, own, texts)
        for k, s in enumerate(L["statements"]):
            for fid in s["about"]:
                by.setdefault(str(fid), []).append([n, k])
            if s.get("every"):                       # a rule about every function: said of each one that writes
                for fid in {i for c in (s.get("in") or "").split(", ") for i in L["scenes"].get(c, [])} - set(s["about"]):
                    by.setdefault(str(fid), []).append([n, k])
        for p in L["ties"]["pins"]:
            if p.get("fn") and p["st"] is None:
                by.setdefault(str(p["fn"]), []).append([n, -1])
    count = {k: sum(1 for L in layers for s in L["statements"] if s["state"] == k) for k in STATES}
    P = {"layers": layers, "states": STATES, "count": count, "by": by, "own": own, "gone": _gone(layers, kept), "large": files.large[:20], "over": files.over}
    P["wrong"], P["todo"] = gate(project, index, P)
    return P


def counted(count):
    """How many statements are in each state, in words: "7 proved, and nothing they rest on changed since, 1 not decided"."""
    return "; ".join(f"{count[k]} " + COUNTED[k].replace("{they}", "it rests" if count[k] == 1 else "they rest") for k in STATES if count[k])


def _results(L, kept, rests):
    used = set()
    for s in L["statements"]:
        r = kept["statements"].get(s["key"])
        s["state"] = "written"
        if r:
            fresh = r["rests"] == rests.of(L, s)
            s["state"] = "stale" if r["is"] == "proved" and not fresh else r["is"]
            s["result"] = {k: r[k] for k in ("note", "cut", "axioms") if r.get(k) not in (None, "", [])}
            s["result"].update(run=r["run"], fresh=fresh)
            used.add(r["run"])
            if r.get("cut") == 0 and fresh and "loop" in s:
                s["bounds"] = [f"No loop needed more than {s['loop']} turns." if "for at most" in b and b.startswith("A loop") else b for b in s["bounds"]]
        if s["holes"]:
            s["state"] = "hole"                      # what the text shows stands above what any run said
        s.pop("loop", None)
    L["runs"] = [dict({k: x[k] for k in ("command", "tool", "at", "outcome", "by", "link", "own") if x.get(k)}, n=i) for i, x in enumerate(kept["runs"]) if x and i in used]


def sha_of(project, rel):
    """The digest of a file of the project, or "" when it is not there or lies outside."""
    if os.path.isabs(rel) or os.path.normpath(rel).startswith(".."):
        return ""
    try:
        with open(os.path.join(project.root, rel), "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()[:16]
    except OSError:
        return ""


VECTORS = {"no file": "the file is not there", "no test": "the tests do not have this test", "by hand": "nothing says how the model prints them, so nobody can compare the file with the model",
           "never": "the file was never compared with what the model prints", "old": "the model or the file changed since the two were compared", "differs": "the file does not hold what the model prints",
           "same": "the file holds what the model prints"}


def _ties(L, own, kept, index, project, rests):
    """What says that a model is written from the code that ships."""
    out = {"how": "code" if L["speaks"] == "code" else "none", "pins": [], "vectors": [], "loose": []}
    if L["speaks"] == "code":
        return out
    pinned = set()
    for p in kept["pins"]:
        at = key_of(p["what"], [L])
        if not at:
            continue
        found = find_function(index, p["to"])
        row = {"what": p["what"], "to": p["to"], "by": p["by"], "at": p["at"], "st": at[1]["key"] if at[1] else None,
               "state": "gone" if not found else "same" if digest(index, project, found[0]) == p["digest"] else "changed"}
        if found:
            row.update(fn=found[0]["id"], file=found[0]["file"], line=found[0]["line"])
            pinned.add(found[0]["id"])
            sts = [at[1]] if at[1] else [s for s in L["statements"] if p["what"] == s["file"]] or L["statements"]
            for s in sts:
                if found[0]["id"] not in s["about"]:
                    s["about"].append(found[0]["id"])
        if row["state"] != "same":                   # the proof still holds for the model, and the model is older than the contract
            for s in [at[1]] if at[1] else L["statements"]:
                s.setdefault("moved", []).append(p["to"])
                s["state"] = "stale" if s["state"] == "proved" else s["state"]
        out["pins"].append(row)
    tests = {t["id"] for t in index.get("tests", []) if t.get("id")} | {t["name"] for t in index.get("tests", [])}
    for v in kept["vectors"]:
        if v["layer"] == L["id"]:
            sha = sha_of(project, v["file"])
            c = v.get("compared") if isinstance(v.get("compared"), dict) else None
            out["vectors"].append({"file": v["file"], "test": v["test"], "print": v.get("print") if isinstance(v.get("print"), str) else "", "at": str(c.get("at", ""))[:10] if c else "",
                                   "state": "no file" if not sha else "no test" if index.get("testsOk", True) and v["test"] not in tests else "by hand" if not v.get("print") else "never" if not c
                                   else "same" if c.get("same") is True and c.get("sha") == sha and c.get("model") == rests.of(L, None) else "differs" if c.get("same") is False and c.get("sha") == sha else "old"})
            out["vectors"][-1]["says"] = VECTORS[out["vectors"][-1]["state"]][0].upper() + VECTORS[out["vectors"][-1]["state"]][1:] + "."
    if own["pins"] and own["check"]:
        out["how"], out["doc"] = "project", own["pins"]
        said = project._read(os.path.join(project.root, own["pins"])) or ""
        found, unclear = named_in(index, said)
        for f in found:
            if f["id"] not in pinned:
                out["pins"].append({"what": L["id"], "to": f["short"], "by": "", "at": "", "st": None, "state": "project", "fn": f["id"], "file": f["file"], "line": f["line"]})
        if unclear:
            L["notes"].append(f"`{own['pins']}` names {_some(unclear)}, and this reader cannot tell which function of the project each one is.")
    elif out["pins"]:
        out["how"] = "pins"
        for i in sorted(pinned):                     # what a pinned function runs and nobody pinned: its change would pass unseen
            for c in _fn(index, i).get("calls", []):
                g = _fn(index, c.get("to"))
                if g.get("where") == "src" and g["id"] not in pinned and g["short"] not in out["loose"] and c.get("kind") in ("internal", "library", None):
                    out["loose"].append(g["short"])
    return out


SUPPOSES = re.compile(r"\b(?:assum(?:e|es|ed|ption|ptions|ing)|suppos(?:e|es|ed|ing)|trust(?:s|ed)?|not (?:proved|proven)|unprove[dn]|does not (?:prove|cover|model)|leaves? out|left out)\b", re.I)


def _five(L, own, texts):
    """The five checks of a layer: [state, name, what is so]. The state is `yes`, `no` or `open`."""
    out, S = [], L["statements"]
    say = lambda st, name, text: out.append([st, name, text])
    n = {k: sum(1 for s in S if s["state"] == k) for k in STATES}
    if not S:
        say("open", "It passes", "The layer is set up and holds no statement.")
    elif n["proved"] == len(S):
        say("yes", "It passes", "Every statement was proved in a recorded run, and nothing it rests on changed since.")
    elif n["refuted"]:
        say("no", "It passes", f"A run found a counterexample to {n['refuted']} of {len(S)} statements.")
    else:
        say("open", "It passes", f"{n['proved']} of {len(S)} statements are proved in a run that still counts.")
    open_ = [h for h in L["holes"] if not h["named"]]
    under = [s for s in S if s["state"] == "hole" and not s["holes"]]
    if under:
        say("no", "No hole", f"A run says that {len(under)} statement{'s rest' if len(under) != 1 else ' rests'} on something nobody proved: {_some([s['name'] for s in under])}.")
    elif not L["holes"]:
        say("yes", "No hole", "This reader found nothing that is taken as true with no proof.")
    elif open_:
        say("no", "No hole", f"{len(L['holes'])} place{'s' * (len(L['holes']) != 1)} with something taken as true, and no document names {'it' if len(L['holes']) == 1 else 'them' if len(open_) == len(L['holes']) else f'{len(open_)} of them'}.")
    else:
        say("open", "No hole", f"{len(L['holes'])} place{'s' * (len(L['holes']) != 1)} with something taken as true, named in {', '.join(f'`{p}`' for p in sorted({h['named'] for h in L['holes']}))}.")
    beside = [p for p in texts if L["folder"] and p.startswith(L["folder"] + "/") and texts[p].strip()]
    speaks = sorted((p for p in beside if len(SUPPOSES.findall(texts[p])) >= 2), key=lambda p: -len(SUPPOSES.findall(texts[p])))
    docs = [p for p in [own["assumptions"]] if (texts.get(p) or "").strip()] or speaks[:1]
    supposes = len(L["assumes"]) + sum(len(s["assumes"]) for s in S)
    if docs:
        say("yes", "What it supposes is written down", f"In `{docs[0]}`" + (", which the project's settings name." if docs[0] == own["assumptions"] else ". This reader saw the words for it there and does not judge what they say."))
    elif beside:
        say("open", "What it supposes is written down", f"{_some(beside)} stand{'s' * (len(beside) == 1)} beside it, and this reader found no word there of what is supposed or of what is not proved.")
    else:
        say("open" if supposes or L["speaks"] == "model" else "yes", "What it supposes is written down", "This reader found no condition in the files." if not supposes and L["speaks"] == "code" else "No document of the project says it." + (f" This reader found {supposes} condition{'s' * (supposes != 1)} in the files, listed below." if supposes else ""))
    T = L["ties"]
    bad = [p for p in T["pins"] if p["state"] in ("changed", "gone")] + [v for v in T["vectors"] if v["state"] in ("no file", "no test", "differs")]
    run_ = [v for v in T["vectors"] if v["state"] == "same"]
    if L["speaks"] == "code":
        say("yes", "It is tied to the code that ships", "The tool reads the project's own code.")
    elif T["how"] == "project":
        say("yes", "It is tied to the code that ships", f"The project's own command holds the ties: `{own['check']}`, with `{T['doc']}`. Forkproof does not check them a second time.")
    elif bad:
        say("no", "It is tied to the code that ships", f"{len(bad)} tie{'s' * (len(bad) != 1)} out of date: read the model again beside the code.")
    elif T["pins"]:
        say("yes" if run_ else "open", "It is tied to the code that ships", f"{len(T['pins'])} function{'s' * (len(T['pins']) != 1)} pinned, unchanged since somebody compared them with the model. "
            + (f"The test `{run_[0]['test']}` runs the model's own answers through the contract." if run_ else f"`{T['vectors'][0]['file']}`: {VECTORS[T['vectors'][0]['state']]}." if T["vectors"] else "No test runs the model's own answers through the contract."))
    else:
        say("no", "It is tied to the code that ships", "Nothing says from which functions the model was written. The proofs hold for the model, and the contract may do something else.")
    C = L["command"]
    say("yes" if C["text"] else "open", "One command", f"`{C['text']}`" + (", from the project's settings." if C["from"] == "settings" else ". Forkproof never runs it: it sends the code to a service." if C["from"] == "never" else ".") if C["text"]
        else "Forkproof knows no command for this layer. Write the project's own under `formal` in `.forkproof/config.json`.")
    return out


def _gone(layers, kept):
    """What is recorded about something that is not there any more: a statement that was proved and then taken out is said, not lost."""
    out = []
    ids = {L["id"]: {s["key"] for s in L["statements"]} for L in layers}
    for lid, r in sorted(kept["runs"].items()):
        for k, s in sorted(r["statements"].items()):
            if k not in ids.get(lid, set()):
                out.append({"kind": "result", "layer": lid, "what": k, "is": s["is"]})
    for p in kept["pins"]:
        if not key_of(p["what"], layers):
            out.append({"kind": "pin", "layer": "", "what": p["what"], "is": p["to"]})
    for v in kept["vectors"]:
        if v["layer"] not in ids:
            out.append({"kind": "vectors", "layer": v["layer"], "what": v["file"], "is": v["test"]})
    return out


def step(P):
    """(the state of step 14 of the test plan, its evidence). A proof is optional: a project without one is never behind."""
    S = [s for L in P["layers"] for s in L["statements"]]
    if not S:
        return "optional", ["none" if not P["layers"] else f"{' and '.join(L['name'] for L in P['layers'])} set up, with no statement"]
    c, bad = P["count"], gate(None, None, P)
    ev = [f"{len(S)} statement{'s' * (len(S) != 1)}: " + ", ".join(f"{c[k]} {w}" for k, w in (("proved", "proved"), ("stale", "proved before a change"), ("refuted", "with a counterexample"), ("undecided", "not decided"), ("hole", "with a hole"), ("written", "never run here")) if c[k]),
          ", ".join(dict.fromkeys(L["name"] for L in P["layers"] if L["statements"]))]
    models = [L for L in P["layers"] if L["speaks"] == "model" and L["statements"]]
    if models:
        loose = [L["id"] for L in models if L["ties"]["how"] == "none"]
        moved = sum(1 for L in models for p in L["ties"]["pins"] if p["state"] in ("changed", "gone"))
        ev.append(f"nothing ties {', '.join(loose)} to the contracts" if loose else f"{moved} function{'s' * (moved != 1)} changed since a model was compared with {'it' if moved == 1 else 'them'}" if moved
                  else "each model is tied to the functions it was written from")
        bad = bad[0] + bad[1] + loose
    else:
        bad = bad[0] + bad[1]
    return "done" if c["proved"] == len(S) and not bad else "partly", ev


def gate(project, index, P=None):
    """What is out of date or not written down, for a gate: (lines that must be put right, lines still to write or run). Both are
    empty for a project with no proof: a proof is optional."""
    P = P or run(index, project)
    out, todo = [], []
    for L in P["layers"]:
        for p in L["ties"]["pins"]:
            if p["state"] == "changed":
                out.append(f"OUT OF DATE  {p['what']}: `{p['to']}` changed since {p['by']} compared it with the model on {p['at']}. Read the model again, then: proofs.py --pin {p['what']} {p['to']} --by NAME")
            elif p["state"] == "gone":
                out.append(f"MISSING      {FILE}: a pin names the function `{p['to']}`, which the contracts do not have")
        for v in L["ties"]["vectors"]:
            if v["state"] in ("no file", "no test"):
                out.append(f"MISSING      {FILE}: the model `{L['id']}` is compared by " + (f"the file `{v['file']}`, which is not there" if v["state"] == "no file" else f"the test `{v['test']}`, which the tests do not have"))
            elif v["state"] == "differs":
                out.append(f"OUT OF DATE  {v['file']}: {VECTORS['differs']} (`{v['print']}`, in {L['home'] or 'the project folder'})")
            elif v["state"] in ("never", "old"):
                todo.append(f"RUN AGAIN    {v['file']}: {VECTORS[v['state']]}: proofs.py --run {L['id']}")
        for h in L["holes"]:
            if not h["named"]:
                todo.append(f"NOT WRITTEN  {h['file']}:{h['line']}: `{h['what']}`" + (f" in `{h['in']}`" if h["in"] else "") + f": {h['why']}, and no document says so")
        old = {}
        for s in L["statements"]:
            if s["state"] == "refuted" and s["result"]["fresh"]:
                todo.append(f"NOT PROVED   {s['file']}:{s['line']}: a run found a counterexample to `{s['name']}`. Either the code or the statement is wrong")
            if s.get("result") and not s["result"]["fresh"]:
                old.setdefault(s["file"], []).append(s["name"])
        for file, names in old.items():
            todo.append(f"RUN AGAIN    {file}: something changed since the recorded run of {_some(names)}: proofs.py --run {L['id']}" if L["command"]["from"] != "never" else
                        f"RUN AGAIN    {file}: something changed since the recorded run of {_some(names)}. Run it on the service again, and record what it says: proofs.py --record {L['id']}")
    for g in P["gone"]:
        out.append(f"OUT OF DATE  {FILE}: " + {"result": f"a result ({g['is']}) is recorded for `{g['what']}`, which is not there any more. If it was taken out on purpose: proofs.py --forget",
                                               "pin": f"a pin names `{g['what']}`, which is no layer, file or statement here. If it was taken out on purpose: proofs.py --forget",
                                               "vectors": f"`{g['what']}` is recorded for the model `{g['layer']}`, which is not here. If it was taken out on purpose: proofs.py --forget"}[g["kind"]])
    return out, todo


def _some(names, most=3):
    return ", ".join(f"`{x}`" for x in names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


def lines(P, most=200):
    """The report's section, in Markdown, with at most `most` statements of each layer."""
    if not P["layers"]:
        return ["The project has no proof. That is no fault: a proof is worth its cost for a rule that must hold for every number, or for every caller. `references/testing/proofs.md` of the skill says when.", ""]
    c, out = P["count"], []
    total = sum(c.values())
    out += [f"{total} statement{'s' * (total != 1)}: {counted(c)}.", "",
            "A proof covers the statement it proves and nothing else. It changes no answer of the audit checks and no CROPS level.", ""]
    for L in P["layers"]:
        out += [f"### {L['name']}" + (f", `{L['folder']}/`" if L["folder"] else ""), "",
                ("It speaks of the contract that ships. " if L["speaks"] == "code" else "It speaks of a model somebody wrote, not of the contract itself. ") + L["how"] + " " + L["leaves"], ""]
        out += [f"- {name}: {'yes' if st == 'yes' else 'no' if st == 'no' else 'open'}. {text}" for st, name, text in L["checks"]]
        for r in L["runs"]:
            out.append(f"- Run on {r['at']}: `{r['command']}` ({r['tool']}): {r['outcome']}" + (f" Recorded by {r['by']}: Forkproof did not see this run." if r.get("by") else ""))
        out += [f"- {b}" for b in L["bounds"][:20]] + [f"- {n}" for n in L["notes"][:20]] + [""]
        for s in L["statements"][:most]:
            where = f"`{s['file']}:{s['line']}`"
            out.append(f"- **{s['name']}** ({where}): {STATES[s['state']]}." + (f" {s['says']}" if s["says"] else "") + (f" {s['result']['note']}" if s.get("result", {}).get("note") else "")
                       + (f" The model was written from {_some(s['moved'])}, and the contract changed there since." if s.get("moved") else "")
                       + (" Something it rests on changed since that run." if s.get("result") and not s["result"]["fresh"] and s["state"] != "stale" else "")
                       + "".join(f" {b}" for b in s["bounds"]) + (f" It supposes {len(s['assumes'])} thing{'s' * (len(s['assumes']) != 1)}: " + " ".join(a["text"] for a in s["assumes"][:6]) if s["assumes"] else ""))
        if len(L["statements"]) > most:
            out.append(f"- and {len(L['statements']) - most} more statements: " + ("`review.py --report --only proofs` prints them." if most < 200 else "`proofs.py` lists them."))
        for h in L["holes"][:60]:
            out.append(f"- HOLE `{h['what']}` at `{h['file']}:{h['line']}`" + (f" in `{h['in']}`" if h["in"] else "") + f": {h['why']}" + (f" (named in `{h['named']}`)." if h["named"] else ". No document says so."))
        for p in L["ties"]["pins"]:
            if p["state"] != "project":
                out.append(f"- Pin `{p['what']}` to `{p['to']}`: " + {"same": f"unchanged since {p['by']} compared them on {p['at']}.", "changed": f"the function changed since {p['by']} compared them on {p['at']}. Read the model again.", "gone": "the contracts do not have this function."}[p["state"]])
        for v in L["ties"]["vectors"]:
            out.append(f"- The model's own answers are in `{v['file']}`, and the test `{v['test']}` runs them through the contract: {VECTORS[v['state']]}.")
        if L["ties"]["loose"]:
            out.append(f"- A pinned function calls these, and no pin holds them: {_some(L['ties']['loose'], 8)}.")
        out.append("")
    return out


def paths(project):
    """Every file a proof of the project is written in or set up by: what the page is made from, besides the contracts."""
    f = Files(project)
    return [p for p in f.paths if not p.endswith(".sol")]


def stamp(project):
    """The time of the last change of a file this part reads, besides the sources and the tests."""
    t = 0.0
    for folder, dirs, names in os.walk(project.root):
        dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".") and d not in project.libs and not d.startswith(("out-", "cache-"))]
        for n in names:
            if n.endswith(ENDS[1:]) or n in NAMES:
                try:
                    t = max(t, os.path.getmtime(os.path.join(folder, n)))
                except OSError:
                    pass
    for extra in (FILE, settings(project)["assumptions"], settings(project)["pins"]):
        try:
            t = max(t, os.path.getmtime(os.path.join(project.root, extra))) if extra else t
        except OSError:
            pass
    return t
