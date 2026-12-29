/* The page "Proofs": what somebody proved about the contracts, about what exactly, what each proof rests on, what is not
   proved, and what a run of each tool said on which day. The server (proofs.py) reads all of it from the project's own files and
   from .forkproof/proofs.json. This page starts nothing and asks for nothing: a proof is run with scripts/proofs.py.
   Everything here is text somebody wrote in a project, so all of it goes through esc() or ticked().
   Helpers: F, fnLink, st, seg, plural, icon, codeHref (app.js), sectionTitle (pages.js), longList (long.js), ticked (crops.js),
   laterPage, longDay, cmdLine (versions.js). */
"use strict";

ICONS_MORE.proofs = "M4 4h16v12H4z M8 20h8m-4-4v4M8 10l2.6 2.6L16 7.4";

const PROVED = {
  proved: ["good", "\u2713", "proved"], stale: ["warning", "~", "proved before a change"], refuted: ["critical", "!", "not proved: a counterexample"],
  undecided: ["warning", "?", "not decided"], hole: ["serious", "!", "has a hole"], written: ["quiet", "-", "written, never run here"],
};
const PROVED_SAYS = {
  proved: "A run said so, and nothing the statement rests on changed since.", stale: "A run said so, and something the statement rests on changed since: a file, or the function a model was written from.",
  refuted: "A run found values for which the statement is false.", undecided: "A run gave no answer: the time ran out, or the tool could not follow a path.",
  hole: "A part of it is taken as true with no proof.", written: "It is written, and nobody recorded a run of it.",
};
const PROOF_CHECK = { yes: ["good", "\u2713", "yes"], no: ["serious", "!", "no"], open: ["warning", "?", "open"] };
const PROOFS = { only: "all" };                                        // the state the list shows
const proofSign = s => st(...(PROVED[s.state] || PROVED.written));
const proofAt = (file, line) => (D.index.files[file] ? `<a class="mono" href="${codeHref(file, line)}">${esc(file)}:${line}</a>` : `<span class="mono">${esc(file)}:${line}</span>`);
const proofRows = P => P.layers.flatMap((L, n) => L.statements.map((s, k) => ({ L, s, n, k })));
const proofHref = (n, k) => `#/proofs/${n}/${k}`;
/* a list of short lines, the first few of them, the rest behind one line */
function proofList(xs, most = 8) {
  if (!xs.length) return "";
  return `<ul class="proof-lines">${xs.slice(0, most).join("")}</ul>${xs.length > most ? `<details class="small"><summary class="muted">${xs.length - most} more</summary><ul class="proof-lines">${xs.slice(most).join("")}</ul></details>` : ""}`;
}
const proofAssumes = a => `<li>${ticked(a.text)} <span class="muted">${proofAt(a.file, a.line)}</span></li>`;

function proofRow({ L, s, n, k }) {
  const r = s.result || {}, about = (s.about || []).filter(F), run = r.run == null ? null : L.runs.find(x => x.n === r.run);
  const chip = id => `<a class="chip mono" href="#/fn/${id}">${esc(F(id).short)}</a>`;
  const under = [...(s.moved || []).slice(0, 3).map(x => `The model was written from \`${x}\`, and the contract changed there since.`), ...(s.bounds || []), ...(s.shows ? [s.shows] : [])];                        // a bound is part of what "proved" says: it stands right under it
  const more = [
    s.text && s.says ? `<p>In its own language: <code>${esc(s.text)}</code></p>` : "",
    s.assumes.length ? `<p>It supposes:</p>${proofList(s.assumes.map(proofAssumes))}` : "",
    s.over && s.over.length ? `<p>For every value of ${s.over.map(x => `<code>${esc(x)}</code>`).join(", ")}${s.assumes.length ? " that fits what it supposes" : ""}.</p>` : "",
    r.axioms && r.axioms.length ? `<p>Axioms it rests on: ${r.axioms.map(x => `<code>${esc(x)}</code>`).join(", ")}.</p>` : "",
    run ? `<p>${proofRun(run)}</p>` : "",
  ].join("");
  return `<tr id="proof-${n}-${k}"><td>${proofSign(s)}${under.map(x => `<span class="proof-bound small">${ticked(x)}</span>`).join("")}</td>
    <td><b class="mono">${esc(s.name)}</b>${s.says ? `<p>${ticked(s.says)}</p>` : s.text ? `<p><code>${esc(s.text)}</code></p>` : `<p class="muted">No sentence stands above it.</p>`}
      ${r.note ? `<p class="small">${ticked(r.note)}${s.state !== "stale" && r.fresh === false ? " Something it rests on changed since that run." : ""}</p>` : ""}${s.holes.length ? `<p class="small">Taken as true with no proof: ${[...new Set(s.holes)].map(x => `<code>${esc(x)}</code>`).join(", ")}.</p>` : ""}
      <details class="small"><summary class="muted">${s.assumes.length ? `It supposes ${plural(s.assumes.length, "thing")}` : "What it rests on"}</summary><div class="proof-more">${more}<p class="muted">${proofAt(s.file, s.line)}</p></div></details></td>
    <td>${about.length ? `<div class="chips">${about.slice(0, 4).map(chip).join("")}</div>${about.length > 4 ? `<details class="small"><summary class="muted">${about.length - 4} more</summary><div class="chips">${about.slice(4).map(chip).join("")}</div></details>` : ""}` : ""}
      ${s.every ? `<span class="small muted">Every function of ${esc(s.in || "the contract")}</span>` : about.length ? (L.speaks === "model" ? `<span class="small muted">Through the model written from ${about.length === 1 ? "it" : "them"}</span>` : "") : `<span class="small muted">${L.speaks === "model" ? "The model alone" : "Not decided from the text"}</span>`}</td></tr>`;
}

function proofRun(r) {
  const safe = typeof r.link === "string" && /^https:\/\/[^\s<>"'`]+$/.test(r.link);
  return `Run on ${esc(longDay(r.at) || r.at)} with ${esc(r.tool)}: <code>${esc(r.command)}</code>. ${ticked(r.outcome)}${r.own ? " The command is the project's own." : ""}${r.by ? ` ${esc(r.by)} wrote this down: Forkproof did not see the run.` : ""}${safe ? ` <a href="${esc(r.link)}" target="_blank" rel="noopener noreferrer">The report</a>` : ""}`;
}

/* what ties a model to the contract */
function proofTies(L) {
  const T = L.ties || { how: "code", pins: [], vectors: [], loose: [] };
  if (L.speaks === "code") return "";
  const say = { same: ["good", OKG, "the same since"], changed: ["serious", "!", "the function changed: read the model again"], gone: ["serious", "!", "the contracts do not have it"], project: ["quiet", "-", "held by the project's own command"] };
  const vec = { same: "good", differs: "serious", "no file": "serious", "no test": "serious" };
  return `<h4>What ties the model to the contract</h4>
    ${T.pins.length ? `<table class="uses"><tbody>${T.pins.map(p => `<tr><td>${p.fn && F(p.fn) ? fnLink(p.fn, p.to) : `<span class="mono">${esc(p.to)}</span>`}</td><td>${st(...(say[p.state] || say.gone))}</td><td class="small muted">${p.by ? `${esc(p.by)} compared it with the model on ${esc(longDay(p.at) || p.at)}` : ""}${p.st ? `, for <code>${esc(p.st)}</code>` : ""}</td></tr>`).join("")}</tbody></table>`
      : `<p class="small">Nothing says from which functions the model was written. The proofs hold for the model, and the contract may do something else.</p>`}
    ${T.vectors.map(v => `<p class="small">${st(vec[v.state] || "warning", v.state === "same" ? OKG : v.state in vec ? "!" : "?", "the model's own answers")} <code>${esc(v.file)}</code> holds answers of the model, and the test ${nameLink(v.test) || `<code>${esc(v.test)}</code>`} runs them through the contract. ${esc(v.says || "")}</p>`).join("")}
    ${T.loose.length ? `<p class="small muted">A pinned function also runs ${T.loose.slice(0, 12).map(x => `<code>${esc(x)}</code>`).join(", ")}${T.loose.length > 12 ? ` and ${T.loose.length - 12} more` : ""}, and no pin holds ${T.loose.length === 1 ? "it" : "them"}: a change there passes unseen.</p>` : ""}`;
}

function proofLayer(L, n) {
  const states = Object.keys(PROVED).map(k => [PROVED[k][0], L.statements.filter(s => s.state === k).length, PROVED[k][2]]), C = L.command || {};
  return `<div class="card proof-layer" id="proof-layer-${n}">
    <div class="proof-head"><h3>${esc(L.name)}</h3>${L.folder ? `<span class="mono small muted">${esc(L.folder)}/</span>` : ""}<span class="chip">${L.speaks === "code" ? "about the contract that ships" : "about a model somebody wrote"}</span>
      <span class="proof-seg">${L.statements.length ? seg(states, L.name) : ""}</span><span class="small muted">${plural(L.statements.length + (L.more || 0), "statement")}</span></div>
    <p>${esc(L.how)} ${ticked(L.leaves)}</p>
    <table class="proof-checks"><tbody>${L.checks.map(([s, name, text]) => `<tr><td>${st(...(PROOF_CHECK[s] || PROOF_CHECK.open))}</td><td><b>${esc(name)}.</b> ${ticked(text)}</td></tr>`).join("")}</tbody></table>
    ${proofTies(L)}
    ${L.bounds.length || L.assumes.length ? `<h4>What holds for the whole layer</h4>${proofList([...L.bounds.map(b => `<li>${ticked(b)}</li>`), ...L.assumes.map(proofAssumes)])}` : ""}
    ${L.holes.length ? `<h4>Taken as true with no proof</h4>${proofList(L.holes.map(h => `<li><code>${esc(h.what)}</code>${h.in ? ` in <code>${esc(h.in)}</code>` : ""}: ${esc(h.why)}. ${proofAt(h.file, h.line)} <span class="muted">${h.named ? `Written down in <code>${esc(h.named)}</code>.` : "No document of the project says so."}</span></li>`))}` : ""}
    ${L.notes.length ? `<h4>What this reader says about it</h4>${proofList(L.notes.map(x => `<li>${ticked(x)}</li>`))}` : ""}
    <h4>Runs</h4>${L.runs.length ? proofList(L.runs.map(r => `<li>${proofRun(r)}</li>`)) : `<p class="small muted">No run is recorded.${C.text ? ` The command is <code>${esc(C.text)}</code>${C.from === "settings" ? ", from the project's settings" : ""}.` : ""}</p>`}</div>`;
}

/* the entry points that change state and that no statement speaks of */
function unproved(P) {
  const all = D.index.entryPoints.map(F).filter(f => f && f.mutating), left = all.filter(f => !(P.by[String(f.id)] || []).length);
  if (!all.length) return "";
  return `<h2>What no statement speaks of</h2>
    <p class="lead">${left.length === all.length ? `No statement names one of the ${all.length} functions that somebody can call to change something.` : `${all.length - left.length} of the ${all.length} functions that somebody can call to change something ${all.length - left.length === 1 ? "has" : "have"} a statement about ${all.length - left.length === 1 ? "it" : "them"}.`}
      The others rest on tests alone. That is the usual case, and no fault: the page <a href="#/tests">Tests</a> says what the tests of each one still owe.</p>
    ${longList({ id: "unproved", rows: left, noun: ["function", "functions"], few: 24, text: f => f.key, wrap: [`<div class="card"><div class="chips">`, "</div></div>"], row: f => `<a class="chip mono" href="#/fn/${f.id}">${esc(f.short)}</a>` })}`;
}

const PROOF_SAY = "Use forkproof. Read references/testing/proofs.md, tell me which rule of these contracts is worth a proof and which tool fits it, then write that one proof, run it and show me what it does not cover.";

function pageProofs(parts, m) {
  const P = D.proofs;
  if (!P || !Array.isArray(P.layers)) return laterPage(m, "proofs", "Proofs", "proofs");
  const rows = proofRows(P), n = k => rows.filter(x => x.s.state === k).length, code = rows.filter(x => x.L.speaks === "code").length, wrong = P.wrong || [], todo = P.todo || [];
  const lead = `<p class="lead">A test tries some values. A proof says that a statement holds for every value it speaks of. This page shows the statements this project wrote, what each one is about, what it rests on, and what a run of its tool said.
    A proof covers its own statement and nothing else, so it changes no answer of the <a href="#/checks">audit checks</a> and no <a href="#/crops">CROPS</a> level.</p>`;
  if (!P.layers.length) {
    m.innerHTML = `<div class="page">${sectionTitle("proofs", "Proofs")}${lead}
      <div class="card"><b>This project has no proof, and nothing is wrong with that.</b>
        <p>A proof is worth its cost when a rule must hold for every number or for every caller, and one missed case would lose money: a rounding that must never pay out more than was put in, or a setting that one role alone may write. For the rest, tests with random values and invariants are enough.</p>
        <p>To have one written, say to your AI:</p>${cmdLine(PROOF_SAY)}
        <p class="small muted" style="margin:12px 0 0"><a href="#/ref/${enc("references/testing/proofs.md")}">When a proof is worth writing, with which tool, and what may be said about it</a></p></div></div>`;
    return;
  }
  if (parts.length > 2) { PROOFS.only = "all"; longAt("proofs", `${+parts[1]}/${+parts[2]}`); }
  if (PROOFS.only !== "all" && !n(PROOFS.only)) PROOFS.only = "all";
  const shown = rows.filter(x => PROOFS.only === "all" || x.s.state === PROOFS.only), states = Object.keys(PROVED), models = P.layers.filter(L => L.speaks === "model" && L.statements.length), loose = models.filter(L => L.ties.how === "none"), moved = models.filter(L => L.ties.pins.some(p => p.state === "changed" || p.state === "gone"));
  const line = x => { const w = /^([A-Z ]+?)\s{2,}([\s\S]*)$/.exec(x); return `<li>${w ? `<b>${esc(w[1][0] + w[1].slice(1).toLowerCase())}.</b> ${ticked(w[2])}` : ticked(x)}</li>`; };
  m.innerHTML = `<div class="page">${sectionTitle("proofs", "Proofs")}${lead}
    <div class="grid g4">
      <div class="card tile" data-tone="proofs"><div class="label">${icon("proofs")}<span>Statements proved</span></div><div class="value">${n("proved")} <span class="muted small">of ${rows.length}</span></div>${seg(states.map(k => [PROVED[k][0], n(k), PROVED[k][2]]), "Statements")}<div class="sub">${rows.length ? states.filter(k => k !== "proved" && n(k)).map(k => `${n(k)} ${PROVED[k][2]}`).join(", ") || "and nothing they rest on changed since" : "no statement is written yet"}</div></div>
      <div class="card tile" data-tone="code"><div class="label">${icon("code")}<span>About the contract that ships</span></div><div class="value">${code}</div>${seg([["good", code, "about the contract"], ["none", rows.length - code, "about a model"]], "What they speak of")}<div class="sub">${esc([...new Set(P.layers.filter(L => L.speaks === "code").map(L => L.name))].join(", ")) || "none"}</div></div>
      <div class="card tile" data-tone="docs"><div class="label">${icon("layers")}<span>About a model somebody wrote</span></div><div class="value">${rows.length - code}</div>${seg([["good", models.length - loose.length - moved.length, "models tied to the code"], ["warning", moved.length, "models older than the code"], ["serious", loose.length, "models tied to nothing"]], "Models")}<div class="sub">${models.length ? loose.length ? `nothing ties ${loose.length === models.length ? "the model" : plural(loose.length, "model")} to the contract` : moved.length ? `the code changed since ${moved.length === models.length ? "the model" : plural(moved.length, "model")} was compared with it` : "each model is tied to the functions it was written from" : "none"}</div></div>
      <div class="card tile" data-tone="checks"><div class="label">${icon("checks")}<span>Out of step</span></div><div class="value">${wrong.length + todo.length}</div>${seg([["serious", wrong.length, "to put right"], ["warning", todo.length, "to write down or to run again"]], "Out of step")}<div class="sub">${wrong.length + todo.length ? "listed below" : "every record fits the files"}</div></div>
    </div>
    ${wrong.length + todo.length ? `<div class="notice${wrong.length ? " bad" : ""}"><b>What is out of step</b>${proofList([...wrong, ...todo].map(line))}</div>` : ""}
    <h2>What is proved, and what is not</h2>
    ${rows.length ? `<div class="toolbar"><button type="button" data-proofs="all" class="${PROOFS.only === "all" ? "on" : ""}">All (${rows.length})</button>${states.filter(n).map(k => `<button type="button" data-proofs="${k}" class="${PROOFS.only === k ? "on" : ""}"${tipOf(PROVED_SAYS[k])}>${esc(PROVED[k][2][0].toUpperCase() + PROVED[k][2].slice(1))} (${n(k)})</button>`).join("")}</div>
    ${longList({ id: "proofs", rows: shown, noun: ["statement", "statements"], few: 30, first: 12, step: 60, key: x => `${x.n}/${x.k}`, text: x => `${x.s.name} ${x.s.says} ${x.s.text || ""} ${x.s.file} ${x.L.name} ${(x.s.about || []).map(i => (F(i) || {}).short || "").join(" ")}`,
      by: P.layers.length > 1 ? x => `${x.L.name}${x.L.folder ? `, ${x.L.folder}/` : ""}` : undefined, wrap: [`<div class="card tablecard proof-list"><table><thead><tr><th>What a run said</th><th>What it says</th><th>What it is about</th></tr></thead><tbody>`, "</tbody></table></div>"], row: proofRow })}` : `<div class="card"><span class="muted">${esc(P.layers.map(L => L.name).join(" and "))} ${P.layers.length === 1 ? "is" : "are"} set up, and no statement is written yet.</span></div>`}
    <h2>Tool by tool</h2>
    <p class="lead">Five things make a proof worth quoting: it passes, it has no hole, what it supposes is written down, it is tied to the code that ships, and one command checks it again. <a href="#/ref/${enc("references/testing/proofs.md")}">The standard, in full</a></p>
    ${P.layers.map(proofLayer).join("")}
    ${unproved(P)}
    ${P.large && P.large.length ? `<p class="small muted">Too large to read, so nothing is said about them: ${P.large.map(x => `<code>${esc(x)}</code>`).join(", ")}.</p>` : ""}${P.over ? `<p class="small muted">The project has more files than this reader opens. The rest was not looked at.</p>` : ""}</div>`;
  m.querySelectorAll("[data-proofs]").forEach(b => b.addEventListener("click", () => { PROOFS.only = b.dataset.proofs; pageProofs(["proofs"], m); }));
  if (parts.length > 2) requestAnimationFrame(() => { const at = document.getElementById(`proof-${+parts[1]}-${+parts[2]}`); if (at) { at.classList.add("here"); at.scrollIntoView({ block: "center" }); } });
}

/* beside the name of the page: how many statements are proved. Nothing for a project with none */
function proofCount() {
  const c = D.proofs && D.proofs.count, all = c ? Object.values(c).reduce((a, x) => a + x, 0) : 0;
  return all ? `<span title="Statements proved" aria-label="${c.proved} of ${all} statements proved">${c.proved}/${all}</span>` : "";
}

/* on a function's page: the statements about it, and the models written from it. Nothing for a review that has no such part */
function proofsOf(f) {
  const own = (D.proofs && D.proofs.by && D.proofs.by[String(f.id)]) || [], P = D.proofs;
  if (!own.length) return "";
  const sts = own.filter(([, k]) => k >= 0).map(([n, k]) => ({ n, k, L: P.layers[n], s: P.layers[n].statements[k] })).filter(x => x.s), whole = own.filter(([, k]) => k < 0).map(([n]) => P.layers[n]);
  return `<h3>Proofs about this function <span class="muted small">${sts.length || ""}</span></h3>
    ${proofList(sts.map(({ n, k, L, s }) => `<li>${proofSign(s)} <a class="mono" href="${proofHref(n, k)}">${esc(s.name)}</a> <span class="small">${s.says ? ticked(s.says) : ""}</span> <span class="small muted">${esc(L.name)}${L.speaks === "model" ? ", about a model written from it" : ""}${s.every && !(s.about || []).includes(f.id) ? ", a rule about every function" : ""}. ${(s.bounds || []).map(ticked).join(" ")}</span></li>`))}
    ${whole.length ? `<p class="small">${whole.map(L => { const p = L.ties.pins.find(x => x.fn === f.id && !x.st) || {}; return `The ${esc(L.name)} model in <span class="mono">${esc(L.folder || ".")}/</span> was written from this function${p.state === "changed" ? `, and the function changed since: <b>the model has to be read again</b>` : p.state === "project" ? ", and the project's own command watches it" : ", and it has not changed since"}.`; }).join(" ")}</p>` : ""}
    <p class="small muted">A proof covers its own statement and nothing else of this function. <a href="#/proofs">All proofs</a></p>`;
}
