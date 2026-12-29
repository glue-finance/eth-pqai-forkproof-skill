/* The description beside the code: a function, a test, a declared name, or a whole file. A function has tabs (what it is,
   why, what it changes, its calls, its tests, a diagram of one call, what Ethereum's changes touch in it); the tab stays the
   same while the reader goes from one function to the next. Everything comes from the compiler's reading of the project and
   from the project's own documents. The steps of a function are in reader.js, the diagram in diagram.js. */
"use strict";

const PANE = (() => { try { return { tab: sessionStorage.getItem("pane-tab") || "over", alone: false, hidden: sessionStorage.getItem("pane-hidden") === "1" }; } catch (e) { return { tab: "over", alone: false, hidden: false }; } })();
const callKinds = { internal: "inside the contract", modifier: "a check it passes through", external: "to another contract", "encoded call": "by an encoded call", delegatecall: "with a delegatecall", library: "of a library", "self-external": "to itself, from outside", runtime: "no source line shows it" };
const kindOf = k => callKinds[k] || k;
const atLine = (file, line) => `<a class="mono small muted" href="${codeHref(file, line)}">${line}</a>`;
const grouped = (xs, k) => { const m = new Map(); for (const x of xs) (m.get(k(x)) || m.set(k(x), []).get(k(x))).push(x); return [...m]; };
const isTest = f => f.where === "test" && book().byFn.has(f.id);

/* ── the tabs ── */
const FN_TABS = [["over", "Overview", () => ""], ["why", "Why", f => passageCount(f)], ["does", "What it changes", () => ""], ["calls", "Calls", () => ""], ["tests", "Tests", f => testsReaching(f)], ["draw", "Diagram", () => ""], ["forks", "Coming forks", () => ""]];
const TEST_TABS = [["over", "Overview", () => ""], ["calls", "What it runs", () => ""], ["draw", "Diagram", () => ""]];
const tabsOf = f => (f.where === "src" ? FN_TABS.filter(([k]) => k !== "draw" || (f.implemented !== false && f.kind !== "modifier")) : TEST_TABS);
function tabBar(f) {
  const tabs = tabsOf(f), on = tabs.some(t => t[0] === PANE.tab) ? PANE.tab : "over";
  return [on, `<div class="pane-tabs" role="tablist">${tabs.map(([k, name, n]) => { const c = n(f); return `<button type="button" role="tab" data-pane="${k}" aria-selected="${k === on}" class="${k === on ? "on" : ""}">${name}${c === "" ? "" : `<i>${c}</i>`}</button>`; }).join("")}</div>`];
}
const paneTools = () => `<span class="pane-tools"><button type="button" data-alone title="${PANE.alone ? "Show the code beside it again (o)" : "Show this description alone (o)"}" aria-label="Show this description alone">${icon(PANE.alone ? "code" : "grow", 14)}</button><button type="button" data-hide title="Hide this pane (i)" aria-label="Hide this pane">${icon("close", 13)}</button></span>`;

const signature = f => `${f.kind === "function" ? "function " : f.kind === f.name ? "" : f.kind + " "}${f.name || ""}(${f.params.map(p => p.join(" ").trim()).join(", ")}) ${f.visibility || ""} ${f.mutability === "nonpayable" ? "" : f.mutability || ""}${f.modifiers.length ? " " + f.modifiers.join(" ") : ""}${f.returns.length ? ` returns (${f.returns.map(p => p.join(" ").trim()).join(", ")})` : ""}`.replace(/\s+/g, " ").trim();
const natspecOf = f => (f.natspec.params.length || f.natspec.returns.length ? `<dl class="kv small">${f.natspec.params.map(p => `<dt class="mono">${esc(p[0])}</dt><dd>${ticked(p[1])}</dd>`).join("")}${f.natspec.returns.map(p => `<dt class="mono">returns${Array.isArray(p) && p[1] ? ` ${esc(p[0])}` : ""}</dt><dd>${ticked(Array.isArray(p) ? p[1] || p[0] : p)}</dd>`).join("")}</dl>` : "") +
  (f.natspec.dev ? `<details class="small"><summary class="muted">Developer notes</summary><p style="white-space:pre-wrap">${ticked(f.natspec.dev)}</p></details>` : "");
const codeAlone = (f, lines) => (PANE.alone && lines.length ? `<h3>Its code <a class="small muted" href="${codeHref(f.file, f.line)}">${esc(f.file)}, lines ${f.line} to ${f.endLine}</a></h3><pre class="codeline">${highlightSol(lines.slice(startOf(f) - 1, f.endLine).join("\n"))}</pre>` : "");

function infoFn(f, lines) {
  const test = isTest(f), [on, bar] = tabBar(f);
  const head = `<h3><i class="role ${role(f)[0]}"></i>${esc(test ? (book().byFn.get(f.id).id || f.name) : f.short)}${paneTools()}</h3>`;
  const body = f.where !== "src" ? { over: () => (test ? testOver(f, lines) : helperOver(f)), calls: () => callsPane(f), draw: () => drawPane(f) }
    : { over: () => fnOver(f, lines), why: () => whyPane(f), does: () => effectsPane(f), calls: () => callsPane(f), tests: () => testsPane(f), draw: () => drawPane(f), forks: () => forksPane(f) };
  return `${head}${f.where === "lib" ? "" : markBar(onFn(f))}${bar}<div class="pane-body" data-tab="${on}">${body[on]()}</div>`;
}

/* ── a function ── */
function fnOver(f, lines) {
  const tests = testsReaching(f), r = f.reach || {};
  let h = f.natspec.notice ? `<p class="says">${ticked(f.natspec.notice)}</p>` : f.entry ? `<p class="muted small">No @notice: nothing states what this entry point promises.</p>` : "";
  const wide = new Set([...f.writes.map(w => w.field), ...(r.writes || [])]);
  const out = [...new Set([f.id, ...(r.ids || [])])].map(F).filter(Boolean).filter(x => !leaves(x))
    .reduce((n, x) => n + x.calls.filter(c => F(c.to) && leaves(F(c.to))).length + x.facts.filter(y => ["lowcall", "valuecall", "delegatecall"].includes(y.k)).length, 0);
  h += glance([["user", "code", f.kind === "constructor" ? "Its creator" : f.entry ? (f.guard && !f.guard.open ? guardText(f) : "Anyone") : "The code", f.kind === "constructor" ? "runs it, once" : f.entry ? "may call it" : "runs it, nobody from outside"],
    ["pen", "docs", wide.size, wide.size === 1 ? "state name changes" : "state names change", [...wide].join(", ")],
    ["arrow", "map", out, out === 1 ? "call leaves" : "calls leave", "Calls to other contracts, in this function and in what it runs"], ...(f.kind === "constructor" ? [] : [["tests", "map", tests, tests === 1 ? "test reaches it" : "tests reach it"]])]);
  h += `<div class="sig">${esc(signature(f))}</div>${natspecOf(f)}${f.selector ? `<p class="small muted">Selector <span class="mono">0x${esc(f.selector)}</span>${f.mutability === "payable" ? ". It accepts the native coin." : ""}</p>` : ""}`;
  h += stepsList(f, lines) + codeAlone(f, lines);
  const e = D.depend.entries.find(x => x.fn === f.id);
  if (e && Object.keys(e.tags).length) h += `<h3>What it needs</h3><div class="chips">${Object.keys(e.tags).map(k => kindChip(k, "#/crops/parts")).join("")}</div>`;
  if (f.entry) h += gasLine(f);
  const hits = D.checks.hits.filter(x => x.fn === f.id);
  if (hits.length) h += `<h3>Audit checks here</h3><ul>${hits.map(x => `<li><a href="#/checks/${enc(x.rule)}">${esc(x.rule)} ${esc(ruleOf(x.rule).title)}</a><br>${hitState(x)}</li>`).join("")}</ul>`;
  h += proofsOf(f);
  return h;
}

/* what it changes, reads, announces and refuses: in its own lines, and in the lines of what it runs */
function effectsPane(f) {
  const all = [f, ...((f.reach || {}).ids || []).filter(id => id !== f.id).map(F).filter(x => x && x.where === "src")];
  const rows = (pick, name) => grouped(all.flatMap(x => pick(x).map(y => ({ x, y, k: name(y) }))), z => z.k);
  const part = (title, tone, gs, link, nothing) => `<h3>${title}</h3>${gs.length ? `<table class="uses"><tbody>${gs.map(([k, zs]) => `<tr><td>${link(k, zs[0].y)}</td><td>${grouped(zs, z => z.x.id).map(([, ys]) => `<span class="use">${ys[0].x.id === f.id ? '<span class="muted small">here</span>' : fnLink(ys[0].x.id, ys[0].x.contract === f.contract ? ys[0].x.name : ys[0].x.short)} ${[...new Set(ys.map(z => z.y.line))].map(l => atLine(ys[0].x.file, l)).join(" ")}</span>`).join("")}</td></tr>`).join("")}</tbody></table>` : `<p class="small muted">${nothing}</p>`}`;
  const field = (k, y) => (D.index.decls[String(y.decl)] ? declLink(y.decl) : `<span class="mono">${esc(k)}</span>`), decl = (k, y) => declLink(y.to);
  const lows = all.flatMap(x => x.facts.filter(y => ["lowcall", "valuecall", "delegatecall"].includes(y.k)).map(y => ({ x, y })));
  const outs = all.filter(x => !leaves(x)).flatMap(x => x.calls.filter(c => F(c.to) && leaves(F(c.to))).map(c => ({ x, c })));
  return `<p class="small muted">The line numbers open the code. "Here" is a line of this function; a name is a function it runs, itself or through another.</p>
    ${part("State it writes", "write", rows(x => x.writes, y => y.field), field, "It writes no state.")}
    ${part("Errors it can refuse with", "check", rows(x => x.reverts, y => y.to), decl, "It raises no named error.")}
    ${part("Events it can announce", "emit", rows(x => x.emits, y => y.to), decl, "It announces nothing.")}
    ${part("State it reads", "read", rows(x => x.reads, y => y.field), field, "It reads no state.")}
    <h3>Calls that leave the contract</h3>${outs.length || lows.length ? `<ul>${outs.map(({ x, c }) => `<li>${fnLink(c.to)} <span class="muted small">from ${esc(x.id === f.id ? "here" : x.short)}, ${c.line ? `line</span> ${atLine(x.file, c.line)}` : `</span>${noLine(c)}`}</li>`).join("")}${lows.map(({ x, y }) => `<li><span class="mono">${esc(y.op || "call")}</span> to <code>${esc(y.to || "an address")}</code> <span class="muted small">from ${esc(x.id === f.id ? "here" : x.short)}, line</span> ${atLine(x.file, y.line)}</li>`).join("")}</ul>` : '<p class="small muted">None.</p>'}`;
}

/* whom it calls, who calls it, and everything it can reach */
function callsPane(f) {
  const calls = grouped(f.calls.filter(c => F(c.to)), c => c.kind), by = (f.calledBy || []).filter(c => F(c.from)), code = by.filter(c => F(c.from).where !== "test"), tests = by.filter(c => F(c.from).where === "test");
  const once = (xs, id) => grouped(xs, c => c[id]).map(([k, cs]) => { const file = id === "from" ? F(k).file : f.file; return `<li>${markDot(onFn(F(k)))}${fnLink(k)} ${cs[0].line ? `<span class="muted small">line</span> ${[...new Set(cs.map(c => c.line).filter(Boolean))].slice(0, 8).map(l => atLine(file, l)).join(" ")}` : noLine(cs[0])}${id === "from" && cs[0].kind !== "internal" ? ` <span class="muted small">${esc(kindOf(cs[0].kind))}</span>` : ""}</li>`; }).join("");
  const reach = ((f.reach || {}).ids || []).filter(id => id !== f.id).map(F).filter(x => x && x.where !== "lib"), t = book().byFn.get(f.id);
  const own = t ? t.reaches.map(F).filter(x => x && x.where === "src") : [];
  return `${t ? `<h3>Functions of the contracts it runs <span class="muted small">${own.length}</span></h3>${own.length ? `<div class="chips">${own.slice(0, 80).map(x => `<a class="chip mono" href="#/fn/${x.id}">${esc(x.short)}</a>`).join("")}</div>` : '<p class="small muted">None: it checks something beside the contracts.</p>'}` : ""}
    <h3>It calls</h3>${calls.length ? calls.map(([k, cs]) => `<div class="small muted">${esc(kindOf(k))}</div><ul>${once(cs, "to")}</ul>`).join("") : '<p class="small muted">Nothing.</p>'}
    ${f.where === "src" || code.length ? `<h3>The code calls it from</h3>${code.length ? `<ul>${once(code, "from")}</ul>` : `<p class="small muted">${f.entry ? "Nowhere: somebody outside calls it." : "Nowhere that the compiler can see."}</p>`}` : ""}
    ${tests.length ? `<details class="small"><summary class="muted">${plural(grouped(tests, c => c.from).length, "function")} of the test tree ${grouped(tests, c => c.from).length === 1 ? "calls" : "call"} it directly</summary><ul>${once(tests.slice(0, 200), "from")}</ul></details>` : ""}
    ${f.where === "src" && reach.length ? `<h3>Everything one call of it can run <span class="muted small">${reach.length}</span></h3><div class="chips">${reach.slice(0, 80).map(x => `<a class="chip mono" href="#/fn/${x.id}">${esc(x.short)}</a>`).join("")}</div>${reach.length > 80 ? `<p class="small muted">The first 80 of ${reach.length}. The tree has them all.</p>` : ""}<details class="small" style="margin-top:10px"><summary class="muted">The same as a tree, in the order of the code</summary>${mapStepsOf(f)}</details>` : ""}`;
}

function testsPane(f) {
  const ts = (f.tests || []).map(id => book().byFn.get(id)).filter(Boolean), kinds = grouped(ts, t => t.kind), pe = D.plan.entries.find(x => x.fn === f.id);
  const row = t => `<li>${markDot(onFn(F(t.fn)))}<a href="${testHref(t)}" class="mono">${esc(t.id || t.name)}</a> <span class="small">${ticked(saidOf(t) || t.name)}</span></li>`;
  return `<p class="small">${ts.length ? `${plural(ts.length, "test")}${scriptedRuns(f).length ? " in Solidity" : ""} ${ts.length === 1 ? "runs" : "run"} it: ${kinds.map(([k, xs]) => `${xs.length} ${esc(k)}`).join(", ")}.` : f.kind === "constructor" ? "Every test that creates the contract runs it. No call of a test shows it, so none is counted here." : scriptedRuns(f).length ? "No test in Solidity runs it." : "No test was found to run it."}</p>
    ${pe ? `<p class="small"><a href="#/tests/${f.id}">What its tests owe</a>: ${pe.held} held, ${pe.read} not decided, ${pe.owed} owed.</p>` : ""}
    ${kinds.map(([k, xs]) => `<h3>${esc(k[0].toUpperCase() + k.slice(1))} <span class="muted small">${xs.length}</span></h3><ul class="test-list">${xs.slice(0, 40).map(row).join("")}</ul>${xs.length > 40 ? `<details class="small"><summary class="muted">${xs.length - 40} more</summary><ul class="test-list">${xs.slice(40, 400).map(row).join("")}</ul>${xs.length > 400 ? `<p class="muted">and ${xs.length - 400} more</p>` : ""}</details>` : ""}`).join("")}${scriptedPane(f)}`;
}

/* what Ethereum's coming changes touch in it, the state it creates, and the tests that answer a change by calling it */
function forksPane(f) {
  const R = D.roadmap, feats = R.features[String(f.id)] || {}, mechs = R.mechanisms.filter(mc => mc.features.some(k => feats[k])), g = D.gas && D.gas.functions.find(x => x.id === f.id), rows = (g && g.rows.amsterdam) || [];
  const mine = new Set((f.tests || []).map(id => (book().byFn.get(id) || {}).id).filter(Boolean)), tied = R.rows.filter(r => r.tests.some(t => mine.has(t)));
  const size = f.where === "src" && (D.checks.sizes || {})[(D.index.contracts[f.contract] || {}).short || f.contract];
  return `${mechs.length ? mechs.map(mc => `<div class="passage"><b><a href="#/forks/m/${enc(mc.id)}">${esc(mc.title)}</a></b><p class="small">${mc.features.filter(k => feats[k]).map(k => R.featureNames[k] + (feats[k] === "reach" && !/through/.test(R.featureNames[k]) ? " (through what it calls)" : "")).join("; ")}</p>
      <div class="chips">${mc.rows.map(i => R.rows[i]).filter(r => r.state !== "nothing" && r.eip).slice(0, 14).map(r => `<a class="chip" href="#/forks/r/${enc(r.key)}"${tipOf(`${r.title}. ${ROW[r.state][2]}`)}>${markSign(r)}EIP-${esc(r.eip)}</a>`).join("")}</div></div>`).join("") : `<p>${st("good", OKG, "Nothing known touches it.")}</p><p class="small muted">No change on the registry meets anything this function does, itself or through what it runs.</p>`}
    ${f.writes.length ? `<h3>State it writes itself</h3><div class="chips">${[...new Set(f.writes.map(w => w.field))].map(w => `<span class="chip mono">${esc(w)}</span>`).join("")}</div><p class="small muted" style="margin-top:6px">From Glamsterdam on, a storage slot written for the first time costs 97,920 gas of its own kind, beside the gas of the call.</p>` : ""}
    ${rows.length ? `<h3>Measured under Glamsterdam's rules</h3><table class="uses"><tbody>${rows.map(r => `<tr><td>${esc(r.what)}</td><td class="num">${n0(r.paid)}${r.created ? `<br><span class="small muted">${plural(r.created, "slot")} created</span>` : ""}</td></tr>`).join("")}</tbody></table><p class="small"><a href="#/gas/${f.id}">Where the gas goes</a></p>` : ""}
    ${size ? `<h3>The contract it is built into</h3><p class="small">${n0(size.runtime)} bytes: ${Math.round(100 * size.runtime / 65536)}% of the 65,536 Glamsterdam allows (EIP-7954), ${Math.round(100 * size.runtime / 24576)}% of the 24,576 of today.</p>` : ""}
    ${tied.length ? `<h3>Tests that answer a change by running it</h3><ul>${tied.map(r => `<li><a href="#/forks/r/${enc(r.key)}">${r.eip ? `EIP-${esc(r.eip)} ` : ""}${esc(r.title)}</a>: ${r.tests.filter(t => mine.has(t)).map(t => nameLink(t) || esc(t)).join(", ")}</li>`).join("")}</ul>` : ""}`;
}
const markSign = r => `<i class="row-sign ${ROW_CLS[r.state]}" aria-hidden="true"></i>`;

/* ── a test, and a helper of the tests ── */
function testOver(f, lines) {
  const t = book().byFn.get(f.id), ix = D.index, named = (t.names || []).map(id => [id, ix.decls[String(id)]]).filter(x => x[1]);
  const inCode = d => (ix.files[d.file] || {}).where !== "test", errs = named.filter(([, d]) => d.kind === "error" && inCode(d)), evs = named.filter(([, d]) => d.kind === "event" && inCode(d)), mocks = named.filter(([, d]) => ["error", "event"].includes(d.kind) && !inCode(d)), own = t.reaches.map(F).filter(x => x && x.where === "src"), doors = own.filter(x => x.entry);
  const cheats = []; for (let n = f.line; n <= f.endLine; n++) { const m = /\bvm\.(expectRevert|expectEmit|expectCall)\b(.*)$/.exec(lines[n - 1] || ""); if (m) cheats.push([n, m[1], m[2]]); }
  const held = [t.id, t.name].flatMap(x => (x ? [...D.docs.guarantees.filter(g => g.tests.includes(x)).map(g => [`#/docs/${enc(g.id)}`, `${g.id}. ${g.promise}`]), ...D.docs.why.filter(w => w.tests.includes(x)).map(w => [`#/why/${w.id}`, `${w.id}. ${w.title}`]), ...D.roadmap.rows.filter(r => r.tests.includes(x)).map(r => [`#/forks/r/${enc(r.key)}`, `${r.eip ? `EIP-${r.eip}. ` : ""}${r.title}`])] : []));
  return `${t.notice ? `<p class="says">${ticked(saidOf(t).replace(/^[a-z]/, c => c.toUpperCase()))}</p>` : '<p class="muted small">No notice: nothing states what this test proves.</p>'}
    <dl class="kv small"><dt>Id</dt><dd class="mono">${esc(t.id || "none")}</dd><dt>Kind</dt><dd>${esc(t.kind)}${t.params ? `, ${plural(t.params, "input")} the engine chooses` : ""}</dd><dt>Name</dt><dd class="mono">${esc(t.name)}</dd><dt>In</dt><dd><a class="mono" href="${suiteHref(t)}">${esc(t.suite)}</a></dd></dl>
    ${f.natspec.dev ? `<details class="small"><summary class="muted">Developer notes</summary><p style="white-space:pre-wrap">${ticked(f.natspec.dev)}</p></details>` : ""}
    <h3>It holds</h3>${held.length ? `<ul>${held.map(([href, x]) => `<li><a href="${esc(href)}">${ticked(x)}</a></li>`).join("")}</ul>` : '<p class="small muted">No guarantee, reason or answer to a coming change names it.</p>'}
    <h3>Entry points it runs</h3>${doors.length ? `<div class="chips">${doors.map(x => `<a class="chip mono" href="#/fn/${x.id}">${esc(x.short)}</a>`).join("")}</div>` : '<p class="small muted">None.</p>'}
    <h3>Errors of the contracts it names</h3>${errs.length ? `<div class="chips">${errs.map(([id]) => `<span class="chip">${declLink(id)}</span>`).join("")}</div>` : '<p class="small muted">None, in itself or in a helper it runs.</p>'}
    <h3>Events of the contracts it names</h3>${evs.length ? `<div class="chips">${evs.map(([id]) => `<span class="chip">${declLink(id)}</span>`).join("")}</div>` : '<p class="small muted">None, in itself or in a helper it runs.</p>'}${mocks.length ? `<p class="small muted">The stand-ins it runs with can also raise or announce ${mocks.map(([id]) => declLink(id)).join(", ")}.</p>` : ""}
    ${cheats.length ? `<h3>Where it expects something</h3><ul>${cheats.map(([n, k, rest]) => `<li>${atLine(f.file, n)} <span class="small">${k === "expectRevert" ? "the next call is refused" : k === "expectEmit" ? "the next call announces an event" : "the next call calls another contract"}</span>${/[A-Za-z]/.test(rest) ? ` <code>${esc(rest.replace(/^\(|\)?;?\s*$/g, "").slice(0, 90))}</code>` : ""}</li>`).join("")}</ul>` : ""}${codeAlone(f, lines)}`;
}
const helperOver = f => `${f.natspec.notice ? `<p class="says">${ticked(f.natspec.notice)}</p>` : `<p class="muted small">${f.where === "lib" ? "A function of a dependency." : "A helper of the tests."}</p>`}<div class="sig">${esc(signature(f))}</div>${natspecOf(f)}`;

/* ── a declared name: its exact words, and every line that uses it ── */
function declText(d, lines) {
  let a = d.line, b = d.line;
  while (a > 1 && /^\s*(\/\/\/|\*|\/\*\*)/.test(lines[a - 2] || "")) a--;
  const open = /\{/.test(lines[d.line - 1] || "") && ["struct", "enum", "contract"].includes(d.kind);
  while (b < lines.length && b - d.line < 60 && !(open ? /^\s*\}/ : /;/).test(lines[b - 1] || "")) b++;
  return lines.slice(a - 1, b).join("\n").replace(/^\n+/, "");
}
function infoDecl(d, lines = []) {
  const ix = D.index, id = d.id || +Object.keys(ix.decls).find(k => ix.decls[k] === d), fns = Object.values(ix.functions).filter(f => f.where === "src");
  const uses = k => fns.map(f => [f, (f[k] || []).filter(x => (x.decl || x.to) === id)]).filter(x => x[1].length);
  const list = (title, us) => (us.length ? `<h3>${title} <span class="muted small">${us.length}</span></h3><ul>${us.map(([f, xs]) => `<li>${markDot(onFn(f))}${fnLink(f.id)} <span class="muted small">line</span> ${[...new Set(xs.map(x => x.line))].map(l => atLine(f.file, l)).join(" ")}<span class="muted small">: ${esc(f.entry ? guardText(f) + " may call it" : role(f)[1])}</span></li>`).join("")}</ul>` : "");
  const w = uses("writes"), r = uses("reads"), emits = uses("emits"), raised = uses("reverts"), seen = new Set([...w, ...r, ...emits, ...raised].map(x => x[0].id)), named = fns.filter(f => !seen.has(f.id)).map(f => [f, (f.consts || []).filter(x => x.to === id)]).filter(x => x[1].length), state = ["state", "immutable", "constant"].includes(d.kind);
  const tests = ix.tests.filter(t => (t.names || []).includes(id)), more = ["error", "event"].includes(d.kind) && ix.files[d.file]?.where === "src" ? scriptedNaming(d.name) : "", text = lines.length ? declText(d, lines) : "";
  return `<h3>${esc(d.name)}${paneTools()}</h3><p class="small muted">${esc(d.kind === "state" ? "state variable" : d.kind)} ${d.contract && !d.contract.startsWith("(") ? `of ${esc(d.contract)}` : "outside any contract"}, line ${d.line} of ${esc(d.file)}</p>
    ${text ? `<pre class="codeline">${highlightSol(text)}</pre>` : `<div class="sig">${esc([d.type || "", d.kind === "state" ? d.visibility || "" : d.kind, d.name, d.params ? `(${d.params.map(p => p.join(" ").trim()).join(", ")})` : ""].join(" ").replace(/\s+/g, " ").replace(" (", "(").trim())}</div>`}
    ${state && !w.length ? `<p class="small">${d.kind === "state" ? "No function writes it directly." : "It never changes after the creation."}</p>` : ""}
    ${list("Written by", w)}${list("Read by", r)}${list("Announced by", emits)}${list("Raised by", raised)}${list("Named by", named)}
    ${tests.length ? `<h3>Tests that name it, or run a helper that does <span class="muted small">${tests.length}</span></h3><ul class="test-list">${tests.slice(0, 40).map(t => `<li><a class="mono" href="${testHref(t)}">${esc(t.id || t.name)}</a> <span class="small">${ticked(saidOf(t) || t.name)}</span></li>`).join("")}</ul>${tests.length > 40 ? `<p class="small muted">and ${tests.length - 40} more</p>` : ""}` : !more && ["error", "event"].includes(d.kind) && d.file && ix.files[d.file]?.where === "src" ? '<p class="small muted">No test names it.</p>' : ""}${more}`;
}

/* ── a file, contract by contract ── */
function wires(c) {
  const ix = D.index, rows = (o, way) => Object.entries(o || {}).map(([k, n]) => { const [who, kind] = k.split("|"); return { who, kind, n, way }; }).filter(x => x.who !== c.name && !x.who.startsWith("(") && (ix.contracts[x.who] || {}).where !== "test");
  const all = [...rows(c.out, "calls"), ...rows(c.in, "is called by")];
  const name = who => { const x = ix.contracts[who]; return x && ix.files[x.file] ? `<a class="mono" href="${codeHref(x.file, x.line)}">${esc(x.short)}</a>` : `<span class="mono">${esc(who)}</span>`; };
  return all.length ? `<div class="small muted" style="margin-top:12px">Connections</div><table class="uses"><tbody>${all.map(x => `<tr><td><span class="muted small">${x.way}</span> ${name(x.who)}</td><td class="small">${plural(x.n, "place")}, ${esc(kindOf(x.kind))}</td></tr>`).join("")}</tbody></table>` : "";
}
function infoFile(path) {
  const ix = D.index, cs = Object.values(ix.contracts).filter(c => c.file === path), meta = ix.files[path] || {};
  const fns = Object.values(ix.functions).filter(f => f.file === path), entries = fns.filter(f => f.entry && f.where === "src"), tests = fns.filter(isTest);
  let h = `<h3>${esc(path.split("/").pop())}${paneTools()}</h3><p class="small muted">Pragma <span class="mono">${esc(meta.pragma || "none")}</span>. Licence: ${esc(meta.license || "none stated")}.</p>`;
  h += meta.where === "test" ? glance([["tests", "map", tests.length, tests.length === 1 ? "test" : "tests"], ["code", "code", fns.length - tests.length, "helpers"], ["layers", "docs", cs.length, cs.length === 1 ? "contract" : "contracts"], ["code", "code", meta.lines || 0, "lines"]])
    : glance([["entry", "code", entries.filter(f => f.mutating).length, "change state"], ["eye", "docs", entries.filter(f => !f.mutating).length, "only read"],
      ["layers", "map", cs.reduce((n, c) => n + (c.stateVars || []).length, 0), "state names"], ["code", "code", meta.lines || 0, "lines"]]);
  for (const c of cs) {
    const own = c.functions.map(F).filter(Boolean), suite = book().suites.get(`${path}|${c.short}`);
    h += `<h3>${esc(c.kind)} ${esc(c.name)}</h3>`;
    if (aboutOf(c)) h += `<p>${ticked(aboutOf(c))}</p>`;
    if (c.bases && c.bases.length) h += `<p class="small muted">Inherits ${esc(c.bases.join(", "))}</p>`;
    if (c.natspec && c.natspec.dev) h += `<details class="small"><summary class="muted">Developer notes</summary><p style="white-space:pre-wrap">${ticked(c.natspec.dev)}</p></details>`;
    if (suite) h += `<p class="small"><a href="${suiteHref(suite[0])}">Its ${plural(suite.length, "test")}, one by one</a></p>`;
    else if (own.length > 1 && c.kind !== "interface") h += `<div class="small muted">Its functions, by length</div>` + bars([...own].sort((a, b) => (b.endLine - b.line) - (a.endLine - a.line)).slice(0, 12).map(f => ({ label: f.name || f.kind, value: f.endLine - f.line + 1, href: `#/fn/${f.id}`, cls: role(f)[0], tip: `${f.name || f.kind}: ${role(f)[1]}, ${plural(f.endLine - f.line + 1, "line")}` }))) + roleKey();
    if (own.length && !suite && meta.where === "src") h += `<details class="small" ${own.length <= 16 ? "open" : ""}><summary class="muted">${plural(own.length, "function")}, in the order of the file</summary><ul class="test-list">${[...own].sort((a, b) => a.line - b.line).map(f => `<li>${markDot(onFn(f))}${fnLink(f.id, f.name || f.kind)} <span class="muted small">${esc(role(f)[1])}</span></li>`).join("")}</ul></details>`;
    const vars = (c.stateVars || []).map(i => ix.decls[String(i)]).filter(Boolean);
    if (vars.length) h += `<div class="small muted" style="margin-top:12px">State</div><ul>${vars.map(v => `<li><a class="mono" href="${codeHref(v.file, v.line)}">${esc(v.name)}</a> <span class="muted small">${esc(v.kind === "state" ? v.type : v.kind + " " + v.type)}</span></li>`).join("")}</ul>`;
    if (c.where === "src") h += wires(c);
  }
  return h;
}
const roleKey = () => `<div class="legend role-key"><span><i class="role entry"></i>changes state</span><span><i class="role view"></i>reads only</span><span><i class="role inner"></i>inside the contract</span></div>`;

/* ── the pane itself: a tab, alone, hidden ── */
function layPane() {
  const r = $("#reader");
  if (!r) return;
  r.classList.toggle("alone", PANE.alone); r.classList.toggle("bare", PANE.hidden && !PANE.alone);
  const show = $("#show-pane"); if (show) show.hidden = !(PANE.hidden && !PANE.alone);
}
function setPane(change) {
  Object.assign(PANE, change);
  try { sessionStorage.setItem("pane-tab", PANE.tab); sessionStorage.setItem("pane-hidden", PANE.hidden ? "1" : ""); } catch (e) { /* private mode */ }
  layPane();
  redrawPane();
  if (RD.rows.length) follow(true);
}
document.addEventListener("click", e => {
  if (!reading()) return;
  const b = e.target.closest("[data-pane], [data-alone], [data-hide], #show-pane");
  if (!b) return;
  if (b.dataset.pane) { setPane({ tab: b.dataset.pane }); $("#info").scrollTop = 0; return void $(`[data-pane="${PANE.tab}"]`)?.focus(); }
  setPane("alone" in b.dataset ? { alone: !PANE.alone, hidden: false } : { hidden: "hide" in b.dataset, alone: false });
});
document.addEventListener("keydown", e => {
  if (!reading() || e.metaKey || e.ctrlKey || e.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || $("#window").open) return;
  if (e.key === "o") setPane({ alone: !PANE.alone, hidden: false });
  if (e.key === "i") setPane({ hidden: !PANE.hidden || PANE.alone, alone: false });
});
