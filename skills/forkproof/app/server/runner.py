"""Runs the project's tests with their traces, in parts, and keeps what they ran (seen.py). scripts/run_tests.py and the
button of the Tests page both start it. Nothing else does: a large suite takes long, so no reading of a project runs a test.

What a run does. It looks which test contracts have no up-to-date result, builds the project once with
`forge build`, and runs those contracts in parts of about a hundred tests, one `forge test --json -vvvv` after the other. A
large contract is cut into several parts; its invariants stay together, because forge runs them as one campaign. What a
part printed goes to a temporary file outside the project and is deleted once it is read. The result of a contract is
kept when all of its parts ran and no file it rests on changed meanwhile. What its tests were seen loading by name is compared
with what the source shows (rests.py, `missed`). A result an earlier version kept, and that is still of today, is written down
again as this version counts, with no test run for it.

What it may touch. It runs the project's own tests, which is the project's own code. They run under the default profile, with
none of the shell's `FOUNDRY_` settings, without `ffi` and with every file permission of the build configuration reduced
to reading: a test that calls another program or writes a file fails here, and shows nothing. When the configuration
allows either, forge gets a private copy of `foundry.toml` with both taken out, and forge itself is asked whether they
are. A test that lets itself write files, with a list of its own in a comment (`forge-config:`), is not run: forge puts that
list above every setting of a run. Gas snapshots are neither written nor compared. So a run writes in the project's build folders (forge's `out` and
`cache`) and under .forkproof/, and nowhere else. A test that asks a live chain for data still asks for it.

When it refuses. Two `forge` in one folder overwrite each other's build. A run holds a lock, so a second run of this kind
never starts; and before every part it looks at the processes of this computer for a `forge` whose working folder or
whose arguments name the project. It stops there, with a sentence that says which process it is. What it cannot see: a
`forge` started by hand in the middle of a part, and one in a container or on another computer that shares the folder.
"""
import datetime
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import tempfile
import threading
import time

import loads
import seen

UNREAD = "kept by another version of Forkproof, which reads a run in another way, so it is not used"
PART = 100                                      # tests in one call of forge: their traces are held in memory together
SAVE = 60                                       # seconds between two writes of the kept file during a long run
SEED = "0x1"                                    # the fuzz tests get the same inputs every time, unless the project fixes its own seed
LOCK = os.path.join(".forkproof", "cache", "running.lock")
HARMLESS = {"remappings", "re", "config", "co", "fmt", "tree", "tr", "completions", "help", "geiger", "--version", "-V", "--help", "-h"}
WRITES = re.compile(r"write", re.I)


class Refused(Exception):
    """The run does not start, or stops: one sentence for a person that says what to do."""


# ── is another forge at work in this folder? ─────────────────────────────────────────────────────────────────────────
def _ask(*args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=20, errors="replace")
    except (OSError, subprocess.SubprocessError):
        return None


def processes():
    """[(pid, its words)] of every `forge` that runs on this computer. Raises Refused when they cannot be listed."""
    if os.path.isdir("/proc/self"):
        rows = []
        for n in os.listdir("/proc"):
            if n.isdigit():
                try:
                    with open(f"/proc/{n}/cmdline", "rb") as fh:
                        rows.append((int(n), [w.decode("utf-8", "replace") for w in fh.read().split(b"\0") if w]))
                except OSError:
                    continue
    elif os.name == "nt":
        got = _ask("tasklist", "/FI", "IMAGENAME eq forge.exe", "/FO", "CSV", "/NH")
        if got is None or got.returncode:
            raise Refused("The processes of this computer could not be listed, so nobody can tell whether forge is at work in this folder.")
        rows = [(int(m.group(1)), ["forge"]) for m in re.finditer(r'"forge\.exe","(\d+)"', got.stdout, re.I)]
    else:
        got = _ask("ps", "-axo", "pid=,command=")
        if got is None or got.returncode or not got.stdout.strip():
            raise Refused("The processes of this computer could not be listed (`ps` did not answer), so nobody can tell whether forge is at work in this folder. "
                          "In a sandbox, start this from a plain terminal.")
        rows = []
        for line in got.stdout.split("\n"):
            pid, _, words = line.strip().partition(" ")
            if pid.isdigit():
                rows.append((int(pid), words.split()))
    return [(pid, words) for pid, words in rows if words and os.path.basename(words[0]).lower() in ("forge", "forge.exe")]


def folder_of(pid):
    """The working folder of a process, or None when it cannot be read."""
    try:
        return os.readlink(f"/proc/{pid}/cwd")
    except OSError:
        pass
    got = _ask("lsof", "-a", "-d", "cwd", "-p", str(pid), "-Fn") if os.name != "nt" else None
    names = [l[1:] for l in (got.stdout if got else "").split("\n") if l.startswith("n/")]
    return names[0] if names else None


def _inside(path, root):
    """Is a path the folder `root` or under it, whatever links and letter cases the two are written with?"""
    path = os.path.realpath(path)
    while True:
        try:
            if os.path.samefile(path, root):
                return True
        except OSError:
            pass
        up = os.path.dirname(path)
        if up == path:
            return False
        path = up


def at_work(root, rows=None, where=folder_of, mine=()):
    """The sentence that says which other forge uses this folder, or "" when none does. A forge whose folder cannot be read
    counts as one: the doubt stops the run, never the other program."""
    for pid, words in processes() if rows is None else rows:
        rest = [w for w in words[1:] if w]
        verb = next((w for w in rest if not w.startswith("-") or w in HARMLESS), "")
        if pid in mine or not rest or verb in HARMLESS:
            continue
        cwd = where(pid)
        if cwd is None:
            if len(words) > 1 and not _alive(pid):
                continue                                        # it ended between the two questions
            return f"A forge is running (process {pid}) and its folder cannot be read, so it may be this one. Wait until it ends, then start again."
        named = [w.partition("=")[2] if w.startswith("-") else w for w in rest]
        if _inside(cwd, root) or any(n and ("/" in n or os.sep in n or os.path.isdir(os.path.join(cwd, n))) and _inside(os.path.join(cwd, n), root) for n in named):
            said = " ".join(shlex.quote(w) for w in words)
            return f"Another forge is at work in this folder (process {pid}: `{said[:120]}`). Two of them overwrite each other's build. Wait until it ends, then start again."
    return ""


def _alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except OSError:
        return True


class Lock:
    """One run at a time in a project. The system lets go of the lock when the program that holds it ends, however it ends."""

    def __init__(self, project):
        self.path, self.fh = os.path.join(project.root, LOCK), None

    def take(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        fh = open(self.path, "a+", encoding="utf-8")
        try:
            if os.name == "nt":
                import msvcrt
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            fh.seek(0)
            who = re.search(r"\d+", fh.read() or "")
            fh.close()
            raise Refused("The tests of this project are already being run for Forkproof" + (f" (process {who.group(0)})" if who else "")
                          + ". Wait until that run ends, or stop it there.")
        fh.truncate(0)
        fh.write(f"process {os.getpid()}, since {time.strftime('%Y-%m-%d %H:%M')}\n")
        fh.flush()
        self.fh = fh

    def leave(self):
        if self.fh:
            self.fh.close()
            self.fh = None


# ── how forge is started ─────────────────────────────────────────────────────────────────────────────────────────────
def settings(shell=None):
    """The environment forge runs in: the shell's own, without its settings for forge. An address of a live chain stays."""
    env = {k: v for k, v in (os.environ if shell is None else shell).items() if not k.startswith(loads.OWN) or "RPC" in k or k == "FOUNDRY_DIR"}
    return dict(env, FORGE_SNAPSHOT_CHECK="false", FORGE_SNAPSHOT_EMIT="false", FORGE_SUPPRESS_SUCCESSFUL_TRACES="false", NO_COLOR="1")


def tame(text):
    """A build configuration with `ffi` off and every file permission reduced to reading."""
    text = re.sub(r"(?m)^(\s*(?:[\w.-]+\.)?ffi\s*=\s*)true\b", r"\1false", text)
    return re.sub(r"(\baccess\s*=\s*)(?:\"[^\"]*\"|'[^']*'|true)", lambda m: m.group(1) + ('"none"' if re.search(r"none|false", m.group(0)) else '"read"'), text)


def risky(config):
    """What the configuration forge answers with lets a test do beside reading files and calling contracts."""
    out = ["call other programs (`ffi`)"] if config.get("ffi") else []
    if any(p.get("access") is True or WRITES.search(str(p.get("access"))) for p in config.get("fs_permissions") or [] if isinstance(p, dict)):
        out.append("write files (`fs_permissions`)")
    return out


def parts_of(todo, names, size=PART):
    """The calls of forge that run these test contracts: [{"contracts": [keys], "tests": how many, "args": [...]}]. Small
    contracts share a call; one with more tests than a call holds is cut, and its invariants stay in one piece."""
    parts, bag = [], []
    short = lambda k: k.rsplit(":", 1)[1]

    def close():
        if bag:
            parts.append({"contracts": list(bag), "tests": sum(len(names[k]) for k in bag),
                          "args": ["--match-contract", "^(" + "|".join(sorted({short(k) for k in bag})) + ")$"]})
            bag.clear()

    for k in sorted(todo, key=lambda k: (short(k), k)):         # two contracts of one name go together: forge picks them by name
        if len(names[k]) <= size:
            if bag and sum(len(names[b]) for b in bag) + len(names[k]) > size and short(bag[-1]) != short(k):
                close()
            bag.append(k)
            continue
        close()
        kept = [n for n in names[k] if n.startswith(("invariant", "statefulFuzz"))]
        rest = [n for n in names[k] if n not in kept]
        for piece in ([kept] if kept else []) + [rest[i:i + size] for i in range(0, len(rest), size)]:
            parts.append({"contracts": [k], "tests": len(piece),
                          "args": ["--match-contract", f"^({short(k)})$", "--match-test", "^(" + "|".join(sorted(set(piece))) + r")(\(|$)"]})
    close()
    return parts


# ── one run ──────────────────────────────────────────────────────────────────────────────────────────────────────────
class Run:
    """The run of a project's tests: one at a time, in a thread of its own, with what the page and the terminal show of it."""

    def __init__(self, project, echo=None):
        self.project, self.echo, self.lock = project, echo, threading.Lock()
        self.thread, self.process, self.stopping = None, None, False
        self.state = {"state": "idle"}
        self.before = None                      # the time of the kept files when a run began: the app reads them again at its end, not at every part

    def snapshot(self):
        with self.lock:
            out = dict(self.state)
        if out["state"] in ("starting", "building", "running"):
            out["seconds"] = round(time.time() - out["began"], 1)
        return out

    def running(self):
        return bool(self.thread and self.thread.is_alive())

    def mtime(self):
        """When what is kept last changed, for the app: held still while a run writes it."""
        before = self.before
        if before is not None:
            return before
        times = [0.0]
        for name in (seen.FILE, seen.EDGES):
            try:
                times.append(os.path.getmtime(os.path.join(self.project.root, name)))
            except OSError:
                pass
        return max(times)

    def _say(self, line="", **new):
        with self.lock:
            self.state.update(new)
        if line and self.echo:
            self.echo(line)

    # ── what is to do ──
    def plan(self, index, every=False, only=(), size=PART):
        """(the kept results, the test contracts to run, their parts). `every`: also those whose result is up to date. Beside the
        results stand, for the whole project whatever `only` names: `all`, how many test contracts there are; `current`, how many
        have an up-to-date result; `older`, how many of these were kept under the hash of an earlier version, and are to be written
        down under the new one; `why`, for each contract to run, why its result is out of date; `apart`, {test contract: the file that
        lets it write files}, which are not run and are in none of the counts; and `unsure`, {test file: the lines that load something by
        a name that could not be read}: such a file rests on everything a test can load."""
        if self.project.kind != "foundry":
            raise Refused("The tests are run with forge, and this is not a Foundry project.")
        if not index.get("testsOk") or not index.get("tests"):
            raise Refused(("There is no test in Solidity to run." + (" Its other tests are run with the project's own command." if (index.get("scripted") or {}).get("tests") else "")) if index.get("testsOk") else "The tests do not compile, so none can run. The compiler's first words: " + str((index.get("testErrors") or [""])[0])[:300])
        fns, all_, kept, rests = index["functions"], seen.suites(index), seen.load(self.project), seen.Rests(self.project, index)
        file = lambda k: k.rsplit(":", 1)[0]
        kept["apart"] = {k: rests.writes(file(k)) for k in all_ if rests.writes(file(k))}
        same = {k.rsplit(":", 1)[1]: p for k, p in kept["apart"].items()}      # forge picks by the name alone, so one of the same name goes with them
        kept["apart"].update({k: same[k.rsplit(":", 1)[1]] for k in all_ if k not in kept["apart"] and k.rsplit(":", 1)[1] in same})
        all_ = {k: v for k, v in all_.items() if k not in kept["apart"]}
        names = {k: [fns[str(i)]["name"] for i in ids] for k, ids in all_.items()}
        if only:
            all_ = {k: v for k, v in all_.items() if any(o in (k, k.rsplit(":", 1)[1]) for o in only)}
            lost = [o for o in only if not any(o in (k, k.rsplit(":", 1)[1]) for k in [*all_, *kept["apart"]])]
            if lost:
                raise Refused(f"There is no test contract named {', '.join(lost)}.")
        unread = bool(kept.get("older"))
        kept["contracts"] = {k: c for k, c in kept["contracts"].items() if k in names}
        today = {k for k, c in kept["contracts"].items() if rests.current(file(k), c)}
        older = [k for k in today if not kept["contracts"][k]["hash"].startswith(seen.rests.FORMULA)]
        for k in older:
            kept["contracts"][k].update(hash=rests.of(file(k)), rests=rests.short(file(k)))
        todo = [k for k in all_ if every or k not in today]
        kept.update(all=len(names), current=len(today), older=len(older), why={k: UNREAD if unread else rests.why(file(k), kept["contracts"].get(k)) for k in todo},
                    unsure={f: rests.where(f) for f in sorted({file(k) for k in names}) if rests.where(f)})
        for k in sorted(today):
            for cheat, name in kept["contracts"][k].get("more", []):
                kept["unsure"].setdefault(file(k), []).append(f"{file(k)}: a run saw it load `{name[:200] or cheat}`")
        return kept, todo, parts_of(todo, names, size)

    def renew(self, index):
        """Write the results an earlier version kept, and that are of today, under the hash of this one. No test runs. Returns how
        many there were."""
        lock = Lock(self.project)
        lock.take()
        try:
            kept = self.plan(index)[0]
            if kept["older"]:
                seen.save(self.project, kept)
            return kept["older"]
        finally:
            lock.leave()

    # ── start, stop ──
    def start(self, index, **how):
        """Begin a run in the background. Raises Refused with the reason when it cannot begin."""
        if self.running():
            raise Refused("The tests are already running.")
        if not shutil.which("forge"):
            raise Refused("forge is not installed, or not on the PATH. It comes with Foundry: https://getfoundry.sh")
        lock = Lock(self.project)
        lock.take()
        try:
            busy = at_work(self.project.root)
            if busy:
                raise Refused(busy)
            kept, todo, parts = self.plan(index, **{k: v for k, v in how.items() if k != "threads"})
        except BaseException:
            lock.leave()
            raise
        self.before, self.stopping = self.mtime(), False
        with self.lock:
            self.state = {"state": "starting", "began": time.time(), "contracts": len(todo), "tests": sum(p["tests"] for p in parts), "parts": len(parts), "part": 0, "ran": 0, "now": []}
        self.thread = threading.Thread(target=self._run, args=(index, kept, todo, parts, lock, how.get("threads") or 2), daemon=True)
        self.thread.start()

    def stop(self):
        """End the run after what is done so far is kept. The forge that runs is stopped, with everything it started."""
        self.stopping = True
        self._end(self.process)

    @staticmethod
    def _end(process):
        if process is None or process.poll() is not None:
            return
        try:
            if os.name == "nt":
                process.terminate()
            else:
                os.killpg(process.pid, signal.SIGTERM)
        except OSError:
            pass

    def _forge(self, args, env, out):
        """One call of forge, its output to a file. Returns (its exit code, the last lines it said beside the result)."""
        with open(out + ".err", "w+", encoding="utf-8", errors="replace") as err, open(out, "w", encoding="utf-8") as fh:
            self.process = subprocess.Popen(["forge", *args], cwd=self.project.root, env=env, stdin=subprocess.DEVNULL, stdout=fh, stderr=err, start_new_session=os.name != "nt")
            if self.stopping:
                self._end(self.process)
            code = self.process.wait()
            self.process = None
            err.seek(0)
            return code, "\n".join([l for l in err.read().split("\n") if l.strip()][-12:])

    def _configured(self, env, folder):
        """The environment with a configuration that lets no test call a program or write a file."""
        def config(e):
            try:
                got = subprocess.run(["forge", "config", "--json"], cwd=self.project.root, env=e, capture_output=True, text=True, timeout=60)
                return json.loads(got.stdout[got.stdout.index("{"):])
            except (OSError, ValueError, subprocess.SubprocessError):
                raise Refused("forge could not read the build configuration (`forge config --json` gave no answer).")
        # the build folder is the one the project's own file names, and a test that asks for it is told: so what such a test reads is known
        env = dict(env, FOUNDRY_OUT=self.project.profile.get("out") or self.project.out)
        own = config(env)
        if risky(own):
            path = os.path.join(folder, "foundry.toml")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(tame(self.project._read(os.path.join(self.project.root, "foundry.toml")) or ""))
            env = dict(env, FOUNDRY_CONFIG=path)
            now = config(env)
            other = [k for k in own if k not in ("ffi", "fs_permissions") and own[k] != now.get(k)]
            if risky(now) or other:
                raise Refused(f"The build configuration lets a test {' and '.join(risky(own))}, and a copy of it without that could not be made"
                              + (f" (forge reads `{other[0]}` from it in another way)" if other else "") + ". Run the tests with a configuration that allows neither.")
        fixed = isinstance(own.get("fuzz"), dict) and own["fuzz"].get("seed")
        return env if fixed else dict(env, FOUNDRY_FUZZ_SEED=SEED), risky(own)

    def _run(self, index, kept, todo, parts, lock, threads):
        done, new, failed, end = 0, 0, [], {"state": "done"}
        folder = tempfile.mkdtemp(prefix="forkproof-run-")
        try:
            if todo:
                began, file = seen.Rests(self.project, index), lambda k: k.rsplit(":", 1)[0]
                was = {k: began.of(file(k)) for k in todo}      # the files as they are before forge reads them
                began.items(file(todo[0]), [["ffi", ""]])       # and everything, for a test that loads more than its source shows
                env, taken = self._configured(settings(), folder)
                self._say("building the project (forge build)" + (f". Its configuration lets a test {' and '.join(taken)}: not here" if taken else ""), state="building", without=taken)
                out = os.path.join(folder, "out.json")
                code, said = self._forge(["build"], env, out)
                if code and not self.stopping:
                    raise Refused("The project does not build, so no test ran. forge said: " + (said or (self.project._read(out) or ""))[-600:])
                reader = seen.Reader(index, seen.Code(self.project, index))
                version = _ask("forge", "--version")
                kept["forge"] = (re.search(r"\d+\.\d+\.\d+\S*", version.stdout if version else "") or [""])[0]
                saved, half = time.time(), {}
                left = {k: sum(1 for p in parts if k in p["contracts"]) for k in todo}
                for n, part in enumerate(parts):
                    if self.stopping:
                        break
                    busy = at_work(self.project.root)
                    if busy:
                        raise Refused(busy + (" What ran before it is kept." if done else ""))
                    names = [k.rsplit(":", 1)[1] for k in part["contracts"]]
                    self._say(f"part {n + 1} of {len(parts)}: {part['tests']} tests of {', '.join(names[:3])}" + (f" and {len(names) - 3} more" if len(names) > 3 else ""),
                              state="running", part=n + 1, now=names[:6], ran=done)
                    t0 = time.time()
                    code, said = self._forge(["test", "--json", "-vvvv", "--allow-failure", "--threads", str(threads), *part["args"]], env, out)
                    if self.stopping:
                        break
                    rows = self._results(out, part, reader)
                    if rows is None:
                        failed += [{"contracts": part["contracts"], "said": said[-400:] or f"forge ended with code {code} and printed no result"}]
                        self._say(f"  no result: {failed[-1]['said'].splitlines()[-1][:200]}")
                        continue
                    now = seen.Rests(self.project, index)       # the files again: a result of code that changed while it ran is nobody's
                    for key in part["contracts"]:
                        got = half.setdefault(key, {"hash": was[key], "at": time.strftime("%Y-%m-%d"), "seconds": 0, "tests": {}, "edges": []})
                        tests, edges = rows.get(key, ({}, []))
                        got["tests"].update(tests)
                        got["edges"] += edges
                        got["seconds"] = round(got["seconds"] + (time.time() - t0) * len(tests) / max(1, sum(len(t) for t, _ in rows.values())), 1)
                        left[key] -= 1
                        if not left[key]:
                            more = began.missed(file(key), reader.loaded.get(key))
                            if got["hash"] and now.of(file(key), more) == began.of(file(key), more):
                                got.update(hash=began.of(file(key), more), rests=began.short(file(key), more), edges=seen.hashed(index, got["edges"]))
                                if more:
                                    got["more"] = more
                                kept["contracts"][key] = got
                                new += 1
                            else:
                                failed.append({"contracts": [key], "said": "a file it rests on changed while it ran: run it again"})
                    done += part["tests"]
                    if time.time() - saved > SAVE:
                        self._save(index, kept)
                        saved = time.time()
            end = {"state": "stopped" if self.stopping else "done"}
        except Refused as e:
            end = {"state": "failed", "error": str(e)}
        except Exception as e:                                   # the page and the terminal show the sentence; nothing is lost but this run
            end = {"state": "failed", "error": f"The run broke off: {type(e).__name__}: {e}"}
        finally:
            shutil.rmtree(folder, ignore_errors=True)
            try:
                if new:
                    end["edges"], end["kept"] = self._save(index, kept), kept["at"]
                elif kept["older"]:
                    seen.save(self.project, kept)
            except OSError as e:
                end = {"state": "failed", "error": f"What the tests ran could not be written: {e}"}
            lock.leave()
            tests = [t for k in todo for t in (kept["contracts"].get(k) or {"tests": {}})["tests"].values()]
            count = {s: sum(1 for t in tests if t["is"] == s) for s in ("pass", "fail", "skip")}
            self._say("", ran=done, now=[], failed=failed[:8], took=round(time.time() - self.state["began"], 1), ended=datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), count=count, **end)
            self.before = None

    def _save(self, index, kept):
        kept["at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        seen.save(self.project, kept)
        return seen.save_edges(self.project, index, kept)

    @staticmethod
    def _results(out, part, reader):
        """{contract: (its tests, the calls no source line shows)} of one part, or None when forge printed no result."""
        with open(out, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        rows = {}
        try:
            for suite, sig, result in seen.results(text):
                if suite in part["contracts"]:
                    tests, edges = rows.setdefault(suite, ({}, []))
                    mine, found = reader.rows(sig, result, tuple(suite.rsplit(":", 1)))
                    tests.update(mine)
                    edges += [e + [sig.partition("(")[0]] for e in found]
        except (ValueError, KeyError, IndexError, TypeError):
            return None
        return rows
