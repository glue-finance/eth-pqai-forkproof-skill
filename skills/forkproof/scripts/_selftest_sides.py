"""The part of `selftest.py` that tries three questions of CROPS the contracts answer by themselves: a way out with no website
(`direct.py`), the largest loss the code states (`loss.py`), and what the events say beyond the call (`publishes.py`).

The small contracts are `Ways.sol`, `Limits.sol` and `Notes.sol` of `app/selftest/decides`. Each rule has a contract where
the automatic answer is right, and one that looks the same and must still be reported. All of them are in one project, so
an answer is asked for one contract at a time.
"""
import json
import os
import subprocess
import sys

from _common import SKILL
import compiler
import depend
import direct
import indexer
import loss
import publishes

ROOT = os.path.join(SKILL, "app", "selftest", "decides")
LOGS = 'cast logs "{0}" "" $ME --address ${1} --from-block $FROM --rpc-url $RPC'
SEND = "cast send ${0} {1} --account $ACCOUNT --rpc-url $RPC"


def _only(index, contract):
    """What was kept of one contract of the project, in the shape the three modules read."""
    kept = index["sides"]
    d, l = kept["direct"], kept["loss"]
    mine = [w for w in d["ways"] if w["contract"] == contract]
    ids = {w["fn"] for w in mine}
    rows = lambda k: [x for x in l[k] if x[1].split(".")[0] == contract]
    apart = [dict(a, out=[f for f in a["out"] if f in ids]) for a in l["apart"]]
    return dict(index, sides={"direct": {"ways": mine}, "publishes": kept["publishes"],
                              "loss": {"in": rows("in"), "out": rows("out"), "limits": [x for x in l["limits"] if set(x["calls"]) & ids], "apart": [a for a in apart if a["out"]]}})


def run(bad):
    before = len(bad)
    index = indexer.build(compiler.Project(ROOT))
    if not index.get("ok"):
        bad.append("the fixture of the three answers of CROPS does not compile: " + str(index.get("errors", [])[:2]))
        return
    if "publishes" not in (index.get("sides") or {}):
        bad.append("the index keeps nothing for `direct.py`, `loss.py` and `publishes.py`: " + str((index.get("sides") or {}).get("stopped")))
        return
    dep = depend.run(index, compiler.Project(ROOT))

    def want(what, got, must):
        if got != must:
            bad.append(f"answered by the code, {what}: {got!r}, and it must be {must!r}")

    _ways(index, dep, want)
    _limits(index, dep, want)
    _fields(index, dep, want)
    _lost_numbers(want)
    _same_words(want)
    if len(bad) == before:
        print("ok    three questions of CROPS answered by the code: a way out is written as commands only when every argument is placed, a "
              "limit counts only when a line refuses, an event is reported only for what the call did not show")


def _ways(index, dep, want):
    """A way out is written in full, or the argument nobody can read on the chain is named."""
    ask = lambda c: direct.run(_only(index, c), dep)

    # right: a stored balance, a receiver, a time, a choice
    r = ask("Till")
    want("a till that shows what each person put in", (r["answer"], [a["place"] for a in r["items"][0]["args"]]), ("yes", ["amount", "receiver", "time", "choice"]))
    want("the commands of the till", r["items"][0]["reads"] + [r["items"][0]["call"]],
         ['cast call $TILL "heldBy(address)(uint256)" $ME --rpc-url $RPC', SEND.format("TILL", '"leave(uint256,address,uint256,bool)" $AMOUNT $ME $(($(date +%s) + 3600)) false')])
    # right: an id that an event carries beside its holder
    r = ask("Tickets")
    want("a ticket whose id an event carries", (r["answer"], r["items"][0]["reads"], r["items"][0]["call"]),
         ("yes", [LOGS.format("Bought(uint256 indexed id, address indexed holder, uint256 worth)", "TICKETS")], SEND.format("TICKETS", '"redeem(uint256,address)" $ID $ME')))
    # right: a struct that a public function returns for a key that an event carries
    r = ask("Markets")
    want("a struct that a public function returns", (r["answer"], r["items"][0]["reads"], r["items"][0]["call"]),
         ("yes", [LOGS.format("Added(bytes32 indexed key, address indexed who, uint256 amount)", "MARKETS"), 'cast call $MARKETS "termsOf(bytes32)(address,uint256)" $KEY --rpc-url $RPC',
                  'cast call $MARKETS "shareOf(bytes32,address)(uint256)" $KEY $ME --rpc-url $RPC'], SEND.format("MARKETS", '"take((address,uint256),uint256)" $TERMS $AMOUNT')))
    # right: amounts the person chooses, and the line that refuses some combinations of them is named
    r = ask("SplitTill")
    want("amounts that one line weighs together", (r["answer"], r["items"][0]["args"][1]["says"], bool(r["items"][0]["args"][1]["at"])),
         ("yes", "an amount you choose; one line refuses some combinations of it with `amount` and `given`", True))
    want("a till that pays through a function of its own", ask("HelpedTill")["answer"], "yes")
    # dangerous: the same ticket, and no event carries its id; or only an event of some runs does;
    # or the event carries the terms as an indexed struct, of which a log holds only the hash
    for c, param, what in (("QuietTickets", "id", "a ticket whose id is told nowhere"), ("SometimesTickets", "id", "a ticket whose id an event carries in some runs only"),
                           ("HashedMarkets", "terms.keeper", "a struct that an event carries as a hash")):
        r = ask(c)
        want(what, (r["answer"], (r["items"][0]["stuck"] or {}).get("param"), r["items"][0]["call"], r["proof"]["decided"]), ("unknown", param, None, False))
    # dangerous: a signature, a proof made off the chain, a code another contract judges
    for c, param, word, what in (("SignedTill", "v", "signature", "a way out that needs a signature"), ("Drop", "proof", "off the chain", "a way out that needs a proof made off the chain"),
                                 ("GatedTill", "code", "another contract", "a way out that another contract decides")):
        r = ask(c)
        s = next((i["stuck"] for i in r["items"] if i["stuck"]), None) or {"param": None, "why": "", "at": [None, 0]}
        want(what, (r["answer"], s["param"], word in s["why"], bool(s["at"] and s["at"][1]), [i["call"] for i in r["items"] if i["stuck"] and i["call"]]), ("unknown", param, True, True, []))
    # one open way out and one that needs a signature
    r = ask("TwoWays")
    want("two ways out, one of them signed", (r["answer"], sorted((i["name"], bool(i["call"])) for i in r["items"])), ("partly", [("TwoWays.leave", True), ("TwoWays.leaveFast", False)]))
    # never a private key, on any line
    want("no command asks for a private key", [w for i in direct.run(index, dep)["items"] for w in i["reads"] + [i["call"] or ""] if "private" in w], [])


def _limits(index, dep, want):
    """A limit is a line that refuses. A number nobody compares is none, and a maximum a key can raise is said as that."""
    ask = lambda c: loss.run(_only(index, c), dep)
    note = lambda r, word: any(word in n for i in r["items"] for n in i["notes"])

    r = ask("Capped")
    top = next(i for i in r["items"] if i["kind"] == "cap")
    want("a total that may not pass a constant", (r["answer"], top["number"], top["line"] > 0, "require" in top["text"] or "if" in top["text"]), ("yes", "500,000,000,000,000,000,000", True, True))
    want("a daily limit on what goes out", (ask("Paced")["answer"], [i["kind"] for i in ask("Paced")["items"] if i["kind"] != "apart"]), ("yes", ["period"]))
    r = ask("Bounded")
    want("a maximum a key can move under a constant", (r["answer"], note(r, "`Bounded.setCap` (at most `CEILING`)")), ("yes", True))
    # dangerous: a variable called a cap that nothing compares
    r = ask("Painted")
    want("a cap that is written and never compared", (r["answer"], r["text"]), ("no", loss.NONE))
    # dangerous: the total is compared, and the line refuses nothing
    r = ask("Announced")
    want("a total that is compared and never refused", (r["answer"], r["text"]), ("no", loss.NONE))
    # dangerous: the same key raises the maximum as far as it likes
    r = ask("Loose")
    want("a cap that a key can raise without a bound", (r["answer"], note(r, "without a bound: `Loose.setCap`")), ("partly", True))
    # dangerous: a limit in some runs of the call, beside a way in that has none, and for one account only
    want("a cap that is asked in some runs only", (ask("Switched")["answer"], note(ask("Switched"), "some runs")), ("partly", True))
    want("a cap that one of two ways in does not ask", (ask("SideDoor")["answer"], note(ask("SideDoor"), "`SideDoor.give`")), ("partly", True))
    r = ask("EachOne")
    want("a limit for each account", (r["answer"], r["text"], note(r, "one person can use many")), ("no", loss.NONE, True))


def _fields(index, dep, want):
    """An event says more than the call when a field carries what neither the call nor a public function shows."""
    r = publishes.run(index, dep)
    got = {f"{i['event']}.{i['field']}": (i["verdict"], bool(i["line"])) for i in r["items"]}
    want("the fields that say more than the call, and the one that is not decided", got, {"Paid.friend": ("adds", True), "Paid.note": ("adds", True), "Sent.friend": ("stuck", True)})
    want("the answer over all of them", (r["answer"], r["proof"]["decided"]), ("partly", True))
    # the contracts whose events repeat the call, or a stored value that an event carried when it was written
    want("no field of the plain ones is reported", [i for i in r["items"] if any(c.split(".")[0] in ("PlainNotes", "ToldNotes") for c in i["calls"])], [])


def _lost_numbers(want):
    """Trees put together from several runs of the compiler can name an event or a function that no tree holds. What is
    not read is then said, never passed over: here every `emit` and every call by name gets a number nobody has."""
    project = compiler.Project(ROOT)
    real = project.compile_ast

    def broken(*a, **k):
        got = real(*a, **k)
        stack = [got]
        while stack:
            x = stack.pop()
            if isinstance(x, dict) and x.get("nodeType") == "FunctionCall" and (x["expression"].get("referencedDeclaration") or 0) > 0:
                x["expression"]["referencedDeclaration"] += 10 ** 9
            stack.extend(v for v in (x.values() if isinstance(x, dict) else x) if isinstance(v, (dict, list, tuple)))
        return got
    project.compile_ast = broken
    index = indexer.build(project)
    dep = depend.run(index, project)
    r = publishes.run(index, dep)
    want("two events of one name whose numbers are lost", [i["verdict"] for i in r["items"] if "Markets.add" in i["calls"]], ["stuck"])
    r = direct.run(_only(index, "HelpedTill"), dep)
    want("a way out through a function whose number is lost", (r["answer"] != "yes", [i["call"] for i in r["items"] if i["name"] == "HelpedTill.leave"]), (True, [None]))


def _same_words(want):
    """Two readings of the same code say the same words: a review written as a website is compared with the next reading."""
    code = f"import sys; sys.path.insert(0, {os.path.dirname(os.path.abspath(__file__))!r}); import _common, json, compiler, indexer; " \
           f"print(json.dumps(indexer.build(compiler.Project({ROOT!r})).get('sides')))"
    said = [subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, env=dict(os.environ, PYTHONHASHSEED=seed)).stdout for seed in ("1", "2")]
    want("two readings of the same code", (said[0] == said[1], bool(json.loads(said[0] or "null"))), (True, True))
