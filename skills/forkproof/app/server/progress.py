"""What the app is doing while it reads a project, for the page that waits and for the terminal.

A reading has five steps. The first three are the long ones on a large project: the compiler reads every contract and
every test in one run, then every function is walked, then every test is followed to the functions it reaches. The page
asks for this at /api/progress while it waits, and draws the steps with their seconds. The seconds of the reading before
are kept (kept.py), so that the page can say how far this one is.
"""
import threading
import time

STEPS = (
    ("compile", "The compiler reads the contracts and the tests"),
    ("walk", "Every function is walked: what it calls, reads and writes"),
    ("tests", "Every test is followed to the functions it reaches"),
    ("review", "The audit checks, the documents, the coming forks, the plan and gas"),
    ("pack", "The review is packed for the page"),
)
NAMES = dict(STEPS)


class Progress:
    """The steps of one reading. Every method may be called from any thread."""

    def __init__(self, expected=None):
        self.lock = threading.Lock()
        self.expected = dict(expected or {})        # step -> the seconds it took the last time
        self.reading = False
        self.why = ""
        self.echo = None                            # a function that prints one line, for a terminal
        self._clear()

    def _clear(self):
        self.began, self.now, self.at = 0.0, "", 0.0
        self.took, self.detail, self.count, self.skipped = {}, {}, {}, {}

    def start(self, why):
        """A reading begins. `why` is `first` (nothing was read yet), `again` (a review is shown from before) or `change`."""
        with self.lock:
            self._clear()
            self.reading, self.why, self.began = True, why, time.time()

    def step(self, name, detail=""):
        """One step begins, and the one before it ends."""
        with self.lock:
            self._close()
            self.now, self.at = name, time.time()
            if detail:
                self.detail[name] = detail
            echo = self.echo
        if echo:
            echo(f"  {NAMES.get(name, name)}" + (f": {detail}" if detail else ""))

    def say(self, detail=None, done=None, of=None):
        """A word about the step that runs: what it reads, or how many of how many."""
        with self.lock:
            if not self.now:
                return
            if detail is not None:
                self.detail[self.now] = detail
            if of:
                self.count[self.now] = (int(done or 0), int(of))

    def skip(self, name, why):
        """A step that is not needed this time, with the reason."""
        with self.lock:
            self.skipped[name] = why

    def _close(self):
        if self.now:
            self.took[self.now] = self.took.get(self.now, 0.0) + time.time() - self.at
            self.now = ""

    def end(self):
        """The reading is over. Returns the seconds of each step that ran."""
        with self.lock:
            self._close()
            self.reading = False
            took = {k: round(v, 2) for k, v in self.took.items()}
            if all(k in took for k, _ in STEPS):
                self.expected = dict(took)          # a whole reading: the measure for the next one
            echo = self.echo
        if echo:
            echo(f"  read in {sum(took.values()):.0f} s")
        return took

    def snapshot(self):
        """What the page draws: the steps with their state, the seconds so far, and the share that is done."""
        with self.lock:
            now = time.time()
            steps, done_s, all_s = [], 0.0, 0.0
            for name, title in STEPS:
                state = "skipped" if name in self.skipped else "now" if name == self.now else "done" if name in self.took else "next"
                secs = self.took.get(name, 0.0) + (now - self.at if name == self.now else 0.0)
                want = 0.0 if state == "skipped" else self.expected.get(name, 0.0)
                count = self.count.get(name)
                if state == "done":
                    part = 1.0
                elif state == "now":
                    part = min(0.97, count[0] / count[1]) if count and count[1] else min(0.95, secs / want) if want else 0.0
                else:
                    part = 0.0
                all_s += want
                done_s += want * part
                steps.append({"id": name, "title": title, "state": state, "seconds": round(secs, 1), "expected": round(want, 1),
                              "detail": self.skipped.get(name) or self.detail.get(name, ""), "done": count[0] if count else None, "of": count[1] if count else None})
            return {"reading": self.reading, "why": self.why, "seconds": round(now - self.began, 1) if self.reading else 0,
                    "last": round(sum(self.expected.values()), 1) if self.expected else None,
                    "share": round(done_s / all_s, 3) if all_s else None, "steps": steps}


class Quiet:
    """The same doors with nothing behind them, for a script that reads a project without a page that waits."""

    def start(self, why): pass
    def step(self, name, detail=""): pass
    def say(self, detail=None, done=None, of=None): pass
    def skip(self, name, why): pass
    def end(self): return {}


QUIET = Quiet()
