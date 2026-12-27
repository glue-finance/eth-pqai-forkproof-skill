"""The index of a project's contracts, built from the compiler's program tree.

For every contract: its functions with their exact source lines, NatSpec, every call they make (resolved by the
compiler, not by a text search), the events they emit, the errors they revert with, the storage they read and write,
and a list of FACTS: the things a function's code does that a review cares about (reads gas, calls out, catches a
failed call, compares the caller with something, divides after multiplying, loops over storage, ...). The checks, the
on-chain / off-chain map and the fork exposure are all computed from these facts, in their own modules.
"""
import bisect
import hashlib
import os
import re
import time

import kept
import progress

# a library's multiply-then-divide, by its usual names; the last argument is what it divides by
MUL_DIV = re.compile(r"^(full)?mul_?div|^md512|^mul(Wad|Ray|Down|Up)|^muldiv", re.I)
# the last word of the name of somebody an entry belongs to
PERSON = re.compile(r"(owner|holder|user|account|depositor|staker|beneficiary|recipient|borrower|lender|seller|buyer|bidder|locker|payee|player)(s|of|sof)?$", re.I)
# what was taken so far out of an amount that unlocks (`total * passed / term - released`): the amount can grow without it
DRAWN = re.compile(r"(drawn|released|claimed|withdrawn|taken|redeemed)$", re.I)
# what leaves the contract: a call that can run somebody else's code
OUT_FACTS = {"extcall", "lowcall", "valuecall", "stipend", "safeerc"}
ACCESS_MOD = re.compile(r"^(only|auth|requiresAuth|restricted|whenOwner|isOwner|onlyRole|admin)", re.I)
# forge runs `test…`, `invariant…` and `statefulFuzz…`; a prover runs `check_…` and `prove_…`, so a helper named `checkAll` is no test
TEST_FN = re.compile(r"^(?:(?:test|testFuzz|testFork|invariant|statefulFuzz)_?|(?:check|prove)_)")
YUL_CALLS = {"call", "staticcall", "delegatecall", "callcode"}
YUL_INTEREST = {"sload", "sstore", "tload", "tstore", "call", "staticcall", "delegatecall", "callcode", "create",
                "create2", "extcodesize", "extcodehash", "extcodecopy", "selfdestruct", "log0", "log1", "log2", "log3",
                "log4", "revert", "returndatacopy", "gas", "balance", "selfbalance", "origin", "number", "timestamp",
                "blockhash", "blobhash", "keccak256", "caller", "callvalue", "chainid", "basefee", "prevrandao",
                "coinbase", "gasprice", "gaslimit", "mcopy"}
# a price feed's answer: the reads whose words (the answer, its time) a caller has to check itself
FEED_READS = {"latestRoundData", "getRoundData", "latestAnswer"}
ERC20_SHAPE = {"transfer": "(address,uint256)", "approve": "(address,uint256)", "transferFrom": "(address,address,uint256)"}
SAFE_MOVES = {"safeTransfer", "safeTransferFrom", "safeApprove", "forceApprove", "safeIncreaseAllowance",
              "safeDecreaseAllowance", "safeTransferETH", "safeMint"}


class Source:
    """One file: its text, and the conversion from the compiler's byte offsets to lines and character columns."""

    def __init__(self, path, text):
        self.path, self.text = path, text
        self.b = text.encode("utf-8")
        self.line_b = [0] + [i + 1 for i, c in enumerate(self.b) if c == 0x0A]
        self.lines = text.split("\n")

    def pos(self, off):
        ln = bisect.bisect_right(self.line_b, off) - 1
        col = len(self.b[self.line_b[ln]:off].decode("utf-8", errors="replace"))
        return ln + 1, col

    @staticmethod
    def span(src):
        s, n, _ = (int(x) for x in src.split(":"))
        return s, n

    def slice(self, src):
        s, n = self.span(src)
        return self.b[s:s + n].decode("utf-8", errors="replace")

    def line_of(self, src):
        return self.pos(self.span(src)[0])[0]

    def text_at(self, line):
        return self.lines[line - 1].strip() if 0 < line <= len(self.lines) else ""


def strip_comments(code):
    """The code alone: comments removed, whitespace folded (a change of a comment does not change the hash)."""
    out, i, n, q = [], 0, len(code), None
    while i < n:
        c = code[i]
        if q:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(code[i + 1]); i += 2; continue
            if c == q:
                q = None
            i += 1
        elif c in "\"'":
            q = c; out.append(c); i += 1
        elif code.startswith("//", i):
            j = code.find("\n", i); i = n if j < 0 else j
        elif code.startswith("/*", i):
            j = code.find("*/", i + 2); i = n if j < 0 else j + 2
        else:
            out.append(c); i += 1
    return re.sub(r"\s+", " ", "".join(out)).strip()


def doc_block(raw):
    """A `/** ... */` or `///` block as plain lines, the comment markers removed."""
    out = []
    for l in raw.split("\n"):
        s = l.strip()
        if s.startswith("/**"):
            s = s[3:]
        if s.endswith("*/"):
            s = s[:-2]
        s = s.rstrip()
        if s.startswith("///"):
            s = s[3:]
        elif s.startswith("*"):
            s = s[1:]
        if s.startswith(" "):
            s = s[1:]
        out.append(s)
    while out and not out[0].strip():
        out.pop(0)
    while out and not out[-1].strip():
        out.pop()
    return "\n".join(out)


TAG = re.compile(r"^@(notice|dev|param|return|title|author|inheritdoc|custom:[\w-]+)\b\s?(.*)$")


def natspec(text):
    res = {"notice": "", "dev": "", "params": [], "returns": [], "title": "", "author": ""}
    cur, buf = "notice", []

    def flush():
        body = "\n".join(buf).strip("\n")
        if cur in ("notice", "dev", "title", "author"):
            res[cur] = (res[cur] + "\n" + body).strip("\n") if res[cur] else body
        elif cur in ("param", "return"):
            first, _, rest = body.strip().partition(" ")
            res["params" if cur == "param" else "returns"].append([first.strip(), re.sub(r"\s*\n\s*", " ", rest.strip())])

    lines = text.split("\n")
    if any(l.strip().startswith("@title") for l in lines):
        while lines and not TAG.match(lines[0].strip()):
            lines.pop(0)
    for l in lines:
        m = TAG.match(l.strip())
        if m:
            flush()
            cur, buf = m.group(1), [m.group(2)]
        else:
            buf.append(l.strip() if cur in ("param", "return") else l)
    flush()
    for k in ("notice", "dev"):
        res[k] = "\n".join(x.rstrip() for x in res[k].split("\n")).strip()
    return res


def _type(node):
    return (node or {}).get("typeDescriptions", {}).get("typeString", "") or ""


def _clean_type(t):
    t = re.sub(r"^(struct|enum|contract) ", "", t or "?")
    return t.replace(" storage pointer", " storage").replace(" storage ref", " storage")


def _unwrap(e):
    """An expression without the parentheses around it."""
    while isinstance(e, dict) and e.get("nodeType") == "TupleExpression" and len(e.get("components") or []) == 1:
        e = e["components"][0]
    return e or {}


def _bits(t):
    m = re.match(r"^(u?int)(\d*)$", t)
    if not m:
        return None, None
    return m.group(1), int(m.group(2) or 256)


def _git(project):
    """What git says about the code now: asked at every reading, also when the index itself is the one kept from before."""
    return {"commit": project.git("rev-parse", "--short", "HEAD"), "subject": project.git("log", "-1", "--format=%s")[:120],
            "dirty": [l[3:] for l in project.git("status", "--porcelain", "--", project.src).split("\n") if l.strip()]}


def build(project, with_tests=True, say=None):
    """The whole index of a project. Returns {"ok": False, "errors": [...]} when the contracts do not compile.

    An index that was built from exactly these files, with these settings and by this code, is used again (kept.py): a
    large project is then read in a second or two instead of a minute. `say` hears the steps (progress.py)."""
    say = say or progress.QUIET
    index = kept.index_get(project, with_tests)
    if index is not None:
        for name in ("compile", "walk", "tests"):
            say.skip(name, "kept from the reading before: no source file changed")
        index["project"].update(_git(project))
        index["kept"] = True
        return index
    index, read = _build(project, with_tests, say)
    if index.get("ok"):
        kept.index_put(project, with_tests, index, read)
    return index


def _build(project, with_tests, say):
    """(the index, every file the compiler read)."""
    t0 = time.time()
    listed = len(project.sources(project.src)) + (len(project.sources(project.test)) if with_tests else 0)
    say.step("compile", f"{listed:,} files of the project, and what they import")
    out, errors, how = project.compile_ast(with_tests=with_tests)
    tests_ok = True
    if with_tests and not out.get("sources") or (with_tests and errors and _only_test_errors(errors, project)):
        # the tests do not compile: read the contracts alone and say so
        out2, errors2, how2 = project.compile_ast(with_tests=False)
        if out2.get("sources") and not errors2:
            test_errors, out, errors, how, tests_ok = errors, out2, [], how2, False
        else:
            test_errors = []
    else:
        test_errors = []
    if errors:
        return {"ok": False, "errors": errors[:20], "builtAt": time.time(), "how": how}, []

    sources_ast = out["sources"]
    say.say(f"{len(sources_ast):,} files, read by {how}")
    say.step("walk", "the declarations of every file")
    files = {}
    for path, s in sources_ast.items():
        full = path if os.path.isabs(path) else os.path.join(project.root, path)
        try:
            with open(full, encoding="utf-8") as fh:
                files[s["id"]] = Source(path, fh.read())
        except OSError:
            pass
    by_path = {f.path: f for f in files.values()}

    decls, contracts, functions, variables = {}, {}, {}, {}
    file_meta = {}

    def where(path):
        return "src" if project.in_src(path) else ("test" if project.in_test(path) else "lib")

    # ───────────────────────────────────────────────────────────── pass 1: declarations ──
    def declare_members(f, owner, nodes, crec):
        for n in nodes:
            k = n.get("nodeType")
            nl = f.line_of(n["src"]) if "src" in n else 0
            base = {"contract": owner, "file": f.path, "line": nl}
            if k in ("FunctionDefinition", "ModifierDefinition"):
                decls[n["id"]] = dict(base, kind="function" if k == "FunctionDefinition" else "modifier",
                                      name=n.get("name") or n.get("kind"))
            elif k == "VariableDeclaration":
                kind = "constant" if n.get("constant") else ("immutable" if n.get("mutability") == "immutable" else "state")
                decls[n["id"]] = dict(base, kind=kind, name=n["name"], type=_clean_type(_type(n)),
                                      visibility=n.get("visibility", ""), transient=n.get("storageLocation") == "transient")
                if crec is not None:
                    crec["stateVars"].append(n["id"])
            elif k == "EventDefinition":
                decls[n["id"]] = dict(base, kind="event", name=n["name"],
                                      params=[[_clean_type(_type(x)), x.get("name", "")] for x in (n.get("parameters") or {}).get("parameters", [])])
                if crec is not None:
                    crec["events"].append(n["id"])
            elif k == "ErrorDefinition":
                decls[n["id"]] = dict(base, kind="error", name=n["name"])
                if crec is not None:
                    crec["errors"].append(n["id"])
            elif k in ("StructDefinition", "EnumDefinition", "UserDefinedValueTypeDefinition"):
                decls[n["id"]] = dict(base, kind={"StructDefinition": "struct", "EnumDefinition": "enum"}.get(k, "type"), name=n["name"])
                if crec is not None:
                    crec["structs"].append(n["id"])
                for m in n.get("members", []):
                    if "id" in m:
                        decls[m["id"]] = dict(base, kind="field", name=m.get("name", ""), struct=n["name"],
                                              line=f.line_of(m["src"]), type=_clean_type(_type(m)))

    def pow10(node):
        """The exponent n when the expression is the compile-time constant 10**n with n of 6 or more, else None."""
        m_ = re.match(r"^int_const (\d+)$", _type(node)) if isinstance(node, dict) else None
        if not m_:
            return None
        digits = m_.group(1)
        return len(digits) - 1 if digits[0] == "1" and set(digits[1:]) <= {"0"} and len(digits) > 6 else None

    points, hands_back = {}, {}         # storage pointer -> what it was set to; function -> what it can return
    first_value = {}                 # local variable -> the expression it was declared with

    def collect_vars(node):
        """Every variable declaration of the tree: is it storage, a storage pointer, a constant. And what each pointer
        was set to, so that a write through it is a write of the state variable behind it."""
        stack = [node]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                nt = x.get("nodeType")
                if nt == "VariableDeclarationStatement" and x.get("initialValue"):
                    ds = x.get("declarations") or []
                    if len(ds) == 1 and ds[0] and ds[0].get("storageLocation") == "storage":
                        points.setdefault(ds[0]["id"], []).append(x["initialValue"])
                    elif len(ds) == 1 and ds[0]:
                        first_value[ds[0]["id"]] = x["initialValue"]
                elif nt == "Assignment" and x.get("operator") == "=" and _unwrap(x.get("leftHandSide", {})).get("nodeType") == "Identifier":
                    points.setdefault(_unwrap(x["leftHandSide"]).get("referencedDeclaration"), []).append(x.get("rightHandSide"))
                elif nt == "FunctionDefinition" and x.get("body"):
                    outs = (x.get("returnParameters") or {}).get("parameters") or []
                    if len(outs) == 1 and outs[0].get("storageLocation") == "storage":
                        hands_back[x["id"]] = (outs[0].get("id"), _returned(x["body"]))
                if x.get("nodeType") == "VariableDeclaration" and "id" in x:
                    variables[x["id"]] = {"state": bool(x.get("stateVariable")), "loc": x.get("storageLocation", ""),
                                          "const": bool(x.get("constant")) or x.get("mutability") in ("immutable", "constant"),
                                          "name": x.get("name", ""), "type": _type(x),
                                          "scale": pow10(x.get("value")) if x.get("constant") else None}
                stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
            elif isinstance(x, list):
                stack.extend(x)

    # the project's own contracts are named first, so that a name two files share belongs to the file of `src`
    rank = {"src": 0, "test": 1, "lib": 2}
    for fid, f in sorted(files.items(), key=lambda kv: (rank[where(kv[1].path)], kv[1].path)):
        ast = sources_ast[f.path]["ast"]
        collect_vars(ast)
        pragma, lic = "", ast.get("license") or ""
        unit = "(" + os.path.basename(f.path).replace(".sol", "") + ")"
        loose = []
        for top in ast.get("nodes", []):
            nt = top.get("nodeType")
            if nt == "PragmaDirective" and (top.get("literals") or [""])[0] == "solidity":
                pragma = "".join(top.get("literals", [])[1:])
            elif nt == "ContractDefinition":
                cname = top["name"]
                key = cname if cname not in contracts else f"{cname}@{f.path}"
                ln = f.line_of(top["src"])
                endln = f.pos(sum(f.span(top["src"])) - 1)[0]
                doc = doc_block(f.slice(top["documentation"]["src"])) if isinstance(top.get("documentation"), dict) else ""
                contracts[key] = {
                    "name": key, "short": cname, "kind": top.get("contractKind"), "file": f.path, "line": ln, "endLine": endln,
                    "where": where(f.path), "abstract": bool(top.get("abstract")),
                    "bases": [b.get("baseName", {}).get("name", "") for b in top.get("baseContracts", [])],
                    "linear": top.get("linearizedBaseContracts", []), "doc": doc, "natspec": natspec(doc),
                    "functions": [], "stateVars": [], "events": [], "errors": [], "structs": [], "id": top["id"],
                }
                decls[top["id"]] = {"kind": "contract", "name": key, "contract": key, "file": f.path, "line": ln}
                declare_members(f, key, top.get("nodes", []), contracts[key])
            elif nt in ("FunctionDefinition", "VariableDeclaration", "ErrorDefinition", "EventDefinition",
                        "StructDefinition", "EnumDefinition", "UserDefinedValueTypeDefinition"):
                loose.append(top)
        if loose:
            if unit not in contracts:
                m = re.search(r"/\*\*.*?\*/", f.text, re.S)
                doc = doc_block(m.group(0)) if m else ""
                contracts[unit] = {"name": unit, "short": unit, "kind": "file", "file": f.path, "line": 1, "endLine": len(f.lines),
                                   "where": where(f.path), "abstract": False, "bases": [], "linear": [], "doc": doc,
                                   "natspec": natspec(doc), "functions": [], "stateVars": [], "events": [], "errors": [],
                                   "structs": [], "id": None}
            declare_members(f, unit, loose, contracts[unit])
        file_meta[f.path] = {"lines": len(f.lines), "pragma": pragma, "license": lic, "where": where(f.path)}

    contract_by_id = {c["id"]: c["name"] for c in contracts.values() if c["id"] is not None}
    for c in contracts.values():
        c["linearNames"] = [contract_by_id.get(i, "") for i in c.pop("linear", [])][1:]

    # the structs that are entries of a mapping or a list, and never one variable of their own: `positions[id]`, `locks[i]`
    entry_structs = {m_ for v in variables.values() for m_ in re.findall(r"struct ([\w.]+)(?=\)|\[)", v["type"]) if v["type"].startswith("mapping") or "[" in v["type"]}
    entry_structs -= {re.match(r"struct ([\w.]+)", v["type"]).group(1) for v in variables.values() if v["state"] and v["type"].startswith("struct ") and "[" not in v["type"]}

    def value_of(e):
        """An expression without its parentheses and casts; a local name is read as the expression it was declared with."""
        for _ in range(8):
            e = _unwrap(e)
            if e.get("nodeType") == "FunctionCall" and e.get("kind") == "typeConversion" and e.get("arguments"):
                e = e["arguments"][0]
            elif e.get("nodeType") == "Identifier" and e.get("referencedDeclaration") in first_value:
                e = first_value[e["referencedDeclaration"]]
            else:
                break
        return e or {}

    def stored(e):
        """(declaration, name, family) when an expression reads one stored number: a state variable, a field of a stored
        struct, an entry of a mapping. Two numbers of one family belong to the same person or thing."""
        e = value_of(e)
        nt = e.get("nodeType")
        if nt == "Identifier":
            v = variables.get(e.get("referencedDeclaration"))
            return (e["referencedDeclaration"], v["name"], "") if v and v["state"] and not v["const"] else None
        if nt == "MemberAccess" and decls.get(e.get("referencedDeclaration"), {}).get("kind") == "field":
            d = decls[e["referencedDeclaration"]]
            return e["referencedDeclaration"], f"{d['struct']}.{d['name']}", "struct " + d["struct"] + d["file"]
        if nt == "IndexAccess":
            b = _unwrap(e.get("baseExpression"))
            v = variables.get(b.get("referencedDeclaration")) if b.get("nodeType") == "Identifier" else None
            if v and v["state"] and v["type"].startswith("mapping"):
                return b["referencedDeclaration"], v["name"], v["type"].split("=>")[0].split(" ")[0]
        return None

    def product(e):
        """The two sides of a multiplication, written with `*` or with a library's multiply-then-divide."""
        e = value_of(e)
        while e.get("nodeType") == "BinaryOperation" and e.get("operator") == "/":
            e = value_of(e.get("leftExpression"))
        if e.get("nodeType") == "BinaryOperation" and e.get("operator") == "*":
            return e.get("leftExpression"), e.get("rightExpression")
        if e.get("nodeType") == "FunctionCall" and e.get("kind") == "functionCall":
            x, a = e.get("expression") or {}, e.get("arguments") or []
            if MUL_DIV.search(x.get("memberName") or x.get("name") or ""):
                given = ([x.get("expression")] if x.get("nodeType") == "MemberAccess" and len(a) == 2 else []) + a
                return (given[0], given[1]) if len(given) >= 2 else None
        return None

    def earned(e):
        """(the share, the mark) of a sum of the shape `share * (total - mark)` or `share * total - mark`, where the share
        and the mark are kept for the same person or thing. That sum is what was earned since the mark."""
        two = product(e)
        for a, b in ((two[0], two[1]), (two[1], two[0])) if two else ():
            share, gap = stored(a), value_of(b)
            if share and gap.get("nodeType") == "BinaryOperation" and gap.get("operator") == "-":
                mark = stored(gap.get("rightExpression"))
                if mark and share[2] and share[2] == mark[2] and share[0] != mark[0]:
                    return share, mark
        e = _unwrap(e)
        if e.get("nodeType") == "BinaryOperation" and e.get("operator") == "-":
            mark, two = stored(e.get("rightExpression")), product(e.get("leftExpression"))
            for a in two or ():
                share = stored(a)
                if share and mark and share[2] and share[2] == mark[2] and share[0] != mark[0] and not DRAWN.search(mark[1]):
                    return share, mark
        return None

    def own_entry(b):
        """Is this the person an entry belongs to (`positions[id].owner`, `ownerOf(id)`)? Anyone can be that person, so a
        comparison with them is no role: everybody may call, for what is theirs."""
        nt, name = b.get("nodeType"), ""
        if nt == "MemberAccess":
            m_ = re.match(r"struct ([\w.]+)", _type(b.get("expression")))
            name = b.get("memberName", "") if m_ and m_.group(1) in entry_structs else ""
        elif nt == "IndexAccess":
            base = _unwrap(b.get("baseExpression"))
            name = base.get("name") or base.get("memberName") or ""
        elif nt == "FunctionCall" and b.get("kind") == "functionCall" and b.get("arguments"):
            x = b.get("expression") or {}
            name = x.get("memberName") or x.get("name") or ""
        return bool(PERSON.search(name))

    # ───────────────────────────────────────────────────────────── pass 2: functions ──
    refs_by_file = {}

    def add_ref(f, src, target, tail=None):
        if target not in decls:
            return
        s, n = f.span(tail or src)
        if n <= 0:
            return
        l1, c1 = f.pos(s)
        l2, c2 = f.pos(s + n)
        if l1 == l2:
            refs_by_file.setdefault(f.path, []).append([l1, c1, c2, target])

    def behind(vid, seen=()):
        """The state variables a storage pointer can point into. Empty when the walk cannot tell (a parameter)."""
        if vid in seen or len(seen) > 8:
            return set()
        seen, out = seen + (vid,), set()
        for e in points.get(vid, []):
            out |= behind_of(e, seen) or {None}
        return out

    def behind_of(e, seen):
        e = _unwrap(e) if isinstance(e, dict) else {}
        while e.get("nodeType") in ("IndexAccess", "MemberAccess"):
            e = _unwrap(e.get("baseExpression") if e["nodeType"] == "IndexAccess" else e.get("expression")) or {}
        if e.get("nodeType") == "Identifier":
            v = variables.get(e.get("referencedDeclaration"))
            return {e["referencedDeclaration"]} if v and v["state"] else behind(e.get("referencedDeclaration"), seen)
        if e.get("nodeType") == "FunctionCall":
            named, given = hands_back.get((e.get("expression") or {}).get("referencedDeclaration"), (None, []))
            out = behind(named, seen) if named is not None else set()
            for g in given:
                out |= behind_of(g, seen) or {None}
            return out
        return set()

    def storage_base(e):
        """(variable id, name) when an expression names storage: a state variable, or the one a storage pointer points into
        (the pointer itself when that cannot be told)."""
        e = _unwrap(e)
        hops = 0
        while isinstance(e, dict) and hops < 12:
            nt = e.get("nodeType")
            if nt in ("IndexAccess", "IndexRangeAccess"):
                e = _unwrap(e.get("baseExpression"))
            elif nt == "MemberAccess":
                e = _unwrap(e.get("expression"))
            else:
                break
            hops += 1
        if isinstance(e, dict) and e.get("nodeType") == "Identifier":
            v = variables.get(e.get("referencedDeclaration"))
            if v and not v["const"] and (v["state"] or v["loc"] == "storage"):
                real = behind(e["referencedDeclaration"]) if not v["state"] else set()
                if len(real) == 1 and None not in real:
                    one = next(iter(real))
                    return one, variables[one]["name"], variables[one]["loc"] == "transient"
                return e.get("referencedDeclaration"), v["name"], v["loc"] == "transient"
        return None, None, False

    def analyse(n, f, r):
        """Walk one function body and fill its record with calls and facts."""
        facts = r["facts"]
        seen_calls = set()
        order = {"call": None}

        def fact(kind, node, **extra):
            ln = f.line_of(node["src"]) if isinstance(node, dict) and "src" in node else r["line"]
            d = {"k": kind, "line": ln}
            d.update(extra)
            facts.append(d)
            return d

        def note_call(node):
            off = f.span(node["src"])[0]
            if order["call"] is None or off < order["call"]:
                order["call"] = off

        def is_sender(e):
            e = _unwrap(e)
            if e.get("nodeType") == "MemberAccess" and e.get("memberName") == "sender":
                b = e.get("expression", {})
                return b.get("nodeType") == "Identifier" and b.get("name") == "msg"
            if e.get("nodeType") == "FunctionCall":
                x = e.get("expression", {})
                return x.get("name") in ("_msgSender", "msgSender") or x.get("memberName") in ("_msgSender", "msgSender")
            return False

        def is_origin(e):
            e = _unwrap(e)
            b = e.get("expression", {}) if e.get("nodeType") == "MemberAccess" else {}
            return e.get("memberName") == "origin" and b.get("nodeType") == "Identifier" and b.get("name") == "tx"

        def write_to(target, node, clear=False, sets=False):
            for comp in (_unwrap(target).get("components") or [target]) if _unwrap(target).get("nodeType") == "TupleExpression" else [target]:
                to = variables.get(_unwrap(comp).get("referencedDeclaration")) if sets and isinstance(comp, dict) \
                    and _unwrap(comp).get("nodeType") == "Identifier" else None
                if to and not to["state"]:
                    continue                    # `a = accounts[who]` on a storage pointer moves the pointer and writes nothing
                vid, name, transient = storage_base(comp)
                if vid is None:
                    continue
                field = name
                c = _unwrap(comp)
                if c.get("nodeType") == "MemberAccess":
                    field = name + "." + c.get("memberName", "")
                ln = f.line_of(node["src"])
                if not transient:
                    lst = r["writes"]
                    part = c.get("referencedDeclaration") if c.get("nodeType") == "MemberAccess" else None
                    if field not in [w["field"] for w in lst]:
                        lst.append({"field": field, "line": ln, "decl": vid, "part": part})
                    off = f.span(node["src"])[0]
                    r["_order"].append((off, "write", field, ln))
                    if order["call"] is not None and off > order["call"] and not r.get("_wac"):
                        r["_wac"] = True
                        fact("writeAfterCall", node, what=field)
                    if clear:
                        fact("clear", node, what=field)
                    if ctx["catch"]:
                        fact("writeInCatch", node, what=field)
                else:
                    fact("tstore", node, what=field, clear=clear)

        ctx = {"loop": 0, "catch": 0, "unchecked": 0}
        param_ids = {p_["id"] for p_ in (n.get("parameters") or {}).get("parameters", []) if "id" in p_}
        uses, compared, to_uint, feeds = {}, set(), set(), []
        lowered, divided = {}, []
        refuses, lets_go = _compares(n.get("body"))
        door_params = param_ids if n.get("visibility") in ("external", "public") else set()

        def names_role(x, b, other):
            """False when a comparison with the caller names nobody who may call: it refuses no one (a branch that only does
            something else for that caller), it refuses only the address it names, the other side is an argument the caller
            chose, or the contract asks whether it calls itself and does not refuse the answer no."""
            if x.get("id") in lets_go or (b.get("nodeType") == "Identifier" and b.get("referencedDeclaration") in door_params):
                return False
            return other.replace(" ", "") != "address(this)" or x.get("id") in refuses

        def feed_read(x, parent, member, to):
            """How the answer of a price feed is taken: which of its words are kept, and under which names."""
            pt = parent.get("nodeType") if isinstance(parent, dict) else None
            rec = {"node": x, "fn": member, "to": to, "ans": None, "age": None, "hasAge": False, "direct": False, "form": "decl"}
            if member == "latestAnswer":
                if pt == "VariableDeclarationStatement":
                    ds = parent.get("declarations") or []
                    rec["ans"] = ds[0].get("id") if len(ds) == 1 and ds[0] else None
                elif pt == "Assignment":
                    rec["ans"], rec["form"] = _unwrap(parent.get("leftHandSide", {})).get("referencedDeclaration"), "assign"
                elif pt == "FunctionCall" and parent.get("kind") == "typeConversion" and _type(parent).startswith("uint"):
                    rec["direct"] = True
            else:
                comps = None
                if pt == "VariableDeclarationStatement":
                    comps = [(d_ or {}).get("id") for d_ in parent.get("declarations", [])]
                elif pt == "Assignment":
                    lhs = _unwrap(parent.get("leftHandSide", {}))
                    if lhs.get("nodeType") == "TupleExpression":
                        comps, rec["form"] = [(_unwrap(c_).get("referencedDeclaration") if c_ else None) for c_ in lhs.get("components", [])], "assign"
                if comps is None or len(comps) < 4:
                    return      # the answer is passed on whole: a wrapper, and its caller is where the answer is used
                rec["ans"], rec["age"], rec["hasAge"] = comps[1], comps[3], comps[3] is not None
            feeds.append(rec)

        def yul(node):
            ops = set()
            allowed_gas = set()
            stack = [node]
            while stack:
                x = stack.pop()
                if isinstance(x, dict):
                    if x.get("nodeType") == "YulFunctionCall":
                        name = x.get("functionName", {}).get("name")
                        args = x.get("arguments", [])
                        if name in YUL_CALLS and args:
                            a0 = args[0]
                            if a0.get("nodeType") == "YulFunctionCall" and a0.get("functionName", {}).get("name") == "gas":
                                allowed_gas.add(id(a0))
                            elif a0.get("nodeType") == "YulLiteral":
                                fact("gasopt", node, text="a fixed gas in an assembly " + name)
                            if len(args) > 1 and args[1].get("nodeType") == "YulLiteral":
                                try:
                                    lit = int(args[1].get("value", "0"), 0)
                                    if 0 < lit <= 0x100:
                                        fact("precompile", node, what=hex(lit))
                                except ValueError:
                                    pass
                        if name == "gas" and id(x) not in allowed_gas:
                            ops.add("gas!")
                        if name in YUL_INTEREST:
                            ops.add(name)
                    stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
                elif isinstance(x, list):
                    stack.extend(x)
            # a second pass is not needed: `gas` nodes are visited after their parent call marks them (stack order)
            return ops

        def note_earned(x):
            two = earned(x)
            if two and (two[0][0], two[1][0]) not in [(q["share"], q["mark"]) for q in r["earns"]]:
                r["earns"].append({"share": two[0][0], "shareName": two[0][1], "mark": two[1][0], "markName": two[1][1], "line": f.line_of(x["src"])})

        def visit(x, parent):
            nt = x.get("nodeType")
            if nt == "FunctionCall":
                kind = x.get("kind")
                e = x.get("expression", {})
                opts = None
                if e.get("nodeType") == "FunctionCallOptions":
                    opts = e
                    e = e.get("expression", {})
                ln = f.line_of(x["src"])
                if opts is not None:
                    names = opts.get("names", [])
                    if "gas" in names:
                        fact("gasopt", x, text=f.text_at(ln))
                    if "value" in names:
                        tgt = f.slice(_unwrap(e.get("expression", {})).get("src", "0:0:0")) if e.get("nodeType") == "MemberAccess" else ""
                        fact("valuecall", x, to=tgt[:60], inLoop=bool(ctx["loop"]))
                    if "salt" in names:
                        fact("create", x, how="create2")
                if kind == "typeConversion":
                    args = x.get("arguments", [])
                    if args:
                        a0 = _unwrap(args[0])
                        if a0.get("nodeType") == "Identifier" and _type(x).startswith("uint") and _type(a0).startswith("int"):
                            to_uint.add(a0.get("referencedDeclaration"))
                        sign_t, bits_t = _bits(_type(x))
                        sign_a, bits_a = _bits(_type(args[0]))
                        if bits_t and bits_a and bits_t < bits_a:
                            arg_src = f.slice(args[0]["src"])
                            if "block.timestamp" in arg_src and bits_t <= 32:
                                fact("tscast", x, to=_type(x))
                            else:
                                fact("downcast", x, to=_type(x), frm=_type(args[0]))
                elif kind == "functionCall":
                    tgt = e.get("referencedDeclaration")
                    nt_e = e.get("nodeType")
                    if MUL_DIV.search(e.get("memberName") or e.get("name") or "") and x.get("arguments"):
                        divided.append((f.span(x["src"])[0], x, stored(x["arguments"][-1])))
                        note_earned(x)
                    if nt_e == "Identifier":
                        nm = e.get("name")
                        if nm == "gasleft":
                            fact("gasleft", x)
                        elif nm == "ecrecover":
                            fact("ecrecover", x)
                        elif nm in ("selfdestruct", "suicide"):
                            fact("selfdestruct", x)
                        elif nm == "blockhash":
                            fact("blockhash", x)
                        elif nm == "blobhash":
                            fact("blobhash", x)
                        elif nm == "targetContract":
                            # a fuzz campaign's target: the fuzzer calls its functions, no line of the test does
                            a = x.get("arguments", [])
                            inner_ = (a[0].get("arguments") or [a[0]])[0] if a else {}
                            m_t = re.match(r"contract (\w+)", _type(inner_))
                            if m_t and m_t.group(1) not in r["targets"]:
                                r["targets"].append(m_t.group(1))
                        elif nm == "keccak256":
                            fact("keccak", x)
                        elif nm in ("sha256", "ripemd160"):
                            fact("precompile", x, what=nm)
                        elif nm == "require":
                            a = x.get("arguments", [])
                            if len(a) > 1 and a[1].get("nodeType") == "Literal":
                                fact("requireStr", x)
                        elif nm == "revert":
                            a = x.get("arguments", [])
                            if a and a[0].get("nodeType") == "Literal":
                                fact("revertStr", x)
                    if nt_e == "NewExpression":
                        tn = _type(e)
                        if "contract" in tn or "function" in tn and "returns (contract" in tn:
                            fact("create", x, how="new", what=f.slice(e["src"])[4:60].strip())
                    if nt_e == "MemberAccess":
                        base = _unwrap(e.get("expression", {}))
                        btype = _type(base)
                        member = e.get("memberName", "")
                        tdecl = decls.get(tgt) if tgt is not None else None
                        target_kind = contracts.get(tdecl["contract"], {}).get("kind") if tdecl else None
                        if btype in ("address", "address payable") and member in ("call", "staticcall", "delegatecall"):
                            target_txt = f.slice(base.get("src", "0:0:0"))[:80]
                            checked = _result_checked(x, parent, n, f)
                            d = fact("lowcall", x, op=member, to=target_txt, checked=checked, inLoop=bool(ctx["loop"]))
                            r["lowlevel"].append({"op": member, "line": ln, "target": target_txt})
                            if member != "staticcall":
                                note_call(x)
                            if member == "delegatecall":
                                bv = variables.get(base.get("referencedDeclaration")) if base.get("nodeType") == "Identifier" else None
                                fact("delegatecall", x, fixed=bool(bv and bv["const"]) or target_txt.startswith("address(this"))
                            lit = _addr_literal(base)
                            if lit is not None and 0 < lit <= 0x100:
                                fact("precompile", x, what=hex(lit))
                        elif btype == "address payable" and member in ("transfer", "send"):
                            fact("stipend", x, op=member, to=f.slice(base.get("src", "0:0:0"))[:60], inLoop=bool(ctx["loop"]))
                            note_call(x)
                        elif btype.startswith("contract ") and target_kind != "library":
                            cname_t = btype[len("contract "):]
                            self_call = base.get("nodeType") == "Identifier" and base.get("name") == "this"
                            if base.get("nodeType") == "Identifier" and base.get("name") == "super":
                                pass
                            else:
                                mut = ""
                                fd = e.get("typeDescriptions", {}).get("typeString", "")
                                if " view " in fd + " " or " pure " in fd + " ":
                                    mut = "view"
                                stmt = parent is not None and parent.get("nodeType") == "ExpressionStatement"
                                fact("extcall", x, to=cname_t, fn=member, view=mut == "view", self=self_call,
                                     inLoop=bool(ctx["loop"]), stmt=stmt,
                                     toText=f.slice(base.get("src", "0:0:0"))[:60], args=len(x.get("arguments", [])),
                                     thisArg=any(f.slice(a["src"]).replace(" ", "") == "address(this)" for a in x.get("arguments", [])))
                                if mut != "view":
                                    note_call(x)
                                if member in ERC20_SHAPE and stmt:
                                    # ERC-20's own signature only: ERC-6909's transfer(receiver, id, amount) and
                                    # ERC-721's transferFrom are other functions with the same name
                                    ret = e.get("typeDescriptions", {}).get("typeString", "")
                                    if ret.startswith("function " + ERC20_SHAPE[member]) and "returns (bool)" in ret:
                                        fact("ercNoRet", x, fn=member, to=cname_t)
                                elif member in ERC20_SHAPE:
                                    # the answer is read: decoded as a bool, so a token that answers nothing reverts here
                                    ret = e.get("typeDescriptions", {}).get("typeString", "")
                                    if ret.startswith("function " + ERC20_SHAPE[member]) and "returns (bool)" in ret:
                                        fact("ercBool", x, fn=member, to=cname_t)
                                if member in FEED_READS:
                                    feed_read(x, parent, member, cname_t)
                                if member == "permit":
                                    fact("permit", x)
                                if member == "isValidSignature":
                                    fact("sig1271", x)
                        elif target_kind == "library" and member in SAFE_MOVES:
                            of = base if not btype.startswith("type(library") else _unwrap((x.get("arguments") or [{}])[0])
                            fact("safeerc", x, fn=member, inLoop=bool(ctx["loop"]), to=_clean_type(_type(of)))
                            note_call(x)
                        elif target_kind == "library" and member in ("recover", "tryRecover", "isValidSignatureNow", "recoverCalldata"):
                            fact("ecrecover", x, via=tdecl["contract"])
                        elif member == "encodePacked" and base.get("name") == "abi":
                            dyn = [a for a in x.get("arguments", []) if re.search(r"^(string|bytes)( |$)|\[\]", _type(a))]
                            if len(dyn) >= 2:
                                fact("encodePacked", x)
                        elif member in ("push", "pop") and "storage" in btype:
                            write_to(base, x)
                        if member == "creationCode":
                            fact("create", x, how="creationCode")
                    # the call graph
                    if tgt is not None and decls.get(tgt, {}).get("kind") == "function":
                        td = decls[tgt]
                        ck = "internal"
                        if nt_e == "MemberAccess":
                            base = _unwrap(e.get("expression", {}))
                            btype = _type(base)
                            if btype.startswith("type(library"):
                                ck = "library"
                            elif base.get("nodeType") == "Identifier" and base.get("name") == "this":
                                ck = "self-external"
                            elif base.get("nodeType") == "Identifier" and base.get("name") == "super":
                                ck = "inherited"
                            elif contracts.get(td["contract"], {}).get("kind") == "library":
                                ck = "library"
                            elif btype.startswith("contract ") or btype.startswith("type(contract") or btype.startswith("type(interface"):
                                ck = "external"
                        elif td["contract"] != r["contract"]:
                            ck = "free" if td["contract"].startswith("(") else "inherited"
                        if ck in ("internal", "library", "free", "inherited"):
                            r["_order"].append((f.span(x["src"])[0], "call", tgt, ln))
                        dropped = parent is not None and parent.get("nodeType") == "ExpressionStatement" and _type(x) not in ("", "tuple()")
                        if (tgt, ln) not in seen_calls:
                            seen_calls.add((tgt, ln))
                            r["calls"].append(dict({"to": tgt, "kind": ck, "line": ln}, **({"dropped": True} if dropped else {})))
                    if nt_e == "MemberAccess" and e.get("memberName") == "encodeCall" and x.get("arguments"):
                        t2 = _unwrap(x["arguments"][0]).get("referencedDeclaration")
                        if t2 in decls:
                            r["encodes"].append({"to": t2, "line": ln})
            elif nt == "MemberAccess":
                member = x.get("memberName")
                base = x.get("expression", {})
                bname = base.get("name") if base.get("nodeType") == "Identifier" else None
                if bname == "tx" and member == "origin":
                    fact("origin", x)
                elif bname == "msg" and member == "sender":
                    if not r["_sender"]:
                        r["_sender"] = True
                        fact("sender", x)
                elif bname == "block":
                    if member == "number":
                        fact("blocknumber", x)
                    elif member == "timestamp":
                        if not r["_ts"]:
                            r["_ts"] = True
                            fact("timestamp", x)
                    elif member in ("prevrandao", "difficulty"):
                        fact("prevrandao", x)
                elif member == "balance" and f.slice(base.get("src", "0:0:0")).replace(" ", "") in ("address(this)", "payable(address(this))", "payable(this)"):
                    fact("ownbalance", x)
                elif member in ("code", "codehash") and _type(base) in ("address", "address payable"):
                    fact("codecheck", x, what=member)
                elif member == "selector":
                    # `C.f.selector`: the function is named to be called by its selector (an encoded call, a fuzz target)
                    t2 = _unwrap(base).get("referencedDeclaration")
                    if t2 in decls and decls[t2]["kind"] == "function":
                        r["encodes"].append({"to": t2, "line": f.line_of(x["src"]), "how": "selector"})
                t = x.get("referencedDeclaration")
                if t in decls and decls[t]["kind"] == "field" and "storage" in _type(base):
                    fld = f"{decls[t].get('struct')}.{decls[t]['name']}"
                    is_write = parent is not None and (
                        (parent.get("nodeType") == "Assignment" and parent.get("leftHandSide", {}).get("id") == x.get("id"))
                        or (parent.get("nodeType") == "UnaryOperation" and parent.get("operator") in ("++", "--", "delete")))
                    if not is_write and fld not in [w["field"] for w in r["reads"]]:
                        r["reads"].append({"field": fld, "line": f.line_of(x["src"]), "decl": t})
                if t in decls:
                    add_ref(f, x["src"], t, x.get("memberLocation"))
                    if decls[t]["kind"] in ("error", "event") and t not in r["named"]:
                        r["named"].append(t)
            elif nt == "Identifier":
                t = x.get("referencedDeclaration")
                if t is not None:
                    uses[t] = uses.get(t, 0) + 1
                if t in decls:
                    add_ref(f, x["src"], t)
                    k = decls[t]["kind"]
                    if k in ("error", "event") and t not in r["named"]:
                        r["named"].append(t)
                    if k in ("constant", "immutable", "state") and t not in [c["to"] for c in r["consts"]]:
                        r["consts"].append({"to": t, "line": f.line_of(x["src"])})
                    if k == "state":
                        is_write = parent is not None and (
                            (parent.get("nodeType") == "Assignment" and parent.get("leftHandSide", {}).get("id") == x.get("id"))
                            or (parent.get("nodeType") == "UnaryOperation" and parent.get("operator") in ("++", "--", "delete")))
                        nm = decls[t]["name"]
                        if not is_write and nm not in [w["field"] for w in r["reads"]]:
                            r["reads"].append({"field": nm, "line": f.line_of(x["src"]), "decl": t})
            elif nt in ("IdentifierPath", "UserDefinedTypeName"):
                t = x.get("referencedDeclaration")
                if t in decls:
                    add_ref(f, x["src"], t)
            elif nt == "Assignment":
                write_to(x.get("leftHandSide", {}), x, sets=True)
                cut, by = stored(x.get("leftHandSide", {})), _unwrap(x.get("rightHandSide", {}))
                if cut and (x.get("operator") == "-=" or (by.get("nodeType") == "BinaryOperation" and by.get("operator") == "-"
                                                          and (stored(by.get("leftExpression")) or (0,))[0] == cut[0])):
                    lowered.setdefault(cut[0], f.span(x["src"])[0])
                lhs, rhs = _unwrap(x.get("leftHandSide", {})), _unwrap(x.get("rightHandSide", {}))
                while rhs.get("nodeType") == "FunctionCall" and rhs.get("kind") == "typeConversion" and rhs.get("arguments"):
                    rhs = _unwrap(rhs["arguments"][0])
                lv = variables.get(lhs.get("referencedDeclaration")) if lhs.get("nodeType") == "Identifier" else None
                if lv and lv["state"] and rhs.get("nodeType") == "Identifier" and rhs.get("referencedDeclaration") in param_ids:
                    fact("assignParam", x, what=lv["name"], type=_clean_type(lv["type"]))
            elif nt == "UnaryOperation" and x.get("operator") in ("++", "--", "delete"):
                write_to(x.get("subExpression", {}), x, clear=x.get("operator") == "delete")
            elif nt == "BinaryOperation":
                op = x.get("operator")
                l, rr = _unwrap(x.get("leftExpression", {})), _unwrap(x.get("rightExpression", {}))
                if op in ("<", "<=", ">", ">=", "==", "!="):
                    compared.update(s.get("referencedDeclaration") for s in (l, rr) if s.get("nodeType") == "Identifier")
                    compared.update(s[0] for s in (stored(l), stored(rr)) if s)
                if op == "/":
                    divided.append((f.span(x["src"])[0], x, stored(rr)))
                if op in ("*", "-"):
                    note_earned(x)
                const = _type(x).startswith("int_const") or _type(x).startswith("rational_const")
                if op in ("*", "/") and not const and not r.get("_scale"):
                    for s_ in (l, rr):
                        by = pow10(s_)
                        if by is None and s_.get("nodeType") == "Identifier":
                            by = (variables.get(s_.get("referencedDeclaration")) or {}).get("scale")
                        if by:
                            r["_scale"] = True
                            fact("scale", x, by=by, text=f.slice(x["src"])[:90])
                            break
                if op == "/" and l.get("nodeType") == "BinaryOperation" and l.get("operator") == "*" and not const:
                    fact("muldiv", x, text=f.slice(x["src"])[:90])
                elif op == "*" and not const and any(s.get("nodeType") == "BinaryOperation" and s.get("operator") == "/"
                                                     and not _type(s).startswith(("int_const", "rational_const")) for s in (l, rr)):
                    fact("divmul", x, text=f.slice(x["src"])[:90])
                elif op in ("==", "!=") and ((is_sender(l) and is_origin(rr)) or (is_sender(rr) and is_origin(l))):
                    # "the caller is the account that signed": a test for a caller without code. It names no role,
                    # so it is no guard and no key; the check says what it is
                    fact("originIsSender", x)
                elif op in ("==", "!="):
                    for a, b in ((l, rr), (rr, l)):
                        if is_sender(a):
                            other = f.slice(b.get("src", "0:0:0"))[:60]
                            ov = variables.get(b.get("referencedDeclaration")) if b.get("nodeType") == "Identifier" else None
                            fact("cmpSender", x, to=other, state=bool(ov and (ov["state"] or ov["const"])), role=names_role(x, b, other),
                                 **({"own": True} if own_entry(b) else {}))
                            break
                    for a, b in ((l, rr), (rr, l)):
                        if is_origin(a):
                            fact("originAuth", x)
                            # it is still a key: the role is shown, with how it is read, so that the map of who may
                            # call and the on-chain / off-chain answer do not say "anyone"
                            other = f.slice(b.get("src", "0:0:0"))[:48]
                            ov = variables.get(b.get("referencedDeclaration")) if b.get("nodeType") == "Identifier" else None
                            fact("cmpSender", x, to=other + " (read from tx.origin)", state=bool(ov and (ov["state"] or ov["const"])))
                            break
                if ctx["unchecked"] and op in ("+", "-", "*") and not const and not r.get("_unch"):
                    r["_unch"] = True
                    fact("unchecked", x)
            elif nt == "EmitStatement":
                t = x.get("eventCall", {}).get("expression", {}).get("referencedDeclaration")
                if t is not None:
                    r["emits"].append({"to": t, "line": f.line_of(x["src"])})
            elif nt == "RevertStatement":
                t = x.get("errorCall", {}).get("expression", {}).get("referencedDeclaration")
                if t is not None:
                    r["reverts"].append({"to": t, "line": f.line_of(x["src"])})
            elif nt == "InlineAssembly":
                ops = yul(x.get("AST", {}))
                fact("asm", x, ops=sorted(o for o in ops if o != "gas!"))
                for op in sorted(ops):
                    if op == "gas!":
                        fact("yulgas", x)
                    elif op in ("create", "create2"):
                        fact("create", x, how=op)
                    elif op in ("tstore", "tload"):
                        fact(op, x, what="assembly")
                    elif op == "sstore":
                        if "assembly sstore" not in [w["field"] for w in r["writes"]]:
                            r["writes"].append({"field": "assembly sstore", "line": f.line_of(x["src"]), "decl": None})
                    elif op in ("extcodesize", "extcodehash"):
                        fact("codecheck", x, what=op)
                    elif op == "selfdestruct":
                        fact("selfdestruct", x)
                    elif op == "origin":
                        fact("origin", x)
                    elif op == "number":
                        fact("blocknumber", x)
                    elif op in ("blockhash", "blobhash"):
                        fact(op, x)
                    elif op == "selfbalance":
                        fact("ownbalance", x)
                    elif op in ("call", "delegatecall", "callcode"):
                        fact("lowcall", x, op="assembly " + op, to="", checked=None, inLoop=bool(ctx["loop"]))
                        note_call(x)
                    elif op == "staticcall":
                        fact("lowcall", x, op="assembly staticcall", to="", checked=None, inLoop=bool(ctx["loop"]))
                    if op not in r["asm"] and op != "gas!":
                        r["asm"].append(op)
            elif nt == "TryStatement":
                call = x.get("externalCall", {})
                e = call.get("expression", {})
                if e.get("nodeType") == "FunctionCallOptions":
                    e = e.get("expression", {})
                member = e.get("memberName", "") if e.get("nodeType") == "MemberAccess" else ("new" if e.get("nodeType") == "NewExpression" else "")
                fact("try", x, fn=member, text=f.text_at(f.line_of(x["src"])))
            elif nt == "ModifierInvocation":
                t = x.get("modifierName", {}).get("referencedDeclaration")
                if t in decls and decls[t]["kind"] == "modifier":
                    r["calls"].append({"to": t, "kind": "modifier", "line": f.line_of(x["src"])})
            elif nt in ("ForStatement", "WhileStatement", "DoWhileStatement"):
                cond = x.get("condition") or {}
                grows = None
                stack = [cond]
                while stack:
                    c = stack.pop()
                    if isinstance(c, dict):
                        if c.get("nodeType") == "MemberAccess" and c.get("memberName") == "length":
                            vid, name, _ = storage_base(c.get("expression", {}))
                            if vid is not None:
                                grows = name
                        elif c.get("nodeType") == "Identifier":
                            v = variables.get(c.get("referencedDeclaration"))
                            if v and v["state"] and not v["const"] and re.search(r"count|length|total|num|size|next", v["name"], re.I):
                                grows = grows or v["name"]
                        stack.extend(v for v in c.values() if isinstance(v, (dict, list)))
                    elif isinstance(c, list):
                        stack.extend(c)
                fact("loop", x, over=grows or "")

        def walk(node, parent):
            if isinstance(node, dict):
                nt = node.get("nodeType")
                visit(node, parent)
                if nt == "InlineAssembly":
                    return
                key = {"ForStatement": "loop", "WhileStatement": "loop", "DoWhileStatement": "loop",
                       "UncheckedBlock": "unchecked"}.get(nt)
                if key:
                    ctx[key] += 1
                if nt == "TryStatement":
                    walk(node.get("externalCall"), node)
                    for i, cl in enumerate(node.get("clauses", [])):
                        if i:
                            ctx["catch"] += 1
                        walk(cl, node)
                        if i:
                            ctx["catch"] -= 1
                else:
                    for k, v in node.items():
                        if k == "documentation":
                            continue
                        if isinstance(v, (dict, list)):
                            walk(v, node)
                if key:
                    ctx[key] -= 1
            elif isinstance(node, list):
                for v in node:
                    walk(v, parent)

        walk(n.get("body") or {}, None)
        for m_ in n.get("modifiers", []):
            walk(m_, None)
        walk(n.get("parameters") or {}, None)
        walk(n.get("returnParameters") or {}, None)
        for at, node, by in divided:
            if by and by[0] in lowered and lowered[by[0]] < at and by[0] not in compared:
                fact("divAfterCut", node, what=by[1])
                break
        for rec in feeds:
            # a name bound by `(a, b) = feed.f()` is itself one use; a declared one has none until it is read
            floor = 1 if rec["form"] == "assign" else 0
            fact("feedread", rec["node"], fn=rec["fn"], to=rec["to"],
                 age=bool(rec["hasAge"] and uses.get(rec["age"], 0) > floor),
                 kept=rec["hasAge"], signChecked=rec["ans"] in compared,
                 cast=rec["direct"] or rec["ans"] in to_uint)

    def fn_record(n, f, cname, ckind):
        k = n.get("nodeType")
        s, ln_b = f.span(n["src"])
        start_line, end_line = f.pos(s)[0], f.pos(s + ln_b - 1)[0]
        doc, doc_line = "", start_line
        if isinstance(n.get("documentation"), dict):
            ds = n["documentation"]["src"]
            doc = doc_block(f.slice(ds))
            doc_line = f.line_of(ds)
        name = n.get("name") or n.get("kind") or "?"
        fkind = "modifier" if k == "ModifierDefinition" else n.get("kind", "function")
        if fkind == "freeFunction":
            fkind = "free function"
        plist = n.get("parameters", {}).get("parameters", [])
        rlist = (n.get("returnParameters") or {}).get("parameters", [])
        ptypes = [_clean_type(_type(p)) for p in plist]
        code = "\n".join(f.lines[start_line - 1:end_line])
        return {
            "id": n["id"], "key": f"{cname}.{name}({','.join(ptypes)})", "short": f"{cname}.{name}",
            "contract": cname, "contractKind": ckind, "file": f.path, "where": where(f.path),
            "line": start_line, "endLine": end_line, "docLine": doc_line, "kind": fkind, "name": name,
            "visibility": n.get("visibility", ""), "mutability": n.get("stateMutability", ""),
            "virtual": bool(n.get("virtual")),
            "modifiers": [m_.get("modifierName", {}).get("name", "") for m_ in n.get("modifiers", [])
                          if decls.get(m_.get("modifierName", {}).get("referencedDeclaration"), {}).get("kind") == "modifier"],
            "params": [[_clean_type(_type(p)), p.get("name", "")] for p in plist],
            "returns": [[_clean_type(_type(p)), p.get("name", "")] for p in rlist],
            "selector": n.get("functionSelector", ""), "implemented": n.get("implemented", True),
            "doc": doc, "natspec": natspec(doc),
            "hash": hashlib.sha1(strip_comments(code).encode()).hexdigest()[:12],
            "calls": [], "emits": [], "reverts": [], "reads": [], "writes": [], "asm": [], "lowlevel": [],
            "encodes": [], "targets": [], "consts": [], "named": [], "facts": [], "earns": [], "_order": [], "_sender": False, "_ts": False,
        }

    for nth, (fid, f) in enumerate(files.items()):
        if nth % 8 == 0:
            say.say(f"{len(functions):,} functions so far", nth, len(files))
        w = where(f.path)
        if w == "lib":
            # library code is declared (so calls into it resolve) and not analysed
            ast = sources_ast[f.path]["ast"]
            for top in ast.get("nodes", []):
                if top.get("nodeType") == "ContractDefinition":
                    for n in top.get("nodes", []):
                        if n.get("nodeType") in ("FunctionDefinition", "ModifierDefinition") and "id" in n:
                            r = fn_record(n, f, top["name"] if top["name"] in contracts and contracts[top["name"]]["file"] == f.path else f"{top['name']}@{f.path}", top.get("contractKind"))
                            r["facts"] = _lib_facts(n, f)
                            functions[n["id"]] = r
            continue
        ast = sources_ast[f.path]["ast"]
        units = []
        for top in ast.get("nodes", []):
            if top.get("nodeType") == "ContractDefinition":
                cname = top["name"] if contracts.get(top["name"], {}).get("file") == f.path else f"{top['name']}@{f.path}"
                for n in top.get("nodes", []):
                    if n.get("nodeType") in ("FunctionDefinition", "ModifierDefinition"):
                        units.append((n, cname, top.get("contractKind")))
                    else:
                        _refs_only(n, f, decls, add_ref)
                for b in top.get("baseContracts", []):
                    _refs_only(b, f, decls, add_ref)
            elif top.get("nodeType") == "FunctionDefinition":
                units.append((top, "(" + os.path.basename(f.path).replace(".sol", "") + ")", "file"))
            elif top.get("nodeType") not in ("PragmaDirective", "ImportDirective"):
                _refs_only(top, f, decls, add_ref)
        for n, cname, ckind in units:
            r = fn_record(n, f, cname, ckind)
            functions[n["id"]] = r
            contracts[cname]["functions"].append(n["id"])
            analyse(n, f, r)
            r["_out"] = r.get("_wac") or any(q["k"] in OUT_FACTS and not q.get("view") and "staticcall" not in q.get("op", "") for q in r["facts"])
            for k in ("_sender", "_ts", "_wac", "_unch", "_scale"):
                r.pop(k, None)

    # ── interface functions -> their implementations (by selector) ──
    impls, by_sel = {}, {}
    for fid_, r in functions.items():
        if r["selector"] and r["contractKind"] in ("contract", "library") and r["implemented"] and r["where"] != "lib":
            by_sel.setdefault(r["selector"], []).append(fid_)
    # every selector a contract answers, its base contracts' included
    own_sels, all_sels = {}, {}
    for r in functions.values():
        if r["selector"]:
            own_sels.setdefault(r["contract"], set()).add(r["selector"])
    by_cid = {c["id"]: k for k, c in contracts.items() if "id" in c}
    for k, c in contracts.items():
        got = set(own_sels.get(k, ()))
        for base in c.get("linear", []):
            got |= own_sels.get(by_cid.get(base, ""), set())
        all_sels[k] = got
    for fid_, r in functions.items():
        if r["selector"] and (r["contractKind"] == "interface" or not r["implemented"]):
            cands = [c for c in by_sel.get(r["selector"], []) if functions[c]["contract"] != r["contract"]]
            # a contract that inherits the interface implements it; when none does, one that answers every function of it
            mine = contracts.get(r["contract"], {}).get("id")
            heirs = [c for c in cands if mine in contracts[functions[c]["contract"]].get("linear", [])]
            if not heirs:
                need = own_sels.get(r["contract"], set())
                heirs = [c for c in cands if need <= all_sels.get(functions[c]["contract"], set())]
            if heirs:
                impls[fid_] = heirs
                r["implementedBy"] = heirs

    # ── hand-written runtime edges: calls the compiler cannot see (a callback, a self-call, a fallback route) ──
    def resolve(short):
        short = short.strip()
        if "(" in short:
            return next((i for i, r in functions.items() if r["key"] == short), None)
        return next((i for i, r in functions.items() if r["short"] == short and r["where"] != "lib"), None)

    def fan(target):
        """The functions a target of an edge names. `Vault.pay` is one function. `@external-of:Reads` is every external or
        public function `Reads` declares (a fallback that passes every call it does not know to another contract's code).
        `@callers-of:Frames.relay` is every function whose own body calls `Frames.relay` (a contract that calls itself
        again with the calldata of whichever entry point relayed)."""
        m = re.match(r"^@external-of:(\w+)$", target.strip())
        if m:
            return sorted(r["short"] for r in functions.values() if r["contract"] == m.group(1) and r["where"] != "lib"
                          and r["visibility"] in ("external", "public") and r["kind"] not in ("constructor", "modifier"))
        m = re.match(r"^@callers-of:(.+)$", target.strip())
        if m:
            callee = resolve(m.group(1))
            return sorted({r["short"] for r in functions.values() if callee is not None and r["where"] != "lib"
                           and any(c["to"] == callee for c in r["calls"])}) or [target]
        return [target]

    runtime = []
    rt = project._read_json(os.path.join(project.root, ".forkproof", "runtime-edges.json")) or {}
    for e in rt.get("edges", []):
        a = resolve(e.get("from", ""))
        named = e["to"] if isinstance(e.get("to"), list) else [e.get("to", "")]
        for t in [x for n_ in named for x in (fan(n_) or [n_])]:
            b = resolve(t)
            ok = a is not None and b is not None
            runtime.append({"from": a, "to": b, "fromRef": e.get("from"), "toRef": t, "why": e.get("why", ""), "ok": ok})
            if ok:
                functions[a]["calls"].append({"to": b, "kind": "runtime", "line": None, "why": e.get("why", "")})

    # ── reverse edges ──
    for r in functions.values():
        r["calledBy"] = []
    for fid_, r in functions.items():
        for c in r["calls"]:
            for tt in [c["to"]] + impls.get(c["to"], []):
                # a contract that calls an interface it happens to answer itself is not calling itself
                if tt in functions and not (tt != c["to"] and functions[tt]["contract"] == r["contract"]):
                    functions[tt]["calledBy"].append({"from": fid_, "kind": c["kind"] if tt == c["to"] else "via interface", "line": c["line"]})
        for e in r["encodes"]:
            for tt in [e["to"]] + impls.get(e["to"], []):
                if tt in functions and not (tt != e["to"] and functions[tt]["contract"] == r["contract"]):
                    functions[tt]["calledBy"].append({"from": fid_, "kind": "named by its selector" if e.get("how") == "selector" else "encoded call", "line": e["line"]})

    # ── what a function reaches inside its own compiled code (not across an external call) ──
    inner = {"internal", "free", "library", "inherited", "modifier", "runtime", "self-external"}

    def closure(fid_, kinds, follow_impl=False, limit=4000):
        seen, stack = set(), [fid_]
        while stack and len(seen) < limit:
            x = stack.pop()
            if x in seen or x not in functions:
                continue
            seen.add(x)
            for c in functions[x]["calls"]:
                if c["kind"] in kinds and c["to"] in functions:
                    stack.append(c["to"])
                    if follow_impl:
                        stack.extend(impls.get(c["to"], []))
            if follow_impl:
                for e in functions[x]["encodes"]:
                    stack.append(e["to"])
                    stack.extend(impls.get(e["to"], []))
        return seen

    # a write after a call that leaves the contract inside another function of the project (`_pay(...)`, `token.push(...)`)
    leaves = {fid_ for fid_, r in functions.items() if r["where"] != "lib" and r["contractKind"] != "interface"
              and any(functions[x].get("_out") for x in closure(fid_, inner - {"modifier", "self-external"}))}
    for fid_, r in functions.items():
        order = sorted(r.pop("_order", []), key=lambda q: q[0])
        if not any(q["k"] == "writeAfterCall" for q in r["facts"]):
            via = next(((at, to) for at, what, to, _ in order if what == "call" and to in leaves), None)
            late = next(((field, ln) for at, what, field, ln in order if what == "write" and via and at > via[0]), None)
            if late:
                r["facts"].append({"k": "writeAfterCall", "line": late[1], "what": late[0], "via": functions[via[1]]["short"]})
    for r in functions.values():
        r.pop("_out", None)

    for fid_, r in functions.items():
        if r["where"] == "lib" or r["contractKind"] == "interface":
            r["reach"] = {"functions": 0, "events": [], "errors": [], "writes": [], "facts": []}
            continue
        cl = closure(fid_, inner)
        ev, er, wr, fk = set(), set(), set(), set()
        for x in cl:
            fx = functions[x]
            ev.update(e["to"] for e in fx["emits"])
            er.update(e["to"] for e in fx["reverts"])
            wr.update(w["field"] for w in fx["writes"])
            fk.update(ft["k"] for ft in fx["facts"])
        r["reach"] = {"functions": len(cl) - 1, "events": sorted(ev), "errors": sorted(er), "writes": sorted(wr),
                      "facts": sorted(fk), "ids": sorted(x for x in cl if x != fid_)}

    # ── entry points: who may call, and what guards them ──
    entry = []
    for fid_, r in functions.items():
        r["entry"] = False
        if r["where"] != "src" or r["contractKind"] != "contract" or not r["implemented"]:
            continue
        if contracts[r["contract"]]["abstract"] and False:
            continue
        if r["kind"] in ("constructor", "modifier"):
            continue
        if r["visibility"] not in ("external", "public"):
            continue
        r["entry"] = True
        r["mutating"] = r["mutability"] not in ("view", "pure")
        guards, mods, named = [], [], set()
        for x in [fid_] + r["reach"].get("ids", []):
            fx = functions[x]
            for ft in fx["facts"]:
                if ft["k"] == "cmpSender" and ft.get("role", True):
                    guards.append({"to": ft["to"], "in": fx["short"], "line": ft["line"], "state": ft.get("state", False), "own": ft.get("own", False)})
                    if fx["kind"] == "modifier":
                        named.add(fx["name"])
        for m_ in r["modifiers"]:
            # a modifier whose own comparison was read is already named by who it compares with: one role, one name
            if ACCESS_MOD.match(m_) and m_ not in named:
                mods.append(m_)
        seen_g, uniq = set(), []
        for g in guards:
            if g["to"] not in seen_g:
                seen_g.add(g["to"])
                uniq.append(g)
        # the person an entry belongs to is no role: everybody may call, each for what is theirs
        own = [g["to"] for g in uniq if g["own"]]
        by = [{k: v for k, v in g.items() if k != "own"} for g in uniq if not g["own"]]
        r["guard"] = {"open": not by and not mods, "by": by, "modifiers": mods}
        if own:
            r["guard"]["own"] = own
        if r["mutating"]:
            entry.append(fid_)

    # ── contract-level connections ──
    for c in contracts.values():
        c["out"], c["in"] = {}, {}

    def link(a, b, kind):
        if a == b or a not in contracts or b not in contracts:
            return
        contracts[a]["out"][f"{b}|{kind}"] = contracts[a]["out"].get(f"{b}|{kind}", 0) + 1
        contracts[b]["in"][f"{a}|{kind}"] = contracts[b]["in"].get(f"{a}|{kind}", 0) + 1

    for r in functions.values():
        if r["where"] == "lib":
            continue
        for cc in r["calls"]:
            if cc["to"] in functions:
                link(r["contract"], functions[cc["to"]]["contract"], cc["kind"])
                for im in impls.get(cc["to"], []):
                    # a test's stand-in that implements the interface is not what the app calls
                    if functions[im]["where"] == "src":
                        link(r["contract"], functions[im]["contract"], "via interface")

    # ── tests: which functions of the contracts each test can reach ──
    tests = []
    reach_kinds = inner | {"external"}
    run = sum(1 for r in functions.values() if r["where"] == "test" and r["contractKind"] == "contract" and TEST_FN.match(r["name"]) and r["visibility"] in ("public", "external"))
    say.step("tests", f"{run:,} tests")
    for fid_, r in functions.items():
        if r["where"] != "test" or r["contractKind"] != "contract" or not TEST_FN.match(r["name"]) or r["visibility"] not in ("public", "external"):
            continue
        if len(tests) % 40 == 0:
            say.say(None, len(tests), run)
        cl = closure(fid_, reach_kinds, follow_impl=True)
        if r["name"].startswith(("invariant", "statefulFuzz")):
            for pressed in _pressed(r["contract"], functions, contracts, closure, inner):
                cl |= closure(pressed, reach_kinds, follow_impl=True)
        hits = sorted(x for x in cl if functions[x]["where"] == "src" and functions[x]["contractKind"] != "interface")
        m = re.match(r"^(?:test|testFuzz|testFork|invariant|statefulFuzz|check|prove)_(?:coverage_)?([A-Z][A-Za-z0-9]*\d[a-z]?)(?:_|$)", r["name"])
        kind = ("coverage walk" if r["name"].startswith("test_coverage") else "invariant" if r["name"].startswith(("invariant", "statefulFuzz"))
                else "symbolic" if r["name"].startswith(("check_", "prove_")) else "fuzz" if (r["name"].startswith("testFuzz") or r["params"]) else "unit")
        named = set(r["named"])
        for x in cl:
            if functions[x]["where"] == "test":
                named.update(functions[x]["named"])
        tests.append({"fn": fid_, "id": m.group(1) if m else "", "name": r["name"], "kind": kind, "suite": r["contract"],
                      "file": r["file"], "line": r["line"], "notice": (r["natspec"]["notice"].split("\n")[0] if r["natspec"]["notice"] else ""),
                      "reaches": hits, "names": sorted(named), "params": len(r["params"])})
    reached_by = {}
    for t in tests:
        for x in t["reaches"]:
            reached_by.setdefault(x, []).append(t["fn"])
    for fid_, r in functions.items():
        if r["where"] == "src":
            r["tests"] = reached_by.get(fid_, [])

    keep = {"src", "test"}
    # library functions that nothing of the project calls are dropped: they only made calls resolvable
    used_lib = set()
    for r in functions.values():
        if r["where"] in keep:
            used_lib.update(c["to"] for c in r["calls"])
            used_lib.update(e["to"] for e in r["encodes"])
    fn_out = {str(k): v for k, v in functions.items() if v["where"] in keep or k in used_lib}
    used_decl = set()
    for refs in refs_by_file.values():
        used_decl.update(x[3] for x in refs)
    for v in fn_out.values():
        used_decl.update(e["to"] for e in v["emits"] + v["reverts"] + v["consts"])
        used_decl.update(v["named"])
    decl_out = {str(k): v for k, v in decls.items() if where(v.get("file", "")) in keep or k in used_decl or str(k) in fn_out}

    return {
        "ok": True, "how": how, "builtAt": time.time(), "buildSeconds": round(time.time() - t0, 2),
        "project": {"root": project.root, "name": project.name, "kind": project.kind, "src": project.src,
                    "test": project.test, **_git(project), "solc": project.solc_version or "",
                    "profile": {k: project.profile[k] for k in ("via_ir", "isolate", "evm_version", "hardfork", "optimizer",
                                                                "optimizer_runs") if k in project.profile}},
        "contracts": {k: v for k, v in contracts.items() if v["where"] in keep or any(str(i) in fn_out for i in v["functions"])},
        "functions": fn_out, "decls": decl_out,
        "files": {p: m for p, m in file_meta.items() if m["where"] in keep},
        "refs": {p: v for p, v in refs_by_file.items()},
        "entryPoints": entry, "tests": tests, "testsOk": tests_ok, "testErrors": test_errors[:5],
        "runtime": runtime, "runtimeMissing": [f"{e['fromRef']} -> {e['toRef']}" for e in runtime if not e["ok"]],
    }, list(sources_ast)


def _pressed(suite, functions, contracts, closure, inner):
    """The functions a fuzz campaign calls for an invariant of `suite`: no line of the test calls them, the fuzzer
    does. Read from the suite's `setUp`: the functions it names by selector (`targetSelector`), and every function
    that changes state of a contract it passes to `targetContract` and names no selector of."""
    chain = [suite] + list(contracts.get(suite, {}).get("linearNames", []))
    setup = next((fid for cn in chain for fid in contracts.get(cn, {}).get("functions", [])
                  if fid in functions and functions[fid]["name"] == "setUp"), None)
    if setup is None:
        return []
    by_sel, targets = {}, []
    for x in closure(setup, inner):
        fx = functions[x]
        if fx["where"] != "test":
            continue
        for e in fx["encodes"]:
            if e.get("how") == "selector" and e["to"] in functions and functions[e["to"]]["where"] == "test":
                by_sel.setdefault(functions[e["to"]]["contract"], []).append(e["to"])
        targets += [t for t in fx.get("targets", []) if t not in targets]
    out = [fid for ids in by_sel.values() for fid in ids]
    for t in targets:
        if t in by_sel or t not in contracts or contracts[t].get("where") != "test":
            continue
        out += [fid for fid in contracts[t].get("functions", []) if fid in functions
                and functions[fid]["visibility"] in ("public", "external") and functions[fid]["mutability"] not in ("view", "pure")
                and functions[fid]["kind"] == "function"]
    return out


def _only_test_errors(errors, project):
    """True when every compile error names a file of the test folder (the contracts themselves compile)."""
    for e in errors:
        m = re.search(r"-->\s*([^\s:]+):", e)
        if not m or not project.in_test(m.group(1)):
            return False
    return bool(errors)


def _result_checked(call, parent, fn_node, f):
    """Is the success flag of a low-level call tested? True, False, or None when it cannot be told."""
    # walk up is not possible without parent links: look at the statement text around the call
    ln = f.line_of(call["src"])
    window = "\n".join(f.lines[ln - 1:ln + 6])
    m = re.search(r"\(\s*bool\s+(\w+)", f.lines[ln - 1]) or re.search(r"\b(\w+)\s*,?\s*\)?\s*=\s*[^=]*\.(?:call|staticcall|delegatecall)", f.lines[ln - 1])
    if not m:
        if re.search(r"^\s*(require|assert)\s*\(", f.lines[ln - 1]) or "if (!" in f.lines[ln - 1].replace("if(", "if ("):
            return True
        if re.search(r"\(\s*bool\s*,", f.lines[ln - 1]) is None and "=" not in f.lines[ln - 1].split(".call")[0].split(".staticcall")[0].split(".delegatecall")[0]:
            return False
        return None
    name = m.group(1)
    if re.search(r"(require|assert)\s*\(\s*" + re.escape(name) + r"\b", window) or re.search(r"!\s*" + re.escape(name) + r"\b", window) \
            or re.search(r"\b" + re.escape(name) + r"\s*==\s*false", window) or re.search(r"if\s*\(\s*" + re.escape(name) + r"\b", window) \
            or re.search(r"iszero\(\s*" + re.escape(name) + r"\s*\)", window):
        return True
    return False


def _addr_literal(e):
    """The number inside `address(0x04)` or `address(4)`, or None."""
    e = _unwrap(e)
    if e.get("nodeType") == "FunctionCall" and e.get("kind") == "typeConversion" and e.get("arguments"):
        a = _unwrap(e["arguments"][0])
        if a.get("nodeType") == "Literal" and a.get("kind") == "number":
            try:
                return int(a.get("value", ""), 0)
            except ValueError:
                return None
    if e.get("nodeType") == "Literal" and e.get("kind") == "number":
        try:
            return int(e.get("value", ""), 0)
        except ValueError:
            return None
    return None


def _returned(body):
    """The expressions a body returns."""
    out, stack = [], [body]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if x.get("nodeType") == "Return" and x.get("expression"):
                out.append(x["expression"])
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
        elif isinstance(x, list):
            stack.extend(x)
    return out


def _compares(body):
    """The comparisons of a body by what follows them: (those whose answer can make the call revert, those that name nobody
    who may call). The second set holds a comparison that refuses no one, and one that refuses exactly the address it
    names (`if (msg.sender == X) revert`: everybody but X may call). A comparison in neither set is the condition of a
    branch that returns, or a value handed on (`return msg.sender == owner`), which a caller of the function may turn into
    a refusal."""
    refuses, lets_go = set(), set()

    def shut_out(e, when):
        """Of a condition that refuses the call when it is `when`: the comparisons that refuse because both sides are equal."""
        e = _unwrap(e) if isinstance(e, dict) else {}
        nt, op = e.get("nodeType"), e.get("operator")
        if nt == "UnaryOperation" and op == "!":
            shut_out(e.get("subExpression"), not when)
        elif nt == "BinaryOperation" and op in ("||", "&&"):
            shut_out(e.get("leftExpression"), when)
            shut_out(e.get("rightExpression"), when)
        elif nt == "BinaryOperation" and op in ("==", "!=") and (op == "==") == when:
            lets_go.add(e.get("id"))

    def inside(x, into):
        if isinstance(x, dict):
            if x.get("nodeType") == "BinaryOperation" and x.get("operator") in ("==", "!="):
                into.add(x.get("id"))
            for v in x.values():
                inside(v, into)
        elif isinstance(x, list):
            for v in x:
                inside(v, into)

    def ends(st):
        """'revert', 'return' or '' : what the branch's own statements do, blocks opened."""
        if not isinstance(st, dict):
            return ""
        nt = st.get("nodeType")
        if nt in ("Block", "UncheckedBlock"):
            got = {ends(s) for s in st.get("statements") or []}
            return "revert" if "revert" in got else "return" if "return" in got else ""
        if nt == "RevertStatement":
            return "revert"
        if nt == "Return":
            return "return"
        if nt == "InlineAssembly":
            return "return"                    # what it does is not read: kept as if it could refuse
        if nt == "ExpressionStatement" and (st.get("expression") or {}).get("nodeType") == "FunctionCall":
            e = st["expression"].get("expression") or {}
            name = e.get("name") or e.get("memberName") or ""
            return "revert" if name in ("require", "assert") or re.search(r"revert|throw|unauthori|refuse|deny|check|only", name, re.I) else ""
        return ""

    stack = [body or {}]
    while stack:
        x = stack.pop()
        if isinstance(x, list):
            stack.extend(x)
        elif isinstance(x, dict):
            nt = x.get("nodeType")
            if nt == "IfStatement":
                yes, no = ends(x.get("trueBody")), ends(x.get("falseBody"))
                how = {yes, no}
                if "revert" in how:
                    inside(x.get("condition"), refuses)
                    if yes != no:
                        shut_out(x.get("condition"), yes == "revert")
                elif "return" not in how:
                    inside(x.get("condition"), lets_go)
            elif nt == "FunctionCall" and (x.get("expression") or {}).get("name") in ("require", "assert") and x.get("arguments"):
                inside(x["arguments"][0], refuses)
                shut_out(x["arguments"][0], False)
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
    return refuses, lets_go


def _lib_facts(n, f):
    """A library function's facts in short: only whether it compares the caller (so a guard through it is seen)."""
    facts = []
    refuses, lets_go = _compares(n.get("body"))
    stack = [n.get("body") or {}]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if x.get("nodeType") == "BinaryOperation" and x.get("operator") in ("==", "!="):
                for a, b in ((x.get("leftExpression", {}), x.get("rightExpression", {})), (x.get("rightExpression", {}), x.get("leftExpression", {}))):
                    a = _unwrap(a)
                    is_s = (a.get("nodeType") == "MemberAccess" and a.get("memberName") == "sender") or \
                           (a.get("nodeType") == "FunctionCall" and a.get("expression", {}).get("name") == "_msgSender")
                    if is_s:
                        to = f.slice(_unwrap(b).get("src", "0:0:0"))[:60]
                        facts.append({"k": "cmpSender", "line": f.line_of(x["src"]), "to": to, "state": True,
                                      "role": x.get("id") not in lets_go and (to.replace(" ", "") != "address(this)" or x.get("id") in refuses)})
                        break
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
        elif isinstance(x, list):
            stack.extend(x)
    return facts


def _refs_only(node, f, decls, add_ref):
    """Clickable names outside function bodies (state variables, structs, events, base contracts)."""
    stack = [node]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if x.get("nodeType") in ("IdentifierPath", "UserDefinedTypeName", "Identifier"):
                t = x.get("referencedDeclaration")
                if t in decls:
                    add_ref(f, x["src"], t)
            stack.extend(v for k, v in x.items() if k != "documentation" and isinstance(v, (dict, list)))
        elif isinstance(x, list):
            stack.extend(x)


def file_payload(project, path):
    """One source file for the reader, with the proof of what it is: the SHA-256 of its bytes on disk (the page hashes
    what it shows and compares), and whether those bytes are the file of the last commit."""
    full = os.path.realpath(os.path.join(project.root, path))
    if not full.startswith(os.path.realpath(project.root) + os.sep) or not full.endswith(".sol"):
        raise OSError("not a Solidity file of the project")
    with open(full, "rb") as fh:
        raw = fh.read()
    committed = None
    head = project.git("rev-parse", f"HEAD:{path}")
    if re.match(r"^[0-9a-f]{40,64}$", head or ""):
        committed = project.git("hash-object", "--", path) == head
    return {"path": path, "text": raw.decode("utf-8", errors="replace"), "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw), "committed": committed}
