#!/usr/bin/env python3
"""Code nobody runs: every declaration of the contracts that nothing uses, from the compiler's own numbers.

  python3 check_dead_code.py [project]          one line per dead declaration; exit 1 when there is one
  python3 check_dead_code.py [project] --json   the same as JSON

The compiler gives every declaration a number and writes that number at each use. A declaration is dead when no code that
can run holds its number: an internal function that no entry point reaches, a modifier, a private or internal variable, a
constant, an error, an event, a struct, an enum, a parameter, a local variable, an imported name. A variable that is
written and never read is dead too. A use in a test does not count: an error that only a test names is dead.

What is never reported, because something outside the code can use it: a function with a body that anybody can call, the
getter of a public variable, a declaration without a body, an override of a function that is reached, the parameter of a
function that is virtual or an override, a named return value, and the gap an upgradeable contract keeps in its storage.

A declaration you keep on purpose is written in .forkproof/config.json, by the name this script prints, with its reason:

  "keptUnused": {"Vault.OLD_LIMIT": "the first version of the app reads it from the verified source"}

The list has to stay true: a kept name that no longer exists, or that is used again, fails as well.

It reads the contracts and writes nothing. Exit 0 when nothing is dead, 1 when something is, or when the kept list is no
longer true, 2 when the contracts do not compile.
"""
import argparse
import json
import os
import re
import sys

from _common import open_project, read

FUNCTIONS = ("FunctionDefinition", "ModifierDefinition")
WHAT = {"ErrorDefinition": "error", "EventDefinition": "event", "StructDefinition": "struct", "EnumDefinition": "enum",
        "UserDefinedValueTypeDefinition": "type", "ModifierDefinition": "modifier", "FunctionDefinition": "function"}
GAP = re.compile(r"^_*gap\w*$|_gap$", re.I)


class Tree:
    """The declarations and the uses of a whole program tree. `ctx` is the function or the modifier a node stands in."""

    def __init__(self, sources):
        self.decl, self.ctx, self.where = {}, {}, {}        # id -> node, id -> enclosing function id, id -> (file, contract)
        self.uses, self.writes = {}, set()                  # id -> [(ctx, node id)], the uses that only write
        self.by_file, self.imports, self.exports = {}, {}, {}
        self.first = {}                                     # file -> the first name of every `Name.Member` written as a type
        for path, s in sources.items():
            ast = s["ast"]
            self.by_file[path], self.imports[path], self.first[path] = set(), [], set()
            self.exports[path] = ast.get("exportedSymbols") or {}
            self._walk(ast, path, None, None)

    def _use(self, did, path, ctx, node):
        if isinstance(did, int) and did > 0:
            self.uses.setdefault(did, []).append((ctx, node))
            self.by_file[path].add(did)

    def _walk(self, node, path, contract, ctx):
        stack = [(node, contract, ctx)]
        while stack:
            x, contract, ctx = stack.pop()
            if isinstance(x, list):
                stack.extend((v, contract, ctx) for v in x if isinstance(v, (dict, list)))
                continue
            kind = x.get("nodeType")
            if kind == "ImportDirective":
                self.imports[path].append(x)
                continue
            if kind == "ContractDefinition":
                self.decl[x["id"]], self.where[x["id"]] = x, (path, None)
                contract = x
            elif kind in WHAT or kind == "VariableDeclaration":
                self.decl[x["id"]], self.ctx[x["id"]], self.where[x["id"]] = x, ctx, (path, contract)
                if kind in FUNCTIONS:
                    ctx = x["id"]
            elif kind == "InlineAssembly":
                for r in x.get("externalReferences") or []:
                    self._use(r.get("declaration"), path, ctx, None)
            elif kind == "Assignment" and x.get("operator") == "=":
                for side in self._targets(x.get("leftHandSide")):
                    self.writes.add(side)
            if kind == "IdentifierPath" and "." in x.get("name", ""):
                self.first[path].add(x["name"].split(".")[0])
            if isinstance(x.get("referencedDeclaration"), int):
                self._use(x["referencedDeclaration"], path, ctx, x.get("id"))
            if kind in ("BinaryOperation", "UnaryOperation"):       # an operator somebody defined for a type
                self._use(x.get("function"), path, ctx, None)
            stack.extend((v, contract, ctx) for v in x.values() if isinstance(v, (dict, list)))

    @staticmethod
    def _targets(side):
        """The names an assignment writes whole: `x = 1` and `(x, y) = f()`, not `x[1] = 1`."""
        if not isinstance(side, dict):
            return []
        if side.get("nodeType") == "TupleExpression":
            return [i for c in side.get("components") or [] for i in Tree._targets(c)]
        return [side["id"]] if side.get("nodeType") == "Identifier" else []

    def alive(self):
        """The functions and modifiers that can run, from the entry points down; an override of one that runs runs too."""
        over = {}
        for i, n in self.decl.items():
            for b in (n.get("baseFunctions") or []) + (n.get("baseModifiers") or []):
                over.setdefault(b, []).append(i)
        inside = {}
        for did, places in self.uses.items():
            if self.decl.get(did, {}).get("nodeType") in FUNCTIONS:
                for ctx, _ in places:
                    inside.setdefault(ctx, set()).add(did)
        start = [i for i, n in self.decl.items() if n["nodeType"] == "FunctionDefinition"
                 and (n.get("visibility") in ("external", "public") or n.get("kind") in ("constructor", "receive", "fallback"))]
        todo, seen = start + list(inside.get(None, ())), set()
        while todo:
            i = todo.pop()
            if i not in seen:
                seen.add(i)
                todo += list(inside.get(i, ())) + over.get(i, [])
        return seen

    def used(self, did, alive):
        """Is it named by code that can run? `written` when each of those places only writes it."""
        places = [n for ctx, n in self.uses.get(did, []) if ctx is None or ctx in alive]
        return "" if not places else "written" if all(n in self.writes for n in places) else "read"


def label(tree, did):
    """The name this script prints and the kept list uses: `Vault.fee`, `Vault.deposit.assets`, `BadInput` of a file."""
    n = tree.decl[did]
    parts, ctx, contract = [n.get("name") or n.get("kind")], tree.ctx.get(did), tree.where[did][1]
    if ctx in tree.decl and n["nodeType"] == "VariableDeclaration":
        f = tree.decl[ctx]
        parts.insert(0, f.get("name") or f.get("kind"))
    if contract:
        parts.insert(0, contract["name"])
    if n["nodeType"] == "FunctionDefinition" and any(
            i != did and o.get("name") == n["name"] and o["nodeType"] == "FunctionDefinition" and tree.where[i] == tree.where[did]
            for i, o in tree.decl.items()):                         # two functions of one name: their types tell them apart
        types = [re.sub(r"^(struct|contract|enum) ", "", p.get("typeDescriptions", {}).get("typeString", "?")).split(" ")[0]
                 for p in n["parameters"]["parameters"]]
        parts[-1] += f"({','.join(types)})"
    return ".".join(parts)


def inherited(tree, project):
    """The ids of every contract, interface and base a contract of the project is built from."""
    out = set()
    for i, n in tree.decl.items():
        if n["nodeType"] == "ContractDefinition" and n.get("contractKind") != "interface" and project.in_src(tree.where[i][0]):
            out |= set(n.get("linearizedBaseContracts") or [])
    return out


def outside_imports(project):
    """The text of every import of the project's other Solidity files (tests, scripts), with the text of its file."""
    out, src = [], set(project.sources(project.src))
    for folder in {project.test or "test", "script", "scripts"}:
        for path in project.sources(folder):
            if path not in src:
                text = read(path if os.path.isabs(path) else os.path.join(project.root, path)) or ""
                out += [(m.group(0), text) for m in re.finditer(r"\bimport\b[^;]*;", text)]
    return out


def dead(project, sources):
    """[{name, what, file, line, why}] of everything nothing uses, in file and line order."""
    tree = Tree(sources)
    alive, built = tree.alive(), inherited(tree, project)
    texts, out = {}, []

    def line_of(path, node):
        if path not in texts:
            texts[path] = (read(os.path.join(project.root, path)) or "").encode("utf-8")
        return texts[path][:int(node["src"].split(":")[0])].count(b"\n") + 1

    def add(did, what, why):
        path = tree.where[did][0]
        out.append({"name": label(tree, did), "what": what, "file": path, "line": line_of(path, tree.decl[did]), "why": why})

    params, locals_ = {}, set()
    for i, n in tree.decl.items():
        if n["nodeType"] in FUNCTIONS and n.get("body"):
            fixed = n.get("virtual") or n.get("overrides") or n.get("baseFunctions") or n.get("baseModifiers")
            for p in (n.get("parameters") or {}).get("parameters", []):
                params[p["id"]] = bool(fixed)
    for path, s in sources.items():
        if project.in_src(path):
            stack = [s["ast"]]
            while stack:
                x = stack.pop()
                if isinstance(x, dict):
                    if x.get("nodeType") == "VariableDeclarationStatement":
                        locals_ |= {d["id"] for d in x.get("declarations") or [] if d}
                    stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
                else:
                    stack.extend(v for v in x if isinstance(v, (dict, list)))

    for i, n in tree.decl.items():
        kind, (path, contract) = n["nodeType"], tree.where[i]
        if kind == "ContractDefinition" or not project.in_src(path) or not n.get("name") and kind != "FunctionDefinition":
            continue
        # an interface nobody here is built from describes somebody else's contract: what it declares is not ours to use
        if contract and contract.get("contractKind") == "interface" and contract["id"] not in built:
            continue
        if kind in FUNCTIONS:
            if i not in alive and (n.get("implemented", True) and n.get("body") is not None):
                named = tree.uses.get(i)
                add(i, WHAT[kind], "only code that never runs names it" if named else "nothing calls it" if kind == "FunctionDefinition" else "no function carries it")
            continue
        state = tree.used(i, alive)
        if kind != "VariableDeclaration":
            if not state:
                add(i, WHAT[kind], {"error": "nothing reverts with it", "event": "nothing emits it"}.get(WHAT[kind], "nothing uses it"))
            continue
        ctx = tree.ctx.get(i)
        if ctx is not None:
            if ctx not in alive:
                continue                                            # its function is dead, and that one line says it
            if i in params:
                if not state and not params[i]:
                    add(i, "parameter", "its function never reads it: take it out, or take its name out when a caller you do not write sets the shape")
            elif i in locals_ and state != "read":
                add(i, "local variable", "it is written and never read" if state else "nothing reads it")
        elif n.get("stateVariable") or n.get("constant"):
            what = "constant" if n.get("constant") else "immutable" if n.get("mutability") == "immutable" else "variable"
            if n.get("visibility") == "public" or GAP.search(n["name"]):
                continue
            if state != "read":
                add(i, what, "it is written and never read" if state else "nothing reads it")

    out += dead_imports(project, tree, sources, line_of)
    return sorted(out, key=lambda d: (d["file"], d["line"], d["name"]))


def dead_imports(project, tree, sources, line_of):
    """The imported names a file does not use, and that no other file takes from it."""
    out, outside = [], outside_imports(project)

    def takes(path, ids, name, seen):
        """Does this file use one of these declarations, or does a file that imports it from here?"""
        if path in seen:
            return False
        seen.add(path)
        if ids & tree.by_file.get(path, set()) or name in tree.first.get(path, ()):
            return True
        text = read(os.path.join(project.root, path)) or ""
        if re.search(r"@inheritdoc\s+" + re.escape(name) + r"\b", text):
            return True
        for other, found in tree.imports.items():
            for d in found:
                if d.get("absolutePath") == path:
                    names = [a["foreign"].get("name") for a in d.get("symbolAliases") or []]
                    if (not names or name in names) and takes(other, ids, name, seen):
                        return True
        base = os.path.basename(path)
        return any(re.search(r"[/\"']" + re.escape(base) + r"[\"']", stmt) and re.search(r"\b" + re.escape(name) + r"\b", body)
                   and ("{" not in stmt or re.search(r"\b" + re.escape(name) + r"\b", stmt)) for stmt, body in outside)

    for path, found in tree.imports.items():
        if not project.in_src(path):
            continue
        if all(n["nodeType"] in ("ImportDirective", "PragmaDirective") for n in sources[path]["ast"].get("nodes", [])):
            continue                                                # a file that only gathers others
        for d in found:
            exported = tree.exports.get(d.get("absolutePath"), {})
            aliases = d.get("symbolAliases") or []
            for a in aliases:
                name = a["foreign"].get("name", "?")
                if not takes(path, set(exported.get(name, [])) | {a["foreign"].get("referencedDeclaration")} - {None}, name, set()):
                    out.append({"name": f"{path}:{a.get('local') or name}", "what": "import", "file": path, "line": line_of(path, d),
                                "why": "the file does not use it"})
            if not aliases and exported and not any(takes(path, set(ids), name, set()) for name, ids in exported.items()):
                out.append({"name": f"{path}:{os.path.basename(d['absolutePath'])}", "what": "import", "file": path, "line": line_of(path, d),
                            "why": "the file uses nothing of it"})
    return out


def kept(project):
    cfg = project._read_json(os.path.join(project.root, ".forkproof", "config.json")) or {}
    table = cfg.get("keptUnused")
    return table if isinstance(table, dict) else {}


def judge(found, keep):
    """(what is dead and not kept, one line per entry of the kept list that is no longer true)."""
    names = {d["name"] for d in found}
    wrong = [f"KEPT LIST   .forkproof/config.json, `keptUnused`: `{k}` is used again, or gone: take the line out" for k in keep if k not in names]
    wrong += [f"KEPT LIST   .forkproof/config.json, `keptUnused`: `{k}` has no reason. Write in one sentence why it stays"
              for k, why in keep.items() if k in names and len(str(why).strip()) < 12]
    return [d for d in found if d["name"] not in keep], wrong


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    project = open_project(a.project)
    out, errors, _how = project.compile_ast()
    if errors or not out.get("sources"):
        print("DOES NOT COMPILE  the contracts do not compile, so nothing can be said about what they use:")
        for e in errors[:6]:
            print("    " + str(e).strip().split("\n")[0])
        sys.exit(2)
    keep = kept(project)
    found, wrong = judge(dead(project, out["sources"]), keep)
    if a.json:
        print(json.dumps({"dead": found, "kept": keep, "wrong": wrong}, indent=1))
    else:
        for d in found:
            print(f"DEAD        {d['file']}:{d['line']} the {d['what']} `{d['name']}`: {d['why']}")
        for w in wrong:
            print(w)
        if found:
            print(f"{len(found)} dead. Delete each one, or keep it with its reason in .forkproof/config.json: "
                  '"keptUnused": {"' + found[0]["name"] + '": "why it stays"}')
        elif not wrong:
            print("no dead code" + (f"; {len(keep)} kept on purpose" if keep else ""))
    sys.exit(1 if found or wrong else 0)


if __name__ == "__main__":
    main()
