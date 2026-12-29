/* What the tests really did: the card of the Tests page that says what a run of them showed and starts one, the words
   beside each line of the plan, and the words beside a call no source line shows. The server runs the tests
   (server/runner.py); only a click starts it. A published copy shows the kept result and has no button.
   Helpers (esc, st, plural, getJSON, clock, originChip) are in app.js, loading.js, origin.js and marks.js. */
"use strict";

const RUNS = { now: null, asked: false, error: "", timer: 0 };
const runsHere = () => LIVE && !!D && !!D.ok && !D.of && D.index.project.kind === "foundry";
const testNamed = id => { const t = book().byFn.get(id); return t ? `<a class="mono" href="${testHref(t)}">${esc(t.id || t.name)}</a>` : ""; };
const andMore = n => (n ? ` and ${plural(n, "more test")}` : "");

/* ── beside a line of the plan: who says so ── */
function lineFrom(i) {
  const t = i.test != null ? testNamed(i.test) : "", more = i.scripts ? scriptedFrom(i) : "";
  if (i.by === "run") return `<div class="line-from">${originChip("run")}<span class="small muted">in ${t}${andMore(i.more)}</span></div>`;
  const note = { loose: `In a run it happened in ${t}, and that test does not ask for it.`,
    helper: `In a run a contract of the tests got this error, in ${t}, which names it.`,
    unseen: "A test names it, and the kept run did not show it." }[i.note];
  return `<div class="line-from"><span class="from-source" title="Read in the source of the tests: no run showed it.">read in the source</span>${note ? `<span class="small muted">${note}</span>` : ""}${more}</div>`;
}

/* ── beside a call that has no line: who showed it ── */
const noLine = c => (c.seen ? `${originChip("run")} <span class="muted small">in <span class="mono">${esc(c.seen)}</span>, no source line shows it</span>` : '<span class="muted small">written by hand, no source line shows it</span>');

/* ── the card ── */
function runSays(r) {
  const c = r.contracts || { all: 0, current: 0, old: 0, never: 0 }, t = r.tests || {}, was = r.was || {};
  if (!c.current && !c.old && r.older) return [st("warning", "?", "run them once more"), `What is kept was written by another version of Forkproof, which reads a run in another way, so nothing of it is used. Until the tests run once more, the plan below is read from their source alone.`];
  if (!c.current && !c.old) return [st("quiet", "-", "no run is kept"), `The plan below is read from the source of the tests. It cannot see which call an error came back from, or a <span class="mono">receive</span> a plain transfer reached. A run of the tests shows both.`];
  const day = r.at ? `, last on ${esc(r.at)}${r.forge ? ` with forge ${esc(r.forge)}` : ""}` : "";
  const lines = [c.current
    ? `${plural(r.held || 0, "line")} of the plan ${r.held === 1 ? "is" : "are"} held by what a test really did${was.read || was.owed ? `. The source alone left ${plural((was.read || 0) + (was.owed || 0), "of them", "of them")} open` : ""}. ${c.current === c.all ? "Every test contract has" : `${c.current} of ${c.all} test contracts have`} an up-to-date result${day}.`
    : `No test contract has an up-to-date result${day}.`];
  if (c.old) lines.push(c.old === 1 ? "One test contract, or a file it rests on, changed since its run: what it showed is out of date, and counts for nothing until it runs again."
    : `${c.old} test contracts, or files they rest on, changed since their run: what they showed is out of date, and counts for nothing until they run again.`);
  if (t.fail) lines.push(`${plural(t.fail, "test")} failed in that run and ${t.fail === 1 ? "shows" : "show"} nothing: ${(r.failing || []).slice(0, 4).map(testNamed).filter(Boolean).join(", ")}. There no test can call another program or write a file.`);
  if (c.apart) lines.push(`${plural(c.apart, "test contract")} ${c.apart === 1 ? "is" : "are"} not run here, because a line in ${c.apart === 1 ? "its" : "their"} file lets ${c.apart === 1 ? "it" : "them"} write files. The terminal names ${c.apart === 1 ? "it" : "them"}: <span class="mono">run_tests.py . --plan</span>.`);
  if (t.fuzz || t.campaigns) lines.push(`Of a fuzz test forge shows one case, and of an invariant campaign one sequence of calls, whatever the number of runs.`);
  return [c.current === c.all ? st("good", OKG, "up to date") : st("warning", "?", c.old ? "partly out of date" : "partly run"), lines.join(" ")];
}
function runCard() {
  const others = scriptedOf(D).tests, r = D.plan.run || {}, [sign, text] = runSays(r), c = r.contracts || { old: 0, never: 0 }, left = (c.old || 0) + (c.never || 0);
  if (others.length && !D.index.tests.length && !(c.all || c.old)) return "";
  return `<h2>What the tests really did</h2><div class="card run-card"><div class="run-top">${r.held ? originChip("run") : ""}${sign}</div><p>${text}</p>${others.length ? `<p class="small muted">This is about the tests in Solidity. The project runs its tests in ${esc(inLanguages(others))} with a command of its own, and this app keeps no result of them.</p>` : ""}
    ${r.oldNames && r.oldNames.length ? `<details class="small"><summary class="muted">The test contracts whose result is out of date</summary><ul class="run-old">${r.oldNames.map(n => `<li class="mono">${esc(n)}</li>`).join("")}${c.old > r.oldNames.length ? `<li class="muted">and ${c.old - r.oldNames.length} more</li>` : ""}</ul></details>` : ""}
    ${runsHere() && D.index.testsOk && D.index.tests.length ? `<div id="run-do">${runDo(left)}</div>` : ""}</div>`;
}
/* the button, or how far the run is. Only this part is drawn again while a run goes on */
function runDo(left) {
  const n = RUNS.now, on = n && ["starting", "building", "running"].includes(n.state);
  if (on) {
    const share = n.tests ? Math.max(2, Math.round(100 * n.ran / n.tests)) : 0, open = n.state !== "running" || !n.ran;
    return `<div class="run-now" role="status" aria-live="polite"><b>${n.state === "running" ? `Part ${n.part} of ${n.parts}` : n.state === "building" ? "forge builds the project" : "Starting"}</b>
      <span class="small muted">${n.state === "running" ? `${plural(n.ran, "test")} of ${count(n.tests)} done. Now ${n.now.slice(0, 3).map(esc).join(", ")}${n.now.length > 3 ? " and others" : ""}` : `${plural(n.contracts, "test contract")}, ${plural(n.tests, "test")}`}</span></div>
      <div class="loader-bar${open ? " open" : ""}"><i style="width:${open ? 30 : share}%"></i></div>
      <div class="toolbar"><button type="button" class="btn" data-run="stop">Stop, and keep what is done</button><span class="small muted">${clock(n.seconds || 0)}. Do not start forge in this folder meanwhile.</span></div>`;
  }
  const end = RUNS.error ? `<p class="small run-end bad" role="alert">${esc(RUNS.error)}</p>` : RUNS.asked && n && n.state !== "idle" ? runEnd(n) : "";
  if (RUNS.asked && n && n.kept && n.kept !== (D.plan.run || {}).at) return `${end}<div class="toolbar"><button type="button" class="btn" data-run="start" disabled>Reading what they did\u2026</button></div>`;
  return `${end}<div class="toolbar"><button type="button" class="btn" data-run="start" ${left ? "" : "disabled"}>${left ? `Run ${left === (D.plan.run.contracts || {}).all ? "the tests" : `the ${plural(left, "test contract")} with no up-to-date result`}` : "Nothing to run"}</button>
    <span class="small muted">${left ? "This runs the project's own tests with forge, on this computer. No test can call another program or write a file there." : "Every result is up to date. After a change, this runs again only the test contracts whose files changed."}</span></div>`;
}
function runEnd(n) {
  if (n.state === "failed") return `<p class="small run-end bad" role="alert">${esc(n.error)}</p>`;
  const c = n.count || {}, bad = (n.failed || []).map(f => `${f.contracts.slice(0, 2).map(x => x.split(":").pop()).join(", ")}: ${f.said.split("\n").pop()}`);
  return `<p class="small run-end" role="status">${n.state === "stopped" ? "Stopped. What was done is kept. " : ""}${plural(c.pass || 0, "test")} passed, ${c.fail || 0} failed, ${c.skip || 0} skipped, in ${clock(n.took || 0)}.${bad.length ? ` No result for ${bad.map(esc).join("; ")}.` : ""}</p>`;
}
function drawRun() {
  const at = $("#run-do"), c = (D && D.plan && D.plan.run && D.plan.run.contracts) || {};
  if (!at) return;
  const had = document.activeElement && at.contains(document.activeElement) ? document.activeElement.dataset.run : "";
  at.innerHTML = runDo((c.old || 0) + (c.never || 0));
  if (had) (at.querySelector(`[data-run="${had}"]`) || at.querySelector("[data-run]"))?.focus();
}
/* ask how far it is: often while a run goes on, never otherwise */
async function askRun() {
  clearTimeout(RUNS.timer);
  try { RUNS.now = (await getJSON("/api/run")).run; } catch (e) { return; }
  drawRun();
  if (["starting", "building", "running"].includes(RUNS.now.state)) { RUNS.asked = true; RUNS.timer = setTimeout(askRun, 900); }
}
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-run]");
  if (!b || b.disabled) return;
  b.disabled = true;
  const r = await post("/api/run", { do: b.dataset.run }).catch(() => ({ ok: false, error: "The app does not answer." }));
  RUNS.error = r.ok ? "" : r.error;
  RUNS.asked = true;
  await askRun();
});
