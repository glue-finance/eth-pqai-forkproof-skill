"""The rows of the auditors' lists that the code answers by itself, and the tests to read for the others.

A row carries two fields that say what could answer it (`data/auditors/*.json`; a class of the sweep says the same in two
lines of its text, `**Only with.**` and `**Proved by.**`):

    needs      the features of features.py without which the row cannot be asked: `["signature", "merkle"]`. When the
               code shows a trace of NONE of them the row does not apply. One trace, sure or unsure, leaves it to a person
    proved_by  the audit checks that find exactly what the row asks about: `["GAS-2", "GAS-3"]`. The row is answered when
               no check named here fires at a place without a written answer, and the source has no place of the same kind
               that the check did not report (`beyond` below)

A row without either is about something every contract has, or asks more than a pattern can show. This file never answers
it. Nothing here is written into the project: the answer is worked out again at every run, so a row opens again by itself
on the day its feature, or a place its check finds, comes into the code.

What an answer from a check does NOT say: the checks read the app's own sources. For what the app inherits and calls from
a library this file only searches the text for the same words, and one such word leaves the row to a person.
"""
import re

import features
import origin

# rows that ask for the strict rule itself: a place that breaks it and carries a written reason does not answer them
CLEAN_ONLY = {"C07-19", "CYF-30", "HEX-8", "C12-5", "OZ-39", "CYF-101"}

CALL = re.compile(r"(?<![\w.])(call|staticcall|delegatecall|callcode)\s*\(")
ONE_ARGUMENT = r"\.\s*(?:transfer|send)\s*\(\s*(?:[^(),]|\([^()]*(?:\([^()]*\)[^()]*)*\))+\)"
# the check: what its text looks for beyond the places the check reports, and how the page says it
SEARCH = {
    "ID-1": (r"\btx\s*\.\s*origin\b|(?<![\w.])origin\s*\(\s*\)", "`tx.origin`, in Solidity and in assembly"),
    "ID-2": (r"\.\s*code\b(?!\s*\()|\.\s*codehash\b|\bextcode(?:size|hash|copy)\b|\bisContract\b|\bhasCode\b", "`.code`, `extcodesize`, `extcodehash` and `isContract`"),
    "GAS-1": (r"\bgasleft\s*\(", "`gasleft()`"),
    "GAS-2": (r"\bgas\s*:|(?<![\w.])(?:call|staticcall|delegatecall|callcode)\s*\(\s*(?!gas\s*\(\s*\)|gas\s*,|gas\s+)[\w(]", "`gas:` and an assembly call with a gas number of its own"),
    "GAS-3": (ONE_ARGUMENT + r"|\b\w*[sS]tipend\w*\b|\b\w*STIPEND\w*\b|\b2_?300\b", "`.transfer(to)` and `.send(to)` with one argument, and the number 2,300"),
    "GAS-4": (r"\bgas\s*\(\s*\)", "`gas()` in assembly outside the first argument of a call"),
    "CALL-1": (r"\btry\s+[\w(]", "`try`"),
    "SD-1": (r"\bselfdestruct\b|\bsuicide\b", "`selfdestruct`"),
    "TIME-1": (r"\bblock\s*\.\s*number\b|(?<![\w.])number\s*\(\s*\)|\b\w*[bB]lockNumber\w*|\bclock\s*\(\s*\)|\b\w*[bB]locks?(?:Per|Delay|Interval|Count|Duration|Length|Period)\w*|\b\w*(?:[pP]er|[iI]n)Blocks?\b|\b\w*(?:PER|IN|NUM)_BLOCKS?\b|\b\w*BLOCKS?_(?:PER|DELAY|INTERVAL|COUNT|DURATION|LENGTH|PERIOD)\w*",
               "`block.number`, `clock()` and names that count blocks"),
    "BAL-1": (r"[\w)\]]\s*\.\s*balance\b(?!\s*\()|\bselfbalance\b|(?<![\w.])balance\s*\(|\b\w*[eE]thBalance\w*", "a read of a balance in the coin"),
    "HYG-4": (r"\bkeccak256\s*\(\s*\w+(?:\([^()]*\))?\s*,|\.\s*concat\s*\(|\bencodePacked\b", "a hash taken in assembly, `concat`, and more than one `encodePacked`"),
    "MATH-4": (r"\bunchecked\s*\{", "`unchecked`"),
    "DELEG-1": (r"\bdelegatecall\b|\bcallcode\b", "`delegatecall` and `callcode`, in Solidity and in assembly"),
    "CALL-2": (r"\.\s*(?:call|staticcall|delegatecall|send)\s*[({]|(?<![\w.])(?:call|staticcall|delegatecall|callcode)\s*\(", "every low-level call, to see that a failed one reverts"),
}


# ── a low-level call that failed: does the function revert? ──
def _shut(text, at, pair="{}"):
    """The place after the sign that closes the one at `at`."""
    depth = 0
    for i in range(at, len(text)):
        depth += (text[i] == pair[0]) - (text[i] == pair[1])
        if depth == 0:
            return i + 1
    return len(text)


REVERTS = re.compile(r"^(?:revert\b|_?(?:revert|bubble)\w*\s*\()")
LEAVES = re.compile(r"\b(?:return|leave|break|continue|stop)\b")


def _parts(block, yul):
    """The statements of a block. In assembly a statement ends with its line, or where the next word begins."""
    out, i, start = [], 0, 0

    def cut(at, to):
        if block[start:at].strip():
            out.append(block[start:at].strip())
        return to
    while i < len(block):
        c = block[i]
        if c == "{":
            i = _shut(block, i)
            if yul or not re.match(r"\s*(?:else\b|\()", block[i:]):
                start = cut(i, i)
        elif c == "(":
            i = _shut(block, i, "()")
            if yul and re.match(r"\s+[A-Za-z_]", block[i:]):
                start = cut(i, i)
        else:
            if c == ";" or yul and c == "\n" and not re.match(r"\s*\{", block[i:]):
                start = cut(i, i + 1)
            i += 1
    cut(len(block), 0)
    return out


def _ends(block, yul):
    """Does every way through this block of statements end in a revert? Read from its last statement."""
    parts = _parts(block, yul)
    if not parts or LEAVES.search(block):
        return False
    last = parts[-1]
    if REVERTS.match(last):
        return True
    if re.match(r"assembly\b", last) and "{" in last:
        return _ends(last[last.index("{") + 1:-1], True)
    m = None if yul else re.match(r"if\s*\(", last)
    if not m:
        return False
    rest = last[_shut(last, m.end() - 1, "()"):].strip()
    if not rest.startswith("{"):
        return False
    end = _shut(rest, 0)
    first, rest = rest[1:end - 1], rest[end:].strip()
    if not re.match(r"else\b", rest):
        return False
    rest = rest[4:].strip()
    return _ends(first, False) and _ends(rest[1:-1] if rest.startswith("{") else rest, False)


def _opener(text, at):
    """The brace that the one at `at` closes."""
    depth = 0
    for i in range(at, -1, -1):
        depth += (text[i] == "}") - (text[i] == "{")
        if depth == 0:
            return i
    return 0


OF_ASSEMBLY = re.compile(r"\bassembly\s*(?:\([^()]*\)\s*|\"[^\"]*\"\s*)?$")


def _tested(text, at, flag):
    """After place `at`, is the first use of `flag` a test that reverts when it is false, on every way there?"""
    m = re.compile(r"\b" + re.escape(flag) + r"\b").search(text, at)
    if not m or LEAVES.search(re.sub(r"\breturn\s+(?=verifyCallResult\w*\s*\([^()]*$)", "", text[at:m.start()])):
        return False
    depth, yul = 0, _in_assembly(text, m.start())
    for i in range(at, m.start()):                 # the test stands in the block of the call, or after its assembly
        depth += (text[i] == "{") - (text[i] == "}")
        if depth < 0:
            if not OF_ASSEMBLY.search(text[:_opener(text, i)]):
                return False
            depth = 0
    before, after = text[at:m.start()], text[m.end():]
    if depth > 0 and not (depth == 1 and yul and not _in_assembly(text, at)):
        return False
    if re.search(r"(?:\brequire|\bassert)\s*\(\s*$", before):
        return bool(re.match(r"\s*(?:,|\)|&&)", after))
    if re.search(r"\bverifyCallResult\w*\s*\(\s*(?:[\w.]+\s*,\s*)?$", before):
        return bool(re.match(r"\s*,", after))
    asks = re.search(r"\bif\s+iszero\s*(\()\s*$" if yul else r"\bif\s*(\()\s*!\s*$", before)
    if not asks or not re.match(r"\s*\)" if yul else r"\s*(?:\)|\|\|)", after):
        return False
    rest = text[_shut(text, at + asks.start(1), "()"):].lstrip()
    return _ends(rest[1:_shut(rest, 0) - 1], yul) if rest.startswith("{") else bool(REVERTS.match(rest))


def _in_assembly(text, at):
    depth = 0
    for i in range(at - 1, -1, -1):
        if text[i] == "}":
            depth += 1
        elif text[i] == "{":
            if depth:
                depth -= 1
            elif OF_ASSEMBLY.search(text[max(0, i - 60):i]):
                return True
    return False


def _statement(text, at):
    """Where the assembly statement that holds `at` begins."""
    i = depth = 0
    for i in range(at - 1, -1, -1):
        depth += (text[i] == "}") - (text[i] == "{")
        if depth < 0:
            break
    start = i = i + 1
    while i < at:
        if text[i] in "({":
            end = _shut(text, i, "()" if text[i] == "(" else "{}")
            if end > at:
                return start
            i = end
            if text[i - 1] == "}" or re.match(r"\s+[A-Za-z_]", text[i:]):
                start = i
        else:
            if text[i] in "\n;":
                start = i + 1
            i += 1
    return start


def fails_whole(text, at):
    """The low-level call at `at` of a function's text: does the function revert when the call fails? True only when that
    can be read."""
    if CALL.match(text, at):                       # assembly: `let ok := and(…, call(…))` or `if iszero(call(…)) { … }`
        start = _statement(text, at)
        m = re.compile(r"\s*(?:(?:let\s+)?(\w+)\s*:=\s*|if\s+(?=iszero\s*\())").match(text, start)
        if not m:
            return False
        inside, i = [], m.end()                    # the functions whose arguments hold the call
        first = text.find("(", i)
        while i < at:
            word = re.compile(r"(\w+)\s*\(").match(text, i)
            if word:
                inside.append(word.group(1))
                i = word.end()
            elif text[i] == "(":
                i = _shut(text, i, "()")
            else:
                if text[i] == ")":
                    inside.pop()
                i += 1
        if m.group(1):
            return all(x == "and" for x in inside) and _tested(text, _shut(text, first, "()"), m.group(1))
        end = _shut(text, first, "()")
        body = re.compile(r"\s*(\{)").match(text, end)
        return inside[:1] == ["iszero"] and all(x == "and" for x in inside[1:]) and body is not None and _ends(text[body.end():_shut(text, body.start(1)) - 1], True)
    start = max(text.rfind(c, 0, at) for c in ";{}") + 1
    end = at
    while end < len(text) and text[end] != ";":
        end = _shut(text, end, "{}" if text[end] == "{" else "()") if text[end] in "{(" else end + 1
    head = text[start:at]
    named = re.search(r"\(\s*(?:bool\s+)?(\w+)\s*(?:,[^()]*)?\)\s*=[^=]*$", head) or re.search(r"(?:\bbool\s+|^\s*)(\w+)\s*=[^=]*$", head)
    if named:
        return _tested(text, end, named.group(1))
    return bool(re.search(r"\brequire\s*\(\s*[\w.()\[\]]*$", head) and re.match(r"\.\s*send\b", text[at:]))


def _sends(text, at):
    """Can the low-level call at `at` carry the coin?"""
    m = CALL.match(text, at)
    if not m:
        return bool(re.match(r"\.\s*(?:send\b|call\s*\{[^}]*\bvalue\s*:)", text[at:]))
    if m.group(1) != "call":
        return False
    inner, depth, cut = text[m.end():_shut(text, m.end() - 1, "()") - 1], 0, [""]
    for c in inner:
        depth += (c == "(") - (c == ")")
        if c == "," and depth == 0:
            cut.append("")
        else:
            cut[-1] += c
    return len(cut) < 3 or not re.match(r"^\s*(?:0|0x0+)\s*$", cut[2])


# ── the rows ──
class Rows:
    """The answers the code gives, for one reading of a project. `index` is a whole index, with the functions."""

    def __init__(self, index, project, checks_, dep):
        self.seen = features.run(index, project, dep)
        self.code, self.features, self.blind = self.seen.pop("code"), self.seen["features"], self.seen["blind"]
        self.fns = index["functions"]
        self.own = [f for f in self.fns.values() if f.get("where") == "src" and f.get("contractKind") != "interface"]
        self.hits, self.rules = {}, checks_.get("rules", {})
        if isinstance(self.rules, list):
            self.rules = {r["id"]: r for r in self.rules}
        for h in checks_["hits"]:
            self.hits.setdefault(h["rule"], []).append(h)
        self.keys, self.places = {}, {}

    def key(self, row):
        """The name under which this row's answer is kept in `keys`, or nothing: many rows share one answer."""
        needs, checks_ = row.get("needs") or [], row.get("proved_by") or []
        if needs:
            k = "|".join(needs)
            if k not in self.keys:
                self.keys[k] = self._feature(needs)
            if self.keys[k]["state"] or not checks_:
                return k
        if checks_:
            strict = row["id"] in CLEAN_ONLY
            coin = "native" in needs
            k = "+".join(checks_) + ("!" if strict else "") + ("$" if coin else "")
            if k not in self.keys:
                self.keys[k] = self._checked(checks_, strict, coin)
            return k
        return ""

    # a feature that is not there
    def _feature(self, needs):
        there = [self.features[n] for n in needs if self.features[n]["state"] != "absent"]
        if there:
            f = next((x for x in there if x["state"] == "present"), there[0])
            t = f["traces"][0]
            return {"state": "", "found": {"title": f["title"], "sure": t["sure"], "file": t["file"], "line": t["line"], "what": t["what"]}}
        titles = [self.features[n]["title"] for n in needs]
        says = "No trace of " + (" and none of ".join([", none of ".join(titles[:-1]), titles[-1]]) if len(titles) > 1 else titles[0]) + " in the code"
        read = self.seen["read"]
        what = (f"read: the {features.count(read['functions'], 'function')} of the app in {features.count(read['files'], 'file')}"
                + (f", and what it uses of {features.count(read['libs'], 'library file')}" if read["libs"] else ""))
        lines = [origin.line("", 0, what)] + [origin.line("", 0, f"looked for {self.features[n]['looked']}: none stands there") for n in needs]
        for n in needs:
            a = self.features[n].get("also")
            if a:
                lines.append(origin.line(a["file"], a["line"], a["what"]))
        return {"state": "na", "proof": origin.proved(says, lines)}

    # a check that finds what the row asks about
    def _checked(self, names, strict, coin):
        if self.blind:
            b = self.blind[0]
            return {"state": "", "stuck": origin.stuck(b["file"], b["line"], b["what"])}
        lines, kinds, clean = [], set(), True
        for c in names:
            title = self.rules[c]["title"] if c in self.rules else c
            hits = self.hits.get(c, [])
            for h in hits:
                a = h.get("answer") or {}
                if a.get("state") != "ok" or a.get("stale"):
                    return {"state": "", "stuck": origin.stuck(h["file"], h["line"], f"the check `{c}` ({title}) finds this place, and it has no answer that stands")}
                if strict:
                    return {"state": "", "stuck": origin.stuck(h["file"], h["line"], f"the check `{c}` ({title}) finds this place. It has a written reason, and the row asks that no such place exists")}
                clean = False
                kinds.add(origin.written(a))
                lines.append(origin.line(h["file"], h["line"], f"`{c}`, {title}: {a.get('note') or 'this place was read, and it is right'}"))
            missed = self._beyond(c, hits, coin)
            if missed:
                return {"state": "", "stuck": origin.stuck(*missed)}
            if not hits:
                lines.append(origin.line("", 0, f"the check `{c}` ({title}) finds no place in the {features.count(len(self.own), 'function')} of the app"))
            lines.append(origin.line("", 0, f"the text of the app and of the library code it uses was searched for {SEARCH[c][1]}: " + (
                "nothing stands there that the check does not report" if c != "CALL-2" else "each one that can fail reverts the call" if not coin else "each one that carries the coin reverts the call when it fails")))
        said = " and ".join([", ".join(f"`{c}`" for c in names[:-1]), f"`{names[-1]}`"]) if len(names) > 1 else f"`{names[0]}`"
        says = (f"The check {said} finds no such place" if len(names) == 1 else f"The checks {said} find no such place") if clean else (
            f"Every place the {'check' if len(names) == 1 else 'checks'} {said} {'finds' if len(names) == 1 else 'find'} was read and answered")
        kind = "code" if clean else "builder" if "builder" in kinds else "ai"
        return {"state": "read", "checks": names, "proof": origin.proved(says, lines, kind)}

    def _span(self, f):
        return f["file"], f["line"], f["endLine"]

    def _beyond(self, check, hits, coin):
        """The first place of the kind the check looks for that the check did not report: (file, line, why, the text)."""
        k = (check, coin)
        if k in self.places:
            return self.places[k]
        pat = re.compile(SEARCH[check][0])
        reported = [self._span(self.fns[str(h["fn"])]) for h in hits if h.get("fn") is not None and str(h["fn"]) in self.fns]
        texts = [(f, 0, len(f.text), "") for f in self.code.src.values()] + [(f, a, b, why) for f, a, b, why in self.code.used]
        out, packed = None, 0
        for f, a, b, why in texts:
            for m in pat.finditer(f.text, a, b):
                line = f.line(m.start())
                if not why and any(f.path == p and x <= line <= y for p, x, y in reported):
                    continue
                if check == "HYG-4" and m.group(0) == "encodePacked":
                    packed += 1
                    if packed < 2:
                        continue
                if self._harmless(check, f, m, line, why, coin):
                    continue
                where = "library code the app " + ("uses" if why == "called" else "inherits" if why == "inherited" else "creates") if why else "the app"
                text = f.text.split("\n")[line - 1].strip()
                out = (f.path, line, {
                    "CALL-2": f"the reader does not see that {where} reverts when this call fails",
                    "DELEG-1": f"a delegatecall in {where}, and the reader does not know that its target is fixed",
                }.get(check, f"`{' '.join(m.group(0).split())[:60]}` stands here, in {where}, and the check `{check}` reads only the app's own functions"
                      if why else f"`{' '.join(m.group(0).split())[:60]}` stands here, and the check `{check}` did not report it"), text)
                break
            if out:
                break
        self.places[k] = out
        return out

    def _harmless(self, check, f, m, line, why, coin):
        """A match of the text that is not what the check is about."""
        text, at = f.text, m.start()
        if check == "ID-2":                        # a library asks whether a token, or the contract it calls, holds code
            asked = re.match(r"extcodesize\s*\(\s*(\w+)", text[at:]) or re.search(r"(\w+)\s*\)?\s*$", text[max(0, at - 40):at])
            return bool(why) and asked is not None and asked.group(1) in ("token", "target", "_token")
        if check == "GAS-4":
            return re.search(r"(?<![\w.])(?:call|staticcall|delegatecall|callcode)\s*\(\s*$", text[max(0, at - 24):at]) is not None
        if check == "BAL-1" and m.group(0).endswith("balance") and "." in m.group(0):
            return not self._is_address(text, at + 1)
        if check == "CALL-2":
            if not m.group(0).startswith(".") and not _in_assembly(text, at):
                return True                        # a function of the app that is called `call`
            if coin and not _sends(text, at):
                return True
            fn = next(((a, b) for _, _, a, b in f.functions if a <= at < b), (0, len(text)))
            return fails_whole(text[fn[0]:fn[1]], at - fn[0])
        if check == "GAS-2" and "gas" not in m.group(0):
            return not _in_assembly(text, at)
        if check == "DELEG-1" and not why:
            return any(g["file"] == f.path and q["line"] == line and features.depend._runs(q) == "fixed" for g in self.own for q in g["facts"])
        return False

    def _is_address(self, text, end):
        """What stands before `.balance`: an address, or a record with a field of that name? Unknown counts as an address."""
        head = text[max(0, end - 200):end].rstrip()
        if head.endswith(")"):
            return True
        while head.endswith("]"):
            depth = 0
            for i in range(len(head) - 1, -1, -1):
                depth += (head[i] == "]") - (head[i] == "[")
                if depth == 0:
                    head = head[:i].rstrip()
                    break
            else:
                return True
        name = re.search(r"(\w+)$", head)
        if not name or name.group(1) in ("this", "sender", "origin", "coinbase"):
            return True
        typed = re.compile(r"\baddress\b(?:\s+payable)?(?:\s*\[\s*\w*\s*\])*(?:\s*\w*\))*(?:\s+(?:public|private|internal|immutable|constant|memory|storage|calldata|transient|indexed|payable))*\s+" + re.escape(name.group(1)) + r"\b")
        return any(typed.search(x.text) for x in [*self.code.src.values(), *self.code.libs.values()])
