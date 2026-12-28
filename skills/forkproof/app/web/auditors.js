/* The page "Auditors": what twelve audit firms published as their questions, and the skill's own sweep, each row with this
   project's answer. The rows come from server/firmlists.py, which reads audit/SWEEP.md and audit/external/. Loaded before app.js. */
"use strict";

ICONS_MORE.auditors = "M10.5 18a7.5 7.5 0 1 0 0-15 7.5 7.5 0 0 0 0 15Zm5.4-2.1L21 21M7 10.4l2.4 2.4 4.6-4.8";

const ANSWER = {                                             // state: [the word of the document, what it means, its sign]
  safe: ["Already safe", "a test of the project holds it", "\u2713"], new: ["New coverage", "it holds, and a test was written for it", "+"],
  read: ["Read", "no test can say it: somebody read the code and wrote what it shows", "i"], design: ["By design", "it does not hold, on purpose, with the reason", "~"],
  na: ["Does not apply", "the app has no such thing", "\u2212"], finding: ["Open finding", "it is false today, and the finding is written", "!"],
  open: ["No answer yet", "nobody answered this row", ""],
};
Object.entries(ANSWER).forEach(([k, a]) => { CELL["a-" + k] = a[2]; });
const ANSWER_KEY = key(Object.entries(ANSWER).map(([k, a]) => ["a-" + k, a[0]]));
const answered = x => x.total - x.count.open;
let AUD_LIST = "", AUD_STATE = "all";

const auditorBars = lists => stacks(lists.map(x => ({ label: x.firm, href: x.started ? `#/auditors/${x.key}` : null, show: x.started ? `${answered(x)}/${x.total}` : "not started",
  parts: Object.keys(ANSWER).map(k => ["a-" + k, x.count[k], ANSWER[k][0]]) })), { plain: true }) + ANSWER_KEY;
const sweepWall = x => wall(x.topics.map(t => {
  const rs = x.rows.filter(r => r.topic === t.key);
  return { label: t.title.replace(/^\d+ /, ""), cells: rs.map(r => cell("a-" + r.state, `${r.check}: ${ANSWER[r.state][0].toLowerCase()}`, `#/auditors/${x.key}/${enc(r.id)}`)), show: `${rs.filter(r => r.state !== "open").length}/${rs.length}` };
})) + ANSWER_KEY;
const sourceOf = (x, r) => {
  const s = x.sources[0];
  if (!s) return `<a href="#/ref/${enc(r.from.replace(/^references\//, ""))}">The class in the library</a>`;
  const at = r.from.split(",")[0].trim();
  return x.sources.length > 1 || !/\.\w+$/.test(at) ? `<span class="mono">${esc(r.from)}</span>` : `<a href="https://github.com/${esc(s.repo)}/blob/${esc(s.commit)}/${esc(at)}" target="_blank" rel="noopener noreferrer">The firm's own file</a>`;
};

function auditorRow(x, r, tests) {
  const named = r.tests.map(t => { const at = tests.get(t); return at ? `<a class="mono" href="${codeHref(at.file, at.line)}">${esc(t)}</a>` : `<span class="mono">${esc(t)}</span>`; }).join(", ");
  return `<details class="fold aud" id="aud-${esc(r.id)}"><summary><i class="cell a-${r.state}">${ANSWER[r.state][2]}</i><span class="rule-id">${esc(r.id)}</span><span class="aud-check">${esc(r.check)}</span><span class="aud-say">${esc(ANSWER[r.state][0])}</span>${autoChip(r)}</summary>
    <div class="body">${named ? `<p><b>Held by</b> ${named}</p>` : ""}${r.why ? `<p>${ticked(r.why)}</p>` : ""}${r.state === "open" ? `<p class="muted">No answer yet. Write it in <span class="mono">${esc(x.file)}</span>.</p>` : ""}${autoAnswer(x, r, tests)}
      <p class="small"><b>What to try:</b> ${ticked(r.try)}</p><p class="small muted">${sourceOf(x, r)}</p></div></details>`;
}

/* the answers of one subject as a bar, beside its name while its rows are closed */
const topicBar = rs => `<span class="aud-topic"><span class="b-track" aria-hidden="true">${Object.keys(ANSWER).map(k => [k, rs.filter(r => r.state === k).length]).filter(x => x[1]).map(([k, n]) => `<i class="a-${k}" style="width:${100 * n / rs.length}%"></i>`).join("")}</span><small>${Object.keys(ANSWER).map(k => [k, rs.filter(r => r.state === k).length]).filter(x => x[1]).map(([k, n]) => `${ANSWER[k][0].toLowerCase()}: ${n}`).join(", ")}</small></span>`;

function pageAuditors(parts, m) {
  const A = D.auditors, begun = A.lists.filter(x => x.started), later = A.lists.filter(x => !x.started), s = A.summary;
  const sweep = A.lists[0], n = k => begun.reduce((a, x) => a + x.count[k], 0), held = n("safe") + n("new");
  const byHand = k => begun.reduce((a, x) => a + x.rows.filter(r => r.state === k && !r.byCode).length, 0);
  if (parts[1] && begun.some(x => x.key === parts[1])) AUD_LIST = parts[1];
  if (!begun.some(x => x.key === AUD_LIST)) AUD_LIST = (begun[0] || {}).key || "";
  const cur = begun.find(x => x.key === AUD_LIST), tests = new Map();
  for (const t of D.index.tests) { if (t.id && !tests.has(t.id)) tests.set(t.id, t); if (!tests.has(t.name)) tests.set(t.name, t); }
  const goal = parts[2] && cur && cur.rows.find(r => r.id === parts[2]);
  const filters = [["all", "All"], ...Object.entries(ANSWER).map(([k, a]) => [k, a[0]])].filter(([k]) => k === "all" || (cur && cur.count[k]));
  if (goal || !filters.some(([k]) => k === AUD_STATE)) AUD_STATE = "all";
  const rows = cur ? cur.rows.filter(r => AUD_STATE === "all" || r.state === AUD_STATE) : [], subject = cur ? new Map(cur.topics.map((t, i) => [t.key, [i, t.title.replace(/^\d+ /, "")]])) : null;
  if (goal) longAt(`auditors-${cur.key}-all`, goal.id);
  const card = x => `<div class="card aud-firm"><h3>${esc(x.firm)}</h3><p class="small muted">${plural(x.total, "row")}${x.byCode ? `, ${x.byCode} of them answered by the code` : ""}${x.sources.map(q => ` \u00b7 <a href="https://github.com/${esc(q.repo)}/tree/${esc(q.commit)}" target="_blank" rel="noopener noreferrer">${esc(q.repo)}</a>`).join("")}</p><p class="small mono">npx forkproof auditors --start ${esc(x.key)}</p></div>`;
  m.innerHTML = `<div class="page">
    ${sectionTitle("auditors", "Auditors")}
    <p class="lead">Audit firms publish what they look for. Forkproof brings the questions of ${A.lists.length - 1} of them into the project, beside its own list of ${sweep.total} classes of bugs, and every row gets an answer.
      <b>None of these firms saw or reviewed this project:</b> the questions are theirs, the answers are the builder's, or the code's own where it can give one.</p>
    <div class="grid g4">
      <div class="card tile" data-tone="checks"><div class="label">${icon("auditors")}<span>Rows answered</span></div><div class="value">${s.answered} of ${s.total}</div><div class="sub">${begun.length ? `in ${plural(begun.length, "list")}${s.byCode ? `, ${s.byCode} by the code alone` : ""}` : "no list is started yet"}</div></div>
      <div class="card tile" data-tone="tests"><div class="label">${icon("tests")}<span>Held by a test</span></div><div class="value">${held}</div><div class="sub">${n("new")} of them by a test written for the row</div></div>
      <div class="card tile" data-tone="forks"><div class="label">${icon("note")}<span>Answered by reading</span></div><div class="value">${byHand("read") + n("design") + byHand("na")}</div><div class="sub">${byHand("na")} do not apply, ${n("design")} by design</div></div>
      <div class="card tile" data-tone="${n("finding") ? "fail" : "docs"}"><div class="label">${icon("alert")}<span>False today</span></div><div class="value">${n("finding")}</div><div class="sub">open findings a row names</div></div>
    </div>
    ${A.problems.length ? `<div class="notice">${plural(A.problems.length, "answer does", "answers do")} not stand and ${A.problems.length === 1 ? "is" : "are"} counted as open:<ul>${A.problems.slice(0, 8).map(p => `<li class="small">${esc(p)}</li>`).join("")}</ul></div>` : ""}
    ${begun.length ? `<div class="grid checks-charts charts aud-charts">${sweep.started ? chartCard("The sweep, one square for each class", "Forkproof's own list, by subject. Click a square to open its row.", sweepWall(sweep)) : ""}
      ${chartCard("The answers of each list", "Rows by their answer. The longer the bar, the longer the firm's list", auditorBars(A.lists))}</div>
    <div class="toolbar">${begun.map(x => `<button type="button" data-aud="${esc(x.key)}" class="${x.key === AUD_LIST ? "on" : ""}">${esc(x.firm)}</button>`).join("")}</div>
    <div class="toolbar aud-states">${filters.map(([k, t]) => `<button type="button" data-audstate="${k}" class="${k === AUD_STATE ? "on" : ""}">${esc(t)} (${k === "all" ? cur.total : cur.count[k]})</button>`).join("")}</div>
    <p class="small muted">The answers stand in <a href="#/doc/${enc(cur.file)}">${esc(cur.file)}</a>.${cur.sources.map(q => ` Source: <a href="https://github.com/${esc(q.repo)}/tree/${esc(q.commit)}" target="_blank" rel="noopener noreferrer">${esc(q.repo)}</a> at commit <span class="mono">${esc(q.commit.slice(0, 7))}</span>, licence: ${esc(q.licence)}.`).join("")}</p>
    ${longList({ id: `auditors-${cur.key}-${AUD_STATE}`, rows: rows.filter(r => subject.has(r.topic)).sort((a, b) => subject.get(a.topic)[0] - subject.get(b.topic)[0]), row: r => auditorRow(cur, r, tests), noun: ["row", "rows"], find: "Find a row", key: r => r.id,
      text: r => `${r.id} ${r.check} ${r.why || ""} ${r.try} ${r.tests.join(" ")} ${ANSWER[r.state][0]} ${subject.get(r.topic)[1]}`, by: r => r.topic, title: k => esc(subject.get(k)[1]), head: (k, rs) => topicBar(rs), wrap: ['<div class="card">', "</div>"] }) || `<div class="card">${st("quiet", "-", "No row in this view.")}</div>`}` : ""}
    ${later.length ? `<h2>${begun.length ? "Lists not started" : "The lists"}</h2><p class="lead">Your AI starts them with <span class="mono">npx forkproof auditors --start</span> and answers them row by row. Each row then names a test, a reason or a finding.</p><div class="grid g3">${later.map(card).join("")}</div>` : ""}
  </div>`;
  m.querySelectorAll("[data-aud]").forEach(b => b.addEventListener("click", () => { AUD_STATE = "all"; location.hash = `#/auditors/${b.dataset.aud}`; }));
  m.querySelectorAll("[data-audstate]").forEach(b => b.addEventListener("click", () => { AUD_STATE = b.dataset.audstate; pageAuditors([parts[0], AUD_LIST], m); }));
  if (goal) requestAnimationFrame(() => { const el = $(`#aud-${CSS.escape(goal.id)}`); if (el) { el.open = true; el.scrollIntoView({ block: "center" }); } });
}
