/* The review app's pages: the map, the audit checks, Ethereum's changes, the tests and the documents. Helpers (D, F, esc,
   st, seg, ...) are in app.js and md.js, the pictures in charts.js. */
"use strict";

/* Small circuit illustration for the section headings. */
function sectionTitle(key, title) {
  return `<h1 class="section-title" data-tone="${key}">${esc(title)}
    <svg class="emblem" viewBox="0 0 246 101" aria-hidden="true">
      <defs>
        <pattern id="grid" width="24" height="12" patternUnits="userSpaceOnUse">
          <path d="m0 0 24 12M24 0 0 12" fill="none" stroke="currentColor" opacity=".15" stroke-width=".6"/>
        </pattern>
        <path id="wires" d="m114 40-42-21H34M96 48H62L28 65H6m104 0L75 82H23m144-40 33-17h26m-56 27h57m-69 14 34 17h60"/>
      </defs>
      <rect width="246" height="101" fill="url(#grid)"/>
      <g fill="none" stroke="currentColor">
        <use href="#wires" opacity=".5"/><use href="#wires" class="flow" stroke-dasharray="9 93" stroke-width="2"/>
        <path d="m92 62 44 22 44-22m-88-6 44 22 44-22" opacity=".6"/>
        <path d="m92 50 44-22 44 22-44 22Z" fill="var(--surface)"/>
        <circle cx="136" cy="41" r="23" fill="var(--surface)"/>
        <circle cx="136" cy="41" r="23" fill="currentColor" fill-opacity=".12"/>
      </g>
      <g fill="currentColor"><circle cx="62" cy="48" r="2.5"/><circle cx="200" cy="25" r="2.5"/><circle cx="75" cy="82" r="2.5"/><circle cx="192" cy="83" r="2.5"/></g>
      <g transform="translate(123 28)">${icon(key, 26)}</g>
    </svg>
  </h1>`;
}

/* ── the map: who calls what ── */
function pageMap(parts, m) {
  const ix = D.index;
  const own = Object.values(ix.contracts).filter(c => c.where === "src" && (c.kind === "contract") && !c.abstract);
  const ownNames = new Set(own.map(c => c.name));
  const edges = [];   // [from, to, kind, count]
  const others = new Map();
  for (const c of own) {
    for (const [k, n] of Object.entries(c.out || {})) {
      const [to, kind] = k.split("|");
      if (to === c.name) continue;
      if (to.startsWith("(") || (ix.contracts[to] && ix.contracts[to].where === "test")) continue;   // a file's own functions are no contract
      edges.push([c.name, to, kind, n]);
      if (!ownNames.has(to)) {
        const t = ix.contracts[to];
        if (t && t.where === "test") continue;
        others.set(to, t ? (t.where === "lib" ? "a dependency in lib/" : t.kind === "interface" ? "interface of another contract" : t.kind === "library" ? "library, compiled in" : "contract") : "outside the project");
      }
    }
  }
  const actors = new Map();
  for (const c of own) {
    const entries = c.functions.map(F).filter(f => f && f.entry && f.mutating);
    if (entries.some(f => (f.guard || { open: true }).open)) { actors.set("anyone", (actors.get("anyone") || new Set()).add(c.name)); }
    for (const f of entries) if (!(f.guard || { open: true }).open) {
      const who = guardText(f);
      actors.set(who, (actors.get(who) || new Set()).add(c.name));
    }
  }
  for (const [who, cs] of actors) for (const cn of cs) {
    const n = (ix.contracts[cn].functions.map(F).filter(f => f && f.entry && f.mutating && (who === "anyone" ? (f.guard || { open: true }).open : guardText(f) === who))).length;
    edges.push(["@" + who, cn, "calls", n]);
  }
  // a long column says its kinds first: three boxes or more of one kind become one, and the table below keeps every line
  const bare = n => n.replace(/^@/, "").replace(/@\S+\.sol$/, "");      // a name two files share carries its file after an @
  const inOne = new Map(), pack = (names, kindOf, title) => {
    if (names.length <= 8) return [];
    const kinds = new Map();
    names.forEach(n => (kinds.get(kindOf(n)) || kinds.set(kindOf(n), []).get(kindOf(n))).push(n));
    return [...kinds].filter(([, l]) => l.length > 2).map(([k, l]) => { l.forEach(n => inOne.set(n, "#" + k)); return { id: "#" + k, name: title(k, l.length), sub: l.slice(0, 3).map(bare).join(", ") + ", \u2026", tip: l.map(bare).join(", ") }; });
  };
  const KINDS = { "library, compiled in": "libraries", "interface of another contract": "interfaces", "a dependency in lib/": "dependencies in lib/", contract: "other contracts", "outside the project": "outside the project" };
  const boxes = pack([...others.keys()], n => others.get(n), (k, n) => `${n} ${KINDS[k] || k}`);
  const callers = pack([...actors.keys()].filter(a => a !== "anyone").map(a => "@" + a), () => "callers", (k, n) => `${n} named callers`);
  const drawn = new Map();
  for (const [a, b, kind, n] of edges) {
    const x = inOne.get(a) || a, y = inOne.get(b) || b, key = [x, y, kind].join("|"), had = drawn.get(key) || drawn.set(key, [x, y, kind, 0]).get(key);
    had[3] += n;
  }
  const cols = [[...actors.keys()].filter(a => !inOne.has("@" + a)).map(a => ({ id: "@" + a, name: a, sub: "a caller" })).concat(callers),
    own.map(c => ({ id: c.name, name: c.name, sub: (() => { const e = c.functions.map(F).filter(f => f && f.entry); const w = e.filter(f => f.mutating).length; return `${w} entry point${w === 1 ? "" : "s"}, ${e.length - w} read${e.length - w === 1 ? "" : "s"}`; })(), href: codeHref(c.file, c.line) })),
    [...others].filter(([n]) => !inOne.has(n)).map(([n, k]) => ({ id: n, name: (ix.contracts[n] || {}).short || bare(n), sub: k, href: ix.contracts[n] && ix.files[ix.contracts[n].file] ? codeHref(ix.contracts[n].file, ix.contracts[n].line) : null })).concat(boxes)];
  const label = id => (boxes.concat(callers).find(b => b.id === id) || { name: bare(id) }).name;
  const W = 250, H = 58, GAPY = 14, GAPX = 125, TOP = 43;
  const rowsMax = Math.max(1, ...cols.map(c => c.length));
  const height = TOP + rowsMax * (H + GAPY) + 10;
  const pos = {};
  cols.forEach((col, ci) => {
    const off = (rowsMax - col.length) * (H + GAPY) / 2;
    col.forEach((n, i) => { pos[n.id] = { x: 10 + ci * (W + GAPX), y: TOP + off + i * (H + GAPY) }; });
  });
  const titles = ["Who calls", "The app's contracts", "What they call"];
  let svg = `<svg class="map" viewBox="0 0 ${20 + 3 * W + 2 * GAPX} ${height}" role="img" aria-label="Who calls the app's contracts, and what the contracts call. The table below holds the same.">`;
  titles.forEach((t, i) => { svg += `<text class="col" x="${10 + i * (W + GAPX)}" y="16">${esc(t)}</text>`; });
  for (const [a, b, kind, n] of drawn.values()) {
    if (!pos[a] || !pos[b]) continue;
    const back = pos[b].x <= pos[a].x;
    const x1 = pos[a].x + (back ? 0 : W), y1 = pos[a].y + H / 2, x2 = pos[b].x + (back ? W : 0), y2 = pos[b].y + H / 2;
    const dx = Math.max(40, Math.abs(x2 - x1) / 2) * (back ? -1 : 1);
    const d = back && Math.abs(x1 - x2) < 5 ? `M${x1 + W},${y1} C${x1 + W + 50},${y1} ${x2 + 50},${y2} ${x2},${y2}` : `M${x1},${y1} C${x1 + dx},${y1} ${x2 - dx},${y2} ${x2},${y2}`;
    svg += `<path class="e ${/^@|^#callers/.test(a) ? "from-user" : "to-code"}" d="${d}" data-a="${esc(a)}" data-b="${esc(b)}" data-tip="${esc(`${label(a)} to ${label(b)}: ${n} ${kind === "calls" ? "entry points" : kind + " call" + (n === 1 ? "" : "s")}`)}"/>`;
  }
  const nodeIcons = ["user", "cube", "code"];
  for (const [ci, col] of cols.entries()) for (const n of col) {
    const p = pos[n.id];
    svg += `<g class="n col-${ci}" data-id="${esc(n.id)}" ${n.href ? `data-href="${esc(n.href)}"` : ""} transform="translate(${p.x},${p.y})">` +
      `<title>${esc(n.tip || n.name)}</title><rect class="node" width="${W}" height="${H}" rx="10"/>
       <rect class="badge" x="12" y="13" width="32" height="32" rx="9"/>
       <g transform="translate(19 20)">${icon(nodeIcons[ci])}</g>
       <text x="55" y="25">${esc(n.name.length > 27 ? n.name.slice(0, 26) + "…" : n.name)}</text>
       <text class="sub" x="55" y="42">${esc(n.sub.length > (n.tip ? 28 : 33) ? n.sub.slice(0, n.tip ? 27 : 32) + "…" : n.sub)}</text>
       ${ci !== 0 ? `<circle cx="0" cy="29" r="3.5"/>` : ""}
       ${ci !== 2 ? `<circle cx="${W}" cy="29" r="3.5"/>` : ""}</g>`;
  }
  svg += "</svg>";

  const entries = ix.entryPoints.map(F).filter(f => f && f.where === "src" && f.mutating);
  const sel = F(parts[1]) || entries[0];
  const homes = [...new Set(entries.map(f => f.contract))], mine = entries.filter(f => sel && f.contract === sel.contract);
  const stay = parts[1] && $(".page.map-page") ? main().scrollTop : null;
  m.innerHTML = `<div class="page map-page">
    ${sectionTitle("map", "Map")}
    <p class="lead">Who can call the app's contracts, and which contracts they call in turn. Point at a box to see its lines; click a contract to read it.</p>
    <div class="card mapwrap">${svg}</div>
    <details class="small" style="margin:8px 2px"><summary class="muted">The same as a table</summary>
      <div class="card tablecard" style="margin-top:8px"><table><thead><tr><th>From</th><th>To</th><th>Kind</th><th class="num">Calls</th></tr></thead><tbody>
      ${edges.map(e => `<tr><td>${esc(e[0].replace(/^@/, ""))}</td><td>${esc(e[1])}</td><td>${esc(e[2] === "calls" ? "calls an entry point" : e[2])}</td><td class="num">${e[3]}</td></tr>`).join("")}</tbody></table></div></details>
    <h2>What one call does</h2>
    <p class="lead">Pick an entry point. The line shows its steps in the order they run; the tree under it names every function, down to the calls that leave the contract.</p>
    ${homes.length > 1 ? `<div class="toolbar homes"><span class="muted small">Contract</span>${homes.map(c => `<a class="btn ${sel && sel.contract === c ? "on" : ""}" href="#/map/${entries.find(f => f.contract === c).id}">${esc((ix.contracts[c] || {}).short || c)}</a>`).join("")}</div>` : ""}
    <div class="toolbar">${mine.map(f => `<a class="btn ${sel && sel.id === f.id ? "on" : ""}" href="#/map/${f.id}">${esc(f.name)}</a>`).join("")}</div>
    ${sel ? `<div class="card" style="margin-bottom:12px">${trace(sel)}</div>` : ""}
    <div class="card tree">${sel ? callTree(sel) : '<p class="muted">No entry point changes state.</p>'}</div>
    <h2>Who touches which state${homes.length > 1 && sel ? `, from ${esc((ix.contracts[sel.contract] || {}).short || sel.contract)}` : ""}</h2>
    <p class="lead">Every state name an entry point can change, itself or through what it runs. A column with one full square is written from one place only.</p>
    <div class="card">${stateGrid(mine)}</div>
  </div>`;
  if (stay != null) main().scrollTop = stay; else if (parts[1]) $(".map-page .toolbar").scrollIntoView();
  const svgEl = $("svg.map", m);
  svgEl.addEventListener("mouseover", e => {
    const g = e.target.closest("g.n");
    const id = g ? g.dataset.id : null;
    svgEl.querySelectorAll("path.e").forEach(p => { const on = id && (p.dataset.a === id || p.dataset.b === id); p.classList.toggle("on", !!on); p.classList.toggle("dim", !!id && !on); });
  });
  svgEl.addEventListener("mouseleave", () => svgEl.querySelectorAll("path.e").forEach(p => p.classList.remove("on", "dim")));
  svgEl.addEventListener("click", e => { const g = e.target.closest("g.n[data-href]"); if (g) location.hash = g.dataset.href; });
}

function callTree(root) {
  const rows = [];
  const walk = (f, depth, kind, path) => {
    const bits = [];
    if (f.writes.length) bits.push("writes " + [...new Set(f.writes.map(w => w.field))].join(", "));
    if (f.emits.length) bits.push("emits " + [...new Set(f.emits.map(e => (D.index.decls[String(e.to)] || {}).name))].join(", "));
    if (f.reverts.length) bits.push("can refuse with " + [...new Set(f.reverts.map(e => (D.index.decls[String(e.to)] || {}).name))].join(", "));
    const outside = f.contractKind === "interface" || f.where !== "src";
    rows.push(`<div class="row" style="padding-left:${depth * 22}px">${depth ? `<span class="muted mono">${outside ? "\u2197" : "\u2514"}</span>` : ""}${fnLink(f.id)}` +
      `${kind ? `<span class="chip">${esc(outside ? "leaves the contract" : kind)}</span>` : `<span class="chip">${esc(guardText(f))} may call</span>`}<span class="what">${esc(bits.join("; "))}</span></div>`);
    if (outside || depth > 7) return;
    const seen = new Set();
    for (const c of [...f.calls].sort((a, b) => a.line - b.line)) {
      const t = F(c.to);
      if (!t || seen.has(c.to) || path.has(c.to)) continue;
      seen.add(c.to);
      walk(t, depth + 1, c.kind, new Set([...path, c.to]));
    }
    for (const x of f.facts.filter(x => x.k === "lowcall" || x.k === "valuecall")) {
      rows.push(`<div class="row" style="padding-left:${(depth + 1) * 22}px"><span class="muted mono">\u2197</span><a class="mono" href="${codeHref(f.file, x.line)}">${esc(x.op || "call")} ${esc(x.to || "")}</a><span class="chip">leaves the contract</span></div>`);
    }
  };
  walk(root, 0, "", new Set([root.id]));
  return rows.join("");
}

/* ── audit checks ── */
let CHECK_FILTER = "open";
function pageChecks(parts, m) {
  const c = D.checks;
  const only = parts[1] || "";
  const groups = Object.fromEntries(c.groups.map(g => [g.id, g]));
  const hits = c.hits.filter(h => only ? h.rule === only : CHECK_FILTER === "all" ? true : CHECK_FILTER === "open" ? isOpen(h)
    : CHECK_FILTER === "answered" ? (h.answer && !h.answer.stale) : h.sev === CHECK_FILTER);
  const open = c.hits.filter(isOpen);
  const byRule = new Map();
  for (const h of hits) (byRule.get(h.rule) || byRule.set(h.rule, []).get(h.rule)).push(h);
  const clean = c.rules.filter(r => !c.perRule[r.id]);
  const filters = [["open", `Open (${open.length})`], ["fail", "Breaks a rule"], ["look", "To read"], ["note", "Notes"], ["answered", "Answered"], ["all", "All"]];
  let body = "";
  for (const r of c.rules) {
    const hs = byRule.get(r.id);
    if (!hs) continue;
    body += `<div class="card" style="margin-bottom:12px" id="rule-${esc(r.id)}">
      <div class="item" style="padding-top:2px"><div class="head"><span class="rule-id">${esc(r.id)}</span><span class="title">${esc(r.title)}</span>${st(...SEV[r.sev])}<span class="chip">${esc((groups[r.group] || {}).title || r.group)}</span></div>
      <p style="margin:6px 0 4px">${esc(r.rule)}</p><p class="muted small" style="margin:0 0 4px">${esc(r.why)}</p>
      ${r.ask ? `<p class="small" style="margin:0 0 4px"><b>The question to answer:</b> ${esc(r.ask)}</p>` : ""}
      <p class="small" style="margin:0"><a href="#/ref/${enc(r.ref)}">${esc(r.refNote || "Read the reference")}</a></p></div>
      ${hs.map(h => hitBlock(h)).join("")}</div>`;
  }
  m.innerHTML = `<div class="page">
    ${sectionTitle("checks", "Audit checks")}
    <p class="lead">Each check looks for one pattern in the code the compiler read. A place it marks may be perfectly right: the point is that
      somebody reads it and writes the answer down. A clean scan does not prove that no bug exists.</p>
    <div class="grid g4">
      <div class="card tile" data-tone="fail"><div class="label">${icon("alert")}<span>Break a rule</span></div><div class="value">${c.summary.fail}</div><div class="sub">to fix, or to justify in writing</div></div>
      <div class="card tile" data-tone="forks"><div class="label">${icon("note")}<span>To read and answer</span></div><div class="value">${c.summary.look}</div><div class="sub">${c.summary.answered} of ${c.summary.fail + c.summary.look} answered, places that break a rule included</div></div>
      <div class="card tile" data-tone="docs"><div class="label">${icon("info")}<span>Notes</span></div><div class="value">${c.summary.note}</div><div class="sub">nothing to answer</div></div>
      <div class="card tile" data-tone="checks"><div class="label">${icon("checks")}<span>Rules that found nothing</span></div><div class="value">${c.summary.rulesClean} of ${c.summary.rulesRun}</div><div class="sub">listed at the end of this page</div></div>
    </div>
    <div class="grid checks-charts charts">${chartCard("Every rule, one square each", `${c.summary.rulesRun} rules by subject. Click a square to read its rule.`, rulesWall())}
      ${chartCard("Where the marks are", "The functions with the most marks", whereMarks())}</div>
    <div class="toolbar">${only ? `<a class="btn" href="#/checks">Show every rule</a><span class="muted small">Showing ${esc(only)} only.</span>`
      : filters.map(f => `<button type="button" data-filter="${f[0]}" class="${CHECK_FILTER === f[0] ? "on" : ""}">${esc(f[1])}</button>`).join("")}</div>
    ${body || `<div class="card">${st("good", OKG, "Nothing in this view.")}</div>`}
    <h2>Rules that found nothing</h2>
    <div class="card">${clean.map(r => `<details class="fold"><summary><span class="rule-id">${esc(r.id)}</span><span>${esc(r.title)}</span></summary><div class="body"><p>${esc(r.rule)}</p><p class="muted small">${esc(r.why)}</p><p class="small"><a href="#/ref/${enc(r.ref)}">Read the reference</a></p></div></details>`).join("") || '<span class="muted">Every rule found something.</span>'}</div>
    ${Object.keys(c.sizes || {}).length ? `<h2>Sizes of the built contracts</h2><div class="card" style="margin-bottom:12px">${sizeBars()}</div><div class="card tablecard"><table><thead><tr><th>Contract</th><th class="num">Runtime, bytes</th><th class="num">Room under 24,576</th><th class="num">Room under 65,536</th><th class="num">State gas to deploy</th></tr></thead><tbody>
      ${Object.entries(c.sizes).map(([n, s]) => `<tr><td class="mono">${esc(n)}</td><td class="num">${s.runtime.toLocaleString("en-US")}</td><td class="num">${(24576 - s.runtime).toLocaleString("en-US")}</td><td class="num">${(65536 - s.runtime).toLocaleString("en-US")}</td><td class="num">${s.stateGas.toLocaleString("en-US")}</td></tr>`).join("")}</tbody></table></div>
      <p class="small muted">24,576 bytes is today's limit (EIP-170). 65,536 is the limit of EIP-7954, scheduled for Glamsterdam. The state gas is (bytes + 120) x 1,530, the price of EIP-8037.</p>` : ""}
  </div>`;
  m.querySelectorAll("[data-filter]").forEach(b => b.addEventListener("click", () => { CHECK_FILTER = b.dataset.filter; pageChecks(parts, m); }));
  m.querySelectorAll("[data-answer]").forEach(b => b.addEventListener("click", () => sendAnswer(b)));
  if (only && $(`#rule-${CSS.escape(only)}`)) requestAnimationFrame(() => $(`#rule-${CSS.escape(only)}`)?.scrollIntoView());
}

function hitBlock(h) {
  const a = h.answer || {};
  const where = h.fn != null ? fnLink(h.fn) : `<span class="mono">${esc(h.contract || h.file || "the project")}</span>`;
  return `<div class="item" data-key="${esc(h.key)}" data-hash="${esc(h.hash)}"><div class="head">${where}${h.file && h.line ? `<a class="small muted" href="${codeHref(h.file, h.line)}">${esc(h.file)}:${h.lines.length > 1 ? h.lines.join(", ") : h.line}</a>` : ""}${hitState(h)}</div>
    ${h.text ? `<a class="codeline" href="${codeHref(h.file, h.line)}">${highlightSol(h.text)}</a>` : ""}
    ${h.msgs.length ? `<div class="small muted">${esc(h.msgs.join("; "))}</div>` : ""}
    ${h.sev === "note" ? "" : D.of ? (a.note ? `<p class="site-answer">${esc(a.note)}</p>` : "") : `<div class="answer"><textarea placeholder="Why it is right here, or what is wrong. One reading per sentence." aria-label="Your answer">${esc(a.note || "")}</textarea>
      <div class="row"><button type="button" class="btn ${a.state === "ok" && !a.stale ? "on" : ""}" data-answer="ok">It is right, for the reason written</button>
      <button type="button" class="btn ${a.state === "issue" && !a.stale ? "on" : ""}" data-answer="issue">It is an issue</button>
      ${a.state ? `<button type="button" class="btn" data-answer="">Clear</button><span class="muted small">answered ${esc(a.at || "")}${a.by ? ` from ${esc(a.by)}: confirm it, or change it here` : ""}</span>` : ""}</div></div>`}</div>`;
}

async function sendAnswer(btn) {
  const item = btn.closest("[data-key]");
  const state = btn.dataset.answer;
  const note = state === "" ? "" : $("textarea", item).value.trim();
  if (state === "ok" && !note) { $("textarea", item).focus(); $("textarea", item).placeholder = "Write the reason first: an answer without one says nothing to the next reader."; return; }
  const r = await fetch("/api/answer", { method: "POST", headers: { "Content-Type": "application/json", "X-Review-Token": D.token },
    body: JSON.stringify({ key: item.dataset.key, state, note, hash: item.dataset.hash }) });
  const j = await r.json();
  if (!j.ok) { alert(j.error || "The answer was not saved."); return; }
  const y = main().scrollTop;
  await load();
  main().scrollTop = y;
}

/* ── Ethereum's coming changes ── */
function rowState(r) { return st(...ROW[r.state]); }
function forkParts(c) {
  return [["good", (c.tied || 0) + (c.answered || 0), "answered"], ["serious", c.owed || 0, "touch this code, no answer"], ["warning", c.read || 0, "to read by hand"],
    ["quiet", c.untouched || 0, "touch nothing found"], ["none", c.nothing || 0, "no answer needed: not observable, or declined"]];
}
function rowsTable(rows) {
  const R = D.roadmap;
  return `<div class="card">${rows.map(r => `<details class="fold"><summary><span style="min-width:74px" class="mono small">${r.eip ? "EIP-" + r.eip : ""}</span>
      <span style="flex:1"><b style="font-weight:600">${esc(r.title)}</b><br><span class="small muted">${firm(r)} <span style="margin-left:6px">${esc((R.forks.find(f => f.key === r.fork) || {}).title || r.fork || "")}</span></span></span>${rowState(r)}</summary>
    <div class="body"><dl class="kv"><dt>Level, as its source says</dt><dd>${esc(r.level)} <span class="muted small">(read ${esc(r.read)})</span></dd>
      <dt>What a contract sees</dt><dd class="doc">${renderMarkdown(r.sees)}</dd>
      ${r.risk ? `<dt>The risk</dt><dd class="doc">${renderMarkdown(r.risk)}</dd>` : ""}${r.breaks ? `<dt>What it would break</dt><dd class="doc">${renderMarkdown(r.breaks)}</dd>` : ""}
      <dt>How a test answers it</dt><dd class="doc">${r.test ? renderMarkdown(r.test) : `<span class="muted">${esc(R.kinds[r.kind] || r.kind)}</span>`}</dd>
      <dt>Touches in your code</dt><dd>${r.mech.length ? r.mech.map(id => { const mc = R.mechanisms.find(x => x.id === id); return `<a class="chip" href="#/forks/m/${enc(id)}">${esc(mc.title)} (${mc.entries.length})</a>`; }).join(" ") : '<span class="muted">no mechanism this app knows</span>'}</dd>
      <dt>Your answer</dt><dd>${r.tests.length ? r.tests.map(t => `<span class="chip mono">${esc(t)}</span>`).join(" ") : ""} ${esc(r.note || "")}${r.through ? ` <span class="muted small">(through the answer for ${esc(r.through)})</span>` : ""}
        ${!r.tests.length && !r.note ? `<span class="muted">none. In <span class="mono">${esc(R.ties.file)}</span>, the key of this row is <span class="mono">${esc(r.key)}</span>.</span>` : ""}</dd></dl></div></details>`).join("")}</div>`;
}
function pageForks(parts, m) {
  const R = D.roadmap;
  if (parts[1] === "f") return pageFork(parts, m);
  if (parts[1] === "m") return pageMech(parts, m);
  const s = R.summary;
  const pts = D.docs.exposure.points;
  m.innerHTML = `<div class="page">
    ${sectionTitle("forks", "Ethereum's coming changes")}
    <p class="lead">A contract that cannot be changed has to stay right through every fork after its deployment. This page ties each change to the
      functions it touches. The registry was checked on <b>${esc(R.checked)}</b>: a level or a date may have moved since, and
      <a href="#/ref/${enc("references/forks/roadmap.md")}">the roadmap reference</a> says how to check again.</p>
    ${expiryBox(D, "forks")}
    <div class="grid g4">
      <div class="card tile" data-tone="forks"><div class="label">${icon("forks")}<span>Scheduled or live, touching this code, without an answer that holds</span></div><div class="value">${s.scheduledOpen}</div><div class="sub">of ${s.scheduled} a contract can observe</div></div>
      <div class="card tile" data-tone="checks"><div class="label">${icon("checks")}<span>Answered by a test or in words</span></div><div class="value">${s.states.tied + s.states.answered}</div><div class="sub">in ${esc(R.ties.file)}${R.ties.exists ? "" : ", which does not exist yet"}</div></div>
      <div class="card tile" data-tone="tests"><div class="label">${icon("code")}<span>Touch this code, any level</span></div><div class="value">${s.states.owed + s.states.tied + s.states.answered}</div><div class="sub">${s.states.untouched} touch nothing the scan found</div></div>
      <div class="card tile" data-tone="docs"><div class="label">${icon("layers")}<span>Rows of the registry</span></div><div class="value">${s.rows}</div><div class="sub">${s.states.nothing} are nothing a contract observes, or declined</div></div>
    </div>
    ${R.ties.unknownKeys.length || R.ties.missingTests.length ? `<div class="notice bad">${esc(R.ties.file)} is out of step: ${esc([...R.ties.unknownKeys.map(k => "`" + k + "` is no row of the registry"), ...R.ties.missingTests.map(t => t + " is no test")].join("; "))}</div>` : ""}
    <h2>The upgrades in a line</h2>
    <p class="lead">From what is live today to what is only an idea. Each column is one upgrade; click it to read its changes.</p>
    <div class="card">${forkLine()}</div>
    <h2>What each upgrade can change</h2>
    <p class="lead">A row is one thing a fork can change, a column one upgrade. The number says how many of its changes touch that thing, and the colour of the square shows the one furthest from an answer.</p>
    <div class="card">${forkGrid()}</div>
    <h2>By what it touches in your code</h2>
    <p class="lead">Start here. Each line is one thing a fork can change; the bar is the share of your entry points that reach it.</p>
    <div class="card tablecard mechanisms"><table><thead><tr><th>What can change</th><th style="width:190px">Entry points and reads that reach it</th><th class="num">Functions</th><th class="num">Rows</th><th class="num">Open checks</th></tr></thead><tbody>
      ${R.mechanisms.map(mc => { const tot = D.index.entryPoints.length || 1; return `<tr class="click" data-href="#/forks/m/${enc(mc.id)}"><td><a href="#/forks/m/${enc(mc.id)}">${esc(mc.title)}</a></td>
        <td data-label="Entry points and reads"><div style="display:flex;gap:8px;align-items:center"><div class="meter" style="flex:1" data-tip="${mc.entries.length} of ${tot} entry points"><span style="width:${100 * mc.entries.length / tot}%"></span></div><span class="small" style="width:22px;text-align:right">${mc.entries.length}</span></div></td>
        <td class="num" data-label="Functions">${mc.fns.length}</td><td class="num" data-label="Rows">${mc.rows.length}</td><td class="num" data-label="Open checks">${mc.hits.filter(k => { const h = D.checks.hits.find(x => x.key === k); return h && isOpen(h); }).length}</td></tr>`; }).join("")}</tbody></table></div>
    <h2>By upgrade</h2>
    <div class="grid g3">${R.forks.filter(f => f.rows.length).map(f => `<a class="card tile" href="#/forks/f/${enc(f.key)}"><div style="font-weight:600">${esc(f.title)}</div>
      <div class="sub">${esc(f.blurb || "")}</div>${seg(forkParts(f.counts), f.title)}<div class="sub">${f.counts.rows} row${f.counts.rows === 1 ? "" : "s"}; ${f.counts.owed} touch${f.counts.owed === 1 ? "es" : ""} this code without an answer</div></a>`).join("")}</div>
    <div style="margin-top:10px">${legend([["good", "", "answered"], ["serious", "", "touches this code, no answer"], ["warning", "", "to read by hand"], ["quiet", "", "touches nothing found"], ["none", "", "no answer needed: not observable, or declined"]])}</div>
    <h2>Where the project says it stands</h2>
    ${D.docs.exposure.exists ? `<div class="card">${pts.map(p => `<div class="item"><div class="head"><span class="title">${esc(p.title)}</span>${p.state === "fine" ? st("good", OKG, "fine") : st("warning", "?", p.unanswered ? "not answered yet" : "to check")}
        ${p.by ? `<span class="muted small">${esc(p.by)}</span>` : ""}</div><p class="small" style="margin:4px 0 0">${esc(p.why)}</p></div>`).join("") || '<span class="muted">The file has no point with a state line yet.</span>'}</div>
      <p class="small muted">Read from <a href="#/doc/${enc("audit/FORK-EXPOSURE.md")}">audit/FORK-EXPOSURE.md</a>; ${D.docs.exposure.rulesAnswered} of ${D.docs.exposure.rules.length} rules are answered there.</p>`
      : `<div class="card">There is no <span class="mono">audit/FORK-EXPOSURE.md</span> yet. It is the project's own answer, rule by rule; the skill's setup script writes its template.</div>`}
    <h2>What does not change</h2>
    <div class="card doc">${renderMarkdown(R.unchanged, { link: h => refLink("references/forks/roadmap.md", h) })}</div>
  </div>`;
}
function pageFork(parts, m) {
  const R = D.roadmap;
  const f = R.forks.find(x => x.key === parts[2]);
  if (!f) return pageForks(["forks"], m);
  const rows = f.rows.map(i => R.rows[i]);
  const order = { owed: 0, read: 1, tied: 2, answered: 2, untouched: 3, nothing: 4 };
  rows.sort((a, b) => order[a.state] - order[b.state] || (FIRM[b.firm] || 0) - (FIRM[a.firm] || 0));
  m.innerHTML = `<div class="page"><div class="crumbs"><a href="#/forks">Ethereum's coming changes</a> / ${esc(f.title)}</div>
    <h1>${esc(f.title)}</h1><p class="lead">${esc(f.blurb || "")} <a href="#/ref/${enc(f.doc)}">Read its reference file.</a> Checked ${esc(R.checked)}.</p>
    ${seg(forkParts(f.counts), f.title)}${legend(forkParts(f.counts).filter(p => p[1]))}
    <h2>What it touches</h2><p class="lead">One square for each of its changes. A change that touches two things stands in two lines.</p><div class="card">${forkTouches(f)}</div>
    ${f.snapText ? `<h2>The snapshot</h2><div class="card doc full"><p class="small muted">${esc(f.snapTitle || "")}</p>${renderMarkdown(f.snapText, { link: h => refLink("references/forks/roadmap.md", h) })}</div>` : ""}
    <h2>Its rows, the ones that touch this code first</h2>${rowsTable(rows)}</div>`;
}
function pageMech(parts, m) {
  const R = D.roadmap;
  const mc = R.mechanisms.find(x => x.id === parts[2]);
  if (!mc) return pageForks(["forks"], m);
  const rows = mc.rows.map(i => R.rows[i]).sort((a, b) => (FIRM[b.firm] || 0) - (FIRM[a.firm] || 0));
  const hits = D.checks.hits.filter(h => mc.hits.includes(h.key));
  const pts = (mc.points || []).map(i => D.docs.exposure.points[i]).filter(Boolean);
  m.innerHTML = `<div class="page"><div class="crumbs"><a href="#/forks">Ethereum's coming changes</a> / what it touches</div>
    <h1>${esc(mc.title)}</h1><p class="lead">${esc(mc.plain).replace(/`([^`]+)`/g, "<code>$1</code>")}</p>
    <h2>In your code</h2>
    <div class="card" style="margin-bottom:12px"><p class="small muted" style="margin-bottom:12px">One square for each entry point that changes state.</p>${reachWall(mc)}</div>
    <div class="card">${mc.fns.length ? `<p class="small muted" style="margin-bottom:6px">Functions that do it themselves (${mc.features.filter(k => mc.fns.some(id => (R.features[id] || {})[k] === "own")).map(k => R.featureNames[k]).join("; ")}):</p><div class="chips">${mc.fns.map(id => `<a class="chip mono" href="#/fn/${id}">${esc(F(id).short)}</a>`).join("")}</div>` : st("good", OKG, "No function of the project does this.")}
      ${mc.entries.length ? `<p class="small muted" style="margin:12px 0 6px">Entry points that reach it:</p><div class="chips">${mc.entries.map(id => `<a class="chip mono" href="#/fn/${id}">${esc(F(id).short)}</a>`).join("")}</div>` : ""}</div>
    ${hits.length ? `<h2>Audit checks that look for it</h2><div class="card">${hits.map(h => `<div class="item"><div class="head">${h.fn != null ? fnLink(h.fn) : ""}<a href="#/checks/${enc(h.rule)}">${esc(h.rule)} ${esc(ruleOf(h.rule).title)}</a>${hitState(h)}</div></div>`).join("")}</div>` : ""}
    ${pts.length ? `<h2>What the project wrote about it</h2><div class="card">${pts.map(p => `<div class="item"><div class="head"><span class="title">${esc(p.title)}</span>${p.state === "fine" ? st("good", OKG, "fine") : st("warning", "?", p.unanswered ? "not answered yet" : "to check")}</div><p class="small" style="margin:4px 0 0">${esc(p.why)}</p></div>`).join("")}</div>` : ""}
    <h2>The rules that survive it</h2>
    ${(mc.rules || []).map(n => R.rules[String(n)]).filter(Boolean).map(r => `<div class="card doc" style="margin-bottom:10px"><h3 style="margin-top:0">Rule ${r.n}. ${esc(r.title)}</h3>
      ${renderMarkdown(r.rule)}<details class="small"><summary class="muted">Why, the smell in the code, and what to do instead</summary>
      <p><b>Why.</b></p>${renderMarkdown(r.why)}<p><b>Smell.</b></p>${renderMarkdown(r.smell)}<p><b>Instead.</b></p>${renderMarkdown(r.instead)}</details>
      <p class="small"><a href="#/ref/${enc(r.ref)}">Open the fork-proof rules</a></p></div>`).join("")}
    <h2>The changes behind it</h2>${rowsTable(rows)}</div>`;
}

/* ── tests ── */
function pageTests(parts, m) {
  const P = D.plan, ix = D.index, s = P.summary;
  const focus = +parts[1] || 0;
  const suites = new Map();
  for (const t of ix.tests) (suites.get(t.suite) || suites.set(t.suite, []).get(t.suite)).push(t);
  const planParts = [["good", s.held, "held"], ["warning", s.read, "to read"], ["none", s.owed, "owed"]];
  m.innerHTML = `<div class="page">
    ${sectionTitle("tests", "Tests")}
    <p class="lead">The plan below is generated from the entry points of the code: one line for each promise a test owes. Beside each line stands what the
      test tree shows today. <a href="#/ref/${enc("references/testing/framework.md")}">The framework, step by step</a> says how to build each layer.</p>
    ${ix.testsOk ? "" : `<div class="notice bad"><b>The tests do not compile</b>, so the contracts were read alone and no test is counted. The compiler said:<pre class="codeline">${esc((ix.testErrors || []).join("\n").slice(0, 1500))}</pre></div>`}
    <div class="grid g4">
      <div class="card tile" data-tone="tests"><div class="label">${icon("tests")}<span>Tests</span></div><div class="value">${s.tests}</div><div class="sub">${plural(P.invariantTests, "invariant")}, ${plural(P.coverageWalks, "coverage walk")}</div></div>
      <div class="card tile" data-tone="checks"><div class="label">${icon("checks")}<span>Lines of the plan held</span></div><div class="value">${s.held} of ${s.items}</div>${seg(planParts, "Lines of the plan")}<div class="sub">${s.read} to read, ${s.owed} owed</div></div>
      <div class="card tile" data-tone="forks"><div class="label">${icon("entry")}<span>Entry points no test reaches</span></div><div class="value">${s.untested}</div><div class="sub">of ${s.entries} that change state</div></div>
      <div class="card tile" data-tone="docs"><div class="label">${icon("map")}<span>Next step of the framework</span></div><div class="value">${s.next == null ? "All done" : s.next}</div><div class="sub">${esc((P.ladder.find(x => x.n === s.next) || { title: "every step is done or optional" }).title)}</div></div>
    </div>
    <h2>The framework, step by step</h2>
    <div class="card" style="margin-bottom:12px">${stepPath()}</div>
    <div class="card steps">${P.ladder.map(x => `<div class="step ${x.state === "done" ? "done" : ""}"><div class="n">${x.n}</div><div><b style="font-weight:600">${esc(x.title)}</b> <span class="muted">${esc(x.what)}</span>
      <div class="small muted">${esc(x.evidence.join("; "))}</div></div><div>${st(...LADDER[x.state])}</div></div>`).join("")}</div>
    <h2>The plan in one look</h2>
    <div class="grid plan-charts charts">${chartCard("One square for each promise a test owes", "By entry point. Point at a square to read its line.", planWall())}
      ${chartCard("The tests, by kind", `${plural(s.tests, "test")} in ${plural(suites.size, "contract")}`, testKinds())}</div>
    <h2>The plan, entry point by entry point</h2>
    <div class="legend" style="margin-bottom:8px"><span>${st(...PLAN.held)}: a test that reaches the entry point names the error or the event, or is of the kind asked for</span>
      <span>${st(...PLAN.read)}: tests reach it; read whether one covers the line</span><span>${st(...PLAN.owed)}: nothing covers it</span></div>
    <div class="card">${P.entries.map(e => `<details class="fold" ${focus === e.fn ? "open" : ""} id="plan-${e.fn}"><summary><span style="flex:1">${fnLink(e.fn)} <span class="muted small">ids ${esc(e.family)}n, ${plural(e.tests, "test")}</span></span>
      <span style="width:160px">${seg([["good", e.held, "held"], ["warning", e.read, "to read"], ["none", e.owed, "owed"]], e.short)}</span><span class="small muted" style="width:120px;text-align:right">${e.held} / ${e.items.length} held</span></summary>
      <div class="body"><table><tbody>${e.items.map(i => `<tr><td style="width:110px">${st(...PLAN[i.state])}</td><td>${renderMarkdown(i.text).replace(/^<p>|<\/p>$/g, "")}</td><td class="small muted" style="width:240px">${esc(i.why)}</td></tr>`).join("")}</tbody></table></div></details>`).join("") || '<span class="muted">No entry point changes state.</span>'}</div>
    <h2>Invariants the state suggests</h2>
    <div class="card"><ul style="margin:0;padding-left:20px">${P.invariants.map(i => `<li>${renderMarkdown(i.text).replace(/^<p>|<\/p>$/g, "")} <span class="muted small">(${esc(i.why)})</span></li>`).join("")}</ul></div>
    <h2>Every test</h2>
    <div class="card">${[...suites].map(([name, ts]) => `<details class="fold"><summary><span style="flex:1"><span class="mono">${esc(name)}</span> <span class="muted small">${esc(ts[0].file)}</span></span><span class="small muted">${plural(ts.length, "test")}</span></summary>
      <div class="body"><table><tbody>${ts.map(t => `<tr><td style="width:90px"><a class="mono" href="${codeHref(t.file, t.line)}">${esc(t.id || "no id")}</a></td><td style="width:110px" class="small muted">${esc(t.kind)}</td>
      <td>${esc(t.notice || t.name)}${t.notice ? "" : ' <span class="muted small">(no notice)</span>'}</td><td class="num small muted">${t.reaches.length} fn</td></tr>`).join("")}</tbody></table></div></details>`).join("") || '<span class="muted">No test yet.</span>'}</div>
  </div>`;
  if (focus && $(`#plan-${focus}`)) requestAnimationFrame(() => $(`#plan-${focus}`)?.scrollIntoView());
}

/* ── documents ── */
function nameLink(code) {
  const ix = D.index;
  const base = code.replace(/\(.*$/, "");
  const f = Object.values(ix.functions).find(x => x.short === base && x.where === "src");
  if (f) return `<a href="#/fn/${f.id}"><code>${esc(code)}</code></a>`;
  const t = ix.tests.find(x => x.id === code || x.name === code);
  if (t) return `<a href="${codeHref(t.file, t.line)}"><code>${esc(code)}</code></a>`;
  if (ix.files[code]) return `<a href="${codeHref(code, 1)}"><code>${esc(code)}</code></a>`;
  return null;
}
function resolvePath(from, href) {
  const [p] = href.split("#");
  if (!p) return null;
  const stack = from.split("/").slice(0, -1);
  for (const part of p.split("/")) { if (part === "..") stack.pop(); else if (part !== "." && part) stack.push(part); }
  return stack.join("/");
}
function refLink(from, href) { const p = resolvePath(from, href); return p && /\.md$/i.test(p) ? `#/ref/${enc(p)}` : null; }
function docLink(from, href) {
  const p = resolvePath(from, href);
  if (!p) return null;
  if (/\.md$/i.test(p)) return `#/doc/${enc(p)}`;
  return D.index.files[p] ? codeHref(p, 1) : null;
}

function pageDocs(parts, m) {
  const d = D.docs;
  const open = d.findings.open;
  const ledger = d.expected.find(e => e.path === "audit/FINDINGS.md");
  const audited = ledger && ledger.exists && !ledger.placeholders;
  m.innerHTML = `<div class="page">
    ${sectionTitle("docs", "Documents")}
    <p class="lead">The project's own audit documents, read live, and the skill's reference library. A name a document gives (a function, a test id) is looked up in the code: one that no longer exists is reported here.</p>
    ${d.outOfStep.length ? `<div class="notice bad"><b>Out of step with the code:</b><ul style="margin:4px 0 0;padding-left:18px">${d.outOfStep.map(o => `<li>${renderMarkdown(o).replace(/^<p>|<\/p>$/g, "")}</li>`).join("")}</ul></div>` : ""}
    ${d.unlisted.length ? `<div class="notice">${esc(plural(d.unlisted.length, "entry point"))} that ${d.unlisted.length === 1 ? "changes" : "change"} state ${d.unlisted.length === 1 ? "has" : "have"} no row in section 3 of audit/SECURITY.md: ${d.unlisted.map(x => nameLink(x) || `<code>${esc(x)}</code>`).join(", ")}</div>` : ""}
    <h2>The audit documents</h2>
    <div style="margin-bottom:12px">${docCards()}</div>
    <div class="grid g2 charts">${chartCard("How many tests hold each guarantee", "A guarantee is a promise in one sentence that a test can prove false", guaranteeBars())}
      ${chartCard("Findings, by severity", audited ? "Read from audit/FINDINGS.md" : "Nobody has recorded an audit yet: an empty list says nothing about the code", findingBars())}</div>
    <h2>Guarantees</h2>
    <div class="card tablecard">${d.guarantees.length ? `<table><thead><tr><th>Id</th><th>The promise</th><th>Held by</th></tr></thead><tbody>${d.guarantees.map(g => `<tr><td class="mono">${esc(g.id)}</td><td>${esc(g.promise)}</td>
      <td>${renderMarkdown(g.held, { code: nameLink }).replace(/^<p>|<\/p>$/g, "")} ${g.red ? st("serious", "!", "red") : ""}</td></tr>`).join("")}</tbody></table>` : '<p class="muted" style="margin:8px">None written yet. A guarantee is a promise in one sentence that a test can prove false.</p>'}</div>
    <h2>Findings</h2>
    <div class="card">${open.length ? open.map(f => `<details class="fold"><summary><span style="flex:1"><b style="font-weight:600">${esc(f.id)}. ${esc(f.title)}</b></span>${st(f.sev === "critical" || f.sev === "high" ? "critical" : f.sev === "medium" ? "serious" : "warning", "!", (f.sev || "no severity") + ", open")}</summary>
      <div class="body doc">${renderMarkdown(f.body, { code: nameLink })}</div></details>`).join("") : audited ? st("good", OKG, "No finding is open.") : st("quiet", "-", "None written, and nobody has recorded an audit yet: an empty list says nothing about the code.")}
      ${d.findings.closed.length ? `<table style="margin-top:10px"><thead><tr><th>Closed</th><th>State</th><th>What holds today</th></tr></thead><tbody>${d.findings.closed.map(f => `<tr><td class="mono">${esc(f.id)}</td><td>${esc(f.state)}</td><td>${renderMarkdown(f.holds, { code: nameLink }).replace(/^<p>|<\/p>$/g, "")}</td></tr>`).join("")}</tbody></table>` : ""}</div>
    <h2>Why the design is what it is</h2>
    <div class="card">${d.why.length ? d.why.map(w => `<details class="fold"><summary><span style="flex:1"><span class="mono small muted">${esc(w.id)}</span> &nbsp;<b style="font-weight:600">${esc(w.title)}</b></span></summary>
      <div class="body doc">${renderMarkdown(w.text, { code: nameLink })}${w.without ? `<p><b>Without it.</b></p>${renderMarkdown(w.without, { code: nameLink })}` : ""}${w.leaves ? `<p><b>What it leaves, by design.</b></p>${renderMarkdown(w.leaves, { code: nameLink })}` : ""}
      <p class="small">${w.code.length ? "In the code: " + w.code.map(c => nameLink(c) || `<code>${esc(c)}</code>`).join(", ") + ". " : ""}${w.tests.length ? "Tests: " + w.tests.map(c => nameLink(c) || `<code>${esc(c)}</code>`).join(", ") + "." : ""}</p></div></details>`).join("")
      : '<span class="muted">No entry yet. Write one whenever the contract does something a careful reader could take for a mistake.</span>'}</div>
    ${d.limits.length ? `<h2>Trust assumptions and known limits</h2><div class="card">${d.limits.map(l => `<div class="item"><div class="head"><span class="title">${esc(l.title)}</span></div><p class="small" style="margin:4px 0 0">${renderMarkdown(l.text, { code: nameLink }).replace(/^<p>|<\/p>$/g, "")}</p></div>`).join("")}</div>` : ""}
    <h2>Every document of the project</h2>
    <div class="card tablecard"><table><tbody>${d.docs.map(x => `<tr><td style="width:300px"><a class="mono" href="#/doc/${enc(x.path)}">${esc(x.path)}</a></td><td>${esc(x.purpose || x.title)}</td><td class="num small muted">${x.lines} lines</td></tr>`).join("") || '<tr><td class="muted">No Markdown file in the project.</td></tr>'}</tbody></table></div>
    <h2>The reference library</h2>
    <p class="lead">What the skill knows, by subject. These files ship with the skill; they are the same ones an agent reads.</p>
    ${d.refs.map(g => `<h3>${esc(g.title)} <span class="muted" style="font-weight:400">${esc(g.what)}</span></h3><div class="card tablecard"><table><tbody>${g.files.map(x => `<tr><td style="width:340px"><a href="#/ref/${enc(x.path)}">${esc(x.title)}</a></td><td class="small">${esc(x.purpose)}</td></tr>`).join("")}</tbody></table></div>`).join("")}
  </div>`;
}

async function pageReader(parts, m) {
  const isRef = parts[0] === "ref";
  const path = parts.slice(1).join("/");
  m.innerHTML = `<div class="page"><p class="muted">Reading ${esc(path)}...</p></div>`;
  const r = await getJSON(isRef ? `/api/ref?path=${enc(path)}` : `/api/doc?path=${enc(path)}${whose()}`);
  if (!location.hash.includes(enc(path)) && !location.hash.includes(path)) return;
  if (!r.ok) { m.innerHTML = `<div class="page"><div class="crumbs"><a href="#/docs">Documents</a></div><p>${esc(path)} cannot be read: ${esc(r.error || "")}</p></div>`; return; }
  const html = renderMarkdown(r.text, { link: h => (isRef ? refLink(path, h) : docLink(path, h)), code: isRef ? null : nameLink });
  m.innerHTML = `<div class="page"><div class="crumbs"><a href="#/docs">Documents</a> / ${isRef ? "the skill's reference library" : "the project"} / <span class="mono">${esc(path)}</span></div><div class="reading"><article class="doc card">${html}</article><nav class="toc" aria-label="On this page"></nav></div></div>`;
  const heads = [...m.querySelectorAll("article.doc h2, article.doc h3")], toc = $(".toc", m);
  if (heads.length < 3) return toc.remove();
  toc.innerHTML = `<b>On this page</b>${heads.map((h, i) => `<button class="${h.tagName === "H3" ? "sub" : ""}" data-i="${i}">${esc(h.textContent)}</button>`).join("")}`;
  toc.addEventListener("click", e => { const b = e.target.closest("button"); if (b) heads[+b.dataset.i].scrollIntoView(); });
  const mark = () => {
    if (!toc.isConnected) return main().removeEventListener("scroll", mark);
    const top = main().getBoundingClientRect().top + 90, at = Math.max(0, heads.filter(h => h.getBoundingClientRect().top < top).length - 1);
    toc.querySelectorAll("button").forEach((b, i) => { b.classList.toggle("on", i === at); if (i === at && (b.offsetTop < toc.scrollTop || b.offsetTop > toc.scrollTop + toc.clientHeight - 40)) toc.scrollTop = b.offsetTop - 80; });
  };
  main().addEventListener("scroll", mark, { passive: true }); mark();
}
