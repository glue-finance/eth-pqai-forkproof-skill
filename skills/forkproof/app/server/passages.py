"""Where the project's audit documents speak of each function, and the exact line of everything they define.

server/docs.py reads what the documents say; this module adds what a page needs to link both ways, and changes nothing of
what docs.py returns except two fields it adds to each reason:

  subject   the `##` heading of the document of reasons the entry stands under ("" when there is one group only)
  hash      a fingerprint of the entry's words, so that a mark on a reason says when the reason was reworded

  run(index, project, docs) -> {
    "list":   [{kind, doc, line, id, title}]            every passage that names at least one function
    "by":     {function id: [[place in the list, the sentence that names it]]}
    "places": {id: [document, line]}                    where `G-1`, `VI1`, `F-1`, `WHY-1` and every limitation is written
  }

A passage is one entry of the reasons, one paragraph, one point of a list or one row of a table. Two documents are left
out, because a page of their own shows them whole: the list of the tests and the gas figures.
"""
import hashlib
import os
import re

import docs

LEFT_OUT = ("testsList", "gasCosts")
CODE = re.compile(r"`([^`\n]+)`")
DOTTED = re.compile(r"(?<![\w./`])([A-Z]\w*\.[A-Za-z_]\w*)")
NAME = re.compile(r"^(?:([A-Za-z_]\w*)\.)?([A-Za-z_]\w*)(?:\(.*)?$", re.S)
ID_ROW = re.compile(r"^\|\s*`?((?:[A-Z][A-Za-z]{0,7})-?\d+[a-z]?)`?\s*(?:\||\s)")
ID_HEAD = re.compile(r"^#{2,4}\s+`?([A-Z][A-Za-z]{0,7}-\d+)`?\b")
SENTENCE = re.compile(r"(?<=[.!?:;])\s+(?=[A-Z`*\"(])")
MOST = 260              # the longest sentence shown before the reader opens the passage


def _text(project, rel):
    return docs._read(os.path.join(project.root, rel))


def audit_docs(project):
    """[(key, path)] of the audit documents whose passages are read: the ones of the standard, and every other document that
    lies beside them (not the audit firms' lists, which the Auditors page shows)."""
    out, seen = [], set()
    left = {project.doc(k) for k in LEFT_OUT}
    for key, _what in docs.EXPECTED + docs.OPTIONAL:
        rel = docs._path(project, key)
        if rel not in left and rel not in seen and "/external/" not in rel and os.path.isfile(os.path.join(project.root, rel)):
            seen.add(rel)
            out.append((key, rel))
    home = os.path.dirname(project.doc("security"))
    for rel in docs._markdown(project):
        if home and rel.startswith(home + "/") and rel not in seen and rel not in left and "/external/" not in rel:
            seen.add(rel)
            out.append(("other", rel))
    return out


def blocks(text):
    """The passages of a Markdown text: {line, title, id, text, head}. `head` marks a heading itself."""
    out, cur, fence, title, hid = [], None, False, "", ""
    table = False
    for i, line in enumerate(text.split("\n"), 1):
        s = line.strip()
        if s.startswith("```"):
            fence, cur = not fence, None
            continue
        if fence:
            continue
        if re.match(r"#{1,6} ", line):
            title, cur, table = line.lstrip("#").strip(), None, False
            m = ID_HEAD.match(line)
            if re.match(r"#{1,3} ", line) or m:
                hid = m.group(1) if m else ""
            out.append({"line": i, "title": title, "id": hid, "text": title, "head": True})
            continue
        if not s:
            cur, table = None, False
            continue
        if s.startswith("|"):
            if re.match(r"^\|\s*:?-{3,}", s):
                table = True
                continue
            if table:                               # a row; the header above the rule names nothing
                m = ID_ROW.match(s)
                out.append({"line": i, "title": title, "id": m.group(1) if m else hid, "text": s.strip("| "), "head": False, "row": True})
            cur = None
            continue
        if re.match(r"^(?:[-*+]|\d+[.)])\s", line) or cur is None:
            cur = {"line": i, "title": title, "id": hid, "text": s, "head": False}
            out.append(cur)
        else:
            cur["text"] += " " + s
    return out


def _plain(s):
    return re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s).replace("**", "").strip()


def _sentence(text, spot):
    """The sentence of `text` in which the character `spot` stands."""
    if " | " in text[:2000]:                        # a row of a table: the cell, with the first cell before it
        cells, at = [c.strip() for c in text.split(" | ")], 0
        first = cells[0]
        for c in text.split(" | "):
            if at <= spot < at + len(c) + 3:
                text = c.strip() if c.strip() == first or len(first) > 40 else f"{first}: {c.strip()}"
                break
            at += len(c) + 3
        return _cut(text)
    at = 0
    for part in SENTENCE.split(text):
        end = text.find(part, at) + len(part)
        if spot < end:
            return _cut(re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", part))
        at = end
    return _cut(text)


def _cut(s):
    s = _plain(s)
    return s if len(s) <= MOST else s[:MOST].rsplit(" ", 1)[0] + " ..."


class Finder:
    """The functions of the contracts a piece of text names."""

    def __init__(self, index):
        self.short, bare = {}, {}
        for f in index["functions"].values():
            if f["where"] != "src" or not f["name"]:
                continue
            self.short.setdefault(f["short"], []).append(f)
            if f["contractKind"] != "interface":
                bare.setdefault(f["name"], []).append(f)
        # a name without its contract stands for a function only when one contract has it
        self.bare = {n: fs for n, fs in bare.items() if len({f["contract"] for f in fs}) == 1 and len(n) > 3}

    def of(self, name, alone=False):
        m = NAME.match(name.strip())
        if not m:
            return []
        fs = self.short.get(f"{m.group(1)}.{m.group(2)}", []) if m.group(1) else [] if alone else self.bare.get(m.group(2), [])
        if m.group(1) and "(" in name and len(fs) > 1:              # one overload, when its types are written
            exact = [f for f in fs if f["key"] == re.sub(r"\s+", "", name)]
            fs = exact or fs
        return fs

    def named(self, text):
        """[(function id, where in the text)], each function once."""
        seen = {}
        for m in CODE.finditer(text):
            for f in self.of(m.group(1)):
                seen.setdefault(f["id"], m.start())
        for m in DOTTED.finditer(CODE.sub(lambda m: " " * len(m.group(0)), text)):
            for f in self.of(m.group(1), alone=True):
                seen.setdefault(f["id"], m.start())
        return list(seen.items())


def run(index, project, got):
    """The passages, and the two fields added to `got["why"]`."""
    finder, out, by, places = Finder(index), [], {}, {}

    def put(kind, rel, line, pid, title, found):
        if not found:
            return
        out.append({"kind": kind, "doc": rel, "line": line, "id": pid, "title": _plain(title)[:200]})
        for fid, say in found:
            by.setdefault(str(fid), []).append([len(out) - 1, say])

    why_doc = project.doc("why")
    subjects, groups = {}, []
    for sec in docs._sections(_text(project, why_doc), 2):
        ids = [int(m.group(1)) for m in (re.match(r"###\s+`?WHY-(\d+)\b", x) for x in sec["lines"]) if m]
        if ids:
            groups.append(sec["title"])
            subjects.update({n: sec["title"] for n in ids})
    for e in got["why"]:
        whole = "\n\n".join(x for x in (e["text"], e["without"], e["leaves"]) if x)
        e["subject"] = subjects.get(e["n"], "") if len(groups) > 1 else ""
        e["hash"] = hashlib.sha1(" ".join((e["title"] + " " + whole).split()).encode("utf-8")).hexdigest()[:12]
        places[e["id"]] = [why_doc, e["line"]]
        flat, found = docs._flat(re.sub(r"\n\s*\n", "\n", whole)), {}
        for fid, at in finder.named(flat):
            found[fid] = _sentence(flat, at)
        for n in e["code"]:                         # named as the code that holds the reason, and maybe nowhere in its words
            for f in finder.of(n):
                found.setdefault(f["id"], "")
        put("why", why_doc, e["line"], e["id"], e["title"], list(found.items()))

    for key, rel in audit_docs(project):
        text = _text(project, rel)
        for b in blocks(text):
            if b["id"] and (b.get("row") or b["head"]) and re.match(r"[A-Z]", b["id"]):
                row = b.get("row")
                if not row or ID_ROW.match("| " + b["text"]):
                    # a row defines its id in the security document and in the ledger only; elsewhere it cites it
                    if key in ("security", "findings") or not row:
                        places.setdefault(b["id"], [rel, b["line"]])
            if key == "why" or b["head"]:
                continue
            found = [(fid, _sentence(b["text"], at)) for fid, at in finder.named(b["text"])]
            put(key if "/" not in key else "other", rel, b["line"], b["id"], b["title"], found)
        if key == "security":
            lines = text.split("\n")
            for n, x in enumerate(got["limits"]):
                at = next((i for i, l in enumerate(lines, 1) if l.startswith("- **" + x["title"][:40])), 0)
                if at:
                    places[f"limit:{n}"] = [rel, at]
    return {"list": out, "by": by, "places": places}
