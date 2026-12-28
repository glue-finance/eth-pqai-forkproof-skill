#!/usr/bin/env python3
"""Is the code on the chain the code of this build? Run it after a deployment, before anybody sends value.

  python3 check_deployed.py [project] --rpc URL --address 0x... --contract Vault

  --rpc URL            a node of the chain (default: the environment variable ETH_RPC_URL). Only two or three questions are
                       asked: the chain's number, the code at the address, and one storage slot that tells a proxy
  --contract NAME      the contract's name, or src/Vault.sol:Vault when two files hold a contract of one name
  --sourcify           also ask Sourcify whether it holds a verified source for the address (see below)
  --ignore-metadata    take the code as the same when only the compiler's fingerprint of the sources differs

It compares the runtime the node answers with the runtime of the last build, byte by byte. Build first, from a clean tree
of the commit you deployed: `forge clean && forge build`. Three things differ on purpose, and are read out loud:

  immutables        the values the constructor wrote into the code: compare each with what you meant to deploy
  linked libraries  the addresses of the libraries the code calls: check each of them the same way
  the metadata      a fingerprint of the sources and the settings, at the end of the code. When it alone differs, the
                    instructions are the same, and a comment, a path or a setting was not: exit 1, unless --ignore-metadata

With `--sourcify` it asks one thing more: does Sourcify, a public service, hold a source for this address that compiles to
the code on the chain? It prints what it sends before it sends it: the chain's number and the address, to sourcify.dev, and
nothing of the project. Whoever runs that service then knows that somebody at your network address asked about it.

It says nothing about storage: read the owner, the settings and the bindings the constructor wrote, one by one.
It sends no transaction and writes nothing. Exit 0 when the code is the same, 1 when it is not or there is none at the
address, 2 when nothing could be compared (no build, no answer from the node).
"""
import argparse
import glob
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

from _common import open_project

IMPLEMENTATION = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"        # ERC-1967
SOURCIFY = "https://sourcify.dev/server/v2/contract"
METADATA = re.compile(rb"\xa2\x64ipfs\x58\x22\x12\x20.{32}\x64solc\x43.{3}\x00\x33", re.S)
CLONE = re.compile(r"^363d3d373d3d3d363d73([0-9a-f]{40})5af43d82803e903d91602b57fd5bf3$")


class NoAnswer(Exception):
    pass


def ask(url, method, *params):
    """One question to the node. The address of the node can hold a key, so it is never printed."""
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": list(params)}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "User-Agent": "check-deployed"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            out = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise NoAnswer(f"the node at {host(url)} answered {e.code} to {method}")
    except (OSError, ValueError) as e:
        raise NoAnswer(f"the node at {host(url)} did not answer {method}: {getattr(e, 'reason', e)}")
    if not isinstance(out, dict) or "result" not in out:
        raise NoAnswer(f"the node at {host(url)} refused {method}: {(out.get('error') or {}).get('message', 'no result') if isinstance(out, dict) else 'no result'}")
    return out["result"]


def host(url):
    return urllib.parse.urlsplit(url).hostname or "the address given"


def sourcify(chain_id, address):
    """Does Sourcify hold a source that compiles to the code at this address? True, False, or None when it gave no answer
    that can be read. It says first what it sends. It never changes the result of the comparison: a source that is held
    there is some source, and only the comparison says that it is this one."""
    url = f"{SOURCIFY}/{chain_id}/{address}"
    print(f"asking {host(url)} about chain {chain_id} and the address {address}: GET {url}, as `check-deployed`. Nothing of the project is sent", flush=True)
    said, why = None, ""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "check-deployed"}), timeout=30) as r:
            said = json.loads(r.read(5_000_000))
    except urllib.error.HTTPError as e:
        try:                                                        # "not verified" comes as 404 with the same JSON
            said, why = json.loads(e.read(100_000)) if e.code == 404 else None, f"it answered {e.code}"
        except (OSError, ValueError):
            why = f"it answered {e.code}"
    except (OSError, ValueError) as e:
        why = str(getattr(e, "reason", e))
    if not isinstance(said, dict) or "match" not in said:
        print(f"NO ANSWER   {host(url)} gave no answer that can be read" + (f": {why}" if why else ""))
        return None
    kind = said.get("runtimeMatch") or said.get("match")
    if not kind:
        print(f"NOT HELD    {host(url)} holds no verified source for this address")
        return False
    print(f"VERIFIED    {host(url)} holds a source that compiles to this code" + ("" if kind == "exact_match" else ", the compiler's fingerprint of the sources excepted"))
    return True


def artifacts(project, name):
    """[(where, {"object", "immutables": {id: [(start, length)]}, "links": {library: [(start, length)]}, "file"})] of a contract."""
    want, _, short = name.rpartition(":")
    out = []

    def spans(refs):
        return [(int(r["start"]), int(r["length"])) for r in refs]

    def links(refs):
        return {f"{f}:{lib}": spans(at) for f, libs in (refs or {}).items() for lib, at in libs.items()}

    def take(where, code, immutables, linked, file):
        if code and code not in ("0x", "") and (not want or os.path.normpath(where) == os.path.normpath(want)):
            out.append((where, {"object": code[2:] if code.startswith("0x") else code, "immutables": {k: spans(v) for k, v in (immutables or {}).items()},
                                "links": links(linked), "file": file}))

    if project.kind == "foundry":
        for f in sorted(glob.glob(os.path.join(project.root, project.out, "**", short + ".json"), recursive=True)):
            a = project._read_json(f) or {}
            d = a.get("deployedBytecode")
            if isinstance(d, dict):
                meta = a.get("metadata") if isinstance(a.get("metadata"), dict) else {}
                target = (meta.get("settings") or {}).get("compilationTarget") or {}
                where = next(iter(target), None) or (a.get("ast") or {}).get("absolutePath") or os.path.basename(os.path.dirname(f))
                take(where, d.get("object"), d.get("immutableReferences"), d.get("linkReferences"), f)
        inside = [x for x in out if project.in_src(x[0])]
        return inside or out
    for f in sorted(glob.glob(os.path.join(project.root, project.out, "build-info", "*.json"))):
        contracts = ((project._read_json(f) or {}).get("output") or {}).get("contracts") or {}
        for where, held in contracts.items():
            d = ((held.get(short) or {}).get("evm") or {}).get("deployedBytecode")
            if d:
                out = [x for x in out if x[0] != where]                 # the newest build of a file is the last one read
                take(re.sub(r"^project/", "", where), d.get("object"), d.get("immutableReferences"), d.get("linkReferences"), f)
    return out


def compare(built, chain, address):
    """{"same", "metadata", "lines"}: the runtime of an artifact against the bytes of the chain."""
    lines, zero = [], lambda b, at, n: b[:at] + b"\0" * n + b[at + n:]
    raw = bytes.fromhex(re.sub(r"__.{36}__", "0" * 40, built["object"]))
    if len(raw) != len(chain):
        return {"same": False, "metadata": False, "lines": [f"the lengths differ: {len(chain):,} bytes on the chain, {len(raw):,} in the build"]}
    ok = True
    if raw[:1] == b"\x73" and raw[1:21] == b"\0" * 20 and raw[21:23] == b"\x30\x14":     # a library holds its own address
        if chain[1:21].hex() != address.lower()[2:]:
            ok = False
            lines.append(f"the library's own address in its code is 0x{chain[1:21].hex()}, and it stands at {address}")
        chain = zero(chain, 1, 20)
    for title, table in (("immutable", built["immutables"]), ("library", built["links"])):
        for name, spans in table.items():
            values = {chain[at:at + n].hex() for at, n in spans}
            if len(values) > 1:
                ok = False
            value = " and ".join(sorted("0x" + v for v in values))
            lines.append(f"{title:10} {built.get('names', {}).get(name, name)} = {value}" + ("" if len(values) == 1 else ": one value was expected at every place"))
            for at, n in spans:
                raw, chain = zero(raw, at, n), zero(chain, at, n)
    if raw == chain:
        return {"same": ok, "metadata": False, "lines": lines}
    bare_raw, bare_chain = raw, chain
    for m in METADATA.finditer(raw):
        bare_raw, bare_chain = zero(bare_raw, m.start(), len(m.group(0))), zero(bare_chain, m.start(), len(m.group(0)))
    if bare_raw == bare_chain:
        return {"same": False, "metadata": ok, "lines": lines}
    differ = [i for i, (x, y) in enumerate(zip(bare_raw, bare_chain)) if x != y]
    lines.append(f"{len(differ):,} of {len(raw):,} bytes differ, the first at byte {differ[0]:,}")
    return {"same": False, "metadata": False, "lines": lines}


def names_of(project, built):
    """The immutables by the names the source gives them, when the numbers of the build are the compiler's of today."""
    if not built["immutables"]:
        return {}
    out, _errors, _how = project.compile_ast()
    found, stack = {}, [s["ast"] for s in out.get("sources", {}).values()]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if x.get("nodeType") == "VariableDeclaration" and x.get("mutability") == "immutable":
                found[str(x["id"])] = x["name"]
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
        else:
            stack.extend(v for v in x if isinstance(v, (dict, list)))
    return found if all(k in found for k in built["immutables"]) else {}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--rpc", default=os.environ.get("ETH_RPC_URL", ""))
    ap.add_argument("--address", required=True)
    ap.add_argument("--contract", required=True)
    ap.add_argument("--ignore-metadata", action="store_true")
    ap.add_argument("--sourcify", action="store_true")
    a = ap.parse_args()

    def stop(words):
        print(words)
        sys.exit(2)

    if not a.rpc:
        stop("name a node of the chain: --rpc URL, or the environment variable ETH_RPC_URL")
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", a.address):
        stop(f"{a.address} is no address: 0x and 40 characters")
    project = open_project(a.project)
    found = artifacts(project, a.contract)
    if not found:
        stop(f"the build holds no code of `{a.contract}`. Build the commit you deployed first: " + ("forge clean && forge build" if project.kind == "foundry" else "npx hardhat clean && npx hardhat compile"))
    if len(found) > 1:
        stop(f"{len(found)} contracts are called {a.contract}: name one as " + " or ".join(f"{w}:{a.contract.rpartition(':')[2]}" for w, _ in found))
    where, built = found[0]
    built["names"] = names_of(project, built)
    newer = [p for p in project.sources(project.src) if os.path.getmtime(p if os.path.isabs(p) else os.path.join(project.root, p)) > os.path.getmtime(built["file"])]
    if newer:
        print(f"NOTE: {newer[0]} is newer than the build. Build again from a clean tree before you trust the answer")
    try:
        chain_id = int(ask(a.rpc, "eth_chainId"), 16)
        code = ask(a.rpc, "eth_getCode", a.address, "latest")[2:].lower()
        slot = ask(a.rpc, "eth_getStorageAt", a.address, IMPLEMENTATION, "latest") if code else "0x"
    except NoAnswer as e:
        stop(str(e))
    print(f"chain {chain_id}, {a.address}, against {where}:{a.contract.rpartition(':')[2]}")
    if not code:
        print("DIFFERENT   there is no code at this address on this chain")
        sys.exit(1)
    if a.sourcify:
        sourcify(chain_id, a.address)
    clone = CLONE.match(code)
    if clone or code.startswith("ef0100"):
        print(f"DIFFERENT   the address holds {'a minimal proxy' if clone else 'an account that lends its code'} and runs the code of 0x{clone.group(1) if clone else code[6:46]}: compare that address")
        sys.exit(1)
    res = compare(built, bytes.fromhex(code), a.address)
    for line in res["lines"]:
        print("  " + line)
    if int(slot[2:] or "0", 16):
        print(f"NOTE: this address is a proxy (ERC-1967): it runs the code of 0x{slot[-40:]}. Compare that one too, and say who may change it")
    if res["same"]:
        print(f"SAME        {len(code) // 2:,} bytes, the immutables and the libraries above excepted: read each of them")
        sys.exit(0)
    if res["metadata"]:
        print("ONLY THE METADATA DIFFERS   the instructions are the same; a comment, a file's path or a setting was not. Build the exact commit you deployed"
              + (", with the same `--libraries` as the deployment: their addresses are among the settings" if built["links"] else ""))
        sys.exit(0 if a.ignore_metadata else 1)
    print("DIFFERENT   the code on the chain is not the code of this build: check the commit, the compiler's version and its settings")
    sys.exit(1)


if __name__ == "__main__":
    main()
