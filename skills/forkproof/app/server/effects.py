"""Does an entry point that is not declared `view` only read? The proof, or the one step that could not be followed.

A function declared `view` or `pure` is proved by the compiler: it refuses such a function when it writes a stored
value, logs an event, creates a contract, sends value, or calls a function that is not `view` itself, in Solidity and in
assembly alike, and a call it makes to another contract is compiled as a call that cannot write. A `fallback` cannot be
declared `view`, and a function that hands the call on by a `delegatecall` cannot either, so a contract that passes its
reads to a library looks like one that changes state.

`only_reads` decides it for every entry point that is not declared `view`, by walking everything a call of it can run:

  proved       nothing it can run writes a stored value (transient ones included), logs an event, creates or destroys a
               contract or sends value; every call that leaves the contract is one that cannot write (a `staticcall`, or
               a call of a function declared `view` or `pure`); and every `delegatecall` goes to a library or a contract
               of the project whose address is fixed in the code and whose every external function is itself proved
  not decided  one step could not be followed: a call through a variable that holds a function, a `delegatecall` whose
               target the reader cannot place, code of a dependency the reader does not analyse. The record names
               that one line
  no word      it writes, logs, creates, sends value, can take the coin in (`payable`), or makes a call that may change
               another contract's state (any call of a function not declared `view`, the project's own types included:
               the address may hold any contract that answers them): the function changes state, as its declaration says

The walk follows what the compiler's tree shows and what a hand-written edge adds, and it takes every function that
replaces a function it reaches (an override in a contract that inherits) as one that may run. A hand-written edge can
only make the answer worse: the proof never rests on one.
"""
import origin

WRITES_ASM = {"sstore", "tstore", "log0", "log1", "log2", "log3", "log4", "create", "create2", "selfdestruct", "call", "callcode"}
WRITES_FACT = {"tstore": "writes a transient value", "create": "creates a contract", "selfdestruct": "destroys the contract",
               "valuecall": "sends the coin", "stipend": "sends the coin", "safeerc": "moves a token"}


def only_reads(functions, contracts, impls, entries):
    """Write `onlyReads` on every entry point of `entries` (those not declared `view` or `pure`) that is proved to only
    read, or that only one unfollowed step keeps from being proved."""
    replaced = {}                                               # a function -> the functions that replace it
    for fid, r in functions.items():
        for base in r.get("overrides") or ():
            replaced.setdefault(base, []).append(fid)

    def externals(cname):
        return [i for i, r in functions.items() if r["contract"] == cname and r["where"] != "lib" and r["visibility"] in ("external", "public")
                and r["kind"] not in ("constructor", "modifier")]

    def walk(start):
        """("writes", fn, line, what) | ("stuck", fn, line, why) | ("reads", [lines of the proof])."""
        seen, stack, proof, stuck, counted = set(), [start], [], None, 0
        while stack:
            x = stack.pop()
            if x in seen or x not in functions:
                continue
            seen.add(x)
            fx = functions[x]
            stack.extend(replaced.get(x, ()))                   # whichever replaces it may be the one that runs
            if fx["mutability"] in ("view", "pure"):
                continue                                        # proved by the compiler, with everything it calls
            if fx["contractKind"] == "interface" or not fx.get("implemented", True):
                continue                                        # a declaration: the calls made on it are judged where they are made
            if fx["where"] == "lib":
                stuck = stuck or (fx, fx["line"], f"`{fx['short']}` is code of a dependency, which the reader does not analyse, and it is not declared `view`")
                continue
            counted += 1
            if fx["writes"]:
                return ("writes", fx, fx["writes"][0]["line"], f"writes `{fx['writes'][0]['field']}`")
            if fx["emits"]:
                return ("writes", fx, fx["emits"][0]["line"], "logs an event")
            for q in fx["facts"]:
                k = q["k"]
                if k in WRITES_FACT:
                    return ("writes", fx, q["line"], WRITES_FACT[k])
                if k == "asm" and WRITES_ASM & set(q.get("ops") or ()):
                    return ("writes", fx, q["line"], "its assembly uses `" + "`, `".join(sorted(WRITES_ASM & set(q["ops"]))) + "`")
                if k == "extcall" and not q.get("view") and not q.get("self"):
                    # also when the type is the project's own: the address may hold any contract that answers it
                    return ("writes", fx, q["line"], f"calls `{q.get('to')}.{q.get('fn')}`, which is not declared `view`")
                if k == "ptrcall":
                    stuck = stuck or (fx, q["line"], f"`{fx['short']}` calls through a variable that holds a function (`{q.get('text', '')}`): which function runs is decided where the variable is set")
                if k == "lowcall":
                    op = q.get("op", "")
                    if "staticcall" in op:
                        continue
                    if "delegatecall" not in op:
                        return ("writes", fx, q["line"], f"makes a low-level `{op}`, which may change another contract's state")
                    lib = q.get("lib")
                    if q.get("target") == "fixed" and q.get("why") == "the contract itself":
                        stuck = stuck or (fx, q["line"], f"`{fx['short']}` runs its own contract's code again by a `delegatecall`, with data the reader does not follow")
                    elif q.get("target") == "fixed" and lib in contracts and contracts[lib].get("where") == "src":
                        outs = externals(lib)
                        open_ = [i for i in outs if functions[i]["mutability"] not in ("view", "pure")]
                        stack.extend(open_)                     # each one that is not declared `view` is walked like any other
                        c = contracts[lib]
                        proof.append(origin.line(fx["file"], q["line"], f"`{fx['short']}` hands the call on to the code of `{lib}`, by a `delegatecall` to an address fixed in the code ({q.get('why')})"))
                        proof.append(origin.line(c.get("file", ""), c.get("line", 0), f"`{lib}` has {len(outs)} external function{'' if len(outs) == 1 else 's'}, {len(outs) - len(open_)} of them declared `view` or `pure`: the compiler refuses such a function when it writes, logs, creates or sends value"
                                                 + (f"; the other {len(open_)} are followed like any other function" if open_ else "")))
                    else:
                        stuck = stuck or (fx, q["line"], f"`{fx['short']}` runs another contract's code by a `delegatecall`, and the reader cannot place whose code that is"
                                          + (f" ({q['why']})" if q.get("why") else ""))
            for c in fx["calls"]:
                t = c["to"]
                if t not in functions:
                    continue
                stack.append(t)
        if stuck:
            return ("stuck",) + stuck
        return ("reads", proof, counted, len(seen))

    for fid in entries:
        r = functions[fid]
        if r["mutability"] == "payable":
            continue                                            # it can take the coin in: the contract's balance changes
        got = walk(fid)
        if got[0] == "stuck":
            # said only where nothing else it runs was found to write: the one line between this function and a proof
            _, fx, line, why = got
            r["onlyReads"] = origin.stuck(fx["file"], line, why)
        elif got[0] == "reads":
            _, proof, counted, reached = got
            head = origin.line(r["file"], r["line"], f"`{r['short']}` is not declared `view`"
                               + (": a `fallback` cannot be" if r["kind"] == "fallback" else ": a `receive` cannot be" if r["kind"] == "receive" else ""))
            tail = origin.line(r["file"], r["line"], f"of the {reached} function{'' if reached == 1 else 's'} a call of it can run, {reached - counted} are declared `view` or `pure`; the other {counted} "
                               f"{'was' if counted == 1 else 'were'} read line by line: none writes a stored value, logs an event, creates a contract or sends value, and every call that leaves the contract is one that cannot write")
            r["onlyReads"] = origin.proved("Only reads: nothing a call of it can run writes a stored value, logs an event, creates a contract or sends value.", [head] + proof + [tail])
