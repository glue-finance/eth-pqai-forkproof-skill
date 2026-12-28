/* The page "Gas": what every function costs, from Glamsterdam's rules on, beside three calls everybody knows.
   A figure is one the gas tests measured (server/gas.py). Two columns are worked out from a measured one, and say so: a
   function nobody measured has no bar and no number. A function measured in several situations shows the least and the
   most, unless the project names the usual one. Loaded before app.js. */
"use strict";

/* the columns of the page, in the order of time; `rules` names the measured set each stands on */
const GAS_STEPS = [
  { key: "amsterdam", title: "Glamsterdam", says: "The rules from 26 January 2027. Creating state has a price of its own.", how: "Measured by the project's gas tests, on Glamsterdam's own rules" },
  { key: "hegota", title: "Hegot\u00e1", says: "Scheduled, no date set. Checking a signature costs 2,900 more; no other price is set yet.", how: "Glamsterdam's figure, plus the one price Hegot\u00e1 is known to move" },
  { key: "noRefund", title: "If refunds go", says: "No fork has taken it. If clearing storage pays nothing back, a call pays its gas in full.", how: "Glamsterdam's figure, without the refund it got" },
];
const GAS = { step: "amsterdam", pick: "" };                      // the column the page shows, and the function an address named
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
/* the functions somebody sends a transaction to. What only runs inside a call to something else has a part of its own */
const gasDoors = (d = D.gas) => d.functions.filter(f => f.mutating && !f.inside);
/* the measured calls that say what a function costs, in a column: those not known to be refused; a call nobody can tell only
   when there is no other */
function gasSaid(f, step = "amsterdam") {
  const rows = f.rows.amsterdam || [], sure = rows.filter(r => !/^(refused|unknown)$/.test(r.outcome || "")), more = step === "hegota" ? (f.hegota || {}).add || 0 : 0;
  return (sure.length ? sure : rows.filter(r => r.outcome === "unknown")).map(r => ({ ...r, paid: r.paid + more + (step === "noRefund" ? r.refund : 0), refund: step === "noRefund" ? 0 : r.refund })).sort((a, b) => a.paid - b.paid);
}
/* the least and the most a function was measured at in a column, {low, high, n, one}: both the same where one figure stands
   for it (the row the project calls usual, its only row, or the tests' own calls). null when nothing is measured */
function gasSpan(f, step) {
  const g = gasAt(f, step);
  if (!g) return null;
  const rows = g.from === "ledger" && g.pick === "one of them" ? gasSaid(f, step) : [];
  return rows.length > 1 ? { low: rows[0], high: rows[rows.length - 1], n: rows.length, one: rows[0].paid === rows[rows.length - 1].paid } : { low: g, high: g, n: 1, one: true };
}
const upTo = (a, b, say = kGas) => (say(a) === say(b) ? say(a) : `${say(a)}\u2013${say(b)}`);
/* against one call: "62%", "245\u2013664%", "38\u2013110x" */
const spanOf = (a, b, of) => (b >= 10 * of ? `${upTo(a / of, b / of, x => (x < 10 ? x.toFixed(1) : n0(x)))}x` : `${upTo(pctOf(a, of), pctOf(b, of), n0)}%`);
const GAS_FILE = ".forkproof/gas.json";
const gasTie = (name, says) => `<span class="mono">${esc(JSON.stringify({ functions: { [name]: says } }))}</span>`;
const gasNames = (xs, most = 4) => xs.slice(0, most).join(", ") + (xs.length > most ? ` and ${xs.length - most} more` : "");
/* what a row says of how its call ended, when that is not that it landed */
const gasEnd = r => (r.outcome === "refused" ? "a call that was refused" : r.outcome === "unknown" ? "the row does not say whether this call landed" : "");
const gasMeasured = (d = D.gas) => gasDoors(d).filter(f => gasAt(f, "amsterdam", d));
/* the count the Tests page gives too: a function with a row of the gas log. A figure read from the tests' own calls is shown, and is no row */
const gasRowed = (d = D.gas) => gasMeasured(d).filter(f => gasAt(f, "amsterdam", d).from !== "tests");
/* a few functions without a figure keep a row and a card of their own; many are one line and one card, to be read as a list */
const gasUnmeasured = (step, d = D.gas) => { const xs = gasDoors(d).filter(f => !gasAt(f, step, d)); return xs.length > 5 ? xs : []; };
const COST = share => (share <= 100 ? "good" : share <= 250 ? "warning" : "serious");

/* ── the field: every function a bar, the three calls standing across it ── */
function gasField(step) {
  const hidden = gasUnmeasured(step), marks = gasMarks(step), rows = gasDoors().map(f => ({ f, g: gasSpan(f, step) })).sort((a, b) => (b.g ? b.g.high.paid : -1) - (a.g ? a.g.high.paid : -1));
  const every = GAS_STEPS.flatMap(s => gasDoors().map(f => { const g = gasSpan(f, s.key); return g ? g.high.paid : 0; })).concat(GAS_STEPS.flatMap(s => gasMarks(s.key).map(m => m.paid)));
  // one very dear function would press every other bar and the three lines against the left edge: the scale then ends at
  // three times the dearest of the three calls, and a bar that goes past the end is drawn broken
  const most = Math.max(...every), end = 3 * Math.max(...marks.map(m => m.paid)), cut = most > 1.6 * end, top = (cut ? end : most) * 1.04, at = n => Math.min(100, 100 * n / top);
  // two calls that cost nearly the same would print one name over the other: the later one takes the second line
  let last = -99;
  const heads = marks.slice().sort((a, b) => a.paid - b.paid).map(m => { const x = at(m.paid), low = x - last < 17; last = low ? last : x; return { ...m, x, low }; });
  return `<div class="gas-field">
    ${longList({ id: "gas-bars", rows: rows.filter(r => r.g || !hidden.length), first: 12, few: 16, noun: ["function", "functions"], text: r => r.f.short, wrap: [`<div class="gas-head"><span></span><div class="gas-heads">${heads.map(m => `<span class="of-${m.id}${m.low ? " low" : ""}" style="left:${m.x}%"${tipOf(`${m.name}: ${n0(m.paid)} gas. ${m.what}.`)}>${icon(m.id, 14)}<b>${esc(m.name)}</b><em>${kGas(m.paid)}</em></span>`).join("")}</div><span></span></div><div class="gas-rows">`, `<div class="gas-lines" aria-hidden="true">${heads.map(m => `<i class="of-${m.id}" style="left:${m.x}%"></i>`).join("")}</div></div>`],
      row: ({ f, g }) => {
    if (!g) return `<a class="gas-row empty" href="#/gas/${f.id}"><span class="mono">${esc(f.name)}</span><span class="gas-track"></span><span class="gas-n">not measured</span></a>`;
    const { low, high, one } = g, state = Math.max(0, Math.min(low.paid, low.state || 0)), broken = high.paid > top, least = at(low.paid);
    const first = low.paid > top && state ? Math.min(at(low.paid - state), 97.8) : at(low.paid - state);      // after the break a bar shows what it ends with
    const says = one ? `${f.short}, ${low.what}: ${n0(low.paid)} gas. ${marks.map(m => `${shareOf(low.paid, m.paid)} ${m.one}`).join(", ")}.` : `${f.short}: from ${n0(low.paid)} gas (${low.what}) to ${n0(high.paid)} (${high.what}), in ${g.n} situations. ${marks.map(m => `${spanOf(low.paid, high.paid, m.paid).replace(/x$/, " times").replace(/%$/, "% of")} ${m.one}`).join(", ")}.`;
    return `<a class="gas-row" href="#/gas/${f.id}"${tipOf(`${says}${broken ? " The bar is broken: it goes on past the end of the scale." : ""}`)}>
      <span class="mono">${esc(f.name)}${f.open ? "" : '<i class="keyed" title="only a role may call it"></i>'}</span>
      <span class="gas-track${broken ? " cut" : ""}"><i class="run" style="width:${first}%"></i>${state ? `<i class="made" style="width:${least - first}%"></i>` : ""}${at(high.paid) > least ? `<i class="upto" style="width:${at(high.paid) - least}%"></i>` : ""}</span>
      <span class="gas-n${one ? "" : " span"}"><b>${upTo(low.paid, high.paid)}</b><small>${spanOf(low.paid, high.paid, marks[1].paid)}<span>${high.paid >= 10 * marks[1].paid ? " a swap" : " of a swap"}</span></small></span></a>`; } })}
    ${hidden.length ? `<p class="gas-rest">${plural(hidden.length, "more function")} ${hidden.length === 1 ? "is" : "are"} not measured, so ${hidden.length === 1 ? "it has" : "they have"} no bar. The last card of “Function by function” names them.</p>` : ""}
  </div>
  <div class="legend"><span class="marks">${marks.map(m => `<span class="of-${m.id}">${icon(m.id, 13)}${esc(m.name)}</span>`).join("")}</span><span><i class="sw run"></i>running the call</span><span><i class="sw made"></i>creating state that stays: a new balance, a new entry</span>${rows.some(r => r.g && !r.g.one) ? '<span><i class="sw upto"></i>from the cheapest situation measured to the dearest</span>' : ""}<span><i class="keyed"></i>only a role may call it</span>${cut ? '<span><i class="sw broken"></i>broken bar: it goes on past the end of the scale, read its number</span>' : ""}</div>`;
}

/* ── one function: the three comparisons, its road through the forks, its situations ── */
function gasDial(m, { low, high, one }) {
  const [a, b] = [low.paid, high.paid].map(n => 100 * n / m.paid), on = (n, base) => Math.max(0, Math.min(100, n - base));
  const arc = (cls, r, from, to) => (to > from ? `<circle class="${cls}" cx="32" cy="32" r="${r}" pathLength="100" stroke-dasharray="${to - from} 100" stroke-dashoffset="${-from}"/>` : "");
  return `<div class="gas-dial of-${m.id}${one ? "" : " span"}"${tipOf(`${upTo(low.paid, high.paid, n0)} gas, against ${n0(m.paid)} for ${m.one} (${m.what})`)}>
    <svg viewBox="0 0 64 64" aria-hidden="true"><circle class="back" cx="32" cy="32" r="27"/>${arc("part", 27, 0, on(a, 0))}${arc("part upto", 27, on(a, 0), on(b, 0))}${arc("more", 21, 0, on(a, 100))}${arc("more upto", 21, on(a, 100), on(b, 100))}<g transform="translate(22 22)">${icon(m.id, 20)}</g></svg>
    <b>${upTo(a, b, n0)}%</b><span>of ${esc(m.one)}</span></div>`;
}
function gasRoad(f) {
  const xs = GAS_STEPS.map(s => ({ s, g: gasSpan(f, s.key) })), top = Math.max(1, ...xs.map(x => (x.g ? x.g.high.paid : 0))), refund = gasSaid(f).some(r => r.refund), px = n => Math.max(3, 46 * n / top);
  const own = f.moves.map(i => D.gas.moves[i]).filter(m => m.reach === "some" && m.id !== "ecrecover" && m.id !== "refunds").map(m => m.title);
  return `<div class="gas-road">${xs.filter(x => x.s.key !== "noRefund" || refund).map(({ s, g }) => `<div class="${s.key === GAS.step ? "on" : ""}${g ? "" : " empty"}"${tipOf(g ? `${s.title}: ${upTo(g.low.paid, g.high.paid, n0)} gas. ${s.how}.` : `${s.title}: not measured`)}>
      <b>${g ? upTo(g.low.paid, g.high.paid) : "-"}</b>${g && px(g.high.paid) - px(g.low.paid) >= 1 ? `<i class="upto" style="height:${px(g.high.paid) - px(g.low.paid)}px"></i>` : ""}<i style="height:${g ? px(g.low.paid) : 3}px"${g && s.key !== "amsterdam" ? ' class="worked"' : ""}></i><span>${esc(s.title)}</span></div>`).join("")}
    <div class="later"${tipOf(`${own.length ? own.join("; ") : "Nothing known singles this function out"}. What meets every function, or nearly every one, is said once, under \u201cWhat can move these prices next\u201d.`)}><b>?</b><i></i><span>Later: no price published</span></div></div>`;
}
/* why a function has no figure: only calls that were refused, a row that may be another contract's, or no row at all */
const gasMaybe = f => D.gas.unsure.filter(u => u.ids.includes(f.id)).map(u => `\u201c${`${u.row.id} ${u.row.what}`.trim()}\u201d`);
const gasWhyNone = f => (gasMaybe(f).length ? `${gasNames(gasMaybe(f))} may measure it, and several functions have this name, so ${gasMaybe(f).length === 1 ? "the row counts" : "these rows count"} for none until ${gasMaybe(f).length === 1 ? "it names" : "they name"} the contract, and the parameter types when one contract has the name twice.` : (f.rows.amsterdam || []).length ? `Its ${plural(f.rows.amsterdam.length, "measured call was", "measured calls were")} refused, so what a call that lands costs is not known.` : "No row of the gas ledger begins with its name, and the project ties none to it, so there is no figure.");
function gasCard(f, step) {
  const g = gasSpan(f, step), at = gasAt(f, step), marks = gasMarks(step), rows = f.rows.amsterdam || [], calls = f.calls.amsterdam;
  if (!g) return `<section class="card gas-card empty" id="gas-${f.id}"><header><h3>${fnLink(f.id, f.name)}</h3>${st("quiet", "-", "not measured")}</header><p class="small muted">${esc(gasWhyNone(f))}${gasMaybe(f).length ? "" : ' Write a test in <span class="mono">test/gas/</span> whose line begins with its name.'}</p></section>`;
  const max = Math.max(1, ...rows.map(r => r.paid)), untold = gasEnd(g.low);
  const what = at.from === "tests" ? "The middle one of the calls the tests make. The gas tests do not measure it yet." : !g.one ? `${g.n} situations measured. The cheapest: ${esc(g.low.what)}. The dearest: ${esc(g.high.what)}. The project does not say which one is usual`
    : g.n > 1 ? `${g.n} situations measured, all at this figure` : `${esc(g.low.what)}${at.pick === "named" ? ". The project names it as the usual call" : ""}`;
  return `<section class="card gas-card" id="gas-${f.id}"><header><h3>${fnLink(f.id, f.name)}</h3><span class="small muted">${f.open ? "anyone may call it" : `only ${esc(guardText(F(f.id)))}`}</span><strong>${upTo(g.low.paid, g.high.paid, n0)} <small>gas</small></strong></header>
    <p class="small muted gas-what">${what}${untold ? `. Read it with care: ${untold}` : ""}${at.worked ? `${at.from === "tests" ? " " : ". "}Worked out, not measured` : ""}</p>
    <div class="gas-dials">${marks.map(m => gasDial(m, g)).join("")}</div>
    ${gasRoad(f)}
    ${rows.length > 1 || calls ? `<details class="fold"><summary>${rows.length ? plural(rows.length, "situation") + " measured" : "The tests' own calls"}</summary><div class="body">${rows.length ? gasBars(rows, max) : ""}
      ${calls ? `<p class="small muted" style="margin:10px 0 0">Every test of the project together called it ${n0(calls.calls)} times: from ${n0(calls.min)} to ${n0(calls.max)} gas, refused calls included.</p>` : ""}</div></details>` : ""}
  </section>`;
}
/* rows of the ledger as bars, the cheapest first; a call that did not land, or that nobody can tell, says so */
const gasBarOf = rows => rows.slice().sort((a, b) => a.paid - b.paid).map(r => ({ label: `${r.what}${gasEnd(r) ? ` (${gasEnd(r)})` : ""}`, value: r.paid, show: n0(r.paid), cls: "tone",
  tip: `${r.id ? `${r.id}: ` : ""}${n0(r.regular)} to run${r.state ? `, ${n0(r.state)} for new state` : ""}${r.refund ? `, ${n0(r.refund)} given back` : ""}` }));
const gasBars = (rows, max) => bars(gasBarOf(rows), { plain: true, wide: true, max: max || Math.max(1, ...rows.map(r => r.paid)) });
const BARE_BARS = ['<div class="bars wide">', "</div>"];           // bars that stand in a card already

/* ── what no transaction calls by itself, what is only read, and the rows that count for no function ── */
function gasInside() {
  const xs = D.gas.functions.filter(f => f.inside).sort(gasFirst);
  if (!xs.length) return "";
  const what = f => {
    const { rows, maybe } = f.inside, name = F(f.id) ? F(f.id).short : f.short;
    const asks = maybe.length ? `<p class="small">Does ${maybe.length === 1 ? "this row" : "any of these rows"} measure ${rows.length ? "another" : "a"} call it runs in? ${esc(gasNames(maybe.map(r => `\u201c${r.id} ${r.what}\u201d`), 3))}. If so, write it in <span class="mono">${GAS_FILE}</span>, with every other row that does: ${gasTie(name, { inside: [`${maybe[0].id} ${maybe[0].what}`] })}</p>` : "";
    return (rows.length ? `<p class="small">${rows.length === 1 ? "The measured call it runs in costs" : `The ${n0(rows.length)} measured calls it runs in cost`} <b>${upTo(Math.min(...rows.map(r => r.paid)), Math.max(...rows.map(r => r.paid)), n0)}</b> gas, its own work included.</p><details class="fold"><summary>${plural(rows.length, "call")} it runs in</summary><div class="body">${gasBars(rows)}</div></details>` : "") + asks;
  };
  return `<h2>What runs inside another call</h2><p class="lead">Nobody calls these functions by their name. Each one runs inside a call sent to something else, or when the coin or a call the contract does not know arrives. The gas of that call holds the gas of the function, so none of them owes a figure of its own.</p>
    ${longList({ id: "gas-inside", rows: xs, first: 2, few: 4, noun: ["function", "functions"], text: f => `${f.short} ${f.inside.why}`, key: f => f.id, wrap: ['<div class="grid gas-grid">', "</div>"],
      row: f => `<section class="card gas-card" id="gas-${f.id}"><header><h3>${fnLink(f.id, f.short)}</h3></header><p class="small muted gas-what">${ticked(f.inside.why)}</p>${what(f)}</section>` })}`;
}
function gasReads() {
  const g = D.gas, own = g.reads.filter(r => r.rows.length), asked = g.reads.filter(r => r.calls), ask = r => (r.id ? `#/fn/${r.id}` : "");
  if (!own.length && !asked.length) return "";
  return `<h2>The reads</h2><p class="lead">A read costs nothing to a person or an app that asks for it. It costs gas when another contract makes it inside a transaction.</p>
    ${own.length ? `<div class="card"><p class="small muted" style="margin-top:0">Measured by the gas tests, each one as a transaction of its own: the figure holds at least the 15,000 gas a transaction pays before any code runs (EIP-2780). A contract that makes the read inside its own call pays less.</p>${longBars({ id: "gas-reads", noun: ["read", "reads"], wrap: BARE_BARS, rows: own.flatMap(r => r.rows.map(x => ({ html: `<span class="mono">${esc(r.short)}</span> <small class="muted">${esc(x.what)}</small>`, value: x.paid, show: n0(x.paid), cls: "tone", href: ask(r), tip: `${x.id ? `${x.id}: ` : ""}${n0(x.regular)} to run` }))).sort((a, b) => b.value - a.value) })}</div>` : ""}
    ${asked.length ? `<div class="card"><p class="small muted" style="margin-top:0">What a read added to the contract that made it, in the tests' own calls: the middle one of them.</p>${longBars({ id: "gas-asked", noun: ["read", "reads"], wrap: BARE_BARS, rows: asked.map(r => ({ label: r.name, value: r.calls.median, show: n0(r.calls.median), cls: "tone", href: ask(r), tip: `the middle one of ${n0(r.calls.calls)} calls in the tests` })).sort((a, b) => b.value - a.value) })}</div>` : ""}`;
}
/* rows that begin with a name several contracts have: the page does not choose, it asks */
function gasUnsure() {
  const xs = D.gas.unsure;
  if (!xs.length) return "";
  return `<div class="notice" id="gas-unsure"><b>${plural(xs.length, "row counts", "rows count")} for no function, because several functions have the name ${xs.length === 1 ? "it begins" : "they begin"} with.</b> Begin the row's text with the contract's name, and write the parameter types after the function's when one contract has the name twice (<span class="mono">deposit(uint256)</span>). For example <span class="mono">${esc(`${xs[0].names[0].split(" ")[0]}, ${xs[0].row.what.replace(/^(read|view)\s+/, "").replace(/^[\w$.]+(\([^()]*\))?[,:]?\s*/, "") || "the usual call"}`)}</span>.
    ${longList({ id: "gas-unsure", rows: xs, first: 6, noun: ["row", "rows"], wrap: ["<ul>", "</ul>"], row: u => `<li>\u201c${esc(`${u.row.id} ${u.row.what}`.trim())}\u201d, ${n0(u.row.paid)} gas: is it ${u.names.map(n => `<span class="mono">${esc(n)}</span>`).join(" or ")}?</li>` })}</div>`;
}
/* the rows of no function of the project: what it inherits from a library it did not write, and the rest of the ledger */
function gasBeside() {
  const g = D.gas, rest = (g.others.amsterdam || []).filter(r => !/^coin transfer\b/.test(r.what));
  return `${g.foreign.length ? `<h2>Functions a library wrote</h2><p class="lead">The project's contracts have these functions, and the code is a library's.</p>${longBars({ id: "gas-foreign", plain: true, noun: ["situation", "situations"], rows: gasBarOf(g.foreign.flatMap(x => x.rows)) })}` : ""}
    ${rest.length ? `<h2>Beside the functions</h2><p class="lead">Rows whose text begins with no function of the project. If one of them measures a function, tie it to that function in <span class="mono">${GAS_FILE}</span>: ${gasTie("Contract.function", { rows: [`${rest[0].id} ${rest[0].what}`.trim()] })}</p>${longBars({ id: "gas-beside", plain: true, noun: ["row", "rows"], rows: gasBarOf(rest) })}` : ""}`;
}

/* one line about a function's gas, for the code page */
function gasLine(f) {
  const x = D.gas && D.gas.functions.find(y => y.id === f.id), read = D.gas && !x && D.gas.reads.find(y => y.id === f.id);
  if (read) return `<h3>Gas</h3><p class="small">A read: it costs a person nothing.${read.calls ? ` It adds about ${n0(read.calls.median)} gas to a contract that calls it.` : ""}${read.rows.length ? ` As a transaction of its own it was measured at ${upTo(Math.min(...read.rows.map(r => r.paid)), Math.max(...read.rows.map(r => r.paid)), n0)} gas.` : ""}</p>`;
  if (!x) return "";
  if (x.inside) return `<h3>Gas</h3><p class="small">${ticked(x.inside.why)} ${x.inside.rows.length ? `<a href="#/gas/${f.id}">The measured calls it runs in</a> cost ${upTo(Math.min(...x.inside.rows.map(r => r.paid)), Math.max(...x.inside.rows.map(r => r.paid)), n0)} gas.` : "Its gas is a part of that call's."}</p>`;
  const g = gasSpan(x, "amsterdam");
  if (!g) return `<h3>Gas</h3><p class="small muted">Not measured yet.</p>`;
  return `<h3>Gas</h3><a class="gas-line" href="#/gas/${f.id}"><b>${upTo(g.low.paid, g.high.paid, n0)}</b><small>under Glamsterdam's rules, ${g.one ? esc(g.low.what) : `${g.n} situations measured`}</small>${gasMarks("amsterdam").map(m => `<span class="of-${m.id}"${tipOf(`${upTo(pctOf(g.low.paid, m.paid), pctOf(g.high.paid, m.paid), n0)}% of ${m.one}`)}>${icon(m.id, 14)}${upTo(pctOf(g.low.paid, m.paid), pctOf(g.high.paid, m.paid), n0)}%</span>`).join("")}</a>`;
}

/* the switch, the field and the cards change together; the rest of the page does not depend on the column */
function gasLive() {
  const step = GAS_STEPS.find(s => s.key === GAS.step), can = s => gasDoors().some(f => gasAt(f, s.key));
  return `<div class="gas-steps" role="tablist" aria-label="The rules the figures are for">${GAS_STEPS.map(s => `<button type="button" role="tab" data-gas="${s.key}" aria-selected="${s.key === GAS.step}" class="${s.key === GAS.step ? "on" : ""}"${can(s) ? "" : " disabled"}>${esc(s.title)}${can(s) ? "" : "<small>not measured</small>"}</button>`).join("<i></i>")}</div>
    <p class="gas-say"><b>${esc(step.title)}.</b> ${esc(step.says)} <span class="muted">${esc(step.how)}.</span></p>
    ${gasField(GAS.step)}`;
}
const gasMost = f => { const g = gasSpan(f, "amsterdam"); return g ? g.high.paid : 0; };
const gasFirst = (a, b) => (String(b.id) === GAS.pick) - (String(a.id) === GAS.pick);
/* the cards, dearest first; the function an address named comes before them all, so that its card is there without opening the list */
const gasCards = () => longList({ id: "gas-cards", rows: gasDoors().filter(f => !gasUnmeasured(GAS.step).includes(f)).sort((a, b) => gasFirst(a, b) || b.open - a.open || gasMost(b) - gasMost(a)), row: f => gasCard(f, GAS.step), first: 2, few: 4,
  noun: ["function", "functions"], text: f => `${f.short} ${(f.rows.amsterdam || []).map(r => `${r.id} ${r.what}`).join(" ")}`, key: f => f.id, wrap: ['<div class="grid gas-grid">', "</div>"] }) + gasRest(gasUnmeasured(GAS.step));
function gasRest(xs) {
  const only = xs.filter(f => (f.rows.amsterdam || []).length), maybe = xs.filter(f => gasMaybe(f).length), plain = xs.length - only.length - maybe.filter(f => !only.includes(f)).length;
  return xs.length ? `<section class="card gas-card empty gas-restcard"><header><h3>${plural(xs.length, "function")} not measured</h3></header>
    <p class="small muted">${plain ? `No row of the gas ledger begins with the name of ${plain === xs.length ? "any of them" : `${plain} of them`}, and the project ties none to ${plain === 1 ? "it" : "them"}, so there is no figure. ` : ""}${maybe.length ? `A row begins with the name of ${esc(gasNames(maybe.map(f => f.name)))} and could be another contract's: the notice above the bars asks which. ` : ""}${only.length ? `Of ${esc(gasNames(only.map(f => f.name)))} only calls that were refused are measured, so what a call that lands costs is not known. ` : ""}A test in <span class="mono">test/gas/</span> whose line begins with a function's name gives it a figure.</p>
    <div class="chips">${xs.map(f => `<a class="chip mono" id="gas-${f.id}" href="#/fn/${f.id}"${tipOf(`${f.short}: ${f.open ? "anyone may call it" : "only a role may call it"}. ${gasWhyNone(f)}`)}>${esc(f.name)}${f.open ? "" : '<i class="keyed"></i>'}</a>`).join("")}</div></section>` : "";
}

function pageGas(parts, m) {
  const g = D.gas;
  if (!g) return laterPage(m, "gas", "Gas", "gas");
  const measured = gasMeasured();
  if (!gasDoors().some(f => gasAt(f, GAS.step))) GAS.step = "amsterdam";
  const place = heatOpen(parts);
  GAS.pick = place ? "" : parts[1] || "";
  const q = g.quality, marks = gasMarks("amsterdam");
  if (!measured.length) {
    m.innerHTML = `<div class="page">${sectionTitle("gas", "Gas")}<p class="lead">What every function costs from Glamsterdam on, beside a token transfer, a Uniswap swap and an OpenSea sale.</p>
      ${g.oldRules ? `<div class="notice bad">The gas was measured under the rules before Glamsterdam, so it is not shown. Run <span class="mono">gas_table.py</span> again: it measures under Glamsterdam's.</div>` : ""}
      <div class="card gas-none">${icon("gas", 26)}<div><h3>Nothing is measured yet</h3><p>${gasDoors().length ? `The ${plural(gasDoors().length, "function that changes", "functions that change")} state ${gasDoors().length === 1 ? "has" : "have"} no gas figure, and this page makes none up. Ask your AI to write the gas tests, or read what every call of your tests costs:` : "The contracts have no function that changes state yet."}</p>
      ${gasDoors().length ? '<pre class="codeline">python3 scripts/gas_table.py . --functions</pre><p class="small muted" style="margin:0">It runs the whole suite on Glamsterdam\'s rules. The page fills in by itself.</p>' : ""}</div></div>
      ${gasKnown()}</div>`;
    return;
  }
  const doors = gasDoors(), swap = marks[1].paid, spans = doors.filter(f => f.open && gasAt(f, "amsterdam")).map(f => ({ f, g: gasSpan(f, "amsterdam") }));
  const under = spans.filter(x => x.g.high.paid <= swap).length, partly = spans.filter(x => x.g.low.paid <= swap && x.g.high.paid > swap).length;
  const known = doors.flatMap(f => gasSaid(f)).filter(r => r.state != null), made = known.reduce((n, r) => n + r.state, 0), all = known.reduce((n, r) => n + r.regular + r.state, 0);
  const costly = spans.slice().sort((a, b) => b.g.high.paid - a.g.high.paid)[0], ranged = doors.find(f => { const x = gasSpan(f, "amsterdam"); return x && !x.one; });
  const lead = "What every function costs from Glamsterdam on, beside three calls everybody knows: a token transfer, a Uniswap swap and an OpenSea sale. Each figure is a call the project's own tests made.";
  const old = Object.values(g.when).some(w => w.ledgerOld || w.testsOld);
  m.innerHTML = `<div class="page gas-page">${sectionTitle("gas", "Gas")}<p class="lead">${lead}</p>
    ${g.readFrom ? `<div class="notice">The project has no ledger file, <span class="mono">audit/gas/ledger.txt</span>, so these figures are read from the tables of <a href="#/doc/${esc(g.readFrom)}">${esc(g.readFrom)}</a>. Those tables do not say which code they measured. <span class="mono">gas_table.py</span> writes the file, and this page then says when a figure is old.</div>` : ""}
    ${old ? `<div class="notice bad">The contracts changed since these figures were measured. Run <span class="mono">gas_table.py</span> again before you rely on one.</div>` : ""}
    <div class="grid g4">
      ${q ? `<div class="card tile" data-tone="gas"><div class="label">${icon("gas")}${q.basis === "mixes" ? "A call, as people use the app" : "The middle function"}</div><div class="value">${esc(q.title)}</div><div class="sub">${q.low === q.high ? `${n0(q.share)}%` : `From ${n0(q.low)}% to ${n0(q.high)}%`} of a Uniswap swap</div></div>` : ""}
      <div class="card tile" data-tone="map"><div class="label">${icon("swap")}Functions under a swap</div><div class="value">${under} <span class="muted small">of ${spans.length}</span></div><div class="sub">of the measured functions anyone may call cost no more than a Uniswap swap in every situation measured${partly ? `, and ${partly} more in some of them` : ""}</div></div>
      ${all ? `<div class="card tile" data-tone="forks"><div class="label">${icon("layers")}Paid for new state</div><div class="value">${pctOf(made, all)}%</div><div class="sub">of the gas of the ${plural(known.length, "situation")} measured pays for state that stays, which Glamsterdam prices apart</div></div>` : ""}
      ${costly ? `<div class="card tile" data-tone="checks"><div class="label">${icon("alert")}The dearest call measured</div><div class="value mono gas-name">${esc(costly.f.name)}</div><div class="sub">${n0(costly.g.high.paid)} gas, ${shareOf(costly.g.high.paid, swap)} a Uniswap swap: ${esc(costly.g.high.what)}</div></div>` : ""}
    </div>
    ${q ? `<p class="small muted gas-basis">${ticked(q.rests)}</p>` : ""}
    ${gasUnsure()}
    <h2>Every function, on one scale</h2>
    <p class="lead">The bars are the project's functions. The three lines are the calls everybody knows. Change the rules to see each one move.${ranged ? " A function measured in several situations has two figures, its cheapest and its dearest, and the pale part of its bar lies between them." : ""}</p>
    <div class="card" id="gas-live">${gasLive()}</div>
    ${heatRows().length ? heatSection() : ""}
    <h2>Function by function</h2>
    <p class="lead">Each ring is one comparison. A full ring is 100%; what goes past it starts a second ring inside. Under them, the same call on its way through the upgrades.${ranged ? ` Where there are two figures, the pale part lies between the cheapest situation and the dearest. A project that knows its usual call names that row in <span class="mono">${GAS_FILE}</span>, and one figure stands in place of the two: ${gasTie(ranged.short, { usual: (r => `${r.id} ${r.what}`.trim())(gasSpan(ranged, "amsterdam").low) })}` : ""}</p>
    <div id="gas-cards">${gasCards()}</div>
    ${gasInside()}
    <h2>What can move these prices next</h2>
    <p class="lead">After Glamsterdam no price is final. This is what is on the roadmap today, and which of this project's functions each one meets. A figure is given only where a proposal sets one. A change that meets every function, or nearly every one, is said here once for the whole project, and not again on the card of each function.</p>
    <div class="card gas-moves">${g.moves.map(x => `<div class="${x.meets ? "" : "off"}"><span class="gas-when"><b>${esc(x.fork ? (x.fork === "Hegota" ? "Hegot\u00e1" : x.fork) : "No fork")}</b><small>${esc(x.level)}</small></span><i class="${x.way === "up" ? "up" : "open"}">${x.way === "up" ? "\u2191" : "?"}</i><div><b>${esc(x.title)}</b> ${x.eip ? `<span class="mono small muted">EIP-${esc(x.eip)}</span>` : ""}<p>${esc(x.says)}</p></div>${gasMeets(x, doors)}</div>`).join("")}</div>
    <h2>Good gas habits</h2>
    <p class="lead">What keeps a contract cheap and its figures true through the upgrades, read from this project's own records.${g.habits.some(h => h.state === "unknown") ? " \u201cNot found\u201d says that this page knows one form of the record and did not see it. The project may keep it in another form: the line says how to name it." : ""}</p>
    <div class="card gas-habits">${g.habits.map(h => `<div>${h.state === "good" ? st("good", OKG, "holds") : h.state === "warning" ? st("warning", "?", "to do") : h.state === "unknown" ? st("quiet", "?", "not found") : h.state === "own" ? st("quiet", "i", "own evidence") : st("quiet", "-", "does not apply")}<b>${esc(h.what)}</b><span>${ticked(h.says)}</span></div>`).join("")}</div>
    ${g.fits.length ? `<h2>The longest list that fits one transaction</h2><div class="card">${bars(g.fits.map(x => ({ label: x.what, value: x.regular, show: `${n0(x.most)} at most`, cls: "tone", tip: `${n0(x.regular)} of the 16,777,216 regular gas one transaction may use` })), { plain: true, wide: true, max: 16777216 })}</div>` : ""}
    ${gasBeside()}
    ${gasReads()}
    ${gasKnown()}</div>`;
  const to = place ? $(place) : parts[1] && $(`#gas-${CSS.escape(parts[1])}`);
  if (to && place) requestAnimationFrame(() => (to.previousElementSibling.previousElementSibling || to).scrollIntoView({ block: "start" }));
  else if (to) requestAnimationFrame(() => { to.scrollIntoView({ block: "center" }); to.classList.add("found"); });
}
/* how many functions a coming change meets, and which, when it singles some of them out */
function gasMeets(x, doors) {
  const names = x.which.map(i => (doors.find(f => f.id === i) || {}).name).filter(Boolean), tip = names.length ? `${x.reach === "most" ? "Not met: " : "Met: "}${gasNames(names, 30)}` : "";
  return `<span class="gas-meets"${tipOf(tip)}>${x.reach === "every" ? "<b>all</b> functions" : x.reach === "most" ? `<b>all</b> but ${names.length}` : `<b>${x.meets}</b> of ${doors.length}`}</span>`;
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
