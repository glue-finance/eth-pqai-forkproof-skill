"""A small reader of JavaScript and TypeScript, for the tests a project writes in them (scripted.py).

It turns the text of a file into statements and expressions, in the few shapes scripted.py follows: a call, a name, a member
of a thing, a function, a class, a list, an object, a text. Comments are skipped; a text, a template text and a regular
expression are one piece each, so that a word inside them is never taken for code. What stands between `${` and `}` of a
template text is code and is read as code. A type of TypeScript is passed over, and only its first name is kept.

It never runs the file and it is no checker: what it does not understand becomes a piece with no meaning (`x`), with the calls
inside it still in their places. A file whose brackets do not close as this reader counts them is not read at all
(`Unreadable`), because a reader that lost its place would tie calls to the wrong test.

The shapes, each a tuple whose first item is its kind:

  ("n", name, at)              a name                    ("s", text, at)            a text
  ("a", thing, name, at)       a member: thing.name      ("t", text, parts, at)     a template text and the code in it
  ("i", thing, key, at)        thing[key]                ("r", source, at)          a regular expression
  ("c", what, args, at, new)   a call                    ("l", items, at)           a list
  ("f", Fn)                    a function                ("o", rows, at)            an object: (key or None, value)
  ("k", Cls)                   a class                   ("?", parts)               one of several values
  ("=", to, value, at)         an assignment             ("as", value, type)        a value with a written type
  ("spread", value)            ...value                  ("kw", name, value)        a named argument (Python)
  ("d", digits)                a number
  ("x", parts)                 anything else, with its parts

  ("let", to, value, type, at) ("e", value) ("ret", value) ("fn", Fn) ("cl", Cls) ("block", rows) ("if", test, rows, rows)
  ("for", to, over, rows) ("try", rows, to, rows, rows) ("throw", value) ("imp", [(here, there)], module, at)
  ("exp", [(here, there)], module or None) ("with", [(value, to)], rows) ("assert", value)
"""
import bisect
import re

NOTHING = ("x", ())
_W = r"[A-Za-z_$\u00aa-\u2027\u202a-\ufefe\uff00-\uffff]"
_TOKEN = re.compile(r"""
    (?P<w>[ \t\r\f\v\u00a0\ufeff]+|//[^\n]*)
  | (?P<l>[\n\u2028\u2029])
  | (?P<c>/\*.*?\*/)
  | (?P<n>\#?""" + _W + r"""(?:""" + _W + r"""|\d)*)
  | (?P<s>"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')
  | (?P<d>(?:0[xXbBoO][\da-fA-F_]+|\d[\d_]*(?:\.[\d_]*)?(?:[eE][+-]?\d+)?|\.\d[\d_]*(?:[eE][+-]?\d+)?)n?)
  | (?P<p>\.\.\.|=>|===|!==|==|!=|<=|>=|&&=|\|\|=|\?\?=|&&|\|\||\?\?|\?\.(?!\d)|\+\+|--|\*\*=|\*\*|[-+*%&|^]=|<<=|<<|.)
""", re.X | re.S)
_REGEX = re.compile(r"/(?![*/])(?:[^/\\\n\[]|\\.|\[(?:[^\]\\\n]|\\.)*\])+/[A-Za-z]*")
_TEXT = re.compile(r"(?:[^`\\$]|\\.|\$(?!\{))*", re.S)
_ESCAPE = re.compile(r"\\(?:u\{([0-9a-fA-F]+)\}|u([0-9a-fA-F]{4})|x([0-9a-fA-F]{2})|(.))", re.S)
_CLOSES = {")": "(", "]": "[", "}": "{"}
_BEFORE_REGEX = {"return", "typeof", "case", "in", "of", "delete", "void", "throw", "new", "else", "do", "await", "yield", "instanceof"}
_BINARY = {"+", "-", "*", "/", "%", "**", "&", "|", "^", "&&", "||", "??", "==", "!=", "===", "!==", "<", ">", "<=", ">=", "<<"}
_COMPOUND = {"+=", "-=", "*=", "/=", "%=", "**=", "&=", "|=", "^=", "<<=", "&&=", "||=", "??="}
_MODIFIERS = {"static", "public", "private", "protected", "readonly", "override", "abstract", "declare", "async", "get", "set", "accessor"}
_CONSTANTS = {"true", "false", "null", "undefined", "NaN", "Infinity"}
TESTS = {"it", "test", "specify"}


class Unreadable(Exception):
    """The file cannot be read to its end; the sentence says why."""


class Fn:
    """A function as it is written: its parameters (where each goes, its default, its type, whether it is also a member of the
    object), its rows, and what a decorator or a keyword says of it."""
    __slots__ = ("params", "rows", "at", "end", "name", "arrow", "kind", "marks", "says")

    def __init__(self, params, rows, at, end, name="", arrow=False, kind="", marks=(), says=""):
        self.params, self.rows, self.at, self.end, self.name = params, rows, at, end, name
        self.arrow, self.kind, self.marks, self.says = arrow, kind, marks, says


class Cls:
    __slots__ = ("name", "base", "methods", "fields", "at", "end", "marks", "says")

    def __init__(self, name, base, methods, fields, at, end, marks=(), says=""):
        self.name, self.base, self.methods, self.fields, self.at, self.end, self.marks, self.says = name, base, methods, fields, at, end, marks, says


def _plain(text):
    """What a written text says: its escapes undone."""
    def one(m):
        code = m.group(1) or m.group(2) or m.group(3)
        if code:
            n = int(code, 16)
            return chr(n) if n < 0x110000 and not 0xD800 <= n < 0xE000 else "?"
        c = m.group(4)
        return {"n": "\n", "t": "\t", "r": "\r", "\n": ""}.get(c, c)
    return _ESCAPE.sub(one, text) if "\\" in text else text


class Text:
    """The pieces of one file: K their kinds (n name, s text, d number, r regular expression, T and E the ends of a template
    text, p anything else), V what they say, P where they stand, L whether a new line begins before them, M the other end of a
    bracket."""

    def __init__(self, text):
        self.text = text
        self.lines = [m.start() for m in re.finditer("\n", text)]
        self.K, self.V, self.P, self.L, self.M = K, V, P, L, M = [], [], [], [], []
        match, pos, end, fresh, open_ = _TOKEN.match, 0, len(text), True, []

        def put(k, v, at, other=-1):
            K.append(k)
            V.append(v)
            P.append(at)
            L.append(fresh)
            M.append(other)

        def template(at):
            """The words of a template text from `at` on: to its end, or to the code it holds."""
            m = _TEXT.match(text, at)
            to = m.end()
            if to >= end:
                raise Unreadable(f"a template text opens on line {self.line(P[open_[-1]])} and does not close")
            if text[to] == "`":
                t = open_.pop()
                V[t] = text[P[t] + 1:to]
                put("E", "`", to, t)
                M[t] = len(K) - 1
                return to + 1
            open_.append(len(K))
            put("p", "${", to)
            return to + 2

        if text.startswith("#!"):
            pos = text.find("\n") if "\n" in text else end
        while pos < end:
            m = match(text, pos)
            if m is None:                                   # nothing is left out by the pattern but an odd sign
                pos += 1
                continue
            g, at = m.lastgroup, pos
            pos = m.end()
            if g == "w":
                continue
            if g == "l":
                fresh = True
                continue
            if g == "c":
                fresh = fresh or "\n" in m.group()
                continue
            v = m.group()
            if g == "s":
                put("s", _plain(v[1:-1]), at)
            elif g != "p":
                put(g, v, at)
            elif v == "/":
                if text.startswith("/*", at):
                    raise Unreadable(f"a comment opens on line {self.line(at)} and does not close")
                r = _REGEX.match(text, at) if self._regex_here(fresh) else None
                if r:
                    put("r", r.group()[1:r.group().rindex("/")], at)
                    pos = r.end()
                elif text.startswith("/=", at):
                    put("p", "/=", at)
                    pos = at + 2
                else:
                    put("p", "/", at)
            elif v == "`":
                open_.append(len(K))
                put("T", "", at)
                fresh = False
                pos = template(pos)
            elif v in "([{":
                open_.append(len(K))
                put("p", v, at)
            elif v in ")]}":
                o = open_.pop() if open_ else -1
                if o < 0 or V[o] != _CLOSES[v] and not (v == "}" and V[o] == "${"):
                    raise Unreadable(f"the `{v}` on line {self.line(at)} closes nothing that this reader saw open")
                put("p", v, at, o)
                M[o] = len(K) - 1
                if V[o] == "${":
                    fresh = False
                    pos = template(pos)
            elif v not in "\"'":
                put("p", v, at)
            fresh = False
        if open_:
            raise Unreadable(f"what opens on line {self.line(P[open_[-1]])} does not close")

    def _regex_here(self, fresh):
        """Can a regular expression begin here? A division needs a value before it."""
        K, V = self.K, self.V
        if not K:
            return True
        k, v = K[-1], V[-1]
        if k == "n":
            return v in _BEFORE_REGEX and not (len(V) > 1 and V[-2] == ".")
        if k != "p":
            return False
        if v == ")":
            o = self.M[-1]
            return o > 0 and K[o - 1] == "n" and V[o - 1] in ("if", "while", "for", "with")
        return fresh if v == "}" else v not in ("]", "++", "--")

    def line(self, at):
        return bisect.bisect_left(self.lines, at) + 1


class Reader:
    """The statements of one file."""

    def __init__(self, text):
        t = self.t = Text(text)
        self.K, self.V, self.P, self.L, self.M = t.K, t.V, t.P, t.L, t.M
        self.n = len(t.K)
        # a file ends anywhere: nothing after its last piece is asked for
        for a, v in ((t.K, "p"), (t.V, ""), (t.P, len(text)), (t.L, True), (t.M, -1)):
            a.extend([v] * 4)

    def rows(self):
        return self._rows(0, self.n)

    def line(self, at):
        return self.t.line(at)

    # ── statements ──
    def _rows(self, i, end):
        out = []
        while i < end:
            i = max(self._row(i, end, out), i + 1)
        return out

    def _row(self, i, end, out):
        K, V = self.K, self.V
        k, v = K[i], V[i]
        if k == "p":
            if v == ";":
                return i + 1
            if v == "{":
                out.append(("block", self._rows(i + 1, self.M[i])))
                return self.M[i] + 1
            if v == "@":
                return self._decorator(i, end)
        elif k == "n":
            to = getattr(self, "_on_" + v, None) if v in _ROWS else None
            if to is not None:
                j = to(i, end, out)
                if j is not None:
                    return j
            if V[i + 1] == ":" and K[i + 1] == "p" and i + 1 < end:           # a label
                return i + 2
        node, i = self._sequence(i, end)
        out.append(("e", node))
        return i

    def _decorator(self, i, end):
        node, j = self._chain(self._name(i + 1), i + 2, end) if self.K[i + 1] == "n" else (None, i + 1)
        return j

    def _name(self, i):
        return ("n", self.V[i], self.P[i])

    def _on_const(self, i, end, out):
        K, V = self.K, self.V
        if not (K[i + 1] == "n" or K[i + 1] == "p" and V[i + 1] in ("{", "[")) or V[i + 1] in ("in", "of", "instanceof"):
            return None
        i += 1
        if V[i] == "enum" and K[i + 1] == "n":
            return self._past(i + 2, end)
        while i < end:
            at = self.P[i]
            to, i = self._target(i, end)
            typ, node = "", None
            if V[i] == "!" and i < end:
                i += 1
            if V[i] == ":" and K[i] == "p" and i < end:
                typ, i = self._type(i + 1, end)
            if V[i] == "=" and K[i] == "p" and i < end:
                node, i = self._assign(i + 1, end)
            out.append(("let", to, node, typ, at))
            if i < end and V[i] == "," and K[i] == "p":
                i += 1
                continue
            break
        return i

    _on_let = _on_var = _on_using = _on_const

    def _target(self, i, end):
        """Where a value goes: a name, or the names inside `{ }` or `[ ]`."""
        if self.K[i] == "p" and self.V[i] in ("{", "["):
            return self._primary(i, end)
        return self._name(i), i + 1

    def _on_function(self, i, end, out):
        if self.K[i + 1] == "n" or self.V[i + 1] == "*":
            fn, j = self._function(i, end)
            out.append(("fn", fn))
            return j
        return None

    def _on_async(self, i, end, out):
        if self.V[i + 1] == "function" and self.K[i + 1] == "n" and not self.L[i + 1]:
            return self._on_function(i + 1, end, out)
        return None

    def _on_class(self, i, end, out):
        cls, j = self._class(i, end)
        out.append(("cl", cls))
        return j

    def _on_abstract(self, i, end, out):
        return self._on_class(i + 1, end, out) if self.V[i + 1] == "class" and self.K[i + 1] == "n" else None

    def _on_if(self, i, end, out):
        if self.V[i + 1] != "(":
            return None
        m = self.M[i + 1]
        test, _ = self._sequence(i + 2, m)
        yes, no = [], []
        i = self._row(m + 1, end, yes) if m + 1 < end else end
        if i < end and self.K[i] == "n" and self.V[i] == "else":
            i = self._row(i + 1, end, no) if i + 1 < end else end
        out.append(("if", test, yes, no))
        return i

    def _on_for(self, i, end, out):
        K, V = self.K, self.V
        i += 1
        if V[i] == "await" and K[i] == "n":
            i += 1
        if V[i] != "(":
            return None
        m, a, rows = self.M[i], i + 1, []
        if K[a] == "n" and V[a] in ("const", "let", "var"):
            to, j = self._target(a + 1, m)
            if j < m and K[j] == "n" and V[j] in ("of", "in"):
                over, _ = self._sequence(j + 1, m)
                i = self._row(m + 1, end, rows) if m + 1 < end else end
                out.append(("for", to, over if V[j] == "of" else NOTHING, rows))
                return i
        rows += self._rows(a, m)
        i = self._row(m + 1, end, rows) if m + 1 < end else end
        out.append(("for", None, NOTHING, rows))
        return i

    def _on_while(self, i, end, out):
        if self.V[i + 1] != "(":
            return None
        m = self.M[i + 1]
        test, _ = self._sequence(i + 2, m)
        rows = [("e", test)]
        i = self._row(m + 1, end, rows) if m + 1 < end else end
        out.append(("for", None, NOTHING, rows))
        return i

    def _on_do(self, i, end, out):
        rows = []
        i = self._row(i + 1, end, rows)
        if i < end and self.K[i] == "n" and self.V[i] == "while" and self.V[i + 1] == "(":
            i = self.M[i + 1] + 1
        out.append(("for", None, NOTHING, rows))
        return i

    def _on_switch(self, i, end, out):
        if self.V[i + 1] != "(":
            return None
        m = self.M[i + 1]
        test, _ = self._sequence(i + 2, m)
        if self.V[m + 1] != "{":
            return m + 1
        out.append(("if", test, self._rows(m + 2, self.M[m + 1]), []))
        return self.M[m + 1] + 1

    def _on_case(self, i, end, out):
        node, j = self._sequence(i + 1, end)
        out.append(("e", node))
        return j + 1 if self.V[j] == ":" else j

    def _on_default(self, i, end, out):
        return i + 2 if self.V[i + 1] == ":" else None

    def _on_try(self, i, end, out):
        K, V, M = self.K, self.V, self.M
        if V[i + 1] != "{":
            return None
        body, to, caught, last = self._rows(i + 2, M[i + 1]), None, [], []
        i = M[i + 1] + 1
        if i < end and K[i] == "n" and V[i] == "catch":
            i += 1
            if V[i] == "(":
                to, _ = self._target(i + 1, M[i])
                i = M[i] + 1
            if V[i] == "{":
                caught = self._rows(i + 1, M[i])
                i = M[i] + 1
        if i < end and K[i] == "n" and V[i] == "finally" and V[i + 1] == "{":
            last = self._rows(i + 2, M[i + 1])
            i = M[i + 1] + 1
        out.append(("try", body, to, caught, last))
        return i

    def _on_return(self, i, end, out):
        if i + 1 >= end or self.L[i + 1] or self.V[i + 1] in (";", "}") and self.K[i + 1] == "p":
            out.append(("ret", NOTHING))
            return i + 1
        node, j = self._sequence(i + 1, end)
        out.append(("ret", node))
        return j

    def _on_throw(self, i, end, out):
        node, j = self._sequence(i + 1, end)
        out.append(("throw", node))
        return j

    def _on_break(self, i, end, out):
        return i + 1

    _on_continue = _on_debugger = _on_break

    def _on_type(self, i, end, out):
        """`type Name = ...` says nothing at run time."""
        if self.K[i + 1] != "n" or self.L[i + 1] or self.V[i + 2] not in ("=", "<"):
            return None
        i += 2
        if self.V[i] == "<":
            i = self._angle(i)
        return self._type(i + 1, end)[1] if i > 0 and self.V[i] == "=" else None

    def _on_interface(self, i, end, out):
        return self._past(i + 2, end) if self.K[i + 1] == "n" and not self.L[i + 1] else None

    _on_enum = _on_interface

    def _on_namespace(self, i, end, out):
        if self.K[i + 1] not in ("n", "s") or self.L[i + 1]:
            return None
        return self._past(i + 2, end)

    _on_module = _on_namespace

    def _on_declare(self, i, end, out):
        if self.K[i + 1] != "n" or self.L[i + 1]:
            return None
        if self.V[i + 1] in ("const", "let", "var", "function", "class", "abstract"):
            j = i + 2
            while j < end and not self.L[j] and self.V[j] != ";":
                j = self.M[j] + 1 if self.V[j] in ("(", "{", "[") else j + 1
            return j
        return self._past(i + 1, end)

    def _past(self, i, end):
        """Past the next `{ }`."""
        while i < end and not (self.K[i] == "p" and self.V[i] in ("{", ";")):
            i = self.M[i] + 1 if self.K[i] == "p" and self.V[i] in ("(", "[") else i + 1
        return self.M[i] + 1 if i < end and self.V[i] == "{" else i + 1

    def _listed(self, i):
        """The names between `{` and `}` of an import or an export: [(the name before `as`, the one after it)]."""
        out, end, i = [], self.M[i], i + 1
        while i < end:
            if self.K[i] in ("n", "s"):
                if self.V[i] == "type" and self.K[i + 1] == "n" and self.V[i + 1] != "as":
                    i += 1
                a = b = self.V[i]
                if self.V[i + 1] == "as" and i + 2 < end:
                    b = self.V[i + 2]
                    i += 2
                out.append((a, b))
            i += 1
        return out

    def _on_import(self, i, end, out):
        K, V, at = self.K, self.V, self.P[i]
        if V[i + 1] in ("(", ".") and K[i + 1] == "p":
            return None
        i += 1
        names = []
        if K[i] == "n" and V[i] == "type" and (K[i + 1] == "n" and V[i + 1] != "from" or V[i + 1] in ("{", "*")):
            i += 1
        while i < end and K[i] != "s":
            if K[i] == "n" and V[i] == "from":
                pass
            elif K[i] == "n":
                if V[i + 1] == "=" and V[i + 2] == "require":
                    m = i + 3
                    out.append(("imp", [(V[i], "*")], V[m + 1] if K[m + 1] == "s" else "", at))
                    return self.M[m] + 1 if V[m] == "(" else m
                names.append((V[i], "default"))
            elif V[i] == "*" and V[i + 1] == "as":
                names.append((V[i + 2], "*"))
                i += 2
            elif V[i] == "{":
                names += [(b, a) for a, b in self._listed(i)]
                i = self.M[i]
            elif V[i] != ",":
                return i + 1
            i += 1
        if i < end:
            out.append(("imp", names, V[i], at))
            i += 1
            if i < end and K[i] == "n" and V[i] in ("with", "assert") and V[i + 1] == "{":
                i = self.M[i + 1] + 1
        return i

    def _on_export(self, i, end, out):
        K, V = self.K, self.V
        i += 1
        if K[i] == "p" and V[i] == "{":
            names, j = self._listed(i), self.M[i] + 1
            where = V[j + 1] if V[j] == "from" and K[j + 1] == "s" else None
            out.append(("exp", names, where))
            return j + 2 if where is not None else j
        if V[i] == "*" and K[i] == "p":
            name = None
            if V[i + 1] == "as":
                name, i = V[i + 2], i + 2
            if V[i + 1] == "from" and K[i + 2] == "s":
                out.append(("exp", [("*", name or "*")], V[i + 2]))
                return i + 3
            return i + 1
        if V[i] == "default" and K[i] == "n":
            node, j = self._assign(i + 1, end)
            out.append(("let", ("n", "default", self.P[i]), node, "", self.P[i]))
            if node[0] in ("f", "k") and node[1].name:
                out.append(("let", ("n", node[1].name, self.P[i]), node, "", self.P[i]))
            out.append(("exp", [("default", "default")], None))
            return j
        if V[i] == "=":
            node, j = self._assign(i + 1, end)
            out.append(("let", ("n", "*", self.P[i]), node, "", self.P[i]))
            return j
        if i >= end:
            return i
        n = len(out)
        j = self._row(i, end, out)
        for row in out[n:]:
            names = [row[1].name] if row[0] in ("fn", "cl") else _named(row[1]) if row[0] == "let" else []
            if names:
                out.append(("exp", [(x, x) for x in names], None))
        return j

    # ── functions and classes ──
    def _function(self, i, end):
        """`function name(...) { ... }`, from the word `function` on."""
        at = self.P[i]
        i += 1
        if self.V[i] == "*":
            i += 1
        name = ""
        if self.K[i] == "n":
            name, i = self.V[i], i + 1
        return self._rest(i, end, at, name)

    def _rest(self, i, end, at, name, kind=""):
        """The parameters and the rows of a function."""
        if self.V[i] == "<" and self.K[i] == "p":
            i = max(self._angle(i), i + 1)
        if self.V[i] != "(" or i >= end:
            return Fn([], [], at, self.P[i], name, kind=kind), i
        params, i = self._params(i), self.M[i] + 1
        if self.V[i] == ":" and self.K[i] == "p" and i < end:
            _, i = self._type(i + 1, end)
        if self.V[i] != "{" or i >= end:
            return Fn(params, [], at, self.P[i], name, kind=kind), i          # only its shape: an overload, an abstract one
        return Fn(params, self._rows(i + 1, self.M[i]), at, self.P[self.M[i]], name, kind=kind), self.M[i] + 1

    def _params(self, i):
        """[(where it goes, its default, its type, a member too, takes the rest)]"""
        K, V, end, out = self.K, self.V, self.M[i], []
        i += 1
        while i < end:
            if K[i] == "p" and V[i] == "@":
                i = max(self._decorator(i, end), i + 1)
                continue
            member = False
            while K[i] == "n" and V[i] in ("public", "private", "protected", "readonly", "override") and i + 1 < end and (K[i + 1] == "n" or V[i + 1] in ("{", "[")):
                member, i = True, i + 1
            rest = K[i] == "p" and V[i] == "..."
            if rest:
                i += 1
            if not (K[i] == "n" or K[i] == "p" and V[i] in ("{", "[")):
                i += 1
                continue
            to, i = self._target(i, end)
            typ, default = "", None
            if i < end and V[i] == "?" and K[i] == "p":
                i += 1
            if i < end and V[i] == ":" and K[i] == "p":
                typ, i = self._type(i + 1, end)
            if i < end and V[i] == "=" and K[i] == "p":
                default, i = self._assign(i + 1, end)
            out.append((to, default, typ, member, rest))
            while i < end and V[i] != ",":
                i = self.M[i] + 1 if K[i] == "p" and V[i] in ("(", "[", "{") else i + 1
            i += 1
        return out

    def _arrow(self, i, end):
        """A function written with `=>` that begins at i, or None."""
        K, V, at = self.K, self.V, self.P[i]
        j = i
        if K[j] == "n" and V[j] == "async" and j + 1 < end and not self.L[j + 1] and (K[j + 1] == "n" and V[j + 1] != "function" or V[j + 1] in ("(", "<")):
            j += 1
        if K[j] == "p" and V[j] == "<":
            j = self._angle(j)
            if j < 0 or V[j] != "(":
                return None
        if j >= end:
            return None
        if K[j] == "n":
            if V[j + 1] != "=>" or j + 1 >= end:
                return None
            params, j = [(self._name(j), None, "", False, False)], j + 2
        elif K[j] == "p" and V[j] == "(":
            m = self.M[j]
            if m + 1 >= end:
                return None
            if V[m + 1] == "=>":
                to = m + 2
            elif V[m + 1] == ":" and K[m + 1] == "p":
                _, e = self._type(m + 2, end, returned=True)
                if e >= end or V[e] != "=>":
                    return None
                to = e + 1
            else:
                return None
            params, j = self._params(j), to
        else:
            return None
        if j < end and K[j] == "p" and V[j] == "{":
            return ("f", Fn(params, self._rows(j + 1, self.M[j]), at, self.P[self.M[j]], arrow=True)), self.M[j] + 1
        node, j = self._assign(j, end)
        return ("f", Fn(params, [("ret", node)], at, self.P[j - 1], arrow=True)), j

    def _class(self, i, end):
        K, V, at = self.K, self.V, self.P[i]
        i += 1
        name, base = "", None
        if K[i] == "n" and V[i] not in ("extends", "implements"):
            name, i = V[i], i + 1
        if V[i] == "<" and K[i] == "p":
            i = max(self._angle(i), i + 1)
        if K[i] == "n" and V[i] == "extends":
            base, i = self._chain(*self._primary(i + 1, end), end)
        while i < end and not (K[i] == "p" and V[i] == "{"):
            i += 1
        if i >= end:
            return Cls(name, base, {}, [], at, self.P[end]), end
        close, methods, fields = self.M[i], {}, []
        i += 1
        while i < close:
            if K[i] == "p" and V[i] in (";", ",", "*"):
                i += 1
                continue
            if K[i] == "p" and V[i] == "@":
                i = max(self._decorator(i, close), i + 1)
                continue
            kind = ""
            while K[i] == "n" and V[i] in _MODIFIERS and (K[i + 1] in ("n", "s", "d") or V[i + 1] in ("[", "*", "{")) and not (V[i + 1] == "{" and V[i] != "static"):
                kind = V[i] if V[i] in ("get", "set") else kind
                i += 1
                if V[i] == "*":
                    i += 1
            if V[i] == "{" and K[i] == "p":                       # static { ... }
                i = self.M[i] + 1
                continue
            called, start = "", self.P[i]
            if K[i] in ("n", "s", "d"):
                called, i = V[i], i + 1
            elif V[i] == "[":
                i = self.M[i] + 1
            else:
                i += 1
                continue
            if V[i] in ("?", "!") and K[i] == "p":
                i += 1
            if V[i] in ("(", "<") and K[i] == "p":
                fn, i = self._rest(i, close, start, called, kind)
                if fn.rows or called not in methods:
                    if kind != "set":
                        methods[called] = fn
                continue
            typ, node = "", None
            if V[i] == ":" and K[i] == "p" and i < close:
                typ, i = self._type(i + 1, close)
            if V[i] == "=" and K[i] == "p" and i < close:
                node, i = self._assign(i + 1, close)
            fields.append((called, node, typ))
        return Cls(name, base, methods, fields, at, self.P[close]), close + 1

    # ── types ──
    def _angle(self, i):
        """The piece after the `>` that closes the `<` at i, or -1 when the `<` is a comparison."""
        K, V, depth, first = self.K, self.V, 0, i
        while i < self.n and i - first < 600:
            k, v = K[i], V[i]
            if k == "p":
                if v == "<":
                    depth += 1
                elif v == ">":
                    depth -= 1
                    if not depth:
                        return i + 1
                elif v in ("(", "[", "{"):
                    i = self.M[i]
                elif v not in (",", ".", "|", "&", "=>", "?", ":", "=", "-", "..."):
                    return -1
            elif k == "T":
                i = self.M[i]
            i += 1
        return -1

    def _type(self, i, end, returned=False):
        """(the first name of the type written at i, the piece after it). `returned`: the type a function with `=>` gives back,
        which ends at that `=>`."""
        K, V, need, asks, name = self.K, self.V, True, 0, ""
        first = i
        while i < end:
            k, v = K[i], V[i]
            if need:
                if k == "n":
                    if v in ("keyof", "typeof", "readonly", "infer", "unique", "asserts", "new", "abstract") and (K[i + 1] == "n" or V[i + 1] in ("(", "{", "[")):
                        first = -1 if v in ("keyof", "typeof") else first + 1
                        i += 1
                        continue
                    whole = [v]
                    while V[i + 1] == "." and K[i + 2] == "n":
                        whole.append(V[i + 2])
                        i += 2
                    if first >= 0 and i - 2 * (len(whole) - 1) == first and not name:
                        name = whole[-1]
                    need, i = False, i + 1
                elif k in ("s", "d"):
                    need, i = False, i + 1
                elif k == "T":
                    need, i = False, self.M[i] + 1
                elif v in ("(", "[", "{"):
                    need, i = False, self.M[i] + 1
                elif v == "<":
                    i = max(self._angle(i), i + 1)
                elif v in ("|", "&", "-", "+"):
                    first, i = first + 1 if i == first else first, i + 1
                else:
                    break
                continue
            if k == "p":
                if v == "<":
                    j = self._angle(i)
                    if j < 0:
                        break
                    i = j
                    name = ""                               # `Promise<Vault>` is no `Vault`
                    continue
                if v == "[" and not self.L[i]:
                    i, name = self.M[i] + 1, ""
                    continue
                if v in ("|", "&"):
                    need, i = True, i + 1
                    if V[i] not in ("undefined", "null"):
                        name = ""
                    continue
                if v == "=>" and not returned:
                    need, i, name = True, i + 1, ""
                    continue
                if v == "?" and asks == 0 and "extends" in V[max(first, 0):i]:
                    need, i, asks, name = True, i + 1, 1, ""
                    continue
                if v == ":" and asks:
                    need, i, asks = True, i + 1, 0
                    continue
                break
            if k == "n" and v in ("is", "extends") and not self.L[i]:
                need, i, name = True, i + 1, ""
                continue
            break
        return name, i

    # ── expressions ──
    def _sequence(self, i, end):
        """Everything to the end of an expression, its parts between commas included."""
        node, i = self._assign(i, end)
        if i < end and self.K[i] == "p" and self.V[i] == ",":
            parts = [node]
            while i < end and self.K[i] == "p" and self.V[i] == ",":
                node, i = self._assign(i + 1, end)
                parts.append(node)
            return ("x", parts), i
        return node, i

    def _assign(self, i, end):
        if i >= end:
            return NOTHING, i
        got = self._arrow(i, end) if self.K[i] == "n" or self.V[i] in ("(", "<") else None
        if got:
            return got
        at = self.P[i]
        left, i = self._choice(i, end)
        if i < end and self.K[i] == "p":
            v = self.V[i]
            if v == "=":
                right, i = self._assign(i + 1, end)
                return ("=", left, right, at), i
            if v in _COMPOUND:
                right, i = self._assign(i + 1, end)
                return ("x", [left, right]), i
        return left, i

    def _choice(self, i, end):
        left, i = self._binary(i, end)
        if i < end and self.K[i] == "p" and self.V[i] == "?":
            a, i = self._assign(i + 1, end)
            b = NOTHING
            if i < end and self.V[i] == ":" and self.K[i] == "p":
                b, i = self._assign(i + 1, end)
            return ("?", [a, b], left), i
        return left, i

    def _binary(self, i, end):
        K, V = self.K, self.V
        node, i = self._unary(i, end)
        parts, ops = [node], set()
        while i < end:
            k, v = K[i], V[i]
            if k == "p" and v in _BINARY:
                i += 1
                while v == ">" and i < end and K[i] == "p" and V[i] in (">", ">="):
                    i += 1
            elif k == "n" and v in ("instanceof", "in"):
                i += 1
            elif k == "n" and v in ("as", "satisfies") and not self.L[i]:
                if V[i + 1] == "const" and i + 1 < end:
                    i += 2
                    continue
                typ, i = self._type(i + 1, end)
                parts[-1] = ("as", parts[-1], typ)
                continue
            else:
                break
            node, j = self._unary(i, end)
            if j <= i:
                break
            i = j
            ops.add(v)
            parts.append(node)
        if len(parts) == 1:
            return parts[0], i
        return (("?", parts, None) if ops <= {"??", "||", "&&"} else ("x", parts)), i

    def _unary(self, i, end):
        K, V = self.K, self.V
        if i >= end:
            return NOTHING, i
        k, v = K[i], V[i]
        if k == "p":
            if v in ("!", "~", "+", "-", "++", "--"):
                node, i = self._unary(i + 1, end)
                return ("x", [node]), i
            if v == "...":
                node, i = self._assign(i + 1, end)
                return ("spread", node), i
            if v == "<":                                          # an old cast: <Type>value
                j = self._angle(i)
                if j > 0:
                    return self._unary(j, end)
        elif k == "n":
            if v == "await" and i + 1 < end:
                return self._unary(i + 1, end)
            if v in ("typeof", "void", "delete") and i + 1 < end:
                node, i = self._unary(i + 1, end)
                return ("x", [node]), i
            if v == "yield":
                if i + 1 >= end or self.L[i + 1] or V[i + 1] in (")", ";", "}", "]", ","):
                    return NOTHING, i + 1
                return self._assign(i + 2 if V[i + 1] == "*" else i + 1, end)
            if v == "async" or v == "(":
                got = self._arrow(i, end)
                if got:
                    return got
        node, i = self._primary(i, end)
        return self._chain(node, i, end)

    def _args(self, i):
        end, out = self.M[i], []
        i += 1
        while i < end:
            if self.K[i] == "p" and self.V[i] == ",":
                i += 1
                continue
            node, j = self._assign(i, end)
            out.append(node)
            i = max(j, i + 1)
            while i < end and not (self.K[i] == "p" and self.V[i] == ","):       # a piece this reader does not follow
                node, j = self._assign(i, end)
                out[-1] = ("x", [out[-1], node])
                i = max(j, i + 1)
        return out

    def _chain(self, node, i, end):
        K, V, P = self.K, self.V, self.P
        while i < end:
            k, v = K[i], V[i]
            if k == "p":
                if v == "." or v == "?.":
                    if K[i + 1] == "n" and i + 1 < end:
                        node, i = ("a", node, V[i + 1], P[i + 1]), i + 2
                    else:
                        i += 1
                        if v == ".":
                            break
                elif v == "(":
                    node, i = ("c", node, self._args(i), P[i], False), self.M[i] + 1
                elif v == "[":
                    key, _ = self._sequence(i + 1, self.M[i])
                    node, i = ("i", node, key, P[i]), self.M[i] + 1
                elif v == "<":
                    j = self._angle(i)
                    if j > 0 and j < end and V[j] == "(" and K[j] == "p" or j > 0 and K[j] == "T":
                        i = j
                    else:
                        break
                elif v == "!" and not self.L[i]:
                    i += 1
                elif v in ("++", "--") and not self.L[i]:
                    i += 1
                else:
                    break
            elif k == "T":
                words, j = self._primary(i, end)
                node, i = ("c", node, [words], P[i], False), j
            else:
                break
        return node, i

    def _primary(self, i, end):
        if i >= end:
            return NOTHING, i
        K, V, P, M = self.K, self.V, self.P, self.M
        k, v, at = K[i], V[i], P[i]
        if k == "n":
            if v == "function":
                fn, j = self._function(i, end)
                return ("f", fn), j
            if v == "async" and V[i + 1] == "function" and K[i + 1] == "n":
                fn, j = self._function(i + 1, end)
                return ("f", fn), j
            if v == "class":
                cls, j = self._class(i, end)
                return ("k", cls), j
            if v == "new" and i + 1 < end and V[i + 1] != ".":
                node, i = self._primary(i + 1, end)
                while i < end and K[i] == "p" and V[i] == "." and K[i + 1] == "n":
                    node, i = ("a", node, V[i + 1], P[i + 1]), i + 2
                if i < end and V[i] == "<" and K[i] == "p":
                    j = self._angle(i)
                    i = j if j > 0 else i
                if i < end and V[i] == "(" and K[i] == "p":
                    return ("c", node, self._args(i), at, True), M[i] + 1
                return ("c", node, [], at, True), i
            if v in _CONSTANTS:
                return NOTHING, i + 1
            return ("n", v, at), i + 1
        if k == "s":
            return ("s", v, at), i + 1
        if k == "d":
            return ("d", v), i + 1
        if k == "r":
            return ("r", v, at), i + 1
        if k == "T":
            parts, j = [], i + 1
            while j < M[i]:                                       # only the code inside it is in the pieces
                if V[j] == "${" and M[j] > 0:
                    parts.append(self._sequence(j + 1, M[j])[0])
                    j = M[j]
                j += 1
            return ("t", v, parts, at), M[i] + 1
        if v == "(":
            node, j = self._sequence(i + 1, M[i])
            while j < M[i]:                                       # an odd piece: what is left of it is read too
                more, e = self._sequence(j, M[i])
                node, j = ("x", [node, more]), max(e, j + 1)
            return node, M[i] + 1
        if v == "[":
            return ("l", self._items(i), at), M[i] + 1
        if v == "{":
            return ("o", self._object(i), at), M[i] + 1
        if v in (")", "]", "}", ",", ";", ":") or k == "E":
            return NOTHING, i
        return NOTHING, i + 1

    def _items(self, i):
        """The items of a list, with an empty one where two commas stand together (`[, second]`)."""
        end, out = self.M[i], []
        i += 1
        while i < end:
            if self.K[i] == "p" and self.V[i] == ",":
                out.append(NOTHING)
                i += 1
                continue
            node, j = self._assign(i, end)
            i = max(j, i + 1)
            while i < end and not (self.K[i] == "p" and self.V[i] == ","):
                more, j = self._assign(i, end)
                node, i = ("x", [node, more]), max(j, i + 1)
            out.append(node)
            i += 1
        return out

    def _object(self, i):
        K, V, P, end, out = self.K, self.V, self.P, self.M[i], []
        i += 1
        while i < end:
            k, v = K[i], V[i]
            if k == "p" and v == ",":
                i += 1
                continue
            if k == "p" and v == "...":
                node, i = self._assign(i + 1, end)
                out.append((None, node))
                continue
            while k == "n" and v in ("async", "get", "set") and (K[i + 1] in ("n", "s", "d") or V[i + 1] in ("[", "*")) or k == "p" and v == "*":
                i += 1
                k, v = K[i], V[i]
            key, at = "", P[i]
            if k in ("n", "s", "d"):
                key, i = v, i + 1
            elif k == "p" and v == "[":
                node, _ = self._sequence(i + 1, self.M[i])
                key, i = node[1] if node[0] == "s" else "", self.M[i] + 1
            else:
                i += 1
                continue
            if i < end and K[i] == "p" and V[i] == ":":
                node, i = self._assign(i + 1, end)
            elif i < end and K[i] == "p" and V[i] in ("(", "<"):
                fn, i = self._rest(i, end, at, key)
                node = ("f", fn)
            elif i < end and K[i] == "p" and V[i] == "=":        # a name with a default, where values are taken apart
                node, i = self._assign(i + 1, end)
                node = ("=", ("n", key, at), node, at)
            else:
                node = ("n", key, at)
            out.append((key, node))
            while i < end and not (K[i] == "p" and V[i] == ","):
                i = self.M[i] + 1 if K[i] == "p" and V[i] in ("(", "[", "{") else i + 1
        return out

    # ── where the tests stand, read from the pieces alone ──
    def sites(self):
        """[(where the word `it`, `test` or `specify` stands, the title as it is written, the words after it, whether it has a
        body)], for every test the text holds, also in code nothing calls. It does not depend on following the code."""
        K, V, P, M, out = self.K, self.V, self.P, self.M, []
        for i in range(self.n):
            if K[i] != "n" or V[i] not in TESTS and V[i] not in ("xit", "fit", "xspecify"):
                continue
            under = i > 0 and K[i - 1] == "p" and V[i - 1] in (".", "?.")
            if under and V[i] != "test" or i > 0 and K[i - 1] == "n" and V[i - 1] in ("function", "const", "let", "var", "class", "import", "as", "new"):
                continue
            j, words, table = i + 1, [], False
            while True:
                if K[j] == "p" and V[j] == "." and K[j + 1] == "n":
                    words.append(V[j + 1])
                    j += 2
                elif words and words[-1] in ("each", "for", "skipIf", "runIf", "extend") and not table and (V[j] == "(" or K[j] == "T"):
                    table, j = True, M[j] + 1
                elif words and K[j] == "p" and V[j] == "<" and self._angle(j) > 0:
                    j = self._angle(j)
                else:
                    break
            if not (K[j] == "p" and V[j] == "(") or words and words[-1] in ("extend", "use", "step", "describe", "beforeEach", "afterEach", "beforeAll", "afterAll", "setTimeout"):
                continue
            end = M[j]
            if K[end + 1] == "p" and V[end + 1] in ("{", "=>", ":") and not self.L[end + 1] and not under:
                continue                                          # a method or a function called `test`
            body = any(K[x] == "p" and V[x] == "=>" or K[x] == "n" and V[x] == "function" for x in range(j + 1, end))
            a = j + 1
            if a >= end:
                continue
            titled = K[a] in ("s", "T") and (a + 1 == end or V[a + 1] in (",", "+", ".") or K[a] == "T" and V[M[a] + 1] in (",", ")", "+"))
            if under and not (titled and body):
                continue                                          # `/x/.test("y")` is no test
            if not titled and not body and not (K[a] == "n" and V[a + 1] == ","):
                continue
            stop = a
            while stop < end and not (K[stop] == "p" and V[stop] == ","):
                stop = M[stop] + 1 if (K[stop] == "T" or K[stop] == "p" and V[stop] in ("(", "[", "{")) else stop + 1
            alone = K[a] in ("s", "T") and stop == (a if K[a] == "s" else M[a]) + 1
            title = V[a] if alone else "" if K[a] == "n" and V[a] in ("async", "function") or V[a] == "(" else self.t.text[P[a]:P[stop]].strip()
            out.append((P[i], title, words, body or stop < end))
        return out


_ROWS = {n[4:] for n in dir(Reader) if n.startswith("_on_")}


def _named(to):
    """Every name a value goes to."""
    if to[0] == "n":
        return [to[1]]
    if to[0] == "=":
        return _named(to[1])
    if to[0] == "spread":
        return _named(to[1])
    if to[0] == "o":
        return [n for _, v in to[1] for n in _named(v)]
    if to[0] == "l":
        return [n for v in to[1] for n in _named(v)]
    return []


named = _named
