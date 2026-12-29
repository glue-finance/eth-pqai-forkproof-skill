/* The page "Documents", and one document as a page. Every name of the code in a document opens the code, a test id its
   test, a guarantee its row; a link from another page opens an exact line. On top of a document stands what it is made of,
   and a table of figures can be drawn as a chart. */
"use strict";

function resolvePath(from, href) {
  const [p] = href.split("#");
  if (!p) return href.length > 1 ? from : null;
  const stack = from.split("/").slice(0, -1);
  for (const part of p.split("/")) { if (part === "..") stack.pop(); else if (part !== "." && part) stack.push(part); }
  return stack.join("/");
}
const headOf = href => { const h = href.split("#")[1]; return h ? `/@${enc(h)}` : ""; };                 // the heading a link names
function refLink(from, href) { const p = resolvePath(from, href); return p && /\.md$/i.test(p) ? `#/ref/${enc(p)}${headOf(href)}` : null; }
function docLink(from, href) {
  const p = resolvePath(from, href);
  if (!p) return null;
  if (/\.md$/i.test(p)) return `#/doc/${enc(p)}${headOf(href)}`;
  const line = /#L(\d+)/.exec(href);
  return D.index.files[p] ? codeHref(p, line ? +line[1] : 1) : null;
}

/* ── the page: its numbers and charts first, and each long table as a list that opens on request (long.js) ── */
const docTable = (head = [], cls = "") => [`<div class="card tablecard"><table${cls ? ` class="${cls}"` : ""}>${head.length ? `<thead><tr>${head.map(h => `<th>${h}</th>`).join("")}</tr></thead>` : ""}<tbody>`, "</tbody></table></div>"];
const guaranteeRow = g => `<tr id="doc-${esc(g.id)}"><td class="mono" style="white-space:nowrap">${markDot(onGuarantee(g))}${esc(g.id)}<br>${placeOf(g.id)}</td><td>${lineOf(g.promise)}${canMark() ? `<details class="small mark-here" data-guarantee="${esc(g.id)}"><summary class="muted">Mark it</summary></details>` : ""}</td>
      <td>${lineOf(g.held)} ${g.red ? st("serious", "!", "red") : ""}</td></tr>`;
const invariantRow = i => `<tr id="doc-${esc(i.id)}"><td class="mono" style="white-space:nowrap">${nameLink(i.id) || esc(i.id)}<br>${placeOf(i.id)}</td><td>${lineOf(i.text)}</td><td class="small">${lineOf(i.campaign)}</td></tr>`;
const openFinding = (f, at) => `<details class="fold" id="doc-${esc(f.id)}" ${at === f.id ? "open" : ""}><summary><span style="flex:1"><b style="font-weight:600">${esc(f.id)}. ${esc(f.title)}</b></span>${st(f.sev === "critical" || f.sev === "high" ? "critical" : f.sev === "medium" ? "serious" : "warning", "!", (f.sev || "no severity") + ", open")}</summary>
      <div class="body doc">${renderMarkdown(f.body, LINKED)}<p>${placeOf(f.id)}</p></div></details>`;
const keptFinding = f => { const c = D.docs.findings.closed.find(x => x.id === f.id) || f, sev = String(f.sev || f.severity || "").toLowerCase(), title = f.title || c.holds || ""; return `<tr id="doc-${esc(f.id)}"><td class="mono" style="white-space:nowrap">${esc(f.id)}<br>${placeOf(f.id)}</td><td>${lineOf(title)}</td><td>${st(sev === "critical" || sev === "high" ? "critical" : sev === "medium" ? "serious" : "warning", "!", sev || "no severity")}</td><td>${lineOf([f.state || "", c.holds && c.holds !== title ? c.holds : ""].filter(Boolean).join(". "))}</td></tr>`; };
const closedFinding = f => `<tr id="doc-${esc(f.id)}"><td class="mono" style="white-space:nowrap">${esc(f.id)}<br>${placeOf(f.id)}</td><td>${esc(f.state)}</td><td>${lineOf(f.holds)}</td></tr>`;
const limitRow = l => `<div class="item"><div class="head"><span class="title">${ticked(l.title)}</span>${placeOf(`limit:${D.docs.limits.indexOf(l)}`)}</div><p class="small" style="margin:4px 0 0">${lineOf(l.text)}</p></div>`;
const docRow = x => `<tr><td style="width:300px"><a class="mono" href="#/doc/${enc(x.path)}">${esc(x.group === "audit" || x.group === "." ? x.path : x.path.split("/").pop())}</a></td><td>${esc(x.purpose || x.title)}</td><td class="num small muted">${x.lines.toLocaleString("en-US")} lines</td></tr>`;
const refRow = x => `<tr><td style="width:340px"><a href="#/ref/${enc(x.path)}">${esc(x.title)}</a></td><td class="small">${esc(x.purpose)}</td></tr>`;

/* how many tests hold each guarantee: a column each, or, where the columns would leave the page, a square each by that number */
function guaranteePicture(gs) {
  if (gs.length <= 24) return guaranteeBars();
  const held = g => (g.tests || []).length, steps = [[0, 0, "No test named"], [1, 1, "One test"], [2, 3, "2 or 3 tests"], [4, 9, "4 to 9 tests"], [10, Infinity, "10 tests or more"]];
  return wall(steps.map(([a, b, label]) => { const xs = gs.filter(g => held(g) >= a && held(g) <= b); return { label, n: xs.length, cells: xs.map(g => cell(g.red ? "serious" : a ? "held" : "none", `${g.id}. ${g.promise.length > 160 ? `${g.promise.slice(0, 160)}...` : g.promise} ${held(g) ? `Held by ${plural(held(g), "test")}` : "No test named"}${g.red ? ", red today" : ""}.`, `#/docs/${enc(g.id)}`)), show: xs.length }; }).filter(r => r.n))
    + '<p class="small muted map-how">One square is one guarantee. Click it to read the promise.</p>';
}

function pageDocs(parts, m) {
  const d = D.docs, open = d.findings.open, kept = keptFindings(D), nameless = d.findings.unread || [], at = parts[1] || "", inv = d.invariants || [];
  const ledger = d.expected.find(e => e.path === docName("findings")), audited = ledger && ledger.exists && !ledger.placeholders;
  const folder = x => (x.group === "audit" ? "The audit documents" : x.group === "." ? "In the project's folder" : `${x.group}/`);
  const files = grouped(d.docs, folder).sort((a, b) => (b[0] === "The audit documents") - (a[0] === "The audit documents") || a[0].localeCompare(b[0])).flatMap(g => g[1]);
  const refs = d.refs.flatMap(g => g.files.map(x => ({ ...x, of: g.title }))), what = new Map(d.refs.map(g => [g.title, g.what]));
  // a link to one row, or to one of the lists, opens the list where it stands
  if (at === "guarantees" || at === "invariants" || at === "limits") longAt(at);
  else if (at) for (const id of ["guarantees", "invariants", "findings-open", "findings-kept", "findings-closed"]) longAt(id, at);
  m.innerHTML = `<div class="page">
    ${sectionTitle("docs", "Documents")}
    <p class="lead">The project's own audit documents, read live, and the skill's reference library. A name a document gives (a function, a test id) is looked up in the code: one that no longer exists is reported here.</p>
    ${numbers([{ n: d.guarantees.length, label: d.guarantees.length === 1 ? "guarantee" : "guarantees", href: "#/docs/guarantees", tone: "checks" }, inv.length && { n: inv.length, label: inv.length === 1 ? "invariant" : "invariants", href: "#/docs/invariants", tone: "checks" },
      { n: open.length || (audited && !nameless.length) ? open.length : "\u2013", label: nameless.length && !open.length ? "findings: not known whether one is open" : audited || open.length ? (open.length === 1 ? "open finding" : "open findings") : "findings: no audit recorded yet", href: "#/docs/findings", tone: open.length ? "fail" : "", tip: audited ? "" : "Nobody has recorded an audit yet: an empty list says nothing about the code." },
      kept.length && { n: kept.length, label: kept.length === 1 ? "accepted finding, still in the code" : "accepted findings, still in the code", href: "#/docs/findings", tone: "fail" },
      { n: d.limits.length, label: "trust assumptions and known limits", href: d.limits.length ? "#/docs/limits" : null }, { n: d.why.length, label: d.why.length === 1 ? "reason for the design" : "reasons for the design", href: "#/why", tone: "why" },
      { n: d.docs.length, label: d.docs.length === 1 ? "document in the project" : "documents in the project", href: "#/docs/project" }, { n: refs.length, label: "documents in the reference library", href: "#/docs/library" }])}
    ${d.outOfStep.length ? `<div class="notice bad"><b>Out of step with the code:</b><ul style="margin:4px 0 0;padding-left:18px">${d.outOfStep.slice(0, 30).map(o => `<li>${lineOf(o)}</li>`).join("")}</ul>${d.outOfStep.length > 30 ? `<p class="small" style="margin:6px 0 0">and ${d.outOfStep.length - 30} more: <span class="mono">python3 scripts/check_docs.py .</span> prints them all.</p>` : ""}</div>` : ""}
    ${d.unlisted.length ? `<div class="notice">${esc(plural(d.unlisted.length, "entry point"))} that ${d.unlisted.length === 1 ? "changes" : "change"} state ${d.unlisted.length === 1 ? "has" : "have"} no row in section 3 of ${esc(docName("security"))}: ${d.unlisted.map(x => nameLink(x) || `<code>${esc(x)}</code>`).join(", ")}</div>` : ""}
    <h2>The audit documents</h2>
    <div style="margin-bottom:12px">${docCards()}</div>
    <div class="grid g2 charts">${chartCard("How many tests hold each guarantee", "A guarantee is a promise in one sentence that a test can prove false", guaranteePicture(d.guarantees))}
      ${chartCard("Findings, by severity", audited ? `Read from ${esc(docName("findings"))}` : "Nobody has recorded an audit yet: an empty list says nothing about the code", findingBars())}</div>
    <h2 id="doc-guarantees">Guarantees</h2>
    ${d.guarantees.length ? longList({ id: "guarantees", rows: d.guarantees, row: guaranteeRow, noun: ["guarantee", "guarantees"], text: g => `${g.id} ${g.promise} ${g.held}`, key: g => g.id, wrap: docTable(["Id", "The promise", "Held by"], "promises"), step: 25 }) : '<div class="card"><p class="muted" style="margin:0">None written yet. A guarantee is a promise in one sentence that a test can prove false.</p></div>'}
    ${inv.length ? `<h2 id="doc-invariants">Invariants</h2><p class="lead">What is true after every call, whoever made it. A campaign calls the contracts at random and checks each one after every call.</p>${longList({ id: "invariants", rows: inv, row: invariantRow, noun: ["invariant", "invariants"], text: i => `${i.id} ${i.text} ${i.campaign}`, key: i => i.id, wrap: docTable(["Id", "What stays true", "The campaign"], "promises"), step: 25 })}` : ""}
    <h2 id="doc-findings">Findings</h2>
    ${open.length ? longList({ id: "findings-open", rows: open, row: f => openFinding(f, at), noun: ["open finding", "open findings"], text: f => `${f.id} ${f.title} ${f.sev || ""} ${f.body}`, key: f => f.id, wrap: ['<div class="card">', "</div>"], first: 12 }) : nameless.length ? "" : `<div class="card">${audited ? st("good", OKG, "No finding is open.") : st("quiet", "-", "None written, and nobody has recorded an audit yet: an empty list says nothing about the code.")}</div>`}
    ${nameless.length ? `<div class="card">${open.length ? "" : st("quiet", "-", "Not known whether a finding is open.")}<p style="margin:${open.length ? 0 : 8}px 0 4px">${plural(nameless.length, "entry", "entries")} under "Open" in the ledger ${nameless.length === 1 ? "has" : "have"} no id of a finding, so ${nameless.length === 1 ? "it was" : "they were"} not read as one:</p><ul class="small" style="margin:0;padding-left:18px">${nameless.map(x => `<li>${ticked(x.title)}, line ${esc(x.line)}</li>`).join("")}</ul></div>` : ""}
    ${kept.length ? `<h3>Accepted, and still in the code</h3><p class="lead">What each of these describes is in the code today. The builder decided to keep it.</p>${longList({ id: "findings-kept", rows: kept, row: keptFinding, noun: ["accepted finding", "accepted findings"], text: f => `${f.id} ${f.title || ""} ${f.state || ""}`, key: f => f.id, wrap: docTable(["Accepted", "What was found", "How severe", "What the ledger says"]), step: 50 })}` : ""}
    ${longList({ id: "findings-closed", rows: endedFindings(D), row: closedFinding, noun: ["closed finding", "closed findings"], text: f => `${f.id} ${f.state} ${f.holds}`, key: f => f.id, wrap: docTable(["Closed", "State", "What holds today"]), step: 50 })}
    ${d.limits.length ? `<h2 id="doc-limits">Trust assumptions and known limits</h2><p class="lead">What the design accepts, and who is trusted with what. A behaviour written here is not a finding.</p>${longList({ id: "limits", rows: d.limits, row: limitRow, noun: ["limit", "limits"], find: "Find an assumption or a limit", text: l => `${l.title} ${l.text}`, wrap: ['<div class="card">', "</div>"], step: 50 })}` : ""}
    <h2>Why it is built this way</h2>
    <div class="card">${d.why.length ? `<a href="#/why">${plural(d.why.length, "reason")}, each with what goes wrong without it</a>` : `<span class="muted">No reason is written yet in ${esc(docName("why"))}.</span>`}</div>
    <h2 id="doc-project">Every document of the project</h2>
    ${longList({ id: "project-docs", rows: files, row: docRow, noun: ["document", "documents"], text: x => `${x.path} ${x.title} ${x.purpose}`, wrap: docTable(), by: folder, head: (name, xs) => `${plural(xs.reduce((n, x) => n + x.lines, 0), "line")}` }) || '<div class="card"><span class="muted">No Markdown file in the project.</span></div>'}
    <h2 id="doc-library">The reference library</h2>
    <p class="lead">What the skill knows, by subject. These files ship with the skill; they are the same ones an agent reads.</p>
    ${longList({ id: "library", rows: refs, row: refRow, noun: ["document", "documents"], text: x => `${x.title} ${x.purpose} ${x.of}`, wrap: docTable(), by: x => x.of, head: name => esc(what.get(name)) })}
  </div>`;
  if (at) requestAnimationFrame(() => { const row = document.getElementById(`doc-${at}`); if (row) { row.scrollIntoView({ block: row.tagName === "TR" ? "center" : "start" }); if (row.tagName !== "H2") row.classList.add("found"); } });
}
document.addEventListener("toggle", e => {                      // the marks of a guarantee open where it stands
  const d = e.target, g = d.dataset && d.dataset.guarantee && d.open && D.docs.guarantees.find(x => x.id === d.dataset.guarantee);
  if (g && !$("[data-mark]", d)) d.insertAdjacentHTML("beforeend", markBar(onGuarantee(g)));
}, true);

/* ── one document ── */
async function pageReader(parts, m) {
  const isRef = parts[0] === "ref", rest = parts.slice(1), spot = rest.length > 1 && /^(\d+|@.+)$/.test(rest[rest.length - 1]) ? rest.pop() : "";
  const path = rest.join("/"), mine = location.hash;
  if (!$("article.doc", m) || $("article.doc", m).dataset.path !== path) m.innerHTML = `<div class="page"><p class="muted">Reading ${esc(path)}...</p></div>`;
  const r = await getJSON(isRef ? `/api/ref?path=${enc(path)}` : `/api/doc?path=${enc(path)}${whose()}`);
  if (location.hash !== mine) return;
  if (!r.ok) { m.innerHTML = `<div class="page"><div class="crumbs"><a href="#/docs">Documents</a></div><p><span class="mono">${esc(path)}</span> cannot be shown here: ${esc(asSentence(r.error || "the app did not say why"))}</p></div>`; return; }
  const html = renderMarkdown(r.text, { link: h => (isRef ? refLink(path, h) : docLink(path, h)), ...(isRef ? {} : LINKED), lines: true });
  m.innerHTML = `<div class="page"><div class="crumbs"><a href="#/docs">Documents</a> / ${isRef ? "the skill's reference library" : "the project"} / <span class="mono">${esc(path)}</span>${r.from ? `<span class="muted">, ${esc(r.from)}</span>` : ""}</div>${r.changed ? '<div class="notice"><b>This document changed since the review was made.</b> A link from another page may open the wrong line, and what the other pages say of it may be older.</div>' : r.newer ? '<div class="notice">This is the document the review was made from. The repository has a newer one.</div>' : ""}<div class="reading"><div>${docGlance(r.text, isRef)}<article class="doc card" data-path="${esc(path)}">${html}</article></div><nav class="toc" aria-label="On this page"></nav></div></div>`;
  const article = $("article.doc", m);
  article.querySelectorAll("table").forEach(offerChart);
  docContents(m);
  if (!spot) return;
  const to = spot[0] === "@" ? document.getElementById(slug(spot.slice(1))) || [...article.querySelectorAll("h1, h2, h3, h4")].find(h => h.id.replace(/-+/g, "-") === spot.slice(1).replace(/-+/g, "-"))
    : [...article.querySelectorAll("[data-l]")].filter(x => +x.dataset.l <= +spot).pop();
  if (to) { to.scrollIntoView({ block: spot[0] === "@" ? "start" : "center" }); to.classList.add("found"); }
}
function docContents(m) {
  const heads = [...m.querySelectorAll("article.doc h2, article.doc h3")], toc = $(".toc", m);
  if (heads.length < 3) return toc.remove();
  toc.innerHTML = `<b>On this page</b>${heads.map((h, i) => `<button class="${h.tagName === "H3" ? "sub" : ""}" data-i="${i}">${esc(h.textContent)}</button>`).join("")}`;
  const names = [...toc.querySelectorAll("button")];
  toc.addEventListener("click", e => { const b = e.target.closest("button"); if (b) heads[+b.dataset.i].scrollIntoView(); });
  let was = -1;
  const mark = () => {
    if (!toc.isConnected) return main().removeEventListener("scroll", mark);
    const top = main().getBoundingClientRect().top + 90;
    let lo = 0, hi = heads.length - 1;
    while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (heads[mid].getBoundingClientRect().top < top) lo = mid; else hi = mid - 1; }
    if (lo === was) return;
    if (names[was]) names[was].classList.remove("on");
    const b = names[was = lo];
    b.classList.add("on");
    if (b.offsetTop < toc.scrollTop || b.offsetTop > toc.scrollTop + toc.clientHeight - 40) toc.scrollTop = b.offsetTop - 80;
  };
  main().addEventListener("scroll", mark, { passive: true }); mark();
}

/* ── what a document is made of ── */
const TELLS = /^(outcome|state|status|verdict|level|kind|severity|result|answer)$/i;
const bareText = s => s.replace(/[`*]/g, "").replace(/\[([^\]]+)\]\([^)]*\)/g, "$1").trim();
function docGlance(text, isRef) {
  const lines = text.split("\n"), parts = [], tables = new Map();
  let fence = false, words = 0;
  lines.forEach((l, i) => {
    if (/^\s*(```|~~~)/.test(l)) fence = !fence;
    if (fence) return;
    words += (l.match(/[A-Za-z]{2,}/g) || []).length;
    if (/^## /.test(l)) parts.push({ name: bareText(l.slice(3)), line: i + 1 });
    if (/^\s*\|/.test(l) && /^\s*\|?\s*:?-{2,}/.test(lines[i + 1] || "")) {                  // a table: its rows counted by the column that says how each one stands
      const cells = x => x.trim().replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map(c => bareText(c)), head = cells(l), col = head.findIndex(h => TELLS.test(h)), rows = [];
      for (let k = i + 2; k < lines.length && /^\s*\|/.test(lines[k]); k++) rows.push(cells(lines[k]));
      const key = head.join("|"), had = tables.get(key) || tables.set(key, { head, col, n: 0, by: new Map() }).get(key);
      had.n += rows.length;
      if (col >= 0) for (const r of rows) { const v = (r[col] || "").replace(/[.:,(].*$/s, "").trim().slice(0, 40) || "nothing written"; had.by.set(v, (had.by.get(v) || 0) + 1); }
    }
  });
  if (lines.length < 40) return "";
  parts.forEach((p, i) => { p.size = (parts[i + 1] ? parts[i + 1].line : lines.length + 1) - p.line; });
  const counts = isRef ? [] : [...book().contracts.values()].filter(c => c.where === "src" && /^\w{3,}/.test(c.short)).map(c => ({ c, n: (text.match(new RegExp(`(?<![\\w/])${c.short.replace(/\$/g, "\\$")}(?!\\w)`, "g")) || []).length })).filter(x => x.n > 1).sort((a, b) => b.n - a.n).slice(0, 6);
  const told = [...tables.values()].filter(t => t.col >= 0 && t.n >= 4 && t.by.size > 1 && t.by.size <= 12).slice(0, 2), rows = [...tables.values()].reduce((n, t) => n + t.n, 0);
  const cards = [
    parts.length > 2 ? `<div><b>Its longest sections, in lines</b>${bars([...parts].sort((a, b) => b.size - a.size).slice(0, 6).map(p => ({ label: p.name, value: p.size, cls: "entry", href: `#`, html: `<span data-to="${p.line}">${esc(p.name)}</span>` })), { plain: true })}</div>` : "",
    counts.length > 1 ? `<div><b>Contracts it names most</b>${bars(counts.map(({ c, n }) => ({ label: c.short, value: n, cls: "pink", href: codeHref(c.file, c.line) })))}</div>` : "",
    ...told.map(t => `<div><b>${plural(t.n, "row")} by ${esc(t.head[t.col].toLowerCase())}</b>${bars([...t.by].sort((a, b) => b[1] - a[1]).map(([v, n]) => ({ label: v, value: n, cls: "view" })), { plain: true })}</div>`),
  ].filter(Boolean);
  return `<details class="card doc-glance" ${lines.length > 80 ? "open" : ""}><summary><b>At a glance</b><span class="small muted">${plural(lines.length, "line")}, ${plural(parts.length, "section")}${rows ? `, ${plural(rows, "row")} in ${plural(tables.size, "table")}` : ""}, about ${plural(Math.max(1, Math.round(words / 230)), "minute")} to read</span></summary>${cards.length ? `<div class="glances">${cards.join("")}</div>` : ""}</details>`;
}
document.addEventListener("click", e => {                        // a section of the glance card: scroll to it
  const to = e.target.closest(".doc-glance a[href='#']");
  if (!to) return;
  e.preventDefault();
  $(`article.doc [data-l="${$("[data-to]", to).dataset.to}"]`)?.scrollIntoView();
});

/* ── a table of figures as a chart ── */
const figureOf = s => { const m = /^[~<>≤≥+]?\s*(-?\d[\d,]*(?:\.\d+)?)\s*(%|gas|bytes|b|kb|s|ms|x|lines?)?$/i.exec(s.replace(/[`*]/g, "").trim()); return m ? +m[1].replace(/,/g, "") : null; };
function figureColumns(table) {
  const head = [...table.tHead.rows[0].cells].map(c => c.textContent.trim()), rows = [...table.tBodies[0].rows].map(r => [...r.cells].map(c => c.textContent.trim()));
  return { head, rows, cols: head.map((_, i) => i).filter(i => i && (() => { const xs = rows.map(r => r[i] || "").filter(Boolean), n = xs.filter(x => figureOf(x) != null).length; return n >= 3 && n >= .7 * xs.length; })()) };
}
function offerChart(table) {
  if (!table.tHead || !table.tBodies[0] || table.tBodies[0].rows.length < 3) return;
  const { cols } = figureColumns(table);
  if (cols.length) table.insertAdjacentHTML("afterend", `<div class="table-chart"><button type="button" class="btn" data-draw>${icon("overview", 13)} Draw it as a chart</button></div>`);
}
function drawTable(box, col, sorted) {
  const { head, rows, cols } = figureColumns(box.previousElementSibling), most = i => Math.max(...rows.map(r => figureOf(r[i] || "") || 0)), c = col == null ? cols.reduce((a, b) => (most(b) > most(a) ? b : a)) : col;
  let xs = rows.map(r => ({ label: r.slice(0, Math.min(2, cols[0])).join(" "), value: figureOf(r[c] || ""), show: r[c] })).filter(x => x.value != null && x.value >= 0);
  if (sorted) xs = xs.slice().sort((a, b) => b.value - a.value);
  box.innerHTML = `<div class="toolbar"><label class="small">Column <select data-col>${cols.map(i => `<option value="${i}" ${i === c ? "selected" : ""}>${esc(head[i])}</option>`).join("")}</select></label><label class="small">Order <select data-order><option value="">of the table</option><option value="1" ${sorted ? "selected" : ""}>largest first</option></select></label><button type="button" class="btn" data-undraw>Close the chart</button></div>
    ${bars(xs.slice(0, 60).map(x => ({ ...x, cls: "entry", tip: `${x.label}: ${x.show}` })), { plain: true, wide: true })}${xs.length > 60 ? `<p class="small muted">The first 60 of ${xs.length} rows.</p>` : ""}`;
}
document.addEventListener("click", e => {
  const box = e.target.closest(".table-chart");
  if (box && e.target.closest("[data-draw]")) drawTable(box, null, false);
  if (box && e.target.closest("[data-undraw]")) box.innerHTML = `<button type="button" class="btn" data-draw>${icon("overview", 13)} Draw it as a chart</button>`;
});
document.addEventListener("change", e => { const box = e.target.closest(".table-chart"); if (box) drawTable(box, +$("[data-col]", box).value, !!$("[data-order]", box).value); });
