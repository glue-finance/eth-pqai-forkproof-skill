"""The part of `selftest.py` that tries the box "What one call does" of the page Map (app/web/map.js) and the long list
every page uses (app/web/long.js): what they count, what they write once, and what they say when a limit cut something.

Every rule is tried on two cases that look alike: one where the short answer is right, and one where the same answer
would hide something. The functions are records made here by hand, in the shape the indexer writes. The scripts are the
app's own: `node` runs them without a page. Where `node` is not installed the part is left out, with a line that says so.
"""
import json
import os
import shutil
import subprocess

from _common import SKILL

WEB = os.path.join(SKILL, "app", "web")

# what app.js and reader.js give the two scripts, as far as they use it here
BEFORE = r"""
const fs = require("fs"), vm = require("vm"), web = process.argv[2];
const code = ["origin.js", "charts.js", "long.js", "map.js"].map(n => fs.readFileSync(`${web}/${n}`, "utf8").replace(/^"use strict";$/m, "")).join("\n");
const helpers = `
let D = { index: { functions: {}, decls: {}, contracts: {} }, origins: [{ id: "code", title: "Proved by the code", says: "" }] };
const esc = s => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"), F = id => D.index.functions[String(id)], enc = encodeURIComponent, OKG = "ok";
const plural = (n, one, many) => n.toLocaleString("en-US") + " " + (n === 1 ? one : many || one + "s"), icon = () => "", st = (k, g, t) => "<st>" + esc(t) + "</st>";
const codeHref = (f, l) => "#/code/" + f + "/" + l, fnLink = id => "<a>" + esc(F(id).short) + "</a>", guardText = f => f.guard || "anyone", declName = d => (D.index.decls[String(d)] || {}).name || "?", highlightSol = s => s;
`;
const app = vm.createContext({ console });
vm.runInContext(helpers + code + "\nthis.app = { D, esc, mapWalk, mapSteps, mapShown, mapInside, mapMarks, mapSum, mapBlocks, mapHead, mapCut, mapShape, mapRow, MAPV, MAP_ROWS, longPlan, longDo, longList, longAt, longState, longBar, LONG_STEP };", app);
const A = app.app, bad = [], must = (ok, why) => { if (!ok) bad.push(why); };

/* functions by their name: {name: {calls: [[to, kind, more]], ...}}; the whole project is replaced each time */
function project(fs) {
  const id = Object.fromEntries(Object.keys(fs).map((n, i) => [n, i + 1])), out = {};
  for (const [n, f] of Object.entries(fs)) out[id[n]] = { id: id[n], name: n, short: `Shop.${n}`, key: n, file: "src/Shop.sol", kind: "function", contract: "Shop", contractKind: "contract", where: "src", mutability: "nonpayable", entry: false, mutating: true,
    facts: [], writes: [], emits: [], reverts: [], ...f, calls: (f.calls || []).map(([to, kind = "internal", more = {}], i) => ({ to: id[to], kind, line: i + 1, ...more })) };
  A.D.index = { functions: out, decls: {}, contracts: {} };
  return n => out[id[n]];
}
const names = (w, ids) => ids.map(i => w.at.get(i) ? w.at.get(i).f.name : "?").join(" ");
const said = html => html.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim();
"""

TRY = r"""
/* 1. a function is written in full once. Where nothing comes back no row says so; where one does, a second way to it, or a
      function that calls itself through another, is one line that names the first row */
{
  let at = project({ buy: { calls: [["pay"], ["log"]] }, pay: { calls: [["take"]] }, take: {}, log: {} }), w = A.mapWalk(at("buy")), s = A.mapSteps(w);
  must(s.rows.length === 4 && s.rows.every(r => r.again == null), "map: a call that runs each function once has a line that says one of them is already above");
  at = project({ buy: { calls: [["pay"], ["log"], ["pay"]] }, pay: { calls: [["take"], ["log"]] }, take: { calls: [["buy"]] }, log: {} }); w = A.mapWalk(at("buy")); s = A.mapSteps(w);
  const full = s.rows.filter(r => r.again == null).map(r => r.id), again = s.rows.filter(r => r.again != null);
  must(full.length === 4 && new Set(full).size === 4, `map: ${full.length} rows in full for 4 functions`);
  must(again.length === 2 && again.every(r => s.rows[r.again].id === r.id && r.again < r.i), "map: a function that comes back does not name the row above it where it stands in full");
  must(/already above/.test(A.mapRow(again[0], s.rows, "all")) && !/already above/.test(A.mapRow(s.rows[0], s.rows, "all")), "map: the row of a function that comes back does not say so");
  must(w.order.length === 4 && w.at.get(w.root.id).under === 4, "map: the width of the first block is not the number of functions of the call");
}
/* 2. the walk ends at a limit, and says so; a call that ends exactly there is whole, and says nothing */
{
  const chain = {}; for (let i = 0; i < 10; i++) chain[`f${i}`] = { calls: i < 9 ? [[`f${i + 1}`]] : [] };
  const at = project(chain), whole = A.mapWalk(at("f0"), undefined, 10), part = A.mapWalk(at("f0"), undefined, 5);
  must(whole.cut === 0 && whole.order.length === 10 && A.mapCut(whole) === "", "map: a call that was read to its end is said to be cut");
  must(part.cut === 1 && part.order.length === 5 && /stops at 5 functions, and 1 call past that point is not followed/.test(said(A.mapCut(part))), "map: the walk stopped at its limit and the box does not say it");
}
/* 3. "only reads" is said for a proof and for nothing else: not for no answer, an answer that was not reached, or a word that looks like yes */
{
  const at = project({ quote: { entry: true } }), f = at("quote"), w = A.mapWalk(f), head = p => { f.onlyReads = p; return said(A.mapHead(f, w)); };
  must(/(^| )only reads/.test(head({ from: "code", decided: true, says: "nothing one call can run writes", lines: [] })), "map: a function proved to only read is not said to");
  for (const [what, p] of [["with no answer", undefined], ["whose reader stopped", { decided: false, stuck: { says: "an address the caller chose" } }], ["with the word true", { decided: "true" }], ["with a sentence and no decision", { from: "code", says: "it only reads" }]]) {
    const t = head(p).replace(/not proved to only read/g, "").replace(/it only reads/g, "");
    must(!/only reads/.test(t) && /changes state/.test(t), `map: a function ${what} is said to only read`);
  }
}
/* 4. the contract calls itself again with the call it was given: from the callback alone it can be any entry point; from an
      entry point that is already in the call it is that one, and no other */
{
  const fs = { enter: { entry: true, calls: [["unlock", "external"]] }, leave: { entry: true, calls: [["unlock", "external"], ["burn"]] }, burn: {}, unlock: { contractKind: "interface", where: "lib" }, callback: { entry: true, calls: [["enter", "runtime", { back: true }], ["leave", "runtime", { back: true }]] } };
  fs.enter.calls.push(["callback", "runtime"]); fs.leave.calls.push(["callback", "runtime"]);
  const at = project(fs), one = A.mapWalk(at("enter")), all = A.mapWalk(at("callback"));
  must(!one.order.some(i => /leave|burn/.test(one.at.get(i).f.name)) && one.hands.length === 0, `map: a call of one entry point is said to run another one: ${names(one, one.order)}`);
  must(names(all, all.hands) === "enter leave" && all.order.some(i => all.at.get(i).f.name === "burn"), "map: a callback called alone does not show the entry points it can go back to");
}
/* 5. a fallback names the function a call reaches: it hands on to each of them; a function that calls the fallback's helper does not */
{
  const at = project({ "": { kind: "fallback", entry: true, calls: [["a", "runtime", { route: true }], ["b", "runtime", { route: true }]] }, a: { calls: [["c"]] }, b: {}, c: {}, ask: { entry: true, calls: [["a"]] } }), w = A.mapWalk(at("")), x = A.mapWalk(at("ask"));
  must(names(w, w.hands) === "a b" && w.order.length === 4 && x.hands.length === 0 && names(x, x.order) === "ask a c", "map: the functions a fallback hands a call to are not the ones its code names");
}
/* 6. what a function does itself: a call to another contract of the project does not leave it, the same line with an address the project does not know does */
{
  const at = project({ own: { facts: [{ k: "lowcall", ours: true, to: "x" }] }, far: { facts: [{ k: "lowcall", ours: false, to: "x" }] }, pay: { facts: [{ k: "valuecall", ours: false, to: "x" }] }, top: { calls: [["own"], ["far"], ["pay"]] } }), w = A.mapWalk(at("top")), m = n => A.mapMarks(w.at.get(at(n).id));
  must(!m("own").out && m("far").out && m("pay").out && m("pay").value && !m("top").out && !m("far").value, "map: the mark of a call that leaves the project stands on the wrong function");
}
/* 7. the picture holds what the list holds, at every width: a block too thin to draw is counted in the one that stands for it.
      And opening one line of the list never adds more rows than the limit, and says how many are left */
{
  const fs = { top: { calls: [] } }; for (let i = 0; i < 450; i++) { fs.top.calls.push([`g${i}`]); fs[`g${i}`] = {}; }
  const at = project(fs), w = A.mapWalk(at("top"));
  for (const width of [120, 900, 4000]) { const b = A.mapBlocks(w, width).blocks; must(b.reduce((n, x) => n + (x.rest ? x.span : 1), 0) === 451, `map: at ${width} pixels the chart loses a function`); }
  const { rows } = A.mapSteps(w), shown = A.mapShown(rows, new Map([[0, A.MAP_ROWS]])), more = shown.filter(r => r.more != null);
  must(shown.length === 202 && more.length === 1 && more[0].left === 250 && /200 more of 250 steps/.test(said(A.mapRow(more[0], rows))), "map: a step with 450 steps under it opens more than 200 rows, or does not say how many are left");
  must(A.mapShown(rows, new Map([[0, 450]])).length === 451 && A.mapShown(rows, new Map()).length === 1, "map: opening every step shows other rows than the list has");
}
/* 8. the long list of every page: closed at the start when it is long and shown as it is when it is short; one click adds at
      most 200 rows; "Show everything" adds exactly what it says */
{
  const o = (n, more = {}) => ({ id: "rows", rows: Array.from({ length: n }, (_, i) => i), row: i => `<tr>${i}</tr>`, text: i => `row ${i}`, key: i => i, ...more }), fresh = () => ({ q: "", open: new Map() });
  const shown = (l, s) => A.longPlan(l, s).shown, told = l => +(said(A.longBar(l)).match(/adds ([\d,]+)/) || [0, "0"])[1].replace(/,/g, "");
  must(A.longPlan(o(12), fresh()).plain && !A.longPlan(o(13), fresh()).plain && shown(o(12), fresh()) === 12 && shown(o(13), fresh()) === 0, "long list: 12 rows are not shown as they are, or 13 are");
  for (const l of [o(1000), o(1000, { first: 10 }), o(1000, { step: 25 }), o(1000, { by: i => (i < 900 ? "a" : "b") })]) {
    const s = A.longState(l.id); s.open.clear(); s.q = "";
    let was = shown(l, s);
    must(was === (l.first || 0) && told(l) === 1000 - was, "long list: it is not closed at the start, or says another number than it hides");
    for (const act of ["toggle", "more", "more"]) { A.longDo(l, s, act, 0); const now = shown(l, s); must(now > was && now - was <= Math.min(200, l.step || 200), `long list: one click added ${now - was} rows`); was = now; }
    const adds = told(l); A.longDo(l, s, "all"); must(shown(l, s) - was === adds && shown(l, s) === 1000, "long list: Show everything adds another number of rows than it says"); s.open.clear();
  }
  const l = o(1000), s = A.longState("rows"), html = () => said(A.longList(l));
  s.q = "row"; must(/first 200 of 1,000 are shown/.test(html()), "long list: a search that found more than it shows does not say so");
  s.q = "row 555"; must(A.longPlan(l, s).found === 1 && !/are shown/.test(html()), "long list: a search that shows all it found says it was cut");
  s.q = "nowhere"; must(/Nothing in this list/.test(html()), "long list: a search that found nothing says nothing"); s.q = "";
  A.longAt("rows", 555); must(A.longList(l).includes("<tr>555</tr>") && shown(l, s) === 200, "long list: a link to row 555 does not open the 200 rows it stands in"); s.open.clear();
  A.longAt("rows", "no such row"); A.longList(l); must(shown(l, s) === 0, "long list: a link to no row opens the list");
}
console.log(JSON.stringify(bad));
"""


def run(bad):
    """19. The box "What one call does", and the list that opens on request."""
    node = shutil.which("node")
    if not node:
        print("skip  the picture of one call and the long lists were not tried: node is not installed. The app does not need it")
        return
    p = subprocess.run([node, "-", WEB], input=BEFORE + TRY, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, encoding="utf-8")
    try:
        found = json.loads(p.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        bad.append("app/web/map.js and long.js could not be tried without a page: " + next((l for l in p.stderr.splitlines() if "Error" in l), "no answer")[:300])
        return
    bad.extend(found)
    if not found:
        print("ok    the map writes each function once, says what a limit cut and what is not proved; a long list opens at most 200 rows a click")
