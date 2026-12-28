/* A long list, on any page: numbers or a small picture first, and the rows only when somebody asks for them.

   `numbers([...])` is a strip of figures. `longList({...})` is the list: closed at the start, at most LONG_STEP rows added
   by one click, a search box, and "Show everything", which says how many rows it adds. A list of at most `few` rows is
   shown as it is. Rows that are not open are not in the page, so a list of thousands costs nothing until it is opened.

     longList({ id: "guarantees",                       one name for each list of a page
                rows,                                   the things to list
                row: (r, i) => html,                    one of them as HTML
                noun: ["guarantee", "guarantees"],
                text: r => "words to search",           without it the list has no search box
                wrap: ["<table><tbody>", "</tbody></table>"],
                by: r => "a name",                      optional: rows of one name stand together, each name is one line
                head: (name, rows) => html,             optional: what that line shows beside the name (a small picture)
                title: name => html,                    optional: the name as HTML
                key: r => "an id",                      optional: what `longAt` finds a row by
                few: 12, first: 0, step: 200 })         first: rows that show before the list is opened; step: a smaller one for tall rows

   `longAt(id, key)`, called before the page is drawn, opens the list where the row of that key stands; without a key it
   opens the start of the list. What a row does
   when it is clicked must be heard by the document, not by the row: rows come and go. Loaded before the pages. */
"use strict";

const LONG_STEP = 200;
const LONG = { spec: new Map(), state: new Map() };                 // the lists drawn, and how far each of them is open
const longKey = id => `${(typeof D !== "undefined" && D && D.of && D.of.id) || ""}|${id}`;       // two projects never share a state
const longState = id => LONG.state.get(longKey(id)) || LONG.state.set(longKey(id), { q: "", open: new Map() }).get(longKey(id));
const longCount = n => n.toLocaleString("en-US");
const longStep = o => Math.min(LONG_STEP, o.step || LONG_STEP);
const longNoun = (o, n) => (o.noun || ["row", "rows"])[n === 1 ? 0 : 1];

/* a strip of figures. items: {n, label, tip, tone, href}: what is counted stands under its number */
function numbers(items) {
  return `<div class="nums">${items.filter(Boolean).map(x => {
    const inner = `<b>${typeof x.n === "number" ? longCount(x.n) : esc(x.n)}</b><span>${esc(x.label)}</span>`;
    return x.href ? `<a class="num-of" href="${esc(x.href)}"${x.tone ? ` data-tone="${esc(x.tone)}"` : ""}${tipOf(x.tip)}>${inner}</a>` : `<div class="num-of"${x.tone ? ` data-tone="${esc(x.tone)}"` : ""}${tipOf(x.tip)}>${inner}</div>`;
  }).join("")}</div>`;
}

/* the rows in their groups, in the order they came: [[name, rows]] */
function longGroups(o) {
  if (!o.by) return [["", o.rows]];
  const by = new Map();
  for (const r of o.rows) { const k = o.by(r); (by.get(k) || by.set(k, []).get(k)).push(r); }
  return [...by];
}
/* which rows of a list are in the page now, without drawing one: {plain, q, groups: [{name, all, from, to, open}], shown, total} */
function longPlan(o, s) {
  const total = o.rows.length, few = o.few ?? 12, plain = total <= few, words = s.q.toLowerCase().split(/\s+/).filter(Boolean);
  const hit = r => { const t = String(o.text(r)).toLowerCase(); return words.every(w => t.includes(w)); };
  let left = LONG_STEP;                                              // what a search may show, over all the groups
  const groups = longGroups(o).map(([name, rows]) => {
    if (plain) return { name, all: rows, from: 0, to: rows.length, open: true };
    if (words.length && o.text) { const found = rows.filter(hit), to = Math.min(found.length, left); left -= to; return { name, all: found, from: 0, to, open: true, search: true }; }
    const at = s.open.get(name), first = Math.min(rows.length, o.first || 0);
    return { name, all: rows, from: at ? Math.min(at[0], rows.length) : 0, to: at ? Math.min(at[1], rows.length) : first, open: !!at };
  }).filter(g => !g.search || g.all.length);
  return { plain, q: words.length > 0 && !!o.text, groups, total, found: groups.reduce((n, g) => n + g.all.length, 0), shown: groups.reduce((n, g) => n + g.to - g.from, 0) };
}
const longWrap = (o, html) => `${(o.wrap || ["", ""])[0]}${html}${(o.wrap || ["", ""])[1]}`;
const longSign = '<i class="long-sign" aria-hidden="true"></i>';

function longBody(o) {
  const s = longState(o.id), p = longPlan(o, s), id = esc(o.id), named = !!o.by;
  if (!o.rows.length) return "";
  const part = (g, i) => {
    const rows = g.all.slice(g.from, g.to), n = g.all.length, html = rows.length ? longWrap(o, rows.map((r, k) => o.row(r, g.from + k)).join("")) : "", more = n - g.to;
    const title = o.title ? o.title(g.name) : esc(g.name), side = named && o.head ? o.head(g.name, g.all) : "";
    if (p.plain || g.search) return `${named ? `<h3 class="long-name">${title}</h3>` : ""}${html}`;
    const next = Math.min(longStep(o), more), before = g.from ? `<div class="long-more"><button type="button" class="btn" data-long="${id}" data-group="${i}" data-do="before">Show the ${longCount(Math.min(longStep(o), g.from))} before</button></div>` : "";
    const after = g.open && more ? `<div class="long-more"><button type="button" class="btn" data-long="${id}" data-group="${i}" data-do="more">Show ${longCount(next)} more</button><span class="small muted">${longCount(g.to - g.from)} of ${longCount(n)} ${longNoun(o, n)} shown</span></div>` : "";
    const hidden = n - Math.min(n, o.first || 0), say = g.open ? (o.first ? "Show fewer" : `Hide the ${longNoun(o, 2)}`) : o.first ? `Show ${hidden > longStep(o) ? `${longCount(longStep(o))} more of the` : "the other"} ${longCount(hidden)} ${longNoun(o, hidden)}` : n > longStep(o) ? `Show the first ${longCount(longStep(o))} of ${longCount(n)} ${longNoun(o, n)}` : `Show the ${longCount(n)} ${longNoun(o, n)}`;
    if (!named) return `${o.first ? before + html + after : ""}${hidden ? `<button type="button" class="long-open" data-long="${id}" data-group="${i}" data-do="toggle" aria-expanded="${g.open}">${longSign}${say}</button>` : ""}${o.first ? "" : before + html + after}`;
    return `<div class="long-group"><button type="button" class="long-line" data-long="${id}" data-group="${i}" data-do="toggle" aria-expanded="${g.open}">${longSign}<span class="long-title">${title}</span>${side ? `<span class="long-side">${side}</span>` : ""}<span class="long-n">${longCount(n)}</span></button>${html ? `<div class="long-rows">${before}${html}${after}</div>` : ""}</div>`;
  };
  if (p.q && !p.found) return `<p class="small muted long-none">Nothing in this list has ${s.q.trim().includes(" ") ? "all these words" : "this word"}.</p>`;
  const cut = p.q && p.found > p.shown ? `<p class="small muted long-cut">The first ${longCount(p.shown)} of ${longCount(p.found)} are shown. One more word finds fewer.</p>` : "";
  return `${named && !p.plain && !p.q ? `<div class="long-groups">${p.groups.map(part).join("")}</div>` : p.groups.map(part).join("")}${cut}`;
}
/* beside the search box: "Show everything" with what it adds, or how many rows a search found */
function longBar(o) {
  const s = longState(o.id), p = longPlan(o, s), adds = p.total - p.shown, id = esc(o.id);
  if (p.plain) return "";
  // one group that a single click opens whole: the line under the box says so already
  if (!p.q && p.groups.length === 1 && !o.by && adds <= longStep(o)) return "";
  return p.q ? `<span class="small muted">${longCount(p.found)} ${longNoun(o, p.found)} found</span>` : adds ? `<button type="button" class="btn" data-long="${id}" data-do="all">Show everything: adds ${longCount(adds)} ${longNoun(o, adds)}</button>` : `<button type="button" class="btn" data-long="${id}" data-do="none">Close the list</button>`;
}
function longList(o) {
  LONG.spec.set(o.id, o);
  const s = longState(o.id);
  if (s.at != null) {                                                // a link to one row: open where it stands
    const goal = s.at;
    s.at = null;
    const all = longGroups(o), step = longStep(o);
    if (goal === "" && all.length && !s.open.size) longDo(o, s, "toggle", 0);
    else if (o.key) for (const [name, rows] of all) {
      const i = rows.findIndex(r => String(o.key(r)) === goal), had = s.open.get(name) || [0, o.first || 0], from = Math.floor(i / step) * step;
      if (i >= 0) s.q = "";
      if (i >= 0 && (i < had[0] || i >= had[1])) s.open.set(name, from <= had[1] ? [had[0], from + step] : [from, from + step]);
    }
  }
  if (!o.rows.length) return "";
  const plain = longPlan(o, s).plain;
  return `<section class="long${o.cls ? ` ${esc(o.cls)}` : ""}" data-list="${esc(o.id)}">${plain ? "" : `<div class="long-bar">${o.text ? `<label class="filter">${icon("search", 15)}<input type="search" data-longfind="${esc(o.id)}" value="${esc(s.q)}" placeholder="${esc(o.find || `Find a ${longNoun(o, 1)}`)}" aria-label="${esc(o.find || `Find a ${longNoun(o, 1)}`)}"></label>` : ""}<span class="long-side-bar" data-bar aria-live="polite">${longBar(o)}</span></div>`}<div class="long-body">${longBody(o)}</div></section>`;
}
/* bars (charts.js) as a list: the first few, and the rest on request, all of them on one scale */
function longBars(o) {
  const max = o.max || Math.max(1, ...o.rows.map(r => r.value)), wide = o.wide !== false;
  return longList({ few: 12, first: 6, text: r => `${r.label || ""} ${String(r.html || "").replace(/<[^>]*>/g, "")}`, wrap: [`<div class="card"><div class="bars${wide ? " wide" : ""}">`, "</div></div>"], ...o,
    row: r => bars([r], { max, wide, plain: o.plain }).replace(/^<div class="bars[^"]*">|<\/div>$/g, "") });
}
const longAt = (id, goal = "") => { longState(id).at = String(goal); };

/* draw a list again where it stands: the search box is left alone, so that typing goes on in it */
function longDraw(id, focus) {
  const o = LONG.spec.get(id), box = document.querySelector(`[data-list="${CSS.escape(id)}"]`);
  if (!o || !box) return;
  box.querySelector(".long-body").innerHTML = longBody(o);
  const bar = box.querySelector("[data-bar]");
  if (bar) bar.innerHTML = longBar(o);
  if (o.after) o.after(box);
  if (focus) { const b = box.querySelector(focus) || box.querySelector("[data-do]"); if (b) b.focus({ preventScroll: true }); }
}
/* one click on a list: what is open after it. The state alone is changed, so it can be tried without a page */
function longDo(o, s, act, group) {
  const names = longGroups(o), [name, rows] = names[group] || names[0], at = s.open.get(name);
  if (act === "toggle") { if (at) s.open.delete(name); else s.open.set(name, [0, (o.first || 0) + longStep(o)]); }
  else if (act === "more") s.open.set(name, [at ? at[0] : 0, (at ? Math.min(at[1], rows.length) : 0) + longStep(o)]);
  else if (act === "before") s.open.set(name, [Math.max(0, at[0] - longStep(o)), at[1]]);
  else if (act === "all") for (const [n, rs] of names) s.open.set(n, [0, rs.length]);
  else if (act === "none") s.open.clear();
}
if (typeof document !== "undefined") {
  document.addEventListener("click", e => {
    const b = e.target.closest("[data-long]");
    if (!b) return;
    const o = LONG.spec.get(b.dataset.long);
    if (!o) return;
    longDo(o, longState(o.id), b.dataset.do, +(b.dataset.group || 0));
    longDraw(o.id, b.dataset.group != null ? `[data-group="${b.dataset.group}"][data-do="${b.dataset.do}"]` : '[data-bar] [data-do]');
  });
  document.addEventListener("input", e => {
    const id = e.target.dataset && e.target.dataset.longfind;
    if (id == null) return;
    longState(id).q = e.target.value;
    longDraw(id);
  });
  // another page: every list starts closed again. A page that is only drawn again (a file changed) keeps what is open
  let page = "";
  const pageOf = () => location.hash.replace(/^#\/?/, "").split("/")[0];
  window.addEventListener("hashchange", () => { if (pageOf() !== page) { page = pageOf(); LONG.state.clear(); LONG.spec.clear(); } });
  page = pageOf();
}
