#!/usr/bin/env node
/* The forkproof skill from npm, by `npx`. This file finds Python and runs the skill's own scripts with it, copies the
   skill to where an AI looks for it (`install`), or adds all of it to a project that exists (`add`). It installs no other package, runs nothing at installation, and sends
   nothing anywhere: only `update` uses the internet, to read the skill's public repository. */
import { spawn, spawnSync } from "node:child_process";
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, realpathSync } from "node:fs";
import { homedir } from "node:os";
import { basename, dirname, join, relative, resolve, sep } from "node:path";
import { createInterface } from "node:readline/promises";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(realpathSync(fileURLToPath(import.meta.url))), "..");
const SKILL = join(ROOT, "skills", "forkproof");
const CALL = "npx forkproof";                                                  // how a person starts it
const VERSION = JSON.parse(readFileSync(join(ROOT, "package.json"), "utf8")).version;

// command: [the script it runs, what it does]. Everything after the command is passed on as it is.
const COMMANDS = {
  review: ["review.py", "open the review app on your project (add --report to print it as text)"],
  init: ["init.py", "set your project up: rules, test kit, audit documents (add --dry-run to look first)"],
  places: ["places.py", "where the code, the tests and the documents are in your repository, and where a new one goes (--new, --use, --check)"],
  repository: ["repository_tests.py", "write the tests that compare your documents and settings with the build (add --dry-run to look first)"],
  plan: ["test_plan.py", "the test plan of your contracts (add --next for the next step)"],
  "run-tests": ["run_tests.py", "run your tests with forge and keep what they really did, for the test plan (add --plan to see which, and run none)"],
  absent: ["absent.py", "a test that says which parts your app does not have, red when somebody adds one (--write to write it, --check to compare)"],
  arguments: ["arguments.py", "a test that exchanges two arguments of a call, and writes each setting at both its ends (--write, --check)"],
  proofs: ["proofs.py", "the proofs your project has: what each says, what it rests on, and what changed since (add --run to run one)"],
  forks: ["roadmap_ties.py", "the coming changes of Ethereum that touch your code and have no answer"],
  website: ["website.py", "write the review as a website into your project's folder forkproof/"],
  "check-docs": ["check_docs.py", "the documents that no longer match the code"],
  "list-tests": ["tests_list.py", "write audit/TESTS-LIST.md from the test tree"],
  claims: ["claims_map.py", "the promises of your comments, and the test that holds each"],
  auditors: ["auditors.py", "the public lists of twelve audit firms, answered for your code row by row (--start, --next)"],
  mutate: ["mutate.py", "plant bugs in a copy and see which test notices"],
  "dead-code": ["check_dead_code.py", "code that nothing uses"],
  gas: ["gas_table.py", "run the gas tests and write their table"],
  sizes: ["check_sizes.py", "each contract's size against the limits"],
  public: ["check_public.py", "can anybody read the project's repository, and is all the code in it? (asks its host, as a visitor)"],
  deployed: ["check_deployed.py", "is the code on the chain the code of this build?"],
  update: ["update.py", "what changed since your copy (add --apply to renew it)"],
  version: ["version.py", "which version your project was written with, and what to do once to bring it to this one (--stamp)"],
  selftest: ["selftest.py", "does the skill work on this machine?"],
};
const PLACES = {
  agents: [join(homedir(), ".agents", "skills"), "Codex, Cursor, GitHub Copilot, Gemini CLI"],
  claude: [join(homedir(), ".claude", "skills"), "Claude Code"],
};

function help() {
  const wide = Math.max(...Object.keys(COMMANDS).map(c => c.length), "install".length) + 2;
  console.log(`Forkproof ${VERSION}: Building on Ethereum post PQAI

  ${CALL} <command> [project] [options]

  ${"add".padEnd(wide)}add Forkproof to the project you are in: it shows every file, asks, and opens the app
  ${"install".padEnd(wide)}copy the skill to where your AI looks for it (add "agents" or "claude" for one place only)
${Object.entries(COMMANDS).map(([c, [, what]]) => `  ${c.padEnd(wide)}${what}`).join("\n")}

"<command> --help" says more about one command. Your code stays on this machine.
For your AI: ${join(ROOT, "START-HERE.md")}`);
}

function fail(words) { console.error(words); process.exit(1); }

/** Python 3.9 or newer, as [program, its first arguments]. */
function python() {
  const older = [];
  for (const [program, ...first] of [["python3"], ["python"], ["py", "-3"]]) {
    const r = spawnSync(program, [...first, "-c", "import sys; print('%d.%d' % sys.version_info[:2])"], { encoding: "utf8" });
    const [major, minor] = (r.stdout || "").trim().split(".").map(Number);
    if (r.status === 0 && major === 3 && minor >= 9) return [program, first];
    if (r.status === 0) older.push(`${program} is ${r.stdout.trim()}`);
  }
  return fail(`Forkproof's scripts need Python 3.9 or newer${older.length ? ` (${older.join(", ")})` : ", and none was found"}. Install it from https://www.python.org/downloads/ and run this again.`);
}

/** Every file of a folder with its content, without what Python and the system leave behind. */
function held(folder) {
  const out = new Map();
  const walk = at => {
    for (const e of readdirSync(at, { withFileTypes: true })) {
      if (e.name === "__pycache__" || e.name === ".DS_Store" || e.name.endsWith(".pyc")) continue;
      const p = join(at, e.name);
      if (e.isDirectory()) walk(p); else out.set(relative(folder, p), readFileSync(p));
    }
  };
  walk(folder);
  return out;
}
function same(a, b) {
  const x = held(a), y = held(b);
  return x.size === y.size && [...x].every(([name, data]) => y.get(name)?.equals(data));
}

const short = p => (p.startsWith(homedir() + sep) ? "~" + p.slice(homedir().length) : p);

/** What one place holds now: "" (no copy), "same" or "other" (another version, or somebody changed it). */
function there(key) {
  const to = join(PLACES[key][0], "forkproof");
  return !existsSync(to) ? "" : same(SKILL, to) ? "same" : "other";
}

function copyTo(key) {
  const [folder, who] = PLACES[key], to = join(folder, "forkproof"), now = there(key);
  if (now === "same") console.log(`there        ${short(to)}  (${who}): it is this version already`);
  else if (now) console.log(`left as is   ${short(to)}  (${who}): another version is there, or somebody changed it. "${CALL} update" says which, and "${CALL} update --apply" renews it`);
  else {
    mkdirSync(folder, { recursive: true });
    cpSync(SKILL, to, { recursive: true, filter: f => !["__pycache__", ".DS_Store"].includes(basename(f)) });
    console.log(`installed    ${short(to)}  (${who})`);
  }
  return now !== "other";
}

function install(args) {
  if (args.includes("--help") || args.some(a => !(a in PLACES))) {
    console.log(`${CALL} install          copy the skill to both folders\n${Object.entries(PLACES).map(([k, [at, who]]) => `${CALL} install ${k.padEnd(8)} only ${at}  (${who})`).join("\n")}\n\nA copy that is already there is never written over.`);
    process.exit(args.includes("--help") ? 0 : 1);
  }
  const fine = (args.length ? args : Object.keys(PLACES)).map(copyTo).every(Boolean);
  console.log(`\nClose and open your AI again, then write in the folder of your own app: "use the forkproof skill. I want to build ..."`);
  process.exit(fine ? 0 : 1);
}

const SKIP = new Set(["node_modules", "lib", "out", "cache", "artifacts", "dependencies"]);
const folders = at => { try { return readdirSync(at, { withFileTypes: true }).filter(e => e.isDirectory() && !e.name.startsWith(".") && !SKIP.has(e.name)).map(e => join(at, e.name)); } catch { return []; } };
const holdsSolidity = (at, deep = 6) => existsSync(at) && (readdirSync(at).some(n => n.endsWith(".sol")) || (deep > 0 && folders(at).some(d => holdsSolidity(d, deep - 1))));
const configured = at => existsSync(join(at, "foundry.toml")) || readdirSync(at).some(n => /^hardhat\.config\.[cm]?[jt]s$/.test(n));
const plain = at => ["src", "contracts"].some(d => holdsSolidity(join(at, d)));
const under = (at, test, deep = 3) => folders(at).flatMap(d => test(d) ? [d] : deep > 1 ? under(d, test, deep - 1) : []);
/** Where the Solidity projects are: the folder itself (Foundry, Hardhat, or plain contracts in `src` or `contracts`), or
    the ones below it, as in a repository with `packages/contracts`. */
function projects(at) {
  if (configured(at)) return [at];
  const below = under(at, configured);
  const own = below.some(d => ["src", "contracts"].some(n => (d + sep).startsWith(join(at, n) + sep)));       // contracts/foundry.toml
  if (plain(at) && !own) return [at];
  return below.length ? below : under(at, plain);
}

const ADD_HELP = `${CALL} add [project]      add Forkproof to a project (default: the folder you are in)

It shows every file it would write, asks once, writes them, and opens the review app on your contracts.
Your repository stays as you organised it: it changes, moves and copies no contract, no test and no document, and writes
over no file. Its own files go into .forkproof/. Your code stays on this machine.

  --yes         do not ask (an AI uses this after the person said yes)
  --no-app      do not open the review app at the end
  --no-skill    add nothing to the folders of your AI, only to the project
  --ci          also the workflow that runs the checks on GitHub
  --auditors    also the page an auditor reads first
  --documents docs/audit            the folder for the audit documents you do not have yet (default: audit/)
  --kit HostileTokens,GasMeter      also these parts of the test kit, in a project that has its own tests
  --kit-to test/mocks               where to put them
  --no-kit, --no-rules, --no-audit, --no-gate      leave one part out`;

async function add(args) {
  if (args.includes("--help") || args.includes("-h")) { console.log(ADD_HELP); return; }
  const own = ["--yes", "-y", "--no-app", "--no-skill"], passed = ["--ci", "--auditors", "--no-kit", "--no-rules", "--no-audit", "--no-gate"];
  // an option with a value takes the word after it: `--kit` only one that reads like parts of the kit
  const valued = { "--documents": /^[^-]/, "--kit-to": /^[^-]/, "--kit": /^[A-Z]\w*(,[A-Z]\w*)*$/ }, words = [];
  for (let i = 0; i < args.length; i++) words.push(valued[args[i]]?.test(args[i + 1] ?? "") ? `${args[i]}=${args[++i]}` : args[i]);
  passed.push(...words.filter(w => valued[w.split("=")[0]] && (w.includes("=") || w === "--kit")));
  const flags = words.filter(a => a.startsWith("-")), paths = words.filter(a => !a.startsWith("-")), odd = flags.find(f => !own.includes(f) && !passed.includes(f));
  if (odd || paths.length > 1) fail(`${odd ? `There is no option "${odd}".` : "Name one project."}\n\n${ADD_HELP}`);
  const yes = flags.includes("--yes") || flags.includes("-y"), at = resolve(paths[0] ?? ".");
  if (!existsSync(at)) fail(`There is no folder ${at}.`);
  const [program, first] = python();
  const script = (skill, name, more, how) => spawnSync(program, [...first, join(skill, "scripts", name), ...more], { env: { ...process.env, PYTHONDONTWRITEBYTECODE: "1" }, encoding: "utf8", ...how });

  const found = projects(at), has = found[0] === at, others = has ? [] : found;
  if (others.length) fail(`The contracts are not in this folder, they are in ${others.length === 1 ? "this one" : "these"}:\n${others.map(d => `  ${CALL} add ${relative(process.cwd(), d) || "."}`).join("\n")}`);
  const keys = flags.includes("--no-skill") ? [] : Object.keys(PLACES), wanted = keys.filter(k => !there(k)), extra = flags.filter(f => passed.includes(f));
  console.log(`Forkproof ${VERSION}, for ${short(at)}\n`);
  if (has) {
    const look = script(SKILL, "init.py", [at, "--dry-run", ...extra]);
    if (look.status !== 0) fail(look.stderr || look.stdout);
    console.log(`In your project. No contract and no test of yours is changed:\n\n${look.stdout.trimEnd()}\n`);
    if (/^0 to write/m.test(look.stdout) && !wanted.length) console.log("Everything is there already.\n");
  } else console.log("There is no contract in this folder yet, so only your AI gets the skill. It sets the project up with you.\n");
  if (wanted.length) console.log(`For your AI, on this computer:\n\n${wanted.map(k => `would write  ${short(join(PLACES[k][0], "forkproof"))}  (${PLACES[k][1]})`).join("\n")}\n`);

  if (!yes) {
    if (!process.stdin.isTTY) fail(`Nothing was written. To write these files: ${CALL} add${paths[0] ? " " + paths[0] : ""} --yes${extra.map(f => " " + f).join("")}`);
    const ask = createInterface({ input: process.stdin, output: process.stdout });
    const said = (await ask.question("Go on? [Y/n] ")).trim().toLowerCase();
    ask.close();
    if (said && !["y", "yes"].includes(said)) { console.log("Nothing was written."); return; }
    console.log("");
  }
  keys.forEach(copyTo);
  if (has) {
    // from the copy that stays on this computer: npx may empty its own folder, and .forkproof/check.sh notes where the skill is
    const stays = SKILL.startsWith(realpathSync(at) + sep) ? SKILL : keys.filter(k => there(k) === "same").map(k => join(PLACES[k][0], "forkproof"))[0] ?? SKILL;
    const done = script(stays, "init.py", [at, ...extra]);
    if (done.status !== 0) fail(done.stderr || done.stdout);
    console.log(`${done.stdout.match(/^(\d+) written/m)?.[1] ?? "0"} files added to your project.`);
  }
  console.log(`\nNow open your AI in ${at === process.cwd() ? "this folder" : short(at)} (close it first if it was open) and write:\n\n  ${has
    ? "Use the forkproof skill. Tell me where my contracts stand, the worst problem first. Do not change the contracts."
    : "Use the forkproof skill. I want to build ..."}\n`);
  if (has && !flags.includes("--no-app")) run("review.py", [at]);
}

/** One script of the skill, in this terminal. */
function run(name, args) {
  const [program, first] = python();
  const child = spawn(program, [...first, join(SKILL, "scripts", name), ...args], { stdio: "inherit", env: { ...process.env, PYTHONDONTWRITEBYTECODE: "1" } });
  for (const s of ["SIGINT", "SIGTERM"]) process.on(s, () => child.kill(s));      // Ctrl-C stops the app, which then says so itself
  child.on("error", e => fail(e.message));
  child.on("exit", (code, signal) => process.exit(code ?? (signal ? 1 : 0)));
}

const [command, ...args] = process.argv.slice(2);
if (command === "--version" || command === "-v") console.log(VERSION);
else if (!command || command === "help" || command === "--help" || command === "-h") help();
else if (command === "install") install(args);
else if (command === "add") await add(args);
else if (!Object.hasOwn(COMMANDS, command)) { help(); fail(`\nThere is no command "${command}".`); }
else run(COMMANDS[command][0], args);
