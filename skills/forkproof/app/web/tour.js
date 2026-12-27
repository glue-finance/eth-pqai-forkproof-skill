/* The guided tour: a path through the code, one step at a time. The steps are the project's own, in .forkproof/tour.md
   (server/tour.py). Without that file the page shows one made from the entry points, says so, and gives its text to start
   from. "Next" walks the whole path: the text of a step, then each function it reads, in the code page, then the next step. */
"use strict";

const TOUR = (() => { try { return JSON.parse(sessionStorage.getItem("tour") || "null") || { on: false, step: 0, at: -1 }; } catch (e) { return { on: false, step: 0, at: -1 }; } })();
const keepTour = () => { try { sessionStorage.setItem("tour", JSON.stringify(TOUR)); } catch (e) { /* private mode */ } };
const tourSteps = () => (D && D.ok && D.tour && D.tour.steps) || [];
const stepFns = s => [...new Set(s.read.flatMap(r => r.fns))].map(F).filter(Boolean);
/* the whole path, in order: a step (at -1), then its functions */
const tourPath = () => tourSteps().flatMap((s, i) => [{ step: i, at: -1 }, ...stepFns(s).map((_, k) => ({ step: i, at: k }))]);
const tourPlace = p => { const s = tourSteps()[p.step]; return p.at < 0 ? { href: `#/tour/${p.step + 1}`, name: `Step ${p.step + 1}. ${s.title}` } : { href: `#/fn/${stepFns(s)[p.at].id}`, name: stepFns(s)[p.at].short }; };
function tourNear(dir) {
  const path = tourPath(), i = path.findIndex(p => p.step === TOUR.step && p.at === TOUR.at);
  return path[i + dir] || null;
}
function tourGo(p) {
  if (!p) return;
  Object.assign(TOUR, { on: true, step: p.step, at: p.at });
  keepTour();
  const to = tourPlace(p).href;
  if (location.hash === to) route(); else location.hash = to;
}
const tourStepDone = s => { const n = tally(stepFns(s).map(f => ({ s: onFn(f) }))); return canMark() && n.all ? `${n.done} of ${n.all} marked` : plural(n.all, "function"); };
const tourButtons = () => { const back = tourNear(-1), next = tourNear(1); return `<button type="button" class="btn" data-tour="-1" ${back ? "" : "disabled"} title="Back (p)">${icon("back", 14)}<span>Back</span></button><button type="button" class="btn on" data-tour="1" ${next ? "" : "disabled"} title="${esc(next ? `Next: ${tourPlace(next).name} (n)` : "The tour ends here")}"><span>${next ? `Next: ${esc(tourPlace(next).name)}` : "The tour ends here"}</span></button>`; };

/* the bar over the code while the tour is on */
function tourBar() {
  const s = TOUR.on && tourSteps()[TOUR.step];
  if (!s || TOUR.at < 0) return "";
  const fs = stepFns(s), f = fs[TOUR.at];
  if (!f) return "";
  return `<div class="tour-row">${icon("tour", 17)}<span class="tour-where"><a href="#/tour/${TOUR.step + 1}">Step ${TOUR.step + 1} of ${tourSteps().length}: ${esc(s.title)}</a><small>Reading <a class="mono" href="#/fn/${f.id}">${esc(f.short)}</a>, ${TOUR.at + 1} of ${fs.length}</small></span>${tourButtons()}<button type="button" class="btn quiet" data-tour="end" title="End the tour" aria-label="End the tour">${icon("close", 14)}</button></div>
    ${s.text ? `<details class="tour-text" ${TOUR.shut ? "" : "open"}><summary>What this step says</summary><div class="doc">${renderMarkdown(s.text, LINKED)}</div></details>` : ""}`;
}
function drawTour() {
  const box = $("#tour-at");
  if (!box) return;
  const was = box.offsetHeight;
  box.innerHTML = tourBar();
  $("details", box)?.addEventListener("toggle", e => { TOUR.shut = !e.target.open; keepTour(); });
  if (was !== box.offsetHeight && RD.rows.length) follow(true);
}

const TOUR_FORM = `# The name of the tour
What this contract is for, in a few sentences.

## 1. Money comes in
id: money-in
contract: Vault
read: Vault.deposit, Vault._pull

What happens here, in which order, and why.

Things to check:
- What is booked: the amount asked for, or the amount that arrived?`;
function tourHow() {
  const t = D.tour;
  return `<details class="fold"><summary>How to write one</summary><div class="body"><p>The tour is one Markdown file of your project, <span class="mono">${esc(t.file)}</span>. The text before the first <span class="mono">##</span> opens this page. Each <span class="mono">##</span> is a step. The lines <span class="mono">id:</span>, <span class="mono">contract:</span> and <span class="mono">read:</span> stand right under it, and may be left out. <span class="mono">read:</span> names the functions of the step, in the order to read them. Save the file, and this page reads it again by itself. A function the tour names and the code no longer has is reported here.</p><pre class="codeline">${esc(TOUR_FORM)}</pre></div></details>`;
}
function pageTour(parts, m) {
  const t = D.tour;
  if (!t) return laterPage(m, "tour", "Guided tour", "tour");
  const n = +parts[1] || 0;
  if (n && t.steps[n - 1]) return pageTourStep(n - 1, m);
  const own = t.exists, started = TOUR.on && t.steps[TOUR.step];
  m.innerHTML = `<div class="page">${sectionTitle("tour", "Guided tour")}
    <div class="lead doc">${own ? renderMarkdown(t.intro || "", LINKED) || "A path through the code, one step at a time." : t.steps.length ? "A path through the code, one step at a time: what each step does, what to check in it, and the functions to read in order." : "A path through the code, one step at a time. There is no entry point that changes state yet, so there is nothing to walk through."}</div>
    ${own ? "" : t.steps.length ? `<div class="notice">${icon("info", 16)} <b>The app made this tour.</b> The project has no <span class="mono">${esc(t.file)}</span>, so the steps below are only the entry points, in the order of the code, with questions made from what the compiler sees. A person who knows the contracts writes a better one. ${LIVE && !D.of ? '<button type="button" class="btn" data-tour-copy>Copy it as a start</button> <span class="small muted" id="tour-copied" role="status"></span>' : ""}</div>` : ""}
    ${own && t.missing.length ? `<div class="notice bad"><b>The tour names what the code does not have:</b><ul style="margin:4px 0 0;padding-left:18px">${t.missing.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}
    ${t.steps.length ? `<div class="toolbar"><button type="button" class="on" data-tour-start>${icon("play", 14)} ${started ? "Start again from the first step" : "Start the tour"}</button>${started ? `<a class="btn" href="${tourPlace(TOUR).href}">Go on where you were: ${esc(tourPlace(TOUR).name)}</a>` : ""}<span class="small muted"><kbd>n</kbd> next, <kbd>p</kbd> back</span></div>
    <ol class="tour-list">${t.steps.map((s, i) => `<li><a class="card" href="#/tour/${i + 1}"><b class="n">${i + 1}</b><span><strong>${esc(s.title)}</strong><small>${[s.contract ? `<span class="mono">${esc(s.contract)}</span>` : "", esc(tourStepDone(s))].filter(Boolean).join(" · ")}</small></span>${canMark() && stepFns(s).length ? `<span class="tour-dots">${stepFns(s).map(f => markDot(onFn(f))).join("")}</span>` : ""}</a></li>`).join("")}</ol>` : ""}
    <div class="card" style="margin-top:var(--gap)">${tourHow()}</div></div>`;
}
function pageTourStep(i, m) {
  const t = D.tour, s = t.steps[i], fs = stepFns(s), c = s.contract && book().contracts.get(s.contract);
  if (TOUR.on) { Object.assign(TOUR, { step: i, at: -1 }); keepTour(); } else Object.assign(TOUR, { step: i, at: -1 });
  const lost = s.read.filter(r => !r.fns.length);
  m.innerHTML = `<div class="page tour-step"><div class="crumbs"><a href="#/tour">Guided tour</a> / step ${i + 1} of ${t.steps.length}${t.exists ? "" : ", made by the app"}</div>
    <h1>${esc(s.title)}</h1>
    <div class="tour-cols"><div class="card doc">${s.text ? renderMarkdown(s.text, LINKED) : '<p class="muted">This step has no text.</p>'}</div>
    <div class="card"><h3 style="margin-top:0">Read, in this order</h3>
      ${c ? `<p class="small muted">Contract <a class="mono" href="${codeHref(c.file, c.line)}">${esc(c.name)}</a>${c.natspec && c.natspec.notice ? `: ${ticked(c.natspec.notice.split(/(?<=\.)\s/)[0])}` : ""}</p>` : ""}
      <ol class="tour-reads">${fs.map((f, k) => `<li><button type="button" class="plain" data-tour-at="${k}">${markDot(onFn(f))}<b class="mono">${esc(f.short)}</b><small>${ticked((f.natspec.notice || f.natspec.dev || "").split(/(?<=\.)\s/)[0])}</small></button></li>`).join("") || '<li class="muted small">This step names no function.</li>'}</ol>
      ${lost.length ? `<p class="small">${st("warning", "?", "gone from the code")} ${lost.map(r => `<span class="mono">${esc(r.ref)}</span>`).join(", ")}</p>` : ""}</div></div>
    <div class="toolbar tour-next">${tourButtons()}</div></div>`;
}
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-tour], [data-tour-start], [data-tour-at], [data-tour-copy]");
  if (!b) return;
  if (b.dataset.tour === "end") { TOUR.on = false; keepTour(); return drawTour(); }
  if (b.dataset.tour) return tourGo(tourNear(+b.dataset.tour));
  if ("tourStart" in b.dataset) return tourGo({ step: 0, at: -1 });
  if (b.dataset.tourAt) return tourGo({ step: TOUR.step, at: +b.dataset.tourAt });
  try { await navigator.clipboard.writeText(D.tour.source); $("#tour-copied").textContent = `Copied. Save it as ${D.tour.file} and change it.`; } catch (x) { $("#tour-copied").textContent = "The browser did not allow the copy."; }
});
document.addEventListener("keydown", e => {
  if ((e.key !== "n" && e.key !== "p") || e.metaKey || e.ctrlKey || e.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || $("#window").open) return;
  if (/^#\/tour\/\d+$/.test(location.hash) || (TOUR.on && reading())) tourGo(tourNear(e.key === "n" ? 1 : -1));
});
