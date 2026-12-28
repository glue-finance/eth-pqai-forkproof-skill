/* Audit checks: who settled a place, and the one reading that settles several places together.
   The server says both (answered.py): a hit carries `proof`, `stuck`, `noteWhy`, `answer` and `wait`, and `checks.asks` holds
   the readings several places share. This file draws them, and asks the reader for nothing: a written answer is shown with
   who wrote it, also where the code now proves the same, and a place without one says that it is not read yet.
   Helpers: st, esc, fnLink, codeHref, plural, hitState, isOpen (app.js), originChip, proofBlock, said (origin.js). */
"use strict";

const asksOf = c => c.asks || [];                                        // a review made with an older version has none
const askFor = h => asksOf(D.checks).find(q => q.key === h.wait);

/* What nobody has read yet: every place once, and places that one reading settles together once, as that reading. */
function waitingOf(c) {
  const by = Object.fromEntries(asksOf(c).map(q => [q.key, q])), seen = new Set(), out = [];
  for (const h of c.hits.filter(isOpen)) {
    const q = by[h.wait];
    if (!q) out.push(h);
    else if (!seen.has(q.key)) { seen.add(q.key); out.push(q); }
  }
  return out;
}

/* Under the count of places that need a reading: how many of them are settled, and by whom. */
function whoSettled(s) {
  const all = s.fail + s.look;
  if (s.proved === undefined) return `${s.answered} of ${all} have a written answer, places that break a rule included`;
  const by = [[s.answered, "with a written answer"], [s.provedAlone, "proved by the code alone"], [s.grouped, "settled by one reading of several places"]].filter(x => x[0]);
  return `${all === s.look ? "" : `Of ${all} places, those that break a rule included: `}${by.map(x => x.join(" ")).join(", ")}${by.length ? ". " : ""}${s.waiting ? `${s.waiting} not settled yet${s.open < s.waiting ? `: ${plural(s.open, "reading")} would settle ${s.waiting === 1 ? "it" : "them"}` : ""}` : all ? "All are settled" : "nothing to read"}`;
}

/* Who wrote the answer of a place, when somebody did. The proof of the code has its own box, with its own chip. */
const whoWrote = h => h.answer && h.answer.state ? originChip(h.answer.from || "builder") : "";

/* Under a place: the proof, or the line the scan stopped at, or why it is a note, and the other places the same reading settles. */
function howSettled(h) {
  let s = "";
  if (h.marked && h.proof) s += `<p class="small">The check marks this as a broken rule, and the code shows that it holds here.</p>`;
  if (h.proof) s += proofBlock(h.proof);
  if (h.noteWhy) s += proofBlock(h.noteWhy);
  if (h.stuck && h.sev !== "note") {
    const some = h.stuck.of ? `<p class="small muted">${h.stuck.settled} of the ${h.stuck.of} lines of this place are settled by the code. This is the first that is not.</p>` : "";
    const box = some + proofBlock(h.stuck);
    s += isOpen(h) && !h.wait ? box : `<details class="small"><summary class="muted">Why the code alone does not settle it</summary>${box}</details>`;
  }
  const q = askFor(h);
  if (q) s += `<p class="small ask-link">${icon("note", 14)} One reading settles it together with ${plural(q.places.length - 1, "other place")}: <a href="#/checks/${enc(q.rule)}">${said(q.asks)}</a></p>`;
  return s;
}

/* The answer that was written about a place, in the words of who wrote it. No answer: that is said, once, and nothing is asked. */
function writtenAnswer(h) {
  const a = h.answer || {};
  if (a.state) return `<div class="written${a.stale ? " stale" : ""}">${a.note ? `<p>${ticked(a.note)}</p>` : ""}<p class="small muted">${a.at ? `Written on ${esc(a.at)}${a.by ? ` by ${esc(a.by)}` : ""}.` : a.by ? `Written by ${esc(a.by)}.` : "Written without a date."}${a.stale ? " The code changed after that, so this answer does not count now." : ""}</p></div>`;
  return isOpen(h) && h.sev === "fail" ? `<p class="small muted">No reason is written down.</p>` : "";
}

/* One reading for several places: what it has to find out, why one is enough, every place it settles, and what was written. */
function askBlock(q) {
  const places = q.places.map(k => D.checks.hits.find(h => h.key === k)).filter(Boolean);
  const row = h => `<li>${h.fn != null ? fnLink(h.fn) : esc(h.contract || h.file)} <a class="small muted" href="${codeHref(h.file, h.line)}">line ${h.lines.length > 1 ? h.lines.join(", ") : h.line}</a> <span class="rule-id">${esc(h.rule)}</span>${h.answer && h.answer.state && !h.answer.stale ? " " + hitState(h) : ""}</li>`;
  return `<div class="card ask" id="ask-${esc(q.key)}"><div class="item">
    <div class="head"><span class="rule-id">${q.rules.map(esc).join(", ")}</span><span class="title">One reading for ${plural(q.places.length, "place")}</span>${hitState(q)}${whoWrote(q)}</div>
    <p class="ask-words">${said(q.asks)}</p>
    <p class="small muted">${said(q.why)}</p>
    <p class="small">One reading of ${q.fns.map(i => `${fnLink(i)}`).join(" and ")} settles every place below that has no answer of its own. It counts until this code changes.</p>
    <details class="small"><summary class="muted">The ${plural(places.length, "place")}</summary><ul class="ask-places">${places.map(row).join("")}</ul></details>
    ${writtenAnswer(q)}</div></div>`;
}
