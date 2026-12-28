"""Which marked places stand in code that only reads, and whose answer nobody outside can pay on: they are notes, not questions.

A cast that cuts a number in a function that draws a picture spoils the picture. The same cast in a function that answers a
price is a loss for whoever trusts the price. The two look alike at the marked line, so the answer is read from who can
reach the line from outside, and from what those functions answer:

  1. the function the line stands in only reads: it is declared `view` or `pure`, or `onlyReads` proves it (effects.py);
  2. every function an outside caller can start that reaches it only reads too. One that writes books what the line answers;
  3. each of those answers text and nothing else, by the types it returns.

What the types say, one by one (3):

  text             `string`, and a list of it
  bytes            only when nothing that runs builds them from numbers: no `abi.encode…`, no `bytes.concat`, no assembly. An
                   image or a metadata file read as it was stored stays text
  everything else  a number an outside caller may pay on: every `uint` and `int`, `bytesN`, an address, a structure, a list. A
                   `bool` too: from its type nobody can tell a flag that is shown from one another contract acts on
  no answer        a function that only reads and answers nothing exists to refuse: another contract acts on that

Assembly that ends the call with an answer of its own (`return`) can answer anything, whatever the type says: it keeps the question.
A `fallback` answers whatever the code behind it answers, so it keeps the question. So does an external function of a library:
the contract that hands its call on answers for it. A place no outside caller reaches keeps the question as well: the reader does
not know who the line answers to.
"""
import re

import origin
from locks import hands_back
from outcomes import walk
from values import bare, tstr

TEXT = re.compile(r"string(\[\d*\])*( |$)")


class Texts:
    def __init__(self, world, functions, after):
        self.w, self.functions, self.after = world, functions, after
        self.doors = [i for i, r in functions.items() if self.outside(i, r)]
        self.kept, self.made = {}, {}
        self.by = {}
        for e in self.doors:
            for i in after.reaches(e):
                self.by.setdefault(i, []).append(e)

    def outside(self, i, r):
        n = self.w.fns.get(i)
        return bool(n) and n.get("nodeType") == "FunctionDefinition" and bool(n.get("body")) and r["where"] == "src" and r["contractKind"] != "interface" \
            and n.get("visibility") in ("external", "public") and n.get("kind") != "constructor"

    def reads(self, i):
        """The line that says a function only reads, or None."""
        r, n, f = self.functions[i], self.w.fns[i], self.w.file_of[i]
        if r["mutability"] in ("view", "pure"):
            return origin.line(f.path, f.line_of(n["src"]), f"`{self.after.name(i)}` is declared `{r['mutability']}`: it changes nothing")
        got = r.get("onlyReads") or {}
        return origin.line(f.path, f.line_of(n["src"]), f"`{self.after.name(i)}` is not declared `view`, and every line it runs only reads: {got.get('says', '')}") if got.get("decided") else None

    def answers(self, e):
        """The line that says a function answers text and nothing else, or None."""
        n, f = self.w.fns[e], self.w.file_of[e]
        ps = (n.get("returnParameters") or {}).get("parameters") or []
        if not ps or n.get("kind") in ("fallback", "receive") or self.functions[e]["contractKind"] == "library" or any(hands_back(self.w.fns.get(i) or {}) for i in self.after.reaches(e)):
            return None
        for p in ps:
            if not TEXT.match(tstr(p)) and not (re.match(r"bytes( |$)", tstr(p)) and not self.builds(e)):
                return None
        return origin.line(f.path, f.line_of(n["src"]), f"`{self.after.name(e)}` answers {' and '.join(sorted({'`' + tstr(p).split(' ')[0] + '`' for p in ps}))}: text, and no number somebody else could pay on")

    def builds(self, e):
        """Can the bytes a function answers hold a number it worked out?"""
        if e not in self.made:
            self.made[e] = any(y.get("nodeType") == "InlineAssembly" or y.get("nodeType") == "MemberAccess" and
                               ((y.get("memberName") or "").startswith("encode") and bare(y.get("expression")).get("name") == "abi" or y.get("memberName") == "concat")
                               for i in self.after.reaches(e) for y in walk(self.w.fns.get(i) or {}))
        return self.made[e]

    def note(self, fid):
        """The proof that a place in this function is a note, or None."""
        if fid not in self.kept:
            self.kept[fid] = self._note(fid)
        return self.kept[fid]

    def _note(self, fid):
        if fid not in self.w.fns or not self.by.get(fid):
            return None
        lines = [self.reads(fid)]
        for e in self.by[fid]:
            lines += [self.reads(e), self.answers(e)] if e != fid else [self.answers(e)]
        if not all(lines):
            return None
        seen = []
        seen = [x for x in lines if x not in seen and not seen.append(x)]
        return origin.proved("A note, and no question: this code only reads, and what can be called from outside to reach it answers text. Nobody is paid by it.", seen)
