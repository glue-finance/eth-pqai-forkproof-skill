"""What a contract of the project inherits from a library is a part of that contract.

    contract Vault is ERC4626 { ... }          // `deposit`, `withdraw`, `transfer` are written in the library, and people call them on the vault

The pages, the tests and the lists of an audit keep to the project's own files. What the contracts DO (who can call them,
what a key can stop, whether people get out) is asked of the whole contract: `of(index)`. Nothing here knows a library by name.
"""


def based(sources_ast, home):
    """The files of libraries that hold a base contract of a contract of the project."""
    at, out = {}, set()
    for path, s in sources_ast.items():
        for n in s["ast"].get("nodes", []):
            if n.get("nodeType") == "ContractDefinition":
                at[n["id"]] = (path, n)
    for path, n in at.values():
        if n.get("contractKind") == "contract" and home(path) == "src":
            out |= {at[b][0] for b in n.get("linearizedBaseContracts") or [] if b in at and at[b][1].get("contractKind") == "contract" and home(at[b][0]) == "lib"}
    return out


def inherited(contracts, functions, files, home):
    """The functions of those base contracts that somebody can call on a contract of the project: declared outside the project, and
    replaced by no contract closer to the one that is deployed."""
    by_id, out = {c["id"]: c for c in contracts.values() if c.get("id") is not None}, set()
    for c in contracts.values():
        if c["kind"] != "contract" or c.get("abstract") or home(c["file"]) != "src":
            continue
        said = set()
        for b in [c["id"]] + [x for x in c.get("linear") or [] if x != c["id"]]:
            for i in (by_id.get(b) or {}).get("functions", []):
                f = functions.get(i) or {}
                if f.get("visibility") not in ("external", "public") or not f.get("implemented") or f.get("kind") in ("constructor", "modifier"):
                    continue
                key = f.get("selector") or f.get("kind")
                if key not in said:
                    said.add(key)
                    if f["file"] in files:
                        out.add(i)
    return out


def replaced(functions):
    """{a function or modifier: everything that takes its place in a contract that inherits it}. A call of the base's `totalAssets()`
    runs what the contract that is created writes there."""
    out = {}
    for i, f in functions.items():
        if f.get("where") == "test":
            continue                                # a stand-in of the tests takes the place of nothing that is deployed
        todo, met = list(f.get("overrides") or []), set()
        while todo:
            b = todo.pop()
            if b not in met and b in functions:
                met.add(b)
                out.setdefault(b, []).append(i)
                todo += functions[b].get("overrides") or []
    return out


def of(index):
    """The index as the deployed contracts are: the code they inherit from a library counts as the project's own, and so do the
    entry points that come with it. For whoever says what the contracts do; the pages, the tests and the lists keep to the
    project's own files. Asked of an index that is whole already, it hands it back."""
    if not index.get("inherited") and not index.get("based") or index.get("isWhole"):
        return index
    back = lambda x: dict(x, where="src", **({"entry": x["base"] == "entry"} if "selector" in x else {})) if x.get("base") else x
    return dict(index, isWhole=True, functions={k: back(v) for k, v in index["functions"].items()}, contracts={k: back(v) for k, v in index["contracts"].items()},
                files={**index["files"], **{p: dict(m, where="src") for p, m in index["based"].items()}}, entryPoints=list(index["entryPoints"]) + list(index["inherited"]))
