/* What stands under two questions of CROPS that the contracts answer by themselves: every limit on a loss ("Largest loss
   stated"), and every field of an event that says more than the call did ("What it publishes"). The answers are written
   by server/loss.py and publishes.py. Loaded after origin.js and before crops.js: `sidesOf(question)` is "" for every
   other question. Helpers (esc, st, plural, fnLink, codeHref) are in app.js, `said` in origin.js. */
"use strict";

const sidesOf = q => (q.items && q.items.length && SIDES[q.id] ? `<div class="told">${SIDES[q.id](q.items)}</div>` : "");

// a line of the code: what it shows, with a link to its place
const sidePlace = (file, line, text) => (file ? `<a class="small muted" href="${codeHref(file, line)}">${esc(file)}:${line}</a>${text ? `<a class="codeline" href="${codeHref(file, line)}">${highlightSol(text)}</a>` : ""}` : "");
// the first `n` as they are, the rest behind one line to open
function sideList(rows, n, what) {
  if (rows.length <= n + 1) return rows.join("");
  return rows.slice(0, n).join("") + `<details class="told-more"><summary>Show ${rows.length - n} more ${what}</summary>${rows.slice(n).join("")}</details>`;
}

/* ── Largest loss stated: each limit, its number and who can move it ── */
function sideLimit(x) {
  const [kind, glyph, label] = x.kind === "apart" ? ["quiet", "\u25cb", "booked apart, no limit"] : x.kind === "account" ? ["quiet", "\u25cb", "one account only"] : x.whole ? ["good", "\u2713", "a limit"] : ["warning", "~", "a limit with a gap"];
  return `<li><p>${st(kind, glyph, label)} ${said(x.says)}.</p>${x.notes.length ? `<ul>${x.notes.map(n => `<li>${said(n)}</li>`).join("")}</ul>` : ""}${sidePlace(x.file, x.line, x.text)}
    ${x.writers.length ? `<p class="small">Who writes the maximum: ${x.writers.map(w => `<a class="mono" href="${codeHref(w.file, w.line)}">${esc(w.name)}</a>`).join(", ")}</p>` : ""}
    <p class="small muted">${x.kind === "apart" ? "Paid out by" : "Asked in"} ${x.calls.slice(0, 6).map(n => `<span class="mono">${esc(n)}</span>`).join(", ")}${x.calls.length > 6 ? ` and ${x.calls.length - 6} more` : ""}</p></li>`;
}
const sideLimits = items => `<ul class="told-rows">${sideList(items.map(sideLimit), 6, "limits and entries")}</ul>`;

/* ── What it publishes: the fields that are not public anyway ── */
function sideField(r) {
  return `<li><p>${r.verdict === "adds" ? st("warning", "~", "says more than the call") : st("quiet", "?", "not decided")} <span class="mono">${esc(r.event ? `${r.event}.${r.field}` : r.calls[0] || "")}</span>: ${said(r.why)}.</p>
    ${sidePlace(r.file, r.line, r.text)}<p class="small muted">In a call of ${r.calls.slice(0, 5).map(n => `<span class="mono">${esc(n)}</span>`).join(", ")}${r.calls.length > 5 ? " and others" : ""}</p></li>`;
}
const sideFields = items => `<ul class="told-rows">${sideList(items.map(sideField), 8, "fields")}</ul>`;

const SIDES = { "S-LOSS": sideLimits, "P-PUBLISH": sideFields };
