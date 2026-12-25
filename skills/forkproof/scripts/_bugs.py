"""The first bugs for mutate.py, read off the contracts: one small change of one line, of the kinds that real reports are about.

Each kind is one way a builder gets a line wrong. A change that nobody can observe, or that does not build, costs one run and
says so; what matters is the change that builds and that no test notices.
"""
import os
import re

from _common import read
import tests_list

KINDS = [("asked", "the number a step was given, where the code uses the number it gave back"), ("payee", "the caller, where the code names the address of the call"),
         ("guard", "a check is gone"), ("half", "one half of a check is gone"), ("lock", "a modifier is gone"), ("round", "one unit more after a division, or the other rounding"),
         ("step", "a step is skipped"), ("write", "a stored value is not written"), ("branch", "a condition is always true, or never"), ("edge", "a comparison is off by its boundary"),
         ("event", "an event says something else, or nothing")]
OPS = {"<": "<=", "<=": "<", ">": ">=", ">=": ">"}
FLIP = {"Up": "Down", "Down": "Up", "Ceil": "Floor", "Floor": "Ceil"}


def pieces(code, a, b):
    """The statements of code[a:b] as (start, end): each ends at its `;`, or before the `{` it opens."""
    out, depth, start, quote = [], 0, a, ""
    for i in range(a, b):
        c = code[i]
        if quote:
            quote = "" if c == quote and code[i - 1] != "\\" else quote
            continue
        if c in "\"'":
            quote = c
        depth += (c in "([") - (c in ")]")
        if depth == 0 and c in ";{}":
            if c == "{" and re.search(r"[\w)]\s*$", code[start:i]) and re.search(r"\.\w+\s*$|\bnew\s+\w+\s*$", code[start:i]):
                continue                                         # call options: `target.call{value: x}(...)`
            s = start + len(code[start:i]) - len(code[start:i].lstrip())
            if s < i:
                out.append((s, i + 1 if c == ";" else i))
            start = i + 1
    return out


def closing(text, at):
    """The place of the bracket that closes the one at `at`."""
    depth = 0
    for i in range(at, len(text)):
        depth += (text[i] in "([{") - (text[i] in ")]}")
        if depth == 0:
            return i
    return len(text) - 1


def split(text, sep):
    """`text` cut at every `sep` that stands outside brackets, as (start, end)."""
    out, depth, start, i = [], 0, 0, 0
    while i < len(text):
        depth += (text[i] in "([{") - (text[i] in ")]}")
        if depth == 0 and text.startswith(sep, i):
            out.append((start, i))
            i += len(sep)
            start = i
        else:
            i += 1
    return out + [(start, len(text))]


def trimmed(text, a, b):
    part = text[a:b]
    return a + len(part) - len(part.lstrip()), b - (len(part) - len(part.rstrip()))


def cond_of(st):
    """(start, end, what the condition guards) of the condition of a statement, or None."""
    m = re.match(r"(else\s+)?if\s*\(|while\s*\(|(require|assert)\s*\(", st)
    if not m:
        return None
    end = closing(st, m.end() - 1)
    if m.group(2):
        a, b = split(st[m.end():end], ",")[0]
        return (*trimmed(st, m.end() + a, m.end() + b), "require")
    return (*trimmed(st, m.end(), end), "revert" if re.match(r"\s*revert\b", st[end + 1:]) else "if")


def other_rounding(name, names):
    """The function that rounds the other way, or "": `mulDivUp` has `mulDivDown` beside it in one library and plain `mulDiv` in another."""
    m = re.fullmatch(r"(\w*?)(Up|Down|Ceil|Floor)", name)
    if not m:
        return next((name + up for up in ("Up", "Ceil", "RoundingUp") if name + up in names), "")
    return m.group(1) if m.group(1) in names and m.group(1) + FLIP[m.group(2)] not in names else m.group(1) + FLIP[m.group(2)]


def of_function(code, f, events, names=()):
    """Every change this module knows for one function, as (kind, start, end, new text, what)."""
    lines = code.split("\n")
    a = sum(len(x) + 1 for x in lines[:f["line"] - 1])
    b = a + sum(len(x) + 1 for x in lines[f["line"] - 1:f["endLine"]]) - 1
    body = code.find("{", a, b)
    if body < 0:
        return
    head = code[a:body]
    for name in f["modifiers"]:
        for m in re.finditer(rf"\b{re.escape(name.split('.')[-1])}\b(\s*\()?", head[head.find(")"):]):
            s = a + head.find(")") + m.start()
            e = closing(code, a + head.find(")") + m.end() - 1) + 1 if m.group(1) else a + head.find(")") + m.end()
            yield "lock", s, e, "", f"`{name}` is gone from it"
            break
    uints = [p[1] for p in f["params"] if p[0].startswith("uint") and p[1]]
    addresses = [p[1] for p in f["params"] if p[0] == "address" and p[1]]
    written = {w["line"] for w in f["writes"]}
    gave = {}                                                    # a value a step gave: the amount that was asked of it
    parts = pieces(code, body + 1, b)
    for n, (s, e) in enumerate(parts):
        st, line = code[s:e], code[:s].count("\n") + 1
        show = lambda x: "`" + re.sub(r"\s+", " ", x.strip()).rstrip(";") + "`"
        emit = re.match(r"emit\s+([\w.]+)\s*\(", st)
        cond = cond_of(st)
        guard = cond and (cond[2] in ("revert", "require") or (n + 1 < len(parts) and code[parts[n + 1][0]:].startswith("revert") and code[e:parts[n + 1][0]].strip() == "{"))
        if emit:
            yield "event", s, e, "", f"{emit.group(1)} is not announced"
            args = split(st[emit.end():closing(st, emit.end() - 1)], ",")
            for (x, y), (kind, name) in zip(args, events.get((emit.group(1).split(".")[-1], len(args)), [])):
                x, y = trimmed(st, emit.end() + x, emit.end() + y)
                new = f"({st[x:y]}) + 1" if re.match(r"u?int", kind) else "address(0xdead)" if kind == "address" else f"!({st[x:y]})" if kind == "bool" else ""
                if new:
                    yield "event", s + x, s + y, new, f"{emit.group(1)} says another `{name or kind}`"
            continue
        if cond and not st.startswith("for"):
            x, y, _ = cond
            text = st[x:y]
            if guard:
                if st.endswith(";"):
                    yield "guard", s, e, "", f"the check {show(text)} is gone"
                else:
                    yield "guard", s + x, s + y, "false", f"the check {show(text)} is gone"
            elif not st.startswith("while"):
                yield "branch", s + x, s + y, "true", f"{show(text)} counts as true every time"
                yield "branch", s + x, s + y, "false", f"{show(text)} counts as false every time"
            for sep in ("||", "&&"):
                cut = split(text, sep)
                if len(cut) > 1:
                    for i, (p, q) in enumerate(cut):
                        rest = f" {sep} ".join(text[u:v].strip() for j, (u, v) in enumerate(cut) if j != i)
                        yield "half", s + x, s + y, rest, f"the check {show(text)} lost {show(text[p:q])}"
                    break
            for m in re.finditer(r"(?<![<>=!-])(<=|>=|<|>)(?![<>=])", text):
                yield "edge", s + x + m.start(), s + x + m.end(), OPS[m.group(1)], f"{show(text)}: `{m.group(1)}` became `{OPS[m.group(1)]}`"
        elif st.endswith(";"):
            if line in written and re.match(r"(delete\s+|[\w.\[\]() ,]+?(\s*[-+*/|&]?=(?!=)|\+\+|--))", st) and not re.match(r"\w+(\s+(storage|memory))?\s+\w+\s*=", st):
                yield "write", s, e, "", f"{show(st)} is not written"
            elif re.match(r"[\w.]+\s*\((?s:.*)\)\s*;$", st) and not re.match(r"(return|revert|require|assert)\b", st):
                yield "step", s, e, "", f"{show(st)} is skipped"
        for m in re.finditer(r"\b\w*?(?:Up|Down|Ceil|Floor)\b|\b\w+(?=\s*\()", st):
            other = other_rounding(m.group(0), names)
            if other:
                yield "round", s + m.start(), s + m.end(), other, f"`{m.group(0)}` became `{other}`"
        for m in re.finditer(r"/\s*(\w[\w.]*(?:\([^()]*\))?|\([^()]*\))", st):
            yield "round", s + m.start(), s + m.end(), m.group(0) + " + 1", f"{show(st)}: one unit more after the division"
        if not guard:
            for q in addresses:
                if re.search(rf"\b{q}\b", st) and not re.match(rf"[\w.]+\s+{q}\b", st):
                    new = re.sub(rf"\b{q}\b", "msg.sender", st)
                    if re.search(r"\bmsg\.sender\s*=(?!=)", new):
                        continue
                    yield "payee", s, e, new, f"{show(st)} uses `msg.sender` in place of `{q}`"
        for v, p in gave.items():
            use = rf"(?<![\w.]){v}(?!\w)"
            if re.search(use, st) and not re.match(rf"(uint\d*\s+)?{v}\s*=", st):
                yield "asked", s, e, re.sub(use, p, st), f"{show(st)} uses `{p}` in place of `{v}`"
        m = re.match(r"(?:\(?\s*)?(?:uint\d*\s+)?(\w+)\s*=(?!=)\s*((?s:.*));$", st)
        if m and m.group(1) not in uints and f["mutability"] != "pure":
            p = next((p for p in uints if re.search(rf"\b{p}\b", m.group(2)) and "(" in m.group(2)), None)
            if p:
                gave[m.group(1)] = p


def propose(project, index, have, limit):
    """(new entries for audit/mutants.json, how many this module could write). `have` are the entries that exist."""
    events, found = {}, []
    for d in index["decls"].values():
        if d.get("kind") == "event":
            events.setdefault((d["name"], len(d["params"])), d["params"])
    texts = {}
    done = set()
    for m in have:
        text = texts.setdefault(m["file"], read(os.path.join(project.root, m["file"])) or "")
        done.add((m["file"], text.replace(m["find"], m["replace"], 1)))
    fns = [f for f in index["functions"].values() if f["where"] == "src" and f["contractKind"] != "interface" and f.get("implemented", True)]
    names = {f["name"] for f in fns}
    for f in sorted(fns, key=lambda f: (f["file"], f["line"])):
        text = texts.setdefault(f["file"], read(os.path.join(project.root, f["file"])) or "")
        code, per = tests_list.code_only(text), {}
        for kind, s, e, new, what in of_function(code, f, events, names):
            got = entry(text, code, s, e, new)
            if got and (f["file"], text.replace(got[0], got[1], 1)) not in done:
                done.add((f["file"], text.replace(got[0], got[1], 1)))
                per[kind] = per.get(kind, 0) + 1
                found.append(((per[kind] - 1, [k for k, _ in KINDS].index(kind)), {"file": f["file"], "find": got[0], "replace": got[1], "what": f"{f['short']}: {what}", "kind": kind}))
    found.sort(key=lambda x: x[0])                               # one of each kind for every function, then the second of each
    taken, n, out = {m["id"] for m in have}, 0, []
    for _, m in found[:limit]:
        n += 1
        while f"P{n}" in taken:
            n += 1
        out.append({"id": f"P{n}", **m})
    return out, len(found)


def entry(text, code, s, e, new):
    """(find, replace): the whole lines the change stands in, widened until they stand once in the file."""
    if len(code) != len(text):
        return None
    a, b = text.rfind("\n", 0, s) + 1, text.find("\n", e)
    b = len(text) if b < 0 else b
    changed = text[a:s] + new + text[e:b]
    for _ in range(12):
        if text.count(text[a:b]) == 1:
            return (text[a:b], changed) if changed != text[a:b] else None
        if b < len(text):
            c = text.find("\n", b + 1)
            c = len(text) if c < 0 else c
            changed += text[b:c]
            b = c
        if text.count(text[a:b]) != 1 and a > 0:
            c = text.rfind("\n", 0, a - 1) + 1
            changed = text[c:a] + changed
            a = c
    return None
