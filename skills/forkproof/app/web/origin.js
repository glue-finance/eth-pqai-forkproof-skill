/* Who answered a question: the chip beside every answer, and the lines an automatic answer rests on.
   The five kinds and their words come from the server (D.origins, origin.py). Helpers (esc, codeHref, highlightSol) are
   in app.js and md.js. */
"use strict";

// a sentence the server wrote, with names between backticks: the names are set in code type
const said = s => esc(s).replace(/`([^`]+)`/g, '<span class="mono">$1</span>');

const ORIGIN_GLYPH = { code: "\u2261", run: "\u25B6", folder: "\u25A4", ai: "\u2726", builder: "\u270E" };

/* The chip: "Proved by the code", "Seen in a run", ... One kind, one colour, one glyph: never colour alone. */
function originChip(kind) {
  const k = ((D && D.origins) || []).find(x => x.id === kind);
  if (!k) return "";
  return `<span class="origin origin-${esc(k.id)}" title="${esc(k.says)}"><i aria-hidden="true">${ORIGIN_GLYPH[k.id] || ""}</i>${esc(k.title)}</span>`;
}

/* The lines a proof rests on: each one says what it shows and links to its place in the code. */
function proofLines(lines) {
  if (!lines || !lines.length) return "";
  return `<ol class="proof">` + lines.map(l => `<li><span class="proof-says">${said(l.says || "")}</span>` +
    (l.file ? (/\.(sol|vy)$/.test(l.file) ? ` <a class="small muted" href="${codeHref(l.file, l.line)}">${esc(l.file)}${l.line ? ":" + l.line : ""}</a>`
      : ` <span class="small muted mono">${esc(l.file)}${l.line > 1 ? ":" + l.line : ""}</span>`) : "") +
    (!l.text ? "" : /\.(sol|vy)$/.test(l.file || "") ? `<a class="codeline" href="${codeHref(l.file, l.line)}">${highlightSol(l.text)}</a>` : `<span class="codeline">${esc(l.text)}</span>`) + `</li>`).join("") + `</ol>`;
}

/* One automatic answer: its chip, its sentence and its lines; or, when the reader could not decide, the one line it
   could not follow. `open`: show the lines at once (a short proof), else behind "Show the lines". */
function proofBlock(p, open) {
  if (!p) return "";
  if (p.decided === false) {
    const s = p.stuck || {};
    return `<div class="proofbox stuck"><span class="st warning"><i aria-hidden="true">?</i>not decided</span>
      <p class="small">The scan could not follow one step: ${said(s.says || "")}</p>${proofLines([Object.assign({}, s, { says: "the line it stopped at" })])}</div>`;
  }
  const n = (p.lines || []).length;
  return `<div class="proofbox">${originChip(p.from || "code")}<p class="proof-sentence">${said(p.says || "")}</p>` +
    (open || n <= 2 ? proofLines(p.lines) : `<details class="small"><summary class="muted">Show the ${n} lines it rests on</summary>${proofLines(p.lines)}</details>`) + `</div>`;
}
