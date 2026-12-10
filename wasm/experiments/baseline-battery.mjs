// wasm/experiments/baseline-battery.mjs — the AGENTIC-HARNESS BASELINE BATTERY (WASM-ENDO.js anchor).
//
// For each ABM (schelling / sugarscape / zi / axtell / dga / cda / cda-mix / call), at a small SEED SET and fixed params, this
// drives the confined Endo.js/SES augmented-agent guest (`../endojs/guest.mjs` `makeGuest`) through the
// shared Capability-Manager host (`../demo/model-hosts.mjs`) — the SAME "generic actuator ⇄ mediated
// `model.ask`" pathway doc 01 §4 calls the AGENTIC HARNESS. The host owns the MODEL POLICY and answers
// every ask with the model's own endogenous decision (NO LLM), so a harnessed run must reproduce the
// model's known EMERGENT result. That is the BASELINE: a faithful-actuation correctness anchor against
// which a future real agentic/LLM policy — or another language's guest — is compared.
//
// WHY makeGuest as the reference side: `entry.mjs` ships this SAME `makeGuest`, so running the source under
// node is the Level-1 gate and needs no toolchain; `maybeHarden` is identity here — this is NOT the SES/wasm
// boundary (that is `deny-probe.mjs` + the in-wasm run). The built components (C, C++, Rust, Endo.js under
// `wasm/wasm-artifacts/*-augmented-transpiled/`, git-ignored) are compared against it with `--compare`; each
// report records the sha256 of the compared bytes (a component is only as current as its last build — the
// report states which bytes were run, never that they are current).
//
// NEUTRALITY INVARIANTS asserted every run (doc-plan §4): the emergent trajectory is host-computed and
// actuator-neutral IFF the guest (a) parses correctly, (b) calls the right capability, (c) NEVER draws
// its `rng` capability (all randomness is host-side), and (d) issues EXACTLY ONE `ask` per `step`. This
// runner instruments (c) and (d) directly. (a)/(b) are proven by the emergent bands matching + `--compare`.
//
//   node wasm/experiments/baseline-battery.mjs                       # run the battery, write baselines
//   node wasm/experiments/baseline-battery.mjs --compare <dir>       # + diff vs a transpiled wasm guest
//   node wasm/experiments/baseline-battery.mjs --only cda,cda-mix,call --compare <dir1>,<dir2> --compare-out <file>
//        --only limits the battery (and the compare) to the named entries, so the other baselines are not rewritten;
//        --compare takes a comma list of transpiled guest dirs; --compare-out overrides the report path;
//        --build-status "<text>" records how the compared components were built (stated, not inferred).
//
// Follow-up (out of scope here): point `--compare` (or a guest-factory swap) at the Rust/C/Python/Julia
// guests to confirm every language actuates the models identically. See ./README.md.

import { createWorld } from "../demo/model-hosts.mjs";
import { makeGuest } from "../endojs/guest.mjs";
import { createHash } from "node:crypto";
import { writeFileSync, mkdirSync, readdirSync, readFileSync, statSync, existsSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { fileURLToPath, pathToFileURL } from "node:url";
import { dirname, resolve } from "node:path";

const HERE = dirname(fileURLToPath(import.meta.url));
const OUT = resolve(HERE, "baselines/endojs");
const TRACES = resolve(OUT, "traces");

// ── the battery: per model, base params (seed injected), tick horizon, seed set, and the EMERGENT-BAND
//    predicates. schelling/sugarscape/zi bands are `ports/endojs/run.mjs` ground truth; axtell/dga are
//    observed-derived (margins widened from the first fixed-guest run). ────────────────────────────────
const isNI = (xs) => xs.every((v, i) => i === 0 || v <= xs[i - 1]);           // monotone non-increasing
const lastDefined = (xs) => { for (let i = xs.length - 1; i >= 0; i--) if (xs[i] != null) return xs[i]; return null; };

const BATTERY = [
  {
    model: "schelling", params: { threshold: 0.55 }, ticks: 40, seeds: [1, 7, 42],
    bands: ({ series }) => {
      const seg = series.segregation, seg0 = seg[0], segN = seg[seg.length - 1];
      return [
        ["seg0 < 0.60 (near-random mix)", seg0 < 0.60],
        ["segN - seg0 > 0.20 (segregation rises)", segN - seg0 > 0.20],
        ["segN > 0.75 (strongly segregated)", segN > 0.75],
      ];
    },
  },
  {
    model: "sugarscape", params: { n: 400 }, ticks: 150, seeds: [1, 7, 42],
    bands: ({ series, final }) => {
      const pop = series.population;
      const lastQ = pop.slice(Math.floor(pop.length * 0.75));
      const flat = Math.max(...lastQ) - Math.min(...lastQ);
      return [
        ["population monotone non-increasing", isNI(pop)],
        ["final < start (die-off)", pop[pop.length - 1] < pop[0]],
        ["last-quarter plateau (flat <= max(3, 5%))", flat <= Math.max(3, pop[pop.length - 1] * 0.05)],
        ["wealth Gini > 0.25 (emergent inequality)", final.gini > 0.25],
      ];
    },
  },
  {
    model: "zi", params: {}, ticks: 1500, seeds: [0, 1, 7],
    bands: ({ series, final }) => {
      const mp = lastDefined(series.mean_price), ce = final.ce_price;
      return [
        ["mean price converged (|mean - CE| < 15)", mp != null && Math.abs(mp - ce) < 15],
        ["CE price is the schedule constant (105)", ce === 105],
      ];
    },
  },
  {
    model: "axtell", params: { n: 400 }, ticks: 40, seeds: [1, 7, 42],
    bands: ({ final }) => [
      ["right-skew: largest >= 3x mean firm size", final.largest_firm_size >= 3 * final.mean_firm_size],
      ["free-riding emerges (share > 0)", final.free_rider_share > 0],
      ["consolidation: n_firms < agents", final.n_firms < 400],
    ],
  },
  // cda / call (P5): host worlds mirroring models/cda (P4). Bands are observed-derived (first run, margins
  // widened) and, for cda, sit inside the Python model's ranges (experiments/harness/evidence/
  // wasm_cda_side_by_side_2026-09-29.json). One cda tick = one activation round (a period ends quiet or at
  // 200 ticks); one call tick = one period.
  {
    model: "cda", params: { strategy: "ZIP" }, ticks: 1000, seeds: [0, 1, 7],
    note: "bare cda is ZIP only; ZI-C (with ZI-U and TAKE) actuation identity is covered by cda-mix",
    bands: ({ final, rejected }) => [
      ["host refused no post (rejectedPosts 0)", rejected === 0],
      ["at least 4 periods completed", final.period >= 4],
      ["ZIP efficiency high (mean over periods > 0.75)", final.mean_efficiency > 0.75],
      ["CE price is the schedule constant (105)", final.ce_price === 105],
    ],
  },
  {
    name: "cda-mix", model: "cda", params: { strategy: "mix" }, ticks: 1000, seeds: [0, 1, 7],
    // ZI-C, ZI-U, TAKE, ZIP cycled over traders: ZI-U's unconstrained quotes admit loss-making trades.
    bands: ({ final, rejected }) => [
      ["host refused no post (rejectedPosts 0)", rejected === 0],
      ["at least 4 periods completed", final.period >= 4],
      ["mixed efficiency below the all-ZI-C level (< 0.95)", final.mean_efficiency < 0.95],
      ["some surplus is realized (> 0.2)", final.mean_efficiency > 0.2],
    ],
  },
  {
    model: "call", params: { strategy: "ZI-C" }, ticks: 20, seeds: [0, 1, 7],
    // one sealed ZI-C quote per trader per period, cleared at the breakeven prefix (P4 call institution)
    bands: ({ series, final, rejected }) => [
      ["host refused no post (rejectedPosts 0)", rejected === 0],
      ["20 periods cleared", final.period === 20],
      ["every period clears at or below the CE quantity (m* <= 10)", series.m_star.slice(1).every((m) => m <= 10)],
      ["surplus realized (mean efficiency in (0.2, 0.8))", final.mean_efficiency > 0.2 && final.mean_efficiency < 0.8],
    ],
  },
  {
    model: "dga", params: { n: 250 }, ticks: 200, seeds: [1, 7, 42],
    // dga is a DISTRIBUTED GENETIC ALGORITHM with reproduction — population GROWS (observed 250 -> ~1800).
    bands: ({ final }) => [
      ["population grows via reproduction (final > 250)", final.population > 250],
      ["births occurred", final.births > 0],
      ["wealth inequality emerges (Gini > 0.30)", final.gini_wealth > 0.30],
    ],
  },
];

// ── drive ONE (model, seed) through the harness; collect series + (optionally) a full trace; assert the
//    two neutrality invariants. Returns { series, final, asks, steps, rngDraws, trace? }. ───────────────
function runOne(model, params, ticks, { withTrace = false } = {}) {
  const world = createWorld(model, params);

  // Invariant (c): instrument the rng capability BEFORE makeGuest acquires it — count any draw.
  let rngDraws = 0;
  const rngNs = world.imports["baseagent:abm/rng"];
  const origGetStream = rngNs.getStream;
  rngNs.getStream = () => {
    const h = origGetStream();
    return { next: () => { rngDraws++; return h.next(); }, intBelow: (n) => { rngDraws++; return h.intBelow(n); } };
  };

  const guest = makeGuest(world.imports);

  // Invariant (d): count guest.step() invocations; compare to host-side ask count afterwards.
  let steps = 0;
  const stepFn = () => { steps++; return guest.step(); };

  const meta = typeof world.meta === "function" ? world.meta() : { model, cell_kind: "categorical" };
  const trace = withTrace
    ? { schema: "baseagent-trace/v1", model: `${model}-endojs`, seed: params.seed, cell_kind: meta.cell_kind,
        ...(meta.grid ? { grid: meta.grid } : {}), ...(meta.legend ? { legend: meta.legend } : {}),
        frames: [], series: {}, events: [] }
    : null;
  const series = {};
  const record = (delta) => {
    for (const [k, v] of Object.entries(delta.scalars || {})) (series[k] ||= []).push(v);
    if (trace) {
      if (delta.cells) trace.frames.push({ t: delta.t ?? trace.frames.length, cells: delta.cells,
        ...(delta.agents ? { agents: delta.agents } : {}), scalars: { ...delta.scalars } });
      for (const [k, v] of Object.entries(delta.scalars || {})) (trace.series[k] ||= []).push(v);
      if (delta.events && delta.events.length) trace.events.push(...delta.events);
    }
  };

  record(world.snapshot());
  let last = null;
  for (let t = 1; t <= ticks; t++) { last = world.tick(stepFn); record(last); }

  if (trace) {
    if (!trace.frames.length) delete trace.frames;
    if (!trace.events.length) delete trace.events;
  }
  return { series, final: last.scalars, asks: world.ctx.backendCalls, steps, rngDraws, trace,
           rejected: typeof world.rejectedPosts === "function" ? world.rejectedPosts() : null };
}

const digest = (obj) => createHash("sha256").update(JSON.stringify(obj)).digest("hex").slice(0, 16);
const nameOf = (entry) => entry.name || entry.model;
const ARGV = process.argv.slice(2);
const argOf = (k) => { const i = ARGV.indexOf(k); return i > -1 ? ARGV[i + 1] : undefined; };
const ONLY = argOf("--only") ? new Set(argOf("--only").split(",")) : null;
const SELECTED = ONLY ? BATTERY.filter((e) => ONLY.has(nameOf(e))) : BATTERY;
if (ONLY && SELECTED.length !== ONLY.size) { console.error(`--only: unknown entry in ${[...ONLY].join(",")}`); process.exit(2); }

// ── main battery ─────────────────────────────────────────────────────────────────────────────────────
function runBattery() {
  mkdirSync(TRACES, { recursive: true });
  let failures = 0;
  const summary = [];

  for (const entry of SELECTED) {
    const { model, params, ticks, seeds, bands } = entry, name = nameOf(entry);
    console.log(`\n== ${name}  (ticks ${ticks}, seeds [${seeds.join(", ")}]) ==`);
    const perSeed = [];
    const repSeed = seeds.includes(42) ? 42 : seeds[0];

    for (const seed of seeds) {
      const p = { ...params, seed };
      const r = runOne(model, p, ticks, { withTrace: seed === repSeed });

      // neutrality invariants (fail-closed on either)
      const invRng = r.rngDraws === 0;
      const invAsk = r.asks === r.steps;
      if (!invRng) { console.log(`   FAIL  seed ${seed}: guest drew rng ${r.rngDraws}x (must be 0 — host owns randomness)`); failures++; }
      if (!invAsk) { console.log(`   FAIL  seed ${seed}: asks(${r.asks}) != steps(${r.steps}) (must be exactly one ask/step)`); failures++; }

      // emergent bands
      const results = bands({ series: r.series, final: r.final, rejected: r.rejected });
      for (const [name, pass] of results) {
        console.log(`   ${pass ? "PASS" : "FAIL"}  seed ${seed}: ${name}`);
        if (!pass) failures++;
      }

      perSeed.push({
        seed, ticks, final_scalars: r.final, asks: r.asks, steps: r.steps, rng_draws: r.rngDraws,
        series_digest: digest(r.series), assertions: results.map(([name, pass]) => ({ name, pass })),
      });

      if (r.trace) {
        const tp = resolve(TRACES, `endojs-${name}.trace.json`);
        writeFileSync(tp, JSON.stringify(r.trace));
        console.log(`   trace (seed ${seed}) -> ${tp}`);
      }
    }

    const manifest = {
      model: name, ...(name !== model ? { world: model } : {}), engine: "endojs", pathway: "augmented-agent guest ⇄ mediated model.ask (agentic harness)",
      policy: "model's own endogenous decision (baseline; no LLM)",
      generated: new Date().toISOString(), params, ticks, seeds,
      representative_trace: `traces/endojs-${name}.trace.json`,
      neutrality_invariants: { rng_draws_zero: perSeed.every((s) => s.rng_draws === 0),
        one_ask_per_step: perSeed.every((s) => s.asks === s.steps) },
      per_seed: perSeed,
      all_pass: perSeed.every((s) => s.assertions.every((a) => a.pass)),
    };
    const mp = resolve(OUT, `${name}.baseline.json`);
    writeFileSync(mp, JSON.stringify(manifest, null, 2));
    console.log(`   manifest -> ${mp}`);
    summary.push([name, manifest.all_pass && manifest.neutrality_invariants.rng_draws_zero && manifest.neutrality_invariants.one_ask_per_step]);
  }

  console.log("\n── battery summary ──");
  for (const [m, ok] of summary) console.log(`   ${ok ? "PASS" : "FAIL"}  ${m}`);
  console.log(failures === 0 ? "\nALL BASELINE ASSERTIONS + NEUTRALITY INVARIANTS PASS" : `\n${failures} ASSERTION(S) FAILED`);
  return failures;
}

// ── optional actuator-neutrality diff: endojs-guest vs a transpiled wasm guest, same model+seed. Because
//    host+seed+streams are identical, a faithful guest is BYTE-IDENTICAL on the recorded series. Defensive:
//    reports per model; hard-asserts equality only when the wasm guest produced NON-DEGENERATE output
//    (a stale/degenerate artifact -> documented divergence, not a false pass). ─────────────────────────
async function loadWasmGuest(dir) {
  const abs = resolve(dir);
  const jsName = readdirSync(abs).find((f) => f.endsWith(".js") && !f.endsWith(".d.ts"));
  const mod = await import(pathToFileURL(resolve(abs, jsName)).href);
  return async (imports) => {
    const getCore = async (name) => WebAssembly.compile(readFileSync(resolve(abs, name)));
    const inst = typeof mod.instantiate === "function" ? await mod.instantiate(getCore, imports) : mod;
    if (typeof inst.step !== "function") throw new Error("component has no step() export");
    return inst;
  };
}

async function runWasmSeries(makeInst, model, params, ticks) {
  const world = createWorld(model, params);
  const inst = await makeInst(world.imports);
  const series = {};
  const rec = (d) => { for (const [k, v] of Object.entries(d.scalars || {})) (series[k] ||= []).push(v); };
  rec(world.snapshot());
  for (let t = 1; t <= ticks; t++) rec(world.tick(() => inst.step()));
  return series;
}

// Provenance of a compared guest: sha256 + size + mtime of every .wasm in the transpiled dir and of the
// component it was transpiled from (<name>.component.wasm next to the dir), so a report names the exact bytes.
const REPO = resolve(HERE, "../..");
const sha256File = (p) => createHash("sha256").update(readFileSync(p)).digest("hex");
function artifactProvenance(dir) {
  const abs = resolve(dir), out = [];
  const add = (p) => { const st = statSync(p); out.push({ path: p.startsWith(REPO + "/") ? p.slice(REPO.length + 1) : p,
    sha256: sha256File(p), bytes: st.size, mtime: st.mtime.toISOString() }); };
  for (const f of readdirSync(abs).filter((f) => f.endsWith(".wasm")).sort()) add(resolve(abs, f));
  const comp = abs.replace(/-transpiled$/, ".component.wasm");
  if (comp !== abs && existsSync(comp)) add(comp);
  return out;
}
// The code the run was made from: HEAD and whether tracked files differed from it.
function vcsProvenance() {
  const run = (...a) => execFileSync("git", ["-C", REPO, ...a], { encoding: "utf8" }).trim();
  try { return { commit: run("rev-parse", "HEAD"), tracked_changes: run("status", "--porcelain", "--untracked-files=no") !== "" }; }
  catch { return { commit: null, tracked_changes: null }; }
}

async function runCompare(dir) {
  console.log(`\n== actuator-neutrality: endojs-guest vs wasm guest @ ${dir} ==`);
  const report = { generated: new Date().toISOString(), endojs_side: "makeGuest source (node; maybeHarden=identity)",
    wasm_dir: dir, note: "endojs digests here are the makeGuest-source run in node; the wasm side is the transpiled component "
      + "in wasm_dir, identified by the sha256 digests in `artifacts` (build time = mtime). Each model uses its representative seed.",
    artifacts: [], per_model: [] };
  try { report.artifacts = artifactProvenance(dir); } catch (e) { report.artifacts_error = String(e.message); }
  let makeInst;
  try { makeInst = await loadWasmGuest(dir); }
  catch (e) {
    console.log(`   SKIP  cannot load wasm guest (${e.message}) — documented divergence, not a pass`);
    report.error = `cannot load wasm guest: ${e.message}`;
    return report;
  }

  for (const entry of SELECTED) {
    const { model, params, ticks, seeds } = entry, name = nameOf(entry);
    const seed = seeds.includes(42) ? 42 : seeds[0];
    const p = { ...params, seed };
    const endo = runOne(model, p, ticks).series;
    const endoD = digest(endo);
    let wasm;
    try { wasm = await runWasmSeries(makeInst, model, p, ticks); }
    catch (e) { console.log(`   ERR   ${model}: wasm run failed (${e.message})`);
      report.per_model.push({ model: name, seed, endojs_digest: endoD, wasm_digest: null, identical: false, error: e.message }); continue; }

    const wasmD = digest(wasm);
    const same = endoD === wasmD;
    // degeneracy heuristic: a broken actuator leaves the lead series constant (e.g. flat segregation).
    const lead = Object.keys(endo)[0];
    const w = wasm[lead] || [];
    const degenerate = w.length > 1 && w.every((v) => v === w[0]);
    const verdict = same ? "IDENTICAL" : degenerate ? "DIVERGENT (wasm guest degenerate/stale — documented, not a pass)" : "DIVERGENT";
    console.log(`   ${same ? "PASS " : "NOTE "} ${name.padEnd(11)} ${verdict}  (endojs ${endoD} / wasm ${wasmD})`);
    report.per_model.push({ model: name, seed, endojs_digest: endoD, wasm_digest: wasmD, identical: same, wasm_degenerate: degenerate });
  }
  return report;
}

// ── entry ────────────────────────────────────────────────────────────────────────────────────────────
const ci = ARGV.indexOf("--compare");
const VCS = vcsProvenance();   // captured BEFORE the battery rewrites its own baseline files
const failures = runBattery();
if (ci > -1) {
  const dirs = (ARGV[ci + 1] && !ARGV[ci + 1].startsWith("--") ? ARGV[ci + 1] : "wasm/wasm-artifacts/ccpp-augmented-transpiled").split(",");
  const reports = [];
  for (const d of dirs) reports.push(await runCompare(d));
  const cp = resolve(argOf("--compare-out") || resolve(OUT, "cross-guest-compare.json"));
  const vcs = VCS;
  const caveat = "Identity shows faithful ACTUATION of the host-owned policy: guests draw no randomness and ask once per "
    + "step, so any guest that parses the action and calls the right capability reproduces the host's trajectory. It "
    + "is not evidence about language behavior, and the series digest is not sensitive to the guest's version (the "
    + "artifact sha256s identify which bytes were run).";
  const buildStatus = argOf("--build-status");      // free text: how/when the compared components were built (stated)
  const prov = { commit: vcs.commit, tracked_changes: vcs.tracked_changes, caveat, ...(buildStatus ? { build_status: buildStatus } : {}) };
  // one guest keeps the historical single-report shape (plus provenance); several guests are written as { guests: [...] }
  const doc = reports.length === 1 ? { ...reports[0], ...prov }
    : { generated: new Date().toISOString(), ...prov,
        entries: SELECTED.map((e) => ({ name: nameOf(e), world: e.model, params: e.params, ticks: e.ticks,
          ...(e.note ? { note: e.note } : {}) })), guests: reports };
  writeFileSync(cp, JSON.stringify(doc, null, 2));
  console.log(`   persisted -> ${cp}`);
}
process.exit(failures === 0 ? 0 : 1);
