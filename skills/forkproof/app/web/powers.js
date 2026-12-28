/* On the page "CROPS": what each key can really do, and what the person who opens something can do to the people who
   join it. Every stored value a key can write was followed to the lines that read it (server/powers.py, which reads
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

/* one stored value: what it can do in one sentence; behind it, who writes it and the lines the sentence rests on */
function pwValue(v) {
  const stuck = v.answer === "unknown" && (v.stuck || []).length;
  const writers = [...new Set((v.writers || []).map(w => w.entry))];
  return `<details class="look ${pwLook(v.answer)}"><summary><i aria-hidden="true">${PW_ANSWER[v.answer][1]}</i><span><b><span class="mono">${esc(v.name)}</span>: ${esc(v.title.toLowerCase())}${v.once ? ", set once" : ""}.</b> ${said(v.says)}</span></summary>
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
    ${vals.length ? `<details class="pw-list"${vals.length <= 3 ? " open" : ""}><summary>The ${plural(vals.length, "value")}, with the lines each answer rests on</summary>${vals.map(pwValue).join("")}</details>` : ""}</section>`;
}

/* one family of entries anybody (or only the project) can open: can other people put value under it, and what then */
function pwFamily(u) {
  const tag = u.project ? st("critical", "\u00d7", "counts as a power of the project") : u.joined ? st("warning", "~", "other people join it") : st("good", "\u2713", "only concerns its holder");
  const items = u.items || [];
  return `<section class="card pw-key"><div class="pw-head"><b class="mono">${esc(u.family)}</b>${tag}</div>
    <p>${said(u.says)}</p>
    ${u.joined && !u.project ? `<dl class="kv pw-three"><dt>Their deposit</dt><dd>${said(u.deposit)}</dd><dt>What they already earned</dt><dd>${said(u.earned)}</dd>
      <dt>Their way out</dt><dd>${said(u.wayOut)}</dd><dt>Can the holder give it up</dt><dd>${said(u.giveUp)}</dd></dl>` : ""}
    ${items.length ? `${pwBar(items, "The holder's settings, by what they can do to the people who joined")}
      <details class="pw-list"><summary>The ${plural(items.length, "setting")}, with the lines each answer rests on</summary>${items.map(pwValue).join("")}</details>` : ""}
    ${(u.names || []).length ? `<p class="small muted">${u.joined ? "Settings that change nothing for the people who joined" : "The settings"}: ${u.names.slice(0, 24).map(n => `<span class="mono">${esc(n)}</span>`).join(", ")}${u.names.length > 24 ? ` and ${u.names.length - 24} more` : ""}.</p>` : ""}</section>`;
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
    <p class="lead">What the person who opens something can do to the people who join it. Anybody can open such an entry, so its holder is a user: none of this is a power of the project, and none of it changes the rating.</p>
    <div class="card pw-sum">${originChip("code")}<div class="pw-nums"><div><b>${mine.filter(u => u.joined).length}</b><span>kinds of entry other people join</span></div><div><b>${mine.filter(u => !u.joined).length}</b><span>only concern their holder</span></div></div></div>
    ${mine.map(pwFamily).join("")}`;
  return keys + users;
}
