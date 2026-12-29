/* While the app reads the project: the page that shows the steps of a first reading, the sign in the header while a
   change is read, and the line that says a review is the one from before. The server reads in the background and says
   how far it is (server/progress.py, asked at /api/progress and with every /api/stamp). Loaded before app.js. */
"use strict";

const clock = s => { s = Math.max(0, Math.round(s)); return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s`; };
const count = n => Number(n).toLocaleString("en-US");
const dayTime = at => new Date(at * 1000).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const WHY_READING = {
  first: "The compiler reads every contract and every test in one run, then each function is walked and each test is followed to the code it reaches. On a large project that is a minute or more. What is read is kept on this computer, so the next time the app opens at once.",
  again: "The files changed since the app showed this project last, so it is read again.",
  change: "A file changed, so the project is read again.",
};
const STEP_SIGN = { done: "\u2713", skipped: "\u2013", next: "", now: "" };

/* one step: its sign, what it is, what it reads now, how far it is, its seconds */
function readingStep(s) {
  const part = s.state === "now" ? (s.of ? s.done / s.of : s.expected ? Math.min(.95, s.seconds / s.expected) : null) : null;
  const said = [s.detail, s.of && s.state === "now" ? `${count(s.done)} of ${count(s.of)}` : ""].filter(Boolean).join(" \u00b7 ");
  const time = s.state === "done" || s.state === "now" ? clock(s.seconds) : s.state === "next" && s.expected ? `about ${clock(s.expected)}` : "";
  return `<li class="${s.state}"><span class="sign" aria-hidden="true">${STEP_SIGN[s.state]}</span><div><b>${esc(s.title)}</b>${said ? `<small>${esc(said)}</small>` : ""}
    ${s.state === "now" ? `<span class="mini${part == null ? " open" : ""}"><i style="width:${part == null ? 34 : Math.max(3, 100 * part)}%"></i></span>` : ""}</div><time>${time}</time></li>`;
}
function readingPage(r, name) {
  const share = r.share == null ? null : Math.round(100 * r.share), left = r.last && r.share != null ? Math.max(0, r.last * (1 - r.share)) : null;
  return `<div class="loader" role="status" aria-live="polite" aria-label="Reading the project">
    <div class="loader-top"><div class="orbit" aria-hidden="true"><img src="mark.svg" alt="" width="40" height="72"><i></i><i></i><i></i></div>
      <div><div class="overline">${r.why === "first" ? "First reading" : "Reading it again"}</div><h1>${esc(name || "Your project")}</h1>
        <p class="lead">${esc(WHY_READING[r.why] || WHY_READING.first)}</p></div></div>
    <div class="loader-bar${share == null ? " open" : ""}"><i style="width:${share == null ? 30 : Math.max(2, share)}%"></i></div>
    <div class="loader-time"><b>${clock(r.seconds)}</b>${share == null ? "<span>the steps below say how far it is</span>" : `<span>${share}%${left != null && left >= 1 ? `, about ${clock(left)} left` : ""}</span>`}${r.last ? `<span class="muted">the reading before took ${clock(r.last)}</span>` : ""}</div>
    <ol class="loader-steps">${r.steps.map(readingStep).join("")}</ol>
    <p class="small muted">Everything is read on this computer and nothing of it is sent anywhere. This page turns into the review by itself.</p></div>`;
}

/* the first load of a project: draw the steps until the review arrives. Returns the door that stops it */
function waitForReading() {
  let on = true, name = "", drawn = false;
  getJSON("/api/about").then(a => { name = a.name || ""; }).catch(() => {});
  const tick = async () => {
    if (!on) return;
    try {
      const r = await getJSON("/api/progress");
      if (on && r.reading && r.steps) { main().innerHTML = readingPage(r, name); drawn = true; }
      else if (on && drawn) main().querySelector(".loader")?.classList.add("ending");
    } catch (e) { /* the server is starting: ask again */ }
    if (on) setTimeout(tick, 450);
  };
  setTimeout(tick, 250);                                             // a project that is read at once shows no steps
  return { stop() { on = false; } };
}

/* what was saved last does not compile, so the page keeps the review from before: what the compiler said, and where */
const BEHIND_WHY = { code: "The contracts do not compile as they are now", tests: "The tests do not compile as they are now, and the contracts are the ones shown here", app: "The project could not be read as it is now" };
function behindLine(b, reading) {
  const at = MINE && (MINE.asOf ? MINE.asOf.at : MINE.readAt), more = b.more ? ` and ${count(b.more)} more` : "";
  return `<span>${icon("alert", 16)}<b>${BEHIND_WHY[b.what] || BEHIND_WHY.app}.</b> ${b.place ? `<span class="mono">${esc(b.place)}</span> ` : ""}${esc(b.said.replace(/[.\s]+$/, ""))}${more}. This page keeps the last review that was read whole${at ? `, from <b>${esc(dayTime(at))}</b>` : ""}. ${reading ? "The change is being read now." : "It turns to the new one when the files compile again."}</span>`;
}

/* a review is on the screen and the project is being read again: the sign in the header, and the line under it */
function readingSign(r) {
  const watch = $("#watch"), line = $("#before"), from = MINE && MINE.asOf, now = r && r.steps ? r.steps.find(s => s.state === "now") : null;
  if (watch) {
    watch.classList.toggle("busy", !!r);
    watch.title = r ? "A file changed: the project is being read again. The page keeps the review it has until the new one is ready." : "The review refreshes whenever a project file changes.";
    watch.replaceChildren(document.createElement("i"), r ? `Reading the change${r.share != null ? ` \u00b7 ${Math.round(100 * r.share)}%` : now ? ` \u00b7 ${clock(r.seconds)}` : "\u2026"}` : "Auto-refresh on");
  }
  if (!line) return;
  line.hidden = !from && !BEHIND;
  line.classList.toggle("behind", !!BEHIND);
  if (BEHIND) { line.innerHTML = behindLine(BEHIND, !!r); return; }
  if (!from) return;
  const share = r && r.share != null ? Math.round(100 * r.share) : null;
  line.innerHTML = `<span>${icon("changes", 16)}This is the review as it was on <b>${esc(dayTime(from.at))}</b>. ${r ? `The project is being read again now${now ? `: ${esc(now.title.charAt(0).toLowerCase() + now.title.slice(1))}${now.of ? `, ${count(now.done)} of ${count(now.of)}` : ""}` : ""} (${clock(r.seconds)}).` : "The project is being read again."} This page turns to the new review by itself.</span>
    <i class="before-bar${share == null ? " open" : ""}"><b style="width:${share == null ? 30 : Math.max(2, share)}%"></b></i>`;
}
