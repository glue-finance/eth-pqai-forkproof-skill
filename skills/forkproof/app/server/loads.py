"""What the tests load by name: the calls of `deployCode`, `getCode`, `readFile` and the like, and the names they are given.

An import is written in a file and the compiler follows it. A name handed to one of forge's cheatcodes is a text that the
test puts together, so it is read here from the source: which calls load something, and every value the name can have.
rests.py turns the names into files. Nothing here runs code or asks the compiler.

A file is first taken apart (`Text`): its code with no comment and no layout in it, the words of it, and, for the files
that need it, its functions and its variables (`Shape`). A word in a comment or in a string is no call. `Reading` then
follows the names through all the files of one test. It knows

  a text written out, texts put together with `string.concat` or `abi.encodePacked`, and `a ? b : c`;
  a constant and a state variable, in this contract, in another one or in a library, by everything that is assigned to it;
  a local variable and a list, by everything the function puts into it;
  an input of a function, by what every call of that function hands in: `deployCode` and `deployCodeTo` of forge-std are
      ordinary functions here, and so is a helper of the project that reads a file for its callers;
  what a function of the project gives back; the files `readDir` lists; `vm.projectRoot()`; an environment variable of
      forge itself with its default, because a run takes forge's variables away (`OWN`); and `FOUNDRY_OUT`, which a run sets itself.

A part it cannot follow is written `ANY`: any text. A name that is `ANY` from its beginning could be every file, and the
result then rests on everything a test can reach. That is the answer to every doubt: a call through a pointer or through
raw bytes, a list a helper may write into, code in assembly, an input the fuzzer chooses.

What it does not see. A text whose bytes are changed in place (`bytes(path)[3] = "x"`) keeps the value it was given.
A cheatcode reached through raw bytes that are put together while the test runs is not found. For both, and for a mistake of
this reader, a run compares what forge really loaded with what was read here (rests.py, `missed`).
"""
import bisect
import hashlib
import os
import re
import sys

ANY = None                                      # a part of a name that is known only while the test runs
TOP = frozenset([(ANY,)])                       # a name nothing is known of
EMPTY = frozenset([("",)])                      # a text nobody wrote anything into yet
ROOT = "\0"                                     # the project's folder, as `vm.projectRoot()` gives it
MOST = 4000                                     # more values than this for one name, and it is taken as unknown

# the environment variables a run takes away before it starts forge (runner.py, `settings`): one of them has its default
OWN = ("FOUNDRY_", "DAPP_", "FORGE_")
KEPT = re.compile(r"RPC|^FOUNDRY_(?:DIR|CONFIG|FUZZ_SEED)$|^FORGE_(?:SNAPSHOT|SUPPRESS)")

# what each cheatcode loads. "code": a contract the build made. "file": a file, or whether there is one. "folder": the names
# in a folder. "records": what `forge script` wrote. "all": anything
LOADS = {"getCode": "code", "getDeployedCode": "code", "deployCode": "code", "readFile": "file", "readFileBinary": "file", "readLine": "file",
         "loadAllocs": "file", "fsMetadata": "file", "readLink": "file", "exists": "file", "isFile": "file", "isDir": "file", "readDir": "folder",
         "ffi": "all", "tryFfi": "all", "getArtifactPathByCode": "all", "getArtifactPathByDeployedCode": "all", "eip712HashType": "type",
         "eip712HashStruct": "type", "getBroadcast": "records", "getBroadcasts": "records", "getDeployment": "records", "getDeployments": "records"}
SIGNED = ("getCode(string)", "getDeployedCode(string)", "deployCode(string)", "deployCode(string,bytes)", "deployCode(string,uint256)", "deployCode(string,bytes32)",
          "deployCode(string,bytes,uint256)", "deployCode(string,bytes,bytes32)", "deployCode(string,uint256,bytes32)", "deployCode(string,bytes,uint256,bytes32)",
          "readFile(string)", "readFileBinary(string)", "readLine(string)", "loadAllocs(string)", "fsMetadata(string)", "readLink(string)", "exists(string)",
          "isFile(string)", "isDir(string)", "readDir(string)", "readDir(string,uint64)", "readDir(string,uint64,bool)", "ffi(string[])", "tryFfi(string[])",
          "getArtifactPathByCode(bytes)", "getArtifactPathByDeployedCode(bytes)")
COMMON = {"exists", "isFile", "isDir", "getBroadcast", "getBroadcasts", "getDeployment", "getDeployments"}     # names a contract of a project may well have itself

# the words through which code can see the code of a contract, or an address made from it
SEES = {"codehash", "extcodehash", "extcodecopy", "codecopy", "datacopy", "creationCode", "runtimeCode", "create2", "computeCreate2Address", "hashInitCode",
        "getCode", "getDeployedCode", "deployCode", "getArtifactPathByCode", "getArtifactPathByDeployedCode", "lastCallGas", "lastFrameGas",
        "snapshotGasLastCall", "startSnapshotGas", "stopSnapshotGas", "stopAndReturnSnapshotGas", "dumpState", "getStateDiffJson"}

_END = "\n\r\x0b\x0c\x85\u2028\u2029"             # what ends a line for solc, and with it a `//` comment
_TEXT = r'"(?:[^"\\%s]|\\[\s\S])*"' % _END + r"|'(?:[^'\\%s]|\\[\s\S])*'" % _END
_APART = re.compile(r"(?P<doc>///[^%s]*(?:[\s%s]*///[^%s]*)*|/\*\*(?!/)[\s\S]*?\*/)|(?P<plain>//[^%s]*|/\*[\s\S]*?\*/)|(?P<text>%s)" % (_END, _END, _END, _END, _TEXT), re.A)
_READ = re.compile(r"forge-config|@solidity\b|@custom:")               # what forge, solc or a tool takes from a comment
_ISOLATED = re.compile(r"forge-config:\s*[\w.]*isolate\s*=\s*true")
_TIGHT = re.compile(r"(?<=[(){}\[\];,]) | (?=[(){}\[\];,])|(?<=[\w$]) (?![\w$])|(?<![\w$]) (?=[\w$])", re.A)
_WORD = re.compile(r"[A-Za-z_$][\w$]*", re.A)
_LEX = re.compile(r"(?:hex|unicode)?(?:%s)|[A-Za-z_$][\w$]*|\d[\w.]*|=>|==|!=|<=|>=|:=|[^\s]" % _TEXT, re.A)
_RAW = re.compile(r"\b0x0*([0-9a-fA-F]{8})(?:0{56})?\b")
_UP = re.compile(r"(?:^|/)\.\.(?:/|$)")
_WHERE = ("memory", "storage", "calldata")
_NAMED = re.compile(r"[A-Za-z_$][\w$]*\Z", re.A)
_ESCAPES = {"n": "\n", "r": "\r", "t": "\t", "\n": ""}
_BY_FORGE = ("test", "invariant", "statefulFuzz", "table", "check", "prove")
_SIGNATURE = re.compile(r"([A-Za-z_$][\w$]*)\([\w\[\],.() ]*\)\Z", re.A)
_CAMPAIGN = re.compile(r"\bfunction (?:invariant|statefulFuzz)")
_HANDED = {"keccak256", "sha256", "require", "assert", "encode", "encodePacked", "encodeWithSelector", "encodeWithSignature", "encodeCall", "concat", "return", "if", "while"}


def _said(token):
    """What a string token says, or None for bytes written as hex."""
    if token.startswith("hex"):
        return None
    body = token[token.index(token[-1]) + 1:-1]
    return re.sub(r"\\(?:x([0-9a-fA-F]{2})|u([0-9a-fA-F]{4})|([\s\S]))", lambda m: chr(int(m.group(1) or m.group(2), 16)) if m.group(1) or m.group(2)
                  else _ESCAPES.get(m.group(3), m.group(3)), body) if "\\" in body else body


class Text:
    """One Solidity file as it is now: the hash of its bytes, the hash of its code alone, and the words in it.

    The hash of the code leaves out the comments and the layout. It keeps every string as it is written, every comment that
    forge or the compiler takes something from (`_READ`), and one space where taking it away could join two signs into one
    (`a - -b`). `numbered` also keeps the place of each documentation comment, without its words: see rests.py."""

    _known = {}

    @classmethod
    def of(cls, raw):
        """The file with these bytes: read once in this process, whatever its name and however often it is asked for."""
        key = hashlib.sha256(raw).hexdigest()
        got = cls._known.get(key)
        if got is None:
            if len(cls._known) > 6000:
                cls._known.clear()
            got = cls._known[key] = cls(raw, key)
        return got

    def __init__(self, raw, key):
        self.raw, self.text, self._shape = key, raw.decode("utf-8", "surrogateescape"), None
        self.isolated = self.up = self.asks = False
        code, numbered, run, at, words, signed = [], [], [], 0, set(), set()

        def close(*more):
            done = " ".join("".join(run).split())
            run.clear()
            words.update(_WORD.findall(done))
            self.asks = self.asks or "0x" in done and any(x.lower() in selectors() for x in _RAW.findall(done))
            numbered.append(_TIGHT.sub("", done))
            code.append(_TIGHT.sub("", " ".join(done.replace("\x01", " ").split())) if "\x01" in done else numbered[-1])
            code.extend(more)
            numbered.extend(more)

        for m in _APART.finditer(self.text):
            run.append(self.text[at:m.start()])
            at, said = m.end(), m.group(0)
            if m.group("text"):
                inner = _said(said) or ""
                self.up = self.up or ".." in inner and bool(_UP.search(inner)) and not re.search(r"\b(?:import|from)\s*$", run[-1])
                call = _SIGNATURE.match(inner)
                if call:
                    signed.add(call.group(1))
                close(said)
            elif _READ.search(said):
                self.isolated = self.isolated or bool(_ISOLATED.search(said))
                close("\x02" + " ".join(said.split()) + "\x02")
            else:
                run.append(" \x01 " if m.group("doc") else " ")
        run.append(self.text[at:])
        close()
        self.words, self.signed = frozenset(words), frozenset(signed)
        self.asks = self.asks or bool(signed & (LOADS.keys() - COMMON))
        self.code, self.numbered = (hashlib.sha256("".join(x).encode("utf-8", "surrogateescape")).hexdigest() for x in (code, numbered))
        code = " ".join(x for x in code if x[:1] not in ("'", '"', "\x02"))
        self.campaign = bool(_CAMPAIGN.search(code))
        self.declares = frozenset(re.findall(r"\b(?:contract|library|interface) ([\w$]+)", code))
        self.libraries = frozenset(re.findall(r"\blibrary ([\w$]+)", code))
        self.addressed = frozenset(re.findall(r"\baddress\(([\w$]+)\)", code))
        self.sees = bool(words & SEES) or bool(re.search(r"\.code\b(?!\.length\b)|[{,]salt:", code))

    @property
    def shape(self):
        if self._shape is None:
            self._shape = Shape(self)
        return self._shape

    def line(self, n):
        """The line the sign number `n` stands on."""
        blank = _APART.sub(lambda m: m.group(0) if m.group("text") else re.sub(r"[^\n]", " ", m.group(0)), self.text)
        for k, m in enumerate(_LEX.finditer(blank)):
            if k == n:
                return blank.count("\n", 0, m.start()) + 1
        return 0


_SELECTORS = set()


def selectors():
    """The first four bytes of a call of each cheatcode that loads something."""
    if not _SELECTORS:
        import keccak
        _SELECTORS.update(keccak.selector(s) for s in SIGNED)
    return _SELECTORS


class Fn:
    """One function, modifier or constructor, or what stands between a contract's name and its body: where its parts are."""

    def __init__(self, src, kind, name, box, start):
        self.src, self.kind, self.name, self.box, self.start, self.end = src, kind, name, box, start, start
        self.params, self.rets, self.body, self.open = [], [], None, False
        self.lib = box[1] if box and box[0] == "library" else None
        self._asm = None

    def asm(self):
        """The parts of its body written in assembly."""
        if self._asm is None:
            t, self._asm = self.src.t, []
            for i in self.src.places("assembly", *self.body) if self.body else []:
                j = i + 1
                while t[j] != "{" and j < self.end:
                    j = self.src.close.get(j, j) + 1
                self._asm.append((i, self.src.close.get(j, self.end)))
        return self._asm


class Shape:
    """The code of one file as signs, with its contracts, its functions and its variables. It reads what the compiler
    accepted: it reports nothing about a file that does not compile."""

    def __init__(self, text):
        blank = _APART.sub(lambda m: m.group(0) if m.group("text") else " ", text.text)
        self.text, self.t = text, list(map(sys.intern, _LEX.findall(blank))) + [""] * 4
        self.close, self.at, stack = {}, {}, []
        for i, w in enumerate(self.t):
            if w in ("(", "[", "{"):
                stack.append(i)
            elif w in (")", "]", "}") and stack:
                self.close[stack.pop()] = i
            elif w and (w[0].isalpha() or w[0] in "_$"):
                self.at.setdefault(w, []).append(i)
        self.boxes, self.values, self.fns, self.skips = {}, {}, [], []
        self._scan(0, len(self.t) - 4, None)
        self.fns.sort(key=lambda f: f.start)
        self.starts = [f.start for f in self.fns]

    def places(self, word, lo=0, hi=None):
        got = self.at.get(word, [])
        return got[bisect.bisect_left(got, lo):bisect.bisect_left(got, len(self.t) if hi is None else hi)]

    def fn_at(self, i):
        k = bisect.bisect_right(self.starts, i) - 1
        return self.fns[k] if k >= 0 and i <= self.fns[k].end else None

    def stop(self, i, hi):
        """Where the expression that begins at `i` ends."""
        while i < hi and self.t[i] not in (";", ",", ")", "]", "}"):
            i = self.close.get(i, i) + 1
        return min(i, hi)

    def split(self, a, b, sign=","):
        """The parts between two places, cut at a sign that stands in no bracket of its own."""
        out, i, k = [], a, a
        while i < b:
            if self.t[i] == sign:
                out.append((k, i))
                k = i + 1
            i = self.close.get(i, i) + 1
        return out + [(k, b)] if b > k or out else out

    def args(self, i):
        """The arguments of a call whose bracket opens at `i`: [(from, to)], or {name: (from, to)} for `f({a: 1})`."""
        end = self.close.get(i, i)
        if self.t[i + 1] == "{" and self.close.get(i + 1) == end - 1:
            return {self.t[a]: (a + 2, b) for a, b in self.split(i + 2, end - 1) if self.t[a + 1] == ":"}
        return self.split(i + 1, end)

    def around(self, i):
        """The bracket a place stands in."""
        depth = 0
        while i > 0:
            i -= 1
            if self.t[i] in (")", "]", "}"):
                depth += 1
            elif self.t[i] in ("(", "[", "{"):
                if not depth:
                    return i
                depth -= 1
        return 0

    def _scan(self, i, end, box):
        t, close = self.t, self.close
        while i < end:
            w = t[i]
            if w == "abstract":
                i += 1
            elif box is None and w in ("contract", "library", "interface") and _NAMED.match(t[i + 1]):
                j = i + 2
                while t[j] != "{" and j < end:
                    j = close.get(j, j) + 1
                here = (w, t[i + 1])
                self.boxes[t[i + 1]] = w
                head = Fn(self, "header", t[i + 1], here, i)
                head.end = j - 1
                self.fns.append(head)
                self._scan(j + 1, close.get(j, end), here)
                i = close.get(j, end) + 1
            elif w in ("modifier", "constructor", "fallback", "receive") or w == "function" and t[i + 1] != "(":
                i = self._function(i, end, box)
            elif w in ("struct", "enum"):
                i = close.get(i + 2, i + 2) + 1
            else:
                j, eq = i, None
                while j < end and t[j] != ";":
                    eq = j if eq is None and t[j] == "=" else eq
                    j = close.get(j, j) + 1
                if w in ("import", "using", "pragma", "event", "error", "type"):
                    self.skips.append((i, j))
                    if w == "import":
                        for k in self.places("as", i, j):
                            self.boxes[t[k + 1]] = "library"
                elif j > i:
                    kind = t[i:(eq or j)]
                    self.values.setdefault(t[(eq or j) - 1], []).append(("constant" in kind, "[" in kind or "mapping" in kind, (eq + 1, j) if eq else None, "string" in kind))
                i = j + 1

    def _function(self, i, end, box):
        t, close = self.t, self.close
        w = t[i]
        f = Fn(self, w, t[i + 1] if w in ("function", "modifier") else w, box, i)
        j = i + (2 if w in ("function", "modifier") else 1)
        if t[j] == "(":
            f.params = self._inputs(j)
            j = close.get(j, j) + 1
        while j < end and t[j] not in ("{", ";"):
            f.open = f.open or t[j] in ("public", "external")
            if t[j] == "returns":
                f.rets = self._inputs(j + 1)
                j += 1
            j = close.get(j, j) + 1
        if t[j] == "{":
            f.body = (j + 1, close.get(j, end))
        f.end = close.get(j, j)
        self.fns.append(f)
        return f.end + 1

    def _inputs(self, i):
        """[(name or "", is it a list, is it text)] of the inputs, or of what is given back, in one bracket."""
        out = []
        for a, b in self.split(i + 1, self.close.get(i, i)):
            last = self.t[b - 1]
            out.append((last if b - a > 1 and _NAMED.match(last) and last not in _WHERE and self.t[b - 2] != "." else "", "[" in self.t[a:b], self.t[a] in ("string", "bytes")))
        return out


class Entries(frozenset):
    """The files a `readDir` listed: the names of the folders it was asked for."""


def _join(values):
    """The values of texts put together, one after the other."""
    out = {()}
    for v in values:
        if isinstance(v, Entries):
            return TOP
        new = set()
        for a in out:
            for b in v:
                if a and b and (a[-1] is ANY and b[0] is ANY):
                    new.add(a + b[1:])
                elif a and b and a[-1] is not ANY and b[0] is not ANY:
                    new.add(a[:-1] + (a[-1] + b[0],) + b[1:])
                else:
                    new.add(a + b)
        if len(new) > MOST:
            return TOP
        out = new
    return frozenset(out)


def _either(values):
    """One of several values."""
    values = [v for v in values if v]
    kinds = {isinstance(v, Entries) for v in values}
    if len(kinds) > 1:
        return TOP
    out = frozenset().union(*values)
    return TOP if len(out) > MOST or (ANY,) in out else Entries(out) if kinds == {True} else out


def _key(given):
    """A name for the inputs of one call, the same for the same inputs."""
    return tuple((k, isinstance(v, Entries), tuple(sorted(v, key=repr))) for k, v in sorted(given.items(), key=lambda x: x[0]))


def from_forge(path):
    """Is a file one of forge's own test library? What it can do is known by the names of its functions."""
    return bool(re.search(r"(?:^|/)(?:forge-std|ds-test)[\w.@-]*/", path))


class Reading:
    """What the files of one test load by name, all of them read together. `files` is {path: Text}; `env` answers whether
    the project's own `.env` file can set a variable; `given` holds the variables a run sets itself, which no file can change."""

    def __init__(self, files, env=lambda name: False, given=None):
        self.files, self.env = files, env
        self.set_by_run = {frozenset([(k,)]): frozenset([(v,)]) for k, v in (given or {}).items()}
        self.memo, self.having_ = {}, {}
        self.campaigns = any(x.campaign for x in files.values())
        self.signed = frozenset().union(*(x.signed for x in files.values()))
        self.sets = any("setEnv" in x.words for p, x in files.items() if not from_forge(p))         # a test gives a variable another value itself
        self.by_name = any({"deployCode", "deployCodeTo", "getCode", "creationCode"} & x.words for p, x in files.items() if not from_forge(p))

    def having(self, word):
        """The files that have a word in their code."""
        if word not in self.having_:
            self.having_[word] = [x.shape for x in self.files.values() if word in x.words]
        return self.having_[word]

    def once(self, key, make):
        """A value that is worked out once. One that is asked for while it is worked out goes round in a circle: unknown."""
        if key not in self.memo:
            self.memo[key] = TOP
            self.memo[key] = make()
        return self.memo[key]

    def loads(self):
        """[(what is loaded, the values of its name, the file, the token)] of every call that loads something."""
        out = []
        for path, x in self.files.items():
            if x.asks:
                out.append(("all", TOP, path, 0))               # the cheatcode's own bytes, or its signature as a text
            for name in sorted(LOADS.keys() & x.words):
                src = x.shape
                for i in src.places(name):
                    got = self._load(src, name, i)
                    if got is not None:
                        out.append((LOADS[name], got, path, i))
        return out

    def _load(self, src, name, i):
        """The values of the name one use of a cheatcode is given, or None when this is no use of the cheatcode."""
        t = src.t
        if t[i - 1] in ("function", "error", "event", "modifier") or any(a <= i <= b for a, b in src.skips):
            return None
        j = src.close.get(i + 1, i) + 1 if t[i + 1] == "{" else i + 1
        if t[i - 1] != ".":
            # a function of the project or of a library with this name: what it loads is found in its own body
            return None if name in COMMON or self._written(name) or t[j] != "(" else TOP
        if self._box(t[i - 2]) and self._written(name):
            return None
        if name in COMMON and not self._cheats(src, i):
            return None
        if t[j] != "(":
            return TOP                                          # handed on, or its selector taken
        args, fn = src.args(j), src.fn_at(i)
        if isinstance(args, dict) or not args:
            return TOP
        # one call of the function at a time: two inputs of one call belong together (`path(file, name)`)
        calls = self._calls(fn, 0) if fn and fn.params else None
        return _either([self.value(src, *args[0], fn, given) for given in calls or [{}]])

    def _written(self, name, args=None):
        """The functions with this name that have a body."""
        return [f for src in self.having(name) for f in src.fns if f.name == name and f.kind == "function" and f.body and (args is None or len(f.params) == args)]

    def _box(self, word):
        return word in ("this", "super") or any(word in src.boxes for src in self.having(word))

    def _cheats(self, src, i):
        """Is a name that a contract may have too asked of forge: of a variable that is used for another cheatcode, or of
        the address of the cheatcodes itself?"""
        who = src.t[i - 2]
        if who == ")":
            o = next((k for k, c in src.close.items() if c == i - 2), 0)
            return src.t[o - 1] in ("Vm", "VmSafe") or any(w in ("VM_ADDRESS", "HEVM_ADDRESS") or "hevm cheat code" in w or w.lower().startswith("0x7109709ecfa9") for w in src.t[o:i])
        known = {"prank", "startPrank", "expectRevert", "expectEmit", "warp", "roll", "deal", "etch", "store", "assume", "projectRoot"} | (LOADS.keys() - COMMON)
        if who.lower() in ("vm", "hevm", "cheats", "vmsafe", "cheatcodes"):
            return True
        for x in self.having(who):
            for k in x.places(who):
                if x.t[k + 1] == "." and x.t[k + 2] in known:
                    return True
                if x.t[k + 1] == "=" and any("hevm cheat code" in w or w.lower().startswith("0x7109709ecfa9") for w in x.t[k:x.stop(k + 2, len(x.t))]):
                    return True
        args = src.args(i + 1)
        return bool(args) and not isinstance(args, dict) and any(w[:1] in ("'", '"') for w in src.t[args[0][0]:args[0][1]])

    # ── the value of an expression ──
    def value(self, src, a, b, fn, given, deep=0):
        """Every value the expression between two places can have. `given` holds the inputs of `fn` for one call of it."""
        t, close, deep = src.t, src.close, deep + 1
        while a < b and t[a] == "(" and close.get(a) == b - 1:
            a, b = a + 1, b - 1
        if a >= b or deep > 40:
            return TOP
        again = lambda x: self.value(src, x[0], x[1], fn, given, deep)
        cut = src.split(a, b, "?")
        if len(cut) > 1:
            sides = src.split(cut[1][0], b, ":")
            return _either([again(x) for x in sides]) if len(sides) == 2 and len(cut) == 2 else TOP
        if all(w[-1:] in ("'", '"') for w in t[a:b]):
            said = [_said(w) for w in t[a:b]]
            return TOP if None in said else frozenset([("".join(said),)])
        if t[a] == "[":
            return _either([again(x) for x in src.split(a + 1, b - 1)]) if close.get(a) == b - 1 else TOP
        w = t[a]
        if w in ("string", "bytes") and t[a + 1] == "(":
            end, got = close[a + 1] + 1, again((a + 2, close[a + 1]))
        elif w in ("string", "bytes", "abi") and t[a + 1] == "." and t[a + 2] in ("concat", "encodePacked") and t[a + 3] == "(":
            end, got = close[a + 3] + 1, _join([again(x) for x in src.split(a + 4, close[a + 3])])
        elif w == "type" and t[a + 1] == "(" and t[a + 3:a + 6] == [")", ".", "name"]:
            end, got = a + 6, frozenset([(t[a + 2],)])
        elif w == "new":
            return (EMPTY if t[a + 1] in ("string", "bytes") else frozenset()) if "[" in t[a:b] and t[b - 1] == ")" else TOP
        elif _NAMED.match(w):
            path, end = [w], a + 1
            while t[end] == "." and end + 1 < b and _NAMED.match(t[end + 1]) and (len(path) < 2 or t[end + 2] == "("):
                path.append(t[end + 1])
                end += 2
            if t[end] == "(" and end < b:
                got, end = self._call(src, path, end, fn, given, deep), close.get(end, b) + 1
            elif len(path) == 1:
                got = self._name(src, w, fn, given, deep)
            else:
                got = self._global(path[1], deep) if len(path) == 2 and self._box(w) else TOP
        else:
            return TOP
        while end < b:
            if t[end] == "[" and end in close:
                end = close[end] + 1
            elif t[end] == "." and t[end + 1] == "path" and isinstance(got, Entries) and t[end - 1] == "]":
                got, end = _join([frozenset(got), frozenset([("/", ANY)])]), end + 2
            else:
                return TOP
        return got

    def _call(self, src, path, at, fn, given, deep):
        """What a call gives back. `at` is where its bracket opens."""
        name, args = path[-1], src.args(at)
        if isinstance(args, dict):
            return TOP
        hand = lambda k: self.value(src, args[k][0], args[k][1], fn, given, deep)
        if len(path) > 1 and not self._box(path[-2]):
            if name == "projectRoot":
                return frozenset([(ROOT,)])
            if name == "readDir" and args:
                return Entries(hand(0))
            if name in ("envOr", "envString") and args and not self.sets and hand(0) in self.set_by_run:
                return self.set_by_run[hand(0)]
            if name == "envOr" and len(args) == 2:
                asked = hand(0)
                word = next(iter(asked))[0] if len(asked) == 1 else ANY
                if word is not ANY and len(next(iter(asked))) == 1 and word.startswith(OWN) and not KEPT.search(word) and not self.sets and not self.env(word):
                    return hand(1)
            return TOP
        got = [f for f in self._written(name, len(args)) if self._means(src, at - 1, f, len(args))]
        if not got:
            return TOP
        return _either([self._gives(f, {p: hand(k) for k, (p, _, _) in enumerate(f.params) if p}, deep) for f in got])

    def _gives(self, f, given, deep):
        """What a function gives back for these inputs."""
        if len(f.rets) != 1 or f.asm():
            return TOP
        src, (lo, hi) = f.src, f.body

        def make():
            out, named, end, i = [], f.rets[0][0], lo, lo
            for i in src.places("return", lo, hi):
                end = src.stop(i + 1, hi)
                out.append(self.value(src, i + 1, end, f, given, deep) if end > i + 1 else self._name(src, named, f, given, deep) if named else TOP)
            if named:
                out.append(self._name(src, named, f, given, deep))
            elif f.rets[0][2] and not (end == hi - 1 and src.around(i) == lo - 1):
                out.append(EMPTY)                               # it can end with no `return`
            return _either(out)
        return self.once(("gives", id(src), f.start, _key(given)), make)

    def _name(self, src, name, fn, given, deep):
        """The values of a variable, an input or a constant, as it is seen from inside a function."""
        if fn is None:
            return self._global(name, deep)
        nth = next((k for k, (p, _, _) in enumerate(fn.params) if p == name), None)
        ret = next((many for p, many, _ in fn.rets if p == name), None)
        declared = [i for i in src.places(name, *fn.body) if src.t[i - 1] in _WHERE] if fn.body else []
        if nth is None and ret is None and not declared:
            return self._global(name, deep)

        def make():
            many = fn.params[nth][1] if nth is not None else ret if ret is not None else any("]" == src.t[i - 2] for i in declared)
            out = [given[name] if name in given else self._input(fn, nth, deep)] if nth is not None else []
            wrote = self._writes(src, fn, name, many, given, deep) if fn.body else []
            if ret is not None and any(text for p, _, text in fn.rets if p == name) and not self._filled(src, fn.body[0] - 1, name, fn.body[0], fn.body[1]):
                out.append(EMPTY)
            return TOP if wrote is None else _either(out + wrote)
        return self.once(("name", id(src), fn.start, name, _key(given)), make)

    def _writes(self, src, fn, name, many, given, deep):
        """Every value a function's body puts into a variable, or None when one of them cannot be followed. `many` says that
        the variable is a list: another name for it, or a helper it is handed to, can then write into it."""
        t, close, out = src.t, src.close, []
        lo, hi = fn.body
        for i in src.places(name, lo, hi):
            p, n = t[i - 1], t[i + 1]
            if p == "." or n == ":" and p in ("{", ","):
                continue
            if any(a <= i <= b for a, b in fn.asm()):
                if many and t[i - 2:i] == ["mstore", "("] and n == ",":
                    continue                                    # the length of the list is cut: it holds nothing new
                return None
            if n == "=":
                out.append(self.value(src, i + 2, src.stop(i + 2, hi), fn, given, deep))
                continue
            if p in _WHERE:
                if n == ";":
                    k = i - 2
                    while t[k] == "]":
                        k = src.around(k) - 1
                    if t[k] in ("string", "bytes") and not self._filled(src, src.around(i), name, i + 1, hi):
                        out.append(EMPTY)
                    continue
                return None                                     # one of several values a call gives back
            j = i + 1
            while t[j] == "[":
                j = close.get(j, j) + 1
            if j > i + 1 and t[j] == "=":
                out.append(self.value(src, j + 1, src.stop(j + 1, hi), fn, given, deep))
            elif t[j] == "." and t[j + 1] == "push":
                if j > i + 1:
                    return None
                out += [self.value(src, a, b, fn, given, deep) for a, b in src.args(j + 2)]
            elif t[j] == ".":
                if many and t[j + 2] == "=":
                    return None                                 # a field of one of its members
            elif j == i + 1 and n in (",", ")", ";", "]", "}", ":"):
                o = src.around(i)
                if t[o] == "(" and t[close.get(o, o) + 1] == "=":
                    return None                                 # one of several variables a call fills
                if many and p != "return" and not (t[o] == "(" and p in ("(", ",") and self._only_reads(src, o, i, deep)):
                    return None
        return out

    @staticmethod
    def _filled(src, block, name, lo, hi):
        """Is the first thing done with a variable, in the block it belongs to, to give it a value?"""
        at = src.places(name, lo, hi)
        return bool(at) and src.t[at[0] + 1] == "=" and src.around(at[0]) == block

    def _only_reads(self, src, o, i, deep):
        """Is a list that is handed to the call at `o` only read there? A contract that is called gets a copy."""
        t, name = src.t, src.t[o - 1]
        if name in _HANDED or t[o - 2] in ("emit", "revert", "new"):
            return True
        if not _NAMED.match(name) or deep > 30:
            return False
        if t[o - 2] == "." and not self._box(t[o - 3]) and not self._written(name):
            return True
        nth = sum(1 for a, b in src.split(o + 1, src.close.get(o, o)) if b <= i)
        size = len(src.split(o + 1, src.close.get(o, o)))
        found = [(f, nth + len(f.params) - size) for f in self._written(name) if len(f.params) in (size, size + 1)]
        if not found:
            return False
        for f, k in found:
            p = f.params[k][0]
            wrote = self.once(("reads", id(f.src), f.start, k), lambda: self._writes(f.src, f, p, True, {}, deep + 1)) if p else []
            if wrote is None or wrote:
                return False
        return True

    def _global(self, name, deep):
        """The values of a constant or of a state variable, wherever a file of the test declares one with this name."""
        def make():
            found = [(src, v) for src in self.having(name) for v in src.values.get(name, [])]
            if not found:
                return TOP
            out, changes, many = [], any(not v[0] for _, v in found), any(v[1] for _, v in found)
            for src, (_, _, at, text) in found:
                if at:
                    out.append(self.value(src, at[0], at[1], None, {}, deep))
                elif text:
                    out.append(EMPTY)
            for src in self.having(name) if changes else []:
                for f in src.fns:
                    if f.body and src.places(name, *f.body) and name not in [x[0] for x in f.params + f.rets] \
                            and not any(src.t[i - 1] in _WHERE for i in src.places(name, *f.body)):
                        wrote = self._writes(src, f, name, many, {}, deep)
                        if wrote is None:
                            return TOP
                        out += wrote
            return _either(out)
        return self.once(("global", name), make)

    def _input(self, f, k, deep):
        """The values every call of a function hands in as its input number `k`."""
        calls = self._calls(f, deep)
        return TOP if calls is None else _either([c.get(f.params[k][0], TOP) for c in calls])

    def _calls(self, f, deep):
        """The inputs of each call of a function: [{name: values}], or None when a call of it cannot be followed."""
        got = self.once(("calls", id(f.src), f.start), lambda: self._find_calls(f, deep))
        return None if got is TOP else got

    def _means(self, src, i, f, size):
        """Can the name at `i`, called with so many arguments, be this function? A function of a library is called inside its
        library, with the library's name before it, or on its first input (`path.read()`); one of a contract is never called
        from a library by its bare name, and only an open one from another contract."""
        t, here = src.t, src.fn_at(i)
        if t[i - 1] != ".":
            box = here.box if here else None
            return size == len(f.params) and (f.box is None or f.kind != "function" or (box == f.box and src is f.src if f.lib else not (box and box[0] == "library")))
        who = t[i - 2]
        if self._box(who):
            return size == len(f.params) and (not f.lib or t[i - 3] == "." or who == f.lib or not any(who in x.text.declares for x in self.having(who)))
        if f.lib or f.box is None:
            return size == len(f.params) - 1
        return size == len(f.params) and (f.open or f.kind != "function")

    def _handed_on(self, src, i, f):
        """Can a word that is no call be this function, handed on as a value or asked for its selector? It is not where it is
        the name of something else: a variable of the function it stands in, a field, or, for a function of a library, a word
        outside the library with no library's name before it."""
        t = src.t
        if t[i + 1] == ":" and t[i - 1] in ("{", ","):
            return False
        if t[i - 1] == ".":
            return self._box(t[i - 2]) or f.open and f.lib is None
        here = src.fn_at(i)
        if here is None or here.kind == "header":
            return False                                        # a field of a struct
        declared = [k for k in src.places(f.name, here.start, here.end) if t[k + 1] in ("=", ";", ",", ")") and (t[k - 1] in _WHERE + ("]",) or
                    _NAMED.match(t[k - 1]) and t[k - 1] not in ("return", "delete", "emit", "new", "else", "case", "do"))]
        return not declared and (f.lib is None or here.src is f.src and here.box == f.box)

    def _find_calls(self, f, deep):
        called = f.box[1] if f.kind == "constructor" and f.box else f.name
        if f.kind not in ("function", "modifier", "constructor"):
            return None
        if f.kind == "function" and f.open and f.lib is None and (self.campaigns or f.name.startswith(_BY_FORGE)):
            return None                                         # forge chooses its inputs
        if called in self.signed or f.kind == "constructor" and self.by_name:
            return None                                         # called by its signature, written as a text, or created with inputs that are bytes
        out = []
        for src in self.having(called):
            t = src.t
            for i in src.places(called):
                p, j = t[i - 1], i + 1
                if p in ("function", "modifier", "contract", "library", "interface", "event", "error", "struct", "enum") or any(a <= i <= b for a, b in src.skips):
                    continue
                if t[j] == "{" and (f.kind == "function" or p == "new"):
                    j = src.close.get(j, j) + 1                 # `f{value: 1}(...)`
                if t[j] != "(":
                    if f.kind == "function" and self._handed_on(src, i, f):
                        return None                             # handed on without being called
                    continue
                args, names, caller = src.args(j), [x[0] for x in f.params], src.fn_at(i)
                if isinstance(args, dict):
                    if set(args) != set(names):
                        continue
                    at = [args[n] for n in names]
                elif not self._means(src, i, f, len(args)):
                    continue
                elif len(args) == len(names):
                    at = args
                else:
                    at = [(i - 2, i - 1) if t[i - 3] not in (".", ")") and t[i - 2] not in (")", "]") else (0, 0)] + args      # `path.read()`, with `using ... for string`
                if caller is f and [t[a:b] for a, b in at] == [[n] for n in names]:
                    continue                                    # it calls itself with what it was given
                out.append({n: self.value(src, a, b, caller, {}, deep) for n, (a, b) in zip(names, at) if n})
        return out
