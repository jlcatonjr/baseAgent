// experiments/battery/compare_common.mjs — the helpers shared by the G-STD comparison scripts
// (compare_cmd_native.mjs, compare_inguest_native.mjs, compare_inguest_python.mjs) and by the in-guest build gate
// (wasm/scripts/inguest-common.sh reads the import policy through importPolicyCheck).
//
// Reader: whoever maintains those scripts. A library: no CLI, no side effects on import.
//
// Contents: deterministic stub backends (promptDomain, makeCompareStub); the observer both legs share (makeObserver);
// report hygiene (scrubPaths, writeReport with its absolute-path leak guard); canon (key-sorted JSON, for exact field
// comparison); provenance helpers (sha256, fileSha, git); the flag parser (makeFlag); the hang guard (makeWatchdog:
// one child per seam/case batch under a wall-clock watchdog, --no-maglev); the in-guest-vs-native legs
// (record, nativeLeg, guestLeg, guestClean, COMPARED: shared by compare_inguest_native.mjs and
// compare_inguest_python.mjs, so both gates compare the same fields under the same pass rule); and the component
// import policy (loadImportPolicy, checkImports, importSurface) pinned in wasm/allowlists/component-model-guest.json.
//
// What the import check is (W1/W5): the DECLARED surface read off the binary with `wasm-tools component wit`
// (Layer 1/2). It says nothing about denial: a policy_denied interface is imported and its use is refused by the
// host's WASI shim (Layer 5).
import { createHash } from "node:crypto";
import { existsSync, readFileSync, mkdirSync, writeFileSync, mkdtempSync, rmSync } from "node:fs";
import { execFileSync, spawnSync } from "node:child_process";
import { tmpdir } from "node:os";
import { resolve, dirname, relative, join } from "node:path";
import { fileURLToPath } from "node:url";
import { runNativeAugmented } from "./native_augmented_host.mjs";
import { runInGuestCell } from "./inguest_cell.mjs";

export const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
const HOME = process.env.HOME || "";

export const sha256 = (buf) => createHash("sha256").update(buf).digest("hex");
export const fileSha = (p) => (existsSync(p) ? sha256(readFileSync(p)) : null);
export function git(args) { try { return execFileSync("git", args, { cwd: ROOT, encoding: "utf8" }).trim(); } catch { return null; } }

// Key-sorted JSON: two values compare equal iff canon() strings are equal (object key order ignored).
export const canon = (v) => JSON.stringify(v, (k, x) => (x && typeof x === "object" && !Array.isArray(x)
  ? Object.fromEntries(Object.keys(x).sort().map((kk) => [kk, x[kk]])) : x));

// `--name value` flag reader over argv (default process.argv): flag("steps", "40").
export const makeFlag = (argv = process.argv) => (k, d) => { const i = argv.indexOf("--" + k); return i > -1 ? argv[i + 1] : d; };

// Rewrite absolute paths under the repo root (-> repo-relative) and $HOME (-> "~") in every string.
export function scrubPaths(v) {
  if (typeof v === "string") {
    let t = v.split(ROOT + "/").join("").split(ROOT).join(".");
    if (HOME) t = t.split(HOME + "/").join("~/").split(HOME).join("~");
    return t;
  }
  if (Array.isArray(v)) return v.map(scrubPaths);
  if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([k, x]) => [scrubPaths(k), scrubPaths(x)]));
  return v;
}

// Scrub, then write the report as pretty JSON. Path-leak guard: if an absolute repo/home path survives scrubbing,
// refuse to write and exit 2 (a report is committed data; it must not carry the operator's paths).
export function writeReport(outPath, report) {
  const text = JSON.stringify(scrubPaths(report), null, 2) + "\n";
  const leaks = [ROOT, HOME && HOME + "/"].filter((p) => p && text.includes(p));
  if (leaks.length) { console.error(`refusing to write ${relative(ROOT, outPath)}: absolute path(s) remain after scrubbing`); process.exit(2); }
  mkdirSync(dirname(outPath), { recursive: true });
  writeFileSync(outPath, text);
}

// The option count n (index seams) or the [lo,hi] range (zi) encoded in a host-rendered prompt.
export function promptDomain(prompt) {
  const z = /between (-?\d+) and (-?\d+) \(inclusive\)/.exec(prompt);
  if (z) return { kind: "range", lo: +z[1], hi: +z[2] };
  const m = /Choose one of (\d+) legal options/.exec(prompt);
  if (m) return { kind: "index", n: +m[1] };
  const n = prompt.split("\n").filter((l) => /^\d+: /.test(l)).length;
  return n > 0 ? { kind: "index", n } : null;
}

// Deterministic stub backend; `rec` hashes the prompt sequence and counts calls.
//   empty -> "" (every decision falls back to the rule)   last -> n-1 (zi: hi)
//   hash  -> sha256(prompt) mod n (zi: lo + sha256 mod (hi-lo+1)) — a valid answer keyed on the prompt bytes
export function makeCompareStub(kind) {
  const h = createHash("sha256");
  const rec = { calls: 0, unknownPrompts: 0, promptSha: null };
  const answer = (prompt) => {
    rec.calls++;
    h.update(prompt); h.update("\u0000");
    if (kind === "empty") return "";
    const d = promptDomain(prompt);
    if (!d) { rec.unknownPrompts++; return ""; }
    const width = d.kind === "range" ? d.hi - d.lo + 1 : d.n;
    if (!(width >= 1)) return "";
    let k;
    if (kind === "last") k = width - 1;
    else if (kind === "hash") k = Number(BigInt("0x" + sha256(prompt)) % BigInt(width));
    else throw new Error(`unknown stub ${kind}`);
    return String(d.kind === "range" ? d.lo + k : k);
  };
  const finish = () => { rec.promptSha = h.digest("hex"); return rec; };
  return { backend: { answer }, rec, finish };
}

// Observer shared by both legs: hashes the ASK lines in order, builds the n histogram, keeps the END line(s).
// A denied/malformed in-guest ask has no line; it hashes as "<none:kind>" and adds nothing to the histogram.
export function makeObserver() {
  const askH = createHash("sha256");
  const st = { nHist: {}, endLine: null, endLines: 0 };
  const observe = {
    ask(line, _prompt, _idx, meta) {
      const l = line ?? `<none:${meta && (meta.denied || meta.malformed) || "?"}>`;
      askH.update(l); askH.update("\n");
      if (line) { const n = line.trim().split(/\s+/)[1]; st.nHist[n] = (st.nHist[n] || 0) + 1; }
    },
    end(line) { st.endLine = line; st.endLines++; },
  };
  return { observe, st, digest: () => askH.digest("hex") };
}

// ---- in-guest vs native legs (G-STD v2 items 1-6) -----------------------------------------------------------------
// The fields compared EXACTLY between the native and the in-guest leg.
export const COMPARED = ["code", "endLine", "endLines", "metrics", "asks", "accepted", "fallbacks", "malformed", "calls",
  "unknownPrompts", "accN", "agree", "chanceSum", "nHist", "askSha", "promptSha"];

// One leg's comparable record: r = runNativeAugmented / runInGuestCell result, o = makeObserver(), rec = stub.finish().
export const record = (r, o, rec) => ({
  code: r.code, endLine: o.st.endLine, endLines: o.st.endLines, metrics: r.metrics, asks: r.asks, accepted: r.accepted,
  fallbacks: r.fallbacks, malformed: r.malformed, calls: rec.calls, unknownPrompts: rec.unknownPrompts,
  accN: r.accN, agree: r.agree, chanceSum: r.chanceSum, nHist: o.st.nHist, askSha: o.digest(), promptSha: rec.promptSha,
});

// Native leg: `cmd argv` over the stdio ASK protocol with a fresh stub + observer. -> { rec, observerErrors, stdinError, ms }
// stdinError (null, or the host's out.stdinError: a reply the binary never received) is kept out of `rec` so clean
// records are unchanged; every caller's ranOk must require !stdinError (fail closed: EPIPE hardening).
export async function nativeLeg(cmd, argv, stubKind) {
  const stub = makeCompareStub(stubKind), o = makeObserver();
  const t0 = process.hrtime.bigint();
  const r = await runNativeAugmented(cmd, argv, stub.backend, { observe: o.observe });
  const ms = Number(process.hrtime.bigint() - t0) / 1e6;
  return { rec: record(r, o, stub.finish()), observerErrors: r.observerErrors, stdinError: r.stdinError ?? null, ms };
}

// In-guest leg through inguest_cell.mjs runInGuestCell. `target` = a transpiled component dir (string or { dir }) or
// { instantiate }. Optional `wasi` = { take: () => calls, violations: (calls) => [...] }: when given, the WASI
// function-call counter is drained before the run and read after it, and guestOnly gains wasiCalls/wasiViolations
// (the Python gate's zero-socket/zero-filesystem evidence). -> { rec, guestOnly, ms, raw }
export async function guestLeg(target, args, stubKind, wasi = null) {
  const t = typeof target === "string" ? { dir: target } : target;
  const stub = makeCompareStub(stubKind), o = makeObserver();
  if (wasi) wasi.take();
  const t0 = process.hrtime.bigint();
  const r = await runInGuestCell({ ...t, args, backend: stub.backend, observe: o.observe });
  const ms = Number(process.hrtime.bigint() - t0) / 1e6;
  const guestOnly = { guestError: r.guestError, rebuildErrors: r.rebuildErrors, refusedMints: r.refusedMints,
    budgetDenied: r.budgetDenied, revokedDenied: r.revokedDenied, observerErrors: r.observerErrors,
    minted: r.minted, charged: r.charged, agentsAsking: Object.keys(r.perAgent).length };
  if (wasi) { const wasiCalls = wasi.take(); guestOnly.wasiCalls = wasiCalls; guestOnly.wasiViolations = wasi.violations(wasiCalls); }
  return { rec: record(r, o, stub.finish()), guestOnly, ms, raw: r };
}

// The in-guest-only fields that must be clean (plus wasiViolations, when the leg counted WASI calls).
export const guestClean = (g) => g.guestError === null && Object.keys(g.rebuildErrors).length === 0 && g.refusedMints === 0
  && g.budgetDenied === 0 && g.revokedDenied === 0 && g.observerErrors === 0
  && (g.wasiViolations === undefined || g.wasiViolations.length === 0);

// ---- hang guard: one child process per seam (or case) batch, under a wall-clock watchdog -------------------------
// Why a child, not a timer: the hang this guards against is a Node/V8 deadlock (the main thread blocked in
// NodePlatform::DrainTasks waiting on a Maglev compile job parked in a GC), which blocks the event loop, so an
// in-process timer never fires. The parent only spawns and merges (no heap pressure); each child re-runs the same
// script for ONE batch with BATCH_OUT_ENV set, skips the report, and writes its rows to a temp JSON file. A child
// past --cell-timeout seconds (default 900) is SIGKILLed and the run hard-fails (exit 2, no report written: a partial
// report must not overwrite a committed one) naming the last phase the child entered (lang, seam, seed, stub, leg),
// which it records synchronously to a file. Children run with --no-maglev (the measured mitigation) unless --maglev.
// --in-process restores the previous single-process loop. Test-only: BATTERY_COMPARE_TEST_HANG="k=v,..." makes a
// child block its main thread (Atomics.wait, like the deadlock) on entering the first phase matching every k=v.
export const BATCH_OUT_ENV = "BATTERY_COMPARE_BATCH_OUT";
export const BATCH_PHASE_ENV = "BATTERY_COMPARE_BATCH_PHASE";
export const TEST_HANG_ENV = "BATTERY_COMPARE_TEST_HANG";

// flag = makeFlag(); batchFlag = "seams" | "cases" (the flag a batch child is restricted to).
export function makeWatchdog(flag, batchFlag, argv = process.argv) {
  const child = !!process.env[BATCH_OUT_ENV];
  const inProcess = argv.includes("--in-process");
  const timeoutMs = Math.round(+flag("cell-timeout", "900") * 1000);
  if (!(timeoutMs > 0)) { console.error("--cell-timeout must be a positive number of seconds"); process.exit(2); }
  const inherited = process.execArgv.filter((a) => a !== "--no-maglev" && a !== "--maglev");
  const childNodeFlags = [...inherited, ...(argv.includes("--maglev") ? [] : ["--no-maglev"])];
  const hang = process.env[TEST_HANG_ENV] ? Object.fromEntries(process.env[TEST_HANG_ENV].split(",").map((kv) => kv.split("="))) : null;
  const wd = {
    child, supervise: !child && !inProcess,
    // Recorded in provenance (deterministic given the config).
    provenance: child || inProcess
      ? { mode: "in-process", nodeFlags: process.execArgv }
      : { mode: `child-per-${batchFlag.replace(/s$/, "")}`, timeoutMs, childNodeFlags },
    // Enter a phase: written synchronously (survives a later SIGKILL); a test hang blocks here.
    phase(p) {
      const line = Object.entries(p).map(([k, v]) => `${k}=${v}`).join(" ");
      if (process.env[BATCH_PHASE_ENV]) writeFileSync(process.env[BATCH_PHASE_ENV], line);
      if (hang && Object.entries(hang).every(([k, v]) => String(p[k]) === v)) Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0);
    },
    // Child: hand the batch's rows to the parent and exit (no report).
    emit(data) { writeFileSync(process.env[BATCH_OUT_ENV], JSON.stringify(data)); process.exit(0); },
    // Parent: run one batch in a child; returns its emitted data, or exits 2 naming the phase on a kill or failure.
    runBatch(item) {
      const tmp = mkdtempSync(join(tmpdir(), "compare-batch-"));
      const out = join(tmp, "out.json"), ph = join(tmp, "phase");
      try {
        const args = [];
        for (let i = 2; i < argv.length; i++) { if (argv[i] === "--" + batchFlag) { i++; continue; } args.push(argv[i]); }
        const r = spawnSync(process.execPath, [...childNodeFlags, argv[1], ...args, "--" + batchFlag, item],
          { stdio: ["ignore", "inherit", "inherit"], timeout: timeoutMs, killSignal: "SIGKILL",
            env: { ...process.env, [BATCH_OUT_ENV]: out, [BATCH_PHASE_ENV]: ph } });
        const last = existsSync(ph) ? readFileSync(ph, "utf8") : "none";
        if (r.error && r.error.code === "ETIMEDOUT") {
          console.error(`HANG: watchdog killed the ${batchFlag.replace(/s$/, "")} batch "${item}" after ${timeoutMs / 1000}s at phase: ${last} (hard fail, no retry, no report written)`);
          process.exit(2);
        }
        if (r.status !== 0 || !existsSync(out)) {
          console.error(`batch "${item}" failed (exit ${r.status}${r.signal ? " " + r.signal : ""}${r.error ? " " + r.error.code : ""}) at phase: ${last} (no report written)`);
          process.exit(2);
        }
        return JSON.parse(readFileSync(out, "utf8"));
      } finally { rmSync(tmp, { recursive: true, force: true }); }
    },
  };
  return wd;
}

// ---- component import policy (wasm/allowlists/component-model-guest.json) --------------------------------------
export const DEFAULT_IMPORT_POLICY = "wasm/allowlists/component-model-guest.json";

export function loadImportPolicy(path = DEFAULT_IMPORT_POLICY) {
  const abs = resolve(ROOT, path);
  return { path: relative(ROOT, abs), sha256: fileSha(abs), ...JSON.parse(readFileSync(abs, "utf8")) };
}

// The `world root` imports/exports of `wasm-tools component wit` output.
export function parseWorldWit(wit) {
  const world = /^world root \{([\s\S]*?)^\}/m.exec(wit);
  const imports = world ? [...world[1].matchAll(/^\s*import ([^;]+);/gm)].map((m) => m[1].trim()) : [];
  const exports = world ? [...world[1].matchAll(/^\s*export ([^;]+);/gm)].map((m) => m[1].trim()) : [];
  return { imports, exports };
}

// Check a surface against the policy. A language with a pinned set: every import must be in it. Any other language
// (none at present: endojs, js-guest and julia are now pinned too): every import other than `required` must match generic_pattern (decide + wasi:*).
// Returns the fields the compare reports record (unchanged shape) plus `mode`.
export function checkImports({ imports, exports }, lang, policy = loadImportPolicy()) {
  const pinned = policy.languages && policy.languages[lang];
  const required = policy.required || [];
  const generic = new RegExp(policy.generic_pattern);
  const hasDecide = required.every((r) => imports.includes(r));
  const outside = pinned
    ? imports.filter((i) => !pinned.imports.includes(i))
    : imports.filter((i) => !required.includes(i) && !generic.test(i));
  const worldImports = imports.filter((i) => (policy.forbidden_prefixes || []).some((p) => i.startsWith(p)));
  return { imports, exports, hasDecide, outside, worldImports,
    ok: hasDecide && outside.length === 0 && worldImports.length === 0 && exports.some((e) => e.startsWith("run:")),
    mode: pinned ? "pinned" : "generic" };
}

// Item 9: the component's surface read off the binary (wasm-tools component wit), checked against the policy.
// Result shape (as recorded in the reports): { imports, exports, hasDecide, outside, worldImports, ok } or { error }.
export function importSurface(component, lang, policy = loadImportPolicy()) {
  let wit;
  try { wit = execFileSync("wasm-tools", ["component", "wit", component], { encoding: "utf8" }); }
  catch (e) { return { error: `wasm-tools component wit failed: ${e.message.split("\n")[0]}` }; }
  const { mode, ...surf } = checkImports(parseWorldWit(wit), lang, policy);
  return surf;
}

// Build-time form for wasm/scripts/inguest-common.sh: check an IMPORTS.<seam>.wit file; returns { ok, mode, lines }.
export function importPolicyCheck(witPath, lang) {
  const r = checkImports(parseWorldWit(readFileSync(witPath, "utf8")), lang);
  const lines = [`import policy ${DEFAULT_IMPORT_POLICY} [${lang || "-"}: ${r.mode}]`];
  if (!r.hasDecide) lines.push("missing required import baseagent:model/decide@0.1.0");
  if (r.outside.length) lines.push(`outside the policy: ${r.outside.join(" ")}`);
  if (r.worldImports.length) lines.push(`forbidden world import: ${r.worldImports.join(" ")}`);
  if (!r.exports.some((e) => e.startsWith("run:"))) lines.push("no run export");
  return { ok: r.ok, mode: r.mode, lines };
}
