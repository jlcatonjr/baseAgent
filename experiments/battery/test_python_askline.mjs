// experiments/battery/test_python_askline.mjs — certify python-askline (models/ask_entry.py) against python-native
// (experiments/battery/run_inloop.py). P0-PY-ASK; D14 (draw first, emit " rule <k>").
//
// Zero spend: no provider, no network. Every backend is a G-STD stub (compare_cmd_native.mjs makeCompareStub).
//
// Legs per (case, seed):
//   REF     python_askline_reference.py: run_inloop.py's own sim_* functions. The plain baseline is backend=None;
//           the legacy LLM leg uses an in-process recorder that answers "" (all fallback) and records each
//           prompt the legacy Python call site builds.
//   NOASK   ask_entry.py --no-ask   (seam disarmed inside the askline entry)
//   PLAIN   ask_entry.py --plain    (plain agent classes == run_inloop's baseline)
//   EMPTY   ask_entry.py --augmented through runNativeAugmented (the real host: parseAskLine, mediateAskLine,
//           prompt rendering) with the 'empty' stub, so every decision falls back to the rule.
// Checks:
//   (a) deterministic:  PLAIN END == REF baseline END (full precision). Also vs run_inloop's own rounded dict.
//       NOASK END == REF baseline END. Expected to FAIL on schelling (a pre-existing Python property, reported
//       as a finding): the plain SchellingAgent draws from ALL empties within move_radius 6, while the augmented
//       agent's rule (LLMSchellingAgent, and all five native ports) draws from the FIRST 8.
//   (b) all-fallback outcome: EMPTY END == REF legacy all-fallback END; PARITY: EMPTY END == NOASK END.
//       ASK count == legacy decision count; accepted == 0; malformed == 0.
//   (c) prompts: for every decision k, the host prompt from askline's ASK line == the legacy Python prompt k.
//       Any mismatch is classified. A "tie" mismatch is a schelling fraction that is exactly x.xx5 in binary
//       (1/8, 5/8): Python's f"{v:.2f}" rounds half-even ("0.12", "0.62") but the host's JS toFixed(2) rounds a
//       tie up ("0.13", "0.63"). Any other mismatch is "unexplained" and fails.
//   (d) live-answer stubs 'last' and 'hash' (seed 0): accepted == asks, malformed == 0, every ctx/desc decision
//       is scored (rule suffix parsed; accN == accepted; not zi, which has no suffix), and two identical runs agree
//       byte for byte.
//       No outcome match against run_inloop here: D14 makes it draw where run_inloop does not.
//   (e) registry: every PYTHON_ASKLINE_AUGMENTED entry runs under the host (exit 0, END parsed).
//
// Usage: node experiments/battery/test_python_askline.mjs [--seeds 10] [--ports-seeds 3] [--out <json>]
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { runNativeAugmented, parseAskLine } from "./native_augmented_host.mjs";
import { makeCompareStub } from "./compare_cmd_native.mjs";
import { PYTHON_ASKLINE_AUGMENTED } from "./python_askline_registry.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const PY = process.env.PYTHON || "python3";
const ENTRY = resolve(ROOT, "models/ask_entry.py");
const REFPY = resolve(HERE, "python_askline_reference.py");
const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const NSEEDS = +flag("seeds", 10), NPORTS = +flag("ports-seeds", 3), OUT = flag("out", null);
const sha = (s) => createHash("sha256").update(s).digest("hex");

const pyVersion = spawnSync(PY, ["-c", "import sys;print(sys.version.split()[0])"], { encoding: "utf8" }).stdout.trim();

function runPy(argv) {
  const r = spawnSync(PY, argv, { cwd: ROOT, encoding: "utf8", maxBuffer: 1 << 28 });
  if (r.status !== 0) throw new Error(`${argv.join(" ")} -> exit ${r.status}\n${r.stderr}`);
  return r.stdout;
}
const endOf = (stdout) => stdout.split("\n").filter((l) => l.startsWith("END "))[0] ?? null;
const metrics = (end) => Object.fromEntries(end.slice(4).trim().split(/\s+/).map((t) => t.split("=")).map(([k, v]) => [k, +v]));

async function hostLeg(argv, kind) {
  const stub = makeCompareStub(kind);
  const lines = [], prompts = [];
  let end = null;
  const observe = { ask(line, prompt) { lines.push(line); prompts.push(prompt); }, end(line) { end = line; } };
  const r = await runNativeAugmented(PY, argv, stub.backend, { observe });
  return { r, lines, prompts, end };
}

// A schelling prompt mismatch is a "tie" iff each differing line's two fraction strings differ and the ASK ctx
// value for that option is an exact 3-decimal value ending in 5 (Python half-even vs JS toFixed tie-up).
function classifyMismatch(seam, askLine, hostPrompt, refPrompt) {
  if (seam !== "schelling" || hostPrompt == null) return "unexplained";
  const v = parseAskLine(askLine); if (v.error) return "unexplained";
  const ctx = v.parts.slice(2).map(Number);
  const H = hostPrompt.split("\n"), R = refPrompt.split("\n");
  if (H.length !== R.length) return "unexplained";
  for (let i = 0; i < H.length; i++) {
    if (H[i] === R[i]) continue;
    const opt = i - 1;                                   // line 0 is the instruction; line i is option i-1
    const re = /^(\d+): (STAY|move) \(fraction (\d+\.\d\d)\)$/;
    const h = re.exec(H[i]), q = re.exec(R[i]);
    if (!h || !q || h[1] !== q[1] || h[2] !== q[2] || +h[1] !== opt) return "unexplained";
    const m = Math.round(ctx[opt] * 1000);
    const isTie = Math.abs(ctx[opt] * 1000 - m) < 1e-9 && m % 10 === 5;
    const halfEven = (() => { const lo = Math.floor(m / 10); return (lo % 2 === 0 ? lo : lo + 1) / 100; })();
    if (!isTie || +q[3] !== halfEven || Math.abs(+h[3] - +q[3] - 0.01) > 1e-9) return "unexplained";
  }
  return "tie";
}

const cases = [];
for (let s = 0; s < NSEEDS; s++) {
  cases.push({ seam: "schelling", config: "inloop", steps: 40, seed: s });
  cases.push({ seam: "sugarscape", config: "inloop", steps: 25, seed: s });
  cases.push({ seam: "zi", config: "inloop", steps: 4, seed: s });
}
for (let s = 0; s < NPORTS; s++) cases.push({ seam: "sugarscape", config: "ports", steps: 40, seed: s });

const rows = [];
let hardFail = 0;
const must = (row, name, ok, detail = "") => { row.checks[name] = ok ? "PASS" : `FAIL ${detail}`.trim(); if (!ok) hardFail++; };
const known = (row, name, ok, detail = "") => { row.checks[name] = ok ? "PASS" : `KNOWN-DIFF ${detail}`.trim(); };

async function runCase(c) {
  const row = { ...c, checks: {} };
  const common = ["--seam", c.seam, "--seed", String(c.seed), "--config", c.config, "--steps", String(c.steps)];
  const ref = JSON.parse(runPy([REFPY, "--seam", c.seam, "--seed", String(c.seed), "--config", c.config, "--steps", String(c.steps)]));
  const plainEnd = endOf(runPy([ENTRY, ...common, "--plain"]));
  const noaskEnd = endOf(runPy([ENTRY, ...common, "--no-ask"]));
  const empty = await hostLeg([ENTRY, ...common], "empty");
  row.ends = { ref_plain: ref.end_plain, ref_legacy_allfallback: ref.end_legacy_allfallback, plain: plainEnd, noask: noaskEnd, empty: empty.end };

  // (a)
  must(row, "a.plain==ref_plain", plainEnd === ref.end_plain, `${plainEnd} vs ${ref.end_plain}`);
  const sch = c.seam === "schelling";
  (sch ? known : must)(row, "a.noask==ref_plain", noaskEnd === ref.end_plain, `${noaskEnd} vs ${ref.end_plain}`);
  if (c.config === "inloop") {
    const pm = metrics(plainEnd), em = metrics(empty.end), b = ref.inloop_plain, l = ref.inloop_llm;
    const r4 = (x) => Math.round(x * 1e4) / 1e4, r3 = (x) => Math.round(x * 1e3) / 1e3;
    const okRounded = (m, d) => c.seam === "schelling" ? r4(m.segF) === d.segregation
      : c.seam === "sugarscape" ? m.population === d.population
      : (r3(m.mean_price) === d.mean_price && m.trades === d.trades && m.ce_price === d.ce_price);
    must(row, "a.plain~run_inloop.baseline(rounded)", okRounded(pm, b));
    must(row, "b.empty~run_inloop.llm_leg(rounded)", okRounded(em, l));
  }
  // (b)
  must(row, "b.empty==ref_legacy_allfallback", empty.end === ref.end_legacy_allfallback, `${empty.end} vs ${ref.end_legacy_allfallback}`);
  must(row, "b.PARITY empty==noask", empty.end === noaskEnd, `${empty.end} vs ${noaskEnd}`);
  must(row, "b.asks==legacy_decisions", empty.r.asks === ref.prompts.length, `${empty.r.asks} vs ${ref.prompts.length}`);
  must(row, "b.accepted==0&&malformed==0&&exit0", empty.r.accepted === 0 && empty.r.malformed === 0 && empty.r.code === 0);
  // (c)
  let eq = 0, tie = 0, unexplained = 0, firstUnexplained = null;
  const n = Math.min(empty.prompts.length, ref.prompts.length);
  for (let k = 0; k < n; k++) {
    if (empty.prompts[k] === ref.prompts[k]) { eq++; continue; }
    const cls = classifyMismatch(c.seam, empty.lines[k], empty.prompts[k], ref.prompts[k]);
    if (cls === "tie") tie++; else { unexplained++; firstUnexplained ??= { k, host: empty.prompts[k], ref: ref.prompts[k] }; }
  }
  row.prompts = { n, equal: eq, tie, unexplained, host_sha: sha(empty.prompts.join("\u0000")), ref_sha: sha(ref.prompts.join("\u0000")) };
  must(row, "c.no_unexplained_prompt_diff", unexplained === 0 && n === ref.prompts.length, JSON.stringify(firstUnexplained ?? {}).slice(0, 400));
  known(row, "c.prompt_bytes_all_equal", tie === 0, `${tie}/${n} decisions differ only by .2f tie rounding`);
  row.counts = { asks: empty.r.asks, fallbacks: empty.r.fallbacks, accepted: empty.r.accepted, malformed: empty.r.malformed };
  row.rule_suffix_lines = empty.lines.filter((l) => / rule \d+$/.test(l)).length;
  if (c.seam !== "zi") must(row, "D14.rule_suffix_on_every_ctx/desc_line", row.rule_suffix_lines === empty.lines.length);
  // (d) live stubs, seed 0 only
  if (c.seed === 0) {
    row.live = {};
    for (const kind of ["last", "hash"]) {
      const x = await hostLeg([ENTRY, ...common], kind);
      const y = await hostLeg([ENTRY, ...common], kind);
      const det = x.end === y.end && sha(x.lines.join("\n")) === sha(y.lines.join("\n"));
      row.live[kind] = { end: x.end, asks: x.r.asks, accepted: x.r.accepted, accN: x.r.accN, agree: x.r.agree, malformed: x.r.malformed };
      must(row, `d.${kind}.accepted==asks&&malformed==0`, x.r.accepted === x.r.asks && x.r.malformed === 0 && x.r.code === 0);
      // ctx/desc lines carry " rule <k>", so every accepted pick is scored. zi carries no suffix (native form);
      // its "take" spec scores only decisions with a defined optimal set, so accN < accepted is expected there.
      if (c.seam !== "zi") must(row, `d.${kind}.scored==accepted`, x.r.accN === x.r.accepted, `${x.r.accN} vs ${x.r.accepted}`);
      must(row, `d.${kind}.deterministic`, det);
    }
  }
  return row;
}

async function pool(items, k, fn) {
  const out = new Array(items.length); let i = 0;
  await Promise.all(Array.from({ length: k }, async () => { while (i < items.length) { const j = i++; out[j] = await fn(items[j]); } }));
  return out;
}

const t0 = Date.now();
rows.push(...(await pool(cases, 4, runCase)));

// (e) registry smoke: each entry, seed 0, 2 steps, empty stub.
const registry = {};
for (const [seam, reg] of Object.entries(PYTHON_ASKLINE_AUGMENTED["python-askline"])) {
  const pre = reg.pre.map((p) => resolve(ROOT, p));
  const x = await hostLeg([...pre, ...reg.args, "--steps", "2", "--seed", "0"], "empty");
  const ok = x.r.code === 0 && x.end != null && x.r.malformed === 0;
  registry[seam] = { ok, end: x.end, asks: x.r.asks };
  if (!ok) hardFail++;
}

// Summary
const tally = {};
for (const r of rows) for (const [k, v] of Object.entries(r.checks)) {
  const key = `${r.seam}/${r.config} ${k}`; tally[key] ??= { PASS: 0, FAIL: 0, KNOWN: 0 };
  tally[key][v === "PASS" ? "PASS" : v.startsWith("KNOWN") ? "KNOWN" : "FAIL"]++;
}
console.log(`python-askline certification — ${PY} ${pyVersion}; ${rows.length} cells; ${((Date.now() - t0) / 1000).toFixed(1)}s`);
for (const [k, v] of Object.entries(tally)) console.log(`  ${k.padEnd(70)} PASS ${v.PASS}  FAIL ${v.FAIL}  KNOWN-DIFF ${v.KNOWN}`);
const ptot = rows.reduce((a, r) => ({ n: a.n + r.prompts.n, eq: a.eq + r.prompts.equal, tie: a.tie + r.prompts.tie, un: a.un + r.prompts.unexplained }), { n: 0, eq: 0, tie: 0, un: 0 });
console.log(`  prompts: ${ptot.n} decisions; equal ${ptot.eq}; tie-rounding ${ptot.tie}; unexplained ${ptot.un}`);
for (const r of rows.filter((r) => r.live)) console.log(`  live ${r.seam}/${r.config} seed0: ${JSON.stringify(r.live)}`);
console.log(`  registry: ${JSON.stringify(registry)}`);
for (const r of rows) for (const [k, v] of Object.entries(r.checks)) if (v.startsWith("FAIL")) console.log(`  FAIL ${r.seam}/${r.config}/s${r.seed} ${k}: ${v.slice(0, 300)}`);
if (OUT) {
  mkdirSync(dirname(resolve(ROOT, OUT)), { recursive: true });
  writeFileSync(resolve(ROOT, OUT), JSON.stringify({
    generated: new Date().toISOString(), python: pyVersion, node: process.version, entry: "models/ask_entry.py",
    entry_sha256: sha(readFileSync(ENTRY)), transport_sha256: sha(readFileSync(resolve(ROOT, "augment/ask_line.py"))),
    git_head: spawnSync("git", ["rev-parse", "HEAD"], { cwd: ROOT, encoding: "utf8" }).stdout.trim(),
    git_dirty: spawnSync("git", ["status", "--porcelain"], { cwd: ROOT, encoding: "utf8" }).stdout.trim() !== "",
    tally, prompts: ptot, registry, rows,
  }, null, 2) + "\n");
  console.log(`  wrote ${OUT}`);
}
console.log(hardFail === 0 ? "\nGREEN — all hard checks pass (KNOWN-DIFF rows are reported findings)" : `\nRED — ${hardFail} hard check(s) failed`);
process.exit(hardFail === 0 ? 0 : 1);
