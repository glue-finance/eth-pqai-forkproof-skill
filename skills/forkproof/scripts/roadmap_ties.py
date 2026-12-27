#!/usr/bin/env python3
"""Ethereum's coming changes against this project: the rows that touch its code and have no answer yet.

  python3 roadmap_ties.py [project]            scheduled and live changes first, then a count of the rest
  python3 roadmap_ties.py [project] --all      every level: candidates, research directions, declined
  python3 roadmap_ties.py [project] --strict   exit 1 also when a scheduled or live change has no answer

The registry of changes is data/roadmap/eips.json of the skill (its date is printed first: a level or a date may have
moved since). A project that follows the roadmap itself names its own registry in .forkproof/config.json
(`"registry": "test/fixtures/roadmap/eips.json"`): the same rows, and a row that names its tests (`tests`, `existing`)
is tied by them, with no entry in the ties file. The answers are the project's own file test/roadmap/ties.json:

  {"rows": {"Glamsterdam|8037": {"tests": ["VR1"], "note": "one sentence: what the code relies on"}},
   "mechanisms": {"signatures": {"tests": [], "note": "the app verifies no signature"}}}

A row's key is `<fork>|<eip number>`, or `<fork>|<title>` when the row has no number or its number stands twice in the
fork. `mechanisms` answers every row of one mechanism that has no answer of its own. A row that breaks the contracts says
so: `"breaks": true` beside its note, and the contracts expire at that upgrade. Exit 1 when a tie names a row,
a mechanism or a test that does not exist: a tie that points at nothing claims an answer nobody can read.

The last lines give the contracts' expiry date: the first upgrade that has a change nobody answered, or a point of
audit/FORK-EXPOSURE.md whose state is TO CHECK. A point counts once, however many EIPs it names. A point whose state is
TO CHECK BEFORE THE DEPLOY sets no date, and a point with no state is named as that: both follow the date in the same
sentence. A project that answers every upgrade to the end of the roadmap is ready for ossification.

Under each row, "found" names what the scan found and in which functions. What only the project's own gas log shows
(a refund, or gas paid for new state) is named the same way, and its line says that the log measured it.

The list is not a verdict on the contract. It says which changes somebody still has to read against this code.
"""
import argparse
import sys

from _common import open_project
import indexer
import checks
import docs
import roadmap


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    project = open_project(a.project)
    index = indexer.build(project)
    if not index.get("ok"):
        sys.exit("the contracts do not compile, so nothing can be tied:\n" + "\n".join(str(e) for e in index.get("errors", [])[:10]))
    written = docs.run(index, project)
    R = roadmap.run(index, project, docs=written, hits=checks.run(index, project)["hits"])
    fns = index["functions"]
    s, t = R["summary"], R["ties"]
    tied = sum(1 for r in R["rows"] if r["state"] == "tied")
    whose = f"{R['registry']} (the project's own), " if R.get("registry") else ""
    print(f"registry {whose}checked {R['checked']}: {s['rows']} rows; "
          + (f"{tied} rows name their tests; " if R.get("registry") else "")
          + f"{t['file']} " + (f"answers {t['count']}" if t["exists"] else "does not exist yet"))
    if not index.get("testsOk", True):
        print("NOTE: the tests do not compile, so a tie's tests cannot be looked up. Fix the build first.")
    bad = False
    for k in t["unknownKeys"]:
        print(f"UNKNOWN KEY   {k}: no row and no mechanism has this key")
        bad = True
    for m in t["missingTests"]:
        print(f"MISSING TEST  {m}")
        bad = True

    firm_rank = {"live": 0, "scheduled": 1, "candidate": 2, "research": 3, "speculation": 4, "listed": 5, "declined": 6}
    feats, feat_name = R["features"], R["featureNames"]
    mech_by = {m["id"]: m for m in R["mechanisms"]}

    def found(r):
        """Why the row applies: each feature of its mechanisms the scan found, and the functions it found it in."""
        out = {}
        for mid in r["mech"]:
            for k in mech_by[mid]["features"]:
                where = [fns[fid]["short"] for fid, x in feats.items() if x.get(k) in ("own", "measured") and fid in fns]
                if where:
                    out[k] = where
        return out

    fork_order = {f["key"]: i for i, f in enumerate(R["forks"])}
    # the firmest first, then the nearest fork, then the rows the code matches in the most ways
    owed = sorted((r for r in R["rows"] if r["state"] == "owed"),
                  key=lambda r: (firm_rank.get(r["firm"], 9), fork_order.get(r["fork"], 99), -len(found(r)), str(r.get("eip") or "")))
    first = [r for r in owed if r["firm"] in ("live", "scheduled")]
    rest = [r for r in owed if r["firm"] not in ("live", "scheduled")]
    mech_title = {m["id"]: m["title"] for m in R["mechanisms"]}

    def show(r):
        eip = f"EIP-{r['eip']} " if r.get("eip") else ""
        print(f"  {r['key']}")
        print(f"      {eip}{r['title']} ({r['firm']})")
        print(f"      touches: {'; '.join(mech_title.get(m, m) + ' [' + m + ']' for m in r['mech'])}")
        hits = found(r)
        if hits:
            for k, where in hits.items():
                more = f" and {len(where) - 4} more" if len(where) > 4 else ""
                print(f"      found: {feat_name.get(k, k)}, in {', '.join(where[:4])}{more}")
        else:
            print(f"      found: in no function of the project itself, only in other code that {r['entries']} of its entry points and reads run")

    if first:
        print(f"\nScheduled or live, touching this code, without an answer ({len(first)}):")
        for r in first:
            show(r)
    else:
        print("\nEvery scheduled or live change that touches this code has an answer.")
    if rest:
        if a.all:
            print(f"\nCandidates, research directions and declined proposals without an answer ({len(rest)}):")
            for r in rest:
                show(r)
        else:
            by = {}
            for r in rest:
                by[r["firm"]] = by.get(r["firm"], 0) + 1
            print("\nNot scheduled, touching this code, without an answer: " +
                  ", ".join(f"{n} {k}" for k, n in sorted(by.items(), key=lambda kv: firm_rank.get(kv[0], 9))) + " (--all lists them).")
    # a proposal its fork declined owes no answer, and it is still a draft that a later fork can take: name the ones
    # that would meet a feature of this code, so that no design leans on what they would remove
    declined = [r for r in R["rows"] if r["firm"] == "declined" and r["state"] == "nothing" and found(r)]
    if declined:
        print(f"\nDeclined for the fork named, still drafts a later fork can take, and they would meet this code ({len(declined)}). "
              "No answer is owed;\ndo not build on what they would remove:")
        for r in declined:
            hits = found(r)
            k = next(iter(hits))
            print(f"  {r['key']}: {r['title']} (meets: {feat_name.get(k, k)}, in {', '.join(hits[k][:3])})")
    st = s["states"]
    print(f"\nanswered {st.get('answered', 0) + st.get('tied', 0)}, without an answer {st.get('owed', 0)}, "
          f"touching nothing the scan found {st.get('untouched', 0)}, no answer needed (not observable, or declined) {st.get('nothing', 0)}")
    print("\n" + roadmap.expiry_line(R))
    gate = next((g for g in R["horizon"]["gates"] if g["key"] == R["horizon"]["expiry"]), None)
    for x in (gate["broken"] + gate["open"] + gate["also"] if gate else []):
        r = R["rows"][x["row"]] if x["row"] is not None else None
        if "point" in x:                           # one point of the document, once, with every change it names here
            p = R["points"][x["point"]]
            names = ", ".join(R["rows"][i]["key"] for i in p["rows"])
            print(f"  {written['names']['forkExposure']}:{p['line']}  still to check: {x['title']}" + (f" (it names {names})" if names else " (it names no change of the registry)"))
        elif r["state"] != "owed":                 # an answer that is there and does not hold: say which, and why
            print(f"  {r['key']}  {r['title']}: {x['why']}")
    if first:
        print("For each row: write the test and name it in `tests`, or write in `note` why the row changes nothing here.")
        groups = {}
        for r in first:
            for mid in r["mech"]:
                if mech_by[mid]["entries"]:
                    groups.setdefault(mid, []).append(r["key"])
        if len(first) > len(groups):
            print(f"These {len(first)} rows touch this code through {len(groups)} mechanisms. One answer under `mechanisms` in {t['file']}")
            print("covers every row of its mechanism that has no answer of its own (a row that touches this code through two")
            print("mechanisms needs both):")
            for mid, keys in sorted(groups.items(), key=lambda kv: -len(kv[1])):
                print(f"  [{mid}] {mech_title.get(mid, mid)}: {len(keys)} row{'s' if len(keys) != 1 else ''}")
    sys.exit(1 if bad or (a.strict and first) else 0)


if __name__ == "__main__":
    main()
