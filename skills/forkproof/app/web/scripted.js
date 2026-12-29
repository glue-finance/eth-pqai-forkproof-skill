/* The tests a project wrote in JavaScript, TypeScript or Python: how many there are, which of them reach a function, the rows other
   pages show of them, and the page of one file of them. The server reads their text (server/scripted.py): nothing here says
   that one of them holds a line of the plan. Their titles are the project's own text, so every one is escaped. An index of an older
   version, or of a project with Solidity tests alone, has none.
   Helpers (esc, plural, fnLink, st, longList, stacks, none) are in app.js, long.js and charts.js. */
"use strict";

const NO_SCRIPTED = { tests: [], files: [], out: [], counts: {}, skipped: 0 };
const scriptedOf = d => (d && d.index && d.index.scripted) || NO_SCRIPTED;
const LANG_CLS = { TypeScript: "lang-ts", JavaScript: "lang-js", Python: "lang-py" };
const langParts = ts => Object.keys(LANG_CLS).map(k => [LANG_CLS[k], ts.filter(t => t.lang === k).length, `in ${k}`]).filter(p => p[1]);
const inLanguages = ts => langParts(ts).map(p => p[2].slice(3)).join(" and ");
const scriptedHref = path => `#/tests/o/${enc(path)}`;
const folderOf = path => path.split("/").slice(0, -1).join("/") || ".";
const titleOf = t => [...t.under, t.title].join(" > ");

const SCRIPTED = new WeakMap();
/* {runs: a function's id to the tests that reach it, maybe: a function's id to [test, name, line], files, folders, titled} */
function scriptBook(d = D) {
  let b = SCRIPTED.get(d);
  if (b) return b;
  b = { runs: new Map(), maybe: new Map(), files: new Map(), folders: new Map(), titled: new Map() };
  const put = (map, k, x) => (map.get(k) || map.set(k, []).get(k)).push(x);
  for (const t of scriptedOf(d).tests) {
    put(b.files, t.file, t);
    put(b.folders, folderOf(t.file), t);
    if (!b.titled.has(t.title)) b.titled.set(t.title, t);
    if (t.skip || t.idle) continue;                              // what does not run reaches nothing
    for (const id of t.reaches) put(b.runs, id, t);
    for (const [name, ids, line] of t.maybe) for (const id of ids) if (!t.reaches.includes(id)) put(b.maybe, id, [t, name, line]);
  }
  SCRIPTED.set(d, b);
  return b;
}
const scriptedRuns = (f, d = D) => scriptBook(d).runs.get(f.id) || [];
const scriptedMaybe = f => scriptBook().maybe.get(f.id) || [];
const testsReaching = (f, d = D) => (f.tests || []).length + scriptedRuns(f, d).length;            // in every language
/* `312 tests: 280 in Solidity, 32 in TypeScript`, or `280 tests` when all are in Solidity. A review of an older version has those alone */
function testsSaid(d = D) {
  const more = langParts(scriptedOf(d).tests), n = d.index.tests.length, all = plural(more.reduce((a, p) => a + p[1], n), "test");
  return more.length ? `${all}: ${[...(n ? [[0, n, "in Solidity"]] : []), ...more].map(([, k, name]) => `${k.toLocaleString("en-US")} ${name}`).join(", ")}` : all;
}

/* ── one test, as a row ── */
const wentSay = { refused: "expects it to be refused", data: "only writes the call down as data", lands: "" };
const howSay = { name: "tied by the function's name alone", face: "tied through an interface", typed: "" };
const callSay = ([how, went, line]) => [`line ${line}`, wentSay[went], howSay[how]].filter(Boolean).join(", ");
const signsOf = t => [t.skip && "skipped", t.sometimes && "skipped on some condition", t.many && "one for each of several values", t.fuzz && "fuzz", t.idle && "nothing was seen to run it", t.cut && "read in part"].filter(Boolean)
  .map(s => `<span class="chip">${esc(s)}</span>`).join(" ");
const placeOfTest = t => `<a class="mono small" href="${scriptedHref(t.file)}">${esc(t.file)}:${t.line}</a>`;

/* the tests in other languages that come to one function, for its pane */
function scriptedPane(f) {
  const ts = scriptedRuns(f), maybe = scriptedMaybe(f), id = String(f.id);
  const row = t => { const c = t.calls[id], asked = t.expects[id];
    return `<li><span>${esc(titleOf(t))}</span> ${placeOfTest(t)} <span class="small muted">${esc(c ? callSay(c) : t.checks.includes(id) ? "looks at a call its set-up made" : t.weak.includes(f.id) ? "through another call, which is not certain" : "through another call")}${asked ? `, and expects ${asked.map(x => `<span class="mono">${esc(x)}</span>`).join(", ")}` : ""}</span></li>`; };
  if (!ts.length && !maybe.length) return "";
  return `${ts.length ? `<h3>In ${esc(inLanguages(ts))} <span class="muted small">${ts.length}</span></h3><p class="small muted">Read as text. Open one to see what it checks.</p><ul class="test-list">${ts.slice(0, 40).map(row).join("")}</ul>${ts.length > 40 ? `<p class="small muted">and ${ts.length - 40} more</p>` : ""}` : ""}
    ${maybe.length ? `<h3>Not decided <span class="muted small">${maybe.length}</span></h3><p class="small muted">These tests make a call that can be this one. On which contract they make it could not be read.</p><ul class="test-list">${maybe.slice(0, 20).map(([t, name, line]) => `<li><span>${esc(titleOf(t))}</span> ${placeOfTest(t)} <span class="small muted">line ${line}${name ? `, calls <span class="mono">${esc(name)}</span>` : ", the name of the function is made while it runs"}</span></li>`).join("")}</ul>${maybe.length > 20 ? `<p class="small muted">and ${maybe.length - 20} more</p>` : ""}` : ""}`;
}
/* the tests that name an error or an event, by its name: two contracts can declare the same one */
function scriptedNaming(name) {
  const ts = scriptedOf(D).tests.filter(t => t.loose.includes(name) || Object.values(t.expects).some(xs => xs.includes(name)));
  return ts.length ? `<h3>Tests in ${esc(inLanguages(ts))} that name <span class="mono">${esc(name)}</span> <span class="muted small">${ts.length}</span></h3><ul class="test-list">${ts.slice(0, 40).map(t => `<li><span>${esc(titleOf(t))}</span> ${placeOfTest(t)}</li>`).join("")}</ul>${ts.length > 40 ? `<p class="small muted">and ${ts.length - 40} more</p>` : ""}` : "";
}
/* beside a line of the plan: the tests to open */
const scriptedFrom = i => (i.scripts || []).map(n => scriptedOf(D).tests[n]).filter(Boolean).slice(0, 3).map(placeOfTest).join(" ") + (i.scriptsAll > 3 ? ` <span class="small muted">and ${i.scriptsAll - 3} more</span>` : "");

/* ── on the page Tests ── */
const filesTable = (id, files) => longList({ id, rows: files, noun: ["file", "files"], text: ([p, ts]) => `${p} ${ts.map(titleOf).join(" ")}`, find: "Find a file, or a test by its title",
  row: ([p, ts]) => { const off = ts.filter(t => t.skip).length; return `<tr class="click" data-href="${scriptedHref(p)}"><td><a class="mono" href="${scriptedHref(p)}">${esc(p)}</a></td><td>${esc(ts[0].lang)}</td><td class="num">${ts.length}${off ? `<br><span class="small muted">${off} skipped</span>` : ""}</td><td class="num">${new Set(ts.filter(t => !t.skip && !t.idle).flatMap(t => Object.keys(t.calls))).size}</td></tr>`; },
  wrap: ['<div class="card tablecard"><table><thead><tr><th>File</th><th>Language</th><th class="num">Tests</th><th class="num">Functions they call</th></tr></thead><tbody>', "</tbody></table></div>"] });
function scriptedPart() {
  const s = scriptedOf(D), out = s.out || [], files = [...scriptBook().files], idle = s.tests.filter(t => t.idle).length, unsure = s.tests.filter(t => !t.skip && !t.idle && !Object.keys(t.calls).length && !t.checks.length).length;
  if (!s.tests.length && !out.length && !s.failed) return "";
  return `<h2>The tests in other languages than Solidity</h2>
    ${s.failed ? `<div class="notice bad"><b>They were not read</b>, so none of them is counted on any page: ${esc(s.failed)}</div>` : ""}
    ${s.tests.length ? `<p class="lead">The tests in ${esc(inLanguages(s.tests))} stay where the project keeps them. This app reads their text and does not run them: it says which function a test calls and which refusal or event it expects there. A line of the plan that such a test speaks for stands as not decided, with the test to open.</p>
      ${numbers([{ n: s.tests.length, label: s.tests.length === 1 ? "test" : "tests" }, { n: files.length, label: files.length === 1 ? "file" : "files" }, s.skipped && { n: s.skipped, label: "written to be skipped" }, idle && { n: idle, label: "that nothing was seen to run" }, unsure && { n: unsure, label: "with no call that could be tied to a function" }])}
      ${filesTable("scripted", files)}` : ""}
    ${out.length ? `<h3>Files left out</h3><p class="small muted">They hold what looks like a test, and none of them is counted.</p>${longList({ id: "scripted-out", rows: out, noun: ["file", "files"], text: o => `${o.path} ${o.reason || ""}`, find: "Find a file",
      row: o => `<li><span class="mono">${esc(o.path)}</span>: <span class="muted">${esc(o.reason || o.why)}</span></li>`, wrap: ['<div class="card"><ul class="test-list">', "</ul></div>"] })}` : ""}`;
}

/* one file of them, in its own order */
function pageScripted(path, m) {
  const ts = scriptBook().files.get(path);
  if (!ts) return pageTests(["tests"], m);
  const chips = xs => (xs.length ? `<div class="chips">${xs.join("")}</div>` : "");
  const row = t => { const calls = Object.entries(t.calls), seen = [...new Set(Object.values(t.expects).flat())];
    return `<tr><td class="num">${t.line}</td><td>${t.under.length ? `<span class="small muted">${esc(t.under.join(" > "))}</span><br>` : ""}${esc(t.title)}${t.says ? `<br><span class="small muted">${esc(t.says)}</span>` : ""}${signsOf(t) ? `<br>${signsOf(t)}` : ""}</td>
      <td class="small">${calls.slice(0, 12).map(([id, c]) => `${fnLink(id)} <span class="muted">${esc(callSay(c))}</span>`).join("<br>")}${calls.length > 12 ? `<br><span class="muted">and ${calls.length - 12} more</span>` : ""}
        ${t.checks.map(id => `${calls.length ? "<br>" : ""}${fnLink(id)} <span class="muted">a call its set-up made</span>`).join("")}
        ${t.maybe.slice(0, 6).map(([name, ids, line]) => `<br><span class="mono">${esc(name || "a name made while it runs")}</span> <span class="muted">line ${line}, on a contract that could not be decided: ${plural(ids.length, "function")} can be meant</span>`).join("")}
        ${!calls.length && !t.checks.length && !t.maybe.length ? `<span class="muted">${t.skip ? "it is skipped, so its calls were not followed" : t.idle ? "nothing was seen to run it, so its calls were not followed" : "no call that could be tied to a function"}</span>` : ""}</td>
      <td>${chips(seen.map(x => `<span class="chip mono">${esc(x)}</span>`))}</td></tr>`; };
  m.innerHTML = `<div class="page"><div class="crumbs"><a href="#/tests">Tests</a> / <a class="mono" href="#/tests/f/${enc(folderOf(path))}">${esc(folderOf(path))}/</a> / <span class="mono">${esc(path.split("/").pop())}</span></div>
    <h1 class="mono">${esc(path.split("/").pop())}</h1><p class="lead">${plural(ts.length, "test")} in ${esc(ts[0].lang)}. This app read the text of the file and did not run it. Open <span class="mono">${esc(path)}</span> in your editor to see what a test checks.</p>
    ${longList({ id: `scripted-${path}`, rows: ts, noun: ["test", "tests"], first: 100, few: 100, text: t => `${titleOf(t)} ${Object.keys(t.calls).map(id => (F(id) || {}).short).join(" ")} ${Object.values(t.expects).flat().join(" ")}`, find: "Find a test, a function or an error", row,
      wrap: ['<div class="card tablecard suite"><table><thead><tr><th class="num">Line</th><th>Test</th><th>The functions it calls</th><th>What it expects of them</th></tr></thead><tbody>', "</tbody></table></div>"] })}</div>`;
}
