/* The page "CROPS". First the level: how many of the four properties hold, from 0 to 4, with one plant for each; its
   shape says the rating, and the rating always stands beside it in words. The answers come from server/crops.py. Then
   what the contracts wait for, and the contracts of other projects they work with, from server/depend.py. Loaded before app.js. */
"use strict";

const CROPS = {
  good: ["good", "\u2713"], medium: ["warning", "~"], bad: ["critical", "\u00d7"], unknown: ["quiet", "?"], transparent: ["quiet", "\u25cb"],
  yes: ["good", "\u2713", "Yes"], partly: ["warning", "~", "Partly"], no: ["critical", "\u00d7", "No"],
};
const cropsSt = (key, label) => st(CROPS[key][0], CROPS[key][1], label || CROPS[key][2] || "Not decided yet");

const PETALS = [0, 72, 144, 216, 288].map(a => `<ellipse cx="24" cy="8.6" rx="3.9" ry="5" transform="rotate(${a} 24 15)"/>`).join("");
const PLANTS = {
  good: `<path class="stem" d="M24 47V20"/><path d="M24 38c-8 1-12-3-13-9 7-1 12 3 13 9Zm0-5c8 1 12-3 13-9-7-1-12 3-13 9Z"/>${PETALS}<circle class="heart" cx="24" cy="15" r="3.4"/>`,
  medium: `<path class="stem" d="M24 47V31"/><path d="M24 42c-6 .6-9-2-10-7 6-.6 9 2 10 7Zm0-3c6 .6 9-2 10-7-6-.6-9 2-10 7Z"/><path d="M24 18c4 4 5 7 5 10a5 5 0 0 1-10 0c0-3 1-6 5-10Z"/>`,
  bad: `<path class="stem" d="M25 47c0-9 1-15-6-15-4 0-6 2-6 6"/><path d="M13 37c3 1 4 4 3 8-4-.6-6-4-3-8Z"/><path d="M25 43c5-2 8-1 10 2-4 2-7 1-10-2Z"/>`,
  unknown: `<path class="dash" d="M24 45v-7m0-2c0-4 5-4 5-8s-9-5-10 0"/>`,
};
function plant(rating, label) {
  const shape = PLANTS[rating] || PLANTS.good;      // fully transparent: the whole flower, drawn as an outline
  return `<svg class="plant ${esc(rating)}" viewBox="0 0 48 54" role="img" aria-label="${esc(label)}"><ellipse class="soil" cx="24" cy="48" rx="15" ry="3.6"/>${shape}</svg>`;
}
const garden = c => `<ul class="garden">${c.properties.map(p => `<li>${plant(p.rating, `${p.title}: ${p.ratingTitle}`)}<b>${esc(p.title)}</b>${cropsSt(p.rating, p.ratingTitle)}</li>`).join("")}</ul>`;
const cropsValue = c => `<span class="crops-level" aria-label="${c.level} of ${c.of}"><b>${c.level}</b><span>/ ${c.of}</span></span>`;
const pips = c => `<span class="pips" aria-hidden="true">${Array.from({ length: c.of }, (_, i) => `<i class="${i < c.level ? "on" : ""}"></i>`).join("")}</span>`;
const away = (href, text, cls = "") => `<a class="${cls}" href="${esc(href)}" target="_blank" rel="noopener">${esc(text)}</a>`;
// a sentence the server wrote, with names between backticks: the names are set in code type
const ticked = s => esc(s).replace(/`([^`]+)`/g, '<span class="mono">$1</span>');

// on the overview
const cropsTile = () => `<a class="card tile crops-tile" href="#/crops">
    <h2 class="caption">${icon("crops", 21)}CROPS level ${cropsValue(D.crops)}${icon("arrow")}</h2>
    <p>${esc(D.crops.line)}</p>
    ${garden(D.crops)}
  </a>`;

/* one question of a property: what was found, and behind it who found it, where, and how to raise it. An answer somebody wrote
   stands beside what the code alone says. One that says more than the code shows is `other`: it is named, and counts for nothing */
const SAYS = { yes: "yes", partly: "partly", no: "no", unknown: "not decided" };
function otherAnswer(o) {
  const who = o.from === "ai" ? "An AI" : "The builder", why = String(o.why || "").trim();
  return `<div class="told"><details class="look-other"><summary class="muted small">${who} wrote another answer. It does not count</summary>
    ${why ? `<p>${/^[a-z]/.test(why) ? `It does not count, because ${ticked(why)}` : ticked(why)}</p>` : ""}
    <p class="muted">${originChip(o.from || "builder")} What was written: "${SAYS[o.answer] || esc(o.answer || "")}"${o.text ? `. ${ticked(o.text)}` : ""}</p>${proofLines(o.lines)}</details></div>`;
}
function cropsItem(q) {
  const how = q.makes === "good" ? ["ok", "\u2713"] : q.makes === "bad" ? ["bad", "\u00d7"] : q.makes === "transparent" ? ["open", "\u25cb"] : q.makes === "unknown" ? ["open", "?"] : q.answer === "yes" ? ["ok", "\u2713"] : ["minus", "\u2013"];
  return `<details class="look ${how[0]}"><summary><i aria-hidden="true">${how[1]}</i><span><b>${esc(q.title)}${q.answer === "yes" ? "" : `: ${SAYS[q.answer] || "not decided"}`}.</b> ${ticked(q.text)}</span></summary>
    <dl class="kv"><dt>The question</dt><dd>${esc(q.q)}</dd>
      <dt>Who answered</dt><dd>${q.answer === "unknown" ? "nobody yet" : originChip(q.from || "code") || "this review does not say"}${q.said && (q.lines || []).length ? ` The lines it names:${proofLines(q.lines)}` : ""}</dd>
      ${q.said && (q.scan !== q.answer || q.scanText !== q.text) ? `<dt>What the scan alone says</dt><dd>${q.scan === "unknown" ? "" : originChip(q.scanFrom || "code")} ${cropsSt(q.scan)} ${ticked(q.scanText || "")}</dd>` : ""}
      ${q.id === "C-KEY" && D.crops.powers ? `<dt>The proof</dt><dd>${originChip("code")} <a href="#/crops/keys">What each key can do, value by value, with the lines</a></dd>` : ""}
      ${q.fns.length ? `<dt>Where</dt><dd>${[...new Set(q.fns)].map(id => fnLink(id)).join(", ")}</dd>` : ""}
      ${q.answer === "yes" || q.retired || !q.raise ? "" : `<dt>How to raise it</dt><dd>${ticked(q.raise)}</dd>`}
      ${q.retired ? `<dt>No longer asked</dt><dd>This question is about something outside the code of the contracts: a website, a server, the public address of the source or a deployment. Newer versions of Forkproof ask about the contracts alone.</dd>` : ""}
      ${q.own ? `<dt>Whose question</dt><dd>This skill's own. ETHBEAT's guide does not name it.</dd>` : ""}</dl>
    ${q.other ? otherAnswer(q.other) : ""}${q.proof ? `<div class="told">${q.said && q.proof.says && q.proof.says === q.scanText ? proofLines(q.proof.lines) : proofBlock(q.proof)}</div>` : ""}${q.folder ? `<div class="told">${proofBlock(q.folder)}</div>` : ""}${sidesOf(q)}</details>`;
}
function cropsProperty(p, c) {
  const counted = p.questions.filter(q => q.counts), holds = counted.filter(q => q.makes === "good"), lowers = counted.filter(q => q.makes !== "good"), aside = p.questions.filter(q => !q.counts);
  const privacy = p.id === "P" ? `<details class="look ${c.features.length ? "ok" : "open"}"><summary><i aria-hidden="true">${c.features.length ? "\u2713" : "\u25cb"}</i><span><b>Privacy features in the code: ${c.features.length || "none found"}.</b> ${c.features.length ? esc(c.features.map(x => x.title).join(", ")) : "The scan looks for a shielded set, encrypted amounts, stealth addresses, zero-knowledge proofs, commit and reveal, and transactions somebody else can send."}</span></summary>
      ${c.features.length ? `<dl class="kv">${c.features.map(x => `<dt>${esc(x.title)}</dt><dd>${esc(x.text)}<br>${x.places.map(s => `<a class="mono small" href="${codeHref(s.file, s.line)}">${esc(s.short)}</a>`).join(", ")}</dd>`).join("")}</dl>` : ""}</details>` : "";
  return `<section class="card crops-part" id="crops-${esc(p.id)}">${plant(p.rating, `${p.title}: ${p.ratingTitle}`)}
    <div class="crops-title"><h3>${esc(p.title)}</h3>${cropsSt(p.rating, p.ratingTitle)}<p>${esc(p.plain)}</p></div>
    <div class="crops-share" ${tipOf(`${holds.length} of ${counted.length} questions hold`)}>${counted.map(q => `<i class="${q.makes === "good" ? "good" : q.makes === "bad" ? "critical" : q.makes === "medium" ? "warning" : "none"}"></i>`).join("")}<span>${holds.length} of ${counted.length}</span></div>
    <div class="crops-cols"><div><h4>What holds</h4>${holds.map(cropsItem).join("") || none("Nothing yet.")}</div>
      <div><h4>${p.rating === "transparent" ? "What it does not claim" : "What lowers the rating"}</h4>${lowers.map(cropsItem).join("") || none("Nothing was found.")}${privacy}${aside.length ? `<h4 class="aside">Looked at too. It does not change the level</h4>${aside.map(cropsItem).join("")}` : ""}</div></div></section>`;
}
/* A folder of the source folder that was read as test code, or that is only named like it: said with what was read. */
function asideNote() {
  const a = D.index.aside || {}, out = (a.aside || []).concat(a.kept || []);
  return out.length ? `<div class="notice">${originChip("code")} <b>What was read as the app.</b><ul>${out.map(x => `<li class="small">${ticked(x.says)}</li>`).join("")}</ul></div>` : "";
}

function cropsPart() {
  const c = D.crops, ix = D.index, own = Object.values(ix.contracts).filter(x => x.where === "src" && x.kind === "contract").length;
  return `<header class="sky"><svg class="sun" viewBox="0 0 120 120" aria-hidden="true"><circle cx="60" cy="60" r="56" opacity=".28"/><circle cx="60" cy="60" r="25"/>${Array.from({ length: 12 }, (_, i) => `<path d="M60 22v-9" transform="rotate(${30 * i} 60 60)"/>`).join("")}</svg>
      <h1>CROPS</h1><p>How this project's contracts do on the four CROPS values: censorship resistance, open source, privacy and security.</p>
      <div class="powered">${icon("crops", 17)}<span>Powered by ${away(c.source.url, "ETHBEAT's public CROPS criteria")}</span><em>A preview, not a review by ETHBEAT</em></div></header>
    <div class="card crops-row"><div class="who"><span class="logo">${icon("cube", 22)}</span><div><b>${esc(ix.project.name)}</b><span>${plural(own, "contract")}, ${plural(ix.entryPoints.length, "entry point")}</span></div></div>
      <div class="plants">${c.properties.map(p => `<a href="#/crops/${esc(p.id)}"${tipOf(`${p.title}: ${p.ratingTitle}`)}><abbr title="${esc(p.title)}">${esc(p.letters)}</abbr>${plant(p.rating, `${p.title}: ${p.ratingTitle}`)}<span>${esc(p.ratingTitle)}</span></a>`).join("")}</div>
      <div class="total"><span>CROPS level</span>${cropsValue(c)}${pips(c)}</div></div>
    <div class="card crops-say">${icon("crops", 18)}<p>${esc(c.line)}</p></div>
    ${asideNote()}
    ${c.upgradeable ? `<div class="notice bad">${ticked(c.properties[0].questions.find(q => q.id === "C-UPGRADE").text)} It counts against two of the four, censorship resistance and security: whoever can replace the code can take every other answer back.</div>` : ""}
    ${c.refused.length ? `<div class="notice bad">Not counted, in the answers written in the project's file: ${ticked(c.refused.join("; "))}</div>` : ""}
    <div class="crops-ask"><div><b>This page is a preview made on your computer</b><p>This app read the project's own contracts, its files and the answers written in them, by the published criteria, as far as they are about contracts. A token people bring and another protocol are not rated here. It is no audit, and no promise that funds are safe. It says nothing about any deployment: ETHBEAT reviews projects that are live, and lists none with a Bad rating.</p></div>${away(c.source.submit, "Ask ETHBEAT for a review", "ask")}</div>
    <h2>What the ratings mean</h2>
    <p class="lead">The shape and the colour of each plant say how the project does on a property. The level is the number of properties that are Good, from 0 to 4.</p>
    <div class="card ratings">${c.ratings.map(r => `<div>${plant(r.id, r.title)}<b>${esc(r.title)}</b><p>${esc(r.text)}</p></div>`).join("")}</div>
    <h2>The four properties</h2>
    <p class="lead">What was found in this project, question by question. Open a line to see where it was read and how to raise it. The four properties come from ${away(c.mandate.url, c.mandate.title)}.</p>
    ${c.properties.map(p => cropsProperty(p, c)).join("")}
    ${powersPart()}`;
}

/* ── what the contracts wait for, and what they work with ── */
/* The contracts in the middle; the further a ring, the less the chain itself decides. One numbered mark for each thing. */
function orbit(list, order) {
  const rings = order.filter(k => list.some(x => x.class === k)), C = 170, step = rings.length > 3 ? 32 : 40;
  let svg = `<svg class="orbit" viewBox="0 0 340 340" role="img" aria-label="What the contracts work with and wait for, by how far it is from the chain. The list beside it says the same.">`;
  rings.forEach((k, i) => { svg += `<circle class="ring ${k}" cx="${C}" cy="${C}" r="${62 + i * step}"/>`; });
  svg += `<circle class="core" cx="${C}" cy="${C}" r="38"/><g transform="translate(${C - 13} ${C - 21})">${icon("cube", 26)}</g><text x="${C}" y="${C + 20}">the code</text>`;
  rings.forEach((k, i) => {
    const xs = list.filter(x => x.class === k), r = 62 + i * step;
    xs.forEach((x, j) => {
      const a = (-90 + 47 * i + 360 * j / xs.length) * Math.PI / 180, px = (C + r * Math.cos(a)).toFixed(1), py = (C + r * Math.sin(a)).toFixed(1);
      const shape = k === "chain" ? `<rect x="-12" y="-12" width="24" height="24" rx="6"/>` : k === "key" ? `<rect x="-11" y="-11" width="22" height="22" rx="4" transform="rotate(45)"/>` : `<circle r="13"/>`;
      svg += `<g class="n ${k}" transform="translate(${px} ${py})"${tipOf(`${x.n}. ${x.title}${x.say ? `: ${x.say}` : ""}`)}>${shape}<text y="4">${x.n}</text></g>`;
    });
  });
  return svg + "</svg>";
}
function dependsPart() {
  const d = D.depend, kinds = Object.fromEntries(d.kinds.map(k => [k.id, k])), classes = Object.fromEntries(d.classes.map(c => [c.id, c]));
  const used = d.items.map(i => i.kind).filter(k => kinds[k].class !== "self" || k === "clock");
  const order = d.classes.map(c => c.id).filter(k => k !== "self");          // a review of an older version has one class more
  const mut = d.entries.filter(e => e.mutating), free = mut.filter(e => e.open && (e.top === "self" || e.top === "chain"));
  const list = [];
  for (const k of order) {
    for (const i of d.items.filter(i => i.class === k)) list.push({ class: k, title: kinds[i.kind].title, count: i.entries.length, say: `${i.entries.length} of ${d.entries.length} entry points` });
    for (const x of d.declared.filter(x => x.class === k)) list.push({ class: k, title: x.title, declared: true, say: x.required ? "written in the project's file" : "written in the project's file, not needed by a user" });
  }
  list.forEach((x, i) => { x.n = i + 1; });
  const parts = list.length ? `<div class="card orbit-card">${orbit(list, order)}<div class="orbit-list">${order.filter(k => list.some(x => x.class === k)).map(k => `<h4>${classDot(k)} ${esc(classes[k].title)}</h4>${bars(list.filter(x => x.class === k).map(x => ({ html: `<b class="num-tag">${x.n}</b>${esc(x.title)}`, value: x.count || 0, show: x.declared ? "written" : String(x.count), cls: `of-${k}`, tip: x.say })), { plain: true, wide: true, max: d.entries.length || 1 })}`).join("")}
      <p class="small muted" style="margin:10px 0 0">The bar and the number: how many of the ${plural(d.entries.length, "entry point")} touch it. A contract of another project is no part of this review.</p></div></div>`
    : `<div class="card">${st("good", OKG, "The contracts work with nothing outside their own code.")}</div>`;
  const needing = d.entries.filter(e => used.some(k => e.tags[k])), waits = d.entries.filter(e => used.some(k => e.tags[k] && ["offchain", "key"].includes(kinds[k].class)));
  const matrix = numbers([{ n: d.entries.length, label: "entry points" }, { n: waits.length, label: "wait for something off-chain or answer a key" }, { n: d.entries.length - waits.length, label: "wait for nobody" }])
    + longList({ id: "needs", rows: needing.concat(d.entries.filter(e => !needing.includes(e))), noun: ["entry point", "entry points"], text: e => `${e.short} ${whoMay(e)} ${used.filter(k => e.tags[k]).map(k => kinds[k].title).join(" ")}`, find: "Find an entry point, or what it touches",
      wrap: [`<div class="card tablecard"><table class="matrix"><thead><tr><th>Entry point</th><th>Who may call</th>${used.map(k => `<th class="rot">${classDot(kinds[k].class)} ${esc(kinds[k].title)}</th>`).join("")}</tr></thead><tbody>`, "</tbody></table></div>"],
      row: e => `<tr><td>${fnLink(e.fn)}${e.mutating ? "" : ' <span class="muted small">read</span>'}</td><td class="small">${esc(whoMay(e))}</td>
      ${used.map(k => e.tags[k] ? `<td data-tip="${esc(e.tags[k].map(t => t.what).filter((x, i, a) => a.indexOf(x) === i).slice(0, 5).join("; "))}"><i class="dot ${esc(kinds[k].class)}"></i><span class="sr">yes</span></td>` : `<td class="muted">&middot;</td>`).join("")}</tr>` });
  /* an entry point that pays somebody: a way out, an exchange, a way in that pays something back, a key's own payment */
  const flowOf = e => e.flow || (e.open ? "out" : "key"), paid = { caller: "the caller", named: "a receiver the caller names", owner: "the owner of the entry", stored: "a stored address", unknown: "an address the scan could not place" };
  const goes = e => { const m = (e.money || [])[0], f = flowOf(e); return (f === "in" ? "takes value in, and can pay back " : f === "swap" ? "takes value in, and pays " : "pays ") + (m ? paid[m.dest] || m.dest : "value out") + (m && m.sure === false ? " (not sure)" : ""); };
  const wayCard = e => {
    const key = flowOf(e) === "key", needs = e.needs.filter(n => !(n.kind === "role" && key)), fine = !needs.length && !key;
    return `<div class="way ${fine ? "fine" : "held"}"><span class="stop">${icon("user", 17)}${esc(key ? e.guard : whoMay(e))}</span><span class="stop">${fnLink(e.fn, e.short.split(".").pop())}</span>
      <span class="gate">${needs.length ? needs.map(n => `<span class="chip"${tipOf(n.what && n.kind !== "role" ? n.what : "")}>${classDot(n.class)}${esc(n.title)}</span>`).join("") : fine ? st("good", OKG, "no off-chain part and no key of this app") : st("warning", "?", "the key that may call it")}</span>
      <span class="stop"${tipOf((e.money || []).map(m => `${m.in}, line ${m.line}: ${m.what}`).slice(0, 3).join("; "))}>${icon("coin", 17)}${esc(goes(e))}</span>${e.runs.length ? `<small>It works with: ${esc(e.runs.map(x => `${x.title} (${x.whats.join(", ")})`).join("; "))}</small>` : ""}</div>`; };
  const isFine = e => flowOf(e) !== "key" && !e.needs.length;
  const wayList = (id, xs) => longList({ id, rows: xs.filter(e => !isFine(e)).concat(xs.filter(isFine)), row: wayCard, noun: ["entry point", "entry points"], few: 6, step: 60,
    text: e => `${e.short} ${goes(e)} ${e.needs.map(n => n.title).join(" ")}`, find: "Find a function, or what it needs", wrap: ['<div class="card ways">', "</div>"] });
  const group = (title, say, xs) => (xs.length ? `<h3>${esc(title)} <span class="muted small">${xs.length}</span></h3><p class="small muted">${esc(say)}</p>${wayList("ways-" + title.split(" ")[0].toLowerCase(), xs)}` : "");
  const outs = d.exits.filter(e => ["out", "swap"].includes(flowOf(e))), ins = d.exits.filter(e => flowOf(e) === "in"), keyed = d.exits.filter(e => flowOf(e) === "key");
  const ways = d.exits.length ? (outs.length ? numbers([{ n: outs.length, label: "ways out" }, { n: outs.filter(isFine).length, label: "need no off-chain part and no key of this app", tone: "good" },
      { n: outs.filter(e => !isFine(e)).length, label: "need a part or a key that somebody controls", tone: outs.some(e => !isFine(e)) ? "serious" : "" }]) + wayList("ways-out", outs)
      : `<div class="card"><p style="margin:0">No entry point pays the caller, a receiver the caller names or the owner of an entry.</p></div>`)
    + group("Ways in that can pay something back", "They take value in from their caller, by what they pull and by their names, and pay it something: change, a reward. They count as ways in.", ins)
    + group("Payments a key makes", "Only the key named can call them, and they send value to an address.", keyed)
    : `<div class="card"><p style="margin:0">No entry point of these contracts pays the caller, a receiver the caller names or the owner of an entry.</p></div>`;
  const sections = d.classes.filter(c => c.id !== "self").map(c => {
    const items = d.items.filter(i => i.class === c.id), decl = d.declared.filter(x => x.class === c.id);
    if (!items.length && !decl.length) return `<h2>${classDot(c.id)} ${esc(c.title)}</h2><div class="card">${st("good", OKG, "Nothing of this kind was found in the contracts.")}</div>`;
    return `<h2>${classDot(c.id)} ${esc(c.title)}</h2><p class="lead">${esc(c.text)}${c.id === "chain" && projectsOf(false).length ? ` <a href="#/crops/depends">The projects these contracts belong to</a>` : ""}</p><div class="card">
      ${items.map(i => { const k = kinds[i.kind]; return `<details class="fold"><summary><span class="title" style="font-weight:600">${esc(k.title)}</span><span class="muted small">${esc(i.whats.slice(0, 3).join(", "))}${i.whats.length > 3 ? ", ..." : ""}</span></summary><div class="body">
        <dl class="kv">${(i.here || []).length ? `<dt>In this app</dt><dd>${i.here.map(ticked).join("<br>")}</dd>` : ""}<dt>What it means</dt><dd>${esc(k.means)}</dd><dt>If it stops</dt><dd>${esc(k.stops)}</dd><dt>What it can do</dt><dd>${esc(k.power)}</dd><dt>How to harden it</dt><dd>${esc(k.harden)} <a href="#/ref/${enc(k.ref)}">Read more</a></dd>
        <dt>Where</dt><dd>${i.places.slice(0, 14).map(p => `<a class="mono small" href="${codeHref(p.file, p.line)}">${esc(p.short)}:${p.line}</a> <span class="muted small">${esc(p.what)}</span>`).join("<br>")}${i.places.length > 14 ? `<br><span class="muted small">and ${i.places.length - 14} more</span>` : ""}</dd>
        <dt>Entry points that touch it</dt><dd>${i.entries.map(id => fnLink(id)).join(", ") || "none"}</dd></dl></div></details>`; }).join("")}
      ${decl.map(x => `<details class="fold"><summary><span style="font-weight:600">${esc(x.title)}</span><span class="chip">written in the project's file</span>${x.required ? "" : '<span class="chip">not needed by a user</span>'}</summary><div class="body"><dl class="kv">
        <dt>What it does</dt><dd>${esc(x.what || "not said")}</dd><dt>If it stops</dt><dd>${esc(x.stops || "not said")}</dd><dt>What it can do</dt><dd>${esc(x.power || "not said")}</dd>
        <dt>Who runs it</dt><dd>${esc(x.operator || "not said")}</dd><dt>How it is hardened</dt><dd>${esc(x.harden || "not said")}</dd><dt>Used by</dt><dd class="mono small">${esc((x.used || []).join(", ") || "not said")}</dd></dl></div></details>`).join("")}</div>`;
  }).join("");
  return `<h2 id="parts" class="part-title">On-chain and off-chain</h2>
    <p class="lead">What the contracts wait for besides their own code, and the contracts of other projects they work with. Only the app's own contracts are reviewed and rated: a token people bring and another protocol are named here, and nothing is counted against the app for what their code does.</p>
    <div class="grid ${d.ladder.length > 2 ? "g4" : "g2"} asks">${d.ladder.map(q => `<div class="card ${q.yes === null ? "" : q.yes ? "yes" : "no"}">${q.yes === null ? st("quiet", "-", "Not decided") : q.yes ? st("good", OKG, "Yes") : st("warning", "?", "No")}<b>${esc(q.q)}</b><span class="small muted">${ticked(q.because.join(", "))}</span></div>`).join("")}</div>
    <div class="card crops-say">${icon("layers", 18)}<p>${ticked(d.headline)}</p></div>
    ${parts}
    ${dependsOn()}
    ${d.missing.length ? `<div class="notice bad">The project's file <span class="mono">.forkproof/dependencies.json</span> names functions that are not in the code: ${esc(d.missing.join("; "))}</div>` : ""}
    ${d.unknownKinds.length ? `<div class="notice bad">The project's file <span class="mono">.forkproof/dependencies.json</span> uses kinds this map does not know, so they are not shown: ${esc(d.unknownKinds.join("; "))}</div>` : ""}
    <h2>The ways out, and what each needs</h2>
    <p class="lead">${ticked(d.exitsLine)} The list is every entry point that pays the caller, a receiver the caller names or the owner of an entry. A payment into a fixed contract (a pool, another protocol) is no way out and is not listed. A way out that waits for a feed, a signature, a message or a key can be held by whoever controls that part: that is the first design question of the app.</p>
    ${ways}
    <h2>Entry points that need no off-chain part and no key of this app</h2>
    <div class="card"><p style="margin:0">${free.length ? `${free.length <= 12 ? free.map(e => fnLink(e.fn)).join(", ") + "." : `<b>${plural(free.length, "entry point")}.</b>`} Anyone may call them, and no feed, signature, bot or key of this app can stop them. If every way out of the app is in this list, nobody can hold a user's funds by stopping a feed or a bot, or with a key of this app: if the team disappeared, they would still land.`
      : "No entry point that changes state is free of off-chain parts and keys."}</p>
      ${free.length > 12 ? `<details class="small" style="margin-top:8px"><summary class="muted">Show the ${free.length} names</summary><p style="margin:6px 0 0">${free.map(e => fnLink(e.fn)).join(", ")}</p></details>` : ""}</div>
    <h2>Entry point by entry point</h2>
    <p class="lead">A mark means the entry point touches that thing, itself or through a function it runs. Point at a mark to see where.</p>
    ${matrix}
    <div class="legend" style="margin-top:8px">${d.classes.map(c => `<span>${classDot(c.id)}${esc(c.title)}</span>`).join("")}</div>
    ${sections}
    ${d.roles.length ? `<h2>The keys, one by one</h2><div class="card tablecard"><table><thead><tr><th>The caller is compared with</th><th>What that is</th><th>What it alone can call</th></tr></thead><tbody>
      ${d.roles.map(r => `<tr><td class="mono">${esc(r.who)}</td><td class="small">${esc(r.kind === "unknown" ? (r.why ? "not decided: " + r.why : "an address fixed for good; the code does not say who holds it") : r.kind === "setup" ? "a setup key: every function it can call works once" : r.list ? "the addresses on a stored list" + ((r.filled || []).length ? ", which " + r.filled.join(", ") + " fills" : "") : "an address somebody holds")}</td><td>${r.entries.map(id => fnLink(id)).join(", ")}</td></tr>`).join("")}</tbody></table></div>
      ${D.crops.powers ? `<p class="small"><a href="#/crops/keys">What each key can do at most, value by value</a></p>` : ""}` : ""}
    ${(d.callers || []).length ? `<h2>Contracts that call it</h2><p class="lead">No key: the caller is compared with a contract. A part of the app calls another part; a fixed contract of another protocol calls back. A person never calls these, so nobody is kept out by them.</p><div class="card tablecard"><table><thead><tr><th>The caller is compared with</th><th>What that is</th><th>What it alone can call</th></tr></thead><tbody>
      ${d.callers.map(r => `<tr><td class="mono">${esc(r.who)}</td><td class="small">${esc(r.kind === "app" ? "a contract of the app" : "a fixed contract of another protocol, calling back")}</td><td>${r.entries.map(id => fnLink(id)).join(", ")}</td></tr>`).join("")}</tbody></table></div>` : ""}
    ${(d.steps || []).length ? `<h2>Steps somebody can press</h2><p class="lead">Named like a step (a harvest, a settlement, a rotation). One is needed only when another person's call reads a value that only steps compute.</p><div class="card tablecard"><table><thead><tr><th>Step</th><th>Who may press it</th><th>Does it pay whoever presses</th><th>Who waits for it</th></tr></thead><tbody>
      ${d.steps.map(x => `<tr><td>${fnLink(x.fn)}</td><td class="small">${esc(x.who === "anyone" ? "anyone" : x.holders.join(", ") || "a key")}</td><td class="small">${x.paid === true ? "yes" : x.paid === "unknown" ? "it pays somebody the scan could not name, so whether that is its caller is not decided" : "no payment to its caller was found"}</td><td class="small">${x.waits.length ? x.waits.map(w => `${fnLink(w.fn)} <span class="muted">reads ${esc(w.reads)}</span>`).join(", ") : "nothing was found waiting for it"}</td></tr>`).join("")}</tbody></table></div>` : ""}`;
}

function pageCrops(parts, m) {
  m.innerHTML = `<div class="page crops-page">${cropsPart()}${dependsPart()}</div>`;
  const to = parts[1] && $(parts[1] === "parts" ? "#parts" : `#crops-${CSS.escape(parts[1])}`);
  if (to) requestAnimationFrame(() => to.scrollIntoView());
}
