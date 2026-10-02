// experiments/battery/test_substrate_dispatch.mjs — P0-NAMES: the battery's substrate keys, aliases, stub mode and
// the paid_cell.mjs dispatch for the certified wasm-cmd / wasm-inguest / python-askline substrates.
//
// Reader: the operator and agents preparing a paid re-run (P0-PAID-PLAN). ZERO SPEND: every paid_cell.mjs child runs
// with BATTERY_STUB_BACKEND set and a tripwire `curl` first on PATH (it records any invocation; the test fails if it
// ran). No key is read or set; the env-var refusal is tested with a sentinel NAME (openrouter_TEST_SENTINEL).
//
// Checks:
//   1. key table: aliases resolve to <lang>-wasm-actuator; every key is in substrates.manifest.json (id or alias);
//      the Python mirror in battery_significance.py (aliases, HOST_PATH, LANG_TOOL) agrees.
//   2. stub mode: unset -> live; bad value refused; an OpenRouter-named env var refused (names only).
//   3. refusals (exit 2, before any backend): dga and cda on wasm-cmd / wasm-inguest; a bad --runner; a bad stub value.
//   4. per new substrate x seam (seed 1, 40 steps, stub hash, per-cell cap lifted): substrate_kind, runner, error null,
//      calls/accepted/acc_n/acc_agree/metric/llm_calls EQUAL to the certification report's leg for (seam, seed 1, hash).
//   5. alias: c-wasm and c-wasm-actuator give the same row (except substrate / substrate_canonical); an existing key
//      (c-native) keeps the historical field order, with the P0-NAMES stamps appended after it.
//   6. tripwire: curl never ran.
//   7. manifest == key table: kind, certification path(s) (present on disk), artifact dir, seams, runners, build lang.
//   8. paid_schelling.mjs stub gating: a live pool with BATTERY_STUB_BACKEND set is refused; a --stub pool writes stub
//      rows only; a live pool into that --out is refused (the live attempts use an unknown model, so even a failed
//      refusal could not build a backend).
// Usage: node experiments/battery/test_substrate_dispatch.mjs [--seams schelling,sugarscape,zi] [--no-wasmtime]
// Exit 0 all pass, 1 any failure.
import { spawnSync, execFileSync } from "node:child_process";
import { existsSync, mkdtempSync, writeFileSync, chmodSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { SUBSTRATES, SUBSTRATE_ALIASES, resolveSubstrate, primaryMetric } from "./substrate_keys.mjs";
import { stubModeFromEnv } from "./stub_backend.mjs";
import { resolveWasmtime } from "./wasmtime_cmd_runner.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const SEAMS = flag("seams", "schelling,sugarscape,zi").split(",");
let fails = 0, passes = 0;
const ok = (c, msg) => { if (c) passes++; else { fails++; console.log("FAIL " + msg); } return !!c; };

// ---- tripwire curl + clean child env -------------------------------------------------------------------------------
const TRIP = mkdtempSync(join(tmpdir(), "ba-trip-"));
const MARK = join(TRIP, "CURL_CALLED");
writeFileSync(join(TRIP, "curl"), `#!/bin/sh\necho "$@" >> "${MARK}"\nexit 7\n`);
chmodSync(join(TRIP, "curl"), 0o755);
try {
  const baseEnv = Object.fromEntries(Object.entries(process.env).filter(([k]) => !/openrouter/i.test(k)));
  const childEnv = (extra = {}) => ({ ...baseEnv, PATH: `${TRIP}:${process.env.PATH}`, BATTERY_STUB_BACKEND: "hash", ...extra });
  function cell(args, extra = {}) {
    const r = spawnSync(process.execPath, [resolve(HERE, "paid_cell.mjs"), "--model", "mistral-nemo", ...args],
      { cwd: ROOT, env: childEnv(extra), encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
    const line = (r.stdout || "").trim().split("\n").filter(Boolean).pop();
    let row = null; try { row = JSON.parse(line); } catch {}
    return { status: r.status, row };
  }

  // ---- 1. key table ---------------------------------------------------------------------------------------------------
  for (const [old, neu] of Object.entries(SUBSTRATE_ALIASES)) {
    const r = resolveSubstrate(old);
    ok(r && r.canonical === neu && r.alias && r.kind === "wasm-actuator", `alias ${old} -> ${neu}`);
  }
  for (const k of ["toString", "constructor", "__proto__", "hasOwnProperty"]) ok(resolveSubstrate(k) === null, `prototype name ${k} is unknown`);
  const manifest = JSON.parse(readFileSync(resolve(HERE, "substrates.manifest.json"), "utf8"));
  const ids = new Set(manifest.substrates.flatMap((s) => [s.id, ...(s.aliases || [])]));
  for (const k of [...Object.keys(SUBSTRATES), ...Object.keys(SUBSTRATE_ALIASES)]) ok(ids.has(k), `manifest lists ${k}`);
  for (const s of manifest.substrates) ok(SUBSTRATES[s.id] && SUBSTRATES[s.id].kind === s.substrate_kind, `manifest kind ${s.id}`);
  const py = JSON.parse(execFileSync("python3", ["-c",
    "import json,sys; sys.path.insert(0, sys.argv[1]); import battery_significance as b; "
    + "print(json.dumps({'aliases': b.SUBSTRATE_ALIASES, 'host': b.HOST_PATH, 'p0': b.P0_HOST_PATH, 'lt': b.LANG_TOOL}))", HERE], { encoding: "utf8" }));
  ok(JSON.stringify(py.aliases) === JSON.stringify(SUBSTRATE_ALIASES), "python alias mirror equals substrate_keys.mjs");
  for (const [k, spec] of Object.entries(SUBSTRATES)) {
    if (k === "python-native" || spec.kind === "wasm-actuator") continue;
    const p0 = spec.kind === "wasm-cmd" || spec.kind === "wasm-inguest" || k === "python-askline";
    ok(p0 ? (k in py.p0 && !(k in py.host)) : (k in py.host && !(k in py.p0)), `${p0 ? "P0_HOST_PATH" : "HOST_PATH"} (only) has ${k}`);
    if (spec.kind !== "native" || k === "python-askline") ok(k in py.lt, `LANG_TOOL has ${k}`);
    if (spec.kind === "wasm-cmd" || spec.kind === "wasm-inguest") ok(py.lt[k] && py.lt[k][1] === spec.kind, `LANG_TOOL tool ${k}`);
  }

  // ---- 2. stub mode -------------------------------------------------------------------------------------------------
  ok(stubModeFromEnv({}) === null, "stub: unset -> live");
  ok(stubModeFromEnv({ BATTERY_STUB_BACKEND: "hash" }) === "hash", "stub: hash");
  const throws = (f) => { try { f(); return false; } catch { return true; } };
  ok(throws(() => stubModeFromEnv({ BATTERY_STUB_BACKEND: "first" })), "stub: bad value refused");
  ok(throws(() => stubModeFromEnv({ BATTERY_STUB_BACKEND: "hash", openrouter_TEST_SENTINEL: "1" })), "stub: openrouter-named var refused");

  // ---- 3. refusals --------------------------------------------------------------------------------------------------
  for (const [args, extra, what] of [
    [["--substrate", "c-wasm-cmd", "--seam", "dga", "--seed", "1"], {}, "dga on wasm-cmd"],
    [["--substrate", "js-guest", "--seam", "dga", "--seed", "1"], {}, "dga on wasm-inguest"],
    [["--substrate", "c-wasm-inguest", "--seam", "cda", "--seed", "1"], {}, "cda on wasm-inguest"],
    [["--substrate", "c-wasm-cmd", "--seam", "zi", "--runner", "v8", "--seed", "1"], {}, "bad runner"],
    [["--substrate", "c-native", "--seam", "zi", "--seed", "1"], { BATTERY_STUB_BACKEND: "first" }, "bad stub value"],
    [["--substrate", "c-native", "--seam", "zi", "--seed", "1"], { openrouter_TEST_SENTINEL: "1" }, "stub + openrouter-named var"],
  ]) {
    const r = cell(args, extra);
    ok(r.status === 2 && r.row && r.row.error && r.row.calls === 0, `refused: ${what} (${r.row && r.row.error})`);
  }

  // ---- 4. one cell per new substrate x seam vs its certification report -----------------------------------------------
  const reportLeg = (path, seam, leg) => {
    const rep = JSON.parse(readFileSync(resolve(ROOT, path), "utf8"));
    const r = rep.results.find((x) => (x.seam ?? x.case) === seam && x.seed === 1 && x.stub === "hash");
    return r && rep.config.steps === 40 ? r[leg] : null;
  };
  const UNCAPPED = ["--percell", "100000000", "--cap", "1000"];
  const plan = [];
  for (const [k, spec] of Object.entries(SUBSTRATES)) {
    if (spec.kind === "wasm-cmd") {
      plan.push({ k, runner: "node", cert: spec.certification.node, leg: "cmd" });
      if (!process.argv.includes("--no-wasmtime") && resolveWasmtime()) plan.push({ k, runner: "wasmtime", cert: spec.certification.wasmtime, leg: "cmd", only: "schelling" });
    } else if (spec.kind === "wasm-inguest") plan.push({ k, cert: spec.certification, leg: "inguest" });
    else if (k === "python-askline") plan.push({ k, cert: SUBSTRATES["python-wasm-inguest"].certification, leg: "native" });
  }
  for (const p of plan) for (const seam of SEAMS) {
    if (p.only && p.only !== seam) continue;
    const { status, row } = cell(["--substrate", p.k, "--seam", seam, "--seed", "1", "--ticks", "40", ...UNCAPPED,
      ...(p.runner ? ["--runner", p.runner] : [])]);
    const tag = `${p.k}${p.runner ? "/" + p.runner : ""} ${seam}`;
    if (!ok(status === 0 && row && row.error === null, `${tag}: ran (${row && row.error})`)) continue;
    ok(row.substrate_kind === SUBSTRATES[p.k].kind && row.stub_backend === "hash" && row.cost === 0, `${tag}: stamps`);
    if (p.runner) ok(row.runner === p.runner, `${tag}: runner`);
    if (SUBSTRATES[p.k].kind === "wasm-inguest") ok(row.runner === "node-jco" && row.inguest && row.inguest.accuracy_provenance === "guest-reported", `${tag}: inguest stamps`);
    const ref = reportLeg(p.cert, seam, p.leg);
    if (!ok(ref, `${tag}: report leg in ${p.cert}`)) continue;
    const same = row.calls === ref.asks && row.accepted === ref.accepted && row.acc_n === ref.accN && row.acc_agree === ref.agree
      && row.llm_calls === ref.calls && row.metric === primaryMetric(ref.metrics);
    ok(same, `${tag}: equals report (row calls=${row.calls} acc=${row.accepted} accN=${row.acc_n} agree=${row.acc_agree} metric=${row.metric}; `
      + `report asks=${ref.asks} acc=${ref.accepted} accN=${ref.accN} agree=${ref.agree} metric=${primaryMetric(ref.metrics)})`);
    console.log(`${same ? "MATCH" : "DIFF "} ${tag.padEnd(34)} calls=${row.calls} accepted=${row.accepted} acc=${row.acc_agree}/${row.acc_n} metric=${row.metric}`);
  }

  // ---- 5. alias + existing key ----------------------------------------------------------------------------------------
  const HIST = ["substrate", "model", "seed", "seam", "prompt_mode", "prompt_regime", "parser_version", "metric", "calls", "accepted",
    "llm_calls", "cost", "denied", "format_ok", "reliability", "accuracy", "acc_n", "acc_agree", "accuracy_chance", "accuracy_kind",
    "prompt_tokens_mean", "prompt_tokens_max", "prompt_tokens_p95", "prompt_tokens_n", "prompt_tokens_sum", "completion_tokens_sum",
    "completion_tokens_mean", "completion_tokens_max", "total_tokens", "context_window", "context_fraction_mean",
    "context_fraction_max", "error"];
  const a = cell(["--substrate", "c-wasm", "--seam", "schelling", "--seed", "1", "--ticks", "10"]).row;
  const b = cell(["--substrate", "c-wasm-actuator", "--seam", "schelling", "--seed", "1", "--ticks", "10"]).row;
  ok(a && b && a.substrate_canonical === "c-wasm-actuator" && !("substrate_canonical" in b), "alias stamps");
  const strip = (r) => { const { substrate, substrate_canonical, ...rest } = r; return JSON.stringify(rest); };
  ok(a && b && strip(a) === strip(b) && a.error === null && a.calls > 0, "alias c-wasm == c-wasm-actuator");
  const n = cell(["--substrate", "c-native", "--seam", "schelling", "--seed", "1", "--ticks", "10"]).row;
  ok(n && JSON.stringify(Object.keys(n).slice(0, HIST.length)) === JSON.stringify(HIST), "c-native: historical field order preserved");
  ok(n && JSON.stringify(Object.keys(n).slice(HIST.length)) === JSON.stringify(["substrate_kind", "stub_backend"]) && n.substrate_kind === "native", "c-native: stamps appended");
  console.log(`alias  c-wasm: calls=${a && a.calls} metric=${a && a.metric} | c-wasm-actuator: calls=${b && b.calls} metric=${b && b.metric} | c-native: calls=${n && n.calls} metric=${n && n.metric}`);

  // ---- 7. manifest == substrate_keys.mjs (single source of truth) -----------------------------------------------------
  const same = (x, y) => JSON.stringify(x) === JSON.stringify(y);
  for (const m of manifest.substrates) {
    const spec = SUBSTRATES[m.id];
    if (!spec || (spec.kind !== "wasm-cmd" && spec.kind !== "wasm-inguest" && m.id !== "python-askline")) continue;
    ok(same(m.certification, spec.certification), `manifest certification ${m.id}`);
    for (const c of typeof spec.certification === "string" ? [spec.certification] : Object.values(spec.certification))
      ok(existsSync(resolve(ROOT, c)), `certification on disk ${c}`);
    if (spec.dir) ok(typeof m.artifact === "string" && m.artifact.startsWith(spec.dir + "/"), `manifest artifact dir ${m.id}`);
    if (spec.seams) ok(same(m.seams, spec.seams), `manifest seams ${m.id}`);
    if (spec.runners) ok(same(m.runners, spec.runners), `manifest runners ${m.id}`);
    if (spec.buildLang) ok(m.build_info_lang === spec.buildLang, `manifest build lang ${m.id}`);
    if (spec.dir) ok(existsSync(resolve(ROOT, spec.dir)), `artifact dir on disk ${spec.dir}`);
  }

  // ---- 8. paid_schelling.mjs stub gating --------------------------------------------------------------------------------
  const OUTD = join(TRIP, "pool-out");
  const pool = (args, extra) => spawnSync(process.execPath, [resolve(HERE, "paid_schelling.mjs"), "--out", OUTD, "--seeds", "1",
    "--ticks", "5", "--concurrency", "1", "--substrates", "c-native", ...args], { cwd: ROOT, env: { ...childEnv(), ...extra }, encoding: "utf8" });
  const noStubEnv = (() => { const e = childEnv(); delete e.BATTERY_STUB_BACKEND; return e; })();
  const live = (args) => spawnSync(process.execPath, [resolve(HERE, "paid_schelling.mjs"), "--out", OUTD, "--seeds", "1",
    "--ticks", "5", "--concurrency", "1", "--substrates", "c-native", "--models", "no-such-model", "--cap", "0", ...args],
    { cwd: ROOT, env: noStubEnv, encoding: "utf8" });
  let r8 = pool(["--models", "no-such-model", "--cap", "0"], {});            // env has BATTERY_STUB_BACKEND, no --stub
  ok(r8.status === 2 && /REFUSED/.test(r8.stderr), "paid_schelling: live pool with BATTERY_STUB_BACKEND set refused");
  r8 = pool(["--stub", "hash", "--models", "mistral-nemo"], { openrouter_TEST_SENTINEL: "1" });
  ok(r8.status === 2 && /REFUSED/.test(r8.stderr), "paid_schelling: --stub with an openrouter-named var refused");
  r8 = pool(["--stub", "hash", "--models", "mistral-nemo"], {});
  const rows8 = existsSync(join(OUTD, "runs.jsonl")) ? readFileSync(join(OUTD, "runs.jsonl"), "utf8").trim().split("\n").map((l) => JSON.parse(l)) : [];
  ok(r8.status === 0 && rows8.length === 1 && rows8[0].stub_backend === "hash" && rows8[0].substrate_kind === "native" && rows8[0].cost === 0,
    "paid_schelling: --stub pool writes one stub row");
  r8 = live([]);
  ok(r8.status === 2 && /stub row/.test(r8.stderr), "paid_schelling: live pool into a stub --out refused");

  // ---- 6. tripwire ----------------------------------------------------------------------------------------------------
  ok(!existsSync(MARK), "tripwire: curl never invoked");
} finally {
  rmSync(TRIP, { recursive: true, force: true });
}
console.log(`\n${passes} passed, ${fails} failed`);
process.exit(fails ? 1 : 0);
