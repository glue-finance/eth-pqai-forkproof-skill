/* On the page "Auditors": what the code itself says about a row. The answer it gives with its proof, the line that leaves a
   row to a person, and the tests to read first. The data is `D.auditors.auto` (server/rowanswers.py), one entry for each kind
   of row, and the row's own `key`, `byCode`, `listed` and `propose`. Loaded after origin.js, used by auditors.js. */
"use strict";

const autoOf = r => (r.key && ((D.auditors || {}).auto || {})[r.key]) || null;

/* The chip in the line of a row that only the code answers. */
const autoChip = r => r.byCode ? originChip((autoOf(r)?.proof || {}).from || "code") : "";

/* The tests that ran the code a row is about, the best first. They are no answer. */
function autoTests(r, tests) {
  if (!r.propose || !r.propose.length) return "";
  const li = ([name, ran]) => { const t = tests.get(name); return `<li>${t ? `<a class="mono" href="${codeHref(t.file, t.line)}">${esc(name)}</a>` : `<span class="mono">${esc(name)}</span>`} <span class="small muted">runs <span class="mono">${esc(ran)}</span>${t && t.notice ? `: ${ticked(t.notice.split("\n")[0])}` : ""}</span></li>`; };
  return `<p class="small"><b>Tests that ran the code in question.</b> Read the test before you write ALREADY SAFE: it ran this code, and that does not say what it asserts.</p><ol class="proof">${r.propose.map(li).join("")}</ol>`;
}

/* Everything the code says about one row of the list `x`. */
function autoAnswer(x, r, tests) {
  const a = autoOf(r);
  let out = "";
  if (a && a.proof) {
    out = r.byCode ? proofBlock(a.proof) : `<p class="small muted">${r.state === a.state ? "The code says the same by itself" : "What the code says about this row by itself"}:</p>${proofBlock(a.proof)}`;
  } else if (a && a.found) {
    const f = a.found, at = `<a class="mono" href="${codeHref(f.file, f.line)}">${esc(f.file)}:${f.line}</a>`;
    const has = `${f.sure ? "the code has" : "the code could have"} ${esc(f.title)}: ${at}, ${said(f.what)}`;
    if (r.state === "na") out = `<p class="small muted">This answer was written, and the code alone does not give it: ${has}.</p>`;
    else if (r.state === "open" && r.listed === false) out = `<p>The code does not answer this row, because ${has}. The row has no line in <span class="mono">${esc(x.file)}</span> yet: <span class="mono">npx forkproof auditors --start</span> writes it.</p>`;
    else if (r.state === "open") out = `<p class="small">The code does not answer this row, because ${has}.</p>`;
  } else if (a && a.stuck && r.state === "open") {
    const s = a.stuck.stuck;
    out = `<p class="small">The code does not answer this row: ${said(s.says)}.</p>${proofLines([{ ...s, says: "the place" }])}`;
  }
  return out + (r.state === "open" ? autoTests(r, tests) : "");
}
