#!/usr/bin/env node
// check-artifacts-fresh.mjs — READ-ONLY: are the operator-built WASM artifacts still built from today's sources?
//
// Every build script records, in <outdir>/BUILD-INFO.json (wasm/scripts/lib.sh write_build_info), the commit it built
// from, whether its sources were dirty, and the repo-relative source paths it reads. This compares each record with
// a target tree and reports RECORDED-SOURCE freshness: it can only see the sources a build recorded (plus the
// supplements below), never the toolchain, so FRESH means "no recorded source changed", not "bit-identical".
//
//   node wasm/scripts/check-artifacts-fresh.mjs [--repo DIR] [--artifacts DIR] [--ref REF] [--json]
//
//   --repo DIR       the git checkout whose history and tree are compared (default: this script's repository)
//   --artifacts DIR  the artifacts drop-zone to read (default: <repo>/wasm/wasm-artifacts). May be another checkout's:
//                    the BUILD-INFO files are only read, by absolute path
//   --ref REF        compare with commit REF (default: the working tree of --repo, uncommitted changes included)
//   --json           machine-readable output (each record carries `rebuild`: the command that rebuilds it, or null)
//
// States, highest precedence first (every state but FRESH makes the exit status 1; a usage error is 2):
//   UNREADABLE       the BUILD-INFO.json cannot be parsed
//   FRESH            no recorded source changed between the build's commit and the target
//   STALE            a recorded source was changed, added, renamed or deleted
//   DIRTY-BUILD      the build recorded sources_dirty: what it built is not in any commit, so it cannot be compared
//   UNKNOWN-COMMIT   the build's commit is not in this repository
//   UNVERIFIABLE     a recorded source is gitignored, so git cannot see its changes
//   IMPORT-GAP       a JS build's entry modules import a repository file outside its recorded sources
//   DEPENDENT-STALE  the build composes other builds' outputs, and one of those is not FRESH (or has no record)
//   UNTRACKED        (per file) a .wasm in the drop-zone that no BUILD-INFO claims
//
// Git runs with --no-optional-locks, so reading a checkout never takes its index lock (safe while that checkout is in
// use). Nothing is built, written or deleted. The rebuild list this prints is a snapshot: re-run it at merge time.
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, join, posix, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));

// Sources a build reads but does not record (found by review, 2026-10-23); checked as if recorded, and labelled.
const SUPPLEMENTS = {
  "endojs-inguest-endojs": ["wasm/endojs/package.json"],     // the ses pin is read from it (build-inguest-endojs.sh)
  "endojs-inguest-js": ["wasm/endojs/package.json"],
  "endojs-augmented": ["wasm/endojs/package.json"],
  "rust-inguest": ["wasm/rust-inguest/Cargo.lock"],
};
// The entry modules of each JS build, for the import-closure check.
const JS_ENTRIES = {
  "endojs-inguest-endojs": ["wasm/endojs-inguest/schelling.mjs", "wasm/endojs-inguest/sugarscape.mjs",
    "wasm/endojs-inguest/zi.mjs", "wasm/endojs-inguest/probe.mjs"],
  "endojs-inguest-js": ["wasm/endojs-inguest/schelling.mjs", "wasm/endojs-inguest/sugarscape.mjs",
    "wasm/endojs-inguest/zi.mjs", "wasm/endojs-inguest/probe.mjs"],
  "endojs-augmented": ["wasm/endojs/entry.mjs"],
};
// Builds that compose other builds' outputs (recorded as a gitignored path, which git cannot see).
const COMPOSES = { "inguest-wasmtime": ["inguest/c", "inguest/cpp", "inguest/rust", "inguest/julia",
  "probes/inguest/c", "probes/inguest/cpp", "probes/inguest/rust", "probes/inguest/python"] };
// Builds that compile hand-written copies of a port: a change to the port is an advisory, not STALE.
const COPIES_OF = { "julia-inguest": ["ports/julia"] };
// The script that writes artifacts no BUILD-INFO records, by path prefix (relative to the drop-zone). Since 2026-10-23
// these scripts write records too, so this names the script only for artifacts built before then.
const UNTRACKED_BY = [["ccpp-", "wasm/scripts/build-ccpp.sh"], ["cxx-", "wasm/scripts/build-cxx.sh"],
  ["rust-augmented", "wasm/scripts/build-rust.sh"], ["python-augmented", "wasm/scripts/build-python.sh"],
  ["julia-dga-", "wasm/scripts/build-julia-component.sh"], ["endojs-probe", "wasm/endojs/BUILD.md (manual)"],
  ["probes/inguest/", "wasm/probes/inguest/build-probes.sh"]];
// The command that rebuilds each record's directory (relative to the drop-zone).
const REBUILD = {
  "cmd/c": "bash wasm/scripts/build-cmd-c.sh", "cmd/cpp": "bash wasm/scripts/build-cmd-cpp.sh",
  "cmd/rust": "bash wasm/scripts/build-cmd-rust.sh", "cmd/probe": "bash wasm/scripts/build-deny-probe.sh",
  "endojs-augmented-transpiled": "bash wasm/scripts/build-endojs.sh",
  "inguest-test": "bash wasm/scripts/build-inguest-test.sh",
  "inguest/c": "bash wasm/scripts/build-inguest-c.sh", "inguest/cpp": "bash wasm/scripts/build-inguest-cpp.sh",
  "inguest/rust": "bash wasm/scripts/build-inguest-rust.sh", "inguest/python": "bash wasm/scripts/build-inguest-python.sh",
  "inguest/julia": "bash wasm/scripts/build-inguest-julia.sh",
  "inguest/endojs": "bash wasm/scripts/build-inguest-endojs.sh   (one run builds inguest/endojs and inguest/js)",
  "inguest/js": "bash wasm/scripts/build-inguest-endojs.sh   (one run builds inguest/endojs and inguest/js)",
  "inguest-wasmtime": "bash wasm/scripts/build-inguest-wasmtime.sh   (last: after the inguest builds and wasm/probes/inguest/build-probes.sh)",
  "rust-augmented-transpiled": "bash wasm/scripts/build-rust.sh", "ccpp-augmented-transpiled": "bash wasm/scripts/build-ccpp.sh",
  "cxx-augmented-transpiled": "bash wasm/scripts/build-cxx.sh", "python-augmented-transpiled": "bash wasm/scripts/build-python.sh",
  "julia-dga-augmented-transpiled": "bash wasm/scripts/build-julia-component.sh",
  "probes/inguest/c": "bash wasm/probes/inguest/build-probes.sh c", "probes/inguest/cpp": "bash wasm/probes/inguest/build-probes.sh cpp",
  "probes/inguest/rust": "bash wasm/probes/inguest/build-probes.sh rust",
  "probes/inguest/python": "bash wasm/probes/inguest/build-probes.sh python",
};

function usage(msg) { console.error(`check-artifacts-fresh: ${msg}`); process.exit(2); }
const args = process.argv.slice(2);
const opt = (name) => { const i = args.indexOf(name); if (i < 0) return null; const v = args[i + 1]; if (!v || v.startsWith("--")) usage(`${name} needs a value`); return v; };
for (const a of args) if (a.startsWith("--") && !["--repo", "--artifacts", "--ref", "--json"].includes(a)) usage(`unknown option ${a}`);
const REPO = resolve(opt("--repo") ?? join(HERE, "..", ".."));
const ART = resolve(opt("--artifacts") ?? join(REPO, "wasm", "wasm-artifacts"));
const REF = opt("--ref");
const JSON_OUT = args.includes("--json");
if (!existsSync(ART)) usage(`no artifacts directory at ${ART}`);

const git = (a, { ok = false } = {}) => {
  try { return execFileSync("git", ["--no-optional-locks", "-C", REPO, ...a], { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }); }
  catch (e) { if (ok) return null; usage(`git ${a.join(" ")} failed: ${String(e.stderr || e.message).trim()}`); }
};
if (REF && git(["rev-parse", "--verify", "--quiet", `${REF}^{commit}`], { ok: true }) === null) usage(`--ref ${REF} is not a commit`);

function walk(dir, out = []) {
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    if (e.name === "node_modules") continue;
    const p = join(dir, e.name);
    if (e.isDirectory()) walk(p, out); else out.push(p);
  }
  return out;
}
const files = walk(ART);
const rel = (p) => relative(ART, p).split(sep).join("/");
const infos = files.filter((p) => p.endsWith(`${sep}BUILD-INFO.json`)).sort();

// --- reading the target tree: the working tree, or commit REF ----------------------------------------------------
const readTarget = (path) => {
  if (!REF) { const f = resolve(REPO, path); return existsSync(f) && statSync(f).isFile() ? readFileSync(f, "utf8") : null; }
  return git(["show", `${REF}:${path}`], { ok: true });
};
const inTarget = (path) => (REF ? git(["cat-file", "-e", `${REF}:${path}`], { ok: true }) !== null
  : git(["ls-files", "--error-unmatch", "--", path], { ok: true }) !== null);

// --- import closure (relative specifiers; bare and node: specifiers are packages) -------------------------------
// Block comments are dropped; line comments are kept, so a commented-out import can only add a gap (the safe side).
function importClosure(entries) {
  const seen = new Set(), missing = new Set(), todo = [...entries];
  while (todo.length) {
    const f = todo.pop();
    if (seen.has(f)) continue;
    let src = readTarget(f), at = f;
    for (const ext of [".mjs", ".js"]) if (src === null && !f.endsWith(ext)) { src = readTarget(f + ext); if (src !== null) at = f + ext; }
    if (src === null) { missing.add(f); continue; }
    seen.add(at);
    src = src.replace(/\/\*[\s\S]*?\*\//g, "");
    const specs = [...src.matchAll(/(?:\bimport\b[^"'`;]*?\bfrom\s*|\bimport\s*\(?\s*|\bexport\b[^"'`;]*?\bfrom\s*)["'`]([^"'`]+)["'`]/g),
      ...src.matchAll(/new\s+URL\(\s*["'`]([^"'`]+)["'`]\s*,\s*import\.meta\.url/g)].map((m) => m[1]);
    for (const spec of specs) if (spec.startsWith(".")) todo.push(posix.normalize(posix.join(posix.dirname(at), spec)));
  }
  return { files: [...seen], missing: [...missing] };
}
const under = (path, roots) => roots.some((r) => path === r || path.startsWith(r.replace(/\/$/, "") + "/"));

// --- one record ---------------------------------------------------------------------------------------------
// State precedence, highest first: UNREADABLE, UNKNOWN-COMMIT, STALE, IMPORT-GAP, DIRTY-BUILD, UNVERIFIABLE,
// DEPENDENT-STALE, FRESH. Every reason found is also listed in the notes.
function check(infoPath) {
  const dir = rel(dirname(infoPath));
  const r = { dir, lang: "?", commit: null, state: "FRESH", changes: [], notes: [], supplements: [], claims: [] };
  let info;
  try { info = JSON.parse(readFileSync(infoPath, "utf8")); } catch (e) { r.state = "UNREADABLE"; r.notes.push(`unreadable BUILD-INFO.json: ${e.message}`); return r; }
  Object.assign(r, { lang: info.lang ?? "?", commit: info.commit ?? null,
    claims: Object.keys(info.sha256 || {}).map((f) => rel(resolve(dirname(infoPath), f))) });
  const sources = [...(info.sources || [])];
  for (const s of SUPPLEMENTS[info.lang] || []) if (inTarget(s)) { sources.push(s); r.supplements.push(s); }
  if (!info.commit || git(["cat-file", "-e", `${info.commit}^{commit}`], { ok: true }) === null) {
    r.state = "UNKNOWN-COMMIT"; r.notes.push(`commit ${info.commit ?? "(none)"} is not in ${REPO}`); return r;
  }
  const ignored = sources.filter((s) => git(["check-ignore", "-q", "--", s], { ok: true }) !== null);
  const visible = sources.filter((s) => !ignored.includes(s));
  if (visible.length) {
    r.changes = git(["diff", "--name-status", "-M", info.commit, ...(REF ? [REF] : []), "--", ...visible]).split("\n").filter(Boolean);
    if (!REF) {   // the working tree also counts files git does not track yet
      const added = git(["ls-files", "--others", "--exclude-standard", "--", ...visible]).split("\n").filter(Boolean);
      r.changes.push(...added.map((f) => `?\t${f}`));
    }
  }
  if (COPIES_OF[info.lang]) {
    const drift = git(["diff", "--name-only", info.commit, ...(REF ? [REF] : []), "--", ...COPIES_OF[info.lang]]).split("\n").filter(Boolean);
    if (drift.length) r.notes.push(`advisory: ${COPIES_OF[info.lang].join(", ")} changed (${drift.length} files); this build compiles hand-written copies, so check they still match`);
  }
  let gap = false;
  if (JS_ENTRIES[info.lang]) {
    const { files: reached, missing } = importClosure(JS_ENTRIES[info.lang]);
    const outside = reached.filter((f) => !under(f, sources));
    if (outside.length) { gap = true; r.notes.push(`imports outside the recorded sources: ${outside.join(", ")}`); }
    if (missing.length) { gap = true; r.notes.push(`imports that resolve to no file: ${missing.join(", ")}`); }
  }
  if (info.sources_dirty) r.notes.push("built from uncommitted sources (sources_dirty: true)");
  if (ignored.length) r.notes.push(`gitignored source(s), not comparable by git: ${ignored.join(", ")}`);
  r.state = r.changes.length ? "STALE" : gap ? "IMPORT-GAP" : info.sources_dirty ? "DIRTY-BUILD" : ignored.length ? "UNVERIFIABLE" : "FRESH";
  return r;
}

const results = infos.map(check);
const byDir = Object.fromEntries(results.map((r) => [r.dir, r]));
for (const r of results) {   // a composing build is only as fresh as its parts; a part with no record is not FRESH
  const bad = (COMPOSES[r.lang] || []).filter((d) => !byDir[d] || byDir[d].state !== "FRESH");
  if (bad.length && (r.state === "FRESH" || r.state === "UNVERIFIABLE")) r.state = "DEPENDENT-STALE";
  if (bad.length) r.notes.push(`composes parts that are not FRESH: ${bad.map((d) => (byDir[d] ? d : `${d} (no BUILD-INFO)`)).join(", ")}`);
}
const claimed = new Set(results.flatMap((r) => r.claims));
const recordDirs = results.map((r) => r.dir);
const untracked = files.map(rel).filter((f) => f.endsWith(".wasm") && !claimed.has(f) && !under(f, recordDirs)).sort();

const notFresh = results.filter((r) => r.state !== "FRESH");
// the command that rebuilds each record, for a person to read. A script must NOT run commands taken from this output
// (it is data): tmp/operator/api-stack-4-wasm-rebuild.sh keeps its own fixed list and uses this output only to learn
// which records are stale. The in-guest Endo.js and JS records share one build; inguest-wasmtime runs last.
for (const r of results) r.rebuild = REBUILD[r.dir] ? REBUILD[r.dir].split("   (")[0] : null;
if (JSON_OUT) {
  console.log(JSON.stringify({ repo: REPO, artifacts: ART, target: REF ?? "working tree", results, untracked }, null, 2));
} else {
  console.log(`Recorded-source freshness of ${ART}\n  against ${REF ? `commit ${REF}` : "the working tree"} of ${REPO}\n`);
  for (const r of results) {
    console.log(`${r.state.padEnd(16)} ${r.dir}  (${r.lang}, built from ${String(r.commit).slice(0, 8)})`);
    if (r.changes.length) console.log(`                 ${r.changes.length} changed: ${r.changes.slice(0, 6).map((c) => c.replace(/\t/g, " ")).join("; ")}${r.changes.length > 6 ? "; ..." : ""}`);
    if (r.supplements.length) console.log(`                 also checked (not recorded by the build): ${r.supplements.join(", ")}`);
    for (const n of r.notes) console.log(`                 ${n}`);
  }
  if (untracked.length) {
    const groups = new Map();   // by directory: a transpiled build is many core*.wasm files
    for (const f of untracked) { const d = f.includes("/") ? f.slice(0, f.lastIndexOf("/") + 1) : f; groups.set(d, (groups.get(d) || 0) + 1); }
    console.log("\nUNTRACKED (no BUILD-INFO records their sources, so their freshness is unknown):");
    for (const [d, n] of groups) {
      const by = UNTRACKED_BY.find(([p]) => d.startsWith(p));
      console.log(`  ${(d + (d.endsWith("/") ? ` (${n} .wasm)` : "")).padEnd(46)} ${by ? by[1] : ""}`);
    }
  }
  if (notFresh.length) {
    console.log("\nRebuild (operator; a snapshot, so re-run this check at merge time):");
    for (const r of notFresh) console.log(`  ${r.dir.padEnd(28)} ${REBUILD[r.dir] ?? "(see the build script that writes it)"}`);
  }
  console.log(`\n${results.length - notFresh.length} of ${results.length} records FRESH; ${untracked.length} untracked artifact(s).`);
}
process.exit(notFresh.length || untracked.length ? 1 : 0);
