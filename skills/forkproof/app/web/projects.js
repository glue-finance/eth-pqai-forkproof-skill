/* Other projects: the window the app opens with when there is no project of the reader's yet, the import of a project's
   published review from GitHub, the frame that says whose project is on the screen, and the page that compares two.
   An imported review is read only, and it is that project's own word about itself. Loaded before app.js. */
"use strict";

const OTHERS = {};                                                  // id -> what that project published, once it was asked for
let LIST = [];                                                      // the projects this app has read since it started
const whose = () => (VIEW ? `&of=${enc(VIEW)}` : "");
const keep = (k, v) => { try { if (v === undefined) return sessionStorage.getItem(k); if (v === null) sessionStorage.removeItem(k); else sessionStorage.setItem(k, v); } catch (e) { /* private mode */ } return null; };
async function other(id) {
  if (OTHERS[id]) return OTHERS[id];
  const x = await getJSON(`/api/index?of=${enc(id)}`);
  return x.ok ? (OTHERS[id] = olderShape(x)) : null;
}
/* run a drawing function on another project: the pictures all read D */
function withD(d, draw) { const was = D; D = d; try { return draw(); } finally { D = was; } }
const mineReady = () => MINE && MINE.ok && !MINE.sample;
const mineName = () => (MINE && MINE.ok ? MINE.index.project.name : "your project");

/* ── the frame: two buttons in the header, and the line that says the project shown is somebody else's ── */
function frame() {
  if (!LIVE) return;
  const at = $("#others");
  at.innerHTML = `<button type="button" class="bar-btn" data-open="import" title="Look at another project's published review">${icon("bring", 16)}<span>Import a project</span></button>
    <a class="bar-btn" href="#/compare" title="Your project beside another one">${icon("compare", 16)}<span>Compare</span></a>`;
  const v = $("#viewing");
  v.hidden = !D.of;
  v.innerHTML = D.of ? `<button type="button" class="home" data-back>${icon("back", 16)}Back to ${MINE && MINE.example ? "the example" : "your project"}</button>
    <span>${icon("eye", 16)}You are looking at <b>${esc(D.of.name)}</b>, read from ${away(D.of.link, D.of.who)}${D.of.made ? `, made on ${esc(D.of.made)}` : ""}${D.of.version ? ` with Forkproof ${esc(D.of.version)}` : ""}. It is that project's own review of itself. Nothing here was checked by this app.${D.of.version && vCmp(D.of.version, appVersion()) ? ` <a href="#/version">${vCmp(D.of.version, appVersion()) < 0 ? `Older than this app (${esc(appVersion())}): what is not in it` : `Newer than this app (${esc(appVersion())}): update Forkproof`}</a>` : ""}</span>
    <a class="with" href="#/compare/${enc(D.of.id)}">${icon("compare", 15)}Compare with ${MINE && MINE.example ? "the example" : "yours"}</a>` : "";
}
async function view(id, at = "#/") {
  const x = id && await other(id);
  if (id && !x) return false;
  VIEW = id || ""; D = x || MINE;
  keep("view", VIEW || null);
  history.pushState(null, "", at);
  await showProject();
  main().scrollTop = 0;
  return true;
}
async function bring(link) {
  const r = await (await fetch("/api/import", { method: "POST", headers: { "Content-Type": "application/json", "X-Review-Token": MINE.token }, body: JSON.stringify({ link }) })).json();
  if (!r.ok) throw new Error(r.error || "it could not be read");
  delete OTHERS[r.of.id];
  LIST = LIST.filter(o => o.id !== r.of.id).concat(r.of);
  return r.of;
}

/* ── the windows ── */
const importForm = then => `<form class="import" data-import="${then}"><label for="link-${then}">A GitHub link</label>
  <div class="row"><input id="link-${then}" name="link" type="text" inputmode="url" autocomplete="off" spellcheck="false" placeholder="https://github.com/owner/project" required><button class="btn go">${then === "compare" ? "Compare" : "Import"}</button></div>
  <p class="say small muted" role="status">It works for a project that publishes its <span class="mono">forkproof/</span> folder. The app reads that folder, and the project's own files it names, from GitHub, for viewing only.</p></form>`;
const known = then => (LIST.length ? `<div class="known"><h4>Read before</h4>${LIST.map(o => `<button type="button" class="btn" data-${then}="${esc(o.id)}">${icon("folder", 15)}${esc(o.name)}<small>${esc(o.who)}</small></button>`).join("")}</div>` : "");
const SAY = "Use the forkproof skill on this project and open the review app";
function startWindow() {
  const sample = MINE.sample;
  return `<div class="start"><div class="start-top"><img src="mark.svg" alt="" width="46" height="83"><div><div class="overline">Welcome</div><h2>Review your own project</h2>
      <p>${sample ? "This folder has no contract of its own yet." : "What is open behind this window is Forkproof's example."} Your project takes its place as soon as you start.</p></div>
      <button type="button" class="shut" data-close aria-label="Close this window">${icon("close", 18)}</button></div>
    <div class="start-cols"><section><h3>${icon("play", 17)}Start</h3><ol>
        <li><b>Open your project's folder</b> with the AI you use: Claude Code, Codex, Cursor, or any other that has the skill.</li>
        <li><b>Tell it:</b><span class="copy"><code>${SAY}</code><button type="button" class="btn" data-copy="${SAY}">Copy</button></span></li>
        <li><b>Keep this page open.</b> When the review of your project starts, this page turns into it by itself.</li></ol>
        <p class="small muted">Without an AI, in a terminal, inside your project's folder: <span class="mono">npx forkproof add</span></p></section>
      <section><h3>${icon("bring", 17)}Look at another project</h3><p class="small">Any project that publishes its Forkproof review on GitHub can be opened here, or compared with yours.</p>${importForm("view")}${known("view")}</section></div>
    <div class="start-foot"><button type="button" class="btn" data-close>${sample ? "Close" : "See the example first"}</button></div></div>`;
}
const importWindow = () => `<div class="start one"><div class="start-top"><div><div class="overline">For viewing only</div><h2>Import another project</h2><p>Your own project stays as it is. A button brings you back to it.</p></div><button type="button" class="shut" data-close aria-label="Close this window">${icon("close", 18)}</button></div>${importForm("view")}${known("view")}</div>`;
function openWindow(html) {
  const w = $("#window");
  w.innerHTML = html;
  if (!w.open) w.showModal();
  (w.querySelector(".import input:only-of-type") && !w.querySelector("ol") ? w.querySelector("input") : w.querySelector("[data-copy], input"))?.focus();
}
/* once, when the app opens: only when there is no project of the reader's to show */
async function start() {
  if (!LIVE) return;
  try { LIST = (await getJSON("/api/others")).others || []; } catch (e) { LIST = []; }
  if (MINE.ok && (MINE.example || MINE.sample) && !D.of && !keep("started") && !/[?&]start=no\b/.test(location.search)) openWindow(startWindow());
}

document.addEventListener("submit", async e => {
  const f = e.target.closest("[data-import]");
  if (!f) return;
  e.preventDefault();
  const say = f.querySelector(".say"), go = f.querySelector(".go"), was = go.textContent;
  say.className = "say small"; say.textContent = "Reading it from GitHub\u2026"; go.disabled = true;
  try {
    const of = await bring(f.elements.link.value);
    keep("started", "1");
    if ($("#window").open) $("#window").close();
    if (f.dataset.import === "compare") { if (location.hash === `#/compare/${enc(of.id)}`) route(); else location.hash = `#/compare/${enc(of.id)}`; }
    else await view(of.id);
  } catch (err) {
    say.className = "say small bad"; say.textContent = `${err.message}.`.replace(/\.\.$/, "."); go.disabled = false; go.textContent = was;
  }
});
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-open], [data-close], [data-back], [data-copy], button[data-view], button[data-compare]");
  if (!b) { if (e.target.id === "window") e.target.close(); return; }          // a click beside the window closes it
  if (b.dataset.open) openWindow(importWindow());
  else if ("back" in b.dataset) view("");
  else if ("close" in b.dataset) $("#window").close();
  else if (b.dataset.view) { if ($("#window").open) $("#window").close(); if (!(await view(b.dataset.view))) openWindow(importWindow()); }
  else if (b.dataset.compare) location.hash = `#/compare/${enc(b.dataset.compare)}`;
  else if (b.dataset.copy) { try { await navigator.clipboard.writeText(b.dataset.copy); b.textContent = "Copied"; } catch (err) { b.textContent = "Select it and copy"; } }
});
document.addEventListener("close", e => { if (e.target.id === "window") keep("started", "1"); }, true);

/* ── two projects side by side ── */
/* what the page compares, read from one project. `v` is a number to draw, `say` what stands beside it */
function facts(d) {
  const ix = d.index, c = d.checks, p = d.plan.summary, cr = d.crops, h = d.roadmap.horizon, g = d.gas, dep = d.depend;
  const src = Object.values(ix.functions).filter(f => f.where === "src"), doors = ix.entryPoints.map(id => ix.functions[String(id)]).filter(f => f && f.where === "src" && f.mutating);
  const looks = waitingOf(c).filter(x => x.sev !== "fail").length, fails = c.hits.filter(x => x.sev === "fail").length;
  const own = Object.values(ix.contracts).filter(x => x.where === "src" && x.kind === "contract"), lines = Object.values(ix.files).filter(f => f.where === "src").reduce((a, f) => a + (+f.lines || 0), 0);
  const reached = doors.filter(f => testsReaching(f, d)).length, q = g && g.quality, gates = h ? h.gates.filter(x => x.reached).length : null;
  const kinds = k => dep.items.filter(i => i.class === k).length, docs = d.docs.expected, done = docs.filter(e => e.exists && !e.placeholders).length;
  const costs = g ? g.functions.filter(f => f.mutating && gasAt(f, "amsterdam", g)) : [], top = costs.slice().sort((a, b) => gasAt(b, "amsterdam", g).paid - gasAt(a, "amsterdam", g).paid)[0];
  const lic = [...new Set(Object.values(ix.files).filter(f => f.where === "src").map(f => f.license).filter(Boolean))];
  const no = say => ({ v: null, say });
  return {
    level: { v: cr.level, say: `${cr.level} of ${cr.of}` },
    ...Object.fromEntries(cr.properties.map(x => [x.id, { v: { good: 3, medium: 2, transparent: 1, unknown: 0, bad: 0 }[x.rating] ?? 0, say: x.ratingTitle, rating: x.rating, title: x.title }])),
    upgrade: { v: cr.upgradeable ? 0 : 1, say: cr.upgradeable ? "yes" : "no" },
    expiry: h ? { v: gates, say: h.ready ? "ready for ossification" : h.until && answersWritten(d) ? `until ${h.expiry}` : "no date yet", of: h.gates.length } : no(missingSay(d, "roadmap.horizon")),
    forksOpen: { v: d.roadmap.summary.scheduledOpen, say: String(d.roadmap.summary.scheduledOpen) },
    gas: q ? { v: q.share, say: `${gasShare(q)} of a swap` } : no(g && gasMeasured(g).length ? "measured, and every measured call is done once: no grade" : "not measured"),
    top: top ? { v: gasAt(top, "amsterdam", g).paid, say: n0(gasAt(top, "amsterdam", g).paid), sub: top.name } : no("not measured"),
    fails: { v: fails, say: String(fails) },
    looks: { v: looks, say: String(looks) },
    clean: { v: c.summary.rulesRun ? 100 * c.summary.rulesClean / c.summary.rulesRun : 0, say: `${c.summary.rulesClean} of ${c.summary.rulesRun}` },
    lists: d.auditors ? { v: d.auditors.summary.answered, say: d.auditors.summary.answered ? `${d.auditors.summary.answered} of ${d.auditors.summary.total}` : "none" } : no(missingSay(d, "auditors")),
    findings: { v: d.docs.findings.open.length, say: String(d.docs.findings.open.length) }, kept: { v: keptFindings(d).length, say: String(keptFindings(d).length) },
    tests: { v: p.tests, say: n0(p.tests) },
    plan: { v: p.items ? 100 * p.held / p.items : 0, say: `${p.held} of ${p.items}` },
    reached: { v: doors.length ? 100 * reached / doors.length : 0, say: `${reached} of ${doors.length}` },
    open: { v: null, say: (a => (a ? { yes: "yes", partly: "partly", no: "no" }[a.answer] || "not decided" : "not said"))(cr.properties.flatMap(x => x.questions || []).find(q => q.id === "C-ANYONE")) },
    roles: (n => ({ v: n, say: n ? `${n}` : "none" }))(dep.roles.filter(r => (r.kind || "key") !== "setup").length),
    offchain: { v: kinds("offchain"), say: String(kinds("offchain")) },
    asks: dep.ladder.map(x => ({ q: x.q, yes: x.yes })),
    contracts: { v: own.length, say: String(own.length) },
    lines: { v: lines, say: n0(lines) },
    functions: { v: src.length, say: String(src.length) },
    docs: { v: docs.length ? 100 * done / docs.length : 0, say: `${done} of ${docs.length}` },
    licence: { v: null, say: lic.join(", ") || "not said" },
  };
}
/* key, what it is, which way is better (up, down, or none: a size is neither), and what the bar is measured against */
const COMPARED = [
  ["CROPS", "crops", [["level", "CROPS level", "up", 4], ["upgrade", "Can somebody replace the code?", "word"]]],
  ["Ethereum's upgrades", "forks", [["expiry", "Expiry date", "up"], ["forksOpen", "Scheduled changes with no answer that holds", "down"]]],
  ["Gas, under Glamsterdam", "gas", [["gas", "The call the gas grade rests on", "down"], ["top", "The dearest function", "down"]]],
  ["Audit checks", "checks", [["fails", "Places that break a rule", "down"], ["looks", "Places not read yet", "down"], ["clean", "Rules that found nothing", "up", 100], ["lists", "Rows of the auditors' lists answered", "up"], ["findings", "Open findings", "down"], ["kept", "Accepted findings, still in the code", "down"]]],
  ["Tests", "tests", [["tests", "Tests", ""], ["plan", "Lines of the test plan held", "up", 100], ["reached", "State-changing functions a test reaches", "up", 100]]],
  ["Who and what it needs", "layers", [["open", "Can anybody use it?", "word"], ["roles", "Roles with a power of their own", "down"], ["offchain", "Kinds of off-chain help", "down"]]],
  ["Size and papers", "docs", [["contracts", "Contracts", ""], ["lines", "Lines of source", ""], ["functions", "Functions", ""], ["docs", "Audit documents written", "up", 100], ["licence", "Licence of the source", "word"]]],
];
const ahead = (a, b, way) => (!way || way === "word" || a.v == null || b.v == null || a.v === b.v ? 0 : (a.v > b.v) === (way === "up") ? -1 : 1);
function duel(key, name, way, max, A, B) {
  const a = A[key], b = B[key], win = ahead(a, b, way), top = max || a.of || b.of || Math.max(1, a.v || 0, b.v || 0);
  const side = (x, w, cls) => `<span class="duel-say ${cls}">${w ? `<i class="win" title="ahead">${OKG}</i>` : ""}${esc(x.say)}${x.sub ? `<small class="mono">${esc(x.sub)}</small>` : ""}</span>`;
  const bar = (x, cls) => `<span class="duel-bar ${cls}">${way === "word" || x.v == null ? "" : `<i style="width:${Math.max(x.v ? 2 : 0, Math.min(100, 100 * x.v / top))}%"></i>`}</span>`;
  return `<div class="duel${win < 0 ? " left" : win > 0 ? " right" : ""}">${side(a, win < 0, "a")}${bar(a, "a")}<b>${esc(name)}</b>${bar(b, "b")}${side(b, win > 0, "b")}</div>`;
}
const plants = d => `<div class="plants">${d.crops.properties.map(p => `<span${tipOf(`${p.title}: ${p.ratingTitle}`)}><abbr title="${esc(p.title)}">${esc(p.letters)}</abbr>${plant(p.rating, `${p.title}: ${p.ratingTitle}`)}<small>${esc(p.ratingTitle)}</small></span>`).join("")}</div>`;

async function pageCompare(parts, m) {
  if (!LIVE) { m.innerHTML = `<div class="page"><h1>Compare</h1><p class="lead">Comparing works in the app on your computer, not in this published copy.</p></div>`; return; }
  const id = parts[1] || (LIST[LIST.length - 1] || {}).id || "", theirs = id ? await other(id) : null;
  if (!/^#\/compare/.test(location.hash)) return;                    // the reader went on while it was read
  const head = `${sectionTitle("compare", "Compare")}<p class="lead">${theirs ? "Two projects on the points that matter most. Both columns are each project's own review of itself, read the same way." : "Put your project beside another one: CROPS, fork security, gas, audit checks, tests, and what each of them needs to run."}</p>`;
  if (!theirs || !mineReady()) {
    m.innerHTML = `<div class="page compare">${head}
      ${mineReady() ? "" : `<div class="notice">${MINE.sample ? "Your project has no contract of its own yet" : "Your project does not compile now"}, so there is nothing to compare from. You can still look at another project.</div>`}
      <div class="card compare-ask">${icon("compare", 28)}<div><h3>Which project?</h3>${importForm(mineReady() ? "compare" : "view")}${known(mineReady() ? "compare" : "view")}${id && !theirs ? '<p class="small muted">The project you compared with is not open any more. Import it again.</p>' : ""}</div></div></div>`;
    return;
  }
  const A = facts(MINE), B = facts(theirs), all = COMPARED.flatMap(s => s[2]), wins = [0, 0, 0];
  for (const [k, , way] of all) if (way && way !== "word") wins[ahead(A[k], B[k], way) + 1]++;
  const made = d => (d.of ? `Made with Forkproof ${esc(madeWith(d) || "of a version it does not say")}${d.of.made ? ` on ${esc(d.of.made)}` : ""}` : `Read now by Forkproof ${esc(appVersion())}${ours().state === "behind" || ours().state === "ahead" ? `, its files written with ${esc(ours().project.version)}` : ""}`);
  const card = (d, cls, who) => `<div class="card side ${cls}"><div class="side-top"><span class="tag">${esc(who)}</span><h2>${esc(d.index.project.name)}</h2>${d.of ? `<span class="small">${esc(d.of.who)}</span>` : ""}<a class="made-with small" href="#/version">${icon("version", 14)}${made(d)}</a></div>${coverRings(d, true)}</div>`;
  const age = reviewAge(theirs), mineOld = ours().state === "behind";
  const pairs = MINE.crops.properties.map(p => p.id).filter(x => B[x]);
  m.innerHTML = `<div class="page compare">${head}
    <div class="sides">${card(MINE, "a", MINE.example ? "The example" : "Your project")}<div class="versus"><b>${wins[0]}</b><span>ahead</span><i></i><b>${wins[1]}</b><span>the same</span><i></i><b>${wins[2]}</b><span>ahead</span></div>${card(theirs, "b", "Imported")}</div>
    ${age.html ? `<div class="notice version-note${age.way > 0 ? " warn" : ""}">${icon("version", 20)}<div>${age.html}<p class="small muted">A point that one of the two versions does not measure is compared for nobody.</p></div></div>` : ""}
    ${mineOld ? `<a class="notice version-note" href="#/version">${icon("version", 20)}<div><b>Your project's Forkproof files were written with ${esc(ours().project.version)}.</b><p>This app (${esc(appVersion())}) reads them as they are, so the comparison holds. The page Versions says what to do once to bring the project to ${esc(appVersion())}.</p></div>${icon("arrow", 16)}</a>` : ""}
    <div class="toolbar">${LIST.filter(o => o.id !== id).map(o => `<button type="button" class="btn" data-compare="${esc(o.id)}">${icon("compare", 14)} ${esc(o.name)}</button>`).join("")}<button type="button" class="btn" data-open="import">Import another one</button><button type="button" class="btn" data-view="${esc(id)}">${icon("eye", 14)} Open ${esc(theirs.index.project.name)}</button></div>
    ${COMPARED.map(([title, sign, rows]) => `<section class="card duels"><h3>${icon(sign, 18)}${esc(title)}</h3>
      ${sign === "crops" ? `<div class="duel-plants">${plants(MINE)}<span></span>${plants(theirs)}</div>` : ""}
      ${sign === "forks" && MINE.roadmap.horizon && theirs.roadmap.horizon ? `<div class="duel-roads"><div><span class="tag a">${esc(MINE.index.project.name)}</span>${road(MINE)}</div><div><span class="tag b">${esc(theirs.index.project.name)}</span>${road(theirs)}</div></div>` : ""}
      ${rows.map(([k, name, way, max]) => duel(k, name, way, max, A, B)).join("")}
      ${sign === "layers" ? A.asks.map(q => { const y = B.asks.find(x => x.q === q.q) || {}, s = v => (v == null ? st("quiet", "-", "Not said") : v ? st("good", OKG, "Yes") : st("warning", "?", "No")); return `<div class="duel ask"><span class="duel-say a">${s(q.yes)}</span><b>${esc(q.q)}</b><span class="duel-say b">${s(y.yes)}</span></div>`; }).join("") : ""}</section>`).join("")}
    <p class="small muted">A check mark says who is ahead on a point that has a better side; a size has none. ${pairs.length ? "The four CROPS plants are not counted in the score: the level already counts them. " : ""}A project that measured nothing on a point is ahead on none. Two self-reviews side by side are no verdict on which one is safer.</p></div>`;
}
