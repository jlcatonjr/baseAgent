// experiments/battery/compare_cmd_native.mjs — P0-CMD-COMPARE: native port vs the SAME port compiled to a
// wasm32-wasip1 COMMAND module, both driven through runNativeAugmented (the unchanged stdio ASK protocol).
//
// Reader: the operator and the agents building the P0-CMD-* legs (C, Rust, C++). Zero spend: stub backends
// only, no network, no key.
//
// What it shows: whether the command module reproduces the native binary's behaviour EXACTLY with the
// model held fixed (same source commit, same args, same host mediation). What it does NOT show: any
// confinement property. The cmd leg runs under node:wasi via wasi_cmd_runner.mjs, and node:wasi is not a
// sandbox (Node docs); a confinement claim needs wasmtime (D6). Engine: V8 (Layer 3); no Layer-4 bounds.
//
// Legs (per language L, seam S, seed, stub):
//   native: NATIVE_AUGMENTED[`${L}-native`][S]  (cmd/pre/args resolved repo-relative, as paid_cell.mjs does)
//   cmd:    cmd = process.execPath, pre = [wasi_cmd_runner.mjs, <wasm-dir>/<S>.wasm], SAME registry args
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
// Exit: 0 all PASS; 1 any mismatch; 2 a missing artifact or a leg that failed to run.
import { createHash } from "node:crypto";
import { existsSync, readFileSync, mkdirSync, writeFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { resolve, dirname, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { NATIVE_AUGMENTED, runNativeAugmented } from "./native_augmented_host.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const RUNNER = resolve(HERE, "wasi_cmd_runner.mjs");

const HOME = process.env.HOME || "";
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

const sha256 = (buf) => createHash("sha256").update(buf).digest("hex");
const fileSha = (p) => (existsSync(p) ? sha256(readFileSync(p)) : null);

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

const resolveReg = (reg) => ({
  cmd: reg.cmd.includes("/") ? resolve(ROOT, reg.cmd) : reg.cmd,
  pre: reg.pre.map((p) => (p.includes("/") ? resolve(ROOT, p) : p)),
  args: reg.args || [],
});

// One leg: run through runNativeAugmented with an observer that hashes the ASK lines and keeps the END line.
async function runLeg(cmd, argv, stubKind) {
  const stub = makeCompareStub(stubKind);
  const askH = createHash("sha256");
  const nHist = {};
  let endLine = null, endLines = 0;
  const observe = {
    ask(line) {
      askH.update(line); askH.update("\n");
      const n = line.trim().split(/\s+/)[1];
      nHist[n] = (nHist[n] || 0) + 1;
    },
    end(line) { endLine = line; endLines++; },
  };
  const t0 = process.hrtime.bigint();
  const r = await runNativeAugmented(cmd, argv, stub.backend, { observe });
  const ms = Number(process.hrtime.bigint() - t0) / 1e6;
  const rec = stub.finish();
  return {
    record: {
      code: r.code, endLine, endLines, metrics: r.metrics, asks: r.asks, accepted: r.accepted,
      fallbacks: r.fallbacks, malformed: r.malformed, observerErrors: r.observerErrors, calls: rec.calls, unknownPrompts: rec.unknownPrompts,
      accN: r.accN, agree: r.agree, chanceSum: r.chanceSum, nHist, askSha: askH.digest("hex"), promptSha: rec.promptSha,
    },
    ms,
  };
}

const COMPARED = ["code", "endLine", "endLines", "metrics", "asks", "accepted", "fallbacks", "malformed", "observerErrors", "calls",
  "unknownPrompts", "accN", "agree", "chanceSum", "nHist", "askSha", "promptSha"];
const canon = (v) => JSON.stringify(v, (k, x) => (x && typeof x === "object" && !Array.isArray(x)
  ? Object.fromEntries(Object.keys(x).sort().map((kk) => [kk, x[kk]])) : x));

function git(args) { try { return execFileSync("git", args, { cwd: ROOT, encoding: "utf8" }).trim(); } catch { return null; } }

async function main() {
  const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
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
  const outPath = resolve(ROOT, flag("out", `Projects/LLMWorkflowReliabilityABM/data/cmd-vs-native/${lang}.json`));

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
    runner: { path: relative(ROOT, RUNNER), sha256: fileSha(RUNNER) },
    host: { path: "experiments/battery/native_augmented_host.mjs", sha256: fileSha(resolve(HERE, "native_augmented_host.mjs")) },
    buildInfo,
    artifacts: {},
  };
  const config = { lang, registry: regKey, seams, seeds, steps, stubs, wasmDir: relative(ROOT, wasmDir) };

  const results = [];
  const timing = [];
  let mismatches = 0, errors = 0;
  for (const seam of seams) {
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
        const n = await runLeg(nat.cmd, [...nat.pre, ...tail], stub);
        const c = await runLeg(process.execPath, [RUNNER, wasm, ...tail], stub);
        const diffs = COMPARED.filter((k) => canon(n.record[k]) !== canon(c.record[k]));
        const ranOk = n.record.code === 0 && n.record.endLines === 1 && n.record.observerErrors === 0 && c.record.observerErrors === 0;
        const pass = diffs.length === 0 && ranOk;
        if (!ranOk) errors++;
        if (diffs.length) mismatches++;
        results.push({ seam, seed, stub, pass, diffs, native: n.record, cmd: c.record });
        timing.push({ seam, seed, stub, msNative: Math.round(n.ms), msCmd: Math.round(c.ms) });
        console.log(`${pass ? "PASS" : "FAIL"}  ${lang} ${seam.padEnd(10)} seed=${seed} stub=${stub.padEnd(5)} asks=${n.record.asks}/${c.record.asks}`
          + ` accepted=${n.record.accepted}/${c.record.accepted} acc=${n.record.agree}/${n.record.accN}`
          + ` ms=${Math.round(n.ms)}/${Math.round(c.ms)}` + (diffs.length ? `  DIFF: ${diffs.join(",")}` : "")
          + (ranOk ? "" : `  LEG-ERROR code=${n.record.code} endLines=${n.record.endLines} observerErrors=${n.record.observerErrors}/${c.record.observerErrors}`));
      }
    }
  }

  const summary = { total: results.length, pass: results.filter((r) => r.pass).length, mismatches, errors };
  const report = scrubPaths({ schema: "cmd-vs-native/v2", config, provenance, summary, results,
    caveat: "Behavioural equivalence under node:wasi (V8) with stub backends only. node:wasi is not a sandbox (Node docs); no confinement or resource-bound claim follows from this report. Wall times under 'volatile' are incidental, not a benchmark.",
    volatile: { generated: new Date().toISOString(), buildBuilt, timing } });
  const text = JSON.stringify(report, null, 2) + "\n";
  const leaks = [ROOT, HOME && HOME + "/"].filter((p) => p && text.includes(p));
  if (leaks.length) { console.error(`refusing to write ${relative(ROOT, outPath)}: absolute path(s) remain after scrubbing`); process.exit(2); }
  mkdirSync(dirname(outPath), { recursive: true });
  writeFileSync(outPath, text);
  console.log(`\n${summary.pass}/${summary.total} PASS  mismatches=${mismatches} errors=${errors}  commit=${(provenance.commit || "?").slice(0, 7)}${provenance.dirty ? " (dirty)" : ""}`);
  console.log(`report: ${relative(ROOT, outPath)}`);
  process.exit(errors ? 2 : mismatches ? 1 : 0);
}

if (import.meta.url === `file://${process.argv[1]}`) await main();
