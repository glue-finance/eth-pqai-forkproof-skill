"""The part of `selftest.py` that tries which places of the audit checks the code settles by itself (settled.py, answered.py).

Every rule is tried on a place where the automatic answer is right and on one that looks the same and is dangerous
(`app/selftest/decides/src`: Numbers, Calls, Doors, Shown). The dangerous one must still be asked. Then the answers: one
answer for several places, what makes it out of date, and a written note that stays beside a proof.
"""
import json
import os
import shutil
import tempfile

from _common import SKILL
import answered
import checks
import compiler
import indexer

ROOT = os.path.join(SKILL, "app", "selftest", "decides")
FILES = ("Numbers.sol", "Calls.sol", "Doors.sol", "Shown.sol")

# rule -> the places the code settles, and the places that look the same and must be asked
RIGHT = {
    "MATH-3": ["Narrowed.bounded", "Narrowed.capped", "Narrowed.unpack", "Narrowed.place"],
    "MATH-4": ["Unchecked.take", "Unchecked.add", "Unchecked.lift", "Turning.spent", "Running.settle"],
    "MATH-1": ["Shares.part"], "MATH-2": ["Shares.floor"], "HYG-4": ["Joined.name"],
    "TIME-2": ["Turning.start", "Turning.spent"],
    "CALL-2": ["Flagged._try"], "CALL-1": ["Caught.ask"], "ID-2": ["Coded.use"],
    "LIVE-2": ["Moves.bring", "Moves.release"], "TOK-2": ["Moves.release"], "LIVE-3": ["Coins.forward", "Coins.forwardBare"],
    "RE-1": ["Ledger.add", "Locked.add", "Once._pay"], "STORE-1": ["Marked.once"], "ACC-1": ["Copy.initialize"],
}
DANGEROUS = {
    # a comparison that says nothing of the type, a wider bound, a value that grew after it, the larger of two, a word whose
    # low number runs over, a hash cut to a number, a cut whose helper keeps its word and whose part has no bound
    "MATH-3": ["Narrowed.positive", "Narrowed.wider", "Narrowed.grown", "Narrowed.raised", "Narrowed.unstir", "Narrowed.file", "Split.over", "Card._low"],
    # compared with something else, a test that a wrapped sum passes, a shift that loses its top, a mark written from outside,
    # a mark newer than the copy of the total it is taken from
    "MATH-4": ["Unchecked.draw", "Unchecked.join", "Unchecked.hoist", "Runaway.settle", "Overtaken.settle"],
    "MATH-1": ["Shares.portion"], "MATH-2": ["Shares.scale"], "HYG-4": ["Joined.names"],
    "TIME-2": ["Stopping.start", "Stopping.open"],
    "CALL-2": ["Flagged._tryOther", "Coins.forwardLost"],
    "CALL-1": ["Caught.askOn", "Caught.askAll", "Caught.tell", "Coins.forwardCaught", "Card.worth"],
    "ID-2": ["Coded.humans", "Coded.keep", "Coded.maybe"],
    "LIVE-2": ["Moves.bringListed", "Moves.releaseTo"], "TOK-2": ["Moves.pull", "Moves.pass", "Moves.passBy"],
    "LIVE-3": ["Coins.forwardMany", "Coins.forwardCaught", "Coins.forwardLost", "Coins.forwardFee", "Coins.forwardPayee"],
    # an address handed in, a created contract that calls out where its type does not, an entry point without the lock, a view
    # and a word loaded in assembly that answer in the middle, a lock by its name alone, a payment made twice in a row, a lock
    # taken after the call
    "RE-1": ["LedgerGiven.add", "LedgerLoud.add", "LockedPartly.add", "LockedShown.add", "LockedLoaded.add", "LockedByName.add", "LockedByName.join",
             "Twice._pay", "LockedLate.add"],
    "STORE-1": ["MarkedLeft.once"], "ACC-1": ["CopyLater.initialize"],
}
LOCK, HELPER = "LOCK|LockedByName.nonReentrant()", "HELPER|Portions.mulDiv(uint256,uint256,uint256)"


class Read:
    """The project read once, and the audit checks run on it, with the answers its `.forkproof/review.json` holds now."""

    def __init__(self, root):
        self.project = compiler.Project(root)
        self.index = indexer.build(self.project)
        self.ok = bool(self.index.get("ok"))
        if self.ok:
            self.run()

    def run(self):
        self.checks = checks.run(self.index, self.project)
        self.hits, self.asks = self.checks["hits"], {q["key"]: q for q in self.checks["asks"]}
        return self

    def hit(self, rule, short):
        return next((h for h in self.hits if h["rule"] == rule and h["short"] == short), {})

    def state(self, rule, short):
        h = self.hit(rule, short)
        return "not marked" if not h else "proved" if h.get("proof") else "a note" if h["sev"] == "note" else "asked"

    def waits(self):
        fails, looks = answered.waiting(self.hits, list(self.asks.values()))
        return fails + looks


def run(bad):
    before, was = len(bad), os.environ.get("FORKPROOF_CACHE")
    os.environ["FORKPROOF_CACHE"] = "off"
    here = tempfile.mkdtemp(prefix="forkproof-settled-")
    try:
        os.makedirs(os.path.join(here, "src"))
        for f in FILES:
            shutil.copy(os.path.join(ROOT, "src", f), os.path.join(here, "src", f))
        r = Read(here)
        if not r.ok:
            bad.append("the fixtures of what the audit checks settle do not compile: " + str(r.index.get("errors", [])[:2]))
            return

        def want(what, got, must):
            if got != must:
                bad.append(f"audit checks settled by the code, {what}: {got!r}, and it must be {must!r}")

        places(r, want)
        notes(r, want)
        blind(want)
        counts(r, want)
        answers(r, here, want)
        beside(r, here, want)
    finally:
        shutil.rmtree(here, ignore_errors=True)
        if was is None:
            os.environ.pop("FORKPROOF_CACHE", None)
        else:
            os.environ["FORKPROOF_CACHE"] = was
    if len(bad) == before:
        print(f"ok    audit checks settled by the code: {sum(map(len, RIGHT.values()))} places of {len(RIGHT)} rules are proved with their lines, and {sum(map(len, DANGEROUS.values()))} that "
              "look the same and are dangerous are asked; one answer settles the places that wait for one thing, until that code changes; a written note stays")


def places(r, want):
    for rule in RIGHT:
        want(f"{rule}, the places that are right", [(x, r.state(rule, x)) for x in RIGHT[rule]], [(x, "proved") for x in RIGHT[rule]])
        want(f"{rule}, the places that look the same and are dangerous", [(x, r.state(rule, x)) for x in DANGEROUS[rule]], [(x, "asked") for x in DANGEROUS[rule]])
    # a proof has its lines, and each names a file and a line of it
    for h in r.hits:
        p = h.get("proof")
        if p and not (p["decided"] and p["says"] and p["lines"] and all(x["file"] and x["line"] > 0 and x["says"] for x in p["lines"])):
            want(f"the proof of {h['rule']} at {h['short']} has lines, each with its place", p["lines"], "a file, a line and a sentence for each")
    # what is not decided says where the reader stopped
    for rule, short, word in (("MATH-3", "Narrowed.wider", "2^128 - 1"), ("MATH-4", "Unchecked.draw", "had - x"), ("CALL-2", "Flagged._tryOther", "Flagged.fourth"),
                              ("RE-1", "LockedPartly.add", "LockedPartly.drop"), ("RE-1", "LockedShown.add", "the lock is proved"), ("RE-1", "Twice._pay", "Twice.both"),
                              ("STORE-1", "MarkedLeft.once", "MarkedLeft.add"), ("LIVE-3", "Coins.forwardFee", "fee")):
        s = (r.hit(rule, short).get("stuck") or {}).get("stuck") or {}
        want(f"{rule} at {short} names the step the reader could not follow", (word in s.get("says", ""), s.get("line", 0) > 0), (True, True))
    # a place of two lines is settled when both are, and shows a sentence for each
    want("a place of two lines shows both proofs", [x in r.hit("MATH-3", "Narrowed.unpack")["proof"]["says"] for x in ("Line ", "bits 0 to 127", "above bit 191")], [True] * 3)


def notes(r, want):
    want("a place in a view that answers text is a note, and one in a view that answers a number is asked",
         [r.state("CALL-1", "Card.title"), r.state("CALL-1", "Card.worth"), r.state("MATH-3", "Card._short"), r.state("MATH-3", "Card._low")], ["a note", "asked", "a note", "asked"])
    want("the note says why it is one, with its lines", [bool((r.hit(*x).get("noteWhy") or {}).get("lines")) for x in (("CALL-1", "Card.title"), ("MATH-3", "Card._short"))], [True, True])


def blind(want):
    """The same word of two numbers, in a project where one line of assembly writes a slot it is handed: nobody can say which word."""
    r = Read(ROOT)
    want("a packed word, and assembly that writes a slot worked out by hand", r.ok and r.state("MATH-3", "Narrowed.unpack"), "asked")
    want("a running total beside the same assembly", r.ok and r.state("MATH-4", "Running.settle"), "asked")


def counts(r, want):
    s, look = r.checks["summary"], [h for h in r.hits if h["sev"] in ("look", "fail")]
    want("the places are proved, answered or waiting, and none is lost", s["fail"] + s["look"], s["proved"] + s["waiting"])
    want("with no written answer", (s["answered"], s["grouped"]), (0, 0))
    want("both questions that several places wait for", sorted(r.asks), sorted([LOCK, HELPER]))
    want("their places", [sorted(k.split("|")[-1].split("(")[0] for k in r.asks[x]["places"]) for x in (LOCK, HELPER) if x in r.asks],
         [["LockedByName.add", "LockedByName.join"], ["Split.left", "Split.right"]])
    want("places that wait together are counted as one question", s["open"], s["waiting"] - 2)
    want("without an answer they wait", [answered.settled(r.hit("RE-1", "LockedByName.add")), answered.settled(r.hit("MATH-3", "Split.left"))], [False, False])
    want("the count without the questions' words is the same", sum(map(len, answered.waiting(r.hits))), s["open"])
    want("the subject of a check, and the question a place waits for, are two things", all(h.get("group") and h.get("together") is None for h in look), True)


def put(here, them):
    os.makedirs(os.path.join(here, ".forkproof"), exist_ok=True)
    with open(os.path.join(here, ".forkproof", "review.json"), "w", encoding="utf-8") as f:
        json.dump({"answers": them}, f)


def said(q, state="ok", by="an AI"):
    return {"state": state, "note": "read, and the reason", "at": "2026-01-01", "by": by, "hash": q["hash"]}


def answers(r, here, want):
    """One answer for several places, and what makes it out of date."""
    if LOCK not in r.asks or HELPER not in r.asks:
        return
    was, own = r.checks["summary"], r.hit("RE-1", "LockedByName.join")
    put(here, {LOCK: said(r.asks[LOCK], "issue"), HELPER: said(r.asks[HELPER], by=""), own["key"]: said(own)})
    r.run()
    want("one answer settles every place that waits for it", [answered.settled(r.hit("MATH-3", x)) for x in ("Split.left", "Split.right", "Split.over")], [True, True, False])
    want("who answered it", [r.hit("MATH-3", "Split.left")["from"], r.hit("RE-1", "LockedByName.add")["from"]], ["builder", "ai"])
    want("an answer that it is an issue is one for the group", (r.hit("RE-1", "LockedByName.add").get("together"), r.asks[LOCK]["answer"]["state"]), ("issue", "issue"))
    want("a place with an answer of its own keeps it", (own["key"] and r.hit("RE-1", "LockedByName.join").get("together"), r.hit("RE-1", "LockedByName.join")["answer"]["state"]), (None, "ok"))
    s = r.checks["summary"]
    want("the places the two answers settle", (s["grouped"], s["answered"], s["waiting"], s["open"]), (3, 1, was["waiting"] - 4, was["open"] - 2))
    # the function in question changes: the answer is out of date for the whole group, and only for that group
    at = os.path.join(here, "src", "Numbers.sol")
    with open(at, encoding="utf-8") as f:
        text = f.read()
    with open(at, "w", encoding="utf-8") as f:
        f.write(text.replace("if (hi >= d) revert TooLarge();", "if (hi > d) revert TooLarge();"))
    two = Read(here)
    want("the answer is asked again when the function changed", (two.asks[HELPER]["answer"]["stale"], two.asks[LOCK]["answer"]["stale"]), (True, False))
    want("and every place waits again", [answered.settled(two.hit("MATH-3", x)) for x in ("Split.left", "Split.right")], [False, False])
    want("the note is kept", two.asks[HELPER]["answer"]["note"], "read, and the reason")
    want("it is one question again", [q["key"] for q in two.waits()].count(HELPER), 1)
    with open(at, "w", encoding="utf-8") as f:
        f.write(text)


def beside(r, here, want):
    """A written answer beside a proof: both are kept, and an answer that it is an issue is not overruled."""
    put(here, {})
    r.run()
    one, two, card, once = r.hit("MATH-3", "Narrowed.bounded"), r.hit("MATH-4", "Unchecked.take"), r.hit("CALL-1", "Card.title"), r.hit("ACC-1", "Copy.initialize")
    want("a broken rule the code shows to hold is no broken rule", (once.get("marked"), once["sev"], answered.settled(once)), ("fail", "look", True))
    put(here, {one["key"]: said(one), two["key"]: said(two, "issue"), card["key"]: said(card), once["key"]: said(once, "issue")})
    r.run()
    one, two, card, once = r.hit("MATH-3", "Narrowed.bounded"), r.hit("MATH-4", "Unchecked.take"), r.hit("CALL-1", "Card.title"), r.hit("ACC-1", "Copy.initialize")
    want("the note stays beside the proof", (bool(one["proof"]), one["answer"]["note"], one["from"], one["answer"]["from"]), (True, "read, and the reason", "code", "ai"))
    want("a written issue stays an issue beside a proof", (bool(two["proof"]), two["from"], two["answer"]["state"]), (True, "ai", "issue"))
    want("the note of a place that became a note is kept", (card["sev"], card["answer"]["note"]), ("note", "read, and the reason"))
    want("a broken rule with a written issue stays broken", (once["sev"], answered.settled(once)), ("fail", False))
    want("a place with an answer is counted as its writer's, also when the code proves it", r.checks["summary"]["answered"], 3)
