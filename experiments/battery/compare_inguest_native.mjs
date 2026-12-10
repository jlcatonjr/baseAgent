// experiments/battery/compare_inguest_native.mjs — G-STD v2 gate for the IN-GUEST model components: each language's
// native binary vs the SAME port compiled into a model-guest component (wit-model/baseagent-model.wit).
//
// Reader: the operator and the agents certifying the in-guest pairs (wasm-in-guest-models.pairs.csv; plan
// tmp/by-week/2026-W40/wasm-inguest-ccpp.plan.md). Zero spend: stub backends only, no network, no key.
//
// Legs (per language L, seam S, seed, stub; identical args `--steps N --seed s`):
//   native:   NATIVE_AUGMENTED[`${L}-native`][S] through runNativeAugmented (stdio ASK lines)
//   in-guest: <dir>/transpiled/<S>/ through inguest_cell.mjs runInGuestCell (typed decider.ask -> rebuildAskLine ->
//             the SAME mediateAskLine), WASI = the no-op stub (no preopens, no sockets)
// Stubs (compare_common.mjs makeCompareStub; each reads n, or lo/hi for zi, from the host-rendered prompt):
//   empty -> "" (all fallback)   last -> n-1 (zi: hi)   hash -> sha256(prompt) mod n
// Compared EXACTLY (G-STD v2 items 1-6): code, the END line (bytes) and its metrics, asks, accepted, fallbacks,
// malformed, backend calls, unknownPrompts, accN, agree, chanceSum, the n histogram, sha256 over the ASK-line
// sequence (native: the port's stdout lines; in-guest: the host's rebuilt lines) and sha256 over the prompt sequence.
// In-guest only, must be clean: guestError, rebuildErrors, refusedMints, budgetDenied, revokedDenied, observerErrors.
// Item 7 PARITY (per seam x seed): the in-guest END under "--no-ask" equals the native END under the empty stub.
// Item 9 IMPORT SURFACE: the component's imports (wasm-tools component wit; recorded at build in IMPORTS.<S>.wit and
// re-read here) checked against wasm/allowlists/component-model-guest.json (compare_common.mjs importSurface): for a
// language with a pinned set (c, cpp, rust, python; endojs / js-guest by substrate key) every import must be in it; for
// any other (julia) decide + wasi:* only. No baseagent:abm world import either way. The policy file and mode are recorded in provenance.
// Item 8 PROVENANCE: commit + dirty files, node, sha256 of the component, the transpiled core(s), the native binary,
// the host files, and the build record.
//
// Accuracy in the in-guest leg is guest-reported (inguest_cell.mjs); equality with native shows the guest reports
// the same rule picks as the port's stdout did. Engine: V8 (Layer 3); no Layer-4 bounds on node.
//
// Usage:
//   node experiments/battery/compare_inguest_native.mjs --lang c|cpp|rust|python|endojs|julia [--seams schelling,sugarscape,zi]
//        [--seeds 1,2,3] [--steps 40] [--stubs empty,last,hash] [--dir wasm/wasm-artifacts/inguest/<lang>]
//        [--out Projects/LLMWorkflowReliabilityABM/data/inguest-vs-native/<lang | endojs substrate key>.json]
// --lang python delegates to compare_inguest_python.mjs (python-askline vs the one Python component; its flags apply:
// --cases instead of --seams; same --seeds/--steps/--stubs/--dir/--out). The other languages are keyed on
// NATIVE_AUGMENTED[`${lang}-native`].
// --lang endojs: the build's substrate key comes from <dir>/BUILD-INFO.json `lang` (build-inguest-endojs.sh:
// endojs-inguest-js -> js-guest, endojs-inguest-endojs -> endojs-guest), never from the caller, so a js build cannot
// be reported as endojs-guest; a missing or unknown record exits 2. The key names the default --out
// (<key>.json) and the import-policy entry (js-guest / endojs). Other languages: key = policy = lang.
// Native interpreter: a registry cmd "node" runs as process.execPath (this node), recorded with its version.
// Hang guard (compare_common.mjs makeWatchdog): each seam runs in its own child (node --no-maglev unless --maglev) under
// a --cell-timeout <s> watchdog (default 900); a hung child is killed and the run exits 2 naming its last phase
// (lang seam seed stub leg). --in-process runs the old single-process loop. Results are unchanged either way.
// Exit: 0 all PASS; 1 any mismatch; 2 a missing artifact, a failed leg, an import-surface violation, or a watchdog kill.
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { resolve, dirname, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { NATIVE_AUGMENTED } from "./native_augmented_host.mjs";
import { runInGuestCell } from "./inguest_cell.mjs";
import { ROOT, fileSha, git, canon, makeFlag, makeCompareStub, writeReport, loadImportPolicy, importSurface,
  nativeLeg, guestLeg, guestClean, COMPARED, makeWatchdog } from "./compare_common.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));

async function main() {
  const flag = makeFlag();
  const lang = flag("lang");
  if (!lang) { console.error("usage: compare_inguest_native.mjs --lang <c|cpp|rust|python|endojs|julia> [--seams ..] [--seeds ..] [--steps N] [--stubs ..] [--dir ..] [--out ..]"); process.exit(2); }
  if (lang === "python") return (await import("./compare_inguest_python.mjs")).main();
  const regKey = `${lang}-native`;
  const registry = NATIVE_AUGMENTED[regKey];
  if (!registry) { console.error(`no NATIVE_AUGMENTED entry ${regKey}`); process.exit(2); }
  const seams = flag("seams", "schelling,sugarscape,zi").split(",");
  const seeds = flag("seeds", "1,2,3").split(",").map(Number);
  const steps = +flag("steps", "40");
  const stubs = flag("stubs", "empty,last,hash").split(",");
  const dir = resolve(ROOT, flag("dir", `wasm/wasm-artifacts/inguest/${lang}`));

  const buildInfoPath = resolve(dir, "BUILD-INFO.json");
  const buildInfo = existsSync(buildInfoPath) ? JSON.parse(readFileSync(buildInfoPath, "utf8")) : null;
  const buildBuilt = buildInfo ? buildInfo.built ?? null : null;
  if (buildInfo) delete buildInfo.built;
  // Substrate key (header): derived from the build record for endojs, so a js build cannot be written as endojs.
  const ENDOJS_KEYS = { "endojs-inguest-js": { key: "js-guest", policy: "js-guest" },
    "endojs-inguest-endojs": { key: "endojs-guest", policy: "endojs" } };
  let substrate = lang, policyLang = lang;
  if (lang === "endojs") {
    const k = buildInfo && ENDOJS_KEYS[buildInfo.lang];
    if (!k) { console.error(`--lang endojs needs ${relative(ROOT, buildInfoPath)} with lang endojs-inguest-js|endojs-inguest-endojs (got ${buildInfo ? JSON.stringify(buildInfo.lang) : "no record"})`); process.exit(2); }
    ({ key: substrate, policy: policyLang } = k);
  }
  const outPath = resolve(ROOT, flag("out", `Projects/LLMWorkflowReliabilityABM/data/inguest-vs-native/${substrate}.json`));
  const relevant = [`ports/${lang}`, `wasm/${lang}-inguest`, "experiments/battery", "wasm/scripts", "wasm/inguest", "wasm/allowlists",
    "wit-model", "wasm/demo/decision-accuracy.mjs", ...(lang === "endojs" ? ["wasm/endojs/package-lock.json"] : [])];
  const dirtyFiles = (git(["status", "--porcelain", "--", ...relevant]) || "").split("\n").filter(Boolean);
  const hostFiles = ["native_augmented_host.mjs", "inguest_cell.mjs", "compare_inguest_native.mjs", "compare_cmd_native.mjs", "compare_common.mjs"];
  const policy = loadImportPolicy();
  // The native interpreter actually spawned (registry cmds without a "/"): node = this process's binary.
  const interpreters = [...new Set(seams.map((s) => registry[s] && registry[s].cmd).filter((c) => c && !c.includes("/")))];
  const which = (c) => { try { return execFileSync("which", [c], { encoding: "utf8" }).trim() || null; } catch { return null; } };
  const nativeInterpreters = Object.fromEntries(interpreters.map((c) => [c, c === "node"
    ? { path: process.execPath, version: process.version }
    : { path: which(c), version: null }]));
  const provenance = {
    commit: git(["rev-parse", "HEAD"]), dirty: dirtyFiles.length > 0, dirtyFiles, dirtyPaths: relevant,
    node: process.version, nodePath: process.execPath, nativeInterpreters, platform: `${process.platform}-${process.arch}`,
    wasmTools: (() => { try { return execFileSync("wasm-tools", ["--version"], { encoding: "utf8" }).trim(); } catch { return null; } })(),
    host: Object.fromEntries(hostFiles.map((f) => [`experiments/battery/${f}`, fileSha(resolve(HERE, f))])),
    wasiShim: { path: "wasm/harness/wasi-stub.mjs", sha256: fileSha(resolve(ROOT, "wasm/harness/wasi-stub.mjs")) },
    buildInfo, artifacts: {}, importSurface: {},
    importPolicy: { path: policy.path, sha256: policy.sha256, lang: policyLang, mode: policy.languages[policyLang] ? "pinned" : "generic" },
  };
  const config = { lang, substrate, registry: regKey, seams, seeds, steps, stubs, dir: relative(ROOT, dir), wasi: "stub" };
  const wd = makeWatchdog(flag, "seams");
  provenance.watchdog = wd.provenance;

  const results = [], parity = [], timing = [];
  let mismatches = 0, errors = 0;
  if (wd.supervise) for (const seam of seams) {               // one child per seam; same rows, same order
    const b = wd.runBatch(seam);
    results.push(...b.results); parity.push(...b.parity); timing.push(...b.timing);
    Object.assign(provenance.artifacts, b.artifacts); Object.assign(provenance.importSurface, b.importSurface);
    mismatches += b.mismatches; errors += b.errors;
  }
  for (const seam of (wd.supervise ? [] : seams)) {
    const reg = registry[seam];
    if (!reg) { console.error(`${regKey} has no seam ${seam}`); errors++; continue; }
    // A registry cmd without a "/" is an interpreter on PATH (NATIVE_AUGMENTED: "node", "julia"): spawn it as-is and
    // treat its first `pre` (the script) as the native artifact. A path cmd is resolved repo-relative, as before.
    const onPath = !reg.cmd.includes("/");
    const nat = { cmd: onPath ? (reg.cmd === "node" ? process.execPath : reg.cmd) : resolve(ROOT, reg.cmd), pre: reg.pre.map((p) => resolve(ROOT, p)), args: reg.args || [] };
    nat.artifact = onPath ? nat.pre[0] : nat.cmd;
    const comp = resolve(dir, `${seam}.component.wasm`);
    const tdir = resolve(dir, "transpiled", seam);
    const cores = existsSync(tdir) ? readdirSync(tdir).filter((f) => f.endsWith(".wasm")).sort() : [];
    provenance.artifacts[seam] = {
      native: { path: nat.artifact ? relative(ROOT, nat.artifact) : null, sha256: nat.artifact ? fileSha(nat.artifact) : null,
        ...(onPath ? { interpreter: reg.cmd } : {}) },
      component: { path: relative(ROOT, comp), sha256: fileSha(comp) },
      transpiled: Object.fromEntries(cores.map((f) => [`${relative(ROOT, tdir)}/${f}`, fileSha(resolve(tdir, f))])),
    };
    const natOk = !!nat.artifact && existsSync(nat.artifact);
    if (!natOk || !existsSync(comp) || !cores.length) {
      console.error(`missing artifact for ${seam}: native=${natOk} component=${existsSync(comp)} transpiled=${cores.length}`);
      errors++; continue;
    }
    const surf = importSurface(comp, policyLang, policy);
    provenance.importSurface[seam] = surf;
    console.log(`${surf.ok ? "IMPORTS-OK " : "IMPORTS-BAD"} ${substrate} ${seam}: ${(surf.imports || []).join(" ")}${surf.error ? " " + surf.error : ""}`);
    if (!surf.ok) errors++;

    for (const seed of seeds) {
      const tail = [...nat.args, "--steps", String(steps), "--seed", String(seed)];
      let nativeEmptyEnd = null;
      for (const stub of stubs) {
        wd.phase({ lang: substrate, seam, seed, stub, leg: "native" });
        const n = await nativeLeg(nat.cmd, [...nat.pre, ...tail], stub);
        wd.phase({ lang: substrate, seam, seed, stub, leg: "inguest" });
        const g = await guestLeg(tdir, tail, stub);
        if (stub === "empty") nativeEmptyEnd = n.rec.endLine;
        const diffs = COMPARED.filter((k) => canon(n.rec[k]) !== canon(g.rec[k]));
        const ranOk = n.rec.code === 0 && n.rec.endLines === 1 && n.observerErrors === 0 && !n.stdinError && guestClean(g.guestOnly);
        const pass = diffs.length === 0 && ranOk;
        if (!ranOk) errors++;
        if (diffs.length) mismatches++;
        results.push({ seam, seed, stub, pass, diffs, native: n.rec, inguest: g.rec, inguestOnly: g.guestOnly, ...(n.stdinError ? { nativeStdinError: n.stdinError } : {}) });
        timing.push({ seam, seed, stub, msNative: Math.round(n.ms), msInGuest: Math.round(g.ms) });
        console.log(`${pass ? "PASS" : "FAIL"}  ${substrate} ${seam.padEnd(10)} seed=${seed} stub=${stub.padEnd(5)} asks=${n.rec.asks}/${g.rec.asks}`
          + ` accepted=${n.rec.accepted}/${g.rec.accepted} acc=${n.rec.agree}/${n.rec.accN} handles=${g.guestOnly.minted}`
          + (diffs.length ? `  DIFF: ${diffs.join(",")}` : "")
          + (ranOk ? "" : `  LEG-ERROR native code=${n.rec.code} endLines=${n.rec.endLines}${n.stdinError ? ` stdinError=${n.stdinError}` : ""}; guest ${JSON.stringify(g.guestOnly)}`));
      }
      // Item 7 PARITY: the in-guest deterministic run (--no-ask: no decider call at all) equals the native empty-stub END.
      const stub = makeCompareStub("empty");
      wd.phase({ lang: substrate, seam, seed, stub: "empty", leg: "parity" });
      const pr = await runInGuestCell({ dir: tdir, args: [...tail, "--no-ask"], backend: stub.backend });
      const ref = nativeEmptyEnd ?? (await nativeLeg(nat.cmd, [...nat.pre, ...tail], "empty")).rec.endLine;
      const pOk = pr.code === 0 && pr.asks === 0 && pr.minted === 0 && pr.endLine === ref;
      if (!pOk) mismatches++;
      parity.push({ seam, seed, pass: pOk, noAskEnd: pr.endLine, nativeEmptyEnd: ref, asks: pr.asks, minted: pr.minted, guestError: pr.guestError });
      console.log(`${pOk ? "PASS" : "FAIL"}  ${substrate} ${seam.padEnd(10)} seed=${seed} PARITY --no-ask == native empty  asks=${pr.asks} minted=${pr.minted}`);
    }
  }

  if (wd.child) wd.emit({ results, parity, timing, artifacts: provenance.artifacts, importSurface: provenance.importSurface, mismatches, errors });

  const summary = { total: results.length, pass: results.filter((r) => r.pass).length, parityTotal: parity.length,
    parityPass: parity.filter((p) => p.pass).length, mismatches, errors,
    importSurfaceOk: Object.values(provenance.importSurface).every((s) => s.ok) };
  const report = { schema: "inguest-vs-native/v1", config, provenance, summary, results, parity,
    caveat: "Behavioural equivalence of the in-guest model component (jco transpile, V8; Layer 3) with the native binary under stub backends only, WASI = the no-op stub (no preopens, no sockets). The import surface (Layer 1/2) is read off each component with wasm-tools component wit; it includes the wasi:cli/io/clocks/filesystem interfaces the wasi-libc reactor adapter maps, whose use is denied by the host's WASI shim (Layer 5), not by the surface. One instance holds every agent: no per-agent confinement (plan §6). In-guest accuracy is guest-reported. No Layer-4 bounds on node. Wall times under 'volatile' are incidental, not a benchmark.",
    volatile: { generated: new Date().toISOString(), buildBuilt, timing } };
  writeReport(outPath, report);
  console.log(`\n${summary.pass}/${summary.total} PASS  parity ${summary.parityPass}/${summary.parityTotal}  imports ${summary.importSurfaceOk ? "OK" : "BAD"}  mismatches=${mismatches} errors=${errors}  commit=${(provenance.commit || "?").slice(0, 7)}${provenance.dirty ? " (dirty)" : ""}`);
  console.log(`report: ${outPath.startsWith(ROOT) ? relative(ROOT, outPath) : outPath}`);
  process.exit(errors ? 2 : mismatches ? 1 : 0);
}

if (import.meta.url === `file://${process.argv[1]}`) await main();
