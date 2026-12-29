/* The code reader. One file at a time, exactly as it is on disk. The description beside it follows the scroll: it is
   always about the function at the top of the screen. A click on a function, a name or a line shows that one instead,
   until the reader follows the scroll again. Everything shown comes from the compiler's reading of the project. What the
   description says is in pane.js. */
"use strict";

const RD = { data: null, path: "", fns: [], rows: [], cur: undefined, pane: null, follow: true, quiet: 0 };
const startOf = f => Math.min(f.docLine || f.line, f.line);
const reading = () => !!$("#reader") && RD.data === D;

/* ── the file ── */
async function getFile(path) {
  if (FILES[path]) return FILES[path];
  const f = await getJSON(`/api/file?path=${enc(path)}${whose()}`);
  if (f.text == null) return (FILES[path] = { text: "", sha256: "", ok: false, error: f.error || "cannot be read" });
  let ok = null;
  if ("changed" in f) ok = f.checked ? !f.changed : null;               // read from a repository: whoever read it compared it with the file the review was made from
  else try {
    const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(f.text));
    ok = [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, "0")).join("") === f.sha256;
  } catch (e) { ok = null; }
  return (FILES[path] = Object.assign(f, { ok }));
}
function fnAt(path, line) {
  let best = null;
  for (const f of book().files.get(path) || []) {
    if (line >= startOf(f) && line <= f.endLine && (!best || f.line >= best.line)) best = f;
  }
  return best;
}
/* the words beside a file: what it is, and where it was read. A published review and an imported one say what they were made from */
function proofOf(f) {
  if (f.changed) return st("warning", "!", "it changed since the review was made, so the lines may be off");
  if (f.ok == null) return st("quiet", "-", "hash not checked in this browser");
  if (!f.ok) return st("critical", "!", "the text does not match its hash");
  return st("good", OKG, LIVE && !D.of ? "the text below is the file on disk" : "the text below is the file the review was made from") + (f.newer ? st("warning", "?", "the repository has a newer one") : "");
}
const readWhere = f => f.from || (f.committed === true ? "the same as the last commit" : f.committed === false ? "changed since the last commit" : "not in a git commit");
const asSentence = s => `${s.replace(/\.$/, "")}.`;
const linesOf = f => (f.changed ? [] : f.text.split("\n"));               // what the description reads beside a line: nothing, when the lines may be others
const declAt = (path, line) => Object.values(D.index.decls).find(d => d.file === path && d.line === line);

/* what a function is, in one word, and the colour it has in the list, the bar and the strip beside the code */
function role(f) {
  if (f.where === "test") return /^(test|invariant|check|prove)/.test(f.name || "") ? ["entry", "a test"] : ["inner", "a helper of the tests"];
  if (f.kind === "constructor") return ["inner", "runs once, at the creation"];
  if (f.kind === "modifier") return ["inner", "a check other functions use"];
  if (!f.entry) return ["inner", "called by the contract itself"];
  return f.mutating ? ["entry", "changes state"] : ["view", "reads only"];
}

async function pageCode(parts, m) {
  const ix = D.index;
  let path, line = 0, fn = null;
  if (parts[0] === "fn") {
    fn = F(parts[1]);
    if (fn) path = fn.file;
  } else { path = parts[1]; line = +parts[2] || 0; }
  const files = Object.keys(ix.files).sort((a, b) => (ix.files[a].where === ix.files[b].where ? a.localeCompare(b) : ix.files[a].where === "src" ? -1 : 1));
  if (!path || !ix.files[path]) {
    // the first page of the reader: the file that holds the most entry points
    const weight = p => Object.values(ix.contracts).filter(c => c.file === p && c.where === "src").reduce((n, c) => n + c.functions.map(F).filter(f => f && f.entry).length, 0);
    path = files.reduce((best, p) => (weight(p) > weight(best) ? p : best), files[0]);
    line = 0;
  }
  if (reading() && RD.path === path && RD.rows.length) return goTo(fn, line);      // the same file: move, draw nothing again

  Object.assign(RD, { data: D, path, rows: [], cur: undefined, pane: null, follow: true });
  RD.fns = [...(book().files.get(path) || [])].sort((a, b) => startOf(a) - startOf(b));
  /* the list: the smart contracts first, the tests after them, each under its own title and each one can be closed */
  const names = dir => { let last = null; return dir.map(p => {
    const at = p.split("/").slice(0, -1).join("/") || ".";
    let out = "";
    if (at !== last) { out = `<div class="dir">${icon("folder", 15)}${esc(at)}/</div>`; last = at; }
    out += `<a href="${codeHref(p, 1)}" class="${p === path ? "on" : ""}" title="${esc(p)}">${icon("docs", 14)}${esc(p.split("/").pop())}</a>`;
    return p === path ? out + RD.fns.map(f => `<a class="fn ${role(f)[0]}" data-fn="${f.id}" href="#/fn/${f.id}" title="${esc(`${f.key}: ${role(f)[1]}`)}">${esc(f.name || f.kind)}${markDot(onFn(f))}</a>`).join("") : out;
  }).join(""); };
  const own = files.filter(p => ix.files[p].where === "src"), tested = files.filter(p => ix.files[p].where !== "src");
  const part = (key, title, sign, ps, empty) => `<details class="files-part ${key}" data-part="${key}" ${RD.shut && RD.shut[key] && !ps.includes(path) ? "" : "open"}><summary>${icon(sign, 16)}<b>${title}</b><span>${ps.length}</span></summary>${names(ps) || `<p class="muted small">${empty}</p>`}</details>`;
  const list = part("src", "Smart contracts", "cube", own, "No contract yet.") + part("test", "Tests", "tests", tested, scriptedOf(D).tests.length ? "None in Solidity." : "No test yet.") + (scriptedOf(D).tests.length ? `<p class="small muted files-more"><a href="#/tests">${plural(scriptedOf(D).tests.length, "test")} in ${esc(inLanguages(scriptedOf(D).tests))}</a></p>` : "");
  m.innerHTML = `<div id="reader"><div id="files">${list}</div>
    <div id="middle"><div id="tour-at"></div><div id="source"><div id="proof">Reading ${esc(path)}...</div><div id="stick"></div><div id="lines"></div></div><div id="strip" aria-hidden="true"></div></div>
    <div id="info"></div><button type="button" id="show-pane" title="Show the description (i)" hidden>${icon("info", 16)}<span>Show the description</span></button></div>`;
  layPane();
  drawTour();
  $("#files").addEventListener("toggle", e => { if (e.target.dataset.part) (RD.shut = RD.shut || {})[e.target.dataset.part] = !e.target.open; }, true);
  $("#info").innerHTML = fn ? infoFn(fn, []) : infoFile(path);

  const file = await getFile(path);
  if (!$("#lines") || RD.path !== path || RD.data !== D) return;
  $("#proof").classList.toggle("tell", !!(file.error || file.changed || file.newer));
  if (file.error) { $("#proof").innerHTML = `<div class="notice"><b class="mono">${esc(path)}</b> cannot be shown here: ${esc(asSentence(file.error))} The description on this page says what the review found in it.</div>`; return; }
  $("#proof").innerHTML = `<span class="mono">${esc(path)}</span>${proofOf(file)}<span title="${esc(file.sha256)}">${file.changed ? "SHA-256 then" : "SHA-256"} <span class="mono">${esc(file.sha256.slice(0, 16))}</span></span><span>${esc(readWhere(file))}</span><span>${file.text.split("\n").length} lines</span>
    <span class="how">Scroll, and the description follows. Click a function, a name or a line to see that one. <kbd>j</kbd> <kbd>k</kbd> next and previous, <kbd>o</kbd> the description alone, <kbd>i</kbd> hide it, <kbd>Esc</kbd> follow again.${canMark() ? " <kbd>1</kbd> <kbd>2</kbd> <kbd>3</kbd> <kbd>0</kbd> mark it: checked, a question, wrong, no mark." : ""}</span>`;
  $("#lines").innerHTML = codeRows(path, file.text);
  RD.rows = [...$("#lines").children];
  drawStrip();
  const src = $("#source");
  let due = 0;
  src.addEventListener("scroll", () => { if (!due) due = requestAnimationFrame(() => { due = 0; if ($("#source") === src) follow(); }); }, { passive: true });
  goTo(fn, line);
}

function codeRows(path, text) {
  const ix = D.index, refs = {};
  // the names the compiler resolved, by line and column
  for (const r of (ix.refs[path] || [])) (refs[r[0]] = refs[r[0]] || {})[r[1]] = r;
  const starts = [0];
  for (let i = 0; i < text.length; i++) if (text[i] === "\n") starts.push(i + 1);
  let li = 0;
  const html = highlightSol(text, (word, off) => {
    while (li + 1 < starts.length && starts[li + 1] <= off) li++;
    while (li > 0 && starts[li] > off) li--;
    const r = (refs[li + 1] || {})[off - starts[li]];
    if (!r || r[2] - r[1] !== word.length) return null;
    const t = r[3];
    if (F(t)) return `#/fn/${t}`;
    const d = ix.decls[String(t)];
    return d && ix.files[d.file] ? codeHref(d.file, d.line) : null;
  });
  const flags = {};
  for (const h of D.checks.hits) if (h.file === path) for (const l of (h.lines.length ? h.lines : [h.line])) (flags[l] = flags[l] || []).push(h);
  const first = new Set(RD.fns.map(startOf));
  return html.split("\n").map((tx, i) => {
    const n = i + 1, hs = flags[n];
    const worst = hs ? (hs.some(h => h.sev === "fail") ? "fail" : hs.some(h => h.sev === "look") ? "look" : "note") : "";
    const flag = hs ? `<a class="flag ${worst === "fail" ? "" : "look"}" href="#/checks/${enc(hs[0].rule)}" data-tip="${esc(hs.map(h => h.rule + ": " + ruleOf(h.rule).title).join(" | "))}">${worst === "fail" ? "!" : worst === "look" ? "?" : "i"}</a>` : `<span class="flag"></span>`;
    return `<div class="ln${first.has(n) ? " first" : ""}${hs && worst !== "note" ? " hit" : ""}" id="L${n}">${flag}<a class="no" href="${codeHref(path, n)}">${n}</a><span class="tx">${tx || " "}</span></div>`;
  }).join("");
}

/* ── where the reader is ── */
const barHeight = () => $("#stick").offsetHeight;
function topLine(y = $("#source").scrollTop + barHeight() + 3) {
  let lo = 0, hi = RD.rows.length - 1;
  while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (RD.rows[mid].offsetTop <= y) lo = mid; else hi = mid - 1; }
  return lo + 1;
}
/* the function whose lines hold the top line; between two functions, the next one once it is well on the screen */
function atTop(ln) {
  const src = $("#source"), inside = [...RD.fns].reverse().find(f => ln >= startOf(f) && ln <= f.endLine);
  if (inside) return inside;
  const next = RD.fns.find(f => startOf(f) > ln);
  return next && RD.rows[startOf(next) - 1].offsetTop < src.scrollTop + src.clientHeight * .4 ? next : null;
}
function follow(force) {
  if (!reading() || !RD.rows.length) return;
  const ln = topLine(), f = atTop(ln), moved = f !== RD.cur;
  if (moved || force) {
    const old = RD.cur;
    RD.cur = f;
    if (old) shade(old, false);
    if (f) shade(f, true);
    drawBar();
    document.querySelectorAll("#files a.fn, #strip i").forEach(a => a.classList.toggle("on", !!f && +a.dataset.fn === f.id));
    const on = $("#files a.fn.on"), box = $("#files");
    if (on) { const r = on.getBoundingClientRect(), b = box.getBoundingClientRect(); if (r.top < b.top + 30 || r.bottom > b.bottom - 30) box.scrollTop += r.top - b.top - b.height / 2; }
    if (!RD.quiet) try { history.replaceState(null, "", f ? `#/fn/${f.id}` : `#/code/${enc(RD.path)}`); } catch (e) { /* a page opened from a folder */ }
    if (RD.follow) show(f ? { fn: f } : { file: RD.path });
  }
  const win = $("#strip b");
  if (win) { const src = $("#source"), n = RD.rows.length, end = topLine(src.scrollTop + src.clientHeight); win.style.top = `${100 * (ln - 1) / n}%`; win.style.height = `${100 * Math.max(1, end - ln + 1) / n}%`; }
  markStep(ln);
}
function shade(f, on) { for (let n = startOf(f); n <= f.endLine; n++) if (RD.rows[n - 1]) RD.rows[n - 1].classList.toggle("sel", on); }
function markStep(ln) {                                       // the step of the function the reader has come to
  if (!RD.pane || !RD.pane.fn || RD.pane.fn !== RD.cur) return;
  const all = [...document.querySelectorAll("#info .step-row")];
  const now = all.find(s => +s.dataset.line >= ln) || all[all.length - 1];
  all.forEach(s => s.classList.toggle("now", s === now));
}
/* go to a function, to a line, or to the top of the file */
function goTo(f, line) {
  const src = $("#source"), row = n => RD.rows[Math.min(Math.max(n, 1), RD.rows.length) - 1];
  document.querySelectorAll("#lines .at").forEach(x => x.classList.remove("at"));
  const inside = f || (line > 1 ? fnAt(RD.path, line) : null);
  RD.follow = true;
  RD.quiet = 1;                                               // the address already says where this is
  drawTour();
  if (line > 1) row(line).classList.add("at");
  drawBar();
  if (inside && (!line || row(line).offsetTop - row(startOf(inside)).offsetTop < src.clientHeight * .6)) src.scrollTop = row(startOf(inside)).offsetTop - barHeight() - 1;
  else if (line > 1) src.scrollTop = row(line).offsetTop - src.clientHeight * .3;
  else src.scrollTop = 0;
  follow(true);
  const d = line > 1 && !inside ? declAt(RD.path, line) : null;
  if (d) show({ decl: d }, true);
  requestAnimationFrame(() => requestAnimationFrame(() => { RD.quiet = 0; }));
}
function jump(step) {
  const ln = topLine(), cur = RD.cur, at = cur ? startOf(cur) : ln;
  const next = step > 0 ? RD.fns.find(f => startOf(f) > at) : [...RD.fns].reverse().find(f => startOf(f) < at);
  if (next) location.hash = `#/fn/${next.id}`;
}

/* the bar over the code: the function at the top of the screen */
function drawBar() {
  const f = RD.cur, i = f ? RD.fns.indexOf(f) : -1, box = $("#stick"), off = (FILES[RD.path] || {}).changed ? `<span title="This file changed since the review was made">${st("warning", "!", "lines may be off")}</span>` : "";
  const nav = `<span class="steps-nav"><span class="muted">${f ? `${i + 1} of ${RD.fns.length}` : plural(RD.fns.length, "function")}</span><button type="button" data-jump="-1" aria-label="Previous function" title="Previous function (k)">‹</button><button type="button" data-jump="1" aria-label="Next function" title="Next function (j)">›</button></span>`;
  if (!f) { box.innerHTML = `<span class="where">${esc(RD.path.split("/").pop())}</span><span class="muted">outside any function</span>${off}${nav}`; return; }
  box.innerHTML = `<i class="role ${role(f)[0]}"></i><span class="where">${esc(f.contract || "")}</span><a class="name" href="#/fn/${f.id}">${esc(f.name || f.kind)}</a>
    <span class="chip">${esc(role(f)[1])}</span>${f.entry && f.where === "src" && !off ? `<span class="chip">${icon("user", 13)}${esc(guardText(f))}</span>` : ""}${off || `<span class="muted lines">lines ${f.line} to ${f.endLine}</span>`}${nav}`;
}
/* the strip beside the code: the whole file in one look, one block for each function */
function drawStrip() {
  const n = RD.rows.length, pct = x => (100 * x / n).toFixed(3) + "%";
  const marks = new Map();
  for (const h of D.checks.hits) if (h.file === RD.path && isOpen(h)) marks.set(h.line, h.sev === "fail" || marks.get(h.line) === "fail" ? "fail" : "look");
  $("#strip").innerHTML = RD.fns.map(f => `<i class="${role(f)[0]}" data-fn="${f.id}" data-tip="${esc(`${f.name || f.kind}: ${role(f)[1]}, ${plural(f.endLine - f.line + 1, "line")}`)}" style="top:${pct(startOf(f) - 1)};height:${pct(f.endLine - startOf(f) + 1)}"></i>`).join("") +
    [...marks].map(([l, sev]) => `<em class="${sev}" style="top:${pct(l - 1)}"></em>`).join("") + "<b></b>";
}

/* ── the description ── */
function show(what, pin) {
  RD.follow = !pin;
  const same = RD.pane && RD.pane.fn === what.fn && RD.pane.file === what.file && RD.pane.decl === what.decl && !pin && !RD.pane.pin;
  RD.pane = { ...what, pin };
  if (same) return;
  drawPaneNow(what, pin);
}
/* the same description again, after a tab or a view changed */
function redrawPane() { if (RD.pane) drawPaneNow(RD.pane, RD.pane.pin); }
function drawPaneNow(what, pin) {
  const box = $("#info"), mine = RD.pane;
  const draw = lines => {
    if (RD.pane !== mine || !$("#info")) return;
    const f = what.fn, away = pin && (f ? f !== RD.cur : true);
    box.innerHTML = (away ? `<div class="pinned">${icon("pin", 15)}<span>${f ? "You chose this function." : what.decl ? "You chose this name." : "You chose this file."}</span>
        ${f && (f.file !== RD.path || f !== RD.cur) ? `<a href="#/fn/${f.id}">Go to its code</a>` : what.decl && D.index.files[what.decl.file] ? `<a href="${codeHref(what.decl.file, what.decl.line)}">Go to its line</a>` : ""}<button type="button" data-follow>Follow the scroll</button></div>` : "") +
      `<div class="fresh">${f ? infoFn(f, lines) : what.decl ? infoDecl(what.decl, lines) : infoFile(what.file)}</div>`;
    box.scrollTop = 0;
    if (f && f === RD.cur) markStep(topLine());
  };
  const file = what.fn ? what.fn.file : what.decl && D.index.files[what.decl.file] ? what.decl.file : "";
  if (file && FILES[file]) draw(linesOf(FILES[file]));
  else if (file) getFile(file).then(x => draw(linesOf(x)));
  else draw([]);
}

const ruleOf = id => D.checks.rules.find(r => r.id === id) || { title: id, rule: "", why: "" };
const declName = d => (D.index.decls[String(d)] || {}).name || "?";
const declLink = d => { const x = D.index.decls[String(d)]; return x && D.index.files[x.file] ? `<a class="mono" href="${codeHref(x.file, x.line)}">${esc(x.name)}</a>` : `<span class="mono">${esc(declName(d))}</span>`; };
const leaves = f => f.contractKind === "interface" || f.where !== "src";
const glance = cells => `<div class="glance">${cells.map(([ic, tone, big, small, tip]) => `<div data-tone="${tone}" ${tip ? `data-tip="${esc(tip)}"` : ""}>${icon(ic, 16)}<b${/\S{6}/.test(big) ? ' class="long"' : ""}>${esc(big)}</b><span>${esc(small)}</span></div>`).join("")}</div>`;

/* What a function does, in the order of its lines: each check, call, write and event the compiler saw, with the condition
   and the comment the author wrote beside it. */
function stepsOf(f, lines) {
  const at = new Map(), order = { check: 0, call: 1, out: 2, write: 3, emit: 4 };
  const add = (line, kind, html) => { const k = `${line}|${kind}`, had = at.get(k); if (!had) at.set(k, { line, kind, parts: [html] }); else if (!had.parts.includes(html)) had.parts.push(html); };
  const src = n => lines[n - 1] || "";
  const condition = n => {                                     // the condition in front of a revert, when it is on the same line or just above it
    for (const text of [src(n), `${src(n - 1).trim()} ${src(n).trim()}`]) { const m = /\bif\s*\((.*)\)\s*(?:\{\s*)?revert\b/.exec(text); if (m) return ` if <code>${esc(m[1].trim())}</code>`; }
    const r = /\brequire\s*\((.*)/.exec(src(n));
    return r ? ` unless <code>${esc(r[1].replace(/,\s*[^,]*\)?\s*;?\s*$/, "").trim())}</code>` : "";
  };
  for (const c of f.calls) {
    const t = F(c.to);
    if (!t) continue;
    if (c.kind === "modifier") add(c.line, "check", `passes through ${fnLink(c.to, t.name)}`);
    else if (leaves(t)) add(c.line || f.endLine, "out", `${/view|pure/.test(t.mutability) ? "asks" : "calls"} another contract: ${fnLink(c.to)}${c.line ? "" : ` ${noLine(c)}`}`);
    else add(c.line || f.endLine, "call", `runs ${fnLink(c.to, t.contract === f.contract ? t.name : t.short)}${c.line ? "" : ` ${noLine(c)}`}`);
  }
  for (const x of f.facts) if (["lowcall", "valuecall", "delegatecall"].includes(x.k)) add(x.line, "out", `${x.k === "valuecall" ? "sends the native coin" : `makes a low-level ${esc(x.op || "call")}`} to <code>${esc(x.to || "an address")}</code>`);
  for (const r of f.reverts) add(r.line, "check", `refuses with ${declLink(r.to)}${condition(r.line)}`);
  for (let n = f.line; n <= f.endLine; n++) if (/^\s*require\s*\(/.test(src(n)) && !at.has(`${n}|check`)) add(n, "check", `refuses${condition(n)}`);
  for (const w of f.writes) add(w.line, "write", `writes <a class="mono" href="${codeHref((D.index.decls[String(w.decl)] || f).file, (D.index.decls[String(w.decl)] || { line: w.line }).line)}">${esc(w.field)}</a>`);
  for (const e of f.emits) add(e.line, "emit", `announces ${declLink(e.to)}`);
  const said = n => {                                          // the author's own comment right above the line, or at its end
    const out = [];
    for (let i = n - 1; i > f.line && /^\s*\/\/(?!\/)/.test(src(i)); i--) out.unshift(src(i).replace(/^\s*\/\/\s?/, "").trim());
    const tail = /[;{}]\s*\/\/\s*(.+)$/.exec(src(n));
    const text = (out.join(" ") + (tail ? ` ${tail[1]}` : "")).trim();
    return /[a-z]{3}/i.test(text) && !/^[=─═\-*#\s]+/.test(text) ? text : "";
  };
  const steps = [...at.values()].sort((a, b) => a.line - b.line || order[a.kind] - order[b.kind]);
  steps.forEach((s, i) => { s.said = i && steps[i - 1].line === s.line ? "" : said(s.line); });
  return steps;
}
const STEP = { check: ["shield", "check"], call: ["code", "call"], out: ["arrow", "leaves the contract"], write: ["pen", "write"], emit: ["bell", "event"] };
const stepsList = (f, lines) => {
  const steps = stepsOf(f, lines);
  return steps.length ? `<h3>What it does, step by step</h3><ol class="step-list">${steps.map(s => `<li class="step-row ${s.kind}" data-line="${s.line}" title="Line ${s.line}"><i>${icon(STEP[s.kind][0], 13)}</i><div>${s.parts.join("; ")}${s.said ? `<q>${ticked(s.said)}</q>` : ""}</div><a class="mono" href="${codeHref(f.file, s.line)}">${s.line}</a></li>`).join("")}</ol>` : "";
};

/* ── what a click and a key do ── */
document.addEventListener("click", e => {
  if (!reading()) return;
  const go = e.target.closest("[data-jump]");
  if (go) return jump(+go.dataset.jump);
  if (e.target.closest("[data-follow]")) { RD.pane = null; RD.follow = true; return follow(true); }
  const strip = e.target.closest("#strip");
  if (strip) {
    const f = e.target.closest("i[data-fn]");
    if (f) location.hash = `#/fn/${f.dataset.fn}`;
    else { const b = strip.getBoundingClientRect(), row = RD.rows[Math.floor((e.clientY - b.top) / b.height * RD.rows.length)]; if (row) $("#source").scrollTop = row.offsetTop - barHeight(); }
    return;
  }
  const line = e.target.closest("#lines .ln"), link = e.target.closest("a");
  if (link && link.getAttribute("href") === location.hash) { e.preventDefault(); const p = location.hash.slice(2).split("/").map(decodeURIComponent); return goTo(p[0] === "fn" ? F(p[1]) : null, +p[2] || 0); }
  if (!line || e.metaKey || e.ctrlKey || e.shiftKey) return;
  if (link && !link.classList.contains("no")) {               // a name in the code: its description, and the code stays where it is
    const m = /^#\/(fn|code)\/([^/]+)(?:\/(\d+))?$/.exec(link.getAttribute("href"));
    if (!m) return;
    const d = m[1] === "code" ? declAt(decodeURIComponent(m[2]), +m[3]) : null;
    if (m[1] === "fn" || d) { e.preventDefault(); show(d ? { decl: d } : { fn: F(m[2]) }, true); }
    return;
  }
  if (String(getSelection() || "")) return;
  e.preventDefault();
  const n = +line.id.slice(1), f = fnAt(RD.path, n), d = f ? null : declAt(RD.path, n);
  document.querySelectorAll("#lines .at").forEach(x => x.classList.remove("at"));
  line.classList.add("at");
  if (f || d) show(f ? { fn: f } : { decl: d }, true);
});
document.addEventListener("mouseover", e => {                  // a step and its line light up together
  if (!reading()) return;
  const step = e.target.closest("#info .step-row"), ln = e.target.closest("#lines .ln");
  document.querySelectorAll(".lit").forEach(x => x.classList.remove("lit"));
  if (step && RD.pane && RD.pane.fn && RD.pane.fn.file === RD.path) RD.rows[+step.dataset.line - 1]?.classList.add("lit");
  if (ln && RD.pane && RD.pane.fn && RD.pane.fn.file === RD.path) document.querySelectorAll(`#info .step-row[data-line="${ln.id.slice(1)}"]`).forEach(x => x.classList.add("lit"));
});
document.addEventListener("keydown", e => {
  if (!reading() || e.metaKey || e.ctrlKey || e.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || $("#window").open) return;
  if (e.key === "j" || e.key === "k") jump(e.key === "j" ? 1 : -1);
  if (e.key === "Escape") { RD.pane = null; RD.follow = true; follow(true); }
});
