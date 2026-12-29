"""The project's record of planted bugs, read against the code of today: which of its entries speak of code that is not there.

A planted bug shows that a test can fail. When the function it was planted in is removed, the bug proves nothing any more, and
a record that still counts it says that more is tried than is. The record has one of two shapes, or both:

  the list     `audit/mutants.json`, the bugs `mutate.py` plants, with their results in `audit/mutation.json` and the tables it
               writes into `audit/MUTATION.md` between its two markers
  the page     tables a person wrote in Markdown, under any name `.forkproof/config.json` gives (`documents.mutation`)

THE LIST. An entry has a file and a piece of code that stands in it once. Its state is one of these:

  here         the piece stands there
  moved        its file or its function moved: the piece stands at one other place of the contracts and nowhere else, in a file of
               the same name or in a function of the same name
  gone         its file is gone, or the function it was planted in is, and the piece stands nowhere else
  line         the function is still there and the piece is not: the bug has to be written again on the line of today
  several      the piece stands more than once in its file, so which line is meant cannot be told
  unsure       the piece is not there, and what became of it could not be told. The words say what is missing

THE PAGE. Only a word that names a place counts: a word in a column headed `Where`, `Function`, `Contract`, `File` and the like, a
path of a Solidity file, or `Contract.member` where the contract is one of the project. A word between backticks that is none of
these (a type, a test, a variable) is passed over. A bare word that names nothing in the code was a function when its column is
headed `Function`, when it carries its parentheses, or when git shows the change that took `function <word>` out; otherwise it is
listed as not decided and fails nothing. A row whose result is struck through, or stands under a heading such as `No longer in the
code`, is history its writer has marked, and is not counted.

A TOTAL a person wrote is compared only when one or more rows are gone: when the number is the one that counts those rows, it is
named with the number it should have. A number that is neither the old count nor the new one is listed as not decided. This module
reads. It writes nothing: `mutate.py --fix` corrects what `mutate.py` wrote, and a sentence or a table a person wrote stays.

What it does not see: a bug whose function is still there and does something else now (`mutate.py` measures it again; on a page
kept by hand somebody has to), and a function that kept its name and is another one.
"""
import os
import re

import compiler
import places

START, END = "<!-- mutate.py:start -->", "<!-- mutate.py:end -->"
LINE_GONE = "LINE GONE"                      # the verdict of a bug of the list whose line the code no longer has: counted as no result
TOTAL = re.compile(r"(\d+) bugs? in the list: ([^\n]*?)\.(?:\n|$)")

# ── the columns of a table a person wrote ──
PLACE = re.compile(r"\b(?:where|functions?|contracts?|files?|locations?|places?|targets?|library|libraries|modules?|sources?|entry points?|doors?|methods?)\b", re.I)
IS_FUNCTION = re.compile(r"\b(?:functions?|entry points?|doors?|methods?)\b", re.I)
IS_CONTRACT = re.compile(r"\b(?:contracts?|library|libraries|modules?)\b", re.I)
ORIGINAL = re.compile(r"^(?:the )?(?:original|before|find|from|line|code|statement|today)(?: (?:line|code|text|statement))?$|\b(?:original|source|changed) (?:line|code)\b|\bline of code\b", re.I)
PLANTED = re.compile(r"\b(?:bugs?|mutants?|mutations?|planted|faults?|mistakes?|changes?|changed|replaced|replacement|after)\b", re.I)
RESULT = re.compile(r"\b(?:results?|verdicts?|status|outcomes?|noticed|caught|killed|kills?|turned red|red|survived|survivors?|tests?)\b", re.I)
TALLY = re.compile(r"^(?:\W*)(?:#|n|no\.?|count|number|total|bugs?|mutants?|mutations?|faults?|planted|tried|run|ran|killed|caught|noticed|found|survived|survivors?|alive|equivalent|not reached|hang|dropped)(?: (?:bugs?|mutants?|mutations?|planted|run))?\W*$", re.I)
MARKED = re.compile(r"\bno longer (?:in the code|there|exists?)\b|\bfunctions? (?:(?:that|which) (?:were|was|are|is|have been) )?(?:removed|gone|deleted)\b|\b(?:removed|gone|deleted) (?:since|functions?)\b|\b(?:history|retired|superseded|obsolete)\b", re.I)
ENDED = re.compile(r"^\W*(?:removed|gone|retired|obsolete|superseded|deleted|no longer\b.*|function (?:removed|gone))\W*$", re.I)
SUMS = re.compile(r"^\W*(?:total|totals|all|sum|together|in all)\b", re.I)
VERDICTS = (("killed", re.compile(r"\b(?:kill(?:ed|s)?|caught|noticed|turned red|detected|red)\b", re.I)), ("survived", re.compile(r"\b(?:surviv(?:ed|ors?|es?)|alive|missed|not (?:killed|caught|noticed)|green)\b", re.I)),
            ("equivalent", re.compile(r"\bequivalent\b", re.I)), ("not reached", re.compile(r"\bnot reached\b", re.I)))
WORDS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
NUMBER = r"(?<![\w.,/-])(\d[\d,]*|" + "|".join(WORDS) + r")(?![\w/-]|[.,]\d)"
OF_ALL = re.compile(NUMBER + r"(?=\s+(?:[a-z-]+\s+){0,2}?(?:bugs?|mutants?|mutations?|faults?|mistakes?)\b)", re.I)
OF_ONE = re.compile(NUMBER + r"(?=(?:\s+(?:of\s+(?:them|these|those|the \w+)|(?:bugs?|mutants?|mutations?|faults?|mistakes?)))?\s+(?:were |was |are |is |have been |has been )?(killed|caught|noticed|survived|equivalent|not reached)\b)", re.I)
SHARE = re.compile(NUMBER + r"\s*(?:/|of|out of)\s*(?:the\s+)?(\d[\d,]*)\b", re.I)
FILE = re.compile(r"((?:[\w.@-]+/)*[\w.-]+\.(?:sol|vy))(?:(?::|#L?|, line )(\d+))?(?!\w)")
MEMBER = re.compile(r"^([A-Za-z_$][\w$]*)(?:\.|::)([A-Za-z_$][\w$]*)(\s*\(.*\))?$", re.S)
BARE = re.compile(r"^([A-Za-z_$][\w$]*)(\s*\(.*\))?$", re.S)
NEVER = {"constructor", "receive", "fallback", "require", "assert", "revert", "keccak256", "ecrecover", "msg", "block", "tx", "abi", "type", "this", "super", "true", "false", "unchecked", "assembly",
         "if", "else", "for", "while", "return", "emit", "new", "delete", "address", "bool", "string", "bytes", "mapping", "payable", "view", "pure"}
TYPE = re.compile(r"^(?:u?int\d*|bytes\d*|address|bool|string)$")
TEST_ID = re.compile(r"^(?:[A-Z][A-Za-z0-9]{0,7}?[-_]?\d+[a-z]?|(?:test|testFuzz|testFork|invariant|statefulFuzz|check|prove)_\w+|test[A-Z]\w*)$")
squeeze = lambda t: re.sub(r"\s+", "", t)


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return None


def number(word):
    return WORDS[word.lower()] if word.lower() in WORDS else int(word.replace(",", ""))


# ── the code of today ──
class Code:
    """What the contracts of today hold, asked by name. `ok` is false when they do not compile: then only the text is known."""

    def __init__(self, project, index):
        self.project, self.index, self.ok = project, index, bool(index.get("ok"))
        self.files = project.sources(project.src)
        self.text = {f: _read(os.path.join(project.root, f)) or "" for f in self.files}
        every = list(index.get("functions", {}).values()) if self.ok else []
        self.fns = [f for f in every if f["where"] == "src" and f.get("implemented", True) and f["contractKind"] != "interface"]
        self.contracts = index.get("contracts", {}) if self.ok else {}
        self.have = {}                          # a contract, by its short name -> every name it declares
        for f in every:
            self.have.setdefault(f["contract"].split("@")[0], set()).add(f["name"])
        for d in (index.get("decls", {}) if self.ok else {}).values():
            self.have.setdefault(str(d.get("contract") or "").split("@")[0], set()).add(d.get("name"))
        self.names = {n for ns in self.have.values() for n in ns} | {(c.get("short") or n) for n, c in self.contracts.items()}
        self.own = {c.get("short") or n for n, c in self.contracts.items() if c["where"] == "src"}
        self._squeezed = None
        self._took = {}

    def at(self, file, text):
        """The function a piece of code stands in, by the name a page uses for it (`Contract.name`), or "" outside of every function."""
        at = self.text.get(file, "").find(text)
        first = self.text[file][:at].count("\n") + 1 + (len(text) - len(text.lstrip("\n"))) if at >= 0 else 0
        return next((f["short"] for f in self.fns if f["file"] == file and f["line"] <= first <= f["endLine"]), "")

    def has(self, contract, member):
        """Does the contract, or one it inherits, or the code a fallback passes the call to, declare the name?"""
        c = next((c for n, c in self.contracts.items() if n == contract or c.get("short") == contract), None)
        line = [contract] + [str(b).split("@")[0] for b in list((c or {}).get("linearNames") or []) + list((c or {}).get("bases") or [])]
        if any(member in self.have.get(x, ()) for x in line) or member in ("constructor", "receive", "fallback"):
            return True
        for e in self.index.get("runtime", []) if self.ok else []:
            to = self.index["functions"].get(str(e.get("to")))
            if e.get("ok") and to and to["name"] == member and (e.get("fromRef") or "").split(".")[0] == contract and (e.get("fromRef") or "").endswith(".fallback"):
                return True
        return False

    def line(self, piece):
        """Does this piece of code stand in the contracts? Spaces, line ends and comments count for nothing; `...` stands for anything."""
        if self._squeezed is None:
            self._squeezed = [squeeze(compiler._no_comments(t)) for t in self.text.values()]
        parts = [squeeze(p).rstrip(";") for p in re.split(r"\.\.\.|…", piece)]
        parts = [p for p in parts if p]

        def holds(text):
            at = 0
            for p in parts:
                at = text.find(p, at)
                if at < 0:
                    return False
                at += len(p)
            return True
        return any(holds(t) for t in self._squeezed)

    def took_out(self, name):
        """The commit that took `function <name>` out of a Solidity file, as "abc1234 of 2026-01-31"; "" when the history was read and shows
        none; None when it could not be read: no git, a copy without its history, or more names than are looked up in one run."""
        if name not in self._took:
            whole = self.project.git("rev-parse", "--is-shallow-repository") == "false" and self.project.git("log", "-1", "--format=%h")
            self._took[name] = None if not whole or len(self._took) >= 12 else \
                " of ".join(self.project.git("log", "-1", "--format=%h%x09%as", f"-Sfunction {name}(", "--", "*.sol", "*.vy").split("\t"))
        return self._took[name]


# ── the list ──
def where(project, results):
    """{id of a bug: the function it was planted in}: from the results when they say it, else from the tables `mutate.py` wrote."""
    out = {i: r["in"] for i, r in (results or {}).items() if isinstance(r, dict) and r.get("in")}
    for line in (block(project) or "").split("\n"):
        m = re.match(r"\|\s*([^|]+?)\s*\|\s*`([^`]+)`\s*\|", line)
        if m:
            out.setdefault(m.group(1), m.group(2))
    return out


def entries(project, code, rows, results=None):
    """{id: {"state", "why", "in", "file", "to"}} for every bug of the list: see the head of this file. `in` is the function the bug was
    planted in ("" when nothing says it), `to` the file it stands in now when it moved."""
    known, out = where(project, results), {}
    for m in rows:
        file, piece = m["file"], m["find"]
        n = code.text.get(file, "").count(piece)
        told = re.match(r"([A-Z]\w*\.\w+): ", str(m.get("what") or ""))
        fn = known.get(m["id"]) or (told.group(1) if told else "")
        fn = "" if FILE.fullmatch(fn) else fn
        e = out[m["id"]] = {"state": "here", "why": "", "in": fn, "file": file, "to": ""}
        if n == 1:
            e["in"] = code.at(file, piece) or fn
            continue
        if n > 1:
            e.update(state="several", why=f"its text stands {n} times in {file}, so which line is meant cannot be told: take in more of the line")
            continue
        there = [f for f, t in code.text.items() for _ in range(t.count(piece))]
        base, name = os.path.basename(file), fn.split(".")[-1]
        if len(there) == 1:
            now = code.at(there[0], piece)
            if (file not in code.text and os.path.basename(there[0]) == base) or (name and now.split(".")[-1] == name):
                e.update(state="moved", to=there[0], why=f"its line stands in {there[0]} now" + (f", in `{now}`" if now else "") + ", and nowhere else")
                continue
        elsewhere = f". The same text stands in {there[0]}{', in `' + code.at(there[0], piece) + '`' if code.at(there[0], piece) else ''}: when the function moved there, write that file into the entry" if len(there) == 1 else \
            f". The same text stands at {len(there)} places of the contracts, and which of them is meant cannot be told" if there else ""
        renamed = [f for f in code.files if os.path.basename(f) == base]
        if fn and code.ok:
            alive = [f for f in code.fns if f["short"] == fn]
            if alive:
                e.update(state="line", file=alive[0]["file"], why=f"`{fn}` is still there" + (f", in {alive[0]['file']} now," if alive[0]["file"] != file else "") + " and the line is not" + elsewhere)
            elif there:
                e.update(state="unsure", why=f"`{fn}` is gone{elsewhere}")
            else:
                e.update(state="gone", why=f"`{fn}` is gone")
        elif file not in code.text and not renamed and not there:
            e.update(state="gone", why=f"{file} is gone")
        elif fn:
            e.update(state="unsure", why=f"its line is not in {file}, and whether `{fn}` is still there was not looked up: the contracts do not compile{elsewhere}")
        else:
            e.update(state="unsure", why=(f"{file} is gone, and its line is not in {' or '.join(renamed)}, which has that name" if file not in code.text and renamed else f"{file} is gone" if file not in code.text else f"its line is not in {file} any more")
                     + ", and nothing in the record says which function it was in" + elsewhere)
    return out


def block(project):
    """What `mutate.py` wrote between its two markers, or None when the page has no such part."""
    text = _read(os.path.join(project.root, project.doc("mutation"))) or ""
    return text.partition(START)[2].partition(END)[0] if START in text and END in text else None


def count(rows, results, states=None):
    """(the bugs in the list, {verdict in small letters: how many}, how many have no result): a bug whose line the code no longer has is
    counted under that name, and never as killed or explained."""
    n, open_ = {}, 0
    for m in rows:
        lost = states[m["id"]]["state"] in ("gone", "line", "unsure") if states else (results.get(m["id"]) or {}).get("verdict") == LINE_GONE
        said = next((v for f, v in (("equivalent", "EQUIVALENT"), ("notReached", "NOT REACHED")) if str(m.get(f) or "").strip()), None)
        v = LINE_GONE if lost else said or (results.get(m["id"]) or {}).get("verdict")
        if v:
            n[v.lower()] = n.get(v.lower(), 0) + 1
        else:
            open_ += 1
    return len(rows), n, open_ if n else 0


def total(rows, counted, without):
    """The line with the totals, as it stands in the page."""
    return (f"{rows} bug{'' if rows == 1 else 's'} in the list: " + (", ".join(f"{n} {v}" for v, n in sorted(counted.items())) or "none has a result yet")
            + (f"; {without} without a result" if counted and without else "") + ".")


def said(text):
    """The totals a page holds between its markers: (bugs, {verdict: how many}, without a result), or None."""
    m = TOTAL.search(text or "")
    if not m:
        return None
    parts = dict((v.strip(), int(n)) for n, v in re.findall(r"(\d+) ([a-z ]+)", m.group(2)))
    without = parts.pop("without a result", 0)
    return int(m.group(1)), parts, without


def totals(project, rows, results, states):
    """(the totals the page holds between its markers, the ones it should hold: without the bugs whose function is gone), or None."""
    old = said(block(project))
    return (old, count([m for m in rows if states[m["id"]]["state"] != "gone"], results, states)) if old else None


def of_list(project, code, rows, results):
    """(what is wrong, what is to write, {id: state}) of the list, its results and the tables made from them."""
    LIST, DOC = project.doc("mutants"), project.doc("mutation")
    states = entries(project, code, rows, results)
    wrong, todo, gone = [], [], {}
    for m in rows:
        e = states[m["id"]]
        if e["state"] == "gone":
            gone.setdefault(e["why"], []).append(m["id"])
        elif e["state"] == "moved":
            todo.append(f"MOVED        {LIST}: {m['id']} ({m['file']}): {e['why']}. mutate.py --fix writes it into the list")
        elif e["state"] == "line":
            todo.append(f"TO WRITE     {LIST}: {m['id']} ({_short(m['what'])}): {e['why']}: `{_short(m['find'].strip(), 90)}`. Write the bug again on the line of today, or take it out")
        elif e["state"] in ("unsure", "several"):
            todo.append(f"NOT DECIDED  {LIST}: {m['id']} ({_short(m['what'])}): {e['why']}")
    for why, ids in gone.items():
        wrong.append(f"MISSING      {LIST}: {why}, and {_ids(ids)} {'was' if len(ids) == 1 else 'were'} planted in it. mutate.py --fix takes {'it' if len(ids) == 1 else 'them'} out and corrects the totals")
    old, new = totals(project, rows, results, states) or (None, None)
    if old and old not in (new, count(rows, results, states)):
        wrong.append(f"OUT OF DATE  {DOC}: it says `{total(*old)}` and on the code of today it is `{total(*new)}` mutate.py --fix writes it, and runs nothing")
    return wrong, todo, states


def _short(text, n=70):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + " ..."


def _ids(ids):
    return ", ".join(ids[:-1]) + (" and " if len(ids) > 1 else "") + ids[-1] if len(ids) <= 20 else ", ".join(ids[:20]) + f" and {len(ids) - 20} more"


# ── the page a person wrote ──
def pages(project):
    """The pages that hold a record written by hand: the one of the settings or of the usual name, else those whose name says it."""
    own = project.doc("mutation")
    if os.path.isfile(os.path.join(project.root, own)):
        return [own]
    return places.alike(project).get("mutation", [])


def _cells(line):
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def parse(text):
    """(the tables, the lines of prose) of a page. A table: its line, the headings it stands under, its head, its rows with their lines."""
    tables, prose, heads, now, fence = [], [], [], None, False
    lines = text.split("\n")
    for n, line in enumerate(lines, 1):
        if line.strip().startswith("```"):
            fence, now = not fence, None
            continue
        if fence:
            continue
        h = re.match(r"(#{1,6})\s+(.*)", line)
        if h:
            heads = [x for x in heads if x[0] < len(h.group(1))] + [(len(h.group(1)), h.group(2).strip(), n)]
            now = None
            prose.append((n, line, list(heads)))
        elif line.lstrip().startswith("|"):
            if re.match(r"^\s*\|\s*:?-{2,}", line):
                continue
            if now is None:
                now = {"line": n, "heads": list(heads), "head": _cells(line), "rows": []}
                tables.append(now)
            else:
                now["rows"].append((n, _cells(line)))
            continue
        now = None
        if line.strip():
            prose.append((n, line, list(heads)))
    return tables, prose


class Page:
    """One page kept by hand: its rows, what each names, and the numbers around them."""

    def __init__(self, code, rel, text, block_totals=None):
        self.code, self.rel = code, rel
        self.wrong, self.todo, self.unknown = [], [], []
        if START in text and END in text:                       # what stands between the markers is the list's, and is read there
            a, b = text.index(START), text.index(END)
            text = text[:a] + re.sub(r"[^\n]", "", text[a:b]) + text[b:]
        tables, self.prose = parse(text)
        self.rows, self.sums = [], []
        for t in tables:
            self._table(t)
        for r in self.rows:
            self._say(r)
        self._totals(block_totals)

    # what a cell names
    def _file(self, path, line):
        """(state, words) of a path of a Solidity file."""
        code, base = self.code, os.path.basename(path)
        full = os.path.join(code.project.root, path)
        there = [f for f in code.files if f == path or f.endswith("/" + path)]
        at = path if os.path.isfile(full) else there[0] if there else None
        if at:
            size = (_read(os.path.join(code.project.root, at)) or "").count("\n") + 1
            return ("here", "") if not line or int(line) <= size else ("gone", f"{at} has {size} lines, and the row names line {line}")
        same = [f for f in code.files if os.path.basename(f) == base]
        if len(same) == 1:
            return "moved", f"{path} is {same[0]} now"
        return ("unsure", f"{path} is not there, and {len(same)} files have that name: {', '.join(same[:4])}") if same else ("gone", f"{path} is gone")

    def _member(self, contract, name, sure):
        code = self.code
        if contract in code.contracts or contract in code.own:
            if code.has(contract, name):
                return "here", ""
            now = sorted({f["short"] for f in code.fns if f["name"] == name})
            return "gone", f"`{contract}.{name}` is gone" + (f" (`{now[0]}` has that name: when the function moved there, write that)" if len(now) == 1 else "")
        if contract in code.names or not contract[:1].isupper() or contract in NEVER:
            return "none", ""                                   # a variable and its field, `msg.sender`: no place
        if sure:
            return "gone", f"`{contract}.{name}` is gone: the code has no `{contract}`"
        when = code.took_out(name) if name not in code.names else ""
        return ("gone", f"`{contract}.{name}` is gone: {when} took it out") if when else ("none", "")

    def _word(self, word, strong, owners):
        """A bare word. `strong`: it is written as a function (its parentheses, or a column headed so and backticks). `owners`: the contracts
        the row names beside it."""
        code = self.code
        if word in NEVER or TYPE.match(word) or TEST_ID.match(word):
            return ("here" if word in ("constructor", "receive", "fallback") else "none"), ""
        if any(code.has(o, word) for o in owners) or not owners and word in code.names:
            return "here", ""
        if not owners and any(os.path.basename(f)[:-4] == word for f in code.files):
            return "none", ""
        when = code.took_out(word) if word not in code.names else ""
        name = f"{owners[0]}.{word}" if len(owners) == 1 and not owners[0].startswith("(") else word
        if when:
            return "gone", f"`{name}` is gone: {when} took " + ("it out" if name == word else f"a function `{word}` out")
        if strong and owners:
            return self._member(owners[0], word, True) if name != word else ("gone", f"`{word}` is in none of {', '.join(f'`{o}`' for o in owners)}")
        if strong:
            return "gone", f"`{word}` is no name of the code"
        return ("unsure" if when is None else "none"), f"`{word}` is no name of the code, and nothing here shows that it was a function"

    def _tokens(self, cell, header, place):
        """The names a cell gives, unread: ("file", path, line), ("member", contract, name) or ("word", word, is it written as a function, is it
        a contract). `place` says whether the column holds places: outside of one, only a path and `Contract.member` count."""
        out, ticked = [], re.findall(r"`([^`]+)`", cell)
        bare = "" if ticked else cell
        words = ticked + ([w for w in re.split(r"\s*(?:,|;|\s\+\s|\s/\s|\sand\s|\s&\s)\s*|\s+to\s+", bare) if w] if place else [])
        in_fn, in_contract = bool(IS_FUNCTION.search(header)), bool(IS_CONTRACT.search(header))
        for w in words:
            w = w.strip("* ")
            if not ticked:                                      # `_x_` leans a word outside of backticks; the `_` that opens `_settle` is its name
                w = re.sub(r"^(_+)(.+?)\1$", r"\2", w).replace("\\_", "_")
            w = re.sub(r"^\[([^\]]+)\]\([^)]*\)$", r"\1", w).strip()
            f = FILE.match(w)
            if f:
                if re.search(r"\.[ts]\.sol$", f.group(1)) or not place and not ("/" in f.group(1) and self.code.project.in_src(f.group(1))):
                    continue                                    # a test, a script, a library: no place a bug of the contracts was planted
                out.append(("file", f.group(1), f.group(2)))
                rest = BARE.match(w[f.end():].lstrip(":. "))
                if rest:
                    out.append(("word", rest.group(1), True, False))
                continue
            m, b = MEMBER.match(w), BARE.match(w)
            if m:
                out.append(("member", m.group(1), m.group(2)))
            elif b and place:
                word, called = b.group(1), bool(b.group(2))
                out.append(("word", word, called or in_fn and bool(ticked), not called and (word in self.code.own or in_contract and not in_fn and word[:1].isupper())))
        return out

    def _names(self, tokens, sure):
        """[(state, words, what kind, the name)] for the names of one row, read together: `take` beside `Till` is `Till.take`."""
        out, owners = [], []
        for t in tokens:
            if t[0] == "file":
                state, words = self._file(t[1], t[2])
                out.append((state, words, "file", t[1]))
                if state == "here":
                    at = next((f for f in self.code.files if f == t[1] or f.endswith("/" + t[1])), None)
                    owners += [c.get("short") or n for n, c in self.code.contracts.items() if c["file"] == at]
            elif t[0] == "word" and t[3]:
                there = t[1] in self.code.names
                out.append(("here" if there else "gone", "" if there else f"the code has no `{t[1]}`", "contract", t[1]))
                owners.append(t[1])
        for t in tokens:
            if t[0] == "member":
                out.append((*self._member(t[1], t[2], sure), "function", t[2]))
            elif t[0] == "word" and not t[3]:
                out.append((*self._word(t[1], t[2], owners), "function", t[1]))
        return [x for x in out if x[0] != "none"]

    # one table
    def _table(self, t):
        head = t["head"]
        numbers = [i for i, h in enumerate(head) if TALLY.match(h) and t["rows"] and any(re.fullmatch(r"\W*\d[\d,]*\W*", c[i]) for _, c in t["rows"] if i < len(c))
                   and all(re.fullmatch(r"\W*(?:\d[\d,]*)?\W*", c[i]) for _, c in t["rows"] if i < len(c))]
        if 0 in numbers:                                        # a first column that numbers the rows counts nothing
            first_ = [number(re.sub(r"\D", "", c[0])) for _, c in t["rows"] if c and re.sub(r"\D", "", c[0])]
            if re.fullmatch(r"\W*(?:#|n|no\.?|number|bug|mutant|mutation|fault)\W*", head[0], re.I) or all(b == a + 1 for a, b in zip(first_, first_[1:])):
                numbers = numbers[1:]
        place = [i for i, h in enumerate(head) if i not in numbers and PLACE.search(h) and not ORIGINAL.search(h) and not RESULT.search(h)]
        planted = [i for i, h in enumerate(head) if i not in numbers and i not in place and PLANTED.search(h)]
        original = [i for i, h in enumerate(head) if i not in numbers and i not in place and ORIGINAL.search(h)]
        result = [i for i, h in enumerate(head) if i not in numbers and i not in place and RESULT.search(h)]
        strong = [i for i in result if not re.fullmatch(r"\W*tests?\W*", head[i], re.I)]
        if not (numbers and (place or planted) or (planted or original) and result or place and (strong or planted or original)):
            return                                              # no table of planted bugs: what a verdict means, how to run
        marked = any(MARKED.search(h[1]) for h in t["heads"])
        first, table = len(self.rows), t["line"]
        for n, cells in t["rows"]:
            cells = cells + [""] * (len(head) - len(cells))
            if SUMS.match(cells[0]):
                self.sums.append({"line": n, "table": table, "cells": {i: number(re.sub(r"\D", "", cells[i])) for i in numbers if re.sub(r"\D", "", cells[i])}, "heads": t["heads"],
                                  "of": list(range(first, len(self.rows)))})
                first = len(self.rows)
                continue
            if place:
                names = self._names([x for i in place for x in self._tokens(cells[i], head[i], True)], True)
            else:
                names = self._names([x for i, c in enumerate(cells) if i not in result and i not in numbers for x in self._tokens(c, head[i], False)], False)
                for level, title, _line in reversed(t["heads"]) if not names else []:
                    whole = bool(re.fullmatch(r"\W*(?:\d+\.\s*)?`[^`]+`\W*", title))      # the rows stand under the name of what they were planted in
                    names = self._names(self._tokens(title, "Function" if whole else "", "`" in title), "`" in title) if level > 1 else []
                    if names:
                        break
            lines = [p for i in original for p in re.findall(r"`([^`]+)`", cells[i]) if len(squeeze(p)) > 3 and not re.fullmatch(r"\w+", p)]
            verdict = next((v for i in result for v, rx in reversed(VERDICTS) if rx.search(cells[i])), None) or next((v for i in result for v, rx in VERDICTS if rx.search(head[i]) and cells[i].strip("- —–")), None)
            whole = " ".join(cells)
            over = marked or re.match(r"^\W*~~.*~~\W*$", cells[0]) or any(ENDED.match(cells[i]) or "~~" in cells[i] for i in result)
            ranges = re.match(r"^\W*[A-Za-z]*-?(\d+)\s*(?:to|–|—|\.\.)\s*[A-Za-z]*-?(\d+)\W*$", cells[0])
            tally = {i: number(re.sub(r"\D", "", cells[i])) if re.sub(r"\D", "", cells[i]) else 0 for i in numbers}
            all_ = next((tally[i] for i in numbers if not any(rx.search(head[i]) for _, rx in VERDICTS)), None)
            n_of = all_ if all_ is not None else sum(tally.values()) if numbers else int(ranges.group(2)) - int(ranges.group(1)) + 1 if ranges and int(ranges.group(2)) > int(ranges.group(1)) else 1
            by = {v: tally[i] for i in numbers for v, rx in VERDICTS if rx.search(head[i])} if numbers else {verdict: n_of} if verdict else {}
            self.rows.append({"line": n, "table": table, "heads": t["heads"], "names": names, "lines": lines, "over": bool(over), "n": n_of, "by": by, "tally": tally, "kind": "sum" if numbers else "each", "text": whole, "state": "here"})

    def _say(self, r):
        """The state of one row, and its line."""
        if r["over"]:
            r["state"] = "over"
            return
        at = f"{self.rel}:{r['line']}"
        fns, rest = [x for x in r["names"] if x[2] == "function"], [x for x in r["names"] if x[2] != "function"]
        main = fns or rest
        if fns and all(x[0] == "here" for x in fns) and any(x[0] == "gone" for x in rest):
            now = sorted({f["file"] for f in self.code.fns if f["name"] in {x[3] for x in fns}})
            if len(now) == 1:                                    # the file or the contract has another name now, and the function is there once
                self.todo.append(f"MOVED        {at}: {'; '.join(x[1] for x in rest if x[0] == 'gone')}, and {' and '.join(f'`{x[3]}`' for x in fns)} stands in {now[0]}: write that")
                return
        gone = list(dict.fromkeys(x[1] for x in r["names"] if x[0] == "gone"))
        counts = f"The row still counts {r['n']} planted bug{'' if r['n'] == 1 else 's'}"
        if main and all(x[0] == "gone" for x in main):
            r["state"] = "gone"
            self.wrong.append(f"MISSING      {at}: {'; '.join(gone)}. {counts}")
        elif gone:
            r["state"] = "part"
            self.wrong.append(f"MISSING      {at}: {'; '.join(gone)}. The row names other code too, which is there: say which of its bugs are left")
        else:
            lost = [p for p in r["lines"] if not self.code.line(p)]
            if lost and (len(lost) == len(r["lines"])):
                r["state"] = "gone"
                self.wrong.append(f"MISSING      {at}: the line `{_short(lost[0], 90)}` stands in no contract. {counts}")
        for x in r["names"]:
            if x[0] == "moved":
                self.todo.append(f"MOVED        {at}: {x[1]}: write that")
            elif x[0] == "unsure":
                self.unknown.append(f"NOT DECIDED  {at}: {x[1]}")

    # the numbers a person wrote
    def _tally(self, rows):
        """The rows' bugs before and after the ones that are gone: {"all" or a verdict: (before, after)}."""
        out = {}
        for r in rows:
            for k, n in [("all", r["n"])] + list(r["by"].items()):
                b, a, p = out.get(k, (0, 0, False))
                out[k] = (b + n, a + (0 if r["state"] == "gone" else n), p or r["state"] == "part")
        return out

    def _totals(self, listed):
        rows = [r for r in self.rows if r["state"] != "over"]
        k = sum(1 for r in rows if r["state"] in ("gone", "part"))
        for s in self.sums if k else []:
            mine = [self.rows[i] for i in s["of"] if self.rows[i]["state"] != "over"]
            lost = [r for r in mine if r["state"] == "gone"]
            for i, n in s["cells"].items():
                before, after = sum(r["tally"].get(i, 0) for r in mine), sum(r["tally"].get(i, 0) for r in mine if r["state"] != "gone")
                if any(r["state"] == "part" for r in mine) or n not in (before, after):
                    self.todo.append(f"NOT DECIDED  {self.rel}:{s['line']}: the total {n:,}: the rows above it hold {before:,}, and {after:,} without the ones that name code that is gone. Which of them it should be was not decided"
                                     + (": a row names code that is gone beside code that is there" if n in (before, after) else ""))
                elif n == before and before != after:
                    self.wrong.append(f"OUT OF DATE  {self.rel}:{s['line']}: the total {n:,} counts {len(lost)} row{'s' if len(lost) != 1 else ''} whose code is gone. It should say {after:,}")
        for n, line, heads in self.prose:
            self._prose(n, line, heads, rows, k, listed)

    def _prose(self, n, line, heads, rows, k, listed):
        # `listed`: the totals of the list as the page has them between its markers, and as they are today
        taken, found = set(), []
        for m in SHARE.finditer(line):
            v = next((v for v, rx in VERDICTS if rx.search(line[max(0, m.start() - 25):m.end() + 40])), None)
            if v:
                found += [(m.start(1), m.group(1), v), (m.start(2), m.group(2), "all")]
        found += [(m.start(1), m.group(1), next(v for v, rx in VERDICTS if rx.search(m.group(2)))) for m in OF_ONE.finditer(line)]
        found += [(m.start(1), m.group(1), "all") for m in OF_ALL.finditer(line)]
        for at, word, what in found:
            if at in taken:
                continue
            taken.add(at)
            said_, words = number(word), ("planted bug" if number(word) == 1 else "planted bugs") if what == "all" else what
            if word.isalpha() and said_ < 2:
                continue                                         # "one bug at a time" counts nothing
            if listed:
                before, after = ((x[0] if what == "all" else x[1].get(what, 0)) for x in listed)
                mine = {self._tally([r for r in rows if r["kind"] == kind]).get(what, (0, 0, False))[0] for kind in ("each", "sum")}
                if said_ == before != after:
                    self.wrong.append(f"OUT OF DATE  {self.rel}:{n}: it says {word} {words}. That was the number of the list, and on the code of today it is {after:,}")
                    continue
                if said_ != after and said_ not in mine:
                    self.todo.append(f"NOT DECIDED  {self.rel}:{n}: it says {word} {words}, and the list gives {after:,}. When the sentence speaks of the list, correct it")
                    continue
            if not k:
                continue
            under = [r for r in rows if heads and any(h == heads[-1] for h in r["heads"])] if len(heads) > 1 else []
            answer = None
            for scope in (under, rows):
                for kind in ("each", "sum"):
                    b, a, part = self._tally([r for r in scope if r["kind"] == kind]).get(what, (0, 0, False))
                    if answer is None and b and said_ in (b, a):
                        answer = "part" if part and said_ == b else "right" if said_ == a else a
            if answer == "right":
                continue
            if answer is None or answer == "part":
                if said_ > 1 or answer == "part":
                    self.todo.append(f"NOT DECIDED  {self.rel}:{n}: it says {word} {words}, and which rows that number counts could not be told. Read it again: {k} row{'s' if k != 1 else ''} of this page name{'s' if k == 1 else ''} code that is gone")
            else:
                self.wrong.append(f"OUT OF DATE  {self.rel}:{n}: it says {word} {words}, and that counts the rows whose code is gone. It should say {answer:,}")


def of_pages(project, code, listed=None):
    """(what is wrong, what is to read, the words that were not decided, the rows that were read) of the pages kept by hand."""
    wrong, todo, unknown, rows = [], [], [], 0
    for rel in pages(project) if code.ok else []:
        p = Page(code, rel, _read(os.path.join(project.root, rel)) or "", listed)
        wrong, todo, unknown, rows = wrong + p.wrong, todo + p.todo, unknown + p.unknown, rows + len(p.rows)
    return wrong, todo, unknown, rows


def bugs(project):
    """The entries of the list that can be read, and their results. A list with an entry of the wrong shape is named by `mutate.py --check`."""
    data = project._read_json(os.path.join(project.root, project.doc("mutants")))
    rows = data.get("mutants") if isinstance(data, dict) else data
    rows = [m for m in rows if isinstance(m, dict) and all(isinstance(m.get(k), str) and m[k].strip() for k in ("id", "file", "find", "what"))] if isinstance(rows, list) else []
    log = project._read_json(os.path.join(project.root, project.doc("mutationLog"))) or {}
    results = log.get("results") if isinstance(log, dict) and isinstance(log.get("results"), dict) else {}
    return rows, {i: r for i, r in results.items() if isinstance(r, dict) and i in {m["id"] for m in rows}}


def gate(project, index):
    """(what is wrong, what is to write or to read), one line each, for check_docs.py. Nothing when the project keeps no such record."""
    rows, results = bugs(project)
    if not rows and not pages(project):
        return [], []
    code = Code(project, index)
    wrong, todo, states = of_list(project, code, rows, results) if rows else ([], [], {})
    if not rows and said(block(project)) and not os.path.exists(os.path.join(project.root, project.doc("mutants"))):
        wrong = [f"MISSING      {project.doc('mutants')}: {project.doc('mutation')} holds the totals of a list of planted bugs, and the list is not there"]
    more, read_, _unknown, _n = of_pages(project, code, totals(project, rows, results, states) if rows else None)
    return wrong + more, todo + read_
