"""One reading of a project in a process of its own, which ends when the reading is done.

The compiler's tree of a large project fills several gigabytes, and Python does not give memory back to the computer when it
is free again. An app that stays open for days would hold all of it. So the app starts this file for each reading, follows
its steps, takes the review it wrote, and holds nothing but that review.

A reading is stopped whole: the process, the compiler it started and every compiler that one started, with the files they wrote
for themselves. That happens when a file changes while it runs (`Hold.stop`, which serve.py calls), and when the app ends, however
it ends: the reading holds one end of a pipe, and when nobody holds the other end any more it stops itself.

  python3 reading.py PROJECT FILE           reads PROJECT and writes the review into FILE; one line of JSON for each step
  python3 reading.py PROJECT FILE --held    the same, for as long as the other end of its standard input is open
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading


class Ended(Exception):
    """The reading stopped before it was done. The text is what the page says."""


class Stopped(Ended):
    """The app stopped the reading itself: a file changed, and what was being read is of no state of the project."""


class Hold:
    """The hand another thread has on a reading that runs."""

    def __init__(self):
        self.lock, self.process, self.stopped = threading.Lock(), None, False

    def stop(self):
        """Stop the reading and every process it started. A reading that has not begun yet does not begin."""
        with self.lock:
            self.stopped = True
            if self.process is not None and self.process.poll() is None:
                _stop_all(self.process.pid)

    def _take(self, process):
        with self.lock:
            self.process = process
            if process is not None and self.stopped:
                _stop_all(process.pid)


def _stop_all(leader):
    """The reading is the first of its own group of processes: the group ends as one."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(leader)], capture_output=True, timeout=30)
        else:
            os.killpg(leader, signal.SIGKILL)
    except (OSError, subprocess.SubprocessError):
        pass


class _Lines:
    """The doors of progress.Progress, each call as one line on the standard output."""

    def _out(self, *call):
        sys.stdout.write(json.dumps(call) + "\n")
        sys.stdout.flush()

    def start(self, why): pass
    def end(self): return {}
    def step(self, name, detail=""): self._out("step", name, detail)
    def say(self, detail=None, done=None, of=None): self._out("say", detail, done, of)
    def skip(self, name, why): self._out("skip", name, why)


def apart(root, say, hold=None):
    """The review of the project at `root` as JSON (bytes), read by another process, with its steps passed on to `say`. `hold` is the
    hand by which another thread stops it: then this raises Stopped."""
    hold = hold or Hold()
    own = tempfile.mkdtemp(prefix="forkproof-reading-")         # everything the reading writes for itself, a build included: it goes with it
    path = os.path.join(own, "review.json")
    try:
        with tempfile.TemporaryFile() as err:
            p = subprocess.Popen([sys.executable, os.path.abspath(__file__), root, path, "--held"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err,
                                 env={**os.environ, "TMPDIR": own, "TEMP": own, "TMP": own}, start_new_session=os.name != "nt")
            hold._take(p)
            try:
                with p.stdout as lines:
                    for line in lines:
                        try:
                            name, *rest = json.loads(line)
                        except ValueError:
                            continue
                        if name in ("step", "say", "skip"):
                            getattr(say, name)(*rest)
                code = p.wait()
            except BaseException:                               # Ctrl-C, or an error of whoever listens: nothing is left running
                _stop_all(p.pid)
                p.wait()
                raise
            finally:
                hold._take(None)
                p.stdin.close()
            err.seek(0)
            last = err.read().decode("utf-8", "replace").strip().split("\n")[-1]
        if hold.stopped:
            raise Stopped("a file changed while the project was read")
        try:
            with open(path, "rb") as fh:
                raw = fh.read()
        except OSError:
            raw = b""
        if code or not raw:
            raise Ended(last or (f"the reading was stopped by the computer (signal {-code})" if code < 0 else "the reading ended before it was done"))
        return raw
    finally:
        shutil.rmtree(own, ignore_errors=True)


def _held():
    """Wait for the other end of the standard input to close, then stop everything this reading started, take away what they wrote,
    and stop. An app that was killed cannot say goodbye, and its pipe closes all the same."""
    import compiler
    try:
        while os.read(0, 1024):
            pass
    except OSError:
        pass
    compiler.stop_tree(os.getpid(), itself=False)
    own = os.environ.get("TMPDIR", "")
    if os.path.basename(own).startswith("forkproof-reading-"):
        shutil.rmtree(own, ignore_errors=True)
    if os.name != "nt" and os.getpgrp() == os.getpid():
        _stop_all(os.getpid())
    os._exit(1)


def main(root, path, held=""):
    import compiler
    import serve
    if held == "--held":
        threading.Thread(target=_held, daemon=True).start()
    say = _Lines()
    data = serve.build_all(compiler.Project(root), None, say)
    say.step("pack")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, separators=(",", ":"))


if __name__ == "__main__":
    main(*sys.argv[1:4])
