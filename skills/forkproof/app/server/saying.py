"""What only a person can say: the lines of the box "Only you can say this", and the one writer of a line they confirm.

A fact that is in no contract, in no run of the tests and in no file of the folder is asked of the builder, and of nobody
else. `folder.py` prepares each of those as a whole sentence, filled in from what the folder shows, with the place it is
kept at in `.forkproof/dependencies.json`. The page shows the sentence; a person confirms it, picks its second wording, or
writes their own words in its place.

`write` is strict on purpose, because it writes a statement under the builder's name:

  the line is read again from the folder here   the page sends the question and the person's words, never where a value is
                                                kept or what shape it has
  a line with a blank in it is refused          `ADDRESS-OF-THE-CONTRACT` is nobody's statement yet
  a written answer is never replaced            the file already holds this answer with its reason: it is changed there,
                                                by whoever wrote it
  a file that cannot be read is left alone      a broken file is corrected by a person, never overwritten
"""
import datetime
import json
import os

import folder

FILE = os.path.join(".forkproof", "dependencies.json")


def _has(told, key):
    """Does the file already hold what this line would write, with a reason of its own?"""
    if key.startswith("crops."):
        had = told.get("crops") if isinstance(told.get("crops"), dict) else {}
        had = had.get(key[6:])
        return isinstance(had, dict) and bool(str(had.get("why", "")).strip() or had.get("since") or had.get("days"))
    return told.get("complete") is True or bool(told.get("dependencies"))


def lines(project, answers):
    """The lines that wait for a person, each once: [{id, ids, titles, says, needs, blank, or, own}].

    `answers`: the questions of the CROPS page as `crops.py` made them, each with the `confirm` line the folder prepared.
    Two questions that wait for one sentence (no part outside the contracts: nothing to publish, and nothing a user needs)
    are one line. `own`: the person may write their own words in its place (an answer with a reason; `answer`, `since` and
    `why` are what the line keeps as it stands); the list of the parts is confirmed as it stands, or written in the file."""
    out, seen = [], {}
    for q in answers:
        c = q.get("confirm")
        if not c or q.get("said"):
            continue
        k = (c["key"], c["says"])
        if k in seen:
            seen[k]["ids"].append(q["id"])
            seen[k]["titles"].append(q["title"])
            continue
        own = c["key"].startswith("crops.")
        kept = lambda v: {k: v[k] for k in ("answer", "since", "why") if k in v} if own and isinstance(v, dict) else {}
        row = {"id": q["id"], "ids": [q["id"]], "titles": [q["title"]], "says": c["says"], "needs": c.get("needs", ""), "blank": c.get("blank") or [],
               "or": dict(kept(c["or"]["value"]), says=c["or"]["says"], blank=c["or"].get("blank") or []) if c.get("or") else None,
               "own": own, **kept(c["value"])}
        seen[k] = row
        out.append(row)
    return out


def write(project, body):
    """Keep one confirmed line in `.forkproof/dependencies.json`. {"ok": True}, or {"ok": False, "error": why}."""
    qid = str(body.get("id", ""))[:40]
    line = (folder.run(project)["answers"].get(qid) or {}).get("confirm")
    if not line:
        return {"ok": False, "error": "No line waits for a person on this question."}
    other = body.get("other") is True
    if other and not line.get("or"):
        return {"ok": False, "error": "This line has no second wording."}
    path = os.path.join(project.root, FILE)
    told = project._read_json(path)
    if told is None and os.path.exists(path):
        return {"ok": False, "error": f"`{FILE}` could not be read as JSON. Correct the file first: nothing was written."}
    told = told if isinstance(told, dict) else {}
    key = line["key"]
    if _has(told, key):
        return {"ok": False, "error": f"`{FILE}` already holds this answer, with its reason. Change it there: nothing was written."}
    line = json.loads(json.dumps(line))
    value = (line["or"] if other else line)["value"]
    own = {k: body[k] for k in ("why", "answer", "since") if k in body}
    if own and not key.startswith("crops."):
        return {"ok": False, "error": f"The list of the parts is confirmed as it stands, or written by hand in `{FILE}`."}
    if "why" in own:
        why = " ".join(str(own["why"]).split())[:1200]
        if len(why) < 12:
            return {"ok": False, "error": "Write the reason as a whole sentence."}
        value["why"] = why
    if "answer" in own and "answer" in value:
        if own["answer"] not in ("yes", "partly", "no"):
            return {"ok": False, "error": "The answer is yes, partly or no."}
        value["answer"] = own["answer"]
    if "since" in own and "since" in value:
        try:
            day = datetime.date.fromisoformat(str(own["since"]).strip())
        except ValueError:
            return {"ok": False, "error": "Write the day like 2026-03-01."}
        if day > datetime.date.today():
            return {"ok": False, "error": "That day has not come yet."}
        value["since"] = day.isoformat()
    try:
        out = folder.merge(told, line, other)
    except ValueError as e:
        return {"ok": False, "error": str(e)[0].upper() + str(e)[1:] + "."}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
        fh.write("\n")
    os.replace(tmp, path)
    return {"ok": True}
