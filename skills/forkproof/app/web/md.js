/* Two small renderers, written for this app so that it loads no outside library:
   a Markdown renderer for the project's documents and the skill's references, and a Solidity highlighter.
   Every piece of text is escaped before it becomes HTML; a link keeps its address only when it is http(s), mailto
   or a route of this app. */
"use strict";

function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

const SOL_KEYWORDS = new Set(("abstract anonymous as assembly break calldata catch constant constructor continue contract delete do else emit " +
  "enum error event external fallback for function if immutable import indexed interface internal is let library mapping memory modifier new " +
  "override payable pragma private public pure receive return returns revert storage struct switch transient try type unchecked using view virtual " +
  "while case default leave true false this super require assert solidity").split(" "));
const SOL_TYPES = /^(address|bool|string|bytes\d*|u?int\d*|u?fixed\w*|var)$/;
const SOL_TOKEN = /(\/\/[^\n]*|\/\*[\s\S]*?\*\/)|("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')|\b(0x[0-9a-fA-F_]+|\d[\d_]*(?:\.\d+)?(?:e\d+)?)\b|([A-Za-z_$][\w$]*)/g;

/* Highlight Solidity. `link(word, offset)` may return an href for an identifier at that offset of the text. */
function highlightSol(code, link) {
  let out = "", last = 0, m;
  SOL_TOKEN.lastIndex = 0;
  while ((m = SOL_TOKEN.exec(code))) {
    out += esc(code.slice(last, m.index));
    last = m.index + m[0].length;
    if (m[1]) out += m[1].split("\n").map(l => `<span class="c">${esc(l)}</span>`).join("\n");  // one span a line: the reader splits on lines
    else if (m[2]) out += `<span class="s">${esc(m[2])}</span>`;
    else if (m[3]) out += `<span class="n">${esc(m[3])}</span>`;
    else {
      const w = m[4];
      const href = link ? link(w, m.index) : null;
      if (href) out += `<a href="${esc(href)}">${esc(w)}</a>`;
      else if (SOL_KEYWORDS.has(w)) out += `<span class="k">${w}</span>`;
      else if (SOL_TYPES.test(w)) out += `<span class="t">${w}</span>`;
      else out += esc(w);
    }
  }
  return out + esc(code.slice(last));
}

function slug(s) {
  return String(s).toLowerCase().replace(/`/g, "").replace(/[^\w\s-]/g, "").trim().replace(/\s+/g, "-");
}

/* opts.link(href) -> the address to use for a relative link, or null to drop the link;
   opts.code(text) -> HTML for a code span that names something the app knows, or null;
   opts.word(text) -> the same for an id or a `Contract.function` that stands in the text without a code span;
   opts.lines      -> every block carries the number of its line in the file, so that a link can open an exact line. */
function renderMarkdown(text, opts) {
  opts = opts || {};
  text = String(text || "").replace(/\r\n?/g, "\n");
  const fm = text.match(/^---\n[\s\S]*?\n---\n/);
  if (fm) text = text.slice(fm[0].length);
  const mark = n => (opts.lines ? ` data-l="${n}"` : "");

  function safeHref(href) {
    href = href.trim();
    if (/^(https?:|mailto:)/i.test(href)) return { href, external: true };
    if (href.startsWith("#/")) return { href, external: false };
    const mapped = opts.link ? opts.link(href) : null;
    return mapped ? { href: mapped, external: false } : null;
  }

  function inline(s) {
    const keep = [], plain = [];
    const stash = (html, bare) => { keep.push(html); plain.push(bare || html); return `\u0000${keep.length - 1}\u0000`; };
    s = s.replace(/(`+)([^`]|[^`][\s\S]*?[^`])\1(?!`)/g, (_, _t, c) => {
      const custom = opts.code ? opts.code(c) : null, code = `<code>${esc(c)}</code>`;
      return stash(custom || code, code);
    });
    s = s.replace(/!?\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)/g, (all, label, href) => {
      if (all[0] === "!") return stash(esc(label));
      const h = safeHref(href);
      // a code span of the label is already set aside: it comes back as plain code, never as a link inside a link
      const inner = emphasis(esc(label)).replace(/\u0000(\d+)\u0000/g, (_, i) => plain[+i]);
      if (!h) return stash(inner);
      return stash(`<a href="${esc(h.href)}"${h.external ? ' target="_blank" rel="noopener noreferrer"' : ""}>${inner}</a>`);
    });
    s = s.replace(/<(https?:\/\/[^>\s]+)>/g, (_, u) => stash(`<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(u)}</a>`));
    if (opts.word) s = s.replace(/(?<![\w/.#-])([A-Z]\w*\.[A-Za-z_]\w*|[A-Z][A-Za-z]{0,7}-?\d+[a-z]?)(?![\w/-])/g, w => { const got = opts.word(w); return got ? stash(got) : w; });
    s = emphasis(esc(s));
    return s.replace(/\u0000(\d+)\u0000/g, (_, i) => keep[+i]);
  }
  function emphasis(s) {
    return s.replace(/\*\*([^*\n][\s\S]*?)\*\*/g, "<strong>$1</strong>")
      .replace(/(^|[\s(>"'])\*([^*\s][^*\n]*?)\*(?=[\s).,;:!?<"']|$)/g, "$1<em>$2</em>")
      .replace(/(^|[\s(>"'])_([^_\s][^_\n]*?)_(?=[\s).,;:!?<"']|$)/g, "$1<em>$2</em>");
  }

  const LIST = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/;
  function cells(line) {
    return line.trim().replace(/^\|/, "").replace(/\|$/, "").split(/(?<!\\)\|/).map(c => c.trim().replace(/\\\|/g, "|"));
  }

  function blocks(lines, at, inside) {
    let html = "", i = 0;
    while (i < lines.length) {
      const line = lines[i];
      if (!line.trim()) { i++; continue; }
      if (/^\s*<!--/.test(line)) {                                  // a comment is for the file's writer: only what follows it on its last line is text
        while (i < lines.length && !lines[i].includes("-->")) i++;
        if (i < lines.length) lines[i] = lines[i].slice(lines[i].indexOf("-->") + 3);
        continue;
      }
      const here = mark(at + i);
      let m;
      if ((m = line.match(/^\s*(```+|~~~+)\s*([\w+-]*)/))) {
        const fence = m[1], lang = m[2].toLowerCase();
        const indent = line.match(/^\s*/)[0].length;
        const body = [];
        i++;
        while (i < lines.length && !lines[i].trim().startsWith(fence)) { body.push(lines[i].slice(Math.min(indent, lines[i].match(/^\s*/)[0].length))); i++; }
        i++;
        const code = body.join("\n");
        html += `<pre${here}><code>${(lang === "solidity" || lang === "sol") ? highlightSol(code) : esc(code)}</code></pre>`;
        continue;
      }
      if ((m = line.match(/^(#{1,6})\s+(.*?)\s*#*$/))) {
        const level = m[1].length;
        html += `<h${level} id="${esc(slug(m[2]))}"${here}>${inline(m[2])}</h${level}>`;
        i++;
        continue;
      }
      if (/^\s*([-*_])\s*(\1\s*){2,}$/.test(line)) { html += "<hr>"; i++; continue; }
      if (line.trim().startsWith("|") && i + 1 < lines.length && /^\s*\|?\s*:?-{2,}/.test(lines[i + 1])) {
        const head = cells(line);
        i += 2;
        let rows = "";
        while (i < lines.length && lines[i].trim().startsWith("|")) {
          rows += `<tr${mark(at + i)}>` + cells(lines[i]).map(c => `<td>${inline(c).replace(/<code>(?=[^<\s]{1,34}<)/g, '<code class="whole">')}</td>`).join("") + "</tr>";
          i++;
        }
        html += `<table><thead><tr>${head.map(c => `<th>${inline(c)}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table>`;
        continue;
      }
      if (/^\s*>/.test(line)) {
        const body = [], from = at + i;
        while (i < lines.length && /^\s*>/.test(lines[i])) { body.push(lines[i].replace(/^\s*>\s?/, "")); i++; }
        html += `<blockquote>${blocks(body, from)}</blockquote>`;
        continue;
      }
      if ((m = line.match(LIST))) {
        const base = m[1].length, ordered = /\d/.test(m[2]);
        const items = [];
        let cur = null;
        while (i < lines.length) {
          const l = lines[i];
          const lm = l.match(LIST);
          if (lm && lm[1].length === base) {
            cur = { indent: base + lm[2].length + 1, lines: [lm[3]], at: at + i };
            items.push(cur);
          } else if (!l.trim()) {
            // a blank line stays inside the list only when the next line is indented or another item
            const next = lines[i + 1] || "";
            const nm = next.match(LIST);
            if (!(next.match(/^\s+\S/) && next.match(/^\s*/)[0].length > base) && !(nm && nm[1].length === base)) break;
            cur.lines.push("");
          } else if (l.match(/^\s*/)[0].length > base || (cur && !lm && !/^(#{1,6}\s|\s*```|\s*\|)/.test(l) && cur.lines[cur.lines.length - 1] !== "")) {
            const ind = l.match(/^\s*/)[0].length;
            cur.lines.push(l.slice(Math.min(ind, cur.indent)));
          } else break;
          i++;
        }
        const tag = ordered ? "ol" : "ul";
        html += `<${tag}>` + items.map(it => {
          let inner = blocks(it.lines, it.at, true);
          const single = inner.match(/^<p>([\s\S]*)<\/p>$/);
          if (single && !single[1].includes("<p>")) inner = single[1];
          else inner = inner.replace(/^<p>([\s\S]*?)<\/p>/, "$1");
          return `<li${mark(it.at)}>${inner}</li>`;
        }).join("") + `</${tag}>`;
        continue;
      }
      const para = [];
      while (i < lines.length && lines[i].trim() && !/^(#{1,6}\s|\s*(```|~~~)|\s*>|\s*<!--)/.test(lines[i]) && !LIST.test(lines[i])
        && !(lines[i].trim().startsWith("|") && i + 1 < lines.length && /^\s*\|?\s*:?-{2,}/.test(lines[i + 1]))) {
        para.push(lines[i].trim());
        i++;
      }
      if (para.length) html += `<p${inside ? "" : here}>${inline(para.join(" "))}</p>`;
      else { html += `<p${inside ? "" : here}>${inline(lines[i].trim())}</p>`; i++; }
    }
    return html;
  }
  return blocks(text.split("\n"), 1 + (fm ? fm[0].split("\n").length - 1 : 0));
}
