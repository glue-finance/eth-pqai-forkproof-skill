/* The page "Coming forks": every change of Ethereum on the registry, tied to the functions of the project it touches. A
   page for each upgrade, a page for each thing a fork can change, one for a single change, and one that lists every change
   with filters. A field the registry gains later shows here by itself, as a line with its name. */
"use strict";

function rowState(r) { return st(...ROW[r.state]) + ((r.unheld || []).length ? ` ${st("warning", "?", "still open")}` : ""); }
function forkParts(c) {
  return [["good", (c.tied || 0) + (c.answered || 0), "answered"], ["serious", c.owed || 0, "touch this code, no answer"], ["warning", c.read || 0, "to read by hand"],
    ["quiet", c.untouched || 0, "touch nothing found"], ["none", c.nothing || 0, "no answer needed: not observable, or declined"]];
}
const eipName = r => (r.eip ? (/^\d+$/.test(r.eip) ? `EIP-${r.eip}` : String(r.eip)) : "");
const forkTitle = k => (D.roadmap.forks.find(f => f.key === k) || {}).title || k || "";
const RISK = { liveness: "a call could stop working", limits: "a call could stop fitting in a transaction" };

/* ── one change, with every field of its row ── */
const ROW_KNOWN = new Set(["key", "i", "firm", "mech", "entries", "tests", "note", "breaks", "wouldBreak", "through", "state", "fork", "eip", "title", "level", "read", "kind", "sees", "risk", "test", "limit", "unheld", "feature"]);
const fieldLabel = k => { const s = k.replace(/([a-z])([A-Z])/g, "$1 $2").replace(/[_-]+/g, " ").toLowerCase(); return s[0].toUpperCase() + s.slice(1); };
const fieldValue = v => (Array.isArray(v) ? v.map(x => (typeof x === "object" ? JSON.stringify(x) : String(x))).join(", ") : typeof v === "object" ? JSON.stringify(v) : String(v));
function rowBody(r) {
  const R = D.roadmap, others = Object.keys(r).filter(k => !ROW_KNOWN.has(k) && r[k] !== "" && r[k] != null && r[k] !== false);
  return `<dl class="kv"><dt>Level, as its source says</dt><dd>${esc(r.level)} <span class="muted small">(read ${esc(r.read)})</span></dd>
    <dt>What a contract sees</dt><dd class="doc">${renderMarkdown(r.sees)}</dd>
    ${r.risk ? `<dt>The risk</dt><dd>${esc(RISK[r.risk] || r.risk)}</dd>` : ""}${r.wouldBreak ? `<dt>What it would break</dt><dd class="doc">${renderMarkdown(String(r.wouldBreak))}</dd>` : ""}
    <dt>How a test answers it</dt><dd class="doc">${r.test ? renderMarkdown(r.test) : ""}<p class="small muted">${esc(r.kind ? r.kind[0] + r.kind.slice(1).toLowerCase() : "")}: ${esc(R.kinds[r.kind] || "")}</p></dd>
    ${r.limit ? `<dt>What the test shows, and its limit</dt><dd class="doc">${renderMarkdown(r.limit)}</dd>` : ""}
    ${others.map(k => `<dt>${esc(fieldLabel(k))}</dt><dd class="doc">${renderMarkdown(fieldValue(r[k]), LINKED)}</dd>`).join("")}
    ${r.feature ? `<dt>On the public shortlist</dt><dd>line ${esc(r.feature)} of <a href="#/ref/${enc("references/forks/shortlist.md")}">the features expected to change</a></dd>` : ""}
    <dt>Touches in your code</dt><dd>${r.mech.length ? r.mech.map(id => { const mc = R.mechanisms.find(x => x.id === id); return `<a class="chip" href="#/forks/m/${enc(id)}">${esc(mc.title)} (${mc.entries.length})</a>`; }).join(" ") : '<span class="muted">no mechanism this app knows</span>'}</dd>
    <dt>Your answer</dt><dd>${r.tests.length ? r.tests.map(t => { const to = opens(t); return to ? `<a class="chip mono" href="${esc(to[0])}"${tipOf(to[1])}>${esc(t)}</a>` : `<span class="chip mono">${esc(t)}</span>`; }).join(" ") : ""} ${lineOf(r.note || "")}${r.through ? ` <span class="muted small">(through the answer for ${esc(r.through)})</span>` : ""}
      ${!r.tests.length && !r.note ? `<span class="muted">none. In <span class="mono">${esc(R.ties.file)}</span>, the key of this row is <span class="mono">${esc(r.key)}</span>.</span>` : ""}</dd>
    ${(r.unheld || []).length ? `<dt>Still open</dt><dd>${r.unheld.map(x => `${lineOf(x[0].toUpperCase() + x.slice(1))}.`).join("<br>")}</dd>` : ""}</dl>`;
}
function rowsTable(rows, open) {
  return `<div class="card">${rows.map(r => `<details class="fold" data-row="${r.i}" ${open === r.i ? "open" : ""}><summary><span style="min-width:74px" class="mono small">${esc(eipName(r))}</span>
      <span style="flex:1"><b style="font-weight:600">${esc(r.title)}</b><br><span class="small muted">${firm(r)} <span style="margin-left:6px">${esc(forkTitle(r.fork))}</span></span></span>${rowState(r)}</summary>
    <div class="body">${open === r.i ? rowBody(r) : ""}</div></details>`).join("") || '<span class="muted">None.</span>'}</div>`;
}
document.addEventListener("toggle", e => {                      // the fields of a change are drawn when it is opened
  const d = e.target, r = d.dataset && d.dataset.row && d.open && D.roadmap.rows[+d.dataset.row], body = r && $(".body", d);
  if (body && !body.innerHTML) body.innerHTML = rowBody(r);
}, true);

/* ── what the project wrote about it, and what no source says yet ── */
function pointState(p) {
  const waits = p.state === "deploy" ? "to check before the deploy" : "to check";
  return p.state === "fine" ? st("good", OKG, "fine") : p.state === "none" ? st("quiet", "-", p.unread ? "state not readable" : "no state written") : st("warning", "?", p.unanswered ? `not answered yet: ${waits}` : waits);
}
const pointsRead = () => D.roadmap.points || D.docs.exposure.points;       // a review written by an older version has them in one place only
function pointNames(p) {                                                    // one point, and every change of the registry it names
  const rows = (p.rows || []).map(i => D.roadmap.rows[i]).filter(Boolean);
  return !p.rows || !p.eips.length ? "" : `<p class="small" style="margin:6px 0 0"><span class="muted">It names</span> ${p.eips.map(e => { const rs = rows.filter(r => +r.eip === e); return rs.map(r => `<a class="chip" href="#/forks/r/${enc(r.key)}">EIP-${esc(e)}, ${esc(forkTitle(r.fork))}</a>`).join(" ") || `<span class="chip">EIP-${esc(e)}, no row of the registry</span>`; }).join(" ")}</p>`;
}
const pointItem = p => `<div class="item"><div class="head"><span class="title">${ticked(p.title)}</span>${pointState(p)}
    ${p.by ? `<span class="muted small">${esc(p.by)}</span>` : ""}<a class="small muted" href="#/doc/${enc(docName("forkExposure"))}/${p.line}">line ${p.line}</a></div><p class="small" style="margin:4px 0 0">${lineOf(p.why || p.text)}</p>${p.why && p.text.length > p.why.length + 40 ? `<details class="small"><summary class="muted">The whole entry</summary><p>${lineOf(p.text)}</p></details>` : ""}
    ${p.state === "none" ? `<p class="small muted" style="margin:4px 0 0">${p.unread ? `This entry has a <span class="mono">STATE:</span> whose words this page cannot read, so it cannot tell whether the entry is settled. The words it reads are FINE, TO CHECK, and TO CHECK BEFORE THE DEPLOY.` : `This entry has no <span class="mono">STATE:</span> line, so this page cannot tell whether it is settled. Read it, and write one.`}</p>` : ""}${pointNames(p)}</div>`;
function pointsOf(f) {
  const rows = f.rows.map(i => D.roadmap.rows[i]), eips = new Set(rows.map(r => +r.eip).filter(Boolean));
  return pointsRead().filter(p => p.eips.some(e => eips.has(e)));
}
function pointsBlock(points, none) {
  const of = k => points.filter(p => p.state === k), weak = [...of("check"), ...of("deploy"), ...of("none")], fine = of("fine");
  if (!points.length) return `<div class="card"><span class="muted">${none}</span></div>`;
  return `${weak.length ? `<div class="card">${weak.map(pointItem).join("")}</div>` : `<div class="card">${st("good", OKG, "Nothing the project wrote about it is still to check.")}</div>`}
    ${fine.length ? `<details class="card" style="margin-top:10px"><summary>${plural(fine.length, "point")} the project wrote down as fine</summary><div style="margin-top:14px">${fine.map(pointItem).join("")}</div></details>` : ""}`;
}
const OPEN_WORDS = /\bGAP\b|\bTBD\b|no price\b|no figure\b|not published|not decided|undecided|not known|unknown|nobody (?:knows|has)|details (?:are|is) open|not written yet/i;
function unknowns(rows) {                                        // the sentences in which a source says that something is not settled
  const out = [];
  for (const r of rows) for (const x of `${r.sees || ""} ${r.test || ""} ${r.limit || ""} ${r.level || ""}`.split(/(?<=[.;])\s+/)) if (OPEN_WORDS.test(x)) out.push([r, x]);
  return out;
}
const readyOf = f => { const c = f.counts, seen = c.rows - c.nothing, done = c.tied + c.answered + c.untouched; return { seen, done, pct: seen ? Math.round(100 * done / seen) : 100 }; };

/* ── the pages ── */
function pageForks(parts, m) {
  const R = D.roadmap;
  if (parts[1] === "f") return pageFork(parts, m);
  if (parts[1] === "m") return pageMech(parts, m);
  if (parts[1] === "r") return pageChange(parts, m);
  if (parts[1] === "all") return pageEveryChange(m);
  const s = R.summary, pts = pointsRead(), first = pts.filter(p => p.state === "deploy"), owe = s.scheduledPoints || 0, whole = R.reached || D.index.entryPoints.length || 1;
  m.innerHTML = `<div class="page">
    ${sectionTitle("forks", "Ethereum's coming changes")}
    <p class="lead">A contract that cannot be changed has to stay right through every fork after its deployment. This page ties each change to the
      functions it touches. The registry was checked on <b>${esc(R.checked)}</b>: a level or a date may have moved since, and
      <a href="#/ref/${enc("references/forks/roadmap.md")}">the roadmap reference</a> says how to check again.</p>
    ${expiryBox(D, "forks")}
    <div class="grid g4">
      <div class="card tile" data-tone="forks"><div class="label">${icon("forks")}<span>Still open, on changes that are scheduled or live</span></div><div class="value">${s.scheduledOpen}</div><div class="sub">${plural(s.scheduledOpen - owe, "change")} without an answer that holds${owe ? `, and ${plural(owe, "point")} the project wrote down as still to check` : ""}. A contract can observe ${s.scheduled} scheduled or live changes</div></div>
      <div class="card tile" data-tone="checks"><div class="label">${icon("checks")}<span>Answered by a test or in words</span></div><div class="value">${s.states.tied + s.states.answered}</div><div class="sub">${R.registry && !R.ties.exists ? `by the tests that the project's own registry names, ${esc(R.registry)}` : `in ${esc(R.ties.file)}${R.ties.exists ? "" : ", which does not exist yet"}`}</div></div>
      <div class="card tile" data-tone="tests"><div class="label">${icon("code")}<span>Touch this code, any level</span></div><div class="value">${s.states.owed + s.states.tied + s.states.answered}</div><div class="sub">${s.states.untouched} touch nothing the scan found</div></div>
      <a class="card tile" data-tone="docs" href="#/forks/all"><div class="label">${icon("layers")}<span>Rows of the registry</span></div><div class="value">${s.rows}</div><div class="sub">${s.states.nothing} are nothing a contract observes, or declined. Search them all.</div></a>
    </div>
    ${R.ties.unknownKeys.length || R.ties.missingTests.length ? `<div class="notice bad">${esc(R.ties.file)} is out of step: ${esc([...R.ties.unknownKeys.map(k => "`" + k + "` is no row of the registry"), ...R.ties.missingTests.map(t => t + " is no test")].join("; "))}</div>` : ""}
    ${first.length ? `<h2>To check before the deploy</h2><p class="lead">The project wrote ${first.length === 1 ? "this point" : "these points"} down for the day its contracts are deployed. A contract that is already deployed does not stop working because of ${first.length === 1 ? "it" : "them"}, so ${first.length === 1 ? "it sets" : "they set"} no expiry date.</p><div class="card">${first.map(pointItem).join("")}</div>` : ""}
    <h2>The upgrades in a line</h2>
    <p class="lead">From what is live today to what is only an idea. Each column is one upgrade; click it to read its changes.</p>
    <div class="card">${forkLine()}</div>
    <h2>What each upgrade can change</h2>
    <p class="lead">A row is one thing a fork can change, a column one upgrade. The number says how many of its changes touch that thing, and the colour of the square shows the one furthest from an answer.</p>
    <div class="card">${forkGrid()}</div>
    <h2>By what it touches in your code</h2>
    <p class="lead">Start here. Each line is one thing a fork can change; the bar is the share of your entry points and reads that reach it. What holds for every contract, whatever it does, is said on the page of the line and not counted here.</p>
    <div class="card tablecard mechanisms"><table><thead><tr><th>What can change</th><th style="width:190px">Entry points and reads that reach it</th><th class="num">Functions</th><th class="num">Rows</th><th class="num">Still to check</th><th class="num">Open checks</th></tr></thead><tbody>
      ${R.mechanisms.map(mc => { return `<tr class="click" data-href="#/forks/m/${enc(mc.id)}"><td><a href="#/forks/m/${enc(mc.id)}">${esc(mc.title)}</a></td>
        <td data-label="Entry points and reads"><div style="display:flex;gap:8px;align-items:center"><div class="meter" style="flex:1" data-tip="${mc.entries.length} of ${whole} entry points and reads"><span style="width:${Math.min(100, 100 * mc.entries.length / whole)}%"></span></div><span class="small" style="width:22px;text-align:right">${mc.entries.length}</span></div></td>
        <td class="num" data-label="Functions">${mc.fns.length}</td><td class="num" data-label="Rows">${mc.rows.length}</td><td class="num" data-label="Still to check">${(mc.points || []).filter(i => (pts[i] || {}).state === "check").length}</td><td class="num" data-label="Open checks">${mc.hits.filter(k => { const h = D.checks.hits.find(x => x.key === k); return h && isOpen(h); }).length}</td></tr>`; }).join("")}</tbody></table></div>
    <h2>By upgrade</h2>
    <div class="grid g3">${R.forks.filter(f => f.rows.length).map(f => { const r = readyOf(f), weak = pointsOf(f).filter(p => p.state === "check").length; return `<a class="card tile" href="#/forks/f/${enc(f.key)}"><div style="font-weight:600">${esc(f.title)}</div>
      <div class="sub">${esc(f.blurb || "")}</div>${seg(forkParts(f.counts), f.title)}<div class="sub">${plural(f.counts.rows, "row")}; ${f.counts.owed} touch${f.counts.owed === 1 ? "es" : ""} this code without an answer. ${r.seen ? `${r.pct}% of what a contract can observe is answered or touches nothing here.` : "Nothing in it is observable from a contract."}${weak ? ` ${plural(weak, "point")} still to check.` : ""}</div></a>`; }).join("")}</div>
    <div style="margin-top:10px">${legend([["good", "", "answered"], ["serious", "", "touches this code, no answer"], ["warning", "", "to read by hand"], ["quiet", "", "touches nothing found"], ["none", "", "no answer needed: not observable, or declined"]])}</div>
    <h2>Where the project says it stands</h2>
    ${D.docs.exposure.exists ? `<div class="card">${pts.map(pointItem).join("") || '<span class="muted">The file has no point with a state line yet.</span>'}</div>
      <p class="small muted">Read from <a href="#/doc/${enc(docName("forkExposure"))}">${esc(docName("forkExposure"))}</a>; ${D.docs.exposure.rulesAnswered} of ${D.docs.exposure.rules.length} rules are answered there.</p>`
      : `<div class="card">There is no <span class="mono">${esc(docName("forkExposure"))}</span> yet. It is the project's own answer, rule by rule; the skill's setup script writes its template.</div>`}
    <h2>What does not change</h2>
    <div class="card doc">${renderMarkdown(R.unchanged, { link: h => refLink("references/forks/roadmap.md", h) })}</div>
  </div>`;
}
function pageFork(parts, m) {
  const R = D.roadmap, f = R.forks.find(x => x.key === parts[2]);
  if (!f) return pageForks(["forks"], m);
  const rows = f.rows.map(i => R.rows[i]), order = { owed: 0, read: 1, tied: 2, answered: 2, untouched: 3, nothing: 4 }, r = readyOf(f), pts = pointsOf(f), open = unknowns(rows.filter(x => x.firm !== "declined"));
  rows.sort((a, b) => order[a.state] - order[b.state] || (FIRM[b.firm] || 0) - (FIRM[a.firm] || 0));
  const seen = rows.filter(x => x.state !== "nothing"), rest = rows.filter(x => x.state === "nothing"), risky = rows.filter(x => x.risk), many = k => pts.filter(p => p.state === k).length;
  m.innerHTML = `<div class="page"><div class="crumbs"><a href="#/forks">Ethereum's coming changes</a> / ${esc(f.title)}</div>
    <h1>${esc(f.title)}</h1><p class="lead">${esc(f.blurb || "")} <a href="#/ref/${enc(f.doc)}">Read its reference file.</a> Checked ${esc(R.checked)}.</p>
    <div class="grid g4">
      <div class="card tile" data-tone="forks"><div class="label">${icon("forks")}<span>When</span></div><div class="value when">${esc(f.when || "No date")}</div><div class="sub">${f.dated ? esc({ set: "The date is set.", drawn: "As Ethereum's roadmap draws it.", open: "No date is set." }[f.dated] || "") : ""}</div></div>
      <div class="card tile" data-tone="docs"><div class="label">${icon("eye")}<span>Changes a contract can observe</span></div><div class="value">${r.seen} <span class="muted small">of ${f.counts.rows}</span></div><div class="sub">${f.counts.tied + f.counts.answered + f.counts.owed + f.counts.read} of them touch this code or are to read by hand</div></div>
      <div class="card tile" data-tone="checks"><div class="label">${icon("checks")}<span>Answered, or touches nothing here</span></div><div class="value">${r.pct}%</div><div class="sub">${f.counts.tied} by a test, ${f.counts.answered} in words, ${f.counts.untouched} touch nothing found</div></div>
      <div class="card tile" data-tone="${many("check") ? "fail" : "tests"}"><div class="label">${icon("alert")}<span>Points still to check</span></div><div class="value">${many("check")}</div><div class="sub">of ${plural(pts.length, "point")} the project wrote about its changes${many("deploy") ? `; ${many("deploy")} more to check before the deploy` : ""}${many("none") ? `; ${many("none")} with no state written` : ""}</div></div>
    </div>
    <div style="margin-top:14px">${seg(forkParts(f.counts), f.title)}${legend(forkParts(f.counts).filter(p => p[1]))}</div>
    <h2>What it touches</h2><p class="lead">One square for each of its changes. A change that touches two things stands in two lines.</p><div class="card">${forkTouches(f)}</div>
    ${risky.length ? `<p class="small">Marked with a risk: ${risky.map(x => `<a href="#/forks/r/${enc(x.key)}">${esc(x.title)}</a> (${esc(RISK[x.risk] || x.risk)})`).join("; ")}.</p>` : ""}
    <h2>What the project wrote about it</h2>${pointsBlock(pts, `${esc(docName("forkExposure"))} names none of its EIPs.`)}
    ${open.length ? `<h2>What nobody knows yet</h2><p class="lead">What the sources of the registry leave open. An answer written today may have to change when they settle it.</p><div class="card"><ul style="margin:0;padding-left:18px">${open.slice(0, 24).map(([x, say]) => `<li>${lineOf(say)} <a class="small" href="#/forks/r/${enc(x.key)}">${esc(eipName(x) || x.title)}</a></li>`).join("")}</ul></div>` : ""}
    ${f.snapText ? `<h2>The snapshot</h2><div class="card doc full"><p class="small muted">${esc(f.snapTitle || "")}</p>${renderMarkdown(f.snapText, { link: h => refLink("references/forks/roadmap.md", h) })}</div>` : ""}
    <h2>Every change a contract can observe</h2><p class="lead">The ones that touch this code first.</p>${rowsTable(seen)}
    ${rest.length ? `<details class="card" style="margin-top:12px"><summary>${plural(rest.length, "change")} that a contract cannot observe, or that the upgrade declined</summary><div style="margin-top:12px">${rowsTable(rest)}</div></details>` : ""}</div>`;
}
function pageMech(parts, m) {
  const R = D.roadmap, mc = R.mechanisms.find(x => x.id === parts[2]);
  if (!mc) return pageForks(["forks"], m);
  const rows = mc.rows.map(i => R.rows[i]).sort((a, b) => (FIRM[b.firm] || 0) - (FIRM[a.firm] || 0)), hits = D.checks.hits.filter(h => mc.hits.includes(h.key));
  const pts = (mc.points || []).map(i => pointsRead()[i]).filter(Boolean), stands = (mc.rules || []).map(n => D.docs.exposure.rules.find(r => r.n === n)).filter(Boolean);
  const byHome = grouped(mc.fns.map(F).filter(Boolean), f => (D.index.contracts[f.contract] || {}).short || f.contract), logged = mc.logged || [], through = grouped(mc.entries.map(F).filter(f => f && !mc.fns.includes(f.id) && !logged.includes(f.id)), f => (D.index.contracts[f.contract] || {}).short || f.contract);
  const itself = k => mc.fns.filter(id => (R.features[id] || {})[k] === "own").map(F).filter(Boolean);       // the functions with one feature in their own code
  const cost = mc.gas && D.gas ? D.gas.functions.filter(x => mc.entries.includes(x.id) && x.mutating && gasAt(x, "amsterdam")).map(x => ({ x, g: gasAt(x, "amsterdam") })).sort((a, b) => b.g.paid - a.g.paid) : [];
  const chips = gs => gs.map(([c, fs]) => `<div class="by-home"><span class="mono small muted">${esc(c)}</span><div class="chips">${fs.map(f => `<a class="chip mono" href="#/fn/${f.id}">${esc(f.name || f.kind)}</a>`).join("")}</div></div>`).join("");
  m.innerHTML = `<div class="page"><div class="crumbs"><a href="#/forks">Ethereum's coming changes</a> / what it touches</div>
    <h1>${esc(mc.title)}</h1><p class="lead">${esc(mc.plain).replace(/`([^`]+)`/g, "<code>$1</code>")}</p>
    ${mc.general ? `<h2>True of every contract</h2><div class="card doc">${renderMarkdown(mc.general)}</div>` : ""}
    <h2>In your code</h2>
    <div class="card" style="margin-bottom:12px"><p class="small muted" style="margin-bottom:12px">One square for each entry point that changes state.</p>${reachWall(mc)}</div>
    <div class="card">${mc.general && mc.fns.length ? mc.features.map(k => [k, itself(k)]).filter(([, fs]) => fs.length).map(([k, fs]) => `<p class="small muted" style="margin:0 0 6px">Functions whose own code ${esc(R.featureNames[k])}:</p>${chips(grouped(fs, f => (D.index.contracts[f.contract] || {}).short || f.contract))}`).join("")
      : mc.fns.length ? `<p class="small muted" style="margin-bottom:6px">Functions that do it themselves (${mc.features.filter(k => mc.fns.some(id => (R.features[id] || {})[k] === "own")).map(k => R.featureNames[k]).join("; ")}):</p>${chips(byHome)}` : mc.entries.length ? "" : st("good", OKG, "No function of the project does this.")}
      ${through.length ? `<p class="small muted" style="margin:14px 0 6px">Entry points that reach it through what they run:</p>${chips(through)}` : ""}
      ${logged.length ? `<p class="small muted" style="margin:14px 0 6px">Entry points that only the project's own gas log shows here: the scan found nothing in their code, and a measured call ${mc.log === "refund" ? "got a refund" : "paid for new state"}.</p><div class="chips">${logged.map(F).filter(Boolean).map(f => `<a class="chip mono" href="#/fn/${f.id}">${esc(f.short)}, ${n0((mc.figures || {})[f.id] || 0)} gas measured</a>`).join("")}</div>` : ""}</div>
    ${cost.length ? `<h2>What the calls that reach it cost</h2><p class="lead">Measured under Glamsterdam's rules, one situation for each.</p><div class="card">${stacks(cost.slice(0, 20).map(({ x, g }) => ({ label: x.name, href: `#/gas/${x.id}`, show: n0(g.paid), parts: [["run2", Math.max(0, g.paid - (g.state || 0)), "to run"], ["made2", Math.min(g.paid, g.state || 0), "for new state"]] })), { wide: true })}<div class="legend" style="margin-top:10px"><span><i class="sw run2"></i>running the call</span><span><i class="sw made2"></i>state that stays</span></div></div>` : ""}
    ${["code-load", "deploy"].includes(mc.id) && Object.keys(D.checks.sizes || {}).length ? `<h2>How large each contract is</h2><p class="lead">Of the 65,536 bytes Glamsterdam allows (EIP-7954).</p><div class="card"><div class="limit">${bars(Object.entries(D.checks.sizes).sort((a, b) => b[1].runtime - a[1].runtime).map(([n, s]) => ({ label: n, value: s.runtime, cls: s.runtime > 65536 ? "critical" : s.runtime > 58982 ? "warning" : "entry", show: n0(s.runtime), tip: `${n}: ${n0(s.runtime)} of 65,536 bytes. ${n0(s.stateGas)} state gas to deploy it.` })), { max: 65536, wide: true })}</div></div>` : ""}
    ${hits.length ? `<h2>Audit checks that look for it</h2><div class="card">${hits.map(h => `<div class="item"><div class="head">${h.fn != null ? fnLink(h.fn) : ""}<a href="#/checks/${enc(h.rule)}">${esc(h.rule)} ${esc(ruleOf(h.rule).title)}</a>${hitState(h)}</div></div>`).join("")}</div>` : ""}
    ${pts.length ? `<h2>What the project wrote about it</h2>${pointsBlock(pts)}` : ""}
    <h2>The rules that survive it</h2>
    ${(mc.rules || []).map(n => R.rules[String(n)]).filter(Boolean).map(r => { const own = stands.find(x => x.n === r.n); return `<div class="card doc" style="margin-bottom:10px"><h3 style="margin-top:0">Rule ${r.n}. ${esc(r.title)}</h3>
      ${renderMarkdown(r.rule)}${own && own.answered ? `<div class="why-part"><b>Where the project stands</b><div class="small">${lineOf(own.stands)}</div>${own.test ? `<div class="small muted">${lineOf(own.test)}</div>` : ""}</div>` : ""}<details class="small"><summary class="muted">Why, the smell in the code, and what to do instead</summary>
      <p><b>Why.</b></p>${renderMarkdown(r.why)}<p><b>Smell.</b></p>${renderMarkdown(r.smell)}<p><b>Instead.</b></p>${renderMarkdown(r.instead)}</details>
      <p class="small"><a href="#/ref/${enc(r.ref)}">Open the fork-proof rules</a></p></div>`; }).join("")}
    <h2>The changes behind it</h2>${rowsTable(rows)}</div>`;
}
function pageChange(parts, m) {
  const r = D.roadmap.rows.find(x => x.key === parts.slice(2).join("/"));
  if (!r) return pageForks(["forks"], m);
  const pts = r.eip ? pointsRead().filter(p => p.eips.includes(+r.eip)) : [], same = D.roadmap.rows.filter(x => x !== r && r.eip && x.eip === r.eip);
  m.innerHTML = `<div class="page"><div class="crumbs"><a href="#/forks">Ethereum's coming changes</a> / <a href="#/forks/f/${enc(r.fork)}">${esc(forkTitle(r.fork))}</a> / ${esc(eipName(r) || "a change without a number")}</div>
    <h1>${esc(eipName(r))} ${esc(r.title)}</h1><p class="lead">${firm(r)} ${rowState(r)}</p><div class="card">${rowBody(r)}</div>
    ${pts.length ? `<h2>What the project wrote about it</h2>${pointsBlock(pts)}` : ""}
    ${same.length ? `<h2>The same EIP in other upgrades</h2>${rowsTable(same)}` : ""}</div>`;
}

/* ── every change, with filters ── */
const EVERY = { text: "", fork: "", mech: "", firm: "", state: "", kind: "", risk: "", shown: 60 };
function pageEveryChange(m) {
  const R = D.roadmap, pick = (k, title, xs) => `<label class="small">${title}<select data-every="${k}"><option value="">all</option>${xs.map(([v, t]) => `<option value="${esc(v)}" ${EVERY[k] === v ? "selected" : ""}>${esc(t)}</option>`).join("")}</select></label>`, uniq = k => [...new Set(R.rows.map(r => r[k]).filter(Boolean))];
  m.innerHTML = `<div class="page"><div class="crumbs"><a href="#/forks">Ethereum's coming changes</a> / every change</div><h1>Every change of the registry</h1>
    <p class="lead">${plural(R.rows.length, "row")}, checked ${esc(R.checked)}. A change that two upgrades list stands twice.</p>
    <div class="toolbar every"><label class="filter">${icon("search", 15)}<input type="search" data-every="text" placeholder="An EIP number or a word" value="${esc(EVERY.text)}" aria-label="Search the changes"></label>
      ${pick("fork", "Upgrade", R.forks.filter(f => f.rows.length).map(f => [f.key, f.title]))}${pick("mech", "Touches", R.mechanisms.map(x => [x.id, x.title]))}${pick("firm", "How firm", uniq("firm").sort((a, b) => FIRM[b] - FIRM[a]).map(k => [k, k === "research" ? "research direction" : k]))}
      ${pick("state", "Answer", Object.keys(ROW).map(k => [k, ROW[k][2]]))}${pick("kind", "How a test sees it", uniq("kind").map(k => [k, k[0] + k.slice(1).toLowerCase()]))}${uniq("risk").length ? pick("risk", "Risk", uniq("risk").map(k => [k, RISK[k] || k])) : ""}</div>
    <div id="every"></div></div>`;
  drawEvery();
}
function drawEvery() {
  const words = EVERY.text.toLowerCase().replace(/eip-?\s*/g, "").split(/\s+/).filter(Boolean);
  const rows = D.roadmap.rows.filter(r => (!EVERY.fork || r.fork === EVERY.fork) && (!EVERY.mech || r.mech.includes(EVERY.mech)) && ["firm", "state", "kind", "risk"].every(k => !EVERY[k] || r[k] === EVERY[k]) && (!words.length || (t => words.every(w => t.includes(w)))(`${r.eip} ${r.title} ${r.sees} ${r.test || ""} ${r.limit || ""} ${r.note}`.toLowerCase())))
    .sort((a, b) => (words.length ? (String(b.eip) === words[0]) - (String(a.eip) === words[0]) : 0) || (FIRM[b.firm] || 0) - (FIRM[a.firm] || 0));
  $("#every").innerHTML = `<p class="small muted">${plural(rows.length, "change")}</p>${rowsTable(rows.slice(0, EVERY.shown))}${rows.length > EVERY.shown ? `<div class="toolbar"><button type="button" data-more-every>Show 60 more of ${rows.length}</button></div>` : ""}`;
}
document.addEventListener("input", e => { const k = e.target.dataset && e.target.dataset.every; if (k) { EVERY[k] = e.target.value; EVERY.shown = 60; drawEvery(); } });
document.addEventListener("click", e => { if (e.target.closest("[data-more-every]")) { EVERY.shown += 60; drawEvery(); } });
