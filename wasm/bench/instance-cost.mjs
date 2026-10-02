// wasm/bench/instance-cost.mjs — what one more component INSTANCE costs, for the per-agent confinement design
// (Projects/CapabilityArchitecture/19-per-agent-confinement-for-in-guest-models.md; plan
// tmp/by-week/2026-W40/per-agent-confinement.plan.md).
//
// Reader: whoever weighs "one instance per augmented agent" against one instance for the whole model.
//
// For each certified in-guest component (C and Rust, schelling seam; wasm/wasm-artifacts/inguest/<lang>/transpiled),
// the core modules are compiled ONCE (the realistic deployment: compile per model, instantiate per agent), then N
// instances are created and HELD ALIVE together, as N augmented agents would be. Reported per N:
//   - instantiate time per instance (median and p95 over the batch, wall clock, ms)
//   - memory per held instance: the growth of process `external` + `arrayBuffers` (linear memories live there) and
//     of `rss`, divided by N, after a forced GC; next to the DECLARED initial linear memory of the component's core
//     modules (read with `wasm-tools print`), since rss counts only touched pages
//
// These are MODEL-guest components (they hold a whole model, and are single-use), used as a proxy for a future
// per-agent guest: an upper bound on what a small C/Rust agent instance would hold, not a measurement of one.
// Nothing is run inside an instance (run() is never called): this is the cost of HAVING the instance, not of a
// decision. No LLM, no network, no backend: zero spend. The decide import is the real host (makeDecideHost) with a
// stub backend, so the import object has the production shape.
//
// Scope (do not over-read): node v23 / V8 via jco transpile only; not wasmtime; not JS (StarlingMonkey) or Python
// components, which embed an engine and are far larger; not the per-decision crossing cost.
//
// Each (lang, N) runs in its own child process under a watchdog, with --expose-gc and --no-maglev (the hosts' guard
// against the Node v23.7.0 GC deadlock; report #17 §11.3).
//
//   node wasm/bench/instance-cost.mjs [--langs c,rust] [--ns 1,10,100,500] [--out <json>]
import { spawnSync, execFileSync } from "node:child_process";
import { readFile, writeFile } from "node:fs/promises";
import { resolve, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { readdirSync } from "node:fs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const arg = (k, d) => { const i = process.argv.indexOf(`--${k}`); return i > 0 ? process.argv[i + 1] : d; };

if (process.argv.includes("--child")) {
  const lang = arg("lang"), N = +arg("n");
  const { makeDecideHost } = await import(pathToFileURL(resolve(ROOT, "experiments/battery/inguest_cell.mjs")).href);
  const stub = await import(pathToFileURL(resolve(ROOT, "wasm/harness/wasi-stub.mjs")).href);
  const dir = resolve(ROOT, `wasm/wasm-artifacts/inguest/${lang}/transpiled/schelling`);
  const js = readdirSync(dir).find((f) => f.endsWith(".js"));
  const mod = await import(pathToFileURL(resolve(dir, js)).href);
  const compiled = new Map();                          // compile each core module once
  const getCore = (n) => {
    if (!compiled.has(n)) compiled.set(n, readFile(resolve(dir, n)).then((b) => WebAssembly.compile(b)));
    return compiled.get(n);
  };
  // Warm-up: one instance compiles every core module; it is dropped before the baseline.
  await mod.instantiate(getCore, { ...stub.wasiImports, ...makeDecideHost({ answer: () => "0" }).imports });
  globalThis.gc(); globalThis.gc();
  const m0 = process.memoryUsage();
  const held = [], times = [];
  for (let i = 0; i < N; i++) {
    const host = makeDecideHost({ answer: () => "0" });           // one decide host per agent instance
    const t = process.hrtime.bigint();
    held.push(await mod.instantiate(getCore, { ...stub.wasiImports, ...host.imports }));
    times.push(Number(process.hrtime.bigint() - t) / 1e6);
  }
  globalThis.gc(); globalThis.gc();
  const m1 = process.memoryUsage();
  times.sort((a, b) => a - b);
  const q = (p) => times[Math.min(times.length - 1, Math.floor(p * times.length))];
  const mib = (x) => x / 1048576;
  console.log(JSON.stringify({
    lang, n: N, held: held.length,
    instantiate_ms_median: +q(0.5).toFixed(3), instantiate_ms_p95: +q(0.95).toFixed(3),
    external_plus_arraybuffers_mib_per_instance: +(mib((m1.external + m1.arrayBuffers) - (m0.external + m0.arrayBuffers)) / N).toFixed(3),
    rss_mib_per_instance: +(mib(m1.rss - m0.rss) / N).toFixed(3),
    heap_used_mib_per_instance: +(mib(m1.heapUsed - m0.heapUsed) / N).toFixed(3),
  }));
  process.exit(0);
}

const LANGS = arg("langs", "c,rust").split(","), NS = arg("ns", "1,10,100,500").split(",").map(Number);
const rows = [], declared = {};
for (const lang of LANGS) {                            // declared initial linear memory, summed over the core modules
  const dir = resolve(ROOT, `wasm/wasm-artifacts/inguest/${lang}/transpiled/schelling`);
  let pages = 0;
  for (const f of readdirSync(dir).filter((x) => x.endsWith(".wasm"))) {
    const m = execFileSync("wasm-tools", ["print", resolve(dir, f)], { encoding: "utf8", maxBuffer: 1 << 28 }).match(/^\s*\(memory \(;\d+;\) (\d+)/m);
    if (m) pages += +m[1];
  }
  declared[lang] = { initial_pages: pages, initial_mib: +(pages * 65536 / 1048576).toFixed(3) };
  console.log(`${lang}: declared initial linear memory ${pages} pages = ${declared[lang].initial_mib} MiB`);
}
for (const lang of LANGS) for (const n of NS) {
  const r = spawnSync(process.execPath, ["--expose-gc", "--no-maglev", fileURLToPath(import.meta.url), "--child", "--lang", lang, "--n", String(n)],
    { encoding: "utf8", timeout: 300000, killSignal: "SIGKILL" });
  if (r.status !== 0) { console.log(`FAIL ${lang} n=${n}: ${r.signal ? "killed by watchdog" : r.stderr.trim().split("\n").pop()}`); continue; }
  const row = JSON.parse(r.stdout.trim().split("\n").pop()); rows.push(row);
  console.log(`${lang.padEnd(5)} n=${String(n).padStart(4)}  instantiate median ${row.instantiate_ms_median} ms (p95 ${row.instantiate_ms_p95})`
    + `  per instance: ext+ab ${row.external_plus_arraybuffers_mib_per_instance} MiB, rss ${row.rss_mib_per_instance} MiB, heap ${row.heap_used_mib_per_instance} MiB`);
}
const out = arg("out");
if (out) await writeFile(resolve(ROOT, out), JSON.stringify({ node: process.version, generated: new Date().toISOString().slice(0, 10), flags: "--expose-gc --no-maglev", component: "inguest/<lang>/transpiled/schelling (model-guest proxy)", declared, rows }, null, 2) + "\n");
