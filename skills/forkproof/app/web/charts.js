/* The app's pictures. Each takes what the server read and returns HTML: bars, a wall of cells, a trace, a grid, a line of
   upgrades. Every mark says what it is when it is pointed at, and most open the page behind it. No library, no address
   outside this folder. Loaded before the pages. */
"use strict";

const ICONS_MORE = {};      // icons a page brings with it: app.js adds them to the shared ones
const tipOf = t => (t ? ` data-tip="${esc(t)}"` : "");
const chartCard = (title, what, body, more = "") => `<figure class="card chart ${more}"><figcaption><b>${esc(title)}</b>${what ? `<span>${what}</span>` : ""}</figcaption>${body}</figure>`;
const none = text => `<p class="muted small" style="margin:0">${esc(text)}</p>`;

/* one bar a row. rows: {label, value, show, href, cls, tip, limit} */
function bars(rows, opts = {}) {
  const top = opts.max || Math.max(1, ...rows.map(r => r.value));
  return `<div class="bars${opts.wide ? " wide" : ""}">${rows.map(r => {
    const inner = `<span class="b-label ${opts.plain ? "" : "mono"}">${r.html || esc(r.label)}</span><span class="b-track"><i class="${esc(r.cls || "tone")}" style="width:${Math.min(100, 100 * r.value / top)}%"></i></span><span class="b-value">${esc(r.show ?? r.value.toLocaleString("en-US"))}</span>`;
    return r.href ? `<a href="${esc(r.href)}"${tipOf(r.tip)}>${inner}</a>` : `<div${tipOf(r.tip)}>${inner}</div>`;
  }).join("")}</div>`;
}

/* one row of parts a line, all on the same scale. rows: {label, href, parts: [[class, n, name]]}, show(r) */
function stacks(rows, opts = {}) {
  const total = r => r.parts.reduce((a, p) => a + p[1], 0), top = Math.max(1, ...rows.map(total));
  return `<div class="bars stacks${opts.wide ? " wide" : ""}">${rows.map(r => {
    const text = `${r.label}. ${r.parts.filter(p => p[1]).map(p => `${p[2]}: ${p[1]}`).join(", ") || "nothing"}`;
    const inner = `<span class="b-label ${opts.plain ? "" : "mono"}">${esc(r.label)}</span><span class="b-track">${r.parts.filter(p => p[1]).map(p => `<i class="${esc(p[0])}" style="width:${100 * p[1] / top}%"></i>`).join("")}</span><span class="b-value">${esc(r.show ?? total(r))}</span>`;
    return r.href ? `<a href="${esc(r.href)}"${tipOf(text)}>${inner}</a>` : `<div${tipOf(text)}>${inner}</div>`;
  }).join("")}</div>`;
}
const sign = cls => CELL[cls.split(" ")[0]] || "";
const key = items => `<div class="legend">${items.map(([cls, label]) => `<span><i class="cell ${esc(cls)}">${sign(cls)}</i>${esc(label)}</span>`).join("")}</div>`;

/* one upright bar a thing, for many things with short names */
function columns(rows) {
  const top = Math.max(1, ...rows.map(r => r.value));
  return `<div class="scroll"><div class="columns">${rows.map(r => `<div${tipOf(r.tip)}><b>${r.value}</b><i class="${esc(r.cls)}" style="height:${100 * r.value / top}px"></i><span>${esc(r.label)}</span></div>`).join("")}</div></div>`;
}
/* small squares, one a thing, each with the sign of its state */
const CELL = { good: "\u2713", warning: "?", serious: "!", critical: "!", quiet: "", none: "", note: "i" };
const cell = (cls, tip, href) => (href ? `<a class="cell ${cls}" href="${esc(href)}"${tipOf(tip)} aria-label="${esc(tip)}">${sign(cls)}</a>` : `<i class="cell ${cls}"${tipOf(tip)}>${sign(cls)}</i>`);
const wall = rows => `<div class="wall">${rows.map(r => `<div><span class="w-label">${r.html || esc(r.label)}</span><span class="w-cells">${r.cells.join("")}</span>${r.show != null ? `<span class="b-value">${esc(r.show)}</span>` : ""}</div>`).join("")}</div>`;

/* ── overview: who may call what, where the code is, what the tests reach ── */
/* the groups a person asks about: may I, may I for what is mine, a key alone, or no person at all */
const CALLERS = [["anyone", "Anybody"], ["own", "Anybody, for an entry of theirs"], ["key", "A key alone"], ["unknown", "A key, holder not decided"], ["app", "Another part of the app"], ["outside", "Another protocol, calling back"], ["self", "The contract itself"]];
function whoMayCall() {
  const by = new Map(), who = Object.fromEntries(D.depend.entries.map(e => [e.fn, e.who])), names = Object.fromEntries(CALLERS);
  for (const f of Object.values(D.index.functions).filter(f => f.entry && f.where === "src")) {
    const label = names[who[f.id]] || guardText(f), had = by.get(label) || by.set(label, [0, 0]).get(label);   // a review of an older version says no `who`
    had[f.mutating ? 0 : 1]++;
  }
  const at = l => { const i = CALLERS.findIndex(x => x[1] === l); return i < 0 ? CALLERS.length : i; };
  const rows = [...by].sort((a, b) => at(a[0]) - at(b[0]) || b[1][0] - a[1][0]).map(([label, n]) => ({ label: label === "anyone" ? "Anybody" : label, parts: [["entry", n[0], "change state"], ["view", n[1], "only read"]] }));
  return chartCard("Who calls it", "Entry points, by who calls them", rows.length ? stacks(rows) + `<div class="legend"><span><i class="role entry"></i>changes state</span><span><i class="role view"></i>reads only</span></div>` : none("No entry point yet."));
}
function whereTheCodeIs() {
  const cs = Object.values(D.index.contracts).filter(c => c.where === "src" && ["contract", "library", "interface"].includes(c.kind)).map(c => ({ c, n: c.endLine - c.line + 1 })).sort((a, b) => b.n - a.n);
  const rows = cs.slice(0, 8).map(({ c, n }) => ({ label: c.name, value: n, href: codeHref(c.file, c.line), cls: c.kind === "contract" ? "entry" : c.kind === "library" ? "pink" : "quiet", tip: `${c.kind} ${c.name}: ${plural(n, "line")}, ${plural(c.functions.length, "function")}` }));
  const kinds = [["entry", "contract"], ["pink", "library"], ["quiet", "interface"]].filter(([k]) => rows.some(r => r.cls === k));
  return chartCard("Where the code is", `Lines of each contract${cs.length > 8 ? `, the longest 8 of ${cs.length}` : ""}`, rows.length ? bars(rows) + `<div class="legend">${kinds.map(([k, t]) => `<span><i class="sw ${k}"></i>${t}</span>`).join("")}</div>` : none("No contract yet."));
}
function whatTestsReach() {
  const rows = D.index.entryPoints.map(F).filter(f => f && f.where === "src" && f.mutating).map(f => ({ label: f.name, value: (f.tests || []).length, href: `#/fn/${f.id}`, cls: "pink", tip: `${f.short}: ${plural((f.tests || []).length, "test")} ${(f.tests || []).length === 1 ? "reaches" : "reach"} it` })).sort((a, b) => a.value - b.value);
  return chartCard("What the tests reach", `Tests that reach each entry point, the fewest first${rows.length > 10 ? `: 10 of ${rows.length}` : ""}`, rows.length ? bars(rows.slice(0, 10)) : none("No entry point changes state."));
}

/* ── map: one call from its first step to its last, and who touches which state ── */
function traceOf(root) {                                       // every step of one call, in order, with how deep it is
  // a function met a second time is one step: its own steps stand where it ran first
  const out = [], shown = new Set(), push = (kind, depth, text, href, view) => (out.length < 90 ? out.push({ kind, depth, text, href, view }) : (out.cut = true));
  const walk = (f, depth, path) => {
    const list = [];
    for (const c of f.calls) { const t = F(c.to); if (t && !path.has(c.to)) list.push([c.line, c.kind === "modifier" ? 0 : 2, () => {
      const view = /view|pure/.test(t.mutability);
      if (leaves(t)) return push("out", depth, `${view ? "asks" : "calls"} ${t.short}, another contract`, `#/fn/${t.id}`, view);
      push(c.kind === "modifier" ? "check" : "call", depth, `${c.kind === "modifier" ? "passes through" : "runs"} ${t.short}${shown.has(t.id) ? " again" : ""}`, `#/fn/${t.id}`);
      if (depth < 6 && !shown.has(t.id)) { shown.add(t.id); walk(t, depth + 1, new Set([...path, c.to])); }
    }]); }
    for (const x of f.facts) if (["lowcall", "valuecall", "delegatecall"].includes(x.k)) list.push([x.line, 3, () => push("out", depth, `${x.k === "valuecall" ? "sends the native coin" : `low-level ${x.op || "call"}`} to ${x.to || "an address"}`, codeHref(f.file, x.line))]);
    for (const r of f.reverts) list.push([r.line, 1, () => push("check", depth, `can refuse with ${declName(r.to)}`, codeHref(f.file, r.line))]);
    for (const w of f.writes) list.push([w.line, 4, () => push("write", depth, `writes ${w.field}`, codeHref(f.file, w.line))]);
    for (const e of f.emits) list.push([e.line, 5, () => push("emit", depth, `announces ${declName(e.to)}`, codeHref(f.file, e.line))]);
    list.sort((a, b) => a[0] - b[0] || a[1] - b[1]).forEach(x => x[2]());
  };
  walk(root, 0, new Set([root.id]));
  return out;
}
function trace(root) {
  const steps = traceOf(root), deep = Math.max(0, ...steps.map(s => s.depth));
  if (!steps.length) return none("It checks nothing, writes nothing and calls nobody.");
  const lastWrite = steps.map(s => s.kind).lastIndexOf("write"), firstOut = steps.findIndex(s => s.kind === "out" && !s.view), asks = steps.some(s => s.view);
  const note = firstOut < 0 ? (asks ? "It only asks other contracts for a value; it makes no call that could change them." : "No step leaves the contract.") : lastWrite < 0 ? "It writes nothing itself." : lastWrite > firstOut
    ? `It writes state after a call that left the contract (step ${firstOut + 1}). A contract that calls back in between would find the state as it was before that write.` : "Every write is made before the first call that leaves the contract.";
  return `<div class="trace" style="--deep:${deep + 1}">${steps.map((s, i) => `<a class="${s.kind}${s.view ? " view" : ""}" href="${esc(s.href)}" style="--d:${s.depth}"${tipOf(`Step ${i + 1}: ${s.text}`)} aria-label="${esc(s.text)}">${icon(STEP[s.kind][0], 13)}</a>`).join("")}</div>
    <div class="legend trace-key">${Object.entries(STEP).map(([k, v]) => `<span><i class="${k}">${icon(v[0], 11)}</i>${v[1]}</span>`).join("")}<span><i class="out view">${icon("arrow", 11)}</i>asks another contract, and changes nothing there</span><span class="muted">Left to right: the order they run in. Lower: a function inside a function.</span></div>
    <p class="small" style="margin:10px 0 0">${esc(note)}</p>${steps.cut ? `<p class="small muted" style="margin:4px 0 0">The line stops after ${steps.length} steps: the call has more, and the sentence above speaks of the ones shown.</p>` : ""}`;
}
/* the height a slanted head needs for its longest name */
const slant = names => `style="height:${Math.round(18 + 5.4 * Math.max(...names.map(n => n.length)))}px"`;
function stateGrid(fns) {
  const cols = new Map(), rows = [];
  for (const f of fns) {
    const all = [...new Set([f.id, ...((f.reach || {}).ids || [])])].map(F).filter(x => x && x.where === "src"), at = {};
    for (const x of all) for (const [k, sign] of [["reads", "r"], ["writes", "w"]]) for (const y of x[k]) { if (at[y.field] !== "w") at[y.field] = sign; cols.set(y.field, (cols.get(y.field) || 0) + 1); }
    rows.push([f, at]);
  }
  const short = s => (s.length > 21 ? s.slice(0, 20) + "\u2026" : s);
  const names = [...cols.keys()].filter(c => rows.some(r => r[1][c] === "w"));
  if (!rows.length || !names.length) return none("No entry point changes a state name.");
  return `<div class="scroll"><table class="heat"><thead><tr><th ${slant(names.map(short))}></th>${names.map(n => `<th title="${esc(n)}"><span>${esc(short(n))}</span></th>`).join("")}</tr></thead><tbody>${rows.map(([f, at]) => `<tr><td>${fnLink(f.id, f.name)}</td>${names.map(n => `<td>${at[n] ? `<i class="state-${at[n]}"${tipOf(`${f.name} ${at[n] === "w" ? "writes" : "reads"} ${n}`)}><span class="sr">${at[n] === "w" ? "writes" : "reads"}</span></i>` : ""}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
    <div class="legend"><span><i class="state-w"></i>writes it</span><span><i class="state-r"></i>only reads it</span></div>`;
}

/* ── audit checks: every rule as one square, and where the marks are ── */
function ruleState(r) {
  const hs = D.checks.hits.filter(h => h.rule === r.id), open = hs.filter(isOpen);
  if (!hs.length) return ["good", "found nothing"];
  const broken = hs.filter(h => h.sev === "fail").length, why = hs.filter(h => h.sev === "fail" && answeredAs(h, "ok")).length;
  if (broken) return [why < broken ? "critical" : "serious", `${plural(broken, "place breaks", "places break")} it${why ? `, ${why} with a written reason` : ""}`];
  const asked = waitingOf({ hits: open, asks: D.checks.asks }).length;
  if (open.length) return ["warning", `${plural(open.length, "place")} not read yet${asked < open.length ? `: ${plural(asked, "reading")} would settle ${open.length === 1 ? "it" : "them"}` : ""}`];
  if (hs.some(h => h.together === "issue" || (h.answer && h.answer.state === "issue" && !h.answer.stale))) return ["serious", "marked as an issue"];
  if (hs.every(h => h.sev === "note")) return ["note", plural(hs.length, "note")];
  return ["good done", `${plural(hs.length, "place")}, each settled`];
}
const rulesWall = () => wall(D.checks.groups.map(g => {
  const rs = D.checks.rules.filter(r => r.group === g.id);
  return { label: g.title, cells: rs.map(r => { const [cls, say] = ruleState(r); return cell(cls, `${r.id} ${r.title}: ${say}`, D.checks.perRule[r.id] ? `#/checks/${enc(r.id)}` : `#/ref/${enc(r.ref)}`); }), show: String(rs.length) };
}).filter(r => r.cells.length)) + key([["good", "found nothing"], ["good done", "found something, settled"], ["note", "a note"], ["warning", "not read yet"], ["serious", "an issue, or a broken rule with a written reason"], ["critical", "breaks a rule"]]);
function whereMarks() {
  const by = new Map();
  for (const h of D.checks.hits) { const k = h.fn != null ? h.fn : h.contract || h.file || "the project", had = by.get(k) || by.set(k, { open: 0, done: 0, note: 0 }).get(k); had[h.sev === "note" ? "note" : isOpen(h) ? "open" : "done"]++; }
  const rows = [...by].map(([k, n]) => ({ label: F(k) ? F(k).short : String(k), href: F(k) ? `#/fn/${k}` : null, parts: [["warning", n.open, "open"], ["good", n.done, "settled"], ["quiet", n.note, "notes"]], sort: n.open * 100 + n.done * 10 + n.note })).sort((a, b) => b.sort - a.sort);
  return rows.length ? stacks(rows.slice(0, 9)) + key([["warning", "open"], ["good", "settled"], ["note", "a note"]]) : none("No mark anywhere.");
}
function sizeBars() {
  const rows = Object.entries(D.checks.sizes || {}).sort((a, b) => b[1].runtime - a[1].runtime), over = rows.some(r => r[1].runtime > 24576), top = over ? 65536 : 24576;
  return `<div class="limit">${bars(rows.map(([n, s]) => ({ label: n, value: s.runtime, cls: s.runtime > top ? "critical" : s.runtime > .9 * top ? "warning" : "entry", show: `${Math.round(100 * s.runtime / top)}%`, tip: `${n}: ${s.runtime.toLocaleString("en-US")} of ${top.toLocaleString("en-US")} bytes` })), { max: top })}</div>`;
}

/* ── the coming forks: the upgrades in a line, and what each touches ── */
const ROW_CLS = { tied: "good", answered: "good", owed: "serious", read: "warning", untouched: "quiet", nothing: "none" };
const ROW_KEY = [["good", "answered"], ["serious", "touches this code, no answer"], ["warning", "not read yet"], ["quiet", "touches nothing found"], ["none", "no answer needed"]];
function forkLine() {
  const R = D.roadmap, forks = R.forks.filter(f => f.rows.length), top = Math.max(...forks.map(f => f.rows.length));
  return `<div class="scroll"><div class="fork-line">${forks.map(f => {
    const n = {}; for (const i of f.rows) n[ROW_CLS[R.rows[i].state]] = (n[ROW_CLS[R.rows[i].state]] || 0) + 1;
    const levels = f.rows.map(i => FIRM[R.rows[i].firm] || 0), firmest = Math.max(...levels), dim = firmest <= 2;
    const parts = ["serious", "warning", "good", "quiet", "none"].filter(k => n[k]);
    return `<a href="#/forks/f/${enc(f.key)}"${tipOf(`${f.title}. ${ROW_KEY.filter(([k]) => n[k]).map(([k, t]) => `${t}: ${n[k]}`).join("; ")}`)}><span class="f-bar">${parts.map(k => `<i class="${k}" style="height:${Math.max(3, 128 * n[k] / top)}px"></i>`).join("")}<b>${f.rows.length}</b></span><span class="f-dot ${dim ? "" : "firm"}"></span><span class="f-name">${esc(f.title.replace(/\s*\(.*\)$/, ""))}</span></a>`;
  }).join("")}</div></div>${key(ROW_KEY)}<p class="small muted" style="margin:8px 0 0">The height is the number of changes. A full dot on the line: at least one of them is live, scheduled, listed for the upgrade or a candidate. A ring: research, drafts or ideas only.</p>`;
}
/* one upgrade: a square for each of its changes, by what the change touches */
function forkTouches(f) {
  const R = D.roadmap, rows = R.mechanisms.map(mc => [mc, mc.rows.filter(i => f.rows.includes(i)).map(i => R.rows[i])]).filter(([, rs]) => rs.length);
  return rows.length ? wall(rows.map(([mc, rs]) => ({ html: `<a href="#/forks/m/${enc(mc.id)}">${esc(mc.title)}</a>`, cells: rs.map(r => cell(ROW_CLS[r.state], `${/^\d+$/.test(r.eip) ? "EIP-" + r.eip : r.eip} ${r.title}: ${ROW_KEY.find(([k]) => k === ROW_CLS[r.state])[1]}`, `#/forks/m/${enc(mc.id)}`)), show: plural(rs.length, "change") }))) + key(ROW_KEY) : none("None of its changes is one a contract can observe.");
}
/* one thing a fork can change: which entry points reach it */
function reachWall(mc) {
  const by = new Map();
  for (const f of D.index.entryPoints.map(F).filter(f => f && f.where === "src")) (by.get(f.contract) || by.set(f.contract, []).get(f.contract)).push(f);
  const owns = f => mc.fns.includes(f.id), logged = mc.logged || [];
  const how = f => (owns(f) ? "does it itself" : logged.includes(f.id) ? "is here by the project's own gas log only: the scan found nothing in its code" : "reaches it through what it runs");
  return by.size ? wall([...by].map(([c, fs]) => { const n = fs.filter(f => mc.entries.includes(f.id)).length; return { html: `<span class="mono">${esc((D.index.contracts[c] || {}).short || c)}</span>`, cells: fs.map(f => (mc.entries.includes(f.id) ? cell(owns(f) ? "self" : "reach", `${f.name} ${how(f)}`, `#/fn/${f.id}`) : cell("none", `${f.name}: the scan found nothing that reaches it`, `#/fn/${f.id}`))), show: `${n}/${fs.length}` }; })) + key([["self", "does it itself"], ["reach", logged.length ? "reaches it through what it runs, or the gas log shows it" : "reaches it through what it runs"], ["none", "nothing found that reaches it"]]) : none("No entry point changes state.");
}
function forkGrid() {
  const short = t => { const s = t.replace(/\s*\(.*\)$/, "").replace(/^The /, ""); return s.length > 19 ? s.slice(0, 18) + "\u2026" : s; };
  const R = D.roadmap, forks = R.forks.filter(f => f.rows.length), worst = { serious: 4, warning: 3, good: 2, quiet: 1, none: 0 };
  return `<div class="scroll"><table class="heat forks"><thead><tr><th ${slant(forks.map(f => short(f.title)))}></th>${forks.map(f => `<th title="${esc(f.title)}"><span>${esc(short(f.title))}</span></th>`).join("")}</tr></thead><tbody>${R.mechanisms.map(mc => `<tr><td><a href="#/forks/m/${enc(mc.id)}">${esc(mc.title)}</a></td>${forks.map(f => {
    const rows = mc.rows.filter(i => f.rows.includes(i)).map(i => R.rows[i]);
    if (!rows.length) return "<td></td>";
    const cls = rows.map(r => ROW_CLS[r.state]).sort((a, b) => worst[b] - worst[a])[0];
    return `<td><a class="cell ${cls}" href="#/forks/m/${enc(mc.id)}"${tipOf(`${f.title}: ${rows.map(r => (r.eip ? `EIP-${r.eip} ` : "") + r.title).join("; ")}`)}>${rows.length}</a></td>`;
  }).join("")}</tr>`).join("")}</tbody></table></div>${key(ROW_KEY)}`;
}

/* ── tests: the steps of the framework, and the plan as a wall ── */
const stepPath = () => `<ol class="path">${D.plan.ladder.map(x => `<li class="${esc(x.state)}"${tipOf(`${x.n}. ${x.title}: ${LADDER[x.state][2]}`)}><b>${x.state === "done" ? OKG : x.n}</b><span>${esc(x.title)}</span></li>`).join("")}</ol>`;
const PLAN_CLS = { held: "good", read: "warning", owed: "none" };
const planWall = () => (D.plan.entries.length ? wall(D.plan.entries.map(e => ({ html: `<a class="mono" href="#/tests/${e.fn}">${esc(e.short)}</a>`, cells: e.items.map(i => cell(PLAN_CLS[i.state], `${i.text.replace(/`/g, "")} (${PLAN[i.state][2]})`, `#/tests/${e.fn}`)), show: `${e.held}/${e.items.length}` }))) + key([["good", "held by a test"], ["warning", "tests reach it, not decided"], ["none", "owed"]]) : none("No entry point changes state."));

/* ── documents ── */
const docCards = () => `<div class="doc-cards">${D.docs.expected.map(e => { const [cls, say] = !e.exists ? ["none", "not written yet"] : e.placeholders ? ["warning", `${plural(e.placeholders, "part")} not filled in yet`] : ["good", "written"]; const name = e.path.split("/").pop();
  return `<${e.exists ? `a href="#/doc/${enc(e.path)}"` : "div"} class="${cls}" title="${esc(e.path)}">${icon("docs", 20)}<b>${esc(name)}</b><span>${esc(e.what)}</span>${st(...(cls === "good" ? ["good", OKG] : cls === "warning" ? ["warning", "?"] : ["quiet", "-"]), say)}</${e.exists ? "a" : "div"}>`; }).join("")}</div>`;
function guaranteeBars() {
  const gs = D.docs.guarantees;
  return gs.length ? columns(gs.map(g => ({ label: g.id, value: (g.tests || []).length, cls: g.red ? "serious" : "pink", tip: `${g.id}. ${g.promise} Held by ${plural((g.tests || []).length, "test")}.` }))) : none("No guarantee is written yet.");
}
/* the findings the builder accepted: the ledger does not call them open, and they are still in the code. A review of an older
   version lists them among the closed ones, by their state */
function keptFindings(d) { const f = d.docs.findings; return f.accepted || f.closed.filter(x => /^\W*(accepted|by design)\b/i.test(x.state || "")); }
const endedFindings = d => { const ids = new Set(keptFindings(d).map(x => x.id)); return d.docs.findings.closed.filter(x => !ids.has(x.id)); };
function findingBars() {
  const f = D.docs.findings, kept = keptFindings(D), sevs = ["critical", "high", "medium", "low"], n = s => f.open.filter(x => (x.sev || "") === s).length, other = f.open.filter(x => !sevs.includes(x.sev || "")).length;
  return bars([...sevs.map(s => ({ label: `${s[0].toUpperCase()}${s.slice(1)}, open`, value: n(s), cls: s === "critical" || s === "high" ? "critical" : s === "medium" ? "serious" : "warning" })),
    ...(other ? [{ label: "No severity, open", value: other, cls: "warning" }] : []), ...(kept.length ? [{ label: "Accepted, in the code", value: kept.length, cls: "serious" }] : []), { label: "Closed", value: endedFindings(D).length, cls: "good" }], { plain: true });
}
