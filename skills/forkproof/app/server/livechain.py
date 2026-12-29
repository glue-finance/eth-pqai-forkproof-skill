"""Which tests run against a live chain when the file they stand in does not say it.

A suite often keeps the call that asks for a chain (`createSelectFork`) in a contract its tests inherit. So a test is followed:
from its own body, and from the `setUp` and the constructors that run before it, through the functions and modifiers they call,
in the contract that is run and in the ones it inherits. Inheriting that contract proves nothing: a test that never reaches the
call runs on an empty chain, and is not counted.

It reads text, so it says yes only for what it followed. A base it cannot place, or a call through a variable, is not followed.
"""
import os
import re

ASKS = re.compile(r"(?<!function )\b(?:createSelectFork|createFork|rollFork)\s*\(")       # a call: an interface that declares it asks for nothing
_HEAD = re.compile(r"\b(contract|library)\s+([A-Za-z_$][\w$]*)\s*(?:is\b([^{;]*))?\{")
_PART = re.compile(r"\b(?:(function|modifier)\s+([A-Za-z_$][\w$]*)|(constructor))\b")
_STEP = re.compile(r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|[{}();]")
_CALL = re.compile(r"(?:([A-Za-z_$][\w$]*)\s*\.\s*)?(?<![\w$])([A-Za-z_$][\w$]*)\s*(?:\{[^{}]*\}\s*)?\(")
_SELF = re.compile(r"\b[A-Za-z_$][\w$]*\s*\(\s*(?:payable\s*\(\s*address\s*\(\s*this\s*\)\s*\)|address\s*\(\s*this\s*\))\s*\)")       # `Base(address(this)).x()` calls itself
_GIVEN = re.compile(r"\bthis\s*\.\s*([A-Za-z_$][\w$]*)\s*\.\s*selector\b")                     # a function of its own, handed to a helper that runs it
_WORD = re.compile(r"(?<![\w$.])[A-Za-z_$][\w$]*")
_IMPORT = re.compile(r"\bimport\b[^;]*?[\"']([^\"']+)[\"']")


def _until(text, at, stop):
    """Where the first of these signs is, from `at` on, outside every bracket and every string. The text's end when there is none."""
    deep = 0
    for m in _STEP.finditer(text, at):
        c = m.group(0)
        if deep == 0 and c in stop:
            return m.start()
        deep += (c in "({") - (c in ")}") if len(c) == 1 else 0
    return len(text)


def _types(params):
    """The parameters of a function without their names: two functions with the same ones are the same function."""
    return ",".join(re.sub(r"\s+", " ", p).strip().split(" ")[0] for p in params.split(",")) if params.strip() else ""


def contracts(code):
    """[{"name", "bases", "parts": {(name, types): [(where, header, body)]}}] of a file whose comments are blanked."""
    out, at = [], 0
    while True:
        m = _HEAD.search(code, at)
        if not m:
            return out
        end = _until(code, m.end(), "}")
        bases = [w.split(".")[-1] for w in re.findall(r"(?:^|,)\s*([A-Za-z_$][\w$.]*)", re.sub(r"\((?:[^()]|\([^()]*\))*\)", "", m.group(3) or ""))]
        parts, p = {}, m.end()
        while True:
            f = _PART.search(code, p, end)
            if not f:
                break
            opens = _until(code, f.end(), "(;{")
            close = _until(code, opens + 1, ")") if code[opens:opens + 1] == "(" else opens - 1
            body = _until(code, close + 1, ";{")
            last = _until(code, body + 1, "}") if code[body:body + 1] == "{" else body
            name = f.group(2) or "constructor"
            parts.setdefault((name, _types(code[opens + 1:close]) if name != "constructor" else ""), []).append((f.start(), code[close + 1:body], _SELF.sub("this", code[body:last])))
            p = max(last, f.end())
        out.append({"name": m.group(2), "bases": bases, "parts": parts})
        at = max(end, m.end())


def found(files, text):
    """{file: {where a test function begins}} of the tests that reach the call. `files`: the test files; `text`: their code by path."""
    asks = {p for p in files if ASKS.search(text(p))}
    if not asks:
        return {}
    where, holds = {}, {}
    for p in files:
        for m in _HEAD.finditer(text(p)):
            where.setdefault(m.group(2), []).append(p)
            holds.setdefault(p, []).append(m.group(2))
    # only a file that names a contract of such a file, or of one that does, can hold a test that reaches it
    near, more = set(asks), set(asks)
    while more:
        names = {n for p in more for n in holds.get(p, ())}
        more = {p for p in files if p not in near and any(n in text(p) for n in names)}
        near |= more
    known, read = {}, {}

    def of(path):
        if path not in read:
            read[path] = {c["name"]: c for c in contracts(text(path))}
        return read[path]

    def place(name, path):
        """The file that declares a contract a file names: itself, the only one there is, or the only one whose file it imports."""
        there = where.get(name, [])
        if path in there or len(set(there)) < 2:
            return path if path in there else there[0] if there else None
        said = {os.path.basename(i) for i in _IMPORT.findall(text(path))}
        some = [p for p in set(there) if os.path.basename(p) in said]
        return some[0] if len(some) == 1 else None

    def order(name, path, seen=()):
        """The contract and the ones it inherits, the one whose word counts first."""
        key = (path, name)
        if key in seen:
            return []
        if key not in known:
            c, out = of(path).get(name), [key]
            for b in reversed(c["bases"] if c else []):
                at = place(b, path)
                for x in order(b, at, (*seen, key)) if at else []:
                    if x in out:
                        out.remove(x)                           # what two of them share comes after both
                    out.append(x)
            known[key] = out
        return known[key]

    def reaches(chain, name, start, seen):
        """Whether the function that answers to this name, looked for from `start` on, asks for a chain or calls one that does."""
        taken = set()
        for i in range(start, len(chain)):
            for (n, types), bodies in of(chain[i][0]).get(chain[i][1], {"parts": {}})["parts"].items():
                if n != name or types in taken:
                    continue
                taken.add(types)                                # the ones further on are overridden by it
                if (chain[0], i, n, types) in seen:
                    continue
                seen.add((chain[0], i, n, types))
                if any(follows(chain, i, head, body, seen) for _, head, body in bodies):
                    return True
        return False

    def follows(chain, i, head, body, seen):
        if ASKS.search(body):
            return True
        # its modifiers (`external`, `returns` and the like answer to nothing), and the functions it hands to a helper
        for name in [*_WORD.findall(head), *_GIVEN.findall(body)]:
            if reaches(chain, name, 0, seen):
                return True
        for m in _CALL.finditer(body):
            on, name = m.groups()
            if on in (None, "this"):
                if m.start() and body[m.start() - 1] == ".":
                    continue                                    # `a.b.c()`, on something this reader does not know
                if reaches(chain, name, 0, seen):
                    return True
            elif on == "super":
                if reaches(chain, name, i + 1, seen):
                    return True
            elif on in where:                                   # a library, or a contract it inherits by its name
                at = place(on, chain[i][0])
                own = (at, on) in chain
                if at and reaches(chain if own else order(on, at), name, chain.index((at, on)) if own else 0, seen):
                    return True
        return False

    out = {}
    for path in sorted(near):
        for name, c in of(path).items():
            tests = [(n, w) for (n, _), bodies in c["parts"].items() if n.startswith(("test", "invariant", "statefulFuzz")) for w, *_ in bodies]
            if not tests:
                continue
            chain = order(name, path)
            before = reaches(chain, "setUp", 0, set()) or any(reaches(chain, "constructor", k, set()) for k in range(len(chain)))
            for n, w in tests:
                if before or reaches(chain, n, 0, set()):
                    out.setdefault(path, set()).add(w)
    return out

