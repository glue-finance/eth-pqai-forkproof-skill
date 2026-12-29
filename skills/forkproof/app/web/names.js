/* What a name opens. The maps of the project shown are made once: a function, a contract, a test, a declared name, a
   guarantee, a reason or a finding, each by the way a document writes it. The documents, the reasons, the marks and the
   search all read them. Loaded before the pages. */
"use strict";

const BOOKS = new WeakMap();
function book() {
  let b = BOOKS.get(D);
  if (b) return b;
  const ix = D.index, fns = Object.values(ix.functions), src = fns.filter(f => f.where === "src");
  b = { short: new Map(), bare: new Map(), tests: new Map(), byFn: new Map(), contracts: new Map(), decls: new Map(), ids: new Map(), folders: new Map(), suites: new Map(), files: new Map(), keyOf: new Map(), byKey: new Map(), implemented: [] };
  const better = (map, k, f) => { const had = map.get(k); if (!had || (had.contractKind === "interface" && f.contractKind !== "interface")) map.set(k, f); };
  for (const f of src) if (f.name) better(b.short, f.short, f);
  const homes = new Map();
  for (const f of src) if (f.name && f.contractKind !== "interface") (homes.get(f.name) || homes.set(f.name, new Set()).get(f.name)).add(f.contract);
  for (const f of src) if (f.name && f.name.length > 3 && homes.get(f.name)?.size === 1) better(b.bare, f.name, f);
  for (const t of ix.tests) {
    if (t.id && !b.tests.has(t.id)) b.tests.set(t.id, t);
    if (!b.tests.has(t.name)) b.tests.set(t.name, t);
    b.byFn.set(t.fn, t);
    const s = suiteKey(t), dir = t.file.split("/").slice(0, -1).join("/") || ".";
    (b.suites.get(s) || b.suites.set(s, []).get(s)).push(t);
    (b.folders.get(dir) || b.folders.set(dir, []).get(dir)).push(t);
  }
  for (const c of Object.values(ix.contracts)) if (c.where !== "lib") { const had = b.contracts.get(c.short); if (!had || (had.where !== "src" && c.where === "src")) b.contracts.set(c.short, c); }
  const seen = new Map();
  for (const [id, d] of Object.entries(ix.decls)) if (ix.files[d.file] && ix.files[d.file].where === "src" && !["function", "modifier", "contract", "field"].includes(d.kind)) (seen.get(d.name) || seen.set(d.name, []).get(d.name)).push({ ...d, id: +id });
  for (const [n, ds] of seen) if (ds.length === 1) b.decls.set(n, ds[0]);
  const dc = D.docs;
  for (const w of dc.why || []) b.ids.set(w.id, [`#/why/${w.id}`, w.title]);
  for (const g of dc.guarantees || []) b.ids.set(g.id, [`#/docs/${enc(g.id)}`, g.promise]);
  for (const i of dc.invariants || []) if (!b.ids.has(i.id)) b.ids.set(i.id, [`#/docs/${enc(i.id)}`, i.text]);
  for (const f of [...dc.findings.open, ...dc.findings.closed]) b.ids.set(f.id, [`#/docs/${enc(f.id)}`, f.title || f.state]);
  // the marks of the reader are kept by name: two contracts of one name keep their files apart
  const twice = new Map();
  for (const f of fns) if (f.where !== "lib") twice.set(f.key, (twice.get(f.key) || 0) + 1);
  for (const f of fns) if (f.where !== "lib") { const k = `fn:${twice.get(f.key) === 1 ? f.key : `${f.key} @ ${f.file}`}`; b.keyOf.set(f.id, k); b.byKey.set(k, f); }
  b.implemented = src.filter(f => f.implemented !== false && f.contractKind !== "interface" && f.hash);
  for (const f of fns) (b.files.get(f.file) || b.files.set(f.file, []).get(f.file)).push(f);
  BOOKS.set(D, b);
  return b;
}
const suiteKey = t => `${t.file}|${t.suite}`;
const suiteHref = t => `#/tests/s/${enc(suiteKey(t))}`;
const testHref = t => `#/fn/${t.fn}`;
/* what a contract says of itself, without the lines that are settings for the test engine */
const aboutOf = c => ((c && c.natspec && c.natspec.notice) || "").split("\n").filter(l => !/^\s*forge-config:/.test(l)).join("\n").replace(/forge-config:\s*\S+\s*=\s*\S+/g, "").trim();
/* the text of a test's notice, without the id it begins with */
const saidOf = t => (t.notice || "").replace(/^[A-Z]+[A-Za-z]*-?\d+[a-z]?\s*(\([^)]*\))?\s*[:.\u2014-]\s*/, "");

/* the address a name of the code opens, with what it is; null when the project has no such name */
function opens(code) {
  const b = book(), ix = D.index, whole = code.trim(), base = whole.replace(/\(.*$/s, "").trim();
  if (b.ids.has(whole)) return b.ids.get(whole);
  const t = b.tests.get(whole);
  if (t) return [testHref(t), t.notice || t.name];
  const told = scriptBook().titled.get(whole);
  if (told) return [scriptedHref(told.file), `a test in ${told.lang}, ${told.file}:${told.line}`];
  if (/^[\w.$]+$/.test(base)) {
    const exact = whole !== base && b.byKey.get(`fn:${whole.replace(/\s+/g, "")}`), f = exact || b.short.get(base);
    if (f) return [`#/fn/${f.id}`, f.natspec.notice || f.key];
  }
  const at = /^([\w./-]+\.sol)(?::(\d+))?$/.exec(whole);
  if (at) {
    const path = ix.files[at[1]] ? at[1] : Object.keys(ix.files).filter(p => p.endsWith("/" + at[1]))[0];
    if (path) return [codeHref(path, +at[2] || 1), path];
  }
  if (/\.md$/i.test(whole)) {
    const doc = (D.docs.docs || []).find(d => d.path === whole) || (D.docs.docs || []).filter(d => d.path.endsWith("/" + whole)).sort((a, x) => a.path.length - x.path.length)[0];
    if (doc) return [`#/doc/${enc(doc.path)}`, doc.title];
  }
  if (/^[\w./-]+\/$/.test(whole) && b.folders.has(whole.slice(0, -1))) return [`#/tests/f/${enc(whole.slice(0, -1))}`, whole];
  const c = b.contracts.get(base);
  if (c && whole === base) return [codeHref(c.file, c.line), (c.natspec && c.natspec.notice) || `${c.kind} ${c.name}`];
  const own = b.decls.get(base.split(".").pop());
  if (own && (base.indexOf(".") < 0 || base.split(".")[0] === own.contract)) return [codeHref(own.file, own.line), `${own.kind} of ${own.contract || own.file}`];
  const lone = /^_?[a-z]\w*$/.test(base) && b.bare.get(base);
  return lone ? [`#/fn/${lone.id}`, lone.natspec.notice || lone.key] : null;
}
/* a code span of a document: the same text, as a link when it names something */
const nameLink = code => { const to = opens(code); return to ? `<a href="${esc(to[0])}"${tipOf(to[1])}><code>${esc(code)}</code></a>` : null; };
/* an id or a `Contract.function` a document writes without a code span */
const wordLink = word => { const b = book(), to = b.ids.get(word) || (b.tests.has(word) && /\d/.test(word) ? opens(word) : /\./.test(word) && b.short.has(word) ? opens(word) : null); return to ? `<a href="${esc(to[0])}"${tipOf(to[1])}>${esc(word)}</a>` : null; };
const LINKED = { code: nameLink, word: wordLink };
/* one line of a document as HTML, without the paragraph around it */
const lineOf = text => renderMarkdown(text, LINKED).replace(/^<p>|<\/p>$/g, "");
/* the place of an id in the project's documents: a link to the exact line */
function placeOf(id) {
  const at = D.passages && D.passages.places[id];
  return at ? `<a class="small muted" href="#/doc/${enc(at[0])}/${at[1]}">${esc(at[0])}:${at[1]}</a>` : "";
}
const docName = key => ((D.docs.names || {})[key]) || { security: "audit/SECURITY.md", why: "audit/WHY.md", findings: "audit/FINDINGS.md", forkExposure: "audit/FORK-EXPOSURE.md" }[key];
