/* The review app: state, loading, routing and the overview. The code reader is in reader.js, the other pages each in the
   file of its name, the map and the audit checks in pages.js, the pictures in charts.js. Everything shown is read from the
   project by the server, but the reader's own marks (marks.js) and the prices typed on the page Gas. */
"use strict";

let D = null;            // the project the pages show: everything the server read
let MINE = null;         // the reader's own project. D is this one, unless another one is opened to look at (projects.js)
let VIEW = (() => { try { return sessionStorage.getItem("view") || ""; } catch (e) { return ""; } })();           // the id of that other project, or nothing
const LIVE = !window.FORKPROOF;      // the app on somebody's computer; a published copy has no server to ask
let STAMP = "";
let READING = null;      // the steps of the reading that runs now, or nothing (loading.js)
let BEHIND = null;       // why the review on the page is not the one of the files as they are now, or nothing (loading.js)
const FILES = {};        // path -> {text, sha256, ok}
const $ = (s, r) => (r || document).querySelector(s);
const main = () => $("#main");

const F = id => D.index.functions[String(id)];
const enc = encodeURIComponent;
const codeHref = (file, line) => `#/code/${enc(file)}/${line || 1}`;
const fnLink = (id, label) => F(id) ? `<a class="mono" href="#/fn/${id}">${esc(label || F(id).short)}</a>` : esc(label || "?");
const plural = (n, one, many) => `${n.toLocaleString("en-US")} ${n === 1 ? one : (many || one + "s")}`;
const st = (kind, glyph, label) => `<span class="st ${kind}"><i aria-hidden="true">${glyph}</i>${esc(label)}</span>`;
const OKG = "\u2713";

/* Who reads what is open: said at most once on a page. The pages ask nobody for an answer. */
const WHO_READS = "The AI that runs Forkproof reads these. Nothing here asks you for an answer.";
const SEV = {
  fail: ["critical", "!", "breaks a rule"], look: ["warning", "?", "not read yet"], note: ["quiet", "i", "a note"],
};
const RULE_SEV = { ...SEV, look: ["quiet", "?", "needs a reading"] };         // what a rule asks for, beside its name
const answeredAs = (h, state) => !!h.answer && !h.answer.stale && h.answer.state === state;
const reasoned = c => c.hits.filter(h => h.sev === "fail" && answeredAs(h, "ok")).length;
function hitState(h) {
  const a = h.answer;
  if (h.sev === "fail" && answeredAs(h, "ok")) return st("serious", "!", "breaks a rule, with a written reason");       // a reason never makes it disappear
  if (a && !a.stale && a.state === "ok") return st("good", OKG, "answered: fine");
  if (a && !a.stale && a.state === "issue") return st("serious", "!", "marked as an issue");
  if (h.proof) return st("good", OKG, "settled by the code");
  if (h.together) return h.together === "issue" ? st("serious", "!", "an issue, by one reading of several places") : st("good", OKG, "fine, by one reading of several places");
  if (a && a.stale) return st("warning", "?", "answered, but the code changed since");
  return st(...SEV[h.sev]);
}
/* the same count as the server's (answered.py): a place that breaks a rule is open until a reason is written, whatever else is said of it */
const isOpen = h => h.sev !== "note" && !answeredAs(h, "ok") && (h.sev === "fail" || !(h.proof || h.together || answeredAs(h, "issue")));
const PLAN = { held: ["good", OKG, "held"], read: ["warning", "?", "not decided"], owed: ["quiet", "-", "owed"] };
const ROW = {
  tied: ["good", OKG, "answered by a test"], answered: ["good", OKG, "answered in words"], owed: ["serious", "!", "touches this code, no answer"],
  read: ["warning", "?", "not read yet"], untouched: ["quiet", "-", "touches nothing found"], nothing: ["quiet", "-", "no answer needed"],
};
const LADDER = { done: ["good", OKG, "done"], partly: ["warning", "~", "partly"], todo: ["quiet", "-", "to do"], optional: ["quiet", "-", "optional"] };
const FIRM = { live: 5, scheduled: 4, listed: 4, candidate: 3, research: 2, speculation: 1, declined: 0 };
function firm(row) {
  const n = FIRM[row.firm] || 0;
  let dots = "";
  for (let i = 0; i < 4; i++) dots += `<b class="${i < Math.min(n, 4) ? "on" : ""}"></b>`;
  return `<span class="firm" aria-hidden="true">${dots}</span>${esc(row.firm === "research" ? "research direction" : row.firm)}`;
}
function seg(parts, label) {
  const total = parts.reduce((a, p) => a + p[1], 0) || 1;
  const text = parts.filter(p => p[1]).map(p => `${p[2]}: ${p[1]}`).join(", ");
  return `<div class="seg" role="img" aria-label="${esc((label ? label + ". " : "") + text)}" data-tip="${esc(text)}">` +
    parts.filter(p => p[1]).map(p => `<span class="${p[0]}" style="flex:${p[1] / total}"></span>`).join("") + `</div>`;
}
function legend(parts) {
  return `<div class="legend">` + parts.map(p => `<span><i class="sw" style="background:var(--${p[0] === "none" ? "line" : p[0] === "quiet" ? "axis" : p[0]})"></i>${esc(p[2])} ${p[1]}</span>`).join("") + `</div>`;
}
const classDot = c => `<i class="dot ${esc(c)}"></i>`;
function kindChip(kindId, href) {
  const k = D.depend.kinds.find(x => x.id === kindId);
  if (!k) return "";
  const inner = `${classDot(k.class)}${esc(k.title)}`;
  return href ? `<a class="chip" href="${href}">${inner}</a>` : `<span class="chip">${inner}</span>`;
}
function guardText(f) {
  const g = f.guard || { open: true, by: [], modifiers: [] };
  /* a modifier named like a role whose body looks at nobody who calls: the proof is the line of that body */
  const quiet = (g.unnamed || []).map(m => `\`${m.name}\` looks at nobody who calls: line ${m.line} of ${m.file}`).join("; ");
  if (g.open) return ((g.own || []).length ? "anyone, for what is their own" : "anyone") + (quiet ? ` (${quiet})` : "");
  /* what the caller is compared with says who that is: a key somebody holds is named bare; a contract is said to be one */
  const say = b => (b.kind === "self" || b.to.replace(/\s/g, "") === "address(this)" ? "the contract itself" : b.kind === "app" ? `${b.to} (a contract of the app)`
    : b.kind === "outside" ? `${b.to} (another protocol's contract, calling back)` : b.kind === "unknown" ? `${b.to} (${b.why ? "not decided: " + b.why : "fixed for good, holder not said"})`
    : b.list ? `the addresses on the list ${b.to}${(b.filled || []).length ? ", which " + b.filled.join(", ") + " fills" : ""}` : b.to);
  return [...g.by.map(say), ...g.modifiers].filter((x, i, a) => a.indexOf(x) === i).join(", ");
}
/* Who may call an entry point of the dependency map, in words. A review written by an older version has no `who`. */
function whoMay(e) {
  const who = e.who || (e.open ? "anyone" : "key");
  return who === "anyone" ? "anyone" : who === "own" ? "anyone, for what is their own" : who === "self" ? "the contract itself" : who === "app" ? `${e.guard} (a contract of the app)`
    : who === "outside" ? `${e.guard} (another protocol's contract, calling back)` : who === "unknown" ? `${e.guard} (${((e.by || []).find(b => b.why) || {}).why ? "not decided: " + (e.by || []).find(b => b.why).why : "fixed for good, holder not said"})` : e.guard;
}

/* Shared line icons. The names and counts beside them carry the meaning. */
const ICONS = {
  overview: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  code: "m7 7-5 5 5 5m10-10 5 5-5 5M14 4l-4 16",
  map: "M9 3h6v5H9z M2 16h6v5H2z M16 16h6v5h-6z M12 8v4M5 16v-4h14v4",
  checks: "m12 2 8 3v6c0 5-3 8-8 11-5-3-8-6-8-11V5z m-3.5 9.5 2.4 2.4 4.8-5",
  crops: "M12 21V9m0 6C7 16 4 13 3.5 9.5 8 9 11.5 11 12 15Zm0-3c5 .5 8-2.5 8.5-7C16 4.5 12.5 7 12 12Z",
  forks: "M7 7v10m0-10a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Zm0 15a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5ZM17 7a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Zm0 0v2c0 5-10 2-10 8",
  tests: "M9 3h6m-5 0v7L4 19a1.4 1.4 0 0 0 1.2 2h13.6a1.4 1.4 0 0 0 1.2-2l-6-9V3M7.5 14h9",
  docs: "M6 2.5h8l5 5V21H5V2.5z M14 3v5h5M9 12h6M9 16h5",
  cube: "m12 2 9 5v10l-9 5-9-5V7z M3 7l9 5 9-5M12 12v10",
  layers: "m12 2 10 5-10 5L2 7zM2 12l10 5 10-5M2 17l10 5 10-5",
  entry: "M11 4h8v16h-8M3 12h11m-4-4 4 4-4 4",
  sun: "M17 12a5 5 0 1 0-10 0 5 5 0 0 0 10 0ZM12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5",
  moon: "M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10Z",
  arrow: "M5 19 19 5M6 5h13v13",
  chip: "M5 5h14v14H5z M9 9h6v6H9z M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3",
  info: "M22 12a10 10 0 1 0-20 0 10 10 0 0 0 20 0ZM12 11v5m0-9v.1",
  user: "M16 8a4 4 0 1 0-8 0 4 4 0 0 0 8 0ZM4 21v-1a6 6 0 0 1 6-5h4a6 6 0 0 1 6 5v1",
  folder: "M2 5h8l2 3h10v12H2z",
  note: "M5 3h14v13l-5 5H5z M14 21v-5h5M9 8h6m-6 4h3",
  alert: "M12 3 2 20h20ZM12 9v4m0 3v.1",
  shield: "m12 2 8 3v6c0 5-3 8-8 11-5-3-8-6-8-11V5z",
  pen: "m4 20 1-5L16 4l4 4L9 19z M14 6l4 4",
  bell: "M6 17V11a6 6 0 0 1 12 0v6l2 2H4zM10 22h4",
  eye: "M2 12c5-8 15-8 20 0-5 8-15 8-20 0Zm13 0a3 3 0 1 0-6 0 3 3 0 0 0 6 0Z",
  coin: "M21 12a9 9 0 1 0-18 0 9 9 0 0 0 18 0ZM12 7l3.5 5L12 17l-3.5-5z",
  pin: "M9 3h6l-1 7 4 4H6l4-4zM12 14v7",
  gas: "M4 21V5a2 2 0 0 1 2-2h7a2 2 0 0 1 2 2v16M2.5 21h14M7 7h5v4H7zM15 11h2a2 2 0 0 1 2 2v4a1.6 1.6 0 0 0 3 0V9l-3.5-3.5",
  bring: "M12 3v11m-4-4 4 4 4-4M4 15v5h16v-5",
  compare: "M8 3v18M16 3v18M3 8h5m-5 5h5m8-5h5m-5 5h5",
  back: "M10 5 3 12l7 7M3 12h18",
  close: "M5 5l14 14M19 5 5 19",
  play: "M7 4v16l13-8z",
  flag: "M5 21V4m0 0c5-3 9 3 14 0v10c-5 3-9-3-14 0",
};
Object.assign(ICONS, ICONS_MORE);
function icon(name, size = 18) {
  return `<svg aria-hidden="true" class="icon i-${name}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="${ICONS[name]}"/></svg>`;
}

$("#theme").innerHTML = icon("sun") + icon("moon");
$("#menu").innerHTML = icon("menu") + icon("close");
$("#find-sign").innerHTML = icon("search", 16);
$("#find-link").innerHTML = icon("search", 18);
$("#project").insertAdjacentHTML("afterbegin", icon("cube", 17));
// Contour lines in the navigation footer.
$(".terrain").innerHTML = Array.from({ length: 24 }, (_, i) =>
  `<path d="M-10 ${38 + 3*i} C49 ${-15 + 6*i} 74 ${145 - i} 140 ${68 + i} S225 ${18 + i*5} 255 ${50 + 3*i}"/>`).join("");

/* ── loading ── */
async function getJSON(url) {
  const r = await fetch(url, { cache: "no-store" });
  return r.json();
}
async function load() {
  // the compiler numbers the functions again at every change: the address keeps the same function by its name
  const named = /^#\/(fn|map|tests|gas)\/(\d+)$/.exec(location.hash), before = named && D && D.ok && F(named[2]);
  const wait = LIVE && !MINE ? waitForReading() : null;             // nothing is on the screen yet: the steps of the reading
  try { MINE = olderShape(await getJSON("/api/index")); } finally { if (wait) wait.stop(); }        // the review of before may be an older version's
  STAMP = MINE.stamp || "";
  D = (VIEW && await other(VIEW)) || MINE;
  if (D === MINE) VIEW = "";
  if (before && D.ok) {
    const now = Object.values(D.index.functions).find(f => f.key === before.key && f.file === before.file);
    history.replaceState(null, "", now ? `#/${named[1]}/${now.id}` : named[1] === "fn" ? `#/code/${enc(before.file)}` : `#/${named[1]}`);
  }
  await loadMarks();
  rememberVisit();
  await showProject();
}
/* the frame around the pages, for the project shown, and then the page */
async function showProject() {
  const pr = D.ok ? D.index.project : D.project;
  $("#brand-sub").textContent = pr.name;
  $("#brand-note").textContent = D.of ? "View only" : D.example ? "Example" : D.sample ? "Sample" : "";
  $("#project").title = D.of ? `${D.of.who}, read from GitHub` : D.example ? "Forkproof’s example, not your project" : D.sample ? "No contract of yours yet" : pr.name;
  $("#watch").classList.toggle("ready", !D.of);
  document.title = `Review of ${pr.name}`;
  for (const k of Object.keys(FILES)) delete FILES[k];
  $("#find").hidden = !D.ok || !!D.sample;
  frame();
  versionSign();
  if (LIVE) readingSign(READING);
  await route();
}
async function poll() {
  try {
    const s = await getJSON("/api/stamp");
    READING = s.reading || null;
    BEHIND = s.behind || null;
    readingSign(READING);
    // the example gave its address to a real project: open that one from its first page
    if (MINE && s.projectId && s.projectId !== MINE.projectId) { location.replace("/"); return; }
    if (s.marks !== undefined && s.marks !== MARKS.stamp && !VIEW && s.stamp === STAMP) { await loadMarks(); repaint(); }      // marked in another window
    if (s.stamp && s.stamp !== STAMP) {
      if (VIEW) { MINE = olderShape(await getJSON("/api/index")); STAMP = MINE.stamp || ""; }        // another project is on the screen: leave it
      else {
        const y = main().scrollTop, src = $("#source"), sy = src ? src.scrollTop : 0;
        await load();
        main().scrollTop = y;
        if ($("#source")) $("#source").scrollTop = sy;
      }
    }
  } catch (e) { /* the server stopped: keep the page */ }
  setTimeout(poll, READING ? 700 : 2000);                            // closer together while a reading runs, to draw how far it is
}

/* ── navigation ── */
const PAGES = [
  ["", "Overview", "Workspace"], ["tour", "Guided tour"], ["code", "Code"], ["map", "Map"],
  ["checks", "Audit checks", "Review"], ["auditors", "Auditors"], ["why", "Why"], ["crops", "CROPS"], ["forks", "Coming forks"], ["gas", "Gas"], ["tests", "Tests"], ["proofs", "Proofs"], ["docs", "Documents"], ["places", "Repository"],
  ["review", "My review", "Yours"], ["changes", "Changes"],
];
function nav() {
  const cur = (location.hash.replace(/^#\/?/, "").split("/")[0]) || "";
  const section = { fn: "code", doc: "docs", ref: "docs", chain: "crops" }[cur] || cur, mine = !!D && canMark() && !D.sample;
  $("#current").textContent = section === "compare" ? "Compare" : section === "find" ? "Search" : section === "version" ? "Versions" : (PAGES.find(([k]) => k === section) || PAGES[0])[1];
  let counts = {};
  $("#build").replaceChildren();
  if (D && D.ok && !D.sample) {
    const open = waitingOf(D.checks);
    const fails = open.filter(h => h.sev === "fail").length;
    counts = {
      code: `<span title="Entry points" aria-label="${D.index.entryPoints.length} entry points">${D.index.entryPoints.length}</span>`,
      checks: open.length ? `${fails ? st("critical", "!", String(fails)) : ""} ${open.length - fails ? st("warning", "?", String(open.length - fails)) : ""}` : st("good", OKG, "0"),
      forks: D.roadmap.summary.scheduledOpen ? st("serious", "!", String(D.roadmap.summary.scheduledOpen)) : st("good", OKG, "0"),
      tests: `${D.plan.summary.held}/${D.plan.summary.items}`,
      gas: D.gas?.quality ? `<span title="${esc(gasSubject(D.gas.quality))} as a share of one Uniswap swap" aria-label="${esc(gasSubject(D.gas.quality))} costs ${esc(gasShare(D.gas.quality))} of a Uniswap swap">${esc(gasShare(D.gas.quality).replace("% to ", "–"))}</span>` : "",
      auditors: D.auditors?.summary.total ? `<span title="Rows answered in the lists that were started">${D.auditors.summary.answered}/${D.auditors.summary.total}</span>` : "",
      tour: tourSteps().length ? `<span title="Steps">${tourSteps().length}</span>` : "",
      proofs: proofCount(),
      why: `<span title="Reasons written down">${D.docs.why.length}</span>`,
      crops: `<span title="CROPS level" aria-label="CROPS level ${D.crops.level} of ${D.crops.of}">${D.crops.level}/${D.crops.of}</span>`,
    };
    if (mine) {
      const n = tally(book().implemented.map(f => ({ s: onFn(f) }))), marks = Object.values(MARKS.all), asked = marks.filter(x => x.state === "question").length, wrong = marks.filter(x => x.state === "issue").length;
      counts.review = `${wrong ? st("critical", "!", String(wrong)) : ""} ${asked ? st("warning", "?", String(asked)) : ""}` + (wrong || asked ? "" : `<span title="Functions you marked">${n.done}/${n.all}</span>`);
      counts.changes = n.stale ? st("warning", "?", String(n.stale)) : "";
    }
    $("#build").innerHTML = `${icon("chip", 19)}<div>${esc(D.index.how)}<small>${D.index.kept ? "No source changed since it was read" : `Read in ${esc(D.index.buildSeconds)} s`}${D.index.project.commit ? ` · ${esc(D.index.project.commit)}` : ""}</small></div>`;
  }
  $("#links").innerHTML = PAGES.filter(([k]) => mine || !["review", "changes"].includes(k)).map(([k, label, group]) =>
    (group ? `<div class="nav-title">${group}</div>` : "") +
    `<a href="#/${k}" title="${esc(label)}" ${section === k ? 'class="on" aria-current="page"' : ""}>${icon(k || "overview")}<span>${esc(label)}</span>${counts[k] ? `<span class="count">${counts[k]}</span>` : ""}</a>`).join("");
}

function route() {
  nav();
  const parts = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  const m = main();
  if (!D) return;
  if (parts[0] === "compare") return pageCompare(parts, m);
  if (!D.ok) {
    m.innerHTML = `<div class="page"><h1>The contracts do not compile</h1><p class="lead">Nothing was read. The compiler said:</p>` +
      (D.errors || []).map(e => `<pre class="codeline">${esc(e)}</pre>`).join("") +
      `<p class="muted">Fix the error and save: this page reads the project again by itself.</p></div>`;
    return;
  }
  const page = parts[0] || "";
  if (D.sample && !["docs", "doc", "ref"].includes(page)) return pageSample(m);
  const table = {
    "": pageOverview, code: pageCode, fn: pageCode, map: pageMap, checks: pageChecks, auditors: pageAuditors, crops: pageCrops, chain: pageCrops, forks: pageForks, gas: pageGas,
    tests: pageTests, proofs: pageProofs, docs: pageDocs, doc: pageReader, ref: pageReader, tour: pageTour, why: pageWhy, review: pageReview, changes: pageChanges, find: pageFind, version: pageVersion, places: pagePlaces,
  };
  const draw = () => (table[page] || pageOverview)(parts, m);
  if (!D.of) return draw();
  // an imported review may come from another version, or from somebody who wrote it by hand: a page it cannot fill says so
  const sorry = () => { m.innerHTML = `<div class="page"><h1>This page cannot be shown</h1><p class="lead">The review of ${esc(D.of.name)} was made with Forkproof ${esc(D.of.version || "of a version it does not say")}, and this app is ${esc(appVersion())}. What this page needs is not in that review. The other pages may still open, and <a href="#/version">Versions</a> says what differs.</p></div>`; };
  try { const drawn = draw(); return drawn && drawn.catch ? drawn.catch(sorry) : drawn; } catch (e) { return sorry(); }
}

/* ── a project with no contract of its own ── */
function pageSample(m) {
  const c = Object.values(D.index.contracts).find(x => x.name === "Counter");
  m.innerHTML = `<div class="page">
    <div class="banner"><div class="banner-copy"><div class="overline">Project overview</div><h1>${esc(D.index.project.name)}</h1></div></div>
    <p class="lead">This project has no contract of its own yet.</p>
    <div class="card"><p style="margin:0">The only contract here is <span class="mono">${esc(c.file)}</span>, the sample that <span class="mono">forge init</span> writes, so there is nothing of yours to show.
      Save your first contract and this page fills in by itself: the code, the map, the audit checks, what the app depends on, the coming forks and the test plan.</p>
      <p class="muted small" style="margin:10px 0 0">When your first contract is written, delete the sample and its two companions: <span class="mono">test/Counter.t.sol</span> and <span class="mono">script/Counter.s.sol</span>.</p></div>
    <h2>Until then</h2>
    <p class="lead"><a href="#/docs">Read the reference library</a>: how to design a contract that holds value, what the coming forks change, how to test it and how to audit it.</p>
  </div>`;
}

/* ── overview ── */
function pageOverview(parts, m) {
  const ix = D.index, pr = ix.project, c = D.checks.summary, rs = D.roadmap.summary, ps = D.plan.summary, dep = D.depend;
  const open = waitingOf(D.checks), broken = c.fail, why = reasoned(D.checks), looks = open.filter(h => h.sev !== "fail").length, unread = D.checks.hits.filter(h => h.sev !== "fail" && isOpen(h)).length;
  const srcContracts = Object.values(ix.contracts).filter(x => x.where === "src" && x.kind === "contract");
  const todo = [];                                          // what is left, each as a fact with the page that shows it
  if (!ix.testsOk) todo.push(["The tests do not compile, so the contracts were read alone.", "#/tests"]);
  const found = D.docs.findings.open.length, kept = keptFindings(D).length, nameless = (D.docs.findings.unread || []).length;
  if (found) todo.push([`${plural(found, "finding is", "findings are")} open.`, "#/docs/findings"]);
  if (nameless) todo.push([`${plural(nameless, "entry", "entries")} under "Open" in ${docName("findings")} ${nameless === 1 ? "has" : "have"} no id of a finding, so ${nameless === 1 ? "it was" : "they were"} not read as one.`, "#/docs/findings"]);
  if (kept) todo.push([`${plural(kept, "finding is", "findings are")} accepted by the builder, and still in the code.`, "#/docs/findings"]);
  if (broken) todo.push([`${plural(broken, "place breaks", "places break")} a rule${why ? `, ${why === broken ? (why === 1 ? "with a written reason" : "each with a written reason") : `${why} of them with a written reason`}` : ""}.`, "#/checks"]);
  if (unread) todo.push([`${plural(unread, "place")} of the audit checks ${unread === 1 ? "is" : "are"} not read yet${looks < unread ? `: ${plural(looks, "reading")} would settle them` : ""}.`, "#/checks"]);
  const undecided = D.crops.properties.flatMap(p => p.questions).filter(q => q.counts && q.answer === "unknown" && !q.retired).length, unnamed = projectsOf(false).filter(p => p.wait).length;
  if (undecided) todo.push([`${plural(undecided, "question")} of CROPS ${undecided === 1 ? "is" : "are"} not decided yet.`, "#/crops"]);
  if (unnamed) todo.push([`${plural(unnamed, "contract")} this app calls ${unnamed === 1 ? "belongs to a project" : "belong to projects"} not named yet.`, "#/crops/depends"]);
  if (ps.untested) todo.push([`No test was found to reach ${plural(ps.untested, "entry point that changes", "entry points that change")} state.`, "#/tests"]);
  const next = D.plan.ladder.find(s => s.n === ps.next);
  if (next) todo.push([`The first step of the test framework that is not done is step ${next.n}: ${next.title}.`, "#/tests"]);
  const au = D.auditors;                                     // an imported review of an older version has none
  if (au && au.problems.length) todo.push([`${plural(au.problems.length, "answer")} to the auditors' lists ${au.problems.length === 1 ? "does" : "do"} not stand.`, "#/auditors"]);
  if (au && !au.summary.sweep) todo.push([`The sweep of ${au.lists[0].total} known kinds of bugs is not started.`, "#/auditors"]);
  const auWaits = au ? au.summary.open - Object.values(au.summary.later || {}).reduce((a, n) => a + n, 0) : 0;      // without the rows only the day of the deployment or a person answers
  if (au && au.summary.sweep && auWaits) todo.push([`${plural(auWaits, "row")} of the sweep and the auditors' lists ${auWaits === 1 ? "has" : "have"} no answer yet.`, "#/auditors"]);
  if (rs.scheduledOwed) todo.push([`${plural(rs.scheduledOwed, "scheduled change")} of Ethereum ${rs.scheduledOwed === 1 ? "touches" : "touch"} this code and ${rs.scheduledOwed === 1 ? "has" : "have"} no answer yet.`, "#/forks"]);
  const missing = D.docs.expected.filter(e => !e.exists);
  if (missing.length) todo.push([`${plural(missing.length, "audit document is", "audit documents are")} not written yet: ${missing.map(e => e.path).join(", ")}.`, "#/docs"]);
  const templates = D.docs.expected.filter(e => e.exists && e.placeholders), unwritten = templates.filter(e => !/(^|\/)SWEEP\.md$/.test(e.path));
  if (unwritten.length) todo.push([`${plural(unwritten.length, "audit document has", "audit documents have")} parts that are not filled in yet: ${unwritten.map(e => e.path).join(", ")}.`, "#/docs"]);
  for (const o of (D.tour ? D.tour.missing : []).slice(0, 2)) todo.push([`The guided tour is out of step with the code. ${o}`, "#/tour"]);
  for (const o of D.docs.outOfStep.slice(0, 4)) todo.push([`A document is out of step with the code. ${o}`, "#/docs"]);

  const tag = Object.fromEntries(dep.entries.map(e => [e.fn, e]));
  const hitsByFn = {};
  for (const h of D.checks.hits.filter(isOpen)) if (h.fn != null) hitsByFn[h.fn] = (hitsByFn[h.fn] || 0) + 1;
  const doors = ix.entryPoints.map(F).filter(f => f && f.where === "src");
  const doorRow = f => {
    const e = tag[f.id] || { tags: {} };
    return `<tr class="click" data-href="#/fn/${f.id}"><td>${fnLink(f.id)}</td><td data-label="Kind">${f.mutating ? "changes state" : "reads"}</td>` +
      `<td data-label="Who may call">${esc(guardText(f))}</td><td data-label="Needs"><div class="chips">${Object.keys(e.tags).map(k => kindChip(k)).join("") || '<span class="muted small">its own state only</span>'}</div></td>` +
      `<td class="num" data-label="Tests">${testsReaching(f)}</td><td class="num" data-label="Open checks">${hitsByFn[f.id] || 0}</td></tr>`;
  };
  const changing = doors.filter(f => f.mutating);

  const written = D.docs.expected.filter(e => e.exists && !e.placeholders).length;
  const metrics = [
    ["checks", "Audit checks", open.length, "open", [["checks", c.rulesClean, "rules without marks"], ["none", c.rulesRun - c.rulesClean, "rules with marks"]],
      `${broken} break${broken === 1 ? "s" : ""} a rule · ${looks} not read yet`, `${c.rulesClean} of ${c.rulesRun} rules found nothing`],
    ["tests", "Test plan", ps.held, `/ ${ps.items}`, [["tests", ps.held, "held"], ["read", ps.read, "not decided"], ["none", ps.owed, "owed"]],
      `${ps.held} plan items held`, `${ps.read} not decided · ${ps.owed} owed`],
    ["forks", "Fork changes", rs.scheduledOpen, "open", [["forks", rs.scheduledHeld, "answered"], ["none", rs.scheduledUntouched, "touch nothing found"], ["serious", rs.scheduledOpen, "without an answer that holds"]],
      `${plural(rs.scheduled, "scheduled change")}`, `${rs.scheduledHeld} answered · ${rs.scheduledUntouched} untouched`],
    ["docs", "Audit documents", written, `/ ${D.docs.expected.length}`, [["docs", written, "written"], ["none", D.docs.expected.length - written, "missing or incomplete"]],
      `${written} written · ${templates.length} incomplete`, `${nameless && !found ? "open findings: not known" : plural(found, "open finding")}${kept ? ` · ${kept} accepted` : ""} · ${plural(D.docs.guarantees.length, "guarantee")}`],
  ];
  const metric = ([key, label, value, unit, parts, sub, detail]) => `
    <a class="card tile metric" href="#/${key}" data-tone="${key}">
      <div class="caption">${icon(key, 19)}${label}${icon("arrow", 15)}</div>
      <div class="value">${value} <span>${unit}</span></div>
      ${seg(parts, label)}
      <div class="sub">${sub}<br>${detail}</div>
    </a>`;
  const ladder = dep.ladder.map(q => `<li><span>${esc(q.q)}</span>${q.yes === null ? st("quiet", "-", "Not decided")
    : q.yes ? st("good", OKG, "Yes") : st("warning", "?", "No")}</li>`).join("");
  m.innerHTML = `<div class="page overview">
    <section class="banner">
      <div class="banner-copy">
        <div class="overline">Project overview</div>
        <h1><span>${esc(pr.name)}</span>${D.example ? '<span class="example">Example project</span>' : ""}</h1>
        <div class="facts"><span>${icon("layers")}${plural(srcContracts.length, "contract")}</span>
          <span>${icon("entry")}${plural(ix.entryPoints.length, "entry point")}</span>
          <span>${icon("tests")}${esc(testsSaid())}</span>${dependsLine()}</div>
        <div class="compact-build">Read by ${esc(ix.how)}${ix.kept ? "" : ` in ${esc(ix.buildSeconds)} s`}<span> · Auto-refresh on</span></div>
        ${pr.commit || pr.dirty?.length ? `<div class="revision">${pr.commit ? `Commit <span class="mono">${esc(pr.commit)}</span>` : ""}${pr.dirty?.length ? ` · ${plural(pr.dirty.length, "source file")} changed` : ""}</div>` : ""}
        ${D.example ? `<div class="example-note">${icon("info", 15)}<span>Viewing Forkproof’s example. To review your own project, run <code>review.py &lt;your app's folder&gt;</code></span></div>` : ""}
      </div>
      ${coverRings(D)}
    </section>
    ${versionNotice()}
    ${expiryBox(D)}
    <div class="grid g4 metrics">${metrics.map(metric).join("")}</div>
    <div class="grid insights">
      <a class="card tile" data-tone="forks" href="#/crops/parts" title="Open what the contracts wait for and work with">
        <h2 class="caption">${icon("layers", 21)}Runtime dependencies${icon("arrow")}</h2>
        <p>${ticked(dep.headline)}</p>
        <ul class="traits">${ladder}</ul>
      </a>
      ${cropsTile()}
    </div>
    <h2>The project at a glance</h2>
    <div class="grid g3 charts">${whoMayCall()}${whereTheCodeIs()}${whatTestsReach()}</div>
    <h2>Reviewing it from zero</h2>
    <p class="lead">An order that works for somebody who has never seen this code. Each line says how far it is.</p>
    ${fromZero()}
    <h2>What is left</h2>
    ${todo.length && !D.of ? `<p class="lead">${WHO_READS}</p>` : ""}
    <div class="card next">${todo.length ? `<ol>${todo.map(t => `<li><a href="${t[1]}">${esc(t[0])}${icon("arrow", 15)}</a></li>`).join("")}</ol>`
      : `<p>${st("good", OKG, "Nothing is open in what this app can see.")} A scan finds patterns and does not replace an audit.</p>`}</div>
    <h2>Entry points</h2>
    <p class="lead">Every function somebody outside can call. Each row says who may call it, and what it needs besides the contract's own state.</p>
    ${numbers([{ n: doors.length, label: "entry points" }, { n: changing.length, label: "change state" }, { n: doors.length - changing.length, label: "only read" },
      { n: changing.filter(f => !testsReaching(f)).length, label: "change state and no test was found to reach them", tone: "serious" }, { n: doors.filter(f => hitsByFn[f.id]).length, label: "with an open audit check" }])}
    ${longList({ id: "entries", rows: doors, row: doorRow, noun: ["entry point", "entry points"], text: f => `${f.short} ${f.mutating ? "changes state" : "reads"} ${guardText(f)}`, find: "Find an entry point",
      wrap: [`<div class="card tablecard entries"><table><thead><tr><th>Entry point</th><th>Kind</th><th>Who may call</th><th>Needs</th><th class="num">Tests</th><th class="num">Open checks</th></tr></thead><tbody>`, "</tbody></table></div>"] })}
  </div>`;
}

/* the order of a review, with how far each part of it is */
function fromZero() {
  const ix = D.index, own = canMark(), b = book(), code = tally(own ? b.implemented.map(f => ({ s: onFn(f) })) : []), why = tally(own ? D.docs.why.map(w => ({ s: onWhy(w) })) : []), must = D.checks.hits.filter(h => h.sev !== "note"), au = D.auditors, rs = D.roadmap.summary;
  const held = D.docs.guarantees.filter(g => (g.tests || []).length && !g.red).length, doors = D.gas ? gasDoors().length : 0;
  const steps = [
    ["tour", "Walk the guided tour", tourSteps().length ? `${plural(tourSteps().length, "step")} through the code, in the order it makes sense.` : "The project has none of its own: the page made one from the entry points.", null],
    ["map", "See who calls whom", `${plural(ix.entryPoints.length, "entry point")}, and what each one runs.`, null],
    ["code", "Read every function, and mark it", own ? "" : `${plural(b.implemented.length, "function")} with code.`, own ? [code.done, code.all, "marked"] : null],
    ["why", "Read why it is built this way", own ? "" : `${plural(D.docs.why.length, "reason")}.`, own && why.all ? [why.done, why.all, "marked"] : null],
    ["docs/guarantees", "Hold the guarantees against their tests", D.docs.guarantees.length ? "" : "None is written yet.", D.docs.guarantees.length ? [held, D.docs.guarantees.length, "held by a test"] : null],
    ["checks", "Read what the scan found", must.length ? "" : "It found nothing that needs a reading.", must.length ? [must.filter(h => !isOpen(h)).length, must.length, "settled"] : null],
    ["auditors", "Go through the known kinds of bugs", au && au.summary.total ? "" : "The sweep is not started.", au && au.summary.total ? [au.summary.answered, au.summary.total, "answered"] : null],
    ["forks", "Ask what Ethereum's next upgrades change", rs.scheduled ? "" : "No scheduled change is observable.", rs.scheduled ? [rs.scheduledHeld === undefined ? Math.max(0, rs.scheduled - rs.scheduledOpen) : rs.scheduledHeld + rs.scheduledUntouched, rs.scheduled, "scheduled changes answered or touching nothing"] : null],
    ["gas", "Look at what each call costs", doors ? "" : "No function changes state.", doors ? [gasRowed().length, doors, "measured by a row of the gas log"] : null],
  ];
  return `<div class="card from-zero"><ol>${steps.map(([k, title, say, n]) => `<li><a href="#/${k === "code" && b.implemented[0] ? `fn/${b.implemented.slice().sort((x, y) => y.entry - x.entry)[0].id}` : k}">${icon(k.split("/")[0], 17)}<b>${title}</b>${n ? `<span class="meter"><span style="width:${100 * n[0] / n[1]}%"></span></span><small>${n0(n[0])} of ${n0(n[1])} ${n[2]}</small>` : `<small class="only">${say}</small>`}</a></li>`).join("")}</ol>${own ? `<p class="small muted">Your marks and notes are on <a href="#/review">My review</a>.</p>` : ""}</div>`;
}

/* ── events ── */
document.addEventListener("click", e => {
  const row = e.target.closest("tr[data-href]");
  if (row && !e.target.closest("a, button, textarea")) location.hash = row.dataset.href;
});
document.addEventListener("mouseover", e => {
  const t = e.target.closest("[data-tip]");
  const tip = $("#tip");
  if (!t) { tip.hidden = true; return; }
  tip.textContent = t.dataset.tip;
  tip.hidden = false;
  const r = t.getBoundingClientRect();
  tip.style.left = Math.min(window.innerWidth - tip.offsetWidth - 8, Math.max(8, r.left)) + "px";
  tip.style.top = (r.bottom + 6 + tip.offsetHeight > window.innerHeight ? r.top - tip.offsetHeight - 6 : r.bottom + 6) + "px";
});
$("#theme").addEventListener("click", () => {
  const dark = getComputedStyle(document.documentElement).colorScheme.includes("dark");
  const next = dark ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("review-theme", next); } catch (e) { /* private mode */ }
});
try { const t = localStorage.getItem("review-theme"); if (t) document.documentElement.dataset.theme = t; } catch (e) { /* private mode */ }
{ const q = /[?&]theme=(light|dark)\b/.exec(location.search); if (q) document.documentElement.dataset.theme = q[1]; }
window.addEventListener("hashchange", () => { menu(false); route(); if (!/^#\/(code|fn|crops\/|tests\/(?![fs]\/)|checks\/|map\/|gas\/|why\/|proofs\/|docs\/|doc\/|ref\/)/.test(location.hash)) main().scrollTop = 0; });
/* on a narrow window the list of the pages opens from the header */
function menu(open) { $("#nav").classList.toggle("open", open); $("#menu").setAttribute("aria-expanded", String(open)); }
$("#menu").addEventListener("click", () => menu(!$("#nav").classList.contains("open")));
document.addEventListener("click", e => { if (!e.target.closest("#nav, #menu")) menu(false); });
document.addEventListener("keydown", e => { if (e.key === "Escape") menu(false); });
load().then(() => { start(); poll(); }).catch(e => { main().innerHTML = `<p class="pad">The app could not read the project: ${esc(e.message)}</p>`; });
