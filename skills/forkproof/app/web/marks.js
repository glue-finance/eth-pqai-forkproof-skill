/* The reader's own marks: "checked", "a question", "wrong", each with a note, on a function, a test, a reason or a
   guarantee; the page that counts them, "My review"; and the page "Changes", which says what code changed since.
   They are kept in the project, in .forkproof/marks.json (server/marks.py), by name and with the fingerprint of what was
   marked. Only the app on the reader's own computer has them: a published copy and another project's review do not. */
"use strict";

Object.assign(ICONS_MORE, {
  review: "M4 4h16v13H9l-5 4z M8 9l2.5 2.5L16 7",
  changes: "M20 12a8 8 0 1 1-2.6-5.9M20 3v5h-5",
  tour: "M5 21V9l7-5 7 5v12M9 21v-6h6v6",
  why: "M12 21v-3M8.5 8.5a3.5 3.5 0 1 1 5.6 2.8c-1.3 1-2.1 1.7-2.1 3.2",
});
const MARKS = { all: {}, baseline: null, stamp: 0, error: "", file: ".forkproof/marks.json" };
const MARK = { ok: ["good", "\u2713", "checked", "Checked", "1"], question: ["warning", "?", "a question", "I have a question", "2"], issue: ["critical", "!", "wrong", "Something is wrong", "3"] };
const SUBJECTS = new Map();                                         // the key of a mark on the page -> what it is on
const canMark = () => LIVE && !!D && !!D.ok && !D.of;

/* ── what a mark is on ── */
const textHash = s => { let h = 5381; for (const ch of String(s).replace(/\s+/g, " ").trim()) h = ((h * 33) ^ ch.codePointAt(0)) >>> 0; return h.toString(16); };
const onFn = f => ({ key: book().keyOf.get(f.id), hash: f.hash, name: f.short, file: `${f.file}:${f.line}` });
const onWhy = w => ({ key: `why:${w.id}`, hash: w.hash || textHash(w.title + w.text), name: `${w.id}. ${w.title}`, file: `${docName("why")}:${w.line}` });
const onGuarantee = g => ({ key: `guarantee:${g.id}`, hash: textHash(g.promise), name: `${g.id}. ${g.promise}`, file: docName("security") });
const markOf = s => (s && s.key ? MARKS.all[s.key] : null) || null;
const isStale = (s, m = markOf(s)) => !!(m && m.state && m.hash && s.hash && m.hash !== s.hash);

async function loadMarks() {
  if (!canMark()) { Object.assign(MARKS, { all: {}, baseline: null, stamp: 0, error: "" }); return; }
  try { takeMarks(await getJSON("/api/marks")); } catch (e) { MARKS.error = "the marks could not be read"; }
}
function takeMarks(r) {
  if (!r || !r.ok) { MARKS.error = (r && r.error) || "the marks could not be read"; return; }
  Object.assign(MARKS, { all: r.marks || {}, baseline: r.baseline || null, stamp: r.stamp || 0, error: "", file: r.file || MARKS.file });
}
async function post(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json", "X-Review-Token": MINE.token }, body: JSON.stringify(body) });
  return r.json();
}

/* ── the bar with the three marks and the note ── */
function markBar(s) {
  if (!canMark() || !s.key) return "";
  SUBJECTS.set(s.key, s);
  return `<div class="marks-bar" data-mark="${esc(s.key)}">${markInner(s)}</div>`;
}
function markInner(s) {
  const m = markOf(s) || {}, stale = isStale(s);
  return `<div class="row">${Object.entries(MARK).map(([k, x]) => `<button type="button" class="btn mark-${k}${m.state === k ? " on" : ""}" data-set="${k}" aria-pressed="${m.state === k}" title="${esc(`${x[3]} (key ${x[4]})`)}"><i aria-hidden="true">${x[1]}</i>${esc(x[3])}</button>`).join("")}</div>
    ${stale ? `<div class="stale">${icon("changes", 14)}<span>It changed since you marked it on ${esc(m.at)}.</span><button type="button" class="btn" data-again>Mark this version the same</button></div>` : ""}
    <textarea data-note rows="1" aria-label="Your note" placeholder="Your note. It is saved while you write.">${esc(m.note || "")}</textarea>
    <span class="said small muted" role="status">${m.state || m.note ? `Yours, of ${esc(m.at)}. <button type="button" class="plain" data-set="">Remove it</button>` : ""}</span>`;
}
/* the sign beside a name in a list */
function markDot(s) {
  if (!canMark() || !s.key) return "";
  const m = markOf(s), stale = isStale(s);
  return `<i class="mark-dot ${m && m.state ? m.state : ""}${stale ? " stale" : ""}${m && !m.state && m.note ? " noted" : ""}" data-dot="${esc(s.key)}" data-hash="${esc(s.hash || "")}" title="${esc(m && m.state ? `You marked it: ${MARK[m.state][2]}${stale ? ", and it changed since" : ""}` : "Not marked by you")}">${m && m.state ? MARK[m.state][1] : ""}</i>`;
}
function repaint(key) {
  document.querySelectorAll("[data-mark]").forEach(x => {
    if (key && x.dataset.mark !== key) return;
    const s = SUBJECTS.get(x.dataset.mark), typing = $("textarea", x);
    if (!s) return;
    if (typing && typing === document.activeElement) {              // the reader is writing: the text and the cursor stay
      const next = document.createElement("div");
      next.innerHTML = markInner(s);
      $(".row", x).replaceWith($(".row", next)); $(".said", x).replaceWith($(".said", next));
      $(".stale", x)?.remove();
      if ($(".stale", next)) $(".row", x).after($(".stale", next));
    } else x.innerHTML = markInner(s);
  });
  document.querySelectorAll("[data-dot]").forEach(x => { if (!key || x.dataset.dot === key) { const next = document.createElement("div"); next.innerHTML = markDot({ key: x.dataset.dot, hash: x.dataset.hash }); x.replaceWith(next.firstChild); } });
  nav();
  if (/^#\/(review|changes)$/.test(location.hash)) route();
}
async function setMark(s, state, note) {
  const said = [...document.querySelectorAll("[data-mark]")].filter(x => x.dataset.mark === s.key).map(x => $(".said", x));
  let r;
  try { r = await post("/api/mark", { key: s.key, state, note, hash: s.hash, name: s.name, file: s.file }); } catch (e) { r = { ok: false, error: "the app does not answer" }; }
  if (!r.ok) { said.forEach(x => { if (x) x.innerHTML = st("critical", "!", `Not saved: ${r.error || "the app does not answer"}`); }); return false; }
  takeMarks(r);
  repaint(s.key);
  return true;
}
/* the thing the keys 1, 2, 3 and 0 mark: the function the code page describes, else the bar nearest to the top of the page */
function subjectNow() {
  if (reading()) { const f = (RD.pane && RD.pane.fn) || RD.cur; return f && f.where !== "lib" ? onFn(f) : null; }
  let best = null, far = Infinity;
  document.querySelectorAll("#main [data-mark]").forEach(x => { const r = x.getBoundingClientRect(); if (!r.height || r.bottom < 60 || r.top > innerHeight) return; const d = Math.abs(r.top - innerHeight * .35); if (d < far) { far = d; best = SUBJECTS.get(x.dataset.mark); } });
  return best;
}

/* ── the page "My review" ── */
const REVIEW_ONLY = "Your marks are yours: they are kept in the project's folder on your computer, and only the review app that runs there can show them.";
function onlyLive(m, key, title) {
  m.innerHTML = `<div class="page">${sectionTitle(key, title)}<p class="lead">${D.of ? `You are looking at the review ${esc(D.of.name)} published. ${REVIEW_ONLY}` : `This is a published copy of the review. ${REVIEW_ONLY}`}</p>
    <div class="card"><p style="margin:0">${D.of ? "Go back to your own project to see your marks." : "To mark this code yourself, clone the project and start the app on it."}</p></div></div>`;
}
function reviewGroups() {
  const b = book(), dc = D.docs, by = new Map();
  for (const f of b.implemented) (by.get(f.contract) || by.set(f.contract, []).get(f.contract)).push(f);
  const code = [...by].map(([c, fs]) => ({ name: (D.index.contracts[c] || {}).short || c, href: `#/fn/${fs[0].id}`, of: fs.sort((x, y) => x.line - y.line).map(f => ({ s: onFn(f), href: `#/fn/${f.id}` })) }));
  const tests = [...b.folders].map(([dir, ts]) => ({ name: dir + "/", href: `#/tests/f/${enc(dir)}`, of: ts.map(t => F(t.fn)).filter(Boolean).map(f => ({ s: onFn(f), href: `#/fn/${f.id}` })) }));
  const words = [["The reasons", "#/why", dc.why.map(w => ({ s: onWhy(w), href: `#/why/${w.id}` }))], ["The guarantees", "#/docs", dc.guarantees.map(g => ({ s: onGuarantee(g), href: `#/docs/${enc(g.id)}` }))]].filter(x => x[2].length).map(([name, href, of]) => ({ name, href, of }));
  return { code, tests, words };
}
const tally = of => { const n = { ok: 0, question: 0, issue: 0, stale: 0, all: of.length }; for (const x of of) { const m = markOf(x.s); if (m && m.state) { n[m.state]++; if (isStale(x.s, m)) n.stale++; } } n.done = n.ok + n.question + n.issue; return n; };
const progressRow = g => {
  const n = tally(g.of), next = g.of.find(x => !(markOf(x.s) || {}).state);
  return `<tr><td><a class="mono" href="${esc(g.href)}">${esc(g.name)}</a></td><td style="width:210px" data-label="Marked"><div style="display:flex;gap:9px;align-items:center"><div style="flex:1">${seg([["good", n.ok, "checked"], ["warning", n.question, "a question"], ["critical", n.issue, "wrong"], ["none", n.all - n.done, "not marked"]], g.name)}</div><span class="small" style="width:62px;text-align:right">${n.done}/${n.all}</span></div></td>
    <td class="num" data-label="Checked">${n.ok}</td><td class="num" data-label="Questions">${n.question}</td><td class="num" data-label="Wrong">${n.issue}</td><td class="num" data-label="Changed since">${n.stale || 0}</td><td data-label="Next">${next ? `<a class="small" href="${esc(next.href)}">${esc(next.s.name.length > 44 ? next.s.name.slice(0, 43) + "\u2026" : next.s.name)}</a>` : st("good", "\u2713", "all marked")}</td></tr>`;
};
const progressTable = (what, gs) => `<div class="card tablecard entries"><table><thead><tr><th>${what}</th><th>Marked</th><th class="num">Checked</th><th class="num">Questions</th><th class="num">Wrong</th><th class="num">Changed since</th><th>The next one without a mark</th></tr></thead><tbody>${gs.map(progressRow).join("")}</tbody></table></div>`;
function reviewText(all) {
  const line = x => { const m = markOf(x.s); return `- **${MARK[m.state][2]}**${isStale(x.s, m) ? " (it changed since)" : ""} \`${x.s.name}\` (${x.s.file})${m.note ? `: ${m.note.replace(/\s*\n\s*/g, " ")}` : ""}`; };
  const of = k => all.filter(x => (markOf(x.s) || {}).state === k), notes = all.filter(x => { const m = markOf(x.s); return m && m.note && m.state !== "issue" && m.state !== "question"; });
  const part = (title, xs, f = line) => (xs.length ? `\n## ${title}\n\n${xs.map(f).join("\n")}\n` : "");
  const n = tally(all);
  return `# Review of ${D.index.project.name}${D.index.project.commit ? `, at commit ${D.index.project.commit}` : ""}\n\n${n.done} of ${n.all} marked: ${n.ok} checked, ${n.question} with a question, ${n.issue} wrong.\n${part("Wrong", of("issue"))}${part("Questions", of("question"))}${part("Notes", notes, x => `- \`${x.s.name}\` (${x.s.file}): ${markOf(x.s).note.replace(/\s*\n\s*/g, " ")}`)}`;
}
function pageReview(parts, m) {
  if (!canMark()) return onlyLive(m, "review", "My review");
  const g = reviewGroups(), code = g.code.flatMap(x => x.of), all = [...code, ...g.tests.flatMap(x => x.of), ...g.words.flatMap(x => x.of)], n = tally(code), whole = tally(all);
  const known = new Set(all.map(x => x.s.key)), lost = Object.entries(MARKS.all).filter(([k]) => !known.has(k) && !book().byKey.has(k));
  const others = Object.keys(MARKS.all).filter(k => !known.has(k) && book().byKey.has(k)).map(k => { const f = book().byKey.get(k); return { s: onFn(f), href: `#/fn/${f.id}` }; });       // a helper of the tests, an interface
  const every = all.concat(others), flagged = every.filter(x => ["issue", "question"].includes((markOf(x.s) || {}).state)).sort((a, b) => (markOf(b.s).state === "issue") - (markOf(a.s).state === "issue"));
  const stale = every.filter(x => isStale(x.s)), noted = every.filter(x => { const k = markOf(x.s); return k && k.note && !["issue", "question"].includes(k.state); });
  const row = x => { const k = markOf(x.s); return `<div class="item"><div class="head">${k.state ? st(...MARK[k.state].slice(0, 3)) : ""}<a class="${x.s.key.startsWith("fn:") ? "mono" : ""}" href="${esc(x.href)}">${esc(x.s.name)}</a><span class="small muted">${esc(x.s.file)}</span>${isStale(x.s, k) ? st("warning", "?", "it changed since you marked it") : ""}<span class="small muted">${esc(k.at)}</span></div>${k.note ? `<p class="small" style="margin:6px 0 0;white-space:pre-wrap">${esc(k.note)}</p>` : ""}</div>`; };
  m.innerHTML = `<div class="page">${sectionTitle("review", "My review")}
    <p class="lead">What you marked while you read. Press <kbd>1</kbd> checked, <kbd>2</kbd> a question, <kbd>3</kbd> wrong, <kbd>0</kbd> no mark, on any function, test, reason or guarantee. The marks are kept in <span class="mono">${esc(MARKS.file)}</span>, in the project's folder. They are not the answers to the audit checks, and a published copy of the review does not carry them.</p>
    ${MARKS.error ? `<div class="notice bad">${esc(MARKS.error)}</div>` : ""}
    <div class="grid g4">
      <div class="card tile" data-tone="checks"><div class="label">${icon("checks")}<span>Functions of the contracts marked</span></div><div class="value">${n.done} <span class="muted small">of ${n.all}</span></div>${seg([["good", n.ok, "checked"], ["warning", n.question, "a question"], ["critical", n.issue, "wrong"], ["none", n.all - n.done, "not marked"]], "Functions")}<div class="sub">${n.ok} checked</div></div>
      <div class="card tile" data-tone="forks"><div class="label">${icon("info")}<span>Questions</span></div><div class="value">${whole.question}</div><div class="sub">on code, tests and documents</div></div>
      <div class="card tile" data-tone="fail"><div class="label">${icon("alert")}<span>Marked wrong</span></div><div class="value">${whole.issue}</div><div class="sub">each with its note below</div></div>
      <a class="card tile" data-tone="map" href="#/changes"><div class="label">${icon("changes")}<span>Changed since you marked it</span></div><div class="value">${stale.length}</div><div class="sub">read these again</div></a>
    </div>
    <h2>Questions and what is wrong</h2>
    <div class="card">${flagged.map(row).join("") || `<span class="muted">Nothing marked as a question or as wrong.</span>`}</div>
    <div class="toolbar"><button type="button" data-copy-review ${whole.done || noted.length ? "" : "disabled"}>${icon("docs", 15)} Copy my review as Markdown</button><span class="small muted" id="copied" role="status"></span></div>
    <textarea id="review-text" class="mono" readonly hidden aria-label="My review as Markdown"></textarea>
    ${noted.length ? `<h2>Your other notes</h2><div class="card">${noted.map(row).join("")}</div>` : ""}
    <h2>Contract by contract</h2>
    ${progressTable("Contract", g.code)}
    ${g.words.length ? `<h2>The reasons and the guarantees</h2>${progressTable("Document", g.words)}` : ""}
    ${g.tests.length ? `<h2>The tests, folder by folder</h2>${progressTable("Folder", g.tests)}` : ""}
    ${lost.length ? `<h2>Marks on something that is gone</h2><p class="lead">The code or the document has no such name any more. The mark stays in the file until you remove it.</p><div class="card">${lost.map(([k, x]) => `<div class="item"><div class="head">${x.state ? st(...(MARK[x.state] || MARK.ok).slice(0, 3)) : ""}<span class="mono">${esc(x.name || k)}</span><span class="small muted">${esc(x.file || "")} ${esc(x.at || "")}</span><button type="button" class="btn" data-forget="${esc(k)}">Remove it</button></div>${x.note ? `<p class="small" style="margin:6px 0 0">${esc(x.note)}</p>` : ""}</div>`).join("")}</div>` : ""}
  </div>`;
  $("[data-copy-review]", m).addEventListener("click", async () => {
    const text = reviewText(every), box = $("#review-text");
    box.hidden = false; box.value = text;
    try { await navigator.clipboard.writeText(text); $("#copied").textContent = "Copied. The same text stands below."; } catch (e) { box.focus(); box.select(); $("#copied").textContent = "The browser did not allow the copy: the text below is selected."; }
  });
}

/* ── the page "Changes": what code is not what it was ── */
const VISIT = { before: null, at: "" };
const visitName = () => `forkproof-visit:${D.projectId}`;
const codeNow = () => Object.fromEntries(book().implemented.map(f => [book().keyOf.get(f.id).slice(3), f.hash]));
/* the code as this browser saw it last: read once when the page opens, then kept up to date for the next visit */
function rememberVisit() {
  if (!canMark() || !D.projectId) return;
  try {
    if (!VISIT.before) {
      const was = JSON.parse(sessionStorage.getItem(visitName()) || localStorage.getItem(visitName()) || "null");
      VISIT.before = was && was.functions ? was : { at: "", functions: codeNow() };
      sessionStorage.setItem(visitName(), JSON.stringify(VISIT.before));
    }
    localStorage.setItem(visitName(), JSON.stringify({ at: new Date().toISOString().slice(0, 16).replace("T", " "), functions: codeNow() }));
  } catch (e) { /* no storage in this browser: the baseline of the project still works */ }
}
function changedSince(was) {
  const now = codeNow(), out = { changed: [], added: [], removed: [] }, b = book();
  if (!was) return null;
  for (const [k, h] of Object.entries(now)) if (!(k in was)) out.added.push(b.byKey.get("fn:" + k)); else if (was[k] !== h) out.changed.push(b.byKey.get("fn:" + k));
  for (const k of Object.keys(was)) if (!(k in now)) out.removed.push(k);
  return out;
}
function changeList(c) {
  const li = f => `<tr><td>${markDot(onFn(f))} ${fnLink(f.id, f.key)}</td><td class="small muted">${esc(f.file)}:${f.line}</td><td class="small">${(markOf(onFn(f)) || {}).state ? "you marked it" + (isStale(onFn(f)) ? ", before this change" : ", after this change") : "not marked"}</td></tr>`;
  if (!c.changed.length && !c.added.length && !c.removed.length) return `<div class="card">${st("good", "\u2713", "No function of the contracts changed.")}</div>`;
  const part = (title, fs) => (fs.length ? `<h3>${title}: ${fs.length}</h3><div class="card tablecard"><table><tbody>${fs.map(li).join("")}</tbody></table></div>` : "");
  return part("Changed", c.changed) + part("New", c.added) + (c.removed.length ? `<h3>Gone: ${c.removed.length}</h3><div class="card"><div class="chips">${c.removed.map(k => `<span class="chip mono">${esc(k)}</span>`).join("")}</div></div>` : "");
}
function pageChanges(parts, m) {
  if (!canMark()) return onlyLive(m, "changes", "Changes");
  const base = MARKS.baseline, since = changedSince(base && base.functions), visit = VISIT.before && VISIT.before.at ? changedSince(VISIT.before.functions) : null;
  const marked = Object.keys(MARKS.all).filter(k => k.startsWith("fn:")).map(k => book().byKey.get(k)).filter(f => f && isStale(onFn(f)));
  const words = [...D.docs.why.map(w => [onWhy(w), `#/why/${w.id}`]), ...D.docs.guarantees.map(g => [onGuarantee(g), `#/docs/${enc(g.id)}`])].filter(([s]) => isStale(s));
  m.innerHTML = `<div class="page">${sectionTitle("changes", "Changes")}
    <p class="lead">Which functions are not what they were. A function counts as changed when its code changed: a comment, a space or a blank line does not count.</p>
    ${MARKS.error ? `<div class="notice bad">${esc(MARKS.error)}</div>` : ""}
    <h2>What you marked, and what changed after your mark</h2>
    ${marked.length || words.length ? `<div class="card tablecard"><table><tbody>${marked.map(f => `<tr><td>${markDot(onFn(f))} ${fnLink(f.id, f.key)}</td><td class="small muted">${esc(f.file)}:${f.line}</td><td class="small">marked ${esc(markOf(onFn(f)).at)}</td></tr>`).join("")}${words.map(([s, href]) => `<tr><td>${markDot(s)} <a href="${esc(href)}">${esc(s.name)}</a></td><td class="small muted">${esc(s.file)}</td><td class="small">marked ${esc(markOf(s).at)}</td></tr>`).join("")}</tbody></table></div>` : `<div class="card">${Object.keys(MARKS.all).length ? st("good", "\u2713", "Nothing you marked has changed.") : '<span class="muted">You have not marked anything yet.</span>'}</div>`}
    <h2>Since the code you started from</h2>
    <p class="lead">${base ? `You kept the code of <b>${esc(base.at)}</b>: ${plural(Object.keys(base.functions).length, "function")}.` : "Keep the code of today, and this page says from now on which functions changed since."} A test shows here only when you marked it.</p>
    <div class="toolbar"><button type="button" data-baseline>${icon("flag", 15)} ${base ? "Start again from today's code" : "Start from today's code"}</button>${base ? '<button type="button" data-baseline="clear">Forget it</button>' : ""}<span class="small muted" id="based" role="status">It writes ${esc(MARKS.file)} in the project.</span></div>
    ${since ? changeList(since) : ""}
    <h2>Since your last visit</h2>
    ${visit ? `<p class="lead">This browser last saw the code on ${esc(VISIT.before.at)} (UTC).</p>${changeList(visit)}` : `<div class="card"><span class="muted">This is the first time this browser sees the project. It remembers the code of now, and compares with it the next time you open the app.</span></div>`}
  </div>`;
}

/* ── what a click and a key do ── */
document.addEventListener("click", async e => {
  const bar = e.target.closest("[data-mark]"), s = bar && SUBJECTS.get(bar.dataset.mark);
  if (s && e.target.closest("[data-set]")) return void setMark(s, e.target.closest("[data-set]").dataset.set, e.target.closest(".plain") ? "" : $("textarea", bar).value);
  if (s && e.target.closest("[data-again]")) return void setMark(s, markOf(s).state, $("textarea", bar).value);
  const gone = e.target.closest("[data-forget]");
  if (gone) return void setMark({ key: gone.dataset.forget, hash: "", name: "", file: "" }, "", "");
  const base = e.target.closest("[data-baseline]");
  if (base) {
    const r = await post("/api/baseline", { clear: base.dataset.baseline === "clear" }).catch(() => ({ ok: false, error: "the app does not answer" }));
    if (!r.ok) { $("#based").innerHTML = st("critical", "!", `Not saved: ${r.error}`); return; }
    takeMarks(r); route();
  }
});
{ const due = new Map();
  document.addEventListener("input", e => {
    const bar = e.target.matches("[data-note]") && e.target.closest("[data-mark]"), s = bar && SUBJECTS.get(bar.dataset.mark);
    if (!s) return;
    clearTimeout(due.get(s.key));
    const note = e.target.value;
    due.set(s.key, setTimeout(() => { due.delete(s.key); setMark(s, (markOf(s) || {}).state || "", note); }, 500));
  }); }
document.addEventListener("keydown", e => {
  if (!canMark() || !/^[0-3]$/.test(e.key) || e.metaKey || e.ctrlKey || e.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || $("#window").open) return;
  const s = subjectNow();
  if (!s) return;
  e.preventDefault();
  setMark(s, e.key === "0" ? "" : Object.keys(MARK)[+e.key - 1], (markOf(s) || {}).note || "");       // 0 takes the mark away and leaves the note
});
