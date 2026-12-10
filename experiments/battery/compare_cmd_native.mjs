// experiments/battery/compare_cmd_native.mjs — P0-CMD-COMPARE: native port vs the SAME port compiled to a
// wasm32-wasip1 COMMAND module, both driven through runNativeAugmented (the unchanged stdio ASK protocol).
//
// Reader: the operator and the agents building the P0-CMD-* legs (C, Rust, C++). Zero spend: stub backends
// only, no network, no key.
//
// What it shows: whether the command module reproduces the native binary's behaviour EXACTLY with the
// model held fixed (same source commit, same args, same host mediation). What it does NOT show: any
// confinement property. By default the cmd leg runs under node:wasi via wasi_cmd_runner.mjs, and node:wasi
// is not a sandbox (Node docs). Engine: V8 (Layer 3); no Layer-4 bounds.
// --runner wasmtime (P0-WASMTIME) runs the cmd leg under the wasmtime CLI instead, with the pinned grant and
// limits of wasmtime_cmd_runner.mjs (no preopens, empty env, no network; fuel, timeout, memory cap). That
// leg is still a BEHAVIOURAL comparison; the grant's denials are evidenced separately by
// test_deny_probe.mjs. Neither runner makes a structural (Layer 1/2, WIT) claim: these are core modules.
// --check-imports (optional pre-check, P0-WASI-ALLOWLIST) verifies each seam's .wasm imports against
// wasm/allowlists/cmd-wasip1.json before any leg runs; a module outside its list aborts with exit 2.
//
// Legs (per language L, seam S, seed, stub):
//   native: NATIVE_AUGMENTED[`${L}-native`][S]  (cmd/pre/args resolved repo-relative, as paid_cell.mjs does)
//   cmd:    cmd = process.execPath, pre = [wasi_cmd_runner.mjs, <wasm-dir>/<S>.wasm], SAME registry args
//           (--runner wasmtime: cmd = wasmtime, argv = run <pinned flags> --argv0 <S> <S>.wasm, SAME args)
// Stubs (each reads n, or lo/hi for zi, from the host-rendered prompt):
//   empty -> "" (every decision falls back to the rule)
//   last  -> n-1 (zi: hi)
//   hash  -> sha256(prompt) mod n (zi: lo + sha256 mod (hi-lo+1)) — a valid answer keyed on the prompt bytes
// Compared EXACTLY: exit code, the END line (bytes) and its parsed metrics, asks, accepted, fallbacks,
// malformed, backend calls, accN, agree, chanceSum, the n histogram, sha256 over the ASK-line sequence and
// sha256 over the prompt sequence. Provenance: git commit + dirty flag, node version, sha256 of each
// .wasm, native binary and the runner, plus the cmd build record if present.
//
// Report (JSON): config, provenance, summary, results, caveat, volatile. Everything except the top-level
// "volatile" section is a deterministic function of the commit, the artifacts and the config, so two
// runs on the same tree give byte-identical output outside "volatile". "volatile" holds the only fields
// that vary between runs: the generation time, the build time from BUILD-INFO.json, and the per-run wall
// times (ms). provenance.dirty is false (and the summary line omits "(dirty)") only when git reports no
// change under the relevant paths. Before writing, every string is scrubbed: absolute paths under the repo
// root become repo-relative and the home directory becomes "~"; the write is refused if any remain.
//
// Usage:
//   node experiments/battery/compare_cmd_native.mjs --lang c [--seams schelling,sugarscape,zi]
//        [--seeds 1,2,3] [--steps 40] [--stubs empty,last,hash] [--wasm-dir wasm/wasm-artifacts/cmd/c]
//        [--out Projects/LLMWorkflowReliabilityABM/data/cmd-vs-native/c.json]
//        [--runner node|wasmtime]   (default node; wasmtime's default --out is .../<lang>-wasmtime.json)
//        [--check-imports [--allowlist wasm/allowlists/cmd-wasip1.json]]
//        [--cell-timeout <s>] [--maglev] [--in-process]
// Hang guard (compare_common.mjs makeWatchdog): each seam runs in its own child (node --no-maglev unless --maglev) under
// a --cell-timeout watchdog (default 900 s); a hung child is killed and the run exits 2 naming its last phase
// (lang seam seed stub leg). --in-process runs the old single-process loop. Results are unchanged either way.
// Exit: 0 all PASS; 1 any mismatch; 2 a missing artifact, a leg that failed to run, or a watchdog kill.
import { existsSync, readFileSync } from "node:fs";
import { resolve, dirname, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { NATIVE_AUGMENTED, runNativeAugmented } from "./native_augmented_host.mjs";
import { wasmtimeInvocation, wasmtimeVersion, wasmtimeFlags, resolveWasmtime } from "./wasmtime_cmd_runner.mjs";
import { checkModule, loadAllowlist, DEFAULT_ALLOWLIST } from "./check_wasi_allowlist.mjs";
import { ROOT, fileSha, git, canon, makeFlag, makeCompareStub, makeObserver, writeReport, makeWatchdog } from "./compare_common.mjs";

// Re-exported for existing importers (test_python_askline.mjs and others import these from here).
export { makeCompareStub, scrubPaths, promptDomain } from "./compare_common.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const RUNNER = resolve(HERE, "wasi_cmd_runner.mjs");
const WT_RUNNER = resolve(HERE, "wasmtime_cmd_runner.mjs");

const resolveReg = (reg) => ({
  cmd: reg.cmd.includes("/") ? resolve(ROOT, reg.cmd) : reg.cmd,
  pre: reg.pre.map((p) => (p.includes("/") ? resolve(ROOT, p) : p)),
  args: reg.args || [],
});

// One leg: run through runNativeAugmented with an observer that hashes the ASK lines and keeps the END line.
async function runLeg(cmd, argv, stubKind) {
  const stub = makeCompareStub(stubKind), o = makeObserver();
  const t0 = process.hrtime.bigint();
  const r = await runNativeAugmented(cmd, argv, stub.backend, { observe: o.observe });
  const ms = Number(process.hrtime.bigint() - t0) / 1e6;
  const rec = stub.finish();
  return {
    record: {
      code: r.code, endLine: o.st.endLine, endLines: o.st.endLines, metrics: r.metrics, asks: r.asks, accepted: r.accepted,
      fallbacks: r.fallbacks, malformed: r.malformed, observerErrors: r.observerErrors, calls: rec.calls, unknownPrompts: rec.unknownPrompts,
      accN: r.accN, agree: r.agree, chanceSum: r.chanceSum, nHist: o.st.nHist, askSha: o.digest(), promptSha: rec.promptSha,
    },
    stdinError: r.stdinError ?? null,   // a reply the leg never received (EPIPE hardening); kept out of `record`, fails ranOk
    ms,
  };
}

const COMPARED = ["code", "endLine", "endLines", "metrics", "asks", "accepted", "fallbacks", "malformed", "observerErrors", "calls",
  "unknownPrompts", "accN", "agree", "chanceSum", "nHist", "askSha", "promptSha"];

async function main() {
  const flag = makeFlag();
  const lang = flag("lang");
  if (!lang) { console.error("usage: compare_cmd_native.mjs --lang <c|rust|cpp> [--seams ..] [--seeds ..] [--steps N] [--stubs ..]"); process.exit(2); }
  const regKey = `${lang}-native`;
  const registry = NATIVE_AUGMENTED[regKey];
  if (!registry) { console.error(`no NATIVE_AUGMENTED entry ${regKey}`); process.exit(2); }
  const seams = flag("seams", "schelling,sugarscape,zi").split(",");
  const seeds = flag("seeds", "1,2,3").split(",").map(Number);
  const steps = +flag("steps", "40");
  const stubs = flag("stubs", "empty,last,hash").split(",");
  const wasmDir = resolve(ROOT, flag("wasm-dir", `wasm/wasm-artifacts/cmd/${lang}`));
  const runnerKind = flag("runner", "node");
  if (!["node", "wasmtime"].includes(runnerKind)) { console.error(`--runner must be node or wasmtime, not ${runnerKind}`); process.exit(2); }
  const outPath = resolve(ROOT, flag("out", `Projects/LLMWorkflowReliabilityABM/data/cmd-vs-native/${lang}${runnerKind === "node" ? "" : "-" + runnerKind}.json`));
  const wtBin = runnerKind === "wasmtime" ? resolveWasmtime() : null;
  if (runnerKind === "wasmtime" && !wtBin) { console.error("wasmtime not found (BA_WASMTIME or ~/.local/bin/wasmtime)"); process.exit(2); }
  const cmdLeg = (wasm, tail) => (runnerKind === "wasmtime"
    ? (({ bin, argv }) => [bin, argv])(wasmtimeInvocation(wasm, tail))
    : [process.execPath, [RUNNER, wasm, ...tail]]);

  const buildInfoPath = resolve(wasmDir, "BUILD-INFO.json");
  const buildInfo = existsSync(buildInfoPath) ? JSON.parse(readFileSync(buildInfoPath, "utf8")) : null;
  const buildBuilt = buildInfo ? buildInfo.built ?? null : null;
  if (buildInfo) delete buildInfo.built;                     // volatile: reported under "volatile"
  const relevant = [`ports/${lang}`, "experiments/battery", "wasm/scripts", "wasm/demo/decision-accuracy.mjs"];
  const dirtyFiles = (git(["status", "--porcelain", "--", ...relevant]) || "").split("\n").filter(Boolean);
  const provenance = {
    commit: git(["rev-parse", "HEAD"]),
    dirty: dirtyFiles.length > 0,
    dirtyFiles,
    dirtyPaths: relevant,
    node: process.version, platform: `${process.platform}-${process.arch}`,
    runner: runnerKind === "wasmtime"
      ? { kind: "wasmtime", path: relative(ROOT, WT_RUNNER), sha256: fileSha(WT_RUNNER),
          engine: { version: wasmtimeVersion(wtBin), path: wtBin, sha256: fileSha(wtBin) }, flags: wasmtimeFlags() }
      : { kind: "node", path: relative(ROOT, RUNNER), sha256: fileSha(RUNNER) },
    host: { path: "experiments/battery/native_augmented_host.mjs", sha256: fileSha(resolve(HERE, "native_augmented_host.mjs")) },
    buildInfo,
    artifacts: {},
  };
  const config = { lang, registry: regKey, seams, seeds, steps, stubs, wasmDir: relative(ROOT, wasmDir) };

  // Optional pre-check (P0-WASI-ALLOWLIST): every seam's module must import only its language's pinned list.
  if (process.argv.includes("--check-imports")) {
    const allowPath = resolve(ROOT, flag("allowlist", DEFAULT_ALLOWLIST));
    const allow = loadAllowlist(allowPath);
    const checks = {};
    let outside = 0;
    for (const seam of seams) {
      const w = resolve(wasmDir, `${seam}.wasm`);
      if (!existsSync(w)) continue;                      // reported as a missing artifact below
      const r = checkModule(w, lang, allow);
      if (r.error || !r.ok) outside++;
      checks[seam] = r.error ? { error: r.error } : { ok: r.ok, outside: r.outside, imports: r.actual.length };
      console.log(`${r.ok ? "IMPORTS-OK " : "IMPORTS-BAD"} ${lang} ${seam}` + (r.error ? ` ${r.error}` : r.outside.length ? ` outside: ${r.outside.join(" ")}` : ""));
    }
    provenance.importCheck = { allowlist: { path: relative(ROOT, allowPath), sha256: fileSha(allowPath) }, checks };
    if (outside) { console.error(`import pre-check failed for ${outside} module(s); not running legs`); process.exit(2); }
  }

  const wd = makeWatchdog(flag, "seams");
  provenance.watchdog = wd.provenance;
  const results = [];
  const timing = [];
  let mismatches = 0, errors = 0;
  if (wd.supervise) for (const seam of seams) {               // one child per seam; same rows, same order
    const b = wd.runBatch(seam);
    results.push(...b.results); timing.push(...b.timing); Object.assign(provenance.artifacts, b.artifacts);
    mismatches += b.mismatches; errors += b.errors;
  }
  for (const seam of (wd.supervise ? [] : seams)) {
    const reg = registry[seam];
    if (!reg) { console.error(`${regKey} has no seam ${seam}`); errors++; continue; }
    const nat = resolveReg(reg);
    const wasm = resolve(wasmDir, `${seam}.wasm`);
    provenance.artifacts[seam] = {
      native: { path: relative(ROOT, nat.cmd), sha256: fileSha(nat.cmd) },
      wasm: { path: relative(ROOT, wasm), sha256: fileSha(wasm) },
    };
    if (!existsSync(nat.cmd) || !existsSync(wasm)) {
      console.error(`missing artifact for ${seam}: native=${existsSync(nat.cmd)} wasm=${existsSync(wasm)}`); errors++; continue;
    }
    for (const seed of seeds) {
      for (const stub of stubs) {
        const tail = [...nat.args, "--steps", String(steps), "--seed", String(seed)];
        wd.phase({ lang, seam, seed, stub, leg: "native" });
        const n = await runLeg(nat.cmd, [...nat.pre, ...tail], stub);
        wd.phase({ lang, seam, seed, stub, leg: `cmd-${runnerKind}` });
        const c = await runLeg(...cmdLeg(wasm, tail), stub);
        const diffs = COMPARED.filter((k) => canon(n.record[k]) !== canon(c.record[k]));
        const ranOk = n.record.code === 0 && n.record.endLines === 1 && n.record.observerErrors === 0 && c.record.observerErrors === 0
          && !n.stdinError && !c.stdinError;
        const pass = diffs.length === 0 && ranOk;
        if (!ranOk) errors++;
        if (diffs.length) mismatches++;
        results.push({ seam, seed, stub, pass, diffs, native: n.record, cmd: c.record,
          ...(n.stdinError || c.stdinError ? { stdinError: { native: n.stdinError, cmd: c.stdinError } } : {}) });
        timing.push({ seam, seed, stub, msNative: Math.round(n.ms), msCmd: Math.round(c.ms) });
        console.log(`${pass ? "PASS" : "FAIL"}  ${lang} ${seam.padEnd(10)} seed=${seed} stub=${stub.padEnd(5)} asks=${n.record.asks}/${c.record.asks}`
          + ` accepted=${n.record.accepted}/${c.record.accepted} acc=${n.record.agree}/${n.record.accN}`
          + ` ms=${Math.round(n.ms)}/${Math.round(c.ms)}` + (diffs.length ? `  DIFF: ${diffs.join(",")}` : "")
          + (ranOk ? "" : `  LEG-ERROR code=${n.record.code} endLines=${n.record.endLines} observerErrors=${n.record.observerErrors}/${c.record.observerErrors} stdinError=${n.stdinError}/${c.stdinError}`));
      }
    }
  }

  if (wd.child) wd.emit({ results, timing, artifacts: provenance.artifacts, mismatches, errors });

  const summary = { total: results.length, pass: results.filter((r) => r.pass).length, mismatches, errors };
  const report = { schema: "cmd-vs-native/v2", config, provenance, summary, results,
    caveat: runnerKind === "wasmtime"
      ? "Behavioural equivalence of the wasip1 command module under the wasmtime CLI (Cranelift; Layer 3) with the pinned grant (no preopens, empty env, no network: Layer 5) and limits (fuel, timeout, memory cap: Layer 4), stub backends only. This report shows the legs completed within those limits and matched native; it does not itself test denial (see experiments/battery/test_deny_probe.mjs) and makes no structural (Layer 1/2, WIT) claim: the modules import path_open/fd_*/environ_* (wasm/allowlists/cmd-wasip1.json). Wall times under 'volatile' are incidental (include per-run Cranelift compilation, cache disabled), not a benchmark."
      : "Behavioural equivalence under node:wasi (V8) with stub backends only. node:wasi is not a sandbox (Node docs); no confinement or resource-bound claim follows from this report. Wall times under 'volatile' are incidental, not a benchmark.",
    volatile: { generated: new Date().toISOString(), buildBuilt, timing } };
  writeReport(outPath, report);
  console.log(`\n${summary.pass}/${summary.total} PASS  mismatches=${mismatches} errors=${errors}  commit=${(provenance.commit || "?").slice(0, 7)}${provenance.dirty ? " (dirty)" : ""}`);
  console.log(`report: ${relative(ROOT, outPath)}`);
  process.exit(errors ? 2 : mismatches ? 1 : 0);
}

if (import.meta.url === `file://${process.argv[1]}`) await main();
