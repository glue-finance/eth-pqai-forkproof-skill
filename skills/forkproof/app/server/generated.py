"""A test file that a script writes into a project, and writes again when the code changed.

Such a file has three marks. The first line of the kind `// Written by forkproof <command>. Digest <16 signs>` says which script wrote it, and holds the
first signs of the hash of what it wrote: a file whose hash is another one was changed by a person, and is not written over. The two
parts between `OPEN` and `SHUT` are the person's: one after the import, one at the end of the contract. They are no part of the hash,
and they are kept word for word.

The kit a generated test stands on is copied beside it, or into the kit the project has. Nothing here knows a project by name.
"""
import hashlib
import os
import re

import features
import places
import repository
import rests
from places import ANY, ours

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(os.path.dirname(HERE))
KITS = os.path.join(SKILL, "assets", "project", "test", "kit")
OPEN = "// ── yours: what stands from here to the next line of this kind is kept when the file is written again ──"
SHUT = "// ── end of yours ──"
NOBODY = "0" * 16
STANDS = {"Absent.sol", "Arguments.sol"}          # the kit files that stand on Compiled.sol


class Sheet:
    """One kind of generated file. `name`: the contract of its kit, which is also the file's name; `command`: the script that writes it;
    `families`: the letters its test ids may have; `kits`: its kit files, the one with `name` last."""

    def __init__(self, name, command, families, kits):
        self.name, self.families, self.kits = name, families, kits
        self.mark = f"// Written by forkproof {command}. Digest "
        self.again = f"`npx forkproof {command} --write` (scripts/{command}.py of the skill)"

    # ── where it is ──
    def home(self, project):
        """(the generated file, the folder of its kit, why there). The file the project has already, when it has one: it may have been moved."""
        file = self.read(project)
        if file:
            m = re.search(r"import\s*\{\s*" + self.name + r"\s*\}\s*from\s*[\"'](\.[^\"']+)[\"']", file["text"])
            kit = os.path.normpath(os.path.join(os.path.dirname(file["path"]), os.path.dirname(m.group(1)))).replace(os.sep, "/") if m else None
            return file["path"], kit or self._kit_home(project, file["path"]), "the project has it there"
        top = next((d for d in project.src_folders if d not in ("", ".")), "")
        path, why = places.new(project, "unit", self.name, (top + "/" if top else "") + self.name + ".sol")
        if not path.endswith(".sol"):                           # every test of the project is in another language
            path, why = f"{(project.test_folders or ['test'])[0]}/{self.name}.t.sol", "the test is run by forge, whatever the other tests are written in"
        return path, self._kit_home(project, path), why

    @staticmethod
    def _kit_home(project, path):
        """Where the kit files go: into the kit of the project, or into a folder `kit` beside the tests."""
        return places.kit_at(project) or f"{(project.test_folders or [os.path.dirname(path) or 'test'])[0]}/kit"

    def kit(self, project, folder):
        """[(path, the text the skill has, the text that is there or None)] of the kit files."""
        out = []
        for name in self.kits:
            with open(os.path.join(KITS, name), encoding="utf-8") as fh:
                out.append((folder + "/" + name, fh.read(), project._read(os.path.join(project.root, folder, name))))
        return out

    def beside(self, project, folder):
        """The same rows for the kit files of the other generated tests that are there: they stand on `Compiled.sol` too, and one that is older than it
        would not compile."""
        out = []
        for name in sorted(STANDS - set(self.kits)):
            there = project._read(os.path.join(project.root, folder, name))
            if there is not None and f" * @title  {name[:-4]} - " in there:
                with open(os.path.join(KITS, name), encoding="utf-8") as fh:
                    out.append((folder + "/" + name, fh.read(), there))
        return out

    def same_kit(self, project, folder):
        return all((there or "").replace("\r\n", "\n") == text for _, text, there in self.kit(project, folder))

    def imports(self, path, folder):
        here = os.path.relpath(folder, os.path.dirname(path) or ".").replace(os.sep, "/")
        return f'import {{{self.name}}} from "{here if here.startswith(".") else "./" + here}/{self.name}.sol";'

    def family(self, project, index):
        """The letters of the ids: the first of `families` that no other test of the project uses."""
        used = {re.match(r"[A-Z]+", t["id"]).group(0) for t in index.get("tests", []) if t.get("id") and re.match(r"[A-Z]+\d", t["id"]) and self.mark not in (project._read(os.path.join(project.root, t["file"])) or "")}
        return next((f for f in self.families if f not in used), None)

    # ── what is in it ──
    def head(self, path, folder, hand, top):
        """The first lines, up to the person's first part and with it."""
        return ["// SPDX-License-Identifier: MIT", "pragma solidity >=0.8.1 <0.10.0;", "", self.imports(path, folder), "",
                f"{self.mark}{NOBODY}. {self.again} writes it again from the build; what stands",
                "// between two lines \"yours\" is kept, here and near the end. To change anything else, change the code of the app: the lists follow it.", "",
                OPEN, *(hand[0] if hand else top).split("\n"), SHUT, ""]

    @staticmethod
    def foot(hand, bottom):
        return ["    " + OPEN, *(hand[1] if hand else bottom).strip("\n").split("\n"), "    " + SHUT, "}", ""]

    def seal(self, lines):
        text = "\n".join(lines)
        return text.replace(self.mark + NOBODY, self.mark + self.digest(text), 1)

    def digest(self, text):
        """The first signs of the hash of what the script wrote: the file without the person's part and without the digest itself."""
        text = re.sub(re.escape(self.mark) + r"[0-9a-f]{16}", self.mark + NOBODY, parted(text)[0].replace("\r\n", "\n"), count=1)
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

    def read(self, project):
        """The generated file of this project: {"path", "text", "hand", "own": whether nobody changed what the script wrote}, or None."""
        for p in project.sources(project.test):
            text = project._read(os.path.join(project.root, p)) or ""
            m = re.search(re.escape(self.mark) + r"([0-9a-f]{16})", text)
            if m and re.search(r"\bis\s+" + self.name + r"\b", features.strip(text)):
                return {"path": p, "text": text, "hand": parted(text)[1], "own": m.group(1) == self.digest(text) and parted(text)[1] is not None}
        return None


RIGHTS = re.compile(r"(?m)^/// forge-config: default\.fs_permissions = (.*)$")


def given(project, index, flows):
    """[(path, access)]: the lists the project's own tests run under, for a generated test that runs some of them (`flows`) inside itself: the one
    `foundry.toml` gives every test, and the ones their own files bring."""
    if not flows:
        return []
    own = rests.Rests(project, index)
    return repository.granted(project)[0] + [(x[1], x[0]) for file in sorted({f.split(":", 1)[0] for f in flows}) for _, x in own.brings(file) if x]


def rights(project, folders, lists=()):
    """The line that lets the test read the build and the sources, and what the project's own tests read when it runs them (`given`). forge takes this
    list in the place of the one in `foundry.toml` for all that runs in the test, so without the second part they would read nothing. It is
    for reading only."""
    base = [(project.out, "read"), *((d, "read") for d in folders)]
    return may_read(base + [x for x in repository.lent(project, lists) if x[0] not in dict(base)])


def outgrown(project, text, folders, lists):
    """What the list a generated test brings lets it read, and the lists of today do not."""
    m = RIGHTS.search(text)
    return repository.wider([(path, access) for access, path in rests.rules(m.group(1)) or []] if m else [], [(project.out, "read"), *((d, "read") for d in folders), *lists])


def may_read(paths):
    """The comment above a contract that lets its tests, and no other, read these files and folders (a path, or a path with its access). forge takes this
    list in the place of the one in `foundry.toml`, which stays as it is."""
    rows = [x if isinstance(x, tuple) else (x, "read") for x in paths]
    return "/// forge-config: default.fs_permissions = [" + ", ".join(f'{{ access = "{access}", path = "{p}" }}' for p, access in rows) + "]"


def parted(text):
    """(the text without the person's two parts, the two parts), or (the text, None) when the lines around them are not all there."""
    rest, hand = "", []
    while OPEN in text:
        a, b = text.index(OPEN) + len(OPEN), text.find(SHUT, text.index(OPEN))
        if b < 0:
            break
        b = text.rfind("\n", 0, b) + 1
        hand.append(text[a:b].strip("\n"))
        rest, text = rest + text[:a] + "\n", text[b:]
    return rest + text, hand if len(hand) == 2 else None


def solid(lines):
    """The body of a function that answers these lines as one text."""
    if not lines:
        return ['        return "";']
    return ["        return", *[f'            "{x}\\n"' for x in lines[:-1]], f'            "{lines[-1]}\\n";']


def listing(name, lines, note, returns="string memory"):
    """A list of the file as a function."""
    return [f"    /// @dev {note}", f"    function {name}() internal pure override returns ({returns}) {{", *solid(lines), "    }", ""]


def listed(text, name):
    """The lines of one list of a generated file."""
    m = re.search(r"function " + re.escape(name) + r"\(\) [^{]*\{\s*return\s+((?:\"[^\"]*\"\s*)+);", text)
    return [x[:-2] if x.endswith("\\n") else x for x in re.findall(r"\"([^\"]*)\"", m.group(1)) if x] if m else []


def fold(sentences, width=108):
    """Sentences as lines of a comment."""
    out, line = [], ""
    for word in " ".join(sentences).split():
        if line and len(line) + 1 + len(word) > width:
            out.append(line)
            line = word
        else:
            line = (line + " " + word).strip()
    return out + [line]


def many(names):
    """Names as a person lists them."""
    return ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else "".join(names)


def some(names, most=12):
    """The first of these names, and how many follow."""
    return ", ".join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


def changed(old, new):
    """The lines that only one of the two texts has."""
    a, b = old.split("\n"), new.split("\n")
    sa, sb = set(a), set(b)
    return ["- " + x.strip() for x in a if x not in sb and not ANY.search(x)] + ["+ " + x.strip() for x in b if x not in sa and not ANY.search(x)]
