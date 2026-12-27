/* The review app as a website: this file stands in for the app's server. It is loaded before the app's own files and
   answers what they ask from the files in data/, so the site needs no server, sends nothing anywhere, and opens from a
   folder as it does from GitHub. It is read only. Written into a project by scripts/website.py. */
"use strict";
(() => {
  const S = window.FORKPROOF = { about: null, map: {}, kept: {}, put(name, value) { S.kept[name] = value; } };
  const loading = {};
  const load = name => loading[name] || (loading[name] = new Promise((ok, no) => {
    const s = document.createElement("script");
    s.src = `data/${name}.js`;
    s.onload = () => ok(S.kept[name]);
    s.onerror = () => { delete loading[name]; no(new Error(`data/${name}.js is missing from this copy of the site`)); };
    document.head.append(s);
  }));
  const answer = body => ({ ok: true, status: 200, json: async () => body });

  window.fetch = async url => {
    const u = new URL(url, "http://site.invalid/"), path = u.searchParams.get("path") || "";
    if (u.pathname === "/api/index") return answer(await load("index"));
    if (u.pathname === "/api/stamp") return new Promise(() => {});          // a finished copy: nothing to wait for
    if (["/api/marks", "/api/mark", "/api/baseline"].includes(u.pathname)) return answer({ ok: false, error: "This is a published copy. Marks are kept by the review app on the reader's own computer." });
    if (u.pathname === "/api/find") return answer({ ok: false, error: "This is a published copy: it finds names, and does not search the text of the files." });
    if (u.pathname === "/api/answer") return answer({ ok: false, error: "This is a published copy. Answers are written in the review app on the builder's computer." });
    const name = S.map[u.pathname.replace("/api/", "") + ":" + path];
    if (!name) return answer({ ok: false, error: "it is not part of this copy" });
    try { return answer(await load(name)); } catch (e) { return answer({ ok: false, error: e.message }); }
  };

  /* what the page says about itself: a copy, when it was made, from which commit, and that it is no independent audit */
  const el = (tag, cls, text) => { const x = document.createElement(tag); if (cls) x.className = cls; if (text) x.textContent = text; return x; };
  function note() {
    const a = S.about, p = el("p", "site-note");
    p.append(`A copy of this project's own review, made on ${a.made}${a.commit ? ` from commit ${a.commit}` : ""}${a.changed ? ", with changes that were in no commit yet" : ""}, with `);
    const link = el("a", "", `Forkproof ${a.version}`);
    link.href = a.home; link.target = "_blank"; link.rel = "noopener";
    p.append(link, ". The project made it about itself: it is not an independent audit.");
    if (a.open.length) p.append(` Open when it was made: ${a.open.join("; ")}.`);
    return p;
  }
  function fit() {
    const watch = document.querySelector("#watch");
    if (watch && !watch.dataset.site) {
      watch.dataset.site = "1";
      watch.title = "This page is a copy. It changes when the project makes it again.";
      watch.replaceChildren(document.createElement("i"), `Copy of ${S.about.made}`);
    }
    const page = document.querySelector("#main > .page.overview, #main > .page:has(> .banner)");
    if (page && !page.querySelector(".site-note")) (page.querySelector(".banner") || page.firstElementChild).after(note());
    for (const box of document.querySelectorAll("#main .answer")) {        // the form of an answer, as the sentence it holds
      const said = (box.querySelector("textarea")?.defaultValue || "").trim();
      box.replaceWith(...(said ? [el("p", "site-answer", said)] : []));
    }
  }
  document.addEventListener("DOMContentLoaded", () => {
    new MutationObserver(fit).observe(document.querySelector("#main"), { childList: true, subtree: true });
    fit();
  });
})();
