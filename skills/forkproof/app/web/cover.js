/* The cover's picture and the expiry date. Both are drawn from what the server read of the project shown: a ring is full
   when its point is reached, and nothing in either picture is decoration that could be taken for a result.
   Loaded before app.js. */
"use strict";

const gateName = k => (k === "Today" ? "today" : k);
/* the gas grade in a few words: whose cost it is, and one share or the span between its cheapest and its dearest reading */
const gasSubject = q => (q.basis === "mixes" ? "A call, as people use the app," : "The middle function");
const gasShare = q => (q.low === undefined || q.low === q.high ? `${q.share}%` : `${q.low}% to ${q.high}%`);
/* the points of the cover, for the project `d`: the share of its ring, what it says in one or two words, and the page behind it */
function coverPoints(d) {
  const h = d.roadmap.horizon, c = d.checks.summary, p = d.plan.summary, cr = d.crops, g = d.gas;
  const out = [{ key: "crops", name: "CROPS", say: `${cr.level} of ${cr.of}`, share: cr.level / cr.of, href: "#/crops", tip: `CROPS level ${cr.level} of ${cr.of}. ${cr.line}` }];
  if (h) {
    const reached = h.gates.filter(x => x.reached).length;
    out.push({ key: "forks", name: "Fork security", say: h.ready ? "ready" : h.until && answersWritten(d) ? `until ${h.expiry}` : "no date yet", share: reached / h.gates.length, href: "#/forks",
      tip: h.ready ? "Every change of Ethereum in the registry has an answer in this project" : `${reached} of ${h.gates.length} stretches of Ethereum's road have every change answered. The first that does not: ${h.expiry}` });
  }
  if (g) {
    const q = g.quality, all = g.functions.filter(f => f.mutating && f.open && gasAt(f, "amsterdam", d.gas)), swap = gasMarks("amsterdam", g).find(m => m.id === "swap"), under = all.filter(f => gasAt(f, "amsterdam", g).paid <= swap.paid).length;
    const some = gasMeasured(g).length;                    // measured, and no grade: every measured call is done once
    out.push({ key: "gas", name: "Gas", say: q ? q.title.toLowerCase() : some ? "no grade" : "not measured", share: q && all.length ? under / all.length : 0, href: "#/gas",
      tip: q ? `${gasSubject(q)} costs ${gasShare(q)} of a Uniswap swap. ${under} of the ${all.length} calls anyone may send cost no more than one`
        : some ? "The calls that are measured are each done once, so they say nothing of what using the app costs: no grade is given" : "No gas figure has been measured yet" });
  }
  const openHits = waitingOf(d.checks), marked = new Set(d.checks.hits.filter(isOpen).map(x => x.rule)).size;
  out.push({ key: "checks", name: "Audit checks", say: openHits.length ? `${openHits.length} open` : "none open", share: c.rulesRun ? (c.rulesRun - marked) / c.rulesRun : 0, href: "#/checks",
    tip: `${c.rulesRun - marked} of ${c.rulesRun} rules have nothing left to answer` });
  const done = p.held + p.read;
  out.push({ key: "tests", name: "Tests", say: `${d.index.tests.length}`, share: p.items ? p.held / p.items : 0, href: "#/tests", tip: `${plural(d.index.tests.length, "test")}. ${p.held} of ${p.items} lines of the test plan are held by one, ${done - p.held} more to read` });
  return out;
}

/* rings around Ethereum's mark, each three quarters of a circle; its name stands where it begins */
function coverRings(d, small) {
  const pts = coverPoints(d), X = 356, Y = 150, R0 = 134, STEP = 18.5;
  const dot = (r, share) => { const a = (-90 + 270 * share) * Math.PI / 180; return `cx="${(X + r * Math.cos(a)).toFixed(1)}" cy="${(Y + r * Math.sin(a)).toFixed(1)}"`; };
  return `<svg class="rings${small ? " small" : ""}" viewBox="0 0 500 300" role="group" aria-label="The most important points of ${esc(d.index.project.name)}">
    <defs><radialGradient id="halo"><stop stop-color="#5c82ff" stop-opacity=".5"/><stop offset=".55" stop-color="#ff5fdc" stop-opacity=".13"/><stop offset="1" stop-color="#ff5fdc" stop-opacity="0"/></radialGradient></defs>
    <circle cx="${X}" cy="${Y}" r="150" fill="url(#halo)"/>
    <g class="ticks" aria-hidden="true">${Array.from({ length: 55 }, (_, i) => `<path d="M${X} ${Y - 147}v${i % 9 ? -3 : -6}" transform="rotate(${i * 5} ${X} ${Y})"/>`).join("")}</g>
    ${pts.map((p, i) => { const r = R0 - i * STEP, s = Math.max(0, Math.min(1, p.share)); return `<a class="ring ${p.key}" href="${p.href}" aria-label="${esc(`${p.name}: ${p.say}. ${p.tip}`)}"${tipOf(p.tip)}>
      <circle class="hit" cx="${X}" cy="${Y}" r="${r}" pathLength="100" stroke-dasharray="75 100"/><circle class="back" cx="${X}" cy="${Y}" r="${r}" pathLength="100" stroke-dasharray="75 100"/>
      ${s ? `<circle class="part" cx="${X}" cy="${Y}" r="${r}" pathLength="100" stroke-dasharray="${(75 * s).toFixed(2)} 100"/><circle class="tipdot" ${dot(r, s)} r="4.2"/>` : ""}
      <rect class="hit" x="0" y="${Y - r - 9}" width="${X - 6}" height="18"/><text x="${X - 11}" y="${Y - r + 4.5}"><tspan class="n">${esc(p.name)}</tspan><tspan dx="7">${esc(String(p.say).slice(0, 26))}</tspan></text></a>`; }).join("")}
    <image href="mark.svg" x="${X - 25}" y="${Y - 45}" width="50" height="90"/>
  </svg>`;
}

/* ── the expiry date: up to which upgrade every change that touches this code has an answer ── */
const DATED = { set: "", open: "", drawn: "as Ethereum's roadmap draws it" };
const answersWritten = d => (d.roadmap.horizon.told === undefined ? d.roadmap.ties.exists : d.roadmap.horizon.told || d.roadmap.ties.exists);      // in the ties file, or by a registry of the project's own
/* what is left at one upgrade: a change by its name, a point of the project's own document by its title and every EIP it names */
function namesLeft(d, gate) {
  const say = x => { const r = d.roadmap.rows[x.row], eips = [...new Set((x.rows || []).map(i => (d.roadmap.rows[i] || {}).eip).filter(Boolean))];
    return x.title != null ? `${x.title}${eips.length ? ` (${eips.map(e => `EIP-${e}`).join(", ")})` : ""}` : r ? `${r.title.replace(/\s*\(.*$/, "")}${r.eip ? ` (EIP-${r.eip})` : ""}` : ""; };
  const list = xs => { const names = xs.map(say).filter(Boolean); return names.slice(0, 2).join(", ") + (names.length > 2 ? ` and ${names.length - 2} more` : ""); };
  const points = gate.open.filter(x => x.title != null), changes = [...gate.broken, ...gate.open.filter(x => x.title == null)];
  return { points: points.length ? list(points) : "", changes: changes.length ? list(changes) : "", all: list([...changes, ...points]) };
}
/* the points of that document that set no date, and still have to be read */
function besideDate(d) {
  const h = d.roadmap.horizon, name = i => (d.roadmap.points[i] || {}).title || "", list = ids => ids.slice(0, 2).map(name).join("; ") + (ids.length > 2 ? `; and ${ids.length - 2} more` : "");
  return ((h.deploy || []).length ? ` Before the deploy, ${plural(h.deploy.length, "point is", "points are")} still to check: ${list(h.deploy)}.` : "")
    + ((h.unstated || []).length ? ` ${plural(h.unstated.length, "point has", "points have")} no state written${h.unstated.some(i => (d.roadmap.points[i] || {}).unread) ? " that can be read" : ""}, so nobody can tell whether ${h.unstated.length === 1 ? "it is" : "they are"} settled: ${list(h.unstated)}.` : "");
}
function expiryWords(d) {
  const h = d.roadmap.horizon, at = h.gates.find(g => g.key === h.expiry), last = h.gates[h.gates.length - 1];
  if (h.ready) return { state: "ready", over: "Fork security", big: "Ready for ossification", say: `Every change of Ethereum on the registry that touches this code has an answer, up to the day its base layer stops changing (${last.when}). There is no expiry date.${besideDate(d)}` };
  const left = namesLeft(d, at), names = left.all;
  if (!answersWritten(d)) return { state: "unknown", over: "Expiry date", big: "No date yet", say: `Nobody has written yet what this code answers to Ethereum's changes. ${plural(h.open - (h.openPoints || 0), "change")} of the registry ${h.open - (h.openPoints || 0) === 1 ? "touches" : "touch"} it. Answer them, one by one or a group at a time, and the date appears here.${besideDate(d)}` };
  if (!h.until) return { state: at.broken.length ? "breaks" : "unknown", over: "Expiry date", big: at.broken.length ? "Broken today" : "No date yet", say: at.broken.length ? `A change that is live on Ethereum now breaks this code: ${names}.` : `The date appears once every change that is live on Ethereum now has an answer that holds. Still open: ${names}${at.open.length === 1 && !left.points ? `, because ${at.open[0].why}` : ""}.${besideDate(d)}` };
  return { state: at.broken.length ? "breaks" : "dated", over: "Expiry date", big: `Secure until ${h.expiry}`, when: at.when + (DATED[at.dated] ? `, ${DATED[at.dated]}` : ""),
    say: `Every change planned before ${h.expiry} that touches this code has an answer that holds. ${at.broken.length ? `${h.expiry} is the first upgrade that breaks it: ${names}.` : left.points ? `${h.expiry} is the first upgrade with something left open.${left.changes ? ` Changes with no answer that holds: ${left.changes}.` : ""} Written down by the project as still to check: ${left.points}.` : `${h.expiry} is the first upgrade with one that has none: ${names}.`}${besideDate(d)}` };
}
function road(d) {
  const h = d.roadmap.horizon, n = h.gates.length, far = h.gates.filter(g => g.reached).length;
  return `<ol class="road" style="--n:${n};--far:${h.ready ? n - 1 : Math.max(0, far - .5)}">${h.gates.map((g, i) => {
    const end = !h.ready && g.key === h.expiry && answersWritten(d), last = i === n - 1, left = g.open.length + (g.also || []).length + g.broken.length;
    const say = `${g.key}, ${g.when}: ${g.touch ? `${plural(g.touch, "change")} ${g.touch === 1 ? "touches" : "touch"} this code, ${g.answered} answered` : "nothing touches this code"}${g.broken.length ? `, ${g.broken.length} breaks it` : ""}${(g.also || []).length ? `; ${plural(g.also.length, "point")} still to check, counted at an earlier upgrade, ${g.also.length === 1 ? "names" : "name"} a change of this one too` : ""}`;
    return `<li class="${g.reached ? "reached" : ""}${end ? " end" : ""}${last ? " last" : ""} ${g.state}"${tipOf(say)}><a href="${last || i === 0 ? "#/forks" : `#/forks/f/${enc(g.forks[0])}`}" aria-label="${esc(say)}">
      ${end ? `<em>${icon("flag", 13)}${h.until ? "expiry date" : "first one open"}</em>` : ""}<i aria-hidden="true">${last ? '<img src="mark.svg" alt="">' : g.reached || g.state === "holds" ? OKG : g.state === "breaks" ? "!" : left}</i><b>${esc(g.key)}</b><small>${esc(g.when.replace(/, as the roadmap.*$/, ""))}</small></a></li>`; }).join("")}</ol>`;
}
function expiryBox(d, where) {
  const h = d.roadmap.horizon;
  if (!h) return "";
  const w = expiryWords(d);
  return `<section class="card expiry ${w.state}" aria-label="Fork security">
    <div class="expiry-say"><div class="overline">${esc(w.over)}</div><h2>${icon(w.state === "ready" || w.state === "dated" ? "shield" : "alert", 30)}${esc(w.big)}</h2>
      ${w.when ? `<div class="expiry-when">${esc(w.when)}</div>` : ""}<p>${esc(w.say)}</p>${where === "forks" ? "" : `<a class="btn" href="#/forks">${h.ready ? "See every answer" : d.of ? "See the changes" : "See what is open"}</a>`}</div>
    ${road(d)}
    <p class="expiry-fine">It counts the answers this project gives to Ethereum's changes. It does not say that the code has no bug.</p></section>`;
}
