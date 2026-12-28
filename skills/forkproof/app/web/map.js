/* The box "What one call does" of the page Map: numbers and a picture first, the steps on request.

   The picture follows the shape of the call. A function that hands the call on (a fallback, a callback that runs whichever
   entry point was called) gets one tile for each function it can hand it to. Any other call gets a chart of its functions,
   each one under the function that runs it first. A small call keeps its list of steps, open, and needs no picture.

   Everything is counted by ONE walk (`mapWalk`), which meets each function once and keeps the result. It follows the calls
   that stay in the project's own code. Two kinds of calls the compiler cannot see are followed with care: a `route` (the
   call reaches the one function it names) only from the function that routes, and a `back` (the contract calls itself again
   with the call it was given) only when no function it could go back to is already part of the call.

   What it cannot see: whether a condition skips a step. A number here is what a call CAN do, never what one call did.
   Helpers (F, esc, icon, fnLink, codeHref, guardText, ...) are in app.js, charts.js, reader.js. Loaded before the pages. */
"use strict";

const MAP_SMALL = 12;                                               // a call of so many functions, or fewer, is a list and no picture
const MAP_MOST = 4000;                                              // where the walk stops, as the server's own does
const MAP_ROWS = 200;                                               // the rows one click adds
const MAP_THIN = 3;                                                 // pixels: thinner blocks of the chart are drawn as one
const MAP_LINE = 27;                                                // the height of one level of the chart
const MAP_MARKS = {                                                 // what a function does itself: [its icon, on a button, in a sentence]
  value: ["coin", "Sends the coin", "sends the native coin"], out: ["arrow", "Leaves the project", "calls a contract that is not the project's"],
  write: ["pen", "Writes state", "writes state"], refuse: ["shield", "Can refuse", "can refuse the call"],
};

/* ── the walk ── */
const mapBooks = new WeakMap();
const mapBook = () => mapBooks.get(D.index) || mapBooks.set(D.index, { walks: new Map(), marks: new Map() }).get(D.index);
const mapAway = (c, t) => c.kind === "external" && (t.contractKind === "interface" || t.where !== "src");       // code this walk does not enter

/* one function's calls as the walk takes them: each function called once, in the order of the lines, the handed-on ones last */
function mapEdges(f, hands, get, tests) {
  const out = [], seen = new Set(), last = [];
  for (const c of [...f.calls].sort((a, b) => (a.line || 0) - (b.line || 0))) {
    const t = get(c.to), hand = c.back || c.route;
    if (!t || seen.has(c.to) || (hand && !hands) || (t.where === "test" && !tests)) continue;
    seen.add(c.to);
    (hand ? last : out).push({ to: c.to, kind: c.kind, line: c.line, hand: hand ? (c.back ? "back" : "route") : "", away: mapAway(c, t), own: !!c.own });
  }
  return out.concat(last);
}
/* Every function one call of `root` can run, each met once, in the order the code reaches it.
   {root, at: Map(id -> {f, kids, away, own, depth, under}), order: [ids], hands: [ids], by: the function that hands them on, how, cut}
   `kids` are its calls; a kid with `again` was met before. `under` counts the functions that stand under it, itself included:
   each function stands under the one that runs it first, so the numbers of two neighbours never count one function twice. */
function mapWalk(root, get = F, most = MAP_MOST) {
  const tests = root.where === "test", at = new Map(), order = [], first = new Set([root.id]), pile = [root];
  while (pile.length) for (const c of mapEdges(pile.pop(), false, get, tests)) if (!c.away && !first.has(c.to) && first.size < most) { first.add(c.to); pile.push(get(c.to)); }
  // who hands the call on: a `back` whose callers are already here returns to them, and is no new step
  const handing = new Set([...first].filter(id => { const f = get(id), to = f.calls.filter(c => (c.back || c.route) && get(c.to) && (tests || get(c.to).where !== "test")); return to.length && (to[0].back ? !to.some(c => first.has(c.to)) : id === root.id || /^(fallback|receive)$/.test(root.kind)); }));
  let cut = 0;
  const visit = (f, depth, away, own) => {
    const n = { f, kids: [], away, own, depth, under: 1 };
    at.set(f.id, n); order.push(f.id);
    if (away) return n;
    for (const c of mapEdges(f, handing.has(f.id), get, tests)) {
      const had = at.get(c.to);
      if (!had && at.size >= most) { cut++; continue; }
      n.kids.push(c);
      if (had) { c.again = true; continue; }
      n.under += visit(get(c.to), depth + 1, c.away, c.own).under;
    }
    return n;
  };
  visit(root, 0, false, false);
  const by = [...handing].map(id => at.get(id)).filter(Boolean).sort((a, b) => b.kids.filter(k => k.hand).length - a.kids.filter(k => k.hand).length)[0], hands = by ? by.kids.filter(k => k.hand) : [];
  return { root, at, order, hands: hands.map(k => k.to), by: by ? by.f.id : null, how: hands.length ? hands[0].hand : "", cut, most };
}
const mapWalked = f => { const b = mapBook(); return b.walks.get(f.id) || b.walks.set(f.id, mapWalk(f)).get(f.id); };
const mapInside = w => w.order.filter(id => !w.at.get(id).away);      // the functions whose code runs, without the calls that leave

/* a low-level call: where it goes, in words, and whether that is outside the project */
function mapLow(x) {
  if (x.k !== "valuecall" && x.lib) return [`runs the library ${x.lib}`, false];
  if (x.replay || /^address\(this\)$/.test(x.to || "")) return ["calls the contract itself", false];
  return x.ours ? ["another contract of the project", false] : ["leaves the contract", true];
}
/* what one function does itself, not through what it runs: {value, out, write, refuse} */
function mapMarks(n) {
  const b = mapBook(), had = b.marks.get(n.f.id);
  if (had && !n.away) return had;
  const f = n.f, low = f.facts.filter(x => ["lowcall", "valuecall", "delegatecall"].includes(x.k));
  const m = n.away ? { out: !n.own } : { value: f.facts.some(x => x.k === "valuecall"), out: n.kids.some(k => k.away && !k.own) || low.some(x => mapLow(x)[1]), write: f.writes.length > 0, refuse: f.reverts.length > 0 || f.facts.some(x => x.k === "requireStr" || x.k === "revertStr") };
  if (!n.away) b.marks.set(f.id, m);
  return m;
}
const mapMark = m => Object.keys(MAP_MARKS).find(k => m[k]) || "plain";       // the one colour of a block: the first that holds
const mapHome = f => (D.index.contracts[f.contract] || {}).short || f.contract || f.file.split("/").pop();
const mapName = f => f.name || f.kind;
const mapBreaks = name => esc(name).replace(/([a-z\d])([A-Z])/g, "$1<wbr>$2");      // a long name goes on in the next line between two words
const mapFields = f => [...new Set(f.writes.map(w => w.field))];
const mapRefusals = f => [...new Set(f.reverts.map(e => declName(e.to)))];

/* what a whole call can do, over every function of the walk */
function mapSum(w) {
  const fs = mapInside(w).map(id => w.at.get(id).f), all = f => new Set(fs.flatMap(f)), texts = new Set(fs.flatMap(f => f.facts.filter(x => x.k === "requireStr" || x.k === "revertStr").map(x => `${f.file}:${x.line}`)));
  const homes = new Set(fs.filter(f => f.contractKind !== "file" && !/^\(/.test(f.contract || "(")).map(f => f.contract)), marks = {};
  for (const f of fs) { const m = mapMarks(w.at.get(f.id)); for (const k of Object.keys(MAP_MARKS)) if (m[k]) marks[k] = (marks[k] || 0) + 1; }
  return { functions: fs.length, away: w.order.length - fs.length, homes, writes: all(mapFields), events: all(f => f.emits.map(e => declName(e.to))), errors: all(mapRefusals), texts, marks };
}

/* ── the steps as rows: each function in full once, and one line where it comes back ── */
function mapSteps(w) {
  const rows = [], first = new Map();
  const add = (id, depth, k, parent) => {
    const n = w.at.get(id), i = rows.length, again = first.get(id);
    rows.push({ i, id, depth, parent, kind: k ? k.kind : "", hand: k ? k.hand : "", away: k ? k.away : false, own: k ? k.own : false, again, kids: 0 });
    if (parent != null) rows[parent].kids++;
    if (again != null) return;
    first.set(id, i);
    for (const c of n.kids) add(c.to, depth + 1, c, i);
    if (!n.away) for (const x of n.f.facts) if (x.k === "lowcall" || x.k === "valuecall") { rows.push({ i: rows.length, low: x, file: n.f.file, depth: depth + 1, parent: i, kids: 0 }); rows[i].kids++; }
  };
  add(w.root.id, 0, null, null);
  return { rows, first };
}
/* the rows in the page now: under each open row its own, at most as many as were asked for. `cut`: rows a limit holds back */
function mapShown(rows, open) {
  const out = [], count = new Map();
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i], p = r.parent;
    if (p != null) {
      if (!open.has(p) || !count.has(p)) continue;                  // closed, or itself not shown
      const n = count.get(p);
      count.set(p, n + 1);
      if (n >= open.get(p)) { if (n === open.get(p)) out.push({ more: p, left: rows[p].kids - n, depth: r.depth }); continue; }
    }
    count.set(i, 0);
    out.push(r);
  }
  return out;
}

/* ── what the box shows now ── */
const MAPV = { key: "", path: [], only: "", list: false, open: new Map(), q: "", all: false };
const mapKeyOf = f => `${f.key}|${f.file}`;
function mapView(root) {
  const same = MAPV.key === mapKeyOf(root), find = k => Object.values(D.index.functions).find(f => mapKeyOf(f) === k);
  if (!same) Object.assign(MAPV, { key: mapKeyOf(root), path: [root], index: D.index, only: "" }, MAP_CLOSED());
  else if (MAPV.index !== D.index) {                                 // the project was read again: the same functions, by their names
    const path = MAPV.path.map(f => find(mapKeyOf(f)));
    Object.assign(MAPV, { path: path.every(Boolean) ? path : [root], index: D.index }, MAP_CLOSED());
  }
  return MAPV.path[MAPV.path.length - 1];
}
const MAP_CLOSED = () => ({ list: false, open: new Map([[0, MAP_ROWS]]), q: "", all: false });
const mapShape = w => (w.hands.length > 1 && w.order.length > MAP_SMALL ? "tiles" : mapInside(w).length > MAP_SMALL ? "chart" : "list");

/* ── the picture ── */
const mapGlyphs = m => Object.keys(MAP_MARKS).filter(k => m[k]).map(k => icon(MAP_MARKS[k][0], 11)).join("");
const mapLit = m => !MAPV.only || m[MAPV.only];
function mapSays(n, w) {
  const f = n.f, m = mapMarks(n), many = (f.reach || {}).functions || 0;
  if (n.away) return `${f.short}: ${n.own ? "a call to another contract of the project" : "a call that leaves the project"}. Its code is not walked here.`;
  const bits = [many ? `it can run ${plural(many, "other function")}` : "it runs no other function"];
  if (m.write) bits.push(`writes ${mapFields(f).join(", ")}`);
  if (m.value) bits.push(MAP_MARKS.value[2]);
  if (m.out) bits.push(MAP_MARKS.out[2]);
  if (m.refuse) bits.push(mapRefusals(f).length ? `can refuse with ${mapRefusals(f).join(", ")}` : "can refuse with a text");
  return `${f.short}: ${bits.join("; ")}.`;
}

/* tiles: one for each function the call can be handed to. One square is one function; its colour is its contract */
function mapTiles(w) {
  const tiles = w.hands.map(id => { const t = mapWalked(F(id)), ids = mapInside(t); return { f: F(id), ids, sum: mapSum(t), w: t }; }).sort((a, b) => b.ids.length - a.ids.length || (a.f.name < b.f.name ? -1 : 1));
  const by = new Map();
  for (const t of tiles) for (const id of t.ids) { const h = mapHome(F(id)); by.set(h, (by.get(h) || 0) + 1); }
  const ranks = [...by].sort((a, b) => b[1] - a[1]), all = ranks.reduce((n, x) => n + x[1], 0), named = ranks.slice(0, 3).map(x => x[0]), hue = f => { const i = named.indexOf(mapHome(f)); return i < 0 ? 9 : i; };
  const dense = all > 2400 ? " dense" : "", homes = new Set(tiles.map(t => t.f.contract)).size > 1;
  const legend = `<div class="legend map-key">${named.map((h, i) => `<span><i class="sq h${i}"></i><span class="mono">${esc(h)}</span></span>`).join("")}${ranks.length > named.length ? `<span${tipOf(ranks.slice(named.length).map(x => x[0]).join(", "))}><i class="sq h9"></i>${plural(ranks.length - named.length, "other contract or library", "other contracts and libraries")}</span>` : ""}</div>`;
  const html = tiles.map((t, i) => {
    const marks = t.ids.map(id => [id, mapMarks(t.w.at.get(id))]), lit = marks.filter(x => mapLit(x[1])).length;
    const squares = marks.map(([id, m]) => [hue(F(id)), mapLit(m)]).sort((a, b) => a[0] - b[0] || b[1] - a[1]).map(([h, on]) => `<i class="h${h}${on ? "" : " off"}"></i>`).join("");
    const say = `${t.f.short} can run ${plural(t.ids.length, "function")}, itself included, of ${plural(t.sum.homes.size, "contract or library", "contracts and libraries")}. ${t.sum.writes.size ? `Values it can write: ${t.sum.writes.size}` : "It writes no value"}; events: ${t.sum.events.size}; reasons to refuse: ${t.sum.errors.size + t.sum.texts.size}; calls that leave the contract: ${t.sum.away}.${MAPV.only ? ` ${MAP_MARKS[MAPV.only][1]}: ${lit} of them.` : ""}`;
    return `<button type="button" class="tile-of${lit ? "" : " off"}" data-zoom="${t.f.id}" style="--n:${t.ids.length}" tabindex="${i ? -1 : 0}"${tipOf(say)} aria-label="${esc(say)}"><span class="tile-name"><b class="mono">${mapBreaks(mapName(t.f))}</b>${homes ? `<small>${esc(mapHome(t.f))}</small>` : ""}</span><span class="tile-n">${MAPV.only ? `${lit}<small> of ${t.ids.length}</small>` : t.ids.length}</span><span class="squares" aria-hidden="true">${squares}</span></button>`;
  }).join("");
  const before = w.order.filter(id => id !== w.root.id && w.at.get(id).depth <= w.at.get(w.by).depth && !w.hands.includes(id) && !w.at.get(id).away).map(id => fnLink(id));
  const one = w.how === "back" ? "The contract calls itself again with the call it was given, so one call runs one of these: the entry point somebody called." : "One call runs one of these: the one its caller names.";
  return `<p class="map-say">${before.length ? `First it runs ${before.slice(0, 6).join(", ")}${before.length > 6 ? ` and ${before.length - 6} more` : ""}. ` : ""}${one}</p>
    <div class="map-tiles${dense}" data-roving role="group" aria-label="${esc(`${tiles.length} functions the call can be handed to, the one that can run the most first. The arrow keys go from one to the next, Enter opens one.`)}">${html}<span class="tile-rest" aria-hidden="true"></span></div>
    ${legend}<p class="small muted map-how">One square is one function a call of that tile can run, itself included, and its colour is the contract its code stands in. The more it can run, the larger the tile. Click a tile to open that one only.</p>`;
}

/* the chart: which blocks, and where. In units of one function: {id, x, span, depth} or {rest: [ids], x, span, depth} */
function mapBlocks(w, width) {
  const out = [], total = w.at.get(w.root.id).under, px = n => n * width / total;
  const place = (id, x) => {
    const n = w.at.get(id);
    out.push({ id, x, span: n.under, depth: n.depth });
    let at = x, rest = [];
    const kids = n.kids.filter(k => !k.again), thick = kids.filter(k => px(w.at.get(k.to).under) >= MAP_THIN), thin = kids.filter(k => !thick.includes(k));
    for (const k of thick) { place(k.to, at); at += w.at.get(k.to).under; }
    for (const k of thin) rest.push(k.to);
    if (rest.length) out.push({ rest, of: id, x: at, span: rest.reduce((s, i) => s + w.at.get(i).under, 0), depth: n.depth + 1 });
  };
  place(w.root.id, 0);
  return { blocks: out, total, deep: Math.max(...out.map(b => b.depth)) + 1 };
}
function mapChart(w, width) {
  const { blocks, total, deep } = mapBlocks(w, width), up = MAPV.path.length > 1;
  const html = blocks.map((b, i) => {
    const at = `left:${100 * b.x / total}%;width:${100 * b.span / total}%;top:${b.depth * MAP_LINE}px`, wide = b.span * width / total;
    if (b.rest) { const names = b.rest.map(id => mapName(F(id))), say = `${plural(b.span, "function")} too thin to draw at this width: ${names.slice(0, 12).join(", ")}${names.length > 12 ? ` and ${names.length - 12} more` : ""}. Click to open ${F(b.of).short} alone.`; return `<button type="button" class="block rest" style="${at}" data-zoom="${b.of}" tabindex="-1"${tipOf(say)} aria-label="${esc(say)}"></button>`; }
    const n = w.at.get(b.id), m = mapMarks(n), f = n.f, top = !b.depth, leaf = !n.kids.length, cls = `block k-${mapMark(m)}${mapLit(m) ? "" : " off"}${top ? " top" : ""}${wide > 34 ? " named" : ""}`;
    const say = `${mapSays(n, w)} ${top ? (up ? "Click to go back." : "Click to open its code.") : leaf ? "Click to open its code." : "Click to open it alone."}`;
    const inner = wide > 34 ? `${mapGlyphs(m)}<span class="mono">${esc(top ? f.short : mapName(f))}</span>` : wide > 17 ? mapGlyphs(m).split("</svg>")[0] + (mapGlyphs(m) ? "</svg>" : "") : "";
    const rest = `class="${cls}" style="${at}" tabindex="${i ? -1 : 0}"${tipOf(say)} aria-label="${esc(say)}"`;
    return top && up ? `<button type="button" data-back ${rest}>${inner}</button>` : top || leaf ? `<a href="#/fn/${f.id}" ${rest}>${inner}</a>` : `<button type="button" data-zoom="${f.id}" ${rest}>${inner}</button>`;
  }).join("");
  return `<div class="blocks" style="height:${deep * MAP_LINE}px" data-roving role="group" aria-label="${esc(`${total} functions and outside calls, each under the function that runs it first. The arrow keys go from one to the next, Enter opens one, Escape goes back.`)}">${html}</div>`;
}
const mapChartHow = () => `<div class="legend map-key">${Object.entries(MAP_MARKS).map(([k, v]) => `<span><i class="blk k-${k}">${icon(v[0], 10)}</i>${v[2]}</span>`).join("")}<span><i class="blk k-plain"></i>none of these</span></div>
  <p class="small muted map-how">The call starts at the top; a function stands under the one that runs it first, and is drawn once. A block is as wide as the number of functions that stand under it, itself and the outside calls included. A block that does several of these things has the colour of the first and the sign of each.</p>`;

/* ── the list of the steps ── */
/* one row. `mode`: "" in the list that opens step by step, "find" among the found ones, "all" where every row is shown */
function mapRow(r, rows, mode = "") {
  const pad = mode === "find" ? 0 : r.depth * 22;
  if (r.more != null) return `<div class="row" style="padding-left:${pad}px"><button type="button" class="btn" data-more="${r.more}">Show ${longCount(Math.min(MAP_ROWS, r.left))} more of ${longCount(r.left)} steps</button></div>`;
  if (r.low) return `<div class="row" style="padding-left:${pad}px"><span class="muted mono">\u2197</span><a class="mono" href="${codeHref(r.file, r.low.line)}">${esc(r.low.op || "call")} ${esc(r.low.to || "")}</a><span class="chip">${esc(mapLow(r.low)[0])}</span></div>`;
  const f = F(r.id), bits = [], open = MAPV.open.has(r.i), kind = !r.depth ? (f.entry ? `may call: ${guardText(f)}` : "") : r.hand ? "it can hand the call to it" : r.away ? (r.own ? "another contract of the project" : "leaves the contract") : f.where === "lib" ? "a dependency's code" : kindOfStep(r.kind);
  const chip = kind ? `<span class="chip">${esc(kind)}</span>` : "", dash = r.depth ? `<span class="muted mono" aria-hidden="true">${r.away ? "\u2197" : "\u2514"}</span>` : "";
  if (r.again != null) return `<div class="row again" data-row="${r.i}" style="padding-left:${pad}px">${dash}${fnLink(r.id)}${chip}<button type="button" class="link" data-${mode === "all" ? "above" : "go"}="${r.again}">already above</button></div>`;
  if (!r.away && f.writes.length) bits.push("writes " + mapFields(f).join(", "));
  if (!r.away && f.emits.length) bits.push("emits " + [...new Set(f.emits.map(e => declName(e.to)))].join(", "));
  if (!r.away && mapRefusals(f).length) bits.push("can refuse with " + mapRefusals(f).join(", "));
  const what = `<span class="what">${esc(bits.join("; "))}</span>`, row = inner => `<div class="row" data-row="${r.i}" style="padding-left:${pad}px">${inner}</div>`;
  if (mode === "all") return row(dash + fnLink(r.id) + chip + what);
  if (mode === "find") return row(fnLink(r.id) + chip + what + (r.parent == null ? "" : `<span class="small muted">run by ${esc(F(rows[r.parent].id).short)}</span><button type="button" class="link" data-go="${r.i}">show it in the steps</button>`));
  const sign = r.kids ? `<button type="button" class="step-open" data-step="${r.i}" aria-expanded="${open}" aria-label="${open ? "Hide" : "Show"} the ${plural(r.kids, "step")} of ${esc(f.short)}">${longSign}</button>` : dash;
  return row(sign + fnLink(r.id) + chip + (r.kids && !open ? `<span class="small muted steps-n">${plural(r.kids, "step")}</span>` : "") + what);
}
const kindOfStep = k => ({ runtime: "a call the compiler cannot see", modifier: "a check it passes through" }[k] || k);
const mapList = w => { const b = mapBook(); return (b.steps || (b.steps = new Map())).get(w.root.id) || b.steps.set(w.root.id, mapSteps(w)).get(w.root.id); };
/* the rows of the list, in the state it is in: {html, shown, left, note} */
function mapListBody(w) {
  const { rows } = mapList(w), q = MAPV.q.trim().toLowerCase();
  if (q) {
    const hits = rows.filter(r => r.id != null && r.again == null && q.split(/\s+/).every(x => F(r.id).short.toLowerCase().includes(x)));
    return { html: hits.slice(0, MAP_ROWS).map(r => mapRow(r, rows, "find")).join("") || `<p class="small muted">No step of this call has that name.</p>`, note: hits.length > MAP_ROWS ? `The first ${MAP_ROWS} of ${longCount(hits.length)} are shown. One more word finds fewer.` : `${plural(hits.length, "function")} found.` };
  }
  const shown = mapShown(rows, MAPV.open), n = shown.filter(r => r.more == null).length;
  return { html: shown.map(r => mapRow(r, rows)).join(""), left: rows.length - n, note: `${longCount(n)} of ${longCount(rows.length)} rows shown.` };
}
/* what a limit of the walk left out, in one sentence, or nothing */
const mapCut = w => (w.cut ? `<p class="small map-cut">${st("warning", "!", "cut")} The walk stops at ${longCount(w.most)} functions, and ${plural(w.cut, "call")} past that point ${w.cut === 1 ? "is" : "are"} not followed: this call can run more than the picture and the list show.</p>` : "");
function mapListBox(w, small) {
  const inside = mapInside(w).length, away = w.order.length - inside, cut = mapCut(w);
  if (small) return `<div class="tree map-steps">${mapList(w).rows.map(r => mapRow(r, null, "all")).join("")}</div>${cut}`;
  const head = `<button type="button" class="long-open" data-steps aria-expanded="${MAPV.list}">${longSign}<span>${MAPV.list ? "Hide the steps" : "Show the steps"} <span class="muted">(${plural(w.order.length, "function")}, each written once${away ? `; ${longCount(away)} of them outside the contract` : ""})</span></span></button>`;
  if (!MAPV.list) return cut + head;
  const b = mapListBody(w);
  return `${cut}${head}<div class="long-bar"><label class="filter">${icon("search", 15)}<input type="search" data-stepfind value="${esc(MAPV.q)}" placeholder="Find a function in this call" aria-label="Find a function in this call"></label><span data-stepbar aria-live="polite">${mapListBar(b)}</span></div><div class="tree map-steps">${b.html}</div>`;
}
const mapListBar = b => `${b.left ? `<button type="button" class="btn" data-stepall>Show everything: adds ${plural(b.left, "row")}</button>` : b.left === 0 ? '<button type="button" class="btn" data-stepshut>Close every step</button>' : ""}<span class="small muted">${esc(b.note)}</span>`;

/* a function's steps where another page shows them (the tab Calls of the code): every row written out, the first ones at once.
   "Already above" always names an earlier row, so the row it goes to is in the page whenever it is */
function mapStepsOf(f) {
  const w = mapWalked(f), { rows } = mapList(w);
  return mapCut(w) + longList({ id: `steps-${f.id}`, rows, row: r => mapRow(r, rows, "all"), noun: ["step", "steps"], first: 60, few: 80, text: r => (r.again != null ? "" : r.low ? `${r.low.op || ""} ${r.low.to || ""}` : F(r.id).short), wrap: ['<div class="tree map-steps">', "</div>"] });
}

/* ── the box ── */
function mapHead(f, w) {
  const reads = f.onlyReads, sure = reads && reads.decided === true, view = /^(view|pure)$/.test(f.mutability);
  const says = sure ? "" : view ? `<span class="chip"${tipOf("The code declares it so, and the compiler refuses a function that breaks it.")}>declared <span class="mono">${esc(f.mutability)}</span></span>` : f.entry ? `<span class="chip"${tipOf("It is not declared view or pure, so it is counted among the entry points that change state.")}>${f.mutating ? "counted as one that changes state" : "reads"}</span>` : "";
  const proof = !reads ? "" : `<details class="map-proof"><summary class="${sure ? "yes" : ""}">${sure ? st("good", OKG, "only reads") : st("warning", "?", "not proved to only read")}</summary>${proofBlock(reads, true)}</details>`;
  const crumbs = MAPV.path.length > 1 ? `<nav class="map-crumbs" aria-label="The way to this function">${MAPV.path.slice(0, -1).map((x, i) => `<button type="button" class="link mono" data-crumb="${i}">${esc(x.short)}</button><span aria-hidden="true">/</span>`).join("")}<span class="mono">${esc(f.short)}</span></nav>` : "";
  return `${crumbs}<header class="map-head"><h3 class="mono">${esc(f.short)}</h3>${f.entry ? `<span class="chip">may call: ${esc(guardText(f))}</span>` : ""}${says}<a class="small" href="#/fn/${f.id}">Read its code</a>${proof}</header>`;
}
function mapNumbers(w, s) {
  const list = xs => [...xs].slice(0, 24).join(", ") + (xs.size > 24 ? ` and ${xs.size - 24} more` : ""), over = w.hands.length > 1 ? `Counted over all ${w.hands.length} together. ` : "";
  const what = w.how === "back" ? "entry points it can hand the call back to" : w.hands.every(id => /^(view|pure)$/.test(F(id).mutability)) ? "reads it can hand the call to" : "functions it can hand the call to", why = s.errors.size + s.texts.size;
  return numbers([w.hands.length > 1 && { n: w.hands.length, label: what, tone: "map" },
    { n: s.functions - 1, label: s.functions === 2 ? "function it can run" : "functions it can run", tip: `${over}The function itself is not counted, and neither are the calls that leave the contract${s.away ? `: ${s.away}` : ""}.` },
    { n: s.homes.size, label: s.homes.size === 1 ? "contract or library" : "contracts and libraries", tip: `Whose code runs: ${list(s.homes)}` },
    { n: s.writes.size, label: s.writes.size === 1 ? "value written" : "values written", tip: s.writes.size ? `${over}${list(s.writes)}` : "No function of this call writes state in a way the reader of the code can see.", tone: s.writes.size ? "checks" : "" },
    { n: s.events.size, label: s.events.size === 1 ? "event" : "events", tip: s.events.size ? `${over}${list(s.events)}` : "It announces nothing." },
    { n: why, label: why === 1 ? "reason to refuse" : "reasons to refuse", tip: why ? `${over}${[...s.errors].length ? list(s.errors) : ""}${s.texts.size ? `${s.errors.size ? "; and " : ""}${plural(s.texts.size, "refusal")} with a text` : ""}` : "It raises no error of its own." }]);
}
function mapFilters(s) {
  return `<div class="toolbar map-only" role="group" aria-label="Light up only the functions that do one thing"><button type="button" data-only="" class="${MAPV.only ? "" : "on"}" aria-pressed="${!MAPV.only}">Everything</button>${Object.entries(MAP_MARKS).map(([k, v]) => `<button type="button" data-only="${k}" class="${MAPV.only === k ? "on" : ""}" aria-pressed="${MAPV.only === k}"${s.marks[k] ? "" : " disabled"}${tipOf(s.marks[k] ? `Functions of this call that do it themselves: ${s.marks[k]}` : "No function of this call does")}>${icon(v[0], 13)} ${v[1]} <span class="n">${s.marks[k] || 0}</span></button>`).join("")}</div>`;
}
function mapCall(root) {
  const f = mapView(root), w = mapWalked(f), s = mapSum(w), shape = mapShape(w);
  if (MAPV.only && !s.marks[MAPV.only]) MAPV.only = "";
  const picture = shape === "tiles" ? mapTiles(w) : shape === "chart" ? `<div data-chart></div>${mapChartHow()}` : "";
  const box = `<section class="card map-box" data-shape="${shape}">${mapHead(f, w)}${mapNumbers(w, s)}${picture ? `${mapFilters(s)}<div class="map-picture">${picture}</div>` : ""}${mapListBox(w, shape === "list")}</section>`;
  if (shape === "tiles") return `${box}<p class="small muted map-next">Open a tile to see the order of its steps and which contract each one runs in.</p>`;
  return `${box}<div class="card map-line"><h3>Its steps, in the order they run</h3>${trace(f)}</div>${mapLanes(f)}`;
}
/* from contract to contract: open when it is short, else its numbers and the drawing on request */
function mapLanes(f) {
  const { lanes, out, cut } = seqOf(f), n = lanes.length - 1, away = lanes.filter(l => l.cls === "out").length, title = '<h3>From contract to contract</h3>';
  if (out.length <= 20) return `<div class="card map-line">${title}${seqDiagram(f)}</div>`;
  return `<div class="card map-line">${title}${numbers([{ n: `${out.length}${cut.count ? "+" : ""}`, label: "steps drawn", tip: cut.count ? "The drawing stops there: the call has more." : "" }, { n: n - away, label: n - away === 1 ? "contract of the project" : "contracts of the project" }, { n: away, label: "outside the project", tip: lanes.filter(l => l.cls === "out").map(l => l.name).join(", ") }])}
    <details class="map-lanes"><summary class="long-open">${longSign}Show the drawing (${longCount(out.length)} steps, from top to bottom)</summary>${seqDiagram(f)}</details></div>`;
}
/* who touches which state, for all the entry points of a contract: a grid that grows with both, so its numbers first */
function mapState(fns) {
  if (fns.length <= 12) return stateGrid(fns);
  const by = new Map();
  for (const f of fns) for (const k of new Set([...mapFields(f), ...((f.reach || {}).writes || [])])) (by.get(k) || by.set(k, []).get(k)).push(f);
  const names = [...by].sort((a, b) => b[1].length - a[1].length), once = names.filter(x => x[1].length === 1);
  if (!names.length) return stateGrid(fns);
  const quiet = fns.filter(f => !f.writes.length && !((f.reach || {}).writes || []).length).length, top = names.slice(0, 8);
  return `${numbers([{ n: fns.length, label: "entry points not declared view or pure" }, { n: names.length, label: names.length === 1 ? "state name they can write" : "state names they can write" }, { n: once.length, label: "written through one entry point only", tip: once.slice(0, 24).map(x => `${x[0]} (${x[1][0].name})`).join(", ") }, { n: quiet, label: "of them write none that the reader sees", tip: fns.filter(f => !f.writes.length && !((f.reach || {}).writes || []).length).map(f => f.name || f.kind).join(", ") }])}
    <p class="small muted map-how">The state names most entry points can write${names.length > top.length ? `, the first ${top.length} of ${names.length}` : ""}:</p>${bars(top.map(([k, fs]) => ({ label: k, value: fs.length, show: `${fs.length} of ${fns.length}`, cls: "entry", tip: `${k}: written through ${fs.slice(0, 20).map(f => f.name || f.kind).join(", ")}${fs.length > 20 ? ` and ${fs.length - 20} more` : ""}` })), { wide: true, max: fns.length })}
    <details class="map-lanes"><summary class="long-open">${longSign}Show the whole grid (${fns.length} rows, ${longCount(names.length)} columns)</summary>${stateGrid(fns)}</details>`;
}

/* ── in the page ── */
/* the chart needs the width it has: it is drawn once the box stands in the page, and again when the window changes */
function mapFit() {
  const at = document.querySelector("#map-call [data-chart]");
  if (!at || !MAPV.path.length) return;
  const w = mapWalked(MAPV.path[MAPV.path.length - 1]);
  at.innerHTML = mapChart(w, at.clientWidth || 900);
}
function mapDraw(focus, orElse) {
  const at = document.querySelector("#map-call");
  if (!at || !MAPV.path.length) return;
  at.innerHTML = mapCall(MAPV.path[0]);
  mapFit();
  const to = focus && (at.querySelector(focus) || (orElse && at.querySelector(orElse)));
  if (to) to.focus({ preventScroll: true });
  const box = at.querySelector(".map-box").getBoundingClientRect();
  if (focus && box.top < main().getBoundingClientRect().top) at.querySelector(".map-box").scrollIntoView();
}
function mapGo(path, focus = "") { Object.assign(MAPV, { path }, MAP_CLOSED()); document.querySelector("#tip").hidden = true; mapDraw(focus || "[data-roving] [tabindex='0']", ".map-crumbs [data-crumb]"); }
function mapUp(n) { if (MAPV.path.length > 1) { const was = MAPV.path[n].id; mapGo(MAPV.path.slice(0, n), `[data-zoom="${was}"]`); } }
/* the list alone is drawn again: the picture above it stands still */
function mapListDraw(focus) {
  const box = document.querySelector("#map-call .map-steps"), w = mapWalked(MAPV.path[MAPV.path.length - 1]), b = mapListBody(w);
  if (!box) return mapDraw(focus);
  box.innerHTML = b.html;
  document.querySelector("#map-call [data-stepbar]").innerHTML = mapListBar(b);
  const to = focus && document.querySelector(`#map-call ${focus}`);
  if (to) to.focus({ preventScroll: true });
}
/* one row of the list: open every step it stands in, and go to it */
function mapReveal(i) {
  const { rows } = mapList(mapWalked(MAPV.path[MAPV.path.length - 1]));
  for (let p = rows[i].parent, kid = i; p != null; kid = p, p = rows[p].parent) { const place = rows.filter(r => r.parent === p && r.i <= kid).length; MAPV.open.set(p, Math.max(MAPV.open.get(p) || 0, MAP_ROWS * Math.ceil(place / MAP_ROWS))); }
  MAPV.q = "";
  const box = document.querySelector("#map-call [data-stepfind]");
  if (box) box.value = "";
  mapListDraw();
  const row = document.querySelector(`#map-call [data-row="${i}"]`);
  if (row) { row.scrollIntoView({ block: "center" }); row.classList.add("found"); (row.querySelector("a, button") || row).focus({ preventScroll: true }); }
}
if (typeof document !== "undefined") {
  document.addEventListener("click", e => {
    const b = e.target.closest("#map-call button");
    if (!b) return;
    const d = b.dataset;
    if (d.zoom) mapGo([...MAPV.path, F(d.zoom)]);
    else if ("back" in d) mapUp(MAPV.path.length - 1);
    else if (d.crumb) mapUp(+d.crumb + 1);
    else if ("only" in d) { MAPV.only = MAPV.only === d.only ? "" : d.only; mapDraw(`[data-only="${d.only}"]`); }
    else if ("steps" in d) { MAPV.list = !MAPV.list; mapDraw("[data-steps]"); }
    else if (d.step) { if (MAPV.open.has(+d.step)) MAPV.open.delete(+d.step); else MAPV.open.set(+d.step, MAP_ROWS); mapListDraw(`[data-step="${d.step}"]`); }
    else if (d.more) { MAPV.open.set(+d.more, MAPV.open.get(+d.more) + MAP_ROWS); mapListDraw(`[data-more="${d.more}"]`); }
    else if ("stepall" in d) { mapList(mapWalked(MAPV.path[MAPV.path.length - 1])).rows.forEach(r => { if (r.kids) MAPV.open.set(r.i, r.kids); }); mapListDraw("[data-stepshut]"); }
    else if ("stepshut" in d) { MAPV.open = new Map([[0, MAP_ROWS]]); mapListDraw("[data-stepall]"); }
    else if (d.go) mapReveal(+d.go);
  });
  document.addEventListener("click", e => {                          // "already above" in a list that shows every row, on any page
    const b = e.target.closest("[data-above]"), row = b && b.closest(".map-steps").querySelector(`[data-row="${b.dataset.above}"]`);
    if (!row) return;
    row.scrollIntoView({ block: "center" }); row.classList.add("found");
    const to = row.querySelector("a, button");
    if (to) to.focus({ preventScroll: true });
  });
  document.addEventListener("input", e => { if (e.target.dataset && "stepfind" in e.target.dataset) { MAPV.q = e.target.value; mapListDraw(); } });
  /* the arrow keys go to the nearest tile or block in that direction; Escape goes back to where the block was opened from */
  document.addEventListener("keydown", e => {
    if (!e.target.closest) return;
    if (e.key === "Escape" && MAPV.path.length > 1 && e.target.closest("#map-call .map-box") && !e.target.closest("input")) { e.preventDefault(); return mapUp(MAPV.path.length - 1); }
    const at = e.target.closest("#map-call [data-roving] > *");
    if (!at) return;
    const go = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key], all = [...at.parentNode.querySelectorAll("[tabindex]")];
    let to = e.key === "Home" ? all[0] : e.key === "End" ? all[all.length - 1] : null;
    if (!go && !to) return;
    e.preventDefault();
    if (go) {
      const a = at.getBoundingClientRect(), far = x => {
        const b = x.getBoundingClientRect(), along = go[0] ? (go[0] > 0 ? b.left - a.right : a.left - b.right) : go[1] > 0 ? b.top - a.bottom : a.top - b.bottom;
        const aside = go[0] ? Math.max(0, b.top - a.bottom + 1, a.top - b.bottom + 1) : Math.max(0, b.left - a.right, a.left - b.right), off = go[0] ? Math.abs(b.top - a.top) : Math.abs((b.left + b.right) / 2 - (a.left + a.right) / 2);
        return along < -2 ? Infinity : along + 50 * aside + off / 100;
      };
      to = all.filter(x => x !== at).map(x => [far(x), x]).sort((x, y) => x[0] - y[0])[0];
      to = to && to[0] < Infinity ? to[1] : null;
    }
    if (!to) return;
    at.tabIndex = -1; to.tabIndex = 0; to.focus();
  });
  let wait = 0;
  window.addEventListener("resize", () => { clearTimeout(wait); wait = setTimeout(mapFit, 120); });
}
