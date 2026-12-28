"""Who answered a question: every answer the app shows says where it comes from.

Five kinds, tried in this order. The first four need no person; the app asks a person only for the fifth.

    code      Proved by the code     decided from the compiler's tree, with the lines it rests on. It is worked out again
                                     at every run, so it is never out of date
    run       Seen in a run          decided from what the tests really executed
    folder    Found in the folder    read from a file of the project (a deploy record, the git remote, a manifest), with
                                     the file named
    ai        Read by an AI          the code could not settle it, so the AI that runs the skill read the place and wrote
                                     why
    builder   Said by the builder    a fact that is nowhere in the folder

An automatic answer is never an optimistic one. One that says "fine" carries its proof: the lines it rests on, each with
what that line shows. When one step could not be followed there is no proof, and the answer is `stuck`: the one line the
reader could not follow, and why. Nothing else is said about such a place.
"""

KINDS = [
    {"id": "code", "title": "Proved by the code",
     "says": "Decided from the compiler's tree, with the lines it rests on. Worked out again at every run, so it is never out of date."},
    {"id": "run", "title": "Seen in a run", "says": "Decided from what the tests really executed."},
    {"id": "folder", "title": "Found in the folder", "says": "Read from a file of the project, which is named beside the answer."},
    {"id": "ai", "title": "Read by an AI", "says": "The code could not settle it: the AI that runs the skill read the place and wrote why."},
    {"id": "builder", "title": "Said by the builder", "says": "A fact that is nowhere in the folder. The only kind that asks a person."},
]
IDS = [k["id"] for k in KINDS]


def line(file, line, says, text=""):
    """One line a proof rests on: where it is, what it shows, and the line's own text when the caller has it."""
    out = {"file": file or "", "line": int(line or 0), "says": says}
    if text:
        out["text"] = text.strip()[:240]
    return out


def proved(says, lines, kind="code"):
    """An answer the reader decided by itself: one sentence, and the lines it rests on. An answer with no line is no
    proof, and this refuses to make one."""
    lines = [x for x in lines if x and x.get("says")]
    if not lines:
        raise ValueError("a proof needs at least one line it rests on")
    return {"from": kind, "decided": True, "says": says, "lines": lines}


def stuck(file, line_, why, text=""):
    """The reader could not decide: the one step it could not follow."""
    return {"from": "code", "decided": False, "stuck": line(file, line_, why, text)}


def written(answer):
    """Who wrote an answer kept in the project's own files: one written in the page has no `by` and is the builder's;
    one written through the command line names who wrote it, and is an AI's unless that name says a person."""
    by = str((answer or {}).get("by") or "").strip()
    if not by or by.lower().startswith(("the builder", "a person", "human")):
        return "builder"
    return "ai"
