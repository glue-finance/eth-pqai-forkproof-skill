/* The part of the page "Gas" that puts every measured situation side by side: one cell each on one colour scale, what a
   cell is made of, a price in ether or dollars at prices the reader types, a day's mix of actions, and what a longer list
   would cost. Every figure is a line of the project's gas ledger, under Glamsterdam's rules. The one thing worked out is a
   size nobody measured, on the straight line between two that somebody did, and it says so. Loaded before app.js. */
"use strict";
Object.assign(ICONS_MORE, { heat: "M3 3h5v5H3zM10 3h5v5h-5zM17 3h4v5h-4zM3 10h5v5H3zM10 10h5v5h-5zM17 10h4v5h-4zM3 17h5v4H3zM10 17h5v4h-5z", minus: "M5 12h14", plus: "M12 5v14M5 12h14" });

const ONE_TX = 16777216;                                          // EIP-7825: the regular gas one transaction may use
const FROM_THE_START = 15000;                                     // EIP-2780: 12,000 for the transaction, 3,000 for the account it calls
const HEAT = { by: "paid", unit: "gas", find: "", at: "", basket: [], size: {}, prices: null };
const HEAT_BY = {
  paid: ["What it costs", "all of it: running the call and creating state, less what it gets back"],
  regular: ["Running it", "the part that counts towards the 16,777,216 one transaction may use"],
  state: ["New state", "the part Glamsterdam charges for storage and code that stay"],
  refund: ["Given back", "what the call gets back for storage it cleared or put back as it was"],
};
const mixesOf = () => D.gas.mixes || { scenarios: [], missing: [], file: ".forkproof/gas.json" };
const gasKey = r => `${r.id} ${r.what}`;
/* the rows of the map: {f, name, home, rows, tx}. The functions somebody calls, the reads, then the situations that are of no
   one function. `tx`: each of its cells is a transaction that calls an account, so its first part is known */
function heatRows() {
  const g = D.gas, dear = rows => rows.slice().sort((a, b) => b.paid - a.paid), home = x => x.short.split(".")[0], ran = g.functions.filter(f => f.inside && f.inside.rows.length), once = new Map();
  const out = gasDoors().map(f => ({ f, name: f.name, home: home(f), rows: f.rows.amsterdam || [], tx: true }));
  for (const r of g.reads) out.push({ f: r.id ? r : null, name: r.name, home: home(r), rows: r.rows, tx: true });
  for (const f of ran) for (const r of f.inside.rows) once.set(gasKey(r), r);
  out.push({ f: null, name: `calls that run ${gasNames(ran.map(f => f.name))}`, home: "", rows: [...once.values()], tx: true });
  for (const x of g.foreign) out.push({ f: null, name: x.name, home: "", rows: x.rows, tx: true });
  out.push({ f: null, name: "a name several contracts have", home: "", rows: g.unsure.map(u => u.row), tx: true });
  out.push({ f: null, name: "beside the functions", home: "", rows: (g.others.amsterdam || []).filter(r => !once.has(gasKey(r))), tx: false });
  const doors = new Set(gasDoors()), rank = x => (doors.has(x.f) ? 0 : x.home ? 1 : 2);
  return out.filter(x => x.rows.length).map(x => ({ ...x, rows: dear(x.rows) })).sort((a, b) => rank(a) - rank(b) || (rank(a) < 2 ? b.rows[0].paid - a.rows[0].paid : 0));
}
const gasRow = key => { for (const x of heatRows()) { const r = x.rows.find(r => gasKey(r) === key); if (r) return { ...x, r }; } return null; };

/* ── a figure in the unit the reader chose. The prices are typed: nothing is fetched ── */
function prices() {
  if (HEAT.prices) return HEAT.prices;
  let kept = {};
  try { kept = JSON.parse(localStorage.getItem("gas-prices") || "{}"); } catch (e) { /* private mode */ }
  const mx = mixesOf();
  return (HEAT.prices = { gwei: kept.gwei ?? mx.gasPriceGwei ?? null, usd: kept.usd ?? mx.ethUsd ?? null });
}
const few = (n, most) => n.toLocaleString("en-US", { maximumSignificantDigits: 3, maximumFractionDigits: most });
const canPrice = unit => unit === "gas" || prices().gwei != null && (unit === "eth" || prices().usd != null);
function priced(gas, unit = HEAT.unit) {
  const eth = gas * (prices().gwei || 0) / 1e9;
  if (unit === "gas" || !canPrice(unit)) return n0(gas);
  return unit === "eth" ? `${few(eth, 9)} ETH` : ((d) => (d >= 1 ? `$${d.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : d ? `$${few(d, 6)}` : "$0"))(eth * prices().usd);
}
const inCell = n => (HEAT.unit === "gas" || !canPrice(HEAT.unit) ? kGas(n) : priced(n).replace(" ETH", ""));

/* ── the map: a row for each function, a cell for each situation ── */
function heatMap() {
  const words = HEAT.find.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = heatRows().map(x => ({ ...x, rows: x.rows.filter(r => words.every(w => `${x.f ? x.f.short : ""} ${gasKey(r)}`.toLowerCase().includes(w))) })).filter(x => x.rows.length);
  const values = heatRows().flatMap(x => x.rows).map(r => r[HEAT.by]).filter(n => n > 0), low = Math.log(Math.min(...values)), high = Math.log(Math.max(...values));
  const step = n => (n > 0 ? 1 + Math.min(6, Math.floor(7 * (Math.log(n) - low) / ((high - low) || 1))) : 0), many = new Set(shown.map(x => x.home)).size > 2;
  const edge = i => Math.exp(low + (high - low) * i / 7);
  if (!shown.length) return none("No situation has these words.");
  const found = HEAT.find.trim() !== "";                          // what somebody looked for is shown at once, up to the most one click may add
  return `${longList({ id: "heat", rows: shown, noun: ["row", "rows"], first: found ? LONG_STEP : 6, few: found ? LONG_STEP : 9, key: x => gasKey(x.rows[0]), wrap: ['<div class="heat-rows">', "</div>"], row: x => `<div><span class="heat-name">${x.f ? `<a class="mono" href="#/fn/${x.f.id}">${esc(x.name)}</a>${many ? `<small>${esc(x.home)}</small>` : ""}` : `<span class="muted">${esc(x.name)}</span>`}</span>
      <span class="heat-cells">${x.rows.map(r => `<button type="button" class="hot h${step(r[HEAT.by])}${HEAT.at === gasKey(r) ? " on" : ""}" data-cell="${esc(gasKey(r))}"${tipOf(`${r.what} (${r.id})${gasEnd(r) ? `, ${gasEnd(r)}` : ""}: ${n0(r.paid)} gas. ${n0(r.regular)} to run${r.state ? `, ${n0(r.state)} for new state` : ""}${r.refund ? `, ${n0(r.refund)} given back` : ""}.${canPrice("eth") ? ` ${priced(r.paid, "eth")}${canPrice("usd") ? `, ${priced(r.paid, "usd")}` : ""} at the prices you typed.` : ""}`)} aria-label="${esc(`${r.what}: ${priced(r[HEAT.by])}`)}"><b>${r[HEAT.by] ? inCell(r[HEAT.by]) : "0"}</b><span>${esc((r.outcome === "refused" ? "refused: " : "") + (x.f ? r.what.replace(new RegExp(`^((read|view) )?(\\w+\\.)?${x.name}(?=[,: ]|$)[,:]?\\s*`), "") || "the call" : r.what))}</span></button>`).join("")}</span></div>` })}
    ${values.length ? `<div class="heat-key"><span>${esc(inCell(edge(0)))}</span>${[1, 2, 3, 4, 5, 6, 7].map(i => `<i class="h${i}"${tipOf(`from ${priced(edge(i - 1))} to ${priced(edge(i))}`)}></i>`).join("")}<span>${esc(inCell(edge(7)))}${HEAT.unit === "gas" ? " gas" : HEAT.unit === "eth" ? " ETH" : ""}</span><span class="muted">Each step of the colour is the same number of times dearer than the one before it.</span></div>` : ""}`;
}
function heatLive() {
  const p = prices(), unit = (u, t) => `<button type="button" data-unit="${u}" class="${HEAT.unit === u ? "on" : ""}" aria-pressed="${HEAT.unit === u}"${canPrice(u) ? "" : ` disabled title="Type the ${u === "eth" ? "gas price" : "gas price and the ETH price"} first"`}>${t}</button>`;
  return `<div class="toolbar heat-bar"><label class="filter">${icon("search", 15)}<input type="search" data-heat-find placeholder="Find a situation" value="${esc(HEAT.find)}" aria-label="Find a situation"></label>
      <span class="group" role="group" aria-label="What the colour shows">${Object.entries(HEAT_BY).map(([k, v]) => `<button type="button" data-by="${k}" class="${HEAT.by === k ? "on" : ""}" aria-pressed="${HEAT.by === k}"${tipOf(v[1])}>${v[0]}</button>`).join("")}</span></div>
    <div class="toolbar heat-bar"><label class="price">Gas price <input type="number" min="0" step="any" inputmode="decimal" data-price="gwei" value="${p.gwei ?? ""}" placeholder="-"> gwei</label><label class="price">ETH at $ <input type="number" min="0" step="any" inputmode="decimal" data-price="usd" value="${p.usd ?? ""}" placeholder="-"></label>
      <span class="group" role="group" aria-label="The unit">${unit("gas", "gas")}${unit("eth", "ETH")}${unit("usd", "dollars")}</span><span class="small muted">You type both prices. This app fetches nothing.</span></div>
    <div id="heat-map">${heatMap()}</div>
    <div id="heat-at">${HEAT.at ? cellDetail(HEAT.at) : `<p class="small muted" style="margin:14px 0 0">Click a cell to see where its gas goes.</p>`}</div>`;
}

/* ── one situation: where its gas goes ── */
function cellDetail(key) {
  const got = gasRow(key);
  if (!got) return "";
  const { r, f, tx } = got, start = tx ? Math.min(FROM_THE_START, r.regular) : 0, run = r.regular - start, share = 100 * r.regular / ONE_TX, top = r.regular + r.state;
  const part = (cls, n, name, what) => (n ? `<li><i class="sw ${cls}"></i><b>${priced(n)}</b><span>${name}<small>${what}</small></span></li>` : "");
  const slots = r.slots || [];
  return `<section class="cell-detail"><header><h3>${esc(r.what)}</h3><span class="mono small muted">${idLink(r.id)}</span>${f ? fnLink(f.id, f.short) : ""}<strong>${priced(r.paid)}${HEAT.unit === "gas" ? " <small>gas</small>" : ` <small>${n0(r.paid)} gas</small>`}</strong><button type="button" class="btn" data-shut-cell aria-label="Close">${icon("close", 14)}</button></header>
    ${gasEnd(r) ? `<p class="small muted">${r.outcome === "refused" ? "This call was refused, so it says nothing of what a call that lands costs." : "The text of this row speaks of a refusal, and the row does not say whether the call itself landed. <span class=\"mono\">landed</span> or <span class=\"mono\">refused</span> at the end of its line in the ledger says it."}</p>` : ""}
    <div class="b-track split">${[["start", start], ["run2", run], ["made2", r.state]].filter(x => x[1]).map(([c, n]) => `<i class="${c}" style="width:${100 * n / top}%"></i>`).join("")}</div>
    <ul class="parts">${part("start", start, "before any code runs", "At least this much: 12,000 for the transaction and 3,000 for the account it calls (EIP-2780). The data it carries costs more, and is counted in the next part.")}
      ${part("run2", run, tx ? "running the call" : "running it", `${r.cold != null ? `${plural(r.cold, "account")} met for the first time, ${plural(r.changed || 0, "storage slot")} changed.` : "Every step of the code, and each storage slot it reads or changes."}`)}
      ${part("made2", r.state, "for state that stays", `${r.created != null ? `${plural(r.created, "new storage slot")}, at 97,920 gas each.` : "New storage and new code, 1,530 gas a byte."} It does not count towards the limit of one transaction.${r.created != null && r.state > r.created * 97920 ? ` The other ${n0(r.state - r.created * 97920)} is a new account or new code.` : ""}`)}
      ${part("back", r.refund, "given back", `${r.cleared ? `For ${plural(r.cleared, "storage slot")} it cleared.` : r.cleared === 0 ? "For storage it put back to the value it had before the call: it cleared no slot for good." : "For storage it cleared, or put back to the value it had before the call."} A proposal that no fork has taken would end it.`)}</ul>
    <div class="share"><div class="meter"><span class="${share > 80 ? "critical" : share > 50 ? "warning" : ""}" style="width:${Math.min(100, share)}%"></span></div><span class="small">${share < .1 ? "Under 0.1" : few(share, 1)}% of the 16,777,216 gas one transaction may use to run (EIP-7825)</span></div>
    ${slots.length ? `<details class="small"><summary>The ${plural(slots.length, "storage slot")} it creates</summary><table><thead><tr><th>In the contract</th><th>Slot</th></tr></thead><tbody>${slots.map(([who, slot]) => `<tr><td class="mono">${esc(who)}</td><td class="mono small">${esc(slot)}</td></tr>`).join("")}</tbody></table></details>` : ""}
    <div class="toolbar"><button type="button" data-put="${esc(key)}">${icon("plus", 14)} Put it in the scenario</button></div></section>`;
}
const idLink = id => { const to = opens(id); return to ? `<a href="${esc(to[0])}"${tipOf(to[1])}>${esc(id)}</a>` : esc(id); };

/* ── a scenario: actions, each some number of times ── */
function mixLive() {
  const mx = mixesOf(), lines = HEAT.basket.map(([key, n]) => ({ key, n, got: gasRow(key) })).filter(x => x.got), sum = k => lines.reduce((a, x) => a + x.n * x.got.r[k], 0), calls = lines.reduce((a, x) => a + x.n, 0), total = sum("paid");
  return `${mx.scenarios.length ? `<div class="mixes">${mx.scenarios.map((s, i) => `<button type="button" class="btn" data-mix="${i}"${tipOf(s.items.map(x => `${x[2]} \u00d7 ${x[1]}`).join("; "))}><b>${esc(s.name)}</b>${s.why ? `<small>${esc(s.why)}</small>` : ""}</button>`).join("")}</div>` : ""}
    ${lines.length ? `<div class="mix">${lines.map(({ key, n, got }) => `<div><span class="mix-n"><button type="button" data-less="${esc(key)}" aria-label="One less">${icon("minus", 12)}</button><input type="number" min="1" max="999999" value="${n}" data-times="${esc(key)}" aria-label="How many times"><button type="button" data-put="${esc(key)}" aria-label="One more">${icon("plus", 12)}</button></span>
        <span class="mix-what">${esc(got.r.what)} <small class="mono muted">${esc(got.r.id)}</small></span><span class="b-track"><i class="run2" style="width:${100 * n * (got.r.paid - Math.min(got.r.paid, got.r.state)) / (total || 1)}%"></i><i class="made2" style="width:${100 * n * Math.min(got.r.paid, got.r.state) / (total || 1)}%"></i></span><b>${priced(n * got.r.paid)}</b><button type="button" class="drop" data-drop="${esc(key)}" aria-label="Take it out">${icon("close", 13)}</button></div>`).join("")}
      <div class="mix-sum"><span></span><span>${plural(calls, "transaction")} together</span><span class="small muted">${n0(sum("regular"))} to run, ${n0(sum("state"))} for new state${sum("refund") ? `, ${n0(sum("refund"))} given back` : ""}</span><b>${priced(total)}${HEAT.unit === "gas" ? "" : `<small>${n0(total)} gas</small>`}</b><span></span></div></div>
      <div class="legend"><span><i class="sw run2"></i>running the calls</span><span><i class="sw made2"></i>state that stays</span></div><div class="toolbar"><button type="button" data-mix-empty>Start again</button></div>`
      : `<p class="small muted" style="margin:0">Nothing is in it. ${mx.scenarios.length ? "Pick a ready-made one, or click" : "Click"} a cell above and put it in.</p>`}
    ${mx.scenarios.length ? "" : `<p class="small muted" style="margin:12px 0 0">Ready-made scenarios are read from <span class="mono">${esc(mx.file)}</span>. ${mx.exists ? "It has none." : "The project has no such file yet."} One looks like this: <span class="mono">{"scenarios": [{"name": "A first day", "why": "...", "items": [["${esc(gasKey(heatRows()[0].rows[0]))}", 3]]}]}</span></p>`}
    ${mx.missing.length ? `<div class="notice bad">${mx.missing.map(esc).join("<br>")}</div>` : ""}`;
}

/* ── what if the list is longer: situations of one function that differ in one number only (server/gas.py, series()) ── */
function sizeSeries() {
  const rows = new Map(heatRows().reverse().flatMap(x => x.rows.map(r => [gasKey(r), { f: x.f, r }])));
  return D.gas.series.map(s => ({ key: s.key, most: s.most, f: (rows.get(gasKey(s.points[0])) || {}).f, text: s.text, points: s.points.map(p => ({ n: p.n, r: (rows.get(gasKey(p)) || {}).r })).filter(p => p.r) })).filter(s => s.points.length > 1);
}
function onLine(points, n, k) {                                   // [figure, how it is known]
  const same = points.find(p => p.n === n);
  if (same) return [same.r[k], "measured"];
  let i = points.findIndex(p => p.n > n);
  const how = i === 0 ? "below" : i < 0 ? "beyond" : "between";
  i = i < 0 ? points.length - 1 : Math.max(1, i);
  const a = points[i - 1], b = points[i];
  return [Math.max(0, a.r[k] + (b.r[k] - a.r[k]) * (n - a.n) / (b.n - a.n)), how];
}
const HOW = { measured: ["good", "\u2713", "measured"], between: ["warning", "~", "worked out, between two measured sizes"], beyond: ["warning", "~", "worked out, past the largest measured size"], below: ["warning", "~", "worked out, under the smallest measured size"] };
function whatIf() {
  return longList({ id: "what-if", rows: sizeSeries().map((s, i) => ({ s, i })), first: 2, few: 4, noun: ["list", "lists"], text: ({ s }) => `${s.text.join(" ")} ${s.f ? s.f.short : ""}`, wrap: ['<div class="grid g2">', "</div>"], row: ({ s, i }) => {
    const last = s.points[s.points.length - 1].n, most = s.most || Math.max(last * 2, last + 10), n = Math.min(most, HEAT.size[s.key] ?? last);
    return `<div class="card what-if" data-series="${i}"><h3>${esc(s.text[0])}<output>${n0(n)}</output>${esc(s.text[1])}</h3><input type="range" min="0" max="${most}" step="1" value="${n}" data-size="${i}" aria-label="The size"><div class="what-if-out">${whatIfAt(s, n, most)}</div></div>`;
  } });
}
function whatIfAt(s, n, most) {
  const [paid, how] = onLine(s.points, n, "paid"), [regular] = onLine(s.points, n, "regular"), W = 460, H = 150, P = 6, ys = [0, most].map(x => onLine(s.points, x, "paid")[0]).concat(s.points.map(p => p.r.paid)), top = Math.max(...ys) * 1.06 || 1;
  const x = v => P + (W - 2 * P) * v / most, y = v => H - P - (H - 2 * P) * v / top, first = s.points[0], last = s.points[s.points.length - 1], prev = s.points[s.points.length - 2];
  const slope = (last.r.regular - prev.r.regular) / (last.n - prev.n), fits = slope > 0 && !s.most ? Math.floor(last.n + (ONE_TX - last.r.regular) / slope) : null, each = (last.r.paid - prev.r.paid) / (last.n - prev.n);
  const line = (a, b, cls) => `<path class="${cls}" d="M${x(a)} ${y(onLine(s.points, a, "paid")[0])}L${x(b)} ${y(onLine(s.points, b, "paid")[0])}"/>`;
  return `<div class="what-if-say"><b>${priced(paid)}${HEAT.unit === "gas" ? " gas" : ""}</b>${st(...HOW[how])}<span class="small">${few(100 * regular / ONE_TX, 1)}% of what one transaction may use</span></div>
    <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`From ${n0(first.r.paid)} gas at ${first.n} to ${n0(last.r.paid)} gas at ${last.n}`)}"><path class="base" d="M${P} ${H - P}H${W - P}"/>${line(0, first.n, "guess")}${s.points.slice(1).map((p, i) => line(s.points[i].n, p.n, "known")).join("")}${line(last.n, most, "guess")}${s.points.map(p => `<circle cx="${x(p.n)}" cy="${y(p.r.paid)}" r="4"${tipOf(`${p.n}: ${n0(p.r.paid)} gas, measured (${p.r.id})`)}/>`).join("")}<path class="now" d="M${x(n)} ${P}V${H - P}"/></svg>
    <p class="small muted">Measured at ${s.points.map(p => n0(p.n)).join(", ")}. ${Math.abs(each) < 1 ? "The size does not change what it costs." : `Between the last two, one more costs ${n0(each)} gas.`}${fits && fits > last.n ? ` On that line, about ${n0(fits)} would fit in one transaction: measure it before you rely on it.` : ""}</p>`;
}

/* ── the three parts on the page, and what the reader does with them ── */
function heatSection() {
  const series = sizeSeries(), rows = heatRows(), all = rows.flatMap(x => x.rows).sort((a, b) => a.paid - b.paid), low = all[0], high = all[all.length - 1];
  const strip = numbers([{ n: all.length, label: all.length === 1 ? "situation measured" : "situations measured", tone: "gas" }, { n: rows.filter(x => x.home).length, label: "functions and reads they are of" }, { n: kGas(low.paid), label: `gas at least: ${low.what}`, tip: `${n0(low.paid)} gas (${low.id})` }, { n: kGas(high.paid), label: `gas at most: ${high.what}`, tip: `${n0(high.paid)} gas (${high.id})` }]);
  return `<h2>Every situation, side by side</h2><p class="lead">One cell is one situation the gas tests measured; one row is one function. The last rows hold the situations that belong to no one function. ${esc(HEAT_BY[HEAT.by][0])} decides the colour until you choose another part of the gas.</p>${strip}<div class="card" id="heat">${heatLive()}</div>
    <h2>Try a scenario</h2><p class="lead">What a person, or a whole day, costs: put situations together and say how often each one happens. Each one is a transaction of its own.</p><div class="card" id="mix">${mixLive()}</div>
    ${series.length ? `<h2>What if the list is longer</h2><p class="lead">Situations the tests measured at more than one size. Between two of them the figure is a straight line, and past them it is a guess that says so.</p><div id="what-if">${whatIf()}</div>` : ""}`;
}
function drawHeat() { const at = $("#heat"); if (at) at.innerHTML = heatLive(); }
function drawMix() { const at = $("#mix"); if (at) at.innerHTML = mixLive(); }
function heatOpen(parts) {                                        // an address can open one cell, a filter or a ready-made scenario
  const [, what, name] = parts;
  if (what === "s") { const row = gasRow(name); HEAT.at = name; if (row) longAt("heat", gasKey(row.rows[0])); } else if (what === "find") HEAT.find = name || ""; else if (what === "mix") takeMix(mixesOf().scenarios.find(s => s.name === name)); else return null;
  return what === "mix" ? "#mix" : "#heat";
}
function takeMix(s) { if (s) HEAT.basket = s.items.map(([id, what, n]) => [`${id} ${what}`, n]); }
const inBasket = key => HEAT.basket.find(x => x[0] === key);
document.addEventListener("click", e => {
  const b = e.target.closest("#heat button, #mix button");
  if (!b) return;
  const d = b.dataset;
  if (d.cell) { HEAT.at = HEAT.at === d.cell ? "" : d.cell; history.replaceState(null, "", HEAT.at ? `#/gas/s/${enc(HEAT.at)}` : "#/gas"); drawHeat(); const at = $(".cell-detail"); if (at) at.scrollIntoView({ block: "nearest" }); }
  else if ("shutCell" in d) { HEAT.at = ""; history.replaceState(null, "", "#/gas"); drawHeat(); }
  else if (d.by) { HEAT.by = d.by; drawHeat(); }
  else if (d.unit) { HEAT.unit = d.unit; drawHeat(); drawMix(); const w = $("#what-if"); if (w) w.innerHTML = whatIf(); }
  else if (d.put) { const had = inBasket(d.put); if (had) had[1]++; else HEAT.basket.push([d.put, 1]); drawMix(); if (b.closest("#heat")) { b.innerHTML = `${icon("plus", 14)} In the scenario ${inBasket(d.put)[1]} times: once more`.replace(" 1 times", " once"); } }
  else if (d.less) { const had = inBasket(d.less); if (had && --had[1] < 1) HEAT.basket = HEAT.basket.filter(x => x !== had); drawMix(); }
  else if (d.drop) { HEAT.basket = HEAT.basket.filter(x => x[0] !== d.drop); drawMix(); }
  else if (d.mix) { takeMix(mixesOf().scenarios[+d.mix]); drawMix(); }
  else if ("mixEmpty" in d) { HEAT.basket = []; drawMix(); }
});
document.addEventListener("input", e => {
  const d = e.target.dataset || {};
  if ("heatFind" in d) { HEAT.find = e.target.value; $("#heat-map").innerHTML = heatMap(); }
  else if (d.size) { const s = sizeSeries()[+d.size], card = e.target.closest(".what-if"), n = +e.target.value; HEAT.size[s.key] = n; $("output", card).textContent = n0(n); $(".what-if-out", card).innerHTML = whatIfAt(s, n, +e.target.max); }
});
document.addEventListener("change", e => {
  const d = e.target.dataset || {};
  if (d.price) {
    const n = e.target.value === "" ? null : +e.target.value;
    prices()[d.price] = n != null && n >= 0 ? n : null;
    if (!canPrice(HEAT.unit)) HEAT.unit = "gas";
    try { localStorage.setItem("gas-prices", JSON.stringify(HEAT.prices)); } catch (err) { /* private mode */ }
    drawHeat(); drawMix();
  } else if (d.times) { const had = inBasket(d.times); if (had) had[1] = Math.min(999999, Math.max(1, Math.round(+e.target.value) || 1)); drawMix(); }
});
