"""For a row of the auditors' lists that nobody answered: the tests to read first.

The index knows which tests run which function. Three things say which functions a row is about: the feature it carries
(`needs`, features.py), the kind of its bug class (what the code does there: a loop, a low-level call, a role), and the
words it shares with a function's name. A test is proposed when it runs one of these functions, and the best one is the
test whose own name and notice share the rarest words with the row.

The rows about the tests and the documents themselves get no proposal: no single test runs what they ask.

A proposal is no answer. It says that this test RAN the function, not that it asserts what the row asks: the row stays open
until somebody has read the test. A project without tests, or whose tests do not compile, gets no proposal.
"""
import math
import re

import features

SHOWN = 3
STOP = set("""a an and any are as at be been before after between but by can cannot do does each either ever every first for from gets give given gives had has have how if in into is it its last later
less let lets like made make makes many may more most must never new no none nor not nothing nobody number of off on once one only or other others out over own per place read same say says second see set sets she
should so some somebody still such take takes test tests than that the their them then there these they this those time to too two under until up use used uses value values was way what when where whether which
while who whole whose will with without write written you your assert call calls called caller contract contracts function functions address user users alice bob mallory person people anybody anyone
named error typed refused refusal asserts asserted run runs amount amounts control honest result results change changed changes works work right wrong exactly""".split())
WORD = re.compile(r"[A-Za-z][a-z]+|[A-Z]{2,}")
ENDS = re.compile(r"(?:ations?|ments?|ities|ity|ings?|ers?|ed|es|s|e|ly)$")
# the class of a row: the facts of a function that show it, and the words of a function's name that do
CLASS = {
    "01": ((), r"owner|admin|role|auth|grant|renounce|transferownership"), "02": ((), r"pause|exit|withdraw|close|cancel"),
    "03": (("safeerc", "ercNoRet", "ercBool"), r"token|pull|push|transfer|deposit"), "04": (("writeAfterCall", "tstore"), r"reentr|lock|guard|callback"),
    "05": (("muldiv", "divmul", "scale"), r"muldiv|round|convert|preview|quote"), "06": ((), r"share|redeem|totalassets|convert|deposit"),
    "07": (("loop",), r"batch|many"), "08": (("feedread",), r"price|oracle|swap|quote|flash|pool"), "09": ((), r"hook|callback|before|after|plugin"),
    "10": ((), r"borrow|liquidat|repay|collateral|health|debt"), "11": ((), r"stake|reward|claim|harvest|earn|vest"), "12": (("create", "delegatecall"), r"init|clone|deploy|upgrade|create"),
    "13": (("ecrecover", "sig1271", "permit"), r"sign|permit|nonce|digest"), "14": ((), r"bridge|receive|message|chain"), "15": ((), r"^set|owner|fee|pause|config"),
    "16": (("valuecall", "lowcall", "stipend", "try"), r"pay|send|refund"), "17": (("asm", "downcast", "unchecked"), r"pack|cast|to(u?int)\d+"),
    "19": (("extcall",), r""), "20": ((), r"vote|propos|auction|bid|draw|random|reveal|commit"),
}


def _stem(w):
    w = w.lower()
    short = ENDS.sub("", w)
    return short if len(short) >= 3 else w


def _words(text):
    return {_stem(w) for w in WORD.findall(text or "") if w.lower() not in STOP and len(w) > 2}


class Tests:
    """The tests of one index, ready to be asked for each open row. `code`: the features that were read (rowanswers.Rows)."""

    def __init__(self, index, code):
        self.tests = [t for t in index.get("tests", []) if t.get("reaches") and t.get("kind") != "helper"] if index.get("testsOk", True) else []
        self.code, self.about = code, {}
        if not self.tests:
            return
        self.said, self.has, self.size = [], {}, []
        for i, t in enumerate(self.tests):
            name = _words(re.sub(r"^(test|testFuzz|invariant|statefulFuzz|check|prove)_?", "", t.get("name") or ""))
            self.said.append(name)
            words = name | _words(t.get("notice"))
            self.size.append(len(words))
            for w in words:
                self.has.setdefault(w, set()).add(i)
        self.runs = {}
        for i, t in enumerate(self.tests):
            for f in t["reaches"]:
                self.runs.setdefault(f, set()).add(i)
        self.direct = [set(t.get("calls") or ()) for t in self.tests]
        self.name = {f["id"]: _words(f.get("name")) for f in code.own}

    def _feature(self, key):
        """The functions whose text shows the feature."""
        if key not in self.about:
            _, _, low, cut, raw, facts = features.FEATURES[key]
            low, cut, raw = (re.compile(p) if p else None for p in (low, cut, raw))
            out = set()
            for f in self.code.own:
                src = self.code.code.src.get(f["file"])
                text = "\n".join(src.lines[f["line"] - 1:f["endLine"]]) if src else ""
                if any(q.get("k") in facts for q in f["facts"]) or raw and raw.search(text) or any(features._hits(x, low, cut) for x in features._names(text, lambda at: 0).values()):
                    out.add(f["id"])
            for t in self.code.features[key]["traces"]:
                out |= {f["id"] for f in self.code.own if f["file"] == t["file"] and f["line"] <= t["line"] <= f["endLine"]}
            self.about[key] = out
        return self.about[key]

    def _class(self, key):
        if ("class", key) not in self.about:
            facts, name = CLASS.get(key, ((), ""))
            self.about["class", key] = {f["id"] for f in self.code.own if any(q.get("k") in facts for q in f["facts"]) or name and re.search(name, (f.get("name") or "").lower())}
        return self.about["class", key]

    def propose(self, row):
        """[[the test's id or name, the function it runs], ...], the best first."""
        if not self.tests or row["topic"] in ("tests", "docs"):
            return []
        asked = _words(row["check"]) | _words(row.get("says"))
        words = asked | _words(row["try"])
        fns = {}                                       # function: how well it fits the row
        for n in row.get("needs") or []:
            for f in self._feature(n):
                fns[f] = fns.get(f, 0) + 2
        for f in self._class(row.get("class", "")):
            fns[f] = fns.get(f, 0) + 1
        for f, name in self.name.items():
            both = len(name & asked)
            if both:
                fns[f] = fns.get(f, 0) + 2 * both
        score, shared = {}, {}
        for w in words:
            have = self.has.get(w, ())
            for i in have:
                score[i] = score.get(i, 0) + math.log(len(self.tests) / len(have)) * (1.2 if w in self.said[i] else 1)
                shared[i] = shared.get(i, 0) + 1
        out = []
        for i, s in score.items():
            if shared[i] < 3:                      # one or two words in common are chance
                continue
            ran = [f for f in self.direct[i] if f in fns] or [f for f in self.tests[i]["reaches"] if f in fns]
            if ran:
                best = max(ran, key=lambda f: (fns[f], -f))
                out.append((s / (1 + 0.12 * self.size[i]) + 0.3 * min(fns[best], 4) + (0.5 if best in self.direct[i] else 0), -i, best))
        out.sort(reverse=True)
        return [[self.tests[-i].get("id") or self.tests[-i]["name"], self.code.fns[str(best)]["short"]] for _, i, best in out[:SHOWN]]
