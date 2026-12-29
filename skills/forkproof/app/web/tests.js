/* The page "Tests": the plan the code owes, the charts of what the test tree is made of and of what it reaches, a page for
   each folder, and each suite read like a contract. Every chart has its figures as a table under it. */
"use strict";

const T_KIND = [["unit", "pink"], ["fuzz", "entry"], ["invariant", "view"], ["symbolic", "ink"], ["coverage walk", "inner"]];
const kindCls = k => (T_KIND.find(x => x[0] === k) || [k, "quiet"])[1];
const kindParts = ts => { const n = {}; for (const t of ts) n[t.kind] = (n[t.kind] || 0) + 1; return [...T_KIND.map(x => x[0]).filter(k => n[k]), ...Object.keys(n).filter(k => !T_KIND.some(x => x[0] === k))].map(k => [kindCls(k), n[k], k]); };
const kindKey = (ts, more = []) => `<div class="legend">${[...kindParts(ts), ...langParts(more)].map(([cls, n, k]) => `<span><i class="sw ${cls}"></i>${esc(k)}, ${n.toLocaleString("en-US")}</span>`).join("")}</div>`;
/* a chart, and the same figures as a table behind one line */
const figures = (head, rows) => `<details class="figures small"><summary class="muted">The same figures as a table</summary><div class="tablecard"><table><thead><tr>${head.map((h, i) => `<th${i ? ' class="num"' : ""}>${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows.map(r => `<tr>${r.map((c, i) => `<td${i ? ' class="num"' : ' class="mono"'}>${typeof c === "number" ? c.toLocaleString("en-US") : esc(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div></details>`;

/* the folders that hold a test in any language, the fullest first: [folder, its Solidity tests, its other tests] */
const foldersOf = () => { const a = book().folders, b = scriptBook().folders; return [...new Set([...a.keys(), ...b.keys()])].map(dir => [dir, a.get(dir) || [], b.get(dir) || []]).sort((x, y) => y[1].length + y[2].length - x[1].length - x[2].length); };
function testFolders() {
  const fs = foldersOf(), more = scriptedOf(D).tests, parts = (ts, xs) => [...kindParts(ts), ...langParts(xs)], kinds = parts(D.index.tests, more).map(x => x[2]);
  if (!fs.length) return none("No test yet.");
  return stacks(fs.map(([dir, ts, xs]) => ({ label: dir + "/", href: `#/tests/f/${enc(dir)}`, parts: parts(ts, xs) })), { wide: true }) + kindKey(D.index.tests, more) +
    figures(["Folder", ...kinds, "all"], fs.map(([dir, ts, xs]) => [dir + "/", ...kinds.map(k => (parts(ts, xs).find(p => p[2] === k) || [0, 0])[1]), ts.length + xs.length]));
}
const reachable = x => x.yes.length + x.text.length + x.no.length;
function reachOf() {                                              // a constructor runs in every test that creates the contract, and no call of a test shows it
  const by = new Map();
  for (const f of book().implemented) if (!["modifier", "constructor"].includes(f.kind)) { const had = by.get(f.contract) || by.set(f.contract, { yes: [], text: [], no: [] }).get(f.contract); ((f.tests || []).length ? had.yes : scriptedRuns(f).length ? had.text : had.no).push(f); }
  return [...by].sort((a, b) => reachable(b[1]) - reachable(a[1]));
}
function testReach() {
  const rows = reachOf(), name = c => (D.index.contracts[c] || {}).short || c, some = rows.some(([, x]) => x.text.length), text = some ? `reached by a test in ${inLanguages(scriptedOf(D).tests)} alone` : "";
  if (!rows.length) return none("No contract yet.");
  return stacks(rows.slice(0, 40).map(([c, x]) => ({ label: name(c), href: `#/fn/${(x.no[0] || x.text[0] || x.yes[0]).id}`, show: `${x.yes.length + x.text.length}/${reachable(x)}`, parts: [["good", x.yes.length, some ? "reached by a test in Solidity" : "reached by a test"], ["warning", x.text.length, text], ["serious", x.no.length, "reached by no test that was found"]] })), { wide: true }) +
    `<div class="legend"><span><i class="sw good"></i>functions a test${some ? " in Solidity" : ""} reaches</span>${some ? `<span><i class="sw warning"></i>functions ${esc(text)}, read as text</span>` : ""}<span><i class="sw serious"></i>functions no test was found to reach</span></div>` + figures(["Contract", ...(some ? ["reached in Solidity", "reached in another language alone"] : ["reached"]), "not reached", "functions"], rows.map(([c, x]) => [name(c), x.yes.length, ...(some ? [x.text.length] : []), x.no.length, reachable(x)]));
}
function untouched() {
  const fs = reachOf().flatMap(([, x]) => x.no);
  if (!fs.length) return `<div class="card">${st("good", "\u2713", "A test reaches every function of the contracts.")} <span class="small muted">That a test runs a function does not say that it checks what the function promises: the plan below does.</span></div>`;
  const raw = fs.some(f => f.kind === "receive" || f.kind === "fallback");                // reached by a call that names no function
  return `<div class="card tablecard"><table><tbody>${fs.map(f => `<tr><td>${fnLink(f.id, f.key)}</td><td class="small muted">${esc(role(f)[1])}${scriptedMaybe(f).length ? `. ${scriptedMaybe(f).length === 1 ? "A test makes" : `${scriptedMaybe(f).length} tests make`} a call that can be this one: on which contract could not be read` : ""}</td><td class="small muted">${esc(f.file)}:${f.line}</td></tr>`).join("")}</tbody></table></div>`
    + (raw ? `<p class="small muted">A <span class="mono">receive</span> or a fallback is also reached by a plain transfer, or a raw call, to an address this page cannot tie to its contract (an address a test computed), so a test may reach it without being counted here.</p>` : "");
}
const folderCards = () => { const all = foldersOf(); return all.length ? `<div class="grid g3 folder-cards">${all.map(([dir, ts, xs]) => { const suites = new Set(ts.map(suiteKey)).size, n = canMark() ? tally(ts.map(t => ({ s: onFn(F(t.fn)) }))) : null; return `<a class="card tile" data-tone="tests" href="#/tests/f/${enc(dir)}"><div class="label">${icon("folder")}<span class="mono">${esc(dir)}/</span></div><div class="value">${(ts.length + xs.length).toLocaleString("en-US")}</div>${seg([...kindParts(ts), ...langParts(xs)], dir)}<div class="sub">${[suites && plural(suites, "suite"), xs.length && `${xs.length} in ${esc(inLanguages(xs))}`, n && n.done && `${n.done} marked by you`].filter(Boolean).join(", ")}</div></a>`; }).join("")}</div>` : ""; };

// Which profile of the build configuration runs which tests: said only when the default one leaves some out.
function profileNote(p) {
  if (!p || !p.leftOut || !p.leftOut.length) return "";
  const n = x => x.toLocaleString("en-US");
  return `<div class="notice"><b>${n(p.all)} tests compile, and the default profile runs ${n(p.default)} of them.</b> ${p.leftOut.map(g =>
    `${n(g.tests)} ${g.tests === 1 ? "is" : "are"} left out by <code>${esc(g.key)}</code> <code>${esc(g.pattern)}</code>: ${g.under.length
      ? `${g.under.length === 1 ? "the profile" : "the profiles"} ${g.under.map(u => `<code>${esc(u)}</code>`).join(", ")} ${g.under.length === 1 ? "runs" : "run"} them`
      : "no profile of the build configuration runs them"}.`).join(" ")}</div>`;
}

function pageTests(parts, m) {
  if (parts[1] === "f") return pageFolder(parts.slice(2).join("/"), m);
  if (parts[1] === "o") return pageScripted(parts.slice(2).join("/"), m);
  if (parts[1] === "s") return pageSuite(parts.slice(2).join("/"), m);
  const P = D.plan, ix = D.index, s = P.summary, focus = +parts[1] || 0;
  const planParts = [["good", s.held, "held"], ["warning", s.read, "not decided"], ["none", s.owed, "owed"]];
  m.innerHTML = `<div class="page">
    ${sectionTitle("tests", "Tests")}
    <p class="lead">The plan below is generated from the entry points of the code: one line for each promise a test owes. Beside each line stands what the
      test tree shows today. <a href="#/ref/${enc("references/testing/framework.md")}">The framework, step by step</a> says how to build each layer.</p>
    ${ix.testsOk ? "" : `<div class="notice bad"><b>The tests do not compile</b>, so the contracts were read alone and no test${scriptedOf(D).tests.length ? " in Solidity" : ""} is counted. The compiler said:<pre class="codeline">${esc((ix.testErrors || []).join("\n").slice(0, 1500))}</pre></div>`}
    <div class="grid g4">
      <div class="card tile" data-tone="tests"><div class="label">${icon("tests")}<span>Tests</span></div><div class="value">${s.tests.toLocaleString("en-US")}</div><div class="sub">${s.tests > ix.tests.length ? `${esc(testsSaid().split(": ")[1])}. ` : ""}${plural(P.invariantTests, "invariant")}, ${plural(P.coverageWalks, "coverage walk")}${P.profiles && P.profiles.leftOut ? `, ${P.profiles.default.toLocaleString("en-US")} run by the default profile` : ""}</div></div>
      <div class="card tile" data-tone="checks"><div class="label">${icon("checks")}<span>Lines of the plan held</span></div><div class="value">${s.held} of ${s.items}</div>${seg(planParts, "Lines of the plan")}<div class="sub">${s.read} not decided, ${s.owed} owed</div></div>
      <div class="card tile" data-tone="forks"><div class="label">${icon("entry")}<span>Entry points no test was found to reach</span></div><div class="value">${s.untested}</div><div class="sub">of ${s.entries} that change state</div></div>
      <div class="card tile" data-tone="docs"><div class="label">${icon("map")}<span>First step not done</span></div><div class="value">${s.next == null ? "All done" : s.next}</div><div class="sub">${esc((P.ladder.find(x => x.n === s.next) || { title: "every step is done or optional" }).title)}</div></div>
    </div>
    ${profileNote(P.profiles)}
    ${runCard()}
    <h2>What the tests are, and what they reach</h2>
    <div class="grid g2 charts">${chartCard("The tests of each folder, by kind", "Click a folder to read its suites", testFolders())}
      ${chartCard("How much of each contract the tests reach", "Functions that at least one test runs, itself or through another. Modifiers and constructors are not counted", testReach())}</div>
    <h2>Functions no test was found to reach</h2>
    ${untouched()}
    <h2>The framework, step by step</h2>
    <div class="card" style="margin-bottom:12px">${stepPath()}</div>
    <div class="card steps">${P.ladder.map(x => `<div class="step ${x.state === "done" ? "done" : ""}"><div class="n">${x.n}</div><div><b style="font-weight:600">${esc(x.title)}</b> <span class="muted">${esc(x.what)}</span>
      <div class="small muted">${esc(x.evidence.join("; "))}</div></div><div>${st(...LADDER[x.state])}</div></div>`).join("")}</div>
    <h2>The plan in one look</h2>
    ${chartCard("One square for each promise a test owes", "By entry point. Point at a square to read its line.", planWall())}
    <h2>The plan, entry point by entry point</h2>
    <div class="legend" style="margin-bottom:8px"><span>${st(...PLAN.held)}: a test calls the entry point itself and expects this error or this event from that call, or a test of the kind asked for calls it. ${originChip("run")} says that a run showed it</span>
      <span>${st(...PLAN.read)}: tests reach it, or one names the error away from its call, and whether one covers the line is not decided</span><span>${st(...PLAN.owed)}: ${scriptedOf(D).tests.length ? "no test was found for it" : "nothing covers it"}</span></div>
    <div class="card">${P.entries.map(e => `<details class="fold plan" data-plan="${e.fn}" ${focus === e.fn ? "open" : ""} id="plan-${e.fn}"><summary><span style="flex:1">${fnLink(e.fn)} <span class="muted small">${e.family ? `ids ${esc(e.family)}n, ` : ""}${plural(e.tests, "test")}</span></span>
      <span style="width:160px">${seg([["good", e.held, "held"], ["warning", e.read, "not decided"], ["none", e.owed, "owed"]], e.short)}</span><span class="small muted" style="width:120px;text-align:right">${e.held} / ${e.items.length} held</span></summary>
      <div class="body">${focus === e.fn ? planLines(e) : ""}</div></details>`).join("") || '<span class="muted">No entry point changes state.</span>'}</div>
    <h2>Invariants the state suggests</h2>
    <div class="card"><ul style="margin:0;padding-left:20px">${P.invariants.map(i => `<li>${lineOf(i.text)} <span class="muted small">(${esc(i.why)})</span></li>`).join("")}</ul></div>
    ${scriptedPart()}
    <h2>Every test, folder by folder</h2>
    ${folderCards() || '<div class="card"><span class="muted">No test yet.</span></div>'}
  </div>`;
  if ($("#run-do")) askRun();
  if (focus && $(`#plan-${focus}`)) requestAnimationFrame(() => $(`#plan-${focus}`)?.scrollIntoView());
}
/* the file a new test of this entry point goes into, as this project keeps its tests (places.js) */
const planHome = e => { const h = D.places && D.places.homes[e.fn]; return h ? `<p class="small plan-home"><span class="muted">A new test of it goes into</span> <span class="mono">${D.index.files[h.file] ? `<a href="${codeHref(h.file, 1)}">${esc(h.file)}</a>` : esc(h.file)}</span><span class="muted">: ${esc(h.why)}.</span></p>` : ""; };
const planLines = e => `${planHome(e)}<table><tbody>${e.items.map(i => `<tr><td style="width:110px">${st(...PLAN[i.state])}</td><td>${lineOf(i.text)}${lineFrom(i)}</td><td class="small muted" style="width:240px">${esc(i.why)}</td></tr>`).join("")}</tbody></table>`;
document.addEventListener("toggle", e => {                      // the lines of an entry point are drawn when it is opened
  const d = e.target, x = d.dataset && d.dataset.plan && d.open && D.plan.entries.find(y => y.fn === +d.dataset.plan), body = x && $(".body", d);
  if (body && !body.innerHTML) body.innerHTML = planLines(x);
}, true);

function pageFolder(dir, m) {
  const ts = book().folders.get(dir) || [], more = scriptBook().folders.get(dir) || [];
  if (!ts.length && !more.length) return pageTests(["tests"], m);
  const suites = grouped(ts, suiteKey), about = t => { const c = Object.values(D.index.contracts).find(x => x.file === t.file && x.short === t.suite); return aboutOf(c); };
  m.innerHTML = `<div class="page"><div class="crumbs"><a href="#/tests">Tests</a> / <span class="mono">${esc(dir)}/</span></div>
    <h1 class="mono">${esc(dir)}/</h1><p class="lead">${ts.length ? `${plural(ts.length, "test")} in ${plural(suites.length, "suite")}. A suite is one contract of tests.` : ""}${more.length ? ` ${plural(more.length, "test")} in ${esc(inLanguages(more))}, read as text.` : ""}</p>
    ${more.length ? filesTable(`folder-${dir}`, [...scriptBook().files].filter(([p]) => folderOf(p) === dir)) : ""}
    ${!ts.length ? "" : `${chartCard("Its suites, by kind of test", "Click one to read it", stacks(suites.map(([, xs]) => ({ label: xs[0].suite, href: suiteHref(xs[0]), parts: kindParts(xs) })), { wide: true }) + kindKey(ts))}
    <h2>Suite by suite</h2>
    <div class="card tablecard"><table><thead><tr><th>Suite</th><th>What it is about</th><th class="num">Tests</th>${canMark() ? '<th class="num">Marked by you</th>' : ""}</tr></thead><tbody>${suites.map(([, xs]) => `<tr class="click" data-href="${suiteHref(xs[0])}"><td><a class="mono" href="${suiteHref(xs[0])}">${esc(xs[0].suite)}</a><br><span class="small muted">${esc(xs[0].file.split("/").pop())}</span></td><td class="small">${ticked(about(xs[0]))}</td><td class="num">${xs.length}</td>${canMark() ? `<td class="num">${tally(xs.map(t => ({ s: onFn(F(t.fn)) }))).done}</td>` : ""}</tr>`).join("")}</tbody></table></div>`}</div>`;
}
/* one suite, read like a contract: what it is about, what it sets up, and every test with what it proves */
function pageSuite(key, m) {
  const ts = book().suites.get(key);
  if (!ts) return pageTests(["tests"], m);
  const [file, name] = key.split("|"), c = Object.values(D.index.contracts).find(x => x.file === file && x.short === name), dir = file.split("/").slice(0, -1).join("/") || ".";
  const helpers = c ? c.functions.map(F).filter(f => f && !book().byFn.has(f.id)) : [], runs = new Map();
  for (const t of ts) for (const id of t.reaches) { const f = F(id); if (f && f.where === "src" && f.entry) runs.set(id, (runs.get(id) || 0) + 1); }
  const names = (t, kind) => (t.names || []).map(id => D.index.decls[String(id)]).filter(d => d && d.kind === kind && (D.index.files[d.file] || {}).where !== "test").map(d => d.name);
  m.innerHTML = `<div class="page"><div class="crumbs"><a href="#/tests">Tests</a> / <a class="mono" href="#/tests/f/${enc(dir)}">${esc(dir)}/</a> / <span class="mono">${esc(name)}</span></div>
    <h1 class="mono">${esc(name)}</h1><p class="lead">${aboutOf(c) ? ticked(aboutOf(c)) : `${plural(ts.length, "test")} of one suite.`} <a class="mono" href="${codeHref(file, c ? c.line : 1)}">${esc(file)}</a></p>
    ${c && c.natspec && c.natspec.dev ? `<details class="small" style="margin:-8px 0 18px"><summary class="muted">Developer notes</summary><p style="white-space:pre-wrap">${ticked(c.natspec.dev)}</p></details>` : ""}
    <div class="grid g2 charts">${chartCard("Its tests, by kind", plural(ts.length, "test"), bars(kindParts(ts).map(([cls, n, k]) => ({ label: k, value: n, cls })), { plain: true }))}
      ${chartCard("Entry points it runs", "How many of its tests run each one", runs.size ? bars([...runs].sort((a, b) => b[1] - a[1]).slice(0, 12).map(([id, n]) => ({ label: F(id).short, value: n, cls: "entry", href: `#/fn/${id}` })), { wide: true }) + (runs.size > 12 ? none(`and ${runs.size - 12} more`) : "") : none("None: it checks something beside the entry points."))}</div>
    ${helpers.length ? `<h2>What it sets up, and its helpers</h2><div class="card"><ul class="test-list">${helpers.map(f => `<li>${markDot(onFn(f))}${fnLink(f.id, f.name || f.kind)} <span class="small muted">${ticked(f.natspec.notice || "")}</span></li>`).join("")}</ul></div>` : ""}
    <h2>Every test, in the order of the file</h2>
    <div class="card tablecard suite"><table><thead><tr><th>Test</th><th>What it proves</th><th>Kind</th><th>Errors and events of the contracts it names</th></tr></thead><tbody>${[...ts].sort((a, b) => a.line - b.line).map(t => `<tr><td style="${t.id ? "white-space:nowrap" : "overflow-wrap:anywhere"}">${markDot(onFn(F(t.fn)))}<a class="mono" href="${testHref(t)}">${esc(t.id || t.name)}</a></td><td>${t.notice ? ticked(saidOf(t)) : `${t.id ? `<span class="mono">${esc(t.name)}</span> ` : ""}<span class="muted small">no sentence beside it</span>`}</td><td class="small muted" style="white-space:nowrap">${esc(t.kind)}</td><td><div class="chips">${[...names(t, "error"), ...names(t, "event")].slice(0, 8).map(x => `<span class="chip mono">${esc(x)}</span>`).join("")}</div></td></tr>`).join("")}</tbody></table></div></div>`;
}
