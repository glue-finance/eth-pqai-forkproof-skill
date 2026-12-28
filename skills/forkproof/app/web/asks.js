/* Audit checks: who settled a place, and the one question several places wait for together.
   The server says both (answered.py): a hit carries `proof`, `stuck`, `noteWhy`, `answer` and `wait`, and `checks.asks` holds
   the questions. This file draws them. A written answer is always shown, also where the code now proves the same.
   Helpers: st, esc, fnLink, codeHref, plural, hitState, isOpen (app.js), originChip, proofBlock, said (origin.js). */
"use strict";

const asksOf = c => c.asks || [];                                        // a review made with an older version has none
const askFor = h => asksOf(D.checks).find(q => q.key === h.wait);

/* What still waits for a person: every place once, and places that wait for the same thing once, as that question. */
function waitingOf(c) {
  const by = Object.fromEntries(asksOf(c).map(q => [q.key, q])), seen = new Set(), out = [];
  for (const h of c.hits.filter(isOpen)) {
    const q = by[h.wait];
    if (!q) out.push(h);
    else if (!seen.has(q.key)) { seen.add(q.key); out.push(q); }
  }
  return out;
}

/* Under the count of places to read: how many of all the places that ask something are settled, and by whom. */
function whoSettled(s) {
  const all = s.fail + s.look;
  if (s.proved === undefined) return `${s.answered} of ${all} answered, places that break a rule included`;
  const by = [[s.answered, "with a written answer"], [s.provedAlone, "proved by the code alone"], [s.grouped, "settled by one answer for several places"]].filter(x => x[0]);
  return `${all === s.look ? "" : `Of ${all} places, those that break a rule included: `}${by.map(x => x.join(" ")).join(", ")}${by.length ? ". " : ""}${s.waiting === 1 ? "1 waits" : s.waiting ? `${s.waiting} wait${s.open < s.waiting ? `, as ${plural(s.open, "question")}` : ""}` : all ? "None waits" : "nothing to answer"}`;
}

/* Who wrote the answer of a place, when somebody did. The proof of the code has its own box, with its own chip. */
const whoWrote = h => h.answer && h.answer.state ? originChip(h.answer.from || "builder") : "";

/* Under a place: the proof, or where the reader stopped, or why it is a note, and the question it waits for. */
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
  if (q) s += `<p class="small ask-link">${icon("note", 14)} ${isOpen(h) ? "It waits, with" : "Asked together with"} ${plural(q.places.length - 1, "other place")}${isOpen(h) ? ", for one answer" : ""}: <a href="#/checks/${enc(q.rule)}">${said(q.asks)}</a></p>`;
  return s;
}

/* Where an answer is written. `own`: the place is settled without one, so the box stays closed until somebody opens it. */
function answerBox(h, own) {
  const a = h.answer || {};
  const says = a.state ? `<span class="muted small">answered ${esc(a.at || "")}${a.by ? ` from ${esc(a.by)}: confirm it, or change it here` : ""}</span>` : "";
  if (D.of) return a.note ? `<p class="site-answer">${esc(a.note)}</p>` : "";
  const box = `<div class="answer"><textarea placeholder="Why it is right here, or what is wrong. One reading per sentence." aria-label="Your answer">${esc(a.note || "")}</textarea>
      <div class="row"><button type="button" class="btn ${a.state === "ok" && !a.stale ? "on" : ""}" data-answer="ok">It is right, for the reason written</button>
      <button type="button" class="btn ${a.state === "issue" && !a.stale ? "on" : ""}" data-answer="issue">It is an issue</button>
      ${a.state ? `<button type="button" class="btn" data-answer="">Clear</button>${says}` : ""}</div></div>`;
  return own && !a.state ? `<details class="small"><summary class="muted">Write an answer for this place alone</summary>${box}</details>` : box;
}

/* One question for several places: its words, why it is asked once, every place it settles, and the box for the answer. */
function askBlock(q) {
  const places = q.places.map(k => D.checks.hits.find(h => h.key === k)).filter(Boolean);
  const row = h => `<li>${h.fn != null ? fnLink(h.fn) : esc(h.contract || h.file)} <a class="small muted" href="${codeHref(h.file, h.line)}">line ${h.lines.length > 1 ? h.lines.join(", ") : h.line}</a> <span class="rule-id">${esc(h.rule)}</span>${h.answer && h.answer.state && !h.answer.stale ? " " + hitState(h) : ""}</li>`;
  return `<div class="card ask" id="ask-${esc(q.key)}"><div class="item" data-key="${esc(q.key)}" data-hash="${esc(q.hash)}">
    <div class="head"><span class="rule-id">${q.rules.map(esc).join(", ")}</span><span class="title">One question for ${plural(q.places.length, "place")}</span>${hitState(q)}${whoWrote(q)}</div>
    <p class="ask-words">${said(q.asks)}</p>
    <p class="small muted">${said(q.why)}</p>
    <p class="small">Read ${q.fns.map(i => `${fnLink(i)}`).join(" and ")}. One answer settles every place below that has none of its own. It is asked again when this code changes.</p>
    <details class="small"><summary class="muted">The ${plural(places.length, "place")}</summary><ul class="ask-places">${places.map(row).join("")}</ul></details>
    ${answerBox(q)}</div></div>`;
}
