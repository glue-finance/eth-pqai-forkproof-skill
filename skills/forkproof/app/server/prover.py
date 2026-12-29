"""Runs one layer of proofs, when a person or an AI asks for it with `scripts/proofs.py`, and says what came out.

The review app never imports this module: no page and no reading of a project starts a prover. It downloads nothing: a Lean
project whose packages or whose version of Lean are not on this computer is refused, with the command that fetches them. A tool
that sends the code to a service (Certora) is never started.

What an answer is worth is read from what the tool wrote, statement by statement, and never from the fact that it ended:
Halmos ends well too when it found no path that lands, or when it stopped at a limit. A statement the tool does not name is "not
decided".
"""
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time

import proofs

LIMIT = 600                                          # seconds for one layer
SOUND = {"propext", "Classical.choice", "Quot.sound"}         # the three axioms of Lean itself
MOST_OUT = 8000000
WORST = {"refuted": 0, "hole": 1, "undecided": 2, "proved": 3}


class Refused(Exception):
    """The layer cannot run here. The text says why, and what to do."""


def _colours(text):
    return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)


def start(argv, cwd, seconds, env=None, errors=True):
    """(the exit code or None when the time ran out, everything it printed). Only the program started here is stopped, with the
    programs it started itself. `errors=False` leaves out what it says beside its answer."""
    with tempfile.TemporaryFile() as out:
        try:
            p = subprocess.Popen(argv, cwd=cwd, env=dict(os.environ, COLUMNS="400", NO_COLOR="1", **(env or {})), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT if errors else subprocess.DEVNULL, start_new_session=True)
        except OSError as e:
            raise Refused(f"`{argv[0]}` could not start: {e.strerror}")
        try:
            code = p.wait(timeout=max(1, seconds))
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as stopped:
            code = None
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(p.pid, sig)
                    p.wait(timeout=5)
                    break
                except (OSError, subprocess.TimeoutExpired):
                    continue
            if isinstance(stopped, KeyboardInterrupt):
                raise
        out.seek(0)
        return code, _colours(out.read(MOST_OUT).decode("utf-8", "replace"))


def version(argv):
    """The first line a tool says about itself, short, or "" when it says nothing."""
    try:
        out = subprocess.run(argv, capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
        return ""
    for line in _colours(out.stdout or out.stderr).split("\n"):
        if line.strip() and "/" not in line[:2]:
            line = re.sub(r"\s+", " ", line).strip()
            short = re.match(r"([A-Za-z][\w.+-]*),? \(?version v?([\w.+-]+)", line)          # `Lean (version 4.1.0, arm64-..., commit ...)`
            return f"{short.group(1)} {short.group(2)}" if short else line[:80]
    return ""


def _said(st, note="", **more):
    return dict({"is": st, "note": proofs._short(note, 300)}, **more)


# ── reading what a tool wrote ────────────────────────────────────────────────────────────────────────────────────────
def halmos(data, layer, printed=""):
    """{key of a statement: what Halmos says of it}, from its JSON. Exit codes of one check: 0 no counterexample, 1 a counterexample,
    2 the solver's time ran out, 3 a path it could not follow, 4 every path reverted, 5 it broke off."""
    have, out = {s["key"].split("#")[0]: s for s in layer["statements"]}, {}
    results = data.get("test_results") if isinstance(data, dict) else None
    for where, tests in (results.items() if isinstance(results, dict) else ()):
        for t in tests if isinstance(tests, list) else ():
            if not isinstance(t, dict) or not isinstance(t.get("name"), str):
                continue
            key = f"{where}.{t['name'].split('(')[0]}"
            if key not in have:
                continue
            paths = t.get("num_paths") if isinstance(t.get("num_paths"), list) and len(t["num_paths"]) == 3 else None
            code, cut = t.get("exitcode"), t.get("num_bounded_loops")
            if code == 0 and not (paths and isinstance(paths[1], int) and paths[1] > 0):
                got = _said("undecided", "The tool names no path that landed, so nothing says that anything was checked.")
            elif code == 0 and paths[2]:
                got = _said("undecided", f"{paths[2]} paths were not followed.")
            elif code == 0 and re.search(re.escape(t["name"]) + r": incomplete execution due to the specified limit", printed):
                got = _said("undecided", "It stopped at a limit of its settings (`width` or `depth`) before it had followed every path.")
            elif code == 0 and cut:
                got = _said("proved", f"{cut} loop{'s' * (cut != 1)} would have gone on past the bound: proved for up to that many turns, and not for more.", cut=cut)
            elif code == 0:
                got = _said("proved", f"{paths[0]} paths followed, {paths[1]} of them to their end." + ("" if cut == 0 else " The tool does not say whether a loop was cut."), **({"cut": 0} if cut == 0 else {}))
            elif code == 1:
                models = [m for m in t.get("models") or [] if isinstance(m, dict)]
                sure = [m for m in models if m.get("is_valid") is True]
                vals = [f"{v.get('variable_name')} = {v.get('value')}" for v in ((sure or [{}])[0].get("model") or {}).values() if isinstance(v, dict)]
                got = _said("refuted", "False for " + ", ".join(vals[:6]) + (f" and {len(vals) - 6} more values" if len(vals) > 6 else "") + "." if vals else "A counterexample was found.") if sure \
                    else _said("undecided", "The tool found values it is not sure of itself.")
            else:
                got = _said("undecided", {2: "The solver's time ran out.", 3: "There is a path the tool cannot follow.", 4: "Every path reverted, so nothing was checked."}.get(code, "The tool broke off."))
            for s in layer["statements"]:            # two checks with one name and other inputs: the worse answer stands for both
                if s["key"].split("#")[0] == key:
                    out[s["key"]] = got if s["key"] not in out or WORST[got["is"]] < WORST[out[s["key"]]["is"]] else out[s["key"]]
    return out


def named(printed, layer):
    """What a tool that prints `[PASS] check_x(...)` says of each statement it names. A name two contracts share is taken only when
    every line about it says the same."""
    out = {}
    for s in layer["statements"]:
        said = set(re.findall(r"\[(PASS|FAIL|TIMEOUT|ERROR|UNKNOWN)[^\]]*\]\s*" + re.escape(s["name"]) + r"\s*\(", printed))
        if said:
            out[s["key"]] = _said("proved", "The tool printed PASS for it.") if said == {"PASS"} else _said("refuted", "The tool printed FAIL for it.") if "FAIL" in said else _said("undecided", f"The tool printed {sorted(said)[0]} for it.")
    return out


def lean(printed, names):
    """{statement: what Lean says}, from its messages, one JSON object a line. `names`: {the name as Lean knows it: key}."""
    out, errors = {}, []
    for line in printed.split("\n"):
        if not line.startswith("{"):
            continue
        try:
            m = json.loads(line)
        except ValueError:
            continue
        said = m.get("data") if isinstance(m, dict) and isinstance(m.get("data"), str) else ""
        if m.get("severity") == "error":
            errors.append(f"line {(m.get('pos') or {}).get('line', '?')}: {said}")
        got = re.match(r"'([^\n]+)' (?:depends on axioms: \[([^\]]*)\]|does not depend on any axioms)", said)
        if not got:
            continue
        name = re.sub(r"^_private\..*?\.0\.", "", got.group(1))
        if name not in names:
            continue
        axioms = [x.strip() for x in (got.group(2) or "").split(",") if x.strip()]
        beyond = [x for x in axioms if x not in SOUND]
        if "sorryAx" in axioms:
            out[names[name]] = _said("hole", "Its proof rests on a proof that is left open, here or in a statement it uses.")
        elif beyond:
            compiled = [x for x in beyond if re.match(r"Lean\.(?:ofReduce|trustCompiler)|.*\._native", x)]
            out[names[name]] = _said("hole", "It rests on " + ", ".join(f"`{x}`" for x in beyond[:4]) + (": compiled code decided a part, and the kernel did not check it." if compiled == beyond else ", which nobody proved."), axioms=axioms)
        else:
            out[names[name]] = _said("proved", "The kernel checked every step." + (" It rests on Lean's own axioms: " + ", ".join(f"`{x}`" for x in axioms) + "." if axioms else " It rests on no axiom."), axioms=axioms)
    for name, key in names.items():
        if key not in out:
            out[key] = _said("undecided", "Lean did not answer for it" + (f". The first error of the file: {errors[0]}" if errors else "."))
    return out


def smtchecker(code, printed, layer):
    """The SMTChecker names what is wrong, by its line, and only counts what holds. A statement is proved when nothing at all is
    left undecided."""
    out, sts = {}, layer["statements"]
    broken = set(re.findall(r"Assertion violation happens here(?:(?!\bWarning|\bError)[\s\S])*?-->\s*([^\s:]+):(\d+):", printed))
    unsure = re.search(r"might happen here|could not be proved|analysis was not possible|not available|No Horn solver|solver.{0,40}not found|cannot be solved", printed)
    safe = sum(int(x) for x in re.findall(r"(\d+) verification condition\(s\) proved safe", printed))
    for s in sts:
        if (s["file"], str(s["line"])) in broken:
            out[s["key"]] = _said("refuted", "The checker found values that break it.")
    left = [s for s in sts if s["key"] not in out]
    for s in left:
        out[s["key"]] = _said("proved", "The checker says that every condition it looked at holds.") if code == 0 and not unsure and safe >= len(left) \
            else _said("undecided", "The checker could not decide every condition, and does not say which." if unsure else "The checker did not say that it was proved.")
    return out


def tlc(printed, layer):
    """One run of TLC for one settings file: `printed` is everything it said, `layer` holds the statements of that file only."""
    broken = set(re.findall(r"(?:Invariant|Action property|Temporal property|property)\s+(\w+)\s+is violated", printed))
    whole = "Model checking completed. No error has been found." in printed
    return {s["key"]: _said("refuted", "The tool found a run of the design that breaks it.") if s["name"] in broken
            else _said("proved", "Every state of this small case was walked.") if whole and s["kind"] != "theorem"
            else _said("undecided", "The tool did not walk every state." if s["kind"] != "theorem" else "This tool does not check a written proof.") for s in layer["statements"]}


# ── running ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def _first_line(printed, *wants):
    for line in printed.split("\n"):
        if any(re.search(w, line) for w in wants):
            return proofs._short(re.sub(r"\S*/(?:tmp|T|var)/\S*", "a file of the run", line), 200)
    return ""


def _here(text, project):
    """What a tool said, without the address of a folder of this computer."""
    for path in sorted({os.path.realpath(project.root), project.root, os.path.expanduser("~")}, key=len, reverse=True):
        text = text.replace(path, "." if path != os.path.expanduser("~") else "~") if len(path) > 3 else text
    return text


def run(project, index, layer, only=(), limit=LIMIT):
    """Run one layer: {"command", "tool", "own", "outcome", "statements": {key: {"is", "note", ...}}}. Raises Refused."""
    text, frm = proofs.command(project, layer)
    if frm == "never":
        raise Refused(f"{layer['name']} sends the project's code to a service and needs a key, so Forkproof does not start it. Run it yourself:\n  {text}\nThen write down what the service said: proofs.py --record {layer['id']} --outcome proved --by NAME")
    if not text:
        raise Refused(f"Forkproof knows no command for {layer['name']} here. Write the project's own in .forkproof/config.json: {{\"formal\": {{\"commands\": {{\"{layer['id']}\": \"...\"}}}}}}")
    if only and layer["tool"] != "halmos":
        raise Refused("--only picks single checks of Halmos. Every other tool runs its layer as a whole.")
    until = time.monotonic() + limit
    home = os.path.join(project.root, layer["home"])
    left = lambda: until - time.monotonic()
    with tempfile.TemporaryDirectory(prefix="forkproof-proofs-") as tmp:
        code, printed, got, tool = 0, "", {}, ""
        if frm == "settings":
            code, printed = start(["bash", "-c", text], project.root, left())
            got = named(printed, layer)
            tool = version([layer["tool"], "--version"]) if layer["tool"] in ("halmos", "hevm", "kontrol") and shutil.which(layer["tool"]) else ""
            if code == 0 and layer["speaks"] == "model" and layer["tool"] != "lean":
                for s in layer["statements"]:
                    got.setdefault(s["key"], _said("proved", "The project's own command checks the layer as a whole, and ended well. It does not name this statement."))
        elif layer["tool"] != "lean":
            code, printed, got, tool, text = _usual(project, layer, text, only, home, tmp, left)
        if layer["tool"] == "lean":
            c2, more, tool = _lean(project, layer, text if frm != "settings" else "", home, tmp, left)
            got.update(more)
            code = code if code != 0 else c2
        for s in layer["statements"]:
            if s["key"] not in got and (not only or s["name"] in only):
                got[s["key"]] = _said("undecided", f"The run was stopped after {limit} seconds." if code is None else
                                      "The command ended well and did not name this statement." if code == 0 else "The tool gave no answer for it. " + _first_line(printed, r"^\s*(?:ERROR|Error|error)", r"(?i)\berror\b|failed"))
    got = {k: v for k, v in got.items()}
    for v in got.values():
        v["note"] = _here(v["note"], project)
    n = {k: sum(1 for v in got.values() if v["is"] == k) for k in WORST}
    said = ", ".join(f"{n[k]} {w}" for k, w in (("proved", "proved"), ("refuted", "with a counterexample"), ("undecided", "not decided"), ("hole", "with a hole")) if n[k]) or "no statement"
    ended = f"stopped after {limit} seconds" if code is None else "the command ended well" if code == 0 else f"the command ended with {code}"
    return {"command": text, "tool": tool or layer["name"], "own": frm == "settings", "outcome": f"{said}; {ended}.", "statements": got, "ok": code == 0 and n["proved"] == len(got)}


def _need(tool, what):
    if not shutil.which(tool):
        raise Refused(f"`{tool}` is not on this computer, so {what} did not run. Forkproof installs nothing.")


def _usual(project, layer, text, only, home, tmp, left):
    """The tool's usual command: (exit code, what it printed, its answers, its version, the command as text)."""
    name = layer["tool"]
    if name == "halmos":
        _need("halmos", "the symbolic checks")
        _need("forge", "the symbolic checks")
        kept = os.path.join(tmp, "result.json")
        argv = ["halmos", "--match-contract", re.search(r"'([^']*)'", text).group(1)]
        if only:
            pick = "^(" + "|".join(re.escape(x) for x in only) + r")\("
            argv, text = argv + ["--match-test", pick], f"{text} --match-test '{pick}'"
        # a build of its own, outside the project. Halmos cannot follow the way newer versions of forge link the contracts of a test
        env = {"FOUNDRY_OUT": os.path.join(tmp, "out"), "FOUNDRY_CACHE_PATH": os.path.join(tmp, "cache"), "FOUNDRY_DYNAMIC_TEST_LINKING": "false", "FOUNDRY_LINT_LINT_ON_BUILD": "false"}
        code, printed = start(argv + ["--forge-build-out", os.path.join(tmp, "out"), "--json-output", kept, "--no-status"], project.root, left(), env)
        try:
            with open(kept, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            data = {}
        return code, printed, halmos(data, layer, printed), version(["halmos", "--version"]), text
    if name == "hevm":
        _need("hevm", "the symbolic checks")
        code, printed = start(["hevm", "test"], project.root, left())
        return code, printed, named(printed, layer), "hevm " + version(["hevm", "version"]), text
    if name == "smtchecker":
        _need("forge", "the checker")
        env = {"FOUNDRY_OUT": os.path.join(tmp, "out"), "FOUNDRY_CACHE_PATH": os.path.join(tmp, "cache"), "FOUNDRY_LINT_LINT_ON_BUILD": "false"}
        code, printed = start(["forge", "build", "--force"], project.root, left(), env)
        return code, printed, smtchecker(code, printed, layer), f"solc {project.solc_version}" if project.solc_version else version(["forge", "--version"]), text
    if name == "tla":
        _need("tlc", "the design")
        got, printed, worst = {}, "", 0
        for cfg in layer["settings"]:
            base = os.path.basename(cfg)[:-4]
            code, said = start(["tlc", "-metadir", os.path.join(tmp, base), "-config", f"{base}.cfg", f"{base}.tla"], home, left())
            printed, worst = printed + said, worst if code == 0 else code
            got.update(tlc(said, dict(layer, statements=[s for s in layer["statements"] if any(f"`{cfg}`" in b for b in s["bounds"])])))
            if code is None:
                return None, printed, got, "TLC", text
        return worst, printed, got, "TLC", text
    first = text.split()[0]
    _need(first, layer["name"])
    argv = text.split()
    if first == "coqc":
        argv = ["coqc", "-q", "-no-glob", "-o", os.path.join(tmp, os.path.basename(argv[-1]) + "o"), argv[-1]]
    code, printed = start(argv, home, left())
    got = {s["key"]: _said("proved", "The tool checked the layer as a whole, and ended well.") for s in layer["statements"]} if code == 0 else {}
    return code, printed, got, version([first, "version" if first == "isabelle" else "--version"]), text


def _lean(project, layer, build, home, tmp, left):
    """Build the project, then ask Lean itself, file by file, for the axioms of every statement: a proof left open anywhere under a
    statement shows there, whatever hides it in the text."""
    workspace = any(os.path.basename(p).startswith("lakefile.") for p in layer["settings"])
    tool = "lake" if workspace else "lean"
    _need(tool, "the proofs")
    _have_lean(project, layer, home)
    code = 0
    if build and workspace:
        code, _printed = start(["lake", "build"], home, left())
    got = {}
    for n, rel in enumerate(layer["files"]):
        names = {s["name"]: s["key"] for s in layer["statements"] if s["file"] == rel}
        if not names or left() <= 0:
            continue
        at = os.path.join(tmp, f"Ask{n}.lean")
        with open(at, "w", encoding="utf-8") as fh:
            fh.write((project._read(os.path.join(project.root, rel)) or "") + "\n\n" + "".join(f"#print axioms {x}\n" for x in names))
        c, printed = start(["lake", "lean", at, "--", "--json"] if workspace else ["lean", "--json", at], home, left())
        if c is None:
            return None, got, version([tool, "--version"])
        got.update(lean(printed, names))
    return (None if left() <= 0 else code), got, version(["lean", "--version"])


def _have_lean(project, layer, home):
    """Refuse where a run would download something."""
    wants = (project._read(os.path.join(home, "lean-toolchain")) or "").strip()
    elan = os.environ.get("ELAN_HOME") or os.path.join(os.path.expanduser("~"), ".elan")
    if wants and os.path.isdir(os.path.join(elan, "toolchains")):
        folder = wants.replace("/", "--").replace(":", "---")
        if re.fullmatch(r"[\w.\-]+", folder) and not os.path.isdir(os.path.join(elan, "toolchains", folder)):
            raise Refused(f"The proofs name the version `{wants}` of Lean, and it is not on this computer. Forkproof downloads nothing. To fetch it yourself: elan toolchain install {wants}")
    lock = project._read_json(os.path.join(home, "lake-manifest.json"))
    packages = [p.get("name") for p in (lock.get("packages") if isinstance(lock, dict) and isinstance(lock.get("packages"), list) else []) if isinstance(p, dict) and p.get("type") != "path"]
    where = os.path.join(home, str((lock or {}).get("packagesDir") or ".lake/packages")) if isinstance(lock, dict) else ""
    gone = [p for p in packages if isinstance(p, str) and not os.path.isdir(os.path.join(where, p))]
    if gone:
        raise Refused(f"The proofs need the packages {', '.join(f'`{proofs._short(x, 40)}`' for x in gone[:6])}, which are not in `{proofs._short(os.path.relpath(where, home), 60)}`. Forkproof downloads nothing. To fetch them yourself: lake exe cache get, or lake build, in `{layer['home'] or '.'}`")


def compare(project, layer, entry, limit=LIMIT):
    """Does the file of vectors hold exactly what the model prints? (True, False or None when it did not run, one sentence)."""
    if layer["tool"] == "lean":
        _need("lake" if any(os.path.basename(p).startswith("lakefile.") for p in layer["settings"]) else "lean", "the model")
        _have_lean(project, layer, os.path.join(project.root, layer["home"]))
    code, printed = start(["bash", "-c", entry["print"]], os.path.join(project.root, layer["home"]), limit, errors=False)
    if code != 0:
        return None, f"`{entry['print']}` " + ("was stopped" if code is None else f"ended with {code}") + ", so the model's answers were not compared."
    try:
        with open(os.path.join(project.root, entry["file"]), encoding="utf-8", errors="replace") as fh:
            same = fh.read().split() == printed.split()
    except OSError:
        return None, f"`{entry['file']}` is not there."
    return same, f"`{entry['file']}` holds exactly what the model prints." if same else f"`{entry['file']}` does not hold what the model prints: `{entry['print']}`. The test that reads it checks the contract against other answers than the model's."
