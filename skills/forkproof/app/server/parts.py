"""The parts of an app outside its contracts that the folder shows: a website, an indexer, a server, a job on a schedule.

Each part is told by a file: a `package.json` that names a web framework, a server or an indexer; the settings file such a
tool wants; a web page; a container; a job that runs on a schedule. The files are read, nothing is run.

What this cannot see, and the page has to say: a part that lives in another repository, a bot that is one script somebody
starts by hand, and a framework this list does not know. So "none was found" is said of this folder, and is never the
same as "the app has none". A job on a schedule that only builds and tests is not a part of the app: it is named apart,
with the documentation sites, under `aside`.
"""
import os
import re

import docs
import files

WEBSITE, INDEXER, SERVER, JOB = "frontend", "indexer", "server", "job"
TITLES = {WEBSITE: "a website", INDEXER: "an indexer", SERVER: "a server", JOB: "a job that runs on a schedule"}

# the packages that tell a part, by the kind of part they tell. A name that ends in / is a whole family
PACKAGES = {
    WEBSITE: ("next", "nuxt", "react", "react-dom", "react-native", "vue", "svelte", "@sveltejs/", "solid-js", "preact", "@angular/", "astro", "gatsby",
              "@remix-run/", "@react-router/", "@builder.io/qwik", "lit", "ember-source", "vite", "expo", "electron", "htmx.org", "alpinejs", "jquery",
              "wagmi", "@rainbow-me/", "@web3modal/", "@reown/", "connectkit", "@privy-io/react-auth", "@tanstack/react-start", "parcel"),
    INDEXER: ("ponder", "@ponder/", "envio", "@graphprotocol/", "@subsquid/", "@subql/", "@goldskycom/", "@shovel/"),
    SERVER: ("express", "fastify", "koa", "hono", "@nestjs/", "@hapi/", "restify", "@apollo/server", "apollo-server", "graphql-yoga", "@trpc/server", "socket.io",
             "polka", "elysia", "@feathersjs/", "@adonisjs/"),
    JOB: ("node-cron", "cron", "node-schedule", "croner", "bree", "agenda", "bull", "bullmq", "@openzeppelin/defender-", "@gelatonetwork/", "@chainlink/functions-toolkit",
          "@flashbots/"),
}
DOCS_SITE = ("@docusaurus/", "vitepress", "vuepress", "nextra", "@vuepress/", "docsify", "mintlify", "honkit", "typedoc")
WALLETS = ("wagmi", "viem", "ethers", "web3", "@rainbow-me/", "@web3modal/", "@reown/", "connectkit", "@privy-io/")
# the same for the other languages, by the name of a library in their manifest
MANIFESTS = {
    "requirements.txt": (SERVER, r"fastapi|flask|django|starlette|streamlit|aiohttp|tornado|sanic"), "pyproject.toml": (SERVER, r"fastapi|flask|django|starlette|streamlit|aiohttp|tornado|sanic"),
    "Cargo.toml": (SERVER, r"axum|actix-web|rocket|warp|poem|tide"), "go.mod": (SERVER, r"gin-gonic/gin|labstack/echo|gofiber/fiber|go-chi/chi|gorilla/mux"),
}
SCHEDULERS = re.compile(r"apscheduler|celery|tokio-cron-scheduler|robfig/cron", re.I)
# a settings file that only such a part has: (its name, the kind, what it is)
SETTINGS = [
    (re.compile(r"^subgraph(\.[\w-]+)*\.ya?ml$"), INDEXER, "a subgraph"), (re.compile(r"^ponder\.config\.\w+$"), INDEXER, "Ponder"),
    (re.compile(r"^(squid|rindexer|shovel)\.ya?ml$"), INDEXER, "an indexer's settings"),
    (re.compile(r"^(next|nuxt|vite|astro|svelte|gatsby|remix|angular|quasar|webpack)[.-]config\.\w+$|^angular\.json$"), WEBSITE, "a web framework's settings"),
    (re.compile(r"^(vercel\.json|netlify\.toml|wrangler\.(toml|jsonc?)|firebase\.json|amplify\.yml)$"), WEBSITE, "the settings of a web host"),
    (re.compile(r"^(fly\.toml|render\.yaml|Procfile|app\.yaml|serverless\.ya?ml|railway\.(json|toml))$"), SERVER, "the settings of a host for servers"),
    (re.compile(r"^(Dockerfile(\.[\w-]+)?|(docker-)?compose(\.[\w-]+)*\.ya?ml|Containerfile)$", re.I), SERVER, "a container: a server, or only the build; the file's name does not say which"),
    (re.compile(r"^crontab$|\.cron$"), JOB, "a schedule"),
]
LOOKED = ("`package.json` that names a web framework, a server, an indexer or a scheduler", "`subgraph.yaml` and no `ponder.config`", "`index.html` and no other page that talks to a wallet", "settings of a web host",
          "container and no `crontab`", "job on a schedule that does more than build and test")

FETCHED = re.compile(r"^https?://(foundry\.paradigm\.xyz|(raw\.)?github(usercontent)?\.com|getfoundry\.sh|raw\.githubusercontent\.com|sh\.rustup\.rs|static\.rust-lang\.org|elan\.lean-lang\.org|install\.python-poetry\.org|astral\.sh)/?", re.I)
WALLET = re.compile(r"window\.ethereum|\beth_(sendTransaction|requestAccounts|call|accounts)\b|\b(ethers|viem|web3)(@|\.min\.js|[/.]js\b)|new\s+Web3\b")
CRON = re.compile(r"(?<![\w$])cron\s*[\"']?\s*:", re.I)
GENERATED = re.compile(r"mdbook|doxygen|lcov|istanbul|jacoco|docusaurus|vitepress|typedoc|sphinx|forge doc|book generated", re.I)
# a command that builds, tests, reads or prepares, and sends nothing to a chain
TAME = re.compile(
    r"^(forge\s+(test|build|b|t|fmt|coverage|snapshot|install|i|clean|config|lint|doc|inspect|remappings|tree|geiger|update|compile|soldeer|--version|-V)\b"
    r"|foundryup\b|(npm|pnpm|yarn|bun)\s+(ci|install|i|test|t|add|audit|--version)\b|(npm|pnpm|yarn|bun)(\s+run)?\s+(test|lint|build|compile|coverage|typecheck|format|fmt|prettier|size|sizes|gas)(:[\w:-]+)?(\s|$)|(yarn|pnpm|bun)$"
    r"|(hardhat)\s+(test|compile|coverage|size-contracts|clean|check|gas-reporter:merge)\b|make\s+(test|tests|build|coverage|lint|fmt|format|check)\b|(cargo|go|lake)\s+(test|build|install|fmt|clippy|vet|check|mod|get)\b"
    r"|(pip3?|pipx|uv|apt|apt-get|brew|gem)\s|python3?\s+-m\s+(pip|pytest|venv|build)\b|pytest\b|slither\b|aderyn\b|mythril\b|myth\b|halmos\b|kontrol\b|medusa\b|echidna\b|certoraRun\b|semgrep\b|solhint\b|prettier\b|eslint\b|solc(-select)?\b|codespell\b|tsc\b|vitest\b|jest\b|mocha\b"
    r"|git\s+(checkout|fetch|clone|submodule|diff|status|config|rev-parse|log|show|describe|ls-files)\b"
    r"|(echo|printf|cd|mkdir|rm|cp|mv|ls|cat|chmod|export|set|unset|source|\.|if|then|else|elif|fi|for|do|done|while|case|esac|test|\[+|exit|true|false|wait|sleep|jq|grep|egrep|sed|awk|tee|head|tail|sort|uniq|wc|cut|tr|find|xargs|unzip|tar|sha256sum|which|command|pwd|bash$|sh$|env|date|diff|sudo|touch|ln|\}|\{|\)|local|read|shift|return|function)(\s|$))")
TAME_ACTION = re.compile(r"(^actions/(checkout|setup-|cache|upload-artifact|download-artifact|stale|github-script|labeler|dependency-review)|setup|toolchain|foundry|slither|codeql|scorecard|semgrep|aderyn|mythril|codecov|coveralls"
                         r"|coverage|gitleaks|trufflehog|lint|rust-cache|dependency|retry|slack|discord|create-an-issue|sticky-pull-request|action-gh-release)", re.I)

# where a README's links lead that is no home page of the app: code hosts, tools, standards, people's accounts
ELSEWHERE = re.compile(
    r"(^|\.)(github\.com|githubusercontent\.com|gitlab\.com|bitbucket\.org|codeberg\.org|shields\.io|badgen\.net|badge\.fury\.io|npmjs\.com|npmjs\.org|crates\.io|pypi\.org|codecov\.io|coveralls\.io|circleci\.com|travis-ci\.\w+"
    r"|twitter\.com|x\.com|t\.me|telegram\.(me|org)|discord\.(gg|com)|medium\.com|mirror\.xyz|youtube\.com|youtu\.be|linkedin\.com|reddit\.com|farcaster\.xyz|warpcast\.com|lens\.xyz|notion\.(so|site)|google\.com|arxiv\.org|wikipedia\.org"
    r"|opensource\.org|spdx\.org|creativecommons\.org|gnu\.org|choosealicense\.com|ethereum\.org|soliditylang\.org|getfoundry\.sh|paradigm\.xyz|foundry-rs\.github\.io|hardhat\.org|openzeppelin\.com|chainlist\.org|chain\.link|remix-project\.org"
    r"|nodejs\.org|python\.org|rust-lang\.org|docker\.com|yarnpkg\.com|pnpm\.io|sourcify\.dev|thegraph\.com|editorconfig\.org|conventionalcommits\.org|semver\.org|keepachangelog\.com|immunefi\.com|cantina\.xyz|code4rena\.com|sherlock\.xyz"
    r"|[\w-]*scan\.(io|org|com|xyz|build|dev)|blockscout\.com|localhost|example\.(com|org))$|^\d+\.\d+\.\d+\.\d+$", re.I)
LINK = re.compile(r"\[(?P<label>[^\]\n]{0,300})\]\(\s*<?(?P<md>https?://[^)\s>]+)|<a\s[^>]{0,300}?href\s*=\s*[\"'](?P<html>https?://[^\"']+)[\"'][^>]*>(?P<inner>[^<\n]*)|(?<![\w(\"'=/])(?P<bare>https?://[^\s)>\]\"'`]+)", re.I)
HOME = re.compile(r"\b(web\s?-?site|home\s?-?page|web\s?-?app|d-?app|front\s?-?end|launch( the)? app|open( the)? app|live app|user interface)\b", re.I)


def _names(data):
    """The packages a package.json names, whatever list they stand in. What it asks of whoever installs it counts too."""
    out = []
    for key in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        if isinstance(data.get(key), dict):
            out += [str(k) for k in data[key]]
    return list(dict.fromkeys(out))


def _one_of(name, family):
    return any(name == x or (x[-1] in "/-" and name.startswith(x)) for x in family)


def _split(line):
    """The commands of one shell line: what stands between `&&`, `||`, `|` and `;`, outside quotes."""
    out = [""]
    for piece in re.findall(r"\"(?:\\.|[^\"\\])*\"|'[^']*'|&&|\|\||;|\||[^&|;\"']+|.", line):
        if piece in ("&&", "||", ";", "|"):
            out.append("")
        else:
            out[-1] += piece
    return [c.strip() for c in out if c.strip()]


def commands(text):
    """([(line, command)], [(line, action)]): every command a workflow runs, and every action it uses."""
    runs, uses, lines, i = [], [], text.split("\n"), 0
    while i < len(lines):
        m = re.match(r"^(\s*(?:-\s+)?)(run|uses|command|script)\s*:\s*(.*)$", lines[i])
        i += 1
        if not m:
            continue
        value = m.group(3).strip()
        if m.group(2) == "uses":
            uses.append((i, value.strip("\"'")))
            continue
        body = [(i, value.strip("\"'"))]
        if not value or re.match(r"^[|>][+-]?\d*$", value):           # a block of lines, or a list of commands
            body, deep = [], len(m.group(1))
            while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > deep):
                body.append((i + 1, lines[i].strip() if value else re.sub(r"^\s*-\s+", "", lines[i]).strip("\"'")))
                i += 1
        joined, start = "", 0
        for n, row in body + [(0, "")]:
            start = start if joined else n
            joined += row[:-1] + " " if row.endswith("\\") else row
            if joined and not row.endswith("\\"):
                runs += [(start, c) for c in _split(joined)]
                joined = ""
    return runs, uses


def bare(command):
    """A command without what stands before it (a setting, `sudo`, `npx`) and without its options, where a key can stand."""
    c = command.strip().strip("()").strip()
    while True:
        cut = re.sub(r"^([A-Za-z_]\w*=(\"[^\"]*\"|'[^']*'|\S*)(\s+|$)|(sudo|time|exec|nohup|npx|bunx|then|do|else|if|!)\s+)", "", c)
        if cut == c:
            break
        c = cut
    if re.match(r"^(curl|wget)\b", c):                                # what it asks for matters more than how
        url = re.search(r"https?://[^\s\"']+", c)
        sends = re.search(r"\s(-d|--data\S*|-F|--form\S*|-X|--request|--post-\S+|--json|-T)\b", c)
        return "" if url and not sends and FETCHED.search(url.group(0)) else files.clean(c.split()[0] + " " + (files.web(url.group(0)) if url else ""), 90)
    return files.clean(re.split(r"\s(?=--?\w)", c)[0], 70)


def scheduled(text, always=False):
    """What a workflow on a schedule runs beside building and testing: [(line, what)], and None when it has no schedule.
    `always`: the caller knows of the schedule."""
    plain = "\n".join("" if x.lstrip().startswith("#") else re.sub(r"\s#.*$", "", x) for x in text.split("\n"))
    if not always and not CRON.search(plain):
        return None
    runs, uses = commands(plain)
    out = {}
    for n, c in runs:
        b = bare(c)
        if b and not TAME.match(b):
            out.setdefault(b if re.match(r"^[\w./$@{}~-]+(\s|$)", b) else "a command this reader cannot tell", n)
    for n, u in uses:
        if not TAME_ACTION.search(u.split("@")[0]):
            out.setdefault(files.clean(u, 70), n)
    return sorted(((n, what) for what, n in out.items()))


def find(tree):
    """{"parts": [{kind, title, where, outside, signs: [{file, line, says}]}], "aside": [{says, file, line}], "home": [...]}."""
    parts, aside = {}, []
    sites = [os.path.dirname(n) for n in tree.files if os.path.basename(n) == "site.json" and docs.is_website(tree.project, os.path.dirname(n))]
    own = lambda name: any(name.startswith(s + "/") for s in sites)         # the review website.py wrote is no part of the app
    aside += [{"says": f"the review of this project that Forkproof wrote as a website (`{s}/`)", "file": s + "/site.json", "line": 1} for s in sites]

    def add(kind, name, line, says):
        where = os.path.dirname(name)
        if kind == JOB:
            where = name                                            # each job is a part of its own
        else:
            where = re.sub(r"(^|/)(app|public|src|static|pages)$", "", where)       # `web/public/index.html` belongs to `web/`
        got = parts.setdefault((kind, where), {"kind": "server" if kind == JOB else kind, "title": TITLES[kind], "job": kind == JOB, "where": where or ".",
                                               "outside": name.startswith("../"), "signs": []})
        got["signs"].append({"file": name, "line": line, "says": says})

    for name in tree.files + tree.around:
        base, folder = os.path.basename(name), os.path.dirname(name)
        if own(name) or files.SECRET.search(base):
            continue
        for rx, kind, what in SETTINGS:
            if rx.search(base):
                add(kind, name, 1, what)
        if base == "package.json":
            data, text = tree.json(name)
            if not isinstance(data, dict):
                continue
            named = _names(data)
            line = lambda n: files.line_of(text, f'"{n}"')
            book = [n for n in named if _one_of(n, DOCS_SITE)]
            if book and not any(_one_of(n, WALLETS) for n in named):
                aside.append({"says": f"a documentation site (`{name}` names `{book[0]}`)", "file": name, "line": line(book[0])})
                named = [n for n in named if not _one_of(n, PACKAGES[WEBSITE])]
            for kind, family in PACKAGES.items():
                hit = [n for n in named if _one_of(n, family)]
                if hit:
                    add(kind, name, line(hit[0]), f"names {', '.join('`' + files.clean(n, 60) + '`' for n in hit[:3])}" + (f" and {len(hit) - 3} more" if len(hit) > 3 else ""))
        elif base in MANIFESTS:
            text = tree.text(name) or ""
            kind, rx = MANIFESTS[base]
            for k, pattern in ((kind, re.compile(r"(?<![\w-])(" + rx + r")(?![\w-])", re.I)), (JOB, SCHEDULERS)):
                m = pattern.search("\n".join("" if x.lstrip().startswith(("#", "//")) else x for x in text.split("\n")))
                if m:
                    add(k, name, files.line_of(text, m.group(0)), f"names `{m.group(0)}`")
        elif re.match(r"^index\.html?$", base, re.I):
            if GENERATED.search((tree.text(name, 6000) or "")):
                aside.append({"says": f"a page a documentation or coverage tool wrote (`{name}`)", "file": name, "line": 1})
            else:
                add(WEBSITE, name, 1, "a web page")
        elif re.search(r"\.html?$", base, re.I) and WALLET.search(tree.text(name, 2_000_000) or ""):
            add(WEBSITE, name, 1, "a web page that talks to a wallet or a node")
        elif base == "CNAME" and tree.text(name, 300):
            add(WEBSITE, name, 1, f"names the address of a published site, `{files.clean((tree.text(name, 300) or '').strip(), 80)}`")
        elif base == "vercel.json" and '"crons"' in (tree.text(name) or ""):
            add(JOB, name, files.line_of(tree.text(name), '"crons"'), "the web host calls it on a schedule (`crons`)")
        elif re.search(r"(^|/)\.(github/workflows|circleci)/[^/]+\.ya?ml$", name) or base == ".gitlab-ci.yml":
            text = tree.text(name) or ""
            asked = re.search(r"==\s*[\"']?schedule\b", text) if base == ".gitlab-ci.yml" else None
            does = scheduled(text, bool(asked))
            if does is None:
                continue
            at = files.line_of(text, (asked or CRON.search(text)).group(0))
            if does:
                add(JOB, name, does[0][0], "on a schedule it runs " + ", ".join(f"`{w}`" for _, w in does[:3]) + (f" and {len(does) - 3} more" if len(does) > 3 else ""))
            else:
                aside.append({"says": f"a job on a schedule that only builds and tests (`{name}`)", "file": name, "line": at})

    # a submodule outside the library folders whose files are not here: what it holds is not known
    libs = {x.strip("/") for x in tree.project.libs}
    for name in [n for n in (".gitmodules", os.path.relpath(os.path.join(tree.top, ".gitmodules"), tree.root).replace(os.sep, "/")) if os.path.isfile(tree.path(n))][:1]:
        text = tree.text(name) or ""
        for m in re.finditer(r"^\s*path\s*=\s*(\S+)\s*$", text, re.M):
            at = os.path.join(os.path.dirname(tree.path(name)), m.group(1))
            inside = m.group(1).split("/")[0] in libs | {"lib", "node_modules", "dependencies"}
            if not inside and not (os.path.isdir(at) and os.listdir(at)):
                tree.unread.append((files.clean(m.group(1), 100), "it is a git submodule whose files are not here"))
    return {"parts": sorted(parts.values(), key=lambda p: (p["outside"], [WEBSITE, INDEXER, SERVER].index(p["kind"]), p["job"], p["where"])), "aside": aside, "home": home(tree)}


def _readme(tree):
    names = [n for n in tree.files if re.match(r"^readme(\.(md|markdown|rst|txt|adoc))?$", n, re.I)]
    if names:
        return names[0]
    up = os.path.relpath(tree.top, tree.root).replace(os.sep, "/")
    return next((n for n in tree.around if os.path.dirname(n) == up and re.match(r"^readme(\.(md|markdown|rst|txt|adoc))?$", os.path.basename(n), re.I)), "") if tree.around else ""


def home(tree):
    """The websites the README points at: a link it calls a website or an app, and a link to the front page of a site in
    its opening lines, before the first section. `sure` when the README itself says that it is one."""
    out, name = [], _readme(tree)
    lines = ((tree.text(name) or "") if name else "").split("\n")
    opening = next((i for i, x in enumerate(lines) if re.match(r"^##\s", x)), len(lines))
    fence = False
    for i, line in enumerate(lines):
        line = line[:2000]
        if line.lstrip().startswith("```"):
            fence = not fence
        if fence:
            continue
        for m in LINK.finditer(line):
            address = files.web(m.group("md") or m.group("html") or (m.group("bare") or "").rstrip(".,;:*_"))
            host = re.sub(r"^https?://", "", address).split("/")[0].split(":")[0]
            if not address or ELSEWHERE.search(host):
                continue
            label = m.group("label") or m.group("inner") or ""
            named = HOME.search(label) or (not label.strip() and HOME.search(line[max(0, m.start() - 40):m.start()])) or re.match(r"^\s*(?:[-*]\s*)?\**(web\s?site|home\s?page|app)\**\s*:", line, re.I)
            front = "/" not in re.sub(r"^https?://", "", address) and i < opening
            if named or front:
                out.append({"url": address, "file": name, "line": i + 1, "sure": bool(named)})
    data, words = tree.json("package.json") if "package.json" in tree.files else (None, None)
    if isinstance(data, dict):
        address = files.web(data.get("homepage"))
        if address and not ELSEWHERE.search(re.sub(r"^https?://", "", address).split("/")[0].split(":")[0]):
            out.append({"url": address, "file": "package.json", "line": files.line_of(words, '"homepage"'), "sure": True})
    seen = {}
    for x in out:
        key = re.sub(r"^https?://(www\.)?", "", x["url"]).split("/")[0]
        if key not in seen or (x["sure"] and not seen[key]["sure"]):
            seen[key] = x
    return list(seen.values())[:4]
