/* The page "Gas": what every function costs, from Glamsterdam's rules on, beside three calls everybody knows.
   A figure is one the gas tests measured (server/gas.py). Two columns are worked out from a measured one, and say so: a
   function nobody measured has no bar and no number. Loaded before app.js. */
"use strict";

/* the columns of the page, in the order of time; `rules` names the measured set each stands on */
const GAS_STEPS = [
  { key: "amsterdam", title: "Glamsterdam", says: "The rules from 26 January 2027. Creating state has a price of its own.", how: "Measured by the project's gas tests, on Glamsterdam's own rules" },
  { key: "hegota", title: "Hegot\u00e1", says: "Scheduled, no date set. Checking a signature costs 2,900 more; no other price is set yet.", how: "Glamsterdam's figure, plus the one price Hegot\u00e1 is known to move" },
  { key: "noRefund", title: "If refunds go", says: "No fork has taken it. If clearing storage pays nothing back, a call pays its gas in full.", how: "Glamsterdam's figure, without the refund it got" },
];
const GAS = { step: "amsterdam", open: null };
const n0 = n => Math.round(n).toLocaleString("en-US");
const kGas = n => (n >= 1e6 ? `${(n / 1e6).toFixed(n >= 1e7 ? 1 : 2)}M` : n >= 1e4 ? `${Math.round(n / 1000)}k` : n0(n));
const pctOf = (n, of) => Math.round(100 * n / of);
const shareOf = (n, of) => (n >= 10 * of ? `${n0(n / of)} times` : `${pctOf(n, of)}% of`);      // "62% of a swap", "110 times a swap"
const GAS_MARK = {
  transfer: "M4 9h13m-4-4 4 4-4 4M20 15H7m4-4-4 4 4 4",
  swap: "M7 4v13m-3-3 3 3 3-3M17 20V7m-3 3 3-3 3 3",
  sale: "M3 12V4h8l10 10-8 8zM7.5 8.5v.1",
};
Object.assign(ICONS_MORE, { transfer: GAS_MARK.transfer, swap: GAS_MARK.swap, sale: GAS_MARK.sale });

/* what a function, or one of the three calls, costs in a column: {paid, regular, state, refund, from, worked} or null */
function gasAt(x, step, d = D.gas) {
  if (step === "amsterdam") return (x.now || x)[step] || null;
  const base = (x.now || x).amsterdam, got = x[step];
  if (!base || !got) return null;
  return { ...base, regular: base.regular != null ? base.regular + (step === "hegota" ? got.paid - base.paid : 0) : null, refund: step === "noRefund" ? 0 : base.refund, paid: got.paid, worked: got.paid !== base.paid };
}
const gasMarks = (step, d = D.gas) => d.landmarks.list.map(m => ({ ...m, paid: gasAt(m, step, d).paid }));
const gasDoors = (d = D.gas) => d.functions.filter(f => f.mutating);
const gasMeasured = (d = D.gas) => gasDoors(d).filter(f => gasAt(f, "amsterdam", d));
/* a few functions without a figure keep a row and a card of their own; many are one line and one card, to be read as a list */
const gasUnmeasured = (step, d = D.gas) => { const xs = gasDoors(d).filter(f => !gasAt(f, step, d)); return xs.length > 5 ? xs : []; };
const COST = share => (share <= 100 ? "good" : share <= 250 ? "warning" : "serious");

/* ── the field: every function a bar, the three calls standing across it ── */
function gasField(step) {
  const hidden = gasUnmeasured(step), marks = gasMarks(step), rows = gasDoors().map(f => ({ f, g: gasAt(f, step) })).sort((a, b) => (b.g ? b.g.paid : -1) - (a.g ? a.g.paid : -1));
  const every = GAS_STEPS.flatMap(s => gasDoors().map(f => (gasAt(f, s.key) || { paid: 0 }).paid)).concat(GAS_STEPS.flatMap(s => gasMarks(s.key).map(m => m.paid)));
  // one very dear function would press every other bar and the three lines against the left edge: the scale then ends at
  // three times the dearest of the three calls, and a bar that goes past the end is drawn broken
  const most = Math.max(...every), end = 3 * Math.max(...marks.map(m => m.paid)), cut = most > 1.6 * end, top = (cut ? end : most) * 1.04, at = n => Math.min(100, 100 * n / top);
  // two calls that cost nearly the same would print one name over the other: the later one takes the second line
  let last = -99;
  const heads = marks.slice().sort((a, b) => a.paid - b.paid).map(m => { const x = at(m.paid), low = x - last < 17; last = low ? last : x; return { ...m, x, low }; });
  return `<div class="gas-field">
    <div class="gas-head"><span></span><div class="gas-heads">${heads.map(m => `<span class="of-${m.id}${m.low ? " low" : ""}" style="left:${m.x}%"${tipOf(`${m.name}: ${n0(m.paid)} gas. ${m.what}.`)}>${icon(m.id, 14)}<b>${esc(m.name)}</b><em>${kGas(m.paid)}</em></span>`).join("")}</div><span></span></div>
    <div class="gas-rows">${rows.filter(r => r.g || !hidden.length).map(({ f, g }) => {
    if (!g) return `<a class="gas-row empty" href="#/gas/${f.id}"><span class="mono">${esc(f.name)}</span><span class="gas-track"></span><span class="gas-n">not measured</span></a>`;
    const state = Math.max(0, Math.min(g.paid, g.state || 0)), run = g.paid - state, broken = g.paid > top;
    const first = broken && state ? Math.min(at(run), 97.8) : at(run);                 // after the break a bar shows what it ends with
    return `<a class="gas-row" href="#/gas/${f.id}"${tipOf(`${f.short}, ${g.what}: ${n0(g.paid)} gas. ${marks.map(m => `${shareOf(g.paid, m.paid)} ${m.one}`).join(", ")}.${broken ? " The bar is broken: it goes on past the end of the scale." : ""}`)}>
      <span class="mono">${esc(f.name)}${f.open ? "" : '<i class="keyed" title="only a role may call it"></i>'}</span>
      <span class="gas-track${broken ? " cut" : ""}"><i class="run" style="width:${first}%"></i>${state ? `<i class="made" style="width:${broken ? 100 - first : at(state)}%"></i>` : ""}</span>
      <span class="gas-n"><b>${kGas(g.paid)}</b><small>${g.paid >= 10 * marks[1].paid ? `${n0(g.paid / marks[1].paid)}x<span> a swap</span>` : `${pctOf(g.paid, marks[1].paid)}%<span> of a swap</span>`}</small></span></a>`; }).join("")}
      <div class="gas-lines" aria-hidden="true">${heads.map(m => `<i class="of-${m.id}" style="left:${m.x}%"></i>`).join("")}</div></div>
    ${hidden.length ? `<p class="gas-rest">${plural(hidden.length, "more function")} ${hidden.length === 1 ? "is" : "are"} not measured, so ${hidden.length === 1 ? "it has" : "they have"} no bar. The last card of “Function by function” names them.</p>` : ""}
  </div>
  <div class="legend"><span class="marks">${marks.map(m => `<span class="of-${m.id}">${icon(m.id, 13)}${esc(m.name)}</span>`).join("")}</span><span><i class="sw run"></i>running the call</span><span><i class="sw made"></i>creating state that stays: a new balance, a new entry</span><span><i class="keyed"></i>only a role may call it</span>${cut ? '<span><i class="sw broken"></i>broken bar: it goes on past the end of the scale, read its number</span>' : ""}</div>`;
}

/* ── one function: the three comparisons, its road through the forks, its situations ── */
function gasDial(m, paid) {
  const p = pctOf(paid, m.paid), full = Math.min(100, p), over = p > 100;
  return `<div class="gas-dial of-${m.id}"${tipOf(`${n0(paid)} gas, against ${n0(m.paid)} for ${m.one} (${m.what})`)}>
    <svg viewBox="0 0 64 64" aria-hidden="true"><circle class="back" cx="32" cy="32" r="27"/><circle class="part" cx="32" cy="32" r="27" pathLength="100" stroke-dasharray="${full} 100"/>${over ? `<circle class="more" cx="32" cy="32" r="21" pathLength="100" stroke-dasharray="${Math.min(100, p - 100)} 100"/>` : ""}<g transform="translate(22 22)">${icon(m.id, 20)}</g></svg>
    <b>${p.toLocaleString("en-US")}%</b><span>of ${esc(m.one)}</span></div>`;
}
function gasRoad(f) {
  const xs = GAS_STEPS.map(s => ({ s, g: gasAt(f, s.key) })), top = Math.max(1, ...xs.map(x => (x.g ? x.g.paid : 0))), refund = (gasAt(f, "amsterdam") || {}).refund;
  return `<div class="gas-road">${xs.filter(x => x.s.key !== "noRefund" || refund).map(({ s, g }) => `<div class="${s.key === GAS.step ? "on" : ""}${g ? "" : " empty"}"${tipOf(g ? `${s.title}: ${n0(g.paid)} gas. ${s.how}.` : `${s.title}: not measured`)}>
      <b>${g ? kGas(g.paid) : "-"}</b><i style="height:${g ? Math.max(3, 46 * g.paid / top) : 3}px"${g && s.key !== "amsterdam" ? ' class="worked"' : ""}></i><span>${esc(s.title)}</span></div>`).join("")}
    <div class="later"${tipOf(f.moves.length ? f.moves.map(i => D.gas.moves[i]).filter(m => m.id !== "ecrecover" && m.id !== "refunds").map(m => m.title).join("; ") : "Nothing known moves it")}><b>?</b><i></i><span>Later: no price published</span></div></div>`;
}
function gasCard(f, step) {
  const g = gasAt(f, step), marks = gasMarks(step), rows = f.rows.amsterdam || [], calls = f.calls.amsterdam;
  if (!g) return `<section class="card gas-card empty" id="gas-${f.id}"><header><h3>${fnLink(f.id, f.name)}</h3>${st("quiet", "-", "not measured")}</header><p class="small muted">No gas test calls it, so there is no figure. Write a test in <span class="mono">test/gas/</span> whose line begins with its name.</p></section>`;
  const max = Math.max(1, ...rows.map(r => r.paid));
  return `<section class="card gas-card" id="gas-${f.id}"><header><h3>${fnLink(f.id, f.name)}</h3><span class="small muted">${f.open ? "anyone may call it" : `only ${esc(guardText(F(f.id)))}`}</span><strong>${n0(g.paid)} <small>gas</small></strong></header>
    <p class="small muted gas-what">${g.from === "tests" ? "The middle one of the calls the tests make. The gas tests do not measure it yet." : esc(g.what)}${g.worked ? ". Worked out, not measured" : ""}</p>
    <div class="gas-dials">${marks.map(m => gasDial(m, g.paid)).join("")}</div>
    ${gasRoad(f)}
    ${rows.length > 1 || calls ? `<details class="fold"><summary>${rows.length ? plural(rows.length, "situation") + " measured" : "The tests' own calls"}</summary><div class="body">${rows.length ? bars(rows.slice().sort((a, b) => a.paid - b.paid).map(r => ({ label: r.what, value: r.paid, show: n0(r.paid), cls: "tone", tip: `${n0(r.regular)} to run${r.state ? `, ${n0(r.state)} for new state` : ""}${r.refund ? `, ${n0(r.refund)} given back` : ""}` })), { plain: true, wide: true, max }) : ""}
      ${calls ? `<p class="small muted" style="margin:10px 0 0">Every test of the project together called it ${n0(calls.calls)} times: from ${n0(calls.min)} to ${n0(calls.max)} gas, refused calls included.</p>` : ""}</div></details>` : ""}
  </section>`;
}

/* one line about a function's gas, for the code page */
function gasLine(f) {
  const x = D.gas && D.gas.functions.find(y => y.id === f.id);
  if (!x) return "";
  const g = gasAt(x, "amsterdam");
  if (!x.mutating) { const c = x.calls.amsterdam; return c ? `<h3>Gas</h3><p class="small">A read. It adds about ${n0(c.median)} gas to a contract that calls it, and costs a person nothing.</p>` : ""; }
  if (!g) return `<h3>Gas</h3><p class="small muted">Not measured yet.</p>`;
  return `<h3>Gas</h3><a class="gas-line" href="#/gas/${f.id}"><b>${n0(g.paid)}</b><small>under Glamsterdam's rules, ${esc(g.what)}</small>${gasMarks("amsterdam").map(m => `<span class="of-${m.id}"${tipOf(`${pctOf(g.paid, m.paid)}% of ${m.one}`)}>${icon(m.id, 14)}${pctOf(g.paid, m.paid)}%</span>`).join("")}</a>`;
}

/* the switch, the field and the cards change together; the rest of the page does not depend on the column */
function gasLive() {
  const step = GAS_STEPS.find(s => s.key === GAS.step), can = s => gasDoors().some(f => gasAt(f, s.key));
  return `<div class="gas-steps" role="tablist" aria-label="The rules the figures are for">${GAS_STEPS.map(s => `<button type="button" role="tab" data-gas="${s.key}" aria-selected="${s.key === GAS.step}" class="${s.key === GAS.step ? "on" : ""}"${can(s) ? "" : " disabled"}>${esc(s.title)}${can(s) ? "" : "<small>not measured</small>"}</button>`).join("<i></i>")}</div>
    <p class="gas-say"><b>${esc(step.title)}.</b> ${esc(step.says)} <span class="muted">${esc(step.how)}.</span></p>
    ${gasField(GAS.step)}`;
}
const gasCards = () => gasDoors().slice().sort((a, b) => b.open - a.open || (gasAt(b, "amsterdam") || { paid: 0 }).paid - (gasAt(a, "amsterdam") || { paid: 0 }).paid).filter(f => !gasUnmeasured(GAS.step).includes(f)).map(f => gasCard(f, GAS.step)).join("") + gasRest(gasUnmeasured(GAS.step));
const gasRest = xs => (xs.length ? `<section class="card gas-card empty gas-restcard"><header><h3>${plural(xs.length, "function")} not measured</h3></header>
    <p class="small muted">No gas test calls them, so there is no figure. Write a test in <span class="mono">test/gas/</span> whose line begins with the function's name.</p>
    <div class="chips">${xs.map(f => `<a class="chip mono" id="gas-${f.id}" href="#/fn/${f.id}"${tipOf(`${f.short}: ${f.open ? "anyone may call it" : "only a role may call it"}`)}>${esc(f.name)}${f.open ? "" : '<i class="keyed"></i>'}</a>`).join("")}</div></section>` : "");

function pageGas(parts, m) {
  const g = D.gas;
  if (!g) return laterPage(m, "gas", "Gas", "gas");
  const measured = gasMeasured();
  if (!gasDoors().some(f => gasAt(f, GAS.step))) GAS.step = "amsterdam";
  const place = heatOpen(parts);
  const q = g.quality, marks = gasMarks("amsterdam");
  if (!measured.length) {
    m.innerHTML = `<div class="page">${sectionTitle("gas", "Gas")}<p class="lead">What every function costs from Glamsterdam on, beside a token transfer, a Uniswap swap and an OpenSea sale.</p>
      ${g.oldRules ? `<div class="notice bad">The gas was measured under the rules before Glamsterdam, so it is not shown. Run <span class="mono">gas_table.py</span> again: it measures under Glamsterdam's.</div>` : ""}
      <div class="card gas-none">${icon("gas", 26)}<div><h3>Nothing is measured yet</h3><p>${gasDoors().length ? `The ${plural(gasDoors().length, "function that changes", "functions that change")} state ${gasDoors().length === 1 ? "has" : "have"} no gas figure, and this page makes none up. Ask your AI to write the gas tests, or read what every call of your tests costs:` : "The contracts have no function that changes state yet."}</p>
      ${gasDoors().length ? '<pre class="codeline">python3 scripts/gas_table.py . --functions</pre><p class="small muted" style="margin:0">It runs the whole suite on Glamsterdam\'s rules. The page fills in by itself.</p>' : ""}</div></div>
      ${gasKnown()}</div>`;
    return;
  }
  const doors = gasDoors(), under = doors.filter(f => f.open && gasAt(f, "amsterdam") && gasAt(f, "amsterdam").paid <= marks[1].paid).length, openOnes = doors.filter(f => f.open && gasAt(f, "amsterdam")).length;
  const known = measured.map(f => gasAt(f, "amsterdam")).filter(x => x.state != null), made = known.reduce((n, x) => n + x.state, 0), all = known.reduce((n, x) => n + x.regular + x.state, 0);
  const costly = doors.filter(f => f.open && gasAt(f, "amsterdam")).sort((a, b) => gasAt(b, "amsterdam").paid - gasAt(a, "amsterdam").paid)[0];
  const lead = "What every function costs from Glamsterdam on, beside three calls everybody knows: a token transfer, a Uniswap swap and an OpenSea sale. Each figure is a call the project's own tests made.";
  const reads = g.functions.filter(f => !f.mutating && f.calls.amsterdam);
  const others = (g.others.amsterdam || []).filter(r => !/^coin transfer\b/.test(r.what));
  const old = Object.values(g.when).some(w => w.ledgerOld || w.testsOld);
  m.innerHTML = `<div class="page gas-page">${sectionTitle("gas", "Gas")}<p class="lead">${lead}</p>
    ${g.readFrom ? `<div class="notice">The project has no ledger file, <span class="mono">audit/gas/ledger.txt</span>, so these figures are read from the tables of <a href="#/doc/${esc(g.readFrom)}">${esc(g.readFrom)}</a>. Those tables do not say which code they measured. <span class="mono">gas_table.py</span> writes the file, and this page then says when a figure is old.</div>` : ""}
    ${old ? `<div class="notice bad">The contracts changed since these figures were measured. Run <span class="mono">gas_table.py</span> again before you rely on one.</div>` : ""}
    <div class="grid g4">
      ${q ? `<div class="card tile" data-tone="gas"><div class="label">${icon("gas")}A usual call</div><div class="value">${esc(q.title)}</div><div class="sub">${q.share}% of a Uniswap swap: ${esc(q.says)}</div></div>` : ""}
      <div class="card tile" data-tone="map"><div class="label">${icon("swap")}Calls under a swap</div><div class="value">${under} <span class="muted small">of ${openOnes}</span></div><div class="sub">of the calls anyone may send, under Glamsterdam's rules</div></div>
      ${all ? `<div class="card tile" data-tone="forks"><div class="label">${icon("layers")}Paid for new state</div><div class="value">${pctOf(made, all)}%</div><div class="sub">of the gas of these calls creates storage that stays, which Glamsterdam prices apart</div></div>` : ""}
      ${costly ? `<div class="card tile" data-tone="checks"><div class="label">${icon("alert")}The dearest one</div><div class="value mono gas-name">${esc(costly.name)}</div><div class="sub">${n0(gasAt(costly, "amsterdam").paid)} gas, ${shareOf(gasAt(costly, "amsterdam").paid, marks[1].paid)} a Uniswap swap</div></div>` : ""}
    </div>
    <h2>Every function, on one scale</h2>
    <p class="lead">The bars are the project's functions. The three lines are the calls everybody knows. Change the rules to see each one move.</p>
    <div class="card" id="gas-live">${gasLive()}</div>
    ${heatRows().length ? heatSection() : ""}
    <h2>Function by function</h2>
    <p class="lead">Each ring is one comparison. A full ring is 100%; what goes past it starts a second ring inside. Under them, the same call on its way through the upgrades.</p>
    <div class="grid gas-grid" id="gas-cards">${gasCards()}</div>
    <h2>What can move these prices next</h2>
    <p class="lead">After Glamsterdam no price is final. This is what is on the roadmap today, and how many of this project's functions each one meets. A figure is given only where a proposal sets one.</p>
    <div class="card gas-moves">${g.moves.map((x, i) => { const n = doors.filter(f => f.moves.includes(i)).length;
    return `<div class="${n ? "" : "off"}"><span class="gas-when"><b>${esc(x.fork ? (x.fork === "Hegota" ? "Hegot\u00e1" : x.fork) : "No fork")}</b><small>${esc(x.level)}</small></span><i class="${x.way === "up" ? "up" : "open"}">${x.way === "up" ? "\u2191" : "?"}</i><div><b>${esc(x.title)}</b> ${x.eip ? `<span class="mono small muted">EIP-${esc(x.eip)}</span>` : ""}<p>${esc(x.says)}</p></div><span class="gas-meets"><b>${n}</b> of ${doors.length}</span></div>`; }).join("")}</div>
    <h2>Good gas habits</h2>
    <p class="lead">What keeps a contract cheap and its figures true through the upgrades, read from this project's own records.</p>
    <div class="card gas-habits">${g.habits.map(h => `<div>${h.state === "good" ? st("good", OKG, "holds") : h.state === "warning" ? st("warning", "?", "to do") : st("quiet", "-", "does not apply")}<b>${esc(h.what)}</b><span>${esc(h.says)}</span></div>`).join("")}</div>
    ${g.fits.length ? `<h2>The longest list that fits one transaction</h2><div class="card">${bars(g.fits.map(x => ({ label: x.what, value: x.regular, show: `${n0(x.most)} at most`, cls: "tone", tip: `${n0(x.regular)} of the 16,777,216 regular gas one transaction may use` })), { plain: true, wide: true, max: 16777216 })}</div>` : ""}
    ${others.length ? `<h2>Beside the functions</h2><div class="card">${bars(others.map(r => ({ label: r.what, value: r.paid, show: n0(r.paid), cls: "tone" })), { plain: true, wide: true })}</div>` : ""}
    ${reads.length ? `<h2>The reads</h2><p class="lead">A read costs nothing to a person or an app. This is what it adds to another contract that calls it.</p><div class="card">${bars(reads.map(f => { const c = f.calls.amsterdam; return { label: f.name, value: c.median, show: n0(c.median), cls: "tone", href: `#/fn/${f.id}`, tip: `the middle one of ${n0(c.calls)} calls in the tests` }; }).sort((a, b) => b.value - a.value), { wide: true })}</div>` : ""}
    ${gasKnown()}</div>`;
  const to = place ? $(place) : parts[1] && $(`#gas-${CSS.escape(parts[1])}`);
  if (to && place) requestAnimationFrame(() => (to.previousElementSibling.previousElementSibling || to).scrollIntoView({ block: "start" }));
  else if (to) requestAnimationFrame(() => { to.scrollIntoView({ block: "center" }); to.classList.add("found"); });
}
/* where the three calls come from: what they are, on which block, and the ones beside them */
function gasKnown() {
  const l = D.gas.landmarks;
  return `<h2>The three calls everybody knows</h2>
    <p class="lead">Measured on the real contracts of Ethereum mainnet, as they stand at block ${n0(l.block)}, under Glamsterdam's rules (${esc(l.with)}, ${esc(l.measured)}). ${esc(l.usual)}</p>
    <div class="grid g3 gas-known">${l.list.map(x => `<div class="card of-${esc(x.id)}">${icon(x.id, 22)}<b>${esc(x.name)}</b><p>${esc(x.what)}</p><dl><dt>Gas</dt><dd>${n0(x.amsterdam.paid)}</dd><dt>of it, new state</dt><dd>${n0(x.amsterdam.state)}</dd></dl></div>`).join("")}</div>
    <details class="fold gas-more"><summary>The same calls in other situations</summary><div class="body"><table><thead><tr><th>Call</th><th class="num">Gas</th></tr></thead><tbody>${l.others.map(o => `<tr><td>${esc(o[0])}</td><td class="num">${n0(o[1])}</td></tr>`).join("")}</tbody></table></div></details>`;
}
document.addEventListener("click", e => {
  const b = e.target.closest("[data-gas]");
  if (!b || b.disabled) return;
  GAS.step = b.dataset.gas;
  // the bars slide from the old figure to the new one: the rows are drawn at the old widths, then given the new ones
  const box = $("#gas-live"), was = {};
  box.querySelectorAll(".gas-row").forEach(r => { was[r.getAttribute("href")] = [...r.querySelectorAll(".gas-track i")].map(i => i.style.width); });
  box.innerHTML = gasLive();
  const turn = [];
  box.querySelectorAll(".gas-row").forEach(r => r.querySelectorAll(".gas-track i").forEach((i, n) => { turn.push([i, i.style.width]); i.style.width = (was[r.getAttribute("href")] || [])[n] || "0%"; }));
  void box.offsetWidth;
  turn.forEach(([i, w]) => { i.style.width = w; });
  $("#gas-cards").innerHTML = gasCards();
  $(`[data-gas="${GAS.step}"]`).focus();
});
