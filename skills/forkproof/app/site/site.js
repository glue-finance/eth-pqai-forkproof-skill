/* The review app as a website: this file stands in for the app's server. It is loaded before the app's own files and answers what
   they ask. The review itself, and the skill's own library, come from the files in data/. The project's code, tests and documents
   are not here: each one is read where the repository keeps it, and its SHA-256 says whether it is still the file the review was
   made from. These places are asked, in this order, until one has that file:
     1. at/, beside the pages: what the workflow put there when it published them;
     2. the repository's own folder around this one, when GitHub Pages shows the whole repository;
     3. the repository on GitHub, at the commit of the review and then as it is now. GitHub learns which file is asked for, and
        nothing else is sent; the policy in index.html lets the page ask no other address.
   It is read only. Written into a project by scripts/website.py. */
"use strict";
(() => {
  const S = window.FORKPROOF = { about: null, map: {}, files: [], kept: {}, put(name, value) { S.kept[name] = value; } };
  const real = window.fetch.bind(window), RAW = "https://raw.githubusercontent.com/", MOST = 8 << 20;
  const loading = {}, had = new Map();
  const load = name => loading[name] || (loading[name] = new Promise((ok, no) => {
    const s = document.createElement("script");
    s.src = `data/${name}.js`;
    s.onload = () => ok(S.kept[name]);
    s.onerror = () => { delete loading[name]; no(new Error(`data/${name}.js is missing from this copy of the site`)); };
    document.head.append(s);
  }));
  const answer = body => ({ ok: true, status: 200, json: async () => body });

  /* ── the project's own files ── */
  const web = path => path.split("/").map(encodeURIComponent).join("/");
  const disk = () => location.protocol === "file:";                       // a page opened from the disk may read no file beside it
  const short = commit => commit.slice(0, 7);
  let near = "at";                                                        // of the two places near the pages, the one that answered
  function places(n, path) {
    const a = S.about, out = [], repo = (a.repository || "").replace("https://github.com/", ""), inRepo = (a.project ? a.project + "/" : "") + path;
    if (!disk()) {
      out.push({ id: "at", url: `at/${n}.txt`, from: "published beside this page" });
      let here = "";
      try { here = decodeURIComponent(location.pathname.replace(/[^/]*$/, "")); } catch (e) { /* an address this page does not read */ }
      if (here.endsWith(`/${a.folder}/`)) out.push({ id: "up", url: a.folder.replace(/[^/]+/g, "..") + "/" + web(path), from: "read from the repository around this page" });
    }
    if (repo && a.commit) out.push({ id: "commit", url: `${RAW}${repo}/${a.commit}/${web(inRepo)}`, from: `read from GitHub, at commit ${short(a.commit)}` });
    if (repo) out.push({ id: "head", url: `${RAW}${repo}/HEAD/${web(inRepo)}`, from: "read from GitHub, as the repository is now" });
    return out.sort((x, y) => (y.id === near) - (x.id === near));           // GitHub never comes first: what is near says whether the code moved on
  }
  const hex = async bytes => [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))].map(b => b.toString(16).padStart(2, "0")).join("");
  /* is this the file the review was made from? null when the browser cannot tell. Git may change the ends of the lines between two
     computers: the lines are then the same ones */
  async function same(bytes, want) {
    if (!(window.crypto && crypto.subtle)) return null;
    if (await hex(bytes) === want) return true;
    const text = new TextDecoder("utf-8", { ignoreBOM: true }).decode(bytes), unix = text.replace(/\r\n/g, "\n"), utf8 = new TextEncoder();
    return await hex(utf8.encode(unix)) === want || await hex(utf8.encode(unix.replace(/\n/g, "\r\n"))) === want;
  }
  async function original(path) {
    if (had.has(path)) return had.get(path);
    const n = S.files.findIndex(f => f[0] === path);
    if (n < 0) return { ok: false, error: "it is not part of this review" };
    const [, want, link] = S.files[n], keep = got => { had.set(path, got); return got; };
    let other = null, later = false, asked = "";                          // the one to show when every one differs; whether the code moved on; what GitHub said
    for (const p of places(n, link || path)) {
      let bytes = null, status = 0;
      try {
        const r = await real(p.url, { cache: "no-cache", credentials: "omit", referrerPolicy: "no-referrer" });
        status = r.status;
        if (r.ok) bytes = new Uint8Array(await r.arrayBuffer());
      } catch (e) { /* the place cannot be reached from here */ }
      if (p.url.startsWith(RAW)) asked = status === 404 ? "GitHub has no such file for a visitor, because the repository is private or the file is not pushed" : status ? `GitHub answered ${status}` : asked || "GitHub could not be asked";
      if (!bytes || bytes.length > MOST) continue;
      const is = await same(bytes, want);
      const got = { ok: true, path, text: new TextDecoder("utf-8", { ignoreBOM: true }).decode(bytes).replace(/\r\n/g, "\n"), sha256: want, checked: is !== null, changed: is === false, newer: is === true && later, from: p.from };
      if (p.id === "up") near = "up";
      if (is !== false) return keep(got);
      if (p.id !== "commit") later = true;
      if (!other || p.id === "commit") other = got;
    }
    return other ? keep(other) : { ok: false, error: nowhere(link || path, asked) };
  }
  /* one sentence: where the file is, and what to do to read it here */
  function nowhere(path, github) {
    const a = S.about, at = (a.project ? a.project + "/" : "") + path, on = a.repository ? `${a.repository}/blob/${a.commit || "HEAD"}/${web(at)}` : "";
    if (disk()) return `a page opened from the disk cannot read the files beside it${github ? `, and ${github}` : ""}. The file is ${at} in the project's repository: run "website.py --look" of the forkproof skill in the project's folder, and open the address it prints`;
    return `it was not published beside this page${github ? `, and ${github}` : ""}. The file is ${at} in the project's repository${on ? `: open ${on} with an account that may read it` : ", which this page has no address of"}`;
  }

  window.fetch = async url => {
    const u = new URL(url, "http://site.invalid/"), path = u.searchParams.get("path") || "";
    if (u.pathname === "/api/index") return answer(await load("index"));
    if (u.pathname === "/api/stamp") return new Promise(() => {});          // a finished copy: nothing to wait for
    if (["/api/marks", "/api/mark", "/api/baseline"].includes(u.pathname)) return answer({ ok: false, error: "This is a published copy. Marks are kept by the review app on the reader's own computer." });
    if (u.pathname === "/api/find") return answer({ ok: false, error: "This is a published copy: it finds names, and does not search the text of the files." });
    if (u.pathname === "/api/file" || u.pathname === "/api/doc") return answer(await original(path));
    const name = S.map[u.pathname.replace("/api/", "") + ":" + path];
    if (!name) return answer({ ok: false, error: "it is not part of this copy" });
    try { return answer(await load(name)); } catch (e) { return answer({ ok: false, error: e.message }); }
  };

  /* what the page says about itself: when it was made, from which commit, and that it is no independent audit */
  const el = (tag, cls, text) => { const x = document.createElement(tag); if (cls) x.className = cls; if (text) x.textContent = text; return x; };
  function note() {
    const a = S.about, p = el("p", "site-note");
    p.append(`A copy of this project's own review, made on ${a.made}${a.commit ? ` from commit ${short(a.commit)}` : ""}${a.changed ? ", with changes that were in no commit yet" : ""}, with `);
    const link = el("a", "", `Forkproof ${a.version}`);
    link.href = a.home; link.target = "_blank"; link.rel = "noopener";
    p.append(link, ". The project made it about itself: it is not an independent audit. The code and the documents are read from the project's repository, and a file that changed since then says so.");
    if (a.open.length) p.append(` Open when it was made: ${a.open.join("; ")}.`);
    if ((a.kept || []).length) p.append(` Found, and left in the code by the project's decision: ${a.kept.join("; ")}.`);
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
  }
  document.addEventListener("DOMContentLoaded", () => {
    new MutationObserver(fit).observe(document.querySelector("#main"), { childList: true, subtree: true });
    fit();
  });
})();
