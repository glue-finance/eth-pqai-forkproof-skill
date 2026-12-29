"""The index of a project's contracts, built from the compiler's program tree.

For every contract: its functions with their exact source lines, NatSpec, every call they make (resolved by the
compiler, not by a text search), the events they emit, the errors they revert with, the storage they read and write,
and a list of FACTS: the things a function's code does that a review cares about (reads gas, calls out, catches a
failed call, compares the caller with something, divides after multiplying, loops over storage, ...). The checks, the
on-chain / off-chain map and the fork exposure are all computed from these facts, in their own modules.
"""
import bisect
import gc
import hashlib
import os
import re
import time

import compiler
import depend
import effects
import flow
import follow
import keccak
import kept
import progress
import purse
import samekey
import scripted
import seen
import settled
import sides
import whole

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
# the functions of the token standards (ERC-20, 721, 1155, 4626, 6909, 2612, 165, wrapped coin): an interface made of
# these alone can be answered by any token
STANDARD_FNS = {"totalSupply", "balanceOf", "transfer", "allowance", "approve", "transferFrom", "name", "symbol", "decimals",
                "permit", "nonces", "DOMAIN_SEPARATOR", "ownerOf", "safeTransferFrom", "getApproved", "setApprovalForAll",
                "isApprovedForAll", "tokenURI", "supportsInterface", "balanceOfBatch", "safeBatchTransferFrom", "uri",
                "asset", "totalAssets", "convertToShares", "convertToAssets", "maxDeposit", "previewDeposit", "deposit",
                "maxMint", "previewMint", "mint", "maxWithdraw", "previewWithdraw", "withdraw", "maxRedeem",
                "previewRedeem", "redeem", "isOperator", "setOperator", "burn"}
STANDARD_CORE = {"totalSupply", "balanceOf", "transfer", "transferFrom", "approve", "allowance", "ownerOf", "safeTransferFrom",
                 "setApprovalForAll", "balanceOfBatch", "safeBatchTransferFrom", "asset", "totalAssets"}
# a call to another protocol that pays the address it is given, by its name; and one that does not, whatever it is given
PAYS = re.compile(r"^(take|withdraw|redeem|send|pay|claim|release|refund|unwrap|exit|collect|swap|flash|sweep|rescue|distribut|disburs|"
                  r"safeMint|mintTo|transferTo|push)", re.I)
QUIET = re.compile(r"^(approve|permit|delegate|deposit|supply|stake|lock|settle|sync|pull|increase|decrease|set|register|notify|update|"
                   r"record|check|validate|verify|is[A-Z]|has[A-Z]|get[A-Z]|on[A-Z]|before[A-Z]|after[A-Z]|initiali[sz]e|unlock|"
                   r"donate|add|create|open|revoke|grant|renounce|accept)", re.I)
# an address parameter that names a thing, by the declaration of the function that is called
# in a test: a call that prepares an expectation (`vm.expectRevert`, `vm.expectEmit`, a helper named like one), and a call
# that checks what happened (`assertEq`, `require`, `fail`)
EXPECTS = re.compile(r"expect", re.I)
CHECKS = re.compile(r"^_*(assert|require|fail|check|verify)", re.I)
REFUSED = {"expectRevert", "expectPartialRevert"}           # the cheatcodes that say: the next call is refused
THING_ARG = re.compile(r"^_?(token|currency|asset|collateral|underlying|coin|pool|pair|market|vault|hook|strategy|oracle|feed|router|"
                       r"reserve|collection|nft|implementation|target|spender|operator)", re.I)
USER = ("caller", "named", "owner")
RANK_OUT = ("caller", "named", "owner", "unknown", "stored", "fixed", "contract", "self")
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


def _zero(e):
    """Is this expression the literal zero of its type: `0`, `false`, `""`, `address(0)`, `bytes32(0)`?"""
    e = flow.bare(e) if isinstance(e, dict) else {}
    if e.get("nodeType") != "Literal":
        return False
    v = str(e.get("value") or "").replace("_", "")
    if e.get("kind") == "bool":
        return v == "false"
    if e.get("kind") == "number":
        try:
            return int(v, 0) == 0
        except ValueError:
            try:
                return float(v) == 0
            except ValueError:
                return False
    return v == "" and not e.get("hexValue")


def _bits(t):
    m = re.match(r"^(u?int)(\d*)$", t)
    if not m:
        return None, None
    return m.group(1), int(m.group(2) or 256)


def _git(project):
    """What git says about the code now: asked at every reading, also when the index itself is the one kept from before."""
    return {"commit": project.git("rev-parse", "--short", "HEAD"), "subject": project.git("log", "-1", "--format=%s")[:120],
            "dirty": [l[3:] for l in project.git("status", "--porcelain", "--", *project.src_folders).split("\n") if l.strip()]}


TURNS = 3           # so often a project is read again because its files changed meanwhile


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
        seen.join(project, index)
        return scripted.join(project, index) if with_tests else index
    known = ()
    for turn in range(TURNS):
        was = kept.before(project, with_tests, known)
        # Python looks for loops of objects each time some hundreds of new ones stand. The compiler's tree is tens of millions of
        # small objects that stay until the end, so those looks were a quarter of the time of a large reading. They are made
        # rarely instead, not never: without any, the memory of a large reading grows by two thirds
        looks = gc.get_threshold()
        gc.set_threshold(5_000_000, 1000, 1000)
        try:
            index, read = _build(project, with_tests, say)
        finally:
            gc.set_threshold(*looks)
        moved = kept.changed(project, with_tests, was, read)
        if not moved:
            break
        # a tree of one text beside the lines of another: such an index is of no state the project ever had
        known, more = read, f" and {len(moved) - 1} more" if len(moved) > 1 else ""
        say.say(f"{moved[0]}{more} changed while it was read, so it is read again")
        project.__init__(project.root)
    else:
        return {"ok": False, "builtAt": time.time(), "how": index.get("how", ""), "errors": [
            f"The files changed while they were read, {TURNS} times in a row ({moved[0]}{more} the last time), so nothing is said about them. "
            "Read the project again when nothing writes to it."]}
    if index.get("ok"):
        kept.index_put(project, with_tests, index, read, was)
        seen.join(project, index)                               # after it is kept: a run of the tests changes no source file
        if with_tests:
            say.say("the tests in other languages than Solidity")
            scripted.join(project, index)                       # read again each time: no compiler reads those files
    return index


def _build(project, with_tests, say):
    """(the index, every file the compiler read)."""
    t0 = time.time()
    listed = len(project.sources(project.src)) + (len(project.sources(project.test)) if with_tests else 0)
    say.step("compile", f"{listed:,} files of the project, and what they import")
    out, errors, how = project.compile_ast(with_tests=with_tests)
    tests_ok = True
    if with_tests and errors and _in_the_contracts(errors, project):
        test_errors = []                                        # reading the contracts alone would end in the same error
    elif with_tests and not out.get("sources") or (with_tests and errors and _only_test_errors(errors, project)):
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
    from_caller = {}        # a stored address -> the functions that set it to the caller ("decl" for its declaration)
    casts = {}              # a stored address -> the contract types the code uses it as (`IHost(host)`)
    things = set()          # address variables the code treats as a contract: it calls them, or hands them on as a token
    map_keys = {}           # a state mapping keyed by an address -> what each key the code uses stands for
    list_writes = {}        # a stored list (its variable, the members on the way) -> every place the project's code writes one row of it
    idle = set()            # the functions `test()` that test nothing
    mods_of = {}            # a function -> the declarations of its modifiers, in the order of their names
    by_hash = {}            # the hash of an event's or an error's signature -> its declarations
    hash_of = {}            # a declaration of an event or an error -> the hash of its signature
    const_sig = {}          # a constant whose value is the hash of a signature written as text -> that hash
    getters = {}            # a contract -> the selectors its public state variables answer
    fn_nodes, never_memo = {}, {}   # every function's declaration by its id; which of them is proved never to return
    mod_nodes = {}                  # and every modifier's
    never = lambda did: flow.never_returns(fn_nodes, did, never_memo)

    def stands_in(path):
        return "src" if project.in_src(path) else ("test" if project.in_test(path) else "lib")

    # The base contracts a contract of the project inherits from a folder of libraries. Their code runs as the contract's own: a
    # person calls `withdraw` of a vault built on a standard vault as they call any other function of it. While the index is made
    # these files are read as the project's; at the end they go back to the libraries, and `whole` gives them back to whoever asks
    # what the deployed contracts do
    based = whole.based(sources_ast, stands_in)

    def where(path):
        return "src" if path in based else stands_in(path)

    # ───────────────────────────────────────────────────────────── pass 1: declarations ──
    def declare_members(f, owner, nodes, crec):
        for n in nodes:
            k = n.get("nodeType")
            nl = f.line_of(n["src"]) if "src" in n else 0
            base = {"contract": owner, "file": f.path, "line": nl}
            if k in ("FunctionDefinition", "ModifierDefinition"):
                decls[n["id"]] = dict(base, kind="function" if k == "FunctionDefinition" else "modifier",
                                      name=n.get("name") or n.get("kind"))
                (fn_nodes if k == "FunctionDefinition" else mod_nodes)[n["id"]] = n
            elif k == "VariableDeclaration":
                kind = "constant" if n.get("constant") else ("immutable" if n.get("mutability") == "immutable" else "state")
                decls[n["id"]] = dict(base, kind=kind, name=n["name"], type=_clean_type(_type(n)),
                                      visibility=n.get("visibility", ""), transient=n.get("storageLocation") == "transient")
                if n.get("functionSelector"):
                    getters.setdefault(owner, set()).add(n["functionSelector"])
                v_ = n.get("value") if n.get("constant") else None     # `bytes32 constant PAID = keccak256("Paid(address,uint256)")`
                while isinstance(v_, dict) and v_.get("nodeType") == "FunctionCall" and v_.get("kind") == "typeConversion" and v_.get("arguments"):
                    v_ = v_["arguments"][0]
                if isinstance(v_, dict) and v_.get("nodeType") == "FunctionCall" and (v_.get("expression") or {}).get("name") == "keccak256":
                    a0_ = (v_.get("arguments") or [{}])[0]
                    if a0_.get("nodeType") == "Literal" and "(" in str(a0_.get("value") or ""):
                        const_sig[n["id"]] = keccak.keccak256(keccak.re_space(a0_["value"])).hex()
                if crec is not None:
                    crec["stateVars"].append(n["id"])
            elif k == "EventDefinition":
                decls[n["id"]] = dict(base, kind="event", name=n["name"],
                                      params=[[_clean_type(_type(x)), x.get("name", "")] for x in (n.get("parameters") or {}).get("parameters", [])])
                if n.get("eventSelector"):
                    decls[n["id"]]["sel"] = n["eventSelector"]
                    by_hash.setdefault(n["eventSelector"], set()).add(n["id"])
                    hash_of[n["id"]] = n["eventSelector"]
                if crec is not None:
                    crec["events"].append(n["id"])
            elif k == "ErrorDefinition":
                decls[n["id"]] = dict(base, kind="error", name=n["name"])
                if n.get("errorSelector"):
                    decls[n["id"]]["sel"] = n["errorSelector"]
                    by_hash.setdefault(n["errorSelector"], set()).add(n["id"])
                    hash_of[n["id"]] = n["errorSelector"]
                if crec is not None:
                    crec["errors"].append(n["id"])
            elif k in ("StructDefinition", "EnumDefinition", "UserDefinedValueTypeDefinition"):
                decls[n["id"]] = dict(base, kind={"StructDefinition": "struct", "EnumDefinition": "enum"}.get(k, "type"), name=n["name"])
                if crec is not None:
                    crec["structs"].append(n["id"])
                for m in n.get("members", []):
                    if "id" in m:
                        # `of`: the struct as every type names it. Two contracts can each have a `Pool`, and they are two
                        decls[m["id"]] = dict(base, kind="field", name=m.get("name", ""), struct=n["name"],
                                              of=n["name"] if not crec or crec["kind"] == "file" else f"{crec['short']}.{n['name']}",
                                              line=f.line_of(m["src"]), type=_clean_type(_type(m)))

    def pow10(node):
        """The exponent n when the expression is the compile-time constant 10**n with n of 6 or more, else None."""
        m_ = re.match(r"^int_const (\d+)$", _type(node)) if isinstance(node, dict) else None
        if not m_:
            return None
        digits = m_.group(1)
        return len(digits) - 1 if digits[0] == "1" and set(digits[1:]) <= {"0"} and len(digits) > 6 else None

    noted = []                      # every fact of the project's own code with the node it was read from (settled.py)
    points, hands_back = {}, {}         # storage pointer -> what it was set to; function -> what it can return
    first_value = {}                 # local variable -> the expression it was declared with
    born = set()                     # the contracts the project's own code creates with `new`
    who = flow.Flow(variables)       # who the caller is, as a value (flow.py)

    def collect_vars(node, own=True):
        """Every variable declaration of the tree: is it storage, a storage pointer, a constant. And what each pointer
        was set to, so that a write through it is a write of the state variable behind it."""
        stack = [node]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                nt = x.get("nodeType")
                if nt == "NewExpression" and own and (x.get("typeName") or {}).get("nodeType") == "UserDefinedTypeName":
                    born.add(_clean_type(_type(x["typeName"])).split(".")[-1])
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
                if x.get("nodeType") == "VariableDeclaration" and x.get("stateVariable") and isinstance(x.get("value"), dict) \
                        and flow.is_msg_sender(flow.bare(x["value"])):
                    from_caller.setdefault(x["id"], set()).add("decl")
                if x.get("nodeType") == "VariableDeclaration" and "id" in x:
                    variables[x["id"]] = {"state": bool(x.get("stateVariable")), "loc": x.get("storageLocation", ""),
                                          "const": bool(x.get("constant")) or x.get("mutability") in ("immutable", "constant"),
                                          "name": x.get("name", ""), "type": _type(x), "own": own,
                                          "scale": pow10(x.get("value")) if x.get("constant") else None}
                stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
            elif isinstance(x, list):
                stack.extend(x)

    # the project's own contracts are named first, so that a name two files share belongs to the file of `src`
    rank = {"src": 0, "test": 1, "lib": 2}
    for fid, f in sorted(files.items(), key=lambda kv: (rank[where(kv[1].path)], kv[1].path)):
        ast = sources_ast[f.path]["ast"]
        collect_vars(ast, where(f.path) == "src")
        for top in ast.get("nodes", []):
            for n in (top.get("nodes", []) if top.get("nodeType") == "ContractDefinition" else [top]):
                if n.get("nodeType") in ("FunctionDefinition", "ModifierDefinition") and "id" in n:
                    # a contract of the tests that overrides a function takes its place in no contract of the project
                    who.declare(n, where(f.path) == "src")
                    if where(f.path) == "src":
                        who.read(n)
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

    who.solve()
    contract_by_id = {c["id"]: c["name"] for c in contracts.values() if c["id"] is not None}
    for c in contracts.values():
        c["linearNames"] = [contract_by_id.get(i, "") for i in c.get("linear", [])][1:]

    # the structs that are entries of a mapping or a list, and never one variable of their own: `positions[id]`, `locks[i]`
    # (read from the project's own declarations: a test that keeps one such struct in a variable changes nothing)
    entry_structs = {m_ for v in variables.values() if v["own"] for m_ in re.findall(r"struct ([\w.]+)(?=\)|\[)", v["type"]) if v["type"].startswith("mapping") or "[" in v["type"]}
    entry_structs -= {re.match(r"struct ([\w.]+)", v["type"]).group(1) for v in variables.values() if v["own"] and v["state"] and v["type"].startswith("struct ") and "[" not in v["type"]}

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

    def pick(e, depth=0):
        """Who chooses this index, or this argument? "same": it is one value for whoever calls (a literal, a constant, a member of
        an enum, a stored number such as the term that runs now, the time, the hash of those); "each": it changes with the call
        (an argument, the caller, a value read from one row); "both": a parameter some calls hand the one and some the other."""
        e = flow.bare(e or {})
        nt = e.get("nodeType")
        if nt == "Literal":
            return "same"
        if depth > 6:
            return "each"
        if nt in ("Identifier", "MemberAccess"):
            ref = e.get("referencedDeclaration")
            v = variables.get(ref)
            if nt == "MemberAccess" and not (v and (v.get("const") or v.get("state"))):
                x = flow.bare(e.get("expression") or {})
                if x.get("nodeType") == "Identifier" and x.get("name") == "block" and x.get("referencedDeclaration", 0) < 0 or _type(e).startswith("enum ") and _type(x).startswith("type("):
                    return "same"
                m_ = re.match(r"struct ([\w.]+)", _type(x))
                kept = variables.get(x.get("referencedDeclaration")) if x.get("nodeType") == "Identifier" else None
                if m_ and kept and (kept["state"] or kept["loc"] == "storage"):
                    return "each" if m_.group(1) in entry_structs else "same"
                return pick(x, depth + 1) if m_ and x.get("nodeType") in ("Identifier", "MemberAccess") else "each"
            if not v:
                return "each"
            if v.get("const") or v.get("state"):
                return "same"
            sites = who.args.get(ref) if ref in who._is_param and ref not in who.door_params else None if ref in who._is_param else who.given.get(ref)
            got = {pick(a, depth + 1) for a in sites or []}
            return next(iter(got)) if len(got) == 1 else "both" if got else "each"
        parts = None
        if nt == "FunctionCall" and e.get("kind") == "functionCall":
            parts = list(e.get("arguments") or [])
            if (e.get("expression") or {}).get("name") not in ("keccak256", "sha256") and _type(e.get("expression")).find("pure") < 0:
                # `currentTerm()` answers everybody the same; an answer for an argument is an answer about that argument
                return "same" if not parts and not who.is_caller(e) else "each"
        elif nt == "BinaryOperation":
            parts = [e.get("leftExpression"), e.get("rightExpression")]
        elif nt == "UnaryOperation":
            parts = [e.get("subExpression")]
        elif nt == "TupleExpression":
            parts = e.get("components") or []
        if parts is None:
            return "each"
        got = {pick(a, depth + 1) for a in parts if a}
        return "each" if "each" in got else "both" if "both" in got else "same"

    def fixed_pick(e):
        """Is this index, or this argument, the same at every call?"""
        return pick(e) == "same"

    def own_entry(b):
        """Is this the person ONE ENTRY AMONG MANY belongs to: an address kept for each id (`holder[id]`), an address in a row
        (`positions[id].owner`), or what a standard call answers for an id (`ownerOf(id)`)? Whoever made the entry can be
        that person, so a comparison with them is no key: everybody may call, for what is theirs. It is read from the
        shape of the code, never from the name of the variable. An entry picked by a value that is the same at every call
        (`roles[ADMIN]`, `signers[0]`, `chair[term]`) is one address, and that is a key."""
        nt = b.get("nodeType")
        if nt == "MemberAccess":
            m_ = re.match(r"struct ([\w.]+)", _type(b.get("expression")))
            return bool(m_ and m_.group(1) in entry_structs) and _type(b) in flow.ADDRESS
        if nt == "IndexAccess":
            return _type(b) in flow.ADDRESS and pick(b.get("indexExpression")) == "each"
        if nt == "FunctionCall" and b.get("kind") == "functionCall" and b.get("arguments"):
            x = b.get("expression") or {}
            return bool(PERSON.search(x.get("memberName") or x.get("name") or "")) and "each" in {pick(a) for a in b["arguments"]}
        return False

    in_place = {}           # a function that can be overridden -> everything of the project that overrides it
    for i_, n_ in fn_nodes.items():
        if where(decls[i_]["file"]) != "src":
            continue
        for b_ in n_.get("baseFunctions") or []:
            in_place.setdefault(b_, []).append(i_)

    def kept_for(e, given=None, depth=0):
        """Is this the address kept for the ENTRY the call names, handed back by a function of the code (`_ownerOf(id)`, which
        returns `_owners[id]`; `_getApproved(id)`)? Every answer the function can give must be such an address, picked by an
        argument that changes with the call, and so must every answer of a function that overrides it: `keeperOf(ADMIN)` is one
        address, and a function that hands back `chair` for any id is one too. `given`: how each parameter was picked."""
        e = flow.bare(e) if isinstance(e, dict) else {}
        nt, given = e.get("nodeType"), given or {}

        def chosen_by(i):
            i = flow.bare(i or {})
            return given.get(i.get("referencedDeclaration")) if i.get("nodeType") == "Identifier" and i.get("referencedDeclaration") in given else pick(i)

        if depth > 6 or not nt:
            return False
        if nt == "IndexAccess":
            return _type(e) in flow.ADDRESS and chosen_by(e.get("indexExpression")) == "each"
        if nt == "Conditional":
            return all(kept_for(e.get(k) or {}, given, depth + 1) for k in ("trueExpression", "falseExpression"))
        if nt == "Identifier":
            v, had = variables.get(e.get("referencedDeclaration")), who.given.get(e.get("referencedDeclaration")) or []
            return bool(v and not v["state"] and had and e["referencedDeclaration"] not in who._is_param) and all(kept_for(x, given, depth + 1) for x in had)
        if nt != "FunctionCall" or e.get("kind") != "functionCall" or "external" in _type(e.get("expression")) or _type(e) not in flow.ADDRESS:
            return False
        did, todo, bodies_ = (e.get("expression") or {}).get("referencedDeclaration"), [], []
        todo.append(did)
        while todo:
            i = todo.pop()
            if i in fn_nodes and i not in bodies_:
                bodies_.append(i)
                todo += in_place.get(i, [])
        how = [chosen_by(a) for a in e.get("arguments") or []]
        for i in bodies_:
            n_ = fn_nodes[i]
            ps = (n_.get("parameters") or {}).get("parameters") or []
            outs = (n_.get("returnParameters") or {}).get("parameters") or []
            if not n_.get("body"):
                continue                            # declared only: what takes its place is read beside it
            answers = _returned(n_["body"]) + (who.given.get(outs[0].get("id")) or [] if outs else [])
            if len(ps) != len(how) or len(outs) != 1 or not answers \
                    or not all(kept_for(x, {q["id"]: h for q, h in zip(ps, how)}, depth + 1) for x in answers):
                return False
        return any(fn_nodes[i].get("body") for i in bodies_)

    # ───────────────────────────────────────────────────────────── pass 2: functions ──
    refs_by_file = {}
    bodies = {}             # a function of the project's own code that has a body -> (its tree, its file)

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
        for e in points.get(vid, []) + who.args.get(vid, []):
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

    def place(e):
        """What an expression that names storage stands for: {"decl", "name", "transient", "part"}, or None when it names
        no storage (a memory struct, a local number).

        The name is the state variable behind the expression (`slips.amount`), followed through local pointers, pointer
        parameters and functions that hand a pointer back. Where no single state variable can be told (a pointer whose slot
        is set in assembly, a pointer different callers fill differently) the name is the struct and its member
        (`Slip.amount`), or the type of what is pointed at. It is never the name of a local variable: one letter stands
        for different things in different functions."""
        top = _unwrap(e) if isinstance(e, dict) else {}
        path, x = [], top
        while isinstance(x, dict) and len(path) < 16:
            nt = x.get("nodeType")
            if nt in ("IndexAccess", "IndexRangeAccess"):
                path.append(x)
                x = _unwrap(x.get("baseExpression") or {})
            elif nt == "MemberAccess":
                path.append(x)
                x = _unwrap(x.get("expression") or {})
            else:
                break
        root, transient = None, False
        if x.get("nodeType") == "Identifier":
            v = variables.get(x.get("referencedDeclaration"))
            if not v or v["const"] or not (v["state"] or v["loc"] == "storage"):
                return None
            real = {x["referencedDeclaration"]} if v["state"] else behind(x["referencedDeclaration"])
        elif x.get("nodeType") == "FunctionCall" and x.get("kind") == "functionCall" and " storage " in _type(x) + " ":
            real = behind_of(x, ())
        else:
            return None
        if len(real) == 1 and None not in real:
            root = next(iter(real))
            transient = variables[root]["loc"] == "transient"
        member = top if top.get("nodeType") == "MemberAccess" else None
        part = member.get("referencedDeclaration") if member else None
        if root is not None:
            return {"decl": root, "name": variables[root]["name"] + ("." + member.get("memberName", "") if member else ""),
                    "transient": transient, "part": part}
        for m in path:
            d = decls.get(m.get("referencedDeclaration")) if m.get("nodeType") == "MemberAccess" else None
            if d and d.get("kind") == "field":
                return {"decl": m["referencedDeclaration"], "name": f"{d['struct']}.{d['name']}", "transient": False, "part": part}
        kind = re.match(r"struct ([\w.]+)", _type(x))
        name = kind.group(1).split(".")[-1] if kind else re.sub(r" (storage|transient) (pointer|ref)$", "", _clean_type(_type(x))) or "storage"
        return {"decl": None, "name": name + ("." + member.get("memberName", "") if member and kind else ""), "transient": False, "part": part}

    def storage_base(e):
        """(declaration, name, is it transient) of the storage an expression names, or (None, None, False)."""
        at = place(e)
        return (at["decl"], at["name"], at["transient"]) if at else (None, None, False)

    def analyse(n, f, r):
        """Walk one function body and fill its record with calls and facts."""
        facts = r["facts"]
        seen_calls, by_line = set(), {}
        order = {"call": None}

        def fact(kind, node, **extra):
            ln = f.line_of(node["src"]) if isinstance(node, dict) and "src" in node else r["line"]
            d = {"k": kind, "line": ln}
            d.update(extra)
            facts.append(d)
            if where(f.path) == "src":
                noted.append((d, node, n, f, r))
            return d

        def note_call(node):
            off = f.span(node["src"])[0]
            if order["call"] is None or off < order["call"]:
                order["call"] = off

        def is_sender(e):
            """Is this the caller: `msg.sender`, or a value that carries it (flow.py)?"""
            return who.is_caller(e)

        def mixed(seen):
            """Several values one name may hold: fixed when every one is, changeable when one is, unknown otherwise."""
            if seen and all(q[0] == "fixed" for q in seen):
                return seen[0]
            return next((q for q in seen if q[0] == "changeable"), ("unknown", "", ""))

        def sol_target(e, depth=0):
            """Where the address a call goes to comes from: ("fixed" | "changeable" | "unknown", in words, the library's name
            when it is a linked library, or the name of the stored place when it is read from storage).
            Fixed: the contract itself, a linked library, a constant, an immutable, an address written in the code.
            Changeable: a stored value, an argument of the call. Anything the walk cannot place is unknown."""
            b = flow.bare(e) if isinstance(e, dict) else {}
            nt_b, t_b = b.get("nodeType"), _type(b)
            if nt_b == "Identifier" and b.get("name") == "this":
                return ("fixed", "the contract itself", "")
            if t_b.startswith("type(library "):
                return ("fixed", "a linked library", t_b[len("type(library "):].rstrip(")"))
            if nt_b == "Literal":
                return ("fixed", "an address written in the code", "")
            if nt_b == "Identifier":
                ref = b.get("referencedDeclaration")
                v = variables.get(ref)
                if not v:
                    return ("unknown", "", "")
                if v["state"]:
                    if v["const"]:
                        return ("fixed", "an immutable" if decls.get(ref, {}).get("kind") == "immutable" else "a constant", "")
                    return ("changeable", "read from storage", v["name"])
                if ref in param_at:
                    if n.get("visibility") in ("external", "public") or depth > 3:
                        return ("changeable", "an argument of the call", "")
                    return mixed([sol_target(g, depth + 1) for g in who.args.get(ref, [])[:8]])
                given = who.given.get(ref) or ([first_value[ref]] if ref in first_value else [])
                return mixed([sol_target(g, depth + 1) for g in given[:8]]) if depth < 4 else ("unknown", "", "")
            if nt_b in ("MemberAccess", "IndexAccess"):
                if (variables.get(b.get("referencedDeclaration")) or {}).get("const"):
                    return ("fixed", "a constant", "")
                if place(b):
                    return ("changeable", "read from storage", place(b)["name"])
            return ("unknown", "", "")

        def yul_targets(node):
            """The calls an assembly block makes, each with where its target comes from. The syntax tree ties a name used in
            assembly to its Solidity declaration (`externalReferences`); a name declared in the block is followed through
            what it is given."""
            ext = {q.get("src"): q.get("declaration") for q in node.get("externalReferences") or []}
            lets, found, stack = {}, [], [node.get("AST") or {}]
            while stack:
                y = stack.pop()
                if isinstance(y, list):
                    stack.extend(y)
                    continue
                if not isinstance(y, dict):
                    continue
                nt_y = y.get("nodeType")
                if nt_y == "YulVariableDeclaration" and len(y.get("variables") or []) == 1 and y.get("value"):
                    lets.setdefault(y["variables"][0].get("name"), []).append(y["value"])
                elif nt_y == "YulAssignment" and len(y.get("variableNames") or []) == 1 and ext.get(y["variableNames"][0].get("src")) is None:
                    lets.setdefault(y["variableNames"][0].get("name"), []).append(y.get("value"))
                elif nt_y == "YulFunctionCall" and (y.get("functionName") or {}).get("name") in YUL_CALLS:
                    found.append(((y.get("functionName") or {}).get("name"), (y.get("arguments") or [None, None])[1], y))
                stack.extend(v for v in y.values() if isinstance(v, (dict, list)))

            def res(y, depth=0):
                if not isinstance(y, dict) or depth > 5:
                    return ("unknown", "", "")
                nt_y = y.get("nodeType")
                if nt_y == "YulLiteral":
                    return ("fixed", "an address written in the code", "")
                if nt_y == "YulIdentifier":
                    d_ = ext.get(y.get("src"))
                    if d_ is not None:
                        return sol_target({"nodeType": "Identifier", "referencedDeclaration": d_, "name": (variables.get(d_) or {}).get("name", "")})
                    return mixed([res(v, depth + 1) for v in lets.get(y.get("name"), [])[:6]])
                if nt_y == "YulFunctionCall":
                    fn_ = (y.get("functionName") or {}).get("name")
                    if fn_ == "address":
                        return ("fixed", "the contract itself", "")
                    if fn_ == "sload":
                        return ("changeable", "read from storage", "")
                    if fn_ in ("calldataload", "calldatacopy"):
                        return ("changeable", "read from the call's own data", "")
                    if fn_ in ("and", "or", "shr", "shl", "div", "sub", "add"):
                        return mixed([res(a, depth + 1) for a in y.get("arguments") or [] if a.get("nodeType") != "YulLiteral"])
                return ("unknown", "", "")

            return [(op, res(target), f.slice(target["src"])[:60] if isinstance(target, dict) and target.get("src") else "", f.line_of(y["src"]) if y.get("src") else None)
                    for op, target, y in found]

        RANK = ("caller", "named", "owner", "unknown", "stored", "fixed", "contract", "self")

        def dest(e, depth=0):
            """Whom an address stands for, where value is sent to it: the `caller`; `named`, an address the caller of an entry
            point passed; the `owner` an entry belongs to; `self`, the contract; a `contract` (a value of a contract's
            type); `fixed` in the code; `stored`; `unknown`; `p2`, the third parameter of this function, which the walk of
            an entry point replaces by what that path passed. A local variable and a function's answer are followed; of
            several possible values the one nearest to a user is kept."""
            b = flow.bare(e) if isinstance(e, dict) else {}
            nt_b = b.get("nodeType")
            if depth > 5 or not nt_b:
                return "unknown"
            if is_sender(b):
                return "caller"
            if nt_b == "Identifier" and b.get("name") == "this":
                return "self"
            if own_entry(b):
                return "owner"
            if flow.contract_type(e):
                return "contract"
            if nt_b == "Literal":
                return "fixed"

            def nearest(values):
                got = {dest(v, depth + 1) for v in values[:8]}
                near = next((k for k in RANK[:3] if k in got), None)
                return near or next((k for k in sorted(got) if k[:1] == "p" and k[1:].isdigit()), None) \
                    or next((k for k in RANK if k in got), "unknown")

            if nt_b == "Conditional":
                return nearest([b.get("trueExpression"), b.get("falseExpression")])
            if nt_b == "Identifier":
                ref = b.get("referencedDeclaration")
                v = variables.get(ref)
                if not v:
                    return "unknown"
                if v["state"]:
                    return "fixed" if v["const"] else "stored"
                if ref in param_at:
                    return "p%d" % param_at[ref]            # a parameter of this function: what was passed is read per path
                if ref in who.door_params:
                    return "named"
                if ref in who._is_param:
                    return nearest(who.args[ref]) if who.args.get(ref) else "named"
                given = who.given.get(ref) or ([first_value[ref]] if ref in first_value else [])
                return nearest(given) if given else "unknown"
            if nt_b in ("MemberAccess", "IndexAccess"):
                if place(b):
                    return "stored"
                base_ = flow.bare(b.get("expression") or b.get("baseExpression") or {})
                return dest(base_, depth + 1) if base_.get("nodeType") in ("Identifier", "MemberAccess", "IndexAccess") else "unknown"
            if nt_b == "FunctionCall" and b.get("kind") == "functionCall":
                back = who.returned((b.get("expression") or {}).get("referencedDeclaration"))
                return nearest(back) if back else "unknown"
            return "unknown"

        def dests(args, callee=None):
            """`dest` of every argument that is an address, "" for the others. With the function that is called: "" also for
            an address its own declaration names as a thing and not as a person (`take(currency, to, amount)`)."""
            out = [dest(a) if _type(a) in flow.ADDRESS or _type(a).startswith("contract ") else "" for a in args]
            params = who._params.get(callee) or []
            if len(params) == len(out):
                for i, p_ in enumerate(params):
                    if out[i] and THING_ARG.match((variables.get(p_) or {}).get("name") or ""):
                        out[i] = ""
            return out

        def stands_for(a):
            """An address that is written into an event or used as a key: ("ref", its variable) when only the whole
            project can say whether the code treats that variable as a contract, "thing" for a contract, the contract
            itself and a fixed address, "account" for everything else (the caller, a stored address)."""
            b = flow.bare(a) if isinstance(a, dict) else {}
            if is_sender(b):
                return "account"
            if flow.contract_type(a) or b.get("nodeType") == "Literal" or (b.get("nodeType") == "Identifier" and b.get("name") == "this"):
                return "thing"
            if b.get("nodeType") == "Identifier" and b.get("referencedDeclaration") in variables:
                v = variables[b["referencedDeclaration"]]
                return "thing" if v["const"] else ("ref", b["referencedDeclaration"])
            return "account"

        def passes(callee, args, names, bound):
            """What a call hands on, argument by argument: [the callee's parameter, "c" for the caller or the number of the
            parameter of this function that is passed]. A value that is neither is left out."""
            params = who._params.get(callee) or []
            if names:
                at = {(variables.get(p_) or {}).get("name"): i for i, p_ in enumerate(params)}
                pairs = [(at[nm], a) for nm, a in zip(names, args) if nm in at]
            else:
                given = ([bound] if bound is not None and len(params) == len(args) + 1 else []) + list(args)
                pairs = list(enumerate(given)) if len(given) == len(params) else []
            out = []
            for i, a in pairs:
                ab = flow.bare(a)
                if is_sender(a):
                    out.append([i, "c"])
                elif ab.get("nodeType") == "Identifier" and ab.get("referencedDeclaration") in param_at:
                    out.append([i, param_at[ab["referencedDeclaration"]]])
            return out

        def needs(b):
            """Which parameters of this function pick the entry whose holder this is (`_ownerOf(id)` -> [the number of `id`]): it is
            the holder of one entry among many on the paths that hand in an `id` that changes with the call. None: no such holder."""
            if not param_at or not kept_for(b, dict.fromkeys(param_at, "each")):
                return None
            return [i for q_, i in param_at.items() if not kept_for(b, {**dict.fromkeys(param_at, "each"), q_: "same"})]

        def entries_of(callee, args, names, bound):
            """What a call hands on about entries: `one`: the callee's parameters that are given a value which is the same at every
            call; `mine`: those given the holder of an entry, each with the parameters of this function that must pick it."""
            params = who._params.get(callee) or []
            if names:
                at = {(variables.get(p_) or {}).get("name"): i for i, p_ in enumerate(params)}
                pairs = [(at[nm], a) for nm, a in zip(names, args) if nm in at]
            else:
                given = ([bound] if bound is not None and len(params) == len(args) + 1 else []) + list(args)
                pairs = list(enumerate(given)) if len(given) == len(params) else []
            one, mine = [], []
            for i, a in pairs:
                if as_param(a) is None and pick(a) != "each":
                    one.append(i)
                elif as_param(a) is None and _type(a) in flow.ADDRESS and needs(a) is not None:
                    mine.append([i, needs(a)])
            return {**({"one": one} if one else {}), **({"mine": mine} if mine else {})}

        def gives_to(callee, args, names, bound):
            """Whom each address a call passes stands for: [the callee's parameter, `dest` of the argument]."""
            params = who._params.get(callee) or []
            if names:
                at = {(variables.get(p_) or {}).get("name"): i for i, p_ in enumerate(params)}
                pairs = [(at[nm], a) for nm, a in zip(names, args) if nm in at]
            else:
                given = ([bound] if bound is not None and len(params) == len(args) + 1 else []) + list(args)
                pairs = list(enumerate(given)) if len(given) == len(params) else []
            for i, a in pairs:
                ab = flow.bare(a)
                if ab.get("nodeType") == "Identifier" and i < len(params) and THING_ARG.match((variables.get(params[i]) or {}).get("name") or ""):
                    things.add(ab.get("referencedDeclaration"))
            out = [[i, dest(a)] for i, a in pairs if _type(a) in flow.ADDRESS or _type(a).startswith("contract ")]
            return [g for g in out if g[1] != "unknown"]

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
                at = place(comp)
                if at is None:
                    continue
                vid, field, transient, part = at["decl"], at["name"], at["transient"], at["part"]
                ln = f.line_of(node["src"])
                if in_src and not transient:
                    # every write of storage, by the list it may be a row of: a write this reader cannot place in a row is
                    # kept too, so that a list is never judged without it
                    la = list_at(comp)
                    site = {"fn": n["id"], "line": ln, "key": la["key"] if la else None, "idx": [idx_kind(i) for i in la["idx"]] if la else None}
                    if la or (variables.get(vid) or {}).get("state"):
                        list_writes.setdefault(la["key"][0] if la else vid, []).append(site)
                    else:
                        d_ = decls.get(vid) or {}
                        list_writes.setdefault(None, []).append(dict(site, **({"struct": d_.get("of"), "member": d_.get("name")} if d_.get("kind") == "field"
                                                                              else {"type": field})))
                rhs = flow.bare(node.get("rightHandSide") or {}) if node.get("nodeType") == "Assignment" and node.get("operator") == "=" else {}
                for _ in range(6):
                    if rhs.get("nodeType") not in ("MemberAccess", "IndexAccess"):
                        break
                    rhs = flow.bare(rhs.get("expression") or rhs.get("baseExpression") or {})
                handed_in = rhs.get("nodeType") == "Identifier" and rhs.get("referencedDeclaration") in param_at
                # a plain `=` of a value that is never zero: the block's clock or number, `true`, a number that is not zero
                top = flow.bare(node.get("rightHandSide") or {}) if node.get("nodeType") == "Assignment" and node.get("operator") == "=" else {}
                never0 = int(top.get("nodeType") == "MemberAccess" and top.get("memberName") in ("timestamp", "number")
                             and flow.bare(top.get("expression") or {}).get("name") == "block"
                             and flow.bare(top.get("expression") or {}).get("referencedDeclaration", 0) < 0
                             or top.get("nodeType") == "Literal" and (top.get("value") == "true" or top.get("kind") == "number"
                                                                      and bool(re.fullmatch(r"0*[1-9][0-9_]*", top.get("value") or ""))))
                if not transient:
                    lst = r["writes"]
                    if field not in [w["field"] for w in lst]:
                        lst.append(dict({"field": field, "line": ln, "decl": vid, "part": part, "n": 1, "never0": never0}, **({"arg": True} if handed_in else {})))
                    else:
                        was = next(w for w in lst if w["field"] == field)
                        was["n"] += 1
                        was["never0"] = was.get("never0", 0) + never0
                        if handed_in:
                            was["arg"] = True
                    off = f.span(node["src"])[0]
                    r["_order"].append((off, "write", field, ln))
                    if order["call"] is not None and off > order["call"] and not r.get("_wac"):
                        r["_wac"] = True
                        fact("writeAfterCall", node, what=field)
                    if clear:
                        fact("clear", node, what=field, decl=vid, part=part)
                    if ctx["catch"]:
                        fact("writeInCatch", node, what=field)
                else:
                    fact("tstore", node, what=field, clear=clear)

        def bound_of(x, arg):
            """What a person is told about a narrowing (`uint64(x)`) the code does not settle: {"near": [line, bound]} when the value is
            compared with something before the cast, {} when nothing is compared. A comparison seen in the text proves
            nothing here, whatever it compares with: `if (x > 0)` keeps nothing in 64 bits. Which narrowings lose nothing is
            decided in settled.py, from what each comparison does on the way to the cast."""
            txt = f.slice(arg["src"]).strip()
            if not txt or len(txt) > 120:
                return {}
            edge = lambda p_: (r"(?<![\w.\]])" if re.match(r"\w", p_) else "") + re.escape(p_) + (r"(?![\w.\[(])" if re.search(r"\w$", p_) else "")
            t_ = edge(txt)
            s0 = f.span(n["src"])[0]
            before = f.b[s0:f.span(x["src"])[0]].decode("utf-8", "replace")
            near = None
            for m in re.finditer(t_ + r"\s*(>=|<=|>|<)(?![=<>])\s*|(?<![=<>-])(>=|<=|>|<)(?![=<>])\s*" + t_, before):
                if re.search(t_ + r"\s*(?:[-+*/|&^]|<<|>>)?=(?!=)", before[m.end():]) or re.search(r"(?:\+\+|--)\s*" + t_ + "|" + t_ + r"\s*(?:\+\+|--)", before[m.end():]):
                    continue                                # written again between the comparison and the cast
                if m.group(1):                              # `x > bound`: the bound runs to the end of its own brackets
                    depth, end = 0, m.end()
                    while end < len(before) and not (before[end] in ");,?{" and depth == 0) and before[end:end + 2] not in ("&&", "||"):
                        depth += {"(": 1, "[": 1, ")": -1, "]": -1}.get(before[end], 0)
                        end += 1
                    bound = before[m.end():end].strip()
                else:                                       # `bound < x`: back to the start of its own brackets
                    depth, start = 0, m.start()
                    while start > 0 and not (before[start - 1] in "(;,?{" and depth == 0) and before[start - 2:start] not in ("&&", "||"):
                        depth += {")": 1, "]": 1, "(": -1, "[": -1}.get(before[start - 1], 0)
                        start -= 1
                    bound = before[start:m.start()].strip()
                if bound and len(bound) <= 80:
                    near = [f.pos(s0 + len(before[:m.start()].encode("utf-8")))[0], bound]
            return {"near": near} if near else {}

        ctx = {"loop": 0, "catch": 0, "unchecked": 0, "expect": 0, "check": 0}
        # in a test: what it names and what it calls, in the order it is written (`["n", error or event]`, `["c", function]`,
        # `["l", line]` for a call the compiler does not name, `["x"]` where the next call is expected to be refused, `["e"]`
        # where a branch of an `if` ends)
        seq = [] if where(f.path) == "test" else None
        sized, key_args = set(), set()          # a number that is added, compared by size, sent or stored; a number used as a key

        def note_name(t):
            if seq is None:
                if t not in r["named"]:
                    r["named"].append(t)
                return
            # A test that declares the event again (`event Paid(address,uint256)` in the test contract, then `emit Paid(…)`
            # as the expected log) names the contract's event: the two have one signature and so one topic.
            for d_ in sorted(by_hash.get(hash_of.get(t), ())) or [t]:
                if d_ not in r["named"]:
                    r["named"].append(d_)
                # named inside a comparison, an assertion or a `catch`: about the call before it; anywhere else (an
                # `expectRevert`, an expected `emit`, a value kept for later): about the call after it
                seq.append(["n", d_, "prev" if not ctx["expect"] and (ctx["check"] or ctx["catch"]) else "next"])

        def as_param(e):
            b = flow.bare(e) if isinstance(e, dict) else {}
            return param_at.get(b.get("referencedDeclaration")) if b.get("nodeType") == "Identifier" else None

        enc_args = {}                           # a `.selector` inside `abi.encodeWithSelector` -> whom the encoded addresses stand for
        param_ids = {p_["id"] for p_ in (n.get("parameters") or {}).get("parameters", []) if "id" in p_}
        param_at = {p_["id"]: i for i, p_ in enumerate((n.get("parameters") or {}).get("parameters", [])) if "id" in p_}
        uses, compared, to_uint, feeds = {}, set(), set(), []
        lowered, divided = {}, []
        refuses, lets_go, conds = _compares(n.get("body"), never)
        early, bare = _skips(n, never)
        lets_go |= bare
        in_src = where(f.path) == "src"

        def fixed_value(e):
            """A value the code fixes or the chain gives: a literal, a constant, a member of an enum, the time, the block."""
            b = flow.bare(e)
            nt_b = b.get("nodeType")
            if nt_b == "Literal":
                return True
            if nt_b == "UnaryOperation":
                return fixed_value(b.get("subExpression"))
            if nt_b == "Identifier":
                return bool((variables.get(b.get("referencedDeclaration")) or {}).get("const"))
            if nt_b == "MemberAccess":
                base = b.get("expression") or {}
                return (base.get("nodeType") == "Identifier" and base.get("name") == "block") or _type(base).startswith("type(") \
                    or bool((variables.get(b.get("referencedDeclaration")) or {}).get("const"))
            return False

        def gate_place(a):
            """The stored value an expression reads: the value itself, or what a getter of one line hands back (`paused()`)."""
            a = flow.bare(a) if isinstance(a, dict) else {}
            at = place(a)
            if at is None and a.get("nodeType") == "FunctionCall" and a.get("kind") == "functionCall":
                back = who.handed((a.get("expression") or {}).get("referencedDeclaration"))
                if len(back) == 1:
                    at = place(flow.bare(back[0]))
            return at

        def gate_atoms(e, when):
            """The stored values a refusing condition reads against a fixed value: `if (paused) revert`, `mode == 1`,
            `block.timestamp > deadline`. `when` is the answer of the condition that refuses the call. `set` says that the
            call is refused while the value is set (not zero). `how`: a `flag` (a yes or no, or one value among a few), a
            `time` (compared with the block's clock or number), a `limit` (more or less than a fixed number)."""
            e = _unwrap(e) if isinstance(e, dict) else {}
            nt_e, op_e = e.get("nodeType"), e.get("operator")
            if nt_e == "UnaryOperation" and op_e == "!":
                gate_atoms(e.get("subExpression"), None if when is None else not when)
            elif nt_e == "BinaryOperation" and op_e in ("&&", "||"):
                gate_atoms(e.get("leftExpression"), when)
                gate_atoms(e.get("rightExpression"), when)
            elif nt_e == "BinaryOperation" and op_e in ("==", "!=", "<", ">", "<=", ">="):
                l_, r_ = e.get("leftExpression") or {}, e.get("rightExpression") or {}
                for a, b in ((l_, r_), (r_, l_)):
                    at = gate_place(a)
                    if at and not at["transient"] and fixed_value(b):
                        bb = flow.bare(b)
                        clock = bb.get("nodeType") == "MemberAccess" and (bb.get("expression") or {}).get("name") == "block"
                        fact("gate", e, what=at["name"], decl=at["decl"], part=at["part"], keyed=keyed(a),
                             how="time" if clock else "flag" if op_e in ("==", "!=") else "limit",
                             set=bool(_zero(b) and when is not None and op_e in ("==", "!=") and (op_e == "!=") == when),
                             # `zero`: the call is refused only while the value IS zero (`require(x != 0)`): a write that can
                             # never store zero cannot bring that refusal about
                             zero=bool(_zero(b) and when is not None and op_e in ("==", "!=") and (op_e == "==") == when))
                        break
            elif nt_e in ("Identifier", "MemberAccess", "IndexAccess", "FunctionCall") and _type(e) == "bool":
                at = gate_place(e)
                if at and not at["transient"]:
                    fact("gate", e, what=at["name"], decl=at["decl"], part=at["part"], keyed=keyed(e), how="flag", set=when is True, zero=when is False)

        def other_side(b, depth=0):
            """What the caller is compared with: {"t": the contract type of the value, "ref": its declaration, "how": is it
            fixed in the code, stored, handed back by a call, the contract itself}. A parameter and a local variable are
            read through what was passed or given to them. The kind of guard is decided from this, once every contract is
            read (`guard_kind`)."""
            bb = flow.bare(b)
            nt_b = bb.get("nodeType")
            ref = bb.get("referencedDeclaration") if nt_b in ("Identifier", "MemberAccess") else None
            if f.slice(bb.get("src", "0:0:0")).replace(" ", "") == "this" or (nt_b == "Identifier" and bb.get("name") == "this"):
                return {"t": "", "ref": None, "how": "this"}
            out = {"t": flow.contract_type(b), "ref": ref, "how": ""}
            v = variables.get(ref) if nt_b == "Identifier" else None
            # the place in storage the value is read from, under the name every function knows it by
            at_b = place(bb) if nt_b in ("Identifier", "MemberAccess") else None
            if at_b and not at_b["transient"]:
                out["name"] = at_b["name"]
            if v and v["state"]:
                out["how"] = "fixed" if v["const"] else "stored"
            elif v and depth < 3:
                given = who.args.get(ref, []) if ref in who.args else ([first_value[ref]] if ref in first_value else [])
                seen = [other_side(g, depth + 1) for g in given[:12]]
                hows = {q["how"] for q in seen}
                out["how"] = next(iter(hows)) if len(hows) == 1 else ""
                out["t"] = out["t"] or next((q["t"] for q in seen if q["t"]), "")
                refs = {q["ref"] for q in seen}
                out["ref"] = next(iter(refs)) if len(refs) == 1 and seen else None
                # a local copy of one stored address is that address: `address who = s.chair;` names `Seats.chair`
                names = {q.get("name") for q in seen}
                if len(names) == 1 and seen and None not in names and out["ref"] is not None:
                    out["name"] = next(iter(names))
                else:
                    out.pop("name", None)
            elif nt_b == "MemberAccess" and decls.get(ref, {}).get("kind") == "field":
                out["how"] = "stored"
            elif nt_b == "IndexAccess":
                out["how"] = "stored"
                if pick(bb.get("indexExpression")) == "both":       # one check, for one fixed entry in some calls and any entry in others
                    out["picked"] = True
            elif nt_b == "FunctionCall" and bb.get("kind") == "functionCall":
                out["how"] = "call"
                # what a call answers for arguments that change from call to call is no one address: who holds it is not known
                if bb.get("arguments") and not all(fixed_pick(a) for a in bb["arguments"]):
                    out["picked"] = True
            elif nt_b == "Literal":
                out["how"] = "fixed"
            return out

        def whose_it_is(b):
            """`IOwned(vault).owner()`, with `vault` an address the outside caller chose: whom the contract the caller names calls
            its owner. Anybody can deploy such a contract and name it, so this is the holder of one entry among many, and no key.
            A stored or fixed contract in that place is the same for every call, and its owner is a key."""
            x_ = b.get("expression") or {}
            return b.get("nodeType") == "FunctionCall" and b.get("kind") == "functionCall" and not b.get("arguments") and x_.get("nodeType") == "MemberAccess" \
                and _type(b) in flow.ADDRESS and "external" in _type(x_) and bool(PERSON.search(x_.get("memberName") or "")) and chosen(x_.get("expression") or {})

        def own_side(b, depth=0):
            """Is the caller compared with the person an entry belongs to (`rows[id].owner`, `ownerOf(id)`), written here,
            kept in a local variable, chosen between two such values, or passed in by every caller?"""
            bb = flow.bare(b)
            if own_entry(bb) or whose_it_is(bb) or kept_for(bb):
                return True
            if depth > 6:
                return False
            if bb.get("nodeType") == "Conditional":
                return own_side(bb.get("trueExpression") or {}, depth + 1) and own_side(bb.get("falseExpression") or {}, depth + 1)
            if bb.get("nodeType") != "Identifier":
                return False
            ref = bb.get("referencedDeclaration")
            v = variables.get(ref)
            if not v or v["state"]:
                return False
            given = who.args[ref] if ref in who.args else (who.given.get(ref) or ([first_value[ref]] if ref in first_value else []))
            return bool(given) and all(own_side(g, depth + 1) for g in given)

        def held_by(b):
            """Where only the path a call takes says whether this is the holder of an entry: {"holds": the parameter that must hold
            one} or {"needs": the parameters that must pick the entry}."""
            i = as_param(b)
            if i is not None:
                return {"holds": i}
            got = needs(b)
            return {"needs": got} if got else {}

        def for_itself(i, depth=0):
            """Whoever this index of a list stands for: the holder of an entry, or a value the caller chose; an inner function's
            parameter that some calls fill with the one and some with the other is as good."""
            if own_side(i) or chosen(i):
                return True
            bb = flow.bare(i) if isinstance(i, dict) else {}
            ref = bb.get("referencedDeclaration") if bb.get("nodeType") == "Identifier" else None
            return depth < 6 and ref in who._is_param and ref not in who.door_params and not who.given.get(ref) \
                and bool(who.args.get(ref)) and all(for_itself(g, depth + 1) for g in who.args[ref])

        def keyed(e):
            """Is this stored value one entry among many (`claimed[who]`, `rows[id].minted`, `r.minted` with `r` one row)?"""
            x_ = flow.bare(e)
            for _ in range(12):
                nt_x = x_.get("nodeType")
                if nt_x == "IndexAccess":
                    return True
                m_ = re.match(r"struct ([\w.]+)", _type(x_.get("expression") if nt_x == "MemberAccess" else x_))
                if m_ and m_.group(1) in entry_structs:
                    return True
                if nt_x != "MemberAccess":
                    return False
                x_ = flow.bare(x_.get("expression") or {})
            return False

        # a call whose answer decides a refusal: `if (blocked(who)) revert` refuses when the answer is true
        asked = {}

        def ask_atoms(e, when):
            e = _unwrap(e) if isinstance(e, dict) else {}
            nt_e, op_e = e.get("nodeType"), e.get("operator")
            if nt_e == "UnaryOperation" and op_e == "!":
                ask_atoms(e.get("subExpression"), None if when is None else not when)
            elif nt_e == "BinaryOperation" and op_e in ("&&", "||"):
                ask_atoms(e.get("leftExpression"), when)
                ask_atoms(e.get("rightExpression"), when)
            elif nt_e == "FunctionCall" and e.get("kind") == "functionCall" and when is not None:
                asked[e.get("id")] = when

        for cond, when in conds:
            ask_atoms(cond, when)
        door_params = param_ids if n.get("visibility") in ("external", "public") else set()

        def names_role(x, b, other):
            """False when a comparison with the caller names nobody who may call: it refuses no one (a branch that only does
            something else for that caller), it refuses only the address it names, or the contract asks whether it calls
            itself and does not refuse the answer no."""
            if x.get("id") in lets_go or _zero(b):          # nobody calls from the zero address: such a comparison names no one
                return False
            # `if (msg.sender == address(hook)) return …;` with a hook the caller of the call chose: that one leaves early,
            # everybody else goes on, and whichever of the two a caller wants to be is its own choice
            if x.get("id") in early and chosen(b):
                return False
            return other.replace(" ", "") != "address(this)" or x.get("id") in refuses

        # ── whoever calls names itself, and a stored list read at the caller ──
        # A comparison of the caller with a value the caller chose itself (`msg.sender == onBehalf`, `msg.sender ==
        # key.hooks`) names no role: everybody may call, each under its own name. A stored yes or no read at the caller
        # (`allowed[msg.sender]`) names the people in that list, and who they are is decided from who can write a row of
        # it, once every contract is read (`list_verdict`).
        alt_of = {}                 # a part of a condition -> the other parts that let a call through by themselves
        outs_ = (n.get("returnParameters") or {}).get("parameters") or []
        handed_back = _returned(n.get("body")) if len(outs_) == 1 and _type(outs_[0]) == "bool" else []

        def ways(e, when, others, sure):
            """Of a condition that stops the call when its answer is `when`: for each part, the other parts that let a call
            through without it (`a || b` that must be true: `b` beside `a`)."""
            e = _unwrap(e) if isinstance(e, dict) else {}
            nt_e, op_e = e.get("nodeType"), e.get("operator")
            if nt_e == "UnaryOperation" and op_e == "!":
                ways(e.get("subExpression"), not when, others, sure)
            elif nt_e == "BinaryOperation" and op_e in ("&&", "||"):
                l_, r_ = e.get("leftExpression") or {}, e.get("rightExpression") or {}
                apart = (op_e == "||") == (not when)
                ways(l_, when, others + [r_] if apart else others, sure)
                ways(r_, when, others + [l_] if apart else others, sure)
            elif e.get("id") is not None:
                was = alt_of.get(e["id"])
                alt_of[e["id"]] = (when if sure and not was else None, (was[1] if was else []) + others)

        for cond_, when_ in conds:
            ways(cond_, when_, [], True)
        for e_ in handed_back:              # whoever asks may refuse on either answer: both readings are kept
            ways(e_, False, [], False)
            ways(e_, True, [], False)

        def chosen(b, depth=0):
            """Is this a value whoever calls from outside chose: a parameter of an entry point, a member of one that is a
            struct (`key.hooks`), a local copy of one, or a parameter of an inner function that every call of it gives such
            a value? Never a place in storage, and never a parameter its function writes again."""
            bb = flow.bare(b) if isinstance(b, dict) else {}
            nt_b = bb.get("nodeType")
            if depth > 6 or not nt_b:
                return False
            if nt_b == "MemberAccess":
                return place(bb) is None and chosen(bb.get("expression") or {}, depth + 1)
            if nt_b == "Conditional":
                return chosen(bb.get("trueExpression") or {}, depth + 1) and chosen(bb.get("falseExpression") or {}, depth + 1)
            if nt_b != "Identifier":
                return False
            ref = bb.get("referencedDeclaration")
            v = variables.get(ref)
            if not v or v["state"] or v["const"] or v["loc"] == "storage":
                return False
            given = who.given.get(ref) or []
            if ref in who._is_param:
                passed = who.args.get(ref) or []
                if given or not (ref in who.door_params or passed):
                    return False
                return all(chosen(a, depth + 1) for a in passed)
            return bool(given) and all(chosen(g, depth + 1) for g in given)

        def spelled(e):
            return re.sub(r"\s+", "", f.slice((flow.bare(e) if isinstance(e, dict) else {}).get("src", "0:0:0")))

        every_cmp = []

        def all_cmps():
            if not every_cmp:
                stack_ = [n.get("body") or {}]
                while stack_:
                    y = stack_.pop()
                    if isinstance(y, list):
                        stack_.extend(y)
                    elif isinstance(y, dict):
                        if y.get("nodeType") == "BinaryOperation" and y.get("operator") in ("==", "!="):
                            every_cmp.append(y)
                        stack_.extend(v_ for k_, v_ in y.items() if k_ != "documentation" and isinstance(v_, (dict, list)))
                every_cmp.append({})
            return every_cmp

        def list_at(e):
            """A row of a stored list: `allowed[who]`, `granted[account][who]`, `roles[r].members[who]`, also through a local
            pointer to one row. {"key": (the state variable, the members on the way), "name", "idx": the index expressions
            from the variable outward}, or None."""
            top = _unwrap(e) if isinstance(e, dict) else {}
            idx, members, x_ = [], [], top
            for _ in range(16):
                nt_x = x_.get("nodeType")
                ref_x = x_.get("referencedDeclaration")
                if nt_x == "IndexAccess" and x_.get("indexExpression"):
                    idx.append(x_["indexExpression"])
                    x_ = _unwrap(x_.get("baseExpression") or {})
                elif nt_x == "MemberAccess" and decls.get(ref_x, {}).get("kind") == "field":
                    members.append(x_.get("memberName", ""))
                    x_ = _unwrap(x_.get("expression") or {})
                elif nt_x == "Identifier" and (variables.get(ref_x) or {}).get("loc") == "storage" and not variables[ref_x]["state"] \
                        and ref_x not in who._is_param and len(points.get(ref_x, [])) == 1:
                    x_ = _unwrap(points[ref_x][0])          # a local pointer to one row: `Seat storage s = seats[who];`
                else:
                    break
            v = variables.get(x_.get("referencedDeclaration")) if x_.get("nodeType") == "Identifier" else None
            if not idx or not v or not v["state"] or v["const"] or v["loc"] == "transient":
                return None
            return {"key": (x_["referencedDeclaration"],) + tuple(members[::-1]), "name": v["name"] + "".join("." + m_ for m_ in members[::-1]),
                    "idx": idx[::-1]}

        def read_at_caller(e):
            """The row of a stored list this expression reads at the caller or at an address this function was given, or None."""
            la = list_at(e)
            if la and any(is_sender(i) or (as_param(i) is not None and _type(i) in flow.ADDRESS) for i in la["idx"]):
                return la
            return None

        def understood(e):
            """Is every part of this condition one this reader judges by itself: a comparison with the caller, or a stored
            list read at the caller?"""
            e = _unwrap(e) if isinstance(e, dict) else {}
            nt_e, op_e = e.get("nodeType"), e.get("operator")
            if nt_e == "UnaryOperation" and op_e == "!":
                return understood(e.get("subExpression"))
            if nt_e == "BinaryOperation" and op_e in ("&&", "||"):
                return understood(e.get("leftExpression")) and understood(e.get("rightExpression"))
            if nt_e == "BinaryOperation" and op_e in ("==", "!="):
                return is_sender(e.get("leftExpression") or {}) or is_sender(e.get("rightExpression") or {})
            return _type(e) == "bool" and bool(read_at_caller(e)) and any(is_sender(i) for i in read_at_caller(e)["idx"])

        def names_itself(x, b):
            """Does this comparison let through whoever names itself? The other side is a value the outside caller chose,
            every other way through the same condition is one this reader judges by itself, and the function compares that
            value with nothing but the caller."""
            if x.get("id") not in alt_of or not chosen(b) or any(not understood(a) for a in alt_of[x["id"]][1]):
                return False
            me = spelled(b)
            return not any((spelled(l_) == me and not is_sender(r_)) or (spelled(r_) == me and not is_sender(l_))
                           for l_, r_ in ((y.get("leftExpression") or {}, y.get("rightExpression") or {}) for y in all_cmps()))

        def not_followed(x, b, other):
            """Why a comparison with a value the caller chose is still read as a role: the part this reader did not follow."""
            if x.get("id") not in alt_of or not chosen(b) or own_side(b) or names_itself(x, b):
                return None
            bad = next((a for a in alt_of[x["id"]][1] if not understood(a)), None)
            if bad is not None:
                return (f"whoever calls can name itself in `{other}`, and the same condition has another way through that this reader does not "
                        f"follow: `{f.slice(bad.get('src', '0:0:0'))[:70]}`")
            return f"whoever calls can name itself in `{other}`, and the function compares `{other}` with something else as well"

        def surely(x, b):
            """The number of the parameter this comparison proves equal to the caller on every path that goes on, or None."""
            i = as_param(b)
            if i is None or x.get("id") not in refuses or x.get("id") in lets_go or alt_of.get(x.get("id"), (None, [0]))[1]:
                return None
            return i

        signed = set()              # how the code spells an address it requires equal to what a signature recovers

        def recovers(e):
            e = flow.bare(e) if isinstance(e, dict) else {}
            if e.get("nodeType") == "Identifier" and e.get("referencedDeclaration") in first_value:
                e = flow.bare(first_value[e["referencedDeclaration"]])
            x_ = e.get("expression") or {}
            return e.get("nodeType") == "FunctionCall" and (x_.get("name") == "ecrecover" or x_.get("memberName") == "recover")

        for y_ in list(all_cmps()):
            if y_.get("operator") == "==" and y_.get("id") in refuses and y_.get("id") not in lets_go:
                l_, r_ = y_.get("leftExpression") or {}, y_.get("rightExpression") or {}
                for a_, b_ in ((l_, r_), (r_, l_)):
                    if recovers(a_):
                        signed.update((spelled(a_), spelled(b_)))

        def idx_kind(e, depth=0):
            """Whom an index of a stored list stands for, where a row is written: "c" the caller, "s" an address the code
            requires equal to what a signature recovers, "a" a value the outside caller chose, "o" anything else."""
            if is_sender(e):
                return "c"
            if spelled(e) in signed:
                return "s"
            if chosen(e):
                return "a"
            bb = flow.bare(e) if isinstance(e, dict) else {}
            ref = bb.get("referencedDeclaration") if bb.get("nodeType") == "Identifier" else None
            if depth < 5 and ref in who._is_param and ref not in who.door_params and not who.given.get(ref):
                kinds_ = {idx_kind(a, depth + 1) for a in who.args.get(ref) or []}
                return next(iter(kinds_)) if len(kinds_) == 1 else "o"
            return "o"

        def list_atoms(e, when, handed):
            """The stored lists a condition reads at the caller, each with the answer that lets a call through. `when` is the
            answer of the condition that stops the call; a part handed back by the function carries `handed`, as a
            comparison does, so that whoever asks decides which answer refuses."""
            e = _unwrap(e) if isinstance(e, dict) else {}
            nt_e, op_e = e.get("nodeType"), e.get("operator")
            if nt_e == "UnaryOperation" and op_e == "!":
                return list_atoms(e.get("subExpression"), not when, handed)
            if nt_e == "BinaryOperation" and op_e in ("&&", "||"):
                list_atoms(e.get("leftExpression"), when, handed)
                return list_atoms(e.get("rightExpression"), when, handed)
            row, lets = None, not when          # the answer of this part that lets the call through
            if nt_e == "BinaryOperation" and op_e in ("==", "!=", ">", ">="):
                l_, r_ = e.get("leftExpression") or {}, e.get("rightExpression") or {}
                for a_, b_ in ((l_, r_), (r_, l_)):
                    if read_at_caller(a_) and fixed_value(b_) and (a_ is l_ or op_e in ("==", "!=")):
                        row = a_
                        # `rank[who] != 0`, `role[who] == ADMIN`, `stake[who] >= MIN` let the listed through; `== 0` and
                        # `!= ADMIN` shut them out
                        inside_ = (op_e in (">", ">=")) or ((op_e == "==") != bool(_zero(b_) or str(flow.bare(b_).get("value")) == "false"))
                        lets = lets if inside_ else not lets
                        break
            elif _type(e) == "bool" and nt_e in ("IndexAccess", "MemberAccess", "Identifier"):
                row = e if read_at_caller(e) else None
            if row is None:
                return
            la = read_at_caller(row)
            at_ = []
            for i in la["idx"]:
                if is_sender(i):
                    at_.append({"k": "c"})
                elif as_param(i) is not None and _type(i) in flow.ADDRESS:
                    at_.append({"k": "p", "n": as_param(i), "own": bool(for_itself(i)), **({} if for_itself(i) else held_by(i)), "text": f.slice(i.get("src", "0:0:0"))[:40], "_of": other_side(i)})
                else:
                    at_.append({"k": "o", "own": bool(for_itself(i)), **({} if for_itself(i) else held_by(i)), "text": f.slice(i.get("src", "0:0:0"))[:40], "_of": other_side(i)})
            fact("cmpList", row, to=la["name"], list=list(la["key"]), at=at_, role=bool(lets or handed), text=f.slice(row.get("src", "0:0:0"))[:70],
                 **({"handed": "==" if lets else "!="} if handed else {}))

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
            if seq is not None and nt in ("Identifier", "MemberAccess") and x.get("referencedDeclaration") in const_sig:
                h_ = const_sig[x["referencedDeclaration"]]          # a test that names such a constant names the event or the error
                for d_ in sorted(by_hash.get(h_, ())) + sorted(by_hash.get(h_[:8], ())):
                    note_name(d_)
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
                        sized.update(i for i in (as_param(o) for o in opts.get("options", [])) if i is not None)
                        tgt = f.slice(_unwrap(e.get("expression", {})).get("src", "0:0:0")) if e.get("nodeType") == "MemberAccess" else ""
                        fact("valuecall", x, to=tgt[:60], inLoop=bool(ctx["loop"]),
                             dest=dest(e.get("expression", {})) if e.get("nodeType") == "MemberAccess" else "unknown")
                    if "salt" in names:
                        fact("create", x, how="create2")
                if kind == "typeConversion":
                    args = x.get("arguments", [])
                    if args and in_src and _type(x).startswith("contract "):
                        inner_ = flow.bare(args[0])
                        if inner_.get("nodeType") in ("Identifier", "MemberAccess") and inner_.get("referencedDeclaration") is not None:
                            casts.setdefault(inner_["referencedDeclaration"], set()).add(_type(x)[len("contract "):].split(" ")[0])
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
                                fact("downcast", x, to=_type(x), frm=_type(args[0]), **bound_of(x, args[0]))
                elif kind == "functionCall":
                    tgt = e.get("referencedDeclaration")
                    nt_e = e.get("nodeType")
                    if _type(e).startswith("function ") and ((tgt is not None and tgt in variables) or nt_e in ("IndexAccess", "FunctionCall", "Conditional", "TupleExpression")):
                        # a call through a variable that holds a function: which function runs is decided where the variable is set
                        fact("ptrcall", x, external=" external" in _type(e).split(" returns")[0], text=f.slice(e.get("src", "0:0:0"))[:60])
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
                            a0 = flow.bare((x.get("arguments") or [{}])[0])
                            if a0.get("nodeType") == "Literal" and "(" in str(a0.get("value") or ""):
                                h = keccak.keccak256(keccak.re_space(a0["value"])).hex()
                                for d_ in sorted(by_hash.get(h, ())) + sorted(by_hash.get(h[:8], ())):
                                    note_name(d_)
                                r["_sigs"].append((h[:8], ln))
                                if seq is not None:
                                    seq.append(["l", ln])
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
                            tv = sol_target(base)
                            data = flow.bare((x.get("arguments") or [{}])[0])
                            built = data.get("nodeType") == "FunctionCall" and ((data.get("expression") or {}).get("expression") or {}).get("name") == "abi"
                            on_ = place(flow.bare(base))
                            d = fact("lowcall", x, op=member, to=target_txt, checked=checked, inLoop=bool(ctx["loop"]), target=tv[0], why=tv[1],
                                     **({"at": on_["part"] or on_["decl"] or on_["name"], "atName": on_["name"]} if on_ and not on_["transient"] else {}),
                                     **({"replay": True} if tv[1] == "the contract itself" and data.get("nodeType") == "Identifier" else {}))
                            r["lowlevel"].append({"op": member, "line": ln, "target": target_txt})
                            if flow.bare(base).get("nodeType") == "Identifier":
                                things.add(flow.bare(base).get("referencedDeclaration"))
                            if member != "staticcall":
                                note_call(x)
                            if member == "delegatecall":
                                fact("delegatecall", x, fixed=tv[0] == "fixed", target=tv[0], why=tv[1], lib=tv[2] if tv[0] == "fixed" else "", to=target_txt)
                            under = flow.contract_type(base)
                            if under and member in ("call", "staticcall"):
                                sig = ""
                                if built and (data.get("expression") or {}).get("memberName") == "encodeWithSignature" and data.get("arguments") \
                                        and flow.bare(data["arguments"][0]).get("nodeType") == "Literal":
                                    sig = keccak.selector(flow.bare(data["arguments"][0]).get("value") or "")
                                if sig or _zero(data) or (data.get("nodeType") == "Literal" and not data.get("value")):
                                    r["_recv"].append((under, sig, ln))
                                    if seq is not None:
                                        seq.append(["l", ln])
                            lit = _addr_literal(base)
                            if lit is not None and 0 < lit <= 0x100:
                                fact("precompile", x, what=hex(lit))
                        elif btype == "address payable" and member in ("transfer", "send"):
                            fact("stipend", x, op=member, to=f.slice(base.get("src", "0:0:0"))[:60], inLoop=bool(ctx["loop"]), dest=dest(base))
                            note_call(x)
                            if flow.contract_type(base):
                                r["_recv"].append((flow.contract_type(base), "", ln))
                                if seq is not None:
                                    seq.append(["l", ln])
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
                                under = flow.contract_type(flow.bare(base))
                                if under and under != cname_t and tgt is not None:
                                    r["_recv"].append((under, tgt, ln))
                                    if seq is not None:
                                        seq.append(["l", ln])
                                on_ = place(flow.bare(base))
                                fact("extcall", x, to=cname_t, fn=member, view=mut == "view", self=self_call,
                                     inLoop=bool(ctx["loop"]), stmt=stmt, fnId=tgt,
                                     argKinds=dests(x.get("arguments", []), None if member in ERC20_SHAPE else tgt),
                                     **({"at": on_["part"] or on_["decl"] or on_["name"], "atName": on_["name"]} if on_ and not on_["transient"] else {}),
                                     **({"raw": True} if member in ("extsload", "exttload") else {}),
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
                            lib_form = btype.startswith("type(library")
                            fact("safeerc", x, fn=member, inLoop=bool(ctx["loop"]), to=_clean_type(_type(of)),
                                 argKinds=([dest(base)] if not lib_form else dests((x.get("arguments") or [])[:1])) if member == "safeTransferETH"
                                 else dests((x.get("arguments") or [])[1 if lib_form else 0:]))
                            note_call(x)
                        elif target_kind == "library" and member in ("recover", "tryRecover", "isValidSignatureNow", "recoverCalldata"):
                            fact("ecrecover", x, via=tdecl["contract"])
                        elif member == "encodeWithSignature" and base.get("name") == "abi" and x.get("arguments") \
                                and flow.bare(x["arguments"][0]).get("nodeType") == "Literal":
                            sel = keccak.selector(flow.bare(x["arguments"][0]).get("value") or "")
                            r["_sigs"].append((sel, ln))
                            if seq is not None:
                                seq.append(["l", ln])
                            for d_ in sorted(by_hash.get(sel, ())):
                                note_name(d_)
                        elif member == "encodePacked" and base.get("name") == "abi":
                            dyn = [a for a in x.get("arguments", []) if re.search(r"^(string|bytes)( |$)|\[\]", _type(a))]
                            if len(dyn) >= 2:
                                fact("encodePacked", x)
                        elif member in ("push", "pop") and "storage" in btype:
                            write_to(base, x, clear=member == "pop")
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
                        bound_ = e.get("expression") if nt_e == "MemberAccess" and ck in ("library", "internal") else None
                        gives = passes(tgt, x.get("arguments") or [], x.get("names") or [], bound_)
                        handed = gives_to(tgt, x.get("arguments") or [], x.get("names") or [], bound_)
                        told_of = entries_of(tgt, x.get("arguments") or [], x.get("names") or [], bound_) if ck in ("internal", "library", "free", "inherited") else {}
                        on = flow.contract_type(e.get("expression")) if nt_e == "MemberAccess" and ck == "external" else ""
                        if seq is not None and not ctx["expect"]:
                            seq.append(["c", tgt])
                            # `expectRevert(what, 0)` says that no call is refused
                            if (e.get("memberName") or "") in REFUSED and not any(flow.bare(a).get("kind") == "number" and _zero(a) for a in x.get("arguments") or []):
                                seq.append(["x"])
                        if (tgt, ln) not in seen_calls:
                            seen_calls.add((tgt, ln))
                            r["calls"].append(dict({"to": tgt, "kind": ck, "line": ln}, **({"dropped": True} if dropped else {}),
                                                   **({"pass": gives} if gives else {}), **({"give": handed} if handed else {}), **told_of,
                                                   **({"on": on} if on else {}),
                                                   **({"toCaller": True} if on and is_sender(e.get("expression")) else {}),
                                                   **({"refuses": asked[x["id"]]} if x.get("id") in asked else {})))
                            by_line[(tgt, ln)] = r["calls"][-1]
                        else:
                            # two calls of one function on one line: what both pass on
                            for key_, got_ in (("pass", gives), ("give", handed)):
                                if by_line[(tgt, ln)].get(key_, []) != got_:
                                    both = [g for g in by_line[(tgt, ln)].get(key_, []) if g in got_]
                                    by_line[(tgt, ln)].pop(key_, None)
                                    if both:
                                        by_line[(tgt, ln)][key_] = both
                            was_ = by_line[(tgt, ln)]
                            if told_of.get("one") or was_.get("one"):
                                was_["one"] = sorted(set(was_.get("one", [])) | set(told_of.get("one", [])))
                            if was_.get("mine"):
                                was_["mine"] = [g for g in was_["mine"] if g in told_of.get("mine", [])]
                    if nt_e == "MemberAccess" and e.get("memberName") == "encodeCall" and x.get("arguments"):
                        t2 = _unwrap(x["arguments"][0]).get("referencedDeclaration")
                        if t2 in decls:
                            tup = _unwrap(x["arguments"][1]) if len(x["arguments"]) > 1 else {}
                            r["encodes"].append({"to": t2, "line": ln, "argKinds": dests(tup.get("components") or ([tup] if tup else []))})
                            if seq is not None and not ctx["expect"]:
                                seq.append(["c", t2])
                    if nt_e == "MemberAccess" and e.get("memberName") == "encodeWithSelector" and x.get("arguments") \
                            and _unwrap(x["arguments"][0]).get("memberName") == "selector":
                        enc_args[_unwrap(x["arguments"][0]).get("id")] = dests(x["arguments"][1:])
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
                    if flow.bare(base).get("nodeType") == "Identifier":
                        things.add(flow.bare(base).get("referencedDeclaration"))
                elif member == "selector":
                    # `C.f.selector`: the function is named to be called by its selector (an encoded call, a fuzz target)
                    t2 = _unwrap(base).get("referencedDeclaration")
                    if t2 in decls and decls[t2]["kind"] == "function":
                        r["encodes"].append(dict({"to": t2, "line": f.line_of(x["src"]), "how": "selector"},
                                                 **({"argKinds": enc_args[x.get("id")]} if x.get("id") in enc_args else {})))
                        if seq is not None and not ctx["expect"]:
                            seq.append(["c", t2])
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
                    if decls[t]["kind"] in ("error", "event"):
                        note_name(t)
            elif nt == "Identifier":
                t = x.get("referencedDeclaration")
                if t is not None:
                    uses[t] = uses.get(t, 0) + 1
                if t in decls:
                    add_ref(f, x["src"], t)
                    k = decls[t]["kind"]
                    if k in ("error", "event"):
                        note_name(t)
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
                write_to(x.get("leftHandSide", {}), x, sets=True, clear=x.get("operator") == "=" and _zero(x.get("rightHandSide")))
                if as_param(x.get("rightHandSide")) is not None and (x.get("operator") != "=" or place(_unwrap(x.get("leftHandSide", {})))):
                    sized.add(as_param(x["rightHandSide"]))  # added to something, or stored as it is
                if in_src and x.get("operator") == "=" and is_sender(x.get("rightHandSide") or {}):
                    lh = _unwrap(x.get("leftHandSide", {}))
                    at = place(lh)
                    for d_ in ([lh.get("referencedDeclaration")] if lh.get("nodeType") == "Identifier" else []) + \
                            ([at["decl"], at["part"]] if at else []):
                        if d_ is not None:
                            from_caller.setdefault(d_, set()).add(n["id"])
                cut, by = stored(x.get("leftHandSide", {})), _unwrap(x.get("rightHandSide", {}))
                if cut and (x.get("operator") == "-=" or (by.get("nodeType") == "BinaryOperation" and by.get("operator") == "-"
                                                          and (stored(by.get("leftExpression")) or (0,))[0] == cut[0])):
                    lowered.setdefault(cut[0], f.span(x["src"])[0])
                lhs, rhs = _unwrap(x.get("leftHandSide", {})), _unwrap(x.get("rightHandSide", {}))
                while rhs.get("nodeType") == "FunctionCall" and rhs.get("kind") == "typeConversion" and rhs.get("arguments"):
                    rhs = _unwrap(rhs["arguments"][0])
                lv = variables.get(lhs.get("referencedDeclaration")) if lhs.get("nodeType") == "Identifier" else None
                if rhs.get("nodeType") == "Identifier" and rhs.get("referencedDeclaration") in param_ids:
                    if lv and lv["state"]:
                        fact("assignParam", x, what=lv["name"], type=_clean_type(lv["type"]))
                    elif lhs.get("nodeType") == "MemberAccess":
                        # the same through a pointer (`s.chair = next`): the place is named as every function names it
                        at_l = place(lhs)
                        if at_l and not at_l["transient"]:
                            fact("assignParam", x, what=at_l["name"], type=_clean_type(_type(lhs)))
            elif nt == "UnaryOperation" and x.get("operator") in ("++", "--", "delete"):
                write_to(x.get("subExpression", {}), x, clear=x.get("operator") == "delete")
            elif nt == "BinaryOperation":
                op = x.get("operator")
                l, rr = _unwrap(x.get("leftExpression", {})), _unwrap(x.get("rightExpression", {}))
                if op in ("+", "-", "*", "/", "%", "**", "<", "<=", ">", ">="):
                    sized.update(i for i in (as_param(l), as_param(rr)) if i is not None)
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
                                 _of=other_side(b), **({"own": True} if own_side(b) or names_itself(x, b) else held_by(b)),
                                 **({"names": surely(x, b)} if surely(x, b) is not None else {}),
                                 **({"why": not_followed(x, b, other)} if not_followed(x, b, other) else {}),
                                 **({"handed": op} if x.get("id") not in refuses and x.get("id") not in lets_go else {}))
                            break
                    else:
                        # an address this function was given, compared: a guard for the callers that pass the caller
                        for a, b in ((l, rr), (rr, l)):
                            ab = flow.bare(a)
                            if ab.get("nodeType") == "Identifier" and ab.get("referencedDeclaration") in param_at \
                                    and (variables.get(ab["referencedDeclaration"]) or {}).get("type") in flow.ADDRESS:
                                other = f.slice(b.get("src", "0:0:0"))[:60]
                                ov = variables.get(b.get("referencedDeclaration")) if b.get("nodeType") == "Identifier" else None
                                fact("cmpArg", x, param=param_at[ab["referencedDeclaration"]], to=other,
                                     state=bool(ov and (ov["state"] or ov["const"])), role=names_role(x, b, other),
                                     _of=other_side(b), **({"own": True} if own_side(b) else held_by(b)),
                                     **({"handed": op} if x.get("id") not in refuses and x.get("id") not in lets_go else {}))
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
            elif nt == "IndexAccess":
                if as_param(x.get("indexExpression")) is not None:
                    key_args.add(as_param(x["indexExpression"]))
                mb = _unwrap(x.get("baseExpression") or {})
                if mb.get("nodeType") == "Identifier" and (variables.get(mb.get("referencedDeclaration")) or {}).get("state") \
                        and _type(mb).startswith("mapping(address") and x.get("indexExpression"):
                    map_keys.setdefault(mb["referencedDeclaration"], []).append(stands_for(x["indexExpression"]))
            elif nt == "EmitStatement":
                t = x.get("eventCall", {}).get("expression", {}).get("referencedDeclaration")
                if t is not None:
                    told = [stands_for(a) for a in x.get("eventCall", {}).get("arguments", []) if _type(a) in flow.ADDRESS]
                    r["emits"].append({"to": t, "line": f.line_of(x["src"]), "_told": told})
            elif nt == "RevertStatement":
                t = x.get("errorCall", {}).get("expression", {}).get("referencedDeclaration")
                if t is not None:
                    r["reverts"].append({"to": t, "line": f.line_of(x["src"])})
            elif nt == "InlineAssembly":
                ops = yul(x.get("AST", {}))
                fact("asm", x, ops=sorted(o for o in ops if o != "gas!"))
                for op_y, tv, txt_y, ln_y in yul_targets(x):
                    q = fact("lowcall", x, op="assembly " + op_y, to=txt_y, checked=None, inLoop=bool(ctx["loop"]), target=tv[0], why=tv[1],
                             **({"lib": tv[2]} if tv[2] and tv[0] == "fixed" else {"atName": tv[2]} if tv[2] else {}))
                    if ln_y:
                        q["line"] = ln_y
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
                        note_call(x)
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
                    gives = passes(t, x.get("arguments") or [], [], None)
                    r["calls"].append(dict({"to": t, "kind": "modifier", "line": f.line_of(x["src"])}, **({"pass": gives} if gives else {}),
                                           **entries_of(t, x.get("arguments") or [], [], None)))
            elif nt in ("ForStatement", "WhileStatement", "DoWhileStatement"):
                cond = x.get("condition") or {}
                grows = None
                stack = [cond]
                while stack:
                    c = stack.pop()
                    if isinstance(c, dict):
                        if c.get("nodeType") == "MemberAccess" and c.get("memberName") == "length":
                            vid, name, _ = storage_base(c.get("expression", {}))
                            if name is not None:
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
                if key is None and seq is not None:
                    if nt == "FunctionCall":
                        ex = node.get("expression") or {}
                        called = ex.get("memberName") or ex.get("name") or ""
                        key = "expect" if EXPECTS.search(called) else "check" if CHECKS.search(called) else None
                    elif nt == "EmitStatement":
                        key = "expect"
                    elif nt == "BinaryOperation" and node.get("operator") in ("==", "!="):
                        key = "check"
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
                            if seq is not None and nt == "IfStatement" and k in ("trueBody", "falseBody"):
                                seq.append(["e"])
                if key:
                    ctx[key] -= 1
            elif isinstance(node, list):
                for v in node:
                    walk(v, parent)

        walk(n.get("body") or {}, None)
        for cond, when in conds:
            gate_atoms(cond, when)
            list_atoms(cond, when, False)
        for e_ in handed_back:
            list_atoms(e_, False, True)
        for m_ in n.get("modifiers", []):
            walk(m_, None)
        walk(n.get("parameters") or {}, None)
        walk(n.get("returnParameters") or {}, None)
        if seq is not None:
            r["_seq"] = seq
        r["keyed"], r["sized"] = sorted(key_args - sized), sorted(sized)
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
        if name == "test" and compiler.IDLE_TEST.search(strip_comments(code)):
            idle.add(n["id"])
        mods_of[n["id"]] = [m_.get("modifierName", {}).get("referencedDeclaration") for m_ in n.get("modifiers", [])
                            if decls.get(m_.get("modifierName", {}).get("referencedDeclaration"), {}).get("kind") == "modifier"]
        return {
            "id": n["id"], "key": f"{cname}.{name}({','.join(ptypes)})", "short": f"{cname}.{name}",
            "contract": cname, "contractKind": ckind, "file": f.path, "where": where(f.path),
            "line": start_line, "endLine": end_line, "docLine": doc_line, "kind": fkind, "name": name,
            "visibility": n.get("visibility", ""), "mutability": n.get("stateMutability", ""),
            "virtual": bool(n.get("virtual")),
            # the functions (or modifiers) of base contracts this one replaces: a call written against one of them runs this one
            "overrides": list(n.get("baseFunctions") or n.get("baseModifiers") or []),
            "modifiers": [m_.get("modifierName", {}).get("name", "") for m_ in n.get("modifiers", [])
                          if decls.get(m_.get("modifierName", {}).get("referencedDeclaration"), {}).get("kind") == "modifier"],
            "params": [[_clean_type(_type(p)), p.get("name", "")] for p in plist],
            "returns": [[_clean_type(_type(p)), p.get("name", "")] for p in rlist],
            "selector": n.get("functionSelector", ""), "implemented": n.get("implemented", True),
            "doc": doc, "natspec": natspec(doc),
            "hash": hashlib.sha1(strip_comments(code).encode()).hexdigest()[:12],
            "calls": [], "emits": [], "reverts": [], "reads": [], "writes": [], "asm": [], "lowlevel": [],
            "encodes": [], "targets": [], "consts": [], "named": [], "facts": [], "earns": [], "_order": [], "_sender": False, "_ts": False,
            "_recv": [], "_sigs": [],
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
                            r["facts"] = _lib_facts(n, f, never)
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
            if r["where"] != "test" and isinstance(n.get("body"), dict):
                bodies[n["id"]] = (n, f)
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
        got = set(own_sels.get(k, ())) | getters.get(k, set())
        for base in c.get("linear", []):
            got |= own_sels.get(by_cid.get(base, ""), set()) | getters.get(by_cid.get(base, ""), set())
        all_sels[k] = got
    asks_it = {}                    # an interface -> the contracts whose code calls something through it
    for r in functions.values():
        for c in r["calls"]:
            if c["kind"] == "external" and c.get("to") in functions:
                asks_it.setdefault(functions[c["to"]]["contract"], set()).add(r["contract"])
    line_of = lambda k: {k} | {by_cid.get(b) for b in contracts.get(k, {}).get("linear", [])}
    for fid_, r in functions.items():
        if r["selector"] and (r["contractKind"] == "interface" or not r["implemented"]):
            cands = [c for c in by_sel.get(r["selector"], []) if functions[c]["contract"] != r["contract"]]
            # a contract that inherits the interface implements it; when none does, one that answers every function of it
            mine = contracts.get(r["contract"], {}).get("id")
            heirs = [c for c in cands if mine in contracts[functions[c]["contract"]].get("linear", [])]
            if not heirs:
                need, asks = own_sels.get(r["contract"], set()), asks_it.get(r["contract"], set())
                # a contract that asks through the interface is not the one that answers it: `price()` of a contract that reads
                # `feed.price()` has the same name by accident, and the feed is somebody else's
                heirs = [c for c in cands if need <= all_sels.get(functions[c]["contract"], set())
                         and not any(functions[c]["contract"] in line_of(a) or a in line_of(functions[c]["contract"]) for a in asks)]
            if heirs:
                impls[fid_] = heirs
                r["implementedBy"] = heirs

    # ── calls named by something else than the function: a plain payment, a signature in text, a cast of a contract ──
    def lineage(cname):
        return [cname] + [b for b in contracts.get(cname, {}).get("linearNames", []) if b]

    def answering(cname, sel):
        """The function of a contract, its bases included, that answers a selector."""
        return next((i for k in lineage(cname) for i in contracts.get(k, {}).get("functions", [])
                     if functions[i]["selector"] == sel and functions[i]["implemented"]), None)

    def special(cname, kind):
        """A contract's `receive` or `fallback`, its own or a base's."""
        return next((i for k in lineage(cname) for i in contracts.get(k, {}).get("functions", []) if functions[i]["kind"] == kind), None)

    by_sel4 = {}
    for fid_, r in functions.items():
        if r["selector"] and r["where"] == "src" and r["implemented"] and r["contractKind"] in ("contract", "library"):
            by_sel4.setdefault(r["selector"], []).append(fid_)
    for r in functions.values():
        placed = set()
        for under, what, ln in r.pop("_recv", []):
            if contracts.get(under, {}).get("kind") != "contract":
                continue
            if what == "":
                t, how_ = special(under, "receive") or special(under, "fallback"), "a plain payment"
            else:
                sel = what if isinstance(what, str) else functions.get(what, {}).get("selector", "")
                t, how_ = answering(under, sel), "by its signature" if isinstance(what, str) else "under an interface"
                if isinstance(what, str):
                    placed.add((what, ln))
                if t is None and sel not in all_sels.get(under, ()):
                    # a selector the contract does not declare passes through its fallback
                    t, how_ = special(under, "fallback"), "through the fallback"
            if t is not None and not any(c["to"] == t and c["line"] == ln for c in r["calls"]):
                r["calls"].append({"to": t, "kind": "external", "line": ln, "on": under, "how": how_})
        for sel, ln in r.pop("_sigs", []):
            cands = by_sel4.get(sel, [])
            # a signature written as text names a function when one contract of the project declares it
            if (sel, ln) not in placed and len({functions[c]["contract"] for c in cands}) == 1:
                r["encodes"].append({"to": cands[0], "line": ln, "how": "signature"})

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

    # An edge is one of three things, and a walk treats each its own way:
    #   back    the contract calls itself again with the calldata it was given (`@callers-of:…`, or `"returnsTo":
    #           "caller"`): it returns into the function that was called, and into no other. A walk never follows it.
    #   route   a fallback, or a function that runs whatever its data names (`@external-of:…`): one call reaches the one
    #           function it names. Only the walk of the routing function itself follows it.
    #   plain   everything else. When an outside function leads to callbacks in several contracts of the project, a call
    #           made by one of those contracts comes back to that contract's callback.
    runtime, routed = [], {}
    rt = project._read_json(os.path.join(project.root, ".forkproof", "runtime-edges.json")) or {}
    for e in rt.get("edges", []):
        a = resolve(e.get("from", ""))
        named = e["to"] if isinstance(e.get("to"), list) else [e.get("to", "")]
        ends_ = []
        for n_ in named:
            how_ = "back" if e.get("returnsTo") == "caller" or n_.strip().startswith("@callers-of:") else \
                "route" if n_.strip().startswith("@external-of:") else ""
            ends_ += [(resolve(t), t, how_) for t in (fan(n_) or [n_])]
        plain = [b for b, _, how_ in ends_ if b is not None and not how_]
        if a is not None and len(plain) > 1 and any(q["k"] == "lowcall" and q.get("replay") for q in functions[a]["facts"]):
            # written name by name, and the source calls its own contract with data it did not build: the same thing
            ends_ = [(b, t, how_ or "back") for b, t, how_ in ends_]
            plain = []
        outside = a is not None and (functions[a]["contractKind"] == "interface" or not functions[a]["implemented"] or functions[a]["where"] == "lib")
        group = sorted({functions[b]["contract"] for b in plain}) if outside else []
        for b, t, how_ in ends_:
            ok = a is not None and b is not None
            runtime.append(dict({"from": a, "to": b, "fromRef": e.get("from"), "toRef": t, "why": e.get("why", ""), "ok": ok},
                                **({"returnsTo": "caller"} if how_ == "back" else {})))
            if ok:
                call = {"to": b, "kind": "runtime", "line": None, "why": e.get("why", "")}
                if how_:
                    call[how_] = True
                elif len(group) > 1:
                    call["group"] = group
                functions[a]["calls"].append(call)
                if how_ == "back":
                    functions[a]["replays"] = True
                elif how_ == "route" and functions[a]["kind"] in ("fallback", "receive"):
                    routed.setdefault(b, []).append(a)

    # A fallback that hands the call on, by a `delegatecall`, to a library or a contract of the project whose address is fixed
    # in the code: one call reaches the one function of it that the call's data names. The code shows this edge itself;
    # a hand-written edge that says the same is kept as it is.
    for a, r in list(functions.items()):
        if r["kind"] != "fallback" or r["where"] != "src":
            continue
        for q in r["facts"]:
            if q["k"] == "lowcall" and "delegatecall" in q.get("op", "") and q.get("target") == "fixed" and q.get("lib") in contracts:
                for t in fan("@external-of:" + q["lib"]):
                    b_ = resolve(t)
                    if b_ is not None and not any(c["to"] == b_ and c["kind"] == "runtime" for c in r["calls"]):
                        r["calls"].append({"to": b_, "kind": "runtime", "line": q["line"], "route": True, "origin": "code",
                                           "why": f"Line {q['line']} hands every call this contract does not declare itself to the code of `{q['lib']}`, by a `delegatecall` to an address fixed in the code."})
                        routed.setdefault(b_, []).append(a)
    # ── the calls the tests were seen making, which no source line shows: .forkproof/seen-edges.json (seen.py) ──
    # They stand beside the hand-written ones, each with the test that showed it. A call between two functions of the
    # project is the call it was (to another contract, or of the contract to itself); a call back from outside, and one a
    # fallback passes on, are what the hand-written file calls them. None of them says who may call a function
    for e in seen.edges(project):
        a, b = resolve(e["from"]), resolve(e["to"])
        fresh = a is not None and b is not None and functions[a]["hash"] == e["fromHash"] and functions[b]["hash"] == e["toHash"]
        row = {"from": a, "to": b, "fromRef": e["from"], "toRef": e["to"], "why": e["why"], "ok": fresh, "origin": "run", "test": e["test"]}
        if e["how"] == "back":
            row["returnsTo"] = "caller"
        runtime.append(row)
        if not fresh or any(c["to"] == b and (c["kind"] == "runtime" or e["how"] == "call") for c in functions[a]["calls"]):
            row["old"] = not fresh                      # one of its two functions changed since, or the file written by hand has it
            continue
        inside = functions[a]["contract"] == functions[b]["contract"] or functions[b]["contract"] in contracts.get(functions[a]["contract"], {}).get("linearNames", ())
        call = {"to": b, "kind": ("self-external" if inside else "external") if e["how"] == "call" else "runtime", "line": None, "why": e["why"], "seen": e["test"]}
        if e["how"] == "call" and not inside:
            call["on"] = functions[b]["contract"]
        elif e["how"] in ("back", "route"):
            call[e["how"]] = True
            if e["how"] == "back":
                functions[a]["replays"] = True
            elif functions[a]["kind"] in ("fallback", "receive"):
                routed.setdefault(b, []).append(a)
        functions[a]["calls"].append(call)

    # ── reverse edges ──
    for r in functions.values():
        r["calledBy"] = []
    for fid_, r in functions.items():
        for c in r["calls"]:
            for tt in [c["to"]] + impls.get(c["to"], []):
                # a contract that calls an interface it happens to answer itself is not calling itself
                if tt in functions and not (tt != c["to"] and functions[tt]["contract"] == r["contract"]):
                    functions[tt]["calledBy"].append(dict({"from": fid_, "kind": c["kind"] if tt == c["to"] else "via interface", "line": c["line"]}, **({"seen": c["seen"]} if "seen" in c else {})))
        for e in r["encodes"]:
            for tt in [e["to"]] + impls.get(e["to"], []):
                if tt in functions and not (tt != e["to"] and functions[tt]["contract"] == r["contract"]):
                    functions[tt]["calledBy"].append({"from": fid_, "kind": "named by its selector" if e.get("how") == "selector" else "encoded call", "line": e["line"]})

    # ── what a function reaches inside its own compiled code (not across an external call) ──
    inner = {"internal", "free", "library", "inherited", "modifier", "runtime", "self-external"}

    def home(x):
        """The contract a function's code runs in when it is called from outside. A library's code and a free function run
        in the contract that called them."""
        return functions[x]["contract"] if functions[x]["contractKind"] == "contract" else ""

    # a contract that is created as it is, and that no other contract of the project inherits: a call inside it runs its own code
    # and its bases', and never what a sister contract with the same base writes in its place
    alone = {n: {n} | set(c.get("linearNames") or ()) for n, c in contracts.items() if c["kind"] == "contract" and c["where"] == "src" and not c.get("abstract")
             and not any(o["where"] != "test" and m != n and n in (o.get("linearNames") or ()) for m, o in contracts.items())}

    over = whole.replaced(functions)

    def runs_in(ctx, cname):
        return bool(ctx) and (ctx == cname or cname in contracts.get(ctx, {}).get("linearNames", ()))

    def closure(fid_, kinds, follow_impl=False, limit=4000, ours=False, steps=None):
        """Every function a walk from `fid_` reaches over the calls of these kinds. The walk knows which contract's code
        is running and which contract called it, so that a callback returns to the contract that asked for it. With
        `ours`, a call that leaves the contract is followed only into the project's own contracts. `steps` keeps what follows
        each state, for walks with the same rules while no call changes: thousands of tests pass through the same code."""
        out, seen, steps = set(), set(), {} if steps is None else steps
        stack = [(fid_, home(fid_) if fid_ in functions else "", "")]
        while stack and len(out) < limit:
            st = stack.pop()
            if st in seen or st[0] not in functions:
                continue
            seen.add(st)
            out.add(st[0])
            key = (st, st[0] == fid_)
            if key not in steps:
                # the last of two equal states is the one that is walked, so the first need not be there
                steps[key] = list(dict.fromkeys(reversed(follows(st, st[0] == fid_, kinds, follow_impl, ours))))[::-1]
            stack.extend(steps[key])
        return out

    def follows(st, begins, kinds, follow_impl, ours):
        """The states a walk goes to from one, in the order they are written."""
        (x, ctx, prev), stack = st, []
        for c in functions[x]["calls"]:
            k, t = c["kind"], c["to"]
            if k not in kinds or t not in functions or c.get("back") or (c.get("route") and not begins):
                continue
            if k == "runtime":
                g = c.get("group")
                if g and any(runs_in(ctx, q) for q in g) and not runs_in(ctx, functions[t]["contract"]):
                    continue
                stack.append((t, home(t) or ctx, ""))
            elif k == "external":
                # an outside contract that calls the project back (a hand-written edge says so) is passed through: what
                # the callback does is done by this call
                if ours and not c.get("own") and not any(cc["kind"] == "runtime" for cc in functions[t]["calls"]):
                    continue
                ft = functions[t]
                if ft["contractKind"] == "contract" and ft["implemented"]:
                    on = c.get("on", "")
                    stack.append((t, on if contracts.get(on, {}).get("kind") == "contract" and runs_in(on, ft["contract"]) else ft["contract"], ctx))
                else:
                    stack.append((t, ctx, prev))        # a function of an interface: the frame is still the caller's
                if follow_impl and (not ours or c.get("own")):
                    them = [i for i in impls.get(t, []) if not ours or functions[i]["where"] == "src"]
                    if c.get("toCaller"):
                        them = [i for i in them if runs_in(prev, functions[i]["contract"])] or them
                    for i in them:
                        stack.append((i, home(i) or ctx, ctx))
                        stack.extend((fb, home(fb), ctx) for fb in routed.get(i, ()))
            elif k == "self-external":
                stack.append((t, ctx, ctx))
            else:
                # in a contract nothing inherits, only its own bodies and its bases' run; in any other, whatever may take the place
                its = [t] + [o for o in over.get(t, ()) if o != x and "test" not in (functions[o]["where"], functions[x]["where"])]
                stack.extend((o, ctx, prev) for o in its if ctx not in alone or functions[o]["contractKind"] != "contract" or functions[o]["contract"] in alone[ctx])
        if follow_impl:
            for e in functions[x]["encodes"]:
                for i in [e["to"]] + impls.get(e["to"], []):
                    if i in functions:
                        stack.append((i, home(i) or ctx, ctx))
        return stack

    # a write after a call that leaves the contract inside another function of the project (`_pay(...)`, `token.push(...)`)
    without = inner - {"modifier", "self-external"}
    near_, wide_, out_ = {}, {}, {}
    leaves = {fid_ for fid_, r in functions.items() if r["where"] != "lib" and r["contractKind"] != "interface"
              and any(functions[x].get("_out") for x in closure(fid_, without, steps=near_))}
    for fid_, r in functions.items():
        order = sorted(r.pop("_order", []), key=lambda q: q[0])
        if not any(q["k"] == "writeAfterCall" for q in r["facts"]):
            via = next(((at, to) for at, what, to, _ in order if what == "call" and to in leaves), None)
            late = next(((field, ln) for at, what, field, ln in order if what == "write" and via and at > via[0]), None)
            if late:
                r["facts"].append({"k": "writeAfterCall", "line": late[1], "what": late[0], "via": functions[via[1]]["short"]})
    for r in functions.values():
        r.pop("_out", None)

    # ── an address the code treats as a contract, followed through the calls that pass it on ──
    things |= set(casts)
    things.discard(None)
    for _ in range(12):
        before = len(things)
        for p_, values in who.args.items():
            refs = {flow.bare(v).get("referencedDeclaration") for v in values if flow.bare(v).get("nodeType") == "Identifier"} - {None}
            if p_ in things:
                things |= refs
            elif refs & things:
                things.add(p_)
        if len(things) == before:
            break
    is_thing = lambda t: t == "thing" or (isinstance(t, tuple) and t[1] in things)
    for r in functions.values():
        for e in r["emits"]:
            told = e.pop("_told", [])
            # an event names an account when one address it carries is not a contract, a token or a pool
            e["account"] = any(not is_thing(t) for t in told)
    for ref, keys in map_keys.items():
        if ref in decls and keys and all(is_thing(k) for k in keys):
            decls[ref]["keyThing"] = True       # every key the code uses is a contract: a list by token, not by account

    # ── the project's own contracts, whatever they are called through ──
    # A contract or a library of `src` is the project's. So is an interface of `src` that a contract of `src` answers (by
    # inheritance, or by its selectors when nothing inherits it), unless every function of it is a token standard's:
    # `IERC20(x)` may be any token, and only the receiver can say whose it is.
    own_types = set()
    for name, c in contracts.items():
        fns_ = [i for k in lineage(name) for i in contracts.get(k, {}).get("functions", [])]
        named_ = [functions[i]["name"] for i in fns_ if functions[i]["kind"] == "function"]
        # a token standard: nothing but a standard's functions, and one of those that move or count the token (or only its
        # name, symbol and decimals). An interface of one function that a standard also has (`tokenURI`) is none
        if c["kind"] in ("interface", "contract") and named_ and all(nm in STANDARD_FNS for nm in named_) \
                and (any(nm in STANDARD_CORE for nm in named_) or all(nm in ("name", "symbol", "decimals") for nm in named_)):
            c["standard"] = True
    for name, c in contracts.items():
        if c["where"] != "src" or c["file"] in based:
            continue
        if c["kind"] in ("contract", "library"):
            own_types.add(name)
        elif c["kind"] == "interface":
            # what it takes from a standard says nothing: a vault of the app answers `deposit` as every vault does
            fns = [i for k in lineage(name) if not contracts.get(k, {}).get("standard") for i in contracts.get(k, {}).get("functions", [])]
            if not c.get("standard") and (any(functions[t]["where"] == "src" for i in fns for t in impls.get(i, []))
                                          or any(k["where"] == "src" and k["file"] not in based and k["kind"] == "contract" and c.get("id") in k.get("linear", []) for k in contracts.values())):
                own_types.add(name)
    for r in functions.values():
        for c in r["calls"]:
            if c["kind"] == "external" and c.get("on") in own_types:
                c["own"] = True
        for q in r["facts"]:
            if q["k"] == "extcall" and q.get("to") in own_types:
                q["ours"] = True
            elif q["k"] == "lowcall" and q.get("at") is not None and casts.get(q["at"], set()) & own_types:
                q["ours"] = True                # a low-level call on an address the code uses as a contract of the project

    def gather(ids):
        ev, er, wr, fk = set(), set(), set(), set()
        for x in ids:
            fx = functions[x]
            ev.update(e["to"] for e in fx["emits"])
            er.update(e["to"] for e in fx["reverts"])
            wr.update(w["field"] for w in fx["writes"])
            fk.update(q["k"] for q in fx["facts"])
        return {"events": sorted(ev), "errors": sorted(er), "writes": sorted(wr), "facts": sorted(fk)}

    for fid_, r in functions.items():
        if r["where"] == "lib" or r["contractKind"] == "interface":
            r["reach"] = {"functions": 0, "events": [], "errors": [], "writes": [], "facts": []}
            continue
        cl = closure(fid_, inner, steps=wide_)
        r["reach"] = dict(gather(cl), functions=len(cl) - 1, ids=sorted(x for x in cl if x != fid_))
        if r["where"] == "src":
            # what it reaches in the project's other contracts, through the calls it makes to them
            far = sorted(x for x in closure(fid_, inner | {"external"}, follow_impl=True, ours=True, steps=out_) - cl
                         if functions[x]["where"] == "src" and functions[x]["contractKind"] != "interface")
            if far:
                r["reach"]["across"] = dict(gather(far), ids=far)

    # ── entry points: who may call, and what guards them ──
    entry = []
    inherited = whole.inherited(contracts, functions, based, stands_in)
    for fid_, r in functions.items():
        r["entry"] = r["where"] == "src" and r["contractKind"] == "contract" and r["implemented"] \
            and r["kind"] not in ("constructor", "modifier") and r["visibility"] in ("external", "public") \
            and (r["file"] not in based or fid_ in inherited)

    def pk(q, name):
        """One key for a place in storage, however a function came to it (`settings.fee`, `$.fee`, `main().settings.fee`)."""
        return q.get("part") or q.get("decl") or q.get(name)

    # what each entry point and each constructor writes; and the entry points that work once: they refuse while a value
    # they write is set, and never clear it (`if (bound != address(0)) revert; bound = to;`)
    wrote, once_of = {}, {}
    for fid_, r in functions.items():
        if not (r["entry"] or (r["kind"] == "constructor" and r["where"] == "src")):
            continue
        ids = [fid_] + r["reach"].get("ids", [])
        writes = {pk(w, "field"): w["field"] for x in ids for w in functions[x]["writes"]}
        for k in writes:
            wrote.setdefault(k, []).append(fid_)
        if r["entry"]:
            held_ = {pk(q, "what") for x in ids for q in functions[x]["facts"] if q["k"] == "gate" and q.get("set") and not q.get("keyed")}
            cleared = {pk(q, "what") for x in ids for q in functions[x]["facts"] if q["k"] == "clear"}
            once_of[fid_] = {k: writes[k] for k in (held_ & set(writes)) - cleared}
            if not once_of[fid_] and any(m_ in ("initializer", "reinitializer") for m_ in r["modifiers"]):
                once_of[fid_] = {"initializer": "initializer"}

    def movers(ref):
        """The entry points that can write a stored address again: no constructor, no step that works once."""
        return [x for x in wrote.get(ref, []) if functions[x]["entry"] and not once_of.get(x)]

    # the contracts this code creates by itself with `new` (`born`): whoever created such a contract is a contract too. One
    # that a deploy script also creates directly was created by the person who ran it, and so was one no code here creates
    by_hand = project.by_hand()

    def creator(ref):
        """Was this place, written once with whoever creates the contract, always written with another contract of the project?"""
        home_ = decls.get(ref, {}).get("contract", "")
        made = [n_ for n_, c_ in contracts.items() if c_["where"] == "src" and c_["kind"] == "contract" and not c_.get("abstract")
                and (n_ == home_ or home_ in c_.get("linearNames", ()))]
        return bool(made) and all(n_ in born and n_ not in by_hand for n_ in made) and not movers(ref) \
            and all(x == "decl" or functions.get(x, {}).get("kind") == "constructor" for x in from_caller.get(ref, ()))

    def guard_kind(of):
        """What a caller is compared with, as one of: `self` (the contract calling itself), `app` (another contract of the
        project), `outside` (a fixed contract that is no part of the project, calling back), `key` (an address somebody
        holds: it can be written again, it is read from a call such as `owner()`, or it was set to whoever deployed),
        `unknown` (an address fixed for good whose holder the code does not say)."""
        if not of:
            return "key"
        how, ref = of.get("how"), of.get("ref")
        if how == "this":
            return "self"
        homes = {"app" if t in own_types else "outside" for t in ([of["t"]] if of.get("t") else []) + sorted(casts.get(ref, ())) if t in contracts}
        if ref is not None and ((variables.get(ref) or {}).get("state") or decls.get(ref, {}).get("kind") == "field"):
            if movers(ref):
                return "key"
            return "app" if "app" in homes else "outside" if "outside" in homes else "app" if ref in from_caller and creator(ref) else "key" if ref in from_caller else "unknown"
        return "app" if "app" in homes else "outside" if "outside" in homes else "key" if how in ("call", "stored") and not of.get("picked") else "unknown"

    # the parameters a function proves equal to the caller, by a comparison that stops everybody else: in its own body, or
    # in a body it hands the parameter to. A later comparison of such a parameter is a comparison of the caller.
    names_of = {fid_: {q["names"] for q in r["facts"] if q["k"] == "cmpSender" and "names" in q} for fid_, r in functions.items()}
    names_of = {k: v for k, v in names_of.items() if v}
    for _ in range(6):
        grew = False
        for fid_, r in functions.items():
            for c in r["calls"]:
                if c["kind"] in inner and c["to"] in names_of:
                    for j_, src in c.get("pass", ()):
                        if src != "c" and j_ in names_of[c["to"]] and src not in names_of.setdefault(fid_, set()):
                            names_of[fid_].add(src)
                            grew = True
        if not grew:
            break

    def guards_of(fid_):
        """The comparisons with the caller, and the stored lists read at the caller, a call of this entry point passes
        through: [the fact, the function it is in, the place of the caller among a list's indexes]. The caller is followed
        as a value: a function that compares an address it was given is a guard only on the paths that give it the caller."""
        found, seen, stack = [], set(), [(fid_, frozenset(), None, frozenset(), frozenset())]
        while stack and len(seen) < 8000:
            st = stack.pop()
            x, held, refuses_on, one, mine = st
            if st in seen or x not in functions:
                continue
            seen.add(st)
            fx = functions[x]
            held = held | frozenset(names_of.get(x, ()))
            # on this path: `one`, the parameters that hold a value which is the same at every call; `mine`, those that hold the
            # holder of an entry. A comparison with such a holder is no key
            def holds(q, one=one, mine=mine):
                if q.get("own"):
                    return q
                if q.get("holds") in mine or "needs" in q and not one & set(q["needs"]):
                    return {**q, "own": True}
                if (q.get("_of") or {}).get("picked") and set(q.get("needs") or ()) and set(q["needs"]) <= one:
                    return {**q, "_of": {k_: v_ for k_, v_ in q["_of"].items() if k_ != "picked"}}     # here it is one fixed entry: one address
                return q
            for q in fx["facts"]:
                if q["k"] == "cmpList" and q.get("role", True):
                    at = next((i for i, a in enumerate(q["at"]) if a["k"] == "c" or (a["k"] == "p" and a["n"] in held)), None)
                    # a yes or no the function hands back names the listed people only when whoever asked goes on with a yes
                    lets = q.get("handed", "==") == "=="
                    if at is not None and ("handed" not in q or (lets if refuses_on is None else refuses_on != lets)):
                        found.append(({**q, "at": [holds(a) for a in q["at"]]}, fx, at))
                elif (q["k"] == "cmpSender" or (q["k"] == "cmpArg" and q["param"] in held)) and q.get("role", True):
                    # a comparison the function hands back (`return who == blocked`): when the function that asked refuses
                    # on the answer "equal", it shuts that one address out and names nobody who may call
                    if "handed" in q and refuses_on is not None and refuses_on == (q["handed"] == "=="):
                        continue
                    found.append((holds(q), fx, None))
            for c in fx["calls"]:
                if c["kind"] in inner and not c.get("back") and not (c.get("route") and x != fid_) and "seen" not in c:
                    # a contract that calls itself is the caller there, and so is whoever a runtime edge stands for
                    plain = c["kind"] not in ("self-external", "runtime")
                    on = c.get("pass", ())
                    stack.append((c["to"], frozenset(i for i, src in on if plain and (src == "c" or src in held)), c.get("refuses"),
                                  frozenset(c.get("one", ())) | frozenset(i for i, src in on if src in one),
                                  frozenset(i for i, ps in c.get("mine", ()) if not one & set(ps)) | frozenset(i for i, src in on if src in mine)))
        return found

    def audience(g):
        """Who may call, in one word (the same reading as `depend.audience_of`)."""
        kinds = [b.get("kind", "key") for b in g.get("by", [])]
        if g.get("modifiers") or "key" in kinds:
            return "key"
        return next((k for k in ("unknown", "outside", "app", "self") if k in kinds), "own" if g.get("own") else "anyone")

    # ── a stored list read at the caller: who can put somebody on it ──
    # every function that can run a body, by the entry points and the constructors that reach it
    reached_by = {}
    for fid_, r in functions.items():
        if r["where"] == "src" and (r["entry"] or r["kind"] == "constructor"):
            for x in [fid_] + r["reach"].get("ids", []):
                reached_by.setdefault(x, []).append(fid_)
    # storage a contract's own code writes in assembly, at a slot this reader does not name: by the contracts it runs in
    raw_writers = {}
    for fid_, r in functions.items():
        if r["where"] == "src" and any(w["field"] == "assembly sstore" for w in r["writes"]):
            for e in reached_by.get(fid_, []):
                raw_writers.setdefault(functions[e]["contract"], (r["short"], r["file"], next(w["line"] for w in r["writes"] if w["field"] == "assembly sstore")))
    aud_now = {}                # an entry point -> who may call it, as the round before read it

    def list_verdict(q, at):
        """Who the people on a list are, from every place the project's code writes a row of it. One of:
          open     anybody can put itself on it: it names nobody
          own      a row is written under the writer's own name (`granted[msg.sender][who]`), by anybody: the list holds the
                   people an account let in itself, and the read names that account
          key      a key can write a row for somebody else: the list is a role that key hands out
          unknown  not decided, with the line that could not be followed
        A list whose writer is itself let in through a list starts as a key's and is read again once that list is judged."""
        key = tuple(q["list"])
        root, members = key[0], key[1:]
        v = variables.get(root) or {}
        home_ = (decls.get(root) or {}).get("contract", "")
        sites = [w for w in list_writes.get(root, []) if w["key"] is None or w["key"][1:len(members) + 1] == members[:len(w["key"]) - 1]]
        for w in list_writes.get(None, []):
            # a write through a pointer this reader could not trace to one variable: it may be a row of this list
            if (w.get("member") in members and ("struct " + str(w.get("struct"))) in v.get("type", "")) or (w.get("type") and w["type"] in v.get("type", "")):
                sites.append(w)
        line = lambda w: f"line {w['line']} of `{functions[w['fn']]['file']}`"
        stuck = lambda why, w=None: {"is": "unknown", "why": why, **({"file": functions[w["fn"]]["file"], "line": w["line"]} if w else {})}
        for c_, (short_, file_, ln_) in raw_writers.items():
            if c_ == home_ or home_ in contracts.get(c_, {}).get("linearNames", ()) or c_ in contracts.get(home_, {}).get("linearNames", ()):
                return {"is": "unknown", "why": f"`{short_}` stores in assembly ({'line ' + str(ln_)} of `{file_}`), in the contract that keeps `{q['to']}`: "
                        "whether it writes a row of the list is not followed", "file": file_, "line": ln_}
        if not sites:
            return stuck(f"no code this reader holds writes a row of `{q['to']}`: who is on it is not in the code it follows")
        worst, grant, fillers, fixed = "open", None, [], None
        for w in sites:
            if w["key"] is None or w["idx"] is None or len(w["idx"]) != len(q["at"]):
                return stuck(f"`{functions[w['fn']]['short']}` writes `{q['to']}` in a way this reader does not place in one row ({line(w)})", w)
            mine = w["idx"][at] == "c"
            under = [g for g, k in enumerate(w["idx"]) if g != at and k in ("c", "s")]
            for e in reached_by.get(w["fn"], []):
                fe = functions[e]
                if fe["kind"] == "constructor":
                    fixed = fixed or w
                    continue
                a = aud_now.get(e, "key")
                if a in ("key", "unknown"):
                    worst = "key"
                    fillers.append(fe["short"])
                elif a not in ("anyone", "own"):
                    return stuck(f"`{fe['short']}`, which only another contract calls, writes a row of `{q['to']}` ({line(w)}): who that row lets in is not followed", w)
                elif mine:
                    continue                        # anybody puts itself on the list
                elif under:
                    if grant is not None and grant != under[0]:
                        return stuck(f"`{q['to']}` is written under two different names ({line(w)})", w)
                    grant = under[0]
                else:
                    return stuck(f"`{fe['short']}`, which anybody may call, writes a row of `{q['to']}` for an address that is not the caller's "
                                 f"({line(w)}): what it asks before it does is not followed", w)
        if worst == "key":
            return {"is": "key", "by": sorted(set(fillers))[:4]}
        if fixed is not None and grant is None:
            return stuck(f"`{q['to']}` is filled when the contract is deployed ({line(fixed)}), and the code does not say who is on it", fixed)
        if grant is None:
            return {"is": "open"}
        g = q["at"][grant]
        if g["k"] == "c" or g.get("own"):
            return {"is": "own", "to": f"{q['to']}[{g.get('text', 'msg.sender')}]"}
        # the people one fixed address let in: that address is who is named
        return {"is": "of", "of": g.get("_of"), "to": f"{q['to']}[{g.get('text', '')}]"}

    def unnamed(mid):
        """The proof that a modifier named like a role names nobody: its body and every body it runs are the project's own,
        read whole, and none of them reads who calls, compares an address it was given, reads a list at one, or calls
        another contract. {"name", "file", "line"} of the modifier, or None."""
        m = functions.get(mid)
        if not m or m["kind"] != "modifier" or m["where"] != "src" or not m["implemented"]:
            return None
        for x in closure(mid, inner):
            fx = functions[x]
            if fx["where"] != "src" or not fx["implemented"]:
                return None                         # a body this reader does not hold
            if any(c["kind"] not in inner for c in fx["calls"]):
                return None                         # a call that leaves the contract: what it answers is not read
            for q in fx["facts"]:
                if q["k"] in ("sender", "origin", "cmpSender", "cmpArg", "cmpList", "originAuth", "originIsSender") or q["k"] in OUT_FACTS \
                        or (q["k"] == "asm" and {"caller", "origin", "call", "staticcall", "delegatecall", "callcode"} & set(q.get("ops", ()))):
                    return None
        return {"name": m["name"], "file": m["file"], "line": m["line"]}

    found_of = {fid_: guards_of(fid_) for fid_, r in functions.items() if r["entry"]}

    def read_guard(fid_, r):
        guards, mods, named, quiet = [], [], set(), []
        for q, fx, at in found_of[fid_]:
            of_ = q.get("_of") or {}
            if q["k"] == "cmpList":
                v = list_verdict(q, at)
                if v["is"] == "open":
                    if fx["kind"] == "modifier":
                        named.add(fx["name"])
                    continue
                if v["is"] == "of":
                    of_ = v["of"] or {}
                    g = {"to": v["to"], "in": fx["short"], "line": q["line"], "state": True, "own": False, "kind": guard_kind(v["of"]), "list": q["to"]}
                    if of_.get("ref") is not None and movers(of_["ref"]):
                        g["moved"] = True
                else:
                    g = {"to": v.get("to") or q["to"], "in": fx["short"], "line": q["line"], "state": True, "own": v["is"] == "own",
                         "kind": "key" if v["is"] in ("key", "own") else "unknown", "list": q["to"]}
                    if v.get("by"):
                        g["filled"] = v["by"]
                    if v.get("why"):
                        g["why"] = v["why"]
                guards.append(g)
                if fx["kind"] == "modifier":
                    named.add(fx["name"])
                continue
            # a key is named by the place it is stored at (`Seats.chair`), never by the local variable one function read it
            # into: two functions that call two different keys `who` have two keys, and one key read as `s.chair` and as
            # `$.chair` is one
            g = {"to": of_.get("name") or q["to"], "in": fx["short"], "line": q["line"], "state": q.get("state", False),
                 "own": q.get("own", False), "kind": guard_kind(q.get("_of"))}
            if of_.get("name"):
                g["place"] = True
                if g["to"] != q["to"]:
                    g["text"] = q["to"]
            if of_.get("ref") is not None and movers(of_["ref"]):
                g["moved"] = True     # an entry point that can be used again writes it: it can be handed over
            if q.get("why") and g["kind"] == "unknown":
                g["why"] = q["why"]
            guards.append(g)
            if fx["kind"] == "modifier":
                named.add(fx["name"])
        for m_, mid in zip(r["modifiers"], mods_of.get(fid_, []) + [None] * len(r["modifiers"])):
            # a modifier whose own comparison was read is already named by who it compares with: one role, one name
            if ACCESS_MOD.match(m_) and m_ not in named:
                # and one that never looks at who calls names nobody, whatever it is called (`onlyWhenUnlocked`)
                proof = unnamed(mid)
                if proof:
                    quiet.append(proof)
                else:
                    mods.append(m_)
        seen_g, uniq = {}, []
        for g in sorted(guards, key=lambda g: g["own"]):          # a key on one path is a key, whoever it is on another
            if g["to"] not in seen_g:
                seen_g[g["to"]] = g
                uniq.append(g)
        # the person an entry belongs to is no role: everybody may call, each for what is theirs
        own = [g["to"] for g in uniq if g["own"]]
        by = [{k: v for k, v in g.items() if k != "own"} for g in uniq if not g["own"]]
        guard = {"open": not by and not mods, "by": by, "modifiers": mods}
        if own:
            guard["own"] = own
        if quiet:
            guard["unnamed"] = quiet
        if once_of.get(fid_):
            guard["once"] = sorted(once_of[fid_].values())
        return guard

    # a list is judged from who may call its writers, and a writer may itself be let in through a list: read until
    # nothing changes. Every list starts as a key's, so a round can only find fewer keys, never one that is not there.
    for _ in range(5):
        for fid_, r in functions.items():
            if r["entry"]:
                r["guard"] = read_guard(fid_, r)
        was, aud_now = aud_now, {fid_: audience(r["guard"]) for fid_, r in functions.items() if r["entry"]}
        if was == aud_now:
            break
    for fid_, r in functions.items():
        if r["entry"]:
            r["mutating"] = r["mutability"] not in ("view", "pure")
            if r["mutating"]:
                entry.append(fid_)
    for r in functions.values():
        for q in r["facts"]:
            for a in q.get("at", ()) if q["k"] == "cmpList" else ():
                if "_of" in a:
                    a["kind"] = guard_kind(a.pop("_of"))
    for r in functions.values():
        for q in r["facts"]:
            if "_of" in q:
                q["kind"] = guard_kind(q.pop("_of"))

    # ── an entry point that is not declared `view` and only reads: the proof, or the one step that could not be followed ──
    effects.only_reads(functions, contracts, impls, entry)

    # ── a mark ("this market was opened") that an entry point only ever writes where it already stands ──
    for x, marks in samekey.run({**mod_nodes, **fn_nodes}, functions, contracts, decls, variables).items():
        functions[x]["keeps"] = marks

    # ── where each stored value goes: who writes it, within which limits, and every place that reads it ──
    # the bodies followed: the project's own, and those its contracts inherit from a folder of libraries (a base contract's
    # code runs as the contract's own); a library's functions and another protocol's contracts stay closed
    taken = {decls[i]["name"] for c in contracts.values() if c.get("where") == "src" for i in c.get("linear") or [] if i in decls}
    bodies = {i: b for i, b in bodies.items() if functions[i]["where"] == "src"
              or (functions[i]["contract"] in taken and functions[i]["contractKind"] != "library")}
    checked = lambda path: _checks_arithmetic(project.solc_version, (file_meta.get(path) or {}).get("pragma", ""))
    try:
        fw = follow.Follow(functions, variables, decls, bodies, place, who.is_caller, own_entry, impls, MUL_DIV, entry_structs,
                           [sources_ast[p]["ast"] for p in sources_ast if where(p) != "test"], points, who.args, hands_back)
        fw.never, fw.alone = never, alone
        doors = [i for i, r in functions.items() if r.get("entry") and r["where"] == "src" and i in bodies]
        births = [i for i, r in functions.items() if r["kind"] == "constructor" and r["where"] == "src" and i in bodies]
        followed = fw.finish(doors, births, lambda i: depend.audience_of(functions[i].get("guard") or {}))
        # ── a payment only a key can make, taken out of one counter: it sends no more than that counts ──
        sending = {}
        for s_ in followed["sinks"].values():
            for e_ in s_.get("entries") or [] if s_["k"] == "pay" else []:
                if followed["who"].get(e_) in ("key", "unknown"):
                    sending.setdefault(e_, set()).add(s_["fn"])
        for e_, got in purse.run(fn_nodes, functions, decls, variables, sending, checked).items():
            got["line"] = by_path[got["file"]].line_of(got.pop("src"))
            got["name"] = fw.name_of_key(got["key"])
            # the calls that can stand in one contract with this one: a base two contracts share is a counter in each of them
            kin = {n for c in contracts.values() if functions[e_]["contract"] in [c["name"]] + list(c.get("linearNames") or [])
                    for n in [c["name"]] + list(c.get("linearNames") or [])}
            apart = (decls.get(got["key"]) or {}).get("kind") != "field"
            got["writes"] = [dict(w, entries=near) for w in fw.grown(got["key"])
                             for near in [[x for x in w["entries"] if not apart or functions[x]["contract"] in kin]] if near]
            functions[e_]["purse"] = got
    except RecursionError:
        followed = {"ok": False, "values": {}, "sinks": {}, "bases": {}, "names": {}, "lost": [], "who": {}, "writtenBy": {}, "count": {},
                    "why": "the calls of this project nest too deep for this reader"}
    # ── the places the audit checks mark, and which of them the code settles by itself ──
    say.say("which marked places the code settles by itself")
    settled.run(noted, [(sources_ast[f.path]["ast"], f, where(f.path)) for f in files.values() if where(f.path) != "test"],
                functions, contracts, checked)

    # ── what an entry point pays, to whom, and what it takes from its caller: read path by path ──
    def money(fid_):
        """Every payment a call of this entry point can make, with whom its receiver stands for on that path, and every
        pull from its caller. A parameter of an inner function is what that path passed (`_pay(treasury)` and
        `_pay(msg.sender)` are two payments). Inside another contract of the project the caller is the contract that
        called. `sure: False` marks a call that hands an address of a user to another protocol under a name that does not
        say whether value moves."""
        pays, takes, seen = {}, {}, set()
        stack = [(fid_, (), False)]
        while stack and len(seen) < 6000:
            st = stack.pop()
            if st in seen or st[0] not in functions:
                continue
            seen.add(st)
            x, env_t, far = st
            env, fx = dict(env_t), functions[x]

            def res(k):
                if k[:1] == "p" and k[1:].isdigit():
                    return env.get(int(k[1:]), "named" if x == fid_ and not far else "unknown")
                return "contract" if far and k == "caller" else k

            def put(to, q, dest_, how, what, sure=True):
                to.setdefault((x, q.get("line"), dest_), dict({"fn": x, "in": fx["short"], "line": q.get("line"), "dest": dest_, "how": how,
                                                              "what": what}, **({} if sure else {"sure": False})))

            def moved(q, fn_, kinds, how, what, outside):
                core = re.sub(r"^safe", "", fn_, flags=re.I).lower()
                near = next((k for k in USER if k in kinds), None)
                if core in ("transferfrom", "batchtransferfrom") and len(kinds) >= 2:
                    if kinds[0] in USER:
                        put(takes, q, kinds[0], how, what)      # from a user: value comes in, whoever receives it
                    else:
                        put(pays, q, kinds[1], how, what)
                elif core in ("burn", "burnfrom"):
                    if kinds and kinds[0] in USER:
                        put(takes, q, kinds[0], how, what)
                elif core in ("transfer", "transfereth", "mint") and kinds:
                    put(pays, q, kinds[0], "coin" if core == "transfereth" else how, what)
                elif outside and PAYS.match(fn_) and kinds:
                    put(pays, q, near or next((k for k in ("unknown", "stored") if k in kinds), kinds[0]), "call", what, sure=bool(near) or "unknown" not in kinds)
                elif outside and near and not QUIET.match(fn_):
                    put(pays, q, near, "call", what, sure=False)

            for q in fx["facts"]:
                k = q["k"]
                if k in ("valuecall", "stipend"):
                    put(pays, q, res(q.get("dest", "unknown")), "coin", f"the coin to {q.get('to') or 'an address'}")
                elif k == "safeerc":
                    moved(q, q.get("fn", ""), [res(a) for a in q.get("argKinds", []) if a], "token", f"{q.get('fn')}()", False)
                elif k == "extcall" and not q.get("view") and not q.get("self") and not q.get("ours"):
                    moved(q, q.get("fn", ""), [res(a) for a in q.get("argKinds", []) if a], "token" if contracts.get(q.get("to"), {}).get("standard") else "call",
                          f"{q.get('toText') or q.get('to')}.{q.get('fn')}()", True)
            for en in fx["encodes"]:
                target = functions.get(en["to"])
                if target and target["mutability"] in ("view", "pure"):
                    continue
                if target and target["contract"] not in own_types and "argKinds" in en:
                    moved(en, target["name"], [res(a) for a in en["argKinds"] if a], "token" if contracts.get(target["contract"], {}).get("standard") else "call",
                          f"{target['contract']}.{target['name']}(), encoded", True)
                elif target and target["contract"] not in own_types and target["name"] == "transfer":
                    put(pays, en, "unknown", "token", f"{target['contract']}.transfer(), encoded")
            for c in fx["calls"]:
                if c.get("back") or (c.get("route") and x != fid_):
                    continue
                nxt = tuple(sorted((i, res(k)) for i, k in c.get("give", ())))
                if c["kind"] in inner:
                    stack.append((c["to"], nxt, far or c["kind"] in ("runtime", "self-external")))
                elif c["kind"] == "external" and c.get("own"):
                    ft = functions.get(c["to"])
                    them = [c["to"]] if ft and ft["contractKind"] == "contract" and ft["implemented"] else []
                    for i in them + [i for i in impls.get(c["to"], []) if functions[i]["where"] == "src"]:
                        stack.append((i, nxt, True))
        order = lambda v: (RANK_OUT.index(v["dest"]) if v["dest"] in RANK_OUT else 9, v["in"], v["line"] or 0)
        return {"pays": sorted(pays.values(), key=order)[:24], "takes": sorted(takes.values(), key=order)[:8]}

    for fid_ in entry:
        got = money(fid_)
        if got["pays"] or got["takes"]:
            functions[fid_]["money"] = {k: v for k, v in got.items() if v}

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
    def stands(u):
        """The functions of the contracts a call written in a test asks for: the function itself, the contract's function
        behind an interface, and the fallback such a call passes through."""
        out = set()
        for v in [u] + impls.get(u, []):
            fv = functions.get(v)
            if fv and fv["where"] == "src" and fv["contractKind"] != "interface":
                out.add(v)
                out.update(routed.get(v, []))
        return frozenset(out)

    wrote = {}

    def written(t, seen=()):
        """What a function of the tests names and calls, in the order it is written, with a helper's own lines in the place
        of the call to it. A run of calls keeps its first and its last: an expectation is about the call after it, a
        check about the call before it."""
        if t in wrote:
            return wrote[t]
        r_, out, placed_at = functions[t], [], {}
        for c in r_["calls"] + r_["encodes"]:
            if c.get("how") and c.get("line") is not None:
                placed_at.setdefault(c["line"], []).append(c["to"])

        def call(s_):
            if len(out) >= 2 and out[-1][0] == "c" and out[-2][0] == "c":
                out[-1] = ("c", s_)
            else:
                out.append(("c", s_))

        for it in r_.get("_seq", ()):
            if it[0] == "n":
                out.append(("n", it[1], it[2]))
            if it[0] not in ("c", "l"):
                continue
            for u in ([it[1]] if it[0] == "c" else placed_at.get(it[1], [])):
                got = stands(u)
                if got:
                    call(got)
                elif functions.get(u, {}).get("where") == "test" and u != t and u not in seen:
                    for sub in written(u, seen + (t,)):
                        if sub[0] == "c":
                            call(sub[1])
                        else:
                            out.append(sub)
        wrote[t] = out
        return out

    walks = {}

    def refused(t, seen=()):
        """(the first call, when nothing before it says whether it is refused; the calls that may land; the calls a refusal is expected
        of; is one still expected at the end, None when nothing here says; the functions walked). An expectation written in one
        branch of an `if` counts inside that branch only: `if (tooMuch) vm.expectRevert();` leaves the call after it open."""
        if t in walks:
            return walks[t]
        first, free, shut, waits, walked = frozenset(), set(), set(), None, {t}
        r_, placed_at = functions[t], {}
        for c in r_["calls"] + r_["encodes"]:
            if c.get("how") and c.get("line") is not None:
                placed_at.setdefault(c["line"], []).append(c["to"])

        def call(got):
            nonlocal first, waits
            if waits is None:
                first = got
            else:
                (shut if waits else free).update(got)
            waits = False

        last = None
        for it in r_.get("_seq", ()):
            if it[0] == "l" and it == last:                 # one call by its text: its name and the call itself are two marks of one line
                continue
            last = it if it[0] in ("c", "l") else last
            if it[0] == "x":
                waits = True
            elif it[0] == "e":
                waits = False if waits else waits
            for u in [it[1]] if it[0] == "c" else placed_at.get(it[1], []) if it[0] == "l" else []:
                got = stands(u)
                if got:
                    call(got)
                elif functions.get(u, {}).get("where") == "test" and u != t and u not in seen:
                    first_, free_, shut_, waits_, walked_ = refused(u, seen + (t,))
                    if first_:
                        call(first_)
                    free |= free_
                    shut |= shut_
                    walked |= walked_
                    waits = waits if waits_ is None else waits_
        walks[t] = first, free, shut, waits, walked
        return walks[t]

    tests, steps_ = [], {}
    reach_kinds = inner | {"external"}
    is_test = lambda r: r["where"] == "test" and r["contractKind"] == "contract" and TEST_FN.match(r["name"]) and r["visibility"] in ("public", "external") and r["id"] not in idle
    run = sum(1 for r in functions.values() if is_test(r))
    say.step("tests", f"{run:,} tests")
    for fid_, r in functions.items():
        if not is_test(r):
            continue
        if len(tests) % 40 == 0:
            say.say(None, len(tests), run)
        cl = closure(fid_, reach_kinds, follow_impl=True, steps=steps_)
        if r["name"].startswith(("invariant", "statefulFuzz")):
            for pressed in _pressed(r["contract"], functions, contracts, closure, inner):
                cl |= closure(pressed, reach_kinds, follow_impl=True, steps=steps_)
        hits = sorted(x for x in cl if functions[x]["where"] == "src" and functions[x]["contractKind"] != "interface")
        notice = r["natspec"]["notice"].split("\n")[0] if r["natspec"]["notice"] else ""
        kind = ("coverage walk" if r["name"].startswith("test_coverage") else "invariant" if r["name"].startswith(("invariant", "statefulFuzz"))
                else "symbolic" if r["name"].startswith(("check_", "prove_")) else "fuzz" if (r["name"].startswith("testFuzz") or r["params"]) else "unit")
        named, direct, open_ = set(r["named"]), set(), set()
        first, free, shut, _waits, walked = refused(fid_)
        for x in cl:
            fx = functions[x]
            if fx["where"] != "test":
                continue
            named.update(fx["named"])
            # what the test's own code calls: the function it asks for, the contract's function behind an interface, and the
            # fallback a call passes through
            for c in fx["calls"] + fx["encodes"]:
                for t in [c["to"]] + impls.get(c["to"], []):
                    (direct if x in walked else open_).update([t] + routed.get(t, []))
        direct |= open_                                     # what a function calls that the walk above did not pass through may land
        calls = sorted(x for x in direct if x in cl and functions[x]["where"] == "src" and functions[x]["contractKind"] != "interface")
        # an error or an event the test expects FROM a call: the call written after an expectation, the call before a check
        fl, expects = written(fid_), {}
        for i, it in enumerate(fl):
            if it[0] != "n":
                continue
            for j in (range(i + 1, len(fl)) if it[2] == "next" else range(i - 1, -1, -1)):
                if fl[j][0] == "c":
                    for s_ in fl[j][1]:
                        if s_ in cl:
                            expects.setdefault(s_, set()).add(it[1])
                    break
        tests.append({"fn": fid_, "id": compiler.id_of(r["name"], notice, project.own_names), "name": r["name"], "kind": kind, "suite": r["contract"],
                      "file": r["file"], "line": r["line"], "notice": notice,
                      "reaches": hits, "calls": calls, "names": sorted(named), "params": len(r["params"]),
                      "expects": {str(k): sorted(v) for k, v in sorted(expects.items())}, "refused": [x for x in calls if x in shut and x not in free and x not in first and x not in open_]})
    for r in functions.values():
        r.pop("_seq", None)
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

    side = sides.read(sources_ast, files, decls, functions, contracts, impls, who, where, lambda body: _compares(body, never), runtime, entry)
    # the files of the libraries are the libraries' again
    for x in [v for v in list(functions.values()) + list(contracts.values()) if v["file"] in based]:
        x["where"], x["base"] = "lib", "entry" if x.pop("entry", False) else "code"
    for path in based:
        file_meta[path]["where"] = "lib"
    through = [i for i in entry if functions[i]["file"] in based]

    return {
        "ok": True, "how": how, "builtAt": time.time(), "buildSeconds": round(time.time() - t0, 2),
        "project": {"root": project.root, "name": project.name, "kind": project.kind, "src": project.src,
                    "test": project.test, **_git(project), "solc": project.solc_version or "",
                    "profile": {k: project.profile[k] for k in ("via_ir", "isolate", "evm_version", "hardfork", "optimizer",
                                                                "optimizer_runs") if k in project.profile}},
        "contracts": {k: v for k, v in contracts.items() if v["where"] in keep or any(str(i) in fn_out for i in v["functions"])},
        "functions": fn_out, "decls": decl_out,
        "files": {p: m for p, m in file_meta.items() if m["where"] in keep},
        # the libraries' files whose contracts a contract of the project inherits, and the entry points it has from them (`whole`)
        "based": {p: file_meta[p] for p in sorted(based)}, "inherited": through,
        "refs": {p: v for p, v in refs_by_file.items()},
        "entryPoints": [i for i in entry if functions[i]["file"] not in based], "tests": tests, "testsOk": tests_ok, "testErrors": test_errors[:5],
        "runtime": runtime, "runtimeMissing": [f"{e['fromRef']} -> {e['toRef']}" for e in runtime if not e["ok"] and e.get("origin") != "run"],
        "ownTypes": sorted(own_types),
        # the folders of the source folder read as test code, each with what was read to say so, and the ones that only
        # look like test code, each with the line that keeps it in the app (compiler.Project.helpers)
        "aside": {k: v for k, v in project.helpers().items() if k != "prefixes"},
        "follow": followed,
        # what each file imports, as the compiler resolved it: a kept run of a test is of today only while none of them changed
        "imports": {p: sorted({n["absolutePath"] for n in s["ast"].get("nodes", []) if n.get("nodeType") == "ImportDirective" and n.get("absolutePath")})
                    for p, s in sources_ast.items()},
        # sides: what direct.py, loss.py and publishes.py read of the values of the whole code (one call, nothing else here)
        "sides": side,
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


def _in_the_contracts(errors, project):
    """True when an error stands in a file of the contracts. A file that asks for another compiler version is no such error: without
    the tests another version may be asked for."""
    return any(project.in_src(m.group(2)) and "different compiler version" not in m.group(1)
               for e in errors for m in re.finditer(r"(?m)^((?:\w*Error)\b[^\n]*)\n\s*-->\s*([^\s:]+):\d", e))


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


def _checks_arithmetic(solc, pragma):
    """Is it certain that the compiler checks arithmetic (0.8 or later)? Read from the pinned version, else from the pragma,
    whose every alternative must begin at 0.8 or later."""
    m = re.match(r"^\D*(\d+)\.(\d+)", solc or "")
    if m:
        return (int(m.group(1)), int(m.group(2))) >= (0, 8)
    low = [re.search(r"(\^|>=|=|~|(?<![<>=\d.]))\s*0\.(\d+)", part) for part in (pragma or "").split("||")]
    return bool(low) and all(x and int(x.group(2)) >= 8 for x in low)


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


def _compares(body, never=None):
    """The comparisons of a body by what follows them: (those whose answer can make the call revert, those that name nobody
    who may call). The second set holds a comparison that refuses no one, and one that refuses exactly the address it
    names (`if (msg.sender == X) revert`: everybody but X may call). A comparison in neither set is the condition of a
    branch that returns, or a value handed on (`return msg.sender == owner`), which a caller of the function may turn into
    a refusal."""
    refuses, lets_go, conds = set(), set(), []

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
            if name in ("require", "assert") or re.search(r"revert|throw|unauthori|refuse|deny|check|only", name, re.I):
                return "revert"
            # a helper of any name that is proved never to return: `if (bad) Fail.with(X.selector);`
            return "revert" if never and st["expression"].get("kind") == "functionCall" and e.get("referencedDeclaration") is not None \
                and never(e["referencedDeclaration"]) else ""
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
                        conds.append((x.get("condition"), yes == "revert"))
                elif "return" not in how:
                    inside(x.get("condition"), lets_go)
            elif nt == "FunctionCall" and (x.get("expression") or {}).get("name") in ("require", "assert") and x.get("arguments"):
                inside(x["arguments"][0], refuses)
                shut_out(x["arguments"][0], False)
                conds.append((x["arguments"][0], False))
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
    return refuses, lets_go, conds


def _skips(n, never=None):
    """The comparisons of `if (a == b) return …;`, where the function ends early when both sides are equal and goes on for
    everybody else: (all of them, those that name nobody by themselves). The second set asks for more, because a function
    can hand the answer to somebody who refuses on it, or refuse everybody it did not let out: the `return` hands nothing
    back and stands alone in its branch, the `if` is a statement of the function's own body, and nothing after it refuses
    whoever comes that far."""
    early, bare = set(), set()

    def equal(e, when, into):
        e = _unwrap(e) if isinstance(e, dict) else {}
        nt, op = e.get("nodeType"), e.get("operator")
        if nt == "UnaryOperation" and op == "!":
            equal(e.get("subExpression"), not when, into)
        elif nt == "BinaryOperation" and op in ("||", "&&"):
            equal(e.get("leftExpression"), when, into)
            equal(e.get("rightExpression"), when, into)
        elif nt == "BinaryOperation" and op in ("==", "!=") and (op == "==") == when:
            into.add(e.get("id"))

    def leaves(st):
        """The `return` a branch ends with, or None."""
        if (st or {}).get("nodeType") == "Return":
            return st
        ss = (st or {}).get("statements") or []
        return leaves(ss[-1]) if (st or {}).get("nodeType") == "Block" and ss else None

    def shuts(st):
        """Does this statement refuse whoever reaches it, with no condition this reader can see?"""
        nt, e = st.get("nodeType"), st.get("expression") or {}
        if nt in ("RevertStatement", "InlineAssembly"):
            return True
        if nt in ("Block", "UncheckedBlock"):
            return any(shuts(s) for s in st.get("statements") or [])
        if nt != "ExpressionStatement" or e.get("nodeType") != "FunctionCall":
            return False
        to = e.get("expression") or {}
        name = to.get("name") or to.get("memberName") or ""
        return bool(re.search(r"revert|throw|unauthori|refuse|deny|check|only", name, re.I)) or bool(
            never and e.get("kind") == "functionCall" and to.get("referencedDeclaration") is not None and never(to["referencedDeclaration"]))

    stack = [n.get("body") or {}]
    while stack:
        x = stack.pop()
        if isinstance(x, list):
            stack.extend(x)
        elif isinstance(x, dict):
            if x.get("nodeType") == "IfStatement" and not x.get("falseBody") and leaves(x.get("trueBody")):
                equal(x.get("condition"), True, early)
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
    if n.get("nodeType") == "FunctionDefinition" and not ((n.get("returnParameters") or {}).get("parameters")):
        ss = (n.get("body") or {}).get("statements") or []
        for i, st in enumerate(ss):
            t = st.get("trueBody") or {}
            alone = t.get("nodeType") == "Return" or t.get("nodeType") == "Block" and len(t.get("statements") or []) == 1 and t["statements"][0].get("nodeType") == "Return"
            if st.get("nodeType") == "IfStatement" and not st.get("falseBody") and alone and not any(shuts(s) for s in ss[i + 1:]):
                equal(st.get("condition"), True, bare)
    return early, bare


def _lib_facts(n, f, never=None):
    """A library function's facts in short: only whether it compares the caller (so a guard through it is seen)."""
    facts = []
    refuses, lets_go, _ = _compares(n.get("body"), never)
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
