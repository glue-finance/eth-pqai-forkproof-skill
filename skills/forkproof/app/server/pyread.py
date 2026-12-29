"""A test file written in Python, in the shapes scripted.py follows (jsread.py lists them).

Python's own `ast` module reads the file; nothing of it is imported or run. A file written for a newer Python than the one that
runs here is not read (`Unreadable`), and says so. A place in such a file is its line."""
import ast
import warnings

from jsread import NOTHING, Cls, Fn, Unreadable


def read(text):
    """(the rows of the file, its tests as jsread.Reader.sites gives them, with the name of the class each stands in)."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(text)
    except SyntaxError as e:
        raise Unreadable(f"line {e.lineno or 1} is no Python that this computer's own Python can read")
    except (ValueError, RecursionError, MemoryError):
        raise Unreadable("this computer's own Python cannot read it")
    return _rows(tree.body), _sites(tree)


def _sites(tree):
    out = []

    def tests(body, inside):
        for n in body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"):
                if not any(dotted(_x(d)).endswith("fixture") for d in n.decorator_list):
                    out.append((n.lineno, n.name, inside, (ast.get_docstring(n) or "").strip()))
            elif isinstance(n, ast.ClassDef) and (n.name.startswith("Test") or any(dotted(_x(b)).endswith("TestCase") for b in n.bases)):
                tests(n.body, inside + [n.name])
            elif isinstance(n, (ast.If, ast.Try)):
                tests(n.body, inside)
    tests(tree.body, [])
    return out


def dotted(node):
    """`pytest.mark.skip` of a decorator, called or not; "" when it is no plain name."""
    parts = []
    while node[0] in ("a", "c"):
        if node[0] == "a":
            parts.append(node[2])
        node = node[1]
    return ".".join([node[1]] + parts[::-1]) if node[0] == "n" else ""


def _rows(body):
    out = []
    for n in body:
        _row(n, out)
    return out


def _fn(n, name=None):
    a, params = n.args, []
    plain = list(getattr(a, "posonlyargs", [])) + list(a.args)
    defaults = [None] * (len(plain) - len(a.defaults)) + list(a.defaults)
    for p, d in list(zip(plain, defaults)) + list(zip(a.kwonlyargs, a.kw_defaults)):
        params.append((("n", p.arg, p.lineno), _x(d) if d is not None else None, _type(p.annotation), False, False))
    for p in (a.vararg, a.kwarg):
        if p is not None:
            params.append((("n", p.arg, p.lineno), None, "", False, True))
    rows = [("ret", _x(n.body))] if isinstance(n, ast.Lambda) else _rows(n.body)
    return Fn(params, rows, n.lineno, getattr(n, "end_lineno", n.lineno) or n.lineno, name or "", arrow=True,
              marks=[_x(d) for d in getattr(n, "decorator_list", [])], says="" if isinstance(n, ast.Lambda) else (ast.get_docstring(n) or "").strip())


def _type(n):
    return n.id if isinstance(n, ast.Name) else n.attr if isinstance(n, ast.Attribute) else ""


def _row(n, out):
    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
        out.append(("fn", _fn(n, n.name)))
    elif isinstance(n, ast.ClassDef):
        methods, fields = {}, []
        for m in n.body:
            if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                methods[m.name] = _fn(m, m.name)
            elif isinstance(m, ast.Assign) and len(m.targets) == 1 and isinstance(m.targets[0], ast.Name):
                fields.append((m.targets[0].id, _x(m.value), ""))
            elif isinstance(m, ast.AnnAssign) and isinstance(m.target, ast.Name):
                fields.append((m.target.id, _x(m.value) if m.value is not None else None, _type(m.annotation)))
        out.append(("cl", Cls(n.name, _x(n.bases[0]) if n.bases else None, methods, fields, n.lineno, getattr(n, "end_lineno", n.lineno) or n.lineno,
                              marks=[_x(d) for d in n.decorator_list], says=(ast.get_docstring(n) or "").strip())))
    elif isinstance(n, ast.Return):
        out.append(("ret", _x(n.value) if n.value is not None else NOTHING))
    elif isinstance(n, ast.Assign):
        for t in n.targets:
            out.append(("let", _x(t), _x(n.value), "", n.lineno))
    elif isinstance(n, ast.AnnAssign):
        out.append(("let", _x(n.target), _x(n.value) if n.value is not None else None, _type(n.annotation), n.lineno))
    elif isinstance(n, ast.AugAssign):
        out.append(("e", ("x", [_x(n.target), _x(n.value)])))
    elif isinstance(n, ast.Expr):
        if isinstance(n.value, (ast.Yield, ast.YieldFrom)):
            out.append(("ret", _x(n.value.value) if n.value.value is not None else NOTHING))
        else:
            out.append(("e", _x(n.value)))
    elif isinstance(n, ast.If):
        out.append(("if", _x(n.test), _rows(n.body), _rows(n.orelse)))
    elif isinstance(n, (ast.For, ast.AsyncFor)):
        out.append(("for", _x(n.target), _x(n.iter), _rows(n.body) + _rows(n.orelse)))
    elif isinstance(n, ast.While):
        out.append(("for", None, NOTHING, [("e", _x(n.test))] + _rows(n.body)))
    elif isinstance(n, (ast.With, ast.AsyncWith)):
        out.append(("with", [(_x(w.context_expr), _x(w.optional_vars) if w.optional_vars is not None else None) for w in n.items], _rows(n.body)))
    elif isinstance(n, ast.Assert):
        out.append(("assert", ("x", [_x(n.test)])))
    elif isinstance(n, ast.Raise):
        out.append(("throw", _x(n.exc) if n.exc is not None else NOTHING))
    elif isinstance(n, ast.Import):
        out.append(("imp", [(a.asname or a.name.split(".")[0], "*" if a.asname else "") for a in n.names], [a.name for a in n.names], n.lineno))
    elif isinstance(n, ast.ImportFrom):
        out.append(("imp", [(a.asname or a.name, a.name) for a in n.names], "." * (n.level or 0) + (n.module or ""), n.lineno))
    elif type(n).__name__ in ("Try", "TryStar"):
        h = n.handlers[0] if n.handlers else None
        out.append(("try", _rows(n.body) + _rows(n.orelse), ("n", h.name, h.lineno) if h is not None and h.name else None,
                    [r for x in n.handlers for r in _rows(x.body)], _rows(n.finalbody)))
    elif type(n).__name__ == "Match":
        for case in n.cases:
            out.append(("if", _x(n.subject), _rows(case.body), []))


def _x(n):
    if isinstance(n, ast.Name):
        return ("n", n.id, n.lineno)
    if isinstance(n, ast.Attribute):
        return ("a", _x(n.value), n.attr, getattr(n, "end_lineno", n.lineno) or n.lineno)
    if isinstance(n, ast.Call):
        args = [_x(a) for a in n.args] + [("kw", k.arg, _x(k.value)) if k.arg else ("spread", _x(k.value)) for k in n.keywords]
        return ("c", _x(n.func), args, n.lineno, False)
    if isinstance(n, ast.Constant):
        return ("s", n.value, n.lineno) if isinstance(n.value, str) else ("d", str(n.value)) if type(n.value) is int else NOTHING
    if isinstance(n, ast.JoinedStr):
        said = "".join(v.value if isinstance(v, ast.Constant) and isinstance(v.value, str) else "{}" for v in n.values)
        return ("t", said, [_x(v.value) for v in n.values if isinstance(v, ast.FormattedValue)], n.lineno)
    if isinstance(n, (ast.List, ast.Tuple, ast.Set)):
        return ("l", [_x(e) for e in n.elts], n.lineno)
    if isinstance(n, ast.Dict):
        return ("o", [(k.value if isinstance(k, ast.Constant) and isinstance(k.value, str) else "" if k is not None else None, _x(v)) for k, v in zip(n.keys, n.values)], n.lineno)
    if isinstance(n, ast.Subscript):
        key = n.slice.value if type(n.slice).__name__ == "Index" else n.slice
        return ("i", _x(n.value), _x(key), n.lineno)
    if isinstance(n, ast.Starred):
        return ("spread", _x(n.value))
    if isinstance(n, ast.Await):
        return _x(n.value)
    if isinstance(n, ast.Lambda):
        return ("f", _fn(n))
    if isinstance(n, ast.IfExp):
        return ("?", [_x(n.body), _x(n.orelse)], _x(n.test))
    if isinstance(n, ast.BoolOp):
        return ("?", [_x(v) for v in n.values], None) if isinstance(n.op, ast.Or) else ("x", [_x(v) for v in n.values])
    if isinstance(n, ast.NamedExpr):
        return ("=", _x(n.target), _x(n.value), n.lineno)
    if isinstance(n, (ast.Yield, ast.YieldFrom)):
        return _x(n.value) if n.value is not None else NOTHING
    if isinstance(n, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
        made = ("x", [_x(n.key), _x(n.value)]) if isinstance(n, ast.DictComp) else _x(n.elt)
        for g in reversed(n.generators):                          # `[f(x) for x in xs]` is `xs.map(x => f(x))`
            rows = [("e", _x(t)) for t in g.ifs] + [("ret", made)]
            made = ("c", ("a", _x(g.iter), "map", n.lineno), [("f", Fn([(_x(g.target), None, "", False, False)], rows, n.lineno, n.lineno, arrow=True))], n.lineno, False)
        return made
    if isinstance(n, ast.AST):
        return ("x", [_x(c) for c in ast.iter_child_nodes(n) if isinstance(c, ast.expr)])
    return NOTHING
