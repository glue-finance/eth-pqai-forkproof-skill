/* The other projects whose contracts this app works with: `D.depend.projects` (server/belongs.py). "Depends on" holds those
   whose contracts the app calls while it runs, "Built into the code" those whose source is compiled into it. Each row says
   which contracts are used, by which entry points, where the source is, and how all this is known. Drawn on the page "CROPS"
   (crops.js) and on the page "Map" (pages.js), with one line on the Overview (app.js). Nothing here counts for or against
   the app. A review made by an older version has no such list: nothing is drawn. Helpers: said, originChip, proofLines
   (origin.js), D, F, fnLink, codeHref, plural, icon (app.js), esc (md.js). */
"use strict";

const projectsOf = code => (((D || {}).depend || {}).projects || []).filter(p => p && (p.kind === "code") === !!code);
/* the address comes from a file of the project, or from another person's review: a link is made of an https address alone */
const sourceLink = p => (/^https:\/\/[^\s"'<>\\]+$/.test(p.url || "") ? `<a href="${esc(p.url)}" target="_blank" rel="noopener noreferrer">${esc(p.name)}</a>` : esc(p.name || ""));
const theirContract = n => { const c = D.index.contracts[n]; return c && D.index.files[c.file] ? `<a class="mono" href="${codeHref(c.file, c.line)}">${esc(n)}</a>` : `<span class="mono">${esc(n)}</span>`; };
const fewFirst = (list, few) => (list.length <= few ? list.join(", ") : `${list.slice(0, few).join(", ")}<details class="dep-more"><summary class="muted small">and ${list.length - few} more</summary>${list.slice(few).join(", ")}</details>`);

/* one project; `wait`: its contract is called, and nobody has named the project yet */
function projectRow(p) {
  const by = (p.used || []).map((id, i) => fnLink(id, F(id) ? null : (p.usedNames || [])[i])), theirs = (p.contracts || []).filter(n => !p.wait || n !== p.name);
  const head = `The code calls \`${p.name}\`. `, says = String(p.says || ""), rest = p.wait && says.startsWith(head) ? says.slice(head.length) : says;       // the head says it already
  return `<div class="item dep"><div class="head">${p.wait ? `<span class="title">Not named yet:</span><span>the code calls <span class="mono">${esc(p.name)}</span></span>` : `<span class="title">${sourceLink(p)}</span>`}${p.how ? originChip(p.how) : ""}</div>
    ${rest ? `<p class="small">${said(rest)}</p>` : ""}
    <dl class="kv">${theirs.length ? `<dt>${theirs.length === 1 ? "Its contract" : "Its contracts"}</dt><dd>${fewFirst(theirs.map(theirContract), 8)}</dd>` : ""}
      ${by.length ? `<dt>Used by</dt><dd>${fewFirst(by, 8)}</dd>` : ""}
      ${(p.lines || []).length ? `<dt>Where it was read</dt><dd>${(p.lines.length > 2 ? h => `<details class="small"><summary class="muted">Show the ${p.lines.length} lines</summary>${h}</details>` : h => h)(proofLines(p.lines))}</dd>` : ""}</dl></div>`;
}

/* the two groups, for the pages "CROPS" and "Map" */
function dependsOn() {
  const calls = projectsOf(false), built = projectsOf(true);
  return (calls.length ? `<h2 id="crops-depends">Depends on</h2>
    <p class="lead">The projects whose contracts this app calls while it runs. They are named so that a reader knows whose code runs beside this one. None of them is reviewed here, and none counts against the app.</p>
    <div class="card deps">${calls.map(projectRow).join("")}</div>` : "")
    + (built.length ? `<div class="deps-built"${calls.length ? "" : ' id="crops-depends"'}><h3>Built into the code</h3>
    <p class="small muted">Libraries and base contracts whose source is compiled into the app's own contracts. The app calls no address of theirs.</p>
    <div class="card deps quiet">${built.map(projectRow).join("")}</div></div>` : "");
}
/* the project a contract of the map belongs to, in the few words its box has room for */
function projectSays(name) {
  const p = projectsOf(false).concat(projectsOf(true)).find(p => !p.wait && (p.contracts || []).includes(name));
  return p ? `${p.kind === "code" ? "built in, from" : "of"} ${p.name}` : "";
}
/* the one line of the Overview */
function dependsLine() {
  const calls = projectsOf(false), first = calls.find(p => !p.wait), built = projectsOf(true), more = l => (l.length > 1 ? ` and ${l.length - 1} more` : "");
  const line = first ? `Depends on ${calls.length === 2 && calls.every(p => !p.wait) ? calls.map(p => p.name).join(" and ") : first.name + more(calls)}` : calls.length ? `Calls ${plural(calls.length, "contract")} whose project is not named yet` : built.length ? `Built with ${built[0].name}${more(built)}` : "";
  return line ? `<a href="#/crops/depends">${icon("bring")}${esc(line)}</a>` : "";
}
