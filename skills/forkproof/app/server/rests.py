"""What a kept result of a test contract rests on, and whether that is what it was when the tests ran.

seen.py keeps what each test contract did in a run. That is worth something only while nothing it rests on changed, so each
test contract is kept under a hash of it. A hash that takes in too much makes a person run an hour of tests again for a
word in a README; one that takes in too little shows a result of code that is gone. Where the two pull apart, the second
is the one that is never accepted. A result rests on

  the test's own file, every file it imports, and what these import;
  what these files load by name (loads.py). `deployCode("App.sol:App")` rests on every file of the project named App.sol that
      declares App, with ITS imports, and what those load; an artifact read as a file on the contract's files as text; a file
      that is read, or asked for, on its bytes or on its being absent; a list of a folder on the names in it;
  a name that is put together while the test runs, when its beginning names a folder: every file of that folder. The unknown
      rest is taken for a name inside the folder, unless a text in the test's files climbs out of one (`../`);
  a name nothing is known of: everything a test can reach by name (`_everything`). `where` says which line it is;
  `foundry.toml`, `remappings.txt`, and a file `foundry.toml` extends.

Everything a test can reach is what forge lets it read: the folders of `fs_permissions` in the default profile, and forge's own
build folder when the profile names none. A test can also bring a list of its own, in a comment (`forge-config:`): forge takes that one
in the place of the first, and here both count. The build folder stands for every source file it is built from. When a list
cannot be read for certain, or gives the project's whole folder, everything is every Solidity file the build knows and every file of the
folders of the contracts, the tests and the scripts. A name of a contract that cannot be followed is every contract, whatever
the list says: forge has no list for those.

A comment changes no result, and neither does the layout: a Solidity file counts by its code (loads.py, `Text`). The
exceptions are the places where a comment can be seen:

  a file a test reads as text counts by its bytes;
  a comment forge or the compiler takes something from is part of the code: `forge-config`, `@solidity`, `@custom:`;
  the metadata hash. Unless the build configuration says `bytecode_hash = "none"` or `cbor_metadata = false`, the compiler
      writes a hash of the sources, comments included, at the end of each contract's code. Nothing a test does with the contract depends on it,
      but for code that looks at code: a code hash, creation code, an address made with a salt, the address of a
      linked library, the gas of a creation sent as a transaction of its own. So with that hash in the code, the comments count for every test whose files have
      one of those words (`SEES`), and forge-std's own files are known by the names of their functions;
  the numbers of the compiler. Under `via_ir` each documentation comment is numbered like a piece of code, and the numbers take part in
      how the code is laid out: one that is added or taken away can move a size by some bytes. Its place counts there, its words do not.

A `.env` file is never opened, because it holds secrets: where there is one, every variable a test asks for is unknown but
`FOUNDRY_OUT`, the build folder, which a run sets itself (runner.py, `_configured`) and no file can change then. A test
that reads the file itself rests on its size and on the time of its last change.

What the hash does not hold: the version of forge, the variables of the shell, the answers of a live chain, and under `via_ir` the other
files of the same build, which can move a size by some bytes in the same way. After a change of one of those, run everything again (`--all`).

The reading of the names is checked by the run itself. forge's trace has every load it made, with the name; when one of them is not
among what was read here (`missed`), the result is kept with that name, and rests on everything as well.

The hash begins with the number of the formula. A result kept by version 1.4.0 or earlier has a hash of the formula before
(`Before`), which took in whole files, comments included, and everything as soon as one of the words was in a file.
It is worked out the old way too: when it is still the same, the result is of today, and it is written down under the new hash.
"""
import hashlib
import os
import re

import loads

FORMULA = "2:"
TEXT, NAMES = "text", "names"                   # how a file counts when it is not by its code: by its bytes; a folder, by the names in it
CODE_FILES = (".sol", ".vy", ".vyi", ".yul")
NOT_READ = {".DS_Store", ".git", "node_modules"}
SECRET = re.compile(r"\.env(?:\..*)?\Z", re.I)      # a file that is never opened
_WHOLE = re.compile(r"\"(?:[^\"\\\n]|\\.)*\"|'[^'\n]*'|#[^\n]*")
_VIA_IR = re.compile(r"(?m)^\s*(?:[\w.-]+\.)?via_ir\s*=\s*true|[{,]\s*via_ir\s*=\s*true")
_RULE = re.compile(r"\{([^{}]*)\}")
_INLINE = re.compile(r"forge-config:[^\n]*?\bfs_permissions\s*=\s*([^\n]*)")


def _sha(data):
    return hashlib.sha256(data.encode("utf-8", "surrogateescape") if isinstance(data, str) else data).hexdigest()


def _secret(at):
    """Is a path a `.env` file, under its own name or behind a link?"""
    return any(SECRET.match(os.path.basename(x)) for x in (at, os.path.realpath(at)))


def settled(toml):
    """A build configuration without its comments and its empty lines. A text of several lines keeps the whole file as it is."""
    if '"""' in toml or "'''" in toml:
        return toml
    bare = _WHOLE.sub(lambda m: "" if m.group(0)[0] == "#" else m.group(0), toml)
    return "\n".join(l.strip() for l in bare.split("\n") if l.strip())


def readable(toml, out):
    """The folders and files forge lets a test read, as the default profile names them, or None when that cannot be read for
    certain. A run reduces every permission but none to reading (runner.py, `tame`), so what may be written counts too."""
    bare, section, rows = settled(toml), "", None
    if re.search(r"(?m)^extends\s*=|\"\"\"|\'\'\'", bare) or os.path.isfile(os.path.expanduser("~/.foundry/foundry.toml")):
        return None                                             # a second file may add to the list
    for line in bare.split("\n"):
        if rows is None and line.startswith("["):
            section = re.sub(r"\s", "", line)
        if rows is None and "fs_permissions" in line:
            m = re.match(r"fs_permissions\s*=", line)
            if m and section == "[profile.default]":
                rows, line = [], line[m.end():]
            elif not m or not section.startswith("[profile."):
                return None
        if rows is not None:
            rows.append(line)
            plain = _WHOLE.sub("", " ".join(rows))
            if plain.count("[") <= plain.count("]"):
                break
    got = [("read", out)] if rows is None else rules(" ".join(rows).strip())
    return None if got is None else [path for access, path in got if access not in ("none", "false")]


def rules(text):
    """[(access, path)] of a list of permissions as the build configuration writes it, or None when it cannot be read for certain."""
    got = []
    if not re.fullmatch(r"\[\s*(?:\{[^{}]*\}\s*,?\s*)*\]", text):
        return None
    for m in _RULE.finditer(text):
        said = {k: v or w or x for k, v, w, x in re.findall(r"([\w-]+)\s*=\s*(?:\"([^\"\\]*)\"|'([^']*)'|(true|false))", m.group(1))}
        if set(said) != {"access", "path"} or _WHOLE.sub("", m.group(1)).count("=") != 2:
            return None
        got.append((said["access"], said["path"]))
    return got


def inline(text):
    """The permissions a Solidity file gives its own tests, in a comment forge reads: [(access, path)], with None in the place of a list that
    cannot be read for certain."""
    if "fs_permissions" not in text:
        return []
    return [x for m in _INLINE.finditer(text) for x in (rules(re.sub(r"\s*\*/.*$", "", m.group(1)).strip()) or [None])]


class Rests:
    """What each test contract's result rests on, for the files as they are now. `of` gives the hash for a test file."""

    def __init__(self, project, index):
        self.project, self.imports = project, index.get("imports") or {}
        self.root, self.real = project.root, os.path.realpath(project.root)
        self.kept, self.bytes, self.trees, self.reach, self.named, self.old = {}, {}, {}, {}, {}, None
        self.lists = {}                                         # {a Solidity file: the permissions it gives its own tests}
        toml = self._raw("foundry.toml") or b""
        toml = toml.decode("utf-8", "surrogateescape")
        self.out = self._place(project.profile.get("out") or project.out) or "out"
        self.cache = self._place(project.profile.get("cache_path") or "cache") or "cache"
        self.numbered = bool(_VIA_IR.search(toml))
        self.plain = project.profile.get("bytecode_hash") == "none" or project.profile.get("cbor_metadata") == "false"      # no hash of the sources in the code
        self.one_by_one = project.profile.get("isolate") != "false"         # each call of a test may be a transaction of its own
        self.allowed = readable(toml, self.out) if project.kind == "foundry" else None
        # the project may keep its contracts, and its tests, in several folders
        self.folders = list(dict.fromkeys(project.src_folders + project.test_folders + [project.profile.get("script") or "script"]))
        self.settings = {("foundry.toml", ""): _sha(settled(toml)), ("remappings.txt", ""): self._bytes("remappings.txt")}
        for name in re.findall(r"[\"']([^\"']+)[\"']", project.profile.get("extends") or ""):
            self.settings[(name, "")] = self._bytes(name)

    # ── the files ──
    def _raw(self, path):
        """The bytes of a file, or None when it is not there. Of a `.env` file, under its own name or behind a link, only its size
        and the time of its last change: it is not opened."""
        at = os.path.join(self.root, path)
        try:
            if _secret(at):
                said = os.stat(at)
                return f"not opened: {said.st_size} {said.st_mtime_ns}".encode()
            with open(at, "rb") as fh:
                return fh.read()
        except OSError:
            return None

    def _text(self, path):
        """A Solidity file, taken apart, or None when it is not there."""
        if path not in self.kept:
            raw = self._raw(path)
            self.kept[path] = loads.Text.of(raw) if raw is not None else None
            self.bytes[path] = self.kept[path].raw if raw is not None else "absent"
        return self.kept[path]

    def _bytes(self, path):
        """The hash of a file's bytes, or "absent"."""
        if path not in self.bytes:
            raw = self._raw(path)
            self.bytes[path] = _sha(raw) if raw is not None else "absent"
        return self.bytes[path]

    def _place(self, path):
        """A path as a test writes it, from the project's root and with no `.` or `..` in it. "" is the root itself. One that lies
        outside the project stays whole."""
        if path[:1] == loads.ROOT:
            path = path[1:].lstrip("/")
        elif path[:1] == "/":
            for root in (self.root, self.real):
                if path == root or path.startswith(root + "/"):
                    path = path[len(root):]
                    break
            else:
                return os.path.normpath(path)
        path = os.path.normpath(path.strip("/") or ".").replace(os.sep, "/")
        return "" if path == "." else path

    def _tree(self, folder):
        """Every file under a folder, from the project's root, in order, without what the build writes. Hidden files are files too."""
        if folder not in self.trees:
            found = []
            for at, dirs, names in os.walk(os.path.join(self.root, folder)):
                dirs[:] = sorted(d for d in dirs if d not in NOT_READ)
                found += [os.path.join(at, n) for n in names if n not in NOT_READ]
            found = [(os.path.relpath(p, self.root) if not os.path.isabs(folder) else p).replace(os.sep, "/") for p in found]
            self.trees[folder] = sorted(p for p in found if not self._in_build(p))
        return self.trees[folder]

    def _build(self):
        """Every source file the build can know: what the compiler read, and every code file of the project's own folders."""
        if "build" not in self.reach:
            self.reach["build"] = sorted(set(self.imports) | {p for f in self.folders for p in self._tree(f) if p.endswith(CODE_FILES)})
        return self.reach["build"]

    def _with_imports(self, paths):
        """Files with everything they import, and whether the compiler read all of them: of one it did not read the imports are unknown."""
        seen, stack, sure = set(), list(paths), True
        while stack:
            x = stack.pop()
            if x not in seen:
                seen.add(x)
                sure = sure and x in self.imports
                stack.extend(self.imports.get(x, ()))
        return seen, sure

    # ── from a name to files ──
    def _contracts(self, name):
        """The files forge could take for the name of a contract: `File.sol`, `File.sol:Name`, `folder/File.sol:Name`, `Name`,
        each with or without a version. Every file that fits counts: which one forge takes, or that it refuses two, depends on all."""
        if name in self.named:
            return self.named[name]
        first, _, rest = name.partition(":")
        want = first if "." not in first else next((x for x in rest.split(":")[:1] if x and "." not in x), "")
        ends = [] if "." not in first else [x for x in first.split("/") if x not in ("", ".")]
        self.named[name] = [p for p in self._build() if (not ends or p.split("/")[-len(ends):] == ends)
                            and (not want or not p.endswith(".sol") or want in getattr(self._text(p), "declares", ()))]
        return self.named[name]

    def _built_from(self, path):
        """The source files an artifact is built from, by its path in the build folder: `out/File.sol/Name.json`. A path that names no
        source file (the folder itself, a record of the build) stands for all of them."""
        name = next((x for x in path.split("/") if x.endswith(CODE_FILES)), None)
        if ("built", name) not in self.named:
            self.named["built", name] = [p for p in self._build() if name is None or p.rsplit("/", 1)[-1] == name]
        return self.named["built", name]

    def _in_build(self, path):
        return any(path == x or path.startswith(x + "/") for x in (self.out, self.cache + "/solidity-files-cache.json"))

    class _Found:
        """What one test file rests on while it is worked out: files that count by their code, files and folders that count by
        their bytes and names, and the lines whose name could not be followed."""

        def __init__(self):
            self.code, self.items, self.lost, self.any_code = set(), set(), [], False

    def _read_text(self, got, path):
        """A test reads the file, or lists or asks for the folder, at a path that is known."""
        if self._in_build(path):
            files, _ = self._with_imports(self._built_from(path))
            got.items.update((p, TEXT) for p in files)
        elif os.path.isdir(os.path.join(self.root, path)):
            self._read_folder(got, path)
        elif path:
            got.items.add((path, TEXT))

    def _read_folder(self, got, folder):
        got.items.add((folder, NAMES))
        got.items.update((p, TEXT) for p in self._tree(folder))
        if (self.out + "/").startswith(folder + "/"):
            self._read_text(got, self.out)

    def brings(self, file):
        """The permissions a test file gives its own tests, and the files it imports: `inline`, with the file each stands in."""
        if (file, "brings") not in self.reach:
            mine = sorted(p for p in self._with_imports([file])[0] if p.endswith(".sol"))
            for p in mine:
                if p not in self.lists:
                    self.lists[p] = inline((self._raw(p) or b"").decode("utf-8", "surrogateescape"))
            self.reach[file, "brings"] = [(p, x) for p in mine for x in self.lists[p]]
        return self.reach[file, "brings"]

    def writes(self, file):
        """The file in which a test lets itself write files, or "". No setting of a run takes that away: forge puts it above all of them."""
        return next((p for p, x in self.brings(file) if x is None or x[0] not in ("read", "none", "false")), "")

    def _everything(self, file):
        """Everything a test of this file can read by a name nothing is known of, as items."""
        more = [x for _, x in self.brings(file)]
        mine, unread = tuple(sorted({self._place(x[1]) for x in more if x and x[0] not in ("none", "false")})), None in more
        if ("text", mine, unread) not in self.reach:
            got, own, far = self._Found(), [self._place(p) for p in self.allowed or []], lambda p: p == "" or p.startswith(("/", ".."))
            if self.allowed is None or unread or any(far(p) for p in own + list(mine)):
                self._read_text(got, self.out)
                for folder in self.folders:
                    self._read_folder(got, folder)
                own = [p for p in mine if not far(p)]
            for p in dict.fromkeys(own + list(mine)):
                if not far(p):
                    self._read_text(got, p)
            self.reach["text", mine, unread] = got.items
        return self.reach["text", mine, unread]

    def _follow(self, got, what, values, place, climbs):
        """Add the files that the values of one name stand for."""
        if what == "records":
            return self._read_folder(got, self._place(self.project.profile.get("broadcast") or "broadcast"))
        lose = lambda: got.lost.append(place)
        if what == "all":
            got.any_code = True
            return lose()
        for v in values:
            begins, whole = v[0] if v and v[0] is not loads.ANY else "", len(v) == 1 and v[0] is not loads.ANY
            if what == "type":
                if not (whole and "(" in begins):               # a name of a type: forge looks it up in the project's bindings
                    got.any_code = True
                    lose()
            elif what == "code" and not (whole and begins.endswith(".json")):
                if whole:
                    got.code.update(self._contracts(begins))
                elif begins.startswith(self.out + "/") and v[-1] is not loads.ANY and v[-1].endswith(".json") and self._built_from(begins) != self._build():
                    got.code.update(self._built_from(begins))
                else:
                    got.any_code = True
                    lose()
            elif whole:
                path = self._place(begins)
                if what == "code" and self._in_build(path):
                    got.code.update(self._built_from(path))     # its code alone, whatever else the artifact holds
                elif what == "folder" and not path:
                    lose()                                      # the project's whole folder
                elif what == "folder" and not self._in_build(path):
                    got.items.add((path, NAMES))
                elif begins:
                    self._read_text(got, path)
            else:
                folder = self._place(begins[:begins.rindex("/")]) if "/" in begins[1:] or begins[:1] == "/" else ""
                if not folder or self._in_build(folder) and self._built_from(folder) == self._build() or climbs or any(x is not loads.ANY and "/.." in "/" + x for x in v[1:]):
                    if what == "code":
                        got.any_code = True
                    lose()
                else:
                    self._read_text(got, folder)

    def _find(self, file):
        """What a test file rests on: ({(path, how): hash}, the lines that could not be followed)."""
        got, had = self._Found(), None
        mine, _ = self._with_imports([file])
        while had != len(mine):
            had = len(mine)
            files = {p: self._text(p) for p in sorted(mine) if p.endswith(".sol")}
            files = {p: x for p, x in files.items() if x is not None}
            got = self._Found()
            climbs = any(x.up for p, x in files.items() if not loads.from_forge(p))
            for what, values, path, i in loads.Reading(files, self._in_env, {"FOUNDRY_OUT": self.out}).loads():
                self._follow(got, what, values, (path, i), climbs)
            more, sure = self._with_imports(got.code)
            if not sure:
                got.any_code = True                             # a contract the compiler did not read here: its imports are unknown
            mine |= more
        if got.any_code:
            mine |= set(self._build())
        if got.lost or got.any_code:
            got.items |= self._everything(file)
        by_text = {p for p, how in got.items if how == TEXT}
        bare = self.plain or not got.any_code and not self._sees(files)
        out = {}
        for p in mine - by_text:
            x = self._text(p) if p.endswith(".sol") else None
            out[(p, "")] = (x.numbered if self.numbered else x.code) if x is not None and bare else self._bytes(p)
        for p, how in got.items:
            out[(p, how)] = self._hash(p, how)
        return out, got.lost

    def _sees(self, files):
        """Can one of these files see the code of a contract, and in it the hash of the sources?"""
        libraries = frozenset().union(*(x.libraries for x in files.values()))
        return any(x.sees or x.isolated or self.one_by_one and "gasleft" in x.words or libraries & x.addressed for p, x in files.items() if not loads.from_forge(p))

    def _in_env(self, name):
        """Can the project's own `.env` file, which forge reads, set a variable? Every one, when there is such a file, a link or
        a pipe with that name included. A folder with that name sets nothing."""
        at = os.path.join(self.root, ".env")
        return os.path.lexists(at) and not os.path.isdir(at)

    # ── the answers ──
    def items(self, file, more=()):
        """{(path, how): hash} of everything the results of a test file rest on. `more`: the loads a run showed that were not
        read here, [[cheatcode, name]]. One of them, and the results rest on everything, and on what it loaded."""
        key = (file, repr(more or ()))
        if key not in self.reach:
            if more:
                out, got = dict(self.items(file)), self._Found()
                got.items |= self._everything(file)
                for cheat, name in more:
                    self._follow(got, loads.LOADS.get(cheat, "all"), [(name,)], None, False)
                files, _ = self._with_imports(set(self._build()) | got.code)
                out.update({(p, ""): self._bytes(p) for p in files})
                out.update({(p, how): self._hash(p, how) for p, how in got.items})
            else:
                out, self.reach[file, "lost"] = self._find(file)
                out.update(self.settings)
            self.reach[key] = out
        return self.reach[key]

    def _hash(self, path, how):
        return _sha("\n".join(self._tree(path))) if how == NAMES else self._bytes(path)

    def of(self, file, more=()):
        """The hash for a test file, or "" when the compiler did not read it (the tests do not compile)."""
        if file not in self.imports:
            return ""
        key = (file, repr(more or ()), "hash")
        if key not in self.reach:
            self.reach[key] = FORMULA + _sha("\n".join(f"{p}\t{how}\t{h}" for (p, how), h in sorted(self.items(file, more).items())))[:20]
        return self.reach[key]

    def short(self, file, more=()):
        """What a result rests on, as it is kept beside it: [(path, how, the first eight signs of the hash)]."""
        return tuple((p, how, h[:8]) for (p, how), h in sorted(self.items(file, more).items())) if file in self.imports else ()

    def where(self, file):
        """The lines of a test file, or of what it imports, that load something by a name that could not be followed: ["path:line"].
        Not empty means that the results rest on everything."""
        if file not in self.imports:
            return []
        self.items(file)
        return [f"{p}:{self._text(p).line(i)}" for p, i in sorted(set(self.reach[file, "lost"]))]

    def current(self, file, kept):
        """Is a kept result of a test contract of today? One with a hash of the formula before is worked out that way."""
        said = (kept or {}).get("hash")
        if not isinstance(said, str) or not said or file not in self.imports:
            return False
        if said.startswith(FORMULA):
            return said == self.of(file, kept.get("more"))
        self.old = self.old or Before(self.project, self.imports)
        return said == self.old.of(file)

    def why(self, file, kept):
        """Why a kept result is out of date, in a few words. "" when it is of today."""
        if not kept:
            return "never run"
        if file not in self.imports:
            return "the compiler did not read its file"
        if self.current(file, kept):
            return ""
        was = kept.get("rests")
        if not was:
            return "a file it rests on changed; its result was kept by an earlier version, which did not write down which files those were"
        now = {k: h[:8] for k, h in self.items(file, kept.get("more")).items()}
        was = {(p, how): h for p, how, h in was}
        changed = [k for k in sorted(now) if k in was and was[k] != now[k]]
        new, gone = sorted(k for k in now if k not in was), sorted(k for k in was if k not in now)
        some = {p for p, _ in changed + new + gone}
        first = next((x for x in (changed or [None]) if x is None or x[1] != NAMES), changed[0] if changed else None)
        if first:
            says = f"the files in `{first[0]}/` are others" if first[1] == NAMES else f"`{first[0]}` " + ("is there now" if was[first] == "absent" else "is gone" if now[first] == "absent" else "changed (a test reads it, or what is built from it, as text)" if first[1] == TEXT and first[0].endswith(CODE_FILES) else "changed")
        elif new:
            says = f"it rests on `{new[0][0]}` too"
        elif gone:
            says = f"it rests on `{gone[0][0]}` no more"
        else:
            says = "what it rests on is counted in another way"
        return says + (f", and {len(some) - 1} more" if len(some) > 1 else "")

    def missed(self, file, loaded):
        """What a run was seen loading, [(cheatcode, name)], and is not among what was read here: [[cheatcode, name]], with
        every path from the project's root. See the top of this file."""
        if file not in self.imports or not loaded:
            return []
        have, out = self.items(file), []
        texts, codes = {p for p, how in have if how == TEXT}, {p for p, how in have if how != NAMES}
        for cheat, name in sorted(loaded):
            what, got = loads.LOADS[cheat], self._Found()
            if what in ("file", "folder"):
                name = self._place(name)
            self._follow(got, what, [(name,)], None, False)
            if got.any_code or got.lost or not got.code <= codes or not {p for p, how in got.items if how == TEXT} <= texts or not {k for k in got.items if k[1] == NAMES} <= set(have):
                out.append([cheat, name])
        return out

    def one_transaction(self, file):
        """Do all the calls of one of its tests run in one transaction? Only where the build configuration writes
        `isolate = false`, which is what the run follows, and no comment of the test's files turns it on. Forge's own default
        differs between its releases, and the traces do not say which it was."""
        if self.project.profile.get("isolate") != "false" or file not in self.imports:
            return False
        files, _ = self._with_imports([file])
        return not any(getattr(self._text(p), "isolated", False) for p in files if self.project.in_test(p))


class Before:
    """The hash as version 1.4.0 and the ones before it made it, byte for byte. Nothing here is ever improved: it is there to
    recognise the results those versions kept. They knew one folder of contracts and one of tests, the first of each."""

    LOADS = re.compile(r"\b(deployCode|deployCodeTo|getCode|getDeployedCode|readFile|readFileBinary|readLine|readDir|parseJson\w*|parseToml\w*|readUint|loadAllocs|ffi|tryFfi|projectRoot)\b")
    SKIP = {"node_modules", "lib", "out", "cache", "artifacts", "broadcast", ".git", "dependencies", "typechain", "typechain-types", "coverage", "audit-poc"}

    def __init__(self, project, imports):
        self.project, self.imports, self.shas, self.texts, self.closures = project, imports, {}, {}, {}
        h = hashlib.sha256(b"3\n")
        for name in ("foundry.toml", "remappings.txt"):
            h.update(f"{name}={self._sha(name)}\n".encode())
        self.settings, self.whole = h.hexdigest(), None

    def _sha(self, path):
        if path not in self.shas:
            at = path if os.path.isabs(path) else os.path.join(self.project.root, path)
            try:
                if _secret(at):
                    raise OSError                               # those versions opened it, this one does not: the result is then out of date
                with open(at, "rb") as fh:
                    raw = fh.read()
                self.shas[path] = hashlib.sha256(raw).hexdigest()
                self.texts[path] = self.project.in_test(path) and bool(self.LOADS.search(raw.decode("utf-8", "replace")))
            except OSError:
                self.shas[path], self.texts[path] = "", False
        return self.shas[path]

    def _everything(self):
        if self.whole is None:
            root, aside = self.project.root, tuple(self.project.helpers()["prefixes"])
            rel = lambda at, n: os.path.relpath(os.path.join(at, n), root).replace(os.sep, "/")
            paths = []
            for at, dirs, names in os.walk(os.path.join(root, self.project.src)):
                dirs[:] = [d for d in dirs if d not in self.SKIP and not d.startswith(".")]
                paths += [rel(at, n) for n in names if n.endswith(".sol")]
            paths = sorted(p for p in paths if not (aside and p.startswith(aside)))
            for at, dirs, names in os.walk(os.path.join(root, self.project.test)):
                dirs[:] = sorted(d for d in dirs if not d.startswith("."))
                paths += [rel(at, n) for n in sorted(names) if not n.endswith(".sol") and not n.startswith(".")]
            self.whole = hashlib.sha256("\n".join(f"{p}={self._sha(p)}" for p in paths).encode()).hexdigest()
        return self.whole

    def of(self, file):
        if file not in self.closures:
            seen, stack = set(), [file]
            while stack:
                x = stack.pop()
                if x not in seen:
                    seen.add(x)
                    stack.extend(self.imports.get(x, []))
            lines = [f"{p}={self._sha(p)}" for p in sorted(seen)]
            if any(self.texts.get(p) for p in seen):
                lines.append("everything=" + self._everything())
            self.closures[file] = hashlib.sha256("\n".join([self.settings] + lines).encode()).hexdigest()[:20]
        return self.closures[file]
