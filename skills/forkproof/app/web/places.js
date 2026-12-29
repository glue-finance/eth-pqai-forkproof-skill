/* The page "Repository": where each kind of thing is, as the project keeps it, how that is known, and where a new one goes.
   Forkproof moves nothing and copies nothing, so this page is a map and never a folder of its own. */
"use strict";

Object.assign(ICONS_MORE, {
  places: "M12 21s7-6.2 7-11.5A7 7 0 0 0 5 9.5C5 14.8 12 21 12 21ZM12 12a2.6 2.6 0 1 0 0-5.2 2.6 2.6 0 0 0 0 5.2Z",
  gate: "M5 21V6l7-3 7 3v15M5 21h14M9 21v-7h6v7M9 9h6",
  tools: "M14.5 6.5a4 4 0 0 0-5.3 5L3 17.7 6.3 21l6.2-6.2a4 4 0 0 0 5-5.3l-2.6 2.6-2.4-.6-.6-2.4Z",
});
const PLACE_KIND = { unit: "pink", invariant: "view", gas: "entry", live: "quiet", symbolic: "ink" };
const placeRow = key => D.places.rows.find(r => r.key === key) || { at: [] };
/* one place: a folder of tests opens its suites, a document its text, a file of code its lines */
function placeLink(x) {
  const at = x.at, dir = at.replace(/\/$/, "");
  const to = /\.md$/i.test(at) && D.docs.docs.some(d => d.path === at) ? `#/doc/${enc(at)}` : D.index.files[at] ? codeHref(at, 1) : at.endsWith("/") && book().folders.has(dir) ? `#/tests/f/${enc(dir)}` : "";
  return to ? `<a class="mono" href="${to}">${esc(at)}</a>` : `<span class="mono">${esc(at)}</span>`;
}
const placeMore = x => `${plural(x.more, "more place")}, with ${plural(x.n, "file")}`;
/* the places of one kind, each with how much of it is there */
const placeList = (r, say) => `<ul class="place-list">${r.at.map(x => (x.at ? `<li>${placeLink(x)}${say(x) ? `<span class="small muted">${esc(say(x))}</span>` : ""}</li>` : `<li><span class="muted">${esc(placeMore(x))}</span></li>`)).join("")}</ul>`;
const placeCard = (sign, r, say, foot = "") => `<div class="card place"><div class="caption">${icon(sign, 18)}${esc(r.title)}</div>${r.at.length ? placeList(r, say) : `<p class="small muted">None was found in this repository.</p>`}${r.how ? `<p class="small muted place-how">How this is known: ${esc(r.how)}.</p>` : ""}${foot}</div>`;

/* the tests: a line for each kind, as long as it has tests, with its folders and the place of the next one */
function placeTests(rows) {
  const n = r => r.at.reduce((a, x) => a + (x.tests || 0), 0), top = Math.max(1, ...rows.map(n));
  return `<div class="card place-tests">${rows.map(r => `<div class="place-kind"><div><b>${esc(r.title)}</b><small class="muted">${esc(r.what)}</small></div>
    <div><span class="b-track"><i class="${esc(PLACE_KIND[r.key] || "tone")}" style="width:${100 * n(r) / top}%"></i></span><b class="place-n">${longCount(n(r))}</b></div>
    <div>${r.at.length ? placeList(r, x => `${plural(x.tests || 0, "test")}${x.at.endsWith("/") ? ` in ${plural(x.n, "file")}${x.among ? ", among others" : ""}` : ""}`) : `<span class="muted">none yet</span>`}</div>
    <div class="small"><span class="muted">A new one goes into</span> <span class="mono">${esc(r.new)}</span><small class="muted">${esc(r.why.charAt(0).toUpperCase() + r.why.slice(1))}.</small></div></div>`).join("")}</div>`;
}
function placeHomes() {
  const h = D.places.homes, rows = Object.keys(h).filter(F).map(id => ({ f: F(id), h: h[id] }));
  if (!rows.length) return "";
  const fresh = rows.filter(r => r.h.new).length;
  return `<h2>Where a new test of each entry point goes</h2>
    <p class="lead">The file that is most about it: a test that calls few functions counts for more than one that calls many. ${fresh ? `For ${fresh} of ${rows.length} no file fits yet, and the path is the one a new file gets here.` : "Every entry point has one already."}</p>
    ${longList({ id: "places-homes", rows, noun: ["entry point", "entry points"], find: "Find an entry point", first: 6, text: r => `${r.f.short} ${r.h.file}`, key: r => r.f.id,
      wrap: docTable(["Entry point", "Goes into", "Why"], "place-homes"),
      row: r => `<tr><td>${fnLink(r.f.id)}</td><td class="mono">${D.index.files[r.h.file] ? `<a href="${codeHref(r.h.file, 1)}">${esc(r.h.file)}</a>` : esc(r.h.file)} ${r.h.new ? st("quiet", "+", "a new file") : ""}</td><td class="small muted">${esc(r.h.why.charAt(0).toUpperCase() + r.h.why.slice(1))}.</td></tr>` })}`;
}
/* what the map says that a person or an AI should know: two files for one thing, a folder nobody read, a map that is old */
function placeNotes(p) {
  const out = [];
  const note = (title, body) => out.push(`<div class="notice version-note warn">${icon("places", 20)}<div><b>${title}</b>${body}</div></div>`);
  if (p.changed.length) note("The kept map is older than the repository.", `<ul class="version-list">${p.changed.slice(0, 8).map(x => `<li>${esc(x)}</li>`).join("")}</ul>`);
  if (p.twice.length) note("Two files look like one thing.", `<ul class="version-list">${p.twice.slice(0, 8).map(x => `<li>${tick(x.what.charAt(0).toUpperCase() + x.what.slice(1))}: <span class="mono">${esc(x.ours)}</span>, which came with Forkproof, and <span class="mono">${esc(x.own)}</span>, the project's own</li>`).join("")}</ul>`);
  if (p.stray.length) note(`${plural(p.stray.length, "Solidity file is", "Solidity files are")} in no folder of contracts or tests.`, `<p>Nothing on these pages looked at ${p.stray.length === 1 ? "it" : "them"}: ${p.stray.slice(0, 6).map(x => `<span class="mono">${esc(x)}</span>`).join(", ")}${p.stray.length > 6 ? ` and ${p.stray.length - 6} more` : ""}.</p>`);
  const like = Object.entries(p.alike || {});
  if (like.length) note("Documents that may already say what an audit document says.", `<p>Their names suggest it, and a name is no proof.</p><ul class="version-list">${like.map(([what, at]) => `<li>${esc(what.charAt(0).toUpperCase() + what.slice(1))}: ${at.slice(0, 3).map(x => placeLink({ at: x })).join(", ")}</li>`).join("")}</ul>`);
  return out.join("");
}

function pagePlaces(parts, m) {
  const p = D.places;
  if (!p) return laterPage(m, "places", "Repository", "places");
  const code = placeRow("code"), docs = placeRow("documents"), tests = p.rows.filter(r => PLACE_KIND[r.key]), files = new Set(D.index.tests.map(t => t.file)).size;
  const rest = p.rows.filter(r => !PLACE_KIND[r.key] && !["code", "documents", "helpers", "scripts", "gate", "proofs"].includes(r.key));       // a kind a later part of the app adds
  const also = [...p.tools.map(t => [t.name, t.file]), ...p.projects.map(x => ["Another project, read as code of its own", x])];
  m.innerHTML = `<div class="page places">${sectionTitle("places", "Repository")}
    <p class="lead">Where each kind of thing is, as this repository keeps it. Forkproof reads the contracts, the tests, the proofs and the documents in their own folders. It moves none, copies none and renames none, and a new test goes beside the ones of its kind.</p>
    ${numbers([{ n: code.at.reduce((a, x) => a + x.n, 0), label: code.at.reduce((a, x) => a + x.n, 0) === 1 ? "file of contracts" : "files of contracts", href: "#/code" }, { n: files, label: files === 1 ? "file with tests" : "files with tests", href: "#/tests", tone: "tests" }, { n: D.index.tests.length, label: D.index.tests.length === 1 ? "test" : "tests", href: "#/tests", tone: "tests" }, { n: docs.at.length, label: docs.at.length === 1 ? "audit document" : "audit documents", href: "#/docs", tone: "docs" }, p.stray.length && { n: p.stray.length, label: "Solidity files not read", tone: "fail" }])}
    ${placeNotes(p)}
    <h2>The tests</h2>
    ${placeTests(tests)}
    ${p.named ? `<p class="small muted" style="margin-top:12px">How they are named: ${tick(p.named)}. ${/own names/.test(p.named) ? "None is asked for an id, and a document cites a test by its name." : /^with an id/.test(p.named) ? "A log, a document and a person cite a test by its id." : ""}</p>` : ""}
    <h2>Everything else</h2>
    <div class="place-cards">
      ${placeCard("code", code, x => plural(x.n, "file"))}
      ${placeCard("tests", placeRow("helpers"), x => plural(x.n, "file") + (x.among ? ", among others" : ""))}
      ${placeCard("docs", docs, x => x.what + (x.moved ? ", found where it was moved to" : ""))}
      ${placeRow("proofs").at.length ? placeCard("proofs", placeRow("proofs"), x => x.what, `<p class="small muted place-how">A new model goes into <span class="mono">${esc(placeRow("proofs").new)}</span>, and a check a tool runs on the code goes beside the tests. <a href="#/proofs">What is proved</a></p>`) : ""}
      ${placeCard("gate", placeRow("gate"), x => x.what, placeRow("gate").new ? `<p class="small muted place-how">No command of the project does both yet.</p>` : "")}
      ${rest.map(r => placeCard(r.key, r, x => x.what || (x.n ? plural(x.n, "file") : ""))).join("")}
      ${placeRow("scripts").at.length ? placeCard("entry", placeRow("scripts"), x => (x.n ? "a script beside the others" : "")) : ""}
      ${also.length ? `<div class="card place"><div class="caption">${icon("tools", 18)}Also in this repository</div><ul class="place-list">${also.map(([what, at]) => `<li>${placeLink({ at })}<span class="small muted">${esc(what)}</span></li>`).join("")}</ul></div>` : ""}
      <div class="card place"><div class="caption">${icon("folder", 18)}Only Forkproof's own: <span class="mono">.forkproof/</span></div>${p.own.length ? `<ul class="place-list">${p.own.map(x => `<li><span class="mono">${esc(x.file.replace(".forkproof/", ""))}</span><span class="small muted">${esc(x.what)}</span></li>`).join("")}</ul>` : `<p class="small muted">The folder does not exist here: Forkproof was never set up in this project, and reads it all the same.</p>`}</div>
    </div>
    ${placeHomes()}
    <p class="small muted">${p.kept ? `The same map is kept in <span class="mono">${esc(p.file)}</span>, for an AI or a person who does not open this page.` : `The map is read again each time. <span class="mono">npx forkproof places --write</span> keeps it in <span class="mono">${esc(p.file)}</span>.`}</p></div>`;
}
