/* What stands under three questions of CROPS that the contracts answer by themselves: every way out as commands for a
   terminal ("No website needed"), every limit on a loss ("Largest loss stated"), and every field of an event that says
   more than the call did ("What it publishes"). The answers are written by server/direct.py, loss.py and publishes.py.
   Loaded after origin.js and before crops.js: `sidesOf(question)` is "" for every other question. The Copy buttons are
   answered in projects.js. Helpers (esc, st, plural, fnLink, codeHref) are in app.js, `said` in origin.js. */
"use strict";

const sidesOf = q => (q.items && q.items.length && SIDES[q.id] ? `<div class="told">${SIDES[q.id](q.items)}</div>` : "");

// a line of the code: what it shows, with a link to its place
const sidePlace = (file, line, text) => (file ? `<a class="small muted" href="${codeHref(file, line)}">${esc(file)}:${line}</a>${text ? `<a class="codeline" href="${codeHref(file, line)}">${highlightSol(text)}</a>` : ""}` : "");
// the first `n` as they are, the rest behind one line to open
function sideList(rows, n, what) {
  if (rows.length <= n + 1) return rows.join("");
  return rows.slice(0, n).join("") + `<details class="told-more"><summary>Show ${rows.length - n} more ${what}</summary>${rows.slice(n).join("")}</details>`;
}

/* ── No website needed: a way out, its reads and its call ── */
const SIDE_WORDS = [
  ["$ME", "your own address"], ["$RPC", "the address of any Ethereum node"], ["$ACCOUNT", "the name of a wallet that `cast` keeps on your computer: `cast` asks for its password, and no key is typed or shown"],
  ["$FROM", "the block the contract was put on the chain in"],
];
function sideCommand(w) {
  if (!w.call) return "";
  const text = [...w.reads, w.call].join("\n");
  const line = (c, what) => `<span class="told-say"># ${esc(what)}</span>\n${esc(c)}`;
  return `<div class="told-cmd"><pre tabindex="0" aria-label="The commands of ${esc(w.name)}">${w.reads.map((c, i) => line(c, w.reads.length > 1 ? `read ${i + 1}` : "read")).concat(line(w.call, w.reads.length ? "then send" : "send")).join("\n")}</pre>
    <button type="button" class="btn" data-copy="${esc(text)}" aria-label="Copy the commands of ${esc(w.name)}">Copy</button></div>`;
}
function sideArgs(w) {
  if (!w.args.length) return w.stuck ? "" : `<p class="small muted">It takes no argument.</p>`;
  return `<ul class="told-args">${w.args.map(a => {
    const stuck = a.place === "stuck", at = a.at && a.at[0];
    return `<li${stuck ? ' class="stuck"' : ""}><span><code>${esc(a.name || "(no name)")}</code> <span class="muted small">${esc(a.type || "")}</span></span><span>${stuck ? `<b>Not decided.</b> ${said(a.says)}` : said(a.says)}${at ? ` <a class="small muted" href="${codeHref(at, a.at[1])}">${esc(at)}:${a.at[1]}</a>` : ""}</span></li>`;
  }).join("")}</ul>`;
}
function sideWay(w) {
  const state = w.forContract ? st("quiet", "\u25cb", "for a contract only") : w.stuck ? st("warning", "?", "not decided") : st("good", "\u2713", "every argument is placed");
  const s = w.stuck, at = s && s.at;
  return `<details class="told-way"><summary><span class="mono">${esc(w.name)}</span>${state}</summary><div class="told-body">
    <p class="small">${fnLink(w.fn, w.sig || w.name)}</p>
    ${w.forContract ? `<p class="small">It calls the caller back or takes back what it lent in the same call, so only a contract can use it. It is not counted.</p>` : ""}
    ${s ? `<p>${s.param ? `The reader could not place <code>${esc(s.param)}</code>: ` : ""}${said(s.why)}.</p>${at ? sidePlace(at[0], at[1], at[2]) : ""}` : ""}
    ${w.forContract ? "" : sideArgs(w)}${sideCommand(w)}</div></details>`;
}
function sideWays(items) {
  const own = items.filter(w => !w.forContract), done = own.filter(w => !w.stuck), stuck = own.filter(w => w.stuck), other = items.filter(w => w.forContract);
  const part = (title, xs) => (xs.length ? `<h5>${esc(title)} <span class="muted">${xs.length}</span></h5>${sideList(xs.map(sideWay), 8, "functions")}` : "");
  return part("Written out in full", done) + part("Not decided", stuck) + part("Only a contract can call it", other) +
    (done.length ? `<p class="small muted told-words">The commands are for <span class="mono">cast</span>, the terminal tool of Foundry. ${SIDE_WORDS.map(([k, v]) => `<code>${esc(k)}</code> is ${said(v)}`).join("; ")}. A name such as <code>$VAULT</code> is the address of that contract, and any other name is what the line before it printed, or what you choose.</p>` : "");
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

const SIDES = { "C-SITE": sideWays, "S-LOSS": sideLimits, "P-PUBLISH": sideFields };
