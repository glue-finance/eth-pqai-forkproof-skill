"""Which places of the audit checks the code settles by itself, each with its proof.

A check marks a pattern. For some patterns the compiler's tree holds the whole answer: the number that is cut was compared
one line above, every caller refuses when the call failed, the address that must hold code is refused when it does not.
`run` tries each marked place and writes on its fact one of two things, or nothing:

  proof        `origin.proved`: the sentence, and every line of code it rests on
  proof        `origin.stuck`: the one line the reader could not follow, or the one that keeps the proof from closing

A place without either was not tried, or the reader has nothing to say that helps: it stays a question, as before. A
proof is written only when every step of it was read. A step taken on trust is never a proof: a name that sounds right, a
comment, a call into code the reader does not see. When two readings are possible the worse one is taken.
"""
import re

import circles
import locks
import origin
import outcomes
import patterns
import texts
import values
import words
from values import bare, big, ends, tstr, upto


# a library's or a project's own multiply-then-divide, by its usual names
HELPER = re.compile(r"^(full)?mul_?div|^md512", re.I)
SETUP = re.compile(r"^(init|initialize|initialise|setup|__\w*init)\w*$", re.I)


def run(told, trees, functions, contracts, new_compiler):
    """`told`: every fact the walk noted in the project's own code, as (fact, its node, the function's node, the file's
    Source, the function's record). `trees`: see values.World.

    Written on the facts: `by`, {rule: proof or open step}, and `cause`, {rule: the one thing the answer waits for}. Written on
    a function's record: `by`, for a question about the whole function, and `answersText`, the proof that everything marked in it is a note
    (texts.py)."""
    world = values.World(trees, new_compiler)
    d = Decide(world, trees, functions, contracts)
    mine = [t for t in told if t[4]["contractKind"] != "interface"]
    left = []
    for t in mine:
        q, node, n, f, r = t
        for rule, try_ in d.tries.get(q["k"], ()):
            got = try_(q, node, n, f, r)
            if got:
                q.setdefault("by", {})[rule] = got
            if not (got and got["decided"]) and q["k"] in ("downcast", "unchecked", "muldiv"):
                left.append((t, rule, try_))
    d.helped(left, trees)
    shown = texts.Texts(world, functions, d.after)
    for fid, r in functions.items():
        if r["where"] != "src" or r["contractKind"] == "interface":
            continue
        note = shown.note(fid) if r["facts"] else None
        if note:
            r["answersText"] = note
        # the reader adds the writes made after a call inside another function once it knows them all: they come without a node
        for q in r["facts"]:
            if q["k"] == "writeAfterCall":
                proof, cause = d.locks.late(fid, q)
                if proof:
                    q.setdefault("by", {})["RE-1"] = proof
                if cause:
                    q.setdefault("cause", {})["RE-1"] = cause
        if r.get("entry") and r["mutability"] not in ("view", "pure") and SETUP.match(r["name"]) and r["writes"]:
            got = d.patterns.once(fid)
            if got:
                r.setdefault("by", {})["ACC-1"] = got


class Decide:
    def __init__(self, world, trees, functions, contracts):
        self.w, self.functions, self.contracts = world, functions, contracts
        self.words = words.Words(world, trees)
        self.after = outcomes.Outcomes(world, functions, contracts)
        self.locks = locks.Locks(world, functions, contracts, self.after)
        self.patterns = patterns.Patterns(world, functions, contracts, self.after)
        self.circles = circles.Circles(world, self.words.blind)
        p, a = self.patterns, self.after
        self.tries = {"downcast": [("MATH-3", self.cut)], "tscast": [("TIME-2", self.short)], "unchecked": [("MATH-4", self.wraps)], "muldiv": [("MATH-1", self.product)],
                      "divmul": [("MATH-2", p.grid)], "lowcall": [("CALL-2", a.low)], "try": [("CALL-1", a.tries)], "codecheck": [("ID-2", a.code)],
                      "tstore": [("STORE-1", a.mark)], "encodePacked": [("HYG-4", p.packed)], "valuecall": [("LIVE-3", p.coin)],
                      "extcall": [("TOK-2", p.outward), ("LIVE-2", p.loop)], "safeerc": [("TOK-2", p.outward), ("LIVE-2", p.loop)]}

    def helped(self, left, trees):
        """The questions about a number that would be settled if a multiply-then-divide of the project keeps its word: they all
        wait for that one function."""
        them = [i for i, n in self.w.fns.items() if n.get("nodeType") == "FunctionDefinition" and n.get("body") and HELPER.search(n.get("name") or "")
                and len(self.w.kin.get(i, [i])) == 1 and [tstr(p) for p in (n.get("parameters") or {}).get("parameters") or []] == ["uint256"] * 3
                and [tstr(p) for p in (n.get("returnParameters") or {}).get("parameters") or []] == ["uint256"]]
        if not them or not left:
            return
        w = self.w.supposing(them)
        d = Decide(w, trees, self.functions, self.contracts)
        for (q, node, n, f, r), rule, _ in left:
            got = next(try_ for k, try_ in d.tries[q["k"]] if k == rule)(q, node, n, f, r)
            if got and got["decided"]:
                ids = [i for i, says in w.assume.items() if any(x["says"] == says for x in got["lines"])]
                if ids:
                    q.setdefault("cause", {})[rule] = {"kind": "helper", "ids": ids}

    def lines(self, why, *more):
        return [origin.line(p, n, s) for p, n, s in why] + [origin.line(p, n, s) for p, n, s in more]

    def short(self, q, node, n, f, r):
        """TIME-2: the seconds in 32 bits or fewer. They do not fit for ever, so the proof is about every line that reads them."""
        got = self.cut(q, node, n, f, r)
        return got if got and got["decided"] else self.circles.clock(q, node, n, f, r)

    # ── MATH-3: a number put into a narrower type ──
    def cut(self, q, node, n, f, r):
        s = self.w.summary(n["id"])
        got = s.casts.get(node["id"]) if s else None
        if not got:
            return None
        v, to = got[0], tstr(node)
        lim = ends(to)
        if v and lim[0] <= v[0] and v[1] <= lim[1]:
            low = f"between {big(v[0])} and {big(v[1])}" if v[0] < 0 else big(v[1]) if big(v[1]).startswith("below") else f"at most {big(v[1])}"
            return origin.proved(f"Nothing is lost: the value is {low}, and a `{to}` holds {'from ' + big(lim[0]) + ' ' if lim[0] < 0 else 'up '}to {big(lim[1])}.",
                                 self.lines(v[2], (f.path, f.line_of(node["src"]), f"`{s.txt(node)}`: the value is put into a `{to}` here")))
        here = (f.path, f.line_of(node["src"]))
        hashed = self.from_hash(node, n)
        if hashed:
            return origin.proved("Cut on purpose: an address made from a hash is, by its definition, the last 160 bits of the hash.",
                                 self.lines((), here + (f"`{s.txt(node)}`: the hash is cut to 160 bits and used as an address, on this line and nowhere else",)))
        got = self.words.field(node["arguments"][0], s, lim[1].bit_length()) if lim[0] == 0 else None
        if got:
            a, b, above, lines, _ = got
            return origin.proved(f"Cut on purpose: the word holds several numbers, and this takes out whole the one in bits {a} to {b - 1}." if above else
                                 f"Nothing is lost: no line that writes this word can fill a bit above bit {b - 1}.",
                                 self.lines(lines, here + (f"`{s.txt(node)}` takes bits {a} to {b - 1}; no value written to this word lies across either end",)))
        return origin.stuck(*here, f"the reader found no line that keeps `{s.txt(node['arguments'][0])}` inside a `{to}`" + (f": by what it read, the value is {upto(v[1])}" if v and v[1] > lim[1] else ""))

    def from_hash(self, node, n):
        """`address(uint160(uint256(keccak256(…))))`: the cut that makes an address of a hash, and nothing else."""
        if tstr(node) != "uint160":
            return False
        a = bare(node["arguments"][0])
        if a.get("kind") != "typeConversion" or tstr(a) != "uint256":
            return False
        h = bare(a["arguments"][0])
        if h.get("nodeType") != "FunctionCall" or bare(h.get("expression")).get("name") != "keccak256":
            return False
        up = self.parent(n, node)
        return up is not None and up.get("kind") == "typeConversion" and tstr(up) in ("address", "address payable")

    def parent(self, n, node):
        """The expression a node stands in, without the parentheses around it."""
        stack = [(n, None)]
        while stack:
            x, p = stack.pop()
            if isinstance(x, list):
                stack.extend((y, p) for y in x)
            elif isinstance(x, dict):
                if x is node:
                    return p
                q = p if x.get("nodeType") == "TupleExpression" and len(x.get("components") or []) == 1 else x if x.get("nodeType") else p
                stack.extend((v, q) for v in x.values() if isinstance(v, (dict, list)))
        return None

    # ── MATH-4: arithmetic the compiler does not check ──
    def wraps(self, q, node, n, f, r):
        s = self.w.summary(n["id"])
        if not s or not s.ops:
            return None
        why, bad, on_purpose, refused = (), None, 0, 0
        for i, o in sorted(s.ops.items(), key=lambda kv: s.line(kv[1][1])):
            circle = self.circles.wraps(o[1], f, n["id"]) if not o[0] else None
            if circle:
                why, on_purpose = values.join_why(why, circle), on_purpose + 1
            elif not o[0]:
                bad = bad or o
            elif s.caught.get(o[1]["id"]) in o[5]:
                refused += 1
                why = values.join_why(why, ((f.path, s.line(o[1]), f"`{s.txt(o[1])}` can wrap, and the result is tested before it is used"),), o[5])
            else:
                why = values.join_why(why, o[5] if len(o) > 5 else (), ((f.path, s.line(o[1]), f"`{s.txt(o[1])}` cannot leave its type here"),))
        if bad:
            return origin.stuck(f.path, s.line(bad[1]), f"`{s.txt(bad[1])}`: the reader found no line that keeps this from " + ("losing bits at the top" if bad[2] == "<<" else "wrapping"))
        rest = " No other unchecked operation can wrap." if len(s.ops) > refused + on_purpose else ""
        return origin.proved("None of the unchecked operations can wrap." if not on_purpose and not refused else
                             ("A sum that wrapped is refused before anything uses it." + ("" if on_purpose else rest) + (" " if on_purpose else "") if refused else "")
                             + ("What wraps here wraps on purpose, and the answer stays right: a running total and its earlier copies." + rest if on_purpose else ""), self.lines(why))

    # ── MATH-1: a product that is divided ──
    def product(self, q, node, n, f, r):
        s = self.w.summary(n["id"])
        e = bare(node)
        l = bare(e.get("leftExpression"))
        got = s.prods.get(l.get("id")) if s else None
        if not got or got[0] is None:
            return None
        v, why = got
        lim = ends(tstr(l))
        if lim[0] <= v[0] and v[1] <= lim[1]:
            return origin.proved(f"The product cannot overflow: it is {upto(v[1])}, and a `{tstr(l)}` holds up to {big(lim[1])}. The division rounds {'down' if v[0] >= 0 else 'towards zero'}, by less than one unit of the result.",
                                 self.lines(why, (f.path, s.line(l), f"`{s.txt(l)}` is the product")))
        return origin.stuck(f.path, s.line(l), f"the reader found no line that keeps the product `{s.txt(l)}` inside a `{tstr(l)}`")
