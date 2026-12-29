/* The search: one box in the header, and its page. The names (contracts, functions, declarations, tests, reasons,
   guarantees, findings, coming changes, checks, documents) are found here, in what the page already holds. The text of the
   files is asked from the app's own server (server/find.py), so a published copy finds names only. */
"use strict";
Object.assign(ICONS_MORE, { search: "M10.5 18a7.5 7.5 0 1 0 0-15 7.5 7.5 0 0 0 0 15ZM16 16l5 5", menu: "M4 6h16M4 12h16M4 18h16", grow: "M9 3H3v6M15 3h6v6M9 21H3v-6M15 21h6v-6" });
ICONS_MORE.find = ICONS_MORE.search;

const FOUND = new WeakMap();
const FIND = { n: 0, at: -1 };
const KINDS = [["contract", "Contracts", "cube"], ["function", "Functions", "code"], ["name", "Names the contracts declare", "note"], ["reason", "Reasons", "why"], ["guarantee", "Guarantees", "shield"], ["finding", "Findings", "alert"],
  ["test", "Tests", "tests"], ["change", "Ethereum's coming changes", "forks"], ["check", "Audit checks", "checks"], ["doc", "Documents", "docs"]];
function names() {                                                // every name once: {kind, name, sub, href, low, more}
  if (FOUND.has(D)) return FOUND.get(D);
  const out = [], ix = D.index, add = (kind, name, sub, href, more) => out.push({ kind, name, sub, href, low: name.toLowerCase(), more: `${sub || ""} ${more || ""}`.toLowerCase() });
  for (const c of Object.values(ix.contracts)) if (c.where !== "lib" && !c.name.startsWith("(")) add("contract", c.name, `${c.kind}${c.where === "test" ? " of the tests" : ""}, ${c.file}${(c.natspec || {}).notice ? `. ${c.natspec.notice.replace(/`/g, "")}` : ""}`, codeHref(c.file, c.line));
  for (const f of Object.values(ix.functions)) if (f.where === "src" && f.name) add("function", f.short, (f.natspec.notice || f.file).replace(/`/g, ""), `#/fn/${f.id}`, `${f.key} ${f.selector ? "0x" + f.selector : ""}`);
  for (const d of Object.values(ix.decls)) if (ix.files[d.file] && ix.files[d.file].where === "src" && !["function", "modifier", "contract"].includes(d.kind)) add("name", d.name, `${d.kind === "state" ? "state variable" : d.kind} of ${d.contract.replace(/^\((.*)\)$/, "$1")}`, codeHref(d.file, d.line));
  for (const t of ix.tests) add("test", t.name, `${t.id ? t.id + ", " : ""}${t.file}`, testHref(t), t.notice);
  for (const t of scriptedOf(D).tests) add("test", titleOf(t), `${t.lang}, ${t.file}:${t.line}`, scriptedHref(t.file), t.says);
  for (const w of D.docs.why) add("reason", `${w.id}. ${w.title}`, "", `#/why/${enc(w.id)}`, w.text);
  for (const g of [...D.docs.guarantees, ...(D.docs.invariants || [])]) add("guarantee", `${g.id}. ${g.promise || g.text}`, "", `#/docs/${enc(g.id)}`);
  for (const f of [...D.docs.findings.open, ...D.docs.findings.closed]) add("finding", `${f.id}. ${f.title || ""}`, f.state || "", `#/docs/${enc(f.id)}`);
  for (const r of D.roadmap.rows) add("change", `${eipName(r)} ${r.title}`.trim(), forkTitle(r.fork), `#/forks/r/${enc(r.key)}`, r.sees);
  for (const r of D.checks.rules) add("check", `${r.id} ${r.title}`, "", D.checks.perRule[r.id] ? `#/checks/${enc(r.id)}` : `#/ref/${enc(r.ref)}`);
  for (const d of D.docs.docs) add("doc", d.title || d.path, d.path, `#/doc/${enc(d.path)}`, d.purpose);
  FOUND.set(D, out);
  return out;
}
function findNames(q) {
  const words = q.toLowerCase().split(/\s+/).filter(Boolean), order = Object.fromEntries(KINDS.map((k, i) => [k[0], i])), out = [];
  if (!words.length) return out;
  const whole = words.join(" ");
  for (const x of names()) {
    let bad = 0;
    for (const w of words) { const at = x.low.indexOf(w); if (at < 0 && !x.more.includes(w)) { bad = -1; break; } bad += at < 0 ? 3 : at === 0 || /[^a-z0-9]/.test(x.low[at - 1]) ? 0 : 1; }
    if (bad < 0) continue;
    const last = x.low.split(".").pop();
    out.push([x.low === whole || last === whole ? -2 : last.startsWith(whole) ? -1 : bad, order[x.kind], x.name.length, x]);
  }
  return out.sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2]).map(x => x[3]);
}
const lit = (text, q) => { const words = q.split(/\s+/).filter(Boolean).map(w => esc(w).replace(/[.*+?^${}()|[\]\\]/g, "\\$&")); return words.length ? esc(text).replace(new RegExp(`(${words.join("|")})(?![^&]*;)`, "gi"), "<mark>$1</mark>") : esc(text); };
const foundRow = (x, q) => `<a class="found-row" href="${esc(x.href)}">${icon(KINDS.find(k => k[0] === x.kind)[2], 15)}<span class="${["function", "contract", "name", "test"].includes(x.kind) ? "mono" : ""}">${lit(x.name.length > 150 ? x.name.slice(0, 149) + "\u2026" : x.name, q)}</span><small>${lit((x.sub || "").slice(0, 130), q)}</small></a>`;

/* ── the box ── */
function drawFind() {
  const box = $("#find-in"), at = $("#find-out"), q = box.value.trim(), xs = D && D.ok && !D.sample && q.length > 1 ? findNames(q) : [];
  FIND.at = -1;
  at.hidden = q.length < 2 || document.activeElement !== box;
  if (at.hidden) return;
  at.innerHTML = `${xs.slice(0, 9).map(x => foundRow(x, q)).join("") || `<p class="small muted">No name has these words.</p>`}<a class="found-all" href="#/find/${enc(q)}">${xs.length > 9 ? `All ${n0(xs.length)} names${LIVE && !D.of ? ", and the text of the files" : ""}` : LIVE && !D.of ? "Look in the text of the files too" : "Open the page of the search"}<kbd>Enter</kbd></a>`;
}
/* ── the page ── */
function pageFind(parts, m) {
  const q = parts.slice(1).join("/"), xs = q ? findNames(q) : [], by = grouped(xs, x => x.kind).sort((a, b) => KINDS.findIndex(k => k[0] === a[0]) - KINDS.findIndex(k => k[0] === b[0]));
  m.innerHTML = `<div class="page">${sectionTitle("find", "Search")}
    <form class="find-page" data-find-page><label class="filter">${icon("search", 16)}<input type="search" value="${esc(q)}" placeholder="A name, an id, an EIP number or a word" aria-label="Search"></label><button class="btn">Search</button></form>
    ${q ? by.map(([k, list]) => `<section class="found-kind"><h2>${KINDS.find(x => x[0] === k)[1]} <small class="muted">${n0(list.length)}</small></h2><div class="card">${list.slice(0, 12).map(x => foundRow(x, q)).join("")}${list.length > 12 ? `<details class="small"><summary>${n0(Math.min(list.length, 300) - 12)} more${list.length > 300 ? `, of ${n0(list.length)}: write one more word` : ""}</summary>${list.slice(12, 300).map(x => foundRow(x, q)).join("")}</details>` : ""}</div></section>`).join("") || `<p class="lead">No name has these words.</p>` : `<p class="lead">It finds contracts, functions, errors, events, state variables, tests, reasons, guarantees, findings, Ethereum's changes, checks and documents by name${LIVE && !D.of ? ", and any words in the text of the code and the documents" : ""}. Press <kbd>/</kbd> on any page to start.</p>`}
    ${q ? `<h2>In the text of the files</h2><div id="find-text">${LIVE && !D.of ? '<p class="muted small">Reading the files\u2026</p>' : `<div class="card"><span class="muted">${D.of ? "The text of another project's files is not searched, only its names." : "A published copy searches names only. The app on a computer that has the project searches the text too."}</span></div>`}</div>` : ""}</div>`;
  if (q && LIVE && !D.of) findText(q);
}
async function findText(q) {
  const mine = ++FIND.n;
  let r;
  try { r = await getJSON(`/api/find?q=${enc(q)}`); } catch (e) { r = { ok: false }; }
  const at = $("#find-text");
  if (!at || mine !== FIND.n) return;
  if (!r.ok) { at.innerHTML = `<div class="notice bad">The app did not answer: ${esc(r.error || "it may have been closed")}</div>`; return; }
  const what = { src: "a contract", doc: "a document", test: "a test" };
  at.innerHTML = r.files.length ? `<p class="small muted">${plural(r.total, "line")} in ${plural(r.files.length, "file")} ${r.total === 1 ? "has" : "have"} \u201c${esc(r.q)}\u201d. ${/[A-Z]/.test(r.q) ? "A capital letter was typed, so only this spelling counts." : "Small and capital letters count as the same."}</p>${r.files.filter(f => f.hits.length).map(f => `<details class="card found-file" ${f.kind === "test" && r.files.length > 8 ? "" : "open"}><summary><b class="mono">${esc(f.path)}</b> <span class="small muted">${what[f.kind]}, ${plural(f.total, "line")}</span></summary>${f.hits.map(([n, t]) => `<a class="found-line" href="${f.kind === "doc" ? `#/doc/${enc(f.path)}/${n}` : codeHref(f.path, n)}"><i>${n}</i><code>${lit(t, r.q)}</code></a>`).join("")}${f.total > f.hits.length ? `<p class="small muted">${plural(f.total - f.hits.length, "more line")} in this file.</p>` : ""}</details>`).join("")}` : `<div class="card"><span class="muted">No line of the contracts, the tests or the documents has these words side by side.</span></div>`;
}
document.addEventListener("input", e => { if (e.target.id === "find-in") drawFind(); });
document.addEventListener("focusin", e => { if (e.target.id === "find-in") drawFind(); else if (!e.target.closest("#find")) $("#find-out").hidden = true; });
document.addEventListener("click", e => { if (!e.target.closest("#find") || e.target.closest("#find-out a")) $("#find-out").hidden = true; });
document.addEventListener("submit", e => {
  const page = e.target.closest("[data-find-page]"), box = e.target.id === "find";
  if (!page && !box) return;
  e.preventDefault();
  const picked = box && FIND.at >= 0 && $("#find-out").querySelectorAll("a")[FIND.at], q = $("input", e.target).value.trim();
  if (picked) location.hash = picked.getAttribute("href"); else if (q) location.hash = `#/find/${enc(q)}`;
  if (box) { $("#find-in").blur(); $("#find-out").hidden = true; }
});
document.addEventListener("keydown", e => {
  if (e.key === "/" && !e.metaKey && !e.ctrlKey && !e.altKey && !/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) && !$("#window").open) { e.preventDefault(); const box = $("#find-in"); if (box.offsetParent) { box.focus(); box.select(); } else location.hash = "#/find"; return; }
  if (e.target.id !== "find-in") return;
  if (e.key === "Escape") { e.stopPropagation(); e.target.blur(); $("#find-out").hidden = true; return; }
  if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
  e.preventDefault();
  const as = [...$("#find-out").querySelectorAll("a")];
  FIND.at = Math.max(-1, Math.min(as.length - 1, FIND.at + (e.key === "ArrowDown" ? 1 : -1)));
  as.forEach((a, i) => a.classList.toggle("on", i === FIND.at));
});
