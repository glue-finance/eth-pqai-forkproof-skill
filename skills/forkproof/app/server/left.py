"""What the review still waits for, sorted by who can answer it: the text of `review.py --left`.

A question the code settles is not here: its proof is on the page. What is left has two readers, and they are never mixed:

  the AI that runs the skill    every place an audit check asks about and no proof settled, with the code of its function,
                                the line the reader stopped at, and the command that writes the answer; the values of a key
                                the reader lost on one line; the questions of CROPS that are not decided; the rows of the
                                auditors' lists without an answer
  the builder                   the lines of the box "Only you can say this". The AI shows them to the person and writes
                                none of them: a fact that is in no file cannot be read, only known

An AI's answer is a note under its own name (`--by`), which the page shows as "Read by an AI". It says what was read and what
that showed. A place that looks like a bug is answered as an issue, never as fine.
"""
import os

import checks

MOST = 70                # the lines of one function printed at most: around the place, when the function is longer


def _n(n, one, many=None):
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def _code(project, file, first, last, marks):
    """The lines `first`..`last` of a file of the project, numbered, with `>` before each line of `marks`."""
    try:
        with open(os.path.join(project.root, file), encoding="utf-8", errors="replace") as fh:
            text = fh.read().split("\n")
    except OSError:
        return []
    first, last = max(1, first), min(len(text), last)
    if last - first + 1 > MOST and marks:                           # a long function: the lines around the place
        mid = min(marks)
        first, last = max(first, mid - MOST // 2), min(last, mid + MOST // 2)
    return ["```solidity"] + [f"{'>' if n in marks else ' '}{n:5d}  {text[n - 1].rstrip()[:220]}" for n in range(first, last + 1)] + ["```"]


def _place(project, fns, h):
    """The code a place of the audit checks stands in: its function, or a few lines around it."""
    f = fns.get(str(h.get("fn"))) if h.get("fn") is not None else None
    marks = set(h.get("lines") or [h["line"]])
    if f and f.get("file") == h["file"] and f.get("line") and f.get("endLine"):
        return _code(project, h["file"], f["line"], f["endLine"], marks)
    return _code(project, h["file"], h["line"] - 6, h["line"] + 10, marks) if h.get("file") and h.get("line") else []


def run(data, project, by="NAME-OF-THE-AI", first=0):
    """The whole text, as Markdown lines joined. `first`: print that many places of the audit checks, and count the rest."""
    c, fns = data["checks"], data["index"]["functions"]
    rules = {x["id"]: x for x in c["rules"]}
    fails, looks = checks.waiting(c["hits"], c.get("asks") or [])
    L = ["# What is left, and who answers it", ""]
    s = c["summary"]
    L += [f"The code settled {_n(s.get('proved', 0), 'place')} of the audit checks by itself; {_n(s['answered'], 'place has', 'places have')} a written answer. "
          "What follows is everything else. Answer a place only after reading its code: say what you read and what it showed, in one or two sentences.", ""]

    # ── the audit checks ──
    waits = fails + looks
    L += [f"## For the AI: {_n(len(waits), 'question')} of the audit checks", ""]
    if not waits:
        L += ["Nothing waits.", ""]
    for h in waits[:first or len(waits)]:
        group = bool(h.get("places"))
        rule = rules.get(h["rule"]) or {"title": "one answer for several places", "rule": "", "ref": ""}
        L += [f"### {h['rule']} {rule['title']}: `{h.get('short') or h.get('contract')}` ({h['file']}:{h['line']})", ""]
        if group:
            L += [f"One answer settles {_n(len(h['places']), 'place')}. The question: {h['asks']} {h.get('why', '')}".strip(), ""]
        else:
            L += [(("It breaks the rule. " if h["sev"] == "fail" else "") + f"The rule: {rule['rule']}").strip() + (f" Reference: `{rule['ref']}`." if rule.get("ref") else ""), ""]
            if h.get("msgs"):
                L += ["What the check saw: " + "; ".join(h["msgs"]) + ".", ""]
        stuck = (h.get("stuck") or {}).get("stuck")
        if stuck:
            L += [f"The code alone did not settle it. The reader stopped at {stuck['file']}:{stuck['line']}: {stuck['says']}", ""]
        if (h.get("answer") or {}).get("stale"):
            L += [f"It was answered on {h['answer'].get('at') or 'an unknown day'}, and the code changed since: read it again. The answer of then: {h['answer'].get('note', '')}", ""]
        L += _place(project, fns, h) + [""]
        name = (h.get("short") or h.get("contract") or "").split(" + ")[0]
        L += ["Write the answer:", "", "```", f'python3 review.py . --answer {h["rule"]} {name} --ok --note "what you read, and why it is right here" --by "{by}"',
              f'python3 review.py . --answer {h["rule"]} {name} --issue --note "what is wrong" --by "{by}"', "```", ""]

    if first and len(waits) > first:
        L += [f"{_n(len(waits) - first, 'more question waits', 'more questions wait')}: answer these, and run the command again.", ""]

    # ── what each key can do: the lines the reader lost ──
    pw = (data.get("crops") or {}).get("powers") or {}
    lost = [v for v in pw.get("values") or [] if v.get("answer") == "unknown"]
    if lost:
        L += [f"## For the AI: {_n(len(lost), 'value')} of a key the reader could not follow to the end", "",
              "Each is a stored value a key of the project can write. The reader followed it to every line that reads it but the ones below. Read what happens to the value "
              "there, and tell the person: the answer to \"Limited powers\" is theirs to write, with your reading as its reason.", ""]
        for v in lost:
            L += [f"### `{v['name']}`", "", v["says"], ""]
            for l in v.get("stuck") or []:
                L += [f"- {l['file']}:{l['line']}: {l['says']}"] + _code(project, l["file"], l["line"] - 4, l["line"] + 4, {l["line"]})
            L.append("")

    # ── the questions of CROPS that nobody decided ──
    open_ = [q for p in (data.get("crops") or {}).get("properties") or [] for q in p["questions"] if q["answer"] == "unknown" and not q.get("confirm") and q["id"] != "C-KEY"]
    if open_:
        L += [f"## For the AI: {_n(len(open_), 'question')} of CROPS not decided", ""]
        for q in open_:
            L += [f"- **{q['id']} {q['title']}**: {q['q']} What was read: {q['text']}"]
        L += ["", "Read the places each one names. An answer is written to `.forkproof/dependencies.json` under `crops`, with its reason; `references/design/crops.md` shows the shape.", ""]

    # ── the auditors' lists ──
    au = data.get("auditors") or {}
    rows = (au.get("summary") or {}).get("open", 0)
    if rows:
        L += [f"## For the AI: {_n(rows, 'row')} of the sweep and the auditors' lists without an answer", "",
              "`python3 auditors.py . --next 20` prints the next rows: what must hold, what to try, where to read, and the tests that ran that code. "
              "A row nobody can answer honestly stays empty.", ""]

    # ── the builder ──
    say = data.get("say") or []
    L += [f"## For the builder, and nobody else: {_n(len(say), 'line')}", ""]
    if not say:
        L += ["Nothing waits for the builder.", ""]
    else:
        L += ["These are facts that are in no contract, no run of the tests and no file of the folder. Show each line to the person and let them confirm or correct it, "
              "in the box \"Only you can say this\" of the review app. Do not write one of them yourself.", ""]
        for l in say:
            L += [f"- **{' / '.join(l['titles'])}**: {l['says']}" + (f" (to fill in: {', '.join(l['blank'])})" if l["blank"] else "")
                  + (f" What they have to know: {l['needs']}." if l.get("needs") else "")]
        L.append("")
    return "\n".join(L)
