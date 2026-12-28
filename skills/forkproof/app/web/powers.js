/* On the page "CROPS": what each key can really do, and what the holder of one entry among many can set (a user, no key).
   Every stored value a key can write was followed to the lines that read it (server/powers.py, which reads
   server/follow.py); a sentence here says what the key can do, and its lines are the proof. Numbers and a bar first, the
   lists closed. Helpers (esc, st, seg, legend, plural, fnLink) are in app.js, the proof lines in origin.js. Loaded
   before app.js. */
"use strict";

const PW_ANSWER = {
  no: ["critical", "\u00d7", "lowers the rating"], unknown: ["quiet", "?", "not decided"],
  partly: ["warning", "~", "limited"], none: ["good", "\u2713", "lowers nothing"],
};
const pwSt = (a, label) => st(PW_ANSWER[a][0], PW_ANSWER[a][1], label || PW_ANSWER[a][2]);
const pwLook = a => (a === "no" ? "bad" : a === "partly" ? "minus" : a === "none" ? "ok" : "open");

/* how many of a list of judged values give each answer: the numbers, the bar and its legend */
function pwCount(list) {
  const n = { no: 0, unknown: 0, partly: 0, none: 0 };
  for (const v of list) n[v.answer] = (n[v.answer] || 0) + 1;
  return [["critical", n.no, "lower the rating"], ["quiet", n.unknown, "not decided"], ["warning", n.partly, "limited"], ["good", n.none, "lower nothing"]];
}
const pwBar = (list, label) => { const p = pwCount(list); return seg(p, label) + legend(p.filter(x => x[1])); };

/* the settings of one entry's holder, who is a user: the same answers in other words and colours, because none of them is a
   power of the project and none of them lowers the rating */
const PW_AMONG = { no: ["warning", "~", "reach other people, with no limit read"], unknown: PW_ANSWER.unknown, partly: ["warning", "~", "reach other people, in part"], none: ["good", "\u2713", "change nothing for them"] };
function pwAmongBar(list) {
  const n = k => list.filter(v => v.answer === k).length;
  const p = [["warning", n("no") + n("partly"), "reach other people"], ["quiet", n("unknown"), "not decided"], ["good", n("none"), "change nothing for them"]];
  return seg(p, "What the holder of an entry can set, by what it does to other people") + legend(p.filter(x => x[1]));
}

/* one stored value: what it can do in one sentence; behind it, who writes it and the lines the sentence rests on */
function pwValue(v, among) {
  const stuck = v.answer === "unknown" && (v.stuck || []).length;
  const writers = [...new Set((v.writers || []).map(w => w.entry))];
  return `<details class="look ${among && v.answer === "no" ? "minus" : pwLook(v.answer)}"><summary><i aria-hidden="true">${(among ? PW_AMONG : PW_ANSWER)[v.answer][1]}</i><span><b><span class="mono">${esc(v.name)}</span>: ${esc(v.title.toLowerCase())}${v.once ? ", set once" : ""}.</b> ${said(v.says)}</span></summary>
    <div class="pw-proof">${originChip("code")}
      ${writers.length ? `<p class="small muted">Written by ${writers.slice(0, 6).map(id => fnLink(id)).join(", ")}${writers.length > 6 ? ` and ${writers.length - 6} more` : ""}. Read in ${plural(v.reads, "place")}.</p>` : ""}
      ${stuck ? `<p class="small"><b>The ${v.stuck.length === 1 ? "line" : "lines"} it could not follow</b></p>${proofLines(v.stuck)}<p class="small"><b>What it followed</b></p>` : ""}
      ${proofLines((v.lines || []).filter(l => l.cls !== "open"))}
      ${(v.also || []).length ? `<p class="small muted">The same value is also read in milder ways, which change nothing above.</p>` : ""}</div></details>`;
}

/* one key: the strongest thing it can do, the calls only it can make that move value by themselves, then its values */
function pwKey(k, byId) {
  const vals = k.values.map(id => byId[id]).filter(Boolean);
  const acts = (k.acts || []).map(a => Object.assign({}, a.line, { says: a.line.says }));
  const kind = k.kind === "unknown" ? (k.why ? "not decided: " + k.why : "an address fixed for good; the code does not say who holds it")
    : k.list ? "the addresses on a stored list" + ((k.filled || []).length ? ", which " + k.filled.join(", ") + " fills" : "") : "an address somebody holds";
  return `<section class="card pw-key"><div class="pw-head"><b class="mono">${esc(k.who)}</b>${pwSt(k.answer)}<span class="small muted">${esc(kind)}</span></div>
    <p>${vals.length || acts.length ? `At most: <b>${esc(k.title.toLowerCase())}</b>.` : "It writes no stored value that another call reads."} ${plural(vals.length, "stored value")} can be written with it${k.entries.length ? `, through ${plural(k.entries.length, "call")}` : ""}.</p>
    ${vals.length ? pwBar(vals, `The values the key ${k.who} can write, by what they can do`) : ""}
    ${acts.length ? `<div class="pw-proof">${originChip("code")}<p class="small"><b>What its own calls do by themselves</b></p>${proofLines(acts)}</div>` : ""}
    ${vals.length ? `<details class="pw-list"${vals.length <= 3 ? " open" : ""}><summary>The ${plural(vals.length, "value")}, with the lines each answer rests on</summary>${vals.map(v => pwValue(v)).join("")}</details>` : ""}</section>`;
}

/* one family of entries: who can open one, what its holder can set, and what other people's calls do with it */
function pwFamily(u) {
  const names = l => l.slice(0, 5).map(n => `<span class="mono">${esc(n)}</span>`).join(", ") + (l.length > 5 ? ` and ${l.length - 5} more` : "");
  const items = u.items || [], mine = !u.project;
  const tag = u.project ? pwSt(u.answer, u.answer === "unknown" ? "who opens it is not decided" : "counts as a power of the project")
    : u.reaches ? st("quiet", "i", "other people's calls read it") : st("good", "\u2713", "only concerns its holder");
  return `<section class="card pw-key"><div class="pw-head"><b class="mono">${esc(u.family)}</b>${tag}</div>
    <p>${mine && u.makers.length ? `Anybody can open one: ${names(u.makers)}. ` : ""}${said(u.says)}</p>
    ${u.shared ? `<p>${st("critical", "\u00d7", "reaches every entry")} ${said(u.shared)} Look at it as a possible finding.</p>` : ""}
    ${u.reaches && mine ? `<dl class="kv pw-three"><dt>What other people pay or get</dt><dd>${said(u.earned)}</dd>${/^No place/.test(u.deposit) ? "" : `<dt>A deposit they keep here</dt><dd>${said(u.deposit)}</dd>`}
      <dt>Calls that can be refused</dt><dd>${said(u.refuses)}</dd><dt>Can the holder give it up</dt><dd>${said(u.giveUp)}</dd></dl>` : ""}
    ${items.length ? `${mine ? pwAmongBar(items) : pwBar(items, "What the holder of such an entry can set, by what it can do")}
      <details class="pw-list"><summary>The ${plural(items.length, "setting")}, with the lines each answer rests on</summary>${items.map(v => pwValue(v, mine)).join("")}</details>` : ""}
    ${(u.names || []).length ? `<p class="small muted">${u.reaches ? "Settings that change nothing for other people" : "The settings"}: ${u.names.slice(0, 24).map(n => `<span class="mono">${esc(n)}</span>`).join(", ")}${u.names.length > 24 ? ` and ${u.names.length - 24} more` : ""}.</p>` : ""}
    ${mine && (u.steps || []).length ? `<p class="small muted">Written by a step that other people's calls run too, so nothing the holder picks: ${names(u.steps)}.</p>` : ""}
    ${mine && (u.passes || []).length ? `<p class="small muted">Its holder can hand the entry over: ${names(u.passes)}.</p>` : ""}</section>`;
}

/* the two sections, after the four properties */
function powersPart() {
  const pw = D.crops.powers;
  if (!pw) return "";
  if (!pw.ok && !(pw.values || []).length) {
    return `<h2 id="crops-keys">What each key can do</h2><div class="notice">${originChip("code")} Not decided: ${esc(pw.why || "the values of this project were not followed")}. Nothing is concluded from it.</div>`;
  }
  const byId = Object.fromEntries(pw.values.map(v => [v.id, v]));
  const mine = (pw.users || []).filter(u => !u.project), theirs = (pw.users || []).filter(u => u.project);
  const p = pwCount(pw.values), c = pw.count || {};
  const keys = `<h2 id="crops-keys">What each key can do</h2>
    <p class="lead">Every stored value a key of the project can write was followed to every line that reads it, across the contracts. The sentence says what the key can do with it at most. Open a value to see the lines.</p>
    <div class="card pw-sum">${originChip("code")}
      <div class="pw-nums">${p.map(x => `<div><b>${x[1]}</b><span>${esc(x[2])}</span></div>`).join("")}<div><b>${plural(pw.keys.length, "key")}</b><span>${plural(pw.values.length, "value")} followed through ${(c.functions || 0).toLocaleString("en-US")} functions</span></div></div>
      ${pwBar(pw.values, "The stored values a key can write, by what they can do")}
      ${pw.ok ? "" : `<p class="small">${st("quiet", "?", "not decided")} ${esc(pw.why)}</p>`}
      ${(pw.lost || []).length ? `<details class="small"><summary class="muted">${plural(pw.lost.length, "line")} this reader does not follow. A value one of them touches is said "not decided"</summary>${proofLines(pw.lost.slice(0, 30).map(l => ({ file: l.file, line: l.line, text: l.text, says: l.why })))}</details>` : ""}</div>
    ${pw.keys.map(k => pwKey(k, byId)).join("") || `<div class="card">${none("No key was found: nobody can write a stored value that other people's calls read.")}</div>`}
    ${theirs.map(pwFamily).join("")}`;
  const users = !mine.length ? "" : `<h2 id="crops-users">Between users</h2>
    <p class="lead">What the holder of one entry among many can set: a pool somebody opened, a position, a program, a lock. The holder is a user like everybody else, so none of this is a power of the project and none of it changes the rating. It is here so that people can read it before they use an entry somebody else holds.</p>
    <div class="card pw-sum">${originChip("code")}<div class="pw-nums"><div><b>${mine.filter(u => u.reaches).length}</b><span>kinds of entry other people's calls read</span></div><div><b>${mine.filter(u => !u.reaches).length}</b><span>only concern their holder</span></div></div>
      ${(mine.find(u => /^No place/.test(u.deposit || "")) || {}).deposit ? `<p class="small muted">Whether a holder's setting reaches a deposit somebody else keeps is not decided here: no place where a person keeps a deposit of their own was recognised in this code.</p>` : ""}</div>
    ${mine.map(pwFamily).join("")}`;
  return keys + users;
}
