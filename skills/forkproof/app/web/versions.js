/* Versions: which Forkproof wrote what is on the screen, and what lies between two of them.

   Three versions can differ: the app that runs, the project's own files (its stamp, .forkproof/version.json), and a
   review that was made elsewhere, by whatever version its project had. The record of every version (data/versions.json,
   sent by the server as `versions.record`) says what each one added to a review: with it a page knows that a review
   cannot have a part yet, and says which version brought it. The record is always this app's own, never an imported
   project's. Loaded before app.js. */
"use strict";

Object.assign(ICONS_MORE, { version: "M12 3 4 7.5v9L12 21l8-4.5v-9zM12 12l8-4.5M12 12v9M12 12 4 7.5" });
const vParts = v => String(v || "").split(".").map(x => parseInt(x, 10) || 0);
const vCmp = (a, b) => { const x = vParts(a), y = vParts(b); for (let i = 0; i < 3; i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) < (y[i] || 0) ? -1 : 1; return 0; };
const NO_VERSIONS = { app: "", released: "", file: ".forkproof/version.json", project: { version: null, stamped: false, at: "", history: [], setUp: false }, state: "none", once: [], keeps: [], gains: [], record: [] };
/* this app's own record. A published copy carries the one of the version that made it */
const ours = () => (MINE && MINE.versions) || Object.assign({}, NO_VERSIONS, { app: (MINE && MINE.version) || "" });
const appVersion = () => ours().app || (MINE && MINE.version) || "";
/* the version that made a review: the app that runs for the reader's own project, the one that wrote the folder for an imported one */
const madeWith = d => (d && (d.version || (d.of && d.of.version))) || "";
const sinceOf = part => { for (const v of ours().record) if (v.adds.some(a => a.part === part)) return v.version; return (ours().record[0] || {}).version || ""; };
const hasPart = (d, part) => part.split(".").reduce((x, k) => (x == null ? x : x[k]), d) != null;
/* a review lacks a part because the version that made it did not have it yet */
const tooOld = (d, part) => !!d && !hasPart(d, part) && !!madeWith(d) && vCmp(madeWith(d), sinceOf(part)) < 0;
/* what a review cannot have, by this app's record: the parts of every version after the one that made it */
const cameLater = d => ours().record.filter(v => vCmp(v.version, madeWith(d)) > 0).flatMap(v => v.adds.filter(a => !a.gone).map(a => Object.assign({ version: v.version }, a)));
/* questions of CROPS that older versions asked about a website, a server or a deployment. Forkproof reviews the contracts of a
   folder, so it asks none of them any more: a review that still holds one shows it as such, and says nothing about how to raise it */
const RETIRED_QUESTIONS = ["C-SITE", "O-PARTS", "P-THIRD", "O-PUBLIC", "S-AGE"];
/* a review written by an older version lacks the lists the pages learned to show since. Each is given empty, so that a page
   draws what the review has and never stops at what it has not. What it holds and no page shows any more (1.2.0 to 1.3.0
   prepared sentences for a person to confirm: `say`, and `confirm` on a question) is left out */
function olderShape(d) {
  if (d) delete d.say;
  for (const p of (d && d.crops && d.crops.properties) || []) for (const q of p.questions || []) {
    delete q.confirm; delete q.ask;
    if (RETIRED_QUESTIONS.includes(q.id)) q.retired = true;
  }
  const g = d && d.gas;
  if (g) {
    for (const k of ["reads", "unsure", "foreign", "series"]) if (!Array.isArray(g[k])) g[k] = [];
    for (const x of g.moves || []) if (!Array.isArray(x.which)) x.which = [];
    // 1.1.0 wrote on each function the changes that meet it, and no count on the change: count them as that app did
    (g.moves || []).forEach((x, i) => {
      if (typeof x.meets === "number") return;
      x.meets = (g.functions || []).filter(f => f.mutating && !f.inside && (f.moves || []).includes(i)).length;
      if (!x.reach) x.reach = "some";
    });
  }
  return d;
}
const missingSay = (d, part) => (tooOld(d, part) ? `not in Forkproof ${madeWith(d)}` : "not in this review");
const longDay = iso => { const t = new Date(`${iso}T12:00:00`); return iso && !isNaN(t) ? t.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" }) : ""; };
const tick = s => esc(s).replace(/`([^`]+)`/g, '<span class="mono">$1</span>');           // a name between backticks, as a name
const cmdLine = text => `<span class="copy"><code>${esc(text)}</code><button type="button" class="btn" data-copy="${esc(text)}">Copy</button></span>`;

/* a page that needs a part the review's version did not have: one sentence, the same on every page */
function laterPage(m, sign, title, part) {
  const since = sinceOf(part), who = D.of ? esc(D.of.name) : "this project", made = madeWith(D);
  const why = tooOld(D, part)
    ? `<b>This page came with Forkproof ${esc(since)}.</b><p>The review of ${who} was made with Forkproof ${esc(made)}, so it has nothing to show here. ${D.of ? "It fills when that project writes its review again with a newer Forkproof." : "It fills when the review is written again with this version."}</p>`
    : `<b>The review of ${who} holds nothing for this page.</b><p>It was made with Forkproof ${esc(made || "of a version it does not say")}, which writes this part. The review may have been written or changed by hand.</p>`;
  m.innerHTML = `<div class="page">${sectionTitle(sign, title)}<div class="notice version-note">${icon("version", 20)}<div>${why}<a href="#/version">What each version added</a></div></div></div>`;
}

/* ── the sign in the header: the version of the app, and a word when the project is not on it ── */
function versionSign() {
  const at = $("#ver");
  if (!at || !MINE) return;
  const v = ours(), mine = v.project || {}, theirs = D && D.of ? madeWith(D) : "";
  let word = "", tone = "", tip = `This app is Forkproof ${appVersion()}.`;
  if (theirs && vCmp(theirs, appVersion())) {
    word = `review made with ${theirs}`; tone = vCmp(theirs, appVersion()) < 0 ? "older" : "newer";
    tip += ` The review on the screen was made with ${theirs}.`;
  } else if (!theirs && MINE.ok && v.state === "behind") {
    word = `project on ${mine.version}`; tone = "older";
    tip += ` The project's files were written with ${mine.version}: the page Versions says what to do once.`;
  } else if (!theirs && MINE.ok && v.state === "ahead") {
    word = `project on ${mine.version}`; tone = "newer";
    tip += ` The project's files were written with ${mine.version}, a newer version: update Forkproof.`;
  }
  at.hidden = false;
  at.className = tone;
  at.title = tip;
  at.innerHTML = `${icon("version", 15)}<b>${esc(appVersion())}</b>${word ? `<span>${esc(word)}</span>` : ""}`;
}

/* ── the line on the overview, only when there is something to say ── */
function versionNotice() {
  if (D.of || !LIVE && !D.versions) return "";
  const v = D.versions || ours(), p = v.project || {};
  if (v.state === "behind") {
    return `<a class="notice version-note" href="#/version">${icon("version", 20)}<div><b>This project's Forkproof files were written with ${esc(p.version)}. This app is ${esc(v.app)}.</b>
      <p>Everything is read as it is: nothing is lost by waiting. ${v.once.length ? `${plural(v.once.length, "thing")} to do once to bring the project to ${esc(v.app)}` : `Nothing has to be changed to bring the project to ${esc(v.app)}`}, and ${plural(v.gains.length, "new part")} of the review to use.</p></div>${icon("arrow", 16)}</a>`;
  }
  if (v.state === "ahead") {
    return `<a class="notice version-note warn" href="#/version">${icon("version", 20)}<div><b>This project's Forkproof files were written with ${esc(p.version)}, and this app is the older ${esc(v.app)}.</b>
      <p>The app shows what it knows. What ${esc(p.version)} added is not read until Forkproof is updated on this computer.</p></div>${icon("arrow", 16)}</a>`;
  }
  return "";
}

/* ── what to say about a review made elsewhere, beside this app ── */
function reviewAge(d) {
  const made = madeWith(d), app = appVersion(), way = vCmp(made, app);
  if (!made) return { way: 0, word: "its version is not said", html: "" };
  if (!way) return { way, word: `Forkproof ${made}`, html: "" };
  if (way < 0) {
    const later = cameLater(d);
    return { way, word: `Forkproof ${made}`, later, html: `<b>${esc(d.of ? d.of.name : "This review")} was made with Forkproof ${esc(made)}, older than this app (${esc(app)}).</b>
      <p>It is read as ${esc(made)} wrote it. ${later.length ? `${plural(later.length, "part")} of a review came after ${esc(made)} and ${later.length === 1 ? "is" : "are"} not in it: ${esc(later.map(a => a.what.charAt(0).toLowerCase() + a.what.slice(1)).join("; "))}.` : "No page is missing from it."}
      To have them, that project updates Forkproof and writes its review again:</p>${cmdLine("npx forkproof@latest website")}` };
  }
  return { way, word: `Forkproof ${made}`, html: `<b>${esc(d.of ? d.of.name : "This review")} was made with Forkproof ${esc(made)}, newer than this app (${esc(app)}).</b>
    <p>This app shows what it knows of it. What ${esc(made)} added is not shown. Update Forkproof on this computer to see all of it:</p>${cmdLine("npx forkproof@latest update --apply")}` };
}

/* ── the page ── */
function pageVersion(parts, m) {
  const v = ours(), p = v.project || {}, mineName = MINE.ok ? MINE.index.project.name : (MINE.project || {}).name || "your project";
  const state = { same: st("good", OKG, "in step with this app"), behind: st("warning", "?", v.once.length ? `${plural(v.once.length, "thing")} to do once` : "the stamp is older"), ahead: st("serious", "!", "newer than this app"), none: st("quiet", "-", "not set up with Forkproof's files") }[v.state] || "";
  const cards = `<div class="grid g2 version-cards">
    <div class="card"><div class="caption">${icon("version", 18)}This app</div><div class="value">Forkproof ${esc(v.app)}</div><p class="small muted">${v.released ? `Released on ${esc(longDay(v.released))}. ` : ""}It reads a project written with any version up to its own.</p></div>
    <div class="card"><div class="caption">${icon("cube", 18)}${MINE.example ? "The example" : MINE.sample ? "The sample" : "Your project"}: ${esc(mineName)}</div><div class="value">${p.version ? `Forkproof ${esc(p.version)}` : "No version"}</div>
      <p class="small muted">${p.stamped ? `Stamped on ${esc(longDay(p.at) || p.at)} in <span class="mono">${esc(v.file)}</span>.` : p.setUp ? `It carries no stamp (<span class="mono">${esc(v.file)}</span>), so it was set up with ${esc(p.version)}, the one version that wrote none.` : "It has no <span class=\"mono\">.forkproof/config.json</span>: Forkproof reads its code, and was never set up in it."}</p>${state}</div></div>`;
  let body = "";
  if (v.state === "behind") {
    body = `<h2>To bring ${esc(mineName)} to ${esc(v.app)}</h2><p class="lead">Nothing is lost by waiting: this app reads the project as it is. These are done once, in the project's folder.</p>
      <div class="card version-steps"><ol>${v.once.map(o => `<li><p>${tick(o.do)}</p>${o.npx ? cmdLine(o.npx) : ""}${o.says ? `<small class="muted">${tick(o.says.charAt(0).toUpperCase() + o.says.slice(1))}.</small>` : ""}</li>`).join("")}
        <li><p>Write the stamp, so that the project says it is on ${esc(v.app)}:</p>${cmdLine("npx forkproof version --stamp")}</li></ol></div>
      ${v.keeps.length ? `<h3>What stays as it is</h3><ul class="version-list">${v.keeps.map(k => `<li>${tick(k)}</li>`).join("")}</ul>` : ""}
      ${v.gains.length ? `<h3>What the project gains</h3><ul class="version-list">${v.gains.map(a => `<li><a href="#/${esc(a.page)}">${esc(a.what)}</a></li>`).join("")}</ul>` : ""}`;
  } else if (v.state === "ahead") {
    body = `<div class="notice version-note warn">${icon("version", 20)}<div><b>The project is on ${esc(p.version)} and this app is ${esc(v.app)}.</b><p>Update Forkproof on this computer. Until then the app shows what ${esc(v.app)} knows, and what ${esc(p.version)} added is not read.</p>${cmdLine("npx forkproof@latest update --apply")}</div></div>`;
  } else if (v.state === "none") {
    body = `<div class="notice version-note">${icon("version", 20)}<div><b>To set the project up</b><p>The rules, the test kit, the audit documents and the gate, with the stamp of this version. It shows every file first and writes over none.</p>${cmdLine("npx forkproof add")}</div></div>`;
  }
  let theirs = "";
  if (D.of) {
    const age = reviewAge(D);
    theirs = `<h2>The review on the screen</h2><div class="notice version-note${age.way > 0 ? " warn" : ""}">${icon("eye", 20)}<div>${age.html || `<b>${esc(D.of.name)} was made with Forkproof ${esc(madeWith(D))}, the version of this app.</b><p>Every page of it can be shown.</p>`}</div></div>`;
  }
  const open = LIST.length ? `<h2>Other projects open in this app</h2><div class="card tablecard"><table><thead><tr><th>Project</th><th>Made with</th><th>Beside this app</th></tr></thead><tbody>${LIST.map(o => {
    const way = o.version ? vCmp(o.version, v.app) : 0;
    return `<tr class="click" data-href="#/compare/${esc(o.id)}"><td>${esc(o.name)}<br><span class="small muted">${esc(o.who)}</span></td><td class="mono">${esc(o.version || "not said")}</td><td>${!o.version ? st("quiet", "-", "not said") : !way ? st("good", OKG, "the same version") : way < 0 ? st("warning", "?", "older: some pages are not in it") : st("serious", "!", "newer: update this app")}</td></tr>`;
  }).join("")}</tbody></table></div>` : "";
  const record = v.record.slice().reverse().map(r => `<li class="${r.version === v.app ? "on" : ""}"><div class="version-head"><b>Forkproof ${esc(r.version)}</b><span>${esc(longDay(r.date))}</span>${r.version === v.app ? st("good", OKG, "this app") : ""}${r.version === p.version && v.state !== "same" ? st("warning", "?", "this project") : ""}</div>
    ${r.adds.length ? `<p class="small muted">Added to a review:</p><ul>${r.adds.map(a => `<li>${esc(a.what)}${a.gone ? ` <span class="muted">(taken out in ${esc(a.gone)})</span>` : ""}</li>`).join("")}</ul>` : `<p class="small muted">The first version: the code, the map, the audit checks, the auditors' lists, CROPS, the coming forks, gas, the tests and the documents.</p>`}
    ${r.once.filter(o => !o.gone).length ? `<p class="small muted">${plural(r.once.filter(o => !o.gone).length, "thing")} to do once in a project that comes from an older version.</p>` : ""}</li>`).join("");
  m.innerHTML = `<div class="page version">${sectionTitle("version", "Versions")}
    <p class="lead">Which Forkproof wrote what is on the screen. A project says its version in a small file, the stamp. The app reads a project of any older version as that version wrote it, and says here what is left to do once.</p>
    ${cards}${body}${theirs}${open}
    <h2>Every version</h2><ol class="version-record">${record}</ol>
    <p class="small muted">In a terminal: <span class="mono">npx forkproof version</span> says the same for the project you are in, and <span class="mono">npx forkproof update</span> says whether a newer Forkproof exists.</p></div>`;
}
