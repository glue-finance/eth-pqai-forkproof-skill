/* "Only you can say this": the facts that are in no contract, in no run of the tests and in no file of the folder.

   The server prepares each of them as a whole sentence, filled in from what the folder shows (server/saying.py,
   `D.say`). A person confirms the sentence, picks its second wording, or writes their own words in its place: one click,
   and the answer is kept in `.forkproof/dependencies.json`. A word in capitals is a blank only they can fill in, and a
   sentence that still holds one cannot be confirmed. Another project's review, and a published website, show the lines
   and no button. Helpers: esc, icon, st, plural, load, main (app.js), originChip, said (origin.js). */
"use strict";

const sayLines = () => (D && D.say) || [];
const sayOwn = () => !D.of && !!D.token;                                // this app's own project: it can be written
const sayMarked = (s, blank) => (blank || []).reduce((h, w) => h.split(esc(w)).join(`<mark class="say-blank">${esc(w)}</mark>`), said(s));

/* where a person writes their own words: the reason, and the answer or the day when the line keeps one */
function sayEditor(l, other) {
  const v = other ? l.or : l, pick = a => `<option value="${a}"${v.answer === a ? " selected" : ""}>${a[0].toUpperCase() + a.slice(1)}</option>`;
  return `<div class="say-edit" hidden>
    ${v.answer !== undefined ? `<label>The answer to "${esc(l.titles[0])}" <select data-say-field="answer">${["yes", "partly", "no"].map(pick).join("")}</select></label>` : ""}
    ${v.since !== undefined ? `<label>Since which day <input type="date" data-say-field="since" value="${/^\d{4}-\d\d-\d\d$/.test(v.since) ? esc(v.since) : ""}"></label>` : ""}
    <label>In your words<textarea data-say-field="why" rows="3" aria-label="Your own words">${esc(v.why || v.says)}</textarea></label>
    <div class="row"><button type="button" class="btn on" data-say-do="save">Save these words</button><button type="button" class="btn" data-say-do="close">Cancel</button></div></div>`;
}
function sayWording(l, other) {
  const v = other ? l.or : l, blank = (v.blank || []).length > 0, own = sayOwn();
  const act = !own ? "" : blank ? (l.own ? `<button type="button" class="btn on" data-say-do="edit">Fill it in</button>` : "")
    : `<button type="button" class="btn on" data-say-do="yes">${other ? "Confirm this one" : "Confirm"}</button>${l.own ? `<button type="button" class="btn" data-say-do="edit">Correct it</button>` : ""}`;
  const body = `<p class="say-line">${sayMarked(v.says, v.blank)}</p>${act ? `<div class="row">${act}</div>` : ""}${own && l.own ? sayEditor(l, other) : ""}`;
  return other ? `<details class="say-wording say-alt" data-other="1"><summary>Or say it another way</summary>${body}</details>`
    : `<div class="say-wording" data-other="">${body}${l.needs ? `<p class="small muted say-needs">What you have to know to say it: ${said(l.needs)}.</p>` : ""}</div>`;
}
function sayRow(l) {
  return `<li class="say-row" data-say="${esc(l.id)}"><div class="say-q">${l.titles.map(t => `<span>${esc(t)}</span>`).join("")}<a class="small muted" href="#/crops/${esc(l.id[0])}">on the CROPS page</a></div>
    ${sayWording(l, false)}${l.or ? sayWording(l, true) : ""}<p class="say-error small" role="alert" hidden></p></li>`;
}
/* the box of the Overview. Nothing waits: one line that says so, and who answered the rest */
function onlyYou() {
  const ls = sayLines();
  if (!D.say) return "";                                                // a review made with an older version has none
  const head = `<div class="say-head">${originChip("builder")}<h2>Only you can say this</h2></div>`;
  if (!ls.length) return `<section class="card say-box done">${head}<p class="lead">Nothing waits for you here. Every other answer of these pages comes from the code, a run of the tests, a file of the folder, or a note an AI wrote after reading a place.</p></section>`;
  return `<section class="card say-box" id="only-you">${head}
    <p class="lead">${plural(ls.length, "fact")} that ${ls.length === 1 ? "is" : "are"} in no contract, in no run of the tests and in no file of this folder. Each line is filled in from what the folder shows${sayOwn() ? ": confirm it, or correct it. The answer is kept in <span class=\"mono\">.forkproof/dependencies.json</span>, under your name" : ""}.</p>
    <ol class="say-list">${ls.map(sayRow).join("")}</ol></section>`;
}
/* under a question of the CROPS page: the same line, where the answer is read */
function onlyLine(q) {
  const l = sayLines().find(x => x.ids.includes(q.id));
  return l && q.confirm ? `<div class="told say-inline"><p class="small">${originChip("builder")} One line waits for you:</p><ol class="say-list">${sayRow(l)}</ol></div>` : "";
}

async function sayDo(b) {
  const row = b.closest("[data-say]"), part = b.closest(".say-wording"), edit = part.querySelector(".say-edit"), err = row.querySelector(".say-error");
  const act = b.dataset.sayDo;
  if (act === "edit") { edit.hidden = false; edit.querySelector("textarea").focus(); return; }
  if (act === "close") { edit.hidden = true; return; }
  const body = { id: row.dataset.say, other: !!part.dataset.other };
  if (act === "save") for (const f of edit.querySelectorAll("[data-say-field]")) body[f.dataset.sayField] = f.value;
  let r;
  try {
    r = await (await fetch("/api/say", { method: "POST", headers: { "Content-Type": "application/json", "X-Review-Token": D.token }, body: JSON.stringify(body) })).json();
  } catch (e) { r = { ok: false, error: "The app does not answer." }; }
  if (!r.ok) { err.textContent = r.error || "Nothing was written."; err.hidden = false; return; }
  row.classList.add("kept");
  row.innerHTML = `<p class="small">${st("good", "\u2713", "Kept")} The page reads the project again, and this line leaves the list.</p>`;
  const y = main().scrollTop;
  await load();
  main().scrollTop = y;
}
if (typeof document !== "undefined") document.addEventListener("click", e => { const b = e.target.closest("[data-say-do]"); if (b) sayDo(b); });
