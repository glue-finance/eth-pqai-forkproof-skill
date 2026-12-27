"""The search box's second half: which lines of the project's own files hold the words.

The page finds the names itself (functions, tests, reasons, coming changes). This module reads the text: the contracts, the
tests and the Markdown documents the app already shows, and no other file. A query in small letters finds both cases, and
one with a capital letter finds that spelling only.
"""
import os

import docs

KEPT = {}                               # path -> (when it changed, its lines): a file is read again when it changed
MOST, EACH, WIDE = 300, 12, 240         # lines in one answer, lines of one file, characters of one line


def _lines(path):
    try:
        when = os.path.getmtime(path)
        if path not in KEPT or KEPT[path][0] != when:
            with open(path, encoding="utf-8", errors="replace") as fh:
                KEPT[path] = (when, fh.read().split("\n"))
        return KEPT[path][1]
    except OSError:
        return []


def _around(line, at):
    """The part of a long line around the word that was found."""
    text = line.strip()
    if len(text) <= WIDE:
        return text
    at = max(0, at - (len(line) - len(line.lstrip())))
    start = max(0, min(at - WIDE // 3, len(text) - WIDE))
    return ("\u2026" if start else "") + text[start:start + WIDE] + ("\u2026" if start + WIDE < len(text) else "")


def run(project, index, query):
    """{"q", "total", "files": [{"path", "kind": src | doc | test, "total", "hits": [[line, text]]}]}, the fullest first."""
    q = " ".join(str(query or "").split())[:120]
    out = {"ok": True, "q": q, "total": 0, "files": []}
    if len(q) < 2 or not index or not index.get("ok"):
        return out
    exact = q != q.lower()
    places = [(p, "test" if f.get("where") == "test" else "src") for p, f in index["files"].items() if f.get("where") in ("src", "test")]
    places += [(p, "doc") for p in docs._markdown(project)]
    for path, kind in dict(places).items():
        hits, n = [], 0
        for i, line in enumerate(_lines(os.path.join(project.root, path)), 1):
            at = (line if exact else line.lower()).find(q)
            if at >= 0:
                n += 1
                if len(hits) < EACH:
                    hits.append([i, _around(line, at)])
        if n:
            out["files"].append({"path": path, "kind": kind, "total": n, "hits": hits})
            out["total"] += n
    order = {"src": 0, "doc": 1, "test": 2}
    out["files"].sort(key=lambda f: (order[f["kind"]], -f["total"], f["path"]))
    left = MOST
    for f in out["files"]:
        f["hits"] = f["hits"][:left]
        left -= len(f["hits"])
    return out
