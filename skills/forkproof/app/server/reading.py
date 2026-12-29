"""One reading of a project in a process of its own, which ends when the reading is done.

The compiler's tree of a large project fills several gigabytes, and Python does not give memory back to the computer when it
is free again. An app that stays open for days would hold all of it. So the app starts this file for each reading, follows
its steps, takes the review it wrote, and holds nothing but that review.

  python3 reading.py PROJECT FILE     reads PROJECT and writes the review into FILE; one line of JSON for each step
"""
import json
import os
import subprocess
import sys
import tempfile


class Ended(Exception):
    """The reading stopped before it was done. The text is what the page says."""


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


def apart(root, say):
    """The review of the project at `root` as JSON (bytes), read by another process, with its steps passed on to `say`."""
    handle, path = tempfile.mkstemp(prefix="forkproof-reading-", suffix=".json")
    os.close(handle)
    try:
        with tempfile.TemporaryFile() as err:
            p = subprocess.Popen([sys.executable, os.path.abspath(__file__), root, path], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=err)
            with p.stdout as lines:
                for line in lines:
                    try:
                        name, *rest = json.loads(line)
                    except ValueError:
                        continue
                    if name in ("step", "say", "skip"):
                        getattr(say, name)(*rest)
            code = p.wait()
            err.seek(0)
            last = err.read().decode("utf-8", "replace").strip().split("\n")[-1]
        with open(path, "rb") as fh:
            raw = fh.read()
        if code or not raw:
            raise Ended(last or (f"the reading was stopped by the computer (signal {-code})" if code < 0 else "the reading ended before it was done"))
        return raw
    finally:
        os.remove(path)


def main(root, path):
    import compiler
    import serve
    say = _Lines()
    data = serve.build_all(compiler.Project(root), None, say)
    say.step("pack")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, separators=(",", ":"))


if __name__ == "__main__":
    main(*sys.argv[1:3])
