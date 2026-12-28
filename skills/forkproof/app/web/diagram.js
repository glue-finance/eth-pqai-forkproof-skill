/* One call drawn from top to bottom: a lane for the caller, one for each contract, and one for each contract outside the
   project; an arrow for each call in the order of the code, a bracket for a function that runs inside the same contract, and
   a box for the state it writes there. It follows three levels of calls and stops at a number of steps, and says so. */
"use strict";

const SEQ = { deep: 3, most: 64, lane: 158, row: 27 };
function seqOf(root) {
  const lanes = [{ id: "@", name: root.where === "src" ? (root.entry ? (guardText(root).startsWith("anyone") ? "Anyone" : guardText(root)) : "The contract") : "The test engine", cls: "who" }], at = new Map([["@", 0]]), out = [], cut = { depth: false, count: false };
  const lane = (id, name, cls) => { if (!at.has(id)) { at.set(id, lanes.length); lanes.push({ id, name, cls }); } return at.get(id); };
  const homeOf = f => lane(f.contract, (D.index.contracts[f.contract] || {}).short || f.contract || f.file.split("/").pop(), f.where === "src" ? "own" : "test");
  const add = x => { if (out.length >= SEQ.most) { cut.count = true; return false; } out.push(x); return true; };
  const walk = (f, here, depth, path) => {
    const list = [];
    for (const c of f.calls) { const t = F(c.to); if (t && !path.has(c.to)) list.push([c.line, c.kind === "modifier" ? 0 : 2, () => {
      const real = t.contractKind === "interface" && t.implementedBy && t.implementedBy.length === 1 ? F(t.implementedBy[0]) || t : t;
      const inside = c.kind === "internal" || c.kind === "modifier" || (t.contract === f.contract && c.kind !== "external");
      const away = t.contractKind === "interface" && real === t;
      const to = inside ? here : away ? lane("out:" + t.contract, (D.index.contracts[t.contract] || {}).short || t.contract, "out") : homeOf(real);
      if (!add({ from: here, to, depth, kind: c.kind === "modifier" ? "check" : away ? "out" : "call", text: `${inside && t.contract !== f.contract ? t.short : t.name || t.kind}${inside ? "" : "()"}`, href: `#/fn/${real.id}`, tip: `${c.line ? `Line ${c.line}` : c.seen ? "Seen in a run" : "Written by hand"}: ${f.short} ${c.kind === "modifier" ? "passes through" : "calls"} ${real.short}` })) return;
      if (away || real.where === "lib") return;
      if (depth + 1 > SEQ.deep) { if (real.calls.length || real.writes.length) cut.depth = true; return; }
      walk(real, to, depth + 1, new Set([...path, c.to]));
    }]); }
    for (const x of f.facts) if (["lowcall", "valuecall", "delegatecall"].includes(x.k)) list.push([x.line, 3, () => add({ from: here, to: lane("out:" + (x.to || "an address"), x.to || "an address", "out"), depth, kind: "out", text: x.k === "valuecall" ? "the native coin" : `low-level ${x.op || "call"}`, href: codeHref(f.file, x.line), tip: `Line ${x.line}: a low-level call` })]);
    const writes = grouped(f.writes, w => w.line).map(([l, ws]) => [l, ws.map(w => w.field)]);
    for (const [l, ws] of writes) list.push([l, 4, () => { const last = out[out.length - 1]; if (last && last.kind === "write" && last.from === here && last.fn === f.id) { last.fields = [...new Set([...last.fields, ...ws])]; last.text = `writes ${last.fields.join(", ")}`; last.tip = last.text; return; } add({ from: here, to: here, depth, kind: "write", fields: ws, fn: f.id, text: `writes ${ws.join(", ")}`, href: codeHref(f.file, l), tip: `Line ${l}: writes ${ws.join(", ")}` }); }]);
    list.sort((a, b) => a[0] - b[0] || a[1] - b[1]).forEach(x => x[2]());
  };
  const home = homeOf(root);
  add({ from: 0, to: home, depth: 0, kind: "in", text: `${root.name || root.kind}(${root.params.map(p => p[1] || p[0]).join(", ")})`, href: `#/fn/${root.id}`, tip: signature(root) });
  walk(root, home, 1, new Set([root.id]));
  return { lanes, out, cut };
}
function seqDiagram(root) {
  const { lanes, out, cut } = seqOf(root), W = SEQ.lane, H = SEQ.row, top = 46, height = top + out.length * H + 20, x = i => i * W + W / 2, short = (s, n) => (s.length > n ? s.slice(0, n - 1) + "\u2026" : s);
  let wide = lanes.length * W;                                    // a step that stays in its contract may write past its lane
  const body = out.map((s, i) => {
    const y = top + i * H + H * .72, right = s.to > s.from, dent = Math.min(s.depth, 4) * 5, a = x(s.from) + (s.from === s.to ? dent : 0);
    const t = `<title>${esc(s.tip)}</title>`;
    if (s.from === s.to) wide = Math.max(wide, a + 26 + 7 * short(s.text, 44).length);
    if (s.kind === "write") return `<a href="${esc(s.href)}" class="s-write">${t}<rect x="${a + 6}" y="${y - 14}" width="${14 + 7 * short(s.text, 44).length}" height="19" rx="5"/><text x="${a + 13}" y="${y - 1}">${esc(short(s.text, 44))}</text></a>`;
    if (s.from === s.to) return `<a href="${esc(s.href)}" class="s-${s.kind}">${t}<path d="M${a} ${y - 12}h13v11h-10" /><path class="head" d="M${a + 8} ${y - 4.5}l-5 3.5 5 3.5"/><text x="${a + 19}" y="${y - 3}">${esc(short(s.text, 44))}</text></a>`;
    const b = x(s.to), mid = (x(s.from) + b) / 2, span = Math.abs(s.to - s.from) * W;
    return `<a href="${esc(s.href)}" class="s-${s.kind}">${t}<path d="M${x(s.from)} ${y}H${b + (right ? -2 : 2)}"/><path class="head" d="M${b + (right ? -8 : 8)} ${y - 4}L${b + (right ? -1 : 1)} ${y}L${b + (right ? -8 : 8)} ${y + 4}"/><text class="mid" x="${mid}" y="${y - 5}">${esc(short(s.text, Math.floor(span / 7)))}</text></a>`;
  }).join("");
  return `<div class="scroll"><svg class="seq" width="${wide}" height="${height}" viewBox="0 0 ${wide} ${height}" role="img" aria-label="One call of ${esc(root.short)}, ${out.length} steps from top to bottom. The tab Calls holds the same as lists.">
    ${lanes.map((l, i) => `<g class="lane ${l.cls}"><path d="M${x(i)} 34V${height}"/><rect x="${x(i) - W / 2 + 7}" y="6" width="${W - 14}" height="27" rx="7"/><text x="${x(i)}" y="24"><title>${esc(l.name)}</title>${esc(short(l.name, 20))}</text></g>`).join("")}${body}</svg></div>
    <div class="legend seq-key"><span><i class="own"></i>a contract of the project</span><span><i class="out"></i>outside the project</span><span><i class="write"></i>state it writes</span></div>
    ${cut.count || cut.depth ? `<p class="small muted">${cut.count ? `The drawing stops after ${SEQ.most} steps: the call has more.` : `The drawing follows ${SEQ.deep} functions deep: some of them run more.`} The tab Calls names every function it can run.</p>` : ""}`;
}
const drawPane = f => `<p class="small muted">One call of it, from top to bottom, in the order of its lines. A condition may skip a step, and two calls of one line may run the other way round. ${f.entry && f.where === "src" && f.mutating ? `<a href="#/map/${f.id}">The same on the page Map, with every step</a>` : ""}</p>${seqDiagram(f)}`;
