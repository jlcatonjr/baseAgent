// experiments/battery/compare_inguest_python.mjs — G-STD v2 gate for the PYTHON in-guest model component
// (python-schelling, python-sugarscape, python-zi): python-askline native (python3 models/ask_entry.py over stdio
// ASK lines) vs the SAME Python sources embedded by componentize-py in one model-guest component
// (wit-model/baseagent-model.wit; built by wasm/scripts/build-inguest-python.sh).
//
// Reader: the operator and the agents certifying the in-guest pairs (tmp/by-week/2026-W40/wasm-inguest-python.plan.md).
// Zero spend: stub backends only, no network, no key.
//
// Why a separate script: compare_inguest_native.mjs is keyed on NATIVE_AUGMENTED[`${lang}-native`] with one component
// per seam; python-askline lives in the staging registry (python_askline_registry.mjs), and one Python component
// serves all seams (the seam is an arg). `compare_inguest_native.mjs --lang python` delegates here. The compared
// fields, legs, observer, stubs and pass rule are the SAME code (compare_common.mjs COMPARED, record, nativeLeg,
// guestLeg, guestClean).
//
// Legs (per case, seed, stub; identical args `<registry args> --steps N --seed s`):
//   native:   PYTHON_ASKLINE_AUGMENTED["python-askline"][seam] through runNativeAugmented (stdio ASK lines)
//   in-guest: <dir>/transpiled/model/ through inguest_cell.mjs runInGuestCell (typed decider.ask -> rebuildAskLine ->
//             the SAME mediateAskLine).
// WASI for the in-guest leg: the no-op stub (wasm/harness/wasi-stub.mjs: no preopens, empty env/args) PLUS deny-only
// wasi:sockets/* entries (wasm/harness/wasi-sockets-deny.mjs), which that stub omits but jco destructures for
// componentize-py's full WASI surface (B6): instance-network traps; create-tcp/udp-socket and resolve-addresses
// return err access-denied. Every WASI FUNCTION
// import is wrapped with a call counter (resource classes are passed through unchanged; jco checks their identity).
// The gate requires zero socket and zero filesystem function calls during every run.
// Cases: schelling, sugarscape (--config ports, the registry's D7 pin), zi; plus sugarscape-inloop (--config inloop)
// unless --cases says otherwise.
// Compared EXACTLY (G-STD v2 items 1-6): code, END line + metrics, asks, accepted, fallbacks, malformed, backend calls,
// unknownPrompts, accN, agree, chanceSum, n histogram, sha256 over the ASK-line sequence, sha256 over the prompts.
// Item 7 PARITY: in-guest END under --no-ask == native END under the empty stub (no handle minted, no ask).
// Item 9 IMPORT SURFACE: read off the component with wasm-tools component wit and checked against the pinned python set
// in wasm/allowlists/component-model-guest.json (no baseagent:abm); the full list is recorded (Python: sockets + filesystem are IMPORTED; their denial is the shim, Layer 5).
// Item 8 PROVENANCE: commit + dirty files, node, python3 version, embedded sys.version (read from the component),
// sha256 of the component, transpiled cores, host files and staged sources, and the build record.
//
// Usage:
//   node experiments/battery/compare_inguest_python.mjs [--cases schelling,sugarscape,zi,sugarscape-inloop]
//        [--seeds 1,2,3] [--steps 40] [--stubs empty,last,hash] [--dir wasm/wasm-artifacts/inguest/python] [--out <json>]
//        [--cell-timeout <s>] [--maglev] [--in-process]
// Hang guard (compare_common.mjs makeWatchdog): each case runs in its own child (node --no-maglev unless --maglev) under
// a --cell-timeout watchdog (default 900 s); a hung child is killed and the run exits 2 naming its last phase
// (lang case seed stub leg). --in-process runs the old single-process loop. Results are unchanged either way.
// Exit: 0 all PASS; 1 any mismatch; 2 a missing artifact, a failed leg, a WASI-call violation, an import-surface
// violation, or a watchdog kill.
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { resolve, dirname, relative, join } from "node:path";
import { fileURLToPath } from "node:url";
import { runInGuestCell, loadModelGuest } from "./inguest_cell.mjs";
import { ROOT, fileSha, git, canon, makeFlag, makeCompareStub, writeReport, loadImportPolicy, importSurface as policySurface,
  nativeLeg, guestLeg as commonGuestLeg, guestClean, COMPARED, makeWatchdog } from "./compare_common.mjs";
import { PYTHON_ASKLINE_AUGMENTED } from "./python_askline_registry.mjs";
import { makeSocketsDeny } from "../../wasm/harness/wasi-sockets-deny.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));

const REG = PYTHON_ASKLINE_AUGMENTED["python-askline"];
const CASES = {
  schelling: REG.schelling,
  sugarscape: REG.sugarscape,                                                // --config ports (D7 pin)
  zi: REG.zi,
  "sugarscape-inloop": { ...REG.sugarscape, args: ["--seam", "sugarscape", "--config", "inloop"] },
};

// ---- WASI: the no-op stub + deny-only sockets, with per-run function-call counters ------------------------------
const WASI_CALLS = {};
const bump = (k) => { WASI_CALLS[k] = (WASI_CALLS[k] || 0) + 1; };
export const SOCKETS_DENY = makeSocketsDeny(bump);                         // wasm/harness/wasi-sockets-deny.mjs
function countWasi(imports) {
  const o = {};
  for (const [iface, obj] of Object.entries(imports)) {
    if (!iface.startsWith("wasi:")) { o[iface] = obj; continue; }
    o[iface] = {};
    for (const [k, v] of Object.entries(obj)) {
      o[iface][k] = (typeof v === "function" && !/^[A-Z]/.test(k)) ? (...a) => { bump(`${iface}#${k}`); return v(...a); } : v;
    }
  }
  return o;
}
let BASE_INSTANTIATE = null;
const instantiate = (imports) => BASE_INSTANTIATE(countWasi({ ...SOCKETS_DENY, ...imports }));
const takeCalls = () => { const c = { ...WASI_CALLS }; for (const k of Object.keys(WASI_CALLS)) delete WASI_CALLS[k]; return c; };
const wasiViolations = (calls) => Object.keys(calls).filter((k) => k.startsWith("wasi:sockets/") || k.startsWith("wasi:filesystem/"));

// ---- legs (compare_common.mjs; the in-guest leg also drains/reads the WASI call counter) --------------------------
const guestLeg = (args, stubKind) => commonGuestLeg({ instantiate }, args, stubKind, { take: takeCalls, violations: wasiViolations });

// Item 9 (compare_common.mjs importSurface against wasm/allowlists/component-model-guest.json, language "python"), plus
// the imported sockets/filesystem interfaces listed separately (their denial is the shim, Layer 5).
function importSurface(component, policy) {
  const s = policySurface(component, "python", policy);
  if (s.error) return s;
  return { imports: s.imports, exports: s.exports, hasDecide: s.hasDecide, outside: s.outside, worldImports: s.worldImports,
    sockets: s.imports.filter((i) => i.startsWith("wasi:sockets/")), filesystem: s.imports.filter((i) => i.startsWith("wasi:filesystem/")),
    ok: s.ok };
}

export async function main() {
  const flag = makeFlag();
  const cases = flag("cases", "schelling,sugarscape,zi,sugarscape-inloop").split(",");
  const seeds = flag("seeds", "1,2,3").split(",").map(Number);
  const steps = +flag("steps", "40");
  const stubs = flag("stubs", "empty,last,hash").split(",");
  const dir = resolve(ROOT, flag("dir", "wasm/wasm-artifacts/inguest/python"));
  const outPath = resolve(ROOT, flag("out", "Projects/LLMWorkflowReliabilityABM/data/inguest-vs-native/python.json"));
  const comp = resolve(dir, "model.component.wasm");
  const tdir = resolve(dir, "transpiled", "model");
  const cores = existsSync(tdir) ? readdirSync(tdir).filter((f) => f.endsWith(".wasm")).sort() : [];
  if (!existsSync(comp) || !cores.length) { console.error(`missing artifact: component=${existsSync(comp)} transpiled=${cores.length}`); process.exit(2); }
  for (const c of cases) if (!CASES[c]) { console.error(`unknown case ${c}`); process.exit(2); }
  BASE_INSTANTIATE = await loadModelGuest(relative(ROOT, tdir));

  // Embedded CPython, read from inside the component (diagnostic run; not a model run).
  const { wasiImports } = await import(new URL("../../wasm/harness/wasi-stub.mjs", import.meta.url).href);
  let sysVersion = null;
  try {
    const inst = await instantiate({ ...wasiImports, "baseagent:model/decide": { Decider: class {}, getDecider: () => { throw "revoked"; } } });
    sysVersion = inst.run(["--sys-version"]);
  } catch (e) { sysVersion = `error: ${e && e.message ? e.message : e}`; }
  const sysVersionWasiCalls = takeCalls();
  console.log(`embedded: ${sysVersion}`);

  const buildInfoPath = resolve(dir, "BUILD-INFO.json");
  const buildInfo = existsSync(buildInfoPath) ? JSON.parse(readFileSync(buildInfoPath, "utf8")) : null;
  const buildBuilt = buildInfo ? buildInfo.built ?? null : null;
  if (buildInfo) delete buildInfo.built;
  const relevant = ["models", "augment", "baseagent", "experiments/battery", "wasm/scripts", "wasm/inguest", "wit-model",
    "wasm/harness/wasi-stub.mjs", "wasm/harness/wasi-sockets-deny.mjs", "wasm/demo/decision-accuracy.mjs"];
  const dirtyFiles = (git(["status", "--porcelain", "--", ...relevant]) || "").split("\n").filter(Boolean);
  const hostFiles = ["native_augmented_host.mjs", "inguest_cell.mjs", "compare_inguest_python.mjs", "compare_cmd_native.mjs", "python_askline_registry.mjs", "compare_common.mjs"];
  const srcDir = resolve(dir, "src");
  const staged = [];
  const walk = (d) => { for (const f of readdirSync(d).sort()) { const p = join(d, f); if (statSync(p).isDirectory()) walk(p); else if (p.endsWith(".py")) staged.push(p); } };
  if (existsSync(srcDir)) walk(srcDir);
  // Staged copy == working-tree source (the in-guest leg ran the same bytes the native leg runs).
  const stagedVsTree = staged.map((p) => {
    const rel = relative(srcDir, p);
    const tree = rel === "guest_model.py" ? resolve(ROOT, "wasm/inguest/python/guest_model.py") : resolve(ROOT, rel);
    return { file: rel, same: fileSha(p) === fileSha(tree) };
  });
  const policy = loadImportPolicy();
  const surf = importSurface(comp, policy);
  const provenance = {
    commit: git(["rev-parse", "HEAD"]), dirty: dirtyFiles.length > 0, dirtyFiles, dirtyPaths: relevant,
    node: process.version, platform: `${process.platform}-${process.arch}`,
    python3: (() => { try { return execFileSync("python3", ["-c", "import sys;print(sys.version)"], { encoding: "utf8" }).trim(); } catch { return null; } })(),
    embeddedSysVersion: sysVersion, sysVersionWasiCalls,
    wasmTools: (() => { try { return execFileSync("wasm-tools", ["--version"], { encoding: "utf8" }).trim(); } catch { return null; } })(),
    host: Object.fromEntries(hostFiles.map((f) => [`experiments/battery/${f}`, fileSha(resolve(HERE, f))])),
    wasiShim: { path: "wasm/harness/wasi-stub.mjs", sha256: fileSha(resolve(ROOT, "wasm/harness/wasi-stub.mjs")), plus: { path: "wasm/harness/wasi-sockets-deny.mjs", sha256: fileSha(resolve(ROOT, "wasm/harness/wasi-sockets-deny.mjs")) } },
    buildInfo,
    artifacts: {
      component: { path: relative(ROOT, comp), sha256: fileSha(comp), bytes: statSync(comp).size },
      transpiled: Object.fromEntries(cores.map((f) => [`${relative(ROOT, tdir)}/${f}`, fileSha(resolve(tdir, f))])),
      stagedSources: staged.length, stagedAllMatchTree: stagedVsTree.every((s) => s.same),
      stagedMismatches: stagedVsTree.filter((s) => !s.same).map((s) => s.file),
    },
    importSurface: surf,
    importPolicy: { path: policy.path, sha256: policy.sha256, lang: "python", mode: policy.languages.python ? "pinned" : "generic" },
  };
  console.log(`${surf.ok ? "IMPORTS-OK " : "IMPORTS-BAD"} python: ${(surf.imports || []).length} imports; sockets=${(surf.sockets || []).length} filesystem=${(surf.filesystem || []).length}${surf.error ? " " + surf.error : ""}`);
  let errors = surf.ok ? 0 : 1;
  if (!provenance.artifacts.stagedAllMatchTree) { console.error(`staged sources differ from tree: ${provenance.artifacts.stagedMismatches.join(" ")} (rebuild)`); errors++; }

  const config = { substrate: "python-askline vs python-wasm-guest", cases, seeds, steps, stubs, dir: relative(ROOT, dir), wasi: "no-op stub + deny-only sockets" };
  const wd = makeWatchdog(flag, "cases");
  provenance.watchdog = wd.provenance;
  const results = [], parity = [], timing = [];
  let mismatches = 0;
  const errors0 = errors;                                     // surface/staging errors: counted once, in the parent
  if (wd.supervise) for (const cs of cases) {                 // one child per case; same rows, same order
    const b = wd.runBatch(cs);
    results.push(...b.results); parity.push(...b.parity); timing.push(...b.timing);
    mismatches += b.mismatches; errors += b.errors;
  }
  for (const cs of (wd.supervise ? [] : cases)) {
    const reg = CASES[cs];
    const natCmd = reg.cmd, natPre = reg.pre.map((p) => resolve(ROOT, p));
    for (const seed of seeds) {
      const tail = [...reg.args, "--steps", String(steps), "--seed", String(seed)];
      let nativeEmptyEnd = null;
      for (const stub of stubs) {
        wd.phase({ lang: "python", case: cs, seed, stub, leg: "native" });
        const n = await nativeLeg(natCmd, [...natPre, ...tail], stub);
        wd.phase({ lang: "python", case: cs, seed, stub, leg: "inguest" });
        const g = await guestLeg(tail, stub);
        if (stub === "empty") nativeEmptyEnd = n.rec.endLine;
        const diffs = COMPARED.filter((k) => canon(n.rec[k]) !== canon(g.rec[k]));
        const ranOk = n.rec.code === 0 && n.rec.endLines === 1 && n.observerErrors === 0 && !n.stdinError && guestClean(g.guestOnly);
        const pass = diffs.length === 0 && ranOk;
        if (!ranOk) errors++;
        if (diffs.length) mismatches++;
        results.push({ case: cs, seed, stub, pass, diffs, native: n.rec, inguest: g.rec, inguestOnly: g.guestOnly, ...(n.stdinError ? { nativeStdinError: n.stdinError } : {}) });
        timing.push({ case: cs, seed, stub, asks: n.rec.asks, msNative: Math.round(n.ms), msInGuest: Math.round(g.ms) });
        console.log(`${pass ? "PASS" : "FAIL"}  python ${cs.padEnd(17)} seed=${seed} stub=${stub.padEnd(5)} asks=${n.rec.asks}/${g.rec.asks}`
          + ` accepted=${n.rec.accepted}/${g.rec.accepted} acc=${n.rec.agree}/${n.rec.accN} handles=${g.guestOnly.minted}`
          + ` ms=${Math.round(n.ms)}/${Math.round(g.ms)}`
          + (diffs.length ? `  DIFF: ${diffs.join(",")}` : "")
          + (ranOk ? "" : `  LEG-ERROR native code=${n.rec.code} endLines=${n.rec.endLines}${n.stdinError ? ` stdinError=${n.stdinError}` : ""}; guest ${JSON.stringify(g.guestOnly)}`));
      }
      const stub = makeCompareStub("empty");
      wd.phase({ lang: "python", case: cs, seed, stub: "empty", leg: "parity" });
      takeCalls();
      const pr = await runInGuestCell({ instantiate, args: [...tail, "--no-ask"], backend: stub.backend });
      const pCalls = takeCalls();
      const ref = nativeEmptyEnd ?? (await nativeLeg(natCmd, [...natPre, ...tail], "empty")).rec.endLine;
      const pOk = pr.code === 0 && pr.asks === 0 && pr.minted === 0 && pr.endLine === ref && wasiViolations(pCalls).length === 0;
      if (!pOk) mismatches++;
      parity.push({ case: cs, seed, pass: pOk, noAskEnd: pr.endLine, nativeEmptyEnd: ref, asks: pr.asks, minted: pr.minted, guestError: pr.guestError, wasiCalls: pCalls });
      console.log(`${pOk ? "PASS" : "FAIL"}  python ${cs.padEnd(17)} seed=${seed} PARITY --no-ask == native empty  asks=${pr.asks} minted=${pr.minted}`);
    }
  }

  if (wd.child) wd.emit({ results, parity, timing, mismatches, errors: errors - errors0 });

  const allWasiCalls = {};
  for (const r of results) for (const [k, v] of Object.entries(r.inguestOnly.wasiCalls)) allWasiCalls[k] = (allWasiCalls[k] || 0) + v;
  const summary = { total: results.length, pass: results.filter((r) => r.pass).length, parityTotal: parity.length,
    parityPass: parity.filter((p) => p.pass).length, mismatches, errors, importSurfaceOk: surf.ok === true,
    wasiFunctionCallsAcrossRuns: allWasiCalls };
  const report = { schema: "inguest-vs-native/python/v1", config, provenance, summary, results, parity,
    caveat: "Behavioural equivalence of the Python in-guest model component (componentize-py 0.25.1, embedded CPython; jco transpile; V8, Layer 3) with python-askline (host CPython over stdio) under stub backends only. WASI = the no-op stub (no preopens, empty env) plus deny-only sockets. The component IMPORTS the full WASI 0.2 set, sockets and filesystem included (Layer-1 structural claim FALSE for Python); their denial is the host shim (Layer 5), and the gate shows no socket/filesystem function was called during any run. One instance holds every agent: no per-agent confinement (plan §6). In-guest accuracy is guest-reported. No Layer-4 bounds on node. The native leg's CPython (host) and the embedded CPython differ in patch version; exact equality is the evidence that this did not matter for these runs. Wall times under 'volatile' are incidental, not a benchmark.",
    volatile: { generated: new Date().toISOString(), buildBuilt, timing } };
  writeReport(outPath, report);
  console.log(`\n${summary.pass}/${summary.total} PASS  parity ${summary.parityPass}/${summary.parityTotal}  imports ${summary.importSurfaceOk ? "OK" : "BAD"}  mismatches=${mismatches} errors=${errors}  commit=${(provenance.commit || "?").slice(0, 7)}${provenance.dirty ? " (dirty)" : ""}`);
  console.log(`WASI function calls across all compared in-guest runs: ${JSON.stringify(allWasiCalls)}`);
  console.log(`report: ${outPath.startsWith(ROOT) ? relative(ROOT, outPath) : outPath}`);
  process.exit(errors ? 2 : mismatches ? 1 : 0);
}

if (import.meta.url === `file://${process.argv[1]}`) await main();
