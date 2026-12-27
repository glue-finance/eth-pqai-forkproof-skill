/* The page "Why": every reason the project wrote for a choice of its design, by subject, with what goes wrong without it,
   what it leaves open, the code that holds it and the tests that pin it. And, for the pane beside the code, every passage of
   the audit documents that names a function (server/passages.py). */
"use strict";

const WHY = { only: "all", text: "" };
const whyShown = w => WHY.only === "all" || !(markOf(onWhy(w)) || {}).state;
function whyBody(w) {
  const list = (label, xs) => (xs.length ? `<dt>${label}</dt><dd>${xs.map(x => nameLink(x) || `<code>${esc(x)}</code>`).join(", ")}</dd>` : "");
  return `<div class="doc">${renderMarkdown(w.text, LINKED)}</div>
    ${w.without ? `<div class="why-part bad"><b>What goes wrong without it</b><div class="doc">${renderMarkdown(w.without, LINKED)}</div></div>` : ""}
    ${w.leaves ? `<div class="why-part"><b>What it leaves, on purpose</b><div class="doc">${renderMarkdown(w.leaves, LINKED)}</div></div>` : ""}
    <dl class="kv small">${list("Code that holds it", w.code)}${list("Tests that pin it", w.tests)}<dt>Written in</dt><dd><a href="#/doc/${enc(docName("why"))}/${w.line}">${esc(docName("why"))}, line ${w.line}</a></dd></dl>`;
}
function whyEntry(w, open) {
  return `<details class="fold why" id="why-${esc(w.id)}" ${open ? "open" : ""}><summary>${markDot(onWhy(w))}<span style="flex:1"><span class="mono small muted">${esc(w.id)}</span> &nbsp;<b>${ticked(w.title)}</b></span>${w.leaves ? "" : `<span class="small muted">leaves nothing open</span>`}</summary><div class="body">${open ? whyBody(w) + markBar(onWhy(w)) : ""}</div></details>`;
}
function pageWhy(parts, m) {
  const all = D.docs.why, focus = parts[1] || "", words = WHY.text.toLowerCase().split(/\s+/).filter(Boolean);
  const has = w => !words.length || (t => words.every(x => t.includes(x)))(`${w.id} ${w.title} ${w.text} ${w.without} ${w.leaves} ${w.code.join(" ")} ${w.tests.join(" ")}`.toLowerCase());
  const shown = all.filter(w => w.id === focus || (whyShown(w) && has(w))), by = new Map();
  for (const w of shown) (by.get(w.subject || "") || by.set(w.subject || "", []).get(w.subject || "")).push(w);
  const n = tally(all.map(w => ({ s: onWhy(w) }))), codes = new Set(all.flatMap(w => w.code)), tests = new Set(all.flatMap(w => w.tests));
  m.innerHTML = `<div class="page">${sectionTitle("why", "Why it is built this way")}
    <p class="lead">The reason of every choice, as the project wrote it in <a class="mono" href="#/doc/${enc(docName("why"))}">${esc(docName("why"))}</a>. Read it before you look for bugs: a behaviour that stands here under "What it leaves" is known and accepted.</p>
    ${all.length ? `<div class="grid g4">
      <div class="card tile" data-tone="docs"><div class="label">${icon("why")}<span>Reasons</span></div><div class="value">${all.length}</div><div class="sub">${new Set(all.map(w => w.subject || "")).size > 1 ? `in ${new Set(all.map(w => w.subject || "")).size} subjects` : "in one list"}</div></div>
      <div class="card tile" data-tone="code"><div class="label">${icon("code")}<span>Names of the code they hold</span></div><div class="value">${codes.size}</div><div class="sub">${all.filter(w => !w.code.length).length} reasons name no code</div></div>
      <div class="card tile" data-tone="tests"><div class="label">${icon("tests")}<span>Tests that pin them</span></div><div class="value">${tests.size}</div><div class="sub">${all.filter(w => !w.tests.length).length} reasons name no test</div></div>
      ${canMark() ? `<a class="card tile" data-tone="checks" href="#/review"><div class="label">${icon("review")}<span>Marked by you</span></div><div class="value">${n.done} <span class="muted small">of ${n.all}</span></div><div class="sub">${plural(n.question, "question")}, ${n.issue} wrong${n.stale ? `, ${n.stale} reworded since` : ""}</div></a>` : `<div class="card tile" data-tone="checks"><div class="label">${icon("alert")}<span>Leave something open on purpose</span></div><div class="value">${all.filter(w => w.leaves).length}</div><div class="sub">each says who bears it</div></div>`}
    </div>
    <div class="toolbar">${canMark() ? `<button type="button" data-why="all" class="${WHY.only === "all" ? "on" : ""}">All (${all.length})</button><button type="button" data-why="mine" class="${WHY.only === "mine" ? "on" : ""}">Only what I have not marked (${n.all - n.done})</button>` : ""}
      <label class="filter">${icon("search", 15)}<input type="search" id="why-text" placeholder="A word, a function, a test" value="${esc(WHY.text)}" aria-label="Show the reasons with these words"></label><button type="button" data-why-open>Open every one</button></div>
    <div id="why-list">${[...by].map(([s, ws]) => `${s ? `<h2>${esc(s)}</h2>` : ""}<div class="card">${ws.map(w => whyEntry(w, w.id === focus)).join("")}</div>`).join("") || `<div class="card"><span class="muted">${WHY.only === "mine" && !words.length ? "You have marked every reason." : "No reason has these words."}</span></div>`}</div>`
      : `<div class="card">No reason is written yet. Write one whenever the contract does something a careful reader could take for a mistake: what it does, what goes wrong without it, and what it leaves. The skill's setup writes the empty <span class="mono">${esc(docName("why"))}</span>.</div>`}
    ${D.docs.limits.length ? `<p class="small muted">What the design accepts from the people and the contracts it trusts stands under <a href="#/docs/limits">Trust assumptions and known limits</a>.</p>` : ""}</div>`;
  const list = $("#why-list");
  if (!list) return;
  const fill = d => { const w = all.find(x => `why-${x.id}` === d.id), body = $(".body", d); if (d.open && !body.innerHTML) body.innerHTML = whyBody(w) + markBar(onWhy(w)); };       // a text is drawn when it is opened
  list.addEventListener("toggle", e => { if (e.target.classList.contains("why")) fill(e.target); }, true);
  m.querySelectorAll("[data-why]").forEach(b => b.addEventListener("click", () => { WHY.only = b.dataset.why; pageWhy(["why"], m); }));
  $("[data-why-open]", m).addEventListener("click", e => { const shut = e.target.dataset.done; list.querySelectorAll(".why").forEach(d => { d.open = !shut; fill(d); }); e.target.dataset.done = shut ? "" : "1"; e.target.textContent = shut ? "Open every one" : "Close every one"; });
  $("#why-text").addEventListener("input", e => { WHY.text = e.target.value; clearTimeout(WHY.due); WHY.due = setTimeout(() => { const at = $("#why-text")?.selectionStart; pageWhy(["why"], m); const box = $("#why-text"); if (box) { box.focus(); box.setSelectionRange(at, at); } }, 180); });
  if (focus) requestAnimationFrame(() => $(`#why-${CSS.escape(focus)}`)?.scrollIntoView({ block: "start" }));
}

/* ── the passages about one function ── */
const PASSAGE = { why: "The reasons", security: "What the contracts promise, and to whom", findings: "Findings", forkExposure: "Where it stands on Ethereum's changes", architecture: "How it fits together", dependencies: "What it depends on",
  attackMap: "Attacks that were tried", claimsMap: "Promises in the comments, and their tests", mutation: "Bugs planted in a copy, and what noticed them", sweep: "The sweep of known kinds of bugs", startHere: "For an auditor from outside" };
function passagesOf(f) {
  const p = D.passages, own = (p && p.by[String(f.id)]) || [], by = new Map();
  for (const [i, say] of own) { const x = p.list[i], k = x.kind === "other" ? x.doc : x.kind; (by.get(k) || by.set(k, []).get(k)).push({ ...x, say }); }
  const order = Object.keys(PASSAGE);
  return [...by].sort((a, b) => ((order.indexOf(a[0]) + 99) % 99) - ((order.indexOf(b[0]) + 99) % 99));
}
const passageCount = f => ((D.passages && D.passages.by[String(f.id)]) || []).length;
function whyPane(f) {
  const groups = passagesOf(f), whys = new Map(D.docs.why.map(w => [w.id, w])), t = new Set((f.tests || []).map(id => book().byFn.get(id)).filter(Boolean).flatMap(x => [x.id, x.name]));
  const held = D.docs.guarantees.filter(g => (g.tests || []).some(x => t.has(x)));
  const one = x => {
    const w = x.kind === "why" && whys.get(x.id);
    if (w) return `<details class="passage"><summary>${markDot(onWhy(w))}<span><b>${esc(w.id)}. ${ticked(w.title)}</b>${x.say ? `<q>${ticked(x.say)}</q>` : ""}</span></summary><div class="doc">${renderMarkdown(w.text, LINKED)}${w.without ? `<p><b>What goes wrong without it.</b></p>${renderMarkdown(w.without, LINKED)}` : ""}${w.leaves ? `<p><b>What it leaves, on purpose.</b></p>${renderMarkdown(w.leaves, LINKED)}` : ""}</div><p class="small"><a href="#/why/${w.id}">Open it on the page Why</a></p></details>`;
    return `<div class="passage"><q>${renderMarkdown(x.say, LINKED).replace(/^<p>|<\/p>$/g, "")}</q><a class="small muted" href="#/doc/${enc(x.doc)}/${x.line}">${esc(x.id ? `${x.id}, ` : "")}${esc(x.title)}, line ${x.line}</a></div>`;
  };
  return `${groups.map(([k, xs]) => `<h3>${esc(PASSAGE[k] || k)} <span class="muted small">${xs.length}</span></h3>${xs.slice(0, 12).map(one).join("")}${xs.length > 12 ? `<details class="small"><summary class="muted">${xs.length - 12} more</summary>${xs.slice(12).map(one).join("")}</details>` : ""}`).join("") || `<p class="muted small">No audit document names it. If a careful reader could take something it does for a mistake, write the reason in <span class="mono">${esc(docName("why"))}</span>.</p>`}
    ${held.length ? `<details class="small" style="margin-top:14px"><summary class="muted">${plural(held.length, "guarantee is", "guarantees are")} held by tests that run it</summary><ul>${held.map(g => `<li><a href="#/docs/${enc(g.id)}">${esc(g.id)}</a> ${lineOf(g.promise)}</li>`).join("")}</ul></details>` : ""}`;
}
